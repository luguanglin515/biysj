"""SQLite 持久化：保存配置、挑战记录与成就。"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

DB_PATH = Path(__file__).resolve().parent.parent / "enigma.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS saved_configs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    rotors      TEXT NOT NULL,
    positions   TEXT NOT NULL,
    rings       TEXT NOT NULL,
    reflector   TEXT NOT NULL,
    plugboard   TEXT NOT NULL,
    note        TEXT DEFAULT '',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS challenge_attempts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    challenge_id TEXT NOT NULL,
    success      INTEGER NOT NULL,
    answer       TEXT DEFAULT '',
    elapsed_ms   INTEGER DEFAULT 0,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS achievements (
    code        TEXT PRIMARY KEY,
    unlocked_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stats (
    key   TEXT PRIMARY KEY,
    value INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS lab_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    exp_id      TEXT NOT NULL,
    exp_title   TEXT NOT NULL,
    params      TEXT NOT NULL,
    result      TEXT NOT NULL,
    conclusion  TEXT DEFAULT '',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS survey_responses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    role        TEXT NOT NULL,
    pre         TEXT NOT NULL,
    post        TEXT NOT NULL,
    sus         TEXT NOT NULL,
    overall     INTEGER DEFAULT 0,
    comment     TEXT DEFAULT '',
    created_at  TEXT NOT NULL
);
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(_connect()) as conn, conn:
        conn.executescript(SCHEMA)
        # 预置统计项
        for key in ("messages_encrypted", "keys_tested", "challenges_solved"):
            conn.execute("INSERT OR IGNORE INTO stats(key, value) VALUES (?, 0)", (key,))


# ----------------------------------------------------------------------
# 配置
# ----------------------------------------------------------------------
def save_config(data: Dict) -> int:
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            """INSERT INTO saved_configs(name, rotors, positions, rings, reflector, plugboard, note, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["name"],
                json.dumps(data["rotors"], ensure_ascii=False),
                json.dumps(data["positions"], ensure_ascii=False),
                json.dumps(data["rings"], ensure_ascii=False),
                data["reflector"],
                json.dumps(data.get("plugboard", []), ensure_ascii=False),
                data.get("note", ""),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        return int(cur.lastrowid)


def list_configs() -> List[Dict]:
    with closing(_connect()) as conn, conn:
        rows = conn.execute("SELECT * FROM saved_configs ORDER BY id DESC").fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "rotors": json.loads(r["rotors"]),
            "positions": json.loads(r["positions"]),
            "rings": json.loads(r["rings"]),
            "reflector": r["reflector"],
            "plugboard": json.loads(r["plugboard"]),
            "note": r["note"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def delete_config(config_id: int) -> bool:
    with closing(_connect()) as conn, conn:
        cur = conn.execute("DELETE FROM saved_configs WHERE id = ?", (config_id,))
        return cur.rowcount > 0


# ----------------------------------------------------------------------
# 挑战与成就
# ----------------------------------------------------------------------
def record_attempt(challenge_id: str, success: bool, answer: str, elapsed_ms: int) -> None:
    with closing(_connect()) as conn, conn:
        conn.execute(
            """INSERT INTO challenge_attempts(challenge_id, success, answer, elapsed_ms, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (challenge_id, 1 if success else 0, answer, elapsed_ms,
             datetime.now().isoformat(timespec="seconds")),
        )


def challenge_summary() -> List[Dict]:
    with closing(_connect()) as conn, conn:
        rows = conn.execute(
            """SELECT challenge_id,
                      SUM(success) AS solved,
                      COUNT(*)     AS attempts,
                      MIN(CASE WHEN success = 1 THEN elapsed_ms END) AS best_ms
               FROM challenge_attempts
               GROUP BY challenge_id"""
        ).fetchall()
    return [dict(r) for r in rows]


def unlock_achievement(code: str) -> bool:
    """返回 True 表示本次是新解锁。"""
    with closing(_connect()) as conn, conn:
        try:
            conn.execute(
                "INSERT INTO achievements(code, unlocked_at) VALUES (?, ?)",
                (code, datetime.now().isoformat(timespec="seconds")),
            )
            return True
        except sqlite3.IntegrityError:
            return False


def list_achievements() -> List[Dict]:
    with closing(_connect()) as conn, conn:
        rows = conn.execute("SELECT * FROM achievements ORDER BY unlocked_at").fetchall()
    return [dict(r) for r in rows]


def bump_stat(key: str, delta: int = 1) -> int:
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO stats(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = value + ?",
            (key, delta, delta),
        )
        row = conn.execute("SELECT value FROM stats WHERE key = ?", (key,)).fetchone()
        return int(row["value"]) if row else 0


def get_stats() -> Dict[str, int]:
    with closing(_connect()) as conn, conn:
        rows = conn.execute("SELECT * FROM stats").fetchall()
    return {r["key"]: int(r["value"]) for r in rows}


def reset_progress() -> None:
    with closing(_connect()) as conn, conn:
        conn.execute("DELETE FROM achievements")
        conn.execute("DELETE FROM challenge_attempts")
        conn.execute("UPDATE stats SET value = 0")


# ----------------------------------------------------------------------
# 实验记录
# ----------------------------------------------------------------------
def save_lab_record(data: Dict) -> int:
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            """INSERT INTO lab_records(exp_id, exp_title, params, result, conclusion, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                data["exp_id"],
                data["exp_title"],
                json.dumps(data.get("params", {}), ensure_ascii=False),
                json.dumps(data.get("result", {}), ensure_ascii=False),
                data.get("conclusion", ""),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        return int(cur.lastrowid)


def list_lab_records(exp_id: Optional[str] = None) -> List[Dict]:
    with closing(_connect()) as conn, conn:
        if exp_id:
            rows = conn.execute(
                "SELECT * FROM lab_records WHERE exp_id = ? ORDER BY id DESC", (exp_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM lab_records ORDER BY id DESC").fetchall()
    return [
        {
            "id": r["id"],
            "exp_id": r["exp_id"],
            "exp_title": r["exp_title"],
            "params": json.loads(r["params"]),
            "result": json.loads(r["result"]),
            "conclusion": r["conclusion"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def delete_lab_record(record_id: int) -> bool:
    with closing(_connect()) as conn, conn:
        cur = conn.execute("DELETE FROM lab_records WHERE id = ?", (record_id,))
        return cur.rowcount > 0


def clear_lab_records() -> int:
    with closing(_connect()) as conn, conn:
        cur = conn.execute("DELETE FROM lab_records")
        return cur.rowcount


# ----------------------------------------------------------------------
# 教学效果与可用性调查
# ----------------------------------------------------------------------
def save_survey(data: Dict) -> int:
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            """INSERT INTO survey_responses(role, pre, post, sus, overall, comment, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                data["role"],
                json.dumps(data["pre"], ensure_ascii=False),
                json.dumps(data["post"], ensure_ascii=False),
                json.dumps(data["sus"], ensure_ascii=False),
                int(data.get("overall", 0)),
                data.get("comment", ""),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        return int(cur.lastrowid)


def list_surveys() -> List[Dict]:
    with closing(_connect()) as conn, conn:
        rows = conn.execute("SELECT * FROM survey_responses ORDER BY id").fetchall()
    return [
        {
            "id": r["id"],
            "role": r["role"],
            "pre": json.loads(r["pre"]),
            "post": json.loads(r["post"]),
            "sus": json.loads(r["sus"]),
            "overall": r["overall"],
            "comment": r["comment"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def delete_survey(survey_id: int) -> bool:
    with closing(_connect()) as conn, conn:
        cur = conn.execute("DELETE FROM survey_responses WHERE id = ?", (survey_id,))
        return cur.rowcount > 0


def clear_surveys() -> int:
    with closing(_connect()) as conn, conn:
        cur = conn.execute("DELETE FROM survey_responses")
        return cur.rowcount
