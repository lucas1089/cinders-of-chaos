"""The player's journey (O1158): what opens at each level from 1 to 2500, the hours of play up to it by the server's own levelling model, and
the long stretches where nothing new comes. Reads only: journey.lua reads the configs, the campaign's zones come from its world file."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from . import place_names

HERE = Path(__file__).resolve().parent.parent
WORLD, CHAOS, TOP = "server/tools/areaplan/world/examples/campaign_world.json", "server/data/scripts/chaos", 2500
KINDS = {"system": "Sistemas", "story": "História e contos", "hunt": "Caçadas", "content": "Fendas, masmorras e waystones", "boss": "Chefes e provações", "goal": "Metas", "mark": "Marcos de nível", "spell": "Magias da classe"}
COUNT = ("system", "story", "hunt", "content", "boss", "spell")  # what a player feels as new; a goal and a level are only praise
WORLDS = {"campaign": "Campanha", "base": "Mapa antigo"}


class JourneyError(ValueError):
    pass


class JourneyStore:
    def __init__(self, repo: Path) -> None:
        self.repo = Path(repo)

    def _run(self, *cmd: str) -> str:
        last = "Instale o luajit ou o lua5.3 para ler a jornada."
        for lua in ("luajit", "lua5.3"):
            try:
                r = subprocess.run([lua, *cmd], cwd=self.repo / "server", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
            except FileNotFoundError:
                continue
            except subprocess.TimeoutExpired:
                raise JourneyError("A leitura passou de 90 segundos.") from None
            if r.returncode == 0:
                return r.stdout
            last = "Um arquivo do servidor não pôde ser lido: " + (r.stderr.strip().splitlines() or ["sem mensagem"])[-1][:200]
        raise JourneyError(last)

    def hours(self) -> List[float]:
        """hours[L]: hours of play from level 1 to level L; hours[0] is unused"""
        minutes = json.loads(self._run("tools/progression_model.lua", "--curve-json", str(TOP)))["levels"]
        out, total = [0.0, 0.0], 0.0
        for level in range(1, TOP):
            total += float(minutes[str(level)]) / 60
            out.append(round(total, 3))
        return out

    def world_zones(self) -> List[Dict[str, Any]]:
        """the zones of the campaign as its world file has them"""
        p = self.repo / WORLD
        d = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        return [z for land in d.get("campaign", {}).get("continents", []) for act in land.get("acts", []) for z in act.get("zones", [])]

    def _zones(self) -> List[Dict[str, Any]]:
        p = self.repo / WORLD
        if not p.is_file():
            return []
        names, table = {}, self.repo / place_names.TABLE
        if table.is_file():
            names = {r["name"]: r["en"] for r in place_names.rows_of(table.read_text(encoding="utf-8"))}
        out = []
        for land in json.loads(p.read_text(encoding="utf-8")).get("campaign", {}).get("continents", []):
            for act in land.get("acts", []):
                for i, z in enumerate(act.get("zones", [])):
                    lo, hi = z["level"]
                    base = {"level": max(1, lo), "file": "campaign_world", "world": "campaign", "id": z["id"]}
                    if not i:
                        out.append({**base, "kind": "story", "pt": f"Campanha: {act['name']}", "en": f"Campaign: {names.get(act['name'], act['name'])}"})
                    out.append({**base, "kind": "hunt", "to": hi, "pt": z["name"], "en": names.get(z["name"], z["name"])})
                    if z.get("boss"):
                        out.append({**base, "level": max(1, hi), "kind": "boss", "pt": f"{z['boss']}, chefe de {z['name']}", "en": f"{z['boss']}, boss of {names.get(z['name'], z['name'])}"})
        return out

    def read(self) -> Dict[str, Any]:
        names = sorted(p.stem for p in (self.repo / CHAOS).glob("*_config.lua"))
        d = json.loads(self._run(str(HERE / "journey.lua"), str(HERE), ",".join(names)))
        d["events"] = sorted(d["events"] + self._zones(), key=lambda e: (e["level"], e["kind"], e["pt"]))
        return {**d, "hours": self.hours(), "kinds": KINDS, "count": list(COUNT), "worlds": WORLDS}
