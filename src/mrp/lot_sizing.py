"""批量规则（lot sizing）。

当前正式支持两种规则：

- LFL（Lot-for-Lot，逐批）：净需求是多少就订多少；
- FOQ（Fixed Order Quantity，固定批量）：按固定批量取整倍数。

POQ（Periodic Order Quantity，固定周期）在数据结构中保留了枚举值，但本作业
未使用，引擎会显式报错而不是悄悄算错。见 docs/data_assumptions.md 的说明。
"""

from __future__ import annotations

import math

from ..domain.models import Item, LotRule


class LotSizingError(ValueError):
    """批量参数非法或规则未实现。"""


def apply_lot_rule(net_requirement: int, item: Item) -> int:
    """按物料配置的批量规则，把净需求转换为计划订单接收量。"""
    if net_requirement <= 0:
        return 0
    if item.lot_rule is LotRule.LFL:
        return net_requirement
    if item.lot_rule is LotRule.FOQ:
        if item.lot_size <= 0:
            raise LotSizingError(
                f"物料 {item.item_id} 使用 FOQ 规则，但固定批量必须为正数"
            )
        return math.ceil(net_requirement / item.lot_size) * item.lot_size
    raise LotSizingError(
        f"物料 {item.item_id} 的批量规则 {item.lot_rule} 暂未实现"
    )
