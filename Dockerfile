# NitoMatch 单镜像：API 同时提供构建好的网页，端口 8000。
#   docker compose --profile nvidia up -d --build   （NVIDIA 显卡）
#   docker compose --profile rocm   up -d --build   （AMD 显卡）
#   docker compose --profile cpu    up -d --build   （仅 CPU）
#
# PyTorch 的轮子自带显卡库（CUDA 或 ROCm）：宿主机只需要驱动
# （Linux 上 NVIDIA 还需 NVIDIA Container Toolkit；Windows 的 Docker Desktop 内置；
#  AMD 只需 amdgpu 驱动，以设备方式直通，不需要 toolkit）。
#
# 镜像以非 root 用户（UID 10001）运行：容器被攻破时不该带 root 权限。

FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
# 与 scripts/install_torch.py 的 CUDA 与版本保持一致（见该文件的 CUDA / TORCH_VERSION）
ARG TORCH_INDEX=https://download.pytorch.org/whl/cu128
ARG TORCH_VERSION=2.11.0
ARG TORCHVISION_VERSION=0.26.0
ARG APP_UID=10001
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    NITOMATCH_DATA_DIR=/app/data \
    NITOMATCH_MODELS_DIR=/app/backend/models
# OpenCV 轮子里的 FFmpeg 自带 OpenSSL，会去 Debian 不放证书的地方找可信证书链：
# 不设这个变量，通过链接外借的 https 视频会失败。
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates ffmpeg libglib2.0-0 libgomp1 fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid ${APP_UID} nitomatch \
    && useradd --uid ${APP_UID} --gid nitomatch --create-home --shell /usr/sbin/nologin nitomatch

WORKDIR /app
RUN pip install "torch==${TORCH_VERSION}" "torchvision==${TORCHVISION_VERSION}" --index-url ${TORCH_INDEX}
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt
COPY --chown=nitomatch:nitomatch backend/nitobad backend/nitobad
COPY --chown=nitomatch:nitomatch backend/nitomatch backend/nitomatch
COPY --chown=nitomatch:nitomatch knowledge knowledge
COPY --chown=nitomatch:nitomatch scripts/download_models.py scripts/download_models.py
COPY --chown=nitomatch:nitomatch --from=web /web/dist frontend/dist
# 两个卷的挂载点在切用户之前建好并交出属主：之后新建的卷会继承这里的权限
RUN mkdir -p /app/data /app/backend/models && chown -R nitomatch:nitomatch /app/data /app/backend/models

USER nitomatch

EXPOSE 8000
VOLUME ["/app/data", "/app/backend/models"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"
# 权重在首次启动时下载到 models 卷（之后保留）
CMD ["sh", "-c", "python scripts/download_models.py --optional && cd backend && exec uvicorn nitomatch.core.api:app --host 0.0.0.0 --port 8000"]
