"""论文第 7 章实验数据生成脚本。

用法：
    cd backend
    python tests/experiments.py

输出：
    docs/thesis/data/exp1_success.json     破解成功率 vs 密文长度
    docs/thesis/data/exp2_speed.json       搜索耗时与吞吐
    docs/thesis/data/exp3_ic.json          重合指数对照
    docs/thesis/data/exp4_crib.json        Crib 剪枝效率
    docs/thesis/data/exp5_plugboard.json   插线板对位置搜索的影响
    docs/thesis/data/summary.md            可直接粘进论文的表格

所有随机抽样都固定种子，重跑结果一致。
"""

from __future__ import annotations

import json
import os
import random
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.attack import crib_candidates, crib_prune, recon
from app.core.cryptanalysis import brute_force_positions
from app.core.machine import Enigma

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "docs", "thesis", "data")

ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ROTORS = ("I", "II", "III")
RINGS = ("A", "A", "A")
REFLECTOR = "B"

# 一段无空格英文，长度足够覆盖所有实验
SOURCE = (
    "THE WEATHER REPORT FOR TODAY SHOWS HEAVY RAIN OVER THE NORTHERN SECTIONS "
    "AND A STRONG WIND FROM THE WEST THE ENEMY FLEET LEFT THE HARBOUR LAST "
    "NIGHT AND IS HEADING NORTH AT FULL SPEED SEND REINFORCEMENTS TO THE "
    "EASTERN FRONT AND HOLD THE BRIDGE UNTIL THE SECOND DIVISION ARRIVES "
    "THE STAFF OFFICER WILL REPORT TO HEADQUARTERS BEFORE THE OPERATION "
    "BEGINS AND ALL UNITS MUST MAINTAIN RADIO SILENCE UNTIL FURTHER ORDERS"
).replace(" ", "")

SEED = 20260505

# 英文语料：取自 Python 发行版附带的 PSF 许可证文本（公开、可复现），
# 去空格并转大写后取前 8000 个字母，IC ≈ 0.0663，与英文理论值一致。
SAMPLE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "app",
    "data",
    "english_sample.txt",
)


def english_sample(length: int) -> str:
    if os.path.exists(SAMPLE_PATH):
        with open(SAMPLE_PATH, encoding="utf-8") as fh:
            text = fh.read().strip()
        if len(text) >= length:
            return text[:length]
        return (text * (length // len(text) + 1))[:length]
    return SOURCE[:length]


def ensure_dir() -> None:
    os.makedirs(OUT, exist_ok=True)


def encrypt(plain: str, key: str, plugboard: dict | None = None) -> str:
    machine = Enigma(ROTORS, key, RINGS, REFLECTOR, plugboard)
    cipher, _ = machine.process(plain)
    return cipher


# ----------------------------------------------------------------------
# 实验一：破解成功率随密文长度的变化
# ----------------------------------------------------------------------
def exp1(rounds: int = 40) -> dict:
    rng = random.Random(SEED)
    lengths = [20, 30, 50, 100, 200]
    rows = []
    for length in lengths:
        plain = SOURCE[:length]
        top1 = top5 = 0
        ranks, gaps, times = [], [], []
        failed = []
        for _ in range(rounds):
            key = "".join(rng.choice(ALPHA) for _ in range(3))
            cipher = encrypt(plain, key)
            started = time.perf_counter()
            res = brute_force_positions(
                cipher, ROTORS, RINGS, REFLECTOR, None, top_k=10
            )
            times.append(time.perf_counter() - started)
            cands = res["candidates"]
            keys = [c["positions"] for c in cands]
            rank = keys.index(key) + 1 if key in keys else 11
            ranks.append(rank)
            top1 += rank == 1
            top5 += rank <= 5
            if len(cands) > 1:
                gaps.append(cands[0]["score"] - cands[1]["score"])
            if rank != 1:
                failed.append(
                    {
                        "true_key": key,
                        "top1_key": keys[0],
                        "rank": rank,
                        "gap": round(cands[0]["score"] - cands[1]["score"], 3)
                        if len(cands) > 1
                        else 0.0,
                    }
                )
        rows.append(
            {
                "length": length,
                "rounds": rounds,
                "top1": round(top1 / rounds, 3),
                "top5": round(top5 / rounds, 3),
                "mean_rank": round(statistics.mean(ranks), 2),
                "mean_seconds": round(statistics.mean(times), 3),
                "mean_gap": round(statistics.mean(gaps), 2) if gaps else 0.0,
                "failed": failed,
            }
        )
        print(
            f"[实验一] 长度 {length:>3}：Top-1 {top1}/{rounds}，"
            f"Top-5 {top5}/{rounds}，平均名次 {rows[-1]['mean_rank']}，"
            f"耗时 {rows[-1]['mean_seconds']}s"
        )
    return {"config": {"rotors": ROTORS, "rings": RINGS, "reflector": REFLECTOR}, "rows": rows}


# ----------------------------------------------------------------------
# 实验二：搜索耗时与吞吐
# ----------------------------------------------------------------------
def exp2(rounds: int = 3) -> dict:
    rows = []
    for length in (20, 50, 100, 200, 300):
        plain = SOURCE[:length]
        cipher = encrypt(plain, "XQK")
        times = []
        last = None
        for _ in range(rounds):
            started = time.perf_counter()
            last = brute_force_positions(
                cipher, ROTORS, RINGS, REFLECTOR, None, top_k=3
            )
            times.append(time.perf_counter() - started)
        avg = statistics.mean(times)
        total = int(last["total"])
        rows.append(
            {
                "length": length,
                "seconds": round(avg, 3),
                "keys_per_second": int(total / avg),
                "per_key_us": round(avg / total * 1e6, 1),
            }
        )
        print(
            f"[实验二] 长度 {length:>3}：{avg:.3f}s，"
            f"{rows[-1]['keys_per_second']:,} 密钥/秒，单密钥 {rows[-1]['per_key_us']} 微秒"
        )
    return {"total_keys": 26 ** 3, "rows": rows}


# ----------------------------------------------------------------------
# 实验三：重合指数对照
# ----------------------------------------------------------------------
def exp3(rounds: int = 10) -> dict:
    rng = random.Random(SEED + 1)
    lengths = [50, 100, 200, 500, 1000]
    rows = []
    for length in lengths:
        english = english_sample(length)
        enigma = encrypt(english, "XQK")
        caesar = "".join(ALPHA[(ALPHA.index(c) + 7) % 26] for c in english)
        random_text = "".join(rng.choice(ALPHA) for _ in range(length))
        row = {"length": length}
        for name, text in (
            ("english", english),
            ("caesar", caesar),
            ("enigma", enigma),
            ("random", random_text),
        ):
            row[name] = round(recon(text)["ic"], 5)
        rows.append(row)
        print(
            f"[实验三] 长度 {length:>4}：英文 {row['english']}｜凯撒 {row['caesar']}"
            f"｜恩尼格玛 {row['enigma']}｜随机 {row['random']}"
        )
    return {
        "reference": {"english": 0.0667, "random": 0.0385},
        "rows": rows,
    }


# ----------------------------------------------------------------------
# 实验四：Crib 剪枝效率
# ----------------------------------------------------------------------
def exp4() -> dict:
    cipher = encrypt(SOURCE[:60], "XQK")
    rows = []
    for size in (5, 6, 8, 10, 13, 15, 20):
        crib = SOURCE[:size]
        prune = crib_prune(cipher, crib)
        cand = crib_candidates(cipher, crib, ROTORS, RINGS, REFLECTOR, None)
        survivors = int(cand["candidate_count"])
        rows.append(
            {
                "crib_len": size,
                "total_offsets": int(prune["total_offsets"]),
                "viable": int(prune["viable_offsets"]),
                "eliminated": int(prune["eliminated"]),
                "elimination_ratio": round(float(prune["elimination_ratio"]), 3),
                "survivor_keys": survivors,
            }
        )
        print(
            f"[实验四] crib {size:>2} 字母：可行偏移 {rows[-1]['viable']}/"
            f"{rows[-1]['total_offsets']}（剔除 {rows[-1]['elimination_ratio']*100:.1f}%），"
            f"幸存起始位置 {survivors}"
        )
    return {"ciphertext_length": 60, "rows": rows}


# ----------------------------------------------------------------------
# 实验六：起始位置的等价关系（为何 17576 个位置不等于 17576 个密钥流）
# ----------------------------------------------------------------------
def exp6() -> dict:
    """枚举全部起始位置，统计不同密钥流数量，并验证缺口处的等价关系。"""
    from collections import Counter

    from app.core.cryptanalysis import FastEnigma

    plain = SOURCE[:60]
    data = [ord(c) - 65 for c in plain]
    fast = FastEnigma(ROTORS, RINGS, REFLECTOR, None)

    streams = {}
    for p0 in range(26):
        for p1 in range(26):
            for p2 in range(26):
                key = ALPHA[p0] + ALPHA[p1] + ALPHA[p2]
                streams.setdefault(tuple(fast.run((p0, p1, p2), data)), []).append(key)

    sizes = Counter(len(v) for v in streams.values())

    notch = ALPHA.index("E")      # 转子 II 的缺口
    after = (notch + 1) % 26
    right_ok = [i for i in range(26) if i != ALPHA.index("V")]

    def cipher(positions):
        return bytes(fast.run(positions, data))

    at_notch_total = at_notch_equal = 0
    elsewhere_total = elsewhere_equal = 0
    other_mid = (notch + 8) % 26
    for left in range(26):
        for right in right_ok:
            at_notch_total += 1
            if cipher((left, notch, right)) == cipher(((left + 1) % 26, after, right)):
                at_notch_equal += 1

            elsewhere_total += 1
            if cipher((left, other_mid, right)) == cipher(
                ((left + 1) % 26, (other_mid + 1) % 26, right)
            ):
                elsewhere_equal += 1

    print(
        f"[实验六] 17576 个起始位置产生 {len(streams)} 种密钥流；"
        f"二元等价 {sizes.get(2, 0)} 组。"
    )
    print(
        f"[实验六] 中转子在缺口：等价 {at_notch_equal}/{at_notch_total}；"
        f"不在缺口：等价 {elsewhere_equal}/{elsewhere_total}"
    )
    return {
        "window": len(plain),
        "positions": 26 ** 3,
        "distinct_streams": len(streams),
        "group_sizes": {str(k): v for k, v in sorted(sizes.items())},
        "at_notch": {"tested": at_notch_total, "equal": at_notch_equal},
        "elsewhere": {"tested": elsewhere_total, "equal": elsewhere_equal},
        "examples": [v for v in streams.values() if len(v) == 2][:3],
    }


# ----------------------------------------------------------------------
# 实验五：插线板对位置搜索的影响
# ----------------------------------------------------------------------
def exp5(rounds: int = 10) -> dict:
    rng = random.Random(SEED + 2)
    plain = SOURCE[:100]
    plans = {
        0: None,
        3: {"A": "M", "M": "A", "F": "I", "I": "F", "N": "V", "V": "N"},
        6: {
            "A": "M", "M": "A", "F": "I", "I": "F", "N": "V", "V": "N",
            "P": "S", "S": "P", "T": "U", "U": "T", "W": "Z", "Z": "W",
        },
        10: {
            "A": "M", "M": "A", "F": "I", "I": "F", "N": "V", "V": "N",
            "P": "S", "S": "P", "T": "U", "U": "T", "W": "Z", "Z": "W",
            "B": "L", "L": "B", "C": "Q", "Q": "C", "D": "H", "H": "D",
            "E": "J", "J": "E",
        },
    }
    rows = []
    for pairs, plug in plans.items():
        top1 = 0
        times = []
        for _ in range(rounds):
            key = "".join(rng.choice(ALPHA) for _ in range(3))
            cipher = encrypt(plain, key, plug)
            started = time.perf_counter()
            res = brute_force_positions(
                cipher, ROTORS, RINGS, REFLECTOR, None, top_k=1
            )
            times.append(time.perf_counter() - started)
            top1 += res["candidates"][0]["positions"] == key
        rows.append(
            {
                "plug_pairs": pairs,
                "rounds": rounds,
                "top1": round(top1 / rounds, 3),
                "mean_seconds": round(statistics.mean(times), 3),
            }
        )
        print(
            f"[实验五] 插线 {pairs} 对：Top-1 命中 {top1}/{rounds}"
            f"（{rows[-1]['top1']*100:.0f}%），耗时 {rows[-1]['mean_seconds']}s"
        )
    return {
        "note": "搜索时仍假设无插线板，用于说明插线板为何使朴素位置搜索失效",
        "rows": rows,
    }


def write_summary(data: dict) -> None:
    lines = ["# 论文实验数据汇总", ""]
    lines.append("> 由 `backend/tests/experiments.py` 自动生成，固定随机种子，可复现。")
    lines.append("")

    lines.append("## 表 7-1 破解成功率与密文长度的关系")
    lines.append("")
    lines.append("| 密文长度 | Top-1 命中率 | Top-5 命中率 | 平均名次 | 平均耗时(s) | 与次优分差 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for r in data["exp1"]["rows"]:
        lines.append(
            f"| {r['length']} | {r['top1']*100:.0f}% | {r['top5']*100:.0f}% | "
            f"{r['mean_rank']} | {r['mean_seconds']} | {r['mean_gap']} |"
        )
    lines.append("")

    lines.append("## 表 7-2 搜索耗时与吞吐")
    lines.append("")
    lines.append("| 密文长度 | 平均耗时(s) | 吞吐(密钥/秒) | 单密钥耗时(μs) |")
    lines.append("| --- | --- | --- | --- |")
    for r in data["exp2"]["rows"]:
        lines.append(
            f"| {r['length']} | {r['seconds']} | {r['keys_per_second']:,} | {r['per_key_us']} |"
        )
    lines.append("")
    lines.append(f"搜索空间固定为 26³ = {data['exp2']['total_keys']} 个起始位置。")
    lines.append("")

    lines.append("## 表 7-3 重合指数对照")
    lines.append("")
    lines.append(
        "> 英文语料取自 `backend/app/data/english_sample.txt`（PSF 许可证文本前 8000 字母），"
        "恩尼格玛密文由该语料以密钥 XQK 加密得到。"
    )
    lines.append("")
    lines.append("| 文本长度 | 英文 | 凯撒密文 | 恩尼格玛密文 | 随机字母 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for r in data["exp3"]["rows"]:
        lines.append(
            f"| {r['length']} | {r['english']} | {r['caesar']} | {r['enigma']} | {r['random']} |"
        )
    lines.append("")
    lines.append("参考值：英文 0.0667，完全随机 0.0385。")
    lines.append("")

    lines.append("## 表 7-4 Crib 剪枝效率")
    lines.append("")
    lines.append("| 已知词长度 | 可行偏移 | 剔除比例 | 幸存起始位置 |")
    lines.append("| --- | --- | --- | --- |")
    for r in data["exp4"]["rows"]:
        lines.append(
            f"| {r['crib_len']} | {r['viable']}/{r['total_offsets']} | "
            f"{r['elimination_ratio']*100:.1f}% | {r['survivor_keys']} |"
        )
    lines.append("")

    lines.append("## 表 7-5 插线板对朴素位置搜索的影响")
    lines.append("")
    lines.append("| 插线板对数 | Top-1 命中率 | 平均耗时(s) |")
    lines.append("| --- | --- | --- |")
    for r in data["exp5"]["rows"]:
        lines.append(
            f"| {r['plug_pairs']} | {r['top1']*100:.0f}% | {r['mean_seconds']} |"
        )
    lines.append("")
    lines.append("注：搜索时仍假设无插线板，用于说明插线板为何让朴素搜索失效。")

    if "exp6" in data:
        e6 = data["exp6"]
        lines.append("")
        lines.append("## 表 7-6 起始位置的等价关系")
        lines.append("")
        lines.append(
            f"- 起始位置总数：{e6['positions']}"
            f"\n- 不同密钥流数（{e6['window']} 字母窗口）：{e6['distinct_streams']}"
            f"\n- 二元等价组：{e6['group_sizes'].get('2', 0)}"
            f"\n- 中转子在缺口时的等价对数：{e6['at_notch']['equal']}/{e6['at_notch']['tested']}"
            f"\n- 对照（中转子不在缺口）：{e6['elsewhere']['equal']}/{e6['elsewhere']['tested']}"
        )
        if e6.get("examples"):
            lines.append("")
            lines.append("等价位置示例：" + "、".join(" / ".join(g) for g in e6["examples"]))

    with open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main() -> None:
    ensure_dir()
    started = time.perf_counter()
    runners = {
        "exp1": exp1,
        "exp2": exp2,
        "exp3": exp3,
        "exp4": exp4,
        "exp5": exp5,
        "exp6": exp6,
    }
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1].split(",")
    data = {k: f() for k, f in runners.items() if not only or k in only}
    for name, payload in data.items():
        path = os.path.join(OUT, f"{name}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
    if only is None:
        write_summary(data)
    print(f"\n实验完成，用时 {time.perf_counter() - started:.1f}s，输出目录 {OUT}")


if __name__ == "__main__":
    main()
