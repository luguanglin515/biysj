"""由实验 JSON 生成论文插图。

用法：
    python tests/plot_figures.py

输出 docs/thesis/figs/fig6-*.png，300 dpi，宽度按 A4 版心（16 cm）设置。
"""

from __future__ import annotations

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "docs", "thesis", "data")
FIGS = os.path.join(ROOT, "docs", "thesis", "figs")

plt.rcParams.update(
    {
        "font.sans-serif": ["Microsoft YaHei", "SimHei"],
        "font.serif": ["Times New Roman"],
        "axes.unicode_minus": False,
        "font.size": 9,
        "axes.linewidth": 0.8,
        "grid.linewidth": 0.5,
        "grid.alpha": 0.35,
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.05,
    }
)

BLUE = "#2f5d8a"
RUST = "#a45c3d"
GRAY = "#6b6b6b"
GREEN = "#4a6f4a"
WIDTH = 6.1  # 英寸，约 15.5 cm


def load(name: str) -> dict:
    with open(os.path.join(DATA, f"{name}.json"), encoding="utf-8") as fh:
        return json.load(fh)


def fig_success() -> None:
    payload = load("exp1")
    data = payload["rows"]
    rounds = data[0].get("rounds", 20)
    xs = [str(r["length"]) for r in data]
    idx = list(range(len(xs)))
    fig, ax = plt.subplots(figsize=(WIDTH, 2.9))
    ax.plot(idx, [r["top1"] * 100 for r in data], "o-", color=BLUE, lw=1.4, ms=4, label="Top-1 命中率")
    ax.plot(idx, [r["top5"] * 100 for r in data], "s--", color=RUST, lw=1.2, ms=3.6, label="Top-5 命中率")
    for x, r in zip(idx, data):
        ax.annotate(
            f"{r['top1']*100:.1f}%",
            (x, r["top1"] * 100),
            textcoords="offset points",
            xytext=(0, -13),
            ha="center",
            fontsize=7.5,
            color=BLUE,
        )
    ax.set_xlabel("密文长度（字母）")
    ax.set_ylabel("命中率")
    ax.set_ylim(70, 106)
    ax.set_xticks(idx)
    ax.set_xticklabels(xs)
    ax.yaxis.set_major_formatter(PercentFormatter())
    ax.grid(True, axis="y")
    ax.legend(frameon=False, loc="lower left", fontsize=8)
    fig.savefig(os.path.join(FIGS, "fig6-1-success.png"))
    plt.close(fig)


def fig_speed() -> None:
    data = load("exp2")["rows"]
    xs = [r["length"] for r in data]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(WIDTH, 2.7))

    ax1.plot(xs, [r["seconds"] for r in data], "o-", color=BLUE, lw=1.4, ms=4)
    ax1.set_xlabel("密文长度（字母）")
    ax1.set_ylabel("总耗时（秒）")
    ax1.set_xticks(xs)
    ax1.grid(True, axis="y")
    ax1.set_title("(a) 单次全空间搜索耗时", fontsize=9)

    ax2.bar([str(x) for x in xs], [r["keys_per_second"] / 1000 for r in data], color=GRAY, width=0.55)
    ax2.set_xlabel("密文长度（字母）")
    ax2.set_ylabel("吞吐（千密钥/秒）")
    ax2.grid(True, axis="y")
    ax2.set_title("(b) 吞吐量", fontsize=9)

    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig6-2-speed.png"))
    plt.close(fig)


def fig_ic() -> None:
    rows = load("exp3")["rows"]
    xs = [r["length"] for r in rows]
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    series = [
        ("english", "英文原文", BLUE, "o-", {}),
        ("caesar", "凯撒密文（与原文完全重合）", GREEN, "", {"marker": "^", "ls": "none", "mfc": "none", "ms": 10, "mew": 1.1}),
        ("enigma", "恩尼格玛密文", RUST, "s-", {}),
        ("random", "随机字母", GRAY, "d--", {}),
    ]
    for key, label, color, style, extra in series:
        kw = dict(color=color, lw=1.5, ms=4, label=label)
        kw.update(extra)
        ax.plot(xs, [r[key] for r in rows], style, **kw)
    ax.set_xscale("log")

    ax.axhline(0.0667, color=BLUE, ls=":", lw=0.9)
    ax.axhline(0.0385, color=GRAY, ls=":", lw=0.9)

    ax.set_xlabel("文本长度（字母，对数刻度）")
    ax.set_ylabel("重合指数 IC")
    ax.set_ylim(0.032, 0.071)
    ax.set_xticks(xs)
    ax.set_xticklabels([str(x) for x in xs])
    ax.minorticks_off()
    ax.set_xlim(xs[0] * 0.8, xs[-1] * 1.15)
    ax.grid(True, axis="y")
    ax.legend(frameon=False, fontsize=7.6, loc="center right")
    fig.savefig(os.path.join(FIGS, "fig6-3-ic.png"))
    plt.close(fig)


def fig_crib() -> None:
    rows = load("exp4")["rows"]
    xs = [r["crib_len"] for r in rows]
    fig, ax = plt.subplots(figsize=(WIDTH, 2.9))
    ax.bar(
        [str(x) for x in xs],
        [r["elimination_ratio"] * 100 for r in rows],
        color=BLUE,
        width=0.55,
        label="偏移剔除比例",
    )
    ax.set_xlabel("已知词长度（字母）")
    ax.set_ylabel("剔除比例")
    ax.set_ylim(0, 105)
    ax.yaxis.set_major_formatter(PercentFormatter())
    ax.grid(True, axis="y")

    ax2 = ax.twinx()
    ax2.plot(
        [str(x) for x in xs],
        [r["viable"] for r in rows],
        "o--",
        color=RUST,
        lw=1.2,
        ms=4,
        label="可行偏移数",
    )
    for i, r in enumerate(rows):
        ax2.annotate(
            str(r["viable"]),
            (i, r["viable"]),
            textcoords="offset points",
            xytext=(0, 7),
            ha="center",
            fontsize=7,
            color=RUST,
            path_effects=[pe.withStroke(linewidth=2.6, foreground="white")],
        )
    ax2.set_ylabel("可行偏移数", color=RUST)
    ax2.set_ylim(0, 60)
    ax2.tick_params(axis="y", colors=RUST, labelsize=8)

    handles1, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(handles1 + handles2, labels1 + labels2, frameon=False, fontsize=8, loc="upper center")

    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "fig6-4-crib.png"))
    plt.close(fig)


def fig_plugboard() -> None:
    rows = load("exp5")["rows"]
    fig, ax = plt.subplots(figsize=(WIDTH * 0.72, 2.6))
    xs = [r["plug_pairs"] for r in rows]
    vals = [r["top1"] * 100 for r in rows]
    bars = ax.bar([str(x) for x in xs], vals, color=[GREEN, BLUE, RUST, "#7a2f2f"], width=0.55)
    for b, v in zip(bars, vals):
        ax.annotate(
            f"{v:.0f}%",
            (b.get_x() + b.get_width() / 2, v),
            textcoords="offset points",
            xytext=(0, 4),
            ha="center",
            fontsize=8,
        )
    ax.set_xlabel("实际使用的插线板对数")
    ax.set_ylabel("Top-1 命中率")
    ax.set_ylim(0, 108)
    ax.yaxis.set_major_formatter(PercentFormatter())
    ax.grid(True, axis="y")
    fig.savefig(os.path.join(FIGS, "fig6-5-plugboard.png"))
    plt.close(fig)


def main() -> None:
    os.makedirs(FIGS, exist_ok=True)
    fig_success()
    fig_speed()
    fig_ic()
    fig_crib()
    fig_plugboard()
    print("已生成插图：", sorted(os.listdir(FIGS)))


if __name__ == "__main__":
    main()

