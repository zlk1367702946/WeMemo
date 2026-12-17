#!/bin/bash
# WeMemo（微信年度报告）macOS 双击启动器
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

PYTHON_BIN=""
if [ -x "$DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  echo "首次启动：正在创建本地 Python 虚拟环境 (.venv)..."
  python3 -m venv "$DIR/.venv"
  PYTHON_BIN="$DIR/.venv/bin/python"
  if [ -f "$DIR/requirements.txt" ]; then
    "$PYTHON_BIN" -m pip install -q -r "$DIR/requirements.txt" || true
  fi
else
  echo "未检测到 python3，请先通过 Homebrew (brew install python) 或 python.org 安装 Python 3。"
  read -r -p "按回车键退出..."
  exit 1
fi

echo "正在启动 WeMemo · 微信年度报告..."
exec "$PYTHON_BIN" "$DIR/wechat_insight_cli.py" ui
