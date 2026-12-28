"""REST 接口的自动化测试（对应毕业设计方案第 33 章的四类测试）。

覆盖范围：
- 引擎接口：加解密、单步、信号路径、M4 四转子；
- 分析接口：Crib、Bombe 菜单、Bombe 完整版（后台任务）、暴力搜索；
- 持久化接口：配置、实验记录、问卷；
- 边界与错误处理：非法转子、非法环设置、薄反射器误用、问卷缺项。

运行：
    cd backend && python -m pytest tests -v
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient

from app import db
from app.core.machine import Enigma, parse_plugboard
from app.main import app

PLAIN = "THEWEATHERREPORTFORTHENORTHSECTORISATTACKATDAWNANDENEMYFORCESAREMOVING"
CRIB = "ATTACKATDAWN"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """每个用例使用独立的临时数据库，避免污染 enigma.db。"""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    with TestClient(app) as c:
        yield c


def _config(**over):
    cfg = {
        "rotors": ["I", "II", "III"],
        "positions": ["A", "A", "A"],
        "rings": ["A", "A", "A"],
        "reflector": "B",
        "plugboard": "",
    }
    cfg.update(over)
    return cfg


def _cipher(plug="AM FI NV PS TU WZ", positions=("X", "Q", "K")):
    machine = Enigma(
        ("I", "II", "III"), positions, ("A", "A", "A"), "B",
        parse_plugboard(plug) if plug else None,
    )
    return machine.process(PLAIN)[0]


# ----------------------------------------------------------------------
# 基础接口
# ----------------------------------------------------------------------
class TestBasic:
    def test_health(self, client):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_meta_marks_greek_and_thin(self, client):
        data = client.get("/api/enigma/meta").json()
        rotors = {r["name"]: r for r in data["rotors"]}
        assert rotors["Beta"]["greek"] is True and rotors["Gamma"]["greek"] is True
        assert rotors["I"]["greek"] is False
        reflectors = {r["name"]: r for r in data["reflectors"]}
        assert reflectors["B-Thin"]["thin"] is True
        assert reflectors["B"]["thin"] is False

    def test_keyspace(self, client):
        r = client.post("/api/analysis/keyspace", json={"rotor_count": 3, "plug_pairs": 10})
        body = r.json()
        assert r.status_code == 200
        assert 20.0 < body["effective_log10"] < 20.5

    def test_ic(self, client):
        r = client.post("/api/analysis/ic", json={"text": "THEWEATHERREPORT"})
        body = r.json()
        assert body["length"] == 16
        assert 0.0 < body["ic"] < 0.2


# ----------------------------------------------------------------------
# 引擎接口
# ----------------------------------------------------------------------
class TestEnigmaApi:
    def test_known_vector(self, client):
        r = client.post(
            "/api/enigma/encrypt",
            json={"config": _config(), "text": "AAAAA", "trace": False},
        )
        assert r.status_code == 200
        assert r.json()["result"] == "BDZGO"

    def test_roundtrip_with_plugboard(self, client):
        cfg = _config(positions=["B", "N", "R"], plugboard="AM FI NV")
        enc = client.post("/api/enigma/encrypt", json={"config": cfg, "text": PLAIN})
        cipher = enc.json()["result"]
        dec = client.post(
            "/api/enigma/decrypt",
            json={"config": _config(positions=["B", "N", "R"], plugboard="AM FI NV"),
                  "text": cipher},
        )
        assert dec.json()["result"] == PLAIN

    def test_trace_has_eleven_steps(self, client):
        body = client.post(
            "/api/enigma/trace-one", json={"config": _config(), "text": "A"}
        ).json()
        assert body["output"] != "A"
        # 三转子：插线板 + 3 去程 + 反射器 + 3 回程 + 插线板 + 灯板 = 10 段
        assert len(body["path"]) == 10
        assert body["step"]["after"] == ["A", "A", "B"]
        assert body["rotor_state"][-1]["at_notch"] is False

    def test_m4_with_greek_rotor(self, client):
        cfg = _config(
            rotors=["Beta", "I", "II", "III"],
            positions=["A", "A", "A", "A"],
            rings=["A", "A", "A", "A"],
            reflector="B-Thin",
        )
        body = client.post(
            "/api/enigma/encrypt", json={"config": cfg, "text": "AAAAA", "trace": True}
        ).json()
        assert len(body["result"]) == 5
        # 希腊转子不参与步进，窗口应始终停在 A
        assert body["positions_after"][0] == "A"
        # 四转子：插线板 + 4 去程 + 反射器 + 4 回程 + 插线板 + 灯板 = 12 段
        assert len(body["details"][0]["path"]) == 12

    def test_step_endpoint(self, client):
        body = client.post(
            "/api/enigma/step", json={"config": _config(positions=["A", "D", "V"]), "steps": 2}
        ).json()
        assert body["history"][0]["after"] == ["A", "E", "W"]
        assert body["history"][1]["after"] == ["B", "F", "X"]

    @pytest.mark.parametrize(
        "cfg",
        [
            _config(rotors=["I", "II", "IX"]),                       # 未知转子
            _config(rotors=["Beta", "I", "II"]),                     # 希腊转子只能用于四转子
            _config(rotors=["I", "Beta", "II", "III"],
                    positions=["A"] * 4, rings=["A"] * 4),           # 希腊转子必须在最左侧
            _config(reflector="B-Thin"),                             # 薄反射器只用于 M4
            _config(rings=["A", "B"]),                               # 环数量不匹配
            _config(plugboard="AM AM"),                              # 插线字母重复
        ],
    )
    def test_invalid_config_rejected(self, client, cfg):
        r = client.post("/api/enigma/encrypt", json={"config": cfg, "text": "AAAAA"})
        assert r.status_code == 400


# ----------------------------------------------------------------------
# 分析接口
# ----------------------------------------------------------------------
class TestAnalysisApi:
    def test_crib_placements(self, client):
        cipher = _cipher()
        body = client.post(
            "/api/analysis/crib/placements",
            json={"ciphertext": cipher, "crib": "WEATHER", "config": _config()},
        ).json()
        placements = body["placements"]
        assert len(placements) == len(cipher) - 7 + 1
        assert sum(1 for p in placements if p["possible"]) > 0

    def test_bombe_menu(self, client):
        cipher = _cipher()
        body = client.post(
            "/api/analysis/bombe/menu",
            json={"ciphertext": cipher, "crib": CRIB, "offset": PLAIN.index(CRIB)},
        ).json()
        assert body["viable"] is True
        assert body["loops"] >= 0
        assert {ch for comp in body["components"] for ch in comp}

    def test_bombe_full_recovers_key(self, client):
        cipher = _cipher()
        start = client.post(
            "/api/analysis/bombe/full",
            json={
                "ciphertext": cipher,
                "crib": CRIB,
                "offset": PLAIN.index(CRIB),
                "config": _config(),
            },
        )
        assert start.status_code == 200
        task_id = start.json()["task_id"]

        deadline = time.time() + 60
        state = {}
        while time.time() < deadline:
            state = client.get(f"/api/analysis/bombe/full/{task_id}").json()
            if state["status"] in ("done", "error"):
                break
            time.sleep(0.2)
        assert state["status"] == "done", state
        candidates = state["candidates"]
        assert candidates
        top = candidates[0]
        assert top["positions"] == "XQK"
        assert "AM" in top["plug_pairs"] and "WZ" in top["plug_pairs"]
        assert state["contradictions"] > 17000

    def test_brute_force_sync(self, client):
        cipher = _cipher(plug="", positions=("X", "Q", "K"))[:30]
        body = client.post(
            "/api/analysis/brute-force/sync",
            json={"ciphertext": cipher, "config": _config(), "top_k": 5},
        ).json()
        assert body["candidates"][0]["positions"] == "XQK"

    def test_brute_force_rejects_short_cipher(self, client):
        r = client.post(
            "/api/analysis/brute-force/sync",
            json={"ciphertext": "ABC", "config": _config(), "top_k": 5},
        )
        assert r.status_code == 400

    def test_unknown_bombe_task(self, client):
        assert client.get("/api/analysis/bombe/full/deadbeef").status_code == 404


# ----------------------------------------------------------------------
# 教学效果与可用性调查
# ----------------------------------------------------------------------
def _survey_payload(pre=2, post=4, sus=None, role="学生", overall=4, comment="很好用"):
    items = ["rotor", "ring", "stepping", "path", "keyspace", "attack"]
    return {
        "role": role,
        "pre": {k: pre for k in items},
        "post": {k: post for k in items},
        "sus": sus or [5, 1, 5, 1, 4, 2, 5, 1, 4, 2],
        "overall": overall,
        "comment": comment,
    }


class TestSurveyApi:
    def test_questions(self, client):
        body = client.get("/api/survey/questions").json()
        assert len(body["items"]) == 6
        assert len(body["sus_items"]) == 10
        assert body["scale"]["max"] == 5

    def test_submit_and_summary(self, client):
        r = client.post("/api/survey/responses", json=_survey_payload())
        assert r.status_code == 200

        summary = client.get("/api/survey/summary").json()
        assert summary["n"] == 1
        assert summary["pre_mean"] == 2.0 and summary["post_mean"] == 4.0
        assert summary["gain"] == 2.0
        # SUS：奇数题 (x−1)、偶数题 (5−x)，本题作答合计 36 分 × 2.5 = 90
        assert summary["sus"]["mean"] == 90.0
        assert summary["sus"]["grade"] == "优秀"
        assert summary["by_role"]["学生"]["n"] == 1

    def test_export_markdown(self, client):
        client.post("/api/survey/responses", json=_survey_payload())
        md = client.get("/api/survey/export").json()["markdown"]
        assert "教学效果与可用性调查报告" in md
        assert "系统可用性（SUS）" in md

    def test_list_and_clear(self, client):
        client.post("/api/survey/responses", json=_survey_payload())
        items = client.get("/api/survey/responses").json()["items"]
        assert len(items) == 1 and items[0]["role"] == "学生"
        assert client.delete(f"/api/survey/responses/{items[0]['id']}").status_code == 200
        assert client.get("/api/survey/summary").json()["n"] == 0

    def test_invalid_submissions(self, client):
        bad_scale = _survey_payload()
        bad_scale["post"]["rotor"] = 6
        assert client.post("/api/survey/responses", json=bad_scale).status_code == 400

        missing = _survey_payload()
        missing["pre"] = {"rotor": 3}
        assert client.post("/api/survey/responses", json=missing).status_code == 400

        bad_role = _survey_payload(role="路人")
        assert client.post("/api/survey/responses", json=bad_role).status_code == 400


# ----------------------------------------------------------------------
# 持久化接口
# ----------------------------------------------------------------------
class TestPersistence:
    def test_configs_crud(self, client):
        r = client.post(
            "/api/configs",
            json={
                "name": "每日密钥",
                "rotors": ["I", "II", "III"],
                "positions": ["A", "A", "A"],
                "rings": ["A", "A", "A"],
                "reflector": "B",
                "plugboard": ["AM"],
                "note": "",
            },
        )
        assert r.status_code == 200
        items = client.get("/api/configs").json()["items"]
        assert items and items[0]["name"] == "每日密钥"
        assert client.delete(f"/api/configs/{items[0]['id']}").status_code == 200
        assert client.get("/api/configs").json()["items"] == []

    def test_lab_records(self, client):
        client.post(
            "/api/lab/records",
            json={
                "exp_id": "03",
                "exp_title": "转子步进",
                "params": {"text": "AAAAAA"},
                "result": {"windows": ["AAB"]},
                "conclusion": "每按一次换一张表",
            },
        )
        records = client.get("/api/lab/records").json()["items"]
        assert len(records) == 1 and records[0]["exp_id"] == "03"
        md = client.get("/api/lab/export").json()["markdown"]
        assert "转子步进" in md

    def test_challenge_does_not_leak_answer(self, client):
        challenges = client.get("/api/challenges").json()
        assert len(challenges) == 3
        body = client.post(
            "/api/challenges/c1/verify", json={"answer": "ZZZ", "elapsed_ms": 1000}
        ).json()
        assert body["correct"] is False
        assert body["plaintext"] is None

    def test_stats(self, client):
        client.post("/api/stats/reset")
        body = client.get("/api/stats").json()
        assert body["stats"]["messages_encrypted"] == 0


# ----------------------------------------------------------------------
# 新增模块：实验五反射器开关对照 / 挑战模式 Time Trial
# ----------------------------------------------------------------------
class TestNewModules:
    def test_reflector_compare_switch(self, client):
        body = client.post(
            "/api/teaching/reflector-compare",
            json={"text": "THE WEATHER IS FINE", "plugboard": ""},
        ).json()

        rows = {r["name"]: r for r in body["rows"]}
        assert set(rows) == {"A", "B", "C", "无"}
        # 有反射器：同配置可解回明文，且没有固定点
        for name in ("A", "B", "C"):
            assert rows[name]["self_decrypt"] is True
            assert rows[name]["fixed_points"] == []
            assert rows[name]["recovered"] == body["plaintext"]
        # 关闭反射器：单向，解不回明文
        assert rows["无"]["self_decrypt"] is False
        assert rows["无"]["ciphertext"] != rows["B"]["ciphertext"]
        # 四种配置两两比较，共 6 组
        assert len(body["comparisons"]) == 6
        assert all(c["total"] == len(body["plaintext"]) for c in body["comparisons"])

    def test_reflector_compare_off_may_break_fixed_point_rule(self, client):
        """关闭反射器后「字母不会加密成自身」不再是普遍规律：至少存在一组配置会出现固定点。"""
        found = False
        for pos in ("AAA", "BBB", "XYZ", "QWE", "MNO"):
            body = client.post(
                "/api/teaching/reflector-compare",
                json={
                    "text": "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                    "positions": list(pos),
                },
            ).json()
            off = next(r for r in body["rows"] if r["name"] == "无")
            if off["fixed_points"]:
                found = True
                break
        assert found is True

    def test_reflector_compare_rejects_bad_config(self, client):
        resp = client.post(
            "/api/teaching/reflector-compare",
            json={"text": "ABC", "positions": ["A", "A"]},
        )
        assert resp.status_code == 400

    def test_time_trial_fast_solve(self, client):
        body = client.post(
            "/api/challenges/c1/verify", json={"answer": "XQK", "elapsed_ms": 30000}
        ).json()
        assert body["correct"] is True
        assert body["tier"] == "金"
        assert body["target_ms"] == 120000
        assert "challenge_c1" in body["unlocked"]
        assert "speed_run" in body["unlocked"]
        assert body["best_ms"] == 30000

        prog = {i["id"]: i for i in client.get("/api/challenges/progress").json()["items"]}
        assert prog["c1"]["best_ms"] == 30000
        assert prog["c1"]["best_tier"] == "金"

    def test_time_trial_slow_solve_gets_bronze(self, client):
        body = client.post(
            "/api/challenges/c1/verify", json={"answer": "XQK", "elapsed_ms": 400000}
        ).json()
        assert body["tier"] == "铜"
        assert "speed_run" not in body["unlocked"]

    def test_time_trial_best_keeps_fastest(self, client):
        client.post("/api/challenges/c2/verify", json={"answer": "BNR", "elapsed_ms": 90000})
        client.post("/api/challenges/c2/verify", json={"answer": "BNR", "elapsed_ms": 200000})
        prog = {i["id"]: i for i in client.get("/api/challenges/progress").json()["items"]}
        assert prog["c2"]["best_ms"] == 90000
        assert prog["c2"]["best_tier"] == "金"
