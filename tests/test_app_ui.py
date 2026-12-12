"""Streamlit 界面测试（使用官方 AppTest）。

验证：页面能加载、无异常；点击「开始仿真」后完整流程能跑通。

注意：AppTest 需要可写的系统临时目录。某些受限运行环境（例如本机
沙箱）无法创建临时目录，此时整组测试自动跳过；在 PyCharm 的普通终端
里运行则会正常执行。
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

APP_FILE = Path(__file__).resolve().parent.parent / "app.py"


def _temp_dir_writable() -> bool:
    try:
        directory = tempfile.mkdtemp()
    except Exception:  # noqa: BLE001 - 任何原因导致不可写都跳过
        return False
    try:
        os.rmdir(directory)
    except OSError:
        # 创建得出但删不掉，同样说明这个环境不适合跑 AppTest。
        return False
    return True


pytestmark = pytest.mark.skipif(
    not _temp_dir_writable(),
    reason="当前运行环境的系统临时目录不可写，跳过 Streamlit AppTest",
)


def _make_app_test():
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(str(APP_FILE), default_timeout=180)


def test_app_loads_without_exception() -> None:
    at = _make_app_test()
    at.run(timeout=60)
    assert not at.exception


def test_app_sidebar_has_controls() -> None:
    at = _make_app_test()
    at.run(timeout=60)
    assert len(at.slider) >= 4
    assert len(at.button) >= 1


def test_app_runs_after_click() -> None:
    at = _make_app_test()
    at.run(timeout=60)
    at.button[0].click().run(timeout=180)
    assert not at.exception
