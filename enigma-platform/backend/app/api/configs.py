"""配置保存与读取 API。"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import db

router = APIRouter(prefix="/api/configs", tags=["configs"])


class ConfigSave(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    rotors: List[str]
    positions: List[str]
    rings: List[str]
    reflector: str = "B"
    plugboard: List[str] = Field(default_factory=list)
    note: str = ""


@router.post("")
def save(cfg: ConfigSave):
    cid = db.save_config(cfg.model_dump())
    return {"id": cid}


@router.get("")
def list_all():
    return {"items": db.list_configs()}


@router.delete("/{config_id}")
def remove(config_id: int):
    if not db.delete_config(config_id):
        raise HTTPException(status_code=404, detail="配置不存在")
    return {"ok": True}
