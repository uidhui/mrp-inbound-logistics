"""MRP 引擎测试。

其中 test_mini_case_* 对应 docs/mrp_validation.md 的手算对照表：
手算结果与程序输出必须逐期一致。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.domain.models import BomLink, Item, ItemType, LotRule, MpsRecord
from src.io.loader import Dataset, load_dataset
from src.mrp.engine import run_mrp
from src.mrp.lot_sizing import LotSizingError, apply_lot_rule

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def make_item(
    item_id: str,
    item_type: ItemType,
    lead_time_weeks: int,
    lot_rule: LotRule = LotRule.LFL,
    lot_size: int = 0,
    safety_stock: int = 0,
    initial_inventory: int = 0,
) -> Item:
    return Item(
        item_id=item_id,
        name=item_id,
        item_type=item_type,
        uom="件",
        lead_time_weeks=lead_time_weeks,
        lot_rule=lot_rule,
        lot_size=lot_size,
        safety_stock=safety_stock,
        initial_inventory=initial_inventory,
    )


def make_mini_dataset() -> Dataset:
    """与 docs/mrp_validation.md 完全一致的小算例。"""
    items = {
        "R1": make_item("R1", ItemType.FINISHED_GOOD, lead_time_weeks=1),
        "A1": make_item("A1", ItemType.SUBASSEMBLY, lead_time_weeks=1),
        "M1": make_item(
            "M1",
            ItemType.COMPONENT,
            lead_time_weeks=2,
            lot_rule=LotRule.FOQ,
            lot_size=100,
            initial_inventory=50,
        ),
    }
    bom = [
        BomLink("R1", "A1", 1),
        BomLink("A1", "M1", 2),
    ]
    mps = [MpsRecord(week=2, item_id="R1", quantity=100), MpsRecord(week=4, item_id="R1", quantity=80)]
    return Dataset(items=items, bom=bom, mps=mps)


def _values(result, item_id: str, field_name: str) -> list[int]:
    return [getattr(line, field_name) for line in result.lines_for(item_id)]


# ----------------------------------------------------------------------
# 手算对照（docs/mrp_validation.md）
# ----------------------------------------------------------------------
def test_mini_case_r1_matches_hand_calculation() -> None:
    result = run_mrp(make_mini_dataset(), horizon=4)
    assert _values(result, "R1", "gross_requirement") == [0, 100, 0, 80]
    assert _values(result, "R1", "net_requirement") == [0, 100, 0, 80]
    assert _values(result, "R1", "planned_receipt") == [0, 100, 0, 80]
    assert _values(result, "R1", "projected_available") == [0, 0, 0, 0]


def test_mini_case_a1_matches_hand_calculation() -> None:
    result = run_mrp(make_mini_dataset(), horizon=4)
    assert _values(result, "A1", "gross_requirement") == [100, 0, 80, 0]
    assert _values(result, "A1", "net_requirement") == [100, 0, 80, 0]
    assert _values(result, "A1", "planned_receipt") == [100, 0, 80, 0]


def test_mini_case_m1_matches_hand_calculation() -> None:
    result = run_mrp(make_mini_dataset(), horizon=4)
    # 期初库存 50，第 2 期需求 160，净需求 110，FOQ 100 取整为 200。
    assert _values(result, "M1", "gross_requirement") == [0, 160, 0, 0]
    assert _values(result, "M1", "net_requirement") == [0, 110, 0, 0]
    assert _values(result, "M1", "planned_receipt") == [0, 200, 0, 0]
    assert _values(result, "M1", "projected_available") == [50, 90, 90, 90]


def test_mini_case_release_periods() -> None:
    result = run_mrp(make_mini_dataset(), horizon=4)
    orders = {(order.item_id, order.receipt_period): order for order in result.planned_orders}
    assert orders[("R1", 2)].release_period == 1
    assert orders[("R1", 4)].release_period == 3
    assert orders[("A1", 3)].release_period == 2
    assert orders[("M1", 2)].release_period == 0


def test_mini_case_infeasible_orders_flagged() -> None:
    result = run_mrp(make_mini_dataset(), horizon=4)
    infeasible = {(order.item_id, order.receipt_period) for order in result.infeasible_orders()}
    assert infeasible == {("A1", 1), ("M1", 2)}


# ----------------------------------------------------------------------
# 批量规则
# ----------------------------------------------------------------------
def test_lfl_returns_net_requirement() -> None:
    item = make_item("X", ItemType.COMPONENT, 1, LotRule.LFL)
    assert apply_lot_rule(37, item) == 37


def test_foq_rounds_up_to_multiple() -> None:
    item = make_item("X", ItemType.COMPONENT, 1, LotRule.FOQ, lot_size=100)
    assert apply_lot_rule(1, item) == 100
    assert apply_lot_rule(100, item) == 100
    assert apply_lot_rule(101, item) == 200


def test_foq_requires_positive_lot_size() -> None:
    item = make_item("X", ItemType.COMPONENT, 1, LotRule.FOQ, lot_size=0)
    with pytest.raises(LotSizingError, match="固定批量"):
        apply_lot_rule(10, item)


def test_poq_not_implemented() -> None:
    item = make_item("X", ItemType.COMPONENT, 1, LotRule.POQ, lot_size=2)
    with pytest.raises(LotSizingError, match="暂未实现"):
        apply_lot_rule(10, item)


# ----------------------------------------------------------------------
# 真实数据
# ----------------------------------------------------------------------
def test_real_dataset_mrp_runs() -> None:
    dataset = load_dataset(DATA_DIR)
    result = run_mrp(dataset)
    assert len(result.periods) == 12
    assert len(result.lines) == len(dataset.items)
    for item_id, lines in result.lines.items():
        assert len(lines) == 12, f"{item_id} 的规划行数不对"


def test_real_dataset_component_orders_respect_lot_size() -> None:
    dataset = load_dataset(DATA_DIR)
    result = run_mrp(dataset)
    for order in result.planned_orders:
        item = dataset.items[order.item_id]
        if item.lot_rule is LotRule.FOQ:
            assert order.quantity % item.lot_size == 0


def test_net_requirement_never_negative() -> None:
    dataset = load_dataset(DATA_DIR)
    result = run_mrp(dataset)
    for lines in result.lines.values():
        for line in lines:
            assert line.net_requirement >= 0
            assert line.planned_receipt >= 0
