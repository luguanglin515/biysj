"""生成论文 6.5 节 Bombe 实验数据（固定输入，可复现）。

运行：cd docs/thesis/data && python run_bombe_exp.py
"""

import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))

from app.core.bombe import bombe_search, build_menu  # noqa: E402
from app.core.machine import Enigma, parse_plugboard  # noqa: E402

PLAIN = "THEWEATHERREPORTFORTHENORTHSECTORISATTACKATDAWNANDENEMYFORCESAREMOVING"
ROTORS = ("I", "II", "III")
POSITIONS = ("X", "Q", "K")
RINGS = ("A", "A", "A")
REFLECTOR = "B"
PLUG = "AM FI NV PS TU WZ"
CRIB = "ATTACKATDAWN"


def cipher_text() -> str:
    m = Enigma(ROTORS, POSITIONS, RINGS, REFLECTOR, parse_plugboard(PLUG))
    return m.process(PLAIN)[0]


def main() -> None:
    cipher = cipher_text()
    offset = PLAIN.index(CRIB)
    out = {
        "plain_len": len(PLAIN),
        "cipher_len": len(cipher),
        "cipher": cipher,
        "crib": CRIB,
        "crib_offset": offset,
    }
    menu = build_menu(cipher, CRIB, offset)
    out["menu"] = {
        "length": menu["length"],
        "edges": len(menu["edges"]),
        "clashes": menu["clashes"],
        "viable": menu["viable"],
        "components": ["".join(c) for c in menu["components"]],
    }

    rows = []
    for name, crib, off in (
        ("12 字母", CRIB, offset),
        ("8 字母", CRIB[:8], offset),
        ("5 字母", CRIB[:5], offset),
    ):
        t0 = time.perf_counter()
        res = bombe_search(
            cipher, crib, ROTORS, RINGS, REFLECTOR, offset=off, max_candidates=20
        )
        dt = time.perf_counter() - t0
        top = res["candidates"][0] if res["candidates"] else {}
        rows.append(
            {
                "crib": name,
                "crib_text": crib,
                "scanned": res["scanned"],
                "contradictions": res["contradictions"],
                "eliminated_pct": round(
                    100.0 * res["contradictions"] / max(res["scanned"], 1), 1
                ),
                "candidate_count": res["candidate_count"],
                "top_positions": top.get("positions"),
                "top_plug_pairs": top.get("plug_pairs", [])[:8],
                "top_is_truth": top.get("positions") == "".join(POSITIONS),
                "elapsed_s": round(dt, 2),
            }
        )
    out["sweeps"] = rows

    # 四转子：验证 12 段信号路径与希腊转子不步进
    m4 = Enigma(
        ("Beta", "I", "II", "III"), ("A", "A", "A", "A"), ("A", "A", "A", "A"),
        "B-Thin", {},
    )
    key, trace = m4.process("AAAAA", trace=True)
    out["m4"] = {
        "rotors": ["Beta", "I", "II", "III"],
        "reflector": "B-Thin",
        "plain": "AAAAA",
        "cipher": key,
        "trace_steps": len(trace[0]["path"]),
        "trace_layers": [s["module"] for s in trace[0]["path"]],
    }

    with open(os.path.join(os.path.dirname(__file__), "bombe.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
