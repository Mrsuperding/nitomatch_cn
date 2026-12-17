"""版本号一致性检查：前端 package.json、后端 version.py、pyproject.toml 必须说同一个版本；
scripts/install_torch.py 与 Dockerfile 里的 torch 版本也必须一致。

三处写法不同是正常的——`0.1.0-beta`（npm 与 version.py）与 `0.1.0b0`（PEP 440，
setuptools 要求）——所以这里比较的是"语义版本"，只做规整化后比较。

用法：python scripts/check_version.py
退出码：0 一致，1 不一致。
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_JSON = ROOT / "frontend" / "package.json"
PYPROJECT = ROOT / "pyproject.toml"
VERSION_PY = ROOT / "backend" / "nitomatch" / "core" / "version.py"
INSTALL_TORCH = ROOT / "scripts" / "install_torch.py"
DOCKERFILE = ROOT / "Dockerfile"


def normalise(text: str) -> str:
    """`0.1.0-beta` / `0.1.0b0` / `v0.1.0-beta` → `0.1.0b0`（可比较的形式）。"""
    value = text.strip().lstrip("vV").replace("-", "").replace(".", "")
    value = value.replace("beta", "b").replace("alpha", "a").replace("rc", "rc")
    # `0.1.0b0` 与 `0.1.0b`（缺省序号）视为同一个
    match = re.fullmatch(r"(\d+)([ab])(\d*)", value)
    if match:
        return match.group(1) + match.group(2) + (match.group(3) or "0")
    return value


def read_package_version() -> str:
    return json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))["version"]


def read_fallback() -> str:
    text = VERSION_PY.read_text(encoding="utf-8")
    match = re.search(r'^FALLBACK\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("version.py 里找不到 FALLBACK 常量")
    return match.group(1)


def read_pyproject_version() -> str:
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    return data["project"]["version"]


def read_torch_versions() -> dict[str, str]:
    """torch 版本号：install_torch.py（唯一来源）与 Dockerfile（构建参数）。"""
    versions: dict[str, str] = {}
    text = INSTALL_TORCH.read_text(encoding="utf-8")
    match = re.search(r'^TORCH_VERSION = "([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("install_torch.py 里找不到 TORCH_VERSION 常量")
    versions["scripts/install_torch.py"] = match.group(1)
    text = DOCKERFILE.read_text(encoding="utf-8")
    match = re.search(r"^ARG TORCH_VERSION=(\S+)", text, re.MULTILINE)
    if not match:
        raise SystemExit("Dockerfile 里找不到 ARG TORCH_VERSION")
    versions["Dockerfile"] = match.group(1)
    return versions


def main() -> int:
    failed = False
    versions = {
        "frontend/package.json": read_package_version(),
        "backend/nitomatch/core/version.py": read_fallback(),
        "pyproject.toml": read_pyproject_version(),
    }
    seen = {normalise(value) for value in versions.values()}
    if len(seen) > 1:
        failed = True
        print("版本号不一致：", file=sys.stderr)
        for path, value in versions.items():
            print(f"  {path:32s} {value}", file=sys.stderr)
        print("发布时请一起改（见 docs/development.md 的发布流程）。", file=sys.stderr)
    else:
        print("版本号一致：" + " / ".join(f"{path} {value}" for path, value in versions.items()))

    torch_versions = read_torch_versions()
    torch_seen = set(torch_versions.values())
    if len(torch_seen) > 1:
        failed = True
        print("torch 版本不一致：", file=sys.stderr)
        for path, value in torch_versions.items():
            print(f"  {path:32s} {value}", file=sys.stderr)
        print("升级 torch 时请同时改 scripts/install_torch.py 与 Dockerfile。", file=sys.stderr)
    else:
        print("torch 版本一致：" + " / ".join(f"{path} {value}" for path, value in torch_versions.items()))

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
