"""教学实验辅助 API。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.teaching import (
    caesar_decrypt,
    caesar_encrypt,
    fixed_rotor_map,
    frequency,
    reflector_pairs,
)

router = APIRouter(prefix="/api/teaching", tags=["teaching"])


class CaesarRequest(BaseModel):
    text: str
    shift: int = Field(default=3, ge=0, le=25)
    mode: str = "encrypt"


class TextRequest(BaseModel):
    text: str


class RotorMapRequest(BaseModel):
    rotor: str = "I"
    position: str = "A"
    ring: str = "A"


class ReflectorRequest(BaseModel):
    name: str = "B"


@router.post("/caesar")
def caesar(req: CaesarRequest):
    if req.mode == "decrypt":
        out = caesar_decrypt(req.text, req.shift)
    else:
        out = caesar_encrypt(req.text, req.shift)
    return {"result": out, "shift": req.shift, "mode": req.mode}


@router.post("/frequency")
def freq(req: TextRequest):
    letters = [c for c in req.text.upper() if "A" <= c <= "Z"]
    return {"rows": frequency(req.text), "length": len(letters)}


@router.post("/rotor-map")
def rotor_map(req: RotorMapRequest):
    try:
        rows = fixed_rotor_map(req.rotor.upper(), req.position.upper(), req.ring.upper())
    except KeyError:
        raise HTTPException(status_code=400, detail="未知转子")
    return {"rotor": req.rotor.upper(), "rows": rows}


@router.post("/reflector-pairs")
def reflector(req: ReflectorRequest):
    try:
        return {"name": req.name.upper(), "pairs": reflector_pairs(req.name.upper())}
    except KeyError:
        raise HTTPException(status_code=400, detail="未知反射器")
