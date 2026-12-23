"""Loot in bulk (O1084): items of ours that nobody drops handed out to monsters by level and theme. One save writes
forge_loot_config.lua (who drops what) and the prices in item_price_rules.csv. What the plan does to the gold of an hour is computed by the
server's own rules (lootplan.lua over forge_loot_core.lua). Nothing here runs in the game."""
from __future__ import annotations

import csv
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError

NAME = "forge_loot_config.lua"
REL = f"server/data/scripts/chaos/{NAME}"
SELL = "server/data/scripts/chaos/sell_prices.lua"
PRICES = "server/data/items/item_price_rules.csv"
WORLD = "server/tools/areaplan/world/examples/campaign_world.json"
NOTE = "Forge loot (O1084)"
LONE = "gear"  # the category of the weapons and armour that nobody hands out
# which monster families a category goes to by itself (server/data/monster/monster_families.csv)
THEMES = {
    "undead": ["undead", "ghost"], "bone": ["undead", "beast"], "demon": ["demon", "fire"], "sigil": ["demon", "ghost", "humanoid"], "relic": ["undead", "ghost", "humanoid", "golem"],
    "scroll": ["humanoid", "undead"], "craft": ["beast", "insect", "humanoid"], "loot": ["beast", "insect", "slime", "earth"], "gem": ["golem", "earth", "ice", "energy", "dragon"],
    "treasure": ["dragon", "humanoid"], "potion": ["humanoid", "slime"], "mace": ["humanoid", "golem", "undead"], "staff": ["humanoid", "ghost"], "armour": ["humanoid", "golem"], LONE: ["humanoid", "golem"],
}
CATEGORY = {"undead": "Restos de mortos-vivos", "bone": "Crânios e ossos", "demon": "Restos de demônios", "sigil": "Sigilos", "relic": "Relíquias", "scroll": "Pergaminhos", "craft": "Materiais de ofício", "loot": "Restos de criaturas",
            "gem": "Pedras e minérios", "treasure": "Tesouros", "potion": "Frascos", "mace": "Maças e martelos", "staff": "Cajados", "armour": "Peças de armadura", LONE: "Equipamentos que ninguém entrega", "forge": "Itens do montador"}
SAY = {"twice": "{m} aparece duas vezes.", "level": "{m} não tem nível.", "many": "{m}: de 1 a {v} itens.", "again": "{m}: o item {i} aparece duas vezes.", "chance": "{m}: a chance de {i} vai de {v} a 100000.",
       "count": "{m}: {i} vem de 1 a 100 por vez.", "price": "Falta o preço de {i}.", "gold": "{m} passaria do limite: os itens novos somam {v}% do ouro da hora."}


class LootPlanStore(FilePlan):
    KIND = "lootplan"
    ACTIONS = ("play", "suggest", "diff", "try")
    MAKERS = ({"label": "server/tools/gen_item_prices.py", "kind": "gerado", "cmd": [sys.executable, "-I", "server/tools/gen_item_prices.py"], "cwd": ""},)
    MAKERS_LABEL = "Refazer a tabela de preços"

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, monsters: Any, lone: Callable[[], List[Tuple[int, str, int]]]) -> None:
        super().__init__(cfg, configs)
        self.monsters, self.lone = monsters, lone  # lone: the gear nobody hands out (health_store.py)
        self._levels: Optional[Dict[str, Dict[str, Any]]] = None

    # ---------------------------------------------------------------- reading
    def _lua(self, *args: str, text: str = "") -> List[List[str]]:
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if not lua:
            raise PlanError("Falta o luajit ou o lua5.3 para fazer a conta do ouro.")
        run = subprocess.run([lua, str(Path(__file__).resolve().parent.parent / "lootplan.lua"), *args], cwd=self.repo / "server", input=text, capture_output=True, text=True, encoding="utf-8", timeout=60)
        if run.returncode:
            raise PlanError(run.stderr.strip()[-300:])
        return [q.split("\t") for q in run.stdout.split("\n") if q]

    def config(self) -> Dict[str, Any]:
        text = self._read(REL)
        d = lua_tree.plain(next(n for n in lua_tree.parse(text).walk() if n.kind == "table" and n.child("maxShare") is not None), text)
        d["rows"] = [{"monster": r["monster"], "items": [[*it[:2], it[2] if len(it) > 2 else 1] for it in r["items"]]} for r in d.get("rows") or []]
        return d

    def _rules(self) -> Dict[int, int]:
        return {int(r["id"]): int(r["price"] or 0) for r in csv.DictReader(q for q in self._read(PRICES).splitlines() if q and not q.startswith("#"))}

    def _known(self) -> Dict[int, int]:
        """what an NPC pays today, a price of the rules first"""
        return {**{int(i): int(p) for i, p in re.findall(r"\[(\d+)\] = (\d+)", self._read(SELL))}, **{i: p for i, p in self._rules().items() if p}}

    def catalog(self) -> Dict[int, Dict[str, Any]]:
        """the items this tool may hand out: the loot pictures of the pairs, the gear nobody hands out, the items of the object assembler"""
        out: Dict[int, Dict[str, Any]] = {}
        for p in sorted((self.repo / "server/data/lib").glob("chaos_loot_icons*_ids.lua")):
            text = p.read_text(encoding="utf-8")
            pair = int(re.search(r"^M\.PAIR = (\d+)", text, re.M).group(1))  # type: ignore[union-attr]
            for sid, body in re.findall(r"\{id = (\d+), (.*?)\}", text):
                f = dict(re.findall(r'(\w+) = "?([^",]+)"?', body))
                out[int(sid)] = {"id": int(sid), "name": f["name"], "pt": f["namePt"], "category": f["category"], "level": int(f.get("level", 0)), "gear": f.get("kind") == "club", "pair": pair}
        for sid, name, level in self.lone():
            out.setdefault(sid, {"id": sid, "name": name, "pt": "", "category": LONE, "level": level, "gear": True, "pair": 0})
        for i in {it[0] for r in self.config()["rows"] for it in r["items"]} - set(out):  # gear handed out here is no longer without a giver
            out[i] = {"id": i, "name": self.monsters.items.name_of(i), "pt": "", "category": LONE, "level": 0, "gear": True, "pair": 0}
        path = self.repo / "server/data/items/forge_objects.csv"
        for r in csv.DictReader(q for q in path.read_text(encoding="utf-8").splitlines() if q and not q.startswith("#")) if path.is_file() else ():
            if int(r["otb_flags"] or 0) & 32:  # can be picked up
                out[int(r["server_id"])] = {"id": int(r["server_id"]), "name": r["name"], "pt": r["name_pt"], "category": "forge", "level": 0, "gear": False, "pair": int(r["pair"])}
        return out

    def targets(self) -> Dict[str, Dict[str, Any]]:
        """every monster that can take a row: hunt monsters and bosses with a level"""
        if self._levels is None:
            self._levels = {q[1].lower(): {"name": q[1], "level": round(float(q[2])), "boss": q[3] == "true", "look": int(q[4])} for q in self._lua("levels")}
        text = (self.repo / WORLD).read_text(encoding="utf-8") if (self.repo / WORLD).is_file() else ""
        world = {q.lower() for q in re.findall(r'"([^"\n]{3,60})"', text)}
        out = {k: {**e, "family": self.monsters.families.get(k, ""), "world": k in world, "id": ""} for k, e in self._levels.items()}
        for m in self.monsters.list_summary():
            key = m["name"].lower()
            if key in out:
                out[key]["id"] = m["id"]
            elif m["level"] > 0 and m["source"] == "xml" and m["experience"] and (m["is_boss"] or key in world):
                out[key] = {"name": m["name"], "level": m["level"], "boss": m["is_boss"], "look": m["look_type"], "family": m["family"], "world": key in world, "id": m["id"]}
        return out

    def reload(self) -> None:
        self._levels = None

    def overview(self) -> Dict[str, Any]:
        cfg, cat, known = self.config(), self.catalog(), self._known()
        used: Dict[int, int] = {}
        for r in cfg["rows"]:
            for it in r["items"]:
                used[it[0]] = used.get(it[0], 0) + 1
        elsewhere = self._elsewhere(set(cat))
        items = [{**c, "used": used.get(i, 0), "elsewhere": i in elsewhere, "price": known.get(i) or 0} for i, c in sorted(cat.items())]
        cats = [{"key": k, "title": t, "theme": THEMES.get(k, []), "count": sum(1 for c in items if c["category"] == k)} for k, t in CATEGORY.items()]
        monsters = sorted(self.targets().values(), key=lambda m: (m["level"], m["name"]))
        return {"items": items, "categories": [c for c in cats if c["count"]], "families": sorted({m["family"] for m in monsters if m["family"]}), "monsters": monsters, "rows": cfg["rows"],
                "maxShare": cfg["maxShare"], "maxItems": cfg["maxItems"], "minChance": cfg["minChance"]}

    def _elsewhere(self, ids: Set[int]) -> Set[int]:
        """the ones that drop without this tool"""
        gear = self.repo / "server/data/items/loot_icons2_gear.csv"  # the staffs and armour of pair 113 drop with the item packs (O1103)
        found: Set[int] = {int(r["server_id"]) for r in csv.DictReader(gear.read_text(encoding="utf-8").splitlines())} if gear.is_file() else set()
        for name in ("brews_config.lua", "vaultkeys_config.lua"):  # the flasks and keys drop by their own scripts (O1104)
            path = self.repo / "server/data/scripts/chaos" / name
            found |= {int(q) for q in re.findall(r"\b5[01]\d{3}\b", path.read_text(encoding="utf-8"))} if path.is_file() else set()
        for x in (self.repo / "server/data/monster/monsters/chaos").rglob("*.xml"):
            found |= {int(q) for q in re.findall(r'<item\b[^>]*\bid="(\d+)"', x.read_text(encoding="utf-8", errors="replace"))}
        return found & ids

    # ---------------------------------------------------------------- the plan
    @staticmethod
    def _int(v: Any, what: str) -> int:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v):
            raise PlanError(f"{what}: um número inteiro.")
        return int(v)

    def _clean(self, given: Any, cat: Dict[int, Dict[str, Any]], who: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not isinstance(given, list) or len(given) > 2000:
            raise PlanError("Plano sem dados.")
        rows = []
        for r in given:
            if not isinstance(r, dict) or not isinstance(r.get("items"), list):
                raise PlanError("Plano sem dados.")
            if not r["items"]:
                continue
            m = who.get(str(r.get("monster") or "").lower())
            if not m:
                raise PlanError(f"Monstro desconhecido: {str(r.get('monster'))[:60]}.")
            its = []
            for it in r["items"]:
                if not isinstance(it, list) or not 2 <= len(it) <= 3:
                    raise PlanError(f"{m['name']}: item sem dados.")
                i = self._int(it[0], m["name"])
                if i not in cat:
                    raise PlanError(f"{m['name']}: o item {i} não é desta lista.")
                its.append([i, self._int(it[1], f"{m['name']}, chance"), self._int(it[2] if len(it) > 2 else 1, f"{m['name']}, quantidade")])
            rows.append({"monster": m["name"], "level": m["level"], "boss": m["boss"], "items": sorted(its)})
        return sorted(rows, key=lambda r: (r["level"], r["monster"]))

    @staticmethod
    def _rows_text(rows: List[Dict[str, Any]], cat: Dict[int, Dict[str, Any]]) -> str:
        out = []
        for r in rows:
            its = ", ".join("{" + f"{i}, {c}, {n}" + (', "gear"' if cat[i]["gear"] else "") + "}" for i, c, n in r["items"])
            out.append(f"\t\t{{monster = {lua_tree.quote(r['monster'])}, level = {r['level']}, {'boss = true, ' if r['boss'] else ''}items = {{{its}}}}}")
        return "\trows = {\n" + ",\n".join(out) + ("\n" if out else "") + "\t}\n}\n"

    def _text(self, rows: List[Dict[str, Any]], cat: Dict[int, Dict[str, Any]]) -> str:
        now = self._read(REL)
        return now[:now.index("\trows = {\n")] + self._rows_text(rows, cat)

    def _sum(self, text: str, prices: Dict[int, int]) -> Dict[str, List[List[str]]]:
        got: Dict[str, List[List[str]]] = {"fault": [], "sum": [], "unit": []}
        for q in self._lua(text=text + "\n--PRICES--\n" + "\n".join(f"{i} {p}" for i, p in prices.items())):
            got[q[0]].append(q[1:])
        return got

    def _priced(self, body: Dict[str, Any], rows: List[Dict[str, Any]], text: str) -> Tuple[Dict[int, int], Dict[str, List[List[str]]]]:
        """the price of every item of the plan: the page's, the saved one, else the one that adds `share` percent to the hour of its weakest taker"""
        given = body.get("prices") if isinstance(body.get("prices"), dict) else {}
        share = float(body.get("share") or 1)
        if not 0.05 <= share <= 5:
            raise PlanError("A parte do ouro por item vai de 0,05 a 5.")
        known, prices, ids = self._known(), {}, {it[0] for r in rows for it in r["items"]}
        for i in ids:
            p = self._int(given.get(str(i)) or known.get(i) or 0, f"Preço de {i}")
            if p < 0 or p > 1_000_000:
                raise PlanError("O preço vai de 1 a 1.000.000 de ouro.")
            if p:
                prices[i] = p
        got = self._sum(text, prices)
        if len(prices) < len(ids):
            hour, best = {q[0]: float(q[5]) for q in got["sum"]}, {}
            for mon, i, gold in got["unit"]:
                if int(i) not in prices and float(gold) > 0:
                    best[int(i)] = min(best.get(int(i), 1e12), hour[mon] * share / 100 / float(gold))
            most = self.config()["maxShare"]
            for _ in range(4):  # a monster with many new items: their prices go down until its hour stays under the limit
                prices.update({i: max(1, self._nice(p)) for i, p in best.items()})
                got = self._sum(text, prices)
                over = {q[0]: float(q[4]) / most for q in got["sum"] if float(q[4]) > most}
                if not over:
                    break
                cut: Dict[int, float] = {}
                for r in rows:
                    for it in r["items"] if r["monster"] in over else ():
                        cut[it[0]] = max(cut.get(it[0], 1), over[r["monster"]] * 1.02)
                best = {i: p / cut.get(i, 1) for i, p in best.items()}
        return prices, got

    def _nice(self, v: float) -> int:
        """two digits, never above"""
        n = int(min(v, 1_000_000))
        step = 10 ** max(0, len(str(n)) - 2)
        return n // step * step

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        cat, who = self.catalog(), self.targets()
        rows = self._clean(body.get("rows"), cat, who)
        text = self._text(rows, cat)
        prices, got = self._priced(body, rows, text)
        label = lambda i: cat[int(i)]["pt"] or cat[int(i)]["name"] if int(i) in cat else str(i)  # noqa: E731
        problems = [SAY[code].format(m=mon, i=label(i), v=(f"{float(v):.1f}".replace(".", ",") if code == "gold" else v)) for mon, i, code, v in got["fault"]]
        old = self._read(PRICES)
        return {"name": "Saque em massa", "files": {REL: (self._read(REL), text), PRICES: (old, self._price_text(old, prices, cat, self._known()))}, "problems": problems, "rows": rows, "prices": prices, "sums": got["sum"]}

    @staticmethod
    def _price_text(old: str, prices: Dict[int, int], cat: Dict[int, Dict[str, Any]], now: Dict[int, int]) -> str:
        """the price stays when the item leaves the loot: players may still hold copies"""
        lines, seen = old.split("\n"), {i for i, p in now.items() if p == prices.get(i)}
        for k, q in enumerate(lines):
            cell = q.split(",")
            if len(cell) >= 4 and cell[0].isdigit() and int(cell[0]) in prices:
                seen.add(int(cell[0]))
                cell[2] = str(prices[int(cell[0])])
                lines[k] = ",".join(cell)
        while lines and not lines[-1]:
            lines.pop()
        return "\n".join(lines + [f"{i},{'equip' if cat[i]['gear'] else 'material'},{prices[i]},{NOTE}" for i in sorted(set(prices) - seen)]) + "\n"

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the plan with its prices and what each monster adds to the gold of its hour"""
        p = self.plan(body)
        return {"rows": p["rows"], "prices": p["prices"], "problems": p["problems"], "changed": sorted(r for r, (a, b) in p["files"].items() if a != b),
                "sums": {q[0]: {"level": float(q[1]), "boss": q[2] == "true", "gold": round(float(q[3])), "share": round(float(q[4]), 2), "hour": round(float(q[5]))} for q in p["sums"]}}

    def suggest(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """hands the chosen items out over the monsters of the level range, each category to its own families, evenly by level"""
        cat, who = self.catalog(), self.targets()
        rows = {r["monster"]: r for r in self._clean(body.get("rows") or [], cat, who)}
        ids = [i for i in dict.fromkeys(self._int(i, "Item") for i in body.get("ids") or []) if i in cat]
        if not ids or len(ids) > 800:
            raise PlanError("Escolha de 1 a 800 itens.")
        lo, hi, each = self._int(body.get("from") or 1, "Nível"), self._int(body.get("to") or 2500, "Nível"), self._int(body.get("each") or 3, "Monstros por item")
        chance, wanted = self._int(body.get("chance") or 1000, "Chance"), {str(f) for f in body.get("families") or []}
        if not 1 <= lo <= hi <= 9999 or not 1 <= each <= 20:
            raise PlanError("Confira o nível e o número de monstros por item.")
        only = {str(n).lower() for n in body.get("monsters") or []}  # these monsters, whatever their level and family (the hunt maker)
        most = self.config()["maxItems"]
        pool = [m for m in sorted(who.values(), key=lambda m: (m["level"], m["name"])) if lo <= m["level"] <= hi and (body.get("bosses") or not m["boss"]) and (not body.get("world") or m["world"]) and (not only or m["name"].lower() in only)]
        groups: Dict[str, List[int]] = {}
        for i in ids:
            groups.setdefault(cat[i]["category"], []).append(i)
        left: List[int] = []
        for key, mine in groups.items():
            theme = wanted or set(THEMES.get(key, []))
            fit = [m for m in pool if only or not theme or m["family"] in theme]
            mine.sort(key=lambda i: (cat[i]["level"], i))
            for n, i in enumerate(mine):
                lv = cat[i]["level"]
                near = [m for m in fit if only or not lv or lv * 0.75 <= m["level"] <= lv * 1.5 + 20]
                at = (n + 0.5) / len(mine) * len(near)
                ranked = sorted(range(len(near)), key=lambda k: (len(rows.get(near[k]["name"], {}).get("items", [])) // 2, abs(k + 0.5 - at), k))
                got = 0
                for k in ranked:
                    m = near[k]
                    r = rows.setdefault(m["name"], {"monster": m["name"], "level": m["level"], "boss": m["boss"], "items": []})
                    if len(r["items"]) < most and all(it[0] != i for it in r["items"]):
                        r["items"].append([i, chance, 1])
                        got += 1
                        if got == each:
                            break
                if not got:
                    left.append(i)
        # an item that already has a price keeps it: it drops less often instead
        plan = self._clean([r for r in rows.values() if r["items"]], cat, who)
        known = {**self._known(), **{int(i): self._int(p, "Preço") for i, p in (body.get("prices") or {}).items() if str(i).isdigit() and p}}
        dear = {i: known[i] for i in ids if known.get(i)}
        if dear:
            got = self._sum(self._text(plan, cat), dear)
            hour = {q[0]: float(q[5]) for q in got["sum"]}
            rare = {(q[0], int(q[1])): hour[q[0]] * float(body.get("share") or 1) / 100 / (float(q[2]) * dear[int(q[1])]) for q in got["unit"] if int(q[1]) in dear and float(q[2]) > 0}
            floor = self.config()["minChance"]
            for r in plan:
                for it in r["items"]:
                    if rare.get((r["monster"], it[0]), 1) < 1:
                        it[1] = max(floor, int(it[1] * rare[(r["monster"], it[0])]))
        out = self.play({"rows": plan, "prices": body.get("prices"), "share": body.get("share")})
        return {**out, "left": left}

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        have = self.configs.checks_of(NAME)
        names = {c["label"].split("/")[-1] for c in have}
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        more = [{"label": "server/tools/gen_item_prices.py", "kind": "checagem", "cmd": [sys.executable, "-I", "server/tools/gen_item_prices.py", "--check"], "cwd": ""}]
        more += [{"label": f"tests/{t}", "kind": "teste", "cmd": [lua, f"tests/{t}"], "cwd": "server"} for t in ("forge_loot_test.lua", "item_prices_test.lua") if lua]
        return [*have, *(c for c in more if c["label"].split("/")[-1] not in names)]
