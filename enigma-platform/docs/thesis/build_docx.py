"""严格按照学校模板生成毕业论文 docx。

底稿：tpl/template.docx（学校下发的格式模板，含封面、声明页与全部样式）
内容：src/*.md 按序号拼接
产物：毕业论文.docx

用法：cd docs/thesis && python build_docx.py

Markdown 约定
-------------
# 摘　要 / # Abstract          固定页（罗马页码）
# 1　绪论                      章标题（正文页码 "- 1 -"）
# 参考文献 / # 致　谢
## 1.1 标题 / ### 1.1.1 标题
![图4-1　说明](figs/x.png)     图片，alt 文本为图题（图下方）
**表4-1　说明**                独占加粗行视为表题（表格上方）
::: eq 4-1 / 公式 / :::        公式，居中 + 右端编号
---                            忽略
| a | b |                      三线表
```...```                      代码块
^[3]                           上标引用
"""

from __future__ import annotations

import glob
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

BASE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(BASE, "tpl", "template.docx")
SRC_DIR = os.path.join(BASE, "src")
OUT = os.path.join(BASE, "毕业论文.docx")

SONG = "宋体"
TNR = "Times New Roman"
MONO = "Consolas"
KAI = "楷体"

TEXT_W_CM = 14.66  # 21 - 3.17 * 2

TITLE = "恩尼格玛密码机交互仿真与密码分析教学平台的设计与实现"

COVER_FIELDS = [
    ("姓　名", "陆光林"),
    ("学　号", "2023010127"),
    ("学　院", "工学院"),
    ("专　业", "计算机科学与技术"),
    ("导　师", "刘西莹"),
    ("职　称", "助教"),
]


# ----------------------------------------------------------------------
# 基础工具
# ----------------------------------------------------------------------
def style_run(run, cn=SONG, en=TNR, size=12, bold=None):
    run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    run.font.name = en
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    fonts.set(qn("w:ascii"), en)
    fonts.set(qn("w:hAnsi"), en)
    fonts.set(qn("w:eastAsia"), cn)


def clear_paragraph(p):
    for child in list(p._p):
        if child.tag != qn("w:pPr"):
            p._p.remove(child)


def add_field(paragraph, instr, placeholder="", cn=TNR, size=10.5, bold=None):
    run = paragraph.add_run()
    style_run(run, cn=cn, en=TNR, size=size, bold=bold)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = instr
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = placeholder
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr_el, sep, text, end):
        run._r.append(el)


def cell_text(cell, text, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER):
    cell.text = ""
    p = cell.paragraphs[0]
    p.style = "Normal"
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Cm(0)
    pf.left_indent = Cm(0)
    pf.space_before = Pt(1.5)
    pf.space_after = Pt(1.5)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    run = p.add_run(text)
    style_run(run, size=10.5, bold=bold)


def shade_paragraph(p, fill="F7F7F7"):
    ppr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def set_cell_border(cell, edge, sz):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    el = borders.find(qn(f"w:{edge}"))
    if el is None:
        el = OxmlElement(f"w:{edge}")
        borders.append(el)
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), "000000")


def clear_table_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        borders.append(el)
    tbl_pr.append(borders)


# ----------------------------------------------------------------------
# 封面与声明页（沿用模板版式，仅填内容）
# ----------------------------------------------------------------------
def fill_cover(doc):
    body = doc.element.body
    marker = None
    for i, child in enumerate(body.iterchildren()):
        if child.tag == qn("w:p"):
            text = "".join(t.text or "" for t in child.iter(qn("w:t")))
            if text.strip() == "本科生毕业论文":
                marker = i
                break
    if marker is None:
        raise RuntimeError("模板封面结构不符：未找到标题")

    paragraphs = doc.paragraphs
    # 题目行：仅留标签，题目另起一行居中（题目较长）
    title_p = paragraphs[marker + 5]
    clear_paragraph(title_p)
    pf = title_p.paragraph_format
    pf.first_line_indent = Cm(-4.6)
    pf.left_indent = Cm(4.6)
    run = title_p.add_run("题　　目")
    style_run(run, cn=KAI, en=KAI, size=20)

    title_line = doc.add_paragraph()
    title_line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tpf = title_line.paragraph_format
    tpf.first_line_indent = Cm(0)
    tpf.left_indent = Cm(0)
    tpf.space_before = Pt(6)
    tpf.space_after = Pt(12)
    run = title_line.add_run("恩尼格玛密码机交互仿真与密码分析")
    style_run(run, cn=KAI, en=KAI, size=18, bold=True)
    run.add_break()
    run = title_line.add_run("教学平台的设计与实现")
    style_run(run, cn=KAI, en=KAI, size=18, bold=True)
    title_p._p.addnext(title_line._p)

    # 题目多占一行，删掉日期前的空行以免封面溢出到第二页
    date_p = paragraphs[marker + 15]
    prev = date_p._p.getprevious()
    if prev is not None and prev.tag == qn("w:p"):
        if not "".join(t.text or "" for t in prev.iter(qn("w:t"))).strip():
            prev.getparent().remove(prev)

    for k, (label, value) in enumerate(COVER_FIELDS, start=1):
        p = paragraphs[marker + 5 + k]
        clear_paragraph(p)
        pf = p.paragraph_format
        pf.first_line_indent = Cm(-4.6)
        pf.left_indent = Cm(4.6)
        pf.tab_stops.add_tab_stop(Cm(4.6), WD_TAB_ALIGNMENT.LEFT)
        run = p.add_run(f"{label}\t{value}")
        style_run(run, cn=KAI, en=KAI, size=20)

    # 日期
    date_p = paragraphs[marker + 15]
    clear_paragraph(date_p)
    date_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = date_p.add_run("二〇二六年六月")
    style_run(run, cn=SONG, en=TNR, size=16)

    # 删除日期与分节符之间的空段，避免封面溢出到第二页
    el = date_p._p.getnext()
    while el is not None:
        nxt = el.getnext()
        if el.tag == qn("w:p"):
            ppr = el.find(qn("w:pPr"))
            if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
                break
            if not "".join(t.text or "" for t in el.iter(qn("w:t"))).strip():
                el.getparent().remove(el)
        el = nxt


def clean_declaration(doc):
    """清除模板声明页上的示例签名图、日期与高亮标记。"""
    start = None
    for i, p in enumerate(doc.paragraphs):
        if p.text.replace(" ", "") == "原创性声明":
            start = i
            break
    if start is None:
        return

    for p in doc.paragraphs[start:]:
        for drawing in p._p.findall(".//" + qn("w:drawing")):
            drawing.getparent().remove(drawing)
        for run in p.runs:
            if run.font.highlight_color is not None:
                run.font.highlight_color = None
            if run.text.startswith("202年月"):
                run.text = "　　年　　月"
            elif run.text.strip() == "日" and len(run.text) < 4:
                run.text = "　　日"


def trim_template_body(doc):
    """只保留封面与声明页，删除模板示例内容。"""
    body = doc.element.body
    children = list(body.iterchildren())
    cut = None
    sect_seen = 0
    for i, child in enumerate(children):
        ppr = child.find(qn("w:pPr")) if child.tag == qn("w:p") else None
        if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
            sect_seen += 1
            if sect_seen == 2:
                cut = i + 1
                break
    if cut is None:
        raise RuntimeError("模板结构不符：未找到声明页结束的分节符")

    for child in children[cut:]:
        if child.tag == qn("w:sectPr"):
            continue
        body.remove(child)

    # 删除声明页末尾的分节符段落，避免多出一张空白页
    end_par = children[cut - 1]
    if end_par.tag == qn("w:p"):
        body.remove(end_par)

    # 封面与声明页同属一节：清除继承的页眉页脚引用
    tail = [c for c in body.iterchildren() if c.tag == qn("w:sectPr")]
    for extra in tail[:-1]:
        body.remove(extra)
    sect = tail[-1]
    for ref in sect.findall(qn("w:headerReference")) + sect.findall(qn("w:footerReference")):
        sect.remove(ref)
    for old in sect.findall(qn("w:pgNumType")):
        sect.remove(old)
    for edge, val in (("w:top", "1418"), ("w:bottom", "1418"),
                      ("w:left", "1418"), ("w:right", "1418")):
        el = sect.find(qn(edge))
        if el is not None:
            el.set(qn("w:w"), val)


# ----------------------------------------------------------------------
# 节与页眉页脚
# ----------------------------------------------------------------------
def add_section(doc, header_text, fmt, start=None, blank_header=False):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(3.17)
    sec.right_margin = Cm(3.17)
    sec.header_distance = Cm(1.5)
    sec.footer_distance = Cm(1.75)

    sect_pr = sec._sectPr
    for old in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(old)
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:fmt"), fmt)
    if start is not None:
        pg.set(qn("w:start"), str(start))
    sect_pr.append(pg)

    sec.header.is_linked_to_previous = False
    hp = sec.header.paragraphs[0]
    hp.text = ""
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hp.paragraph_format.first_line_indent = Cm(0)
    if header_text and not blank_header:
        run = hp.add_run(header_text)
        style_run(run, cn=SONG, en=TNR, size=10.5)

    sec.footer.is_linked_to_previous = False
    fp = sec.footer.paragraphs[0]
    fp.text = ""
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.first_line_indent = Cm(0)
    add_field(fp, " PAGE ", "1")
    return sec


# ----------------------------------------------------------------------
# 行内与块
# ----------------------------------------------------------------------
INLINE = re.compile(r"(\*\*.+?\*\*|`.+?`|\^\[\d+(?:[-,，]\d+)*\]|\$[^$]+\$)")
SUB_TOKEN = re.compile(r"_\{([^}]*)\}|_([A-Za-z0-9]+)")


def add_inline(p, text, size=12, style="论文正文"):
    for token in INLINE.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = p.add_run(token[2:-2])
            style_run(run, size=size, bold=True)
        elif token.startswith("`") and token.endswith("`"):
            run = p.add_run(token[1:-1])
            style_run(run, cn=MONO, en=MONO, size=size - 1.5)
        elif token.startswith("^[") and token.endswith("]"):
            run = p.add_run(token[1:])
            style_run(run, size=size)
            run.font.superscript = True
        elif token.startswith("$") and token.endswith("$"):
            run = p.add_run(token[1:-1])
            run.font.italic = True
            style_run(run, size=size)
        else:
            run = p.add_run(token)
            style_run(run, size=size)


def add_body(doc, text):
    p = doc.add_paragraph(style="论文正文")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if text.endswith("：") or len(text) <= 12:
        p.paragraph_format.keep_with_next = True
    add_inline(p, text)


def add_reference(doc, text):
    p = doc.add_paragraph(style="参考文献内容")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    text = re.sub(r"^\[\d+\]\s*", "", text.strip())
    add_inline(p, text, size=12)


def add_heading(doc, text, level):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    text = re.sub(r"^\d+(\.\d+)*\s*", "", text.strip())
    run = p.add_run(text)
    size = {1: 16, 2: 15, 3: 14}[level]
    style_run(run, size=size, bold=True)
    return p


def add_abstract_heading(doc, text):
    p = doc.add_paragraph(style="摘要标题")
    run = p.add_run(text)
    style_run(run, size=16, bold=True)
    return p


def add_abstract_para(doc, text):
    p = doc.add_paragraph(style="摘要内容")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_inline(p, text, size=12)


def disable_numbering(p):
    """关闭段落自动编号（模板的图/表题样式带有题注编号）。"""
    ppr = p._p.get_or_add_pPr()
    for old in ppr.findall(qn("w:numPr")):
        ppr.remove(old)
    num = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl")
    ilvl.set(qn("w:val"), "0")
    numid = OxmlElement("w:numId")
    numid.set(qn("w:val"), "0")
    num.append(ilvl)
    num.append(numid)
    ppr.append(num)


def add_figure(doc, path, caption):
    p = doc.add_paragraph(style="图片")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.left_indent = Cm(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(path, width=Cm(TEXT_W_CM - 1.0))

    cap = doc.add_paragraph(style="图标题")
    disable_numbering(cap)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.first_line_indent = Cm(0)
    cap.paragraph_format.left_indent = Cm(0)
    run = cap.add_run(caption)
    style_run(run, cn="黑体", en=TNR, size=10.5)


def add_table_caption(doc, text):
    p = doc.add_paragraph(style="表标题")
    disable_numbering(p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text.strip("*"))
    style_run(run, cn="黑体", en=TNR, size=10.5)


def _disp_len(text):
    return sum(2 if ord(ch) > 127 else 1 for ch in text)


def _column_widths(rows, total_cm, ncols):
    desired = []
    for j in range(ncols):
        longest = max((_disp_len(r[j]) for r in rows if j < len(r)), default=4)
        desired.append(longest * 0.19 + 0.7)
    k = total_cm / sum(desired)
    widths = [d * k for d in desired]
    min_w = 1.8
    for _ in range(4):
        deficit = sum(max(0.0, min_w - w) for w in widths)
        if deficit <= 0.01:
            break
        flexible = [i for i, w in enumerate(widths) if w > min_w]
        widths = [max(w, min_w) for w in widths]
        extra = sum(widths) - total_cm
        if extra <= 0 or not flexible:
            break
        fsum = sum(widths[i] for i in flexible)
        for i in flexible:
            widths[i] -= extra * widths[i] / fsum
    diff = total_cm - sum(widths)
    if abs(diff) > 0.01:
        idx = max(range(ncols), key=lambda i: widths[i])
        widths[idx] += diff
    return widths


def add_table(doc, rows):
    header, body = rows[0], rows[1:]
    ncols = len(header)
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.allow_autofit = False
    clear_table_borders(table)

    widths = _column_widths(rows, TEXT_W_CM, ncols)
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(old)
    tbl_w = OxmlElement("w:tblW")
    tbl_w.set(qn("w:type"), "dxa")
    tbl_w.set(qn("w:w"), str(int(round(sum(widths) * 567))))
    tbl_pr.insert(0, tbl_w)

    mar = OxmlElement("w:tblCellMar")
    for edge, val in (("top", "30"), ("bottom", "30"), ("left", "60"), ("right", "60")):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:w"), val)
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tbl_pr.append(mar)

    grid = table._tbl.find(qn("w:tblGrid"))
    if grid is not None:
        for col, w in zip(grid.findall(qn("w:gridCol")), widths):
            col.set(qn("w:w"), str(int(round(w * 567))))
    for row in table.rows:
        for j, cell in enumerate(row.cells):
            cell.width = Cm(widths[j])

    for j, text in enumerate(header):
        cell_text(table.rows[0].cells[j], text, bold=True)
    for i, row in enumerate(body, start=1):
        for j, text in enumerate(row):
            align = WD_ALIGN_PARAGRAPH.LEFT if j == 0 and len(text) > 8 else WD_ALIGN_PARAGRAPH.CENTER
            cell_text(table.rows[i].cells[j], text, align=align)

    for row in table.rows[:-1]:
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True
    table.rows[-1]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    n = len(rows)
    for j in range(ncols):
        set_cell_border(table.rows[0].cells[j], "top", 12)
        set_cell_border(table.rows[0].cells[j], "bottom", 6)
        set_cell_border(table.rows[n - 1].cells[j], "bottom", 12)

    spacer = doc.add_paragraph(style="论文正文")
    spacer.paragraph_format.first_line_indent = Cm(0)
    spacer.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    run = spacer.add_run("")
    style_run(run, size=6)


def add_equation(doc, body, number):
    p = doc.add_paragraph(style="公式")
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    pf = p.paragraph_format
    pf.tab_stops.add_tab_stop(Cm(TEXT_W_CM / 2), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Cm(TEXT_W_CM), WD_TAB_ALIGNMENT.RIGHT)
    run = p.add_run("\t")
    style_run(run, size=12)

    pos = 0
    for m in SUB_TOKEN.finditer(body):
        if m.start() > pos:
            run = p.add_run(body[pos:m.start()])
            style_run(run, size=12)
        sub = m.group(1) if m.group(1) is not None else m.group(2)
        run = p.add_run(sub)
        style_run(run, size=12)
        run.font.subscript = True
        pos = m.end()
    if pos < len(body):
        run = p.add_run(body[pos:])
        style_run(run, size=12)

    run = p.add_run("\t" + f"（{number}）")
    style_run(run, size=12)


def add_code(doc, lines):
    for line in lines:
        p = doc.add_paragraph(style="论文正文")
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(0.6)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        shade_paragraph(p)
        run = p.add_run(line if line else " ")
        style_run(run, cn=MONO, en=MONO, size=9)


def add_toc(doc):
    p = doc.add_paragraph(style="目录标题")
    p.paragraph_format.first_line_indent = Cm(0)
    ppr = p._p.get_or_add_pPr()
    outline = OxmlElement("w:outlineLvl")
    outline.set(qn("w:val"), "9")
    ppr.append(outline)
    run = p.add_run("目 录")
    style_run(run, size=16, bold=True)

    p = doc.add_paragraph(style="toc 1")
    p.paragraph_format.first_line_indent = Cm(0)
    add_field(
        p,
        ' TOC \\o "1-3" \\t "摘要标题,1,参考文献标题,1,致谢标题,1" \\h \\z \\u ',
        "（在 Word 中按 Ctrl+A、F9 更新域生成目录）",
        cn=SONG,
        size=10.5,
    )


# ----------------------------------------------------------------------
# Markdown 解析
# ----------------------------------------------------------------------
def parse_table(lines, start):
    rows = []
    i = start
    while i < len(lines) and lines[i].strip().startswith("|"):
        raw = lines[i].strip().strip("|")
        cells = [c.strip() for c in raw.split("|")]
        if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            rows.append(cells)
        i += 1
    return rows, i


def build():
    files = sorted(glob.glob(os.path.join(SRC_DIR, "*.md")))
    lines = []
    for path in files:
        with open(path, encoding="utf-8") as fh:
            lines.extend(fh.read().splitlines())
        lines.append("")

    doc = Document(TEMPLATE)
    trim_template_body(doc)
    fill_cover(doc)
    clean_declaration(doc)

    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        update = OxmlElement("w:updateFields")
        update.set(qn("w:val"), "true")
        settings.append(update)

    state = {"numbered": False, "refs": False, "mode": "body"}
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped or stripped == "---":
            i += 1
            continue

        if stripped.startswith("# "):
            title = stripped[2:].strip()
            plain = title.replace("　", "").replace(" ", "")
            if plain == "摘要":
                add_section(doc, "摘 要", "upperRoman", start=1)
                add_abstract_heading(doc, "摘 要")
                state["mode"] = "abstract"
            elif plain == "Abstract":
                add_section(doc, "Abstract", "upperRoman")
                add_abstract_heading(doc, "Abstract")
                state["mode"] = "abstract"
            elif plain == "参考文献":
                add_section(doc, "参考文献", "numberInDash")
                p = doc.add_paragraph(style="参考文献标题")
                run = p.add_run("参考文献")
                style_run(run, size=16, bold=True)
                state["mode"] = "refs"
                state["refs"] = True
            elif plain == "致谢":
                add_section(doc, "致 谢", "numberInDash")
                p = doc.add_paragraph(style="致谢标题")
                run = p.add_run("致 谢")
                style_run(run, size=16, bold=True)
                state["mode"] = "body"
            elif plain == "目录":
                pass
            else:
                if not state["numbered"]:
                    add_section(doc, "目 录", "upperRoman")
                    add_toc(doc)
                add_section(doc, re.sub(r"^\d+\s*", "", title), "numberInDash",
                            start=1 if not state["numbered"] else None)
                state["numbered"] = True
                state["mode"] = "body"
                add_heading(doc, title, 1)
            i += 1
            continue

        m = re.match(r"^(#{2,3})\s+(.*)$", stripped)
        if m:
            add_heading(doc, m.group(2).strip(), len(m.group(1)))
            i += 1
            continue

        m = re.match(r"^!\[(.+?)\]\((.+?)\)$", stripped)
        if m:
            add_figure(doc, os.path.join(BASE, m.group(2)), m.group(1))
            i += 1
            continue

        if stripped.startswith("::: eq"):
            number = stripped.split()[-1]
            i += 1
            body = []
            while i < len(lines) and lines[i].strip() != ":::":
                body.append(lines[i].strip())
                i += 1
            add_equation(doc, " ".join(body), number)
            i += 1
            continue

        if stripped.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i].rstrip())
                i += 1
            add_code(doc, code)
            i += 1
            continue

        if stripped.startswith("|"):
            rows, i = parse_table(lines, i)
            add_table(doc, rows)
            continue

        if stripped.startswith("**表") and stripped.endswith("**"):
            add_table_caption(doc, stripped)
            i += 1
            continue

        if state["refs"] and re.match(r"^\[\d+\]", stripped):
            add_reference(doc, stripped)
            i += 1
            continue

        if state["mode"] == "abstract":
            add_abstract_para(doc, stripped)
        else:
            add_body(doc, stripped)
        i += 1

    doc.save(OUT)
    print("已生成", OUT)


if __name__ == "__main__":
    build()
