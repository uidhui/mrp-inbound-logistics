"""启动 Streamlit 交互界面。

用法：
    python run_app.py

说明：
Streamlit 首次运行会在用户主目录（%USERPROFILE%）下写 credentials.toml。
个别 Windows 环境会拒绝该写入，导致启动失败。这里把 USERPROFILE / HOME
临时指向项目目录，让 Streamlit 的用户级配置落在项目内的 .streamlit/ 下，
从而绕开权限问题；不影响系统其他程序。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parent
    env = os.environ.copy()
    env["USERPROFILE"] = str(root)
    env["HOME"] = str(root)
    subprocess.run(
        [sys.executable, "-m", "streamlit", "run", str(root / "app.py")],
        cwd=root,
        env=env,
        check=False,
    )


if __name__ == "__main__":
    main()
