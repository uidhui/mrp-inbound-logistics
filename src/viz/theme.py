"""可视化主题。

两套主题：
- dark：深色背景 + 霓虹色，用于程序演示，视觉冲击力强；
- light：白底深色线，用于 Word 文档和打印，保证可读性。

主题只影响颜色与装饰，不影响数据。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# 把 matplotlib 的缓存目录放到项目内，避免写入用户目录失败。
os.environ.setdefault(
    "MPLCONFIGDIR",
    str(Path(__file__).resolve().parents[2] / ".mplconfig"),
)

import matplotlib  # noqa: E402

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402


@dataclass(frozen=True)
class Theme:
    """一套配色与装饰参数。"""

    name: str
    bg: str
    fg: str
    muted: str
    grid: str
    colors: tuple[str, ...]
    card_face: str
    card_edge: str
    card_alpha: float
    show_glow: bool


DARK = Theme(
    name="dark",
    bg="#0d0f1a",
    fg="#f5f5ff",
    muted="#8b90b5",
    grid="#2a2f4a",
    colors=("#00f5ff", "#ff2d95", "#a855f7", "#39ff14", "#ffb300"),
    card_face="#151a2e",
    card_edge="#00f5ff",
    card_alpha=0.28,
    show_glow=True,
)

LIGHT = Theme(
    name="light",
    bg="#ffffff",
    fg="#1a1a2e",
    muted="#5a5f7a",
    grid="#d8dbe8",
    colors=("#0077b6", "#e63946", "#7b2cbf", "#2a9d8f", "#f4a261"),
    card_face="#f5f7ff",
    card_edge="#0077b6",
    card_alpha=0.55,
    show_glow=False,
)


def get_theme(name: str) -> Theme:
    """按名称取主题，未知名称回退到深色。"""
    return LIGHT if name.lower() == "light" else DARK


def gradient_cmap(theme: Theme) -> LinearSegmentedColormap:
    """由主题主色生成渐变色表。"""
    return LinearSegmentedColormap.from_list(f"{theme.name}_gradient", list(theme.colors))


def apply_theme(theme: Theme) -> None:
    """把主题写入 matplotlib 全局配置。"""
    plt.rcParams.update(
        {
            "figure.facecolor": theme.bg,
            "axes.facecolor": theme.bg,
            "axes.edgecolor": theme.grid,
            "axes.labelcolor": theme.fg,
            "axes.titlecolor": theme.fg,
            "text.color": theme.fg,
            "xtick.color": theme.muted,
            "ytick.color": theme.muted,
            "grid.color": theme.grid,
            "grid.alpha": 0.6,
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
            "font.family": "sans-serif",
            "axes.unicode_minus": False,
            "legend.facecolor": theme.card_face,
            "legend.edgecolor": theme.grid,
        }
    )


def add_card(
    ax,
    x: float,
    y: float,
    width: float,
    height: float,
    theme: Theme,
    label: str = "",
    value: str = "",
) -> None:
    """在坐标系内画一个半透明圆角卡片（毛玻璃的近似实现）。"""
    card = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.008,rounding_size=0.02",
        linewidth=1.2,
        edgecolor=theme.card_edge if theme.show_glow else theme.grid,
        facecolor=theme.card_face,
        alpha=theme.card_alpha,
        transform=ax.transAxes,
        clip_on=False,
        zorder=5,
    )
    ax.add_patch(card)
    if label:
        ax.text(
            x + 0.012,
            y + height - 0.012,
            label,
            transform=ax.transAxes,
            color=theme.muted,
            fontsize=9,
            va="top",
            zorder=6,
        )
    if value:
        ax.text(
            x + 0.012,
            y + 0.015,
            value,
            transform=ax.transAxes,
            color=theme.fg,
            fontsize=15,
            fontweight="bold",
            va="bottom",
            zorder=6,
        )


def style_axes(ax, theme: Theme) -> None:
    """统一的坐标轴样式：去掉上右边框，网格只保留水平。"""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(theme.grid)
    ax.spines["bottom"].set_color(theme.grid)
    ax.grid(axis="y", linewidth=0.6)
    ax.set_axisbelow(True)
