"""The season on one screen (O1090): name and length, the pass with its fifty tiers, the challenges, the reward track and the season powers,
and the draft of the next season. One save writes seasonpass_config.lua, season_config.lua, season_powers_config.lua and the pt-BR words of
new texts, moving only what changed. The rules are the server's (season.lua, season_powers_model.py)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError

DIR = "server/data/scripts/chaos"
PASS, SEASON, POWERS, JOURNEY, WORDS = (f"{DIR}/{n}" for n in ("seasonpass_config.lua", "season_config.lua", "season_powers_config.lua", "season_journey_config.lua", "i18n_strings.lua"))
PLATINUM, CRYSTAL, POTIONS = 2152, 2160, {7590: "GMP", 8472: "GSP", 8473: "UHP", 26031: "SHP"}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9' :,-]{1,39}\Z")
COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")
KEY = re.compile(r"[a-z][a-z0-9_]{1,29}\Z")
SAME = {"title": ("title",), "outfit": ("male", "female"), "mount": ("id",), "shader": ("id",), "portal": ("key",), "frame": ("frame",), "transmog": ("key",), "cosmetic": ("key",)}
FIXED = {"cosmetic": "cosmetics_config.lua", "portal": "townportal_config.lua"}  # these files name the tier too
ELEMENTS = {"fire": "fogo", "ice": "gelo", "energy": "energia", "earth": "terra", "death": "morte", "holy": "sagrado", "physical": "físico"}
# a goal by its count: the English text and the pt-BR one, for one and for more
GOALS = {
    "kill": ("Slay {n} monster", "Slay {n} monsters", "Mate {n} monstro", "Mate {n} monstros"),
    "exp": ("Gain {n}% of a level", "Gain {n}% of a level", "Ganhe {n}% ou mais de um nível", "Ganhe {n}% ou mais de um nível"),
    "bounty": ("Complete a bounty contract", "Complete {n} bounty contracts", "Conclua um contrato de bounty", "Conclua {n} contratos de bounty"),
    "rift": ("Clear a rift", "Clear {n} rifts", "Limpe uma rift", "Limpe {n} rifts"),
    "rift8": ("Clear a rift of tier 8 or higher", "Clear {n} rifts of tier 8 or higher", "Limpe uma rift de tier 8 ou maior", "Limpe {n} rifts de tier 8 ou maior"),
    "boss": ("Defeat a boss", "Defeat {n} bosses", "Derrote um chefe", "Derrote {n} chefes"),
    "goblin": ("Slay a treasure goblin", "Slay {n} treasure goblins", "Mate um treasure goblin", "Mate {n} treasure goblins"),
    "invasion": ("Defend against an invasion", "Defend against {n} invasions", "Defenda contra uma invasão", "Defenda contra {n} invasões"),
}
MARKS = {
    "level": ("Reach level {n}", "Chegue ao nível {n}"), "bounty": ("Complete {n} bounty contracts", "Complete {n} contratos de recompensa"), "rift": ("Complete a tier {n} rift", "Complete uma rift de tier {n}"),
    "worldboss": ("Defeat {n} world bosses", "Derrote {n} chefes mundiais"), "goblin": ("Slay {n} treasure goblins", "Mate {n} treasure goblins"),
}
# 24 titles a theme for the draft of a season: the first six for the free track; colours from the first to the last
THEMES = {
    "frost": {"name": "Gelo", "season": "Season of Rime", "pass": "Rimebound Pass", "colors": ("#b9d9e8", "#5fb4e6"), "titles": (
        "Rimewalker", "Frost-Sworn", "Winter's Pilgrim", "Icebound", "Snowblind", "Hoarborn", "Thawless", "Frost-Touched", "Coldhearth", "Rimewarden", "Glacier-Hewn", "Sleetrunner", "Whitewake", "Palefrost", "Winterkin",
        "Icevein", "Shardbearer", "Permafrost Sentinel", "Blizzardborn", "Frostlord", "Hailcaller", "Keeper of the Long Night", "Rime Herald", "Sovereign of Winter")},
    "storm": {"name": "Tempestade", "season": "Season of Storms", "pass": "Tempest Pass", "colors": ("#c9c4e8", "#8f7bff"), "titles": (
        "Stormwalker", "Thunder-Sworn", "Rainbound", "Squall Pilgrim", "Galeborn", "Skysplit", "Sparkborn", "Cloudreader", "Gale-Touched", "Thunderkin", "Voltwarden", "Stormwake", "Skybreaker", "Boltbearer", "Tempest-Hewn",
        "Cyclone Herald", "Static Saint", "Lightning-Marked", "Eye of the Storm", "Thunderlord", "Windreaver", "Keeper of the Last Rain", "Tempest Herald", "Sovereign of Storms")},
    "blood": {"name": "Sangue", "season": "Season of Crimson", "pass": "Crimson Pass", "colors": ("#e0b0a8", "#d8323c"), "titles": (
        "Bloodwalker", "Crimson-Sworn", "Red Pilgrim", "Scarbound", "Veinborn", "Gorestained", "Thirstless", "Blood-Touched", "Redhanded", "Marrowkin", "Crimson Warden", "Scarletwake", "Wound-Hewn", "Sanguine Herald", "Heartseeker",
        "Bloodletter's Heir", "Red Reaper", "Clotmarked", "Bearer of the Red Cup", "Crimsonlord", "Veinreaver", "Keeper of the Open Vein", "Herald of Crimson", "Sovereign of Blood")},
    "shadow": {"name": "Sombra", "season": "Season of Dusk", "pass": "Duskfall Pass", "colors": ("#b8aec8", "#9a5fd0"), "titles": (
        "Duskwalker", "Shade-Sworn", "Lanternless Pilgrim", "Nightbound", "Gloomborn", "Umbral", "Whisperer", "Dusk-Touched", "Shadekin", "Gloomwarden", "Veilrunner", "Nightwake", "Shadow-Hewn", "Echo of Dusk", "Moonless",
        "Pallbearer", "Darkling Saint", "Eclipse-Marked", "Hollow Lantern", "Dusklord", "Veilreaver", "Keeper of the Last Light", "Dusk Herald", "Sovereign of Shadow")},
}


class SeasonStore(FilePlan):
    KIND = "season"
    MAKERS_LABEL = "Refazer o que lê a temporada"
    ACTIONS = ("play", "diff", "try", "next", "gain")

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, texts: Any) -> None:
        super().__init__(cfg, configs)
        self.texts = texts
        self._facts: Optional[Dict[str, Any]] = None
        self._words: Optional[Tuple[Tuple[int, int], Dict[str, str]]] = None  # the pt-BR words, read again when the file moves
        lua = shutil.which("luajit") or shutil.which("lua5.3") or "luajit"
        self.MAKERS = (
            *({"label": f"server/tools/{n}", "kind": "gerado", "cmd": [lua, f"tools/{n}"], "cwd": "server"} for n in ("gen_howitworks_data.lua", "gen_wiki_data.lua")),
            {"label": "website/tools/gen_calendar_data.py", "kind": "gerado", "cmd": [sys.executable, "-I", "website/tools/gen_calendar_data.py"], "cwd": ""},
        )

    def reload(self) -> None:
        self._facts = None

    # ---------------------------------------------------------------- reading
    def _run(self, cmd: List[str], cwd: str, text: str) -> Any:
        run = subprocess.run(cmd, cwd=self.repo / cwd, input=text.encode("utf-8"), capture_output=True, timeout=90)
        if run.returncode:
            raise PlanError("As regras do servidor não aceitaram a temporada: " + run.stderr.decode("utf-8", "replace").strip()[-300:])
        return json.loads(run.stdout)

    def _lua(self, texts: Dict[str, str]) -> Dict[str, Any]:
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if not lua:
            raise PlanError("Falta o luajit ou o lua5.3 para ler a temporada.")
        return self._run([lua, str(Path(__file__).resolve().parent.parent / "season.lua")], "server", "\n--NEXT--\n".join(texts[p] for p in (PASS, SEASON, POWERS)))

    def _model(self, act: str, given: Any = None) -> Any:
        return self._run([sys.executable, "-I", str(Path(__file__).resolve().parent.parent / "season_gain.py"), act], "", json.dumps(given))

    def _texts(self) -> Dict[str, str]:
        return {p: self._read(p) for p in (PASS, SEASON, POWERS)}

    def _pt(self) -> Dict[str, str]:
        t = (self.repo / WORDS).stat()
        if self._words is None or self._words[0] != (t.st_mtime_ns, t.st_size):
            self.texts.reload()
            self._words = ((t.st_mtime_ns, t.st_size), {r["key"].replace('\\"', '"'): r.get("pt", "") for r in self.texts.entries.get("server") or []})
        return self._words[1]

    def _shape(self, d: Dict[str, Any]) -> Dict[str, Any]:
        """the configs as the page edits them"""
        out = []
        for s in d["seasons"]:
            i = str(s["id"])
            p = d["passes"].get(i)
            out.append({"id": s["id"], "season": {**s, "mechanic": s.get("mechanic") or "", "modifier": s.get("modifier")},
                        "pass": {"name": p["name"], "price": p["premium"]["price"], "tiers": p["tiers"], "packs": [q["name"] for q in p.get("packs") or []]} if p else None, "powers": d["powers"].get(i) or []})
        q = d["pass"]
        shared = {"tierXp": q["tierXp"], "coinWeekCap": q["coinWeekCap"], "storeSeason": q["storeSeason"], "dailyXp": q["challenges"]["dailyXp"], "weeklyXp": q["challenges"]["weeklyXp"], "daily": q["challenges"]["daily"],
                  "weekly": q["challenges"]["weekly"], "caps": {k: v["dailyCap"] for k, v in q["sources"].items()}}
        return {"seasons": out, "shared": shared, "track": d["track"]}

    def overview(self) -> Dict[str, Any]:
        d = self._lua(self._texts())
        if self._facts is None:
            self._facts = self._model("facts")
        pt = self._pt()
        known = {t for k in ("daily", "weekly") for slot in d["pass"]["challenges"][k] for t in [c["text"] for c in slot]} | {m["name"] for m in d["track"]}
        return {**self._shape(d), "facts": self._facts, "taken": d["taken"], "cap": d["cap"], "classCap": d["classCap"], "maxPowers": d["maxPowers"], "powersOn": d["powersOn"], "sources": {k: v["name"] for k, v in d["pass"]["sources"].items()},
                "words": {t: pt.get(t, "") for t in sorted(known)}, "goals": {k: v[2:] for k, v in GOALS.items()}, "marks": {k: v[1] for k, v in MARKS.items()}, "themes": {k: v["name"] for k, v in THEMES.items()}, "elements": ELEMENTS, "problems": d["problems"]}

    # ---------------------------------------------------------------- the next season
    def next(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """a draft of the season after the last one: its rhythm of rewards, titles of a theme where it had cosmetics, no pack, no power"""
        theme = THEMES.get(str(body.get("theme")))
        if not theme:
            raise PlanError("Escolha um tema.")
        now = self._shape(self._lua(self._texts()))
        last = max((s for s in now["seasons"] if s["pass"]), key=lambda s: s["id"])
        first, final = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in theme["colors"])
        free, paid = list(theme["titles"][:6]), list(theme["titles"][6:])
        tiers = []
        for t, row in enumerate(last["pass"]["tiers"]):
            new = []
            for track, r in enumerate(row):
                if r["kind"] in SAME:
                    left = free if track == 0 else paid
                    if not left:
                        raise PlanError("O tema não tem títulos para tantos prêmios.")
                    f = t / 49
                    r = {"kind": "title", "title": left.pop(0), "color": "#" + "".join(f"{round(a + (b - a) * f):02x}" for a, b in zip(first, final))}
                new.append(r)
            tiers.append(new)
        i = last["id"] + 1
        return {"id": i, "fresh": True, "season": {"id": i, "name": theme["season"], "tag": f"[S{i}]", "lengthDays": last["season"]["lengthDays"], "mechanic": "", "modifier": None},
                "pass": {"name": theme["pass"], "price": last["pass"]["price"], "tiers": tiers, "packs": []}, "powers": []}

    def gain(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """what the season's powers give each class"""
        return {"rows": self._model("gain", [self._power(p)[0] for p in body.get("powers") or []])}

    # ---------------------------------------------------------------- pieces of Lua
    @staticmethod
    def _int(v: Any, lo: int, hi: int, what: str) -> int:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) or not lo <= v <= hi:
            raise PlanError(f"{what}: um número inteiro de {lo} a {hi}.".replace(",", "."))
        return int(v)

    @staticmethod
    def _name(v: Any, what: str) -> str:
        if not NAME.match(str(v or "")):
            raise PlanError(f"{what}: de 2 a 40 letras, em inglês, sem acento.")
        return str(v)

    @staticmethod
    def _plainly(r: Dict[str, Any]) -> str:
        return json.dumps({k: v for k, v in r.items() if k != "name" or r["kind"] not in ("title", "coins", "item")}, sort_keys=True)

    def _reward(self, r: Any, have: Dict[str, str], where: str) -> str:
        """one reward as the config writes it"""
        if not isinstance(r, dict) or "kind" not in r:
            raise PlanError(f"{where}: escolha o prêmio.")
        kind, q = r["kind"], lua_tree.quote
        if self._plainly(r) in have:
            return have[self._plainly(r)]
        if kind == "coins":
            return f"coins({self._int(r.get('amount'), 1, 500, where + ', moedas')})"
        if kind == "item":
            n = self._int(r.get("count"), 1, 100, where + ", quantidade")
            if r.get("id") in (PLATINUM, CRYSTAL):
                return f"{'gold' if r['id'] == PLATINUM else 'crystal'}({n})"
            if r.get("id") in POTIONS:
                return f"potions({POTIONS[r['id']]}, {n})"
            raise PlanError(f"{where}: só ouro e poções.")
        if kind == "title":
            if not COLOR.match(str(r.get("color"))):
                raise PlanError(f"{where}: cor errada.")
            return f"title({q(self._name(r.get('title'), where + ', título'))}, {q(r['color'])})"
        name = self._name(r.get("name"), where + ", nome")
        if kind == "mount":
            return f"{{kind = \"mount\", id = {self._int(r.get('id'), 1, 65535, where + ', id da montaria')}, clientid = {self._int(r.get('clientid'), 1, 65535, where + ', visual')}, name = {q(name)}}}"
        if kind == "outfit":
            return f"{{kind = \"outfit\", male = {self._int(r.get('male'), 1, 65535, where + ', visual masculino')}, female = {self._int(r.get('female'), 1, 65535, where + ', visual feminino')}, addons = {self._int(r.get('addons', 0), 0, 3, where + ', addons')}, name = {q(name)}}}"
        raise PlanError(f"{where}: este prêmio só muda de lugar.")

    @staticmethod
    def _id(r: Dict[str, Any]) -> Tuple[Any, ...]:
        return (r["kind"], *(r.get(k) for k in SAME[r["kind"]]))

    def _power(self, p: Any) -> Tuple[Dict[str, Any], str]:
        """a power and its line in the config; the texts follow from what it does"""
        if not isinstance(p, dict) or not KEY.match(str(p.get("key"))):
            raise PlanError("Poder sem chave.")
        name, pt = self._name(p.get("name"), "Nome do poder"), str(p.get("name_pt") or "").strip()
        if not pt or len(pt) > 40 or re.search(r'["\\\n]', pt):
            raise PlanError(f"{name}: falta o nome em português.")
        bonus = p.get("bonus")
        if isinstance(bonus, bool) or not isinstance(bonus, (int, float)) or not 0 < bonus <= 100:
            raise PlanError(f"{name}: bônus errado.")
        n = f"{bonus:g}"
        if p.get("kind") == "element":
            if p.get("target") not in ELEMENTS:
                raise PlanError(f"{name}: escolha o elemento.")
            what, en = f'target = "{p["target"]}"', f"Season characters' {p['target']} spells deal {n}% more damage."
            say = f"As magias de {ELEMENTS[p['target']]} dos personagens da temporada causam {n.replace('.', ',')}% a mais de dano."
        else:
            by = {s["id"]: s["name"] for s in (self._facts or self._model("facts"))["spells"]}
            ids = p.get("spells") or []
            if p.get("kind") != "spells" or not 1 <= len(ids) <= 8 or any(i not in by for i in ids):
                raise PlanError(f"{name}: de 1 a 8 magias que nenhuma rotação usa.")
            names = [by[i] for i in ids]
            join = lambda w: names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {w} {names[-1]}"  # noqa: E731
            what, en = f"spells = {{{', '.join(map(str, ids))}}}", f"Season characters' {join('and')} deal {n}% more damage."
            say = f"{join('e')} dos personagens da temporada causam {n.replace('.', ',')}% a mais de dano."
        q = lua_tree.quote
        return p, f'{{key = "{p["key"]}", kind = "{p["kind"]}", {what}, bonus = {n}, name = {q(name)}, name_pt = {q(pt)}, text = {q(en)}, text_pt = {q(say)}}}'

    def _merge(self, node: lua_tree.Node, value: Any, text: str, spans: List[Tuple[int, int, str]], deep: int) -> None:
        """moves only the values that differ"""
        if lua_tree.plain(node, text) == value:
            return
        if node.kind == "table" and isinstance(value, dict) and node.items and all(c.keyed and c.key in value for c in node.items) and len(node.items) == len(value):
            for c in node.items:
                self._merge(c, value[c.key], text, spans, deep + 1)
        elif node.kind == "table" and isinstance(value, list) and len(value) == len(node.items):
            for c, v in zip(node.items, value):
                self._merge(c, v, text, spans, deep + 1)
        elif node.kind == "table" and isinstance(value, list):
            have = {json.dumps(lua_tree.plain(c, text), sort_keys=True): text[c.start:c.end] for c in node.items}
            pad = "\t" * (deep + 1)
            rows = [have.get(json.dumps(v, sort_keys=True)) or lua_tree.to_lua(v, deep + 1, 140) for v in value]
            spans.append((node.start, node.end, "{\n" + ",\n".join(pad + r for r in rows) + "\n" + "\t" * deep + "}"))
        else:
            spans.append((node.start, node.end, lua_tree.to_lua(value, deep)))

    @staticmethod
    def _apply(text: str, spans: List[Tuple[int, int, str]]) -> str:
        for a, b, new in sorted(spans, reverse=True):
            text = text[:a] + new + text[b:]
        lua_tree.parse(text)
        return text

    @staticmethod
    def _root(text: str, key: str) -> lua_tree.Node:
        return next(n for n in lua_tree.parse(text).walk() if n.kind == "table" and n.child(key) is not None)

    # ---------------------------------------------------------------- the plan
    def _goal(self, c: Any, kind: str, now: Dict[str, Any], words: Dict[str, str]) -> Dict[str, Any]:
        if not isinstance(c, dict) or c.get("stat") not in GOALS:
            raise PlanError("Desafio sem alvo.")
        n = self._int(c.get("target"), 1, 100000, "Alvo do desafio")
        old = now.get(str(c.get("key")))
        if old and old["stat"] == c["stat"] and old["target"] == n:
            return old
        one, more, pt1, pt = GOALS[c["stat"]]
        text = (one if n == 1 else more).format(n=n)
        words[text] = (pt1 if n == 1 else pt).format(n=n)
        return {"key": f"{'d' if kind == 'daily' else 'w'}_{c['stat']}{n}", "stat": c["stat"], "target": n, "text": text}

    def _pass_file(self, text: str, one: Dict[str, Any], shared: Dict[str, Any], d: Dict[str, Any], words: Dict[str, str]) -> str:
        root, sid = self._root(text, "passes"), one["id"]
        spans: List[Tuple[int, int, str]] = []
        now = d["pass"]
        self._merge(root.child("tierXp"), {k: self._int(shared["tierXp"].get(k), 0 if k == "step" else 1, 100000, "XP do nível") for k in ("base", "step")}, text, spans, 1)  # type: ignore[arg-type]
        self._merge(root.child("coinWeekCap"), self._int(shared["coinWeekCap"], 1, 5000, "Moedas por semana"), text, spans, 1)  # type: ignore[arg-type]
        self._merge(root.child("storeSeason"), self._int(shared["storeSeason"], 1, 99, "Temporada da loja"), text, spans, 1)  # type: ignore[arg-type]
        ch = root.child("challenges")
        assert ch is not None
        for k in ("dailyXp", "weeklyXp"):
            self._merge(ch.child(k), self._int(shared[k], 1, 100000, "XP do desafio"), text, spans, 2)  # type: ignore[arg-type]
        for kind in ("daily", "weekly"):
            have = {c["key"]: c for slot in now["challenges"][kind] for c in slot}
            slots = [[self._goal(c, kind, have, words) for c in slot] for slot in shared[kind]]
            keys = [c["key"] for slot in slots for c in slot]
            if any(not s for s in slots) or not slots:
                raise PlanError("Cada vaga precisa de pelo menos um desafio.")
            if len(set(keys)) < len(keys):
                raise PlanError("Há dois desafios iguais.")
            self._merge(ch.child(kind), slots, text, spans, 2)  # type: ignore[arg-type]
        src = root.child("sources")
        for k, v in shared["caps"].items():
            c = src.child(k) if src else None
            if c is not None:
                self._merge(c.child("dailyCap"), self._int(v, 1, 100000, "Teto por dia"), text, spans, 3)  # type: ignore[arg-type]
        # the tiers: a reward some tier already has keeps the words it has in the file
        passes = root.child("passes")
        assert passes is not None
        have_text: Dict[str, str] = {}
        for i, p in d["passes"].items():
            rows = passes.child(i).child("tiers")  # type: ignore[union-attr]
            for a, b in zip(rows.items, p["tiers"]):  # type: ignore[union-attr]
                for c, r in zip(a.items, b):
                    have_text.setdefault(self._plainly(r), text[c.start:c.end])
        given = one["pass"]
        tiers = given.get("tiers") or []
        if len(tiers) != 50 or any(not isinstance(r, list) or len(r) != 2 for r in tiers):
            raise PlanError("O passe tem 50 níveis, cada um com um prêmio grátis e um premium.")
        said = [[self._reward(r, have_text, f"Nível {t + 1}") for r in row] for t, row in enumerate(tiers)]
        name, price = self._name(given.get("name"), "Nome do passe"), self._int(given.get("price"), 1, 10000, "Preço do passe")
        node = passes.child(str(sid))
        if node is not None:
            rows = node.child("tiers")
            for a, row, was in zip(rows.items, said, d["passes"][str(sid)]["tiers"]):  # type: ignore[union-attr]
                for c, new, r in zip(a.items, row, was):
                    if new != text[c.start:c.end] and new != have_text[self._plainly(r)]:
                        spans.append((c.start, c.end, new))
            self._merge(node.child("name"), name, text, spans, 3)  # type: ignore[arg-type]
            self._merge(node.child("premium").child("price"), price, text, spans, 4)  # type: ignore[union-attr, arg-type]
            back = sum(r[1]["amount"] for r in tiers if r[1]["kind"] == "coins")
            said_by = node.child("premium").child("description")  # type: ignore[union-attr]
            new = re.sub(r"\d+ coins back", f"{back} coins back", re.sub(r"up to \d+ a week", f"up to {shared['coinWeekCap']} a week", str(said_by.value)))  # type: ignore[union-attr]
            self._merge(said_by, new, text, spans, 4)  # type: ignore[arg-type]
        else:
            back = sum(r[1]["amount"] for r in tiers if r[1]["kind"] == "coins")
            long = "Premium track of the {} for your whole account: cosmetics only, {} coins back over the season (up to {} a week)."
            words[long.format(name, "%d", "%d")] = f"Trilha premium do {name} para toda a sua conta: só cosméticos, com %d coins de volta ao longo da temporada (até %d por semana)."
            rows_text = "\n".join(f"\t\t\t\t{{{a}, {b}}}{',' if t < 49 else ''}" + (f" -- {t + 1}" if (t + 1) % 10 == 0 else "") for t, (a, b) in enumerate(said))
            block = (f"\t\t[{sid}] = {{\n\t\t\tname = {lua_tree.quote(name)},\n\t\t\tpremium = {{price = {price}, unlock = \"seasonPassPremium\", icon = 16101,\n\t\t\t\tdescription = "
                     f"{lua_tree.quote(long.format(name, back, shared['coinWeekCap']))}}},\n\t\t\ttiers = {{\n{rows_text}\n\t\t\t}},\n\t\t\tpacks = {{}}\n\t\t}}")
            spans.append((passes.items[-1].end, passes.items[-1].end, ",\n" + block))
        # the list of what the pass claims follows the tiers
        want: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
        for t, row in enumerate(tiers):
            for track, r in enumerate(row):
                if r["kind"] in SAME:
                    e = want.setdefault(self._id(r), {"reward": r, "at": []})
                    e["at"].append((track, t + 1))
        place = lambda at: "pass " + ("premium" if at[0][0] else "free") + " " + " / ".join(str(t) for _, t in at)  # noqa: E731
        listed = root.child("cosmetics")
        assert listed is not None
        new_rows, gone = [], []
        for n, c in zip(listed.items, now["cosmetics"]):
            if c["season"] != sid or not c["source"].startswith("pass "):
                continue
            e = want.pop(self._id(c["reward"]), None)
            if e is None:
                gone.append(n)
            elif place(e["at"]) != c["source"]:
                s = n.child("source")
                spans.append((s.start, s.end, lua_tree.quote(place(e["at"]))))  # type: ignore[union-attr]
        for e in want.values():
            r = e["reward"]
            keep = {"kind": r["kind"], **{k: r[k] for k in SAME[r["kind"]]}, **({"name": re.sub(r" (outfit|mount|first addon|second addon)$|^(Portal style|Loot labels|Chat colour): ", "", r["name"])} if r["kind"] != "title" else {})}
            new_rows.append(lua_tree.to_lua({"season": sid, "source": place(e["at"]), "reward": keep}, 2, 400))
        for n in gone:  # its whole line
            a = text.rfind("\n", 0, n.head)
            b = text.find("\n", n.end)
            if n is listed.items[-1]:
                raise PlanError("O último prêmio da lista de cosméticos sai pela página Configs.")
            spans.append((a, b, ""))
        if new_rows:
            spans.append((listed.items[-1].end, listed.items[-1].end, "".join(",\n\t\t" + r for r in new_rows)))
        return self._apply(text, spans)

    def _season_file(self, text: str, one: Dict[str, Any], track: List[Any], d: Dict[str, Any], words: Dict[str, str]) -> str:
        root, s, sid = self._root(text, "seasons"), one["season"], one["id"]
        name, tag = self._name(s.get("name"), "Nome da temporada"), str(s.get("tag") or "")
        if not re.fullmatch(r"\[[A-Z0-9]{1,6}\]", tag):
            raise PlanError("A marca tem a forma [S2].")
        days = self._int(s.get("lengthDays"), 14, 364, "Duração em dias")
        mod = s.get("modifier")
        if mod:
            mult = mod.get("expMult")
            if isinstance(mult, bool) or not isinstance(mult, (int, float)) or not 1 <= mult <= 1.5:
                raise PlanError("A experiência a mais vai de 0 a 50%.")
            text_en = f"Season characters gain {round((mult - 1) * 100, 1):g}% more experience from monsters."
            mod = {"name": self._name(mod.get("name"), "Nome do modificador"), "description": text_en, "expMult": round(mult, 3)}
            words.setdefault(text_en, f"Personagens da temporada ganham {round((mult - 1) * 100, 1):g}% a mais de experiência dos monstros.".replace(".", ",", 1) if mult * 100 % 1 else f"Personagens da temporada ganham {round((mult - 1) * 100):g}% a mais de experiência dos monstros.")
        if s.get("mechanic") not in ("", None, "altar"):
            raise PlanError("Mecânica desconhecida.")
        spans: List[Tuple[int, int, str]] = []
        rows = root.child("seasons")
        assert rows is not None
        ids = [r["id"] for r in d["seasons"]]
        start, lengths = 0, {r["id"]: r["lengthDays"] for r in d["seasons"]}
        lengths[sid] = days
        for n, i in zip(rows.items, ids):
            for k, v in (("start", start), ("finish", start + lengths[i])):
                c = n.child(k)
                if c is not None and text[c.start:c.end] != f"LC.ymd({v})":
                    spans.append((c.start, c.end, f"LC.ymd({v})"))
            start += lengths[i] + 1  # the next one starts the day after
            if i != sid:
                continue
            for k, v in (("name", name), ("tag", tag), ("lengthDays", days)):
                self._merge(n.child(k), v, text, spans, 3)  # type: ignore[arg-type]
            for k, v in (("mechanic", s.get("mechanic") or None), ("modifier", mod)):
                c = n.child(k)
                if c is not None and v is None:
                    raise PlanError("Para tirar a mecânica ou o modificador, use a página Configs.")
                if c is not None:
                    self._merge(c, v, text, spans, 3)
                elif v is not None:
                    spans.append((n.items[-1].end, n.items[-1].end, f",\n\t\t\t{k} = {lua_tree.to_lua(v, 3)}"))
        if sid not in ids:
            q = lua_tree.quote
            more = "".join(f",\n\t\t\t{k} = {lua_tree.to_lua(v, 3)}" for k, v in (("mechanic", s.get("mechanic") or None), ("modifier", mod)) if v)
            spans.append((rows.items[-1].end, rows.items[-1].end, f",\n\t\t{{\n\t\t\tid = {sid},\n\t\t\tname = {q(name)},\n\t\t\ttag = {q(tag)},\n\t\t\topen = LC.isOpen() or nil,\n\t\t\tstart = LC.ymd({start}), -- the day after the season before it\n"
                          f"\t\t\tfinish = LC.ymd({start + days}),\n\t\t\tlengthDays = {days},\n\t\t\thour = LC.hour(){more}\n\t\t}}"))
        have = {m["key"]: m for m in d["track"]}
        out = []
        for m in track:
            if not isinstance(m, dict) or m.get("stat") not in MARKS:
                raise PlanError("Marco sem alvo.")
            v = self._int(m.get("value"), 1, 2500, "Alvo do marco")
            r = m.get("reward") or {}
            old = have.get(str(m.get("key")))
            if old and old["stat"] == m["stat"] and old["value"] == v and old["reward"] == r:
                out.append(old)
                continue
            en, pt = (w.format(n=v) for w in MARKS[m["stat"]])
            words[en] = pt
            if r.get("kind") == "title":
                r = {"kind": "title", "title": self._name(r.get("title"), "Título do marco")}
            elif r.get("kind") == "mount":
                r = {"kind": "mount", "id": self._int(r.get("id"), 1, 65535, "Montaria do marco"), "name": self._name(r.get("name"), "Nome da montaria")}
            elif r.get("kind") in ("outfit", "addon"):
                r = {"kind": r["kind"], "male": self._int(r.get("male"), 1, 65535, "Visual do marco"), "female": self._int(r.get("female"), 1, 65535, "Visual do marco"), **({"addons": self._int(r.get("addons"), 1, 3, "Addons")} if r["kind"] == "addon" else {}),
                     "name": self._name(r.get("name"), "Nome do visual")}
            else:
                raise PlanError("Escolha o prêmio do marco.")
            # a key names the claims in the database: a goal that only moves keeps its own
            out.append({"key": old["key"] if old else f"{m['stat']}{v}", "stat": m["stat"], "value": v, "name": en, **({"requires": "ChaosRift"} if m["stat"] == "rift" else {}), "reward": r})
        if len({m["key"] for m in out}) < len(out) or len({(m["stat"], m["value"]) for m in out}) < len(out):
            raise PlanError("Há dois marcos iguais.")
        self._merge(root.child("track"), out, text, spans, 1)  # type: ignore[arg-type]
        return self._apply(text, spans)

    def _powers_file(self, text: str, one: Dict[str, Any], d: Dict[str, Any]) -> str:
        root, sid = self._root(text, "seasons"), one["id"]
        have = {json.dumps(p, sort_keys=True) for p in d["powers"].get(str(sid)) or []}
        node, rows = root.child("seasons").child(str(sid)), []  # type: ignore[union-attr]
        old = {c.child("key").value: text[c.start:c.end] for c in node.items} if node else {}  # type: ignore[union-attr]
        for p in one.get("powers") or []:
            rows.append(old[p["key"]] if json.dumps(p, sort_keys=True) in have else self._power(p)[1])
        if len({p["key"] for p in one.get("powers") or []}) < len(rows):
            raise PlanError("Dois poderes têm a mesma chave.")
        if len(rows) > d["maxPowers"]:
            raise PlanError(f"Uma temporada leva até {d['maxPowers']} poderes.")
        if node is None and not rows or node is not None and rows == list(old.values()):
            return text
        body = "{\n" + "".join(f"\t\t\t{r},\n" for r in rows) + "\t\t}"
        if node is not None:
            return self._apply(text, [(node.start, node.end, body)])
        last = root.child("seasons").items[-1]  # type: ignore[union-attr]
        return self._apply(text, [(last.end, last.end, f",\n\t\t[{sid}] = {body}")])

    def _journey_file(self, text: str, one: Dict[str, Any], words: Dict[str, str]) -> str:
        """a new season walks the chapters of the last one under its own name; the looks stay with the season that gave them"""
        rows = self._root(text, "journeys").child("journeys")
        assert rows is not None
        if rows.child(str(one["id"])) is not None:
            return text
        last = rows.items[-1]
        block, at = text[last.start:last.end], last.start
        cut = []
        for n in last.walk():
            kind = n.child("kind") if n.kind == "table" else None
            if kind is not None and kind.value in ("look", "outfit", "mount"):
                cut.append((n.start - at, n.end - at))
        for a, b in sorted(cut, reverse=True):
            tail = re.match(r",\s*", block[b:])
            head = re.search(r",\s*\Z", block[:a])
            block = block[:head.start()] + block[b:] if head else block[:a] + block[b + (tail.end() if tail else 0):]
        title = next(n for n in last.walk() if n.kind == "table" and n.child("kind") is not None and n.child("kind").value == "title").child("title").value  # type: ignore[union-attr]
        season = re.sub(r"\ASeason of ", "", one["season"]["name"])
        name, own = self._name(f"The Pilgrimage of {season}", "Nome da jornada"), self._name(f"Pilgrim of {season}", "Título da jornada")
        q = lua_tree.quote
        for old, new in ((f"name = {q(last.child('name').value)}", f"name = {q(name)}"), (f"set = {q(last.child('set').value)}", f"set = {q(own)}"), (f"title = {q(title)}", f"title = {q(own)}")):  # type: ignore[union-attr, arg-type]
            block = block.replace(old, new)
        words[name] = f"A Peregrinação: {season}"
        return self._apply(text, [(last.end, last.end, f",\n\t\t[{one['id']}] = {block}")])

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        old = self._texts()
        d = self._lua(old)
        one, shared, track = body.get("one"), body.get("shared"), body.get("track")
        if not isinstance(one, dict) or not isinstance(shared, dict) or not isinstance(track, list) or not isinstance(one.get("pass"), dict):
            raise PlanError("Temporada sem dados.")
        ids = [s["id"] for s in d["seasons"]]
        if one.get("id") not in ids and one.get("id") != max(ids) + 1:
            raise PlanError("A próxima temporada vem logo depois da última.")
        words: Dict[str, str] = {}
        new = {PASS: self._pass_file(old[PASS], one, shared, d, words), SEASON: self._season_file(old[SEASON], one, track, d, words), POWERS: self._powers_file(old[POWERS], one, d)}
        files = {p: (old[p], new[p]) for p in new}
        walk = self._read(JOURNEY)
        files[JOURNEY] = (walk, self._journey_file(walk, one, words))
        have, now = self._pt(), self._read(WORDS)
        was = now
        for en, pt in words.items():
            if not have.get(en) and en in new[PASS].replace("%%", "%") + new[SEASON] + files[JOURNEY][1] or "%d" in en and not have.get(en):
                _, now, v = self.texts._apply_change("server", en, pt, is_new=en not in have, text=now)
                if not v["ok"]:
                    raise PlanError(f"Texto em português: {v['errors'][0]['message']}")
        files[WORDS] = (was, now)
        got = self._lua(new)
        bad, warn = self._judge(got, one, shared, d)
        return {"name": f"Temporada {one['id']}", "files": files, "problems": bad, "warnings": warn, "got": got}

    def _judge(self, got: Dict[str, Any], one: Dict[str, Any], shared: Dict[str, Any], before: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        bad, warn = [], []
        tiers, price, days = one["pass"]["tiers"], one["pass"]["price"], one["season"]["lengthDays"]
        back = [(t + 1, r[1]["amount"]) for t, r in enumerate(tiers) if r[1]["kind"] == "coins"]
        total = sum(n for _, n in back)
        if total != price:
            bad.append(f"A trilha premium devolve {total} moedas e o passe custa {price}. Os dois números precisam ser iguais.")
        for (_, a), (t, b) in zip(back, back[1:]):
            if b < a:
                bad.append(f"Nível {t}: as moedas não diminuem ao longo do passe.")
                break
        if total and sum(n for t, n in back if t <= 25) * 5 >= total:
            bad.append("A primeira metade do passe devolve um quinto das moedas ou mais. Deixe mais moedas para o fim.")
        if shared["coinWeekCap"] * (days // 7) < price:
            bad.append("O limite de moedas por semana não deixa devolver o preço dentro da temporada.")
        seen: Dict[Tuple[Any, ...], int] = {}
        track_titles = {m["reward"].get("title") for m in got["track"]}
        others = {self._id(r): i for i, p in got["passes"].items() if int(i) != one["id"] for q in [*p["tiers"], *[k["rewards"] for k in p.get("packs") or []]] for r in q if r["kind"] in SAME}
        packs = {self._id(r) for k in (got["passes"][str(one["id"])].get("packs") or []) for r in k["rewards"] if r["kind"] in SAME}
        was = before["passes"].get(str(one["id"]))
        mine = {self._id(r) for row in was["tiers"] for r in row if r["kind"] in SAME} if was else set()
        for t, row in enumerate(tiers):
            for track, r in enumerate(row):
                if r["kind"] not in SAME:
                    if track == 1 and r["kind"] == "item":
                        bad.append(f"Nível {t + 1}: a trilha premium só tem cosméticos e moedas.")
                    continue
                k, name = self._id(r), r.get("title") or r.get("name")
                if k in seen and not (r["kind"] == "outfit" and r.get("addons")):
                    bad.append(f"{name} aparece nos níveis {seen[k]} e {t + 1}.")
                elif k in others or k in packs or r["kind"] == "title" and (r["title"] in got["taken"] or r["title"] in track_titles):
                    (warn if k in mine else bad).append(f"Nível {t + 1}: {name} já é prêmio de outro lugar.")
                seen.setdefault(k, t + 1)
        for i, p in before["passes"].items():
            if int(i) == one["id"]:
                for t, row in enumerate(p["tiers"]):
                    for r in row:
                        if r["kind"] in FIXED and seen.get(self._id(r)) != t + 1:
                            bad.append(f"{r['name']} fica no nível {t + 1}: {FIXED[r['kind']]} também diz esse nível.")
        if not bad and got["problems"]:
            bad += [f"Regra do servidor: {t}" for t in got["problems"][:6]]
        if one["id"] not in [s["id"] for s in before["seasons"]]:
            warn.append("A jornada repete os capítulos da última temporada, com outro nome e sem os visuais. Troque os prêmios dela na página Configs.")
        if not any(r["kind"] in ("outfit", "mount", "shader") for row in tiers for r in row):
            warn.append("O passe só tem títulos. Ponha pelo menos um visual ou uma montaria.")
        a_day = len(shared["daily"]) * shared["dailyXp"] + len(shared["weekly"]) * shared["weeklyXp"] / 7
        if got["maxXp"] / a_day > days:
            warn.append(f"Só com os desafios, o passe leva {got['maxXp'] / a_day / 7:.1f} semanas e a temporada tem {days / 7:.0f}.".replace(".", ",", 1))
        low = (self._facts or {}).get("low")
        for p in one.get("powers") or []:
            if p["bonus"] > got["cap"]:
                bad.append(f"{p['name']}: o bônus vai até {got['cap']}%.")
            if low and p["kind"] == "element" and p["target"] not in low:
                bad.append(f"{p['name']}: {ELEMENTS[p['target']]} já é usado por muitas construções. Escolha entre {', '.join(ELEMENTS[e] for e in low)}.")
        return bad, warn

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        sh, one = body["shared"], body["one"]
        full, days = p["got"]["maxXp"], one["season"]["lengthDays"]
        quests = len(sh["daily"]) * sh["dailyXp"] + len(sh["weekly"]) * sh["weeklyXp"] / 7
        most = quests + sum(sh["caps"].values())
        return {"problems": p["problems"], "warnings": p["warnings"], "changed": sorted(Path(r).name for r, (a, b) in p["files"].items() if a != b), "pace": {"xp": full, "quests": round(full / quests / 7, 1), "most": round(full / most / 7, 1), "weeks": round(days / 7, 1)},
                "back": sum(r[1]["amount"] for r in one["pass"]["tiers"] if r[1]["kind"] == "coins")}

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for n in ("seasonpass_config.lua", "season_config.lua", "season_powers_config.lua", "season_journey_config.lua"):
            out += [c for c in self.configs.checks_of(n) if c["label"] not in {q["label"] for q in out}]
        names = {c["label"].split("/")[-1] for c in out}
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        out += [{"label": f"server/tests/{t}_test.lua", "kind": "teste", "cmd": [lua, f"tests/{t}_test.lua"], "cwd": "server"} for t in ("i18n", "shop", "launch", "cosmetics") if lua and f"{t}_test.lua" not in names]
        return out
