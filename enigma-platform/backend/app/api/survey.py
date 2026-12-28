"""教学效果与可用性调查 API：问卷题项、提交、统计与导出。"""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import db
from ..core.survey import (
    ITEMS,
    ROLES,
    SCALE,
    SUS_ITEMS,
    summarize,
    sus_grade,
    to_markdown,
    validate_submission,
)

router = APIRouter(prefix="/api/survey", tags=["survey"])


class SurveyRequest(BaseModel):
    role: str = Field(default="学生", description="学生 / 教师 / 其他")
    pre: Dict[str, int] = Field(default_factory=dict, description="使用前自评，键为题项 key")
    post: Dict[str, int] = Field(default_factory=dict, description="使用后自评")
    sus: List[int] = Field(default_factory=list, description="可用性量表 10 题")
    overall: int = Field(default=3, ge=1, le=5)
    comment: str = ""


@router.get("/questions")
def questions():
    """问卷结构：题项、量表与角色，供前端渲染。"""
    return {
        "items": ITEMS,
        "sus_items": SUS_ITEMS,
        "scale": SCALE,
        "roles": ROLES,
        "description": (
            "同一组理解度题项在使用平台前后各答一次，差值即平台对概念理解的即时影响；"
            "可用性部分采用 SUS 量表，10 题合计换算为 0~100 分。"
        ),
    }


@router.post("/responses")
def create_response(req: SurveyRequest):
    try:
        data = validate_submission(req.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    survey_id = db.save_survey(data)
    db.bump_stat("survey_submitted")
    return {"id": survey_id}


@router.get("/responses")
def list_responses():
    rows = db.list_surveys()
    # 不回传原始作答细节以外的内容，列表页只需要时间和角色
    return {
        "items": [
            {
                "id": r["id"],
                "role": r["role"],
                "overall": r["overall"],
                "sus": summarize([r])["sus"]["mean"],
                "comment": r["comment"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    }


@router.delete("/responses/{survey_id}")
def remove_response(survey_id: int):
    if not db.delete_survey(survey_id):
        raise HTTPException(status_code=404, detail="问卷不存在")
    return {"deleted": survey_id}


@router.delete("/responses")
def clear_responses():
    return {"deleted": db.clear_surveys()}


@router.get("/summary")
def summary():
    rows = db.list_surveys()
    data = summarize(rows)
    data["sus_grade_rule"] = {
        "优秀": "≥ 85",
        "良好": "72 ~ 84.9",
        "尚可": "51 ~ 71.9",
        "较差": "30 ~ 50.9",
        "不可用": "< 30",
    }
    return data


@router.get("/export")
def export_report():
    rows = db.list_surveys()
    return {"markdown": to_markdown(rows, summarize(rows))}
