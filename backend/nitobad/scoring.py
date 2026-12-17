"""兼容层：`nitobad.scoring` 的代码现在在 `nitomatch.sports.badminton.scoring`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.scoring import (  # noqa: F401
    BEAM,
    Candidate,
    Decoded,
    NEG,
    PASS_P,
    START_P,
    SWAP_P,
    _align,
    _backtrack,
    _decode_sequence,
    _obs_cost,
    _pass_cost,
    _swaps,
    annotations,
    check_sequence,
    checkpoint,
    dataclass,
    decode,
    field,
    game_over,
    math,
    nlog,
    parse_scores,
    seq_step,
)
