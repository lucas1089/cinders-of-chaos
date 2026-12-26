"""Robots play a piece of map or a fight before it is published (O1148).

The test server of play_store.py runs; server/tools/loadtest.py logs in the characters "Loadbot ..." of the copy's own database, and
playtest/forge_bots.lua plays them with the numbers of the typical character of their class (bot_numbers.py). What comes back is
turned into a report with places of the open map. Nothing of the repository changes.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import FORGE_DIR
from .jobs import JobManager, JobRecord
from .otbm_edit import OtbmDoc
from .play_store import SLOT, PlayError, PlayStore

SECONDS = (60, 120, 300, 600, 1200)
MAX_BOTS = 5
FLOOR = 407
ARENA = 16  # squares from the middle to the edge
DEFAULT = ["Warrior", "Mystic", "Ranger", "Thief", "Monk"]


def arena(to: Tuple[int, int]) -> Tuple[bytes, Dict[str, Dict[str, int]]]:
    """(otbm, places): a round floor for the fight and a small one out of its sight for the fallen"""
    doc = OtbmDoc(width=65535, height=65535, name="forge_area")
    cx, cy = to[0] + ARENA, to[1] + ARENA
    for dy in range(-ARENA, ARENA + 1):
        for dx in range(-ARENA, ARENA + 1):
            if dx * dx + dy * dy <= ARENA * ARENA + ARENA:
                doc.set((cx + dx, cy + dy, 7), [0, 0, [FLOOR]])
    ax = cx + ARENA + 20
    for dy in range(-1, 2):
        for dx in range(-1, 2):
            doc.set((ax + dx, cy + dy, 7), [0, 0, [FLOOR]])
    return doc.to_bytes(), {"boss": {"x": cx, "y": cy, "z": 7}, "entry": {"x": cx, "y": cy + 7, "z": 7}, "away": {"x": ax, "y": cy, "z": 7}}


def clock(secs: float) -> str:
    secs = int(round(secs))
    return f"{secs} s" if secs < 60 else f"{secs // 60} min {secs % 60:02d} s" if secs % 60 else f"{secs // 60} min"


def big(n: float) -> str:
    return f"{int(round(n)):,}".replace(",", ".")


def _places(rows: List[Dict[str, Any]], near: int = 6) -> List[Dict[str, Any]]:
    """rows close to each other become one, the first one's place"""
    out: List[Dict[str, Any]] = []
    for r in rows:
        hit = next((q for q in out if q["z"] == r["z"] and abs(q["x"] - r["x"]) <= near and abs(q["y"] - r["y"]) <= near), None)
        if hit:
            hit["count"] += 1
        else:
            out.append({**r, "count": 1})
    return sorted(out, key=lambda q: -q["count"])


def verdict_map(st: Dict[str, Any], bots: List[Dict[str, Any]], level: int, xph: int) -> List[Dict[str, Any]]:
    """what the run says, worst first: {level: bad | warn | ok, text, pos?}"""
    out: List[Dict[str, Any]] = []
    rep, secs = st.get("report") or {}, max(1, st["secs"])
    add = lambda how, text, pos=None: out.append({"level": how, "text": text, **({"pos": [pos["x"], pos["y"], pos["z"]]} if pos else {})})  # noqa: E731
    far = st.get("far") or []
    for name in sorted({f["name"] for f in far if f["how"] == "bad"}):
        add("bad", f"O servidor não conhece o monstro {name}.", next(f for f in far if f["name"] == name))
    for f in _places([f for f in far if f["how"] == "never"])[:12]:
        add("bad", f"Nenhum robô conseguiu chegar em {f['name']}{' e mais ' + str(f['count'] - 1) + ' por perto' if f['count'] > 1 else ''}. Não há caminho a pé.", f)
    late = [f for f in far if f["how"] == "late"]
    if late:
        add("warn", f"O tempo acabou antes de os robôs verem {len(late)} monstro(s). Dê mais tempo ao teste.", late[0])
    for s in (rep.get("stuck") or [])[:8]:
        add("warn", f"Os robôs travaram aqui {s['n']} vezes: {s.get('why') or 'o passo foi recusado'}.", s)
    deaths = rep.get("deaths") or []
    for d in _places(deaths)[:6]:
        add("warn", f"{d['count']} morte(s) por perto daqui. A primeira foi para {d['by']}.", d)
    hours = secs / 3600.0
    per = sum(b["exp"] for b in st["bots"]) / max(1, len(bots)) / hours
    share = per / xph if xph else 0
    if secs >= 60:
        text = f"Experiência: {big(per)} por hora por robô. O normal do nível {level} é {big(xph)}, então aqui rende {round(share * 100)}%."
        add("warn" if share < 0.5 or share > 1.6 else "ok", text)
        rate = len(deaths) / len(bots) / hours
        add("warn" if rate > 6 and len(deaths) > 1 else "ok", f"Mortes: {len(deaths)} em {clock(secs)}, cerca de {round(rate)} por hora por robô.")
        fight = sum(b["fight"] for b in st["bots"]) / max(1, len(bots)) / secs
        add("warn" if fight < 0.25 else "ok", f"Tempo lutando: {round(fight * 100)}%. O resto foi andando." if fight >= 0.25 else
            f"Tempo lutando: só {round(fight * 100)}%. Os monstros estão longe uns dos outros ou são poucos.")
    out += verdict_things(st, level)
    r = st.get("reach") or {}
    if r.get("cells"):
        add("ok", f"Mapa visto: {round(100 * r['visited'] / r['cells'])}% do que dá para alcançar a pé, {big(r['squares'])} tiles.")
    order = {"bad": 0, "warn": 1, "ok": 2}
    return sorted(out, key=lambda q: order[q["level"]])


WHAT = {"lever": "Alavanca", "wall": "Parede", "chest": "Baú", "door": "Porta", "passage": "Passagem", "trap": "Armadilha", "ambush": "Emboscada", "npc": "NPC"}


def verdict_things(st: Dict[str, Any], level: int) -> List[Dict[str, Any]]:
    """the mechanisms and the NPCs of the piece: each fault with its place, then one line with the count (O1166)"""
    out: List[Dict[str, Any]] = [{"level": "warn", "text": "Não testado. " + q["text"], "pos": q["pos"]} for q in st.get("left_out") or []]
    rows = st.get("mechs") or []

    def add(how: str, text: str, r: Dict[str, Any]) -> None:
        out.append({"level": how, "text": text, "pos": [r["x"], r["y"], r["z"]]})

    fine = {"npc": 0, "mech": 0}
    for r in rows:
        name, why = r["name"] if r["k"] == "npc" else f"{WHAT[r['k']]} {r['n']}", r.get("why") or {}
        before = len(out)
        if r["k"] == "npc" and r.get("bad"):
            add("bad", f"O servidor não conhece o NPC {name}, ou ele não coube no lugar.", r)
        elif r["k"] == "npc" and r.get("silent"):
            add("bad", f"{name} não respondeu ao oi.", r)
        elif r["k"] == "wall" and r.get("opened") and not r.get("passed"):
            add("warn", f"{name}: abriu {r['opened']} vez(es) e nenhum robô passou antes de ela fechar. Ela fica aberta {clock(r.get('secs') or 0)}.", r)
        elif r["k"] == "ambush" and r.get("done") and not r.get("made"):
            add("bad", f"{name}: um robô pisou e nenhum monstro apareceu.", r)
        elif not r.get("done"):
            if why.get("what") == "needLevel":
                add("warn", f"{name}: só abre no nível {why['a']}, e os robôs são do nível {level}.", r)
            elif why.get("what") == "needChest":
                add("bad", f"{name}: continuou trancada, porque nenhum robô abriu o baú dela.", r)
            elif r["k"] == "wall":
                add("bad", f"{name}: não abriu durante o teste.", r)
            elif r.get("near"):
                add("warn", f"{name}: dá para chegar, mas não deu tempo de testar. Dê mais tempo ao teste.", r)
            else:
                add("bad", f"{name}: nenhum robô conseguiu chegar.", r)
        if r.get("given"):
            add("warn", f"{name}: o item que a abre não está em nenhum baú daqui. O robô recebeu um para testar.", r)
        fine["npc" if r["k"] == "npc" else "mech"] += len(out) == before or bool(r.get("given") and r.get("done"))
    npcs = sum(r["k"] == "npc" for r in rows)
    if len(rows) > npcs:
        out.append({"level": "ok", "text": f"Mecanismos: {fine['mech']} de {len(rows) - npcs} funcionaram."})
    if npcs:
        out.append({"level": "ok", "text": f"NPCs: {fine['npc']} de {npcs} responderam."})
    return out


def verdict_fight(st: Dict[str, Any], bots: List[Dict[str, Any]], name: str, count: int) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    add = lambda how, text: out.append({"level": how, "text": text})  # noqa: E731
    secs, health = max(1, st["secs"]), st.get("bossHealth") or 0
    who = f"{count} x {name}" if count > 1 else name
    fallen = len((st.get("report") or {}).get("deaths") or [])
    if st["over"] == "won":
        add("ok", f"Os robôs venceram {who} em {clock(secs)}.")
    elif st["over"] == "lost":
        add("bad", f"{who} matou todos os robôs em {clock(secs)}, com {round((st.get('left') or 0) * 100)}% da vida.")
    else:
        add("warn", f"O tempo acabou com {who} em {round((st.get('left') or 0) * 100)}% da vida.")
    dps = sum(b["dps1"] for b in bots)
    if health and dps:
        add("ok", f"Vida: {big(health)}. Batendo sem parar, este grupo levaria {clock(health / dps)}.")
    by: Dict[str, int] = {}
    for d in (st.get("report") or {}).get("deaths") or []:
        by[d["by"]] = by.get(d["by"], 0) + 1
    if fallen:
        add("warn", f"Caíram {fallen} de {len(bots)}: " + ", ".join(f"{n} para {k}" for k, n in sorted(by.items(), key=lambda q: -q[1])) + ".")
    low = min((b["low"] for b in st["bots"]), default=100)
    if not fallen:
        add("ok" if low < 90 else "warn", f"Ninguém caiu. A menor vida foi {low}%." + (" A luta quase não machuca." if low >= 90 else ""))
    t = st.get("tally") or {}
    if t.get("exposed"):
        add("ok", f"Avisos no chão: {t['fired']}. Os robôs levaram {t['taken']} de {t['exposed']} golpes marcados.")
    if st.get("phases"):
        add("ok", "Fases: " + ", ".join(f"{p['phase']} aos {clock(p['at'])}" for p in st["phases"]) + ".")
    order = {"bad": 0, "warn": 1, "ok": 2}
    return sorted(out, key=lambda q: order[q["level"]])


class BotsStore:
    def __init__(self, play: PlayStore, jobs: JobManager) -> None:
        self.play, self.jobs = play, jobs
        self.last_file = FORGE_DIR / "out" / "bots" / "last.json"
        self.proc: Optional[subprocess.Popen] = None
        self._lt: Any = None
        self.hear_file, self.heard_at = play.root / "logs" / "robots.heard", 0

    # ------------------------------------------------------------ the characters
    def _loadtest(self) -> Any:
        if self._lt is None:
            spec = importlib.util.spec_from_file_location("forge_loadtest", self.play.repo / "server" / "tools" / "loadtest.py")
            self._lt = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
            spec.loader.exec_module(self._lt)  # type: ignore[union-attr]
        return self._lt

    def classes(self) -> List[str]:
        text = (self.play.repo / "server" / "tools" / "class_dps_model.py").read_text(encoding="utf-8")
        table = text[text.index("\nKEY = {"):]
        return list(ast.literal_eval(table[table.index("{"):table.index("}") + 1]))

    def numbers(self, level: int, names: List[str]) -> Dict[str, Any]:
        r = subprocess.run([sys.executable, "-I", str(FORGE_DIR / "bot_numbers.py"), str(level)] + sorted(set(names)), capture_output=True, timeout=120)
        if r.returncode:
            raise PlayError("Os modelos de equilíbrio não deram os números dos robôs: " + (r.stderr.decode("utf-8", "replace").strip().splitlines() or ["?"])[-1])
        return json.loads(r.stdout.decode("utf-8"))

    def _characters(self, names: List[str], level: int) -> List[str]:
        """the robots' accounts and characters, made anew in the copy's database"""
        lt = self._loadtest()
        vocs = lt.parse_vocations(lt.read_text(str(self.play.server / "data" / "XML" / "vocations.xml")))
        missing = [n for n in names if n not in vocs]
        if missing:
            raise PlayError(f"O servidor de teste não tem a classe {missing[0]}.")
        camp = self.play.server / "data" / "scripts" / "chaos" / "campaign_config.lua"
        hit = re.search(r"^\s*storage = \{base = (\d+),[^\n]*\bfinished = (\d+)", camp.read_text(encoding="utf-8", errors="replace"), re.M) if camp.is_file() else None
        pw = lt.password_hash(lt.PREFIX, 0)
        sql = [f"DELETE p FROM players p JOIN accounts a ON a.id = p.account_id WHERE a.name LIKE '{lt.PREFIX}____';", f"DELETE FROM accounts WHERE name LIKE '{lt.PREFIX}____';"]
        out = []
        for i, cls in enumerate(names):
            acc, who = f"{lt.PREFIX}{i:04d}", lt.bot_name(i)
            hp, mana, ml, skill = lt.class_stats(cls, level, vocs[cls])
            skills = ("skill_fist", "skill_club", "skill_sword", "skill_axe", "skill_dist", "skill_shielding")
            sql.append(f"INSERT INTO accounts (name, password, type, creation) VALUES ('{acc}', '{pw}', 1, UNIX_TIMESTAMP());")
            sql.append(f"INSERT INTO players (name, account_id, group_id, vocation, level, health, healthmax, experience, mana, manamax, maglevel, {', '.join(skills)}, cap, town_id, posx, posy, posz, lastlogin, looktype) "
                       f"SELECT '{who}', a.id, 1, {vocs[cls]['id']}, {level}, {hp}, {hp}, {lt.exp_for_level(level)}, {mana}, {mana}, {ml}, {', '.join([str(skill)] * 6)}, 3000, p.town_id, p.posx, p.posy, p.posz, "
                       f"UNIX_TIMESTAMP() - 86400, 128 FROM accounts a JOIN players p ON p.name = 'Test Warrior' WHERE a.name = '{acc}';")
            if hit:
                sql.append(f"INSERT IGNORE INTO player_storage (player_id, `key`, value) SELECT id, {int(hit.group(1)) + int(hit.group(2))}, 1 FROM players WHERE name = '{who}';")
            out.append(who)
        self.play._sql("\n".join(sql))
        return out

    def _key(self) -> List[str]:
        text = (self.play.server / "config.lua").read_text(encoding="latin-1")
        hit = re.search(r'^rsaKeyFile[ \t]*=.*?"([^"]+\.pem)"', text, re.M)
        for name in ([hit.group(1)] if hit else []) + ["key.pem"]:
            path = Path(name) if Path(name).is_absolute() else self.play.server / name
            if path.is_file():
                return ["--key", str(path)]
        return []

    def _heard(self) -> List[Dict[str, Any]]:
        """what the NPCs said to the robots since the last look, with the words they offer in {}"""
        try:
            with self.hear_file.open("rb") as f:
                f.seek(self.heard_at)
                raw = f.read()
        except OSError:
            return []
        raw = raw[:raw.rfind(b"\n") + 1]
        self.heard_at += len(raw)
        rows = [json.loads(q) for q in raw.decode("utf-8", "replace").splitlines() if q.startswith("{")]
        return [{"bot": r["bot"], "who": r["who"][:80], "words": [w for w in re.findall(r"\{([^{}]{1,40})\}", r["text"]) if w.isprintable()][:8]} for r in rows
                if not r["who"].startswith("Loadbot ")][:200]

    def _log_in(self, n: int, seconds: int, hear: bool = False) -> None:
        self._log_out()
        cmd = [sys.executable, "-I", str(self.play.repo / "server" / "tools" / "loadtest.py"), "run", "--count", str(n), "--host", "127.0.0.1", "--port", "7171",
               "--duration", str(seconds), "--walk", "0", "--say", "0", "--ramp", "0.2"] + self._key()
        self.heard_at = 0
        self.hear_file.parent.mkdir(parents=True, exist_ok=True)
        self.hear_file.write_text("", encoding="utf-8")
        if hear:
            cmd += ["--hear", str(self.hear_file)]
        self.proc = self.play._spawn(cmd, self.play.root, self.play.root / "logs" / "robots.log", self.play._env())

    def _log_out(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    # ------------------------------------------------------------ a run
    def last(self) -> Dict[str, Any]:
        try:
            return json.loads(self.last_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def clean(self, body: Dict[str, Any]) -> Dict[str, Any]:
        kind = body.get("kind")
        if kind not in ("map", "fight"):
            raise PlayError("Pedido desconhecido.")
        names, known = body.get("classes"), self.classes()
        names = names if isinstance(names, list) and names else DEFAULT[:1]
        if len(names) > MAX_BOTS or any(n not in known for n in names):
            raise PlayError(f"Escolha de 1 a {MAX_BOTS} robôs.")
        try:
            out: Dict[str, Any] = {"kind": kind, "classes": names, "level": int(body.get("level") or 0), "seconds": int(body.get("seconds") or 300)}
            if kind == "map":
                out.update({k: int(body[k]) for k in ("x", "y", "z")}, map=str(body.get("map") or ""), radius=max(8, min(200, int(body.get("radius") or 64))))
            else:
                out.update(name=str(body.get("name") or ""), count=max(1, min(20, int(body.get("count") or 1))), care=max(0.0, min(1.0, float(body.get("care", 0.8)))))
        except (KeyError, TypeError, ValueError):
            raise PlayError("Pedido desconhecido.") from None
        if not 1 <= out["level"] <= 2500:
            raise PlayError("Diga o nível dos robôs, de 1 a 2500.")
        if out["seconds"] not in SECONDS:
            raise PlayError("Tempo desconhecido.")
        if kind == "fight" and not re.match(r"^[^\"\\<>|\x00-\x1f]{1,60}$", out["name"]):
            raise PlayError("Escolha o monstro.")
        return out

    def _arena(self) -> Tuple[Dict[str, Dict[str, int]], Dict[str, int]]:
        side = ARENA * 2 + 60
        start = int(self.play._note().get("slot") or 0)
        for i in range(start, start + 30):
            to = (SLOT + (i % 30) * SLOT, SLOT + (i // 30 % 25) * SLOT)
            if self.play.ask([{"do": "empty", "x": to[0], "y": to[1], "z": 7, "w": side, "h": side}])[0].get("ok"):
                break
        else:
            raise PlayError("Não achei lugar vazio no mundo de teste. Feche o servidor de teste e abra de novo.")
        raw, places = arena(to)
        name = f"forge_area_{i}.otbm"
        (self.play.server / "data" / "world" / name).write_bytes(raw)
        self.play._remember(slot=i + 1)
        got = self.play.ask([{"do": "map", "file": name}], wait=60)[0]
        if not got.get("ok"):
            raise PlayError(f"O servidor recusou a arena: {got.get('text')}")
        return places, {"x1": to[0], "y1": to[1], "x2": to[0] + ARENA * 2, "y2": to[1] + ARENA * 2}

    def start(self, body: Dict[str, Any], editor: Any) -> Dict[str, Any]:
        want = self.clean(body)
        if any(j["kind"] in ("play", "bots") and j["status"] == "running" for j in self.jobs.list()):
            raise PlayError("Já há um teste em andamento.")
        self.play.home()

        def run(rec: JobRecord) -> None:
            try:
                self._run(rec, want, editor)
            except PlayError as exc:
                rec.output = str(exc)
                rec.status = "canceled" if rec.cancel_requested else "failed"
            finally:
                self._log_out()

        return self.jobs.start(kind="bots", label="Testar com robôs", runner=run, assignee="forge-play")

    def _run(self, rec: JobRecord, want: Dict[str, Any], editor: Any) -> None:
        nums = self.numbers(want["level"], want["classes"])
        self.play._bring_up(rec, False)
        rec.progress, rec.output = 80, "Preparando os robôs."
        self.play.ask([{"do": "botstop"}])
        self._log_out()
        time.sleep(1.0)  # the characters of the run before are gone and saved
        who = self._characters(want["classes"], want["level"])
        bots = [{"name": n, "cls": c, **nums["classes"][c]} for n, c in zip(who, want["classes"])]
        order: Dict[str, Any] = {"do": "bots", "mode": "map" if want["kind"] == "map" else "boss", "seconds": want["seconds"], "bots": bots}
        dx = dy = 0
        laid: Dict[str, Any] = {}
        if want["kind"] == "map":
            people, (dx, dy), size = self.play.lay(editor, want["x"], want["y"], want["radius"], want["z"])
            laid = self.play.laid
            x0, y0 = max(0, want["x"] - want["radius"]) + dx, max(0, want["y"] - want["radius"]) + dy
            order.update(entry={"x": want["x"] + dx, "y": want["y"] + dy, "z": want["z"]}, spawns=people[:5000], npcs=laid.get("npcs") or [], box={"x1": x0, "y1": y0, "x2": x0 + size - 1, "y2": y0 + size - 1})
        else:
            places, box = self._arena()
            order.update(entry=places["entry"], away=places["away"], box=box, boss={**places["boss"], "name": want["name"], "count": want["count"]}, care=want["care"])
        got = self.play.ask([order])[0]
        if not got.get("ok"):
            raise PlayError(f"O servidor não aceitou os robôs: {got.get('text')}")
        self._log_in(len(bots), want["seconds"] + 90, bool(laid.get("npcs")))
        st: Dict[str, Any] = {}
        misses = 0
        while True:
            time.sleep(1.5)
            heard = self._heard() if laid.get("npcs") else []
            if heard:
                self.play.ask([{"do": "bothear", "list": heard}])
            got = self.play.ask([{"do": "botsays"}])[0]
            if got.get("ok"):
                st, misses = got["state"], 0
            else:
                misses += 1
                if misses > 5 or not self.play.ours():
                    raise PlayError("O servidor de teste parou no meio do teste. Veja o registro dele.")
                continue
            rec.progress = 85 + int(10 * min(1.0, st["secs"] / max(1, want["seconds"])))
            left = f" Vida do alvo: {round((st.get('left') or 0) * 100)}%." if want["kind"] == "fight" else ""
            rec.output = f"Os robôs estão jogando há {clock(st['secs'])}, {st['deaths']} morte(s).{left}" if st["secs"] else "Os robôs estão entrando."
            if st.get("over") or rec.cancel_requested:
                break
        full = self.play.ask([{"do": "botsays", "full": True}], wait=20)[0].get("state") or st
        self.play.ask([{"do": "botstop"}])
        if full.get("over") in ("login", "noboss", "noentry"):
            raise PlayError({"login": "Os robôs não conseguiram entrar no servidor de teste. Veja tools/forge/play/logs/robots.log.",
                             "noboss": f"O servidor não conhece o monstro {want.get('name')}.",
                             "noentry": "Não há chão livre perto do lugar escolhido. Escolha outro tile."}[full["over"]])
        full["left_out"] = laid.get("left") or []
        rec.result = self.report(want, full, bots, nums["xph"], dx, dy)
        self.last_file.parent.mkdir(parents=True, exist_ok=True)
        self.last_file.write_text(json.dumps(rec.result, ensure_ascii=False), encoding="utf-8")
        rec.output = "Teste terminado." if not rec.cancel_requested else "Teste parado. O relatório é do que deu tempo de ver."

    def report(self, want: Dict[str, Any], st: Dict[str, Any], bots: List[Dict[str, Any]], xph: int, dx: int, dy: int) -> Dict[str, Any]:
        """places back on the open map, verdicts, one row a robot"""
        rep = st.setdefault("report", {})
        for key in ("deaths", "stuck", "trail"):
            if not isinstance(rep.get(key), list):
                rep[key] = []  # an empty Lua table has no kind
        for key in ("far", "mechs"):
            if not isinstance(st.get(key), list):
                st[key] = []
        for row in rep["deaths"] + rep["stuck"] + st["far"] + st["mechs"]:
            row["x"], row["y"] = row["x"] - dx, row["y"] - dy
        rep["trail"] = [[t[0] - dx, t[1] - dy, t[2], t[3]] for t in rep["trail"]]
        lines = verdict_map(st, bots, want["level"], xph) if want["kind"] == "map" else verdict_fight(st, bots, want["name"], want["count"])
        hours = max(1, st["secs"]) / 3600.0
        rows = [{"cls": b["cls"], "xph": round(s["exp"] / hours), "low": s["low"], "fight": round(100 * s["fight"] / max(1, st["secs"])), "steps": s["steps"],
                 "deaths": sum(1 for d in rep["deaths"] if d["bot"] == i + 1)} for i, (b, s) in enumerate(zip(bots, st["bots"]))]
        return {"want": want, "when": time.strftime("%Y-%m-%d %H:%M"), "secs": st["secs"], "lines": lines, "bots": rows, "kills": (rep.get("kills") or [])[:20],
                "deaths": rep["deaths"][:200], "stuck": rep["stuck"][:100], "trail": rep["trail"], "errors": st.get("errors") or []}
