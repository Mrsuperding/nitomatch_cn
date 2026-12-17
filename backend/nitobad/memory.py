"""兼容层：`nitobad.memory` 的代码现在在 `nitomatch.core.memory`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.core.memory import (  # noqa: F401
    GB,
    LOW_COMMIT_GB,
    LOW_DISK_GB,
    Path,
    _torch,
    annotations,
    commit_free_gb,
    ctypes,
    device,
    free_gpu,
    gc,
    is_out_of_memory,
    memory_report,
    os,
    shutil,
    sys,
    system_drive,
)
