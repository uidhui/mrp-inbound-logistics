"""入厂物流仿真测试。"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from src.io.loader import load_dataset
from src.mrp.engine import run_mrp
from src.sim.runner import build_truck_loads, planned_arrival_day, run_simulation

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATA_DIR)


@pytest.fixture(scope="module")
def mrp_result(dataset):
    return run_mrp(dataset)


def test_truck_loads_respect_capacity(dataset, mrp_result) -> None:
    loads = build_truck_loads(dataset, mrp_result)
    capacity = dataset.logistics.truck_capacity
    assert loads, "应当生成卡车装载任务"
    for load in loads:
        assert 0 < load.quantity <= capacity


def test_truck_count_matches_order_quantity(dataset, mrp_result) -> None:
    loads = build_truck_loads(dataset, mrp_result)
    by_order: dict[tuple[str, int], int] = {}
    for load in loads:
        key = (load.order.item_id, load.order.receipt_period)
        by_order[key] = by_order.get(key, 0) + load.quantity
    total_loads = sum(load.quantity for load in loads)
    total_orders = sum(
        order.quantity
        for order in mrp_result.planned_orders
        if order.feasible and dataset.items[order.item_id].item_type.value == "COM"
    )
    assert total_loads == total_orders


def test_planned_arrival_uses_supplier_lead_time(dataset, mrp_result) -> None:
    order = next(
        order
        for order in mrp_result.planned_orders
        if order.feasible and dataset.items[order.item_id].item_type.value == "COM"
    )
    arrival = planned_arrival_day(dataset, order)
    supplier = dataset.suppliers[order.item_id]
    expected = (order.release_period - 1) * 7 + supplier.ship_lead_time_weeks * 7
    assert arrival == expected


def test_simulation_is_deterministic_with_seed(dataset, mrp_result) -> None:
    first = run_simulation(dataset, mrp_result, seed=7)
    second = run_simulation(dataset, mrp_result, seed=7)
    assert [r.delivered_day for r in first.records] == [r.delivered_day for r in second.records]


def test_simulation_produces_records_for_all_trucks(dataset, mrp_result) -> None:
    loads = build_truck_loads(dataset, mrp_result)
    result = run_simulation(dataset, mrp_result, seed=1)
    assert len(result.records) == len(loads)


def test_records_have_non_negative_times(dataset, mrp_result) -> None:
    result = run_simulation(dataset, mrp_result, seed=1)
    for record in result.records:
        assert record.actual_arrival_day >= 0
        assert record.wait_days >= 0
        assert record.unload_days > 0
        assert record.delivered_day >= record.actual_arrival_day


def test_dock_utilization_in_range(dataset, mrp_result) -> None:
    result = run_simulation(dataset, mrp_result, seed=1)
    assert 0.0 <= result.dock_utilization <= 1.0


def test_metrics_are_sane(dataset, mrp_result) -> None:
    result = run_simulation(dataset, mrp_result, seed=1)
    assert 0.0 <= result.on_time_rate() <= 1.0
    assert result.mean_wait_days() >= 0.0
    assert math.isfinite(result.mean_delay_days())
