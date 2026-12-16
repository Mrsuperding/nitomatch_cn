"""测试的公共设置。

这里还处理一个环境问题：某些工作区（例如豆包桌面端的工作区目录、被同步或过滤驱动
接管的目录）上**文件删除不生效**——`os.remove` 返回成功，文件却仍然存在，
`shutil.rmtree` 删完文件后 `os.rmdir` 报 WinError 145。这类环境里"目录已清空"的断言
无法验证，相关测试会被跳过并说明原因（CI 在 Linux 上照常执行）。

不要为了让测试变绿就删掉那些断言：它们验证的是"失败的上传、被取消的分析不会在磁盘上
留下半份结果"，在真实文件系统上是有意义的行为。
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

# tests import the backend package whatever the working directory
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def filesystem_deletes_files() -> bool:
    """这个文件系统上删掉的文件是不是真的消失了。"""
    folder = tempfile.mkdtemp(prefix="nitomatch-fs-")
    probe = Path(folder) / "probe.txt"
    try:
        probe.write_bytes(b"x")
        os.remove(probe)
        return not probe.exists()
    except OSError:
        return False
    finally:
        shutil.rmtree(folder, ignore_errors=True)


DELETES_WORK = filesystem_deletes_files()


def _asserts_about_deletion(body: str) -> bool:
    """这个测试函数里有没有"东西应该已经不在了"这类断言。

    只看会做断言的句子，避免误伤"文件应该还在"的检查：`iterdir()` 几乎总在检查目录
    内容，`not ....exists()` 是在检查某个路径已被删除。第二种写法也常出现在
    `wait_for(lambda: not ...exists())` 里——等待目录消失同样是删除能力的断言。
    """
    for line in body.splitlines():
        stripped = line.strip()
        waits_for_gone = "wait_for(" in stripped
        if not (stripped.startswith("assert") or waits_for_gone):
            continue
        if "iterdir()" in stripped:
            return True
        if ".exists()" in stripped and "not" in stripped:
            return True
        if ".exists() is False" in stripped:
            return True
    return False


def pytest_collection_modifyitems(config, items):
    if DELETES_WORK:
        return
    reason = (
        "此环境的文件系统不真正删除文件（os.remove 返回成功但文件仍在），"
        "'目录已清空'类断言无法验证；CI（Linux）上照常执行"
    )
    for item in items:
        function = getattr(item, "function", None)
        if function is None:
            continue
        try:
            text = Path(function.__code__.co_filename).read_text(encoding="utf-8", errors="ignore")
        except (OSError, AttributeError):
            continue
        start = text.find(f"def {function.__name__}(")
        if start < 0:
            continue
        end = text.find("\ndef ", start + 1)
        body = text[start : end if end > 0 else len(text)]
        if _asserts_about_deletion(body):
            item.add_marker(pytest.mark.skip(reason=reason))


@pytest.fixture
def deletes_work():
    """True when this filesystem really deletes files (see DELETES_WORK)."""
    return DELETES_WORK
