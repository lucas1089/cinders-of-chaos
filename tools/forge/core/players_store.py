"""Player data in the Forge (O1149): the line of `chaos-ctl.sh forge-data` (server/tools/forge_data.py) pasted by the owner, kept under
tools/forge/out/players, read against the content: places where characters die, hunts nobody visits, bosses nobody beats, spells nobody
casts. Sums only; the line holds no name, account or number of characters."""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

KEEP = 12            # pasted readings kept
BAND = re.compile(r"\((?:level )?(\d{1,4})-(\d{1,4})\)$")
DEADLY = 3.0         # deaths per hunting hour, times the median of the hunts, that names a hunt deadly
FEW_DEATHS = 5       # fewer deaths than this name nothing
LOW_HOURS = 20       # hours played by the class at the level under which an unused spell says nothing yet
WHY = {"none": "Não achei os dados neste texto. Copie de novo no app admin: Painel > Saúde do jogo > Copiar para o Forge.",
       "cut": "O texto veio cortado. Copie de novo a linha inteira, do FORGE1 até o último sinal de dois pontos.", "big": "O texto é grande demais."}


class PlayersError(ValueError):
    pass


def _low(level: str) -> Tuple[int, int]:
    m = re.match(r"(\d+)(?:-(\d+)|\+)?$", level)
    return (int(m.group(1)), int(m.group(2) or 9999)) if m else (0, -1)


class PlayersStore:
    def __init__(self, repo: Path, monsters: Any, spells: Any, vocations: Any, health: Any) -> None:
        self.repo, self.monsters, self.spells, self.vocations, self.health = Path(repo), monsters, spells, vocations, health
        self.dir, self.lock = self.repo / "tools" / "forge" / "out" / "players", threading.Lock()

    def _tool(self, name: str) -> Any:
        p = str(self.repo / "server" / "tools")
        if p not in sys.path:
            sys.path.insert(0, p)
        return __import__(name)

    # ---------------------------------------------------------------- the readings
    def files(self) -> List[Path]:
        return sorted(self.dir.glob("*.json"), reverse=True) if self.dir.is_dir() else []

    def paste(self, text: Any) -> Dict[str, Any]:
        try:
            d = self._tool("forge_data").unpack(str(text or ""))
        except (ValueError, UnicodeDecodeError) as e:
            raise PlayersError(WHY.get(str(e), WHY["cut"]))
        self._check(d)
        with self.lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.dir / "new.tmp"
            tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.dir / f"{int(d['now']):010d}-{int(d['days'])}.json")
            for old in self.files()[KEEP:]:
                old.unlink()
        return self.report()

    @staticmethod
    def _check(d: Dict[str, Any]) -> None:
        """the shape of a reading: the text came through a clipboard, and an older or newer server may have written it"""
        want = {"squares": (int,) * 5, "killers": (str, int), "bosses": (str, int, int, int), "casts": (int, str, int), "played": (str, int, int), "hunts": (str, int, int, int)}
        ok = all(type(d.get(k)) is int and d[k] >= 0 for k in ("days", "now", "cell", "allSquares")) and d["cell"] > 0 and d["now"] < 10 ** 10 and isinstance(d.get("world"), dict)
        for k, kinds in want.items():
            rows = d.get(k)
            ok = ok and isinstance(rows, list) and all(isinstance(r, list) and len(r) >= len(kinds) and all(type(v) is t for v, t in zip(r, kinds)) for r in rows)
        gold = d.get("economy", [])  # O1153: a server from before it sends none
        ok = ok and isinstance(gold, list) and all(isinstance(r, list) and len(r) == 4 and all(type(v) is t for v, t in zip(r, (str, str, str, int))) for r in gold)
        ok = ok and all(len(h) > 4 and (h[4] is None or (isinstance(h[4], list) and len(h[4]) == 3 and all(type(v) is int for v in h[4]))) for h in d["hunts"])
        if not ok:
            raise PlayersError("Os dados não têm o formato que este Forge conhece. Atualize o Forge e o servidor.")

    def forget(self, which: Any) -> Dict[str, Any]:
        with self.lock:
            for p in self.files():
                if p.stem == which:
                    p.unlink()
        return self.report()

    def _load(self, which: Any) -> Tuple[Optional[Dict[str, Any]], str]:
        files = self.files()
        p = next((q for q in files if q.stem == which), files[0] if files else None)
        if p is None:
            return None, ""
        try:
            return json.loads(p.read_text(encoding="utf-8")), p.stem
        except (OSError, ValueError):
            raise PlayersError("Esta leitura está estragada. Apague e cole de novo.")

    # ---------------------------------------------------------------- what they say
    def newest(self) -> Optional[Dict[str, Any]]:
        return self._load(None)[0]

    def report(self, which: Any = None) -> Dict[str, Any]:
        have = [{"id": p.stem, "when": time.strftime("%d/%m/%Y %H:%M", time.localtime(int(p.stem.split("-")[0]))), "days": int(p.stem.split("-")[1])} for p in self.files()]
        d, at = self._load(which)
        if d is None:
            return {"have": have, "at": ""}
        hours = sum(p[2] for p in d["played"]) / 3600
        return {"have": have, "at": at, "days": d["days"], "world": d["world"], "played": round(hours, 1), "cell": d["cell"], "squares": d["squares"], "left": max(0, d["allSquares"] - len(d["squares"])),
                "sent": self._sent(), "places": self._places(d), "hunts": self._hunts(d), "bosses": self._bosses(d), "spells": self._spells(d), "killers": self._killers(d)}

    def _sent(self) -> List[Dict[str, Any]]:
        """the maps sent from the Forge stand somewhere else in the world: what to take off a place of the world to find it on the owner's map"""
        X, out = self._tool("world_extras"), []
        for f in X.folders():
            try:
                with open(Path(f) / f"{Path(f).name}.json", encoding="utf-8") as fh:
                    m = json.load(fh)
                x, y = X.slot_origin(m["slot"])
                out.append({"name": m["name"], "offset": m["offset"][:2], "box": [x, y, x + X.SIDE - 1, y + X.SIDE - 1]})
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return out

    def _near(self, d: Dict[str, Any], x: int, y: int, z: int) -> str:
        best = min(((max(abs(h[4][0] - x), abs(h[4][1] - y)), h[0]) for h in d["hunts"] if h[4] and abs(h[4][2] - z) <= 3), default=(999, ""))
        return best[1] if best[0] <= 60 else ""

    def _places(self, d: Dict[str, Any]) -> List[Dict[str, Any]]:
        c, out = d["cell"], []
        for cx, cy, z, deaths, secs in sorted((s for s in d["squares"] if s[3] >= 2), key=lambda s: -s[3])[:20]:
            x, y = cx * c + c // 2, cy * c + c // 2
            out.append({"x": x, "y": y, "z": z, "deaths": deaths, "hours": round(secs / 3600, 1), "near": self._near(d, x, y, z)})
        return out

    def _levels(self) -> Dict[str, List[int]]:
        h = self.health.hunts()
        return {q["name"]: q["level"] for k in ("today", "campaign") for q in h[k]}

    def _hunts(self, d: Dict[str, Any]) -> List[Dict[str, Any]]:
        level, out = self._levels(), []
        rates = sorted(h[3] * 3600 / h[1] for h in d["hunts"] if h[1] >= 3600)
        mid = rates[len(rates) // 2] if rates else 0
        for name, secs, kills, deaths, at in (h[:5] for h in d["hunts"]):
            band = BAND.search(name)  # the marks of the server carry their levels: "Hunting: A, B (level 480-580)", "Zone (1-5)"
            lv, flag, note = level.get(name) or ([int(band[1]), int(band[2])] if band else None), "", ""
            could = sum(p[2] for p in d["played"] if lv and _low(p[0])[0] <= lv[1] and _low(p[0])[1] >= lv[0]) / 3600
            if not secs:
                flag, note = ("empty", "Ninguém caçou aqui, e houve quem jogasse nesse nível.") if could >= 1 else ("wait", "Ninguém jogou nesse nível ainda.") if lv else ("wait", "Ninguém caçou aqui. O nível desta caçada não está no nome.")
            elif deaths >= FEW_DEATHS and deaths * 3600 / secs > max(DEADLY * mid, 0.5):
                flag, note = "deadly", "Mata muito mais por hora que as outras caçadas."
            out.append({"name": name, "level": lv, "hours": round(secs / 3600, 1), "kills": round(kills * 3600 / secs) if secs else 0, "deaths": deaths, "rate": round(deaths * 3600 / secs, 2) if secs else 0, "flag": flag, "note": note, "at": at})
        return out

    def _bosses(self, d: Dict[str, Any]) -> List[Dict[str, Any]]:
        known = {m["name"].lower(): m for m in self.monsters.list_summary() if m["is_boss"]}
        rows, out = {b[0].lower(): b for b in d["bosses"]}, []
        for key in {*known, *rows}:
            m, b = known.get(key), rows.get(key)
            seen, kills, fallen = b[1:4] if b else (0, 0, 0)
            flag, note = "", ""
            if not seen and not kills and not fallen:
                flag, note = "absent", "Não apareceu nenhuma vez no período."
            elif not kills:
                flag, note = ("wall", "Matou jogadores e ninguém venceu.") if fallen else ("alone", "Apareceu e ninguém venceu.")
            elif kills >= 10 and not fallen:
                flag, note = "soft", "Caiu muitas vezes e nunca matou ninguém."
            out.append({"name": (m or {}).get("name") or b[0], "pt": (m or {}).get("pt_name") or "", "level": (m or {}).get("level") or 0, "look": (m or {}).get("look_type") or 0, "id": (m or {}).get("id") or "", "seen": seen, "kills": kills, "fallen": fallen, "flag": flag, "note": note})
        order = {"wall": 0, "alone": 1, "soft": 2, "": 3, "absent": 4}
        return sorted(out, key=lambda r: (order[r["flag"]], -r["fallen"], -r["seen"], r["name"]))

    def _spells(self, d: Dict[str, Any]) -> List[Dict[str, Any]]:
        voc = {int(v["id"]): v["name"] for v in self.vocations.vocations}
        cast: Dict[str, int] = {}
        for _v, name, n in (c[:3] for c in d["casts"]):
            cast[name.lower()] = cast.get(name.lower(), 0) + n
        out = []
        for s in self.spells.list_spells(page_size=5000)["items"]:
            if s["source"] != "player":
                continue
            who, lv = set(s["vocations"]), int(s["level"] or 0)
            hours = sum(p[2] for p in d["played"] if _low(p[0])[1] >= lv and (not who or voc.get(p[1]) in who)) / 3600
            n = cast.get(s["name"].lower(), 0)
            flag, note = "", ""
            if not n:
                flag, note = ("unused", "Ninguém usou.") if hours >= LOW_HOURS else ("wait", "Quase ninguém da classe jogou nesse nível ainda.")
            out.append({"id": s["id"], "name": s["name"], "level": lv, "group": s["group"], "who": s["vocations"][:3] if len(who) < 21 else [], "casts": n, "rate": round(n / hours, 1) if hours >= 1 else 0, "hours": round(hours), "flag": flag, "note": note})
        return sorted(out, key=lambda r: ({"unused": 0, "": 1, "wait": 2}[r["flag"]], r["rate"], r["level"], r["name"]))

    def _killers(self, d: Dict[str, Any]) -> List[Dict[str, Any]]:
        ids = {m["name"].lower(): m for m in self.monsters.list_summary()}
        words = {"a player": "Outro jogador", "environment": "Fogo, veneno ou queda"}
        out = []
        for name, n in (k[:2] for k in d["killers"][:30]):
            m = ids.get(name.lower()) or {}
            out.append({"name": words.get(name, name), "deaths": n, "id": m.get("id") or "", "level": m.get("level") or 0, "look": m.get("look_type") or 0})
        return out
