"""BOM 图与低层码的单元测试。"""

from __future__ import annotations

import pytest

from src.domain.bom import BomError, BomGraph
from src.domain.models import BomLink, Item, ItemType, LotRule


def make_item(item_id: str, item_type: ItemType = ItemType.COMPONENT) -> Item:
    return Item(
        item_id=item_id,
        name=item_id,
        item_type=item_type,
        uom="件",
        lead_time_weeks=1,
        lot_rule=LotRule.LFL,
        lot_size=0,
        safety_stock=0,
        initial_inventory=0,
    )


def test_shared_component_takes_deepest_level() -> None:
    """共用件 M1 在 W1（第 3 层）和 Z1（第 2 层）下，低层码应为 3。"""
    graph = BomGraph(
        links=[
            BomLink("R1", "A1", 1),
            BomLink("A1", "W1", 2),
            BomLink("A1", "Z1", 2),
            BomLink("W1", "M1", 1),
            BomLink("Z1", "M1", 1),
        ],
        item_ids={"R1", "A1", "W1", "Z1", "M1"},
    )
    codes = graph.low_level_codes()
    assert codes["R1"] == 0
    assert codes["A1"] == 1
    assert codes["W1"] == 2
    assert codes["Z1"] == 2
    assert codes["M1"] == 3, "共用件必须取最深层号，否则毛需求会算错"


def test_roots_are_items_without_parent() -> None:
    graph = BomGraph(
        links=[BomLink("R1", "A1", 1)],
        item_ids={"R1", "A1"},
    )
    assert graph.root_ids() == ["R1"]


def test_cycle_is_rejected() -> None:
    graph = BomGraph(
        links=[BomLink("A", "B", 1), BomLink("B", "A", 1)],
        item_ids={"A", "B"},
    )
    with pytest.raises(BomError, match="循环"):
        graph.validate()


def test_missing_item_is_rejected() -> None:
    graph = BomGraph(
        links=[BomLink("R1", "UNKNOWN", 1)],
        item_ids={"R1"},
    )
    with pytest.raises(BomError, match="不在物料表中"):
        graph.validate()


def test_duplicate_link_is_rejected() -> None:
    graph = BomGraph(
        links=[BomLink("R1", "A1", 1), BomLink("R1", "A1", 2)],
        item_ids={"R1", "A1"},
    )
    with pytest.raises(BomError, match="重复"):
        graph.validate()


def test_levels_grouping() -> None:
    graph = BomGraph(
        links=[BomLink("R1", "A1", 1), BomLink("A1", "M1", 1)],
        item_ids={"R1", "A1", "M1"},
    )
    levels = graph.levels()
    assert levels[0] == ["R1"]
    assert levels[1] == ["A1"]
    assert levels[2] == ["M1"]
