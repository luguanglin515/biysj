"""教学效果与可用性调查：题项定义、SUS 计分与统计汇总。

设计依据（见毕业设计方案第 35 节「教学效果测试」）：
- 前后测：同一组理解度题项在「使用平台之前」和「使用平台之后」各答一次，
  两次均值之差即平台对概念理解的即时影响；
- SUS：Brooke(1996) 系统可用性量表的中文译本，10 题 5 级，得分 0~100；
- 总体评价与开放建议：用于解释分数，而不是替代分数。

这里只做「描述统计」，不做显著性检验——样本量通常在 5~20 人之间，
给出均值差与分布已经足以支撑教学辅助效果的讨论。
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional, Sequence

# 理解度题项：前后测使用同一组问题
ITEMS: List[Dict[str, str]] = [
    {"key": "rotor", "question": "我能说清转子内部的 26 根接线是怎样完成替换的"},
    {"key": "ring", "question": "我能解释环设置（Ringstellung）改变的是哪一层"},
    {"key": "stepping", "question": "我能说明转子何时带动左边的转子，包括双步进"},
    {"key": "path", "question": "我能画出一次按键的完整信号路径"},
    {"key": "keyspace", "question": "我能说清密钥空间由哪几部分组成"},
    {"key": "attack", "question": "我能说出破解恩尼格玛的基本思路"},
]

# 系统可用性量表（SUS）中文版
SUS_ITEMS: List[str] = [
    "我愿意经常使用这个平台",
    "我觉得这个平台过于复杂",
    "我认为这个平台容易使用",
    "我需要技术人员帮助才能使用这个平台",
    "我觉得平台的各个功能整合得很好",
    "我觉得平台中有太多不一致的地方",
    "我认为大多数人能很快学会使用这个平台",
    "我觉得这个平台用起来很麻烦",
    "使用这个平台时我很有信心",
    "我需要先学会很多东西才能开始使用这个平台",
]

SCALE = {
    "min": 1,
    "max": 5,
    "labels": {1: "完全不同意", 2: "不同意", 3: "一般", 4: "同意", 5: "完全同意"},
}

ROLES = ["学生", "教师", "其他"]


def _clamp_scale(value: object, field: str) -> int:
    try:
        num = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise ValueError(f"{field} 必须是 1~5 的整数")
    if num < SCALE["min"] or num > SCALE["max"]:
        raise ValueError(f"{field} 必须是 1~5 的整数")
    return num


def validate_submission(payload: Dict) -> Dict:
    """把前端提交的问卷整理成可入库的结构，并做完整性校验。"""
    role = str(payload.get("role") or "学生").strip()
    if role not in ROLES:
        raise ValueError(f"角色必须是 {'/'.join(ROLES)} 之一")

    pre = payload.get("pre") or {}
    post = payload.get("post") or {}
    sus = payload.get("sus") or []

    pre_out, post_out = {}, {}
    for item in ITEMS:
        key = item["key"]
        pre_out[key] = _clamp_scale(pre.get(key), f"使用前第 {key} 题")
        post_out[key] = _clamp_scale(post.get(key), f"使用后第 {key} 题")

    if len(sus) != len(SUS_ITEMS):
        raise ValueError(f"可用性量表需要 {len(SUS_ITEMS)} 个作答")
    sus_out = [_clamp_scale(v, f"可用性第 {i + 1} 题") for i, v in enumerate(sus)]

    overall = _clamp_scale(payload.get("overall", 3), "总体评价")
    comment = str(payload.get("comment") or "").strip()[:1000]

    return {
        "role": role,
        "pre": pre_out,
        "post": post_out,
        "sus": sus_out,
        "overall": overall,
        "comment": comment,
    }


def sus_score(answers: Sequence[int]) -> float:
    """SUS 计分：奇数题取 (x−1)，偶数题取 (5−x)，求和后乘 2.5。"""
    if len(answers) != len(SUS_ITEMS):
        raise ValueError("SUS 作答数量不正确")
    total = 0
    for i, value in enumerate(answers):
        if i % 2 == 0:
            total += value - 1
        else:
            total += 5 - value
    return round(total * 2.5, 2)


def sus_grade(score: float) -> str:
    if score >= 85:
        return "优秀"
    if score >= 72:
        return "良好"
    if score >= 51:
        return "尚可"
    if score >= 30:
        return "较差"
    return "不可用"


def _mean(values: Sequence[float]) -> Optional[float]:
    return round(sum(values) / len(values), 2) if values else None


def summarize(rows: Sequence[Dict]) -> Dict:
    """把若干份问卷汇总成前测/后测均值、逐题提升、SUS 与总体评价。"""
    n = len(rows)
    if n == 0:
        return {
            "n": 0,
            "items": [
                {"key": i["key"], "question": i["question"],
                 "pre_mean": None, "post_mean": None, "gain": None}
                for i in ITEMS
            ],
            "pre_mean": None,
            "post_mean": None,
            "gain": None,
            "sus": {"n": 0, "mean": None, "min": None, "max": None, "grade": "—"},
            "overall_mean": None,
            "by_role": {},
            "comments": [],
            "latest": None,
        }

    items = []
    pre_all, post_all = [], []
    for item in ITEMS:
        key = item["key"]
        pre_vals = [float(r["pre"].get(key, 0)) for r in rows if r["pre"].get(key)]
        post_vals = [float(r["post"].get(key, 0)) for r in rows if r["post"].get(key)]
        pre_means = _mean(pre_vals)
        post_means = _mean(post_vals)
        gain = (
            round(post_means - pre_means, 2)
            if pre_means is not None and post_means is not None
            else None
        )
        items.append(
            {
                "key": key,
                "question": item["question"],
                "pre_mean": pre_means,
                "post_mean": post_means,
                "gain": gain,
            }
        )
        pre_all.extend(pre_vals)
        post_all.extend(post_vals)

    sus_values = [sus_score(r["sus"]) for r in rows if r.get("sus")]
    overall_values = [float(r["overall"]) for r in rows if r.get("overall")]

    by_role: Dict[str, Dict[str, object]] = {}
    for role in ROLES:
        subset = [r for r in rows if r["role"] == role]
        if not subset:
            continue
        by_role[role] = {
            "n": len(subset),
            "post_mean": _mean(
                [float(sum(r["post"].values())) / len(ITEMS) for r in subset]
            ),
            "sus_mean": _mean([sus_score(r["sus"]) for r in subset if r.get("sus")]),
        }

    comments = [
        {"role": r["role"], "comment": r["comment"], "created_at": r["created_at"]}
        for r in rows
        if r.get("comment")
    ][-10:]

    pre_mean = _mean(pre_all)
    post_mean = _mean(post_all)
    return {
        "n": n,
        "items": items,
        "pre_mean": pre_mean,
        "post_mean": post_mean,
        "gain": (
            round(post_mean - pre_mean, 2)
            if pre_mean is not None and post_mean is not None
            else None
        ),
        "sus": {
            "n": len(sus_values),
            "mean": _mean(sus_values),
            "min": min(sus_values) if sus_values else None,
            "max": max(sus_values) if sus_values else None,
            "grade": sus_grade(_mean(sus_values)) if sus_values else "—",
        },
        "overall_mean": _mean(overall_values),
        "by_role": by_role,
        "comments": comments,
        "latest": max((r["created_at"] for r in rows), default=None),
    }


def to_markdown(rows: Sequence[Dict], summary: Dict) -> str:
    """把问卷结果整理成可直接放进论文/报告的 Markdown。"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# 恩尼格玛虚拟实验平台 · 教学效果与可用性调查报告",
        "",
        f"- 生成时间：{now}",
        f"- 有效问卷：{summary['n']} 份",
        "",
    ]
    if summary["n"] == 0:
        lines.append("暂无问卷数据。")
        return "\n".join(lines)

    lines += [
        "## 一、概念理解（前后测，1~5 分自评）",
        "",
        "| 题项 | 使用前均值 | 使用后均值 | 提升 |",
        "| --- | --- | --- | --- |",
    ]
    for item in summary["items"]:
        lines.append(
            f"| {item['question']} | {item['pre_mean']} | {item['post_mean']} | {item['gain']} |"
        )
    lines += [
        "",
        f"总体：使用前 {summary['pre_mean']} 分，使用后 {summary['post_mean']} 分，"
        f"提升 {summary['gain']} 分。",
        "",
        "## 二、系统可用性（SUS）",
        "",
        f"- 平均得分：{summary['sus']['mean']}（{summary['sus']['grade']}）",
        f"- 得分区间：{summary['sus']['min']} ~ {summary['sus']['max']}",
        f"- 总体评价均值：{summary['overall_mean']} / 5",
        "",
    ]
    if summary["by_role"]:
        lines += ["## 三、分角色统计", "", "| 角色 | 人数 | 使用后均值 | SUS |", "| --- | --- | --- | --- |"]
        for role, data in summary["by_role"].items():
            lines.append(
                f"| {role} | {data['n']} | {data['post_mean']} | {data['sus_mean']} |"
            )
        lines.append("")

    if summary["comments"]:
        lines += ["## 四、开放建议", ""]
        for c in summary["comments"]:
            lines.append(f"- （{c['role']}，{c['created_at']}）{c['comment']}")
        lines.append("")

    lines += [
        "---",
        "",
        "说明：本调查只做描述统计，用于评估平台的教学辅助效果与可用性，"
        "不构成严格的教育学实验结论。",
    ]
    return "\n".join(lines)
