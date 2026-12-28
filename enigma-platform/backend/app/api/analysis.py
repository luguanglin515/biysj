"""密码分析 API：暴力搜索（异步任务）、Crib、Bombe Lite、密钥空间、重合指数。"""

from __future__ import annotations

import threading
import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.cryptanalysis import (
    bombe_lite,
    brute_force_positions,
    crib_positions,
    crib_search_keys,
    key_space,
)
from ..core.bombe import build_menu, get_bombe_progress, start_bombe
from ..core.scoring import coincidence
from ..core.machine import parse_plugboard
from ..core.rotors import REFLECTORS, ROTORS
from .. import db

router = APIRouter(prefix="/api/analysis", tags=["analysis"])

# 后台任务表：task_id -> 状态
TASKS: Dict[str, Dict] = {}
_LOCK = threading.Lock()


class AttackConfig(BaseModel):
    rotors: List[str] = Field(default=["I", "II", "III"])
    rings: List[str] = Field(default=["A", "A", "A"])
    reflector: str = "B"
    plugboard: str = ""


class BruteRequest(BaseModel):
    ciphertext: str
    config: AttackConfig = Field(default_factory=AttackConfig)
    top_k: int = Field(default=10, ge=1, le=50)


class CribRequest(BaseModel):
    ciphertext: str
    crib: str
    config: AttackConfig = Field(default_factory=AttackConfig)


class BombeRequest(BaseModel):
    ciphertext: str
    crib: str
    config: AttackConfig = Field(default_factory=AttackConfig)
    limit: int = Field(default=20, ge=1, le=100)


class BombeMenuRequest(BaseModel):
    ciphertext: str
    crib: str
    offset: int = Field(default=0, ge=0)


class BombeFullRequest(BaseModel):
    ciphertext: str
    crib: str
    offset: Optional[int] = Field(default=None, ge=0)
    config: AttackConfig = Field(default_factory=AttackConfig)
    search_orders: bool = False
    max_candidates: int = Field(default=20, ge=1, le=50)
    time_limit: Optional[float] = Field(default=None, ge=1, le=600)


class KeyspaceRequest(BaseModel):
    rotor_count: int = Field(default=3, ge=3, le=4)
    plug_pairs: int = Field(default=0, ge=0, le=13)
    include_rings: bool = True
    rotor_pool: int = Field(default=5, ge=3, le=8)


def _plug(spec: str):
    if not spec.strip():
        return None
    try:
        return parse_plugboard(spec)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


def _check_config(cfg: AttackConfig) -> None:
    """分析模块固定使用 3 转子，提前把配置错误转成 400，避免线程内 500。"""
    if len(cfg.rotors) != 3:
        raise HTTPException(status_code=400, detail="密码分析只支持 3 转子配置")
    if len(cfg.rings) != 3:
        raise HTTPException(status_code=400, detail="环设置需要 3 个字母")
    for name in cfg.rotors:
        if name.upper() not in ROTORS:
            raise HTTPException(status_code=400, detail=f"未知转子：{name}")
    for letter in cfg.rings:
        if len(letter) != 1 or not ("A" <= letter.upper() <= "Z"):
            raise HTTPException(status_code=400, detail=f"环设置必须为单个字母：{letter}")
    if cfg.reflector.upper() not in REFLECTORS:
        raise HTTPException(status_code=400, detail=f"未知反射器：{cfg.reflector}")


# ----------------------------------------------------------------------
# 暴力搜索（后台任务 + 轮询）
# ----------------------------------------------------------------------
@router.post("/brute-force")
def start_brute(req: BruteRequest):
    letters = "".join(c for c in req.ciphertext.upper() if "A" <= c <= "Z")
    if len(letters) < 5:
        raise HTTPException(status_code=400, detail="密文至少需要 5 个字母")
    _check_config(req.config)

    task_id = uuid.uuid4().hex[:12]
    with _LOCK:
        TASKS[task_id] = {
            "status": "running",
            "scanned": 0,
            "total": 26 ** 3,
            "current_key": "",
            "best_score": -999.0,
            "current_best": "",
            "result": None,
            "error": None,
        }

    plug = _plug(req.config.plugboard)

    def progress(scanned, total, key, best_score):
        TASKS[task_id].update(
            scanned=scanned,
            total=total,
            current_key=key,
            best_score=round(best_score, 4),
        )

    def worker():
        try:
            res = brute_force_positions(
                letters,
                req.config.rotors,
                req.config.rings,
                req.config.reflector,
                plug,
                top_k=req.top_k,
                on_progress=progress,
            )
            with _LOCK:
                TASKS[task_id]["status"] = "done"
                TASKS[task_id]["result"] = res
                TASKS[task_id]["scanned"] = res["total"]
                TASKS[task_id]["best_score"] = res["candidates"][0]["score"] if res["candidates"] else 0
                TASKS[task_id]["current_best"] = res["candidates"][0]["plaintext"] if res["candidates"] else ""
            db.bump_stat("keys_tested", res["total"])
            db.unlock_achievement("first_break")
        except Exception as e:  # noqa: BLE001
            with _LOCK:
                TASKS[task_id]["status"] = "error"
                TASKS[task_id]["error"] = str(e)

    threading.Thread(target=worker, daemon=True).start()
    return {"task_id": task_id, "total": 26 ** 3}


@router.get("/brute-force/{task_id}")
def poll_brute(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.delete("/brute-force/{task_id}")
def drop_task(task_id: str):
    TASKS.pop(task_id, None)
    return {"ok": True}


@router.post("/brute-force/sync")
def brute_sync(req: BruteRequest):
    """同步版本，供小规模或测试场景直接调用。"""
    letters = "".join(c for c in req.ciphertext.upper() if "A" <= c <= "Z")
    if len(letters) < 5:
        raise HTTPException(status_code=400, detail="密文至少需要 5 个字母")
    _check_config(req.config)
    plug = _plug(req.config.plugboard)
    try:
        return brute_force_positions(
            letters,
            req.config.rotors,
            req.config.rings,
            req.config.reflector,
            plug,
            top_k=req.top_k,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ----------------------------------------------------------------------
# Crib
# ----------------------------------------------------------------------
@router.post("/crib/placements")
def crib_place(req: CribRequest):
    if not req.crib.strip():
        raise HTTPException(status_code=400, detail="请输入猜测的明文片段")
    _check_config(req.config)
    return {"placements": crib_positions(req.ciphertext, req.crib)}


class CribSearchRequest(CribRequest):
    offset: int = 0


@router.post("/crib/search")
def crib_search(req: CribSearchRequest):
    _check_config(req.config)
    plug = _plug(req.config.plugboard)
    try:
        hits = crib_search_keys(
            req.ciphertext, req.crib, req.offset,
            req.config.rotors, req.config.rings, req.config.reflector, plug,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"count": len(hits), "candidates": hits}


# ----------------------------------------------------------------------
# Bombe Lite
# ----------------------------------------------------------------------
@router.post("/bombe")
def run_bombe(req: BombeRequest):
    if not req.crib.strip():
        raise HTTPException(status_code=400, detail="请输入猜测的明文片段")
    _check_config(req.config)
    plug = _plug(req.config.plugboard)
    result = bombe_lite(
        req.ciphertext, req.crib,
        req.config.rotors, req.config.rings, req.config.reflector, plug,
        limit=req.limit,
    )
    return result


# ----------------------------------------------------------------------
# Bombe 完整版：菜单 + 插线板推导
# ----------------------------------------------------------------------
@router.post("/bombe/menu")
def bombe_menu(req: BombeMenuRequest):
    """只看菜单：字母对应边、连通分量与独立环数，不跑搜索。"""
    letters = "".join(c for c in req.ciphertext.upper() if "A" <= c <= "Z")
    crib = "".join(c for c in req.crib.upper() if "A" <= c <= "Z")
    if len(crib) < 2:
        raise HTTPException(status_code=400, detail="已知词至少需要 2 个字母")
    if len(letters) < req.offset + len(crib):
        raise HTTPException(status_code=400, detail="已知词位置超出密文范围")
    try:
        return build_menu(letters, crib, req.offset)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/bombe/full")
def start_bombe_full(req: BombeFullRequest):
    """启动 Bombe 完整版：把插线板当作未知量，用菜单约束筛起始位置并推导插线。"""
    letters = "".join(c for c in req.ciphertext.upper() if "A" <= c <= "Z")
    crib = "".join(c for c in req.crib.upper() if "A" <= c <= "Z")
    if len(letters) < 10:
        raise HTTPException(status_code=400, detail="密文至少需要 10 个字母")
    if len(crib) < 4:
        raise HTTPException(status_code=400, detail="已知词至少需要 4 个字母")
    _check_config(req.config)
    task_id = start_bombe(
        letters,
        crib,
        req.config.rotors,
        req.config.rings,
        req.config.reflector,
        offset=req.offset,
        search_orders=req.search_orders,
        max_candidates=req.max_candidates,
        time_limit=req.time_limit,
    )
    return {"task_id": task_id}


@router.get("/bombe/full/{task_id}")
def poll_bombe_full(task_id: str):
    try:
        return get_bombe_progress(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="任务不存在")


# ----------------------------------------------------------------------
# 辅助指标
# ----------------------------------------------------------------------
@router.post("/keyspace")
def calc_keyspace(req: KeyspaceRequest):
    return key_space(req.rotor_count, req.plug_pairs, req.include_rings, req.rotor_pool)


class IcRequest(BaseModel):
    text: str


@router.post("/ic")
def calc_ic(req: IcRequest):
    letters = "".join(c for c in req.text.upper() if "A" <= c <= "Z")
    return {
        "length": len(letters),
        "ic": round(coincidence(letters), 5),
        "reference_english": 0.066,
        "reference_random": 0.038,
    }
