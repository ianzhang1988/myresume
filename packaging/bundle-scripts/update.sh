#!/usr/bin/env bash
# cv-bundle 应用代码更新：用 build.sh 产出的 cv-app-update-*.tar.gz 就地更新 app/。
# 数据（app/cv_data/）不受影响；冒烟失败自动回滚。
# 用法：./update.sh <cv-app-update-*.tar.gz>   更新后需重启服务生效。
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"

[ $# -eq 1 ] || { echo "用法: $0 <cv-app-update-*.tar.gz>" >&2; exit 1; }
PKG="$1"
[ -f "$PKG" ] || { echo "Error: 找不到更新包: $PKG" >&2; exit 1; }

TS="$(date +%Y%m%d%H%M%S)"
BACKUP="$DIR/app.bak.$TS"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "==> 备份当前 app → $BACKUP"
cp -a "$DIR/app" "$BACKUP"

rollback() {
    echo "==> 冒烟失败，回滚到备份"
    rm -rf "$DIR/app"
    mv "$BACKUP" "$DIR/app"
    exit 1
}

echo "==> 解包 $PKG"
tar -xzf "$PKG" -C "$TMP"
[ -d "$TMP/app" ] || { echo "Error: 更新包里缺少 app/ 目录" >&2; rollback; }

# 保留目标机上的数据目录（更新包不含 cv_data）
if [ -d "$DIR/app/cv_data" ]; then
    cp -a "$DIR/app/cv_data" "$TMP/cv_data.keep"
fi

rm -rf "$DIR/app"
mv "$TMP/app" "$DIR/app"
if [ -d "$TMP/cv_data.keep" ]; then
    cp -a "$TMP/cv_data.keep" "$DIR/app/cv_data"
fi

echo "==> 冒烟验证"
"$DIR/python/bin/python3" -c \
    "import sys; sys.path.insert(0, '$DIR/app'); import cv_app.web_viewer, cv_app.web_editor" \
    || rollback
SMOKE_PDF="$TMP/smoke.pdf"
"$DIR/python/bin/python3" "$DIR/app/main.py" --pdf "$SMOKE_PDF" >/dev/null 2>&1 || rollback
[ -s "$SMOKE_PDF" ] || { echo "Error: 冒烟 PDF 为空" >&2; rollback; }

rm -rf "$BACKUP"
echo "==> 更新完成。重启服务生效（systemd: sudo systemctl restart cv-viewer）"
