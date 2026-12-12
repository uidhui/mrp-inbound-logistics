"""命令行入口：一键运行 MRP、模拟、KPI 与情景对比，并输出图表。

用法：
    python -m src.cli --all
    python -m src.cli --all --theme dark --seed 42
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from .io.loader import load_dataset
from .kpi.metrics import compute_kpi, weekly_inventory
from .kpi.scenarios import run_scenarios
from .mrp.engine import run_mrp
from .sim.runner import run_simulation
from .viz import charts, get_theme

KEY_ITEMS = ["M1", "C1", "S2", "U1", "H1"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mrp-inbound-logistics",
        description="MRP 计划 + 入厂物流模拟演示",
    )
    parser.add_argument("--all", action="store_true", help="运行全部流程并输出图表")
    parser.add_argument("--data", default="data", help="数据目录（默认 data）")
    parser.add_argument("--figures", default="figures", help="图表输出目录（默认 figures）")
    parser.add_argument("--results", default="results", help="结果输出目录（默认 results）")
    parser.add_argument("--seed", type=int, default=42, help="基准情景随机种子")
    parser.add_argument("--runs", type=int, default=5, help="每个情景重复次数")
    parser.add_argument(
        "--theme",
        choices=["dark", "light", "both"],
        default="both",
        help="图表主题：dark 用于演示，light 用于打印，both 两套都出",
    )
    return parser


def _print_summary(dataset, mrp, sim, kpi, scenarios) -> None:
    print("=" * 56)
    print("MRP 计划")
    print("=" * 56)
    print(f"规划期：{len(mrp.periods)} 周；物料：{len(dataset.items)} 个")
    print(f"计划订单：{len(mrp.planned_orders)} 张；不可行：{kpi.infeasible_orders} 张")

    print("=" * 56)
    print("入厂物流模拟（基准情景）")
    print("=" * 56)
    print(f"卡车总数：{kpi.total_trucks} 辆；迟到：{kpi.late_trucks} 辆")
    print(f"按时到货率：{kpi.on_time_rate * 100:.1f}%")
    print(f"卸货台利用率：{kpi.dock_utilization * 100:.1f}%")
    print(
        f"排队等待：平均 {kpi.mean_wait_days * 24:.2f} 小时，"
        f"最大 {kpi.max_wait_days * 24:.2f} 小时"
    )
    print(f"迟到到货量（缺料代理指标）：{kpi.stockout_quantity} 件")

    print("=" * 56)
    print("情景对比")
    print("=" * 56)
    for summary in scenarios:
        print(
            f"{summary.name:<14} 按时率 {summary.on_time_rate * 100:5.1f}%  "
            f"利用率 {summary.dock_utilization * 100:5.1f}%  "
            f"平均等待 {summary.mean_wait_days * 24:5.2f} 小时  "
            f"迟到 {summary.late_trucks:5.1f} 辆  | {summary.description}"
        )


def _write_scenarios_csv(scenarios, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["scenario", "description", "runs", "on_time_rate", "dock_utilization",
             "mean_wait_days", "late_trucks"]
        )
        for summary in scenarios:
            writer.writerow(
                [
                    summary.name,
                    summary.description,
                    summary.runs,
                    f"{summary.on_time_rate:.4f}",
                    f"{summary.dock_utilization:.4f}",
                    f"{summary.mean_wait_days:.4f}",
                    f"{summary.late_trucks:.2f}",
                ]
            )


def run_all(args: argparse.Namespace) -> None:
    dataset = load_dataset(args.data)
    mrp = run_mrp(dataset)
    sim = run_simulation(dataset, mrp, seed=args.seed)
    kpi = compute_kpi(dataset, mrp, sim)
    inventory = weekly_inventory(dataset, mrp, sim)
    scenarios = run_scenarios(dataset, mrp, seeds=tuple(range(1, args.runs + 1)))

    _print_summary(dataset, mrp, sim, kpi, scenarios)
    _write_scenarios_csv(scenarios, Path(args.results) / "scenario_summary.csv")

    themes = ["dark", "light"] if args.theme == "both" else [args.theme]
    for theme_name in themes:
        theme = get_theme(theme_name)
        out_dir = Path(args.figures) / theme_name
        charts.plot_arrival_gantt(sim.records, out_dir / "arrival_gantt.png", theme)
        charts.plot_wait_histogram(sim.records, out_dir / "wait_histogram.png", theme)
        charts.plot_inventory_curve(
            inventory, out_dir / "inventory_curve.png", theme, item_ids=KEY_ITEMS
        )
        charts.plot_scenario_comparison(
            scenarios, out_dir / "scenario_comparison.png", theme
        )
        charts.plot_mrp_infeasible(
            kpi.infeasible_orders,
            len(mrp.planned_orders),
            out_dir / "mrp_feasibility.png",
            theme,
        )
        print(f"图表已输出：{out_dir}")


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.all:
        parser.print_help()
        return
    run_all(args)


if __name__ == "__main__":
    main()
