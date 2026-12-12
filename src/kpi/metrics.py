"""KPI 计算与汇总。

所有 KPI 都从 MRP 结果与模拟记录推导，不引入额外假设。
缺料用"迟到到货"作为代理指标：物料在 MRP 假设可用的时点仍未入库，
即视为该次需求无法按时满足。
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from ..io.loader import Dataset
from ..mrp.engine import MrpResult
from ..sim.runner import SimResult

DAYS_PER_WEEK = 7.0


@dataclass(frozen=True)
class KpiReport:
    """一次模拟运行的关键指标。"""

    total_trucks: int
    late_trucks: int
    on_time_rate: float
    mean_wait_days: float
    max_wait_days: float
    mean_delay_days: float
    dock_utilization: float
    stockout_events: int
    stockout_quantity: int
    infeasible_orders: int


def compute_kpi(
    dataset: Dataset,
    mrp_result: MrpResult,
    sim_result: SimResult,
) -> KpiReport:
    """汇总一次模拟运行的 KPI。"""
    records = sim_result.records
    waits = [record.wait_days for record in records]
    late = sim_result.late_trucks()
    return KpiReport(
        total_trucks=len(records),
        late_trucks=len(late),
        on_time_rate=sim_result.on_time_rate(),
        mean_wait_days=sum(waits) / len(waits) if waits else 0.0,
        max_wait_days=max(waits) if waits else 0.0,
        mean_delay_days=sim_result.mean_delay_days(),
        dock_utilization=sim_result.dock_utilization,
        stockout_events=len(late),
        stockout_quantity=sum(record.quantity for record in late),
        infeasible_orders=len(mrp_result.infeasible_orders()),
    )


def weekly_inventory(
    dataset: Dataset,
    mrp_result: MrpResult,
    sim_result: SimResult,
) -> dict[str, list[float]]:
    """按周估算每个物料的可用库存曲线。

    入库按卡车卸货完成所在的周计入，消耗按 MRP 毛需求所在的周计入，
    库存下限截断为 0。这是近似值：精确的库存时点需要把需求也按事件
    离散化，但用于观察趋势已经足够。
    """
    horizon = max(mrp_result.periods)
    arrivals: dict[str, list[float]] = defaultdict(lambda: [0.0] * horizon)
    for record in sim_result.records:
        week_index = min(horizon - 1, int(record.delivered_day // DAYS_PER_WEEK))
        arrivals[record.item_id][week_index] += record.quantity

    series: dict[str, list[float]] = {}
    for item_id in dataset.items:
        demand = [line.gross_requirement for line in mrp_result.lines_for(item_id)]
        stock = 0.0
        values: list[float] = []
        for week_index in range(horizon):
            stock += arrivals[item_id][week_index] - demand[week_index]
            stock = max(0.0, stock)
            values.append(stock)
        series[item_id] = values
    return series
