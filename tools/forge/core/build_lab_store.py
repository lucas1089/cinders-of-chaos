"""The build lab (O1155): two characters side by side on the server's balance models (tools/forge/build_lab.py). Reads only."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import lua_tree
from .items_store import _attrs_map, _parse_level_from_desc

HERE = Path(__file__).resolve().parent.parent
REL = "server/data/scripts/chaos/boss_mechanics_config.lua"
SLOTS = ("weapon", "shield", "helmet", "armor", "legs", "boots", "amulet", "ring")
WORN = {"head": "helmet", "body": "armor", "legs": "legs", "feet": "boots", "necklace": "amulet", "ring": "ring"}
KIND = {"sword": "melee", "axe": "melee", "club": "melee", "distance": "distance", "wand": "caster"}
LINES = {"Warrior": ("Juggernaut", "Berserker"), "Ranger": ("Deadeye", "Beastmaster"), "Mystic": ("Elementalist", "Illusionist"), "Thief": ("Ninja", "Samurai"),
         "Necromancer": ("Lich", "Bone Lord"), "Monk": ("Shadowfist", "Iron Sage"), "Templar": ("Inquisitor", "Sentinel")}
ONLY = re.compile(r"\b([A-Z]\w+?)s only\b")  # the words at the end of a unique's text


class BuildLabError(ValueError):
    pass


def line_of(cls: str) -> str:
    return next((k for k, v in LINES.items() if cls == k or cls in v), "")


class BuildLabStore:
    def __init__(self, repo: Path, items: Any, monsters: Any, classes: List[str]) -> None:
        self.repo, self.items, self.monsters, self.classes = Path(repo), items, monsters, classes

    def _ask(self, mode: str, body: Dict[str, Any]) -> Dict[str, Any]:
        try:
            r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "build_lab.py"), mode], cwd=self.repo, input=json.dumps(body), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        except subprocess.TimeoutExpired:
            raise BuildLabError("As contas demoraram demais. Tente de novo.")
        if r.returncode:
            raise BuildLabError("Os modelos do servidor não rodaram: " + ((r.stderr.strip().splitlines() or ["sem mensagem"])[-1])[:300])
        return json.loads(r.stdout)

    def _who(self, body: Any) -> Dict[str, Any]:
        cls, level = (body.get("class"), body.get("level")) if isinstance(body, dict) else (None, None)
        if cls not in self.classes:
            raise BuildLabError("Escolha uma classe da lista.")
        if type(level) is not int or not 8 <= level <= 2500:
            raise BuildLabError("O nível vai de 8 a 2500.")
        return {"class": cls, "level": level}

    # ---------------------------------------------------------------- gear and bosses
    @staticmethod
    def slot(a: Dict[str, str]) -> Optional[str]:
        w = a.get("weaponType")
        if w == "shield":
            only = ONLY.search(a.get("description", ""))
            return "weapon" if a.get("skillFist") or only and only.group(1) == "Monk" else "shield"
        return "weapon" if w in KIND else WORN.get(a.get("slotType", ""))

    def gear(self) -> List[Dict[str, Any]]:
        out = []
        for i, e in self.items.uniques.items():
            a = _attrs_map(e.get("attributes") or [])
            slot = self.slot(a)
            if slot:
                kind = ("fist" if a["weaponType"] == "shield" else KIND[a["weaponType"]]) if slot == "weapon" else ""
                only = ONLY.search(a.get("description", ""))
                lines = [x.strip() for x in a.get("equipLines", "").split(",") if x.strip()] or ([only.group(1)] if only and only.group(1) in LINES else [])
                out.append({"id": i, "name": e.get("name") or str(i), "slot": slot, "kind": kind, "lines": lines, "level": int(a.get("equipLevel") or 0) or _parse_level_from_desc(a.get("description", ""))})
        return sorted(out, key=lambda q: (q["level"], q["name"]))

    def bosses(self) -> List[Dict[str, Any]]:
        """the fights with a reference: its health, its healing and the character it was sized for"""
        text = (self.repo / REL).read_text(encoding="utf-8")
        levels = {m["name"].lower(): (m["name"], int(m["level"] or 0)) for m in self.monsters.list_summary()}
        out = []
        profiles = next((n for n in lua_tree.parse(text).walk() if n.key == "profiles" and n.kind == "table"), None)
        for n in profiles.items if profiles else []:
            p = lua_tree.plain(n, text)
            r = p.get("ref")
            if n.key not in levels:  # a template (the rift guardian): its numbers follow the tier
                continue
            name, level = levels[n.key]
            level = (p.get("fair") or {}).get("refLevel") or level
            if isinstance(r, dict) and level and r.get("health") and r.get("dps"):
                out.append({"key": n.key, "name": name, "level": level, "health": r["health"], "heal": r.get("heal") or 0, "dps": r["dps"], "uptime": r.get("uptime") or 0.8,
                            "players": r.get("players") or 1, "limit": r.get("limit") or 0})
        return sorted(out, key=lambda q: (q["level"], q["name"]))

    # ---------------------------------------------------------------- the page
    def overview(self) -> Dict[str, Any]:
        return {"classes": [{"name": c, "line": line_of(c)} for c in self.classes], "slots": list(SLOTS), "gear": self.gear(), "bosses": self.bosses()}

    def options(self, body: Any) -> Dict[str, Any]:
        return self._ask("open", self._who(body))

    def best(self, body: Any) -> Dict[str, Any]:
        return self._ask("best", self._who(body))

    def run(self, body: Any) -> Dict[str, Any]:
        builds = body.get("builds") if isinstance(body, dict) else None
        if not isinstance(builds, list) or not 1 <= len(builds) <= 2:
            raise BuildLabError("Envie uma ou duas builds.")
        out = []
        for b in builds:
            q = self._who(b)
            words = lambda k, n: [str(x)[:60] for x in (b.get(k) or [])[:n]] if isinstance(b.get(k) or [], list) else []  # noqa: E731,B023
            gear = b.get("gear") if isinstance(b.get("gear"), dict) else {}
            worn = {}
            for slot, i in gear.items():
                if i in (None, "", 0):
                    continue
                e = self.items.uniques.get(i) if type(i) is int else None
                a = _attrs_map(e.get("attributes") or []) if e else {}
                if slot not in SLOTS or not e or self.slot(a) != slot:
                    raise BuildLabError("Esse item não serve nesse lugar.")
                worn[slot] = a
            cards = b.get("cards") if isinstance(b.get("cards"), dict) else {}
            q.update(tree=str(b.get("tree") or ""), rotation=str(b.get("rotation") or ""), spells=words("spells", 5), keystones=words("keystones", 3), jewels=words("jewels", 3),
                     cards={str(k)[:60]: str(v)[:20] for k, v in list(cards.items())[:5] if v}, gear=worn)
            out.append(q)
        return self._ask("run", {"builds": out, "bosses": {q["key"]: q for q in self.bosses()}})
