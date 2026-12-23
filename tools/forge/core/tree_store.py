"""The passive tree editor (O1089): the stats, name, icon, kind, classes, place and links of the nodes of the client's tree, and new ones at
its end. One save writes treedata/nodes.lua, moving only the nodes that changed; the server's tree, the Auto builds, the wiki and the keystone
table are made again after it. What is wrong is said by tree.lua, with the rules of the game's own layout test."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError

DATA = "client/overlay/modules/game_passivetree/treedata"
REL = f"{DATA}/nodes.lua"
IMAGES = "client/overlay/data/images/passivetree"
SHEETS = ("skills", "keystones", "classstart_monk", "classstart_necromancer", "classstart_templar", "classstart_thief", "PSGroupBackground95")
RANKS = {"small": None, "uncommon": "isUncommon", "rare": "isRare", "veryrare": "isVeryRare", "mythic": "isMythic"}
STAT = re.compile(r"[a-z][A-Za-z]{1,39}\Z")
NAME = re.compile(r"[A-Za-z][A-Za-z' -]{1,39}\Z")
MOST = 60  # changed nodes and new ones in one save
SAY = {
    "group": "{n}: o grupo não existe.", "link": "{n} liga ao nó {a}, que não existe.", "undrawn": "A linha de {n} para {a} não aparece no jogo.", "section": "{n} e {a} são de partes diferentes da árvore.",
    "reach": "{n} ficou sem caminho até o início.", "class": "{n}: estas classes não chegam até ele: {a}.", "overlap": "{n} está em cima de {a}.", "near": "{n} está perto demais de {a}, da área das classes.",
    "through": "A linha de {n} para {a} passa por cima de {b}.", "name": "{n} está sem nome.", "empty": "{n} ficou sem atributo.", "flag": "{n}: {a} é o poder de uma keystone. Ele só funciona no nó dela.",
    "stat": "{n}: o servidor não conhece o atributo {a}.", "value": "{n}: {a} vai de mais de 0 até 1000.",
}
WARN = {"big": "{n}: {a} acima do maior nó do mesmo tipo, que hoje dá {b}.", "median": "O valor do meio de {a} muda de {b}. As construções automáticas de todas as classes podem mudar."}


class TreeStore(FilePlan):
    KIND = "tree"
    ACTIONS = ("play", "diff", "try")
    MAKERS_LABEL = "Refazer a árvore do servidor e as construções"

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore) -> None:
        super().__init__(cfg, configs)
        lua = shutil.which("luajit") or shutil.which("lua5.3") or "luajit"
        up = "../" * DATA.count("/") + "../"
        make = lambda label, cmd, cwd: {"label": label, "kind": "gerado", "cmd": cmd, "cwd": cwd}  # noqa: E731
        self.MAKERS = (
            make("server/tools/gen_passivetree_data.lua", [lua, f"{up}server/tools/gen_passivetree_data.lua", f"{up}server/data/scripts/chaos/passivetree_data.lua"], DATA),
            make("server/tools/gen_passive_builds.lua", [lua, "tools/gen_passive_builds.lua"], "server"),
            make("server/tools/gen_starter_builds.lua", [lua, "tools/gen_starter_builds.lua"], "server"),
            make("server/tools/gen_wiki_data.lua", [lua, "tools/gen_wiki_data.lua"], "server"),
            make("server/tools/keystone_model.py", [sys.executable, "-I", "server/tools/keystone_model.py", "--write"], ""),
            make("server/tools/gen_tester_scenarios.py", [sys.executable, "-I", "server/tools/gen_tester_scenarios.py"], ""),
            make("unity/tools/gen_tree_data.lua", [lua, "unity/tools/gen_tree_data.lua"], ""),
        )

    # ---------------------------------------------------------------- reading
    def _lua(self, act: str, text: str = "") -> Dict[str, Any]:
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if not lua:
            raise PlanError("Falta o luajit ou o lua5.3 para ler a árvore.")
        run = subprocess.run([lua, str(Path(__file__).resolve().parent.parent / "tree.lua"), act], cwd=self.repo / "server", input=text.encode("utf-8"), capture_output=True, timeout=60)
        if run.returncode:
            raise PlanError(run.stderr.decode("utf-8", "replace").strip()[-300:])
        return json.loads(run.stdout)

    def overview(self) -> Dict[str, Any]:
        return {**self._lua("view"), "sheets": list(SHEETS), "ranks": list(RANKS)}

    def sheet(self, name: str) -> Path:
        path = self.repo / IMAGES / f"{name}.png"
        if name not in SHEETS or not path.is_file():
            raise KeyError(name)
        return path

    # ---------------------------------------------------------------- the change
    @staticmethod
    def _table(text: str) -> Tuple[str, str, str]:
        """what stands before the table of the nodes, the table, what follows"""
        a, b = text.index("\treturn {") + len("\treturn "), text.rindex("}\nend") + 1
        return text[:a], text[a:b], text[b:]

    @staticmethod
    def _stats(v: Any) -> Dict[str, Any]:
        if not isinstance(v, dict) or len(v) > 8:
            raise PlanError("Atributos: até 8 por nó.")
        out = {}
        for k, n in v.items():
            if not STAT.match(str(k)) or isinstance(n, bool) or not isinstance(n, (int, float)) or abs(n) > 1e6:
                raise PlanError(f"Atributo com valor errado: {str(k)[:40]}.")
            out[str(k)] = int(n) if n == int(n) else round(float(n), 3)
        return out

    @staticmethod
    def _word(v: Any, what: str) -> str:
        if not NAME.match(str(v)):
            raise PlanError(f"{what}: de 2 a 40 letras, em inglês, sem acento.")
        return str(v)

    def _fields(self, e: Dict[str, Any], icons: Set[str], classes: Set[str]) -> Tuple[Dict[str, Any], Tuple[str, ...]]:
        """the edits of the page as the fields of a node: what is written, what is taken out"""
        sets: Dict[str, Any] = {}
        drops: List[str] = []
        if "name" in e:
            sets["name"] = self._word(e["name"], "Nome do nó")
        if "icon" in e:
            if e["icon"] not in icons:
                raise PlanError(f"Desenho desconhecido: {str(e['icon'])[:40]}.")
            sets["icon"] = e["icon"]
        if "s" in e:
            sets["customStats"] = self._stats(e["s"])
        if "m" in e:
            if not isinstance(e["m"], list):
                raise PlanError("Maestria sem dados.")
            sets["masteries"] = [{"name": self._word(q.get("name"), "Nome do efeito"), "customStats": self._stats(q.get("s"))} for q in e["m"]]
        if "classes" in e:
            who = e["classes"]
            if who and (not isinstance(who, list) or not set(who) <= classes):
                raise PlanError("Classe desconhecida.")
            if who and len(set(who)) < len(classes):
                sets["classes"] = list(dict.fromkeys(who))
            else:
                drops.append("classes")
        if "rank" in e:
            if e["rank"] not in RANKS:
                raise PlanError("Tipo de nó desconhecido.")
            drops += [f for f in RANKS.values() if f and f != RANKS[e["rank"]]]
            if RANKS[e["rank"]]:
                sets[RANKS[e["rank"]]] = True
        return sets, tuple(drops)

    @staticmethod
    def _place(x: Any, y: Any, group: List[float]) -> Dict[str, Any]:
        """the client keeps a node as an angle and a distance from the middle of its group"""
        import math
        if not all(isinstance(v, (int, float)) and abs(v) < 20000 for v in (x, y)):
            raise PlanError("Lugar fora da árvore.")
        dx, dy = x - group[0], y - group[1]
        short = lambda v: int(v) if v == int(v) else v  # noqa: E731
        return {"orbitIndex": short(round(math.degrees(math.atan2(dx, -dy)) % 360, 1)), "orbitDist": short(max(1, round(math.hypot(dx, dy), 1)))}

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        old = self._read(REL)
        head, table, tail = self._table(old)
        shift = len("T = ")
        root = lua_tree.parse("T = " + table).items[0]
        view = self._lua("view")
        now = {n["id"]: n for n in view["nodes"]}
        if len(root.items) != len(now) or any(n.keyed for n in root.items):
            raise PlanError("nodes.lua mudou de forma. Abra a página de novo.")
        icons, classes, groups = set(view["icons"]), set(view["classes"]), view["groups"]
        edits = {int(k): dict(v) for k, v in (body.get("nodes") or {}).items() if v}
        added = body.get("added") or []
        links = body.get("links") or {}
        if len(edits) + len(added) + len(links.get("add") or []) + len(links.get("del") or []) > MOST:
            raise PlanError(f"Grave até {MOST} mudanças de cada vez.")
        fresh = {}
        for i, a in enumerate(added):
            if int(a.get("id") or 0) != len(now) + 1 + i:
                raise PlanError("Os nós novos entram em ordem, no fim da lista.")
            fresh[int(a["id"])] = a
        for i in edits:
            if i not in now or now[i]["rank"] == "start":
                raise PlanError(f"O nó {i} não pode mudar.")
        ends: Dict[int, Dict[str, List[int]]] = {}

        def lists(i: int) -> Dict[str, List[int]]:
            if i not in ends:
                if i not in now and i not in fresh:
                    raise PlanError(f"O nó {i} não existe.")
                ends[i] = {"out": list(now[i]["out"]), "inputs": list(now[i]["inputs"])} if i in now else {"out": [], "inputs": []}
            return ends[i]

        def pair(p: Any) -> Tuple[int, int]:
            if not isinstance(p, list) or len(p) != 2 or p[0] == p[1]:
                raise PlanError("Ligação sem as duas pontas.")
            return int(p[0]), int(p[1])

        for a, b in map(pair, links.get("del") or []):
            for i, o in ((a, b), (b, a)):
                for side in lists(i).values():
                    while o in side:
                        side.remove(o)
        for a, b in map(pair, links.get("add") or []):
            if b not in lists(a)["out"] + lists(a)["inputs"]:
                ends[a]["out"].append(b)
                lists(b)["inputs"].append(a)
        spans = []
        for i in sorted(set(edits) | {i for i in ends if i in now}):
            e, node, was = edits.get(i, {}), root.items[i - 1], now[i]
            if "rank" in e and (e["rank"] == was["rank"] or was["rank"] not in RANKS):
                del e["rank"]
            sets, drops = self._fields(e, icons, classes)
            if "x" in e:
                sets.update(self._place(e["x"], e["y"], groups[was["group"] - 1]))
            if i in ends:
                sets.update({k: v for k, v in ends[i].items() if v != was[k]})
            snippet = "T = " + table[node.start - shift:node.end - shift]
            done = lua_tree.fields(snippet, "0", sets, drops)[shift:]
            if done != snippet[shift:]:
                spans.append((node.start - shift, node.end - shift, done))
        for a, b, new in reversed(spans):
            table = table[:a] + new + table[b:]
        for i, a in fresh.items():
            sets, _ = self._fields({**a, "rank": a.get("rank") or "small"}, icons, classes)
            by = next((o for o in ends.get(i, {"inputs": [], "out": []})["inputs"] + ends.get(i, {"out": []})["out"] if o in now), None)
            if by is None or not {"name", "icon", "customStats"} <= set(sets):
                raise PlanError(f"O nó novo {i} precisa de nome, desenho, atributo e uma ligação com a árvore.")
            near = now[by]
            row = {"orbit": 5 if near["orbit"] == 6 else 6, **self._place(a.get("x"), a.get("y"), groups[near["group"] - 1]), "group": near["group"]}
            row.update({k: near[k] for k in ("line",) if near.get(k)})
            row.update({**sets, **ends[i]})
            body_text = ",\n".join(f"\t\t\t{k} = {lua_tree.to_lua(v, 3)}" for k, v in row.items())
            table = table[:-1].rstrip() + ("" if table[:-1].rstrip().endswith(",") else ",") + f"\n\t\t--- {i} ---\n\t\t{{\n{body_text}\n\t\t}},\n" + "}"
        new = head + table + tail
        got = self._lua("check", new)
        names = {n["id"]: f"{n['name']} ({n['id']})" for n in got["nodes"]}

        def said(rows: List[Dict[str, Any]], words: Dict[str, str]) -> List[Dict[str, Any]]:
            out = []
            for r in rows:
                part = lambda v: names.get(int(v), v) if str(v).isdigit() and r["code"] != "big" else (view["stats"].get(v) or {}).get("name", v)  # noqa: E731
                b = r["b"].replace(">", " para ").replace(".", ",") if r["code"] == "median" else part(r["b"])
                out.append({"id": r["id"], "text": words[r["code"]].format(n=names.get(r["id"], r["id"]), a=part(r["a"]), b=b)})
            return out

        bad = said(got["problems"], SAY)
        return {"name": "Árvore de passivas", "files": {REL: (old, new)}, "problems": [q["text"] for q in bad], "rows": bad, "warnings": said(got["warnings"], WARN), "nodes": got["nodes"], "changed": sorted({*edits, *fresh, *ends})}

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the tree with the changes in it: the changed nodes, what is wrong, what to look at"""
        p = self.plan(body)
        old, new = p["files"][REL]
        return {"nodes": [n for n in p["nodes"] if n["id"] in set(p["changed"])], "problems": p["rows"], "warnings": p["warnings"], "changed": old != new}

    # ---------------------------------------------------------------- the trial
    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        out, reads = [], re.compile(r"passivetree_data|passive_builds_data|treedata/|treedata\"")
        for folder, cwd in (("server/tests", "server"), ("client/overlay/modules/game_passivetree", "")):
            for p in sorted((self.repo / folder).glob("*_test.lua")):
                if folder.startswith("client") or reads.search(p.read_text(encoding="utf-8", errors="ignore")):
                    out.append({"label": f"{folder}/{p.name}", "kind": "teste", "cmd": [shutil.which("luajit") or "lua5.3", f"{folder}/{p.name}"[len(cwd) + 1 if cwd else 0:]], "cwd": cwd})
        for m in ("keystone", "class_dps", "survival", "pvp", "guardian", "pack", "tree_jewels", "spell_mastery"):
            out.append({"label": f"server/tools/{m}_model.py", "kind": "modelo", "cmd": [sys.executable, "-I", f"server/tools/{m}_model.py", "--check"], "cwd": ""})
        return out
