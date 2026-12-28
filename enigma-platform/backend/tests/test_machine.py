"""恩尼格玛核心引擎的回归测试。

运行：
    cd backend && python -m pytest tests/ -v
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from app.core.machine import Enigma, parse_plugboard
from app.core.cryptanalysis import (
    FastEnigma,
    bombe_lite,
    brute_force_positions,
    crib_positions,
    crib_search_keys,
    key_space,
)
from app.core.scoring import NGramScorer


# ----------------------------------------------------------------------
# 引擎正确性
# ----------------------------------------------------------------------
class TestEngine:
    def test_known_vector_1(self):
        """转子 I II III / AAA / 反射器 B：AAAAA → BDZGO"""
        m = Enigma(("I", "II", "III"), ("A", "A", "A"), ("A", "A", "A"), "B")
        out, _ = m.process("AAAAA")
        assert out == "BDZGO"

    def test_no_fixed_point(self):
        """反射器保证任何字母都不会加密成自身"""
        m = Enigma(("I", "II", "III"), "ABC", "BCD", "B")
        for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            out, _, _ = m.encrypt_char(ch)
            assert out != ch

    def test_reciprocal(self):
        """同一配置下解密是加密的逆过程"""
        m1 = Enigma(("IV", "II", "V"), "ABC", "BCD", "B", parse_plugboard("AM FI NV"))
        cipher, _ = m1.process("HELLOWORLD")
        m2 = Enigma(("IV", "II", "V"), "ABC", "BCD", "B", parse_plugboard("AM FI NV"))
        plain, _ = m2.process(cipher)
        assert plain == "HELLOWORLD"

    def test_no_reflector_is_one_way(self):
        """关闭反射器后只剩单向路径：7 段信号，且同配置解不回明文"""
        m = Enigma(("I", "II", "III"), "AAA", "AAA", "B")
        out, path, _ = m.encrypt_char("H", trace=True, reflector=False)
        assert len(path) == 7  # 插线板 + 3 段正向转子 + 直通 + 插线板 + 灯板
        assert all(p.module != "reflector" for p in path)
        assert any(p.module == "no-reflector" for p in path)

        m2 = Enigma(("I", "II", "III"), "AAA", "AAA", "B")
        cipher, _ = m2.process("THEWEATHERISFINE")
        m3 = Enigma(("I", "II", "III"), "AAA", "AAA", "B")
        back, _ = m3.process(cipher, reflector=False)
        assert back != "THEWEATHERISFINE"

    def test_single_step(self):
        """右转子 III 的缺口是 V：第 22 次按键应带动中转子"""
        m = Enigma(("I", "II", "III"), "AAA", "AAA", "B")
        for _ in range(21):
            m.encrypt_char("A")
        assert m.positions() == ["A", "A", "V"]
        m.encrypt_char("A")
        assert m.positions() == ["A", "B", "W"]

    def test_double_step(self):
        """中转子 II 在缺口 E 时，应与左转子同时前进"""
        m = Enigma(("I", "II", "III"), "ADV", "AAA", "B")
        m.encrypt_char("A")  # 右转子到 V，带动中转子到 E
        assert m.positions() == ["A", "E", "W"]
        m.encrypt_char("A")  # 中转子在 E，触发双步进
        assert m.positions() == ["B", "F", "X"]

    def test_ring_setting_changes_mapping(self):
        """环设置改变有效偏移，同位置不同环应得到不同输出"""
        m1 = Enigma(("I", "II", "III"), "AAA", "AAA", "B")
        m2 = Enigma(("I", "II", "III"), "AAA", "AAB", "B")
        o1, _, _ = m1.encrypt_char("A")
        o2, _, _ = m2.encrypt_char("A")
        assert o1 != o2

    def test_plugboard_parsing(self):
        pairs = parse_plugboard("AM BK CX")
        assert pairs["A"] == "M" and pairs["M"] == "A"
        assert pairs["B"] == "K" and pairs["C"] == "X"
        with pytest.raises(ValueError):
            parse_plugboard("AA")
        with pytest.raises(ValueError):
            parse_plugboard("AM AN")  # 字母 A 重复插线

    def test_single_rotor_supported(self):
        """教学实验四需要 1 个转子也能工作：每按一键右转子前进一格"""
        m = Enigma(("III",), "A", "A", "B")
        out, _ = m.process("AAAA")
        assert len(out) == 4
        assert m.positions() == ["E"]
        assert m.slot_names == ["right"]

    def test_two_rotor_stepping(self):
        """双转子：右转子到缺口时带动左转子"""
        m = Enigma(("II", "III"), "AV", "AA", "B")
        m._step()  # 右转子 V 在缺口，左转子前进
        assert m.positions() == ["B", "W"]

    def test_four_rotor_leftmost_fixed(self):
        """四转子（M4）：最左侧希腊转子不参与步进"""
        m = Enigma(("I", "II", "III", "IV"), "AAAA", "AAAA", "B")
        m.process("A" * 40)
        assert m.positions()[0] == "A"
        assert m.slot_names == ["left", "middle-inner", "middle-outer", "right"]

    def test_invalid_letters_rejected(self):
        with pytest.raises(ValueError):
            Enigma(("I", "II", "III"), "A1A", "AAA", "B")


# ----------------------------------------------------------------------
# 密码分析
# ----------------------------------------------------------------------
CIPHER_KEY = "XQK"
PLAINTEXT = (
    "THE WEATHER REPORT FOR TODAY SHOWS HEAVY RAIN OVER THE NORTHERN SECTIONS "
    "AND A STRONG WIND FROM THE WEST"
)


def _make_cipher():
    m = Enigma(("I", "II", "III"), "XQK", "AAA", "B")
    out, _ = m.process(PLAINTEXT)
    return out


class TestCryptanalysis:
    def test_brute_force_finds_key(self):
        cipher = _make_cipher()
        res = brute_force_positions(cipher, ("I", "II", "III"), "AAA", "B", None, top_k=5)
        assert res["candidates"][0]["positions"] == CIPHER_KEY
        # 得分应明显高于第二名
        gap = res["candidates"][0]["score"] - res["candidates"][1]["score"]
        assert gap > 1.0

    def test_bombe_lite_single_candidate(self):
        cipher = _make_cipher()
        res = bombe_lite(cipher, "WEATHER", ("I", "II", "III"), "AAA", "B")
        assert res["viable_placements"] > 0
        assert any(c["positions"] == CIPHER_KEY for c in res["candidates"])

    def test_crib_self_reciprocity_filter(self):
        cipher = _make_cipher()
        placements = crib_positions(cipher, "WEATHER")
        # 密文长度 102，crib 长度 7 → 96 个偏移
        assert len(placements) == len(cipher) - 7 + 1
        # 被排除的位置必须真的存在同字母冲突
        for p in placements:
            if not p["possible"]:
                assert all(cipher[p["offset"] + c["index"]] == c["letter"] for c in p["clashes"])

    def test_crib_search(self):
        cipher = _make_cipher()
        hits = crib_search_keys(cipher, "WEATHER", 3, ("I", "II", "III"), "AAA", "B")
        assert any(h["positions"] == CIPHER_KEY for h in hits)

    def test_key_space(self):
        res = key_space(rotor_count=3, plug_pairs=10, include_rings=False, rotor_pool=5)
        # 经典 Enigma I：60 × 26³ × 1.5e14 ≈ 1.58e20
        assert abs(res["log10"] - 20.2) < 0.3
        # 即使把环设置重复计入，等价唯一密钥仍应回落到 1.59e20
        with_rings = key_space(rotor_count=3, plug_pairs=10, include_rings=True, rotor_pool=5)
        assert abs(with_rings["effective_log10"] - 20.2) < 0.05

    def test_scorer_prefers_english(self):
        scorer = NGramScorer.get()
        assert scorer.score("THEWEATHERREPORT") > scorer.score("XQZJWVBKMPQF")

    def test_notch_independent_of_ring(self):
        """缺口在字母环上，Ringstellung 不应改变触发时机。

        转子 III 的缺口在 V：窗口从 U 转到 V 的那一次按键会带动中转子。
        无论环设置为 A 还是 B，这个节奏都必须一致。
        """
        for ring in ("A", "B", "F", "Z"):
            # 从 W 起步，右转子转满 25 次才第一次到达缺口 V
            m = Enigma(("I", "II", "III"), ("W", "A", "W"), (ring, "A", ring), "B")
            # 前 25 次只让右转子自转，中转子应停在 A
            m.process("A" * 25)
            assert m.positions()[1] == "A", f"ring={ring} 中转子提前转动"
            # 第 26 次窗口进入缺口，带动中转子
            m.process("A")
            assert m.positions()[1] == "B", f"ring={ring} 缺口未带动中转子"

    def test_fast_engine_matches_machine_under_ring(self):
        """快速引擎的缺口判定必须与主引擎一致（环设置非 A 时尤其重要）。"""
        text = "THEQUICKBROWNFOXJUMPSOVERTHELAZYDOG" * 2
        for ring in ("A", "B", "Z"):
            cfg = dict(rotors=("I", "II", "III"), rings=(ring, ring, ring), reflector="B")
            slow = Enigma(positions=("A", "A", "A"), **cfg).process(text)[0]
            fast = FastEnigma(**cfg).decrypt_text([0, 0, 0], text)
            assert slow == fast, f"ring={ring} 两套引擎结果不一致"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
