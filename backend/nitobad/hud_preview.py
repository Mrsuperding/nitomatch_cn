"""兼容层：`nitobad.hud_preview` 的代码现在在 `nitomatch.sports.badminton.hud_preview`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.hud_preview import (  # noqa: F401
    Analysis,
    COURT_WIDTH,
    Camera,
    Court,
    Detection,
    Hit,
    HudOptions,
    HudRenderer,
    MAX_W,
    NET_Y,
    OrderedDict,
    PlayerTrack,
    PoseDetector,
    Rally,
    TextRenderer,
    TrackerConfig,
    _cache,
    _frame_and_people,
    _lock,
    _scaled,
    _synthetic_people,
    _text,
    _texts,
    annotations,
    build,
    chosen_players,
    copy,
    cv2,
    initial_players,
    load_knowledge,
    np,
    player_colors,
    read_frame,
    render,
    shot_label,
    simulate,
    strings,
    threading,
)
