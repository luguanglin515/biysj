"""拆解实验室：把整机拆成分层结构，把转子拆成三层同轴结构。

这里的一切都服务于「看见」而不是「计算」：
- 整机按信号流向拆成 键盘 → 插线板 → 转子组 → 反射器 → 灯板；
- 每只转子再拆成「接线芯 / 字母环 / 缺口环」三层，并给出三层之间的
  坐标换算，让 Ringstellung 到底转动了哪一层变得可指认；
- 反射器拆成 13 组固定配对，插线板拆成 26 个孔位与当前连线。

坐标约定（与 machine.py 完全一致）：
- 外壳触点 c：固定不动的 26 个位置，A=0 … Z=25；
- 窗口固定在 c=0 的正上方，显示的字母就是 position；
- 字母环字母 L 所在的外壳触点为 (L - position) % 26；
  反过来说，外壳触点 c 上的字母环字母是 (c + position) % 26；
- 接线芯本体触点 k 与外壳触点的关系为 k = (c + shift) % 26，
  其中 shift = (position - ring) % 26；
- 缺口刻在字母环上，因此它所在的外壳触点随 position 移动，
  但这个缺口字母本身不随 Ringstellung 改变。
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from .machine import Enigma, build_machine
from .rotors import ALPHABET, REFLECTORS, ROTORS

A = ord("A")


def _idx(ch: str) -> int:
    return ord(ch.upper()) - A


def _ch(i: int) -> str:
    return ALPHABET[i % 26]


# ----------------------------------------------------------------------
# 转子解剖
# ----------------------------------------------------------------------
def rotor_anatomy(name: str, position: str, ring: str) -> Dict[str, object]:
    """把一只转子拆成三层，并给出 26 个触点的逐行换算。

    返回字段：
    - core_wiring: 接线芯本体的 26 组固定映射（与位置、环设置无关）
    - contact_rows: 以「外壳触点」为行，给出环字母、芯触点、输出触点
    - notch_contacts: 缺口当前落在哪些外壳触点上
    - shift / window_contact: 关键坐标
    """
    if name not in ROTORS:
        raise ValueError(f"未知转子：{name}")

    cfg = ROTORS[name]
    wiring = [_idx(c) for c in cfg["wiring"]]
    inverse = [0] * 26
    for i, w in enumerate(wiring):
        inverse[w] = i
    notches = [_idx(c) for c in cfg["notch"]]

    p = _idx(position) % 26
    r = _idx(ring) % 26
    shift = (p - r) % 26

    rows = []
    for c in range(26):
        core_in = (c + shift) % 26
        core_out = wiring[core_in]
        shell_out = (core_out - shift) % 26
        ring_letter = _ch(c + p)
        rows.append(
            {
                "shell": c,
                "shell_letter": _ch(c),
                "ring_letter": ring_letter,
                "core_in": core_in,
                "core_in_letter": _ch(core_in),
                "core_out": core_out,
                "core_out_letter": _ch(core_out),
                "shell_out": shell_out,
                "shell_out_letter": _ch(shell_out),
                "is_window": c == 0,
                "is_notch": ring_letter in [_ch(n) for n in notches],
            }
        )

    return {
        "name": name,
        "position": _ch(p),
        "ring": _ch(r),
        "shift": shift,
        "window_contact": 0,
        "window_core_contact": shift,
        "window_core_letter": _ch(shift),
        "notch_letters": [_ch(n) for n in notches],
        "at_notch": _ch(p) in [_ch(n) for n in notches],
        "notch_shell_contacts": [
            (n - p) % 26 for n in notches
        ],
        "core_wiring": [
            {"in": _ch(i), "out": _ch(wiring[i]), "in_idx": i, "out_idx": wiring[i]}
            for i in range(26)
        ],
        "inverse_wiring": [
            {"in": _ch(i), "out": _ch(inverse[i])} for i in range(26)
        ],
        "contact_rows": rows,
        # 三层各自的「当前刻度」：用来画同轴圆环
        "layers": [
            {
                "id": "core",
                "title": "接线芯",
                "subtitle": "26 组固定连线，永不改变",
                "offset": 0,
                "letters": [_ch(i) for i in range(26)],
                "locked": True,
            },
            {
                "id": "ring",
                "title": "字母环",
                "subtitle": f"Ringstellung = {_ch(r)}，可相对接线芯旋转",
                "offset": (-r) % 26,
                "letters": [_ch(i) for i in range(26)],
                "locked": False,
            },
            {
                "id": "notch",
                "title": "缺口环",
                "subtitle": f"缺口在字母环的 {'/'.join(_ch(n) for n in notches)} 上",
                "offset": (-r) % 26,
                "letters": [
                    _ch(i) if _ch(i) in [_ch(n) for n in notches] else ""
                    for i in range(26)
                ],
                "locked": False,
            },
        ],
    }


# ----------------------------------------------------------------------
# 整机分层
# ----------------------------------------------------------------------
def exploded_layers(machine: Enigma) -> List[Dict[str, object]]:
    """按信号经过的顺序给出整机的分层结构。"""
    layers: List[Dict[str, object]] = []

    layers.append(
        {
            "id": "keyboard",
            "index": 0,
            "kind": "keyboard",
            "title": "键盘",
            "subtitle": "26 个按键，按下即闭合电路",
            "detail": {"rows": ["QWERTZUIO", "ASDFGHJK", "PYXCVBNML"]},
        }
    )

    pairs = list(machine.plug_pairs)
    layers.append(
        {
            "id": "plugboard",
            "index": 1,
            "kind": "plugboard",
            "title": "插线板",
            "subtitle": f"{len(pairs)} 对连线，进入和返回各经过一次",
            "detail": {
                "pairs": pairs,
                "linked": sum(1 for _ in pairs) * 2,
            },
        }
    )

    # 转子从右到左是信号去程顺序；展示时按机器摆位从左到右更符合直觉
    for i, rotor in enumerate(machine.rotors):
        layers.append(
            {
                "id": f"rotor-{i}",
                "index": 2 + i,
                "kind": "rotor",
                "slot": machine.slot_names[i],
                "slot_index": i,
                "title": f"转子 {rotor.name}",
                "subtitle": (
                    f"窗口 {rotor.window_letter()} · 环 {rotor.ring_letter()} · "
                    f"缺口 {'/'.join(rotor_notch_letters(rotor.name))}"
                ),
                "detail": {
                    "name": rotor.name,
                    "position": rotor.window_letter(),
                    "ring": rotor.ring_letter(),
                    "at_notch": rotor.at_notch(),
                    "wiring": ROTORS[rotor.name]["wiring"],
                },
            }
        )

    reflector = machine.reflector_name
    layers.append(
        {
            "id": "reflector",
            "index": 2 + len(machine.rotors),
            "kind": "reflector",
            "title": f"反射器 {reflector}",
            "subtitle": "13 组固定配对，信号在此折返",
            "detail": {
                "name": reflector,
                "pairs": reflector_pairs(reflector),
            },
        }
    )

    layers.append(
        {
            "id": "lampboard",
            "index": 3 + len(machine.rotors),
            "kind": "lampboard",
            "title": "灯板",
            "subtitle": "26 盏灯，只有被选中的那盏会亮",
            "detail": {},
        }
    )

    for n, layer in enumerate(layers):
        layer["count"] = len(layers)
        layer["is_last"] = n == len(layers) - 1
        layer["is_first"] = n == 0
    return layers


def rotor_notch_letters(name: str) -> List[str]:
    return list(ROTORS[name]["notch"])


# ----------------------------------------------------------------------
# 反射器与插线板拓扑
# ----------------------------------------------------------------------
def reflector_pairs(name: str) -> List[Dict[str, object]]:
    if name not in REFLECTORS:
        raise ValueError(f"未知反射器：{name}")
    wiring = REFLECTORS[name]
    seen = set()
    pairs = []
    for i, c in enumerate(wiring):
        j = _idx(c)
        if i in seen:
            continue
        seen.add(i)
        seen.add(j)
        pairs.append({"a": _ch(i), "b": _ch(j), "a_idx": i, "b_idx": j})
    return pairs


def reflector_anatomy(name: str) -> Dict[str, object]:
    wiring = [_idx(c) for c in REFLECTORS[name]]
    return {
        "name": name,
        "pairs": reflector_pairs(name),
        "mapping": [{"in": _ch(i), "out": _ch(wiring[i])} for i in range(26)],
        "has_fixed_point": any(wiring[i] == i for i in range(26)),
        "note": "反射器把每个字母接到另一个字母，因此任何字母都不会原样返回。",
    }


def plugboard_topology(pairs: Sequence[str]) -> Dict[str, object]:
    """把 "AM FI" 之类的字符串列表还原成 26 个孔位的连接关系。"""
    link: Dict[str, Optional[str]] = {ch: None for ch in ALPHABET}
    clean = []
    for pair in pairs:
        token = "".join(c for c in str(pair).upper() if "A" <= c <= "Z")
        if len(token) != 2:
            continue
        a, b = token[0], token[1]
        if a == b or link.get(a) or link.get(b):
            continue
        link[a] = b
        link[b] = a
        clean.append({"a": a, "b": b, "a_idx": _idx(a), "b_idx": _idx(b)})

    return {
        "pairs": clean,
        "pair_count": len(clean),
        "jacks": [
            {"letter": ch, "index": _idx(ch), "linked_to": link[ch], "linked": link[ch] is not None}
            for ch in ALPHABET
        ],
    }


# ----------------------------------------------------------------------
# 静态信号剖面（不步进，用于拆解视图叠加）
# ----------------------------------------------------------------------
def static_trace(config: Dict[str, object], letter: str) -> Dict[str, object]:
    """在「当前配置下、转子不转动」的前提下，算出一条完整的信号路径。

    拆解视图是把机器摊开来看，不希望按一次键就整体位移，
    所以这里刻意不做步进，只展示此刻的线路走向。
    """
    machine = build_machine(config)
    idx = _idx(letter)
    if idx < 0 or idx > 25:
        raise ValueError("请输入单个字母")

    steps: List[Dict[str, object]] = [
        {
            "layer": "keyboard",
            "direction": "press",
            "input": _ch(idx),
            "output": _ch(idx),
            "note": f"按下 {_ch(idx)} 键，闭合这一路电路",
        }
    ]
    cur = machine.plugboard.get(idx, idx)
    steps.append(
        {
            "layer": "plugboard",
            "direction": "in",
            "input": _ch(idx),
            "output": _ch(cur),
            "note": (
                f"插线板把 {_ch(idx)} 换到 {_ch(cur)}"
                if cur != idx
                else "该字母没有插线，原样通过"
            ),
        }
    )

    for i in range(len(machine.rotors) - 1, -1, -1):
        rotor = machine.rotors[i]
        nxt = rotor.forward(cur)
        steps.append(
            {
                "layer": f"rotor-{i}",
                "direction": "forward",
                "input": _ch(cur),
                "output": _ch(nxt),
                "note": (
                    f"外壳触点 {_ch(cur)} → 芯触点 "
                    f"{_ch((cur + rotor.shift()) % 26)} → 输出 {_ch(nxt)}"
                ),
                "core_in": _ch((cur + rotor.shift()) % 26),
                "core_out": _ch(rotor.wiring[(cur + rotor.shift()) % 26]),
            }
        )
        cur = nxt

    reflected = machine.reflector_wiring[cur]
    steps.append(
        {
            "layer": "reflector",
            "direction": "reflect",
            "input": _ch(cur),
            "output": _ch(reflected),
            "note": f"反射器把 {_ch(cur)} 接到 {_ch(reflected)}",
        }
    )
    cur = reflected

    for i in range(len(machine.rotors)):
        rotor = machine.rotors[i]
        nxt = rotor.backward(cur)
        steps.append(
            {
                "layer": f"rotor-{i}",
                "direction": "backward",
                "input": _ch(cur),
                "output": _ch(nxt),
                "note": "回程走逆映射",
            }
        )
        cur = nxt

    out = machine.plugboard.get(cur, cur)
    steps.append(
        {
            "layer": "plugboard",
            "direction": "out",
            "input": _ch(cur),
            "output": _ch(out),
            "note": (
                f"回程再次经过插线板：{_ch(cur)} → {_ch(out)}"
                if out != cur
                else "回程插线板不改变字母"
            ),
        }
    )
    steps.append(
        {
            "layer": "lampboard",
            "direction": "light",
            "input": _ch(out),
            "output": _ch(out),
            "note": f"只有 {_ch(out)} 这一盏灯亮起，其余 25 盏不亮",
        }
    )

    return {
        "input": _ch(idx),
        "output": _ch(out),
        "steps": steps,
        "layers": exploded_layers(machine),
    }


def machine_teardown(config: Dict[str, object]) -> Dict[str, object]:
    """一次性返回拆解页需要的全部数据。"""
    machine = build_machine(config)
    return {
        "config": machine.state(),
        "layers": exploded_layers(machine),
        "rotors": [
            rotor_anatomy(r.name, r.window_letter(), r.ring_letter())
            for r in machine.rotors
        ],
        "reflector": reflector_anatomy(machine.reflector_name),
        "plugboard": plugboard_topology(machine.plug_pairs),
        "alphabet": list(ALPHABET),
    }
