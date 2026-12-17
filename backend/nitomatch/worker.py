"""远程 worker 的入口：`python -m nitomatch.worker --server ... --token ...`。

转到默认运动（`nitomatch.sports.DEFAULT`，羽毛球）的 worker，协议与参数见
`nitomatch/sports/badminton/worker.py`。`python -m nitobad.worker` 是同一个入口的旧名字。
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    from nitomatch.sports import DEFAULT, package

    return package(DEFAULT).worker_module().main(argv)


if __name__ == "__main__":
    sys.exit(main())
