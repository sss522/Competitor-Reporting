$env:PIP_INDEX_URL = 'https://mirrors.cernet.edu.cn/pypi/web/simple'
$env:UV_DEFAULT_INDEX = $env:PIP_INDEX_URL
$env:UV_PYTHON_INSTALL_DIR = '.\.python'
if (-not(Test-Path -Path '.\.venv' -PathType Container)) {
	python -m venv .venv
	.\.venv\Scripts\pip install uv
}
.\.venv\Scripts\uv sync --no-dev
.\.venv\Scripts\python main.py