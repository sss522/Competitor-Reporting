#!/bin/bash

# 设置环境变量
export PIP_INDEX_URL="https://mirrors.cernet.edu.cn/pypi/web/simple"
export UV_DEFAULT_INDEX="$PIP_INDEX_URL"
export UV_PYTHON_INSTALL_DIR="./.python"

# 检查 .venv 文件夹是否存在
if [ ! -d "./.venv" ]; then
    # Mac 上通常使用 python3 创建虚拟环境
    python3 -m venv .venv
    # 安装 uv
    ./.venv/bin/pip install uv
fi

# 执行 uv 同步和运行 main.py
./.venv/bin/uv sync --no-dev
./.venv/bin/python main.py