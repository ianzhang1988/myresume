#!/usr/bin/env bash
# 更新应用代码和/或数据库。默认 all（代码+数据库全更新）——部署模型是
# "目标机 = 开发机的镜像"：目标机上的本地改动会被开发机版本覆盖。
# 事务语义：校验 → 全部备份 → 应用 → 冒烟，任一步失败自动回滚所有已动部件。
# 成功后只保留最近 3 份备份。
#
# 用法：./update.sh [cv-update-*.tar.gz] [all|app|db]
#   all（默认） 代码 + 数据库        app 仅代码（不碰 cv_data/）        db 仅数据库
# 包名省略时取本目录内最新的 cv-update-*.tar.gz。更新后需重启服务生效。
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
PY="$DIR/python/bin/python3"

MODE="all"
PKG=""
for a in "$@"; do
    case "$a" in
        all|app|db) MODE="$a" ;;
        *)          PKG="$a" ;;
    esac
done
die() { echo "Error: $*" >&2; exit 1; }

[ -n "$PKG" ] || PKG="$(ls "$DIR"/cv-update-*.tar.gz 2>/dev/null | sort | tail -1 || true)"
[ -n "$PKG" ] && [ -f "$PKG" ] || die "更新包不存在（用法: $0 [cv-update-*.tar.gz] [all|app|db]）"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
tar -xzf "$PKG" -C "$TMP"
[ -f "$TMP/app/main.py" ] && [ -d "$TMP/app/cv_app" ] || die "包内缺少 app/ 代码，不是 cv-update 包"
NEW_DB="$TMP/app/cv_data/resume.db"

DO_APP=0; DO_DB=0
case "$MODE" in
    all) DO_APP=1; DO_DB=1 ;;
    app) DO_APP=1 ;;
    db)  DO_DB=1 ;;
esac
if [ "$DO_DB" = "1" ] && [ ! -f "$NEW_DB" ]; then
    if [ "$MODE" = "all" ]; then
        echo "包内无数据库快照（构建时 INCLUDE_DB=0），跳过 db 部分"
        DO_DB=0
    else
        die "包内无数据库快照（构建时 INCLUDE_DB=0），db 模式不可用"
    fi
fi

# 校验数据库主表（db 部分）
if [ "$DO_DB" = "1" ]; then
    "$PY" - "$NEW_DB" <<'PY'
import sqlite3, sys
conn = sqlite3.connect(sys.argv[1])
tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
missing = {"contact", "intro", "experience", "other_info"} - tables
conn.close()
if missing:
    sys.exit(f"主表缺失: {missing}")
PY
fi

TS="$(date +%Y%m%d-%H%M%S)"
APP_BAK="$DIR/app.bak.$TS"
DB_BAK=""
APP_MOVED=0
DB_REPLACED=0

rollback() {
    echo "Error: 更新失败，回滚…" >&2
    # app 备份即还原来源（mv 消耗）；数据库备份是副本（cp 保留）
    [ "$APP_MOVED" = "1" ] && { rm -rf "$DIR/app"; mv "$APP_BAK" "$DIR/app"; }
    if [ "$DB_REPLACED" = "1" ]; then
        rm -f "$DIR/app/cv_data/resume.db" "$DIR/app/cv_data/resume.db-wal" "$DIR/app/cv_data/resume.db-shm"
        [ -n "$DB_BAK" ] && cp -a "$DB_BAK" "$DIR/app/cv_data/resume.db"
    fi
    echo "已回滚到更新前状态。${DB_BAK:+数据库备份保留: $(basename "$DB_BAK")（app.bak 已用作还原）}" >&2
    exit 1
}

# ---- 备份（在任何修改之前全部完成）------------------------------------------
if [ "$DO_DB" = "1" ] && [ -f "$DIR/app/cv_data/resume.db" ]; then
    DB_BAK="$DIR/resume.db.bak.$TS"
    cp -a "$DIR/app/cv_data/resume.db" "$DB_BAK"
fi
if [ "$DO_APP" = "1" ] && [ -d "$DIR/app" ]; then
    mv "$DIR/app" "$APP_BAK"
    APP_MOVED=1
fi

# ---- 应用 --------------------------------------------------------------------
if [ "$DO_APP" = "1" ]; then
    # 始终排除 cv_data——数据库只由 db 部分触碰
    tar -xzf "$PKG" -C "$DIR" --exclude='app/cv_data'
    # app-only 模式：新包里没有 cv_data，把旧数据目录搬回来（all 模式随后由 db 部分接管）
    if [ ! -d "$DIR/app/cv_data" ] && [ -d "$APP_BAK/cv_data" ]; then
        cp -a "$APP_BAK/cv_data" "$DIR/app/cv_data"
    fi
fi
if [ "$DO_DB" = "1" ]; then
    mkdir -p "$DIR/app/cv_data"
    rm -f "$DIR/app/cv_data/resume.db" "$DIR/app/cv_data/resume.db-wal" "$DIR/app/cv_data/resume.db-shm"
    cp -a "$NEW_DB" "$DIR/app/cv_data/resume.db"
    DB_REPLACED=1
fi

# ---- 冒烟：新状态导出 PDF ----------------------------------------------------
SMOKE_PDF="$TMP/smoke.pdf"
if ! env -i PATH=/usr/bin:/bin HOME="$TMP" "$DIR/run.sh" --pdf "$SMOKE_PDF" >/dev/null 2>&1 \
   || [ ! -s "$SMOKE_PDF" ]; then
    rollback
fi

# ---- 成功：清理本次 app 备份 + 历史备份只留最近 3 份 --------------------------
rm -rf "$APP_BAK"
# 成功后历史备份只留最近 3 份（无匹配时 ls 退出非零，|| true 防 set -e/pipefail 误杀）
ls -1d "$DIR"/app.bak.* 2>/dev/null | sort -r | tail -n +4 | xargs -r rm -rf || true
ls -1 "$DIR"/resume.db.bak.* 2>/dev/null | sort -r | tail -n +4 | xargs -r rm -f || true

echo "更新完成（模式: $MODE）：$(basename "$PKG")"
[ -n "$DB_BAK" ] && echo "数据库备份：resume.db.bak.$TS"
echo "重启服务生效：sudo systemctl restart cv-viewer"
