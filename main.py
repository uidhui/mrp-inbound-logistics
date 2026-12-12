"""项目入口。

直接运行本文件等价于 `python -m src.cli --all`，一键完成：
MRP 计算 -> 入厂物流仿真 -> KPI -> 情景对比 -> 图表输出。
"""

from __future__ import annotations

from src.cli import main as cli_main


def main() -> None:
    cli_main(["--all"])


if __name__ == "__main__":
    main()
