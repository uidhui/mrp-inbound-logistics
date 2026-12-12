"""KPI 与情景对比。"""

from .metrics import KpiReport, compute_kpi, weekly_inventory
from .scenarios import (
    Scenario,
    ScenarioSummary,
    apply_scenario,
    default_scenarios,
    run_scenarios,
)

__all__ = [
    "KpiReport",
    "compute_kpi",
    "weekly_inventory",
    "Scenario",
    "ScenarioSummary",
    "apply_scenario",
    "default_scenarios",
    "run_scenarios",
]
