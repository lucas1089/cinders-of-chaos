"""The English name of every place of the campaign (O1064): a changed world takes its names along, by the rules of gen_place_names.py."""
from __future__ import annotations

import csv
import importlib.util
import io
from pathlib import Path
from typing import Any, Dict, List, Tuple

TABLE = "server/data/lib/campaign_place_names_en.csv"
LUA = "server/data/lib/chaos_place_names.lua"
HAND = "set in the Forge"


def tool(repo: Path) -> Any:
    spec = importlib.util.spec_from_file_location("forge_gen_place_names", repo / "server" / "tools" / "gen_place_names.py")
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def rows_of(text: str) -> List[Dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def plan(repo: Path, table: str, lua: str, world: Dict[str, Any], given: Dict[str, Any]) -> Tuple[Dict[str, Tuple[str, str]], List[str]]:
    """({file: (old, new)}, what is wrong in plain Portuguese) for the names of `world`; given: {pt-BR name: English name} from the page"""
    t = tool(repo)
    places, rows, out = t.collect(world), [], []
    have = {r["name"]: r for r in rows_of(table)}
    for name in places:
        said = " ".join(str(given.get(name) or "").split())
        old = have.get(name)
        if old and said in ("", old["en"]):
            rows.append(old)
        elif said:
            rows.append({"name": name, "en": said, "why": f"{t.SAME}, {HAND}" if said == name else HAND})
        else:
            out.append(f"{name} está sem nome em inglês.")
    rows.sort(key=lambda r: r["name"].lower())
    seen: Dict[str, str] = {}
    for r in rows:
        if r["en"] in seen:
            out.append(f"{r['name']} e {seen[r['en']]} têm o mesmo nome em inglês, {r['en']}.")
        seen.setdefault(r["en"], r["name"])
        if t.BAD_TEXT.search(r["name"] + r["en"]):
            out.append(f"{r['name']}: um nome de lugar não leva aspas, travessão nem símbolos.")
        inside = next((q["name"] for q in rows if q["name"] != q["en"] and t.holds(r["en"], q["name"])), None)
        if inside:
            out.append(f"{r['name']}: o nome em inglês contém {inside}, que é o nome de outro lugar, e mudaria de novo.")
    if not out:
        out += [f"Nomes em inglês: {p}" for p in t.problems(rows, places)]
    buf = io.StringIO()
    w = csv.DictWriter(buf, ["name", "en", "why"], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return {TABLE: (table, buf.getvalue()), LUA: (lua, t.render(rows))}, out
