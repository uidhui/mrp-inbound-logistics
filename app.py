"""Streamlit 交互界面：输入决策参数 -> 运行 -> 查看计算过程与结果。

启动方式：
    streamlit run app.py
或双击/运行 run_app.py。
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.app.builder import UserInputs, apply_user_inputs
from src.io.loader import load_dataset
from src.kpi.metrics import compute_kpi, weekly_inventory
from src.kpi.scenarios import run_scenarios
from src.mrp.engine import run_mrp
from src.sim.runner import run_simulation
from src.viz import charts, get_theme

FIGURE_DIR = Path("figures/app")
KEY_ITEMS = ["M1", "C1", "S2", "U1", "H1"]
DATA_DIR = "data"


# ----------------------------------------------------------------------
# 计算流程
# ----------------------------------------------------------------------
def run_pipeline(inputs: UserInputs, progress) -> dict:
    """执行完整流程并返回所有中间与最终结果。"""
    progress.progress(10, text="① 加载数据")
    dataset = load_dataset(DATA_DIR)

    progress.progress(25, text="② 套用决策参数，计算低层码")
    dataset = apply_user_inputs(dataset, inputs)
    low_level_codes = dataset.bom_graph.low_level_codes()

    progress.progress(45, text="③ 展开 MRP 计划")
    mrp = run_mrp(dataset)

    progress.progress(65, text="④ 运行入厂物流仿真")
    sim = run_simulation(dataset, mrp, seed=inputs.seed)

    progress.progress(80, text="⑤ 计算 KPI 与情景对比")
    kpi = compute_kpi(dataset, mrp, sim)
    inventory = weekly_inventory(dataset, mrp, sim)
    scenarios = run_scenarios(
        dataset, mrp, seeds=tuple(range(1, inputs.runs + 1))
    )

    progress.progress(92, text="⑥ 生成图表")
    theme = get_theme("dark")
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    figures = {
        "gantt": charts.plot_arrival_gantt(sim.records, FIGURE_DIR / "gantt.png", theme),
        "wait": charts.plot_wait_histogram(sim.records, FIGURE_DIR / "wait.png", theme),
        "inventory": charts.plot_inventory_curve(
            inventory, FIGURE_DIR / "inventory.png", theme, item_ids=KEY_ITEMS
        ),
        "scenario": charts.plot_scenario_comparison(
            scenarios, FIGURE_DIR / "scenario.png", theme
        ),
        "feasibility": charts.plot_mrp_infeasible(
            kpi.infeasible_orders,
            len(mrp.planned_orders),
            FIGURE_DIR / "feasibility.png",
            theme,
        ),
    }
    progress.progress(100, text="完成")
    return {
        "dataset": dataset,
        "mrp": mrp,
        "sim": sim,
        "kpi": kpi,
        "inventory": inventory,
        "scenarios": scenarios,
        "low_level_codes": low_level_codes,
        "figures": figures,
    }


# ----------------------------------------------------------------------
# 渲染
# ----------------------------------------------------------------------
def render_results(result: dict) -> None:
    dataset = result["dataset"]
    mrp = result["mrp"]
    kpi = result["kpi"]

    st.subheader("关键指标")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("按时到货率", f"{kpi.on_time_rate * 100:.1f}%")
    col2.metric("卸货台利用率", f"{kpi.dock_utilization * 100:.1f}%")
    col3.metric("平均排队等待", f"{kpi.mean_wait_days * 24:.2f} 小时")
    col4.metric("迟到卡车", f"{kpi.late_trucks} / {kpi.total_trucks}")

    col5, col6, col7 = st.columns(3)
    col5.metric("计划订单", len(mrp.planned_orders))
    col6.metric("不可行订单", kpi.infeasible_orders)
    col7.metric("缺料代理量（件）", kpi.stockout_quantity)

    st.subheader("可视结果")
    left, right = st.columns(2)
    with left:
        st.image(str(result["figures"]["gantt"]), caption="到货与卸货甘特图")
        st.image(str(result["figures"]["inventory"]), caption="关键零部件库存曲线")
    with right:
        st.image(str(result["figures"]["scenario"]), caption="情景对比：按时到货率")
        st.image(str(result["figures"]["wait"]), caption="卸货台排队等待分布")

    st.subheader("计算过程（中间结果）")
    with st.expander("① 低层码（BOM 最深层次）", expanded=False):
        table = [
            {"物料": item_id, "名称": dataset.items[item_id].name, "低层码": code}
            for item_id, code in sorted(
                result["low_level_codes"].items(), key=lambda pair: (pair[1], pair[0])
            )
        ]
        st.dataframe(table, use_container_width=True)

    with st.expander("② MRP 计划订单（前 20 条）", expanded=False):
        rows = [
            {
                "物料": order.item_id,
                "接收期": order.receipt_period,
                "下达期": order.release_period,
                "数量": order.quantity,
                "可行": "是" if order.feasible else "否",
            }
            for order in mrp.planned_orders[:20]
        ]
        st.dataframe(rows, use_container_width=True)

    with st.expander("③ 情景对比明细", expanded=False):
        rows = [
            {
                "情景": summary.name,
                "说明": summary.description,
                "按时率": f"{summary.on_time_rate * 100:.1f}%",
                "利用率": f"{summary.dock_utilization * 100:.1f}%",
                "平均等待(小时)": f"{summary.mean_wait_days * 24:.2f}",
                "迟到(辆)": f"{summary.late_trucks:.1f}",
            }
            for summary in result["scenarios"]
        ]
        st.dataframe(rows, use_container_width=True)


# ----------------------------------------------------------------------
# 页面
# ----------------------------------------------------------------------
def main() -> None:
    st.set_page_config(
        page_title="MRP 入厂物流仿真",
        page_icon="🤖",
        layout="wide",
    )
    st.title("基于 MRP 的扫地机器人零部件入厂物流调度与仿真")
    st.caption(
        "调整左侧**决策参数**，点击「开始仿真」。到货延误与卸货时长属于**不可控的环境随机因素**，"
        "由程序在每次运行时抽样，不提供人工设定。"
    )

    with st.sidebar:
        st.header("决策参数（可控）")
        dock_count = st.slider("卸货台数量", 1, 4, 2)
        buffer_weeks = st.select_slider("提前期缓冲（周）", options=[0, 1, 2], value=0)
        lot_rule = st.radio("批量规则", ["FOQ（固定批量）", "LFL（逐批）"], horizontal=True)
        lot_scale = st.slider("批量大小倍数", 0.5, 2.0, 1.0, 0.5)
        safety_scale = st.slider("安全库存倍数", 0.0, 2.0, 1.0, 0.5)
        demand_scale = st.slider("需求缩放", 0.5, 1.5, 1.0, 0.1)
        runs = st.slider("重复运行次数（取平均）", 1, 10, 5)
        seed = st.number_input("随机种子", min_value=1, max_value=99999, value=42)

        run_clicked = st.button("开始仿真", type="primary", use_container_width=True)

        st.divider()
        st.header("环境参数（不可控）")
        st.caption("到货延误：均值 6 小时、标准差 12 小时")
        st.caption("卸货时长：均值 45 分钟、标准差 10 分钟")
        st.caption("以上由供应商与路况决定，每次运行随机抽样。")

    if "result" not in st.session_state:
        st.session_state.result = None

    if run_clicked:
        inputs = UserInputs(
            dock_count=dock_count,
            buffer_weeks=int(buffer_weeks),
            lot_rule="FOQ" if lot_rule.startswith("FOQ") else "LFL",
            lot_scale=lot_scale,
            safety_scale=safety_scale,
            demand_scale=demand_scale,
            runs=runs,
            seed=int(seed),
        )
        progress = st.progress(0, text="准备中")
        try:
            st.session_state.result = run_pipeline(inputs, progress)
        finally:
            progress.empty()

    if st.session_state.result is None:
        st.info("在左侧调整参数后，点击「开始仿真」。")
    else:
        render_results(st.session_state.result)


if __name__ == "__main__":
    main()
