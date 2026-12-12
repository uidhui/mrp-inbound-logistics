"""生成课程大作业 Word 文档（按学校《本科生毕业设计（论文）撰写规范》）。

用法：
    python scripts/build_doc.py

排版要点：
- A4，上/左 25mm，下/右 20mm；
- 章标题（第N章）小 2 号黑体居中，节标题 3 号/小 3 号黑体；
- 正文小 4 号宋体，固定行距 20pt；
- 表题图题五号宋体；表格不加左右边线；
- 参考文献五号宋体，行距 17pt，段前 3pt、段后 30pt；
- 正文中的 [n] 为上标超链接，可跳转到文末文献；
- 前置部分（摘要、目录）与正文分节，页码分别编排；
- 目录为 TOC 域，Word 中更新域后生成。
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
FIGURE_DIR = ROOT / "figures" / "light"
# 姓名、学号、输出文件名从环境变量读取，避免个人信息进入仓库
AUTHOR = os.environ.get("DOC_AUTHOR", "（姓名）")
STUDENT_ID = os.environ.get("DOC_ID", "（学号）")
OUTPUT = ROOT / os.environ.get("DOC_OUTPUT", "报告.docx")

CITATION_PATTERN = re.compile(r"(\[\d+(?:\s*[,，\-–]\s*\d+)*\])")

BODY_FONT = "宋体"
HEADING_FONT = "黑体"
BODY_SIZE = Pt(12)          # 小四
CAPTION_SIZE = Pt(10.5)     # 五号


def _set_font(run, name: str = BODY_FONT, size: Pt | None = None, bold: bool = False) -> None:
    run.font.name = name
    run.font.bold = bold
    if size is not None:
        run.font.size = size
    element = run._element
    rpr = element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), name)


def _fixed_line_spacing(paragraph, points: float) -> None:
    paragraph.paragraph_format.line_spacing = Pt(points)
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY


def _add_citation_link(paragraph, number: int) -> None:
    """正文中的上标引用，超链接到参考文献书签。"""
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("w:anchor"), f"_Ref{number}")
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rfonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia"):
        rfonts.set(qn(attr), BODY_FONT)
    rpr.append(rfonts)
    vert = OxmlElement("w:vertAlign")
    vert.set(qn("w:val"), "superscript")
    rpr.append(vert)
    run.append(rpr)
    text = OxmlElement("w:t")
    text.text = f"[{number}]"
    run.append(text)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def _add_citation_aware_runs(paragraph, text: str, size: Pt = BODY_SIZE) -> None:
    position = 0
    for match in CITATION_PATTERN.finditer(text):
        if match.start() > position:
            run = paragraph.add_run(text[position : match.start()])
            _set_font(run, name=BODY_FONT, size=size)
        inner = match.group()[1:-1]
        for token in re.split(r"[,，\-–]", inner):
            token = token.strip()
            if token.isdigit():
                _add_citation_link(paragraph, int(token))
        position = match.end()
    if position < len(text):
        run = paragraph.add_run(text[position:])
        _set_font(run, name=BODY_FONT, size=size)


def add_heading(doc: Document, text: str, level: int) -> None:
    try:
        paragraph = doc.add_paragraph(style=f"Heading {level}")
    except KeyError:
        paragraph = doc.add_paragraph()
    paragraph.paragraph_format.keep_with_next = True
    paragraph.paragraph_format.space_before = Pt(0)
    if level == 1:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        size, after = Pt(18), Pt(30)   # 小2号
    elif level == 2:
        size, after = Pt(16), Pt(21)   # 3号
    else:
        size, after = Pt(15), Pt(13)   # 小3号
    paragraph.paragraph_format.space_after = after
    run = paragraph.add_run(text)
    _set_font(run, name=HEADING_FONT, size=size, bold=True)
    run.font.color.rgb = RGBColor(0, 0, 0)


def add_paragraph(doc: Document, text: str, indent: bool = True, size: Pt = BODY_SIZE) -> None:
    paragraph = doc.add_paragraph()
    _fixed_line_spacing(paragraph, 20)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    if indent:
        paragraph.paragraph_format.first_line_indent = Pt(24)
    _add_citation_aware_runs(paragraph, text, size=size)


def add_bullets(doc: Document, items: list[str]) -> None:
    for item in items:
        paragraph = doc.add_paragraph(style="List Bullet")
        _fixed_line_spacing(paragraph, 20)
        _add_citation_aware_runs(paragraph, item, size=BODY_SIZE)


def _set_table_borders(table) -> None:
    """表格只保留上下和内部横线，去掉左右边线。"""
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "bottom", "insideH"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "000000")
        borders.append(element)
    for edge in ("left", "right", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "none")
        borders.append(element)
    tbl_pr.append(borders)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], caption: str) -> None:
    caption_par = doc.add_paragraph()
    caption_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_par.paragraph_format.keep_with_next = True
    run = caption_par.add_run(caption)
    _set_font(run, name=BODY_FONT, size=CAPTION_SIZE, bold=False)

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        cell.text = ""
        run = cell.paragraphs[0].add_run(header)
        _set_font(run, name=BODY_FONT, size=CAPTION_SIZE, bold=True)
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = ""
            run = cells[index].paragraphs[0].add_run(str(value))
            _set_font(run, name=BODY_FONT, size=CAPTION_SIZE)

    for row in table.rows:
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
    for row in table.rows[:-1]:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = True

    _set_table_borders(table)
    doc.add_paragraph()


def add_figure(doc: Document, filename: str, caption: str, width_cm: float = 14.0) -> None:
    path = FIGURE_DIR / filename
    if not path.exists():
        add_paragraph(doc, f"[缺少图片：{filename}]", indent=False)
        return
    doc.add_picture(str(path), width=Cm(width_cm))
    doc.paragraphs[-1].paragraph_format.keep_with_next = True
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_par = doc.add_paragraph()
    caption_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = caption_par.add_run(caption)
    _set_font(run, name=BODY_FONT, size=CAPTION_SIZE)


def add_page_break(doc: Document) -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def _add_field(paragraph, instruction: str, placeholder: str) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder_text = OxmlElement("w:t")
    placeholder_text.text = placeholder
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(separate)
    run._r.append(placeholder_text)
    run._r.append(end)


def _add_english_abstract(doc: Document) -> None:
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run(
        "MRP-Based Inbound Logistics Scheduling and Simulation for "
        "Robot Vacuum Cleaner Components: A Python Demonstration"
    )
    _set_font(run, name="Arial Black", size=Pt(15), bold=True)

    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = heading.add_run("Abstract")
    _set_font(run, name="Arial Black", size=Pt(14), bold=True)

    paragraphs = [
        "Material Requirements Planning (MRP) drives the demand of multi-level components from the "
        "master production schedule, and then back-schedules planned orders according to inventory "
        "and lead times. The logic is rigorous at the planning level, yet it relies on two implicit "
        "assumptions: unlimited capacity and deterministic lead time. In reality, inbound logistics "
        "involves supplier delays, transport variability and dock queues, which make actual arrivals "
        "deviate from the MRP assumption and cause either shortages or excess inventory. "
        "This paper investigates the executability of MRP plans under stochastic inbound logistics "
        "and identifies the parameters that actually matter.",

        "A three-level bill of materials with sixteen items is constructed for a robot vacuum cleaner, "
        "in which the drive motor is shared by the wheel assembly and the side-brush assembly, giving "
        "a low-level code of three and serving as a test case for shared-component demand aggregation. "
        "An MRP engine is implemented in Python, expanding requirements strictly by low-level code, and "
        "its correctness is verified period by period against a hand-calculated example. Planned orders "
        "are then split into 118 truckloads and fed into a SimPy discrete-event simulation covering "
        "supplier dispatch, truck arrival, dock queueing, unloading and warehousing, with arrival delay "
        "and unloading time sampled as environmental random variables at every run. Five scenarios "
        "compare lead-time buffer, dock count and delay level.",

        "Under the baseline of zero time buffer, only 30.5% of trucks arrive on time, while dock "
        "utilization is merely 1.6% and the average queueing wait is below seven minutes. Adding one "
        "week of supplier lead time raises the on-time rate to 100%; increasing docks from two to three "
        "leaves the on-time rate unchanged and only dilutes utilization from 1.6% to 1.1%; a 50% "
        "increase in average delay lowers the on-time rate to 20.7%. The conclusion is that, within "
        "this parameter range, the bottleneck of inbound logistics is time rather than capacity, so "
        "management effort should be directed to compressing the supply cycle and setting time buffers "
        "instead of expanding unloading facilities. In addition, nearly one fifth of the planned orders "
        "are infeasible at the planning level, which suggests that plan feasibility should be reported "
        "as a routine output of MRP rather than treated as an ignored exception.",
    ]
    for text in paragraphs:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Pt(24)
        _fixed_line_spacing(paragraph, 20)
        run = paragraph.add_run(text)
        _set_font(run, name="Times New Roman", size=Pt(12))

    keywords = doc.add_paragraph()
    run = keywords.add_run(
        "Key words: MRP; inbound logistics; discrete event simulation; SimPy; Python"
    )
    _set_font(run, name="Arial Black", size=Pt(12))


def add_toc(doc: Document) -> None:
    heading_par = doc.add_paragraph()
    heading_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    heading_par.paragraph_format.space_before = Pt(12)
    heading_par.paragraph_format.space_after = Pt(12)
    run = heading_par.add_run("目  录")
    _set_font(run, name=HEADING_FONT, size=Pt(16), bold=True)

    paragraph = doc.add_paragraph()
    _add_field(
        paragraph,
        'TOC \\o "1-2" \\h \\z \\u',
        "（在 Word 中右键此处选择“更新域”，即可生成带页码的目录）",
    )
    add_page_break(doc)


def add_references(doc: Document, references: list[str]) -> None:
    add_heading(doc, "参考文献", 1)
    for index, reference in enumerate(references, start=1):
        paragraph = doc.add_paragraph()
        _fixed_line_spacing(paragraph, 17)
        paragraph.paragraph_format.space_before = Pt(3)
        paragraph.paragraph_format.space_after = Pt(30)
        bookmark_start = OxmlElement("w:bookmarkStart")
        bookmark_start.set(qn("w:id"), str(index))
        bookmark_start.set(qn("w:name"), f"_Ref{index}")
        paragraph._p.append(bookmark_start)
        run = paragraph.add_run(f"[{index}] {reference}")
        _set_font(run, name=BODY_FONT, size=CAPTION_SIZE)
        bookmark_end = OxmlElement("w:bookmarkEnd")
        bookmark_end.set(qn("w:id"), str(index))
        paragraph._p.append(bookmark_end)


def _set_page_number_format(section, fmt: str, start: int | None = None) -> None:
    """设置某节的页码格式（lowerRoman / decimal）与起始值。"""
    sect_pr = section._sectPr
    pg_num_type = sect_pr.find(qn("w:pgNumType"))
    if pg_num_type is None:
        pg_num_type = OxmlElement("w:pgNumType")
        sect_pr.append(pg_num_type)
    pg_num_type.set(qn("w:fmt"), fmt)
    if start is not None:
        pg_num_type.set(qn("w:start"), str(start))


def _add_page_number(doc: Document) -> None:
    """页脚居中插入页码（PAGE 域）。"""
    section = doc.sections[0]
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)
    _set_font(run, name=BODY_FONT, size=Pt(9))


def build() -> Path:
    from doc_content_part1 import BLOCKS as BLOCKS1
    from doc_content_part2 import BLOCKS as BLOCKS2
    from doc_content_part3 import BLOCKS as BLOCKS3
    from doc_content_part4 import REFERENCES

    doc = Document()

    section = doc.sections[0]
    section.page_height = Cm(29.7)
    section.page_width = Cm(21.0)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.0)
    # 前置部分（封面、摘要、目录）页码用罗马数字，单独编排
    _set_page_number_format(section, "lowerRoman", 1)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(60)
    run = title.add_run("基于 MRP 系统的扫地机器人零部件")
    _set_font(run, name=HEADING_FONT, size=Pt(16), bold=True)

    title2 = doc.add_paragraph()
    title2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title2.add_run("入厂物流调度与可执行性分析——以 Python 程序演示为例")
    _set_font(run, name=HEADING_FONT, size=Pt(16), bold=True)

    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = info.add_run(f"姓名：{AUTHOR}    学号：{STUDENT_ID}")
    _set_font(run, name=BODY_FONT, size=Pt(14))

    add_page_break(doc)

    abstract_title = doc.add_paragraph()
    abstract_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = abstract_title.add_run("摘  要")
    _set_font(run, name=HEADING_FONT, size=Pt(14), bold=True)

    from doc_content_part1 import ABSTRACT

    add_paragraph(doc, ABSTRACT, indent=True)

    keywords = doc.add_paragraph()
    run = keywords.add_run("关键词：MRP；入厂物流；离散事件模拟；SimPy；Python")
    _set_font(run, name=HEADING_FONT, size=Pt(12), bold=True)

    add_page_break(doc)
    _add_english_abstract(doc)
    add_page_break(doc)
    add_toc(doc)

    body_section = doc.add_section(WD_SECTION.NEW_PAGE)
    # 正文页码从 1 开始，阿拉伯数字
    _set_page_number_format(body_section, "decimal", 1)

    for blocks in (BLOCKS1, BLOCKS2, BLOCKS3):
        for block in blocks:
            kind = block[0]
            if kind == "h1":
                add_heading(doc, block[1], 1)
            elif kind == "h2":
                add_heading(doc, block[1], 2)
            elif kind == "h3":
                add_heading(doc, block[1], 3)
            elif kind == "p":
                add_paragraph(doc, block[1])
            elif kind == "bullets":
                add_bullets(doc, block[1])
            elif kind == "table":
                add_table(doc, block[1], block[2], block[3])
            elif kind == "figure":
                add_figure(doc, block[1], block[2])
            else:
                raise ValueError(f"未知块类型：{kind}")

    add_references(doc, REFERENCES)
    _add_page_number(doc)
    doc.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    path = build()
    print(f"文档已生成：{path}")
