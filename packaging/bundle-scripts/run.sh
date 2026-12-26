#!/usr/bin/env bash
# cv-bundle 启动入口：用包内 standalone python 跑 main.py，参数全部透传。
# 例：./run.sh --web --edit --host 0.0.0.0   （查看器 8080 + 编辑器 5000）
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
exec "$DIR/python/bin/python3" "$DIR/app/main.py" "$@"
