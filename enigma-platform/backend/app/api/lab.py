"""实验记录：保存每次实验的参数、结果与结论，并导出成实验报告。"""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import db

router = APIRouter(prefix="/api/lab", tags=["lab"])


class RecordRequest(BaseModel):
    exp_id: str
    exp_title: str
    params: Dict[str, object] = Field(default_factory=dict)
    result: Dict[str, object] = Field(default_factory=dict)
    conclusion: str = ""


@router.post("/records")
def create_record(req: RecordRequest):
    if not req.exp_id.strip():
        raise HTTPException(status_code=400, detail="实验编号不能为空")
    record_id = db.save_lab_record(req.model_dump())
    return {"id": record_id}


@router.get("/records")
def list_records(exp_id: Optional[str] = None):
    return {"items": db.list_lab_records(exp_id)}


@router.delete("/records/{record_id}")
def remove_record(record_id: int):
    if not db.delete_lab_record(record_id):
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"deleted": record_id}


@router.delete("/records")
def clear_records():
    return {"deleted": db.clear_lab_records()}


def _fmt_value(value) -> str:
    if isinstance(value, dict):
        return "；".join(f"{k}={v}" for k, v in value.items())
    if isinstance(value, list):
        return "、".join(str(v) for v in value)
    return str(value)


@router.get("/export")
def export_report():
    records = db.list_lab_records()
    if not records:
        return {"markdown": "# 恩尼格玛实验报告\n\n暂无实验记录。\n"}

    grouped: Dict[str, List[Dict]] = {}
    for r in records:
        grouped.setdefault(r["exp_title"], []).append(r)

    lines = [
        "# 恩尼格玛虚拟实验平台 · 实验记录",
        "",
        f"共 {len(records)} 条记录，覆盖 {len(grouped)} 个实验。",
        "",
    ]
    for title, items in grouped.items():
        lines.append(f"## {title}")
        lines.append("")
        for r in items:
            lines.append(f"### 记录 #{r['id']} · {r['created_at']}")
            if r["params"]:
                lines.append(f"- 参数：{_fmt_value(r['params'])}")
            if r["result"]:
                lines.append(f"- 结果：{_fmt_value(r['result'])}")
            if r["conclusion"]:
                lines.append(f"- 结论：{r['conclusion']}")
            lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("由恩尼格玛虚拟实验平台自动汇总。")
    return {"markdown": "\n".join(lines)}
