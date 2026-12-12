"""生成课程答辩 PPT（25 页）。

用法：
    python scripts/build_ppt.py

风格：浅色学术风，章节过渡页、卡片式指标、统一页脚页码。
"""

from __future__ import annotations

import os
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
FIGURE_DIR = ROOT / "figures" / "light"
OUTPUT = ROOT / "答辩PPT.pptx"
AUTHOR = os.environ.get("DOC_AUTHOR", "（姓名）")
STUDENT_ID = os.environ.get("DOC_ID", "（学号）")

FONT = "微软雅黑"
DARK = RGBColor(0x1A, 0x1A, 0x2E)
MUTED = RGBColor(0x5A, 0x5F, 0x7A)
ACCENT = RGBColor(0x00, 0x77, 0xB6)
ACCENT_LIGHT = RGBColor(0xE8, 0xF1, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BG = RGBColor(0xF7, 0xF9, 0xFC)
FOOTER_TEXT = "基于 MRP 的入厂物流调度与可执行性分析"


def _run(paragraph, text, size, color, bold=False):
    run = paragraph.add_run()
    run.text = text
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold


def _text(slide, left, top, width, height, text, size, color, bold=False,
          align=PP_ALIGN.LEFT, line_spacing=1.15):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.line_spacing = line_spacing
    _run(paragraph, text, size, color, bold)
    return box


def _bullets(slide, left, top, width, height, items, size=17):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(9)
        paragraph.line_spacing = 1.25
        _run(paragraph, f"· {item}", size, DARK)


def _bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _rect(slide, left, top, width, height, color, shape=MSO_SHAPE.RECTANGLE):
    rect = slide.shapes.add_shape(shape, Inches(left), Inches(top), Inches(width), Inches(height))
    rect.fill.solid()
    rect.fill.fore_color.rgb = color
    rect.line.fill.background()
    return rect


def _footer(slide, page: int):
    _rect(slide, 0.0, 7.05, 13.333, 0.02, ACCENT_LIGHT)
    _text(slide, 0.8, 7.12, 9.0, 0.3, FOOTER_TEXT, 10, MUTED)
    _text(slide, 11.5, 7.12, 1.0, 0.3, f"{page:02d}", 10, MUTED, align=PP_ALIGN.RIGHT)


def _content_title(slide, number: str, title: str):
    _text(slide, 0.8, 0.42, 0.7, 0.5, number, 16, ACCENT, bold=True)
    _text(slide, 1.45, 0.38, 11.0, 0.7, title, 27, DARK, bold=True)
    _rect(slide, 0.82, 1.12, 1.4, 0.07, ACCENT)


def _section_divider(prs, number: str, title: str, subtitle: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, DARK)
    _text(slide, 0.9, 2.0, 3.0, 1.3, number, 80, ACCENT, bold=True)
    _text(slide, 0.95, 3.3, 10.5, 0.9, title, 36, WHITE, bold=True)
    _text(slide, 0.95, 4.25, 10.5, 0.5, subtitle, 16, RGBColor(0xB8, 0xC4, 0xD4))
    _rect(slide, 11.0, 1.6, 1.6, 1.6, RGBColor(0x22, 0x2A, 0x44), MSO_SHAPE.OVAL)
    _rect(slide, 11.9, 4.8, 1.1, 1.1, RGBColor(0x22, 0x2A, 0x44), MSO_SHAPE.OVAL)
    return slide


def _metric_cards(slide, cards, top=1.6):
    """卡片式指标：cards = [(label, value, note), ...]"""
    width = 11.7 / len(cards)
    for index, (label, value, note) in enumerate(cards):
        left = 0.8 + index * width
        card = _rect(slide, left, top, width - 0.25, 1.55, WHITE)
        card.line.color.rgb = ACCENT_LIGHT
        card.line.width = Pt(1)
        _text(slide, left + 0.18, top + 0.12, width - 0.55, 0.3, label, 12, MUTED)
        _text(slide, left + 0.18, top + 0.5, width - 0.55, 0.6, value, 30, ACCENT, bold=True)
        if note:
            _text(slide, left + 0.18, top + 1.15, width - 0.55, 0.3, note, 10, MUTED)


def build() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    page = 0

    def add_page():
        nonlocal page
        page += 1
        return page

    # 1 封面
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, BG)
    _rect(slide, 11.2, 0.0, 2.13, 7.5, ACCENT_LIGHT)
    _rect(slide, 11.55, 1.0, 1.2, 1.2, ACCENT, MSO_SHAPE.OVAL)
    _rect(slide, 11.1, 5.6, 0.9, 0.9, RGBColor(0x9F, 0xC5, 0xE8), MSO_SHAPE.OVAL)
    _text(slide, 0.9, 1.7, 10.0, 0.9, "基于 MRP 系统的扫地机器人零部件", 34, DARK, bold=True)
    _text(slide, 0.9, 2.6, 10.0, 0.9, "入厂物流调度与可执行性分析", 34, DARK, bold=True)
    _text(slide, 0.9, 3.65, 10.0, 0.5, "—— 以 Python 程序演示为例", 19, MUTED)
    _rect(slide, 0.92, 4.5, 1.4, 0.07, ACCENT)
    _text(slide, 0.9, 5.2, 6.0, 0.4, f"{AUTHOR}    {STUDENT_ID}", 17, DARK)
    _text(slide, 0.9, 5.7, 6.0, 0.4, "《企业管理》课程大作业", 13, MUTED)
    add_page()

    # 2 目录
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _text(slide, 0.8, 0.45, 4.0, 0.7, "目 录", 30, DARK, bold=True)
    _rect(slide, 0.82, 1.15, 1.3, 0.07, ACCENT)
    entries = [
        ("01", "研究背景与问题"),
        ("02", "理论基础与文献"),
        ("03", "模型构建"),
        ("04", "程序实现与验证"),
        ("05", "结果分析"),
        ("06", "管理启示"),
        ("07", "结论与局限"),
    ]
    for index, (number, title) in enumerate(entries):
        column = index // 4
        row = index % 4
        left = 0.9 + column * 6.0
        top = 1.6 + row * 1.25
        _text(slide, left, top, 0.9, 0.6, number, 20, ACCENT, bold=True)
        _text(slide, left + 0.8, top + 0.02, 4.8, 0.6, title, 19, DARK)
    _footer(slide, add_page())

    # 3 研究背景
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "01", "研究背景")
    _bullets(slide, 0.9, 1.5, 6.2, 4.8, [
        "扫地机器人需求季节波动，多品种小批量生产",
        "MRP 以 MPS 为驱动，按 BOM 展开零部件需求",
        "MRP 依赖两个隐含假设：能力无限、提前期确定",
        "入厂物流存在供应商延迟、运输波动、卸货排队",
        "计划给出的“应当如何”与执行“能否兑现”存在差距",
    ])
    _rect(slide, 7.4, 1.6, 5.1, 3.4, ACCENT_LIGHT)
    _text(slide, 7.65, 1.85, 4.6, 0.4, "核心矛盾", 13, ACCENT, bold=True)
    _text(slide, 7.65, 2.35, 4.6, 2.2,
          "MRP 假设物料按计划可用；\n入厂物流决定物料能否按时可用。", 20, DARK)
    _footer(slide, add_page())

    # 4 研究问题与目标
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "01", "研究问题与目标")
    _text(slide, 0.9, 1.6, 5.6, 0.4, "研究问题", 15, ACCENT, bold=True)
    _text(slide, 0.9, 2.05, 5.6, 1.8,
          "MRP 计划订单进入带有随机延误与有限卸货能力的入厂物流后，计划的可执行性如何？哪些参数有效？",
          18, DARK)
    _text(slide, 7.0, 1.6, 5.4, 0.4, "研究目标", 15, ACCENT, bold=True)
    _bullets(slide, 7.0, 2.05, 5.4, 3.5, [
        "构建含共用件的三阶 BOM 与 12 周 MPS",
        "实现按低层码展开的 MRP 引擎",
        "用离散事件模拟刻画入厂物流",
        "对比情景，识别有效管理杠杆",
    ])
    _footer(slide, add_page())

    # 5 章节过渡：理论
    _section_divider(prs, "01", "理论基础与文献", "MRP · 入厂物流 · 离散事件模拟")

    # 6 文献综述
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "02", "文献综述：三条研究脉络")
    _bullets(slide, 0.9, 1.5, 11.4, 5.2, [
        "MRP 在不确定下的行为：安全库存与安全提前期的取舍",
        "MRP 神经质：计划频繁调整的成因与抑制策略",
        "入厂物流与模拟：卡车调度、卸货资源、数字孪生",
        "不足：计划层与执行层多被分开讨论，缺少端到端视角",
    ], size=18)
    _footer(slide, add_page())

    # 7 MRP 原理
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "02", "MRP 的计算逻辑")
    _bullets(slide, 0.9, 1.5, 6.2, 4.8, [
        "输入：主生产计划、物料清单、库存记录",
        "毛需求 = 独立需求 + 所有父项下达量 × 用量",
        "净需求：期末可用低于安全库存时才补",
        "批量：LFL 逐批 / FOQ 固定批量",
        "下达期 = 接收期 − 提前期，落在期外即不可行",
    ])
    _rect(slide, 7.4, 1.5, 5.1, 4.6, BG)
    _text(slide, 7.65, 1.7, 4.6, 0.4, "期末可用量递推", 13, ACCENT, bold=True)
    _text(slide, 7.65, 2.2, 4.6, 3.6,
          "A(t) = A(t−1)\n        + S(t) − G(t)\n\n若 A(t) < SS：\nN(t) = SS − A(t)\nR(t) = f(N(t))",
          16, DARK, line_spacing=1.5)
    _footer(slide, add_page())

    # 8 低层码
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "02", "低层码：共用件的关键")
    _text(slide, 0.9, 1.55, 6.0, 0.4, "驱动电机 M1 同时用于两个父项", 14, MUTED)
    _text(slide, 0.9, 2.05, 5.6, 3.4,
          "R1 整机\n  ├─ A1 底盘总成\n  │    ├─ W1 驱动轮组 ─ M1（第 3 层）\n  │    └─ Z1 边刷总成 ─ M1（第 2 层）",
          15, DARK, line_spacing=1.5)
    _rect(slide, 7.2, 1.6, 5.3, 3.0, ACCENT_LIGHT)
    _text(slide, 7.45, 1.8, 4.8, 0.4, "结论", 13, ACCENT, bold=True)
    _text(slide, 7.45, 2.25, 4.8, 2.1,
          "M1 的低层码必须取 3。\n按层级展开会重复或漏算；\n按低层码处理才对。", 19, DARK)
    _footer(slide, add_page())

    # 9 章节过渡：模型
    _section_divider(prs, "03", "模型构建", "数据 · MRP 模型 · 入厂物流模型")

    # 10 模型框架
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "03", "模型框架：计划层与执行层")
    _rect(slide, 0.9, 1.7, 4.6, 1.5, ACCENT_LIGHT)
    _text(slide, 1.1, 1.85, 4.2, 0.4, "计划层", 13, ACCENT, bold=True)
    _text(slide, 1.1, 2.25, 4.2, 0.9, "MRP 引擎\n计划订单：下达期 / 接收期 / 数量", 14, DARK)
    _text(slide, 5.7, 2.35, 1.6, 0.4, "→", 28, ACCENT, bold=True, align=PP_ALIGN.CENTER)
    _rect(slide, 7.5, 1.7, 4.9, 1.5, ACCENT_LIGHT)
    _text(slide, 7.7, 1.85, 4.5, 0.4, "执行层", 13, ACCENT, bold=True)
    _text(slide, 7.7, 2.25, 4.5, 0.9, "入厂物流模拟\n卡车到达 → 排队 → 卸货 → 入库", 14, DARK)
    _bullets(slide, 0.9, 3.9, 11.4, 2.6, [
        "时间轴：MRP 的 1 周 = 7 天；计划到货日 = 下达日 + 供应商发运提前期",
        "随机性：到货延误、卸货时长，每次运行抽样",
        "判定：卸货完成晚于 MRP 接收周首日，记为迟到",
    ], size=15)
    _footer(slide, add_page())

    # 11 数据与 BOM
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "03", "数据与物料清单")
    _bullets(slide, 0.9, 1.5, 6.0, 4.8, [
        "16 个物料：1 整机、6 子装配、9 采购件",
        "12 周主生产计划，480–800 台/周",
        "采购件走公路运输，按卡车容量拆分",
        "全部数据为示教用示例数据",
        "参数集中在 CSV，可替换、可复现",
    ])
    _rect(slide, 7.2, 1.5, 5.3, 4.6, BG)
    _text(slide, 7.45, 1.7, 4.8, 0.4, "数据来源与假设", 13, ACCENT, bold=True)
    _text(slide, 7.45, 2.2, 4.8, 3.6,
          "S 公开资料：产品结构、行业做法\nA 合理假设：提前期、批量、延误\nP 参数扫描：情景对比中的变量\n\n"
          "不掌握企业真实数据，文档逐项标注来源。", 14, DARK, line_spacing=1.4)
    _footer(slide, add_page())

    # 12 MRP 计算
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "03", "MRP 计算结果")
    _metric_cards(slide, [
        ("计划订单", "157 张", "12 周内"),
        ("不可行订单", "31 张", "占 19.7%"),
        ("物料", "16 个", "全部展开"),
    ])
    _text(slide, 0.9, 3.6, 11.4, 1.2,
          "不可行订单意味着需求出现得比提前期允许的更早，计划层面已无法按常规流程完成采购。",
          17, DARK)
    _footer(slide, add_page())

    # 13 入厂物流模拟模型
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "03", "入厂物流模拟模型")
    _bullets(slide, 0.9, 1.5, 6.2, 5.0, [
        "实体：卡车（118 辆）",
        "资源：2 个卸货台，先到先服务",
        "事件：到达、获得资源、卸货完成、入库",
        "随机变量：到货延误、卸货时长",
        "随机种子固定，结果可复现",
    ])
    _rect(slide, 7.4, 1.5, 5.1, 4.6, BG)
    _text(slide, 7.65, 1.7, 4.6, 0.4, "环境参数（不可控）", 13, ACCENT, bold=True)
    _text(slide, 7.65, 2.2, 4.6, 3.6,
          "到货延误：均值 6 小时，\n标准差 12 小时\n\n卸货时长：均值 45 分钟，\n标准差 10 分钟", 15, DARK, line_spacing=1.4)
    _footer(slide, add_page())

    # 14 章节过渡：程序
    _section_divider(prs, "04", "程序实现与验证", "架构 · 算法 · 测试 · 界面")

    # 15 程序架构
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "04", "程序架构")
    _bullets(slide, 0.9, 1.5, 6.2, 5.0, [
        "Python 3.12 + SimPy + Matplotlib + Streamlit",
        "分层：数据 / 计算 / 展示 三层分离",
        "全部业务参数外置于 CSV",
        "加载即校验：引用、重复、循环、非法值",
        "源码有效行 1340+，测试 51 项",
    ])
    _rect(slide, 7.4, 1.5, 5.1, 4.6, BG)
    _text(slide, 7.65, 1.7, 4.6, 0.4, "模块职责", 13, ACCENT, bold=True)
    _text(slide, 7.65, 2.2, 4.6, 3.6,
          "domain  数据结构\nio      加载与校验\nmrp     MRP 引擎\nsim     入厂物流模拟\nkpi     指标与情景\nviz     双主题图表\napp     交互界面",
          13, DARK, line_spacing=1.5)
    _footer(slide, add_page())

    # 16 正确性验证
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "04", "正确性验证：手算对照")
    _text(slide, 0.9, 1.5, 11.4, 0.4,
          "三物料、四周期小算例，手算结果与程序逐期比对", 15, MUTED)
    _bullets(slide, 0.9, 2.1, 5.8, 4.0, [
        "R1 各期毛需求、净需求、接收量一致",
        "A1 相关需求逐层传递一致",
        "M1 初始库存、FOQ 取整、下达期一致",
        "不可行订单 {A1@1, M1@2} 标记一致",
    ], size=15)
    _rect(slide, 7.2, 1.5, 5.3, 4.6, BG)
    _text(slide, 7.45, 1.7, 4.8, 0.4, "附：测试覆盖", 13, ACCENT, bold=True)
    _text(slide, 7.45, 2.2, 4.8, 3.6,
          "BOM 循环 / 缺失引用\n批量取整 / 非法数值\n模拟可复现性\nKPI 取值范围\n共 51 项测试", 14, DARK, line_spacing=1.5)
    _footer(slide, add_page())

    # 17 交互界面
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "04", "交互界面：可控与不可控分离")
    _bullets(slide, 0.9, 1.5, 6.2, 5.0, [
        "左侧：决策参数（卸货台、缓冲、批量、库存、需求）",
        "左侧：环境参数只显示不可改",
        "右侧：进度条 → 指标卡 → 图表 → 中间结果表",
        "体现“决策者可调、环境只能抵御”的管理逻辑",
    ])
    _rect(slide, 7.4, 1.5, 5.1, 4.6, ACCENT_LIGHT)
    _text(slide, 7.65, 1.8, 4.6, 0.5, "Streamlit 交互程序", 16, ACCENT, bold=True)
    _text(slide, 7.65, 2.4, 4.6, 3.4,
          "改参数 → 点运行 → 看结果\n\n指标卡 / 甘特图 / 库存曲线\n情景对比 / 等待分布", 14, DARK, line_spacing=1.5)
    _footer(slide, add_page())

    # 18 章节过渡：结果
    _section_divider(prs, "05", "结果分析", "基准结果 · 情景对比 · 管理启示")

    # 19 基准结果
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "05", "基准结果：高缺料风险与低资源利用并存")
    _metric_cards(slide, [
        ("按时到货率", "30.5%", "36 / 118 辆"),
        ("卸货台利用率", "1.6%", "资源大量闲置"),
        ("最大排队", "1.96 h", "平均不足 7 分钟"),
    ])
    _text(slide, 0.9, 3.6, 11.4, 1.2,
          "缺料风险很高，卸货资源却几乎闲置——问题不在“卸不下来”，而在“到得太晚”。",
          18, DARK)
    if (FIGURE_DIR / "arrival_gantt.png").exists():
        slide.shapes.add_picture(str(FIGURE_DIR / "arrival_gantt.png"),
                                 Inches(7.6), Inches(4.2), width=Inches(5.0))
    _footer(slide, add_page())

    # 20 情景对比
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "05", "情景对比：瓶颈在时间而不在卸货能力")
    _bullets(slide, 0.9, 1.5, 5.0, 4.8, [
        "基准：28.5%",
        "提前期 +1 周：100%",
        "卸货台 2→3：不变",
        "平均延误 +50%：20.7%",
        "结论：时间缓冲有效",
    ], size=15)
    if (FIGURE_DIR / "scenario_comparison.png").exists():
        slide.shapes.add_picture(str(FIGURE_DIR / "scenario_comparison.png"),
                                 Inches(6.0), Inches(1.4), width=Inches(6.8))
    _footer(slide, add_page())

    # 21 管理启示
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "06", "管理启示")
    _bullets(slide, 0.9, 1.6, 11.4, 4.8, [
        "计划可行性需要执行层校验：近两成订单在计划层面就不可行",
        "缓冲策略优先于能力投资：加一周缓冲优于加卸货台",
        "不可控因素只能抵御、不能设定：延误是环境，缓冲是决策",
        "把不可行订单作为常规输出，纳入计划评审",
    ], size=17)
    _footer(slide, add_page())

    # 22 AI 交互
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "07", "AI 协作开发过程")
    _bullets(slide, 0.9, 1.6, 11.4, 4.8, [
        "对话式协作：学生提需求，AI 给方案，学生决定采纳或否决",
        "采纳：代码骨架、测试、图表、文档框架",
        "修正：模拟参数、迟到判定、延误模型、参数分组",
        "原则：AI 负责“怎么写”，学生负责“写成什么样才对”",
        "文献逐条核对 DOI，不生成无法核对的引用",
    ], size=15)
    _footer(slide, add_page())

    # 23 结论与局限
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _content_title(slide, "07", "结论与局限")
    _text(slide, 0.9, 1.55, 5.6, 0.4, "主要结论", 15, ACCENT, bold=True)
    _bullets(slide, 0.9, 2.0, 5.6, 3.8, [
        "约七成卡车迟到，近两成订单计划层面不可行",
        "瓶颈在时间而非卸货能力",
        "加一周缓冲可使按时率到 100%",
    ], size=14)
    _text(slide, 6.9, 1.55, 5.4, 0.4, "局限", 15, ACCENT, bold=True)
    _bullets(slide, 6.9, 2.0, 5.4, 3.8, [
        "示例数据，结论数值不能外推",
        "缺料用迟到到货量代理",
        "未建模检验、上架等环节",
        "情景数量有限，重复次数偏少",
    ], size=14)
    _footer(slide, add_page())

    # 24 致谢
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, BG)
    _text(slide, 1.0, 2.6, 11.3, 1.0, "感谢聆听", 44, DARK, bold=True, align=PP_ALIGN.CENTER)
    _text(slide, 1.0, 3.8, 11.3, 0.5, "敬请批评指正", 20, MUTED, align=PP_ALIGN.CENTER)
    add_page()

    # 25 问答页
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(slide, WHITE)
    _text(slide, 1.0, 2.4, 11.3, 0.8, "Q & A", 40, ACCENT, bold=True, align=PP_ALIGN.CENTER)
    _text(slide, 1.0, 3.5, 11.3, 0.5,
          "程序与数据可在 GitHub 仓库查看，所有数值均可复现", 16, MUTED, align=PP_ALIGN.CENTER)
    add_page()

    prs.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    print(f"PPT 已生成：{build()}")
