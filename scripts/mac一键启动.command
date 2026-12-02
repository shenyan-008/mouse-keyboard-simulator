#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_DIR"

if [ ! -d ".venv" ]; then
    echo ">>> 首次运行：正在创建 Python 虚拟环境 (.venv)..."
    python3 -m venv .venv
    .venv/bin/python -m pip install --upgrade pip setuptools wheel
    .venv/bin/python -m pip install -r requirements.txt
fi

echo ">>> 正在启动 自动模拟鼠标键盘程序..."
exec .venv/bin/python -X utf8 main.py --no-admin
