"""教学实验用的古典密码工具：凯撒密码、字母频率统计、固定转子替换。"""

from __future__ import annotations

from collections import Counter
from typing import Dict, List

from .rotors import ALPHABET, ROTORS, REFLECTORS


def caesar_encrypt(text: str, shift: int) -> str:
    out = []
    for ch in text.upper():
        if "A" <= ch <= "Z":
            out.append(chr((ord(ch) - 65 + shift) % 26 + 65))
        else:
            out.append(ch)
    return "".join(out)


def caesar_decrypt(text: str, shift: int) -> str:
    return caesar_encrypt(text, -shift)


def frequency(text: str) -> List[Dict[str, object]]:
    """统计字母频率，返回按出现次数降序的列表。"""
    letters = [c for c in text.upper() if "A" <= c <= "Z"]
    counter = Counter(letters)
    total = len(letters) or 1
    rows = [
        {"letter": ch, "count": counter.get(ch, 0), "ratio": round(counter.get(ch, 0) / total, 4)}
        for ch in ALPHABET
    ]
    rows.sort(key=lambda r: -r["count"])
    return rows


def fixed_rotor_map(rotor: str, position: str = "A", ring: str = "A") -> List[Dict[str, str]]:
    """单个转子在固定位置下的 26 组映射（不步进），用于说明「它其实就是一张替换表」。"""
    cfg = ROTORS[rotor]
    wiring = [ord(c) - 65 for c in cfg["wiring"]]
    p = ord(position.upper()) - 65
    r = ord(ring.upper()) - 65
    shift = (p - r) % 26

    rows = []
    for i in range(26):
        out = (wiring[(i + shift) % 26] - shift) % 26
        rows.append({"input": ALPHABET[i], "output": ALPHABET[out]})
    return rows


def reflector_pairs(reflector: str) -> List[Dict[str, str]]:
    """反射器的 13 组配对，说明信号为什么一定会返回。"""
    wiring = REFLECTORS[reflector]
    seen = set()
    pairs = []
    for i, ch in enumerate(wiring):
        j = ord(ch) - 65
        if i in seen or j in seen:
            continue
        seen.add(i)
        seen.add(j)
        pairs.append({"a": ALPHABET[i], "b": ALPHABET[j]})
    return pairs


def available_rotors() -> List[Dict[str, object]]:
    return [
        {
            "name": name,
            "wiring": cfg["wiring"],
            "notch": cfg["notch"],
            # greek=True 表示 M4 的第四只转子：没有缺口，不参与步进
            "greek": not cfg["notch"],
        }
        for name, cfg in ROTORS.items()
    ]


def available_reflectors() -> List[Dict[str, object]]:
    return [
        {
            "name": name,
            "wiring": wiring,
            "pairs": reflector_pairs(name),
            # 薄反射器只出现在四转子 M4 上
            "thin": name.endswith("-Thin"),
        }
        for name, wiring in REFLECTORS.items()
    ]
