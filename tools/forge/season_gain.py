#!/usr/bin/env python3
"""python3 -I tools/forge/season_gain.py facts | gain : what the season powers model of the server says, as JSON (O1090). `facts`: the
elements and spells few builds play; `gain`: a list of powers on the input, the gain of every class with them."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "server" / "tools"))
import season_powers_model as M  # noqa: E402


def facts() -> dict:
    import rotation_sim as R
    import season_balance_report as SB
    counts, unused, el = M.element_counts(), SB.unused_spells(), M.spell_elements()
    spells = {}
    for s in R.load_all()[0]:
        who = [c for c in s["vocations"] if s["name"] in unused.get(c, [])]
        if who:
            spells[s["id"]] = {"id": s["id"], "name": s["name"], "classes": who, "element": el.get(s["name"], "")}
    return {"counts": counts, "low": sorted(M.underplayed_elements(counts), key=lambda e: counts[e]), "spells": sorted(spells.values(), key=lambda s: s["name"])}


def gain(powers: list) -> list:
    rows = M.class_gains([{"kind": p["kind"], "target": p.get("target"), "spells": p.get("spells") or [], "bonus": float(p["bonus"])} for p in powers], M.config()["cap"])
    return [{"class": c, "level": lv, "gain": round(50 * (a + b), 2)} for c, lv, a, b in rows]


if __name__ == "__main__":
    print(json.dumps(facts() if sys.argv[1] == "facts" else gain(json.load(sys.stdin))))
