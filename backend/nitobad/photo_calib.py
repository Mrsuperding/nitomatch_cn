"""兼容层：`nitobad.photo_calib` 的代码现在在 `nitomatch.sports.badminton.photo_calib`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.photo_calib import (  # noqa: F401
    COURT_CORNERS,
    Court,
    FALLBACK_IMGSZ,
    LINE_ID,
    MAX_SIDE,
    N_LINES,
    OFF_PTS,
    ON_PTS,
    PoseDetector,
    TrackerConfig,
    _candidates,
    _intersect,
    _line_points,
    _lines,
    _order,
    _polish,
    _refine,
    _sample,
    _sane,
    _shrink,
    _soft_mask,
    _support,
    annotations,
    compare,
    contrast,
    court_lines,
    cv2,
    detect_corners,
    foot_point,
    initial_players,
    itertools,
    line_mask,
    np,
    players_on_court,
    settings,
    tracked_side,
    unclear_pick,
)
