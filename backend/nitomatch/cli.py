"""命令行入口：`python -m nitomatch.cli`，转到默认运动（`nitomatch.sports.DEFAULT`，羽毛球）的命令行。

    python -m nitomatch.cli                    asks for everything
    python -m nitomatch.cli match.mp4          asks for the rest
    python -m nitomatch.cli match.mp4 --mode doubles --corners "x,y;x,y;x,y;x,y" --yes

参数与流程见 `nitomatch/sports/badminton/cli.py`。`python -m nitobad.cli` 是同一个入口的旧名字。
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    from nitomatch.sports import DEFAULT, package

    return package(DEFAULT).cli_module().main(argv)


if __name__ == "__main__":
    sys.exit(main())
