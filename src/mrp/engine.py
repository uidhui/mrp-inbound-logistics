"""MRP 核心引擎。

按低层码（low-level code）从小到大逐层展开：

1. 成品先按 MPS 计算毛需求；
2. 每个物料逐期计算期末预计可用量：
      期末可用 = 上期可用 + 计划入库 - 毛需求
   若期末可用低于安全库存，则产生净需求并触发计划订单接收；
3. 计划订单接收按提前期倒推得到下达期，下达量乘以单位用量成为子件的毛需求；
4. 下达期早于规划期首期（第 1 期）的订单标记为不可行——说明提前期不足，
   这是后续模拟要检验的管理问题。

注意：本模块只做计划层面的确定性计算，不引入任何随机性。
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from ..io.loader import Dataset
from .lot_sizing import apply_lot_rule


@dataclass(frozen=True)
class MrpLine:
    """某个物料某一期的 MRP 计算行。"""

    item_id: str
    period: int
    gross_requirement: int
    scheduled_receipt: int
    projected_available: int
    net_requirement: int
    planned_receipt: int


@dataclass(frozen=True)
class PlannedOrder:
    """一条计划订单：接收期、下达期、数量与可行性。"""

    item_id: str
    receipt_period: int
    release_period: int
    quantity: int
    feasible: bool


@dataclass
class MrpResult:
    """一次 MRP 运行的全部输出。"""

    periods: list[int]
    low_level_codes: dict[str, int]
    lines: dict[str, list[MrpLine]] = field(default_factory=dict)
    planned_orders: list[PlannedOrder] = field(default_factory=list)

    def lines_for(self, item_id: str) -> list[MrpLine]:
        return self.lines[item_id]

    def infeasible_orders(self) -> list[PlannedOrder]:
        """下达期落在规划期之前的订单（提前期不足）。"""
        return [order for order in self.planned_orders if not order.feasible]

    def total_planned_quantity(self) -> int:
        return sum(order.quantity for order in self.planned_orders)


def run_mrp(dataset: Dataset, horizon: int | None = None) -> MrpResult:
    """对给定数据集运行 MRP。

    Parameters
    ----------
    dataset:
        已加载并校验的输入数据。
    horizon:
        规划期数（周）。缺省取 MPS 中最大的周次。
    """
    items = dataset.items
    graph = dataset.bom_graph
    low_level_codes = graph.low_level_codes()

    if horizon is None:
        horizon = max(record.week for record in dataset.mps)
    if horizon < 1:
        raise ValueError("规划期数必须至少为 1")
    periods = list(range(1, horizon + 1))

    # 独立需求：来自 MPS。
    independent_demand: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for record in dataset.mps:
        independent_demand[record.item_id][record.week] += record.quantity

    # 由父项计划订单下达产生的相关需求。
    dependent_demand: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))

    lines: dict[str, list[MrpLine]] = {}
    planned_orders: list[PlannedOrder] = []

    ordered_items = sorted(items, key=lambda item_id: (low_level_codes[item_id], item_id))
    for item_id in ordered_items:
        item = items[item_id]
        available = item.initial_inventory
        item_lines: list[MrpLine] = []

        for period in periods:
            gross = independent_demand[item_id].get(period, 0) + dependent_demand[
                item_id
            ].get(period, 0)
            scheduled = 0  # 本次演示数据中没有在途计划入库
            available = available + scheduled - gross

            if available < item.safety_stock:
                net = item.safety_stock - available
                receipt = apply_lot_rule(net, item)
                available += receipt
            else:
                net = 0
                receipt = 0

            item_lines.append(
                MrpLine(
                    item_id=item_id,
                    period=period,
                    gross_requirement=gross,
                    scheduled_receipt=scheduled,
                    projected_available=available,
                    net_requirement=net,
                    planned_receipt=receipt,
                )
            )

            if receipt > 0:
                release_period = period - item.lead_time_weeks
                feasible = release_period >= 1
                planned_orders.append(
                    PlannedOrder(
                        item_id=item_id,
                        receipt_period=period,
                        release_period=release_period,
                        quantity=receipt,
                        feasible=feasible,
                    )
                )
                # 只有可执行的订单才向下游传递需求；期外订单意味着来不及，
                # 其子件需求在本次规划中无法体现，计入不可行统计。
                if feasible:
                    for link in graph.children_of(item_id):
                        dependent_demand[link.child_id][release_period] += (
                            receipt * link.qty_per
                        )

        lines[item_id] = item_lines

    return MrpResult(
        periods=periods,
        low_level_codes=low_level_codes,
        lines=lines,
        planned_orders=planned_orders,
    )
