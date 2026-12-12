"""把 MRP 计划订单转换为模拟事件并运行模拟。

衔接方式（关键）：
- MRP 的计划订单下达期 release_period，视为供应商收到订单并开始准备的时点；
- 计划到货日 = (release_period - 1) * 7 + 供应商发运提前期(周) * 7；
- 实际到货日 = 计划到货日 + 随机延误；
- 订单量按卡车容量拆分为多辆卡车。

注意：MRP 的提前期通常长于"供应商发运提前期"，差额构成时间缓冲；
当实际到货晚于 MRP 的接收期时，该订单视为迟到，可能引发缺料。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..domain.models import ItemType
from ..io.loader import Dataset
from ..mrp.engine import MrpResult, PlannedOrder
from .model import InboundSimulation, TruckRecord

DAYS_PER_WEEK = 7.0


@dataclass(frozen=True)
class TruckLoad:
    """一辆卡车的装载任务。"""

    order: PlannedOrder
    quantity: int
    truck_index: int


@dataclass
class SimResult:
    """一次模拟的结果与汇总指标。"""

    records: list[TruckRecord] = field(default_factory=list)
    dock_utilization: float = 0.0
    end_day: float = 0.0
    seed: int = 0

    def mean_wait_days(self) -> float:
        if not self.records:
            return 0.0
        return sum(record.wait_days for record in self.records) / len(self.records)

    def mean_delay_days(self) -> float:
        if not self.records:
            return 0.0
        return sum(record.delay_days for record in self.records) / len(self.records)

    def late_trucks(self) -> list[TruckRecord]:
        """到货晚于 MRP 接收周首日的卡车。

        MRP 假设物料在接收期（周）初即可用，因此以该周首日为截止时点；
        卸货完成后才算可用，故用 delivered_day 判断。
        """
        return [
            record
            for record in self.records
            if record.delivered_day > (record.receipt_period - 1) * DAYS_PER_WEEK
        ]

    def on_time_rate(self) -> float:
        if not self.records:
            return 0.0
        return 1.0 - len(self.late_trucks()) / len(self.records)


def build_truck_loads(dataset: Dataset, mrp_result: MrpResult) -> list[TruckLoad]:
    """把可执行的计划订单按卡车容量拆分为装载任务。"""
    capacity = dataset.logistics.truck_capacity
    loads: list[TruckLoad] = []
    for order in mrp_result.planned_orders:
        if not order.feasible:
            continue
        item = dataset.items[order.item_id]
        if item.item_type is not ItemType.COMPONENT:
            continue  # 自制件不走入厂物流
        if order.item_id not in dataset.suppliers:
            continue
        remaining = order.quantity
        truck_index = 0
        while remaining > 0:
            quantity = min(remaining, capacity)
            loads.append(TruckLoad(order=order, quantity=quantity, truck_index=truck_index))
            remaining -= quantity
            truck_index += 1
    return loads


def planned_arrival_day(dataset: Dataset, order: PlannedOrder) -> float:
    """按计划订单下达期与供应商发运提前期推算计划到货日。"""
    supplier = dataset.suppliers[order.item_id]
    release_day = (order.release_period - 1) * DAYS_PER_WEEK
    return release_day + supplier.ship_lead_time_weeks * DAYS_PER_WEEK


def run_simulation(
    dataset: Dataset,
    mrp_result: MrpResult,
    seed: int = 42,
    end_buffer_days: float = 30.0,
) -> SimResult:
    """运行一次完整模拟。

    Parameters
    ----------
    seed:
        随机数种子，保证结果可复现。
    end_buffer_days:
        规划期末之后额外推进的天数，用于让迟到卡车完成卸货。
    """
    rng = random.Random(seed)
    simulation = InboundSimulation(dataset.logistics, rng)

    loads = build_truck_loads(dataset, mrp_result)
    for load in loads:
        arrival_day = planned_arrival_day(dataset, load.order)
        simulation.env.process(
            simulation.truck_process(
                item_id=load.order.item_id,
                quantity=load.quantity,
                planned_arrival_day=arrival_day,
                receipt_period=load.order.receipt_period,
                truck_index=load.truck_index,
            )
        )

    horizon_days = max(mrp_result.periods) * DAYS_PER_WEEK
    simulation.env.run(until=horizon_days + end_buffer_days)

    return SimResult(
        records=simulation.records,
        dock_utilization=simulation.dock_utilization(),
        end_day=simulation.env.now,
        seed=seed,
    )
