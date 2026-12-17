"""兼容层：`nitobad.worker` 的代码现在在 `nitomatch.sports.badminton.worker`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.worker import (  # noqa: F401
    CHUNK,
    Callable,
    CancelToken,
    Cancelled,
    Gone,
    LOCAL_HOSTS,
    OUTPUTS,
    Path,
    REPORT_MAX_S,
    REPORT_MIN_S,
    Reporter,
    SPORTS,
    Server,
    Stop,
    _interrupt,
    analyse,
    annotations,
    argparse,
    cancellable,
    is_own_trouble,
    json,
    log,
    main,
    os,
    parser,
    ready,
    shutil,
    signal,
    sports_of,
    summary,
    sys,
    tempfile,
    threading,
    time,
    urljoin,
    urllib,
    urlsplit,
    work,
)


if __name__ == "__main__":  # python -m nitobad.worker / python -m nitobad.cli
    import sys

    sys.exit(main())
