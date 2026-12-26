"""Achievements, titles and tales (O1161): the list of achievements with both languages, new ones that wait for a monster, a zone of the campaign or
a tale, every title of the name plate with the system that gives it, and the tales with the achievement of each. feats.lua reads them with the
server's own rules (achievements_core.lua)."""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError
from .texts_store import _lua_unescape

HERE = Path(__file__).resolve().parent.parent
DATA = "server/data/scripts/chaos/achievements_data.lua"
WORDS = "server/data/scripts/chaos/i18n_strings.lua"
POOL = "server/data/scripts/chaos/bounty_pool.lua"
BOSSES = "server/data/monster/boss_names_pt.csv"
POINTS = (5, 10, 15, 25, 50)
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ',.!?:-]{1,39}\Z")
LINE = re.compile(r"[^\"\\<>\x00-\x1f]{4,140}\Z")
PT = re.compile(r"[^\"\\<>\x00-\x1f]{2,160}\Z")
TITLE = re.compile(r"[A-Za-z][A-Za-z' -]{1,23}\Z")
MOST = 400  # the list's own test


class FeatsStore(FilePlan):
    KIND = "feats"
    MAKERS_LABEL = "Refazer o que lê as conquistas"

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, texts: Any, monsters: Any, items: Any, journey: Any) -> None:
        super().__init__(cfg, configs)
        self.texts, self.monsters, self.items, self.journey = texts, monsters, items, journey

    @property
    def MAKERS(self) -> Tuple[Dict[str, Any], ...]:  # type: ignore[override]
        return self.configs.makers_of(Path(DATA).name)

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        lua = shutil.which("luajit") or "lua5.3"
        rows = {c["label"]: c for c in self.configs.checks_of(Path(DATA).name)}
        for n in ("achievements", "i18n"):
            rows[f"server/tests/{n}_test.lua"] = {"label": f"server/tests/{n}_test.lua", "kind": "teste", "cmd": [lua, f"tests/{n}_test.lua"], "cwd": "server"}
        return list(rows.values())

    # ---------------------------------------------------------------- reading
    def _lua(self, given: str = "") -> Dict[str, Any]:
        exe = shutil.which("luajit") or shutil.which("lua5.3")
        if not exe:
            raise PlanError("Falta o luajit ou o lua5.3 para ler as conquistas.")
        r = subprocess.run([exe, str(HERE / "feats.lua"), str(HERE), "given" if given else "-"], cwd=self.repo / "server", input=given.encode("utf-8"), capture_output=True, timeout=60)
        if r.returncode:
            raise PlanError("O servidor não aceitou a lista: " + (r.stderr.decode("utf-8", "replace").strip().splitlines() or ["sem mensagem"])[0][-240:])
        return json.loads(r.stdout.decode("utf-8"))

    def _pt(self) -> Dict[str, str]:
        self.texts.reload()
        return {_lua_unescape(r["key"]): r.get("pt", "") for r in self.texts.entries.get("server") or []}

    def _targets(self) -> Dict[str, List[Dict[str, Any]]]:
        """what an achievement may wait for, by kind"""
        pool = {k: round(float(v)) for k, v in re.findall(r'\{name = "([^"]+)", level = ([\d.]+)', self._read(POOL))}
        mine = {m["name"]: m for m in self.monsters.list_summary()}
        table = self.repo / BOSSES
        rows = csv.reader(q for q in table.read_text(encoding="utf-8").splitlines() if not q.startswith("#")) if table.is_file() else ()
        words = {r[0]: r[1] for r in rows if len(r) > 1 and r[1]}
        return {"monster": sorted(({"key": n, "en": n, "pt": words.get(n, n), "level": pool.get(n) or (mine.get(n) or {}).get("level") or 0} for n in {**pool, **mine}), key=lambda r: (r["level"], r["en"])),
                "zone": [{"key": z["id"], "en": z["en"], "pt": z["pt"], "level": z["level"]} for z in self.journey._zones() if z["kind"] == "hunt"]}

    def overview(self) -> Dict[str, Any]:
        d, pt = self._lua(), self._pt()
        for a in d["list"]:
            a["pt"] = {"name": pt.get(a["name"], ""), "desc": pt.get(a["desc"], "")}
            a["items"] = [{**i, "name": self.items.name_of(i["id"])} for i in a.get("items") or []]
        for c in d["cats"]:
            c["pt"] = pt.get(c["name"], c["name"])
        seen: Dict[str, Dict[str, Any]] = {}
        for t in d["titles"]:
            row = seen.setdefault(t["text"].lower(), {"text": t["text"], "by": []})
            if not any(q["from"] == t["from"] and q.get("id") == t.get("id") for q in row["by"]):
                row["by"].append({k: v for k, v in t.items() if k != "text"})
        d["titles"] = sorted(seen.values(), key=lambda r: r["text"].lower())
        return {**d, "targets": {**self._targets(), "tale": [{"key": t["key"], **t["name"], "level": t.get("level") or 0} for t in d["tales"]]}, "points": list(POINTS)}

    # ---------------------------------------------------------------- writing
    @staticmethod
    def _want(v: Any, rule: "re.Pattern[str]", what: str) -> str:
        v = re.sub(r"\s+", " ", str(v or "")).strip()
        if not rule.match(v):
            raise PlanError(f"{what}: revise o tamanho e os sinais do texto.")
        return v

    def _reward(self, a: Dict[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        gold, items = a.get("gold") or 0, a.get("items") or []
        if isinstance(gold, bool) or not isinstance(gold, int) or not 0 <= gold <= 20_000_000:
            raise PlanError("O ouro da recompensa vai de 0 a 20.000.000.")
        if gold:
            out["gold"] = gold
        if not isinstance(items, list) or len(items) > 6:
            raise PlanError("Uma conquista dá até seis itens.")
        for i in items:
            n, c = (i.get("id"), i.get("count")) if isinstance(i, dict) else (None, None)
            if not isinstance(n, int) or n not in self.items.items or isinstance(c, bool) or not isinstance(c, int) or not 1 <= c <= 100:
                raise PlanError("Escolha um item que existe, de 1 a 100.")
            out.setdefault("items", []).append({"id": n, "count": c})
        return out

    def _words(self, now: str, have: Dict[str, str], en: str, pt: str, mine: bool = False) -> str:
        """the pt-BR of one text; a text another part of the game already uses keeps its words"""
        if have.get(en) == pt:
            return now
        if en in have and not mine:
            raise PlanError(f"O jogo já usa o texto \"{en}\" com a tradução \"{have[en]}\". Use a mesma tradução ou mude o inglês.")
        _, now, v = self.texts._apply_change("server", en, pt, is_new=en not in have, text=now)
        if not v["ok"]:
            raise PlanError(f"Texto em português: {v['errors'][0]['message']}")
        have[en] = pt
        return now

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        edit, add, drop = body.get("edit") or {}, body.get("add") or [], body.get("drop") or []
        if not isinstance(edit, dict) or not isinstance(add, list) or not isinstance(drop, list) or len(add) > 20:
            raise PlanError("Nada para gravar.")
        d, have = self._lua(), self._pt()
        rows, cats = {a["id"]: a for a in d["list"]}, {c["key"] for c in d["cats"]}
        old, was = self._read(DATA), self._read(WORDS)
        text, words = old, was

        def table() -> lua_tree.Node:
            return next(n for n in lua_tree.parse(text).items if n.key == "return")

        def row(i: str) -> lua_tree.Node:
            return next(q for q in table().child("list").items if q.kind == "table" and q.child("id") is not None and q.child("id").value == i)  # type: ignore[union-attr]

        def common(a: Dict[str, Any]) -> Dict[str, Any]:
            out = {"name": self._want(a.get("name"), NAME, "Nome em inglês"), "desc": self._want(a.get("desc"), LINE, "Frase em inglês")}
            if a.get("points") not in POINTS or isinstance(a.get("points"), bool):
                raise PlanError("Os pontos são 5, 10, 15, 25 ou 50.")
            out["points"] = a["points"]
            return out

        def tail(a: Dict[str, Any], out: Dict[str, Any]) -> None:
            if a.get("title"):
                out["title"] = self._want(a["title"], TITLE, "Título, em inglês, com até 24 letras")
            if a.get("hidden"):
                out["hidden"] = True

        def target(v: Any) -> int:
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 1_000_000:
                raise PlanError("A quantidade vai de 1 a 1.000.000.")
            return v
        for i, a in edit.items():
            if i not in rows or not isinstance(a, dict):
                raise PlanError("Essa conquista não existe mais. Abra a página de novo.")
            r = rows[i]
            sets, drops = common(a), []
            extra: Dict[str, Any] = {}
            tail(a, extra)
            drops += [k for k in ("title", "hidden") if k not in extra]
            if not r.get("all") and (r.get("watch") or {}).get("kind") not in ("zone", "tale"):
                t = target(a.get("target", 1))
                if t != (r.get("target") or 1):
                    sets["target"] = t
            new, before = self._reward(a), {k: v for k, v in (("gold", r.get("gold")), ("items", r.get("items"))) if v}
            if new != before:
                if r["kept"]:
                    raise PlanError("A recompensa desta conquista traz uma aparência e só muda no arquivo.")
                if new:
                    sets["reward"] = new
                else:
                    drops.append("reward")
            text = lua_tree.fields(text, row(i).at, {**sets, **extra}, tuple(drops))
            for k in ("name", "desc"):
                words = self._words(words, have, sets[k], self._want((a.get("pt") or {}).get(k), PT, "Texto em português"), sets[k] == r[k])
        for i in drop:
            r = rows.get(i)
            if r is None or not r.get("watch"):
                raise PlanError("Só uma conquista feita aqui pode sair da lista.")
            text = lua_tree.change(text, [{"at": row(i).at, "op": "del"}])
            text = lua_tree.fields(text, table().child("retired").at, {i: r["points"]})  # type: ignore[union-attr]
        taken = {*rows, *(q.key for q in table().child("retired").items)}  # type: ignore[union-attr]
        targets: Dict[str, set] = {}
        for a in add:
            if not isinstance(a, dict):
                raise PlanError("Nada para gravar.")
            first = common(a)
            kind, key = a.get("kind"), str(a.get("key") or "")
            if not targets:
                o = self._targets()
                targets = {**{k: {q["key"] for q in v} for k, v in o.items()}, "tale": {t["key"] for t in d["tales"]}}
            if kind not in targets or key not in targets[kind]:
                raise PlanError("Escolha o monstro, a zona ou o conto da conquista nova.")
            if a.get("cat") not in cats:
                raise PlanError("Escolha a categoria.")
            base = re.sub(r"[^a-z0-9]+", "_", first["name"].lower()).strip("_")[:38]
            i, n = base, 2
            while i in taken:
                i, n = f"{base}_{n}", n + 1
            taken.add(i)
            new = {"id": i, "cat": a["cat"], **first, "watch": {kind: key}}
            if kind == "monster" and target(a.get("target", 1)) > 1:
                new["target"] = a["target"]
            tail(a, new)
            reward = self._reward(a)
            if reward:
                new["reward"] = reward
            text = lua_tree.change(text, [{"at": table().child("list").at, "op": "add", "row": new}])  # type: ignore[union-attr]
            for k in ("name", "desc"):
                words = self._words(words, have, first[k], self._want((a.get("pt") or {}).get(k), PT, "Texto em português"))
        after = self._lua(text) if text != old else d
        problems = list(after["problems"])
        if len(after["list"]) > MOST:
            problems.append(f"A lista vai até {MOST} conquistas.")
        names = [a["name"].lower() for a in after["list"]]
        twin = next((n for n in names if names.count(n) > 1), None)
        if twin:
            problems.append(f"Duas conquistas com o mesmo nome: {twin}.")
        return {"files": {DATA: (old, text), WORDS: (was, words)}, "problems": problems, "name": "Conquistas"}
