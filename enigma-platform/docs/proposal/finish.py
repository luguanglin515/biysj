# -*- coding: utf-8 -*-
"""更新目录域并导出 PDF。

Word 打开的是 tmp 下的副本，交付用的 docx 不被占用；
域更新后把副本写回，目录即为 Word 生成的结果（之后仍可右键更新）。

用法：python docs/proposal/finish.py
"""

from __future__ import annotations

import os
import shutil

import pymupdf
import win32com.client as win32

HERE = os.path.dirname(os.path.abspath(__file__))
DOCX = os.path.join(HERE, "选题开题报告.docx")
PDF = os.path.join(HERE, "选题开题报告.pdf")
WORK = os.path.join(HERE, "..", "..", "tmp", "export.docx")


def export() -> int:
    os.makedirs(os.path.dirname(WORK), exist_ok=True)
    shutil.copyfile(DOCX, WORK)

    app = win32.DispatchEx("Word.Application")
    app.Visible = False
    app.DisplayAlerts = 0
    app.Options.UpdateFieldsAtPrint = True   # 导出前刷新页码等域
    doc = app.Documents.Open(os.path.abspath(WORK))
    try:
        doc.Repaginate()
        doc.Fields.Update()                  # 生成目录条目
        doc.Repaginate()
        pages = doc.ComputeStatistics(2)
        doc.Save()
        doc.ExportAsFixedFormat(PDF, 17)
    finally:
        doc.Close(False)
        app.Quit()

    shutil.copyfile(WORK, DOCX)              # 带回已更新的目录
    return pages


def check() -> None:
    pdf = pymupdf.open(PDF)
    print("页数", pdf.page_count)
    for i in range(min(3, pdf.page_count)):
        first = " ".join(pdf[i].get_text().split())[:44]
        print(f"  p{i + 1} {first}")


def main() -> None:
    print("页数", export())
    check()


if __name__ == "__main__":
    main()
