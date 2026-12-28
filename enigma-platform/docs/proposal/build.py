# -*- coding: utf-8 -*-
"""把内容填进学校模板的表格，生成选题报告 + 开题报告。

用法：
    python docs/proposal/build.py

模板来自 选题开题-付灵波.doc（已另存为 tmp/template.docx），
只替换单元格里的文字，表格线、页眉页脚、封面版式都保持原样。
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

import content as C

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TEMPLATE = os.path.join(ROOT, "..", "tmp", "template.docx")
OUT_DOCX = os.path.join(HERE, "选题开题报告.docx")

SONG = "宋体"
LATIN = "Times New Roman"


def style_run(run, size=12, bold=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = LATIN
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(fonts)
    fonts.set(qn("w:eastAsia"), SONG)
    fonts.set(qn("w:ascii"), LATIN)
    fonts.set(qn("w:hAnsi"), LATIN)


def fill_cell(cell, blocks):
    """清空单元格后按 blocks 重建段落。"""
    for p in list(cell.paragraphs):
        p._p.getparent().remove(p._p)

    for kind, text in blocks:
        p = cell.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.5
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)

        if kind == "label":
            pf.first_line_indent = Cm(0)
            pf.space_before = Pt(3)
            run = p.add_run(text)
            style_run(run, 12, True)
        elif kind == "sub":
            pf.first_line_indent = Cm(0.85)
            pf.space_before = Pt(6)
            run = p.add_run(text)
            style_run(run, 12, True)
        elif kind == "body":
            pf.first_line_indent = Cm(0.85)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            run = p.add_run(text)
            style_run(run, 12)
        elif kind == "line":
            pf.first_line_indent = Cm(0)
            pf.line_spacing = 1.0
            run = p.add_run(text)
            style_run(run, 10.5)
        elif kind == "ref":
            pf.line_spacing = 1.1
            pf.first_line_indent = Cm(-0.75)
            pf.left_indent = Cm(0.75)
            run = p.add_run(text)
            style_run(run, 10)


def replace_cover(doc):
    ps = doc.paragraphs

    # 编号行：清掉示例学号
    for run in ps[0].runs:
        if re.search(r"\d{6,}", run.text):
            run.text = " " * len(run.text)

    # 题目：保留“题　目”四个 run，其余合成一个，沿用原来的字体字号
    runs = ps[9].runs
    for i, run in enumerate(runs):
        if i >= 4:
            run.text = C.TITLE if i == 4 else ""

    def set_value(idx, value, matcher):
        for run in ps[idx].runs:
            if matcher(run.text):
                run.text = value
                return True
        return False

    set_value(10, "　　　　　　", lambda t: "付灵波" in t)
    for run in ps[11].runs:                       # 学号
        if re.search(r"\d", run.text):
            run.text = " " * len(run.text) if len(run.text) > 6 else "＿＿＿＿＿＿"
    set_value(13, "信息安全", lambda t: "信息安全" in t)
    for run in ps[13].runs:                       # 班级号先留空
        if re.fullmatch(r"\d+\s*", run.text):
            run.text = "　　　　"
    set_value(14, "　　　　　", lambda t: "杨健" in t)
    set_value(15, "      二〇二六年十一月", lambda t: not t.strip() and len(t) >= 4)


def set_cell_text(cell, text):
    """改单元格文字，保留原有字体字号（用第一个 run 承载）。"""
    ps = cell.paragraphs
    p0 = ps[0]
    if not p0.runs:
        p0.add_run(text)
        return
    p0.runs[0].text = text
    for run in p0.runs[1:]:
        run.text = ""
    for extra in ps[1:]:
        extra._p.getparent().remove(extra._p)


def fill_table_header(table):
    """两张表的表头：按原文字替换，避免合并单元格错位。"""
    for row in table.rows[:4]:
        for cell in row.cells:
            t = cell.text.strip()
            if t in ("付灵波", "杨健", "赖帆"):
                set_cell_text(cell, "　　　")
            elif t == "信息安全22":
                set_cell_text(cell, "信息安全")
            elif t == "企业导师命题":
                set_cell_text(cell, "指导教师")
            elif t in ("教授", "副教授", "讲师"):
                set_cell_text(cell, "　　")
            elif t.startswith("基于SpringBoot") or t.startswith("基于 SpringBoot"):
                set_cell_text(cell, C.TITLE)
                for run in cell.paragraphs[0].runs:   # 原题名带蓝色下划线，去掉
                    run.font.color.rgb = None
                    run.font.underline = False


def tidy_toc(doc):
    """目录只保留选题报告与开题报告两条，页码稍后回填。"""
    ps = doc.paragraphs
    for idx in (25, 26, 27):
        p = ps[idx]._p
        p.getparent().remove(p)


def set_toc_page(doc, which: str, page: int):
    for p in doc.paragraphs:
        if p.text.startswith("玉溪师范学院毕业论文（设计）" + which) and p.runs:
            if p.runs[-1].text.strip().isdigit():
                p.runs[-1].text = str(page)
            return True
    return False


def main():
    doc = Document(os.path.abspath(TEMPLATE))
    replace_cover(doc)
    tidy_toc(doc)

    # 两个报告的标题各起一页，别让表格表头孤零零留在目录页底部
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith("玉溪师范学院毕业论文（设计）") and "…" not in t:
            # 模板标题里已经埋了一个硬分页，清掉再用段前分页，否则会多出一张空白页
            for br in p._p.findall(".//" + qn("w:br")):
                if br.get(qn("w:type")) == "page":
                    br.getparent().remove(br)
            p.paragraph_format.page_break_before = True

    for table in doc.tables:
        fill_table_header(table)

    fill_cell(doc.tables[0].rows[4].cells[0], C.SELECTION)
    # 选题原因这一栏刚好压到一页：行距略收，避免最后一行溢到第二页
    for p_ in doc.tables[0].rows[4].cells[0].paragraphs:
        p_.paragraph_format.line_spacing = 1.36

    # 模板的意见栏里带着原作者的签名图片，统一清掉，只留空白的签字位
    for ri in (5, 6):
        label = doc.tables[0].rows[ri].cells[0].paragraphs[0].text.strip()
        fill_cell(doc.tables[0].rows[ri].cells[0], [
            ("label", label or "意见："),
            ("line", ""), ("line", ""), ("line", ""),
            ("line", ""), ("line", ""), ("line", ""),
            ("line", ""), ("line", ""), ("line", ""),
            ("line", "签名（章）：                "),
            ("line", "年    月    日"),
        ])

    t1 = doc.tables[1]
    fill_cell(t1.rows[4].cells[0], C.PURPOSE)
    fill_cell(t1.rows[5].cells[0], C.REVIEW)
    fill_cell(t1.rows[6].cells[0], C.KEYPOINT)
    fill_cell(t1.rows[7].cells[0], C.METHOD)
    fill_cell(t1.rows[8].cells[0], C.OUTLINE)
    fill_cell(t1.rows[9].cells[0], C.SCHEDULE)
    fill_cell(t1.rows[10].cells[0], C.REFS)

    # 两处意见栏：原模板写的是另一个人脸识别课题的评语，这里清空留给老师填
    for ri in (11, 12):
        cell = t1.rows[ri].cells[0]
        label = cell.paragraphs[0].text.strip()
        fill_cell(cell, [
            ("label", label),
            ("line", ""), ("line", ""), ("line", ""),
            ("line", ""), ("line", ""), ("line", ""),
            ("line", ""), ("line", ""), ("line", ""),
            ("line", "签名（章）："),
            ("line", "年    月    日"),
        ])

    # 模板给每一行都加了 cantSplit，正文行因此整行顶到下一页。
    # 先全部清掉，只给表头与签字栏加回：正文该断就断，表头与签名不被切两半。
    from docx.oxml import OxmlElement
    for table in doc.tables:
        for ri, row in enumerate(table.rows):
            head = row.cells[0].text.strip()
            tr_pr = row._tr.get_or_add_trPr()
            for node in tr_pr.findall(qn("w:cantSplit")):
                tr_pr.remove(node)
            if ri <= 3 or head.startswith(("指导教师意见", "专业负责人意见")):
                tr_pr.insert(0, OxmlElement("w:cantSplit"))

    body = doc.element.body
    kids = list(body)
    for idx, ch in enumerate(kids):
        if ch.tag.endswith("}p") and not ch.findall(".//" + qn("w:t")):
            nxt = kids[idx + 1] if idx + 1 < len(kids) else None
            prev = kids[idx - 1] if idx else None
            near_table = ((nxt is not None and nxt.tag.endswith("}tbl"))
                          or (prev is not None and prev.tag.endswith("}tbl")))
            if near_table:
                body.remove(ch)

    # 顶层小节另起一页，避免标题落在页底、正文翻到下一页
    for p_ in doc.tables[1].rows[6].cells[0].paragraphs[:1]:
        if p_.text.strip().startswith("研究重点"):
            p_.paragraph_format.page_break_before = True
    for p_ in doc.tables[1].rows[7].cells[0].paragraphs[:1]:
        if p_.text.strip().startswith("研究方法和步骤"):
            p_.paragraph_format.page_break_before = True
    for p_ in doc.tables[1].rows[8].cells[0].paragraphs[:1]:
        if p_.text.strip().startswith("论文框架设计"):
            p_.paragraph_format.page_break_before = True
    # 提纲条目较多，字号略收，使其完整落在一页内
    for p_ in doc.tables[1].rows[8].cells[0].paragraphs[1:]:
        p_.paragraph_format.line_spacing = Pt(11.5)  # 固定行距，保证 50 余条提纲落在同一页
        for run in p_.runs:
            run.font.size = Pt(10)

    # 模板给正文行设了 15 cm 以上的“最小值”，加上标题同页的约束会把整行顶到下一页；
    # 改为由内容决定高度。
    for ti, ri in ((1, 4), (1, 6)):
        tr_pr = doc.tables[ti].rows[ri]._tr.get_or_add_trPr()
        h = tr_pr.find(qn("w:trHeight"))
        if h is not None:
            tr_pr.remove(h)

    # 签字栏加高，留出老师手写的空间
    for ti, ri in ((0, 5), (0, 6), (1, 11), (1, 12)):
        tr_pr = doc.tables[ti].rows[ri]._tr.get_or_add_trPr()
        h = tr_pr.find(qn("w:trHeight"))
        if h is None:
            h = OxmlElement("w:trHeight")
            tr_pr.append(h)
        h.set(qn("w:val"), "4800")
        h.set(qn("w:hRule"), "atLeast")

    # 两处签字栏各自另起一页，避免一上一下劈成两页
    doc.tables[0].rows[5].cells[0].paragraphs[0].paragraph_format.page_break_before = True
    doc.tables[1].rows[11].cells[0].paragraphs[0].paragraph_format.page_break_before = True

    doc.save(OUT_DOCX)
    print("已生成", OUT_DOCX)


if __name__ == "__main__":
    main()
