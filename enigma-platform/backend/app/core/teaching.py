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


def _fixed_points(rotors, positions, rings, reflector, plug, reflected=True) -> List[str]:
    """在给定配置下，逐个字母加密，找出被加密成自身的字母。

    每测一个字母都用一台全新的机器，保证起始位置一致。
    """
    from .machine import Enigma  # 延迟导入，避免与 machine 形成循环依赖

    fixed = []
    for ch in ALPHABET:
        m = Enigma(rotors, positions, rings, reflector, plug or None)
        out, _, _ = m.encrypt_char(ch, trace=False, reflector=reflected)
        if out == ch:
            fixed.append(ch)
    return fixed


def reflector_compare(
    text: str = "THE WEATHER IS FINE",
    rotors=("I", "II", "III"),
    positions=("A", "A", "A"),
    rings=("A", "A", "A"),
    plugboard: str = "",
    reflectors=("A", "B", "C"),
) -> Dict[str, object]:
    """实验五：反射器开关与型号对照。

    对 A / B / C 三种反射器分别加密同一段明文，并额外给出「关闭反射器」的
    单向结果：信号不折返、不走逆映射，因此同一套配置无法再解回明文。
    """
    from .machine import Enigma, parse_plugboard

    plug = parse_plugboard(plugboard) if plugboard else {}
    plain = "".join(c for c in text.upper() if "A" <= c <= "Z")

    rows: List[Dict[str, object]] = []
    for name in reflectors:
        m = Enigma(rotors, positions, rings, name, plug or None)
        cipher, _ = m.process(text)
        back = Enigma(rotors, positions, rings, name, plug or None)
        recovered, _ = back.process(cipher)
        rows.append(
            {
                "name": name,
                "label": f"反射器 {name}",
                "reflector": True,
                "ciphertext": cipher,
                "recovered": recovered,
                "self_decrypt": recovered == plain,
                "fixed_points": _fixed_points(rotors, positions, rings, name, plug),
            }
        )

    # 关闭反射器：同样先步进，但只走正向的插线板 → 转子 → 灯板
    m = Enigma(rotors, positions, rings, reflectors[0], plug or None)
    no_ref_cipher, _ = m.process(text, reflector=False)
    back = Enigma(rotors, positions, rings, reflectors[0], plug or None)
    no_ref_back, _ = back.process(no_ref_cipher, reflector=False)
    rows.append(
        {
            "name": "无",
            "label": "关闭反射器（单向）",
            "reflector": False,
            "ciphertext": no_ref_cipher,
            "recovered": no_ref_back,
            "self_decrypt": no_ref_back == plain,
            "fixed_points": _fixed_points(
                rotors, positions, rings, reflectors[0], plug, reflected=False
            ),
        }
    )

    # 两两比较密文差异，量化「换一枚反射器会改掉多少字母」
    comparisons = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = rows[i]["ciphertext"], rows[j]["ciphertext"]
            diff = sum(1 for x, y in zip(a, b) if x != y) + abs(len(a) - len(b))
            comparisons.append(
                {
                    "left": rows[i]["label"],
                    "right": rows[j]["label"],
                    "diff": diff,
                    "total": max(len(a), len(b)),
                }
            )

    return {
        "plaintext": plain,
        "plugboard": plugboard.upper(),
        "rows": rows,
        "comparisons": comparisons,
    }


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
