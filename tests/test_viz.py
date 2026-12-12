"""图表与主题测试。

图表写到项目内的 figures/_pytest 目录，避免依赖系统临时目录。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.io.loader import load_dataset
from src.kpi.metrics import compute_kpi, weekly_inventory
from src.kpi.scenarios import Scenario, run_scenarios
from src.mrp.engine import run_mrp
from src.sim.runner import run_simulation
from src.viz import charts, get_theme

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OUT_DIR = Path(__file__).resolve().parent.parent / "figures" / "_pytest"


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATA_DIR)


@pytest.fixture(scope="module")
def mrp_result(dataset):
    return run_mrp(dataset)


@pytest.fixture(scope="module")
def sim_result(dataset, mrp_result):
    return run_simulation(dataset, mrp_result, seed=1)


def test_get_theme_fallback() -> None:
    assert get_theme("dark").name == "dark"
    assert get_theme("light").name == "light"
    assert get_theme("something-else").name == "dark"


def test_gantt_chart_written(dataset, mrp_result, sim_result) -> None:
    path = charts.plot_arrival_gantt(
        sim_result.records, OUT_DIR / "gantt.png", get_theme("light")
    )
    assert path.exists()
    assert path.stat().st_size > 0


def test_wait_histogram_written(dataset, mrp_result, sim_result) -> None:
    path = charts.plot_wait_histogram(
        sim_result.records, OUT_DIR / "wait.png", get_theme("dark")
    )
    assert path.exists()
    assert path.stat().st_size > 0


def test_inventory_curve_written(dataset, mrp_result, sim_result) -> None:
    inventory = weekly_inventory(dataset, mrp_result, sim_result)
    path = charts.plot_inventory_curve(
        inventory, OUT_DIR / "inventory.png", get_theme("light"), item_ids=["M1", "C1"]
    )
    assert path.exists()
    assert path.stat().st_size > 0


def test_scenario_chart_written(dataset, mrp_result) -> None:
    summaries = run_scenarios(
        dataset,
        mrp_result,
        scenarios=[Scenario("baseline", "基准"), Scenario("dock_1", "单卸货台", dock_count=1)],
        seeds=(1,),
    )
    path = charts.plot_scenario_comparison(
        summaries, OUT_DIR / "scenarios.png", get_theme("dark")
    )
    assert path.exists()
    assert path.stat().st_size > 0


def test_kpi_feasibility_chart_written(dataset, mrp_result, sim_result) -> None:
    kpi = compute_kpi(dataset, mrp_result, sim_result)
    path = charts.plot_mrp_infeasible(
        kpi.infeasible_orders,
        len(mrp_result.planned_orders),
        OUT_DIR / "feasibility.png",
        get_theme("light"),
    )
    assert path.exists()
    assert path.stat().st_size > 0
