#!/usr/bin/env bash
# 把 CV Viewer 注册为 systemd 服务（崩溃保活 + 开机自启）。
# 用法（在包目录内执行）：
#   sudo ./install-service.sh            安装并立即启动
#   sudo ./install-service.sh uninstall  停止并卸载
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
UNIT=cv-viewer
UNIT_FILE="/etc/systemd/system/$UNIT.service"

[ "$(id -u)" = "0" ] || { echo "需要 root：sudo $0 $*" >&2; exit 1; }
command -v systemctl >/dev/null || { echo "目标系统无 systemd，请改用 Supervisor 等方案" >&2; exit 1; }

if [ "${1:-}" = "uninstall" ]; then
    systemctl disable --now "$UNIT" 2>/dev/null || true
    rm -f "$UNIT_FILE"
    systemctl daemon-reload
    echo "已卸载 $UNIT 服务"
    exit 0
fi

sed "s|__BUNDLE_DIR__|$DIR|g" "$DIR/cv-viewer.service" > "$UNIT_FILE"
systemctl daemon-reload
systemctl enable --now "$UNIT"
systemctl --no-pager status "$UNIT" || true
cat <<EOF

完成。常用命令：
  systemctl status $UNIT        查看状态
  journalctl -u $UNIT -f        跟踪日志
  sudo systemctl restart $UNIT  重启（日常 update.sh 更新代码后用）
  sudo ./install-service.sh uninstall  卸载
EOF
