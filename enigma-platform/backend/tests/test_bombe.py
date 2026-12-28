"""Bombe 完整版（菜单 + 环路传播 + 插线板推导）的回归测试。

运行：
    cd backend && python -m pytest tests -v
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.bombe import (
    Core,
    bombe_search,
    build_menu,
    plug_pairs_of,
    solve_plugboard,
)
from app.core.machine import Enigma, parse_plugboard

PLAIN = (
    "THEWEATHERREPORTFORTHENORTHSECTORISATTACKATDAWNANDENEMYFORCESAREMOVING"
)
TRUTH = {
    "rotors": ("I", "II", "III"),
    "positions": ("X", "Q", "K"),
    "rings": ("A", "A", "A"),
    "reflector": "B",
}
TRUTH_PLUG = "AM FI NV PS TU WZ"
CRIB = "ATTACKATDAWN"


def _cipher(plug: str = TRUTH_PLUG) -> str:
    m = Enigma(
        TRUTH["rotors"], TRUTH["positions"], TRUTH["rings"], TRUTH["reflector"],
        parse_plugboard(plug),
    )
    out, _ = m.process(PLAIN)
    return out


class TestMenu:
    def test_menu_edges_and_components(self):
        cipher = _cipher()
        offset = PLAIN.index(CRIB)
        menu = build_menu(cipher, CRIB, offset)
        assert menu["length"] == len(CRIB)
        assert menu["clashes"] == 0 and menu["viable"] is True
        # 每条边的字母对必须真的出现在对应的明密文位置上
        for edge in menu["edges"]:
            a, b = edge["letters"]
            for idx in edge["positions"]:
                pair = {PLAIN[idx], cipher[idx]}
                assert pair == {a, b}
        # 连通分量应覆盖全部出现过的字母
        merged = {ch for comp in menu["components"] for ch in comp}
        assert merged == {ch for ch in set(CRIB) | set(cipher[offset : offset + len(CRIB)])}

    def test_clash_offset_not_viable(self):
        cipher = _cipher()
        # 构造一个与密文逐字相同的「已知词」：每个位置都是自环，必须判为不可行
        menu = build_menu(cipher, cipher[:6], 0)
        assert menu["clashes"] == 6
        assert menu["viable"] is False


class TestPlugboardDeduction:
    def test_solver_recovers_true_plugs(self):
        cipher = _cipher()
        offset = PLAIN.index(CRIB)
        core = Core(TRUTH["rotors"], TRUTH["rings"], TRUTH["reflector"])
        start = [ord(c) - 65 for c in TRUTH["positions"]]
        windows = core.windows(start, offset + len(CRIB))
        pairs = [
            (ord(CRIB[i]) - 65, ord(cipher[offset + i]) - 65) for i in range(len(CRIB))
        ]
        maps = [core.tables(windows[offset + i]) for i in range(len(pairs))]
        solved = solve_plugboard(pairs, maps)
        assert solved is not None
        derived = set(plug_pairs_of(solved))
        # 真正的插线对必须被推导出来（菜单里的树状字母可能推导出多余的对）
        assert set(parse_plugboard(TRUTH_PLUG).items())  # 仅确认解析可用
        for token in TRUTH_PLUG.split():
            assert token in derived

    def test_wrong_position_rejected(self):
        """错误起始位置应被判为矛盾——这正是 Bombe 的筛选力所在。"""
        cipher = _cipher()
        offset = PLAIN.index(CRIB)
        core = Core(TRUTH["rotors"], TRUTH["rings"], TRUTH["reflector"])
        windows = core.windows([0, 0, 0], offset + len(CRIB))
        pairs = [
            (ord(CRIB[i]) - 65, ord(cipher[offset + i]) - 65) for i in range(len(CRIB))
        ]
        maps = [core.tables(windows[offset + i]) for i in range(len(pairs))]
        assert solve_plugboard(pairs, maps) is None


class TestBombeSearch:
    def test_recovers_position_and_plugboard(self):
        cipher = _cipher()
        offset = PLAIN.index(CRIB)
        res = bombe_search(
            cipher, CRIB, TRUTH["rotors"], TRUTH["rings"], TRUTH["reflector"], offset=offset
        )
        assert res["scanned"] == 26 ** 3
        # 绝大多数起始位置应被矛盾排除
        assert res["contradictions"] > 17000
        top = res["candidates"][0]
        assert top["positions"] == "".join(TRUTH["positions"])
        for token in TRUTH_PLUG.split():
            assert token in top["plug_pairs"]
        assert top["plaintext"].startswith("THEWEATHERREPORT")

    def test_short_crib_has_no_filtering_power(self):
        """已知词太短时几乎所有位置都自洽——这是 Bombe 的教学要点之一。"""
        cipher = _cipher()
        res = bombe_search(
            cipher, "ATTAC", TRUTH["rotors"], TRUTH["rings"], TRUTH["reflector"],
            offset=PLAIN.index("ATTAC"), time_limit=1.0,
        )
        assert res["scanned"] > 0
        # 几乎没有位置被排除：幸存率接近 1
        assert res["contradictions"] / res["scanned"] < 0.1
        assert res["candidate_count"] == 20  # 触顶，说明没筛出什么

    def test_crib_equal_to_cipher_is_rejected(self):
        """已知词与密文逐字相同（每个位置都冲突）时，菜单直接判为不可行。"""
        cipher = _cipher()
        menu = build_menu(cipher, cipher[:5], 0)
        assert menu["clashes"] == 5
        assert menu["viable"] is False


if __name__ == "__main__":
    import pytest

    sys.exit(pytest.main([__file__, "-v"]))


def test_bombe_search_orders_scope():
    """转子排列未知时，扫描范围应为 60 种排列 × 26³，且返回结构完整。"""
    from app.core.bombe import bombe_search
    from app.core.machine import Enigma

    m = Enigma(("I", "II", "III"), "XQK", ("A", "A", "A"), "B")
    cipher, _ = m.process("THEWEATHERTODAYISFINEOVERTHENORTHERN" * 2)
    res = bombe_search(cipher, "THEWEATHER", offset=0, search_orders=True, time_limit=1.0)
    assert res["total"] == 60 * 26 ** 3
    assert len(res["orders"]) == 60
    assert "survival_rate" in res and "contradictions" in res
