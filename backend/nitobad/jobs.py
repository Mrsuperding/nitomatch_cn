"""兼容层：`nitobad.jobs` 的代码现在在 `nitomatch.core.jobs / nitomatch.sports.badminton.engine`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.core.jobs import (  # noqa: F401
    CORRECTABLE,
    CancelToken,
    Cancelled,
    JOBS_DIR,
    JobStore,
    Path,
    QUICK_WEIGHTS,
    REDRAW_WEIGHTS,
    STAGE_WEIGHTS,
    _register,
    _remove_tree,
    annotations,
    cancellable,
    cv2,
    deque,
    free_gpu,
    is_out_of_memory,
    json,
    memory_report,
    new_job,
    new_remote_job,
    probe,
    read_frame,
    said,
    shutil,
    threading,
    time,
    traceback,
    uuid,
    write_job,
)
from nitomatch.sports.badminton.engine import (  # noqa: F401
    Engine,
)
