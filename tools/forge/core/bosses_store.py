"""The boss fight editor (O1080): the profiles of boss_mechanics_config.lua as phases, marked attacks, special attacks and helpers. The fight
is played by the server's own rules (bossplay.lua over boss_mechanics_core.lua). One save moves the profile and the pt-BR words of its
warnings together. Nothing here runs in the game."""
from __future__ import annotations

import json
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
from .config import ForgeConfig, ensure_under
from .configs_store import ConfigsStore, compiles, digest, unified
from .texts_store import TextsStore, _lua_unescape

NAME = "boss_mechanics_config.lua"
REL = f"server/data/scripts/chaos/{NAME}"
WORDS = "server/data/scripts/chaos/i18n_strings.lua"
ELEMENTS = ("physical", "fire", "ice", "energy", "earth", "death", "holy")
TOTEM = "WARD"  # the config's own name for the immobile totem
# (lowest, highest, whole number)
N = {"share": (0.01, 0.6, 0), "radius": (1, 8, 1), "length": (2, 30, 1), "spread": (1, 10, 1), "halfWidth": (0, 6, 1), "inner": (1, 14, 1), "outer": (2, 20, 1),
     "count": (1, 20, 1), "perPlayer": (0, 3, 0), "maxCount": (1, 40, 1), "onPlayers": (0, 10, 1), "followMs": (500, 4000, 1), "safe": (1, 5, 1), "warnMs": (1500, 3000, 1),
     "minTier": (1, 25, 1), "at": (0.01, 0.99, 0), "below": (0.01, 1, 0), "health": (1, 10 ** 9, 1), "healthPerExtra": (0, 5, 0), "perAdd": (0.0001, 1, 0), "reduce": (0.05, 1, 0),
     "cost": (0, 1, 0), "every": (5000, 300000, 1), "firstMs": (0, 300000, 1), "hideMs": (1500, 10000, 1), "total": (0.05, 5, 0), "min": (1, 40, 1), "missShare": (0.05, 1, 0),
     "channelMs": (3000, 30000, 1), "totemHealth": (1, 10 ** 8, 1), "totemPerExtra": (0, 5, 0), "totemMaxPlayers": (1, 100, 1),
     "perStack": (0.005, 0.5, 0), "max": (1, 50, 1), "everyMs": (250, 20000, 1), "decayMs": (500, 60000, 1), "perMin": (0.01, 5, 0), "maxMult": (1, 10, 0)}
MARK = ("key", "label", "kind")
ALL = ("share", "warnMs", "phases", "below", "minTier", "groupOnly", "hit", "fallback", "tip")
SHAPE = {"circle": ("radius",), "cone": ("length", "spread"), "line": ("halfWidth", "length"), "ring": ("inner", "outer"), "cross": ("halfWidth",),
         "puddles": ("count", "perPlayer", "maxCount", "onPlayers", "radius"), "follow": ("radius", "followMs"), "marks": ("radius",), "half": (), "lines": ("count",), "eye": ("safe",)}
SPECIAL = {"channel": ("channelMs", "totemType", "totemName", "totemHealth", "totemPerExtra", "totemMaxPlayers", "share"),
           "soak": ("radius", "total", "min", "missShare"), "los": ("hideMs", "share", "pillars")}
MODE = {"immune": (), "shield": ("reduce",), "empower": ("perAdd",), "heal": ("perAdd",)}
FIELDS = {
    "telegraphs": lambda r: MARK + SHAPE.get(r.get("kind"), ()) + ALL,
    "timed": lambda r: MARK + SPECIAL.get(r.get("kind"), ()) + ("every", "firstMs", "below", "phases", "minTier", "groupOnly", "hit", "fallback", "text", "tip"),
    "adds": lambda r: ("at", "mode") + MODE.get(r.get("mode"), ()) + ("cost", "phases", "minTier", "groupOnly", "type", "name", "count", "perPlayer", "health", "healthPerExtra", "text", "doneText", "tip"),
    "phases": lambda r: ("at", "element", "hit", "fallback", "text"),
    "debuff": lambda r: ("key", "label", "perStack", "max", "everyMs", "decayMs", "tip"),
    "softEnrage": lambda r: ("at", "perMin", "maxMult", "text"),
}
LISTS = ("phases", "telegraphs", "timed", "adds")
MOST = {"phases": 4, "telegraphs": 8, "timed": 6, "adds": 6}
TEXTS = ("text", "doneText")
MECHANICS = {"label": "tools/forge/gen_mechanics.py", "kind": "gerado", "cmd": [sys.executable, "-I", "tools/forge/gen_mechanics.py"], "cwd": ""}
SAY = {"label": "Falta o nome curto do chefe.", "size": "O corpo do chefe é 1, 2 ou 4.", "few": "Uma luta precisa de duas mecânicas ou mais.", "key": "Falta a chave.",
       "twice": "A chave {} aparece duas vezes.", "shape": "Tipo desconhecido.", "share": "O dano fica entre 1% e 60% da vida.", "words": "Falta um nome, um aviso ou a dica.",
       "mode": "Efeito dos ajudantes desconhecido.", "at": "A vida em que começa fica entre 1% e 99%.", "slowadds": "Um jogador sozinho leva {} s nos ajudantes. O limite é 45 s.",
       "boss": "O aviso precisa dizer o chefe: escreva %s no lugar do nome.", "sololone": "Esta luta é para um jogador: o círculo não pode pedir dois.",
       "solosoak": "Sozinho no círculo, o jogador perde mais de 60% da vida.", "solototem": "Um jogador sozinho leva {} s no totem, mais de 60% do tempo.",
       "order": "As fases descem: cada uma começa com menos vida que a anterior.", "nophase": "A fase {} não existe."}
PLACE = {"telegraphs": "Ataque", "timed": "Golpe especial", "adds": "Ajudantes", "phases": "Fase"}


class BossError(ValueError):
    pass


def written(v: Any, tabs: int) -> str:
    """a new row the way this config writes one: its fields packed in lines, one tab deeper from the second on"""
    if isinstance(v, dict) and "$" in v:
        return TOTEM
    if isinstance(v, list) and v and isinstance(v[0], dict):
        return "{\n" + ",\n".join("\t" * (tabs + 1) + written(r, tabs + 1) for r in v) + "\n" + "\t" * tabs + "}"
    if not isinstance(v, dict):
        return lua_tree.to_lua(v)
    lines, line = [], ""
    for k, q in v.items():
        part = f"{k} = {written(q, tabs)}"
        if line and len(line) + len(part) + 4 * tabs > 112:
            lines.append(line)
            line = ""
        line += (", " if line else "") + part
    return "{" + (",\n" + "\t" * (tabs + 1)).join([*lines, line]) + "}"


def new_profile(v: Dict[str, Any], tabs: int) -> str:
    """a whole fight: the short fields on the first line, every list on its own"""
    short = ", ".join(f"{k} = {written(q, tabs)}" for k, q in v.items() if not isinstance(q, (dict, list)))
    rest = [f"{k} = {written(q, tabs + 1)}" for k, q in v.items() if isinstance(q, (dict, list))]
    return "{\n" + ",\n".join("\t" * (tabs + 1) + s for s in [short, *rest]) + "\n" + "\t" * tabs + "}"


def names_boss(text: str) -> bool:
    return text.count("%s") == 1 and not re.search(r"%(?!s)", text)


class BossesStore:
    def __init__(self, cfg: ForgeConfig, monsters: Any, configs: ConfigsStore) -> None:
        self.cfg, self.monsters, self.configs, self.jobs = cfg, monsters, configs, configs.jobs
        self.repo = cfg.resolved_repo_dir()
        self.texts = TextsStore(cfg)
        self.lock = threading.RLock()
        self._names: Optional[Dict[str, Any]] = None

    # ---------------------------------------------------------------- reading
    def _read(self, rel: str) -> str:
        return (self.repo / rel).read_bytes().decode("utf-8")

    @staticmethod
    def _profiles(text: str) -> lua_tree.Node:
        for n in lua_tree.parse(text).walk():
            if n.key == "profiles" and n.kind == "table":
                return n
        raise BossError(f"Não achei os perfis em {NAME}.")

    def _monster(self, key: str) -> Optional[Dict[str, Any]]:
        rows = [m for m in self.monsters.list_summary() if m["name"].lower() == key]
        return next((m for m in rows if m["source"] == "xml"), rows[0] if rows else None)

    def _pt(self) -> Dict[str, str]:
        self.texts.reload()
        return {_lua_unescape(r["key"]) if "\\" in r["key"] else r["key"]: r.get("pt", "") for r in self.texts.entries.get("server") or []}

    def names(self) -> Dict[str, Any]:
        with self.lock:
            if self._names is None:
                self._names = self._ask("names")
            return self._names

    def overview(self) -> Dict[str, Any]:
        text = self._read(REL)
        rows, have = [], set()
        for n in self._profiles(text).items:
            p = lua_tree.plain(n, text)
            m = self._monster(n.key) or {}
            have.add(n.key)
            rows.append({"key": n.key, "name": m.get("name") or p.get("label", n.key), "level": m.get("level", 0) or (p.get("fair") or {}).get("refLevel", 0), "look": m.get("look_type", 0),
                         "id": m.get("id", ""), "count": sum(len(p.get(k) or []) for k in LISTS), "own": bool(p.get("ownTelegraphs"))})
        free = [{"key": m["name"].lower(), "name": m["name"], "level": m["level"], "id": m["id"], "look": m["look_type"]} for m in self.monsters.list_summary()
                if m["is_boss"] and m["source"] == "xml" and m["name"].lower() not in have]
        return {"bosses": sorted(rows, key=lambda r: (r["level"], r["name"])), "free": sorted(free, key=lambda r: (r["level"], r["name"]))}

    def detail(self, key: str) -> Dict[str, Any]:
        text, key = self._read(REL), str(key or "").lower()
        node = self._profiles(text).child(key)
        m = self._monster(key)
        if node is None and (m is None or not m["is_boss"]):
            raise KeyError("Este monstro não é chefe. Marque a flag isboss na ficha dele antes.")
        profile = lua_tree.plain(node, text) if node else self._fresh(m)
        pt = self._pt()
        words = {t: pt.get(t, "") for t in self._said(profile)}
        return {"key": key, "new": node is None, "name": m["name"] if m else profile["label"], "monster": m, "profile": profile, "words": words, "names": self.names(),
                "schema": {"numbers": {k: list(v) for k, v in N.items()}, "shape": SHAPE, "special": SPECIAL, "mode": MODE, "elements": ELEMENTS, "most": MOST},
                "auto": not re.search(r"profile_|_guardian$", key)}

    def _fresh(self, m: Dict[str, Any]) -> Dict[str, Any]:
        """the first fight of a boss that has none: two attacks and its own numbers as the reference"""
        level = int(m["level"] or 0) or 300
        dps = self.names()["dps"][max(0, min(49, round(level / 50) - 1))]
        label = m["name"].split(",")[0].split(" the ")[0]
        el = next((e for e in ELEMENTS if e == str(m.get("race") or "")), "physical")
        # src-patch 0082: a monster with a level has its file health x (1 + 0.0074 x level)
        health = round(m["health"] * (1 + 0.0074 * int(m["level"] or 0)))
        return {"label": label, "size": 2, "element": el, "difficulty": 0.2, "every": 10000, "fair": {"refLevel": level},
                "telegraphs": [{"key": "slam", "label": "Slam", "kind": "circle", "radius": 3, "share": 0.35, "hit": "blunt_smash", "fallback": "CONST_ME_GROUNDSHAKER", "tip": "Back away from it."},
                               {"key": "sweep", "label": "Sweep", "kind": "cone", "length": 6, "spread": 3, "share": 0.35, "hit": "blunt_smash", "fallback": "CONST_ME_GROUNDSHAKER", "tip": "Step to its side."}],
                "ref": {"health": health, "dps": dps, "uptime": 0.8, "players": 1, "limit": 1800}}

    @staticmethod
    def _said(profile: Dict[str, Any]) -> List[str]:
        rows = [r for k in LISTS for r in profile.get(k) or []] + [profile.get("softEnrage") or {}]
        return list(dict.fromkeys(r[f] for r in rows for f in TEXTS if isinstance(r.get(f), str)))

    # ---------------------------------------------------------------- the server's own rules
    def _ask(self, mode: str, given: Optional[Dict[str, Any]] = None) -> Any:
        exe = shutil.which("luajit") or shutil.which("lua5.3") or shutil.which("lua")
        if not exe:
            raise BossError("Falta o Lua neste computador (luajit ou lua5.3). O editor de chefe usa as regras do próprio servidor.")
        cmd, tmp = [exe, str(Path(__file__).resolve().parent.parent / "bossplay.lua"), mode], None
        if given is not None:
            folder = self.repo / "tools" / "forge" / "out" / "bossplay"
            folder.mkdir(parents=True, exist_ok=True)
            tmp = folder / f"{uuid.uuid4().hex}.lua"
            tmp.write_text("return " + lua_tree.to_lua(given) + "\n", encoding="utf-8")
            cmd.append(str(tmp))
        try:
            r = subprocess.run(cmd, cwd=self.repo / "server", capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise BossError("A luta demorou demais para calcular. Diminua a vida ou o raio.")
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)
        if r.returncode:
            raise BossError(f"As regras do servidor não aceitaram a luta: {(r.stderr or r.stdout).strip()[-300:]}")
        return json.loads(r.stdout)

    # ---------------------------------------------------------------- one change
    def _clean(self, given: Any, old: Dict[str, Any]) -> Dict[str, Any]:
        """the profile of the page with every field known and in bounds; a field the editor does not know stays as the config has it"""
        if not isinstance(given, dict):
            raise BossError("Luta sem dados.")
        fx = self.names()

        def field(where: str, k: str, v: Any, was: Any) -> Any:
            if v == was and was is not None:
                return v
            if k in N:
                lo, hi, whole = N[k]
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
                    raise BossError(f"{where}, {k}: de {lo:g} a {hi:g}.")
                if whole and v != int(v):
                    raise BossError(f"{where}, {k}: número inteiro.")
                return int(v) if float(v).is_integer() else round(float(v), 4)
            if k in ("text", "doneText", "tip", "label", "name", "totemName"):
                s = re.sub(r"\s+", " ", str(v or "")).strip()
                if not 1 <= len(s) <= 220 or any(ord(c) < 32 or ord(c) > 126 for c in s):
                    raise BossError(f"{where}, {k}: texto em inglês, sem acento, de 1 a 220 letras.")
                if k in TEXTS and "%" in s and not names_boss(s):
                    raise BossError(f"{where}: use %s uma vez, no lugar do nome do chefe.")
                return s
            if k == "key":
                if not re.fullmatch(r"[a-z][a-z0-9_]{1,39}", str(v)):
                    raise BossError(f"{where}: chave só com letras minúsculas, números e _.")
                return v
            if k in ("groupOnly",) and isinstance(v, bool):
                return v
            if k == "element" and v in ELEMENTS or k == "hit" and v in fx["hit"] or k == "fallback" and v in fx["stock"] or k == "kind" and (v in SHAPE or v in SPECIAL) or k == "mode" and v in MODE:
                return v
            if k == "phases" and isinstance(v, list) and v and all(isinstance(q, int) and 1 <= q <= MOST["phases"] + 1 for q in v):
                return sorted(set(v))
            if k == "pillars" and isinstance(v, list) and 1 <= len(v) <= 8 and all(isinstance(q, list) and len(q) == 2 and all(isinstance(z, int) and -15 <= z <= 15 for z in q) for q in v):
                return v
            if k in ("type", "totemType"):
                if v == {"$": TOTEM}:
                    return v
                if isinstance(v, str) and any(m["name"] == v for m in self.monsters.list_summary()):
                    return v
                raise BossError(f"{where}: não há monstro com o nome {v}.")
            raise BossError(f"{where}, {k}: valor que o servidor não aceita.")

        def row(kind: str, where: str, r: Any, was: Dict[str, Any]) -> Dict[str, Any]:
            if not isinstance(r, dict):
                raise BossError(f"{where}: sem dados.")
            order, out = FIELDS[kind](r), {}
            for k in [*(k for k in was if k in r or k not in order), *(k for k in order if k not in was)]:  # the order the config has
                if k in order:
                    if r.get(k) is not None and r.get(k) is not False:
                        out[k] = field(where, k, r[k], was.get(k))
                elif k not in FIELDS[kind](was):
                    out[k] = was[k]
            return out

        out: Dict[str, Any] = {}
        for k in [*old, *(k for k in ("label", "size", "radius", "element", "difficulty", "every", "fair", "phases", "telegraphs", "timed", "adds", "softEnrage", "debuff", "ref") if k not in old)]:
            v, was = given.get(k), old.get(k)
            if k in LISTS:
                rows = v or []
                if not isinstance(rows, list) or len(rows) > max(MOST[k], len(was or [])):
                    raise BossError(f"{PLACE[k]}: no máximo {MOST[k]}.")
                name = "key" if k in ("telegraphs", "timed") else "name"
                got = [row(k, f"{PLACE[k]} {i + 1}", r, next((q for q in was or [] if isinstance(r, dict) and q.get(name) == r.get("_was", r.get(name))), {}) if k != "phases" else (was or [{}] * 9)[i] if i < len(was or []) else {}) for i, r in enumerate(rows)]
                if got:
                    out[k] = got
            elif k in ("debuff", "softEnrage"):
                if v:
                    low = (1, 7200) if k == "softEnrage" else None
                    if low and not (isinstance(v.get("at"), (int, float)) and low[0] <= v["at"] <= low[1]):
                        raise BossError("Fúria: começa entre 1 e 7200 segundos.")
                    at = v.get("at")
                    q = row(k, "Fúria" if low else "Acúmulo", {**v, "at": (was or {}).get("at") if low and at == (was or {}).get("at") else 0.5} if low else v, was or {})
                    if low:
                        q["at"] = int(at)
                    out[k] = {f: q[f] for f in [*(f for f in was or {} if f in q), *(f for f in q if f not in (was or {}))]}
            elif k == "size" and v in (1, 2, 4) or k == "element" and v in ELEMENTS:
                out[k] = v
            elif k == "label":
                out[k] = field("Chefe", "label", v, was)
            elif k in ("radius", "difficulty", "every"):
                lo, hi = {"radius": (5, 16), "difficulty": (0, 1), "every": (3000, 60000)}[k]
                if v is None:
                    continue
                if v != was and (isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi or k != "difficulty" and v != int(v)):
                    raise BossError(f"{ {'radius': 'Raio da luta', 'difficulty': 'Dificuldade', 'every': 'Tempo entre ataques'}[k]}: de {lo} a {hi}.")
                out[k] = int(v) if float(v).is_integer() else round(float(v), 3)
            elif k == "fair":
                lv = (v or {}).get("refLevel")
                if not isinstance(lv, int) or not 1 <= lv <= 2500:
                    raise BossError("Nível de referência: de 1 a 2500.")
                out[k] = {**(was or {}), "refLevel": lv}
            elif k == "ref":
                if not v:
                    continue
                got = dict(was or {})
                for f, (lo, hi) in {"health": (1, 10 ** 10), "heal": (0, 10 ** 7), "dps": (1, 10 ** 7), "uptime": (0.2, 1), "players": (1, 50), "limit": (30, 7200)}.items():
                    if v.get(f) is not None and v[f] != got.get(f):
                        if isinstance(v[f], bool) or not isinstance(v[f], (int, float)) or not lo <= v[f] <= hi:
                            raise BossError(f"Referência, {f}: de {lo:g} a {hi:g}.")
                        got[f] = v[f]
                if v.get("solo") is True:
                    got["solo"] = True
                elif "solo" in v:
                    got.pop("solo", None)
                out[k] = got
            elif was is not None:
                out[k] = was
            elif v is not None:
                raise BossError(f"{k}: valor que o servidor não aceita.")
        return out

    @staticmethod
    def _plainly(v: Any) -> Any:
        """for the simulation: the totem's name in place of the config's word for it"""
        if isinstance(v, dict):
            return "Hex Effigy" if set(v) == {"$"} else {k: BossesStore._plainly(q) for k, q in v.items()}
        return [BossesStore._plainly(q) for q in v] if isinstance(v, list) else v

    def _sync(self, text: str, path: List[Any], new: Any) -> str:
        """moves the table at `path` (under `profiles`) to `new`, touching only what differs"""
        def node(t: str) -> lua_tree.Node:
            n = self._profiles(t)
            for p in path:
                n = n.items[p] if isinstance(p, int) else n.child(p)
            return n
        n = node(text)
        old = lua_tree.plain(n, text)
        if old == new:
            return text
        if isinstance(new, dict):
            inner = [k for k in new if type(new[k]) is type(old.get(k)) and isinstance(new[k], (dict, list)) and new[k] != old[k] and "$" not in new[k] and new[k] and old[k]]
            sets = {k: lua_tree.Raw(written(v, lua_tree._tabs(text, n))) if isinstance(v, (dict, list)) else v for k, v in new.items() if k not in inner and old.get(k) != v}
            drops = tuple(k for k in old if k not in new)
            if sets or drops:
                text = lua_tree.fields(text, n.at, sets, drops)
            for k in inner:
                text = self._sync(text, [*path, k], new[k])
            return text
        if not all(isinstance(r, dict) for r in [*old, *new]):
            return text[:n.start] + lua_tree.to_lua(new) + text[n.end:]
        name = lambda r: r.get("key") or r.get("name")
        keep = [name(r) for r in new if name(r) and name(r) in [name(q) for q in old]]
        if len(old) != len(new) or [name(r) for r in old] != [name(r) for r in new]:
            if [name(r) for r in old if name(r) in keep] != keep or not keep:  # another order: the list is written again
                if len(old) == len(new):
                    pass
                else:
                    return text[:n.start] + written(new, lua_tree._tabs(text, n) - 1) + text[n.end:]
            else:
                for i in reversed(range(len(old))):
                    if name(old[i]) not in keep:
                        text = lua_tree.change(text, [{"at": node(text).items[i].at, "op": "del"}])
                for i, r in enumerate(new):
                    if name(r) not in keep:
                        text = lua_tree.change(text, [{"at": node(text).at, "op": "add", "index": i, "row": lua_tree.Raw(written(r, lua_tree._tabs(text, node(text))))}])
        for i, r in enumerate(new):
            text = self._sync(text, [*path, i], r)
        return text

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        key = str(body.get("key") or "").lower()
        d = self.detail(key)
        text = self._read(REL)
        if body.get("sha") and body["sha"] != digest(text):
            raise BossError("O arquivo dos chefes mudou no disco. Abra a luta de novo.")
        old = {} if d["new"] else d["profile"]
        new = self._clean(body.get("profile"), old)
        files: Dict[str, Tuple[str, str]] = {}
        if new != old:
            if d["new"]:
                last = self._profiles(text).items[-1]
                name = key if re.fullmatch(r"[a-z_]\w*", key) else f'[{lua_tree.quote(key)}]'
                moved = text[:last.end] + f",\n\t\t{name} = {new_profile(new, 2)}" + text[last.end:]
            else:
                moved = self._sync(text, [key], new)
            node = self._profiles(moved).child(key)
            if node is None or lua_tree.plain(node, moved) != new:
                raise BossError("A luta não voltou igual do arquivo. Nada foi gravado.")
            wrong = compiles(moved)
            if wrong:
                raise BossError(f"O Lua não aceitou a mudança: {wrong}")
            files[REL] = (text, moved)
        # the pt-BR words of the warnings
        given, have = body.get("words") if isinstance(body.get("words"), dict) else {}, self._pt()
        said, missing = self._said(new), []
        words = now = self._read(WORDS)
        for en in said:
            pt = str(given.get(en, have.get(en, "")) or "").strip()
            if not pt:
                missing.append(en)
            elif pt != have.get(en):
                _, now, v = self.texts._apply_change("server", en, pt, is_new=en not in have, text=now)
                if not v["ok"]:
                    raise BossError(f"Aviso em português: {v['errors'][0]['message']}")
        if now != words:
            files[WORDS] = (words, now)
        return {"key": key, "profile": new, "files": files, "missing": missing, "detail": d}

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the change checked, and a whole fight by the server's rules"""
        p = self.plan(body)
        give = {"profile": self._plainly(p["profile"]), "seed": max(1, int(body.get("seed") or 7))}
        if body.get("players"):
            give["players"] = max(1, min(20, int(body["players"])))
        if body.get("tier"):
            give["tier"] = max(1, min(25, int(body["tier"])))
        got = self._ask("fight", give)
        got["problems"] = [self._say(*q) for q in got["problems"]] + [f"Falta o aviso em português: {t}" for t in p["missing"]]
        b = got.get("balance")
        if b and not b["keeps"]:
            got["problems"].append("As mecânicas alongam a luta mais do que a vida do chefe compensa. Diminua a vida dos ajudantes, ou dê mais tempo entre os golpes.")
        if b and not b["inside"]:
            got["problems"].append("A luta passa do tempo limite.")
        return {**got, "changed": sorted(p["files"])}

    @staticmethod
    def _say(where: str, code: str, a: Any = "") -> str:
        kind, _, i = where.partition("/")
        return (f"{PLACE[kind]} {i}: " if kind in PLACE else "") + SAY[code].format(a)

    def _ready(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p, got = self.plan(body), self.play(body)
        if got["problems"]:
            raise BossError(got["problems"][0])
        if not p["files"]:
            raise BossError("Nada mudou.")
        return p

    @staticmethod
    def _sign(p: Dict[str, Any]) -> str:
        return digest("\0".join(f"{rel}\0{a}\0{b}" for rel, (a, b) in sorted(p["files"].items())))

    def diff(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._ready(body)
        return {"ok": True, "changed": True, "diff": "\n".join(unified(a, b, rel) for rel, (a, b) in p["files"].items()), "sha": self._sign(p), "validation": {"ok": True, "errors": [], "warnings": []}}

    def save(self, body: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            p = self._ready({k: v for k, v in body.items() if k != "sha"})
            if body.get("sha") != self._sign(p):
                raise BossError("Os arquivos mudaram desde a comparação. Veja a diferença de novo.")
            stamp, folder, rows = time.strftime("%Y%m%d_%H%M%S"), self.cfg.backups_dir(), []
            folder.mkdir(parents=True, exist_ok=True)
            for rel, (old, new) in p["files"].items():
                path = ensure_under(self.repo / rel, self.repo)
                (folder / f"{stamp}_{path.name}.bak").write_bytes(old.encode("utf-8"))
                rows.append({"path": str(path), "old_bytes": old.encode("utf-8"), "existed": True})
                tmp = path.with_name(path.name + ".forge.tmp")
                tmp.write_bytes(new.encode("utf-8"))
                os.replace(tmp, path)
        return {"ok": True, "files": sorted(p["files"]), "undo_entry": {"kind": "bossfight", "name": f"Luta: {p['detail']['name']}", "timestamp": stamp, "files": rows}}

    def restore(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            for f in entry["files"]:
                ensure_under(Path(f["path"]), self.repo).write_bytes(f["old_bytes"])
        return {"ok": True, "name": entry["name"], "message": f"Desfeito: {entry['name']}"}

    def start_try(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._ready(body)
        return self.configs.try_files(p["files"], [*self.configs.checks_of(NAME), {**MECHANICS, "cmd": [*MECHANICS["cmd"], "--check"]}], f"Testar a luta de {p['detail']['name']}", self._makers())

    def _makers(self) -> Tuple[Dict[str, Any], ...]:
        return (*self.configs.makers_of(NAME), MECHANICS)

    def start_remake(self, undo: Any) -> Dict[str, Any]:
        return self.configs.start_remake(self._makers(), undo, "bossfight", "Refazer os arquivos dos chefes")
