"""FastAPI 应用入口。

启动：
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .api import (
    analysis,
    attack,
    challenge,
    configs,
    enigma,
    lab,
    survey,
    teaching,
    teardown,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """启动时建表，关闭时无需额外清理（SQLite 以文件形式随程序分发）。"""
    db.init_db()
    yield


app = FastAPI(
    title="恩尼格玛密码机仿真与密码分析平台",
    description="面向网络安全教学的可交互恩尼格玛仿真、信号路径可视化与密码分析实验平台",
    version="1.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(enigma.router)
app.include_router(analysis.router)
app.include_router(challenge.router)
app.include_router(teaching.router)
app.include_router(configs.router)
app.include_router(teardown.router)
app.include_router(attack.router)
app.include_router(lab.router)
app.include_router(survey.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "enigma-platform"}
