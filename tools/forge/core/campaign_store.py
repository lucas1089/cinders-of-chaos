"""The campaign on one page (O1085): chapters, zones, monsters, cities and bosses of the generated world, with the world's own audit beside
them. A save writes campaign_world.json. Every fact comes from the world generator and campaign_audit.py (campaign_check.py)."""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import lua_tree, place_names
from .config import ForgeConfig
from .configs_store import ConfigsStore, digest
from .file_plan import FilePlan, PlanError
from .jobs import JobManager, JobRecord

WORLD = "server/tools/areaplan/world/examples/campaign_world.json"
BOSSES = "server/data/scripts/chaos/campaign_bosses_config.lua"
AUDIT_SECONDS = 3 * 3600
STORY = 7  # the prologue and the six acts: their quests, bosses and storage bits go by the place
ZONES_MAX = 90  # campaign_config.lua storage: waypointKeys x bitsPerKey
BIOMES = {
    "abyss": "Abismo", "catacomb": "Catacumba", "catacomb_earth": "Catacumba de terra", "cave": "Caverna", "crypt": "Cripta", "forest": "Bosque", "forest_pack": "Bosque denso", "hall": "Salões de mármore negro",
    "harvest": "Fazenda assombrada", "harvest_crypt": "Catacumba da colheita", "hell_hall": "Salões do inferno", "hell_pit": "Inferno", "hell_pit_cave": "Cavernas do inferno", "ice": "Neve", "ice_pack": "Neve fresca",
    "lava": "Caverna de lava", "lava_field": "Campo de lava", "lava_field_cave": "Cavernas de brasa", "marsh": "Charco", "sanctum": "Caverna corrompida", "sky_hall": "Salões caídos do céu", "sky_heaven": "Céu dourado",
    "sky_heaven_hall": "Salões do céu", "sky_isle": "Ilha do céu", "sky_isle_cave": "Porão da ilha do céu", "sky_rift": "Céu rasgado", "sky_ruin": "Céu em ruínas", "sky_valley": "Vale do céu", "swamp": "Pântano fundo",
    "swamp_bog": "Brejo", "swamp_bog_cave": "Cavernas alagadas", "townhall": "Salão da cidade", "vault": "Cofre de pedra", "waste": "Ermo de rocha",
}
SAY = {
    "band": "Monstros de nível {a}, fora da faixa {b}.", "step": "Salto forte: os monstros vão do nível {a} para o {b}.", "onehit": "{a} tira {b}% da vida num golpe só.",
    "players": "Cabem {a} jogadores ao mesmo tempo. O mínimo é {b}.", "nofile": "O chefe {a} não tem ficha de monstro.", "noboss": "A última zona do capítulo precisa de um chefe.", "unknown": "O monstro {a} não existe.",
}
STOPS = {"nofile", "noboss", "unknown"}
FAULT = {"qa": "Planejador", "reach": "Alcance", "tiles": "Mapa", "look": "Aparência", "hunt": "Monstros", "step": "Salto de nível", "onehit": "Golpe", "capacity": "Lotação", "boss": "Chefe"}
HUNT = {"packed": "lotada", "stacked": "monstros empilhados", "sparse": "poucos monstros", "small": "pequena demais", "band": "monstros fora da faixa"}


def acts_of(spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [a for c in spec["campaign"]["continents"] for a in c["acts"]]


def dump(spec: Dict[str, Any]) -> str:
    return json.dumps(spec, indent=2, ensure_ascii=False) + "\n"


class CampaignStore(FilePlan):
    KIND = "campaign"
    ACTIONS = ("play", "diff", "try", "seed", "zones", "audit")

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, jobs: JobManager, monsters: Callable[[], List[Dict[str, Any]]]) -> None:
        super().__init__(cfg, configs)
        self.jobs, self.monsters = jobs, monsters  # monsters: every monster that lives in the world (lootplan_store.py targets)
        self._facts: Dict[str, Dict[str, Any]] = {}
        self.out = self.repo / "tools" / "forge" / "out"

    # ---------------------------------------------------------------- reading
    def spec(self) -> Dict[str, Any]:
        return json.loads(self._read(WORLD))

    def bosses(self) -> List[Dict[str, Any]]:
        text = self._read(BOSSES)
        table = next(n for n in lua_tree.parse(text).walk() if n.kind == "table" and n.key == "bosses")
        return [lua_tree.plain(n, text) for n in table.items]

    def english(self) -> Dict[str, str]:
        """{pt-BR name: what an English player reads} of every city, zone and chapter"""
        return {r["name"]: r["en"] for r in place_names.rows_of(self._read(place_names.TABLE))}

    def _tool(self, spec: Dict[str, Any], *args: str) -> Dict[str, Any]:
        run = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve().parent.parent / "campaign_check.py"), str(self.repo), *args], input=dump(spec), capture_output=True, text=True, encoding="utf-8", timeout=120)
        if run.returncode:
            if "No module named" in run.stderr:
                raise PlanError("Falta o numpy para montar a campanha: py -m pip install numpy")
            raise PlanError(run.stderr.strip()[-300:])
        return json.loads(run.stdout)

    def facts(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        key = digest(json.dumps(spec, sort_keys=True))
        if key not in self._facts:
            got = self._tool(spec, "facts")
            for zone in got["zones"].values():
                zone["bad"] = [{"kind": k, "text": SAY[k].format(a=a, b=b), "stop": k in STOPS} for k, a, b in zone["bad"]]
            self._facts = {**dict(list(self._facts.items())[-7:]), key: got}
        return self._facts[key]

    def last_audit(self) -> Optional[Dict[str, Any]]:
        try:
            got = json.loads((self.out / "campaign_audit.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return {**got, "same": got["sha"] == digest(dump(self.spec()))}

    def overview(self) -> Dict[str, Any]:
        spec = self.spec()
        text = (self.repo / "server/tools/areaplan/world/schema.json").read_text(encoding="utf-8")
        zone = json.loads(text)["properties"]["campaign"]["properties"]["continents"]["items"]["properties"]["acts"]["items"]["properties"]["zones"]["items"]["properties"]
        mons = [{k: m[k] for k in ("name", "level", "boss", "look", "family")} for m in self.monsters() if not re.search(r"\bthe\b", m["name"], re.I) or m["boss"]]
        return {"spec": spec, "facts": self.facts(spec), "en": self.english(), "biomes": BIOMES, "monsters": sorted(mons, key=lambda m: (m["level"], m["name"])), "bosses": self.bosses(), "story": STORY, "max": ZONES_MAX,
                "limits": {"size": [zone["size"]["items"]["minimum"], zone["size"]["items"]["maximum"]], "floors": zone["floors"]["maximum"], "monsters": zone["monsters"]["maxItems"]}, "audit": self.last_audit()}

    # ---------------------------------------------------------------- the change
    def _take(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """only the campaign and the seed come from the page"""
        spec, new = self.spec(), body.get("spec")
        if not isinstance(new, dict) or not isinstance(new.get("campaign"), dict) or not isinstance(new.get("seed"), int):
            raise PlanError("Falta a campanha.")
        spec["campaign"], spec["seed"] = new["campaign"], new["seed"]
        return spec

    def faults(self, spec: Dict[str, Any], was: Dict[str, Any]) -> List[str]:
        out: List[str] = []
        try:
            acts, old = acts_of(spec), acts_of(was)
            zones = [z for a in acts for z in a["zones"]]
            for z in zones:
                n = z["name"].strip() if isinstance(z["name"], str) else ""
                if not 3 <= len(n) <= 60:
                    out.append("Uma zona está sem nome.")
                lo, hi = z["level"]
                if not 1 <= lo <= hi <= 2500:
                    out.append(f"{n}: a faixa de nível precisa subir, entre 1 e 2500.")
        except (KeyError, TypeError, ValueError, AttributeError):
            raise PlanError("A campanha chegou incompleta. Recarregue a página.") from None
        if [a["id"] for a in acts[:STORY]] != [a["id"] for a in old[:STORY]]:
            out.append("O prólogo e os seis atos da história não mudam de lugar: as missões, os chefes e o progresso dos jogadores dependem da ordem.")
        if len(zones) > ZONES_MAX:
            out.append(f"São {len(zones)} zonas. O servidor guarda o ponto de viagem de no máximo {ZONES_MAX}.")
        names = [z["name"].strip().lower() for z in zones]
        for n in sorted({n for n in names if names.count(n) > 1}):
            out.append(f"Duas zonas se chamam {n}.")
        at = {str(z.get("boss") or "").lower(): (i, a, z) for i, a in enumerate(acts) for z in a["zones"] if z.get("boss")}
        for b in self.bosses():
            i, a, z = at.get(b["name"].lower(), (None, None, None))
            if a is None:
                out.append(f"{b['name']} ficou sem zona. A luta, o saque e o limite de golpe deste chefe contam com ele no mundo.")
            elif i != b["act"] or z is not a["zones"][-1]:
                out.append(f"{b['name']} precisa ficar na última zona de {acts[b['act']]['name'] if b['act'] < len(acts) else 'seu capítulo'}.")
            elif z["level"][1] != b["level"]:
                out.append(f"{z['name']} precisa terminar no nível {b['level']}, o nível do chefe {b['name']}.")
        for a in acts:
            for z in a["zones"][:-1]:
                if z.get("boss"):
                    out.append(f"{z['name']}: só a última zona do capítulo tem chefe.")
        return out

    def notes(self, spec: Dict[str, Any], was: Dict[str, Any]) -> List[str]:
        out: List[str] = []
        old, new = [z["id"] for a in acts_of(was) for z in a["zones"]], [z["id"] for a in acts_of(spec) for z in a["zones"]]
        if new[:len(old)] != old:
            out.append("A ordem das zonas mudou. O servidor guarda os pontos de viagem pela ordem, então quem já abriu algum veria outro. Publique junto com a limpeza do lançamento.")
        bands = sorted(tuple(z["level"]) for a in acts_of(spec) for z in a["zones"])
        top = 0
        for lo, hi in bands:
            if lo > top + 1:
                out.append(f"Nenhuma zona serve do nível {top + 1} ao {lo - 1}.")
            top = max(top, hi)
        if spec["seed"] != was["seed"]:
            out.append("O encaixe mudou: todas as zonas mudam de lugar e de desenho. Audite o mundo inteiro antes de publicar.")
        for a in acts_of(spec):
            for y, z in zip(a["zones"], a["zones"][1:]):
                if z["level"][0] < y["level"][0]:
                    out.append(f"{a['name']}: {z['name']} começa mais baixa que {y['name']}, que vem antes.")
        return out

    @staticmethod
    def _told(error: str) -> str:
        m = re.search(r"continuous layout: no room for (?:the link area )?(\S+)", error)
        if m:
            return f"Não sobrou espaço para {m.group(1)} no mapa. Procure outro encaixe ou diminua uma zona."
        m = re.search(r"the land between (\S+) and (\S+) is cut by (\S+)", error)
        if m:
            return f"{m.group(3)} corta o caminho entre {m.group(1)} e {m.group(2)}. Procure outro encaixe ou mude um tamanho."
        return error

    def _full(self, body: Dict[str, Any]) -> Dict[str, Any]:
        was, spec = self.spec(), self._take(body)
        problems = self.faults(spec, was)
        facts: Dict[str, Any] = {"errors": [], "zones": {}, "boxes": {}, "rects": []}
        if not problems or spec == was:
            facts = self.facts(spec)
            names = {z["id"]: z["name"] for a in acts_of(spec) for z in [*a["zones"], *([a["city"]] if a.get("city") else [])]}
            problems += [re.sub(r"[a-z][a-z0-9_]{2,}", lambda m: names.get(m.group(0), m.group(0)), self._told(e)) for e in facts["errors"]]
            problems += [f"{names[k]}: {b['text']}" for k, z in facts["zones"].items() for b in z["bad"] if b["stop"]]
        given = body.get("en") if isinstance(body.get("en"), dict) else {}
        try:
            english, said = place_names.plan(self.repo, self._read(place_names.TABLE), self._read(place_names.LUA), spec, given)
        except (KeyError, TypeError, AttributeError):
            raise PlanError("A campanha chegou incompleta. Recarregue a página.") from None
        return {"spec": spec, "was": was, "problems": problems + said, "facts": facts, "names": english, "changed": spec != was or any(a != b for a, b in english.values())}

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        got = self._full(body)
        return {"problems": got["problems"], "facts": got["facts"], "changed": got["changed"], "notes": self.notes(got["spec"], got["was"])}

    def seed(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """another place for every area, one where all of them fit"""
        got = self._tool(self._take(body), "seed")
        if not got["seed"]:
            raise PlanError(self._told(got["errors"][0]) if got["errors"] else "Não achei um encaixe para este mundo. Diminua uma zona ou tire outra.")
        return {"seed": got["seed"]}

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        got = self._full(body)
        old = self._read(WORLD)
        return {"files": {WORLD: (old, dump(got["spec"]) if got["spec"] != got["was"] else old), **got["names"]}, "problems": got["problems"], "name": "campanha"}

    def reload(self) -> None:
        self._facts = {}

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        rows = [("server/tools/campaign_spec_test.py", [sys.executable, "-I", "server/tools/campaign_spec_test.py"], "", "teste"),
                ("server/tools/gen_place_names.py", [sys.executable, "-I", "server/tools/gen_place_names.py", "--check"], "", "checagem")]
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        for name in ("campaign_bosses_test.lua", "campaign_test.lua"):
            if lua:
                rows.append((f"server/tests/{name}", [lua, f"tests/{name}"], "server", "teste"))
        return [{"label": a, "cmd": b, "cwd": c, "kind": d} for a, b, c, d in rows]

    # ---------------------------------------------------------------- jobs: zones on their own, the whole world
    def _follow(self, rec: JobRecord, cmd: List[str], stdin: str, env: Optional[Dict[str, str]], seconds: int) -> "tuple[int, str]":
        """runs a tool whose stderr says where it is; the last line is what the page shows meanwhile"""
        with tempfile.TemporaryFile("w+", encoding="utf-8") as given, tempfile.TemporaryFile("w+", encoding="utf-8") as said:
            given.write(stdin)
            given.seek(0)
            proc = subprocess.Popen(cmd, cwd=self.repo, stdin=given, stdout=said, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=env, start_new_session=os.name == "posix")
            end, tail = time.time() + seconds, []

            def watch() -> None:  # the build works in several processes: a stop has to reach all of them
                while proc.poll() is None:
                    if rec.cancel_requested or time.time() > end:
                        if os.name == "posix":
                            os.killpg(proc.pid, signal.SIGKILL)
                        else:
                            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
                        return
                    time.sleep(0.5)
            threading.Thread(target=watch, daemon=True).start()
            assert proc.stderr is not None
            for line in proc.stderr:
                if line.strip():
                    tail = [*tail[-30:], line.rstrip()]
                    rec.output = tail[-1]
            code = proc.wait()
            said.seek(0)
            text = said.read()
            if code not in (0, 1) and not rec.cancel_requested:
                raise RuntimeError("\n".join(tail) or text[-800:])
            return code, text

    @staticmethod
    def tell(row: Dict[str, Any]) -> List[str]:
        """the failures of one audit row in plain Portuguese"""
        out = []
        for f in row["failures"]:
            kind, _, rest = f.partition(": ")
            if kind == "hunt":
                flags = [HUNT.get(q, q) for q in rest.split(" (")[0].split(",")]
                rest = f"{', '.join(flags)}. São {row['monsters_per_copy']} monstros, {str(row['per100']).replace('.', ',')} a cada 100 casas"
            elif kind == "onehit" and row.get("onehit"):
                rest = f"o golpe mais forte tira {round(100 * row['onehit'])}% da vida"
            out.append(f"{FAULT.get(kind, kind)}: {rest}.".replace("..", "."))
        return out

    def start(self, body: Dict[str, Any], kind: str, label: str, work: Callable[[JobRecord, Dict[str, Any]], Dict[str, Any]]) -> Dict[str, Any]:
        got = self._full(body)
        if got["problems"]:
            raise PlanError(got["problems"][0])
        if any(j["kind"] == f"campaign:{kind}" and j["status"] in ("running", "pending") for j in self.jobs.list()):
            raise PlanError("Uma conferência destas já está andando.")

        def run(rec: JobRecord) -> None:
            rec.result = work(rec, got["spec"])
        return self.jobs.start(kind=f"campaign:{kind}", label=label, runner=run, assignee="forge-campaign")

    def zones(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the named zones made alone, as the world makes them"""
        known = {z["id"] for a in acts_of(self._take(body)) for z in a["zones"]}
        want = [str(q) for q in body.get("ids") or [] if q in known][:12]
        if not want:
            raise PlanError("Escolha uma zona.")

        def work(rec: JobRecord, spec: Dict[str, Any]) -> Dict[str, Any]:
            code, text = self._follow(rec, [sys.executable, "-I", str(Path(__file__).resolve().parent.parent / "campaign_check.py"), str(self.repo), "zones", ",".join(want)], dump(spec), None, 900)
            if not text:
                raise RuntimeError(f"O gerador terminou com código {code}.\n{rec.output}")
            got = json.loads(text)
            if got.get("errors"):
                raise RuntimeError(got["errors"][0])
            return {"zones": [{**r, "told": self.tell(r)} for r in got["zones"]]}
        return self.start(body, "zones", f"Montar {len(want)} zona(s)", work)

    def audit(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the whole world built and audited, as CI does it; compiled zones are kept, so only what changed is made again"""
        def work(rec: JobRecord, spec: Dict[str, Any]) -> Dict[str, Any]:
            cache = self.out / "plan-cache"
            cache.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.out) as d:
                src, dst = Path(d) / "spec.json", Path(d) / "rows.json"
                src.write_text(dump(spec), encoding="utf-8")
                code, text = self._follow(rec, [sys.executable, "-I", "server/tools/campaign_audit.py", str(src), "--check", "--quiet", "--json", str(dst)], "", {**os.environ, "CINDERS_PLAN_CACHE": str(cache)}, AUDIT_SECONDS)
                if rec.cancel_requested:
                    return {}
                if not dst.is_file():
                    raise RuntimeError(text[-800:] or f"A auditoria terminou com código {code}.")
                got = json.loads(dst.read_text(encoding="utf-8"))
            shown = {f"{r['zone']}: {f}" for r in got["rows"] for f in r["failures"]}
            res = {"sha": digest(dump(spec)), "when": time.strftime("%d/%m/%Y %H:%M"), "rows": [{**r, "told": self.tell(r)} for r in got["rows"]], "world": [f for f in got["failures"] if f not in shown]}
            (self.out / "campaign_audit.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
            return res
        return self.start(body, "audit", "Auditar o mundo inteiro", work)
