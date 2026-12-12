"""把界面上的可控决策参数转换为数据集覆盖。

只允许覆盖"决策者能控制"的参数；到货延误、卸货时长波动等环境随机
参数不在此处，它们由模拟模型的随机数生成器在每次运行时抽样。
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..domain.models import LotRule
from ..io.loader import Dataset


@dataclass(frozen=True)
class UserInputs:
    """界面上可由用户调整的决策参数。"""

    dock_count: int = 2
    buffer_weeks: int = 0
    lot_rule: str = "FOQ"
    lot_scale: float = 1.0
    safety_scale: float = 1.0
    demand_scale: float = 1.0
    runs: int = 5
    seed: int = 42


def apply_user_inputs(dataset: Dataset, inputs: UserInputs) -> Dataset:
    """返回套用了决策参数的数据集副本，原数据集不被修改。"""
    logistics = replace(dataset.logistics, dock_count=inputs.dock_count)

    suppliers = {
        item_id: replace(
            supplier,
            ship_lead_time_weeks=max(1, supplier.ship_lead_time_weeks - inputs.buffer_weeks),
        )
        for item_id, supplier in dataset.suppliers.items()
    }

    items = {}
    for item_id, item in dataset.items.items():
        updated = replace(
            item,
            safety_stock=round(item.safety_stock * inputs.safety_scale),
        )
        if inputs.lot_rule == "LFL" and item.lot_rule is LotRule.FOQ:
            updated = replace(updated, lot_rule=LotRule.LFL, lot_size=0)
        elif item.lot_rule is LotRule.FOQ:
            updated = replace(
                updated,
                lot_size=max(1, round(item.lot_size * inputs.lot_scale)),
            )
        items[item_id] = updated

    mps = [
        replace(record, quantity=max(1, round(record.quantity * inputs.demand_scale)))
        for record in dataset.mps
    ]

    return replace(
        dataset,
        items=items,
        mps=mps,
        suppliers=suppliers,
        logistics=logistics,
    )
