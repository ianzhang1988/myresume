#!/usr/bin/env bash
# 构建自包含部署包——环境层与应用层相互独立：
#
#   ./packaging/build.sh env    环境层：standalone Python（Astral python-build-standalone）
#                               + uv.lock 锁定依赖（慢 ~1min；仅依赖/Python 版本/架构变化时跑）
#   ./packaging/build.sh app    应用层：代码 + 数据库快照 → 更新包 + 数据库包（快 ~10s，
#                               页面改完简历后随时跑）；环境层缺失会自动补建
#   ./packaging/build.sh full   = app + 全量包（发版/首次部署用）
#   ./packaging/build.sh        等同 full；环境层已存在则复用，不重复构建
#
# 产物（.packaging/out/）：
#   cv-bundle-<arch>-<日期>.tar.gz   全量包，首次部署（慢在 gzip 环境层）
#   cv-update-<arch>-<日期>.tar.gz   应用代码 + 数据库快照，日常更新
#                                    （目标机 ./update.sh，模式 all/app/db，默认 all）
#
# 环境变量：
#   ARCH=x86_64|aarch64     目标架构（默认取本机；跨架构必须配 PBS_TARBALL）
#   PYVER=3.13              standalone Python 版本
#   PIP_INDEX=<url>         依赖安装的 PyPI 源（默认清华镜像）
#   PBS_TARBALL=<path>      本地预下载的 install_only tar 包（离线/跨架构构建用；
#                           下载地址 https://github.com/astral-sh/python-build-standalone/releases）
#   UV_PYTHON_INSTALL_MIRROR=<url>  PBS 下载镜像（GitHub 慢/不通时设）
#   INCLUDE_DB=0|1          是否把真实 cv_data/resume.db 打进包（默认 1；=0 更新包仅含代码）
set -euo pipefail

ARCH="${ARCH:-x86_64}"
PYVER="${PYVER:-3.13}"
PIP_INDEX="${PIP_INDEX:-https://pypi.tuna.tsinghua.edu.cn/simple}"
PBS_TARBALL="${PBS_TARBALL:-}"
INCLUDE_DB="${INCLUDE_DB:-1}"
[ -n "${UV_PYTHON_INSTALL_MIRROR:-}" ] && export UV_PYTHON_INSTALL_MIRROR

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STAGE="$ROOT/.packaging/cv-bundle"   # 持久暂存：环境层 python/ 长期复用，应用层 app/ 每次重建
OUT="$ROOT/.packaging/out"
REQS="$ROOT/.packaging/requirements.txt"
DATE="$(date +%Y%m%d)"
PY_BIN="$STAGE/python/bin/python3"
SMOKE_PORT=18099
SMOKE_HOME=""
WEB_PID=""

log() { printf '\n==> %s\n' "$*"; }
die() { echo "Error: $*" >&2; exit 1; }

command -v uv >/dev/null || die "需要 uv（https://docs.astral.sh/uv/）"
HOST_ARCH="$(uname -m)"

# ---- 环境层：standalone python + 依赖（缓存在 $STAGE/python，重复构建复用）----
do_env() {
    log "环境层：standalone Python $PYVER（目标架构 $ARCH）"
    rm -rf "$STAGE/python" "$OUT"/cv-bundle-*.tar.gz   # 环境变更后旧全量包作废
    mkdir -p "$STAGE/python" "$OUT"

    if [ -n "$PBS_TARBALL" ]; then
        [ -f "$PBS_TARBALL" ] || die "PBS_TARBALL 不存在: $PBS_TARBALL"
        log "解包本地 PBS: $PBS_TARBALL"
        tar -xzf "$PBS_TARBALL" -C "$STAGE"    # install_only 包解出 python/ 目录
    else
        [ "$ARCH" = "$HOST_ARCH" ] || die "uv python install 只能下载本机（$HOST_ARCH）架构；跨架构请用 PBS_TARBALL 指定 $ARCH 的 install_only 包"
        log "uv 下载 standalone Python（缓存在 ~/.local/share/uv/python，重复构建不重复下载）"
        uv python install "$PYVER"
        PBS_DIR="$(dirname "$(dirname "$(uv python find "$PYVER")")")"
        cp -a "$PBS_DIR/." "$STAGE/python/"
    fi
    [ -x "$PY_BIN" ] || die "standalone python 缺失: $PY_BIN"
    # uv 的 standalone python 带 PEP 668 EXTERNALLY-MANAGED 标记禁止直装；
    # 本包内的解释器专属于本应用，移除标记后按普通环境装依赖。
    rm -f "$STAGE"/python/lib/python*/EXTERNALLY-MANAGED
    "$PY_BIN" --version

    # 依赖（uv.lock 锁定，装进 standalone python 的 site-packages）
    # 不建 venv：venv 的 pyvenv.cfg 里 home= 是绝对路径，包挪位置后会断。
    log "按 uv.lock 导出运行时依赖"
    uv export --no-dev --no-emit-project > "$REQS"
    log "安装依赖（index: $PIP_INDEX）"
    uv pip install --python "$PY_BIN" --system -r "$REQS" --index-url "$PIP_INDEX"
}

# ---- 应用层：代码 + 数据库快照（每次全量重拷，不碰环境层）--------------------
do_app() {
    log "应用层：拷贝应用代码"
    rm -rf "$STAGE/app"
    rm -f "$STAGE"/*.sh "$STAGE"/cv-viewer.service   # 根目录脚本同步刷新，防陈旧文件残留
    mkdir -p "$STAGE/app/docs" "$STAGE/app/cv_data"
    cp main.py "$STAGE/app/"
    cp -r cv_app "$STAGE/app/"
    cp docs/ai-screening-guide.md docs/variant-workflow.md "$STAGE/app/docs/"
    find "$STAGE/app" -name __pycache__ -type d -exec rm -rf {} +

    if [ "$INCLUDE_DB" = "1" ]; then
        [ -f cv_data/resume.db ] || die "cv_data/resume.db 不存在（INCLUDE_DB=1）"
        # 用 SQLite online backup API 而非 cp：即使编辑器进程正开着、有未
        # checkpoint 的 WAL，也能导出完整一致的快照
        log "数据库快照（online backup API）"
        "$PY_BIN" -c "import sqlite3; s=sqlite3.connect('cv_data/resume.db'); d=sqlite3.connect('$STAGE/app/cv_data/resume.db'); s.backup(d); d.close(); s.close()"
    else
        rm -f "$STAGE/app/cv_data/resume.db"
    fi

    cp packaging/bundle-scripts/run.sh packaging/bundle-scripts/update.sh \
       packaging/bundle-scripts/install-service.sh "$STAGE/"
    cp packaging/cv-viewer.service "$STAGE/"
    chmod +x "$STAGE/run.sh" "$STAGE/update.sh" "$STAGE/install-service.sh"
}

# ---- 冒烟（env -i 干净环境，证明包不依赖外部 env / 本机 python）--------------
do_smoke() {
    log "冒烟验证（干净环境导出 PDF + 起 Web）"
    SMOKE_HOME="$(mktemp -d)"
    trap 'rm -rf "$SMOKE_HOME"; kill "${WEB_PID:-}" 2>/dev/null || true' EXIT
    env -i PATH=/usr/bin:/bin HOME="$SMOKE_HOME" "$STAGE/run.sh" --pdf "$SMOKE_HOME/smoke.pdf"
    [ -s "$SMOKE_HOME/smoke.pdf" ] || die "冒烟 PDF 为空"

    env -i PATH=/usr/bin:/bin HOME="$SMOKE_HOME" "$PY_BIN" "$STAGE/app/main.py" \
        --web --host 127.0.0.1 --port "$SMOKE_PORT" &
    WEB_PID=$!
    local ok=""
    for _ in $(seq 1 30); do
        if "$PY_BIN" -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:$SMOKE_PORT/', timeout=1).status==200 else 1)" 2>/dev/null; then
            ok=1; break
        fi
        sleep 0.5
    done
    kill "$WEB_PID" 2>/dev/null || true; WEB_PID=""
    [ -n "$ok" ] || die "Web 冒烟失败"
    echo "冒烟通过"
}

# ---- 打包 --------------------------------------------------------------------
do_pack() {  # 更新包：代码 + 数据库快照（一条日常同步通道；INCLUDE_DB=0 时仅代码）
    rm -f "$OUT"/cv-update-*.tar.gz "$OUT"/cv-app-update-*.tar.gz "$OUT"/cv-db-*.tar.gz
    log "生成 cv-update-$ARCH-$DATE.tar.gz（应用代码 + 数据库快照）"
    tar -C "$STAGE" -czf "$OUT/cv-update-$ARCH-$DATE.tar.gz" app
}

do_full() {  # 全量包（含环境层，首次部署）
    rm -f "$OUT"/cv-bundle-*.tar.gz
    log "生成 cv-bundle-$ARCH-$DATE.tar.gz"
    tar -C "$ROOT/.packaging" -czf "$OUT/cv-bundle-$ARCH-$DATE.tar.gz" cv-bundle
}

checksums() {
    ( cd "$OUT" && rm -f checksums.sha256 && sha256sum cv-*.tar.gz > checksums.sha256 )
}

usage() {
    cat <<'EOF'
用法：./packaging/build.sh [env|app|full]（默认 full）
  env   环境层：standalone Python + 锁定依赖（慢 ~1min；仅依赖/版本/架构变化时跑）
  app   应用层：代码 + 数据库快照 → cv-update 更新包（快 ~5s；环境层缺失自动补建）
  full  app + 全量包（发版/首次部署用；环境层已存在则复用）
EOF
}

CMD="${1:-full}"
case "$CMD" in
    env)
        do_env ;;
    app)
        [ -x "$PY_BIN" ] || { log "环境层缺失，自动补建"; do_env; }
        do_app; do_smoke; do_pack; checksums
        log "完成（app）"; ls -lh "$OUT" ;;
    full)
        [ -x "$PY_BIN" ] || { log "环境层缺失，自动补建"; do_env; }
        do_app; do_smoke; do_pack; do_full; checksums
        log "完成"; ls -lh "$OUT"
        cat <<EOF

目标机部署/更新：
  首次：   tar xf cv-bundle-$ARCH-$DATE.tar.gz && cd cv-bundle && sudo ./install-service.sh
  日常：   ./update.sh cv-update-$ARCH-$DATE.tar.gz && sudo systemctl restart cv-viewer
  （只更代码不碰库：./update.sh <包> app；只同步库：./update.sh <包> db）
EOF
        ;;
    -h|--help|help)
        usage ;;
    *)
        usage; exit 1 ;;
esac
