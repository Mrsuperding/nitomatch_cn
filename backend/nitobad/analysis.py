"""兼容层：`nitobad.analysis` 的代码现在在 `nitomatch.sports.badminton.analysis`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.analysis import (  # noqa: F401
    Analysis,
    BACK_DEPTH,
    COURT_LENGTH,
    COURT_WIDTH,
    Court,
    FRONT_DEPTH,
    HEAT_CELL,
    HEAT_X0,
    HEAT_X1,
    HEAT_Y0,
    HEAT_Y1,
    INTENSITY_FULL_SPEED,
    NET_Y,
    PlayerTrack,
    REST_SPEED,
    SPRINT_SPEED,
    _mode_filter,
    annotations,
    clamp_speed,
    clean_trajectory,
    dataclass,
    field,
    fill_gaps,
    grey_closing,
    ground_contact,
    median_filter,
    np,
    reject_outliers,
    savgol_filter,
    smooth,
    stabilize,
)
