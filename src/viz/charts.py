"""图表绘制。

每张图都同时支持深色演示主题与浅色打印主题，由调用方传入 Theme。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

# 必须先导入 theme：它在导入 matplotlib 之前设置 MPLCONFIGDIR。
from .theme import Theme, add_card, apply_theme, style_axes

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from ..kpi.scenarios import ScenarioSummary  # noqa: E402
from ..sim.runner import TruckRecord  # noqa: E402


def _save(fig, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(target, dpi=160, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return target


def plot_arrival_gantt(
    records: list[TruckRecord],
    path: str | Path,
    theme: Theme,
    title: str = "零部件到货与卸货甘特图",
) -> Path:
    """每辆卡车一行，横轴为时间（天），颜色区分是否按时。"""
    apply_theme(theme)
    fig, ax = plt.subplots(figsize=(12, 7))

    items = sorted({record.item_id for record in records})
    row_of = {item_id: index for index, item_id in enumerate(items)}

    late_color = theme.colors[1]
    on_time_color = theme.colors[0]
    for record in records:
        late = record.delivered_day > (record.receipt_period - 1) * 7.0
        color = late_color if late else on_time_color
        # 卸货时长只有几十分钟，按真实宽度画会细到看不见，设最小显示宽度。
        width = max(record.unload_days, 2.0)
        ax.add_patch(
            Rectangle(
                (record.actual_arrival_day, row_of[record.item_id] - 0.32),
                width,
                0.64,
                facecolor=color,
                edgecolor="none",
                alpha=0.9,
            )
        )

    ax.set_yticks(range(len(items)))
    ax.set_yticklabels(items, color=theme.fg)
    max_day = max((record.delivered_day for record in records), default=1.0) * 1.3
    ax.set_xlim(0, max_day)
    ax.set_ylim(-0.6, len(items) - 0.4)
    ax.set_xlabel("时间（天）")
    ax.set_title(title, fontsize=15, fontweight="bold", pad=14)
    style_axes(ax, theme)

    from matplotlib.patches import Patch

    ax.legend(
        handles=[
            Patch(facecolor=on_time_color, label="按时到货"),
            Patch(facecolor=late_color, label="迟到"),
        ],
        loc="lower right",
        framealpha=0.9,
    )

    add_card(ax, 0.78, 0.72, 0.19, 0.15, theme, "卡车总数", f"{len(records)}")
    late_count = sum(
        1 for record in records if record.delivered_day > (record.receipt_period - 1) * 7.0
    )
    add_card(ax, 0.78, 0.55, 0.19, 0.15, theme, "迟到卡车", f"{late_count}")
    return _save(fig, path)


def plot_wait_histogram(
    records: list[TruckRecord],
    path: str | Path,
    theme: Theme,
    title: str = "卸货台排队等待时间分布",
) -> Path:
    """等待时长（小时）直方图。"""
    apply_theme(theme)
    fig, ax = plt.subplots(figsize=(10, 6))

    waits_hours = [record.wait_days * 24.0 for record in records]
    ax.hist(
        waits_hours,
        bins=20,
        color=theme.colors[0],
        edgecolor=theme.bg,
        alpha=0.9,
    )
    ax.set_xlabel("等待时间（小时）")
    ax.set_ylabel("卡车数量")
    ax.set_title(title, fontsize=15, fontweight="bold", pad=14)
    style_axes(ax, theme)

    mean_wait = float(np.mean(waits_hours)) if waits_hours else 0.0
    add_card(ax, 0.7, 0.8, 0.26, 0.14, theme, "平均等待（小时）", f"{mean_wait:.2f}")
    return _save(fig, path)


def plot_inventory_curve(
    series: dict[str, list[float]],
    path: str | Path,
    theme: Theme,
    item_ids: list[str] | None = None,
    title: str = "关键零部件周库存曲线",
) -> Path:
    """若干物料的周库存变化。"""
    apply_theme(theme)
    fig, ax = plt.subplots(figsize=(11, 6))

    selected = item_ids or list(series)[:5]
    colors = theme.colors
    for index, item_id in enumerate(selected):
        values = series[item_id]
        ax.plot(
            range(1, len(values) + 1),
            values,
            label=item_id,
            color=colors[index % len(colors)],
            linewidth=2.0,
            marker="o",
            markersize=3,
        )

    ax.set_xlabel("周")
    ax.set_ylabel("可用库存（件）")
    ax.set_title(title, fontsize=15, fontweight="bold", pad=14)
    ax.legend(loc="upper right", framealpha=0.9)
    style_axes(ax, theme)
    return _save(fig, path)


def plot_scenario_comparison(
    summaries: list[ScenarioSummary],
    path: str | Path,
    theme: Theme,
    title: str = "情景对比：按时到货率",
) -> Path:
    """各情景的按时率柱状图。"""
    apply_theme(theme)
    fig, ax = plt.subplots(figsize=(11, 6))

    names = [summary.name for summary in summaries]
    values = [summary.on_time_rate * 100 for summary in summaries]
    colors = [theme.colors[index % len(theme.colors)] for index in range(len(names))]

    bars = ax.bar(names, values, color=colors, edgecolor=theme.bg, alpha=0.92, width=0.62)
    for bar, value in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.5,
            f"{value:.1f}%",
            ha="center",
            va="bottom",
            color=theme.fg,
            fontsize=11,
            fontweight="bold",
        )

    ax.set_ylabel("按时到货率（%）")
    ax.set_ylim(0, 105)
    ax.set_title(title, fontsize=15, fontweight="bold", pad=14)
    style_axes(ax, theme)
    return _save(fig, path)


def plot_mrp_infeasible(
    infeasible_count: int,
    total_orders: int,
    path: str | Path,
    theme: Theme,
    title: str = "MRP 计划订单可行性",
) -> Path:
    """计划订单中可行/不可行的对比。"""
    apply_theme(theme)
    fig, ax = plt.subplots(figsize=(8, 5))

    feasible = total_orders - infeasible_count
    ax.barh(
        ["可行", "不可行"],
        [feasible, infeasible_count],
        color=[theme.colors[0], theme.colors[1]],
        edgecolor=theme.bg,
        height=0.5,
    )
    ax.set_xlabel("计划订单数量")
    ax.set_title(title, fontsize=15, fontweight="bold", pad=14)
    style_axes(ax, theme)
    return _save(fig, path)
