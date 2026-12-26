"""A whole hunt in one go (O1086): a zone of the campaign, the loot of its monsters, the Archivist's tale with a named foe at its end;
from O1152 also from a sentence (hunt_words.py), with an NPC who speaks of it and a scene on finding it. One plan, one difference, one save and one undo over what the campaign editor (O1085), the loot plan (O1084) and the server's own rules say."""
from __future__ import annotations

import copy
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List

from . import hunt_words, lua_tree
from .campaign_store import BIOMES, STORY, WORLD, CampaignStore, acts_of
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError
from .lootplan_store import LootPlanStore
from .cutscene_store import CONFIG as SCENES, CutsceneStore
from .npcmaker_store import REL as NPCS, NpcMakerError, NpcMakerStore, _module

NAME = "forge_hunts_config.lua"
REL = f"server/data/scripts/chaos/{NAME}"
FACTIONS = {"vigil": "Ashen Vigil", "compact": "Cinderforge Compact", "choir": "Veiled Choir", "circle": "Thornbound Circle"}
SAY = {
    "key": "O nome da missão não serve de chave. Use outro.", "slot": "Os lugares de missão das caçadas acabaram.", "faction": "Escolha a facção.", "count": "A contagem de monstros vai de 10 a 200.", "monsters": "A missão precisa de um monstro.",
    "lord": "O inimigo do fim precisa de um nome só dele, de 3 a 40 letras.", "gold": "O ouro da missão passa do que as histórias pagam neste nível: até {v}.", "xp": "A experiência passa do que as histórias pagam neste nível: até {v} do próximo nível.",
    "rep": "A reputação passa do que as histórias pagam neste nível: até {v}.", "level": "O nível da missão precisa ficar dentro da faixa da zona.", "zone": "A zona {v} não está na campanha.", "notthere": "{v} não vive nesta zona.", "used": "A lista de lugares usados está errada.",
}
WORDS = {"name": "Nome da missão", "story": "História", "outro": "Fala do fim"}


class HuntStore(FilePlan):
    KIND = "hunt"
    ACTIONS = ("play", "seed", "read", "diff", "try")
    MAKERS = LootPlanStore.MAKERS + NpcMakerStore._makers()
    MAKERS_LABEL = LootPlanStore.MAKERS_LABEL

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, campaign: CampaignStore, loot: LootPlanStore, npcs: Any = None, scenes: Any = None) -> None:
        super().__init__(cfg, configs)
        self.campaign, self.loot, self.npcs, self.scenes = campaign, loot, npcs, scenes

    # ---------------------------------------------------------------- reading
    def config(self) -> Dict[str, Any]:
        text = self._read(REL)
        return lua_tree.plain(next(n for n in lua_tree.parse(text).walk() if n.kind == "table" and n.child("hunts") is not None), text)

    def overview(self) -> Dict[str, Any]:
        cfg, spec, loot, en = self.config(), self.campaign.spec(), self.loot.overview(), self.campaign.english()
        acts = [{"id": a["id"], "name": a["name"], "post": i >= STORY, "level": [a["zones"][0]["level"][0], a["zones"][-1]["level"][1]], "zones": [{"id": z["id"], "name": z["name"], "en": en.get(z["name"], z["name"]), "level": z["level"]} for z in a["zones"]]} for i, a in enumerate(acts_of(spec))]
        view = self.campaign.overview()
        idle = [i for i in loot["items"] if not i["used"] and not i["elsewhere"]]
        return {"acts": acts, "biomes": BIOMES, "limits": view["limits"], "monsters": [m for m in view["monsters"] if not m["boss"]], "items": idle, "categories": loot["categories"], "maxItems": loot["maxItems"], "factions": FACTIONS,
                "hunts": cfg.get("hunts") or [], "left": cfg["slots"]["last"] - cfg["used"], "folk": sorted(rec["entry"]["name"].lower() for rec in self.npcs.npcs.npcs.values()) if self.npcs else [], "curve": cfg["curve"]}

    # ---------------------------------------------------------------- the plan
    @staticmethod
    def _word(v: Any, most: int) -> str:
        return re.sub(r"\s+", " ", str(v or "")).strip()[:most]

    @staticmethod
    def _slug(name: str) -> str:
        base = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode().lower()
        out = re.sub(r"^[^a-z]+|_+$", "", re.sub(r"[^a-z0-9]+", "_", base))[:28].strip("_")
        return out if len(out) > 2 else f"{out or 'c'}_zona"

    def _new_key(self, name: str, used: "set[str]") -> str:
        base, n = self._slug(name), 2
        key = base
        while key in used:
            key, n = f"{base}_{n}", n + 1
        return key

    def _zone(self, body: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
        """the zone the hunt happens in: one that stands, or the new one put by its level in its chapter"""
        z, acts = body.get("zone"), acts_of(spec)
        if not isinstance(z, dict):
            raise PlanError("Falta a zona.")
        if z.get("id"):
            got = next((q for a in acts for q in a["zones"] if q["id"] == z["id"]), None)
            if not got:
                raise PlanError("Esta zona não está na campanha.")
            return got
        act = next((a for a in acts if a["id"] == z.get("act")), None)
        name = self._word(z.get("name"), 60)
        if not act:
            raise PlanError("Escolha o capítulo.")
        if len(name) < 3:
            raise PlanError("Dê um nome à zona.")
        num = self.loot._int
        level, size, limits = [num(v, "Nível") for v in (z.get("level") or [])[:2]], [num(v, "Tamanho") for v in (z.get("size") or [])[:2]], self._limits()
        if len(level) != 2 or not 1 <= level[0] <= level[1] <= 2500:
            raise PlanError("A faixa de nível precisa subir, entre 1 e 2500.")
        if len(size) != 2 or not all(limits["size"][0] <= v <= limits["size"][1] for v in size):
            raise PlanError(f"O tamanho vai de {limits['size'][0]} a {limits['size'][1]}.")
        if z.get("biome") not in BIOMES:
            raise PlanError("Escolha o tema do lugar.")
        mons = [self._word(m, 60) for m in z.get("monsters") or []]
        if not 1 <= len(mons) <= limits["monsters"]:
            raise PlanError(f"Escolha de 1 a {limits['monsters']} monstros.")
        new = {"id": self._new_key(name, {q["id"] for a in acts for q in [a, *a["zones"], *([a["city"]] if a.get("city") else [])]}), "name": name, "level": level, "biome": [z["biome"]], "size": size}
        floors = num(z.get("floors") or 1, "Andares")
        if not 1 <= floors <= limits["floors"]:
            raise PlanError(f"De 1 a {limits['floors']} andares.")
        if floors > 1:
            new["floors"] = floors
        new["minutes"] = 45
        new["monsters"] = mons
        for k in ("water", "plateaus"):
            if z.get(k):
                new[k] = True
        rows = act["zones"]  # the hunts of a chapter climb (server/tools/campaign_spec_test.py); its first and its last keep their place
        rows.insert(next((i for i in range(1, len(rows)) if rows[i]["level"][0] > level[0]), len(rows) - 1) if len(rows) > 1 else 0, new)
        return new

    def _limits(self) -> Dict[str, Any]:
        if not hasattr(self, "_lim"):
            self._lim = self.campaign.overview()["limits"]
        return self._lim

    def _tale(self, body: Dict[str, Any], cfg: Dict[str, Any], zone: Dict[str, Any], mons: List[str]) -> Dict[str, Any]:
        q = body.get("quest") if isinstance(body.get("quest"), dict) else {}
        num, two = self.loot._int, lambda k, most: {n: self._word((q.get(k) or {}).get(n) if isinstance(q.get(k), dict) else "", most) for n in ("en", "pt")}
        old = next((h for h in cfg.get("hunts") or [] if h["key"] == body.get("key")), None)
        if body.get("key") and not old:
            raise PlanError("Esta caçada não existe mais. Recarregue a página.")
        name, level = two("name", 60), num(q.get("level") or zone["level"][0], "Nível da missão")
        taken = {h["key"] for h in cfg.get("hunts") or []} | set(re.findall(r'\bkey = "([a-z0-9_]+)"', self._read("server/data/scripts/chaos/tales_config.lua")))
        kills = [self._word(m, 60) for m in q.get("kill") or mons]
        return {"key": old["key"] if old else self._new_key(name["en"], taken), "slot": old["slot"] if old else max(cfg["used"] + 1, cfg["slots"]["first"]), "zone": zone["id"], "zoneName": zone["name"], "level": level,
                "top": max(level, num(q.get("top") or min(2500, int(zone["level"][1] * 1.3)), "Nível")), "faction": str(q.get("faction") or ""), "name": name, "story": two("story", 700), "kill": {"count": num(q.get("count") or 60, "Contagem"), "monsters": kills},
                "lord": {"name": self._word(q.get("lord"), 40), "monster": self._word(q.get("lordOf"), 60) or mons[0]}, "rewards": {"xpLevels": round(float(q.get("xpLevels") or 0), 2), "gold": num(q.get("gold") or 0, "Ouro"), "rep": num(q.get("rep") or 0, "Reputação")}, "outro": two("outro", 500)}

    @staticmethod
    def _rows(hunts: List[Dict[str, Any]]) -> str:
        s, both = lua_tree.quote, lambda t: f"{{en = {lua_tree.quote(t['en'])},\n\t\t\t\tpt = {lua_tree.quote(t['pt'])}}}"
        out = []
        for h in sorted(hunts, key=lambda h: h["slot"]):
            r = h["rewards"]
            out.append(f"""\t\t{{key = "{h['key']}", slot = {h['slot']}, zone = "{h['zone']}", zoneName = {s(h['zoneName'])}, level = {h['level']}, top = {h['top']}, faction = "{h['faction']}",
\t\t\tname = {both(h['name'])},
\t\t\tstory = {both(h['story'])},
\t\t\tkill = {{count = {h['kill']['count']}, monsters = {{{', '.join(s(m) for m in h['kill']['monsters'])}}}}}, lord = {{name = {s(h['lord']['name'])}, monster = {s(h['lord']['monster'])}}},
\t\t\trewards = {{xpLevels = {r['xpLevels']:g}, gold = {r['gold']}, rep = {r['rep']}}},
\t\t\toutro = {both(h['outro'])}}}""")
        return "\thunts = {\n" + ",\n".join(out) + ("\n" if out else "") + "\t}\n}\n"

    def _text(self, hunts: List[Dict[str, Any]], used: int) -> str:
        now = self._read(REL)
        now = re.sub(r"^\tused = \d+,", f"\tused = {used},", now, flags=re.M)
        return now[:now.index("\thunts = {\n")] + self._rows(hunts)

    def _judge(self, text: str, zones: Dict[str, Dict[str, Any]], level: int) -> Dict[str, Any]:
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if not lua:
            raise PlanError("Falta o luajit ou o lua5.3 para conferir a missão.")
        rows = "\n".join(f"{k}\t{z['level'][0]}\t{z['level'][1]}\t{'|'.join(z['monsters'])}" for k, z in zones.items())
        run = subprocess.run([lua, str(Path(__file__).resolve().parent.parent / "huntmaker.lua"), str(level)], cwd=self.repo / "server", input=f"{text}\n--ZONES--\n{rows}\n", capture_output=True, text=True, encoding="utf-8", timeout=30)
        if run.returncode:
            raise PlanError(run.stderr.strip()[-300:])
        got = [q.split("\t") for q in run.stdout.split("\n") if q]
        gold, xp, rep, over = next(q[1:] for q in got if q[0] == "worth")
        return {"faults": [q[1:] for q in got if q[0] == "fault"], "worth": {"gold": int(gold), "xpLevels": float(xp), "rep": int(rep), "over": float(over)}}

    def _said(self, h: Dict[str, Any]) -> List[str]:
        """a text missing, or one with a word the game does not use"""
        rules, out = _module(self.repo / "tools" / "ci" / "check_pt_terms.py", "forge_check_pt_terms"), []
        for k, label in WORDS.items():
            for n, tongue in (("pt", "português"), ("en", "inglês")):
                if not h[k][n]:
                    out.append(f"{label}: falta o texto em {tongue}.")
            why = next((why for rx, why in rules.BANNED if rx.search(h[k]["pt"])), None)
            if why:
                out.append(f"{label}: {why}")
        return out

    def _full(self, body: Dict[str, Any]) -> Dict[str, Any]:
        cfg, was = self.config(), self.campaign.spec()
        spec, hunts = copy.deepcopy(was), list(cfg.get("hunts") or [])
        if body.get("drop"):  # the tale goes, its slot is never given again; the zone and the loot stay where their own tabs show them
            if not any(h["key"] == body["drop"] for h in hunts):
                raise PlanError("Esta caçada não existe mais. Recarregue a página.")
            text = self._text([h for h in hunts if h["key"] != body["drop"]], cfg["used"])
            return {"files": {REL: (self._read(REL), text)}, "problems": [], "name": f"tirar {body['drop']}", "loot": False}
        zone = self._zone(body, spec)
        if isinstance(body.get("seed"), int):
            spec["seed"] = body["seed"]
        given = {"spec": spec, "en": {} if body["zone"].get("id") else {zone["name"]: self._word(body["zone"].get("en"), 60)}}
        world = self.campaign.play(given)
        problems, facts = list(world["problems"]), world["facts"]
        seen = {k: {"level": next(z["level"] for a in acts_of(spec) for z in a["zones"] if z["id"] == k), "monsters": [m["name"] for m in f["monsters"]]} for k, f in facts["zones"].items()}
        mons = zone.get("monsters") or seen.get(zone["id"], {}).get("monsters") or []
        if not mons:
            raise PlanError(problems[0] if problems else "Esta zona não tem monstros.")
        seen.setdefault(zone["id"], {"level": zone["level"], "monsters": mons})
        h = self._tale(body, cfg, zone, mons)
        text = self._text([*(q for q in hunts if q["key"] != h["key"]), h], max(cfg["used"], h["slot"]))
        for q in hunts:  # a story zone the generator could not lay today is not this hunt's fault
            seen.setdefault(q["zone"], {"level": [q["level"], q["level"]], "monsters": q["kill"]["monsters"]})
        judged = self._judge(text, seen, h["level"])
        problems += self._said(h)
        problems += [SAY[c].format(v=f"{int(v):,}".replace(",", ".") if c in ("gold", "rep") else v.replace(".", ",") if c == "xp" else v) for k, c, v in judged["faults"] if c != "text" and k in ("", h["key"])]
        if h["lord"]["monster"].lower() not in {m.lower() for m in mons}:
            problems.append("O inimigo do fim é feito de um monstro da zona.")
        files = {REL: (self._read(REL), text)}
        if world["changed"]:
            files.update(self.campaign.plan(given)["files"])
        loot: Dict[str, Any] = {"rows": [], "prices": {}, "sums": {}}
        ids = body.get("items") or []
        if ids:
            b = {"rows": self.loot.config()["rows"], "ids": ids, "monsters": mons, "chance": body.get("chance"), "each": body.get("each") or 1, "from": 1, "to": 9999, "share": body.get("share")}
            loot = self.loot.suggest(b)
            problems += loot["problems"]
            if loot["left"]:
                problems.append(f"Os monstros desta zona não têm lugar para {len(loot['left'])} dos itens.")
            files.update(self.loot.plan({"rows": loot["rows"], "prices": loot["prices"], "share": body.get("share")})["files"])
        for part, key, make in (("NPC", "npc", self._npc), ("Cena", "scene", self._scene)):
            if isinstance(body.get(key), dict):
                try:
                    p = make(body[key], zone, h, spec)
                except (NpcMakerError, PlanError) as exc:
                    problems.append(f"{part}: {exc}")
                    continue
                problems += [f"{part}: {t}" for t in p["problems"]]
                files.update(p["files"])
        mine = {m.lower() for m in mons}
        return {"files": files, "problems": problems, "name": f"caçada {h['name']['pt'] or zone['name']}", "loot": bool(ids), "spec": spec, "zone": zone, "tale": h, "facts": facts, "worth": judged["worth"], "notes": world["notes"], "moved": world["changed"],
                "drops": [r for r in loot["rows"] if r["monster"].lower() in mine], "prices": loot["prices"], "sums": {k: v for k, v in loot["sums"].items() if k.lower() in mine}}

    def _npc(self, n: Dict[str, Any], zone: Dict[str, Any], h: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
        """someone by the temple of the zone's nearest city who tells of the place and of its foe"""
        town = here = 0
        for a in acts_of(spec):
            here += 1 if a.get("city") else 0
            if zone["id"] in {z["id"] for z in a["zones"]}:
                town = here
                break
        said, words = {}, {}
        for k in ("greet", "farewell", "walkaway", "place", "foe"):
            t = n.get(k) if isinstance(n.get(k), dict) else {}
            said[k] = self._word(t.get("en"), 240)
            words[said[k]] = self._word(t.get("pt"), 240)
        nodes = [{"words": ["place", "lugar", "where", "onde"], "say": said["place"]}, {"words": ["danger", "perigo", "foe", "inimigo"], "say": said["foe"]}]
        return self.npcs.plan({"npc": {"name": self._word(n.get("name"), 40), "place": {"town": town, "map": spec["id"]}, "nodes": nodes}, "look": n.get("look") or {}, "messages": {k: said[k] for k in ("greet", "farewell", "walkaway")}, "words": words})

    def _scene(self, s: Dict[str, Any], zone: Dict[str, Any], h: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
        """the first time a character finds the zone: its name, the foe, a word of theirs"""
        two = lambda k: {"text": self._word((s.get(k) or {}).get("en"), 240), "pt": self._word((s.get(k) or {}).get("pt"), 240)}  # noqa: E731
        look = next((m["look"] for m in self.campaign.overview()["monsters"] if m["name"].lower() == h["lord"]["monster"].lower()), 0)
        steps = [{"t": 0, "k": "bars", "on": True}, {"t": 0, "k": "fade", "to": 1, "ms": 1}, {"t": 200, "k": "fade", "to": 0, "ms": 900}, {"t": 700, "k": "text", "ms": 3600, **two("title")}, {"t": 1400, "k": "camera", "dx": 0, "dy": -3, "ms": 1400},
                 {"t": 4300, "k": "effect", "fx": 11, "dx": 0, "dy": -4}, {"t": 4400, "k": "actor", "id": "foe", "look": {"type": look}, "dx": 0, "dy": -4, "dir": 2}, {"t": 5000, "k": "say", "id": "foe", **two("line")},
                 {"t": 8600, "k": "effect", "fx": 11, "dx": 0, "dy": -4}, {"t": 8700, "k": "clear", "id": "foe"}, {"t": 9200, "k": "follow"}, {"t": 9800, "k": "bars", "on": False}]
        ids = {q["id"] for q in self.scenes.overview()["scenes"]}
        key = self._new_key(f"find {zone['id']}", ids)
        return self.scenes.plan({"fresh": True, "data": {"id": key, "name": f"{h['name']['en']}"[:60], "skip": True, "once": True, "when": {"on": "zone", "of": zone["id"]}, "steps": steps}}, {zone["id"]})

    def read(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """a sentence as the page's draft; nothing is planned yet"""
        view = self.campaign.overview()
        return hunt_words.read(str(body.get("text") or ""), [m for m in view["monsters"] if not m["boss"]], view["limits"], {hunt_words.flat(z["name"]) for a in acts_of(self.campaign.spec()) for z in a["zones"]})

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """what the page shows beside the steps; `spec` goes to the campaign's own `zones` (the zone built and audited alone)"""
        p = self._full(body)
        fact = p["facts"]["zones"].get(p["zone"]["id"]) or {}
        return {**{k: p[k] for k in ("problems", "notes", "tale", "worth", "drops", "prices", "sums", "moved")}, "zone": p["zone"]["id"], "spec": {k: p["spec"][k] for k in ("campaign", "seed")}, "fact": fact, "fits": not p["facts"]["errors"],
                "changed": sorted(r for r, (a, b) in p["files"].items() if a != b)}

    def seed(self, body: Dict[str, Any]) -> Dict[str, Any]:
        spec = self.campaign.spec()
        self._zone(body, spec)
        return self.campaign.seed({"spec": spec})

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._full(body)
        return {k: p[k] for k in ("files", "problems", "name", "loot")}

    def reload(self) -> None:
        self.campaign.reload()
        self.loot.reload()
        if self.npcs:
            self.npcs.npcs.reload()

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        rows = [{"label": f"tests/{t}", "kind": "teste", "cmd": [lua, f"tests/{t}"], "cwd": "server"} for t in ("forge_hunts_test.lua", "tales_test.lua") if lua]
        rows += [{"label": c, "kind": "checagem", "cmd": [sys.executable, "-I", c], "cwd": ""} for c in ("tools/ci/check_names.py", "tools/ci/check_pt_terms.py")]
        if WORLD in plan["files"]:
            rows += self.campaign.checks(body, plan)
        if plan["loot"]:
            rows += self.loot.checks(body, plan)
        for rel in (NPCS, SCENES):
            if rel in plan["files"]:
                rows += self.configs.checks_of(Path(rel).name)
        return list({r["label"].split("/")[-1]: r for r in rows}.values())
