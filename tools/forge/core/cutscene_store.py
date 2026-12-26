"""Cutscenes on a timeline (O1151): what happens, when it plays, in both languages. A save rewrites only the changed steps of
cutscene_config.lua; the last word on a scene is the server's own check (sceneplay.lua)."""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError

CONFIG = "server/data/scripts/chaos/cutscene_config.lua"
WORLD = "server/tools/areaplan/world/examples/campaign_world.json"
EFFECTS = ("server/data/spells/effects_catalog.csv", "server/data/spells/spell_fx_elements.csv")  # the engine's own names, then ours
FIELDS = ("t", "k", "id", "fx", "look", "dx", "dy", "dir", "on", "to", "ms", "px", "text", "pt")  # the order a step is written in
# kind -> the fields it holds besides t and k
KINDS: Dict[str, Tuple[str, ...]] = {
    "bars": ("on",), "fade": ("to", "ms"), "text": ("ms", "text", "pt"), "camera": ("dx", "dy", "ms"), "follow": (), "actor": ("id", "look", "dx", "dy", "dir"),
    "move": ("id", "dx", "dy", "ms"), "face": ("id", "dir"), "say": ("id", "text", "pt"), "effect": ("fx", "dx", "dy"), "clear": ("id",), "shake": ("ms", "px"),
}
LOOK = ("type", "head", "body", "legs", "feet", "addons")
MOMENTS = ("login", "level", "zone", "act", "boss")
TEXT_MAX = 240  # the client cuts there, in bytes
ID = re.compile(r"[a-z][a-z0-9_]{1,31}\Z")


class CutsceneStore(FilePlan):
    KIND = "cutscene"

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, monsters: Any, npcs: Any) -> None:
        super().__init__(cfg, configs)
        self.monsters, self.npcs = monsters, npcs
        self._fx: Optional[List[Tuple[int, str]]] = None

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        return self.configs.checks_of(Path(CONFIG).name)

    # ---------------------------------------------------------------- reading
    def _lua(self, text: str) -> Dict[str, Any]:
        exe = shutil.which("luajit") or shutil.which("lua5.3")
        if not exe:
            raise PlanError("Falta o luajit ou o lua5.3 para ler as cenas.")
        r = subprocess.run([exe, str(Path(__file__).resolve().parent.parent / "sceneplay.lua"), "read"], cwd=self.repo / "server", input=text.encode("utf-8"), capture_output=True, timeout=30)
        if r.returncode:
            raise PlanError("O servidor não conseguiu ler as cenas: " + r.stderr.decode("utf-8", "replace").strip()[-250:])
        return json.loads(r.stdout)

    def _effects(self) -> List[Tuple[int, str]]:
        if self._fx is None:
            rows: Dict[int, str] = {}
            for name in EFFECTS:
                with (self.repo / name).open(encoding="utf-8", newline="") as f:
                    rows.update({int(r["id"]): r["name"].replace("CONST_ME_", "").lower() for r in csv.DictReader(f) if r["id"].isdigit() and r.get("category", "effect") == "effect"})
            self._fx = sorted(rows.items())
        return self._fx

    def _moments(self) -> Dict[str, List[Tuple[str, str]]]:
        out: Dict[str, List[Tuple[str, str]]] = {"zone": [], "act": [], "boss": []}
        for land in json.loads(self._read(WORLD))["campaign"]["continents"]:
            for act in land["acts"]:
                out["act"].append((act["id"], act["name"]))
                out["zone"] += [(z["id"], f"{z['name']}, {z['level'][0]} a {z['level'][1]}") for z in act["zones"]]
                boss = next((z["boss"] for z in reversed(act["zones"]) if z.get("boss")), None)
                if boss:
                    out["boss"].append((boss, f"{boss}, {act['name']}"))
        return out

    def _looks(self) -> List[Dict[str, Any]]:
        rows = {}
        for m in self.monsters.list_summary():
            if m["source"] == "xml" and m["look_type"]:
                rows[m["name"]] = {"type": m["look_type"]}
        for rec in self.npcs.npcs.values():
            look = {k: int(v) for k, v in rec["entry"]["look"].items() if k in LOOK and str(v).isdigit()}
            if look.get("type"):
                rows[rec["entry"]["name"]] = look
        return [{"name": k, "look": v} for k, v in sorted(rows.items(), key=lambda q: q[0].lower())]

    def overview(self) -> Dict[str, Any]:
        d = self._lua(self._read(CONFIG))
        return {"scenes": d["scenes"], "limits": d["limits"], "moments": self._moments(), "looks": self._looks(), "effects": self._effects()}

    # ---------------------------------------------------------------- one scene of the page
    @staticmethod
    def _n(v: Any, lo: int, hi: int, name: str) -> int:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) or not lo <= v <= hi:
            raise PlanError(f"{name}: número inteiro de {lo} a {hi}.")
        return int(v)

    @staticmethod
    def _text(v: Any, name: str, english: bool = False) -> str:
        v = re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else ""
        if not v or len(v.encode("utf-8")) > TEXT_MAX or any(ord(c) < 32 for c in v):
            raise PlanError(f"{name}: escreva de 1 a {TEXT_MAX} letras.")
        if english and not v.isascii():
            raise PlanError(f"{name}: sem acento.")
        return v

    def _step(self, q: Any, n: int, lim: Dict[str, int]) -> Dict[str, Any]:
        if not isinstance(q, dict) or q.get("k") not in KINDS:
            raise PlanError(f"Passo {n}: tipo desconhecido.")
        at, out = f"Passo {n}", {"t": self._n(q.get("t"), 0, lim["ms"], f"Passo {n}, início"), "k": q["k"]}
        for f in KINDS[q["k"]]:
            v = q.get(f)
            if f == "id":
                if v in (None, "") and q["k"] == "clear":
                    continue
                if not isinstance(v, str) or not ID.match(v):
                    raise PlanError(f"{at}: o nome da figura usa letras minúsculas, números e _.")
                out[f] = v
            elif f == "look":
                if not isinstance(v, dict):
                    raise PlanError(f"{at}: escolha a aparência da figura.")
                out[f] = {k: self._n(v[k], 1 if k == "type" else 0, 65535 if k == "type" else 132, f"{at}, aparência") for k in LOOK if v.get(k) is not None or k == "type"}
            elif f in ("text", "pt"):
                out[f] = self._text(v, f"{at}, texto em {'inglês' if f == 'text' else 'português'}", f == "text")
            elif f == "on":
                out[f] = bool(v)
            else:
                lo, hi, name = {"dx": (-lim["x"], lim["x"], "coluna"), "dy": (-lim["y"], lim["y"], "linha"), "dir": (0, 3, "lado"), "to": (0, 1, "fim"), "ms": (0, lim["ms"], "duração"),
                                "px": (1, 12, "força"), "fx": (1, 65535, "efeito")}[f]
                out[f] = self._n(v, lo, hi, f"{at}, {name}")
        if q["k"] == "effect" and out["fx"] not in {i for i, _ in self._effects()}:
            raise PlanError(f"{at}: não conheço o efeito {out['fx']}.")
        return out

    def _scene(self, s: Any, d: Dict[str, Any], old: Optional[Dict[str, Any]], zones: Set[str]) -> Dict[str, Any]:
        if not isinstance(s, dict) or not isinstance(s.get("steps"), list) or not s["steps"]:
            raise PlanError("A cena não tem nenhum passo.")
        lim = d["limits"]
        if len(s["steps"]) > lim["steps"]:
            raise PlanError(f"A cena passa de {lim['steps']} passos.")
        steps = sorted((self._step(q, i + 1, lim) for i, q in enumerate(s["steps"])), key=lambda q: q["t"])
        out: Dict[str, Any] = {"id": s.get("id"), "name": self._text(s.get("name"), "Nome da cena", True), "skip": bool(s.get("skip")), "once": bool(s.get("once")), "steps": steps}
        if old:
            out.update(id=old["id"], index=old["index"])
        else:
            if not isinstance(out["id"], str) or not ID.match(out["id"]):
                raise PlanError("Chave da cena: letras minúsculas, números e _.")
            if out["id"] in {q["id"] for q in d["scenes"]}:
                raise PlanError("Já existe uma cena com esta chave.")
            if lim["next"] >= lim["scenes"]:
                raise PlanError(f"Os {lim['scenes']} números de cena já foram usados.")
            out["index"] = lim["next"]
        w = s.get("when")
        if w:
            on, of = w.get("on"), w.get("of")
            if on not in MOMENTS:
                raise PlanError("Não conheço este momento.")
            if on == "level":
                of = self._n(of, 2, 2500, "Nível da cena")
            elif on != "login" and not (on == "zone" and of in zones) and of not in {k for k, _ in self._moments()[on]}:
                raise PlanError("Escolha a zona, o ato ou o chefe da cena.")
            out["when"], out["once"] = ({"on": on} if on == "login" else {"on": on, "of": of}), True
        return out

    @staticmethod
    def _judge(s: Dict[str, Any], lim: Dict[str, int]) -> Tuple[List[str], List[str]]:
        """what the server's tests would refuse, in the owner's words; and what only looks odd"""
        bad, odd, here, bars, away, dark = [], [], {}, False, False, 0
        for q in s["steps"]:
            k, at = q["k"], f"{q['t'] / 1000:.1f} s".replace(".", ",")
            if k == "actor":
                if q["id"] in here:
                    bad.append(f"{at}: {q['id']} já está na cena.")
                here[q["id"]] = 1
            elif k in ("move", "face", "say") or k == "clear" and q.get("id"):
                if q["id"] not in here:
                    bad.append(f"{at}: {q['id']} ainda não está na cena.")
                if k == "clear":
                    here.pop(q["id"], None)
            elif k == "clear":
                here = {}
            elif k == "bars":
                bars = q["on"]
            elif k in ("camera", "follow"):
                away = k == "camera"
            elif k == "fade":
                dark = q["to"]
        end = max(q["t"] + q.get("ms", 0) for q in s["steps"])
        if bars:
            bad.append("As faixas pretas ficam na tela no fim. Tire as faixas antes de acabar.")
        if away:
            bad.append("A câmera não volta para o jogador no fim.")
        if dark:
            bad.append("A tela fica preta no fim.")
        if not 1000 < end <= lim["ms"]:
            bad.append(f"A cena precisa durar de 1 a {lim['ms'] // 1000} segundos.")
        if end > 20000 and not s["skip"]:
            odd.append("A cena passa de 20 segundos e ninguém pode pular.")
        for q in s["steps"]:
            need = len(q["text"].split()) * 300 if q["k"] == "text" else 0
            if q["k"] == "text" and q["ms"] < need:
                odd.append(f"{q['t'] / 1000:.1f} s: pouco tempo para ler a legenda. O bom é {need / 1000:.1f} s.".replace(".", ",", 1))
        if not s.get("when"):
            odd.append("A cena não toca sozinha. Escolha um momento, ou use /cutscene no jogo.")
        return bad, odd

    # ---------------------------------------------------------------- writing
    @staticmethod
    def _row(v: Any) -> str:
        """a value on one line, the way the config writes a step"""
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, str):
            return lua_tree.quote(v)
        if isinstance(v, dict):
            keys = [k for k in (*FIELDS, *LOOK, "of") if k in v]
            return "{" + ", ".join(f"{k} = {CutsceneStore._row(v[k])}" for k in dict.fromkeys(keys)) + "}"
        return str(v)

    def _written(self, s: Dict[str, Any], node: Optional[lua_tree.Node], text: str) -> str:
        """the whole scene; a step that stays keeps its own text"""
        have: Dict[str, str] = {}
        if node:
            for c in node.child("steps").items:
                have[json.dumps(lua_tree.plain(c, text), sort_keys=True)] = text[c.start:c.end]
        rows = []
        for q in s["steps"]:
            row = have.get(json.dumps(q, sort_keys=True)) or self._row(q)
            if "\n" not in row and len(row) > 104 and ", pt = " in row:
                row = row.replace(", pt = ", ",\n\t\t\t\t\tpt = ", 1)
            rows.append("\t\t\t\t" + row)
        yes = lambda v: "true" if v else "false"  # noqa: E731
        when = f"\t\t\twhen = {self._row(s['when'])},\n" if s.get("when") else ""
        return (f"{{\n\t\t\tid = {lua_tree.quote(s['id'])}, index = {s['index']}, skip = {yes(s['skip'])}, once = {yes(s['once'])},\n\t\t\tname = {lua_tree.quote(s['name'])},\n{when}"
                "\t\t\tsteps = {\n" + ",\n".join(rows) + "\n\t\t\t}\n\t\t}")

    def plan(self, body: Dict[str, Any], zones: Set[str] = frozenset()) -> Dict[str, Any]:  # type: ignore[assignment]
        """`zones`: the ones another maker of the Forge adds in the same save (hunt_store.py)"""
        text = self._read(CONFIG)
        d = self._lua(text)
        old = None if body.get("fresh") else next((q for q in d["scenes"] if q["id"] == body.get("id")), None)
        if not body.get("fresh") and not old:
            raise PlanError("Esta cena não está no arquivo.")
        table = next(n for n in lua_tree.parse(text).walk() if n.kind == "table" and n.child("scenes")).child("scenes")
        node = next((c for c in table.items if old and lua_tree.plain(c, text)["id"] == old["id"]), None)
        if body.get("drop"):
            if not old:
                raise PlanError("Esta cena não está no arquivo.")
            rest = [text[c.start:c.end] for c in table.items if c is not node]
            new = text[:table.start] + ("{\n\t\t" + ",\n\t\t".join(rest) + "\n\t}" if rest else "{}") + text[table.end:]
            return {"files": {CONFIG: (text, new)}, "problems": [], "warnings": [], "name": f"Tirar a cena {old['name']}", "id": ""}
        s = self._scene(body.get("data"), d, old, zones)
        bad, odd = self._judge(s, d["limits"])
        if old == s:
            new = text
        elif node:
            new = text[:node.start] + self._written(s, node, text) + text[node.end:]
        else:
            if table.items:
                last = table.items[-1].end
                new = text[:last] + ",\n\t\t" + self._written(s, None, text) + text[last:]
            else:
                new = text[:table.start] + "{\n\t\t" + self._written(s, None, text) + "\n\t}" + text[table.end:]
            new = re.sub(r"(\n\tnextIndex = )\d+", lambda m: f"{m[1]}{s['index'] + 1}", new, count=1)
        if new != text and not bad:
            got = self._lua(new)
            bad = [f"O servidor recusa a cena: {p}" for p in got["problems"]]
            if next(q for q in got["scenes"] if q["id"] == s["id"]) != s:
                raise PlanError("A cena não voltou igual do arquivo.")
        return {"files": {CONFIG: (text, new)}, "problems": bad, "warnings": odd, "name": f"Cena {s['name']}", "id": s["id"]}

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        return {"problems": p["problems"], "warnings": p["warnings"], "id": p["id"], "changed": [r for r, (a, b) in p["files"].items() if a != b]}
