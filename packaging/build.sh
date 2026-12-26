#!/usr/bin/env bash
# 构建自包含部署包：standalone Python（Astral python-build-standalone）+ 锁定依赖 + 应用代码。
# 产物（.packaging/out/）：
#   cv-bundle-<arch>-<日期>.tar.gz      全量包，首次部署用（目标机零依赖，解压即跑）
#   cv-app-update-<arch>-<日期>.tar.gz  仅应用代码，日常更新用（目标机 ./update.sh 应用）
#
# 环境变量（都有默认值，直接 ./packaging/build.sh 即可）：
#   ARCH=x86_64|aarch64     目标架构（默认取本机；跨架构必须配 PBS_TARBALL）
#   PYVER=3.13              standalone Python 版本
#   PIP_INDEX=<url>         依赖安装的 PyPI 源（默认清华镜像）
#   PBS_TARBALL=<path>      本地预下载的 install_only tar 包（设置后离线构建、跳过下载；
#                           跨架构时用它指定目标架构的包，如 cpython-3.13.x+<日期>-aarch64-unknown-linux-gnu-install_only.tar.gz
#                           下载地址： https://github.com/astral-sh/python-build-standalone/releases）
#   UV_PYTHON_INSTALL_MIRROR=<url>  PBS 下载镜像（GitHub 慢/不通时设）
#   INCLUDE_DB=0|1          是否把真实 cv_data/resume.db 打进全量包（默认 1）
set -euo pipefail

ARCH="${ARCH:-x86_64}"
PYVER="${PYVER:-3.13}"
PIP_INDEX="${PIP_INDEX:-https://pypi.tuna.tsinghua.edu.cn/simple}"
PBS_TARBALL="${PBS_TARBALL:-}"
INCLUDE_DB="${INCLUDE_DB:-1}"
[ -n "${UV_PYTHON_INSTALL_MIRROR:-}" ] && export UV_PYTHON_INSTALL_MIRROR

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STAGE="$ROOT/.packaging/cv-bundle"
OUT="$ROOT/.packaging/out"
REQS="$ROOT/.packaging/requirements.txt"
DATE="$(date +%Y%m%d)"
PY_BIN="$STAGE/python/bin/python3"
SMOKE_PORT=18099

log() { printf '\n==> %s\n' "$*"; }
die() { echo "Error: $*" >&2; exit 1; }

command -v uv >/dev/null || die "需要 uv（https://docs.astral.sh/uv/）"
HOST_ARCH="$(uname -m)"

# ---- 1. standalone python -------------------------------------------------
log "准备 standalone Python $PYVER（目标架构 $ARCH）"
rm -rf "$STAGE" "$OUT"
mkdir -p "$STAGE/python" "$STAGE/app/docs" "$STAGE/app/cv_data" "$OUT"

if [ -n "$PBS_TARBALL" ]; then
    [ -f "$PBS_TARBALL" ] || die "PBS_TARBALL 不存在: $PBS_TARBALL"
    log "解包本地 PBS: $PBS_TARBALL"
    tar -xzf "$PBS_TARBALL" -C "$STAGE"   # install_only 包解出 python/ 目录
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

# ---- 2. 依赖（uv.lock 锁定，装进 standalone python 的 site-packages）------
# 不建 venv：venv 的 pyvenv.cfg 里 home= 是绝对路径，包挪位置后会断。
log "按 uv.lock 导出运行时依赖"
uv export --no-dev --no-emit-project > "$REQS"
log "安装依赖（index: $PIP_INDEX）"
uv pip install --python "$PY_BIN" --system -r "$REQS" --index-url "$PIP_INDEX"

# ---- 3. 应用代码 ----------------------------------------------------------
log "拷贝应用代码"
cp main.py "$STAGE/app/"
cp -r cv_app "$STAGE/app/"
cp docs/ai-screening-guide.md docs/variant-workflow.md "$STAGE/app/docs/"
[ "$INCLUDE_DB" = "1" ] && cp cv_data/resume.db "$STAGE/app/cv_data/"
find "$STAGE/app" -name __pycache__ -type d -exec rm -rf {} +
cp packaging/bundle-scripts/run.sh packaging/bundle-scripts/update.sh packaging/bundle-scripts/install-service.sh "$STAGE/"
cp packaging/cv-viewer.service "$STAGE/"
chmod +x "$STAGE/run.sh" "$STAGE/update.sh" "$STAGE/install-service.sh"

# ---- 4. 冒烟（env -i 干净环境，证明包不依赖外部 env / 本机 python）--------
log "冒烟验证（干净环境导出 PDF + 起 Web）"
SMOKE_HOME="$(mktemp -d)"
trap 'rm -rf "$SMOKE_HOME"; kill "$WEB_PID" 2>/dev/null || true' EXIT
env -i PATH=/usr/bin:/bin HOME="$SMOKE_HOME" "$STAGE/run.sh" --pdf "$SMOKE_HOME/smoke.pdf"
[ -s "$SMOKE_HOME/smoke.pdf" ] || die "冒烟 PDF 为空"

env -i PATH=/usr/bin:/bin HOME="$SMOKE_HOME" "$PY_BIN" "$STAGE/app/main.py" \
    --web --host 127.0.0.1 --port "$SMOKE_PORT" &
WEB_PID=$!
SMOKE_OK=""
for _ in $(seq 1 30); do
    if "$PY_BIN" -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:$SMOKE_PORT/', timeout=1).status==200 else 1)" 2>/dev/null; then
        SMOKE_OK=1; break
    fi
    sleep 0.5
done
kill "$WEB_PID" 2>/dev/null || true; WEB_PID=""
[ -n "$SMOKE_OK" ] || die "Web 冒烟失败"
echo "冒烟通过"

# ---- 5. 打包 --------------------------------------------------------------
BUNDLE="cv-bundle-$ARCH-$DATE.tar.gz"
UPDATE="cv-app-update-$ARCH-$DATE.tar.gz"
log "生成 $BUNDLE"
tar -C "$ROOT/.packaging" -czf "$OUT/$BUNDLE" cv-bundle
log "生成 $UPDATE（仅 app/ 代码，不含 cv_data）"
tar -C "$STAGE" -czf "$OUT/$UPDATE" --exclude='app/cv_data' app
( cd "$OUT" && sha256sum "$BUNDLE" "$UPDATE" > checksums.sha256 )

log "完成，产物在 $OUT/"
ls -lh "$OUT"
echo
echo "目标机部署："
echo "  tar xf $BUNDLE && cd cv-bundle && ./run.sh --web --edit --host 0.0.0.0"
echo "日常更新（只需传 ~1MB 更新包）："
echo "  ./update.sh $UPDATE && sudo systemctl restart cv-viewer"
