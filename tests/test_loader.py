"""数据加载与真实数据一致性测试。

注意：测试不写临时目录（部分运行环境下临时目录不可写），
异常数据统一放在 tests/fixtures/ 下作为固定样例。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.io.loader import DataError, load_dataset

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_load_real_dataset() -> None:
    dataset = load_dataset(DATA_DIR)
    assert len(dataset.items) == 16
    assert len(dataset.mps) == 12
    assert dataset.logistics is not None
    assert dataset.logistics.dock_count == 2


def test_every_component_has_supplier() -> None:
    dataset = load_dataset(DATA_DIR)
    for item in dataset.component_items():
        assert item.item_id in dataset.suppliers


def test_low_level_code_of_m1_is_three() -> None:
    dataset = load_dataset(DATA_DIR)
    codes = dataset.bom_graph.low_level_codes()
    assert codes["R1"] == 0
    assert codes["A1"] == 1
    assert codes["W1"] == 2
    assert codes["Z1"] == 2
    assert codes["M1"] == 3


def test_mps_is_sorted_by_week() -> None:
    dataset = load_dataset(DATA_DIR)
    weeks = [record.week for record in dataset.mps]
    assert weeks == sorted(weeks)
    assert weeks[0] == 1


def test_missing_file_reports_path() -> None:
    missing = DATA_DIR / "_does_not_exist"
    with pytest.raises(DataError, match="数据文件不存在"):
        load_dataset(missing)


def test_bad_integer_reports_line() -> None:
    with pytest.raises(DataError, match="需要整数"):
        load_dataset(FIXTURES / "bad_int")
