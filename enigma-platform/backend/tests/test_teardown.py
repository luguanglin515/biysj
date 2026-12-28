"""拆解视图数据的回归测试。

拆解页把"机器此刻真实的接线"摊开给学生看，图上任何一个数字错了，
学生照着推就会得到错误的结论，所以这里的断言都对着引擎算。

运行：
    cd backend && python -m pytest tests/ -v
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.machine import Enigma
from app.core.teardown import machine_teardown, rotor_anatomy, static_trace

ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = {
    "rotors": ["I", "II", "III"],
    "positions": ["A", "A", "A"],
    "rings": ["A", "A", "A"],
    "reflector": "B",
    "plugboard": [],
}


def cfg(**kw):
    c = dict(BASE)
    c.update(kw)
    return c


# ----------------------------------------------------------------------
# 转子三层解剖
# ----------------------------------------------------------------------
def test_shift_is_position_minus_ring():
    """外壳触点 + 环偏移 = 芯触点，偏移量必须是 position - ring。"""
    for ring in ALPHA:
        for pos in ("A", "G", "M", "Z"):
            a = rotor_anatomy("I", pos, ring)
            expect = (ALPHA.index(pos) - ALPHA.index(ring)) % 26
            assert a["shift"] == expect
            assert a["window_core_letter"] == ALPHA[expect]


def test_contact_rows_chain():
    """26 行触点表必须首尾相接：外壳 → 接线芯 → 接线 → 回到外壳。"""
    a = rotor_anatomy("III", "D", "B")
    rows = a["contact_rows"]
    assert len(rows) == 26
    for r in rows:
        # 外壳触点转过偏移量就是芯触点
        assert r["core_in"] == (r["shell"] + a["shift"]) % 26
        # 芯触点按固定接线走到芯输出
        assert r["core_out"] == a["core_wiring"][r["core_in"]]["out_idx"]
        # 再转回外壳
        assert r["shell_out"] == (r["core_out"] - a["shift"]) % 26
    # 与主引擎单独按键的结果对一遍
    m = Enigma(("I", "II", "III"), ("A", "A", "D"), ("A", "A", "B"), "B")
    for r in rows:
        assert m.rotors[2].forward(r["shell"]) == r["shell_out"]
        assert m.rotors[2].backward(r["shell_out"]) == r["shell"]


def test_notch_is_letter_on_ring():
    """缺口挂在字母环上，环设置改变时它跟着字母走，不跟着外壳走。"""
    for ring in ("A", "B", "F", "Z"):
        a = rotor_anatomy("III", "C", ring)
        assert a["notch_letters"] == ["V"]
        # 缺口 V 落在哪个外壳触点上只由窗口字母决定，与环设置无关
        assert a["notch_shell_contacts"] == [(ALPHA.index("V") - ALPHA.index("C")) % 26]


# ----------------------------------------------------------------------
# 整机分层
# ----------------------------------------------------------------------
def test_exploded_layers_follow_rotor_count():
    """三层转子拆成七层，四层转子拆成八层。"""
    three = machine_teardown(cfg())
    assert [l["id"] for l in three["layers"]] == [
        "keyboard",
        "plugboard",
        "rotor-0",
        "rotor-1",
        "rotor-2",
        "reflector",
        "lampboard",
    ]
    four = machine_teardown(
        cfg(rotors=["I", "II", "III", "IV"], positions=["A"] * 4, rings=["A"] * 4)
    )
    assert len(four["layers"]) == 8


# ----------------------------------------------------------------------
# 静态信号剖面
# ----------------------------------------------------------------------
def test_static_trace_is_permutation_without_fixed_point():
    """静止剖面也必须满足恩尼格玛的两条硬性质：单射、无固定点。"""
    outs = [static_trace(cfg(), ch)["output"] for ch in ALPHA]
    assert len(set(outs)) == 26
    assert all(ch != out for ch, out in zip(ALPHA, outs))


def test_static_trace_covers_all_layers():
    """剖面首行是键盘、末行是灯板，中间每层都在，且首尾相接。"""
    tr = static_trace(cfg(plugboard={"A": "M", "M": "A", "F": "I", "I": "F"}), "A")
    steps = tr["steps"]
    assert steps[0]["layer"] == "keyboard"
    assert steps[-1]["layer"] == "lampboard"
    layers = [s["layer"] for s in steps]
    for lid in ("plugboard", "rotor-0", "rotor-1", "rotor-2", "reflector"):
        assert lid in layers
    for prev, cur in zip(steps, steps[1:]):
        assert prev["output"] == cur["input"]
    assert tr["output"] == steps[-1]["output"]


def test_static_trace_matches_engine_after_one_step():
    """引擎按键前会先走一格；把剖面配置成"走完那格"的位置，两边应逐字一致。"""
    plug = {"A": "M", "M": "A", "F": "I", "I": "F"}
    m = Enigma(("I", "II", "III"), ("A", "A", "A"), ("A", "A", "A"), "B", plug)
    c = cfg(positions=["A", "A", "B"], plugboard=plug)
    for ch in ALPHA:
        m.reset_positions(["A", "A", "A"])
        expect, _, _ = m.encrypt_char(ch)
        assert static_trace(c, ch)["output"] == expect
