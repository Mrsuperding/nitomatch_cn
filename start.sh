#!/usr/bin/env bash
# NitoMatch on Linux / macOS: build the web interface if needed, then serve the app and the
# API on port 8000 for this computer and for an iPhone on the same Wi-Fi / hotspot.
#
# 项目根目录有 .env（参考 .env.example）时，其中的变量会传给分析服务。
set -euo pipefail
cd "$(dirname "$0")"

if [ -f .env ]; then
  # 只导出 KEY=VALUE 形式的行，跳过注释与空行；不覆盖已经设好的变量
  while IFS='=' read -r key value; do
    case "$key" in
      ''|'#'*) continue ;;
    esac
    key="$(echo "$key" | tr -d '[:space:]')"
    case "$key" in
      *[!A-Za-z0-9_]*) continue ;;
    esac
    value="${value%\"}"; value="${value#\"}"
    if [ -z "${!key:-}" ]; then export "$key=$value"; fi
  done < .env
  echo "已读取 .env"
fi

if [ ! -f frontend/dist/index.html ]; then
  echo "构建网页……"
  (cd frontend && npm run build)
fi

echo "NitoMatch: http://localhost:8000 （手机上的地址见设置页）"
cd backend
exec .venv/bin/python -m uvicorn nitomatch.core.api:app --host 0.0.0.0 --port 8000
