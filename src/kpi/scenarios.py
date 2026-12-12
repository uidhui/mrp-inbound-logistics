"""情景对比：修改供应链/物流参数，重跑模拟并汇总指标。

情景只修改模拟相关参数，不改变 MRP 计算结果，因此 MRP 只运行一次，
各情景复用同一份计划，便于隔离物流参数的影响。
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..io.loader import Dataset
from ..mrp.engine import MrpResult
from ..sim.runner import SimResult, run_simulation


@dataclass(frozen=True)
class Scenario:
    """一个情景的改动项；None / 1.0 表示不修改。"""

    name: str
    description: str
    dock_count: int | None = None
    buffer_weeks: int = 0
    delay_std_scale: float = 1.0
    delay_mean_scale: float = 1.0


@dataclass(frozen=True)
class ScenarioSummary:
    """一个情景在多次重复下的平均表现。"""

    name: str
    description: str
    runs: int
    on_time_rate: float
    dock_utilization: float
    mean_wait_days: float
    late_trucks: float


def apply_scenario(dataset: Dataset, scenario: Scenario) -> Dataset:
    """返回套用了情景改动的数据集副本。"""
    logistics = dataset.logistics
    if scenario.dock_count is not None:
        logistics = replace(logistics, dock_count=scenario.dock_count)
    if scenario.delay_std_scale != 1.0:
        logistics = replace(
            logistics,
            arrival_delay_std=logistics.arrival_delay_std * scenario.delay_std_scale,
        )
    if scenario.delay_mean_scale != 1.0:
        logistics = replace(
            logistics,
            arrival_delay_mean=logistics.arrival_delay_mean * scenario.delay_mean_scale,
        )

    suppliers = dataset.suppliers
    if scenario.buffer_weeks:
        suppliers = {
            item_id: replace(
                supplier,
                ship_lead_time_weeks=max(1, supplier.ship_lead_time_weeks - scenario.buffer_weeks),
            )
            for item_id, supplier in suppliers.items()
        }

    return replace(dataset, logistics=logistics, suppliers=suppliers)


def default_scenarios() -> list[Scenario]:
    """默认的四组对比情景。"""
    return [
        Scenario("baseline", "基准：2 个卸货台、零时间缓冲"),
        Scenario("buffer_1w", "提前期余量 +1 周（供应商提前一周起运）", buffer_weeks=1),
        Scenario("dock_1", "卸货台减少为 1 个", dock_count=1),
        Scenario("dock_3", "卸货台增加为 3 个", dock_count=3),
        Scenario("delay_plus50", "平均到货延误增加 50%", delay_mean_scale=1.5),
    ]


def run_scenarios(
    dataset: Dataset,
    mrp_result: MrpResult,
    scenarios: list[Scenario] | None = None,
    seeds: tuple[int, ...] = (1, 2, 3, 4, 5),
) -> list[ScenarioSummary]:
    """对每个情景用多个随机种子重复模拟并取平均。"""
    scenarios = scenarios or default_scenarios()
    summaries: list[ScenarioSummary] = []
    for scenario in scenarios:
        scenario_dataset = apply_scenario(dataset, scenario)
        results: list[SimResult] = [
            run_simulation(scenario_dataset, mrp_result, seed=seed) for seed in seeds
        ]
        count = len(results)
        summaries.append(
            ScenarioSummary(
                name=scenario.name,
                description=scenario.description,
                runs=count,
                on_time_rate=sum(result.on_time_rate() for result in results) / count,
                dock_utilization=sum(result.dock_utilization for result in results) / count,
                mean_wait_days=sum(result.mean_wait_days() for result in results) / count,
                late_trucks=sum(len(result.late_trucks()) for result in results) / count,
            )
        )
    return summaries
