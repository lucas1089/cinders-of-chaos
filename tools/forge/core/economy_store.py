"""The economy simulator (O1153): what a change of loot or prices does to the gold of the server over weeks. Reads only.

Gold in: the game's own models (tools/loot_model.lua, tools/gold_faucets_model.lua, through economy.lua) on two trees, the published
game (a git ref, kept under tools/forge/out/economy) and the files as they are now, with what-ifs on top. Gold out and the crowd are
assumptions of the page. Prices are written in gold, so what a character spends stays the published amount when its income moves;
only the market tax follows the income, and the services follow hunt_gold_config.lua, the curve their prices are sized by."""
from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
from bisect import bisect_right
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent.parent
MAX_LEVEL = 2500
RUNS = {"rift", "run", "map"}  # content a character repeats; events, dailies and what comes on top of a hunt are left out
# name: (least, most, default)
CROWD: Dict[str, Tuple[float, float, float]] = {
    "weeks": (4, 52, 12), "players": (1, 20000, 100), "fresh": (0, 5000, 20), "leave": (0, 80, 10), "hours": (1, 100, 10), "busy": (5, 100, 70),
    "content": (0, 100, 25), "supplies": (0, 95, 25), "services": (0, 95, 35), "trade": (0, 100, 20), "start": (8, MAX_LEVEL, 8)}
MARKS = (40, 100, 300, 500, 650, 800, 1000, 1300, 1600, 2000, 2500)


class EconomyError(ValueError):
    pass


def lin(points: List[Tuple[float, float]], x: float) -> float:
    if x <= points[0][0]:
        return points[0][1]
    for (a, v), (b, w) in zip(points, points[1:]):
        if x <= b:
            return v + (w - v) * (x - a) / (b - a)
    return points[-1][1]


def number(v: Any, what: str, low: float, high: float) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not low <= v <= high:
        raise EconomyError(f"{what}: use um número de {low:g} a {high:g}.")
    return float(v)


class EconomyStore:
    def __init__(self, repo: Path, items: Any, players: Any) -> None:
        self.repo, self.items, self.players = Path(repo), items, players
        self.dir, self.lock = self.repo / "tools" / "forge" / "out" / "economy", threading.Lock()
        self.kept: Dict[str, Dict[str, Any]] = {}

    # ---------------------------------------------------------------- the two trees
    def _git(self, *args: str) -> Optional[bytes]:
        r = subprocess.run(["git", *args], cwd=self.repo, capture_output=True, timeout=120)
        return r.stdout if r.returncode == 0 else None

    def base(self) -> Tuple[str, str]:
        """-> (commit, where from): the published game, else the last commit"""
        for ref, name in (("origin/main", "main"), ("HEAD", "commit")):
            sha = self._git("rev-parse", "--verify", "-q", ref + "^{commit}")
            if sha:
                return sha.decode().strip(), name
        raise EconomyError("Não achei o jogo publicado neste repositório para comparar.")

    def _tree(self, sha: str) -> Path:
        """server/ of a commit, for the models to run in; the last three stay"""
        at = self.dir / sha[:16]
        if not (at / "server").is_dir():
            tar = self._git("archive", sha, "server/data", "server/tools")
            if tar is None:
                raise EconomyError("Não consegui abrir o jogo publicado no Git.")
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = Path(tempfile.mkdtemp(dir=self.dir, prefix="new-"))
            with tarfile.open(fileobj=io.BytesIO(tar)) as t:
                t.extractall(tmp, filter="data")
            tmp.replace(at)
            for old in sorted((p for p in self.dir.iterdir() if re.fullmatch(r"[0-9a-f]{16}", p.name)), key=lambda p: p.stat().st_mtime)[:-3]:
                shutil.rmtree(old, ignore_errors=True)
        return at / "server"

    def facts(self, server: Path, hyp: str = "") -> Dict[str, Any]:
        """the gold and the pace of one tree"""
        tools = str(self.repo / "server" / "tools")
        if tools not in sys.path:
            sys.path.insert(0, tools)
        import loot_bands
        read = lambda rel: (server / rel).read_text(encoding="utf-8")  # noqa: E731
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if not lua:
            raise EconomyError("Instale o luajit para simular a economia.")
        with tempfile.TemporaryDirectory() as d:
            late = Path(d) / "late.lua"
            late.write_text(loot_bands.render(loot_bands.build_late(str(server / "data"), read("data/scripts/chaos/bounty_pool.lua"), read("data/lib/chaos_item_prices_data.lua"))[0], late=True), encoding="utf-8")
            r = subprocess.run([lua, str(HERE / "economy.lua"), str(late)], cwd=server, input=hyp, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            p = subprocess.run([lua, "tools/progression_model.lua", "--curve-json", str(MAX_LEVEL)], cwd=server, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        if r.returncode or p.returncode:
            raise EconomyError("Os modelos do servidor não rodaram: " + (r.stderr or p.stderr).strip().splitlines()[0][:300])
        rows = [q.split("\t") for q in r.stdout.splitlines()]
        of = lambda k: [q[1:] for q in rows if q[0] == k]  # noqa: E731
        pace = {int(k): v for k, v in json.loads(p.stdout.splitlines()[-1])["levels"].items()}
        hours, at = [0.0], 0.0
        for level in range(8, MAX_LEVEL):
            at += pace.get(level, pace[max(q for q in pace if q <= level)]) / 60
            hours.append(at)
        cfg = [(float(a), float(b)) for a, b in of("cfg")]
        return {"hunt": [cfg[0], *((float(a), float(b)) for a, b in of("hunt"))], "cfg": cfg, "hours": hours, "tax": [float(v) for v in of("tax")[0]], "limit": float(of("limit")[0][0]),
                "faucets": [{"group": g, "level": float(lv), "own": float(own), "kills": float(k), "name": name} for g, lv, own, k, _r, name in of("faucet")],
                "monsters": sorted({q[0] for q in of("monster")}), "items": {int(a): int(b) for a, b in of("item")}, "missing": [q for q in of("missing")]}

    @staticmethod
    def runs(f: Dict[str, Any]) -> List[Tuple[float, float, float]]:
        """(level, gold of its own, share of a hunt's kills) an hour of the content characters repeat, the mean of a level"""
        by: Dict[float, List[Dict[str, Any]]] = {}
        for q in f["faucets"]:
            if q["group"] in RUNS and "party" not in q["name"] and "once" not in q["name"] and "bargain" not in q["name"]:
                by.setdefault(q["level"], []).append(q)
        return [(lv, sum(q["own"] for q in qs) / len(qs), sum(q["kills"] for q in qs) / len(qs)) for lv, qs in sorted(by.items())]

    # ---------------------------------------------------------------- the page
    def overview(self) -> Dict[str, Any]:
        now = self.facts(self.repo / "server")
        return {"crowd": {k: list(v) for k, v in CROWD.items()}, "items": sorted(({"id": i, "name": self.items.name_of(i) or str(i), "price": self.items.price_of(i), "monsters": n} for i, n in now["items"].items()), key=lambda q: q["name"].lower()),
                "monsters": now["monsters"], "tax": now["tax"], "measured": self.measured()}

    def measured(self) -> Optional[Dict[str, Any]]:
        """the share of the loot spent on supplies, from the last player data pasted in the tab Jogadores"""
        try:
            d = self.players.newest()
        except (OSError, ValueError):
            return None
        rows = (d or {}).get("economy") or []
        made, spent = (sum(q[3] for q in rows if q[0] == flow and q[1] == source) for flow, source in (("faucet", "loot"), ("sink", "supplies")))
        return {"supplies": round(min(95.0, 100 * spent / made)), "days": d["days"]} if made > 0 else None

    def _hyp(self, rows: Any) -> str:
        out = []
        if not isinstance(rows, list) or len(rows) > 40:
            raise EconomyError("São até 40 hipóteses por vez.")
        for q in rows:
            kind = q.get("kind") if isinstance(q, dict) else None
            if kind in ("price", "chance"):
                if type(q.get("id")) is not int or not self.items.get(q["id"]):
                    raise EconomyError("Escolha um item da lista.")
                name = self.items.name_of(q["id"])
                out.append(f"{kind}\t{q['id']}\t" + (f"{int(number(q.get('to'), name, 0, 2e9))}" if kind == "price" else f"{number(q.get('to'), name, 0, 100):g}"))
            elif kind == "loot":
                name = str(q.get("name") or "")
                if not name or not re.fullmatch(r"[^\t\n\r]{1,60}", name):
                    raise EconomyError("Escolha um monstro da lista.")
                out.append(f"loot\t{name}\t{number(q.get('to'), name, 0, 100):g}")
            elif kind == "all":
                out.append(f"all\t{number(q.get('to'), 'Todo o saque', 0, 100):g}\t")
            elif kind not in ("content", "tax"):
                raise EconomyError("Não conheço esta hipótese.")
        return "\n".join(out) + "\n"

    def run(self, body: Dict[str, Any]) -> Dict[str, Any]:
        given = body.get("crowd") if isinstance(body.get("crowd"), dict) else {}
        say = {"weeks": "Semanas", "players": "Jogadores no começo", "fresh": "Novos por semana", "leave": "Param por semana", "hours": "Horas por semana", "busy": "Tempo em luta", "content": "Fendas e masmorras",
               "supplies": "Poções e runas", "services": "Forja, apostas e serviços", "trade": "Vendido no mercado", "start": "Nível no começo"}
        c = {k: number(given.get(k, dflt), say[k], lo, hi) for k, (lo, hi, dflt) in CROWD.items()}
        if c["supplies"] + c["services"] > 95:
            raise EconomyError("Os gastos passam de 95% do ouro ganho. Diminua um deles.")
        rows = body.get("what") or []
        hyp = self._hyp(rows)
        with self.lock:
            sha, where = self.base()
            if sha not in self.kept:
                self.kept = {sha: self.facts(self._tree(sha))}
            was, now = self.kept[sha], self.facts(self.repo / "server", hyp)
        if any(k == "monster" for k, _v in now["missing"]):
            raise EconomyError("Escolha um monstro da lista.")
        for q in rows:
            if q["kind"] == "content":
                k = number(q.get("to"), "Fendas e masmorras", 0, 100)
                for r in now["faucets"]:
                    r["own"] *= k
            elif q["kind"] == "tax":
                now["tax"][0] = number(q.get("to"), "Imposto do mercado", 0, 90)
        a, b = self.simulate(was, was, c), self.simulate(now, was, c)
        over = lambda f: {q["name"] + f" ({q['level']:g})": q for q in f["faucets"] if (q["own"] / lin(f["cfg"], q["level"]) + q["kills"]) > f["limit"]}  # noqa: E731
        return {"from": where, "sha": sha[:9], "crowd": c, "weeks": [a["weeks"], b["weeks"]], "end": [a["end"], b["end"]],
                "levels": [{"level": lv, "was": round(lin(was["hunt"], lv)), "now": round(lin(now["hunt"], lv)), "curve": round(lin(now["cfg"], lv))} for lv in MARKS],
                "over": sorted(set(over(now)) - set(over(was))), "missing": sorted({self.items.name_of(int(v)) for _k, v in now["missing"]}), "same": self._same(was, now)}

    @staticmethod
    def _same(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
        return all(a[k] == b[k] for k in ("hunt", "cfg", "hours", "tax", "faucets"))

    def simulate(self, f: Dict[str, Any], was: Dict[str, Any], c: Dict[str, float]) -> Dict[str, Any]:
        """week by week: groups of characters that began together, their level from the hours they fought, their purse. `was` has the
        amounts of gold that are spent"""
        runs, old = self.runs(f), self.runs(was)

        def income(g: Dict[str, Any], rs: List[Tuple[float, float, float]], level: float) -> float:
            hunt, share = lin(g["hunt"], level), c["content"] / 100 if rs and level >= rs[0][0] else 0.0
            return hunt * (1 - share) + (share * (lin([(q[0], q[1]) for q in rs], level) + hunt * lin([(q[0], q[2]) for q in rs], level)) if share else 0.0)

        fight, stay = c["hours"] * c["busy"] / 100, 1 - c["leave"] / 100
        tax = c["trade"] / 100 * (f["tax"][0] + f["tax"][1]) / 100
        begin = f["hours"][int(c["start"]) - 8]
        groups = [[c["players"], begin, 0.0]]  # characters, hours fought, purse of one
        weeks, level = [], lambda h: 8 + min(MAX_LEVEL - 8, bisect_right(f["hours"], h) - 1)  # noqa: E731
        for w in range(1, int(c["weeks"]) + 1):
            made = spent = 0.0
            if w > 1:
                for g in groups:
                    g[0] *= stay
                if c["fresh"]:
                    groups.append([c["fresh"], f["hours"][0], 0.0])
            for g in groups:
                steps = 8
                for _ in range(steps):  # a week crosses many levels early on
                    lv = level(g[1])
                    won, usual = income(f, runs, lv) * fight / steps, income(was, old, lv) * fight / steps
                    grown = lin(f["cfg"], lv) / lin(was["cfg"], lv)
                    out = min(g[2] + won, usual * c["supplies"] / 100 + usual * grown * c["services"] / 100 + won * tax)
                    g[1], g[2] = g[1] + fight / steps, g[2] + won - out
                    made, spent = made + g[0] * won, spent + g[0] * out
            n = sum(g[0] for g in groups)
            held = sum(g[0] * g[2] for g in groups)
            weeks.append({"made": round(made), "spent": round(spent), "held": round(held), "each": round(held / n) if n else 0, "crowd": round(n),
                          "level": round(sum(g[0] * level(g[1]) for g in groups) / n) if n else 0,
                          "hours": round(sum(g[0] * g[2] / lin(f["hunt"], level(g[1])) for g in groups) / n, 1) if n else 0})
        return {"weeks": weeks, "end": weeks[-1]}
