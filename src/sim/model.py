"""入厂物流的 SimPy 离散事件模拟模型。

流程：供应商按 MRP 计划订单发货 -> 卡车按计划到货时间到达（叠加随机延误）
-> 在卸货台排队 -> 卸货 -> 入库。

时间单位为"天"，MRP 的一个计划期（周）按 7 天换算。
"""

from __future__ import annotations

from dataclasses import dataclass

import simpy

from ..domain.models import LogisticsParams


@dataclass(frozen=True)
class TruckRecord:
    """一辆卡车的完整事件记录。"""

    item_id: str
    receipt_period: int
    truck_index: int
    quantity: int
    planned_arrival_day: float
    actual_arrival_day: float
    wait_days: float
    unload_days: float
    delivered_day: float

    @property
    def delay_days(self) -> float:
        """相对计划到货时间的延误（正数为迟到）。"""
        return self.actual_arrival_day - self.planned_arrival_day


class InboundSimulation:
    """一个包含多个卸货台的入厂物流模拟。"""

    def __init__(self, logistics: LogisticsParams, rng) -> None:
        self.logistics = logistics
        self.rng = rng
        self.env = simpy.Environment()
        self.docks = simpy.Resource(self.env, capacity=logistics.dock_count)
        self.records: list[TruckRecord] = []
        self.busy_days: float = 0.0

    # ------------------------------------------------------------------
    # 随机量
    # ------------------------------------------------------------------
    def sample_arrival_delay_days(self) -> float:
        """到货延误（天）。

        用截断正态：卡车可能小幅提前，但不允许大幅提前到达——否则放大
        延误标准差时会产生大量"负延误"，反而抬高按时率，与常识相悖。
        """
        raw = self.rng.normalvariate(
            self.logistics.arrival_delay_mean / 24.0,
            self.logistics.arrival_delay_std / 24.0,
        )
        return max(-0.25, raw)  # 最多提前 6 小时

    def sample_unload_days(self) -> float:
        # 卸货时长单位为分钟，换算为天；下限保证不会出现非正时长。
        return max(
            0.01,
            self.rng.normalvariate(
                self.logistics.unload_time_mean / 1440.0,
                self.logistics.unload_time_std / 1440.0,
            ),
        )

    # ------------------------------------------------------------------
    # 卡车流程
    # ------------------------------------------------------------------
    def truck_process(
        self,
        item_id: str,
        quantity: int,
        planned_arrival_day: float,
        receipt_period: int,
        truck_index: int,
    ):
        delay = self.sample_arrival_delay_days()
        actual_arrival = max(0.0, planned_arrival_day + delay)
        yield self.env.timeout(max(0.0, actual_arrival - self.env.now))
        arrive_now = self.env.now

        with self.docks.request() as request:
            yield request
            wait_days = self.env.now - arrive_now
            unload_days = self.sample_unload_days()
            self.busy_days += unload_days
            yield self.env.timeout(unload_days)

        self.records.append(
            TruckRecord(
                item_id=item_id,
                receipt_period=receipt_period,
                truck_index=truck_index,
                quantity=quantity,
                planned_arrival_day=planned_arrival_day,
                actual_arrival_day=arrive_now,
                wait_days=wait_days,
                unload_days=unload_days,
                delivered_day=self.env.now,
            )
        )

    # ------------------------------------------------------------------
    # 统计
    # ------------------------------------------------------------------
    def dock_utilization(self) -> float:
        """卸货台利用率 = 总占用时间 / (卸货台数量 × 模拟时长)。"""
        total_time = self.env.now
        capacity = self.logistics.dock_count * total_time
        if capacity <= 0:
            return 0.0
        return self.busy_days / capacity
