"""The map of links (O1157): everything in the game's files that names one item, monster or NPC, with what stands beside it there. Reads only.
A Lua file is read as a tree (lua_tree.py), so a place is known by its record ("Soulreaper, monsters") and not only by its line."""
from __future__ import annotations

import csv
import json
import re
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Set, Tuple

from . import lua_tree

WORLD = "server/tools/areaplan/world/examples/campaign_world.json"
FOLDERS = ("server/data/scripts/chaos", "server/data/lib", "server/data/npc", "server/data/monster", "server/data/items", "server/data/spells", "server/data/XML", "server/tools/areaplan")
SKIP = re.compile(r"chaos_unique_(specs|desc_pt)|chaos_item_prices_data|/i18n_strings|passive_builds_data|_fx_ids\.lua|/patchnotes/|areaplan/(inbox|decor_|building_)|three_realms|_wire|chaos_npc_marks_found|base_(item_names|item_values|monster_names|weapons)\.csv|guardian_hits")
MADE = re.compile(r"GENERATED|do not edit by hand|Generated;", re.I)
# (the file, the group, what a place of it is, whether the game needs it: a table of looks or names is only a record)
RULES: Tuple[Tuple[str, str, str, bool], ...] = (
    (r"chaos_unique_items", "loot", "Queda de item único", True), (r"forge_loot_config", "loot", "Saque distribuído", True), (r"chaos_(gear_sets|weapons800|fist_weapons|item_sets_config|item_packs|harvest_art)", "loot", "Queda de equipamento", True),
    (r"(embercache|cursedchest|weeklychest|vaultkeys|gamble|roulette_\w+|boss_roulette|retention_loot|loot|brews|potions|pickups|trophies|soulalbum)_config", "loot", "Baús, roletas e quedas", True),
    (r"(tales|tales_campaign|mainquest|mainquest_boss|campaign|campaign_bosses|spellquest|ascension_quest|forge_hunts|chronicle|lore|harvest_event|easter_event|xmas_event|carnaval|aniversario|cutscene|vigils|emberatlas)_(config|data)", "story", "Missão, conto ou história", True),
    (r"(boss_mechanics|bosslair|bosspoints|bossspawns|pocketboss|pinnacle|uber|nemesis|guildboss|treasure_goblin|villain_lines|telegraph|fightboard)", "boss", "Chefes", True),
    (r"(areagen|raid|invasion|rift|descent|slaughter|siege|minievents|realmwar\w*|waystone\w*|ashrite|infinitytower\w*|trials|altar|community|factions|groupqueue|party_finder)", "content", "Masmorras, fendas e eventos", True),
    (r"(hunt_teleports|bestiary_spawns|hunt_warnings|waypoints|poi|map_marks|map_mechs|cityportals|temple_portals|place_marks|rumours|wandering_paths)", "map", "Mapa e viagens", True),
    (r"areaplan/", "map", "Plano de área", True), (r"bounty_pool|bestiary|bounty_config|professions|charms", "hunt", "Caçadas, contratos e bestiário", True),
    (r"(shop\w*|market\w*|store_food|sell_prices|conquest|orbexchange|apothecary|restock|exclusives|npc_booths|forge_npcs|service_npcs|item_prices)", "shop", "Lojas e preços", True), (r"data/npc/", "shop", "NPC", True),
    (r"(pets|cosmetics|transmog|outfits|necro|companion|hideout)", "extra", "Visuais, mascotes e servos", True),
    (r"testers_|_balance_config|survival|model", "check", "Contas e robôs de teste", False), (r"_looks\.csv|_swaps\.csv|boss_names|monster_families|monstersound|look_idle|player_looks|looks_allow|no_idle|_outfits\.csv|_art\.lua|_fx\.lua|names|pool_held", "record", "Tabelas de nomes, sons e figuras", False),
)
GROUPS = {"loot": "Saque e baús", "story": "Missões e história", "boss": "Chefes", "content": "Masmorras e eventos", "map": "Mapa", "hunt": "Caçadas e bestiário", "shop": "Lojas e NPCs", "craft": "Receitas", "extra": "Visuais e mascotes", "rule": "Outras regras",
          "check": "Contas e testes", "record": "Registros"}
KINDS = {"item": "Item", "monster": "Monstro", "npc": "NPC"}
ITEMISH = re.compile(r"item|token|reward|loot|bag|chest|tool|food|mat(erial)?s?\b|\bid\b|\bids\b|orb|key|flask|potion|prize|give|cost|need", re.I)
NAMED = ("name", "title", "label", "key", "id")
MANY, RECORD = 400, 90  # places kept, nodes of a record looked at for its neighbours


class LinksError(ValueError):
    pass


class LinksStore:
    def __init__(self, repo: Path, items: Any, monsters: Any, npcs: Any, targets: Callable[[], Dict[str, Dict[str, Any]]]) -> None:
        self.repo, self.items, self.monsters, self.npcs, self.targets, self.lock = Path(repo), items, monsters, npcs, targets, threading.RLock()  # targets: the hunt monsters and bosses with a level, the base game's too
        self._text: Dict[str, Tuple[int, int, str, str]] = {}  # file -> (mtime, size, text, text in small letters)
        self._tree: Dict[str, Tuple[int, lua_tree.Node]] = {}

    # ---------------------------------------------------------------- who there is
    def names(self) -> Dict[str, Dict[str, Tuple[str, Any]]]:
        """kind -> name in small letters -> (name, id): the unique items by their own name, every other item by the index"""
        mons = {k: (m["name"], "") for k, m in self.targets().items()}
        mons.update({m["name"].lower(): (m["name"], m["id"]) for m in self.monsters.list_summary()})
        npcs = {n["name"].lower(): (n["name"], n["id"]) for n in self.npcs.list_npcs()["items"]}
        items: Dict[str, Tuple[str, Any]] = {}
        for i, r in self.items.items_index.items.items():
            items.setdefault(str(r.get("name") or "").lower(), (r["name"], i))
        for i, u in self.items.uniques.items():
            items[u["name"].lower()] = (u["name"], i)
        items.pop("", None)
        return {"item": items, "monster": mons, "npc": npcs}

    def search(self, q: str) -> List[Dict[str, Any]]:
        q, out = q.strip().lower(), []
        for kind, table in self.names().items():
            for low, (name, i) in table.items():
                if q and (q in low or kind == "item" and q == str(i)):
                    out.append((0 if low == q else 1 if low.startswith(q) else 2, low, {"kind": kind, "id": i, "name": name}))
        return [e for _, _, e in sorted(out, key=lambda r: r[:2])[:40]]

    # ---------------------------------------------------------------- the files
    def _files(self) -> Iterator[Tuple[str, str, str]]:
        for folder in FOLDERS:
            root = self.repo / folder
            for p in sorted(root.rglob("*")) if root.is_dir() else ():
                if p.suffix not in (".lua", ".csv", ".json", ".xml") or not p.is_file():
                    continue
                rel = p.relative_to(self.repo).as_posix()
                if SKIP.search(rel):
                    continue
                s, had = p.stat(), self._text.get(rel)
                if not had or had[:2] != (s.st_mtime_ns, s.st_size):
                    text = p.read_text(encoding="utf-8", errors="replace")
                    if MADE.search(text[:600]) and not re.search(r"chaos_unique_items|bestiary_spawns|bounty_pool|chaos_gear_sets|chaos_weapons800", rel):
                        text = ""  # the source it is made from is read instead
                    had = self._text[rel] = (s.st_mtime_ns, s.st_size, text, text.lower())
                yield rel, had[2], had[3]

    def _lua(self, rel: str, text: str) -> Optional[lua_tree.Node]:
        had = self._tree.get(rel)
        if not had or had[0] != hash(text):
            try:
                had = (hash(text), lua_tree.parse(text))
            except (lua_tree.LuaError, RecursionError):
                return None
            self._tree[rel] = had
        return had[1]

    @staticmethod
    def rule(rel: str) -> Tuple[str, str, bool]:
        return next(((g, t, need) for pat, g, t, need in RULES if re.search(pat, rel)), ("rule", "Regra do servidor", True))

    def _beside(self, texts: List[str], numbers: List[Tuple[int, bool]], known: Dict[str, Dict[str, Tuple[str, Any]]], me: Tuple[str, str]) -> List[Dict[str, Any]]:
        """the other items, monsters and NPCs of the same record"""
        out: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for t in texts:
            for kind in ("monster", "npc", "item"):
                hit = known[kind].get(t.lower())
                if hit and (kind, hit[0].lower()) != me and (kind != "item" or hit[1] in self.items.uniques or " " in t):
                    out.setdefault((kind, hit[0].lower()), {"kind": kind, "id": hit[1], "name": hit[0]})
                    break
        for n, sure in numbers:
            if not sure or n < 1000:  # a count, a time, a chance
                continue
            name = (self.items.uniques.get(n) or self.items.items_index.items.get(n) or {}).get("name")
            if name and ("item", name.lower()) != me:
                out.setdefault(("item", name.lower()), {"kind": "item", "id": n, "name": name})
        return list(out.values())[:24]

    # ---------------------------------------------------------------- one thing
    def find(self, kind: str, key: Any) -> Dict[str, Any]:
        known = self.names()
        if kind not in KINDS:
            raise LinksError("Escolha um item, um monstro ou um NPC.")
        hit = next(((n, i) for n, i in known[kind].values() if key not in ("", None) and str(i) == str(key) or n.lower() == str(key).lower()), None)
        if kind == "item" and str(key).isdigit() and int(key) in self.items.items_index.items:
            i = int(key)
            hit = ((self.items.uniques.get(i) or self.items.items_index.items[i])["name"], i)
        if not hit:
            raise LinksError("Não achei esse nome no jogo.")
        name, ident = hit
        number = int(ident) if kind == "item" else 0
        stock = self.items.items_index.items.get(number, {}).get("name", "") if number else ""
        # an item is meant by its number; its name counts only when no other item wears it
        same = [q for q in ([name] if number in self.items.uniques else [stock or name]) if q]
        words = {q.lower() for q in same if kind != "item" or number in self.items.uniques or " " in q and known["item"].get(q.lower(), ("", number))[1] == number}
        me = (kind, name.lower())
        places: List[Dict[str, Any]] = []
        with self.lock:
            for rel, text, low in self._files():
                if not text or not (any(w in low for w in words) or number and str(number) in text):
                    continue
                read = self._in_lua if rel.endswith(".lua") else self._in_csv if rel.endswith(".csv") else self._in_json if rel.endswith(".json") else self._in_xml
                group, what, need = self.rule(rel)
                for p in read(rel, text, words, number, known, me):
                    places.append({"file": rel, "group": group, "what": what, "need": need, **p})
                    if len(places) >= MANY:
                        break
        for r in self.items.used_in.get(number, {}).get("recipes", []) if number else []:
            places.append({"file": "server/data/items/base_recipes.csv", "group": "craft", "what": "Receita", "need": True, "line": 0, "record": r.get("book", ""), "field": r.get("detail", ""), "sure": True, "beside": []})
        near: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for p in places:
            for b in p["beside"]:
                e = near.setdefault((b["kind"], b["name"].lower()), {**b, "groups": [], "count": 0})
                e["count"] += 1
                if p["group"] not in e["groups"]:
                    e["groups"].append(p["group"])
        words_in = sum(len(re.findall(r"(?<!\w)" + re.escape(w) + r"(?!\w)", self._said())) for w in words)
        return {"thing": {"kind": kind, "id": ident, "name": name, "stock": stock if stock and stock != name else ""}, "places": places, "groups": {k: v for k, v in GROUPS.items() if any(p["group"] == k for p in places)},
                "near": sorted(near.values(), key=lambda e: (-e["count"], e["name"]))[:60], "texts": words_in, "more": len(places) >= MANY}

    def _said(self) -> str:
        p = self.repo / "server/data/scripts/chaos/i18n_strings.lua"
        if not p.is_file():
            return ""
        s, had = p.stat(), self._text.get("said")
        if not had or had[:2] != (s.st_mtime_ns, s.st_size):
            had = self._text["said"] = (s.st_mtime_ns, s.st_size, "", "\n".join(re.findall(r'^\s*\["((?:[^"\\]|\\.)*)"\]', p.read_text(encoding="utf-8"), re.M)).lower())
        return had[3]

    # ---------------------------------------------------------------- each kind of file
    def _in_lua(self, rel: str, text: str, words: Set[str], number: int, known: Any, me: Any) -> Iterator[Dict[str, Any]]:
        root = self._lua(rel, text)
        if not root:
            return
        done: Set[Tuple[int, str]] = set()

        def go(node: lua_tree.Node, path: List[lua_tree.Node]) -> Iterator[Dict[str, Any]]:
            for n in node.items:
                here, sure = False, True
                if n.kind == "str" and isinstance(n.value, str):
                    here = n.value.lower() in words
                elif n.kind == "num" and number and n.value == str(number):
                    keys = " ".join([n.key if n.keyed else "", *(q.key for q in path[-3:] + [node] if q.keyed)])
                    here, sure = True, bool(ITEMISH.search(keys)) or bool(re.search(r"loot|items|prices|gear|weapons", rel))
                if not here and n.keyed and (n.key.lower() in words or number and n.key == str(number)):
                    here, sure = True, n.key.lower() in words or bool(ITEMISH.search(" ".join(q.key for q in path + [node]) + rel))
                if here:
                    yield self._place(n, path + [node], text, sure, self.rule(rel)[0] in ("loot", "shop"), known, me)
                yield from go(n, path + [node])
        for p in go(root, []):
            k = (p["line"], p["record"])
            if k not in done:
                done.add(k)
                yield p

    def _place(self, n: lua_tree.Node, path: List[lua_tree.Node], text: str, sure: bool, pairs: bool, known: Any, me: Any) -> Dict[str, Any]:
        named = lambda t: next((str(c.value) for c in (t.child(k) for k in NAMED) if c is not None and c.kind in ("str", "num")), "") if t.kind == "table" else ""  # noqa: E731
        own = [t for t in ([n] if n.kind == "table" else []) + path[::-1] if t.kind == "table"]
        record = next((t for t in own if named(t)), own[0] if own else n)
        way = [q.key or (named(q) if q.kind == "table" else "") for q in path if (q.keyed and q.key) or named(q)]
        way = [w for w in way if w != "return"]
        title = named(record) or (record.key if record.keyed else "")
        texts, numbers, seen = [], [], 0
        for q in record.walk():
            seen += 1
            if seen > RECORD:
                break
            if q.kind == "str" and isinstance(q.value, str):
                texts.append(q.value)
            elif q.kind == "num" and str(q.value).isdigit():
                numbers.append((int(q.value), q.keyed and bool(re.search(r"item|token", q.key, re.I))))
            elif q.kind == "table" and pairs and q.items and not q.items[0].keyed and q.items[0].kind == "num" and str(q.items[0].value).isdigit() and len(q.items) <= 4:
                numbers.append((int(q.items[0].value), True))  # {item, chance, count}
            if q.keyed and " " in q.key:
                texts.append(q.key)
        return {"line": text.count("\n", 0, n.start) + 1, "record": title, "field": " / ".join(dict.fromkeys([w for w in way[-3:] if w != title] + ([n.key] if n.keyed and n.key not in ("name", title) else [])))[:120], "sure": sure, "beside": self._beside(texts, numbers, known, me)}

    def _in_csv(self, rel: str, text: str, words: Set[str], number: int, known: Any, me: Any) -> Iterator[Dict[str, Any]]:
        rows = [(i, q) for i, q in enumerate(text.splitlines(), 1) if q.strip() and not q.startswith("#")]
        if not rows:
            return
        head = next(csv.reader([rows[0][1]]), [])
        for line, raw in rows[1:]:
            low = raw.lower()
            if not (any(w in low for w in words) or number and str(number) in raw):
                continue
            cells = next(csv.reader([raw]), [])
            for k, c in enumerate(cells):
                col = head[k] if k < len(head) else ""
                if c.lower() in words and col not in ("family", "race", "kind", "element") or number and c == str(number) and "/items/" in rel and re.search(r"id|item|server", col):
                    yield {"line": line, "record": next((q for q in cells if re.search(r"[A-Za-z]{3}", q)), ""), "field": col, "sure": True, "beside": self._beside(cells, [], known, me)}
                    break

    def _in_json(self, rel: str, text: str, words: Set[str], number: int, known: Any, me: Any) -> Iterator[Dict[str, Any]]:
        try:
            data = json.loads(text)
        except ValueError:
            return
        lines = text.lower()

        def go(v: Any, path: List[Any], record: Any) -> Iterator[Dict[str, Any]]:
            if isinstance(v, dict):
                record = v if any(isinstance(v.get(k), str) for k in ("name", "title", "id")) else record
                for k, q in v.items():
                    if k.lower() in words:
                        yield made(k, path, record)
                    yield from go(q, path + [k], record)
            elif isinstance(v, list):
                for q in v:
                    yield from go(q, path, record)
            elif isinstance(v, str) and v.lower() in words or number and v == number and path and ITEMISH.search(str(path[-1])):
                yield made(str(v), path, record)

        def made(word: str, path: List[Any], record: Any) -> Dict[str, Any]:
            at = lines.find(f'"{word.lower()}"')
            texts = [q for q in re.findall(r'"([^"]{3,60})"', json.dumps(record, ensure_ascii=False)[:6000])] if record else []
            return {"line": lines.count("\n", 0, at) + 1 if at >= 0 else 0, "record": str((record or {}).get("name") or (record or {}).get("title") or (record or {}).get("id") or ""), "field": " / ".join(str(q) for q in path[-2:]), "sure": True, "beside": self._beside(texts, [], known, me)}
        done = set()
        for p in go(data, [], None):
            if (p["record"], p["field"]) not in done:
                done.add((p["record"], p["field"]))
                yield p

    def _in_xml(self, rel: str, text: str, words: Set[str], number: int, known: Any, me: Any) -> Iterator[Dict[str, Any]]:
        owner = re.search(r'<(monster|npc)\b[^>]*\bname="([^"]+)"', text)
        kind = owner.group(1) if owner else ""
        for m in re.finditer(r"<(\w+)\b([^>]*)>", text):
            tag, body = m.group(1), m.group(2)
            named = [q for q in re.findall(r'"([^"]*)"', body) if q.lower() in words] and not (owner and m.start() == owner.start() and owner.group(2).lower() == me[1])
            by_id = number and re.search(rf'\b(?:id|itemid)="{number}"', body) or number and kind == "npc" and re.search(rf"(?<![\d]){number}(?!\d)", body)
            if not (named or by_id):
                continue
            chance = re.search(r'\bchance="(\d+)"', body)
            title = owner.group(2) if owner else next((q for q in re.findall(r'\bname="([^"]+)"', body)), tag)
            beside = [{"kind": kind, "id": known[kind].get(title.lower(), (title, ""))[1], "name": title}] if kind and (kind, title.lower()) != me else []
            field = f"{tag}, {int(chance.group(1)) / 1000:g}%".replace(".", ",") if chance else tag
            out = {"line": text.count("\n", 0, m.start()) + 1, "record": title, "field": field, "sure": True, "beside": beside}
            if kind == "monster" and tag == "item":
                out.update(group="loot", what="Saque do monstro")
            elif kind == "monster":
                out.update(group="boss", what="Monstro que chama ou cita")
            yield out
