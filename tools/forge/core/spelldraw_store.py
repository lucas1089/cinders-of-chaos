"""The visual spell editor (O1079): the attack spells whose numbers and shape live in a config of the server.

A spell is one row of attack_kit_config.lua or new_spells_<line>_config.lua. The page sends the row's fields back; this module works out
every file that must move with them (the spell list, the balance row, the Spellbook's area, the socket kind), shows the cast as the
server's own scripts send it, and tries or saves them together. The rules are the server's: tools/forge/spelldraw.lua asks its cores.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import lua_tree
from . import spells_xml as sx
from .config import ForgeConfig, ensure_under
from .configs_store import ConfigsStore, digest, unified
from .jobs import JobRecord

CHAOS = "server/data/scripts/chaos"
XML = "server/data/spells/chaos/spells_chaos.xml"
MODEL = "server/data/spells/rotation_model.csv"
AREAS = f"{CHAOS}/spellbook_areas_config.lua"
KINDS = "server/data/lib/chaos_supports_config.lua"
KIT = "attack_kit_config.lua"
KIT_SHAPES = {"single": (), "dot": ("ticks", "tickMs"), "circle": ("radius",), "around": ("radius",), "wave": ("depth", "halfWidth"), "line": ("length",)}
NEW_SHAPES = {"chain": ("jumps", "jumpRadius", "falloff"), "zone": ("radius", "pulses", "pulseMs"), "delayed": ("radius", "delayMs"), "cross": ("arm", "diagonal"),
              "rain": ("radius", "drops", "dropMs"), "dash": ("length", "leap", "width"), "bend": ("length",), "phased": ("phases",), "drawn": ("frames", "turn")}
SHAPES = {**KIT_SHAPES, **NEW_SHAPES}
AT = ("zone", "delayed", "cross", "rain", "phased", "drawn")
SHAPE_FIELDS = tuple(dict.fromkeys(["shape", "at", *(f for v in SHAPES.values() for f in v)]))
NUMBERS = ("pMin", "pMax", "mMin", "mMax", "bMin", "bMax", "scale")
ART = {"nsfx": "ns", "nswarn": "ns", "nsshot": "nsm", "fofx": "fo", "foshot": "fom", "fx": "fx", "warnFx": "fx", "vfx": "vfx", "shot": "shot"}
EDITABLE = (*SHAPE_FIELDS, *NUMBERS, *ART, "range")
LEVELS = (8, 50, 100, 200, 300, 500, 800, 1000, 1500, 2000, 2500)
REMAKE = (("client/tools/gen_spell_data.py", ()), ("client/tools/gen_spell_previews.py", ()), ("server/tools/rotation_sim.py", ("--write",)),
          ("server/tools/rotation_sim.py", ("--write-digest",)))
REMADE = ("client/overlay/modules/game_chaosspells/spelldata.lua", "client/overlay/modules/game_spellbook/spellpreview_data.lua",
          "client/overlay/modules/game_helperrotation/autorotation_data.lua", "server/data/spells/rotation_named.csv",
          "server/data/spells/rotation_default_digest.txt")
CHECKS = (("lua", "tests/attack_kit_test.lua"), ("lua", "tests/new_spells_test.lua"), ("lua", "tests/new_spells_warrior_test.lua"), ("lua", "tests/new_spells_monk_test.lua"),
          ("lua", "tests/new_spells_necro_test.lua"), ("lua", "tests/new_spell_fx_test.lua"), ("lua", "tests/spell_shapes_test.lua"), ("lua", "tests/spellbook_areas_test.lua"),
          ("lua", "tests/spell_inputs_test.lua"), ("py", "tools/ci/check_rotation_kit.py"), ("py", "server/tools/class_dps_model.py", "--check"),
          ("py", "server/tools/rotation_sim.py", "--spells", "--check"), ("py", "server/tools/rotation_sim.py", "--variants", "--check"),
          ("py", "tools/ci/check_spell_fx.py"), ("py", "tools/ci/check_new_spell_hd.py"))


class SpellDrawError(ValueError):
    pass


def value_of(v: Any) -> Any:
    """a field as the page reads it: a written sum like 5 / 3 is its number"""
    if isinstance(v, dict) and set(v) == {"$"}:
        s = v["$"]
        if re.fullmatch(r"[\d\s.+\-*/()]{1,60}", s) and "**" not in s and "//" not in s:
            try:
                return round(float(eval(s, {"__builtins__": {}})), 6)  # noqa: S307 - digits and signs only
            except (SyntaxError, ZeroDivisionError, TypeError):
                return v
        return v
    if isinstance(v, dict):
        return {k: value_of(q) for k, q in v.items()}
    return [value_of(q) for q in v] if isinstance(v, list) else v


def offsets(rows: List[str]) -> List[Tuple[int, int]]:
    """the tiles a drawn frame hits from its centre (spell_shapes_core.lua S.drawn)"""
    at = [(x, y) for y, r in enumerate(rows) for x, c in enumerate(r) if c in "oO"]
    return [(x - at[0][0], y - at[0][1]) for y, r in enumerate(rows) for x, c in enumerate(r) if c in "#O"] if at else []


def selfish(spec: Dict[str, Any]) -> bool:
    return spec["shape"] == "around" or (spec["shape"] in AT and spec.get("at") == "self")


def nearest(spec: Dict[str, Any]) -> Dict[str, Any]:
    """the shape as one of the four the Spellbook's area rows and the client's spell data know"""
    s, mine = spec["shape"], "around" if selfish(spec) else "circle"
    if s in ("wave", "line", "circle", "around"):
        return {"shape": s, **{f: spec[f] for f in KIT_SHAPES[s]}}
    if s in ("dash", "bend"):
        return {"shape": "line", "length": spec["length"]}
    if s == "drawn":
        tiles = [t for f in spec["frames"] if not f.get("warn") for t in offsets(f["rows"])]
        wide, deep = max((abs(x) for x, _ in tiles), default=0), max((-y for _, y in tiles), default=0)
        if spec.get("turn") and deep > 0 and all(y < 0 for _, y in tiles):
            return {"shape": "wave", "depth": deep, "halfWidth": wide} if wide else {"shape": "line", "length": deep}
        return {"shape": mine, "radius": max(1, max((max(abs(x), abs(y)) for x, y in tiles), default=1))}
    far = {"chain": spec.get("jumpRadius"), "cross": spec.get("arm")}.get(s) or spec.get("radius")
    if s == "phased":
        far = max(p.get("ring", p.get("radius", 0)) for p in spec["phases"])
    return {"shape": mine, "radius": max(1, int(far or 1))}


class SpellDrawStore:
    def __init__(self, cfg: ForgeConfig, spells: Any, configs: ConfigsStore) -> None:
        self.cfg, self.spells, self.configs, self.jobs = cfg, spells, configs, configs.jobs
        self.repo = cfg.resolved_repo_dir()
        self.lock = threading.RLock()
        self._rows: Dict[str, Tuple[Tuple[int, int], Dict[int, Dict[str, Any]]]] = {}
        self._names: Optional[Dict[str, Any]] = None
        self._sim: Any = None
        self.stage: Optional[Path] = None  # where the recording engine runs; a test gives its own

    # ---------------------------------------------------------------- the rows
    def rows(self) -> Dict[int, Dict[str, Any]]:
        out: Dict[int, Dict[str, Any]] = {}
        with self.lock:
            for path in [self.repo / CHAOS / KIT, *sorted((self.repo / CHAOS).glob("new_spells_*_config.lua"))]:
                st = path.stat()
                sign, hit = (st.st_mtime_ns, st.st_size), self._rows.get(path.name)
                if hit is None or hit[0] != sign:
                    text = path.read_bytes().decode("utf-8")
                    got = {}
                    for n in lua_tree.parse(text).walk():
                        if n.kind == "table" and n.child("id") and n.child("shape") and n.child("bMin"):
                            d = value_of(lua_tree.plain(n, text))
                            got[int(d["id"])] = {"file": path.name, "at": n.at, "key": n.key, "spec": d}
                    hit = self._rows[path.name] = (sign, got)
                out.update(hit[1])
        return out

    def _row(self, sid: Any) -> Dict[str, Any]:
        r = self.rows().get(int(sid or 0))
        if r is None:
            raise KeyError("Esta magia não tem linha de configuração: o desenho dela está no script.")
        return r

    def _xml(self, sid: int, text: str) -> Dict[str, Any]:
        e = sx.find_spell_entry(text, sid)
        if e is None:
            raise KeyError(f"Magia {sid} fora de spells_chaos.xml.")
        return e

    def _free(self, r: Dict[str, Any], entry: Dict[str, Any]) -> bool:
        """does the spell's script leave the whole cast to the shared one? Else its shape is what the script makes of it"""
        path = self.repo / "server" / "data" / "spells" / str(entry["attrs"].get("script", ""))
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        return f"AttackKit.cast('{r['key']}'" in text

    def names(self) -> Dict[str, Any]:
        with self.lock:
            if self._names is None:
                self._names = self._ask("names")
            return self._names

    def detail(self, sid: int) -> Dict[str, Any]:
        r = self._row(sid)
        entry = self._xml(int(sid), self._read(XML))
        spec, kit = r["spec"], r["file"] == KIT
        free = self._free(r, entry)
        shapes = list(SHAPES) if free else [spec["shape"]]
        if spec.get("chi") or spec.get("finisher") or spec.get("main") or spec.get("tileFx"):
            shapes = [s for s in shapes if s in KIT_SHAPES or s == spec["shape"]]  # the shared cast gives these only to the kit's own shapes
        if spec.get("main"):
            shapes = [spec["shape"]]
        model = self._model_row(entry["attrs"]["words"])
        return {"id": int(sid), "key": r["key"], "file": r["file"], "kit": kit, "name": spec["name"], "namePt": spec.get("namePt", ""), "element": spec.get("ctype", ""),
                "spec": {k: spec[k] for k in EDITABLE if k in spec}, "fixed": {k: v for k, v in spec.items() if k not in EDITABLE and k not in ("id", "name", "namePt", "words")},
                "shapes": shapes, "free": free, "attrs": {k: int(entry["attrs"].get(k) or 0) for k in ("level", "mana", "cooldown")},
                "locks": {"level": not kit or bool(spec.get("quest")), "cooldown": not kit or bool(spec.get("quest"))},
                "classes": [v for v in entry["vocations"] if v], "t5": model["t5"], "names": self.names(), "fields": {k: list(v) for k, v in SHAPES.items()}, "at": list(AT)}

    # ---------------------------------------------------------------- the server's own rules
    def _lua(self) -> str:
        exe = shutil.which("luajit") or shutil.which("lua5.3") or shutil.which("lua")
        if not exe:
            raise SpellDrawError("Falta o Lua neste computador (luajit ou lua5.3). O editor de magia usa as regras do próprio servidor.")
        return exe

    def _ask(self, mode: str, given: Optional[Dict[str, Any]] = None) -> Any:
        cmd, tmp = [self._lua(), str(Path(__file__).resolve().parent.parent / "spelldraw.lua"), mode], None
        if given is not None:
            folder = self.repo / "tools" / "forge" / "out" / "spelldraw"
            folder.mkdir(parents=True, exist_ok=True)
            tmp = folder / f"{uuid.uuid4().hex}.lua"
            tmp.write_text("return " + lua_tree.to_lua(given) + "\n", encoding="utf-8")
            cmd.append(str(tmp))
        try:
            p = subprocess.run(cmd, cwd=self.repo / "server", capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)
        if p.returncode:
            raise SpellDrawError("O Lua do servidor recusou: " + p.stderr.decode("utf-8", "replace").strip()[:300])
        return json.loads(p.stdout.decode("utf-8"))

    def look(self, spec: Dict[str, Any], new: bool, direction: int = 1) -> Dict[str, Any]:
        plain = {k: v for k, v in spec.items() if not (isinstance(v, dict) and "$" in v) and k != "vocations"}
        return self._ask("look", {"spec": plain, "dist": self.distance(spec), "dir": direction, "new": new})

    @staticmethod
    def distance(spec: Dict[str, Any]) -> int:
        return 1 if spec.get("melee") or (not selfish(spec) and int(spec.get("range") or 5) < 3) or spec["shape"] == "around" else 3

    # ---------------------------------------------------------------- a change
    def _clean(self, r: Dict[str, Any], given: Any, info: Dict[str, Any]) -> Dict[str, Any]:
        """the whole new row, its fields held to their kinds; what the page may not touch stays"""
        if not isinstance(given, dict):
            raise SpellDrawError("Faltam os campos da magia.")
        old = r["spec"]
        shape = given.get("shape")
        if shape not in info["shapes"]:
            raise SpellDrawError("O script desta magia não usa outra forma: mude o script ou escolha a forma atual.")
        mine = {*SHAPES[old["shape"]], "shape", "at"}
        # a shape field the old shape does not have is read by the spell's own script: it stays
        spec = {k: v for k, v in old.items() if k not in EDITABLE or (k in SHAPE_FIELDS and k not in mine)}
        spec["shape"] = shape
        whole = ("ticks", "tickMs", "radius", "depth", "halfWidth", "length", "jumps", "jumpRadius", "pulses", "pulseMs", "delayMs", "arm", "drops", "dropMs", "width", "range")

        def number(name: str, v: Any, lo: float, hi: float) -> Any:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
                raise SpellDrawError(f"{name}: um número de {lo:g} a {hi:g}.")
            if name in whole and v != int(v):
                raise SpellDrawError(f"{name}: só número inteiro.")
            return int(v) if v == int(v) else round(float(v), 6)

        for f in NUMBERS:
            if f in old and given.get(f) in (None, old[f]):
                spec[f] = old[f]
            elif given.get(f) is not None:
                spec[f] = number(f, given[f], 0.0001 if f == "scale" else 0, 100 if f in ("pMin", "pMax", "scale") else 100000)
        for f in SHAPES[shape]:
            v = given.get(f)
            if f in old and v == old[f]:
                spec[f] = v
            elif f in ("diagonal", "leap", "turn"):
                if v or f in old:
                    spec[f] = bool(v)
            elif f == "phases":
                spec[f] = [self._phase(p, number) for p in (v if isinstance(v, list) else [])[:6]]
            elif f == "frames":
                spec[f] = [self._frame(p, number) for p in (v if isinstance(v, list) else [])[:13]]
            elif v is not None:
                spec[f] = number(f, v, 0, 60000)
            elif f != "width":
                raise SpellDrawError(f"Falta o campo {f}.")
        if shape in AT and given.get("at") in ("self", "target") and (given["at"] == "self" or "at" in old):
            spec["at"] = given["at"]
        if given.get("range") is not None:
            spec["range"] = number("range", given["range"], 1, max(7, int(old.get("range") or 0)))
        elif "range" in old and not selfish(spec):
            spec["range"] = old["range"]
        if not selfish(spec) and shape != "dash" and "range" not in spec:
            spec["range"] = 5
        if shape == "around":
            spec.pop("range", None)
        names = self.names()
        for f, kind in ART.items():
            v = given.get(f)
            if not v:
                continue
            if v != old.get(f) and v not in names[kind]:
                raise SpellDrawError(f"{v}: não existe um efeito com esse nome.")
            spec[f] = str(v)
        return spec

    @staticmethod
    def _phase(p: Any, number: Any) -> Dict[str, Any]:
        if not isinstance(p, dict) or (p.get("ring") is None) == (p.get("radius") is None):
            raise SpellDrawError("Cada fase tem um anel ou um disco.")
        k = "ring" if p.get("ring") is not None else "radius"
        out = {"atMs": number("Tempo da fase", p.get("atMs"), 0, 6000), k: int(number("Tamanho da fase", p[k], 0, 5))}
        if p.get("mult") not in (None, 1):
            out["mult"] = number("Força da fase", p["mult"], 0.01, 3)
        return out

    @staticmethod
    def _frame(p: Any, number: Any) -> Dict[str, Any]:
        rows = p.get("rows") if isinstance(p, dict) else None
        if not isinstance(rows, list) or not 1 <= len(rows) <= 15 or not all(isinstance(q, str) and re.fullmatch(r"[#.oO]{1,15}", q) for q in rows):
            raise SpellDrawError("Um quadro tem de 1 a 15 linhas de # . o O.")
        out: Dict[str, Any] = {"atMs": int(number("Tempo do quadro", p.get("atMs"), 0, 6000)), "rows": list(rows)}
        if p.get("warn"):
            out["warn"] = True
        elif p.get("mult") not in (None, 1):
            out["mult"] = number("Força do quadro", p["mult"], 0.01, 3)
        return out

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """{files: {rel: (old, new)}, spec, hits, problems, notes}: everything one change of a spell moves"""
        sid = int(body.get("id") or 0)
        r = self._row(sid)
        info = self.detail(sid)
        old, spec = r["spec"], self._clean(r, body.get("spec"), info)
        hits, was = self.look(spec, not info["kit"]), self.look(old, not info["kit"])
        out: Dict[str, Any] = {"id": sid, "spec": spec, "hits": hits, "problems": [self._say(p) for p in hits["problems"]], "notes": [], "files": {}, "info": info}
        for a, b in (("pMin", "pMax"), ("mMin", "mMax"), ("bMin", "bMax")):
            if spec.get(a, 0) > spec.get(b, 0) and not old.get(a, 0) > old.get(b, 0):
                out["problems"].append("O dano mínimo passou do máximo.")
        if hits["problems"]:
            return out
        files: Dict[str, Tuple[str, str]] = {}

        def put(rel: str, old_text: str, new_text: str) -> None:
            if old_text != new_text:
                files[rel] = (old_text, new_text)

        # the config row
        rel = f"{CHAOS}/{r['file']}"
        text = self._read(rel)
        sets = {k: v for k, v in spec.items() if old.get(k, None) != v}
        put(rel, text, lua_tree.fields(text, r["at"], sets, tuple(k for k in old if k not in spec)))
        # the spell list
        text = self._read(XML)
        entry = self._xml(sid, text)
        attrs = dict(entry["attrs"])
        for k, top in (("level", 2500), ("mana", 20000), ("cooldown", 60000)):
            v = (body.get("attrs") or {}).get(k)
            if v is None or int(v) == int(attrs.get(k) or 0):
                continue
            if info["locks"].get(k):
                raise SpellDrawError(f"{k}: fica preso ao lugar desta magia na classe (new_spells_config.lua ou a missão que a ensina).")
            if not 1 <= int(v) <= top:
                raise SpellDrawError(f"{k}: de 1 a {top}.")
            if k == "cooldown" and (int(v) % 1000 or not 2000 <= int(v) <= 13000 or (int(v) < 6000 and int(v) % 2000)):
                raise SpellDrawError("Recarga: 2, 4, 6 e daí 7 a 13 segundos, os degraus da rotação.")
            attrs[k] = str(int(v))
        if selfish(spec) != selfish(old):
            if selfish(spec):
                for k in ("needtarget", "range", "blockwalls"):
                    attrs.pop(k, None)
                attrs["selftarget"] = "1"
            else:
                attrs.pop("selftarget", None)
                attrs.update(needtarget="1", blockwalls="1")
        if attrs.get("needtarget") == "1" and "range" in spec:
            attrs["range"] = str(spec["range"])
        if attrs != entry["attrs"]:
            put(XML, text, sx.apply_spell_edit(text, sid, {"spellid": sid, "attrs": attrs, "vocations": entry["vocations"]}))
        if "level" in old and int(attrs["level"]) != old["level"] or "mana" in old and int(attrs["mana"]) != old["mana"]:
            base = files.get(rel, (self._read(rel),) * 2)
            row = next(n for n in lua_tree.parse(base[1]).walk() if n.kind == "table" and n.child("id") and n.child("shape") and n.key == r["key"])
            files[rel] = (base[0], lua_tree.fields(base[1], row.at, {"level": int(attrs["level"]), "mana": int(attrs["mana"])}))
        # the balance row
        text = self._read(MODEL)
        words = entry["attrs"]["words"]
        row = self._model_row(words)
        size, size0 = self._size(spec, hits), self._size(old, was)
        t5 = body.get("t5")
        if t5 is None:
            t5 = row["t5"] * hits["five"] / was["five"]
            t5 = row["t5"] if hits["five"] == was["five"] else max(1.0, min(5.0, round(t5) if spec["shape"] != "chain" else round(t5, 2)))
        t5 = max(1.0, min(5.0, float(t5)))
        if info["kit"]:
            t5 = round(t5)
        out["t5"], dmg = t5, row["dmg"]
        if any(spec.get(k, 0) != old.get(k, 0) for k in NUMBERS) or abs(size / size0 - 1) > 1e-9:
            extra = self._extra(row["dmg"], old, size0)
            if extra is None:
                out["notes"].append("A linha de balanço desta magia tem uma conta própria: ajuste rotation_model.csv à mão.")
            else:
                dmg = self._expression(spec, size * extra)
        if dmg != row["dmg"] or t5 != row["t5"]:
            put(MODEL, text, self._write_model(text, words, dmg, t5))
        out["dmg"] = dmg
        # the Spellbook's area and the kind of its sockets
        if any(spec.get(k) != old.get(k) for k in SHAPE_FIELDS):
            text = self._read(AREAS)
            put(AREAS, text, self._area_row(text, spec, info["kit"], t5))
            text = self._read(KINDS)
            kind = "area" if t5 >= 1.5 and spec["shape"] not in ("single", "dot", "chain") else "single"
            put(KINDS, text, re.sub(rf'(\[{sid}\] = )"(?:single|area)"', rf'\g<1>"{kind}"', text, count=1))
            out["notes"].append("A forma mudou: confira a frase da magia no topo do script dela e nos textos do jogo.")
        out["files"] = files
        return out

    @staticmethod
    def _say(p: str) -> str:
        p = p.replace("forma: ", "")
        for a, b in (("frames must list 1-12 frames", "Desenhe de 1 a 12 quadros."), ("no frame deals damage", "Nenhum quadro dá dano: um deles precisa não ser aviso."),
                     (" has no tile", ": nenhum quadrado pintado."), (" atMs must rise", ": o tempo tem de subir."), ("a delayed blast needs warnFx", "Uma explosão atrasada precisa de um efeito de aviso"),
                     (" warns and the spell has no warnFx", ": é aviso e a magia não tem efeito de aviso reserva."), ("a min term is above its max term", "O dano mínimo passou do máximo."),
                     ("must be", "tem de ser"), ("phases tem de ser list 2-6 phases", "Liste de 2 a 6 fases."), ("phases must list 2-6 phases", "Liste de 2 a 6 fases."),
                     ("frame ", "Quadro "), ("phase ", "Fase "), ("runs ", "Dura "), ("at most ", "no máximo ")):
            p = p.replace(a, b)
        return p

    # ---------------------------------------------------------------- the balance row
    def _model_row(self, words: str) -> Dict[str, Any]:
        for r in csv.DictReader(io.StringIO(self._read(MODEL))):
            if r["words"] == words:
                return {"dmg": r["dmg"], "t5": float(r["t5"] or 1), "flags": r["flags"]}
        raise SpellDrawError("A magia não tem linha em rotation_model.csv.")

    @staticmethod
    def _size(spec: Dict[str, Any], hits: Dict[str, Any]) -> float:
        crit = spec.get("critAbove") or {}
        return hits["one"] * float(spec.get("scale") or 1) * float(spec.get("main") or 1) * float(crit.get("mult") or 1)

    @staticmethod
    def _expression(spec: Dict[str, Any], size: float) -> str:
        def side(end: str) -> str:
            return "l" + "".join(f"+{name}{spec.get(k + end, 0):.10g}" for name, k in (("P*", "p"), ("ML*", "m"), ("", "b")) if spec.get(k + end, 0))
        return ("" if abs(size - 1) < 1e-9 else f"{size:.6g}*") + f"avg({side('Min')},{side('Max')})"

    def _extra(self, dmg: str, old: Dict[str, Any], size: float) -> Optional[float]:
        """what the committed row counts on top of the plain hit (a bleed, a mark), as one factor; None when it is no factor"""
        R = self._rotation()
        got = []
        for level, p, ml in ((100, 900, 30), (500, 9000, 110), (1500, 30000, 180)):
            env = {"l": level / 5.0, "L": level, "P": p, "ML": ml, "OFFHAND": 1.0}
            mine = R.evaluate(self._expression(old, size), env)
            try:
                got.append(R.evaluate(dmg, env) / mine)
            except (NameError, ZeroDivisionError):
                return None
        return got[0] if max(got) / min(got) < 1.005 else None

    @staticmethod
    def _write_model(text: str, words: str, dmg: str, t5: float) -> str:
        m = re.search(rf'^({re.escape(words)},(?:"[^"\n]*"|[^,"\n]*),)(?:"[^"\n]*"|[^,"\n]*),[\d.]*,', text, re.M)
        if not m:
            raise SpellDrawError("Não achei a linha da magia em rotation_model.csv.")
        return text[:m.start()] + f'{m.group(1)}"{dmg}",{t5:g},' + text[m.end():]

    @staticmethod
    def _area_row(text: str, spec: Dict[str, Any], kit: bool, t5: float) -> str:
        """the row the Spellbook and the client's spell data draw; the kit's own shapes need none, a single target neither"""
        line = re.search(rf'^\t\["{re.escape(spec["name"])}"\] = \{{[^\n]*\}},?[^\n]*\n', text, re.M)
        need = t5 >= 1.5 and spec["shape"] not in ("single", "dot") and not (kit and spec["shape"] in KIT_SHAPES)
        if not need:
            return text[:line.start()] + text[line.end():] if line else text
        said = re.search(r'ctype = "\w+"', line.group(0)) if line else None
        row = lua_tree.to_lua(nearest(spec))[:-1] + (f", {said.group(0)}" if said else "") + "}"
        new = f'\t["{spec["name"]}"] = {row}, -- shape {spec["shape"]} (Forge)\n'
        if line:
            return text[:line.start()] + new + text[line.end():]
        end = re.search(r"^\}", text, re.M)
        if not end:
            raise SpellDrawError("spellbook_areas_config.lua mudou de forma.")
        return text[:end.start()] + new + text[end.start():]

    # ---------------------------------------------------------------- what it does by level
    def _rotation(self) -> Any:
        self.spells._dps_module()
        mod = sys.modules.get("rotation_sim")
        if mod is None:
            raise SpellDrawError("O modelo de rotação do repositório não abriu.")
        return mod

    def estimate(self, p: Dict[str, Any], cls: str) -> Dict[str, Any]:
        """one hit, one cast and a second of the spell for a typical character of the class, now and with the change; computed, not measured"""
        info = p["info"]
        cls = cls if cls in info["classes"] else info["classes"][0]
        spec, old = p["spec"], self._row(p["id"])["spec"]
        xml = p["files"].get(XML)
        entry = self._xml(p["id"], xml[1] if xml else self._read(XML))
        first = int(entry["attrs"].get("level") or 1)
        with self.lock:
            R = self._rotation()
            spells, model = R.load_all()
            mine = next(s for s in spells if s["id"] == p["id"] and s["chaos"])
            words, rows = mine["words"], []
            was = dict(model[words], flags=set(model[words]["flags"]) - {R.ULTIMATE} - set(R.NO_PRESET))
            now = dict(was, dmg=p.get("dmg", was["dmg"]), t5=p.get("t5", was["t5"]))
            with R.grown_stats():
                for level in sorted({first, *LEVELS}):
                    if level < first:
                        continue
                    a = R.prepare([mine], {words: was}, cls, level)[0]
                    b = R.prepare([mine], {words: now}, cls, level)[0]
                    env = R.stats(cls, level)
                    power = 0 if spec.get("power", "magic") == "magic" else env["P"]
                    lo, hi = (env["l"] + power * spec.get("p" + e, 0) + env["ML"] * spec.get("m" + e, 0) + spec.get("b" + e, 0) for e in ("Min", "Max"))
                    mean = (lo + hi) / 2 or 1
                    hit = b.dmg / max(1e-9, p["hits"]["one"] * float((spec.get("critAbove") or {}).get("mult") or 1) * float(spec.get("main") or 1))
                    others = [s for s in R.class_spells(spells, cls, level) if s["id"] != p["id"] and not s["ultimate"]]
                    best = max((q.dmg5 for q in R.prepare(others, model, cls, level)), default=0)
                    cd = max(2.0, int(entry["attrs"].get("cooldown") or 2000) / 1000)
                    rows.append({"level": level, "min": round(hit * min(lo, hi) / mean), "max": round(hit * max(lo, hi) / mean), "cast": round(b.dmg), "cast5": round(b.dmg5),
                                 "was": round(a.dmg), "was5": round(a.dmg5), "second": round(b.dmg5 / cd), "best": round(best), "rate": round(b.dmg5 / best, 2) if best else None})
        return {"class": cls, "rows": rows, "same": spec.get("shape") == old.get("shape")}

    # ---------------------------------------------------------------- the cast as the server sends it
    def play(self, p: Dict[str, Any], cls: str, direction: int = 1) -> Dict[str, Any]:
        """the effects and projectiles the real script sends with the change in place: the recording engine of tools/ci/spell_fx_probe.lua"""
        lua = shutil.which("lua5.3") or shutil.which("lua53")
        if not lua:
            return {"steps": None, "why": "Sem o lua5.3 neste computador a prévia mostra só os quadrados."}
        with self.lock:
            G = self._previews()
            root = self._stage(p["files"])
            entry = self._xml(p["id"], (p["files"].get(XML) or (0, self._read(XML)))[1])
            cls = cls if cls in info_classes(entry) else info_classes(entry)[0]
            pair = max([int(v) for v in re.findall(r"^PAIR_ASSETS = (\d+)", self._read("server/tools/client_pair.py"), re.M)] or [0])
            dist = self.distance(p["spec"])
            cmd = [lua, G.fx.PROBE, str(G.fx.VOC[cls]), str(p["id"]), entry["attrs"]["script"], "300", str(dist), "0", "", str(pair), "plain", str(direction)]
            run = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
            lines = run.stdout.strip().split("\n") if run.stdout.strip() else []
            steps, cancel = G.parse(lines, dist)
        bad = [q for q in lines if q.startswith("RESULT\tfalse")]
        if not lines:
            return {"steps": None, "why": (run.stderr.strip().split("\n")[-1] or "O script não respondeu.")[:200]}
        return {"steps": [list(s) for s in steps], "dist": dist, "pair": pair, "why": bad[0].split("\t")[2][:200] if bad else "O script recusou o lançamento neste palco." if cancel and not steps else ""}

    def _previews(self) -> Any:
        if self._sim is None:
            path = self.repo / "client" / "tools" / "gen_spell_previews.py"
            spec = importlib.util.spec_from_file_location("forge_spell_previews", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.MAX_STEPS, mod.REACH = 900, 12
            self._sim = mod
        return self._sim

    def _stage(self, files: Dict[str, Tuple[str, str]]) -> Path:
        """a folder that looks like the server to the recording engine: copies kept fresh, the changed files on top"""
        root = self.stage or self.repo / "tools" / "forge" / "out" / "spelldraw" / "stage"
        data = self.repo / "server" / "data"
        want = {}
        for src, dst in (("lib", "data/lib"), ("scripts/chaos", "data/scripts/chaos"), ("spells/chaos", "data/spells/scripts/chaos")):
            for folder, _dirs, names in os.walk(data / src, followlinks=True):
                for path in (Path(folder) / n for n in names if n.endswith((".lua", ".csv", ".xml"))):
                    want[root / dst / path.relative_to(data / src)] = path
        for name in ("forms.csv", "awakened.csv"):
            want[root / "data" / "spells" / name] = data / "spells" / name
        laid = {self.repo / rel: new for rel, (_, new) in files.items()}
        for dst, src in want.items():
            st = src.stat()
            if src in laid:
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(laid[src].encode("utf-8"))
                os.utime(dst, ns=(1, 1))
            elif not dst.is_file() or dst.stat().st_mtime_ns != st.st_mtime_ns or dst.stat().st_size != st.st_size:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
                os.utime(dst, ns=(st.st_mtime_ns, st.st_mtime_ns))
        return root

    # ---------------------------------------------------------------- the page's doors
    def preview(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        out = {"problems": p["problems"], "notes": p["notes"], "hits": p["hits"], "t5": p.get("t5"), "changed": sorted(p["files"])}
        if not p["problems"]:
            d = int(body.get("dir", 1) or 0)
            out["play"] = self.play(p, str(body.get("cls") or ""), d if d in (0, 1, 2, 3) else 1)
            out["estimate"] = self.estimate(p, str(body.get("cls") or ""))
        return out

    def _ready(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        if p["problems"]:
            raise SpellDrawError(p["problems"][0])
        if not p["files"]:
            raise SpellDrawError("Nada mudou.")
        return p

    def diff(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._ready(body)
        return {"ok": True, "changed": True, "diff": "\n".join(unified(a, b, rel) for rel, (a, b) in p["files"].items()), "sha": self._sign(p), "validation": {"ok": True, "errors": [], "warnings": []}}

    @staticmethod
    def _sign(p: Dict[str, Any]) -> str:
        return digest("\0".join(f"{rel}\0{a}\0{b}" for rel, (a, b) in sorted(p["files"].items())))

    def save(self, body: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            p = self._ready(body)
            if body.get("sha") != self._sign(p):
                raise SpellDrawError("Os arquivos mudaram desde a comparação. Veja a diferença de novo.")
            entry = self._write({rel: new for rel, (_, new) in p["files"].items()}, p["info"]["namePt"] or p["info"]["name"])
        self.spells.reload()
        return {"ok": True, "files": sorted(p["files"]), "undo_entry": entry}

    def _write(self, files: Dict[str, str], name: str) -> Dict[str, Any]:
        stamp = time.strftime("%Y%m%d_%H%M%S")
        folder = self.cfg.backups_dir()
        folder.mkdir(parents=True, exist_ok=True)
        rows = []
        for rel, text in files.items():
            path = ensure_under(self.repo / rel, self.repo)
            old = path.read_bytes()
            (folder / f"{stamp}_{path.name}.bak").write_bytes(old)
            rows.append({"path": str(path), "old_bytes": old, "existed": True})
            tmp = path.with_name(path.name + ".forge.tmp")
            tmp.write_bytes(text.encode("utf-8"))
            os.replace(tmp, path)
        return {"kind": "spelldraw", "name": name, "timestamp": stamp, "files": rows}

    def restore(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            for f in entry["files"]:
                ensure_under(Path(f["path"]), self.repo).write_bytes(f["old_bytes"])
        self.spells.reload()
        return {"ok": True, "name": entry["name"], "message": f"Desfeito: {entry['name']}"}

    def _tools(self) -> List[Dict[str, Any]]:
        return [{"label": " ".join((Path(rel).name, *args)), "kind": "gerado", "cmd": [sys.executable, "-I", rel, *args], "cwd": ""} for rel, args in REMAKE]

    def start_try(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the change on a copy of the repository: the generated files made again, then every check that reads a spell"""
        p = self._ready(body)
        lua, checks = self._lua(), []
        for kind, rel, *args in CHECKS:
            if (self.repo / ("server" if kind == "lua" else "") / rel).is_file():
                checks.append({"label": " ".join((rel, *args)), "kind": "teste", "cmd": [lua, rel] if kind == "lua" else [sys.executable, "-I", rel, *args], "cwd": "server" if kind == "lua" else ""})
        return self.configs.try_files(p["files"], checks, f"Testar {p['info']['name']}", tuple(self._tools()))

    def start_remake(self, undo: Any) -> Dict[str, Any]:
        """the files made from the spells, made again in the repository; undo takes them back"""
        def run(rec: JobRecord) -> None:
            before = {rel: (self.repo / rel).read_bytes() for rel in REMADE if (self.repo / rel).is_file()}
            rows = []
            for c in self._tools():
                if not rec.cancel_requested:
                    rows += self.configs._side_by_side(rec, self.repo, [c])
            moved = [{"path": str(self.repo / rel), "old_bytes": old, "existed": True} for rel, old in before.items() if (self.repo / rel).read_bytes() != old]
            if moved:
                undo("spelldraw", {"kind": "spelldraw", "name": "arquivos gerados das magias", "files": moved, "timestamp": time.strftime("%Y%m%d_%H%M%S")})
            rec.result = {"checks": rows, "moved": [str(Path(f["path"]).relative_to(self.repo)) for f in moved]}
            rec.status = "canceled" if rec.cancel_requested else "failed" if any(q["status"] == "failed" for q in rows) else "passed"
        return self.jobs.start(kind="spelldraw:remake", label="Refazer os arquivos das magias", runner=run, assignee="forge-spelldraw")

    def _read(self, rel: str) -> str:
        return (self.repo / rel).read_bytes().decode("utf-8")


def info_classes(entry: Dict[str, Any]) -> List[str]:
    return [v for v in entry["vocations"] if v] or ["Warrior"]
