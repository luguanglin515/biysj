"""破解工作台的 API：侦察、Crib 剪枝、后台搜索、报告生成。"""

from __future__ import annotations

from typing import Dict, List, Optional, Union

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.attack import (
    build_report,
    crib_candidates,
    crib_prune,
    get_progress,
    list_sessions,
    recon,
    start_search,
)
from ..core.machine import parse_plugboard
from .. import db

router = APIRouter(prefix="/api/attack", tags=["attack"])

# 每个任务只在完成时累加一次统计
_COUNTED: set = set()


class ConfigModel(BaseModel):
    rotors: List[str] = Field(default=["I", "II", "III"])
    rings: List[str] = Field(default=["A", "A", "A"])
    reflector: str = "B"
    plugboard: Union[Dict[str, str], str, List[str]] = Field(default_factory=dict)


def _plug(cfg: ConfigModel) -> Optional[Dict[str, str]]:
    plug = cfg.plugboard
    if isinstance(plug, str):
        return parse_plugboard(plug) if plug.strip() else None
    if isinstance(plug, list):
        return parse_plugboard(" ".join(plug)) if plug else None
    return plug or None


class ReconRequest(BaseModel):
    ciphertext: str


class CribRequest(BaseModel):
    ciphertext: str
    crib: str


class CribCandidateRequest(CribRequest):
    config: ConfigModel = ConfigModel()
    max_offsets: int = Field(default=8, ge=1, le=26)


class SearchRequest(BaseModel):
    ciphertext: str
    config: ConfigModel = ConfigModel()
    top_k: int = Field(default=10, ge=1, le=30)
    pace: str = Field(default="fast")


class ReportRequest(BaseModel):
    ciphertext: str
    config: ConfigModel = ConfigModel()
    recon: Dict[str, object] = Field(default_factory=dict)
    result: Dict[str, object] = Field(default_factory=dict)


@router.post("/recon")
def attack_recon(req: ReconRequest):
    try:
        return recon(req.ciphertext)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/crib/prune")
def attack_crib_prune(req: CribRequest):
    if not req.crib.strip():
        raise HTTPException(status_code=400, detail="请输入猜测的明文片段")
    if not req.ciphertext.strip():
        raise HTTPException(status_code=400, detail="请输入密文")
    return crib_prune(req.ciphertext, req.crib)


@router.post("/crib/candidates")
def attack_crib_candidates(req: CribCandidateRequest):
    if not req.crib.strip():
        raise HTTPException(status_code=400, detail="请输入猜测的明文片段")
    if not req.ciphertext.strip():
        raise HTTPException(status_code=400, detail="请输入密文")
    try:
        return crib_candidates(
            req.ciphertext,
            req.crib,
            req.config.rotors,
            req.config.rings,
            req.config.reflector,
            _plug(req.config),
            req.max_offsets,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/start")
def attack_start(req: SearchRequest):
    pace = req.pace if req.pace in ("fast", "demo", "slow") else "fast"
    try:
        task_id = start_search(
            req.ciphertext,
            req.config.rotors,
            req.config.rings,
            req.config.reflector,
            _plug(req.config),
            req.top_k,
            pace,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"task_id": task_id, "pace": pace}


@router.get("/progress/{task_id}")
def attack_progress(task_id: str):
    try:
        snap = get_progress(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="任务不存在或已过期")

    # 轮询只顾「看见过程」，没必要每次搬运整段明文
    if isinstance(snap.get("best_plaintext"), str):
        snap["best_plaintext"] = snap["best_plaintext"][:240]
    if snap.get("candidates"):
        snap["candidates"] = [
            {**c, "plaintext": str(c.get("plaintext", ""))[:240]}
            for c in snap["candidates"]
        ]

    if snap.get("status") == "done" and task_id not in _COUNTED:
        _COUNTED.add(task_id)
        db.bump_stat("keys_tested", int(snap.get("scanned", 0)))

    return snap


@router.get("/sessions")
def attack_sessions():
    return {"items": list_sessions()}


@router.post("/report")
def attack_report(req: ReportRequest):
    return {
        "markdown": build_report(
            {
                "ciphertext": req.ciphertext,
                "config": {
                    "rotors": req.config.rotors,
                    "rings": req.config.rings,
                    "reflector": req.config.reflector,
                },
                "recon": req.recon,
                "result": req.result,
            }
        )
    }
