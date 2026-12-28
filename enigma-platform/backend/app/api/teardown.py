"""拆解实验室的 API：整机分层、转子解剖、反射器配对、静态信号剖面。"""

from __future__ import annotations

from typing import Dict, List, Union

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.machine import parse_plugboard
from ..core.teardown import (
    machine_teardown,
    reflector_anatomy,
    rotor_anatomy,
    static_trace,
)
from ..core.rotors import REFLECTORS, ROTORS

router = APIRouter(prefix="/api/teardown", tags=["teardown"])


class ConfigModel(BaseModel):
    rotors: List[str] = Field(default=["I", "II", "III"])
    positions: List[str] = Field(default=["A", "A", "A"])
    rings: List[str] = Field(default=["A", "A", "A"])
    reflector: str = "B"
    plugboard: Union[Dict[str, str], str, List[str]] = Field(default_factory=dict)


class MachineRequest(BaseModel):
    config: ConfigModel


class RotorRequest(BaseModel):
    name: str = "I"
    position: str = "A"
    ring: str = "A"


class TraceRequest(BaseModel):
    config: ConfigModel
    letter: str = "A"


def _config_dict(cfg: ConfigModel) -> Dict[str, object]:
    plug = cfg.plugboard
    if isinstance(plug, str):
        plug = parse_plugboard(plug)
    elif isinstance(plug, list):
        plug = parse_plugboard(" ".join(plug))
    return {
        "rotors": cfg.rotors,
        "positions": cfg.positions,
        "rings": cfg.rings,
        "reflector": cfg.reflector,
        "plugboard": plug,
    }


@router.post("/machine")
def teardown_machine(req: MachineRequest):
    try:
        return machine_teardown(_config_dict(req.config))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/rotor")
def teardown_rotor(req: RotorRequest):
    try:
        return rotor_anatomy(req.name, req.position, req.ring)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/reflector/{name}")
def teardown_reflector(name: str):
    if name not in REFLECTORS:
        raise HTTPException(status_code=404, detail=f"未知反射器：{name}")
    return reflector_anatomy(name)


@router.post("/trace")
def teardown_trace(req: TraceRequest):
    try:
        return static_trace(_config_dict(req.config), req.letter.strip()[:1] or "A")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/rotors")
def teardown_rotor_index():
    """全部转子的接线与缺口，供解剖页做对照。"""
    return {
        "rotors": [
            {
                "name": name,
                "wiring": cfg["wiring"],
                "notch": cfg["notch"],
                "pairs": [
                    {"in": chr(65 + i), "out": cfg["wiring"][i]} for i in range(26)
                ],
            }
            for name, cfg in ROTORS.items()
        ]
    }
