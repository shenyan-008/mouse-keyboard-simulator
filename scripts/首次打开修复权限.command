#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
APP_PATH="$DIR/自动模拟鼠标键盘程序.app"

echo "=========================================="
echo " macOS 首次打开隔离标记解除与权限引导工具"
echo "=========================================="

if [ -d "$APP_PATH" ]; then
    xattr -cr "$APP_PATH"
    echo "✅ 已移除 Gatekeeper 下载隔离标记: $APP_PATH"
else
    echo "ℹ️ 当前目录未找到 自动模拟鼠标键盘程序.app，请将本脚本与 .app 放在同一文件夹下运行。"
fi

echo ""
echo "💡 接下来请在弹出的 系统设置 -> 隐私与安全性 中："
echo "   1. 打开 [辅助功能 (Accessibility)] 并勾选 自动模拟鼠标键盘程序"
echo "   2. 打开 [输入监控 (Input Monitoring)] 并勾选 自动模拟鼠标键盘程序"
open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility" || true
