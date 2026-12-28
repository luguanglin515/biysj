"""Bombe 完整版（教学级实现）：菜单构造、环路传播与插线板推导。

与 Bombe Lite 的区别在于「插线板是否已知」：

- Bombe Lite 把插线板当作已知条件，只用自反性排除偏移；
- 完整版把插线板当作未知量。对每一个 crib 位置 i，密文与明文满足

      S(E_i(S(p_i))) = c_i

  其中 S 是插线板置换（对合），E_i 是第 i 次按键时不含插线板的转子+反射器置换。
  把 p_i 与 c_i 之间的字母对应关系连成一张图（菜单），就能像图灵那样沿环路
  传递「某个字母一定插到某个字母」的结论；一旦出现矛盾，该起始位置立即被排除。

真正的 Bombe 用电路并行检验 26 种初始假设，本文用回溯搜索等效实现：
对菜单中第一个尚未确定的字母假设 S(x)=y（26 种），再做闭包传播，矛盾即回溯。
搜索空间仍是 26³ 个起始位置，但判据从「语言像不像」换成了「结构是否自洽」，
因此不需要语言模型也能给出候选。

教学意义：插线板使朴素位置搜索失效（见实验五），而 Bombe 说明只要手里有一段
已知明文，插线板并不能阻止破解——这正是历史上波兰与英国破译者真正的突破口。
"""

from __future__ import annotations

import itertools
import threading
import time
import uuid
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from .cryptanalysis import FastEnigma, crib_positions
from .rotors import REFLECTORS, ROTOR_POOL_M3, ROTORS
from .scoring import NGramScorer

A = ord("A")

# 单个起始位置上允许的假设次数上限：菜单通常一两个假设就能闭合，
# 超过这个上限说明约束太松（已知词太短），继续分支没有意义。
HYPOTHESIS_BUDGET = 256


def _ints(text: str) -> List[int]:
    return [ord(c) - A for c in text.upper() if "A" <= c <= "Z"]


def _str(nums: Sequence[int]) -> str:
    return "".join(chr(n + A) for n in nums)


# ----------------------------------------------------------------------
# 核心置换（不含插线板）
# ----------------------------------------------------------------------
class Core:
    """固定转子顺序 / 环设置 / 反射器时，任意位置下的核心置换。

    与 FastEnigma 一样把每个位置下的 26 组映射预先算成表，区别是这里需要
    按「任意起始位置 + 任意步数」取用，因此额外提供步进窗口序列。
    """

    def __init__(self, rotors: Sequence[str], rings: Sequence[str], reflector: str):
        if len(rotors) != 3:
            raise ValueError("Bombe 只支持三转子配置")
        if len(rings) != 3:
            raise ValueError("环设置数量应与 3 个转子一致")
        names = [r.upper() for r in rotors]
        for name in names:
            if name not in ROTORS:
                raise ValueError(f"未知转子：{name}")
        if reflector not in REFLECTORS:
            raise ValueError(f"未知反射器：{reflector}")

        self.rotor_names = names
        self.ring_values = [ord(r.upper()) - A for r in rings]
        self.reflector = [ord(c) - A for c in REFLECTORS[reflector]]

        self.fwd: List[List[Tuple[int, ...]]] = []
        self.bwd: List[List[Tuple[int, ...]]] = []
        self.notch_sets: List[set] = []
        for name, ring in zip(names, self.ring_values):
            cfg = ROTORS[name]
            wiring = [ord(c) - A for c in cfg["wiring"]]
            inverse = [0] * 26
            for i, w in enumerate(wiring):
                inverse[w] = i
            fwd_pos, bwd_pos = [], []
            for p in range(26):
                s = (p - ring) % 26
                fwd_pos.append(tuple((wiring[(c + s) % 26] - s) % 26 for c in range(26)))
                bwd_pos.append(tuple((inverse[(c + s) % 26] - s) % 26 for c in range(26)))
            self.fwd.append(fwd_pos)
            self.bwd.append(bwd_pos)
            self.notch_sets.append({ord(c) - A for c in cfg["notch"]})

    def windows(self, start: Sequence[int], length: int) -> List[Tuple[int, int, int]]:
        """按真实步进规则，给出第 1..length 次按键时的三个窗口位置。"""
        r0, r1, r2 = start
        n1, n2 = self.notch_sets[1], self.notch_sets[2]
        out: List[Tuple[int, int, int]] = []
        for _ in range(length):
            if r1 in n1:
                r1 = (r1 + 1) % 26
                r0 = (r0 + 1) % 26
            elif r2 in n2:
                r1 = (r1 + 1) % 26
            r2 = (r2 + 1) % 26
            out.append((r0, r1, r2))
        return out

    def tables(self, window: Sequence[int]) -> Tuple[tuple, ...]:
        """把某个窗口位置下的六张映射表与反射器打包，供快速求值。"""
        p0, p1, p2 = window
        return (
            self.fwd[0][p0], self.fwd[1][p1], self.fwd[2][p2],
            self.bwd[0][p0], self.bwd[1][p1], self.bwd[2][p2],
            self.reflector,
        )


def _apply(m: Tuple[tuple, ...], x: int) -> int:
    """核心置换：右→中→左，反射器，左→中→右（不含插线板）。"""
    f0, f1, f2, b0, b1, b2, refl = m
    x = f2[x]
    x = f1[x]
    x = f0[x]
    x = refl[x]
    x = b0[x]
    x = b1[x]
    x = b2[x]
    return x


# ----------------------------------------------------------------------
# 菜单
# ----------------------------------------------------------------------
def build_menu(ciphertext: str, crib: str, offset: int = 0) -> Dict[str, object]:
    """把 crib 与密文按位置对齐，生成菜单：字母对应边 + 连通分量（环路）。"""
    c = "".join(ch for ch in ciphertext.upper() if "A" <= ch <= "Z")
    k = "".join(ch for ch in crib.upper() if "A" <= ch <= "Z")
    if not k:
        raise ValueError("已知词为空")
    if offset < 0 or offset + len(k) > len(c):
        raise ValueError("已知词位置超出密文范围")

    pairs = []
    clashes = 0
    for i, p in enumerate(k):
        ch = c[offset + i]
        pairs.append({"index": offset + i, "plain": p, "cipher": ch})
        if p == ch:
            clashes += 1

    edges: Dict[str, List[int]] = {}
    for item in pairs:
        key = "".join(sorted((item["plain"], item["cipher"])))
        edges.setdefault(key, []).append(item["index"])

    parent = {ch: ch for ch in set(k) | set(c[offset : offset + len(k)])}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for key in edges:
        a, b = key[0], key[1]
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    groups: Dict[str, List[str]] = {}
    for ch in parent:
        groups.setdefault(find(ch), []).append(ch)

    components = [sorted(v) for v in groups.values()]
    # 菜单图上的独立环数 = 边 - 顶点 + 连通分量。真正的筛选力来自「菜单 + 转子的
    # 位置映射」共同构成的闭合约束，环越多、已知词越长，错误位置越早出现矛盾。
    loops = len(edges) - len(parent) + len(components)

    return {
        "crib": k,
        "offset": offset,
        "length": len(k),
        "pairs": pairs,
        "edges": [
            {"letters": list(key), "positions": idxs, "count": len(idxs)}
            for key, idxs in edges.items()
        ],
        "components": components,
        "letter_count": len(parent),
        "loops": loops,
        "clashes": clashes,
        "viable": clashes == 0,
        "note": (
            "自环（明文字母与密文字母相同）在恩尼格玛中不可能出现，"
            "因此该位置直接不可行；其余位置由菜单的连通关系约束插线板。"
        ),
    }


# ----------------------------------------------------------------------
# 插线板推导：闭包传播 + 假设回溯
# ----------------------------------------------------------------------
def _propagate(s: List[int], pairs: Sequence[Tuple[int, int]], maps: Sequence[Tuple[tuple, ...]]) -> bool:
    """在已有假设下反复施加约束，直到不再产生新结论或出现矛盾。

    核心置换的七步映射就地展开，省去每次约束的函数调用；约束数量很小
    （一条菜单边一条约束），全表扫描到不再变化为止比维护邻接表更划算。
    """
    n = len(pairs)
    while True:
        changed = False
        for i in range(n):
            p, c = pairs[i]
            f0, f1, f2, b0, b1, b2, refl = maps[i]
            sp = s[p]
            sc = s[c]
            if sp >= 0 and sc >= 0:
                x = f2[sp]
                x = f1[x]
                x = f0[x]
                x = refl[x]
                x = b0[x]
                x = b1[x]
                x = b2[x]
                if x != sc:
                    return False
                continue

            if sp >= 0:
                start, other = sp, c
            elif sc >= 0:
                start, other = sc, p
            else:
                continue

            x = f2[start]
            x = f1[x]
            x = f0[x]
            x = refl[x]
            x = b0[x]
            x = b1[x]
            x = b2[x]

            # 核心置换是对合，正向与反推使用同一组映射
            if s[x] >= 0:
                if s[x] != other:
                    return False
                continue
            if s[other] >= 0:
                if s[other] != x:
                    return False
                continue

            s[x] = other
            s[other] = x
            changed = True

        if not changed:
            return True


def _branch(
    s: List[int],
    pairs: Sequence[Tuple[int, int]],
    maps: Sequence[Tuple[tuple, ...]],
    budget: List[int],
) -> Optional[List[int]]:
    """对菜单中第一个未定字母做 26 种假设，任一假设闭合即返回。"""
    if budget[0] <= 0 or not _propagate(s, pairs, maps):
        return None

    target = None
    for p, c in pairs:
        if s[p] < 0 and s[c] < 0:
            target = p
            break
    if target is None:
        return s

    # 先假设「该字母没有插线」（S(x)=x），再试其余 25 种：真实密钥通常就是
    # 最小插线方案，这样能避免推导出多余的插线对。
    order = [target] + [i for i in range(26) if i != target]
    for y in order:
        if budget[0] <= 0:
            return None
        if s[y] >= 0 and s[y] != target:
            continue
        budget[0] -= 1
        trial = s[:]
        trial[target] = y
        trial[y] = target
        solved = _branch(trial, pairs, maps, budget)
        if solved is not None:
            return solved
    return None


def solve_plugboard(
    pairs: Sequence[Tuple[int, int]],
    maps: Sequence[Tuple[tuple, ...]],
    budget: int = HYPOTHESIS_BUDGET,
) -> Optional[List[int]]:
    """判断这组约束是否存在自洽的插线板，存在则返回推导结果（-1 表示未确定）。"""
    return _branch([-1] * 26, pairs, maps, [budget])


def plug_pairs_of(s: Sequence[int]) -> List[str]:
    seen = set()
    out: List[str] = []
    for x in range(26):
        y = s[x]
        if y < 0 or y == x or x in seen or y in seen:
            continue
        seen.add(x)
        seen.add(y)
        out.append("".join(sorted((chr(x + A), chr(y + A)))))
    return sorted(out)


# ----------------------------------------------------------------------
# 搜索
# ----------------------------------------------------------------------
def _rotor_orders(pool: Sequence[str]) -> List[Tuple[str, str, str]]:
    return [tuple(p) for p in itertools.permutations(pool, 3)]


def bombe_search(
    ciphertext: str,
    crib: str,
    rotors: Sequence[str] = ("I", "II", "III"),
    rings: Sequence[str] = ("A", "A", "A"),
    reflector: str = "B",
    offset: Optional[int] = None,
    search_orders: bool = False,
    max_candidates: int = 20,
    on_progress: Optional[Callable[[int, int, str, int], None]] = None,
    progress_every: int = 200,
    time_limit: Optional[float] = None,
) -> Dict[str, object]:
    """用菜单约束扫描起始位置（可选扫描全部转子顺序），推导插线板并验证。

    offset 为 None 时自动尝试所有「自反性仍然可行」的 crib 偏移。
    """
    data = _ints(ciphertext)
    if not data:
        raise ValueError("密文为空")
    crib_ints = _ints(crib)
    if not crib_ints:
        raise ValueError("已知词为空")

    if offset is None:
        placements = [p for p in crib_positions(ciphertext, crib) if p["possible"]]
        offsets = [int(p["offset"]) for p in placements]
    else:
        offsets = [int(offset)]
    if not offsets:
        return {
            "candidates": [],
            "candidate_count": 0,
            "scanned": 0,
            "total": 0,
            "contradictions": 0,
            "survival_rate": 0.0,
            "elapsed": 0.0,
            "offsets": [],
            "orders": [],
            "stopped_early": False,
            "menu": None,
            "crib": "".join(chr(n + A) for n in crib_ints),
            "note": "所有偏移都存在「明密同字母」冲突，这段已知词不可能出现在该密文中",
        }

    orders = _rotor_orders(ROTOR_POOL_M3) if search_orders else [tuple(r.upper() for r in rotors)]

    # 先剔掉「明密同字母」的偏移：这类位置在恩尼格玛下不可能出现，不参与扫描，
    # 这样进度条的分母才是真正要扫描的位置数。
    usable: List[int] = []
    for off in offsets:
        if any(crib_ints[i] == data[off + i] for i in range(len(crib_ints))):
            continue
        usable.append(off)
    offsets = usable
    if not offsets:
        return {
            "candidates": [],
            "candidate_count": 0,
            "scanned": 0,
            "total": 0,
            "contradictions": 0,
            "survival_rate": 0.0,
            "offsets": [],
            "orders": ["-".join(o) for o in orders],
            "elapsed": 0.0,
            "stopped_early": False,
            "menu": None,
            "crib": "".join(chr(n + A) for n in crib_ints),
            "note": "所有偏移都存在「明密同字母」冲突，这段已知词不可能出现在该密文中",
        }

    scorer = NGramScorer.get()
    started = time.time()
    # 同一个起始位置可能有多种自洽的插线方案（菜单里的树状分支不受约束），
    # 按密钥去重，只保留评分最高的那一种。
    best: Dict[str, Dict[str, object]] = {}
    scanned = 0
    contradictions = 0
    stopped_early = False

    total = len(offsets) * len(orders) * 26 ** 3

    for rotor_set in orders:
        core = Core(rotor_set, rings, reflector)
        for off in offsets:
            span = off + len(crib_ints)
            pairs = [
                (crib_ints[i], data[off + i]) for i in range(len(crib_ints))
            ]
            for p0 in range(26):
                for p1 in range(26):
                    if time_limit is not None and time.time() - started > time_limit:
                        stopped_early = True
                        break
                    for p2 in range(26):
                        keys = core.windows((p0, p1, p2), span)
                        maps = [core.tables(keys[off + i]) for i in range(len(pairs))]
                        solved = solve_plugboard(pairs, maps)
                        scanned += 1
                        if solved is None:
                            contradictions += 1
                            continue

                        pairs_text = plug_pairs_of(solved)
                        key = chr(p0 + A) + chr(p1 + A) + chr(p2 + A)
                        sig = f"{'-'.join(rotor_set)}|{off}|{key}"

                        plug_dict: Dict[str, str] = {}
                        for token in pairs_text:
                            plug_dict[token[0]] = token[1]
                            plug_dict[token[1]] = token[0]
                        fast = FastEnigma(rotor_set, rings, reflector, plug_dict)
                        plain = _str(fast.run((p0, p1, p2), data))
                        if plain[off : off + len(crib_ints)] != _str(crib_ints):
                            # 推导结果与密文不符，说明这不是有效解
                            continue
                        cand = {
                            "positions": key,
                            "rotors": list(rotor_set),
                            "rings": [r.upper() for r in rings],
                            "reflector": reflector,
                            "offset": off,
                            "plugboard": " ".join(pairs_text) or "（无插线）",
                            "plug_pairs": pairs_text,
                            "plug_count": len(pairs_text),
                            "score": round(scorer.score(plain), 4),
                            "plaintext": plain,
                            "crib_span": f"{off}-{off + len(crib_ints) - 1}",
                        }
                        prev = best.get(sig)
                        if prev is None or float(cand["score"]) > float(prev["score"]):
                            best[sig] = cand
                        if on_progress and scanned % progress_every == 0:
                            on_progress(scanned, total, key, len(best))
                    if stopped_early:
                        break
                if stopped_early:
                    break
            if stopped_early:
                break
        if stopped_early:
            break

    candidates = sorted(best.values(), key=lambda c: -float(c["score"]))[:max_candidates]
    elapsed = time.time() - started

    # 最终回代：用推导出的插线板把整段密文解开，供人工阅读
    for c in candidates:
        plug_dict = {}
        for token in c["plug_pairs"]:
            plug_dict[token[0]] = token[1]
            plug_dict[token[1]] = token[0]
        fast = FastEnigma(c["rotors"], c["rings"], c["reflector"], plug_dict)
        c["plaintext"] = _str(fast.run([ord(x) - A for x in c["positions"]], data))

    return {
        "candidates": candidates,
        "candidate_count": len(candidates),
        "scanned": scanned,
        "total": total,
        "contradictions": contradictions,
        "survival_rate": round(len(candidates) / scanned, 6) if scanned else 0.0,
        "offsets": offsets,
        "orders": ["-".join(o) for o in orders],
        "elapsed": round(elapsed, 3),
        "stopped_early": stopped_early,
        "menu": build_menu(ciphertext, crib, offsets[0]),
        "crib": "".join(chr(n + A) for n in crib_ints),
    }


# ----------------------------------------------------------------------
# 后台会话（与破解工作台一致：前端轮询快照）
# ----------------------------------------------------------------------
_SESSIONS: Dict[str, Dict[str, object]] = {}
_LOCK = threading.Lock()
_MAX_SESSIONS = 16


def _sweep() -> None:
    if len(_SESSIONS) <= _MAX_SESSIONS:
        return
    finished = [k for k, v in _SESSIONS.items() if v.get("status") in ("done", "error")]
    for key in finished[: len(_SESSIONS) - _MAX_SESSIONS]:
        _SESSIONS.pop(key, None)


def start_bombe(
    ciphertext: str,
    crib: str,
    rotors: Sequence[str] = ("I", "II", "III"),
    rings: Sequence[str] = ("A", "A", "A"),
    reflector: str = "B",
    offset: Optional[int] = None,
    search_orders: bool = False,
    max_candidates: int = 20,
    time_limit: Optional[float] = None,
) -> str:
    """启动一次后台 Bombe 搜索，返回 task_id。"""
    task_id = uuid.uuid4().hex[:12]
    state: Dict[str, object] = {
        "task_id": task_id,
        "status": "running",
        "phase": "propagate",
        "scanned": 0,
        "total": 0,
        "current_key": "",
        "found": 0,
        "candidates": [],
        "contradictions": 0,
        "elapsed": 0.0,
        "error": None,
        "config": {
            "rotors": list(rotors),
            "rings": [r.upper() for r in rings],
            "reflector": reflector,
            "search_orders": search_orders,
        },
        "started_at": time.time(),
    }
    with _LOCK:
        _SESSIONS[task_id] = state
        _sweep()

    def progress(scanned: int, total: int, key: str, found: int) -> None:
        with _LOCK:
            state.update(
                scanned=scanned,
                total=total,
                current_key=key,
                found=found,
                elapsed=round(time.time() - float(state["started_at"]), 3),
            )

    def worker() -> None:
        try:
            result = bombe_search(
                ciphertext,
                crib,
                rotors,
                rings,
                reflector,
                offset=offset,
                search_orders=search_orders,
                max_candidates=max_candidates,
                on_progress=progress,
                time_limit=time_limit,
            )
            with _LOCK:
                state.update(
                    status="done",
                    scanned=result["scanned"],
                    total=result["total"],
                    found=result["candidate_count"],
                    contradictions=result["contradictions"],
                    elapsed=result["elapsed"],
                    candidates=result["candidates"],
                    result=result,
                )
        except Exception as e:  # noqa: BLE001 - 前端只需要看到原因
            with _LOCK:
                state.update(status="error", error=str(e))

    threading.Thread(target=worker, daemon=True).start()
    return task_id


def get_bombe_progress(task_id: str) -> Dict[str, object]:
    with _LOCK:
        state = _SESSIONS.get(task_id)
        if not state:
            raise KeyError(task_id)
        snap = dict(state)
    total = int(snap.get("total") or 0)
    snap["percent"] = round(100.0 * int(snap["scanned"]) / total, 2) if total else 0.0
    return snap


def list_bombe_sessions() -> List[Dict[str, object]]:
    with _LOCK:
        return [
            {
                "task_id": k,
                "status": v["status"],
                "scanned": v["scanned"],
                "found": v.get("found", 0),
            }
            for k, v in _SESSIONS.items()
        ]
