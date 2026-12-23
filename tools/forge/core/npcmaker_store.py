"""The NPC maker (O1082): a new NPC from its look to its last answer. One save writes the row of forge_npcs_config.lua (place and conversation
tree), data/npc/<name>.xml (look, greeting, shop), its two-line script and the pt-BR of every line. The talk on the page is the game's own
script (npctalk.lua over data/npc/scripts/forge_npc.lua). Nothing here runs in the game."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import lua_tree, npc_xml
from .config import ForgeConfig, ensure_under
from .configs_store import ConfigsStore, compiles, digest, unified
from .npcs_store import _parse_shop_param
from .texts_store import TextsStore, _lua_unescape, check_placeholders

NAME = "forge_npcs_config.lua"
REL = f"server/data/scripts/chaos/{NAME}"
WORDS = "server/data/scripts/chaos/i18n_strings.lua"
SERVICE = "server/data/scripts/chaos/service_npcs_config.lua"
MESSAGES = {"greet": "message_greet", "farewell": "message_farewell", "walkaway": "message_walkaway"}
LOOK = {"type": (1, 65535), "head": (0, 132), "body": (0, 132), "legs": (0, 132), "feet": (0, 132), "addons": (0, 3)}
MOST_SHOP = 60
SAY = {"key": "A chave usa letras minúsculas, números e _.", "name": "O nome começa com maiúscula e usa só letras, espaço, ' e -, até 29.", "place": "Falta dizer onde ele fica: um ponto do mapa ou o templo de uma cidade.",
       "many": "No máximo {} respostas juntas.", "deep": "No máximo {} andares de conversa.", "words": "Falta uma palavra do jogador. No máximo {}.", "word": "A palavra \"{}\" é curta ou longa demais.",
       "taken": "\"{}\" já é do jogo: oi, tchau e a loja usam essa palavra.", "twice": "A palavra \"{}\" aparece duas vezes no mesmo lugar.", "say": "Falta a fala, até 240 letras.", "percent": "A fala não pode ter o sinal %.",
       "refuse": "Falta a fala para quem não tem o nível ou o preço.", "level": "Nível de 1 a 2500.", "gold": "Ouro de 1 a 100 milhões.", "items": "Itens pedidos: até 5, de 1 a 100 de cada.", "act": "Ação desconhecida.",
       "travel": "A viagem precisa de um ponto x, y, z.", "give": "Itens dados: até 5, de 1 a 100 de cada.", "free": "Dar um item de graça deixa pedir sem fim. Coloque um preço.", "window": "A janela \"{}\" não existe.",
       "promise": "A fala oferece {{{}}}, mas nenhuma resposta ouve essa palavra.", "nodes": "Conversa sem dados."}


class NpcMakerError(ValueError):
    pass


def _module(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def key_of(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_")[:24].strip("_")


def tree(nodes: List[Dict[str, Any]], tabs: int) -> str:
    """the conversation as Lua: one answer a line, the answers below it one step in"""
    rows = []
    for n in nodes:
        head = ", ".join(f"{k} = {lua_tree.to_lua(v, 0, 10 ** 6)}" for k, v in n.items() if k != "nodes")
        below = f",\n{chr(9) * (tabs + 2)}nodes = {tree(n['nodes'], tabs + 2)}" if n.get("nodes") else ""
        rows.append("\t" * (tabs + 1) + "{" + head + below + "}")
    return "{\n" + ",\n".join(rows) + "\n" + "\t" * tabs + "}" if rows else "{}"


def row_text(npc: Dict[str, Any]) -> str:
    """tools/install_forge_npcs.py reads the key and the name from the first two lines"""
    return ("\t\t{\n" + f"\t\t\tkey = {lua_tree.quote(npc['key'])},\n\t\t\tname = {lua_tree.quote(npc['name'])},\n\t\t\tplace = {lua_tree.to_lua(npc['place'])},\n"
            + f"\t\t\tnodes = {tree(npc['nodes'], 3)}\n" + "\t\t}")


def fresh_xml(npc: Dict[str, Any]) -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- {npc["name"]}: made in the Forge (O1082). The conversation and the place: server/data/scripts/chaos/{NAME}\n'
            f'     (key {npc["key"]}); installed by server/tools/install_forge_npcs.py; server/README.md "Forge NPCs (O1082)". -->\n'
            f'<npc name="{npc["name"]}" script="forge_{npc["key"]}.lua" walkinterval="0" floorchange="0">\n\t<health now="100" max="100" />\n\t<look type="1" />\n\t<parameters>\n\t</parameters>\n</npc>\n')


def script_text(npc: Dict[str, Any]) -> str:
    return (f"-- {npc['name']}: an NPC made in the Forge (O1082; server/data/scripts/chaos/{NAME}). The dialogue is shared:\n-- forge_npc.lua (this NPC's own Lua state).\n"
            f"FORGE_NPC = \"{npc['key']}\"\ndofile(\"data/npc/scripts/forge_npc.lua\")\n")


class NpcMakerStore:
    def __init__(self, cfg: ForgeConfig, npcs: Any, index: Any, configs: ConfigsStore) -> None:
        self.cfg, self.npcs, self.index, self.configs = cfg, npcs, index, configs
        self.repo = cfg.resolved_repo_dir()
        self.texts = TextsStore(cfg)
        self.lock = threading.RLock()
        self._base: Optional[Dict[int, Any]] = None

    # ---------------------------------------------------------------- reading
    def _read(self, rel: str) -> str:
        return (self.repo / rel).read_bytes().decode("utf-8")

    @staticmethod
    def _rows(text: str) -> lua_tree.Node:
        node = next((n for n in lua_tree.parse(text).walk() if n.keyed and n.key == "npcs" and n.kind == "table"), None)
        if node is None:
            raise NpcMakerError(f"Não achei a lista npcs em {NAME}.")
        return node

    def _pt(self) -> Dict[str, str]:
        self.texts.reload()
        return {_lua_unescape(r["key"]): r.get("pt", "") for r in self.texts.entries.get("server") or []}

    def windows(self) -> Dict[str, str]:
        """key -> NPC of every window an answer can open"""
        text = self._read(SERVICE)
        for n in lua_tree.parse(text).walk():
            if n.kind == "table" and n.child("banker") is not None:
                return {r.key: lua_tree.plain(r.child("name"), text) for r in n.items if r.kind == "table" and r.child("window") is not None}
        return {}

    def overview(self) -> Dict[str, Any]:
        text = self._read(REL)
        return {"npcs": [{"key": r["key"], "name": r["name"]} for r in lua_tree.plain(self._rows(text), text) or []], "windows": self.windows()}

    def detail(self, key: str) -> Dict[str, Any]:
        text, pt = self._read(REL), self._pt()
        npc = next((r for r in lua_tree.plain(self._rows(text), text) or [] if r["key"] == key), None)
        if npc is None:
            raise KeyError("Este NPC não foi feito na Forge.")
        xml = npc_xml.parse_npc_xml(self._read(f"server/data/npc/{npc['name']}.xml"))
        params = {p["key"]: p["value"] for p in xml["parameters"]}
        messages = {k: params.get(p, "") for k, p in MESSAGES.items()}
        said = [*messages.values(), *self._said(npc["nodes"] or [])]
        return {"new": False, "npc": {**npc, "nodes": self._lists(npc["nodes"])}, "look": {k: int(xml["look"].get(k) or 0) for k in LOOK}, "walks": int(xml["walkinterval"] or 0) > 0, "messages": messages,
                "buy": [{"name": r["name"], "id": r["item_id"], "price": r["price"]} for r in _parse_shop_param(params.get("shop_buyable", ""), "buy")],
                "sell": [{"name": r["name"], "id": r["item_id"], "price": r["price"]} for r in _parse_shop_param(params.get("shop_sellable", ""), "sell")],
                "words": {t: pt.get(t, "") for t in said if t}, "windows": self.windows()}

    def _lists(self, nodes: Any) -> List[Dict[str, Any]]:
        return [{**n, **({"nodes": self._lists(n["nodes"])} if n.get("nodes") else {})} for n in nodes or []]  # an empty Lua table is no dict

    @staticmethod
    def _said(nodes: List[Dict[str, Any]]) -> List[str]:
        out: List[str] = []
        for n in nodes:
            out += [t for t in (n.get("say"), n.get("refuse")) if t] + NpcMakerStore._said(n.get("nodes") or [])
        return list(dict.fromkeys(out))

    @staticmethod
    def _words(nodes: List[Dict[str, Any]]) -> List[str]:
        return [w for n in nodes for w in [*n["words"], *NpcMakerStore._words(n.get("nodes") or [])]]

    # ---------------------------------------------------------------- the body of the page, every field known
    @staticmethod
    def _text(v: Any, where: str, most: int = 240, xml: bool = False) -> str:
        s = re.sub(r"\s+", " ", str(v or "")).strip()
        if len(s) > most:
            raise NpcMakerError(f"{where}: até {most} letras.")
        if any(ord(c) < 32 or ord(c) > 126 for c in s):
            raise NpcMakerError(f"{where}: a fala do servidor é em inglês, sem acento. O português tem o seu campo.")
        if xml and re.search(r'["<>&%]', s):
            raise NpcMakerError(f'{where}: sem aspas, <, >, & ou %.')
        return s

    @staticmethod
    def _int(v: Any, where: str) -> int:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v):
            raise NpcMakerError(f"{where}: um número inteiro.")
        return int(v)

    def _pairs(self, v: Any, where: str) -> List[List[int]]:
        if not isinstance(v, list) or not all(isinstance(r, list) and len(r) == 2 for r in v):
            raise NpcMakerError(f"{where}: itens sem dados.")
        return [[self._int(r[0], where), self._int(r[1], where)] for r in v]

    def _nodes(self, given: Any, path: str = "") -> List[Dict[str, Any]]:
        if not isinstance(given, list) or len(given) > 40 or path.count(".") > 8:
            raise NpcMakerError("Conversa sem dados ou grande demais.")
        out = []
        for i, g in enumerate(given, 1):
            where = f"Resposta {path}{i}"
            if not isinstance(g, dict) or not isinstance(g.get("words"), list):
                raise NpcMakerError(f"{where}: sem dados.")
            n: Dict[str, Any] = {"words": [w for w in (re.sub(r"\s+", " ", re.sub(r"[^\w' -]", "", str(w))).strip().lower() for w in g["words"][:20]) if w]}
            for k in ("level", "gold"):
                if g.get(k):
                    n[k] = self._int(g[k], where)
            if g.get("items"):
                n["items"] = self._pairs(g["items"], where)
            if n.keys() & {"level", "gold", "items"}:
                n["refuse"] = self._text(g.get("refuse"), where)
            n["say"] = self._text(g.get("say"), where)
            d = g.get("does")
            if isinstance(d, dict) and d.get("act"):
                act = str(d["act"])
                n["does"] = {"act": act}
                if act == "travel":
                    n["does"].update({k: self._int(d.get(k) or 0, where) for k in "xyz"})
                elif act == "give":
                    n["does"]["items"] = self._pairs(d.get("items") or [], where)
                elif act == "window":
                    n["does"]["window"] = str(d.get("window") or "")
            if g.get("nodes"):
                n["nodes"] = self._nodes(g["nodes"], f"{path}{i}.")
            out.append(n)
        return out

    def _clean(self, body: Dict[str, Any], old: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        g = body.get("npc")
        if not isinstance(g, dict):
            raise NpcMakerError("NPC sem dados.")
        name = old["npc"]["name"] if old else re.sub(r"\s+", " ", str(g.get("name") or "")).strip()
        p = g.get("place") if isinstance(g.get("place"), dict) else {}
        place: Dict[str, Any] = {"town": self._int(p["town"], "Cidade")} if p.get("town") else {k: self._int(p.get(k) or 0, "Lugar") for k in "xyz"}
        where = str(p.get("map") or "").strip()
        if where:
            if not re.fullmatch(r"[\w-]{1,60}", where):
                raise NpcMakerError("Nome do mapa: letras, números, _ e -.")
            place["map"] = where
        look, given = {}, body.get("look") or {}
        for k, (lo, hi) in LOOK.items():
            look[k] = self._int(given.get(k) or 0, "Aparência")
            if not lo <= look[k] <= hi:
                raise NpcMakerError(f"Aparência, {k}: de {lo} a {hi}.")
        shop: Dict[str, List[Dict[str, Any]]] = {}
        for side in ("buy", "sell"):
            rows = body.get(side) or []
            if not isinstance(rows, list) or len(rows) > MOST_SHOP:
                raise NpcMakerError(f"Loja: até {MOST_SHOP} itens de cada lado.")
            shop[side] = []
            for r in rows:
                iid, price = self._int((r or {}).get("id"), "Loja"), self._int((r or {}).get("price"), "Loja")
                it = self.index.items.get(iid)
                if it is None:
                    raise NpcMakerError(f"Loja: o item {iid} não existe.")
                label = re.sub(r"[,;\"<>&]", "", str(r.get("name") or it["name"])).strip()
                if not label:
                    raise NpcMakerError(f"Loja: o item {iid} não tem nome. Escreva o nome em inglês.")
                if not label.isascii() or len(label) > 40:
                    raise NpcMakerError(f"Loja, {label[:40]}: o nome é em inglês, até 40 letras.")
                if not 1 <= price <= 10 ** 9:
                    raise NpcMakerError(f"Loja, {label}: o preço vai de 1 a 1 bilhão.")
                if any(q["id"] == iid for q in shop[side]):
                    raise NpcMakerError(f"Loja: {label} aparece duas vezes.")
                shop[side].append({"name": label, "id": iid, "price": price})
        messages = {k: self._text((body.get("messages") or {}).get(k), {"greet": "Saudação", "farewell": "Despedida", "walkaway": "Saiu andando"}[k], 240, xml=True) for k in MESSAGES}
        return {"npc": {"key": old["npc"]["key"] if old else key_of(name), "name": name, "place": place, "nodes": self._nodes(g.get("nodes") or [])}, "look": look, "walks": bool(body.get("walks")), "messages": messages, **shop}

    # ---------------------------------------------------------------- the game's own rules
    def _ask(self, c: Dict[str, Any], pt: Dict[str, str], who: Any = None, lines: Any = None) -> Dict[str, Any]:
        exe = shutil.which("luajit") or shutil.which("lua5.3") or shutil.which("lua")
        if not exe:
            raise NpcMakerError("Falta o Lua neste computador (luajit ou lua5.3). A conversa usa o script do próprio servidor.")
        who = who if isinstance(who, dict) else {}
        hero: Dict[str, Any] = {"lang": "en" if who.get("lang") == "en" else "pt-BR", "level": max(1, min(2500, int(who.get("level") or 100))), "gold": max(0, min(10 ** 9, int(who.get("gold") or 0))),
                                "fight": who.get("fight") is True, "items": {int(k): max(0, min(100000, int(v))) for k, v in (who.get("items") or {}).items()}}
        said = [str(s)[:200] for s in (lines if isinstance(lines, list) else [])[:200]]
        params = {MESSAGES[k]: v for k, v in c["messages"].items()}
        if c["buy"] or c["sell"]:
            params["module_shop"] = "1"
        spec = {"npc": c["npc"], "params": params, "pt": pt, "windows": {k: True for k in self.windows()}, "who": hero, "lines": said}
        folder = self.repo / "tools" / "forge" / "out" / "npctalk"
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / f"{uuid.uuid4().hex}.lua"
        tmp.write_text("return " + lua_tree.to_lua(spec) + "\n", encoding="utf-8")
        try:
            r = subprocess.run([exe, "../tools/forge/npctalk.lua", str(tmp)], cwd=self.repo / "server", capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise NpcMakerError("A conversa demorou demais.")
        finally:
            tmp.unlink(missing_ok=True)
        got = json.loads(r.stdout) if r.returncode == 0 else {"error": (r.stderr or r.stdout).strip()[-300:]}
        if got.get("error"):
            raise NpcMakerError(f"O script do servidor não aceitou o NPC: {got['error']}")
        return got

    def _shop_problems(self, c: Dict[str, Any]) -> List[str]:
        """tools/ci/check_npc_prices.py on the shops of the repository, of the base server when there is one, and this NPC's"""
        check = _module(self.repo / "tools" / "ci" / "check_npc_prices.py", "forge_check_npc_prices")
        ours = f"{c['npc']['name']}.xml"
        shops = {i: {s: [e for e in v[s] if e[0] != ours] for s in ("buy", "sell")} for i, v in check.B.shops(str(self.repo / "server" / "data")).items()}
        if self.cfg.resolved_base_dir() is not None:
            if self._base is None:
                self._base = check.B.shops(str(self.cfg.resolved_base_dir()))
            for i, v in self._base.items():
                for s in ("buy", "sell"):
                    shops.setdefault(i, {"buy": [], "sell": []})[s] += [e for e in v[s] if e[0] != ours]
        mine = set()
        for side in ("buy", "sell"):  # buy: the player buys from him
            for r in c[side]:
                mine.add(r["id"])
                shops.setdefault(r["id"], {"buy": [], "sell": []})[side].append((ours, r["price"]))
        prices, out = check.table_prices(str(self.repo / "server" / "data" / "lib" / "chaos_item_prices_data.lua")), []
        for iid, _ in check.loops({i: v for i, v in shops.items() if i in mine}, prices):
            low = min(shops[iid]["buy"], key=lambda e: e[1])
            high = max([*shops[iid]["sell"], *([("Loot Buyer", prices[iid])] if iid in prices else [])], key=lambda e: e[1])
            out.append(f"Loja, {self.index.items.get(iid, {}).get('name', iid)}: {low[0].removesuffix('.xml')} vende por {low[1]} e {high[0].removesuffix('.xml')} paga {high[1]}. Dá ouro sem fim.")

        def walk(nodes: List[Dict[str, Any]], path: str) -> None:
            for i, n in enumerate(nodes, 1):
                d = n.get("does") or {}
                for iid, _ in [*(n.get("items") or []), *(d.get("items") or [])]:
                    if iid not in self.index.items:
                        out.append(f"Resposta {path}{i}: o item {iid} não existe.")
                worth = lambda rows: sum(max([prices.get(q[0], 0), {2148: 1, 2152: 100, 2160: 10000}.get(q[0], 0), *(p for _, p in shops.get(q[0], {}).get("sell", []))]) * q[1] for q in rows or [])
                cost = int(n.get("gold") or 0) + worth(n.get("items"))
                if d.get("act") == "give" and worth(d.get("items")) > cost:
                    out.append(f"Resposta {path}{i}: dá {worth(d['items'])} de ouro em itens e custa {cost}. Dá ouro sem fim.")
                walk(n.get("nodes") or [], f"{path}{i}.")
        walk(c["npc"]["nodes"], "")
        return out

    # ---------------------------------------------------------------- one change
    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        key = str(body.get("key") or "")
        old = self.detail(key) if key else None
        text = self._read(REL)
        rows = self._rows(text).items
        have = lua_tree.plain(self._rows(text), text) or []
        slices = [text[n.start:n.end] for n in rows]
        files: Dict[str, Tuple[Optional[str], Optional[str]]] = {}

        def put(rel: str, new: Optional[str]) -> None:
            path = ensure_under(self.repo / rel, self.repo)
            was = self._read(rel) if path.is_file() else None
            if was != new:
                files[rel] = (was, new)

        def config(parts: List[str]) -> None:
            node = self._rows(text)
            new = text[:node.start] + "{\n" + "".join(f"\t\t{p}{',' if i < len(parts) - 1 else ''}\n" for i, p in enumerate(parts)) + "\t}" + text[node.end:]
            wrong = compiles(new)
            if wrong:
                raise NpcMakerError(f"O Lua não aceitou a mudança: {wrong}")
            put(REL, new)

        if body.get("delete"):
            if old is None:
                raise NpcMakerError("Este NPC ainda não foi gravado.")
            config([s for s, r in zip(slices, have) if r["key"] != key])
            put(f"server/data/npc/{old['npc']['name']}.xml", None)
            put(f"server/data/npc/scripts/forge_{key}.lua", None)
            return {"key": key, "name": old["npc"]["name"], "files": files, "problems": [], "clean": None, "pt": {}}

        c = self._clean(body, old)
        npc, problems = c["npc"], []
        if old is None:
            taken = {str(r["entry"]["name"]).lower() for r in self.npcs.npcs.values()} | {str(r["name"]).lower() for r in have}
            if npc["name"].lower() in taken:
                problems.append(f"Já existe um NPC com o nome {npc['name']}.")
            elif any(r["key"] == npc["key"] for r in have):
                problems.append(f"Já existe um NPC com a chave {npc['key']}. Mude o nome.")
        given, known, pt = body.get("words") if isinstance(body.get("words"), dict) else {}, self._pt(), {}
        said = [*(m for m in c["messages"].values() if m), *self._said(npc["nodes"])]
        words = now = self._read(WORDS)
        rules = _module(self.repo / "tools" / "ci" / "check_pt_terms.py", "forge_check_pt_terms")
        for en in dict.fromkeys(said):
            w = re.sub(r"\s+", " ", str(given.get(en, known.get(en, "")) or "")).strip()
            pt[en] = w
            if not w:
                problems.append(f"Falta o português de: {en}")
                continue
            wrong = check_placeholders(en, w) or next((why for rx, why in rules.BANNED if rx.search(w)), None)
            if wrong or "%" in w:
                problems.append(f"Português de \"{en}\": {wrong or 'sem o sinal %'}")
            elif w != known.get(en):
                _, now, v = self.texts._apply_change("server", en, w, is_new=en not in known, text=now)
                if not v["ok"]:
                    raise NpcMakerError(f"Português: {v['errors'][0]['message']}")
        heard = self._words(npc["nodes"])
        shop = {"trade", "troca", "comprar", "vender", "buy", "sell"} if c["buy"] or c["sell"] else set()
        for en, w in pt.items():
            for q in re.findall(r"\{([^}]+)\}", w):
                line = f" {re.sub(r'[^\w]+', ' ', q.lower()).strip()} "
                if q.lower() not in shop and not any(f" {h} " in line for h in heard):
                    problems.append(f"O português oferece {{{q}}}, mas nenhuma resposta ouve essa palavra.")
        got = self._ask(c, pt, body.get("who"), body.get("lines"))
        for path, code, value in got["faults"]:
            problems.append((f"Resposta {path}: " if path else "") + SAY.get(code, code).format(value))
        for k, label in (("greet", "a saudação"), ("farewell", "a despedida"), ("walkaway", "a fala de quando o jogador sai")):
            if not c["messages"][k]:
                problems.append(f"Falta {label}.")
        if c["messages"]["greet"] and "|PLAYERNAME|" not in c["messages"]["greet"]:
            problems.append("A saudação diz o nome do jogador: coloque |PLAYERNAME|.")
        for w in re.findall(r"\{([^}]+)\}", c["messages"]["greet"]):
            hears = [x for n in npc["nodes"] for x in n["words"]] + (["trade"] if c["buy"] or c["sell"] else [])
            if not any(f" {h} " in f" {re.sub(r'[^\w]+', ' ', w.lower())} " for h in hears):
                problems.append(f"A saudação oferece {{{w}}}, mas nenhuma resposta ouve essa palavra.")
        if not npc["nodes"] and not c["buy"] and not c["sell"]:
            problems.append("Ele ainda não responde nada: crie uma resposta ou uma loja.")
        problems += self._shop_problems(c)
        if not problems:
            if old is None or npc != old["npc"]:
                mine = row_text(npc).lstrip("\t")
                config([mine if r["key"] == key else s for s, r in zip(slices, have)] + ([] if old else [mine]))
            xml = f"server/data/npc/{npc['name']}.xml"
            put(xml, self._xml(c, self._read(xml) if old else fresh_xml(npc)))
            put(f"server/data/npc/scripts/forge_{npc['key']}.lua", script_text(npc))
            if now != words:
                files[WORDS] = (words, now)
        return {"key": npc["key"], "name": npc["name"], "files": files, "problems": problems, "clean": c, "talk": got["talk"], "gold": got["gold"], "items": got["items"]}

    @staticmethod
    def _xml(c: Dict[str, Any], text: str) -> str:
        entry = npc_xml.parse_npc_xml(text)
        walks = int(entry["walkinterval"] or 0) > 0
        if walks != c["walks"]:
            entry["walkinterval"] = "2000" if c["walks"] else "0"
        entry["look"] = {**entry["look"], **{k: str(v) for k, v in c["look"].items()}}
        want = {MESSAGES[k]: v for k, v in c["messages"].items()}
        for side, key in (("buy", "shop_buyable"), ("sell", "shop_sellable")):
            if c[side]:
                want["module_shop"] = "1"
                want[key] = ";".join(f"{r['name']},{r['id']},{r['price']}" for r in c[side])
        ours = {*MESSAGES.values(), "module_shop", "shop_buyable", "shop_sellable"}
        params = [{"key": p["key"], "value": want.pop(p["key"], p["value"])} for p in entry["parameters"] if p["key"] in want or p["key"] not in ours]
        entry["parameters"] = params + [{"key": k, "value": v} for k, v in want.items()]
        return npc_xml.apply_npc_edit(text, entry)

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the change checked, and the lines of the page said to the NPC by the game's own script"""
        p = self.plan({k: v for k, v in body.items() if k != "delete"})
        return {"key": p["key"], "problems": p["problems"], "changed": sorted(p["files"]), "talk": p["talk"], "gold": p["gold"], "items": p["items"]}

    def _ready(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        if p["problems"]:
            raise NpcMakerError(p["problems"][0])
        if not p["files"]:
            raise NpcMakerError("Nada mudou.")
        return p

    @staticmethod
    def _sign(p: Dict[str, Any]) -> str:
        return digest("\0".join(f"{rel}\0{a}\0{b}" for rel, (a, b) in sorted(p["files"].items())))

    def diff(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._ready(body)
        return {"ok": True, "changed": True, "diff": "\n".join(unified(a or "", b or "", rel) for rel, (a, b) in p["files"].items()), "sha": self._sign(p), "validation": {"ok": True, "errors": [], "warnings": []}}

    def save(self, body: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            p = self._ready(body)
            if body.get("sha") != self._sign(p):
                raise NpcMakerError("Os arquivos mudaram desde a comparação. Veja a diferença de novo.")
            stamp, folder, rows = time.strftime("%Y%m%d_%H%M%S"), self.cfg.backups_dir(), []
            folder.mkdir(parents=True, exist_ok=True)
            for rel, (old, new) in p["files"].items():
                path = ensure_under(self.repo / rel, self.repo)
                if old is not None:
                    (folder / f"{stamp}_{path.name}.bak").write_bytes(old.encode("utf-8"))
                rows.append({"path": str(path), "old_bytes": (old or "").encode("utf-8"), "existed": old is not None})
                if new is None:
                    path.unlink()
                    continue
                tmp = path.with_name(path.name + ".forge.tmp")
                tmp.write_bytes(new.encode("utf-8"))
                os.replace(tmp, path)
            self.npcs.reload()
        return {"ok": True, "key": p["key"], "files": sorted(p["files"]), "undo_entry": {"kind": "npcmaker", "name": f"NPC: {p['name']}", "timestamp": stamp, "files": rows}}

    def restore(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            for f in entry["files"]:
                path = ensure_under(Path(f["path"]), self.repo)
                if f["existed"]:
                    path.write_bytes(f["old_bytes"])
                else:
                    path.unlink(missing_ok=True)
            self.npcs.reload()
        return {"ok": True, "name": entry["name"], "message": f"Desfeito: {entry['name']}"}

    def start_try(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._ready(body)
        more = [{"label": rel, "kind": "checagem", "cmd": [sys.executable, "-I", rel], "cwd": ""}
                for rel in ("tools/ci/check_npc_prices.py", "tools/ci/check_pt_terms.py", "tools/ci/check_names.py", "tools/ci/check_quest_npcs.py", "server/tools/install_forge_npcs_test.py")]
        have = self.configs.checks_of(NAME)
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if lua:
            more.append({"label": "tests/i18n_test.lua", "kind": "teste", "cmd": [lua, "tests/i18n_test.lua"], "cwd": "server"})
        labels = {c["label"].split("/")[-1] for c in have}
        return self.configs.try_files(p["files"], [*have, *(c for c in more if c["label"].split("/")[-1] not in labels)], f"Testar o NPC {p['name']}", self._makers())

    @staticmethod
    def _makers() -> Tuple[Dict[str, Any], ...]:
        return ({"label": "server/tools/gen_tester_scenarios.py", "kind": "gerado", "cmd": [sys.executable, "-I", "server/tools/gen_tester_scenarios.py"], "cwd": ""},)

    def start_remake(self, undo: Any) -> Dict[str, Any]:
        return self.configs.start_remake(self._makers(), undo, "npcmaker", "Refazer os roteiros dos bots")
