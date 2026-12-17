"""兼容层：`nitobad.trajectory` 的代码现在在 `nitomatch.sports.badminton.trajectory`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.trajectory import (  # noqa: F401
    CONTACT_Z,
    COURT_LENGTH,
    COURT_WIDTH,
    Camera,
    DRAG_L,
    Flight,
    FlightFitter,
    G,
    MAX_V0,
    NET_Y,
    PX_SIGMA,
    ROBUST_C,
    SUB,
    _EPS,
    _GVEC,
    _HI,
    _LO,
    _batched_lm,
    annotations,
    checkpoint,
    dataclass,
    field,
    net_height,
    np,
    simulate,
)
