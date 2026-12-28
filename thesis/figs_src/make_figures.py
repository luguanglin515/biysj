"""按 CCFA-Skills（ccf-visual-composer）的视觉规范生成论文插图。

规范要点：
- 字体：拉丁 Times New Roman，中文 SimSun（衬线配对）；
- 配色：语义色角色固定（主体 #2C7FB8、强调 #E07A2D、约束 #7A5195、中性 #F5F5F5）；
- 标签加粗、无默认网格、无装饰性渐变；
- 300 dpi，物理尺寸按正文 0.88~0.92 倍版心设定。

运行：python make_figures.py
输出：../figures/*.png
"""

from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Circle, Wedge

plt.rcParams["font.family"] = ["Times New Roman", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["savefig.dpi"] = 300
plt.rcParams["figure.dpi"] = 300
plt.rcParams["text.color"] = "#1A1A1A"

# 语义色角色（与 ccf-visual-composer 的 semantic color rules 一致）
INK = "#1A1A1A"
PRIMARY = "#2C7FB8"
ACCENT = "#E07A2D"
LIMIT = "#7A5195"
NEUTRAL = "#F5F5F5"
GRAY = "#666666"
EDGE = "#374151"

FILL_PRIMARY = "#E7F0F7"
FILL_ACCENT = "#FBEEE3"
FILL_LIMIT = "#F0EBF5"
FILL_NEUTRAL = "#F7F7F7"

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures")


def new_ax(w, h, xlim, ylim):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, fc=FILL_NEUTRAL, ec=EDGE, fs=9, bold=False, lw=0.8, align="center"):
    p = FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.012,rounding_size=0.035",
        linewidth=lw, edgecolor=ec, facecolor=fc, zorder=2,
    )
    ax.add_patch(p)
    ax.text(
        x, y, text, ha="center", va=align, fontsize=fs, color=INK,
        fontweight="bold" if bold else "normal", zorder=3, linespacing=1.45,
    )
    return p


def arrow(ax, p1, p2, color=GRAY, lw=0.9, style="-|>", rad=0.0, ls="-"):
    a = FancyArrowPatch(
        p1, p2, arrowstyle=style, mutation_scale=9, linewidth=lw,
        color=color, shrinkA=1.5, shrinkB=1.5, zorder=1,
        connectionstyle=f"arc3,rad={rad}", linestyle=ls,
    )
    ax.add_patch(a)


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("saved", os.path.normpath(path))


# ---------------------------------------------------------------- 图 1-1
def fig_landscape():
    fig, ax = new_ax(7.0, 5.0, (0, 10), (0, 10))
    ax.annotate("", xy=(9.6, 1.0), xytext=(1.0, 1.0),
                arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.0))
    ax.annotate("", xy=(1.0, 9.4), xytext=(1.0, 1.0),
                arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.0))
    ax.text(5.3, 0.35, "结构可见性   不可见 → 静态可见 → 动态可追踪", ha="center", fontsize=10, fontweight="bold")
    ax.text(0.32, 5.2, "可分析性   核对结果 → 自主破译", va="center", rotation=90, fontsize=10, fontweight="bold")

    cards = [
        (2.55, 2.45, "纯脚本破解\n只见密文与结果", FILL_LIMIT, LIMIT),
        (3.05, 7.45, "结果验证型\n纸笔推演 · 课后习题", FILL_NEUTRAL, GRAY),
        (7.45, 2.45, "过程可交互型\n交互式模拟器 · 三维演示", FILL_PRIMARY, PRIMARY),
        (7.55, 7.55, "本文目标\n结构可见 + 可分析", FILL_ACCENT, ACCENT),
    ]
    for x, y, t, fc, ec in cards:
        box(ax, x, y, 3.5, 1.75, t, fc=fc, ec=ec, fs=9.2, bold=False)
    ax.text(7.55, 8.75, "④ 分析破解型", ha="center", fontsize=9, color=ACCENT, fontweight="bold")
    ax.text(7.45, 3.62, "③ 过程可交互型", ha="center", fontsize=9, color=PRIMARY, fontweight="bold")
    ax.text(2.55, 3.62, "① 分析工具（缺结构）", ha="center", fontsize=9, color=LIMIT, fontweight="bold")
    ax.text(3.05, 6.35, "② 结构展示型", ha="center", fontsize=9, color=GRAY, fontweight="bold")
    arrow(ax, (3.05, 6.7), (6.0, 7.3), color=ACCENT, lw=1.0, rad=-0.12, ls="--")
    arrow(ax, (5.7, 2.45), (6.0, 7.0), color=ACCENT, lw=1.0, rad=0.12, ls="--")
    save(fig, "fig1-1-landscape.png")


# ---------------------------------------------------------------- 图 2-1
def fig_signal_path():
    fig, ax = new_ax(7.0, 5.4, (0, 10), (0, 10))
    down = [
        ("键盘（按键）", FILL_NEUTRAL, GRAY),
        ("插线板（键盘侧）", FILL_LIMIT, LIMIT),
        ("转子 III   正向", FILL_PRIMARY, PRIMARY),
        ("转子 II    正向", FILL_PRIMARY, PRIMARY),
        ("转子 I     正向", FILL_PRIMARY, PRIMARY),
    ]
    up = [
        ("反射器 B", FILL_ACCENT, ACCENT),
        ("转子 I     反向", FILL_PRIMARY, PRIMARY),
        ("转子 II    反向", FILL_PRIMARY, PRIMARY),
        ("转子 III   反向", FILL_PRIMARY, PRIMARY),
        ("插线板（灯板侧）", FILL_LIMIT, LIMIT),
        ("灯板（点亮）", FILL_NEUTRAL, GRAY),
    ]
    ys = [9.0, 7.3, 5.6, 3.9, 2.2]
    for (t, fc, ec), y in zip(down, ys):
        box(ax, 2.4, y, 3.3, 1.05, t, fc=fc, ec=ec, fs=9)
    for i in range(len(ys) - 1):
        arrow(ax, (2.4, ys[i] - 0.55), (2.4, ys[i + 1] + 0.55))
    ys2 = [9.0, 7.15, 5.55, 3.95, 2.35, 0.75]
    for (t, fc, ec), y in zip(up, ys2):
        box(ax, 7.3, y, 3.6, 1.05, t, fc=fc, ec=ec, fs=9)
    for i in range(len(ys2) - 1):
        arrow(ax, (7.3, ys2[i] - 0.55), (7.3, ys2[i + 1] + 0.55))
    arrow(ax, (4.1, 9.0), (5.5, 9.0), color=ACCENT, lw=1.2)
    ax.text(4.1, 8.62, "去程", ha="center", fontsize=9, color=GRAY)
    ax.text(5.5, 8.62, "回程", ha="center", fontsize=9, color=GRAY)
    ax.annotate("", xy=(5.5, 9.0), xytext=(5.5, 9.0))
    save(fig, "fig2-1-signal-path.png")


# ---------------------------------------------------------------- 图 2-2
def fig_rotor_layers():
    fig, ax = new_ax(6.4, 4.2, (0, 10), (0, 6.6))
    cx, cy = 3.1, 3.3
    ax.add_patch(Circle((cx, cy), 2.55, facecolor=FILL_PRIMARY, edgecolor=PRIMARY, lw=1.0, zorder=1))
    ax.add_patch(Circle((cx, cy), 1.95, facecolor="white", edgecolor=PRIMARY, lw=0.8, zorder=2))
    ax.add_patch(Circle((cx, cy), 1.35, facecolor=FILL_ACCENT, edgecolor=ACCENT, lw=1.0, zorder=3))
    ax.add_patch(Circle((cx, cy), 0.18, facecolor="white", edgecolor=EDGE, lw=0.8, zorder=5))
    # 接线芯的弦
    import math
    for k in range(0, 20, 2):
        a1 = math.radians(k * 18)
        a2 = math.radians((k * 18 + 130) % 360)
        ax.plot([cx + 1.3 * math.cos(a1), cx + 1.3 * math.cos(a2)],
                [cy + 1.3 * math.sin(a1), cy + 1.3 * math.sin(a2)],
                color=ACCENT, lw=0.6, zorder=4, alpha=0.85)
    # 缺口
    ax.add_patch(Wedge((cx, cy), 2.55, 96, 104, width=0.55, facecolor="white", edgecolor=EDGE, lw=0.8, zorder=6))
    ax.text(cx + 0.28, cy + 2.42, "缺口", fontsize=8.5, color=EDGE)
    for name, r, ang, txt, col in [
        ("接线芯（26 根接线）", 0.95, 205, "接线芯", ACCENT),
        ("字母环（窗口字母）", 2.22, 210, "字母环", PRIMARY),
    ]:
        pass
    ax.text(cx - 1.0, cy - 0.35, "接线芯\n26 根接线", ha="center", va="center", fontsize=8.4, color="#8A4A16")
    ax.text(cx - 2.55, cy - 1.55, "字母环\n窗口字母", ha="center", va="center", fontsize=8.4, color=PRIMARY, fontweight="bold")
    ax.text(cx + 2.2, cy - 1.9, "缺口环\n缺口刻在字母环上", ha="center", va="center", fontsize=8.4, color=EDGE)
    ax.annotate("", xy=(cx + 1.72, cy + 0.62), xytext=(cx + 1.02, cy + 1.5),
                arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=0.8))
    # 右侧解释
    ax.text(6.55, 5.55, "三层结构", fontsize=10, fontweight="bold", color=INK)
    ax.text(6.55, 4.45, "① 接线芯：固定，决定字母映射\n\n② 字母环：可转，环设置改变其相对角度\n\n③ 缺口：随字母环一同转动\n\n有效偏移 s =（窗口 − 环）mod 26",
            fontsize=8.6, va="top", linespacing=1.7, color=INK)
    save(fig, "fig2-2-rotor-layers.png")


# ---------------------------------------------------------------- 图 2-3
def fig_double_step():
    fig, ax = new_ax(7.0, 3.6, (0, 10), (0, 5.4))
    rows = [("左转子 I", 4.2), ("中转子 II", 2.9), ("右转子 III", 1.6)]
    states = [["A", "A", "B"], ["D", "E", "F"], ["V", "W", "X"]]
    xs = [2.2, 5.0, 7.8]
    labels = ["起始窗口", "第 1 次按键后", "第 2 次按键后"]
    for x, lab in zip(xs, labels):
        ax.text(x, 5.0, lab, ha="center", fontsize=9, fontweight="bold")
    for i, (name, y) in enumerate(rows):
        ax.text(0.55, y, name, ha="left", va="center", fontsize=9)
        for j, x in enumerate(xs):
            fc = FILL_NEUTRAL
            ec = EDGE
            if i == 2 and j >= 1:
                fc, ec = FILL_PRIMARY, PRIMARY
            if i == 1 and j >= 1:
                fc, ec = FILL_ACCENT, ACCENT
            if i == 0 and j == 2:
                fc, ec = FILL_LIMIT, LIMIT
            box(ax, x, y, 1.0, 0.85, states[i][j], fc=fc, ec=ec, fs=12, bold=True)
        if i == 1:
            arrow(ax, (xs[0] + 0.55, y), (xs[1] - 0.55, y), color=ACCENT, lw=1.0)
            arrow(ax, (xs[1] + 0.55, y), (xs[2] - 0.55, y), color=ACCENT, lw=1.0)
        if i == 0:
            arrow(ax, (xs[1] + 0.55, y), (xs[2] - 0.55, y), color=LIMIT, lw=1.0)
    ax.text(5.0, 0.85, "中转子处于缺口时，与左转子同时前进（双步进）", ha="center", fontsize=8.8, color=INK)
    ax.text(2.2, 0.85, "右转子每键必进", ha="center", fontsize=8.8, color=GRAY)
    save(fig, "fig2-3-double-step.png")


# ---------------------------------------------------------------- 图 2-4
def fig_keyspace():
    import math
    fig, ax = plt.subplots(figsize=(6.8, 3.4))
    items = ["仅窗口位置", "+ 转子排列", "+ 10 对插线", "+ 环设置（未折算）"]
    values = [math.log10(26 ** 3), math.log10(60 * 26 ** 3),
              math.log10(60 * 26 ** 3 * 1.5076e14), math.log10(60 * 26 ** 3 * 1.5076e14 * 26 ** 3)]
    colors = ["#BFD7EA", "#8FBDD9", PRIMARY, LIMIT]
    ypos = list(range(len(items)))[::-1]
    ax.barh(ypos, values, height=0.52, color=colors, edgecolor=EDGE, linewidth=0.7)
    texts = ["1.76×10⁴", "1.05×10⁶", "1.59×10²⁰", "2.79×10²⁴"]
    for y, v, t in zip(ypos, values, texts):
        ax.text(v + 0.35, y, t, va="center", fontsize=9)
    ax.set_yticks(ypos)
    ax.set_yticklabels(items, fontsize=9)
    ax.set_xlim(0, 30)
    ax.set_xlabel("密钥空间规模（以 10 为底的对数）", fontsize=9, fontweight="bold")
    ax.tick_params(axis="x", labelsize=8.5)
    ax.grid(axis="x", color="#DDDDDD", linewidth=0.6, linestyle=":")
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(EDGE)
    ax.spines["bottom"].set_color(EDGE)
    fig.tight_layout()
    save(fig, "fig2-4-keyspace.png")


# ---------------------------------------------------------------- 图 3-1
def fig_architecture():
    fig, ax = new_ax(7.0, 4.6, (0, 10), (0, 7.2))
    bands = [
        (5.35, "表现层", ["密码机", "四转子", "拆解", "实验", "分析", "挑战"], FILL_PRIMARY, PRIMARY),
        (3.55, "服务层", ["接口校验", "业务编排", "任务调度", "持久化"], FILL_ACCENT, ACCENT),
        (1.55, "核心层", ["引擎", "拆解数据", "语言评分", "搜索与剪枝"], FILL_LIMIT, LIMIT),
    ]
    for y, name, items, fc, ec in bands:
        ax.add_patch(FancyBboxPatch((0.6, y - 0.72), 8.8, 1.44, boxstyle="round,pad=0.02,rounding_size=0.05",
                                    facecolor="white", edgecolor=ec, lw=0.9, zorder=0))
        ax.text(1.25, y + 0.95, name, fontsize=9.5, fontweight="bold", color=ec)
        n = len(items)
        w = min(1.28, 8.0 / n - 0.14)
        step = 8.55 / n
        for i, it in enumerate(items):
            x = 0.85 + step * (i + 0.5)
            box(ax, x, y, w, 0.82, it, fc=fc, ec=ec, fs=8.4)
    arrow(ax, (5.0, 4.62), (5.0, 4.05), color=GRAY)
    arrow(ax, (5.0, 2.62), (5.0, 2.05), color=GRAY)
    ax.text(5.25, 4.32, "REST / JSON", fontsize=8, color=GRAY)
    ax.text(5.25, 2.32, "函数调用", fontsize=8, color=GRAY)
    ax.text(5.0, 6.85, "前端不承担密码学计算，全部中间量由核心层产出", ha="center", fontsize=8.6, color=INK)
    save(fig, "fig3-1-architecture.png")


# ---------------------------------------------------------------- 图 3-2
def fig_modules():
    fig, ax = new_ax(7.0, 3.9, (0, 10), (0, 5.6))
    mods = [
        ("仿真\n加解密与步进", FILL_PRIMARY, PRIMARY, 1.6, 3.9),
        ("拆解\n转子与整机分层", FILL_PRIMARY, PRIMARY, 4.0, 3.9),
        ("交互\n键盘与信号路径", FILL_PRIMARY, PRIMARY, 6.4, 3.9),
        ("教学\n八组实验", FILL_ACCENT, ACCENT, 8.4, 3.9),
        ("分析\n评分与搜索", FILL_LIMIT, LIMIT, 1.6, 1.5),
        ("破解\n后台会话与报告", FILL_LIMIT, LIMIT, 4.0, 1.5),
        ("挑战\n关卡与计时", FILL_ACCENT, ACCENT, 6.4, 1.5),
        ("调查\n前后测与可用性", FILL_NEUTRAL, GRAY, 8.4, 1.5),
    ]
    for t, fc, ec, x, y in mods:
        box(ax, x, y, 2.05, 1.35, t, fc=fc, ec=ec, fs=8.6)
    box(ax, 5.0, 5.15, 9.0, 0.55, "统一引擎输出（EnigmaConfig · SignalStep · StepInfo）", fc="white", ec=EDGE, fs=8.8, bold=True)
    for x in (1.6, 4.0, 6.4, 8.4):
        arrow(ax, (x, 4.82), (x, 4.6), color=GRAY, lw=0.7)
    ax.text(5.0, 0.45, "八组模块共用同一套引擎数据，禁止各自重算", ha="center", fontsize=8.6, color=INK)
    save(fig, "fig3-2-modules.png")


# ---------------------------------------------------------------- 图 4-1
def fig_engine():
    fig, ax = new_ax(7.0, 3.6, (0, 10), (0, 5.2))
    box(ax, 3.0, 3.6, 4.6, 1.5, "主引擎（面向对象）\n记录信号路径与步进信息", fc=FILL_PRIMARY, ec=PRIMARY, fs=8.8)
    box(ax, 7.4, 3.6, 3.2, 1.5, "加速引擎（扁平化）\n仅输出明文", fc=FILL_ACCENT, ec=ACCENT, fs=8.8)
    box(ax, 5.0, 1.45, 6.6, 0.95, "共用数据表：转子接线 · 缺口 · 反射器 · 薄反射器", fc=FILL_NEUTRAL, ec=GRAY, fs=8.5)
    box(ax, 2.8, 0.35, 3.6, 0.55, "同一组测试向量约束", fc="white", ec=EDGE, fs=8.4, bold=True)
    arrow(ax, (5.0, 2.85), (3.4, 1.95), color=GRAY, lw=0.9)
    arrow(ax, (5.2, 2.85), (7.2, 1.95), color=GRAY, lw=0.9)
    arrow(ax, (5.3, 3.6), (5.75, 3.6), color=ACCENT, lw=1.0, style="<|-|>", ls="--")
    ax.text(5.5, 4.35, "对拍一致", ha="center", fontsize=8.2, color=ACCENT)
    save(fig, "fig4-1-engine.png")


# ---------------------------------------------------------------- 图 4-2
def fig_trace():
    fig, ax = new_ax(6.2, 5.0, (0, 10), (0, 8.4))
    steps = [
        (7.3, "按键：取字母，先执行步进"),
        (6.0, "插线板（键盘侧）→ 记录"),
        (4.7, "自右向左：转子 III / II / I 正向 → 逐段记录"),
        (3.35, "是否有反射器？"),
        (2.0, "反射器折返 → 自左向右：I / II / III 反向 → 逐段记录"),
        (0.8, "插线板（灯板侧）→ 灯板 → 返回密文与路径"),
    ]
    for y, t in steps:
        if t.startswith("是否"):
            box(ax, 5.0, y, 4.4, 0.85, t, fc=FILL_LIMIT, ec=LIMIT, fs=8.6, bold=True)
        else:
            box(ax, 5.0, y, 5.6, 0.9, t, fc=FILL_NEUTRAL, ec=EDGE, fs=8.4)
    for y1, y2 in [(7.3, 6.45), (6.0, 5.15), (4.7, 3.8), (2.0, 1.25)]:
        arrow(ax, (5.0, y1 - 0.45), (5.0, y2 + 0.45))
    arrow(ax, (5.0, 3.35 - 0.43), (5.0, 2.45), color=PRIMARY, lw=0.9)
    ax.text(5.15, 2.95, "是", fontsize=8.2, color=PRIMARY)
    arrow(ax, (7.2, 3.35), (8.6, 3.35), color=ACCENT, lw=0.9, rad=0.0)
    arrow(ax, (8.6, 3.35), (8.6, 0.8), color=ACCENT, lw=0.9)
    arrow(ax, (8.6, 0.8), (7.8, 0.8), color=ACCENT, lw=0.9)
    ax.text(8.75, 2.2, "否：插入不折返标记", fontsize=7.8, color=ACCENT, rotation=90, va="center")
    save(fig, "fig4-2-trace.png")


# ---------------------------------------------------------------- 图 4-3
def fig_visdata():
    fig, ax = new_ax(7.0, 3.6, (0, 10), (0, 5.2))
    box(ax, 2.0, 2.6, 3.0, 1.6, "核心层引擎\n（唯一计算源）", fc=FILL_PRIMARY, ec=PRIMARY, fs=9, bold=True)
    box(ax, 5.3, 2.6, 2.6, 1.6, "服务层\n序列化为 JSON", fc=FILL_ACCENT, ec=ACCENT, fs=9)
    comps = [("三维舞台", 8.85, 4.15), ("转子窗口", 8.85, 3.0), ("X-Ray 接线", 8.85, 1.85), ("拆解与路径图", 8.85, 0.7)]
    for t, x, y in comps:
        box(ax, x, y, 1.9, 0.9, t, fc=FILL_NEUTRAL, ec=GRAY, fs=8.2)
        arrow(ax, (6.6, 2.6), (7.9, y), color=GRAY, lw=0.7, rad=0.0)
    arrow(ax, (3.5, 2.6), (4.0, 2.6), color=GRAY, lw=0.9)
    ax.text(2.0, 1.35, "前端只做位置映射与着色\n不重新计算任何置换", ha="center", fontsize=8.6, color=INK)
    save(fig, "fig4-3-visdata.png")


# ---------------------------------------------------------------- 图 5-1
def fig_attack_flow():
    fig, ax = new_ax(7.0, 3.4, (0, 10), (0, 4.9))
    stages = [
        ("侦察", "字母频率\n重合指数\n密文长度", 1.35, FILL_PRIMARY, PRIMARY),
        ("假设", "已知量\n未知量\n搜索维度", 3.65, FILL_PRIMARY, PRIMARY),
        ("搜索", "枚举或推导\n后台分片\n进度反馈", 5.95, FILL_ACCENT, ACCENT),
        ("验证", "候选排序\n回代检验\n报告生成", 8.25, FILL_LIMIT, LIMIT),
    ]
    for name, body, x, fc, ec in stages:
        box(ax, x, 2.55, 2.0, 1.05, name, fc=fc, ec=ec, fs=10, bold=True)
        ax.text(x, 1.35, body, ha="center", va="center", fontsize=8.2, color=INK, linespacing=1.6,
                bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#DDDDDD", lw=0.6))
    for x1, x2 in [(2.0, 2.6), (4.3, 4.9), (6.6, 7.2)]:
        arrow(ax, (x1, 2.55), (x2, 2.55), color=GRAY, lw=1.0)
    arrow(ax, (8.25, 1.95), (1.35, 1.95), color=ACCENT, lw=0.9, rad=0.18, ls="--")
    ax.text(4.8, 0.35, "验证失败时回到假设或侦察阶段，中间结果全部保留", ha="center", fontsize=8.4, color=ACCENT)
    save(fig, "fig5-1-attack-flow.png")


# ---------------------------------------------------------------- 图 5-2
def fig_experiments():
    fig, ax = new_ax(7.0, 3.8, (0, 10), (0, 5.4))
    groups = [("替换层", 2.3, PRIMARY, ["01 单表替换", "02 单转子"]),
              ("结构层", 5.0, ACCENT, ["03 转子步进", "04 多转子", "05 反射器", "06 插线板"]),
              ("分析层", 8.0, LIMIT, ["07 双步进", "08 密钥空间"])]
    for name, x, color, items in groups:
        ax.text(x, 4.9, name, ha="center", fontsize=9.2, fontweight="bold", color=color)
        n = len(items)
        h = min(0.95, 3.4 / n)
        for i, it in enumerate(items):
            y = 4.2 - i * (h + 0.16)
            box(ax, x, y, 2.0, h, it, fc="white", ec=color, fs=8.4)
        ax.add_patch(FancyBboxPatch((x - 1.15, 4.2 - (n - 1) * (h + 0.16) - h / 2 - 0.18), 2.3,
                                    (n - 1) * (h + 0.16) + h + 0.36,
                                    boxstyle="round,pad=0.02,rounding_size=0.04",
                                    facecolor="none", edgecolor=color, lw=0.6, ls="--", zorder=0))
    for x1, x2 in [(3.5, 3.9), (6.2, 6.6)]:
        arrow(ax, (x1, 3.0), (x2, 3.0), color=GRAY, lw=1.0)
    save(fig, "fig5-2-experiments.png")


# ---------------------------------------------------------------- 图 6-1
def fig_test_strategy():
    fig, ax = new_ax(7.0, 3.6, (0, 10), (0, 5.2))
    layers = [
        ("效果层", "性能实验 · 教学效果调查", "统计量", 4.3, FILL_LIMIT, LIMIT, 5.2),
        ("交互层", "页面渲染与交互反馈", "是否可操作且一致", 3.1, FILL_ACCENT, ACCENT, 6.6),
        ("接口层", "REST 路径与参数校验", "返回结构与错误码", 1.9, FILL_PRIMARY, PRIMARY, 8.0),
        ("算法层", "加解密 · 步进 · 拆解数据", "与测试向量一致", 0.75, FILL_PRIMARY, PRIMARY, 9.4),
    ]
    for name, body, judge, y, fc, ec, w in layers:
        ax.add_patch(FancyBboxPatch((5.0 - w / 2, y - 0.38), w, 0.76,
                                    boxstyle="round,pad=0.02,rounding_size=0.05",
                                    facecolor=fc, edgecolor=ec, lw=0.9))
        ax.text(5.0 - w / 2 + 0.25, y, name, ha="left", va="center", fontsize=9.2, fontweight="bold", color=ec)
        ax.text(5.0 + 0.35, y, body, ha="center", va="center", fontsize=8.4, color=INK)
        ax.text(5.0 + w / 2 - 0.15, y, judge, ha="right", va="center", fontsize=7.8, color=GRAY)
    save(fig, "fig6-1-test-strategy.png")


if __name__ == "__main__":
    fig_landscape()
    fig_signal_path()
    fig_rotor_layers()
    fig_double_step()
    fig_keyspace()
    fig_architecture()
    fig_modules()
    fig_engine()
    fig_trace()
    fig_visdata()
    fig_attack_flow()
    fig_experiments()
    fig_test_strategy()
