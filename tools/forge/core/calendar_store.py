"""The calendar of events (O1087): seasons, invasions and events of the server on one line of time, and which of them fall together. The
hours come from the server's own scripts (calendar.lua); the open betas from the calendar of the site. It only reads."""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .config import ForgeConfig

TZ = dt.timezone(dt.timedelta(hours=-3))
SITE = "website/overlay/plugins/chaos/calendar/calendar_data.json"
DAY = 86400
GAP = 3600  # events start at least an hour apart (owner 2026-12-23)
# kind: name, group (long: a stretch of days; hour: people have to be there; small: short and often), the config that sets it
KINDS: Dict[str, Tuple[str, str, str]] = {
    "season": ("Temporada", "long", "season_config.lua"), "pvp": ("Temporada de PvP", "long", "battleground_config.lua"), "tower": ("Temporada da Torre", "long", "chaos_constants.lua"),
    "beta": ("Beta aberto", "long", ""), "carnaval": ("Carnaval das Brasas", "long", "carnaval_config.lua"), "easter": ("Páscoa das Brasas", "long", "easter_event_config.lua"),
    "harvest": ("Colheita Sombria", "long", "harvest_event_config.lua"), "xmas": ("Natal de Cinderhold", "long", "xmas_event_config.lua"), "anniversary": ("Aniversário de Cinders", "long", "aniversario_config.lua"),
    "launch": ("Lançamento", "mark", "launch_config.lua"), "wipe": ("Limpeza do beta", "mark", "launch_config.lua"), "founderEnd": ("Fim do Pacote Fundador", "mark", "launch_config.lua"),
    "weekend": ("Ritual do fim de semana", "days", "weekend_config.lua"), "day": ("Dia especial", "days", "chaos_constants.lua"),
    "siege": ("Cerco de guildas", "hour", "siege_config.lua"), "invasion": ("Invasão marcada", "hour", "invasion_config.lua"), "surprise": ("Invasão surpresa", "hour", "invasion_config.lua"), "worldboss": ("Chefe mundial", "hour", "chaos_constants.lua"),
    "highlight": ("Chefe do sábado", "hour", "weekend_config.lua"), "birthdayboss": ("Chefe do aniversário", "hour", "aniversario_config.lua"), "parade": ("Desfile do Carnaval", "hour", "carnaval_config.lua"), "egg": ("Ovo Ancestral", "hour", "easter_event_config.lua"),
    "mini": ("Mini-evento", "small", "minievents_config.lua"),
}
FESTIVE = {"carnaval", "easter", "harvest", "xmas", "anniversary"}
NAMES = {"Blood Moon": "Lua de Sangue", "Chaos Rift": "Fenda do Caos", "Loot Frenzy": "Frenesi de Saque", "Tower Ascension": "Ascensão da Torre", "Ritual of Growth": "Ritual do Crescimento", "Ritual of Plenty": "Ritual da Fartura",
         "Ritual of Training": "Ritual do Treino", "Ritual of Rifts": "Ritual das Fendas", "Ember Rush": "Corrida das Brasas", "Champion Hunt": "Caça aos campeões", "Gathering Race": "Corrida da coleta", "Arena Free-for-all": "Arena livre", "Profession Surge": "Surto de profissões", "Soot Swarm": "Enxame de fuligem", "Safe Ground": "Chão seguro", "Fire Rain": "Chuva de fogo"}
WEEK = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
LAUNCH = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")


class CalendarError(ValueError):
    pass


def when(t: int) -> dt.datetime:
    return dt.datetime.fromtimestamp(t, TZ)


class CalendarStore:
    def __init__(self, cfg: ForgeConfig) -> None:
        self.repo = cfg.resolved_repo_dir()

    def rows(self, a: int, b: int, launch: str) -> Dict[str, Any]:
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if not lua:
            raise CalendarError("Falta o luajit ou o lua5.3 para ler os horários do servidor.")
        run = subprocess.run([lua, str(Path(__file__).resolve().parent.parent / "calendar.lua"), str(a), str(b), launch or "-"], cwd=self.repo / "server", capture_output=True, text=True, encoding="utf-8", timeout=60)
        if run.returncode:
            raise CalendarError(run.stderr.strip()[-300:])
        out: Dict[str, Any] = {"rows": [], "off": [], "launch": ""}
        for line in run.stdout.split("\n"):
            q = line.split("\t")
            if q[0] == "off":
                out["off"].append(q[1])
            elif len(q) == 2 and q[0] == "launch":
                out["launch"] = q[1]
            elif len(q) == 7:
                out["rows"].append({"kind": q[0], "start": int(q[1]), "end": int(q[2]), "name": self.name(q[0], q[3]), "xp": float(q[5]), "loot": float(q[6])})
        site = json.loads((self.repo / SITE).read_text(encoding="utf-8")) if (self.repo / SITE).is_file() else {}
        for e in site.get("events") or []:
            if e.get("kind") == "beta" and e.get("start"):
                s = int(dt.datetime.fromisoformat(e["start"]).timestamp())
                f = int(dt.datetime.fromisoformat(e.get("end") or e["start"]).timestamp())
                if s < b and f > a:
                    out["rows"].append({"kind": "beta", "start": s, "end": f, "name": e["title"]["pt-BR"], "xp": 0.0, "loot": 0.0})
        out["rows"].sort(key=lambda r: (r["start"], r["kind"], r["end"]))
        return out

    @staticmethod
    def name(kind: str, given: str) -> str:
        if kind in ("pvp", "tower"):
            return f"{KINDS[kind][0]} {given}"
        if kind == "anniversary":
            return f"{KINDS[kind][0]}, ano {given}"
        return NAMES.get(given, given) if kind in ("day", "weekend", "mini", "season") and given else KINDS[kind][0]

    # ---------------------------------------------------------------- what falls together
    @staticmethod
    def together(rows: List[Dict[str, Any]], a: int, b: int) -> List[Dict[str, Any]]:
        """pairs of the same two kinds make one line: how often, when, the first time. level 2: people have to choose; 1: worth a look"""
        kept = [r for r in rows if r["start"] < b and (r["end"] > a or r["start"] >= a)]
        moments = [r for r in kept if KINDS[r["kind"]][1] in ("hour", "small")]
        pairs: Dict[Tuple[str, str], List[Tuple[int, int]]] = {}
        live: List[Dict[str, Any]] = []
        for r in moments:  # sorted by start
            live = [q for q in live if max(q["end"], q["start"] + GAP) > r["start"]]
            for q in live:
                if KINDS[q["kind"]][1] == KINDS[r["kind"]][1] == "small":
                    continue
                k = tuple(sorted((q["kind"], r["kind"])))
                pairs.setdefault(k, []).append((r["start"], max(0, min(q["end"], r["end"]) - r["start"])))  # type: ignore[arg-type]
            live.append(r)
        out = []
        for (x, y), hits in pairs.items():
            small = "small" in (KINDS[x][1], KINDS[y][1])
            out.append({"level": 1 if small else 2, "kinds": [x, y], "text": f"{KINDS[x][0]} e {KINDS[y][0].lower()}", "count": len(hits), "first": hits[0][0], "minutes": max(h[1] for h in hits) // 60, "when": CalendarStore.habit([h[0] for h in hits])})
        long = [r for r in kept if KINDS[r["kind"]][1] == "long"]
        fests = [r for r in long if r["kind"] in FESTIVE]
        for i, r in enumerate(fests):
            for q in fests[i + 1:]:
                if q["start"] < r["end"] and r["start"] < q["end"]:
                    out.append({"level": 2, "kinds": [r["kind"], q["kind"]], "text": f"{r['name']} e {q['name']}", "count": 1, "first": max(r["start"], q["start"]), "minutes": 0, "when": CalendarStore.span(max(r["start"], q["start"]), min(r["end"], q["end"]))})
        marks = [(r["start"], r["kind"], r["name"]) for r in kept if KINDS[r["kind"]][1] == "mark"]
        marks += [(r["end"], r["kind"], f"Fim: {r['name']}") for r in long if r["kind"] in ("season", "beta")]
        for t, kind, name in marks:
            for r in fests:
                if r["start"] < t < r["end"]:
                    out.append({"level": 2 if kind == "wipe" else 1, "kinds": [kind, r["kind"]], "text": f"{name} no meio de {r['name']}", "count": 1, "first": t, "minutes": 0, "when": when(t).strftime("%d/%m às %H:%M")})
        return sorted(out, key=lambda c: (-c["level"], -c["count"], c["first"]))

    @staticmethod
    def habit(starts: List[int]) -> str:
        """'todo sábado às 20:00' when a hit keeps its weekday and hour, else how it is spread"""
        t = [when(s) for s in starts]
        hours, days = {q.strftime("%H:%M") for q in t}, {q.weekday() for q in t}
        if len(t) == 1:
            return t[0].strftime("%d/%m às %H:%M")
        if len(hours) == 1:
            at = f"às {t[0].strftime('%H:%M')}"
            return f"{WEEK[t[0].weekday()]} {at}" if len(days) == 1 else f"sempre {at}"
        return f"em {len({q.date() for q in t})} dias diferentes"

    @staticmethod
    def span(a: int, b: int) -> str:
        return f"{when(a).strftime('%d/%m')} a {when(b - 1).strftime('%d/%m')}"

    @staticmethod
    def boosts(rows: List[Dict[str, Any]], a: int, b: int) -> List[Dict[str, Any]]:
        """the stretches where bonuses of two or more events multiply, by the set of events, the strongest first"""
        out: List[Dict[str, Any]] = []
        for key, word in (("xp", "experiência"), ("loot", "saque")):
            have = [r for r in rows if r[key] > 1]
            cuts = sorted({max(a, min(b, t)) for r in have for t in (r["start"], r["end"])})
            sets: Dict[Tuple[str, ...], Dict[str, Any]] = {}
            for s, e in zip(cuts, cuts[1:]):
                on = [r for r in have if r["start"] <= s and r["end"] >= e]
                if len(on) > 1:
                    total = 1.0
                    for r in on:
                        total *= r[key]
                    q = sets.setdefault(tuple(sorted(r["name"] for r in on)), {"what": word, "names": [r["name"] for r in on], "total": round(total, 2), "first": s, "days": 0.0})
                    q["days"] += (e - s) / DAY
            out += sets.values()
        return sorted(({**q, "days": round(q["days"], 1)} for q in out), key=lambda q: (-q["total"], q["first"]))

    def view(self, year: int, launch: str) -> Dict[str, Any]:
        launch = (launch or "").strip().replace("T", " ")
        if not 2024 <= year <= 2099:
            raise CalendarError("O ano vai de 2024 a 2099.")
        if launch:
            try:
                dt.datetime.strptime(launch if LAUNCH.fullmatch(launch) else "", "%Y-%m-%d %H:%M")
            except ValueError:
                raise CalendarError("Escreva a data do lançamento com dia e hora.") from None
        a, b = (int(dt.datetime(y, 1, 1, tzinfo=TZ).timestamp()) for y in (year, year + 1))
        got = self.rows(a, b, launch)
        return {"year": year, "from": a, "to": b, "now": int(dt.datetime.now(TZ).timestamp()), "launch": got["launch"], "tried": bool(launch), "off": [KINDS[k][0] for k in got["off"]],
                "kinds": {k: {"name": n, "group": g, "file": f} for k, (n, g, f) in KINDS.items()}, "rows": [[r["kind"], r["start"], r["end"], r["name"]] for r in got["rows"]], "together": self.together(got["rows"], a, b), "boosts": self.boosts(got["rows"], a, b)}
