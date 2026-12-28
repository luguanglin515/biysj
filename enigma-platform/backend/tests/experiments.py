"""论文第 4~6 章补充实验（环设置对照、剪枝、等价类、插线板、重合指数、性能）。

用法：
    cd backend
    python tests/experiments.py > ../../docs/实验数据-补充实验.md

所有数字均为本机实测，不写死任何一个结果；脚本对同一输入重复执行可复现。
"""

from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.cryptanalysis import brute_force_positions, crib_positions, key_space
from app.core.machine import Enigma, parse_plugboard

ROTORS = ("I", "II", "III")
RINGS = ("A", "A", "A")
REFLECTOR = "B"
KEY = "XQK"

SOURCE = (
    "THE WEATHER REPORT FOR TODAY SHOWS HEAVY RAIN OVER THE NORTHERN SECTIONS "
    "AND A STRONG WIND FROM THE WEST THE ENEMY FLEET LEFT THE HARBOUR LAST "
    "NIGHT AND IS HEADING NORTH AT FULL SPEED SEND REINFORCEMENTS TO THE "
    "EASTERN FRONT AND HOLD THE BRIDGE UNTIL THE SECOND DIVISION ARRIVES"
).replace(" ", "")


def ic(text: str) -> float:
    text = "".join(ch for ch in text.upper() if "A" <= ch <= "Z")
    n = len(text)
    if n < 2:
        return 0.0
    counts = {ch: text.count(ch) for ch in set(text)}
    return sum(v * (v - 1) for v in counts.values()) / (n * (n - 1))


def encrypt(plain: str, key: str = KEY, rings=RINGS, plugboard=None) -> str:
    machine = Enigma(ROTORS, key, rings, REFLECTOR, plugboard)
    out, _ = machine.process(plain)
    return out


def exp1_ring_notch() -> None:
    """E1：环设置对中转子带动时机的影响（论文表 4-2）。"""
    print("\n## E1 环设置对照（转子 I II III，窗口 AAA，逐次按键 300 次）\n")
    print("| 三只转子的环设置 | 中转子首次被带动的按键序号 | 此时三只窗口 | 该次按键被带动的转子 |")
    print("| --- | --- | --- | --- |")
    for ring_letter in ("A", "B", "F", "Z"):
        rings = (ring_letter,) * 3
        machine = Enigma(ROTORS, "AAA", rings, REFLECTOR)
        first = None
        window = ""
        moved = ""
        for step in range(1, 301):
            before = machine.positions()
            _, _, info = machine.encrypt_char("A", trace=False)
            after = machine.positions()
            if before[1] != after[1]:
                first = step
                window = "".join(after)
                moved = "、".join(info.moved)
                break
        print(f"| {ring_letter}{ring_letter}{ring_letter} | {first} | {window} | {moved} |")
    print("\n判据：若缺口被视为转子本体上的固定位置，序号应随环设置整体平移；"
          "若缺口刻在字母环上，序号不随环设置改变。")


def exp2_prune() -> None:
    """E2：已知词长度对滑动剪枝效果的影响（论文 6.4 补充实验）。"""
    print("\n## E2 已知词剪枝效果（200 字母密文，真实位置为偏移 0）\n")
    plain = SOURCE[:200]
    cipher = encrypt(plain)
    print("| 已知词长度 | 可行偏移数 | 总偏移数 | 排除比例 | 真实偏移是否保留 |")
    print("| --- | --- | --- | --- | --- |")
    for m in (5, 8, 12, 16):
        crib = plain[:m]
        offsets = crib_positions(cipher, crib)
        possible = [o for o in offsets if o["possible"]]
        total = len(offsets)
        kept = any(o["offset"] == 0 for o in possible)
        ratio = 1 - len(possible) / total if total else 0
        print(f"| {m} | {len(possible)} | {total} | {ratio:.1%} | {'是' if kept else '否'} |")


def exp3_plugboard() -> None:
    """E3：插线板对数对搜索的影响（论文 6.4 补充实验）。"""
    print("\n## E3 插线板对数的影响（100 字母密文，搜索空间固定 26³）\n")
    print("| 插线板对数 | 插线配置 | 搜索耗时/s | 吞吐/(密钥/秒) | 首选命中 |")
    print("| --- | --- | --- | --- | --- |")
    specs = ["", "AM BK CX DQ EU FS", "AM BK CX DQ EU FS GT HR IP JV"]
    for spec in specs:
        plug = parse_plugboard(spec) if spec else None
        pairs = len(spec.split()) if spec else 0
        plain = SOURCE[:100]
        cipher = encrypt(plain, plugboard=plug)
        started = time.perf_counter()
        res = brute_force_positions(cipher, ROTORS, RINGS, REFLECTOR, plug, top_k=3)
        elapsed = time.perf_counter() - started
        hit = res["candidates"][0]["positions"] == KEY
        print(f"| {pairs} | {spec or '无'} | {elapsed:.3f} | {res['total'] / elapsed:,.0f} | "
              f"{'是' if hit else '否'} |")


def exp4_equivalence() -> None:
    """E4：起始位置等价性（论文 2.4 与 6.4 的枚举验证）。"""
    print("\n## E4 起始位置等价类枚举（明文 30 字母，遍历全部 26³ 起始位置）\n")
    plain = SOURCE[:30]
    seen: dict[str, int] = {}
    for p0 in range(26):
        for p1 in range(26):
            for p2 in range(26):
                key = chr(65 + p0) + chr(65 + p1) + chr(65 + p2)
                cipher = encrypt(plain, key)
                seen[cipher] = seen.get(cipher, 0) + 1
    total = 26 ** 3
    distinct = len(seen)
    largest = max(seen.values())
    print("| 项目 | 数值 |")
    print("| --- | --- |")
    print(f"| 枚举的起始位置数 | {total} |")
    print(f"| 互异密文数（等价类数） | {distinct} |")
    print(f"| 等价造成的重复数 | {total - distinct} |")
    print(f"| 最大等价类大小 | {largest} |")
    print(f"| 等价率 | {1 - distinct / total:.2%} |")


def exp5_ic() -> None:
    """E5：重合指数对照（论文 5.2 侦察阶段）。"""
    print("\n## E5 重合指数对照（同一段英文，200 字母）\n")
    plain = SOURCE[:200]
    caesar = "".join(chr((ord(c) - 65 + 3) % 26 + 65) for c in plain)
    cipher = encrypt(plain)
    print("| 文本类型 | 长度 | 重合指数 | 说明 |")
    print("| --- | --- | --- | --- |")
    print(f"| 英文明文 | {len(plain)} | {ic(plain):.4f} | 英文散文参考值约 0.066 |")
    print(f"| 凯撒密文（移位 3） | {len(caesar)} | {ic(caesar):.4f} | 单表替换，IC 不变 |")
    print(f"| 恩尼格玛密文 | {len(cipher)} | {ic(cipher):.4f} | 随机文本参考值约 0.038 |")


def exp6_performance() -> None:
    """E6：全空间搜索性能（论文表 6-3，每档重复 3 次取平均）。"""
    print("\n## E6 全空间搜索性能（配置 I II III / 环 AAA / 反射器 B / 无插线板）\n")
    print("| 密文长度 | 平均耗时/s | 吞吐/(密钥/秒) | 首选命中 | 命中密钥 | 与第二名分差 |")
    print("| --- | --- | --- | --- | --- | --- |")
    for length in (20, 50, 100, 200):
        plain = SOURCE[:length]
        cipher = encrypt(plain)
        times = []
        res = None
        for _ in range(3):
            started = time.perf_counter()
            res = brute_force_positions(cipher, ROTORS, RINGS, REFLECTOR, None, top_k=3)
            times.append(time.perf_counter() - started)
        avg = sum(times) / len(times)
        top = res["candidates"][0]
        gap = top["score"] - res["candidates"][1]["score"] if len(res["candidates"]) > 1 else 0.0
        print(f"| {length} | {avg:.3f} | {res['total'] / avg:,.0f} | "
              f"{'是' if top['positions'] == KEY else '否'} | {top['positions']} | {gap:.2f} |")


def exp7_keyspace() -> None:
    """E7：密钥空间构成（论文表 2-3 的实测核对）。"""
    print("\n## E7 密钥空间构成（5 选 3，10 对插线）\n")
    print("| 配置项 | 规模 | 对数 |")
    print("| --- | --- | --- |")
    base = key_space(3, 0, include_rings=False)
    print(f"| 仅起始窗口 | {base['positions']:.3e} | {base['effective_log10'] - 0:.2f} |")
    full = key_space(3, 10, include_rings=True)
    print(f"| 含转子排列与 10 对插线（有效） | {full['effective_total']:.2e} | {full['effective_log10']} |")
    print(f"| 再计入环设置（未折算） | {full['total']:.2e} | {full['log10']} |")


def exp8_order_search() -> None:
    """E8：转子排列也未知时的 Bombe（60 种排列 × 26³ 起始位置）。"""
    from app.core.bombe import bombe_search

    print("\n## E8 转子排列未知的 Bombe 搜索（60 种排列 × 17576 起始位置）\n")
    plain = SOURCE[:200]
    plug = parse_plugboard("AM BK CX DQ EU FS")
    cipher = encrypt(plain, plugboard=plug)
    crib = plain[:12]
    started = time.perf_counter()
    res = bombe_search(
        cipher, crib,
        rings=RINGS, reflector=REFLECTOR,
        offset=0, search_orders=True, max_candidates=20,
    )
    elapsed = time.perf_counter() - started
    top = res["candidates"][0] if res["candidates"] else {}
    print("| 项目 | 数值 |")
    print("| --- | --- |")
    print(f"| 检验的（排列，起始位置）组合数 | {res['total']} |")
    print(f"| 被结构矛盾排除 | {res['contradictions']} |")
    print(f"| 通过结构检验并进入插线板推导 | {res['total'] - res['contradictions']} |")
    print(f"| 存活率 | {res['survival_rate']:.4%} |")
    print(f"| 耗时/s | {elapsed:.2f} |")
    print(f"| 候选数（保留上限 20） | {res['candidate_count']} |")
    print(f"| 首选排列 | {top.get('rotors')} |")
    print(f"| 首选起始位置 | {top.get('positions')} |")
    print(f"| 首选插线板 | {top.get('plugboard')} |")
    print(f"| 是否命中真实配置 | "
          f"{'是' if list(top.get('rotors', [])) == list(ROTORS) and top.get('positions') == KEY else '否'} |")


def main() -> None:
    print("# 补充实验实测数据（2026-12-28）")
    print("\n运行环境：Windows 11，Python 3.13，单机回环，不计网络延迟。")
    print("所有表格由 `backend/tests/experiments.py` 直接输出，未做手工修改。")
    exp1_ring_notch()
    exp2_prune()
    exp3_plugboard()
    exp4_equivalence()
    exp5_ic()
    exp6_performance()
    exp7_keyspace()
    exp8_order_search()
    print("\n## 说明\n")
    print("- E1 的“按键序号”自 1 起计；判据见该节。")
    print("- E2 的“可行偏移”指未出现“明文字母等于同位置密文字母”的偏移。")
    print("- E4 的等价类由双步进导致，等价类数即理论上可区分的起始位置数上限。")


if __name__ == "__main__":
    main()

