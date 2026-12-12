"""KPI 与情景对比测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.io.loader import load_dataset
from src.kpi.metrics import compute_kpi, weekly_inventory
from src.kpi.scenarios import (
    Scenario,
    apply_scenario,
    default_scenarios,
    run_scenarios,
)
from src.mrp.engine import run_mrp
from src.sim.runner import run_simulation

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATA_DIR)


@pytest.fixture(scope="module")
def mrp_result(dataset):
    return run_mrp(dataset)


@pytest.fixture(scope="module")
def sim_result(dataset, mrp_result):
    return run_simulation(dataset, mrp_result, seed=1)


def test_kpi_report_is_consistent(dataset, mrp_result, sim_result) -> None:
    kpi = compute_kpi(dataset, mrp_result, sim_result)
    assert kpi.total_trucks == len(sim_result.records)
    assert kpi.late_trucks == len(sim_result.late_trucks())
    assert kpi.stockout_events == kpi.late_trucks
    assert 0.0 <= kpi.on_time_rate <= 1.0
    assert kpi.max_wait_days >= kpi.mean_wait_days >= 0.0


def test_weekly_inventory_shape(dataset, mrp_result, sim_result) -> None:
    series = weekly_inventory(dataset, mrp_result, sim_result)
    assert set(series) == set(dataset.items)
    for values in series.values():
        assert len(values) == max(mrp_result.periods)
        assert all(value >= 0 for value in values)


def test_apply_scenario_changes_docks(dataset) -> None:
    scenario = Scenario("test", "test", dock_count=3)
    changed = apply_scenario(dataset, scenario)
    assert changed.logistics.dock_count == 3
    assert dataset.logistics.dock_count == 2, "原数据集不应被修改"


def test_apply_scenario_adds_buffer(dataset) -> None:
    scenario = Scenario("test", "test", buffer_weeks=1)
    changed = apply_scenario(dataset, scenario)
    for item_id, supplier in changed.suppliers.items():
        original = dataset.suppliers[item_id]
        assert supplier.ship_lead_time_weeks == max(1, original.ship_lead_time_weeks - 1)


def test_default_scenarios_are_five() -> None:
    scenarios = default_scenarios()
    assert len(scenarios) == 5
    assert scenarios[0].name == "baseline"


def test_run_scenarios_returns_summaries(dataset, mrp_result) -> None:
    summaries = run_scenarios(
        dataset,
        mrp_result,
        scenarios=[
            Scenario("baseline", "基准"),
            Scenario("buffer", "加缓冲", buffer_weeks=1),
        ],
        seeds=(1, 2),
    )
    assert len(summaries) == 2
    assert all(summary.runs == 2 for summary in summaries)
    buffer_summary = next(summary for summary in summaries if summary.name == "buffer")
    baseline_summary = next(summary for summary in summaries if summary.name == "baseline")
    assert buffer_summary.on_time_rate >= baseline_summary.on_time_rate, (
        "加提前期余量应当不劣于基准"
    )
