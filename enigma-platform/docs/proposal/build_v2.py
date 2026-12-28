# -*- coding: utf-8 -*-
"""按《选题与开题报告-杨书豪.docx》的版式生成选题/开题报告。

与 build.py 的区别：不重建段落格式，而是克隆模板中同类段落（标题、小标题、
正文、提纲行、参考文献）的 XML，再替换文字，从而完整继承新模板的字体、
行距、缩进与表格线。

用法：python docs/proposal/build_v2.py
"""

from __future__ import annotations

import os
import shutil
import sys
from copy import deepcopy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx import Document
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Pt

import content as C

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = ("C:/Users/陆光林/Documents/WXWork/1688856993464670/Cache/File/"
       "2026-11/选题与开题报告-杨书豪.docx")
TMPL = os.path.join(ROOT, "..", "tmp", "template2.docx")
OUT = os.path.join(HERE, "选题开题报告.docx")

OLD_TITLE = "面向命令行环境的中文路径映射系统设计与实现"


def set_run_text(run_el, text: str) -> None:
    """把单个 w:r 的文字换成 text，保留其 rPr。"""
    for t in run_el.findall(qn("w:t")):
        run_el.remove(t)
    for br in run_el.findall(qn("w:br")):
        run_el.remove(br)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    run_el.append(t)


def put(cell, blocks, samples) -> None:
    """清空单元格，按 blocks 依次克隆样板段落。"""
    for p in list(cell.paragraphs):
        p._p.getparent().remove(p._p)

    for kind, text in blocks:
        el = deepcopy(samples[kind])
        runs = el.findall(qn("w:r"))
        for extra in runs[1:]:
            el.remove(extra)
        if runs:
            set_run_text(runs[0], text)
        else:
            r = el.makeelement(qn("w:r"), {})
            el.append(r)
            set_run_text(r, text)
        cell._tc.append(el)


def set_cell_text(cell, text: str) -> None:
    """改单元格文字，保留首个 run 的字体。"""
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


def fit_table_width(doc, table) -> None:
    """把表格总宽收进正文宽度。

    模板的两张表比正文宽约 16%，Word 排版时会按比例压缩各列，
    “指导教师（校）”因此折成两行；等比缩放到正文宽后各列恢复应有比例。
    """
    sec = doc.sections[-1]
    avail = int((sec.page_width - sec.left_margin - sec.right_margin) / 635)
    tbl = table._tbl
    grid = tbl.find(qn("w:tblGrid"))
    cols = grid.findall(qn("w:gridCol"))
    total = sum(int(c.get(qn("w:w"))) for c in cols)
    if total <= avail:
        return
    ratio = avail / total

    for c in cols:
        c.set(qn("w:w"), str(int(int(c.get(qn("w:w"))) * ratio)))

    for tc in tbl.iter(qn("w:tc")):
        tcPr = tc.find(qn("w:tcPr"))
        if tcPr is None:
            continue
        tcW = tcPr.find(qn("w:tcW"))
        if tcW is None or tcW.get(qn("w:w")) is None:
            continue
        tcW.set(qn("w:w"), str(int(int(tcW.get(qn("w:w"))) * ratio)))


def add_no_wrap(cell) -> None:
    """禁止单元格内换行，避免“指导教师（校）”被挤成两行。"""
    tcPr = cell._tc.get_or_add_tcPr()
    if tcPr.find(qn("w:noWrap")) is not None:
        return
    noWrap = OxmlElement("w:noWrap")
    for tag in ("w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign", "w:hideMark"):
        later = tcPr.find(qn(tag))
        if later is not None:
            later.addprevious(noWrap)
            return
    tcPr.append(noWrap)


def fill_header(table) -> None:
    """填学生姓名、班级、校方导师与职称；企业导师一栏留空。"""
    for row in table.rows[:2]:
        for cell in row.cells:
            t = cell.text.strip()
            if t.startswith("指导教师"):
                # “指导教师（校）”共七个全角字符，12 磅时略超列宽，
                # 缩到 10.5 磅可保持单行（noWrap 在固定布局下不生效）
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(10.5)
            if t.startswith("指导教师") or t == "职称":
                add_no_wrap(cell)

    for ri, row in enumerate(table.rows[:4]):
        cells = row.cells
        for i, cell in enumerate(cells):
            val = cell.text.strip()
            label = cells[i - 1].text.strip() if i > 0 else ""
            if val.replace(" ", "") == OLD_TITLE.replace(" ", ""):
                set_cell_text(cell, C.TITLE)
                continue
            if val == label:          # 合并单元格会重复返回标签本身
                continue
            if label == "学生姓名":
                set_cell_text(cell, "陆光林")
            elif label == "专业班级":
                set_cell_text(cell, "信息安全23 班")
            elif label == "指导教师（校）":
                set_cell_text(cell, "刘西莹")
            elif label == "职称" and ri == 0:
                set_cell_text(cell, "助教")


def replace_cover(doc) -> None:
    ps = doc.paragraphs

    # 编号行：级别改 2023，学号同封面
    for run in ps[0].runs:
        if run.text.strip() == "2025":
            run.text = "  2023  "
        elif run.text.strip() == "2025003035":
            run.text = " 2023010127 "

    # 题目：前半句放 run2，后半句放 run6，其余制表符保留
    runs = ps[9].runs
    if len(runs) > 6:
        set_run_text(runs[2]._r, "面向网络安全教学的可交互恩尼格玛")
        set_run_text(runs[6]._r, "密码机仿真与密码分析平台设计与实现")

    values = {
        10: "陆光林",                    # 学生姓名
        11: "2023010127",                # 学号
        12: "工学院",                    # 所属院系
        13: "信息安全23 班",             # 专业班级
        14: "刘西莹",                    # 指导教师
        15: "      2026年11月27日",
    }
    for idx, val in values.items():
        para = ps[idx]
        target = None
        for run in para.runs:
            if run.font.underline and run.text.strip():
                target = run
                break
        if target is not None:
            target.text = val


def collect_samples(doc):
    t0, t1 = doc.tables[0], doc.tables[1]
    ref = deepcopy(t1.rows[10].cells[0].paragraphs[1]._p)
    # 模板“参考文献内容”样式自带 numId=2 的自动编号，段落上移除 numPr 无效，
    # 必须在段落里显式写 numId=0 才能压掉，否则会出现“[1] [1]”这样的重复。
    pPr = ref.find(qn("w:pPr"))
    if pPr is not None:
        for num in pPr.findall(qn("w:numPr")):
            pPr.remove(num)
        numPr = OxmlElement("w:numPr")
        numId = OxmlElement("w:numId")
        numId.set(qn("w:val"), "0")
        numPr.append(numId)
        tabs = pPr.find(qn("w:tabs"))
        if tabs is not None:
            tabs.addprevious(numPr)
        else:
            pPr.append(numPr)
        # 行距 19 磅略松，18 条文献会多出半页；压到 18 磅刚好收在同一页
        sp = pPr.find(qn("w:spacing"))
        if sp is not None:
            sp.set(qn("w:line"), "360")
    # 选题表的正文行距为 420，与开题表（440）不同，小标题须就地克隆再改为加粗
    sel_sub = deepcopy(t0.rows[4].cells[0].paragraphs[1]._p)
    r = sel_sub.find(qn("w:r"))
    rPr = r.find(qn("w:rPr"))
    if rPr is None:
        rPr = OxmlElement("w:rPr")
        r.insert(0, rPr)
    if rPr.find(qn("w:b")) is None:
        rPr.insert(0, OxmlElement("w:b"))

    return {
        "sel_label": t0.rows[4].cells[0].paragraphs[0]._p,
        "sel_sub": sel_sub,
        "sel_body": t0.rows[4].cells[0].paragraphs[1]._p,
        "label": t1.rows[4].cells[0].paragraphs[0]._p,
        "sub": t1.rows[4].cells[0].paragraphs[1]._p,
        "body": t1.rows[4].cells[0].paragraphs[2]._p,
        "line": t1.rows[8].cells[0].paragraphs[1]._p,
        "ref": ref,
    }


def empty_footer(footer) -> None:
    """清空页脚，只留一个空段落（用于封面与目录）。"""
    for p in list(footer.paragraphs)[1:]:
        p._p.getparent().remove(p._p)
    p = footer.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)


def _page_run(child) -> OxmlElement:
    """包一个 w:r，统一页脚字体为宋体小五。"""
    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        fonts.set(qn(attr), "宋体")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "21")
    szcs = OxmlElement("w:szCs")
    szcs.set(qn("w:val"), "21")
    rPr.append(fonts)
    rPr.append(sz)
    rPr.append(szcs)
    r.append(rPr)
    r.append(child)
    return r


def page_footer(footer) -> None:
    """把页脚重写为居中的 PAGE 域段落。

    模板原有的页码是一个 4.9 pt 宽的浮动文本框里的域，只够放一位数字，
    到第 10 页会把末位裁掉，故改为普通段落。
    """
    for p in list(footer.paragraphs)[1:]:
        p._p.getparent().remove(p._p)
    p = footer.paragraphs[0]
    for child in list(p._p):
        if child.tag != qn("w:pPr"):
            p._p.remove(child)

    pPr = p._p.get_or_add_pPr()
    for jc in pPr.findall(qn("w:jc")):
        pPr.remove(jc)
    jc = OxmlElement("w:jc")
    jc.set(qn("w:val"), "center")
    pPr.append(jc)

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"                     # 缓存值，Word 打开时会重算
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")

    for child in (begin, instr, separate, text, end):
        p._p.append(_page_run(child))


def set_page_number_footer(doc) -> None:
    """封面与目录不显示页码；正文（选题/开题）自首页起连续编号。"""
    secs = doc.sections

    # 封面：首页页脚留空
    empty_footer(secs[0].first_page_footer)

    # 目录：整节不出页码
    empty_footer(secs[1].first_page_footer)
    empty_footer(secs[1].footer)

    # 正文：去掉“首页不同”，使选题报告首页也带页码
    body_sec = secs[-1]._sectPr
    tp = body_sec.find(qn("w:titlePg"))
    if tp is not None:
        body_sec.remove(tp)
    page_footer(secs[-1].footer)
    page_footer(secs[-1].first_page_footer)


TOC_HEADINGS = ("玉溪师范学院毕业论文（设计）选题报告",
                "玉溪师范学院毕业论文（设计）开题报告")


def _insert_before(pPr, el, tags) -> None:
    for tag in tags:
        node = pPr.find(qn(tag))
        if node is not None:
            node.addprevious(el)
            return
    pPr.append(el)


def ensure_toc_style(doc) -> None:
    """按模板目录条目的字号与行距定义 TOC1，域更新后外观不变。"""
    styles = doc.styles.element
    for st in styles.findall(qn("w:style")):
        if st.get(qn("w:styleId")) == "TOC1":
            return
    style = parse_xml(
        f'<w:style {nsdecls("w")} w:type="paragraph" w:styleId="TOC1">'
        '<w:name w:val="toc 1"/><w:uiPriority w:val="39"/><w:unhideWhenUsed/>'
        '<w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9638"/></w:tabs>'
        '<w:spacing w:line="720" w:lineRule="auto"/>'
        '<w:ind w:leftChars="342" w:left="0" w:firstLine="0"/><w:jc w:val="left"/></w:pPr>'
        '<w:rPr><w:rFonts w:ascii="宋体" w:hAnsi="宋体" w:eastAsia="宋体"/>'
        '<w:sz w:val="30"/><w:szCs w:val="30"/></w:rPr></w:style>')
    styles.append(style)


def set_toc(doc) -> None:
    """把模板里手敲的目录替换为 Word 的 TOC 域，条目由标题大纲级别自动生成。"""
    ensure_toc_style(doc)

    for p in doc.paragraphs:
        if p.text.strip() not in TOC_HEADINGS:
            continue
        pPr = p._p.get_or_add_pPr()
        if pPr.find(qn("w:outlineLvl")) is not None:
            continue
        lvl = OxmlElement("w:outlineLvl")
        lvl.set(qn("w:val"), "0")
        _insert_before(pPr, lvl, ("w:rPr", "w:sectPr", "w:pPrChange"))

    targets = [p for p in doc.paragraphs
               if "…" in p.text and p.text.strip().startswith("玉溪师范学院毕业论文（设计）")]
    if not targets:
        raise RuntimeError("未找到模板中手写的目录条目")
    first, rest = targets[0], targets[1:]

    # 其余条目（含分节符）只留空段落，文字交给域
    for p in rest:
        for r in list(p.runs):
            r._r.getparent().remove(r._r)

    p = first
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    pPr = p._p.get_or_add_pPr()
    for tag in ("w:ind", "w:tabs", "w:spacing", "w:jc"):
        for node in pPr.findall(qn(tag)):
            pPr.remove(node)
    style = OxmlElement("w:pStyle")
    style.set(qn("w:val"), "TOC1")
    for old in pPr.findall(qn("w:pStyle")):
        pPr.remove(old)
    pPr.insert(0, style)

    def field_run(child):
        r = OxmlElement("w:r")
        r.append(child)
        return r

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-1" \\h \\z \\u '
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "目录将在此处自动生成"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")

    for child in (begin, instr, sep, text, end):
        p._p.append(field_run(child))


def main() -> None:
    os.makedirs(os.path.dirname(TMPL), exist_ok=True)
    shutil.copyfile(SRC, TMPL)

    doc = Document(TMPL)
    samples = deepcopy(collect_samples(doc))

    replace_cover(doc)
    for table in doc.tables:
        fill_header(table)
        fit_table_width(doc, table)

    t0, t1 = doc.tables[0], doc.tables[1]

    put(t0.rows[4].cells[0], C.SELECTION, {
        "label": samples["sel_label"],
        "sub": samples["sel_sub"],
        "body": samples["sel_body"],
    })

    sel_samples = {"label": samples["label"], "sub": samples["sub"],
                   "body": samples["body"], "line": samples["line"],
                   "ref": samples["ref"]}

    put(t1.rows[4].cells[0], C.PURPOSE, sel_samples)
    put(t1.rows[5].cells[0], C.REVIEW, sel_samples)
    put(t1.rows[6].cells[0], C.KEYPOINT, sel_samples)
    put(t1.rows[7].cells[0], C.METHOD, sel_samples)
    put(t1.rows[8].cells[0], C.OUTLINE, sel_samples)
    put(t1.rows[9].cells[0], C.SCHEDULE, sel_samples)
    put(t1.rows[10].cells[0], C.REFS, sel_samples)

    # 正文行允许跨页：模板对选题依据、提纲、进度、文献行加了 cantSplit，
    # 内容超过一页时整行会被顶到下一页甚至裁掉。
    for table, rows in ((t0, (4,)), (t1, (4, 5, 6, 7, 8, 9, 10))):
        for ri in rows:
            tr_pr = table.rows[ri]._tr.get_or_add_trPr()
            for node in tr_pr.findall(qn("w:cantSplit")):
                tr_pr.remove(node)

    # 保留模板的三节：封面、目录、正文各占一节，节末分节符同时承担分页作用。
    # 只修正正文节的起始页码，使选题报告首页为 1（模板原值为 2）。
    secs = doc.sections
    body_sec = secs[-1]._sectPr
    pg = body_sec.find(qn("w:pgNumType"))
    if pg is None:
        pg = OxmlElement("w:pgNumType")
        body_sec.insert(0, pg)
    pg.set(qn("w:fmt"), "decimal")
    pg.set(qn("w:start"), "1")

    # 让 Word 打开时重算页码域：模板页脚缓存的是旧页号，不刷新会全部显示同一个数
    settings = doc.settings.element
    uf = settings.find(qn("w:updateFields"))
    if uf is None:
        uf = OxmlElement("w:updateFields")
        settings.insert(0, uf)
    uf.set(qn("w:val"), "true")

    set_toc(doc)
    set_page_number_footer(doc)

    doc.save(OUT)
    print("已生成", OUT)


if __name__ == "__main__":
    main()
