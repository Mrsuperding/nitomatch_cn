"""兼容层：`nitobad.cli` 的代码现在在 `nitomatch.sports.badminton.cli`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.cli import (  # noqa: F401
    CORNERS_HELP,
    COURT_WIDTH,
    Console,
    Court,
    NET_Y,
    Path,
    Progress,
    STAGES,
    Stop,
    analyse,
    annotations,
    argparse,
    asdict,
    ask_corners,
    collect,
    corner_window,
    court_lines,
    cv2,
    draw_court,
    main,
    np,
    parse_corners,
    parse_names,
    parse_score,
    parser,
    snapped,
    summary,
    sys,
    time,
)


if __name__ == "__main__":  # python -m nitobad.worker / python -m nitobad.cli
    import sys

    sys.exit(main())
