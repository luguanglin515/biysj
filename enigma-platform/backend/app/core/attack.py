"""破解工作台：把一次破解拆成可观察的四个阶段。

与 cryptanalysis.py 的区别在于「过程」而非「结果」：
- 搜索跑在后台线程里，前端可以不断取快照，看见当前密钥与最佳明文在变；
- Crib 剪枝按偏移逐格统计，能看出自反性一次排除了多少位置；
- 最后把整个攻击过程整理成一份 Markdown 报告。

一次攻击的四个阶段对应真实密码分析的工作顺序：
    侦察 Recon → 假设 Hypothesis → 搜索 Search → 验证 Verify
"""

from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Sequence

from .cryptanalysis import FastEnigma, crib_positions
from .rotors import ALPHABET
from .scoring import NGramScorer

A = ord("A")


def _ints(text: str) -> List[int]:
    return [ord(c) - A for c in text.upper() if "A" <= c <= "Z"]


def _str(nums) -> str:
    return "".join(chr(n + A) for n in nums)


# ----------------------------------------------------------------------
# 侦察
# ----------------------------------------------------------------------
def recon(ciphertext: str) -> Dict[str, object]:
    """统计层面能先看出什么：长度、重合指数、字母分布、重复片段。"""
    letters = [c for c in ciphertext.upper() if "A" <= c <= "Z"]
    n = len(letters)
    if n == 0:
        raise ValueError("密文为空")

    counts = {ch: letters.count(ch) for ch in ALPHABET}
    # 重合指数 IC = Σ n_i(n_i-1) / (N(N-1))
    ic = sum(v * (v - 1) for v in counts.values()) / (n * (n - 1)) if n > 1 else 0.0

    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    # 长度 3 的重复片段：恩尼格玛不会把同一字母加密成自身，但重复片段仍能提示结构
    seen = {}
    repeats = []
    for i in range(n - 2):
        tri = "".join(letters[i : i + 3])
        if tri in seen:
            repeats.append({"triple": tri, "first": seen[tri], "again": i})
        else:
            seen[tri] = i

    return {
        "length": n,
        "ic": round(ic, 5),
        "ic_english": 0.0667,
        "ic_random": 0.0385,
        "top_letters": [
            {"letter": ch, "count": v, "ratio": round(v / n, 4)} for ch, v in ranked[:8]
        ],
        "distribution": [{"letter": ch, "count": counts[ch]} for ch in ALPHABET],
        "repeats": repeats[:12],
        "self_encryption_violations": 0,  # 恩尼格玛天然不会出现，作为对照项展示
    }


# ----------------------------------------------------------------------
# Crib 剪枝
# ----------------------------------------------------------------------
def crib_prune(ciphertext: str, crib: str) -> Dict[str, object]:
    """逐偏移查看自反性排除情况，并给出「剪枝曲线」。"""
    placements = crib_positions(ciphertext, crib)
    total = len(placements)
    viable = [p for p in placements if p["possible"]]

    curve = []
    kept = total
    for p in placements:
        if not p["possible"]:
            kept -= 1
        curve.append({"offset": p["offset"], "kept": kept, "possible": p["possible"]})

    return {
        "crib": "".join(c for c in crib.upper() if "A" <= c <= "Z"),
        "total_offsets": total,
        "viable_offsets": len(viable),
        "eliminated": total - len(viable),
        "elimination_ratio": round((total - len(viable)) / total, 4) if total else 0,
        "placements": placements,
        "curve": curve,
        # 如果已知明文就在密文里，真正的偏移一定在 viable 列表中
        "hint": (
            "被排除的位置上都存在「明文与密文同字母」的冲突，"
            "而恩尼格玛永远不会把字母加密成它自己。"
        ),
    }


def crib_candidates(
    ciphertext: str,
    crib: str,
    rotors: Sequence[str],
    rings: Sequence[str],
    reflector: str,
    plugboard: Optional[Dict[str, int]] = None,
    max_offsets: int = 8,
) -> Dict[str, object]:
    """在仍然可能的位置上逐一抹掉候选密钥，记录剪枝过程。"""
    prune = crib_prune(ciphertext, crib)
    viable = [p for p in prune["placements"] if p["possible"]][:max_offsets]

    data = _ints(ciphertext)
    target = _ints(prune["crib"])
    fast = FastEnigma(rotors, rings, reflector, plugboard)

    survivors: List[Dict[str, object]] = []
    steps = []
    for p in viable:
        offset = int(p["offset"])
        hits = []
        for p0 in range(26):
            for p1 in range(26):
                for p2 in range(26):
                    plain = fast.run((p0, p1, p2), data)
                    if plain[offset : offset + len(target)] == target:
                        hits.append(
                            {
                                "positions": chr(p0 + A) + chr(p1 + A) + chr(p2 + A),
                                "offset": offset,
                                "plaintext": _str(plain),
                            }
                        )
        steps.append(
            {
                "offset": offset,
                "checked": 26 ** 3,
                "survivors": len(hits),
                "match_text": p["match_text"],
            }
        )
        survivors.extend(hits)

    # 同一密钥可能在多个偏移上通过，去重
    merged: Dict[str, Dict[str, object]] = {}
    for hit in survivors:
        merged.setdefault(hit["positions"], hit)

    return {
        "prune": prune,
        "steps": steps,
        "candidates": list(merged.values())[:50],
        "candidate_count": len(merged),
        "scanned_per_offset": 26 ** 3,
    }


# ----------------------------------------------------------------------
# 后台搜索会话
# ----------------------------------------------------------------------
_SESSIONS: Dict[str, Dict[str, object]] = {}
_LOCK = threading.Lock()
_MAX_SESSIONS = 32


def _sweep():
    if len(_SESSIONS) <= _MAX_SESSIONS:
        return
    finished = [k for k, v in _SESSIONS.items() if v.get("status") == "done"]
    for key in finished[: len(_SESSIONS) - _MAX_SESSIONS]:
        _SESSIONS.pop(key, None)


def start_search(
    ciphertext: str,
    rotors: Sequence[str],
    rings: Sequence[str],
    reflector: str,
    plugboard: Optional[Dict[str, int]] = None,
    top_k: int = 10,
    pace: str = "fast",
) -> str:
    data = _ints(ciphertext)
    if len(data) < 5:
        raise ValueError("密文至少需要 5 个字母")

    task_id = uuid.uuid4().hex[:12]
    state: Dict[str, object] = {
        "task_id": task_id,
        "status": "running",
        "phase": "search",
        "scanned": 0,
        "total": 26 ** 3,
        "current_key": "AAA",
        "best_score": -999.0,
        "best_plaintext": "",
        "best_key": "",
        "elapsed": 0.0,
        "pure_elapsed": 0.0,
        "eta": 0.0,
        "candidates": [],
        "error": None,
        "pace": pace,
        "ciphertext": "".join(chr(n + A) for n in data),
        "config": {
            "rotors": list(rotors),
            "rings": list(rings),
            "reflector": reflector,
        },
        "started_at": time.time(),
    }
    with _LOCK:
        _SESSIONS[task_id] = state
        _sweep()

    thread = threading.Thread(
        target=_run_search,
        args=(state, data, rotors, rings, reflector, plugboard, top_k, pace),
        daemon=True,
    )
    thread.start()
    return task_id


# 演示节奏：只影响「看得见的快慢」，不影响最终结果
PACE_SLEEP = {"fast": 0.0, "demo": 0.030, "slow": 0.085}
PACED_EVERY = 200


def _run_search(state, data, rotors, rings, reflector, plugboard, top_k, pace="fast"):
    try:
        fast = FastEnigma(rotors, rings, reflector, plugboard)
        scorer = NGramScorer.get()
        best: List[Dict[str, object]] = []
        best_score = -999.0
        best_key = ""
        best_plain = ""
        started = time.time()
        compute = 0.0
        batch_start = started
        scanned = 0
        nap = PACE_SLEEP.get(pace, 0.0)

        for p0 in range(26):
            for p1 in range(26):
                for p2 in range(26):
                    plain = _str(fast.run((p0, p1, p2), data))
                    score = scorer.score(plain)
                    scanned += 1
                    key = chr(p0 + A) + chr(p1 + A) + chr(p2 + A)
                    if score > best_score:
                        best_score = score
                        best_key = key
                        best_plain = plain

                    if len(best) < top_k or score > best[-1]["score"]:
                        best.append(
                            {"score": round(score, 4), "positions": key, "plaintext": plain}
                        )
                        best.sort(key=lambda x: -x["score"])
                        if len(best) > top_k:
                            best.pop()

                    # 每 40 个更新一次快照，既能看见变化，又不至于把锁拖慢
                    if scanned % 40 == 0 or scanned == 26 ** 3:
                        elapsed = time.time() - started
                        rate = scanned / elapsed if elapsed else 0
                        with _LOCK:
                            state.update(
                                scanned=scanned,
                                current_key=key,
                                best_score=round(best_score, 4),
                                best_plaintext=best_plain,
                                best_key=best_key,
                                elapsed=round(elapsed, 3),
                                pure_elapsed=round(compute + (time.time() - batch_start), 3),
                                eta=round((26 ** 3 - scanned) / rate, 2) if rate else 0,
                                candidates=list(best),
                            )

                    # 演示模式：按批让出时间，让前端能看见中间态
                    if nap and scanned % PACED_EVERY == 0:
                        compute += time.time() - batch_start
                        time.sleep(nap)
                        batch_start = time.time()

        elapsed = time.time() - started
        compute += time.time() - batch_start
        with _LOCK:
            state.update(
                status="done",
                phase="verify",
                scanned=scanned,
                elapsed=round(elapsed, 3),
                pure_elapsed=round(compute, 3),
                eta=0.0,
                candidates=list(best),
                keys_per_second=round(scanned / compute, 1) if compute else 0,
                finished_at=datetime.now().isoformat(timespec="seconds"),
            )
    except Exception as e:  # pragma: no cover - 只在前端可见
        with _LOCK:
            state.update(status="error", error=str(e))


def get_progress(task_id: str) -> Dict[str, object]:
    with _LOCK:
        state = _SESSIONS.get(task_id)
        if not state:
            raise KeyError(task_id)
        snap = dict(state)
    snap["percent"] = round(100.0 * snap["scanned"] / snap["total"], 2)
    return snap


def list_sessions() -> List[Dict[str, object]]:
    with _LOCK:
        return [
            {
                "task_id": k,
                "status": v["status"],
                "scanned": v["scanned"],
                "best_key": v.get("best_key", ""),
            }
            for k, v in _SESSIONS.items()
        ]


# ----------------------------------------------------------------------
# 报告
# ----------------------------------------------------------------------
def build_report(payload: Dict[str, object]) -> str:
    """把一次攻击整理成可粘贴进实验报告的 Markdown。"""
    cfg = payload.get("config") or {}
    rec = payload.get("recon") or {}
    result = payload.get("result") or {}
    candidates = result.get("candidates") or []
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = [
        "# 恩尼格玛密码分析报告",
        "",
        f"- 生成时间：{now}",
        f"- 密文长度：{rec.get('length', len(str(payload.get('ciphertext', ''))))} 个字母",
        f"- 已知配置：转子 {'-'.join(cfg.get('rotors', []))}，"
        f"环设置 {''.join(cfg.get('rings', []))}，反射器 {cfg.get('reflector', 'B')}",
        "",
        "## 一、侦察",
        "",
        f"- 重合指数 IC = {rec.get('ic', '—')}（英文约 0.0667，随机约 0.0385）",
        f"- 高频字母："
        + "、".join(f"{x['letter']}({x['count']})" for x in (rec.get('top_letters') or [])[:5]),
        "",
        "## 二、搜索",
        "",
        f"- 扫描密钥数：{result.get('scanned', '—')} / {result.get('total', 26 ** 3)}",
        f"- 耗时：{result.get('elapsed', '—')} 秒",
        f"- 吞吐：{result.get('keys_per_second', '—')} 密钥/秒",
        "",
        "## 三、候选排名",
        "",
        "| 排名 | 起始位置 | n-gram 得分 | 候选明文（前 60 字母） |",
        "| --- | --- | --- | --- |",
    ]
    for i, c in enumerate(candidates[:10], 1):
        lines.append(
            f"| {i} | {c.get('positions', '')} | {c.get('score', '')} | "
            f"`{(c.get('plaintext') or '')[:60]}` |"
        )

    if candidates:
        top = candidates[0]
        gap = (
            candidates[0]["score"] - candidates[1]["score"] if len(candidates) > 1 else 0
        )
        lines += [
            "",
            "## 四、结论",
            "",
            f"最优候选密钥为 **{top.get('positions')}**，"
            f"与次优候选相差 {gap:.2f} 分。",
            "",
            "还原明文：",
            "",
            f"```\n{(top.get('plaintext') or '')[:400]}\n```",
        ]

    lines += [
        "",
        "---",
        "",
        "本报告由恩尼格玛虚拟实验平台自动生成，评分基于 trigram/quadgram 语言模型。",
    ]
    return "\n".join(lines)
