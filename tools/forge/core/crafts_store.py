"""Crafting and collections (O1159): orbs, gems, essences, runes, the Recipe Cube, the Rarity Forge, trophies, tree jewels, the Soul Album, the
card sets and the recipes of the tables. What each asks in kills, gold and hours comes from the server's own rules (crafts.lua); a changed
number is tried on a copy and saved in its config with the place of every other line kept."""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError

HERE = Path(__file__).resolve().parent.parent
RECIPES = "server/data/items/base_recipes.csv"
FILES = {n: f"server/data/{'lib' if n in ('chaos_craftlayer', 'chaos_gems') else 'scripts/chaos'}/{n}_config.lua" for n in
         ("loot", "chaos_craftlayer", "chaos_gems", "rarityforge", "trophies", "tree_jewels", "soulalbum", "cards", "chase_pity")}
DROP = (("normal", "Normal"), ("magic", "Mágico"), ("rare", "Raro"), ("legendary", "Lendário"), ("boss", "Chefe"))
BIG = 1_000_000_000
BOOKS = {"armorsmith": "Armaduras", "weaponsmith": "Armas", "generalcrafting": "Geral", "herbalist": "Ervas", "jewelsmith": "Joias", "mining": "Mineração", "woodcutting": "Madeira"}
CUBE = {"element": "3 raras do mesmo tipo com o elemento escolhido", "essence": "3 essências em uma melhor", "unique": "3 cópias de um único, com mais um encaixe", "packtier_chest": "3 peças de caçada em uma de baú",
        "packtier_boss": "3 peças de baú em uma de chefe", "packset": "3 peças de um conjunto em outra dele"}
DIFF = {"harmless": "Inofensivo", "easy": "Fácil", "medium": "Médio", "hard": "Difícil", "challenging": "Desafiador", "deadly": "Mortal"}
MATE = {"Fire": "Fogo", "Earth": "Terra", "Death": "Morte", "Holy": "Sagrado", "Energy": "Energia", "Ice": "Gelo", "Drown": "Afogamento"}


class CraftsStore(FilePlan):
    KIND = "crafts"
    MAKERS_LABEL = "Refazer o que lê o artesanato"

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, items: Any) -> None:
        super().__init__(cfg, configs)
        self.items = items  # item_store: names, prices

    @property
    def MAKERS(self) -> Tuple[Dict[str, Any], ...]:  # type: ignore[override]
        rows: Dict[str, Dict[str, Any]] = {}
        for rel in FILES.values():
            rows.update({m["label"]: m for m in self.configs.makers_of(Path(rel).name)})
        return tuple(rows.values())

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        rows: Dict[str, Dict[str, Any]] = {}
        for rel in plan["files"]:
            rows.update({c["label"]: c for c in self.configs.checks_of(Path(rel).name)})
        return list(rows.values())

    # ---------------------------------------------------------------- reading
    def _lua(self, *args: str) -> str:
        exe = shutil.which("luajit") or shutil.which("lua5.3")
        if not exe:
            raise PlanError("Falta o luajit ou o lua5.3 para fazer a conta do artesanato.")
        r = subprocess.run([exe, str(HERE / "crafts.lua"), str(HERE), *args], cwd=self.repo / "server", capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode:
            raise PlanError("O servidor não aceitou estes números: " + (r.stderr.strip().splitlines() or ["sem mensagem"])[0][-240:])
        return r.stdout

    def _count(self, level: int, files: Dict[str, Tuple[str, str]]) -> Dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            for rel, (_, new) in files.items():
                p = Path(tmp) / rel.split("/", 1)[1]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(new, encoding="utf-8", newline="")
            return json.loads(self._lua(tmp if files else "-", str(level)))

    @staticmethod
    def _at(root: lua_tree.Node, path: str) -> Optional[lua_tree.Node]:
        """"drop.chance.boss", "steps.2.gold", "entries.id=29857.chance.rare" inside the table the file returns"""
        n: Optional[lua_tree.Node] = root
        for part in path.split("."):
            if n is None:
                return None
            if part.isdigit():
                n = n.items[int(part) - 1] if 0 < int(part) <= len(n.items) else None
            elif "=" in part:
                k, v = part.split("=", 1)
                n = next((q for q in n.items if q.kind == "table" and q.child(k) is not None and str(q.child(k).value) == v), None)  # type: ignore[union-attr]
            else:
                n = n.child(part)
        return n

    def _roots(self) -> Dict[str, Tuple[str, lua_tree.Node]]:
        out = {}
        for name, rel in FILES.items():
            text = self._read(rel)
            root = lua_tree.parse(text)
            out[name] = (text, next(n for n in root.items if n.kind == "table" and n.key == "return") if name != "cards" else next(n for n in root.items if n.key == "C.sets"))
        return out

    def tables(self, roots: Dict[str, Tuple[str, lua_tree.Node]]) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """(the tables of the page, every number it may change: {id: {value, lo, hi, step}})"""
        fields: Dict[str, Dict[str, Any]] = {}
        tables: List[Dict[str, Any]] = []

        def field(file: str, path: str, lo: float, hi: float) -> Optional[str]:
            n = self._at(roots[file][1], path)
            if n is None or n.kind != "num":
                return None
            v = float(n.value)
            fields[f"{file}:{path}"] = {"value": int(v) if v == int(v) else v, "lo": lo, "hi": hi, "whole": "." not in str(n.value)}
            return f"{file}:{path}"

        def table(key: str, title: str, note: str, heads: List[str], rows: List[Tuple[str, str, List[Optional[str]]]], extra: Tuple[Tuple[str, Optional[str]], ...] = ()) -> None:
            tables.append({"key": key, "title": title, "note": note, "heads": heads, "rows": [{"key": k, "name": n, "cells": c} for k, n, c in rows], "extra": [{"label": a, "field": f} for a, f in extra if f]})

        def drops(file: str, path: str) -> List[Optional[str]]:
            return [field(file, f"{path}.{k}", 0, 10000) for k, _ in DROP]
        chances = [t for _, t in DROP]
        entries = self._at(roots["loot"][1], "currency.entries")
        table("orbs", "Orbes", "Chance em 10.000 abates, por tipo de monstro.", chances,
              [(f"orb{e.child('id').value}", str(e.child("name").value), drops("loot", f"currency.entries.id={e.child('id').value}.chance")) for e in (entries.items if entries else []) if e.kind == "table"],
              (("Nível mínimo do monstro", field("loot", "currency.minMonsterLevel", 0, 2500)),))
        tiers = self._at(roots["chaos_gems"][1], "tiers")
        table("gems", "Gemas", "O tempo é para uma gema de um tipo escolhido, juntando três de cada vez.", ["Tirar do encaixe"],
              [(f"gem{i}", str(t.value), [field("chaos_gems", f"removeCost.{i}", 0, BIG)]) for i, t in enumerate(tiers.items if tiers else [], 1)],
              tuple((f"Chance em 10.000, {t.lower()}", field("chaos_gems", f"drop.chance.{k}", 0, 10000)) for k, t in DROP))
        layer = roots["chaos_craftlayer"][1]
        table("essences", "Essências", "O tempo é para uma essência de uma família escolhida, com o ouro de usar.", ["Ouro para usar", "Do nível", "Ao nível"],
              [(f"essence{i}", str(t.child("name").value), [field("chaos_craftlayer", f"essences.tiers.{i}.{k}", lo, hi) for k, lo, hi in (("gold", 0, BIG), ("minLevel", 1, 2500), ("maxLevel", 1, 99999))]) for i, t in enumerate(self._at(layer, "essences.tiers").items, 1)],  # type: ignore[union-attr]
              tuple((f"Chance em 10.000, {t.lower()}", field("chaos_craftlayer", f"essences.drop.{k}", 0, 10000)) for k, t in DROP))
        table("runes", "Runas de encaixe", "O tempo é para uma runa escolhida.", ["Valor do efeito"],
              [(str(t.child("key").value), str(t.child("name").value), [field("chaos_craftlayer", f"runes.list.{i}.value", 1, 1000)]) for i, t in enumerate(self._at(layer, "runes.list").items, 1)],  # type: ignore[union-attr]
              (*((f"Chance em 10.000, {t.lower()}", field("chaos_craftlayer", f"runes.drop.{k}", 0, 10000)) for k, t in DROP), ("Ouro para tirar", field("chaos_craftlayer", "runes.removeCost", 0, BIG)), ("Nível mínimo do monstro", field("chaos_craftlayer", "runes.minLevel", 1, 2500))))
        table("cube", "Cubo de receitas", "O ouro de cada receita. O tempo não conta os itens que entram.", ["Ouro"],
              [(k, t, [field("chaos_craftlayer", f"recipes.key={k.split('_')[0]}.gold" + (f".{k.split('_')[1]}" if "_" in k else ""), 0, BIG)]) for k, t in CUBE.items()])
        steps = self._at(roots["rarityforge"][1], "steps")
        table("rarityforge", "Forja de raridade", "Para uma peça de nível 100. O tempo soma o ouro e a caça das essências, de qualquer família.", ["Ouro", "Essência, 1 a 4", "Quantas"],
              [(f"step{i}", "", [field("rarityforge", f"steps.{i}.{k}", lo, hi) for k, lo, hi in (("gold", 1, BIG), ("tier", 1, 4), ("count", 1, 100))]) for i in range(1, len(steps.items if steps else []) + 1)],
              (("Chance do Divine, de 0 a 1", field("rarityforge", "divine.chance", 0.001, 1)), ("Nível para abrir", field("rarityforge", "minLevel", 1, 2500)), ("Mínimo sobre a venda no NPC", field("rarityforge", "npcFloor", 1, 10))))
        table("trophies", "Troféus", "Abates do mesmo chefe até o troféu.", ["Ouro da fusão"],
              [("grade1", "Bronze", []), *((f"grade{i + 1}", n, [field("trophies", f"fuse.gold.{i}", 0, BIG)]) for i, n in ((1, "Prata"), (2, "Ouro")))],
              (("Chance por abate, de 0 a 1", field("trophies", "drop.chance", 0.001, 1)), ("Cópias por fusão", field("trophies", "fuse.copies", 2, 20))))
        table("jewels", "Joias da árvore", "Uma joia qualquer, e uma de um tipo escolhido.", [],
              [("any1", "Chipped, qualquer", []), ("one1", "Chipped, escolhida", []), ("any2", "Flawless, qualquer", []), ("one2", "Flawless, escolhida", [])],
              (*((f"Chance em 10.000, {t.lower()}", field("tree_jewels", f"drop.chance.{k}", 0, 10000)) for k, t in DROP), ("Chipped a partir do nível", field("tree_jewels", "grades.1.minLevel", 1, 2500)),
               ("Flawless a partir do nível", field("tree_jewels", "grades.2.minLevel", 1, 2500)), ("Ativas ao mesmo tempo", field("tree_jewels", "maxActive", 1, 10))))
        table("album", "Álbum de almas", "O tempo de uma alma, e o de uma página de oito, por dificuldade do monstro.", ["Preço em pó"],
              [(k, t, [field("soulalbum", f"dust.soulPrice.{k}", 1, 1000)]) for k, t in DIFF.items()],
              (("Almas por estágio", field("soulalbum", "soul.perStage", 1, 100)), ("Mínimo de abates por alma", field("soulalbum", "soul.minKills", 1, 10000)), ("Dano por página (%)", field("soulalbum", "bonus.perPage", 0, 10)),
               ("Dano máximo por família (%)", field("soulalbum", "bonus.maxPerFamily", 0, 20)), ("Dano máximo somado (%)", field("soulalbum", "bonus.maxTotal", 0, 30)), ("Pó por alma repetida", field("soulalbum", "dust.soulRecycle", 0, 100))))
        table("sets", "Conjuntos de cartas", "O efeito de um conjunto de cartas do mesmo elemento.", ["Força (%)", "Tempo (ms)"],
              [(k, MATE[k], [field("cards", f"by.{k}.pct", 0.1, 20) or field("cards", f"by.{k}.percent", 1, 50), field("cards", f"by.{k}.ms", 100, 10000) or field("cards", f"by.{k}.cooldownMs", 500, 60000)]) for k in ("Fire", "Earth", "Death", "Holy", "Energy")])
        return tables, fields

    def recipes(self) -> List[Dict[str, Any]]:
        """the recipes of the crafting tables, copied from the base server: here to look at, the loop of gold named"""
        p, out = self.repo / RECIPES, []
        if not p.is_file():
            return out
        prices = {int(i): r.get("price") or 0 for i, r in self.items.items_index.items.items()}
        name = lambda i: (self.items.uniques.get(i) or self.items.items_index.items.get(i) or {}).get("name") or f"item {i}"  # noqa: E731
        for r in csv.DictReader(q for q in p.read_text(encoding="utf-8").splitlines() if q and not q.startswith("#")):
            mats = [(int(b), int(a)) for a, b in (q.split("x") for q in r["materials"].split())]
            i, count, cost = int(r["id"]), int(r["count"]), int(r["cost"])
            sale = [prices.get(i, 0) * count, sum(prices.get(m, 0) * n for m, n in mats)]
            out.append({"id": i, "name": name(i), "count": count, "cost": cost, "level": int(r["level"]), "book": BOOKS.get(r["book"], r["book"]), "materials": [{"id": m, "name": name(m), "count": n} for m, n in mats], "sale": sale[0], "worth": sale[1],
                        "loop": sale[1] > 0 and sale[0] > sale[1] + cost})
        return sorted(out, key=lambda r: (r["book"], r["level"], r["name"]))

    # ---------------------------------------------------------------- the page
    def overview(self) -> Dict[str, Any]:
        roots = self._roots()
        tables, fields = self.tables(roots)
        now = self._count(500, {})
        cards = [{**c, "name": (self.items.items_index.items.get(c["id"]) or {}).get("name") or f"item {c['id']}", "pt": MATE.get(c.get("element", ""), "")} for c in now.pop("cards")]
        return {"tables": tables, "fields": fields, "now": now, "recipes": self.recipes(), "cards": cards}

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        level = body.get("level", 500)
        if isinstance(level, bool) or not isinstance(level, int) or not 8 <= level <= 2500:
            raise PlanError("O nível vai de 8 a 2500.")
        p = self.plan(body)
        if p["problems"]:
            raise PlanError(p["problems"][0])
        files = {r: v for r, v in p["files"].items() if v[0] != v[1]}
        was = self._count(level, {})
        return {"was": was, "now": self._count(level, files) if files else was, "changed": bool(files), "linked": p["linked"]}

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        sets = body.get("set") or {}
        if not isinstance(sets, dict):
            raise PlanError("Nada para gravar.")
        roots = self._roots()
        _, fields = self.tables(roots)
        edits: Dict[str, List[Dict[str, Any]]] = {}
        problems: List[str] = []
        linked: List[str] = []
        new: Dict[str, float] = {}

        def put(file: str, path: str, value: float) -> None:
            n = self._at(roots[file][1], path)
            if n is None:
                raise PlanError("Um número mudou de lugar no arquivo. Abra a página de novo.")
            if float(n.value) != float(value):
                edits.setdefault(file, []).append({"at": n.at, "value": value})
        for key, v in sets.items():
            f = fields.get(key)
            if f is None:
                raise PlanError("Este número não está na página.")
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not f["lo"] <= v <= f["hi"] or f["whole"] and v != int(v):
                problems.append(f"Use um número {'inteiro ' if f['whole'] else ''}de {f['lo']:g} a {f['hi']:g}." if f["hi"] < BIG else "Use um número inteiro, sem sinal.")
                continue
            v = int(v) if v == int(v) else v
            new[key] = v
            put(*key.split(":", 1), v)
        after = lambda k: new.get(k, fields.get(k, {}).get("value"))  # noqa: E731
        for i in range(1, len([k for k in fields if k.startswith("chaos_craftlayer:essences.tiers.") and k.endswith("minLevel")]) + 1):
            lo, hi = (after(f"chaos_craftlayer:essences.tiers.{i}.{k}") for k in ("minLevel", "maxLevel"))
            before = after(f"chaos_craftlayer:essences.tiers.{i - 1}.maxLevel") if i > 1 else None
            if lo > hi or before is not None and lo != before + 1:
                problems.append("As faixas das essências precisam seguir uma da outra, sem buraco.")
                break
        gold = [after(f"rarityforge:steps.{i}.gold") for i in range(1, 6) if f"rarityforge:steps.{i}.gold" in fields]
        if any(k.startswith("rarityforge:") for k in new) and any(b <= a for a, b in zip(gold, gold[1:])):
            problems.append("Na forja, cada passo custa mais ouro que o anterior.")
        # the guarantee of a chance is derived from it, so it goes along
        if "rarityforge:divine.chance" in new:
            self._pity(put, roots, "chase_pity", "sources.key=divine", new["rarityforge:divine.chance"])
            linked.append("A garantia do Divine acompanha a chance.")
        if "tree_jewels:drop.chance.boss" in new and new["tree_jewels:drop.chance.boss"] > 0:
            self._pity(put, roots, "tree_jewels", "pity", new["tree_jewels:drop.chance.boss"] / 10000)
            linked.append("A garantia das joias acompanha a chance do chefe.")
        files = {}
        for file, rows in edits.items():
            text = roots[file][0]
            files[FILES[file]] = (text, lua_tree.change(text, rows))
        return {"files": files, "problems": problems, "name": "Artesanato e coleções", "linked": linked}

    def _pity(self, put: Any, roots: Dict[str, Tuple[str, lua_tree.Node]], file: str, path: str, p: float) -> None:
        ramp = self._at(roots[file][1], f"{path}.ramp")
        shift = self._at(roots["chase_pity"][1], "maxShift")
        n = self._lua("-", "1", repr(p), str(ramp.value if ramp else 0.25), str(shift.value if shift else 0.1)).strip()
        if not n.isdigit():
            raise PlanError("Esta chance não tem uma garantia possível.")
        put(file, f"{path}.p", p)
        put(file, f"{path}.n", int(n))
