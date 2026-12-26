"""Content health (O1081): what the game has too little of, what nobody uses and what is broken, read from the repository. Every row
names the place of the Forge that fixes it. Nothing is written but the list of rows the owner marked as fine (tools/forge/out)."""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Set, Tuple

BANDS = [(1, 19), (20, 49), (50, 99), (100, 199), (200, 299), (300, 499), (500, 699), (700, 999), (1000, 1249), (1250, 1499), (1500, 1749), (1750, 1999), (2000, 2249), (2250, 2500)]
FEW = 3  # a band with fewer hunts than this has no choice
WORLD = "server/tools/areaplan/world/examples/campaign_world.json"
# files that name every monster or item whatever its use: a name there is no use of it
LISTS = {"bounty_pool.lua", "monstersound_families.lua", "i18n_strings.lua", "chaos_boss_names.lua", "sell_prices.lua", "chaos_item_prices_data.lua"}


# the bosses named here fight by a script of their own: the raid's five, the Haunted Harvest's king, the Easter egg
OWN_FIGHTS = ("raid_config.lua", "harvest_event_config.lua", "easter_event_config.lua")
ULTIMATE = 45000  # ms of cooldown


def _rows(path: Path) -> List[Dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(q for q in f if not q.startswith("#")))


def row(key: Any, name: str, note: str, tab: str = "", at: Any = "", **more: Any) -> Dict[str, Any]:
    return {"key": str(key), "name": name, "note": note, "tab": tab, "at": str(at), **more}


class HealthStore:
    def __init__(self, repo: Path, monsters: Any, items: Any, npcs: Any, texts: Any, bosses: Any, spells: Any) -> None:
        self.repo, self.monsters, self.items, self.npcs, self.texts, self.bosses, self.spells = Path(repo), monsters, items, npcs, texts, bosses, spells
        self.lock = threading.Lock()
        self.fine_path = self.repo / "tools" / "forge" / "out" / "health_fine.json"

    # ---------------------------------------------------------------- what the repository says
    def _read(self, rel: str) -> str:
        p = self.repo / rel
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""

    def hunts(self) -> Dict[str, List[Dict[str, Any]]]:
        """today's map (the hall's stock hunts and the planned areas) and the campaign world"""
        today = [{"name": r["name"], "level": [int(r["lo"]), int(r["hi"])], "plan": ""} for r in _rows(self.repo / "server/tools/hall_hunts.csv") if r["kind"] == "hunt"]
        for p in sorted((self.repo / "server/tools/areaplan/plans").glob("*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("level") and d.get("spawns"):
                today.append({"name": d.get("name") or p.stem, "level": d["level"], "plan": p.stem})
        world = json.loads(self._read(WORLD) or "{}")
        camp = [{"name": z["name"], "level": z["level"], "plan": ""} for c in world.get("campaign", {}).get("continents", []) for a in c["acts"] for z in a.get("zones", []) if z.get("level")]
        return {"today": today, "campaign": camp}

    def bands(self) -> List[Dict[str, Any]]:
        h = self.hunts()
        return [{"from": lo, "to": hi, **{k: [q["name"] for q in v if q["level"][0] <= hi and q["level"][1] >= lo] for k, v in h.items()}} for lo, hi in BANDS]

    def _lua(self) -> List[Tuple[str, str]]:
        """every server script without its comments"""
        return [(p.name, re.sub(r"--[^\n]*", "", p.read_text(encoding="utf-8", errors="replace"))) for p in sorted((self.repo / "server/data").rglob("*.lua")) if p.name not in LISTS]

    # ---------------------------------------------------------------- the lists
    def s_bands(self, _lua: Any) -> Iterable[Dict[str, Any]]:
        for b in self.bands():
            for k, where in (("today", "Mapa de hoje"), ("campaign", "Mundo da campanha")):
                if len(b[k]) < FEW:
                    yield row(f"{k}-{b['from']}", f"Nível {b['from']} a {b['to']}", f"{where}: {', '.join(b[k]) if b[k] else 'nenhuma caçada'}.", "map", "", bad=not b[k])

    def s_monsters(self, lua: List[Tuple[str, str]]) -> Iterable[Dict[str, Any]]:
        used: Set[str] = {n.lower() for _, t in lua for n in re.findall(r"[\"']([^\"'\n]{3,60})[\"']", t)}
        for p in [*(self.repo / "server/tools/areaplan").rglob("*.json"), *(self.repo / "server/tools").glob("*.json")]:
            used |= {n.lower() for n in re.findall(r'"([^"\n]{3,60})"', p.read_text(encoding="utf-8", errors="replace"))}
        for p in [*(self.repo / "server/data/monster").glob("*_swaps.csv"), self.repo / "server/tools/late_game_spawns.csv"]:
            used |= {(r.get("new") or r.get("monster") or "").lower() for r in _rows(p)}
        for x in (self.repo / "server/data/monster/monsters/chaos").rglob("*.xml"):
            used |= {n.lower() for n in re.findall(r'<summon\b[^>]*\bname="([^"]+)"', x.read_text(encoding="utf-8", errors="replace"))}
        for m in self.monsters.list_summary():
            if m["source"] != "base" and not m["spawns"] and m["name"].lower() not in used:
                yield row(m["name"], m["name"], f"Nível {m['level']}. Não nasce em nenhum lugar e nenhum script usa.", "monsters", m["id"], look=m["look_type"])

    def _gear(self) -> List[List[str]]:
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if not lua:
            raise RuntimeError("Falta o luajit ou o lua5.3 para ler de onde vêm os itens.")
        run = subprocess.run([lua, str(Path(__file__).resolve().parent.parent / "health.lua")], cwd=self.repo / "server", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL)
        if run.returncode:
            raise RuntimeError(run.stderr.strip()[-300:])
        return [q.split("\t") for q in run.stdout.strip().split("\n") if q]

    def lone_gear(self, lua: List[Tuple[str, str]]) -> Iterable[Tuple[int, str, int, str]]:
        """the weapons and armour nobody hands out: id, name, level, origin"""
        refs = {int(n) for name, t in lua if "/lib" not in name and name.endswith("_config.lua") for n in re.findall(r"(?<![\w.])\d{4,5}(?![\w.])", t)}
        seen: Set[str] = set()
        for sid, name, level, origin, sources in sorted(self._gear(), key=lambda q: -int(float(q[2] or 0))):
            if sources or sid in seen or int(sid) in refs:
                continue
            seen.add(sid)
            name = name if not name.startswith("#") else (self.items.items_index.get(int(sid)) or {}).get("name") or ""
            if name and not name.startswith("item #"):  # a stock id without a name here: nothing to tell about it
                yield int(sid), re.sub(r"^(an?|the) ", "", name), int(float(level or 0)), origin

    def s_items(self, lua: List[Tuple[str, str]]) -> Iterable[Dict[str, Any]]:
        for sid, name, level, origin in self.lone_gear(lua):
            yield row(sid, name, f"Nível {level}. Nenhum monstro, loja, receita ou script entrega.", "items", sid, kind="Do jogo base" if origin == "stock" or not origin else "Nosso")

    def s_looks(self, lua: List[Tuple[str, str]]) -> Iterable[Dict[str, Any]]:
        """the loot pictures that came with a pair and that no loot, shop or recipe hands out yet"""
        packs = [(n, t) for n, t in lua if n.startswith("chaos_loot_icons") and n.endswith("_ids.lua")]
        used = {int(q) for n, t in lua if not n.endswith("_ids.lua") for q in re.findall(r"(?<![\w.])\d{5}(?![\w.])", t)}
        for x in (self.repo / "server/data/monster/monsters/chaos").rglob("*.xml"):
            used |= {int(q) for q in re.findall(r'<item\b[^>]*\bid="(\d+)"', x.read_text(encoding="utf-8", errors="replace"))}
        for name, text in packs:
            groups: Dict[str, List[Tuple[int, str]]] = {}
            for sid, cat, pt in re.findall(r'\{id = (\d+), category = "([^"]+)".*?namePt = "([^"]+)"', text):
                if int(sid) not in used:
                    groups.setdefault(cat, []).append((int(sid), pt))
            for cat, its in groups.items():
                yield row(f"{name}-{cat}", f"{cat}: {len(its)} itens", ", ".join(pt for _, pt in its[:6]) + (" e outros." if len(its) > 6 else "."), "loot", cat)

    def s_fights(self, lua: List[Tuple[str, str]]) -> Iterable[Dict[str, Any]]:
        own = "\n".join(t for n, t in lua if n in OWN_FIGHTS)
        for b in self.bosses.overview()["free"]:
            if f'"{b["name"]}"' in own:
                continue
            yield row(b["key"], b["name"], f"Nível {b['level']}. Só tem os ataques do arquivo do monstro." if b["level"] else "Só tem os ataques do arquivo do monstro.", "boss", b["key"], look=b.get("look"))

    def s_names(self, _lua: Any) -> Iterable[Dict[str, Any]]:
        for m in self.monsters.list_summary():
            if m["is_boss"] and not m["pt_name"]:
                yield row(m["name"], m["name"], "Chefe sem nome em português em boss_names_pt.csv.", "monsters", m["id"], look=m["look_type"])

    def s_checks(self, _lua: Any) -> Iterable[Dict[str, Any]]:
        for m in self.monsters.list_summary():
            if m["source"] == "xml":
                for e in self.monsters.detail(m["id"]).get("validation", {}).get("errors", []):
                    yield row(f"{m['name']}-{e.get('code')}", m["name"], e.get("message", ""), "monsters", m["id"], look=m["look_type"], bad=True)

    def cast_ids(self) -> Set[int]:
        """the spell ids in the client's autorotation_data.lua, without `extras` (the spells no set holds) and the heals"""
        text = (self.repo / "client/overlay/modules/game_helperrotation/autorotation_data.lua").read_text(encoding="utf-8")
        got = re.findall(r"\b(?:spells|ultimates) = \{([ \d,]+)\}", text) + re.findall(r"\bultimate = (\d+)", text)
        return {int(n) for part in got for n in re.findall(r"\d+", part)}

    def s_spells(self, _lua: Any) -> Iterable[Dict[str, Any]]:
        """the attack spells Auto setup casts at no level (its default sets, variants and ultimates) and nobody named with a reason"""
        everywhere = self.cast_ids()
        reasons = {r["words"] for f in ("spell_viability.csv", "rotation_situational.csv") for r in _rows(self.repo / "server/data/spells" / f)}
        got = [s for s in self.spells.list_spells(page_size=5000)["items"] if s["source"] == "player" and s["group"] == "attack"]
        for s in sorted(got, key=lambda q: (int(q["level"] or 0), q["name"])):
            # an ultimate is out of the rotations by rule (new_spells_config.lua RUNGS)
            if int(s["id"]) not in everywhere and s["words"] not in reasons and int(s["cooldown"] or 0) < ULTIMATE:
                yield row(s["words"], s["name"], f"Nível {s['level']}, {', '.join(s['vocations'][:3]) or 'todas as classes'}. Nenhuma rotação usa.", "spells", s["id"])

    def s_npcs(self, lua: List[Tuple[str, str]]) -> Iterable[Dict[str, Any]]:
        scripts = "\n".join(t for _, t in lua)
        for n in self.npcs.list_npcs()["items"]:
            if not n["script_exists"]:
                yield row(f"{n['id']}-script", n["name"], f"O script {n['script']} não existe.", "npcs", n["name"], bad=True)
            if n["gold_loops"]:
                yield row(f"{n['id']}-gold", n["name"], "Compra mais caro do que vende: dá para fazer ouro sem fim.", "npcs", n["name"], bad=True)
            if n["name"] not in scripts:
                yield row(f"{n['id']}-place", n["name"], "Nenhum script coloca este NPC no mapa.", "npcs", n["name"])

    def s_texts(self, _lua: Any) -> Iterable[Dict[str, Any]]:
        for src, where in (("server", "Servidor"), ("client", "Cliente")):
            for kind, why in (("missing", "Sem tradução."), ("placeholder_err", "O português não tem os mesmos campos do inglês.")):
                for t in self.texts.list_texts(src, filter_key=kind, page_size=200)["items"]:
                    yield row(f"{src}-{t['key']}", t["key"][:120], f"{where}: {why}", "texts", t["key"], source=src, bad=kind == "placeholder_err")

    def s_uniques(self, _lua: Any) -> Iterable[Dict[str, Any]]:
        for iid, u in sorted(self.items.uniques.items()):
            why = [w for ok, w in ((iid in self.items.passives, "sem efeito próprio"), (iid in self.items.flavor_pt, "sem texto em português")) if not ok]
            if why:
                yield row(iid, u.get("name") or f"#{iid}", f"Item único {' e '.join(why)}.", "items", iid)

    SECTIONS: Tuple[Tuple[str, str, str], ...] = (
        ("bands", "Faixas com pouca caçada", f"Menos de {FEW} caçadas servem estes níveis."),
        ("checks", "Monstros com erro", "A checagem da ficha acusa um erro."),
        ("texts", "Textos com problema", "Falta a tradução, ou os campos como %s não batem."),
        ("npcs", "NPCs com problema", "Script que falta, laço de ouro ou NPC que ninguém coloca."),
        ("monsters", "Monstros sem uso", "Existem no jogo e não aparecem para ninguém."),
        ("items", "Equipamentos que ninguém entrega", "A arma ou peça existe e o jogador não tem como conseguir."),
        ("looks", "Itens de saque prontos e parados", "Os desenhos vieram com o par e nenhum monstro, loja ou receita usa."),
        ("fights", "Chefes sem luta própria", "Dá para montar a luta por fases."),
        ("spells", "Magias fora das rotações", "O Auto setup não usa em nenhum nível, e ninguém anotou o motivo em rotation_situational.csv."),
        ("uniques", "Itens únicos incompletos", "Sem efeito próprio ou sem texto em português."),
        ("names", "Chefes sem nome em português", "Aparecem em inglês para todos."),
    )

    # ---------------------------------------------------------------- the page
    def report(self) -> Dict[str, Any]:
        with self.lock:
            lua, fine, out = self._lua(), self._fine(), []
            for key, title, what in self.SECTIONS:
                make: Callable[[Any], Iterable[Dict[str, Any]]] = getattr(self, f"s_{key}")
                try:
                    rows, why = list(make(lua)), ""
                except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as e:
                    rows, why = [], str(e)[:300] or type(e).__name__
                for r in rows:
                    r["fine"] = f"{key}:{r['key']}" in fine
                out.append({"key": key, "title": title, "what": what, "rows": rows, "why": why, "open": sum(not r["fine"] for r in rows)})
            return {"sections": out, "bands": self.bands(), "few": FEW}

    def _fine(self) -> Set[str]:
        try:
            return set(json.loads(self.fine_path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return set()

    def mark(self, section: str, key: str, fine: bool) -> Dict[str, Any]:
        """the owner looked at a row and it stays as it is, or it counts again"""
        if section not in {s[0] for s in self.SECTIONS} or not key or len(key) > 400:
            raise ValueError("Linha desconhecida.")
        with self.lock:
            now = self._fine()
            (now.add if fine else now.discard)(f"{section}:{key}")
            self.fine_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.fine_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(sorted(now), ensure_ascii=False, indent=0), encoding="utf-8")
            tmp.replace(self.fine_path)
        return {"fine": fine}
