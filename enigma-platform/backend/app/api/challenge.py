"""挑战模式、成就与进度 API。"""

from __future__ import annotations

import time
from typing import Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.machine import Enigma, parse_plugboard
from .. import db

router = APIRouter(prefix="/api", tags=["challenge"])

# ----------------------------------------------------------------------
# 挑战定义
# ----------------------------------------------------------------------
# Time Trial：每关给出目标用时，达标即金牌，两倍以内银牌，其余铜牌
SPEED_ACHIEVEMENT_MS = 60_000

_PLAIN_1 = (
    "THE WEATHER REPORT FOR TODAY SHOWS HEAVY RAIN OVER THE NORTHERN SECTIONS "
    "AND A STRONG WIND FROM THE WEST"
)
_PLAIN_2 = (
    "THE WEATHER OVER THE EASTERN FRONT IS CLEAR AT DAWN AND THE ENEMY WILL "
    "ATTACK THE BRIDGE BEFORE REINFORCEMENTS ARRIVE"
)
_PLAIN_3 = (
    "SECRET MESSAGE FROM THE COMMAND POST THE ENEMY FLEET LEFT THE HARBOUR "
    "LAST NIGHT AND IS HEADING NORTH AT FULL SPEED"
)


def _make(plain: str, rotors, positions, rings, reflector, plug_spec: str) -> str:
    m = Enigma(rotors, positions, rings, reflector,
               parse_plugboard(plug_spec) if plug_spec else None)
    out, _ = m.process(plain)
    return out


CHALLENGES: List[Dict] = [
    {
        "id": "c1",
        "title": "第一关 · 未知起始位置",
        "difficulty": 1,
        "brief": "截获一段密文，已知转子为 I II III，反射器 B，环设置 AAA，未使用插线板。"
                 "起始位置被抹去了，请找回来。",
        "known": {
            "rotors": ["I", "II", "III"],
            "rings": ["A", "A", "A"],
            "reflector": "B",
            "plugboard": "",
        },
        "ciphertext": _make(_PLAIN_1, ("I", "II", "III"), ("X", "Q", "K"), ("A", "A", "A"), "B", ""),
        "answer": "XQK",
        "answer_type": "positions",
        "plaintext": _PLAIN_1,
        "hint": "只有 26³ = 17576 种起始位置，交给暴力搜索即可。评分最高的候选就是答案。",
        "target_ms": 120_000,
    },
    {
        "id": "c2",
        "title": "第二关 · 已知明文片段",
        "difficulty": 2,
        "brief": "情报人员判断密文中一定出现 WEATHER 这个词，但不知道它在哪个位置。"
                 "请用 Crib 找出真正的起始位置。",
        "known": {
            "rotors": ["I", "II", "III"],
            "rings": ["A", "A", "A"],
            "reflector": "B",
            "plugboard": "",
        },
        "ciphertext": _make(_PLAIN_2, ("I", "II", "III"), ("B", "N", "R"), ("A", "A", "A"), "B", ""),
        "answer": "BNR",
        "answer_type": "positions",
        "plaintext": _PLAIN_2,
        "crib": "WEATHER",
        "hint": "先用自反性排除不可能的位置：crib 的字母若与密文同位置相同，则该位置直接淘汰。",
        "target_ms": 180_000,
    },
    {
        "id": "c3",
        "title": "第三关 · 只有密文",
        "difficulty": 3,
        "brief": "没有任何额外情报，手上只有一段密文和机器型号（转子 I II III，反射器 B，"
                 "环设置 AAA，带一组插线板 AM FI）。请借助语言统计恢复明文。",
        "known": {
            "rotors": ["I", "II", "III"],
            "rings": ["A", "A", "A"],
            "reflector": "B",
            "plugboard": "AM FI",
        },
        "ciphertext": _make(_PLAIN_3, ("I", "II", "III"), ("E", "L", "W"), ("A", "A", "A"), "B", "AM FI"),
        "answer": "ELW",
        "answer_type": "positions",
        "plaintext": _PLAIN_3,
        "hint": "插线板已知时，暴力搜索 17576 个位置后看 n-gram 得分。注意密文越长，评分越可靠。",
        "target_ms": 240_000,
    },
]


def _tier(elapsed_ms: int, target_ms: int):
    """按用时给出奖牌等级；未计时（0）视为未评级。"""
    if elapsed_ms <= 0:
        return None
    if elapsed_ms <= target_ms:
        return "金"
    if elapsed_ms <= target_ms * 2:
        return "银"
    return "铜"


class VerifyRequest(BaseModel):
    answer: str
    elapsed_ms: int = 0


class AchievementRequest(BaseModel):
    code: str = Field(..., description="成就代码")


# ----------------------------------------------------------------------
@router.get("/challenges")
def list_challenges():
    """返回挑战列表，但不返回答案与明文。"""
    return [
        {
            "id": c["id"],
            "title": c["title"],
            "difficulty": c["difficulty"],
            "brief": c["brief"],
            "known": c["known"],
            "ciphertext": c["ciphertext"],
            "answer_type": c["answer_type"],
            "hint": c["hint"],
            "crib": c.get("crib"),
            "target_ms": c["target_ms"],
        }
        for c in CHALLENGES
    ]


@router.post("/challenges/{challenge_id}/verify")
def verify(challenge_id: str, req: VerifyRequest):
    ch = next((c for c in CHALLENGES if c["id"] == challenge_id), None)
    if not ch:
        raise HTTPException(status_code=404, detail="挑战不存在")

    submitted = req.answer.strip().upper().replace(" ", "")
    expected = ch["answer"].upper()
    ok = submitted == expected

    db.record_attempt(challenge_id, ok, submitted, req.elapsed_ms)
    unlocked = []
    if ok:
        db.bump_stat("challenges_solved")
        if db.unlock_achievement(f"challenge_{challenge_id}"):
            unlocked.append(f"challenge_{challenge_id}")
        # Time Trial：60 秒内通关任一关
        if 0 < req.elapsed_ms <= SPEED_ACHIEVEMENT_MS:
            if db.unlock_achievement("speed_run"):
                unlocked.append("speed_run")

    summary = {row["challenge_id"]: row for row in db.challenge_summary()}

    return {
        "correct": ok,
        # 答错时不回传答案，避免直接从响应里读题解
        "plaintext": ch["plaintext"] if ok else None,
        "explanation": ch.get("hint"),
        "unlocked": unlocked,
        "elapsed_ms": req.elapsed_ms,
        "target_ms": ch["target_ms"],
        "tier": _tier(req.elapsed_ms, ch["target_ms"]) if ok else None,
        "best_ms": summary.get(challenge_id, {}).get("best_ms"),
    }


@router.get("/challenges/progress")
def progress():
    summary = {row["challenge_id"]: row for row in db.challenge_summary()}
    items = []
    for c in CHALLENGES:
        row = summary.get(c["id"], {})
        items.append(
            {
                "id": c["id"],
                "title": c["title"],
                "solved": bool(row.get("solved")),
                "attempts": row.get("attempts", 0),
                "best_ms": row.get("best_ms"),
                "target_ms": c["target_ms"],
                "best_tier": _tier(row.get("best_ms") or 0, c["target_ms"]),
            }
        )
    total = len(CHALLENGES)
    solved = sum(1 for i in items if i["solved"])
    return {"items": items, "solved": solved, "total": total}


# ----------------------------------------------------------------------
# 成就
# ----------------------------------------------------------------------
ACHIEVEMENTS = {
    "first_message": ("初次上机", "完成第一次加密"),
    "rotor_master": ("转子行家", "把五种转子都试过一遍"),
    "double_step_found": ("双步进猎手", "在慢动作演示中亲眼看到双步进"),
    "first_break": ("初次破译", "成功恢复一段密文（暴力搜索或挑战）"),
    "bombe_operator": ("Bombe 操作员", "用 Bombe（完整版）把候选缩小到 3 个以内"),
    "crib_master": ("Crib 高手", "用已知明文定位成功"),
    "stepping_witness": ("步进入门", "在实验中完整执行一次转子步进"),
    "challenge_c1": ("初露锋芒", "通过第一关：未知起始位置"),
    "challenge_c2": ("情报专家", "通过第二关：已知明文片段"),
    "challenge_c3": ("密码破译员", "通过第三关：只有密文"),
    "speed_run": ("疾风破译", "60 秒内通过任意一关（Time Trial）"),
}


@router.post("/achievements/unlock")
def unlock(req: AchievementRequest):
    if req.code not in ACHIEVEMENTS:
        raise HTTPException(status_code=400, detail="未知成就")
    is_new = db.unlock_achievement(req.code)
    name, desc = ACHIEVEMENTS[req.code]
    return {"code": req.code, "name": name, "description": desc, "new": is_new}


@router.get("/achievements")
def get_achievements():
    unlocked = {a["code"]: a["unlocked_at"] for a in db.list_achievements()}
    return [
        {
            "code": code,
            "name": name,
            "description": desc,
            "unlocked": code in unlocked,
            "unlocked_at": unlocked.get(code),
        }
        for code, (name, desc) in ACHIEVEMENTS.items()
    ]


@router.get("/stats")
def stats():
    return {"stats": db.get_stats(), "achievements": db.list_achievements()}


@router.post("/stats/reset")
def reset():
    db.reset_progress()
    return {"ok": True}
