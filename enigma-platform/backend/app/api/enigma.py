"""密码机相关的 API：元数据、加解密、单步演示。"""

from __future__ import annotations

from typing import Dict, List, Union

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.machine import Enigma, parse_plugboard
from ..core.teaching import available_reflectors, available_rotors
from .. import db

router = APIRouter(prefix="/api/enigma", tags=["enigma"])


class ConfigModel(BaseModel):
    rotors: List[str] = Field(default=["I", "II", "III"])
    positions: List[str] = Field(default=["A", "A", "A"])
    rings: List[str] = Field(default=["A", "A", "A"])
    reflector: str = "B"
    plugboard: Union[Dict[str, str], str, List[str]] = Field(default_factory=dict)


def _plug_dict(p) -> Dict[str, str]:
    if isinstance(p, str):
        return parse_plugboard(p)
    if isinstance(p, list):
        return parse_plugboard(" ".join(p))
    return p


def _build(cfg: ConfigModel) -> Enigma:
    return Enigma(
        rotors=cfg.rotors,
        positions=cfg.positions,
        rings=cfg.rings,
        reflector=cfg.reflector,
        plugboard=_plug_dict(cfg.plugboard),
    )


class TextRequest(BaseModel):
    config: ConfigModel
    text: str
    trace: bool = False


class StepRequest(BaseModel):
    config: ConfigModel
    steps: int = Field(default=1, ge=1, le=200)


@router.get("/meta")
def meta():
    """转子、反射器的基础数据，供前端渲染选择器。"""
    return {
        "rotors": available_rotors(),
        "reflectors": available_reflectors(),
        "alphabet": list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
    }


@router.post("/encrypt")
def encrypt(req: TextRequest):
    try:
        machine = _build(req.config)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    cipher, details = machine.process(req.text, trace=req.trace)
    db.bump_stat("messages_encrypted")

    return {
        "result": cipher,
        "positions_before": req.config.positions,
        "positions_after": machine.positions(),
        "details": details,
    }


@router.post("/decrypt")
def decrypt(req: TextRequest):
    # 恩尼格玛的加解密是同一操作：只要起始配置相同即可
    try:
        machine = _build(req.config)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    plain, details = machine.process(req.text, trace=req.trace)
    return {
        "result": plain,
        "positions_after": machine.positions(),
        "details": details,
    }


@router.post("/step")
def step(req: StepRequest):
    """只转转子不输入字母，用于演示步进与双步进。"""
    try:
        machine = _build(req.config)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    history = []
    for _ in range(req.steps):
        info = machine._step()
        history.append(info.as_dict())

    return {"history": history, "positions_after": machine.positions()}


@router.post("/trace-one")
def trace_one(req: TextRequest):
    """加密单个字母并返回完整信号路径，供 X-Ray 高亮使用。"""
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="请输入一个字母")
    try:
        machine = _build(req.config)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    ch = req.text.strip()[0]
    out, path, info = machine.encrypt_char(ch, trace=True)
    return {
        "input": ch.upper(),
        "output": out,
        "path": [p.as_dict() for p in path],
        "step": info.as_dict() if info else None,
        "positions_after": machine.positions(),
        "rotor_state": [
            {
                "name": r.name,
                "position": r.window_letter(),
                "ring": r.ring_letter(),
                "slot": machine.slot_names[i],
                "at_notch": r.at_notch(),
            }
            for i, r in enumerate(machine.rotors)
        ],
    }
