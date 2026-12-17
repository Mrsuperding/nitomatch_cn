"""兼容层：`nitobad.takes` 的代码现在在 `nitomatch.sports.badminton.takes`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.takes import (  # noqa: F401
    BLUR,
    COURT_LENGTH,
    COURT_WIDTH,
    CUT_DIFF,
    CUT_IOU,
    CUT_RATIO,
    L_ANK,
    L_SHO,
    MIN_AIR_S,
    ON_AIR_SIM,
    PAD_S,
    Path,
    R_ANK,
    R_SHO,
    SCAN_VERSION,
    SHIFT_SLACK,
    SHORT_OFF_S,
    STATURE_GAP,
    STATURE_MARGIN,
    THUMB,
    Takes,
    _iou,
    _likeness,
    _on_court,
    _overlaps,
    _runs,
    _stature,
    _structure,
    _structure_grid,
    _templates,
    _thumb,
    annotations,
    checkpoint,
    cv2,
    dataclass,
    field,
    find_takes,
    np,
    scan,
)
