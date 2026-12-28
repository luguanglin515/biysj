"""密码分析性能实验（对应论文「7.3 密码分析性能」一节）。

用法：
    cd backend
    python tests/benchmark.py

对 20 / 50 / 100 / 200 个字母的密文分别执行 3 次完整搜索，
输出平均耗时、吞吐量与 Top-1 命中情况，可直接整理成论文表格。
"""

from __future__ import annotations

import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.cryptanalysis import brute_force_positions
from app.core.machine import Enigma

SOURCE = (
    "THE WEATHER REPORT FOR TODAY SHOWS HEAVY RAIN OVER THE NORTHERN SECTIONS "
    "AND A STRONG WIND FROM THE WEST THE ENEMY FLEET LEFT THE HARBOUR LAST "
    "NIGHT AND IS HEADING NORTH AT FULL SPEED SEND REINFORCEMENTS TO THE "
    "EASTERN FRONT AND HOLD THE BRIDGE UNTIL THE SECOND DIVISION ARRIVES"
).replace(" ", "")

KEY = "XQK"
ROTORS = ("I", "II", "III")
RINGS = ("A", "A", "A")
REFLECTOR = "B"
ROUNDS = 3


def make_cipher(length: int) -> str:
    plain = SOURCE[:length]
    machine = Enigma(ROTORS, KEY, RINGS, REFLECTOR)
    cipher, _ = machine.process(plain)
    return cipher


def main() -> None:
    print(f"配置：转子 {' '.join(ROTORS)} / 环 {''.join(RINGS)} / 反射器 {REFLECTOR} / 无插线板")
    print(f"真实起始位置：{KEY}，每档重复 {ROUNDS} 次取平均\n")
    print("| 密文长度 | 平均耗时(s) | 吞吐(密钥/秒) | Top-1 正确 | 与第二名分差 |")
    print("|---|---|---|---|---|")

    for length in (20, 50, 100, 200):
        cipher = make_cipher(length)
        elapsed = []
        top_ok = False
        gap = 0.0
        for _ in range(ROUNDS):
            started = time.perf_counter()
            res = brute_force_positions(cipher, ROTORS, RINGS, REFLECTOR, None, top_k=3)
            elapsed.append(time.perf_counter() - started)
            top_ok = res["candidates"][0]["positions"] == KEY
            if len(res["candidates"]) > 1:
                gap = res["candidates"][0]["score"] - res["candidates"][1]["score"]
        avg = statistics.mean(elapsed)
        throughput = res["total"] / avg
        print(
            f"| {length} | {avg:.3f} | {throughput:,.0f} | {'是' if top_ok else '否'} | {gap:.2f} |"
        )

    print("\n说明：搜索空间固定为 26³ = 17576；耗时主要随密文长度线性增长，")
    print("因为每个候选都要对整段密文做一次加解密与 n-gram 评分。")


if __name__ == "__main__":
    main()
