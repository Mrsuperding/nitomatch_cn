"""项目版本的唯一来源。

后端（FastAPI 的 `version=`、`match.json` 的 `generator.version`）和前端共用
`frontend/package.json` 里的 `version`：只有一个地方要改，见 docs/development.md 的发布流程。
读不到时回退到下面的常量，保证在后端被单独拷走的场景（例如只挂载 backend 的镜像）也能启动。
"""

from __future__ import annotations

import json
from pathlib import Path

# 与 frontend/package.json 的 version 保持一致；由 scripts/check_version.py 校验
FALLBACK = "0.1.0-beta"

# backend/nitomatch/core/version.py -> 仓库根目录下的 frontend/package.json
_PACKAGE_JSON = Path(__file__).resolve().parents[3] / "frontend" / "package.json"


def _read_version() -> str:
    try:
        data = json.loads(_PACKAGE_JSON.read_text(encoding="utf-8"))
        version = data.get("version")
        return version if isinstance(version, str) and version else FALLBACK
    except (OSError, ValueError):
        return FALLBACK


VERSION = _read_version()

__all__ = ["VERSION", "FALLBACK"]
