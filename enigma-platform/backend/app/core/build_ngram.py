"""从本地英文文本语料统计 bigram / trigram / quadgram，生成语言模型。

语料来源：Python 标准库的 docstring 与注释（真实英文、体量大、无需联网）。
运行方式：
    python -m app.core.build_ngram
输出：app/data/ngram_model.json
"""

from __future__ import annotations

import io
import json
import math
import os
import re
import sys
import sysconfig
import tokenize
from collections import Counter
from pathlib import Path

LETTERS = re.compile(r"[A-Za-z]+")
MAX_FILE_BYTES = 400_000


def extract_english(path: Path) -> str:
    """提取一个 .py 文件中的 docstring 与注释文本。"""
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return ""
        with open(path, "rb") as f:
            tokens = list(tokenize.tokenize(f.readline))
    except Exception:
        return ""

    chunks = []
    for tok in tokens:
        if tok.type == tokenize.STRING:
            s = tok.string
            # 只保留看起来像英文句子的字符串
            if len(s) > 40 and " " in s:
                chunks.append(s)
        elif tok.type == tokenize.COMMENT:
            c = tok.string.lstrip("#").strip()
            if len(c) > 20:
                chunks.append(c)
    return " ".join(chunks)


def clean(text: str) -> str:
    """只保留字母与空格，统一大写。"""
    text = re.sub(r"[^A-Za-z\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.upper().strip()


def build(limit_files: int = 4000) -> dict:
    lib_dir = Path(sysconfig.get_paths()["stdlib"])
    files = sorted(lib_dir.rglob("*.py"))[:limit_files]
    print(f"扫描 {len(files)} 个文件，目录 {lib_dir}")

    corpus_parts = []
    total = 0
    for i, f in enumerate(files):
        text = extract_english(f)
        if text:
            corpus_parts.append(clean(text))
            total += len(text)
        if (i + 1) % 500 == 0:
            print(f"  已处理 {i + 1} 个文件，累计 {total // 1000} K 字符")

    corpus = "".join(corpus_parts)
    # 只用字母，去掉空格以统计纯字母 n-gram
    letters = re.sub(r"\s", "", corpus)
    print(f"语料总字母数：{len(letters):,}")

    if len(letters) < 100_000:
        raise RuntimeError("语料过少，无法构建可靠语言模型")

    models = {}
    for n in (1, 2, 3, 4):
        counter = Counter(letters[i : i + n] for i in range(len(letters) - n + 1))
        total_n = sum(counter.values())
        # 保留出现次数 >= 阈值的条目，控制文件体积
        threshold = {1: 1, 2: 1, 3: 2, 4: 8}[n]
        kept = {k: v for k, v in counter.items() if v >= threshold}
        log_total = math.log10(total_n)
        models[n] = {
            "total": total_n,
            "counts": {k: v for k, v in sorted(kept.items(), key=lambda x: -x[1])},
        }
        print(f"  {n}-gram：总 {len(counter):,} 种，保留 {len(kept):,} 种")

    return models


def main():
    models = build()
    out = Path(__file__).resolve().parent.parent / "data" / "ngram_model.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": "Python standard library docstrings and comments",
        "models": {str(k): v for k, v in models.items()},
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"已写出 {out}（{out.stat().st_size / 1024:.0f} KB）")


if __name__ == "__main__":
    main()
