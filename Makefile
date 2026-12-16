# NitoMatch 的常用命令。
#
# Linux / macOS（以及装了 make 的 Windows，例如 `winget install ezwinports.make`）：
#   make help        看所有目标
# Windows 没有 make 时，每个目标下面都写了等价的 PowerShell 命令；
# start.ps1 / setup.ps1 等脚本仍然是 Windows 上的推荐入口。
#
# Python 用 backend/.venv 里的解释器，装了就能直接用；没有就用 PATH 上的 python。

PY := $(shell if [ -x backend/.venv/bin/python ]; then echo backend/.venv/bin/python; \
	elif [ -x backend/.venv/Scripts/python.exe ]; then echo backend/.venv/Scripts/python.exe; \
	else echo python; fi)
NPM := npm
ROOT := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

.DEFAULT_GOAL := help

help:  ## 列出所有目标
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

setup:  ## 安装依赖（Python 环境 + PyTorch + 前端）
	cd $(ROOT) && (test -f setup.sh && bash setup.sh || echo "Windows 上请用 .\\setup.ps1")

dev:  ## 同时起后端与 Vite 开发服务器
	cd $(ROOT) && (test -f start-dev.sh && bash start-dev.sh || echo "Windows 上请用 .\\start-dev.ps1")

start:  ## 起应用（8000 端口，界面与接口同一个地址）
	cd $(ROOT) && (test -f start.sh && bash start.sh || echo "Windows 上请用 .\\start.ps1")

build:  ## 构建前端（vue-tsc 类型检查 + vite build）
	cd $(ROOT)frontend && $(NPM) run build

test:  ## 后端测试（不需要显卡与模型）
	cd $(ROOT)backend && $(PY) -m pytest -q tests

lint:  ## ruff 检查与格式校验
	cd $(ROOT) && $(PY) -m ruff check . && $(PY) -m ruff format --check .

format:  ## 自动修格式（ruff + prettier）
	cd $(ROOT) && $(PY) -m ruff format . && $(PY) -m ruff check --fix .
	cd $(ROOT)frontend && $(NPM) run format

typecheck:  ## 类型检查：mypy（后端，暂不阻塞，与 CI 一致）与 vue-tsc（前端）
	@# mypy 现有代码的类型标注还不完整（见 ci.yml 的说明），先报告不拦截；
	@# 等后端拆分完成、类型化模型落地后再改为阻塞（届时同步改 ci.yml）。
	cd $(ROOT) && $(PY) -m mypy backend/nitobad backend/nitomatch || echo "（mypy 有告警，暂不阻塞；见 docs/development.md）"
	cd $(ROOT)frontend && npx vue-tsc --noEmit

i18n:  ## 界面文案三语一致性
	cd $(ROOT)frontend && $(NPM) run i18n:check

version:  ## 版本号一致性（package.json / version.py / pyproject.toml）
	cd $(ROOT) && $(PY) scripts/check_version.py

check: lint typecheck test i18n version  ## 提交前跑这一串（CI 也跑同样的）
	@echo "全部通过。"

models:  ## 下载模型权重（TrackNetV3 等）
	cd $(ROOT) && $(PY) scripts/download_models.py

analyse:  ## 演示：命令行分析一个视频（make analyse VIDEO=path/to.mp4）
	cd $(ROOT) && (test -f analyse.sh && bash analyse.sh "$(VIDEO)" || echo "Windows 上请用 .\\analyse.ps1")

clean:  ## 清掉缓存（不动 data/ 与模型）
	find $(ROOT) -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf $(ROOT).ruff_cache $(ROOT).mypy_cache $(ROOT)frontend/dist

.PHONY: help setup dev start build test lint format typecheck i18n version check models analyse clean
