"""The maker of uniques (O1156): a new unique item from a piece of the item packs that carries none: its level, classes, numbers, own effect,
text in both languages and who drops it. One save writes chaos_items.xml, chaos_unique_items.lua, unique_passives_config.lua and
unique_flavor_pt.tsv, inside marks of its own; the makers then write what the game, the Codex and the wiki read. The words and the numbers are
the server's (unique_text.lua, unique_maker.py). Uniques made here can be changed and taken out here; the others stay in the item editor."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import items_xml as ix
from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError
from .items_store import _attrs_map, _parse_level_from_desc

HERE = Path(__file__).resolve().parent.parent
XML, DROPS, PASSIVES, WORDS = "server/data/items/chaos_items.xml", "server/data/lib/chaos_unique_items.lua", "server/data/scripts/chaos/unique_passives_config.lua", "server/data/items/unique_flavor_pt.tsv"
NOTE = "uniques of the Forge (O1156, tools/forge/core/uniques_store.py)"
MARKS = {XML: (f"\t<!-- BEGIN {NOTE} -->\n", f"\t<!-- END {NOTE} -->\n"), DROPS: (f"\t-- BEGIN {NOTE}\n", f"\t-- END {NOTE}\n"), PASSIVES: (f"\t-- BEGIN {NOTE}\n", f"\t-- END {NOTE}\n")}
LINES = {"W": "Warrior", "R": "Ranger", "M": "Mystic", "T": "Thief", "K": "Monk", "N": "Necromancer", "P": "Templar"}
HELD = ("sword", "axe", "club", "bow", "crossbow", "wand")  # their hit follows the piece's own weapons.xml entry: its classes, from its level
LAB = {"head": "helmet", "body": "armor", "legs": "legs", "feet": "boots", "necklace": "amulet", "ring": "ring", "shield": "shield"}
TIERS = {"magic": "Mágico ou melhor", "rare": "Raro ou melhor", "legendary": "Lendário ou melhor", "boss": "Só chefes"}
# what the page may set, with the largest value a field takes; the pieces' own fields besides (weaponType, slotType, shootType)
NUMBERS = {"attack": 600, "defense": 200, "extradef": 30, "armor": 120, "range": 8, "hitChance": 100, "attackspeed": 3000, "speed": 60,
           **{k: 30 for k in ("skillSword", "skillAxe", "skillClub", "skillDist", "skillFist", "skillShield", "magicPoints", "magiclevelpoints")}, **{f"element{e}": 400 for e in ("Fire", "Ice", "Earth", "Energy", "Holy", "Death")},
           "criticalHitChance": 30, "criticalHitAmount": 100, "lifeLeechChance": 100, "lifeLeechAmount": 30, "manaLeechChance": 100, "manaLeechAmount": 30, "maxHitPoints": 5000, "maxManaPoints": 5000,
           **{f"absorbPercent{e}": 40 for e in ("Physical", "Fire", "Ice", "Earth", "Energy", "Holy", "Death", "Poison", "Drown")}}
FIXED = ("weaponType", "slotType", "shootType", "weight")
CHOICE = {"elem": ("fire", "ice", "energy", "earth", "poison", "death", "holy", "physical", "bleed"), "on": ("kill", "crit", "hurt"), "side": ("above", "below"), "trigger": ("kill", "crit"), "mode": ("pack", "duel"),
          "res": ("health", "mana"), "origin": ("any", "melee", "ranged", "spell"), "stat": ("maxMana", "maxHealth", "magicLevel", "shield", "speed", "level"), "cost": ("health", "mana"),
          "kind": ("fire", "poison", "bleed", "energy", "ice", "drown", "death")}
NAME = re.compile(r"[A-Z][A-Za-z' -]{2,39}\Z")
NAME_PT = re.compile(r"[^\W\d_][^\W\d_' -]*(?:[ '-][^\W\d_]+)*\Z")
TEXT = re.compile(r"[^\d%\"<>\\()\t\n]{10,170}[.!?]\Z")


class UniquesStore(FilePlan):
    KIND = "unique"
    MAKERS_LABEL = "Refazer o que lê os itens únicos"
    ACTIONS = ("play", "suggest", "judge", "diff", "try")

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, items: Any, targets: Callable[[], Dict[str, Dict[str, Any]]]) -> None:
        super().__init__(cfg, configs)
        self.items, self.targets = items, targets
        self._facts: Optional[Dict[str, Any]] = None
        self.lua = shutil.which("luajit") or shutil.which("lua5.3") or "luajit"
        self.MAKERS = ({"label": "server/tools/gen_unique_specs.py", "kind": "gerado", "cmd": [sys.executable, "-I", "tools/gen_unique_specs.py"], "cwd": "server"},
                       *({"label": f"server/tools/{n}", "kind": "gerado", "cmd": [self.lua, f"tools/{n}"], "cwd": "server"} for n in ("gen_codex_data.lua", "gen_wiki_data.lua", "gen_howitworks_data.lua", "gen_guide_data.lua")))

    def start_remake(self, undo: Any) -> Dict[str, Any]:
        """the wiki's own picture of the uniques too; never in a trial, whose copy shares the pictures with the real folder"""
        art = importlib.util.find_spec("PIL") and importlib.util.find_spec("numpy")
        extra = ({"label": "website/tools/gen_wiki_art.py", "kind": "gerado", "cmd": [sys.executable, "-I", "website/tools/gen_wiki_art.py"], "cwd": ""},) if art else ()
        return self.configs.start_remake((*self.MAKERS, *extra), undo, self.KIND, self.MAKERS_LABEL)

    def reload(self) -> None:
        self._facts = None
        self.items.reload()

    # ---------------------------------------------------------------- the server's side
    def _run(self, cmd: List[str], cwd: str, text: str) -> str:
        try:
            r = subprocess.run(cmd, cwd=self.repo / cwd, input=text, capture_output=True, text=True, encoding="utf-8", timeout=120)
        except FileNotFoundError:
            raise PlanError("Falta o luajit ou o lua5.3 para ler as regras dos itens.")
        except subprocess.TimeoutExpired:
            raise PlanError("As contas demoraram demais. Tente de novo.")
        if r.returncode:
            raise PlanError("As regras do servidor não aceitaram o item: " + ((r.stderr.strip().splitlines() or ["sem mensagem"])[-1])[:300])
        return r.stdout

    def _ask(self, mode: str, body: Dict[str, Any]) -> Dict[str, Any]:
        return json.loads(self._run([sys.executable, "-I", str(self.repo / "tools/forge/unique_maker.py"), mode], "", json.dumps(body)))

    def facts(self) -> Dict[str, Any]:
        if self._facts is None:
            d = self._ask("open", {})
            families: Dict[str, Dict[str, Any]] = {}
            mods: Dict[str, Dict[str, Any]] = {}
            for q in (row.split("\t") for row in self._run([self.lua, str(HERE / "unique_text.lua"), "open"], "server", "").splitlines()):
                if q[0] == "family":
                    families.setdefault(q[1], {})
                elif q[0] == "field":
                    families.setdefault(q[1], {})[q[2]] = q[4] if q[3] == "string" else float(q[4]) if "." in q[4] else int(q[4])
                else:
                    mods[q[1]] = {"label": q[2], "cap": float(q[3]), "power": q[4] == "1"}
            said = self._read("client/overlay/modules/client_chaos_locale/pt_br.lua")
            for m in mods.values():  # the words the player's client shows, without the number
                q = re.search(r'^  \["' + re.escape(m["label"]) + r'(?: [+%-][^"]*|: [^"]*)?"\] = "([^"]*)"', said, re.M)
                m["labelPt"] = re.split(r"\s*(?:[+-]?%s|:| [+-]\d)", q.group(1))[0].strip() if q else m["label"]
            self._facts = {"pieces": {p["id"]: {**p, "lines": "".join(k for k, v in LINES.items() if v in p["classes"])} for p in d["pieces"]}, "bosses": dict(d["bosses"]),
                           "families": {k: dict(sorted(v.items())) for k, v in sorted(families.items())}, "mods": dict(sorted(mods.items()))}
        return self._facts

    # ---------------------------------------------------------------- reading
    def _drops(self) -> List[Dict[str, Any]]:
        text = self._read(DROPS)
        node = next(n for n in lua_tree.parse(text).walk() if n.kind == "table" and n.items and n.items[0].child("minTier") is not None)
        return [lua_tree.plain(n, text) for n in node.items]

    def _passives(self) -> Dict[int, Dict[str, Any]]:
        text = self._read(PASSIVES)
        node = next(n for n in lua_tree.parse(text).walk() if n.key == "passives" and n.kind == "table")
        return {int(n.key): lua_tree.plain(n, text) for n in node.items}

    def _words(self) -> Dict[int, str]:
        return {int(a): b for a, _, b in (q.partition("\t") for q in self._read(WORDS).splitlines()) if a.isdigit()}

    def mine(self) -> List[Dict[str, Any]]:
        """the uniques this maker wrote, as the page edits them"""
        passives, words, out = self._passives(), self._words(), []
        for e in self._drops():
            u = self.items.uniques.get(e["id"])
            if not e.get("forge") or not u:
                continue
            a, p = _attrs_map(u["attributes"]), dict(passives.get(e["id"]) or {})
            tail = lambda s: re.sub(r"\s*\((?:Requires level|Requer n.vel) [^)]*\)\s*\Z", "", s)  # noqa: E731
            out.append({"id": e["id"], "name": e["name"], "article": u.get("article") or "", "level": e["level"], "lines": "".join(k for k, v in LINES.items() if v in a.get("equipLines", "").split(",")) or "WRMTKNP",
                        "text": tail(a.get("description", "")), "textPt": tail(words.get(e["id"], "")), "tier": e["minTier"], "chance": e["chance"], "monsters": e["monsters"],
                        "attributes": [q for q in u["attributes"] if q["key"] in NUMBERS or q["key"] in FIXED or q["key"] == "mods"],
                        "passive": {"name": p.get("name", ""), "namePt": p.get("namePt", ""), "family": p.get("family", ""), "set": {k: v for k, v in p.items() if k not in ("lv", "name", "namePt", "family", "lines")}}})
        return out

    def overview(self) -> Dict[str, Any]:
        f = self.facts()
        pieces = [{**{k: p[k] for k in ("id", "name", "kind", "slot", "level", "element", "lines", "pair")}, "used": p["taken"] or p["id"] in self.items.uniques}
                  for p in f["pieces"].values()]
        return {"pieces": sorted(pieces, key=lambda p: (p["level"], p["name"])), "families": f["families"], "mods": f["mods"], "choices": CHOICE, "tiers": TIERS, "numbers": NUMBERS, "mine": self.mine(),
                "monsters": sorted(({"name": m["name"], "level": m["level"], "boss": m["name"] in f["bosses"]} for m in self._who().values()), key=lambda m: (m["level"], m["name"]))}

    def _who(self) -> Dict[str, Dict[str, Any]]:
        out = {m["name"]: {"name": m["name"], "level": m["level"]} for m in self.targets().values()}
        out.update({n: {"name": n, "level": lv} for n, lv in self.facts()["bosses"].items()})
        return out

    # ---------------------------------------------------------------- checking
    def _clean(self, body: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        """(the unique as it is written, what is wrong with it)"""
        f, bad = self.facts(), []
        if not isinstance(body, dict):
            raise PlanError("Envie o item.")
        i = body.get("id")
        piece = f["pieces"].get(i) if type(i) is int else None
        if not piece:
            raise PlanError("Escolha a peça que o item veste.")
        mine = {q["id"] for q in self.mine()}
        if piece["taken"] or i in self.items.uniques and i not in mine:
            raise PlanError("Essa peça já é de outro item único.")
        text = lambda k, src=body: str(src.get(k) or "").strip()  # noqa: E731
        whole = lambda v, lo, hi: type(v) is int and lo <= v <= hi  # noqa: E731
        level, name = body.get("level"), text("name")
        if not whole(level, 8, 2500):
            raise PlanError("O nível vai de 8 a 2500.")
        if not NAME.match(name):
            bad.append("O nome tem de 3 a 40 letras, em inglês, e começa com maiúscula.")
        if any(u["name"].lower() == name.lower() for k, u in self.items.uniques.items() if k != i) or any(p["name"].lower() == name.lower() for p in f["pieces"].values()):
            bad.append(f"Já existe um item chamado {name}.")
        article = text("article")
        if article not in ("", "a", "an", "the", "a pair of"):
            bad.append("O artigo é a, an, the ou a pair of.")
        lines = "".join(k for k in LINES if k in str(body.get("lines") or ""))
        if not lines:
            bad.append("Escolha pelo menos uma classe.")
        if piece["kind"] in (*HELD, "fist") and set(lines) - set(piece["lines"]):
            bad.append("Essa arma só acerta com " + ", ".join(LINES[k] for k in piece["lines"]) + ".")
        if piece["kind"] in HELD and level < piece["level"]:
            bad.append(f"Essa arma só acerta a partir do nível {piece['level']}. Escolha outra peça ou suba o nível.")
        for k, what in (("text", "em inglês"), ("textPt", "em português")):
            if not TEXT.match(text(k)):
                bad.append(f"O texto {what} tem de 10 a 170 letras, sem números, aspas nem parênteses, e termina com ponto.")
        attrs, seen = [], set()
        for a in body.get("attributes") or []:
            k, v = str(a.get("key") or ""), str(a.get("value") if a.get("value") is not None else "").strip()
            if k in seen:
                bad.append(f"O atributo {k} aparece duas vezes.")
            seen.add(k)
            if k == "mods":
                mods, v = self._mods(v, bad)
                if mods:
                    attrs.append(("mods", v))
            elif k in NUMBERS:
                low = -20 if k.startswith("absorb") else 0
                if not re.fullmatch(r"-?\d{1,5}", v) or not low <= int(v) <= NUMBERS[k]:
                    bad.append(f"O atributo {k} vai de {low} a {NUMBERS[k]}.")
                elif int(v):
                    attrs.append((k, str(int(v))))
            elif k not in FIXED:
                bad.append(f"O atributo {k} não entra aqui.")
        fixed = [(a["key"], a["value"]) for a in self._ask("suggest", {"id": i, "level": level})["attributes"] if a["key"] in FIXED]  # the piece's own: its kind, its slot, its weight
        order = [k for k in ("weight", "weaponType", "slotType", "shootType")]
        attrs = sorted(fixed, key=lambda q: order.index(q[0])) + attrs
        passive = self._passive(i, level, lines, body.get("passive"), bad)
        tier, chance, who = text("tier"), body.get("chance"), body.get("monsters")
        if tier not in TIERS:
            bad.append("Escolha de quem o item cai.")
        if not whole(chance, 1, 60):
            bad.append("A chance vai de 1 a 60 em 10 mil, antes do multiplicador do monstro.")
        known = self._who()
        who = list(dict.fromkeys(str(q) for q in who)) if isinstance(who, list) else []
        if not 1 <= len(who) <= 40:
            bad.append("Escolha de 1 a 40 monstros que largam o item.")
        for q in who:
            if q not in known:
                bad.append(f"Não achei o monstro {q[:60]}.")
            elif tier == "boss" and q not in f["bosses"]:
                bad.append(f"{q} não é chefe. Troque o monstro ou escolha outro tipo de queda.")
        return {"id": i, "name": name, "article": article, "level": level, "lines": lines, "text": text("text"), "textPt": text("textPt"), "attributes": attrs, "passive": passive, "tier": tier, "chance": chance, "monsters": who,
                "piece": piece}, bad

    def _mods(self, v: str, bad: List[str]) -> Tuple[List[Tuple[str, int]], str]:
        out: List[Tuple[str, int]] = []
        known = self.facts()["mods"]
        for part in (x.strip() for x in v.split(",") if x.strip()):
            m = re.fullmatch(r"(\w+):(\d{1,4})", part)
            if not m or m.group(1) not in known or not int(m.group(2)):
                bad.append(f"O bônus {part[:40]} não existe ou está sem valor.")
                continue
            k, n = m.group(1), int(m.group(2))
            if any(q[0] == k for q in out):
                bad.append(f"O bônus {known[k]['label']} aparece duas vezes.")
            elif known[k]["cap"] and n > known[k]["cap"]:
                bad.append(f"O bônus {known[k]['label']} vai até {known[k]['cap']:g}.")
            out.append((k, n))
        if sum(1 for k, _ in out if known[k]["power"]) > 1:
            bad.append("Um item leva no máximo um poder lendário.")
        return out, ",".join(f"{k}:{n}" for k, n in out)

    def _passive(self, i: int, level: int, lines: str, given: Any, bad: List[str]) -> Dict[str, Any]:
        given = given if isinstance(given, dict) else {}
        families = self.facts()["families"]
        name, pt, fam = str(given.get("name") or "").strip(), str(given.get("namePt") or "").strip(), given.get("family")
        if not NAME.match(name) or not (3 <= len(pt) <= 40 and NAME_PT.match(pt)):
            bad.append("O efeito precisa de um nome em inglês e outro em português, só com letras.")
        if any(p.get("name", "").lower() == name.lower() for k, p in self._passives().items() if k != i):
            bad.append(f"Já existe um efeito chamado {name}.")
        out: Dict[str, Any] = {"lv": level, "name": name, "namePt": pt, "family": fam, "lines": "ALL" if len(lines) == len(LINES) else lines}
        if fam not in families:
            bad.append("Escolha o que o item faz de especial.")
            return out
        for k, v in (given.get("set") or {}).items():
            base = families[fam].get(k)
            if k in CHOICE and (k in families[fam] or k == "elem"):
                if v not in CHOICE[k]:
                    bad.append(f"O valor de {k} não existe.")
                elif v != base:
                    out[k] = v
            elif isinstance(base, (int, float)) or k in ("healLess", "takenMore", "dealtLess"):
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 600000 or v != round(v, 2):
                    bad.append(f"O valor de {k} é um número de 0 para cima, com até duas casas.")
                elif v != base:
                    out[k] = int(v) if v == int(v) else v
            else:
                bad.append(f"O efeito não tem o campo {str(k)[:30]}.")
        if fam in ("minionPact", "minionburst") and lines != "N":
            bad.append("Esse efeito é dos servos: deixe só o Necromancer.")
        return out

    def _said(self, u: Dict[str, Any], bad: List[str]) -> Dict[str, Any]:
        """the words of the effect in both languages and what it is worth to each class line; outside the game's limits is a problem"""
        out: Dict[str, Any] = {"en": "", "pt": "", "gain": {}, "limit": []}
        if u["passive"]["family"] not in self.facts()["families"] or not u["lines"]:
            return out
        crit = dict(u["attributes"]).get("criticalHitChance", "0")
        for q in (r.split("\t") for r in self._run([self.lua, str(HERE / "unique_text.lua"), "judge", str(u["level"]), crit], "server", self._entry(u["passive"])).splitlines()):
            if q[0] in ("en", "pt"):
                out[q[0]] = q[1]
            elif q[0] == "gain":
                out["gain"][q[1]] = float(q[2])
            elif q[0] == "limit":
                out["limit"] = [float(q[1]), float(q[2])]
        if out["gain"] and not all(out["limit"][0] <= v <= out["limit"][1] for v in out["gain"].values()):
            bad.append("O efeito está fraco ou forte demais para uma das classes. Mude os números dele.")
        if len(out["en"]) >= 330:
            bad.append("O texto do efeito ficou comprido demais para a dica do item. Deixe menos classes ou outro efeito.")
        return out

    # ---------------------------------------------------------------- the four files
    @staticmethod
    def _entry(p: Dict[str, Any]) -> str:
        said = lambda v: lua_tree.quote(v) if isinstance(v, str) else f"{v:g}" if isinstance(v, float) else str(v)  # noqa: E731
        return "{" + ", ".join(f"{k} = {said(v)}" for k, v in p.items()) + "}"

    def _put(self, rel: str, text: str, pattern: str, block: str, before: str) -> str:
        """`block` in the place of the piece of our marks that `pattern` finds, else at the end of the marks (made right before `before`)"""
        begin, end = MARKS[rel]
        if begin not in text:
            if not block:
                return text
            at = text.rindex(before) if rel == XML else text.index(before, text.index("ChaosUniqueItems = {" if rel == DROPS else "\tpassives = {")) + 1
            return text[:at] + begin + block + end + text[at:]
        a, b = text.index(begin) + len(begin), text.index(end)
        inner = text[a:b]
        m = re.search(pattern, inner, re.S | re.M)
        inner = inner[: m.start()] + block + inner[m.end():] if m else inner + block
        return text[:a] + inner + text[b:] if inner else text[: a - len(begin)] + text[b + len(end):]

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        old = {rel: self._read(rel) for rel in (XML, DROPS, PASSIVES, WORDS)}
        if body.get("remove"):
            i = body.get("id")
            row = next((q for q in self.mine() if q["id"] == i), None)
            if not row:
                raise PlanError("Só dá para tirar um item feito aqui.")
            xml = drops = passive = words = ""
            name, bad = f"tirar {row['name']}", []
        else:
            u, bad = self._clean(body)
            self._said(u, bad)
            i, name, kind = u["id"], u["name"], u["piece"]["slot"]
            every = len(u["lines"]) == len(LINES)
            attrs = [*u["attributes"], ("equipLevel", str(u["level"])), *([] if every else [("equipLines", ",".join(LINES[k] for k in u["lines"]))]), ("description", f"{u['text']} (Requires level {u['level']}.)"), ("showattributes", "1")]
            xml = f"\t<!-- {i}: pack item {u['piece']['name']} (pair {u['piece']['pair']}) -->\n" + ix.render_item_block({"id": i, "article": u["article"], "name": name, "attributes": [{"key": k, "value": v} for k, v in attrs]}) + "\n"
            drops = (f'\t{{ name = {lua_tree.quote(name)}, id = {i}, minTier = "{u["tier"]}", chance = {u["chance"]}, level = {u["level"]}, slot = "{kind}", pair = {u["piece"]["pair"]}, forge = true,\n'
                     f'\t  bossOnly = {"true" if u["tier"] == "boss" else "false"}, monsters = {{{", ".join(lua_tree.quote(q) for q in u["monsters"])}}} }},\n')
            passive = f"\t[{i}] = {self._entry(u['passive'])}, -- {name} (Forge)\n" if not bad else ""
            words = f"{i}\t{u['textPt']} (Requer nível %s.)\n"
        new = {XML: self._put(XML, old[XML], rf"^\t<!-- {i}: [^\n]*-->\n\t<item id=\"{i}\".*?</item>\n", xml, "</items>"),
               DROPS: self._put(DROPS, old[DROPS], rf"^\t\{{ name = [^\n]*, id = {i}, [^\n]*\n[^\n]*\}} \}},\n", drops, "\n}\n"),
               PASSIVES: self._put(PASSIVES, old[PASSIVES], rf"^\t\[{i}\] = [^\n]*\n", passive, "\n\t},\n")}
        lines = [q for q in old[WORDS].splitlines(True)]
        at = next((n for n, q in enumerate(lines) if q.startswith(f"{i}\t")), None)
        if at is not None:
            lines[at] = words
        elif words:
            taken = self.facts()["pieces"]  # the pack uniques stay the last rows: item_packs_gear.py writes them there
            lines.insert(next((n for n, q in enumerate(lines) if q[:1].isdigit() and (taken.get(int(q.partition("\t")[0])) or {}).get("taken")), len(lines)), words)
        new[WORDS] = "".join(lines)
        return {"files": {rel: (old[rel], new[rel]) for rel in old}, "problems": bad, "name": name}

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        names = ("unique_equip", "unique_level_note", "unique_mods", "unique_weapon_base", "unique_passives", "unique_hunt", "unique_open_level", "item_packs", "item_tooltip", "i18n", "wiki_unique_effort", "archetypes", "itemsets")
        lua = lambda label, *cmd: {"label": label, "kind": "teste", "cmd": [self.lua, *cmd], "cwd": "server"}  # noqa: E731
        return [*(lua(f"server/tests/{n}_test.lua", f"tests/{n}_test.lua") for n in names), *(lua(f"server/tools/{n}.lua", f"tools/{n}.lua", "--check") for n in ("unique_passives_model", "unique_pace_model", "gear_coverage", "weapon_coverage", "gen_codex_data", "gen_wiki_data")),
                {"label": "server/tools/item_packs_gear.py", "kind": "modelo", "cmd": [sys.executable, "-I", "server/tools/item_packs_gear.py", "--check"], "cwd": ""},
                {"label": "tools/ci/check_pt_terms.py", "kind": "checagem", "cmd": [sys.executable, "-I", "tools/ci/check_pt_terms.py"], "cwd": ""}]

    # ---------------------------------------------------------------- the draft and its numbers
    def suggest(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the numbers of a new unique on that piece at that level, and who could drop it"""
        i, level = body.get("id"), body.get("level")
        piece = self.facts()["pieces"].get(i) if type(i) is int else None
        if not piece or type(level) is not int or not 8 <= level <= 2500:
            raise PlanError("Escolha a peça e um nível de 8 a 2500.")
        lines = "".join(k for k in LINES if k in str(body.get("lines") or "")) or piece["lines"]
        d = self._ask("suggest", {"id": i, "level": level, "lines": lines})
        near = sorted(self.facts()["bosses"].items(), key=lambda q: (abs(q[1] - level), q[0]))
        who = [n for n, lv in near if 0.6 * level <= lv <= 1.6 * level][:6] or [n for n, _ in near[:2]]
        model = self.items.uniques.get(d["from"])
        return {"ok": True, "attributes": d["attributes"], "monsters": sorted(who), "from": model["name"] if model else ""}

    def _like(self, i: int, slot: str, level: int) -> List[Dict[str, Any]]:
        """the uniques of the same place (of any with ""), from 0.6 to 1.6 times the level"""
        slots = {e["id"]: e["slot"] for e in self._drops()}
        out = []
        for k, u in self.items.uniques.items():
            a = _attrs_map(u["attributes"])
            lv = int(a.get("equipLevel") or 0) or _parse_level_from_desc(a.get("description", "")) or 0
            if k != i and slot in ("", slots.get(k)) and 0.6 * level <= lv <= 1.6 * level:
                out.append({"id": k, "name": u["name"], "level": lv, "gear": a})
        return sorted(out, key=lambda q: (abs(q["level"] - level), q["id"]))

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """what is wrong, the words of the item as a player reads them, the effect against its limits, each number against the uniques near it"""
        u, bad = self._clean(body)
        out: Dict[str, Any] = {"ok": True, "problems": bad, "en": "", "pt": "", "gain": {}, "limit": [], "numbers": [], "like": [], "notes": []}
        a = dict(u["attributes"])
        out.update(self._said(u, bad))
        like = self._like(u["id"], u["piece"]["slot"], u["level"])
        out["like"] = [{k: q[k] for k in ("id", "name", "level")} for q in like[:8]]
        flat = lambda m: {**{k: float(v) for k, v in m.items() if k in NUMBERS and re.fullmatch(r"-?\d+", v)}, **{f"mods.{k}": float(v) for k, _, v in (q.strip().partition(":") for q in m.get("mods", "").split(",")) if v}}  # noqa: E731
        rows, every = [flat(q["gear"]) for q in like], [flat(q["gear"]) for q in self._like(u["id"], "", u["level"])]
        for k, v in flat(a).items():
            seen = [r[k] for r in rows if k in r]
            top = max(seen or [r[k] for r in every if k in r], default=0.0)  # nobody of its place has it: the largest of any place
            out["numbers"].append({"key": k, "value": v, "low": min(seen, default=0.0), "top": top, "many": len(seen), "over": top > 0 and v > top * 1.15 + 1})
        if u["piece"]["kind"] == "wand":
            out["notes"].append(f"O dano do cajado é o da peça, de nível {u['piece']['level']}. Escolha uma peça perto do nível do item.")
        return out

    def judge(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the item on a character of each class line, and the uniques near it on the first one"""
        u, bad = self._clean(body)
        kind = u["piece"]["kind"]
        slot = "weapon" if kind in (*HELD, "fist") else LAB[u["piece"]["slot"]]
        a = dict(u["attributes"])
        near = [q for q in self._like(u["id"], u["piece"]["slot"], u["level"]) if q["level"] >= 8][:5]
        lines = [k for k in u["lines"] if slot != "weapon" or k in u["piece"]["lines"]]
        if not lines:
            raise PlanError(bad[0] if bad else "Escolha pelo menos uma classe.")
        d = self._ask("judge", {"slot": slot, "level": u["level"], "classes": [LINES[k] for k in lines], "gear": a, "near": [{"level": q["level"], "gear": q["gear"]} for q in near]})
        top, low, mine = max(d["near"], default=0.0), min(d["near"], default=0.0), d["rows"][0]["value"]
        verdict = "none" if not near else "over" if mine > top + 0.02 else "under" if mine < low - 0.02 else "fits"
        return {"ok": True, "rows": d["rows"], "near": [{"name": q["name"], "level": q["level"], "value": v} for q, v in zip(near, d["near"])], "verdict": verdict}
