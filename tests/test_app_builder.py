"""界面参数转换（builder）测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.app.builder import UserInputs, apply_user_inputs
from src.domain.models import LotRule
from src.io.loader import load_dataset

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATA_DIR)


def test_dock_count_override(dataset) -> None:
    changed = apply_user_inputs(dataset, UserInputs(dock_count=3))
    assert changed.logistics.dock_count == 3
    assert dataset.logistics.dock_count == 2, "原数据集不应被修改"


def test_buffer_reduces_ship_lead_time(dataset) -> None:
    changed = apply_user_inputs(dataset, UserInputs(buffer_weeks=1))
    for item_id, supplier in changed.suppliers.items():
        original = dataset.suppliers[item_id]
        assert supplier.ship_lead_time_weeks == max(1, original.ship_lead_time_weeks - 1)


def test_demand_scale(dataset) -> None:
    changed = apply_user_inputs(dataset, UserInputs(demand_scale=1.5))
    for original, updated in zip(dataset.mps, changed.mps):
        assert updated.quantity == max(1, round(original.quantity * 1.5))


def test_safety_stock_scale(dataset) -> None:
    changed = apply_user_inputs(dataset, UserInputs(safety_scale=2.0))
    for item_id, item in dataset.items.items():
        assert changed.items[item_id].safety_stock == round(item.safety_stock * 2.0)


def test_lfl_converts_all_foq_items(dataset) -> None:
    changed = apply_user_inputs(dataset, UserInputs(lot_rule="LFL"))
    for item in changed.items.values():
        assert item.lot_rule is not LotRule.FOQ


def test_foq_scale_applies_to_foq_items(dataset) -> None:
    changed = apply_user_inputs(dataset, UserInputs(lot_rule="FOQ", lot_scale=2.0))
    for item_id, item in dataset.items.items():
        updated = changed.items[item_id]
        if item.lot_rule is LotRule.FOQ:
            assert updated.lot_size == max(1, round(item.lot_size * 2.0))


def test_inputs_do_not_mutate_original(dataset) -> None:
    before = (
        dataset.logistics.dock_count,
        dataset.mps[0].quantity,
        dataset.items["R1"].safety_stock,
    )
    apply_user_inputs(
        dataset,
        UserInputs(dock_count=4, demand_scale=0.5, safety_scale=0.0),
    )
    after = (
        dataset.logistics.dock_count,
        dataset.mps[0].quantity,
        dataset.items["R1"].safety_stock,
    )
    assert before == after
