"""密码分析：暴力搜索、已知明文（Crib）匹配与 Bombe Lite。

为了让 17576 个候选密钥在可接受时间内跑完，这里没有复用 Enigma 对象，
而是把每个转子在 26 个位置下的映射预先算成表，加密时只做整数查表。
"""

from __future__ import annotations

import time
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .rotors import REFLECTORS, ROTORS
from .scoring import NGramScorer

A = ord("A")


def _to_ints(text: str) -> List[int]:
    return [ord(c) - A for c in text.upper() if "A" <= c <= "Z"]


def _to_str(nums: Iterable[int]) -> str:
    return "".join(chr(n + A) for n in nums)


class FastEnigma:
    """只针对固定转子顺序 / 环设置 / 反射器 / 插线板，快速遍历起始位置。"""

    def __init__(
        self,
        rotors: Sequence[str],
        rings: Sequence[str],
        reflector: str,
        plugboard: Dict[str, str] | None = None,
    ):
        self.rotor_names = [r.upper() for r in rotors]
        if len(self.rotor_names) != 3:
            raise ValueError("暴力搜索只支持 3 转子配置")
        self.rings = [ord(r.upper()) - A for r in rings]
        if len(self.rings) != 3:
            raise ValueError("环设置数量应与 3 个转子一致")
        for name in self.rotor_names:
            if name not in ROTORS:
                raise ValueError(f"未知转子：{name}")
        self.reflector = [ord(c) - A for c in REFLECTORS[reflector]]

        # 插线板转成 26 长度数组，自映射表示不插线
        pb = list(range(26))
        if plugboard:
            for a, b in plugboard.items():
                ia, ib = ord(a.upper()) - A, ord(b.upper()) - A
                pb[ia], pb[ib] = ib, ia
        self.plug = pb

        # 每个转子：26 个位置对应的正/逆映射表
        self.fwd: List[List[Tuple[int, ...]]] = []
        self.bwd: List[List[Tuple[int, ...]]] = []
        self.notch_sets: List[set] = []

        for name, ring in zip(self.rotor_names, self.rings):
            cfg = ROTORS[name]
            wiring = [ord(c) - A for c in cfg["wiring"]]
            inverse = [0] * 26
            for i, w in enumerate(wiring):
                inverse[w] = i
            notches = [ord(c) - A for c in cfg["notch"]]

            fwd_pos, bwd_pos = [], []
            for p in range(26):
                s = (p - ring) % 26
                fwd_pos.append(tuple((wiring[(c + s) % 26] - s) % 26 for c in range(26)))
                bwd_pos.append(tuple((inverse[(c + s) % 26] - s) % 26 for c in range(26)))
            self.fwd.append(fwd_pos)
            self.bwd.append(bwd_pos)
            # 缺口在字母环上，窗口一转到缺口字母就触发，与环设置无关
            self.notch_sets.append(set(notches))

    # ------------------------------------------------------------------
    def run(self, positions: Sequence[int], data: Sequence[int]) -> List[int]:
        """从给定起始位置加密整数序列，返回整数序列。"""
        f0, f1, f2 = self.fwd
        b0, b1, b2 = self.bwd
        n1, n2 = self.notch_sets[1], self.notch_sets[2]
        pb = self.plug
        r0, r1, r2 = positions
        out: List[int] = []

        for c in data:
            # --- 步进（先判断缺口，再转动）---
            if r1 in n1:
                r1 = (r1 + 1) % 26
                r0 = (r0 + 1) % 26
            elif r2 in n2:
                r1 = (r1 + 1) % 26
            r2 = (r2 + 1) % 26

            # --- 信号通过 ---
            c = pb[c]
            c = f2[r2][c]
            c = f1[r1][c]
            c = f0[r0][c]
            c = self.reflector[c]
            c = b0[r0][c]
            c = b1[r1][c]
            c = b2[r2][c]
            c = pb[c]
            out.append(c)

        return out

    def decrypt_text(self, positions: Sequence[int], text: str) -> str:
        return _to_str(self.run(positions, _to_ints(text)))


# ----------------------------------------------------------------------
# 暴力搜索
# ----------------------------------------------------------------------
def brute_force_positions(
    ciphertext: str,
    rotors: Sequence[str] = ("I", "II", "III"),
    rings: Sequence[str] = ("A", "A", "A"),
    reflector: str = "B",
    plugboard: Dict[str, str] | None = None,
    top_k: int = 10,
    on_progress: Optional[Callable[[int, int, str, float], None]] = None,
    progress_every: int = 250,
) -> Dict[str, object]:
    """遍历全部 26³ 起始位置，用 n-gram 评分排序，返回 top_k 候选。

    on_progress(scanned, total, current_key, best_score) 可用于向前端推送进度。
    """
    data = _to_ints(ciphertext)
    if not data:
        raise ValueError("密文为空")

    fast = FastEnigma(rotors, rings, reflector, plugboard)
    scorer = NGramScorer.get()
    total = 26 ** 3

    best: List[Tuple[float, str, str]] = []
    best_score = -999.0
    scanned = 0
    started = time.time()

    for p0 in range(26):
        for p1 in range(26):
            for p2 in range(26):
                plain = _to_str(fast.run((p0, p1, p2), data))
                s = scorer.score(plain)
                scanned += 1

                if len(best) < top_k or s > best[-1][0]:
                    key = chr(p0 + A) + chr(p1 + A) + chr(p2 + A)
                    best.append((s, key, plain))
                    best.sort(key=lambda x: -x[0])
                    if len(best) > top_k:
                        best.pop()
                    if s > best_score:
                        best_score = s

                if on_progress and scanned % progress_every == 0:
                    key = chr(p0 + A) + chr(p1 + A) + chr(p2 + A)
                    on_progress(scanned, total, key, best_score)

    elapsed = time.time() - started
    return {
        "scanned": scanned,
        "total": total,
        "elapsed": round(elapsed, 3),
        "keys_per_second": round(scanned / elapsed, 1) if elapsed else 0,
        "candidates": [
            {"score": round(s, 4), "positions": key, "plaintext": plain}
            for s, key, plain in best
        ],
    }


# ----------------------------------------------------------------------
# 已知明文 / Crib
# ----------------------------------------------------------------------
def crib_positions(ciphertext: str, crib: str) -> List[Dict[str, object]]:
    """滑动 crib，找出所有「理论上可能」的位置。

    利用恩尼格玛的自反性（加密结果绝不可能等于输入字母）：
    只要 crib 在某位置上与密文出现同字母，该位置就必然不成立。
    """
    c = "".join(ch for ch in ciphertext.upper() if "A" <= ch <= "Z")
    k = "".join(ch for ch in crib.upper() if "A" <= ch <= "Z")
    if not k or not c:
        return []

    results = []
    for offset in range(0, len(c) - len(k) + 1):
        clashes = [
            i for i in range(len(k))
            if k[i] == c[offset + i]
        ]
        results.append(
            {
                "offset": offset,
                "possible": len(clashes) == 0,
                "clashes": [
                    {"index": i, "letter": k[i]} for i in clashes
                ],
                "match_text": c[offset : offset + len(k)],
            }
        )
    return results


def crib_search_keys(
    ciphertext: str,
    crib: str,
    offset: int,
    rotors: Sequence[str] = ("I", "II", "III"),
    rings: Sequence[str] = ("A", "A", "A"),
    reflector: str = "B",
    plugboard: Dict[str, str] | None = None,
    limit: int = 50,
) -> List[Dict[str, str]]:
    """在给定 crib 位置下，遍历起始位置，找出能让该位置解密出 crib 的密钥。"""
    data = _to_ints(ciphertext)
    target = _to_ints(crib)
    fast = FastEnigma(rotors, rings, reflector, plugboard)

    hits = []
    for p0 in range(26):
        for p1 in range(26):
            for p2 in range(26):
                plain = fast.run((p0, p1, p2), data)
                if plain[offset : offset + len(target)] == target:
                    hits.append(
                        {
                            "positions": chr(p0 + A) + chr(p1 + A) + chr(p2 + A),
                            "plaintext": _to_str(plain),
                        }
                    )
                    if len(hits) >= limit:
                        return hits
    return hits


def bombe_lite(
    ciphertext: str,
    crib: str,
    rotors: Sequence[str] = ("I", "II", "III"),
    rings: Sequence[str] = ("A", "A", "A"),
    reflector: str = "B",
    plugboard: Dict[str, str] | None = None,
    limit: int = 20,
) -> Dict[str, object]:
    """Bombe Lite：用 crib 对全部起始位置做约束筛选。

    真实 Bombe 利用菜单与环路推导插线板；这里保留最核心的一步——
    借助自反性排除不可能位置，再用已知明文逐位比对，筛出候选密钥。
    """
    placements = crib_positions(ciphertext, crib)
    viable = [p for p in placements if p["possible"]]

    candidates: List[Dict[str, str]] = []
    seen = set()
    for p in viable:
        offset = int(p["offset"])
        for hit in crib_search_keys(
            ciphertext, crib, offset, rotors, rings, reflector, plugboard, limit
        ):
            sig = hit["positions"] + "|" + str(offset)
            if sig in seen:
                continue
            seen.add(sig)
            hit["offset"] = offset  # type: ignore[assignment]
            candidates.append(hit)
            if len(candidates) >= limit:
                break
        if len(candidates) >= limit:
            break

    return {
        "total_placements": len(placements),
        "viable_placements": len(viable),
        "candidates": candidates,
        "crib": crib.upper(),
    }


# ----------------------------------------------------------------------
# 密钥空间计算
# ----------------------------------------------------------------------
def key_space(
    rotor_count: int = 3,
    plug_pairs: int = 0,
    include_rings: bool = True,
    rotor_pool: int = 5,
) -> Dict[str, float]:
    """计算配置对应的密钥空间规模（教学演示用）。

    转子池默认取 Enigma I 的 5 个转子；海军型号可选 8 个。
    插线板组合数按 26! / ((26-2n)! · 2^n · n!) 计算。
    """
    import math

    pool = max(rotor_pool, rotor_count)
    perm = math.perm(pool, rotor_count)          # 转子选择与排列
    positions = 26 ** rotor_count                # 起始位置
    rings = 26 ** rotor_count if include_rings else 1
    plug = math.factorial(26) // (
        math.factorial(26 - 2 * plug_pairs) * (2 ** plug_pairs) * math.factorial(plug_pairs)
    )

    total = perm * positions * rings * plug
    # 环设置与窗口位置并非独立：对单个转子，(position, ring) 的 676 种组合
    # 只有 26 种可区分的加密行为，因此「等价唯一密钥」不再乘环设置那一项。
    # 经典 Enigma I（5 选 3、10 对插线）由此得到 60 × 26³ × 1.5e14 ≈ 1.59e20。
    effective = perm * positions * plug
    return {
        "rotor_permutations": perm,
        "rotor_pool": pool,
        "positions": positions,
        "rings": rings,
        "plugboard": plug,
        "total": total,
        "log10": round(math.log10(total), 2),
        "effective_total": effective,
        "effective_log10": round(math.log10(effective), 2),
    }
