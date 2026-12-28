"""Dungeons, the raid, invasions and mini-events on one screen (O1150): rooms, waves, bosses and prizes. One save moves only the changed
values of areagen_config.lua, raid_config.lua, invasion_config.lua or minievents_config.lua and the pt-BR words of new texts. The numbers
and the picture of the rooms are the server's own (groupplay.lua)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore
from .file_plan import FilePlan, PlanError
from .texts_store import _lua_unescape

DIR = "server/data/scripts/chaos"
AREA, RAID, INVASION, MINI, WORDS = (f"{DIR}/{n}" for n in ("areagen_config.lua", "raid_config.lua", "invasion_config.lua", "minievents_config.lua", "i18n_strings.lua"))
FILES = {"dungeon": AREA, "raid": RAID, "invasion": INVASION, "mini": MINI}
MONSTERS = "server/data/monster/monsters/chaos"
LOW = ("goblins", "wildwood", "pack30", "harvest")  # folders of the low level groups a dungeon may use (O1174)
MECHS = ("sunder", "cleave", "sweep", "soak", "adds", "marks", "totem", "hex")
GEAR = (29861, 29890)  # the late-game boss gear (server/tests/raid_test.lua)
BLOCK, CELL = (24576, 25599), 256  # the empty part of the map that holds the generated dungeons
CONQUEST = f"{DIR}/conquest_config.lua"  # its daily cap of the raid's marks is one whole raid (server/tests/currency_merge_test.lua)
SUMS = "server/tests/areagen_test.lua"  # the test holds the drawing of every area by its checksum: it moves with the config
NAME = re.compile(r"[A-Za-z][A-Za-z0-9' ,-]{2,39}\Z")
# (lowest, highest, whole number, what the page calls it)
N = {
    "seed": (1, 999999999, 1, "Semente"), "gap": (1, 6, 1, "Espaço entre salas"), "corridor": (1, 5, 1, "Largura do corredor"), "bossRoom": (7, 15, 1, "Sala do chefe"),
    "density": (1, 14, 0, "Monstros por 100 pisos"), "packMin": (2, 12, 1, "Menor grupo"), "packMax": (2, 12, 1, "Maior grupo"), "roomCap": (4, 40, 1, "Limite por sala"),
    "level": (100, 2500, 1, "Nível"), "healthMult": (0.1, 60, 0, "Vida do chefe"), "damageMult": (0.3, 4, 0, "Dano do chefe"), "weight": (1, 20, 1, "Peso do monstro"),
    "chest": (0, 1000000, 1, "Ouro do baú"), "count": (1, 100, 1, "Quantidade"), "enrageAt": (120, 3600, 1, "Fúria"), "at": (0.05, 1, 0, "Vida da fase"),
    "gold": (0, 100000000, 1, "Ouro"), "gearRolls": (0, 10, 1, "Sorteios de equipamento"), "uniqueChance": (0, 10000, 1, "Chance de único"), "marks": (0, 1000, 1, "Marcas"),
    "base": (1, 60, 1, "Monstros no começo"), "perWave": (0, 40, 1, "Mais por onda"), "waves": (2, 12, 1, "Ondas"), "nextAtLeft": (0, 0.9, 0, "Próxima onda quando sobra"),
    "maxWaveSeconds": (30, 600, 1, "Tempo máximo da onda"), "pack": (1, 12, 1, "Grupo"), "hpPerLevel": (100, 100000, 1, "Vida do chefe por nível"), "minHealth": (1000, 100000000, 1, "Vida mínima do chefe"),
    "goldBase": (0, 10000, 1, "Ouro de todos"), "goldPool": (0, 50000, 1, "Ouro por parte"), "monsterLevel": (1, 2500, 1, "Nível do monstro"), "tier": (0, 100, 1, "Chance de tipo"),
    "minutes": (3, 60, 1, "Duração"), "goldMult": (0, 3, 0, "Ouro do evento"), "minScore": (0, 100000, 1, "Pontos para ganhar"), "perPlayer": (0, 20, 1, "Mais por jogador"),
    "max": (1, 60, 1, "Máximo"), "waveSeconds": (10, 600, 1, "Tempo entre ondas"), "radius": (3, 40, 1, "Raio"), "perPlayers": (1, 15, 1, "Um a mais a cada"), "dailyRewards": (1, 20, 1, "Prêmios por dia"),
}


class GroupsStore(FilePlan):
    KIND = "groups"
    MAKERS_LABEL = "Refazer o que lê as masmorras e os eventos"
    ACTIONS = ("play", "diff", "try", "fit")

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore, texts: Any, items: Any, monsters: Any) -> None:
        super().__init__(cfg, configs)
        self.texts, self.items, self.monsters = texts, items, monsters
        self._files: Optional[Dict[str, List[Dict[str, Any]]]] = None

    @property
    def MAKERS(self) -> Tuple[Dict[str, Any], ...]:  # type: ignore[override]
        rows: Dict[str, Dict[str, Any]] = {}
        for rel in FILES.values():
            rows.update({m["label"]: m for m in self.configs.makers_of(Path(rel).name)})
        return tuple(rows.values())

    def reload(self) -> None:
        self._files = None

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        rows: Dict[str, Dict[str, Any]] = {}
        for rel in plan["files"]:
            if rel in FILES.values():
                rows.update({c["label"]: c for c in self.configs.checks_of(Path(rel).name)})
        return list(rows.values())

    # ---------------------------------------------------------------- reading
    def _lua(self, texts: Dict[str, str], *args: str) -> Any:
        exe = shutil.which("luajit") or shutil.which("lua5.3")
        if not exe:
            raise PlanError("Falta o luajit ou o lua5.3 para ler as masmorras e os eventos.")
        given = "\n--NEXT--\n".join(texts[p] for p in FILES.values()).encode("utf-8")
        try:
            r = subprocess.run([exe, str(Path(__file__).resolve().parent.parent / "groupplay.lua"), *args], cwd=self.repo / "server", input=given, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired as exc:
            raise PlanError("As regras do servidor demoraram demais com estes números.") from exc
        if r.returncode:
            raise PlanError("As regras do servidor não aceitaram estes números: " + r.stderr.decode("utf-8", "replace").strip().splitlines()[0][-250:])
        return json.loads(r.stdout)

    def _texts(self) -> Dict[str, str]:
        return {p: self._read(p) for p in FILES.values()}

    def _pt(self) -> Dict[str, str]:
        self.texts.reload()
        return {_lua_unescape(r["key"]): r.get("pt", "") for r in self.texts.entries.get("server") or []}

    def _of(self, folder: str) -> List[Dict[str, Any]]:
        """our monster files of one folder: name, boss, level of the pool"""
        if self._files is None:
            level = {m["name"]: m["level"] for m in self.monsters.list_summary()}
            self._files = {}
            for key in ("", "raid", *LOW):
                rows = []
                for f in sorted((self.repo / MONSTERS / key).glob("*.xml")):
                    text = f.read_text(encoding="utf-8", errors="replace")
                    m = re.search(r'<monster\s+name="([^"]+)"', text)
                    # the server finds a file by the name, spaces as _ (server/tests/areagen_test.lua)
                    if m and (key or f.stem == m[1].lower().replace(" ", "_")):
                        rows.append({"name": m[1], "boss": 'isboss="1"' in text, "level": level.get(m[1]) or 0})
                self._files[key] = sorted(rows, key=lambda r: (r["level"], r["name"]))
        return self._files[folder]

    def _hunters(self) -> List[Dict[str, Any]]:
        """what a dungeon may hold: our own files and the groups of the low levels (O1174)"""
        seen: Dict[str, Dict[str, Any]] = {}
        for folder in ("", *LOW):
            for m in self._of(folder):
                seen.setdefault(m["name"], m)
        return sorted(seen.values(), key=lambda r: (r["level"], r["name"]))

    def _names(self) -> Dict[str, int]:
        """every hunt monster and every file of ours: name -> level"""
        pool = re.findall(r'\{name = "([^"]+)", level = ([\d.]+)', self._read(f"{DIR}/bounty_pool.lua"))
        return {**{k: round(float(v)) for k, v in pool}, **{m["name"]: m["level"] for m in self.monsters.list_summary()}}

    def overview(self) -> Dict[str, Any]:
        d, pt = self._lua(self._texts(), "read"), self._pt()
        said = [t for b in d["raid"]["bosses"] for t in (b["intro"], b["roles"], *(q for p in b["phases"] for q in (p["name"], p["yell"])))]
        invaders = self._names()
        for f in d["invasion"]["factions"].values():
            invaders.update({m["name"]: m["level"] for m in [*f["monsters"], *f["bosses"]]})
        raiders = {b["name"] for b in d["raid"]["bosses"]}
        return {**d, "sheets": {m["name"]: m["id"] for m in self.monsters.list_summary() if m["name"] in raiders and m["source"] == "xml"}, "words": {t: pt.get(t, "") for t in said}, "limits": {k: v[:3] for k, v in N.items()}, "mechs": MECHS,
                "hunters": self._hunters(), "trash": [m["name"] for m in self._of("raid") if not m["boss"] and m["name"] != "Hex Effigy"],
                "invaders": [{"name": k, "level": v} for k, v in sorted(invaders.items(), key=lambda q: (q[1], q[0]))],
                "gear": [{"id": i, "name": self.items.name_of(i)} for i in range(GEAR[0], GEAR[1] + 1)], "free": len(self._plots(d))}

    @staticmethod
    def _plots(d: Dict[str, Any]) -> List[Dict[str, int]]:
        """the free cells of the dungeon block"""
        used = {(o["x"], o["y"]) for o in [*(q["origin"] for q in d["dungeons"]), *d["taken"]]}
        cells = [(x, y) for y in range(BLOCK[0], BLOCK[1], CELL) for x in range(BLOCK[0], BLOCK[1], CELL)]
        return [{"x": x, "y": y, "z": 9} for x, y in cells if (x, y) not in used]

    # ---------------------------------------------------------------- one value of the page
    @staticmethod
    def _n(v: Any, key: str, was: Any = None) -> Any:
        lo, hi, whole, name = N[key]
        if v == was and was is not None:
            return v
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi or whole and v != int(v):
            raise PlanError(f"{name}: {'número inteiro ' if whole else ''}de {lo} a {hi}.".replace("0.", "0,"))
        return int(v) if float(v).is_integer() else round(float(v), 4)

    def _pair(self, v: Any, key: Optional[str], lo: int, hi: int, name: str) -> List[int]:
        if not isinstance(v, list) or len(v) != 2 or any(isinstance(q, bool) or not isinstance(q, int) for q in v) or not lo <= v[0] <= v[1] <= hi:
            raise PlanError(f"{name}: de {lo} a {hi}, o menor antes do maior.")
        return v

    @staticmethod
    def _text(v: Any, name: str, most: int = 220) -> str:
        s = re.sub(r"\s+", " ", str(v or "")).strip()
        if not 1 <= len(s) <= most or any(ord(c) < 32 or ord(c) > 126 for c in s) or "%" in s:
            raise PlanError(f"{name}: texto em inglês, sem acento nem %, de 1 a {most} letras.")
        return s

    @staticmethod
    def _rows(v: Any, lo: int, hi: int, name: str) -> List[Any]:
        if not isinstance(v, list) or not lo <= len(v) <= hi:
            raise PlanError(f"{name}: de {lo} a {hi}.")
        return v

    @staticmethod
    def _among(v: Any, names: Any, name: str) -> Any:
        if v not in names:
            raise PlanError(f"{name}: não conheço {str(v)[:60]}.")
        return v

    # ---------------------------------------------------------------- the four parts: (path in the table, new value)
    def _dungeon(self, g: Dict[str, Any], old: Dict[str, Any], d: Dict[str, Any]) -> List[Tuple[str, Any]]:
        ours = {m["name"] for m in self._hunters()}
        n, lay, sp, boss, run = self._n, g["layout"], g["spawns"], g["boss"], g["dungeon"]
        mons = [[self._among(r[0], ours, "Monstro"), n(r[1], "weight")] for r in self._rows(sp["monsters"], 3, 8, "Tipos de monstro")]
        if len({r[0] for r in mons}) != len(mons):
            raise PlanError("O mesmo monstro aparece duas vezes.")
        out = [("theme", self._among(g["theme"], d["themes"], "Tema")), ("seed", n(g["seed"], "seed")),
               ("layout/rooms", self._pair(lay["rooms"], None, 5, 24, "Salas")), ("layout/room", self._pair(lay["room"], None, 5, 14, "Tamanho das salas")),
               ("layout/loops", self._pair(lay["loops"], None, 0, 8, "Caminhos a mais")), *((f"layout/{k}", n(lay[k], k)) for k in ("gap", "corridor", "bossRoom")),
               *((f"spawns/{k}", n(sp[k], k)) for k in ("density", "packMin", "packMax", "roomCap")), ("spawns/monsters", mons),
               ("boss/monster", self._among(boss["monster"], ours, "Chefe")), ("boss/healthMult", n(boss["healthMult"], "healthMult")), ("boss/damageMult", n(boss["damageMult"], "damageMult")),
               ("dungeon/loot", [{"id": self._item(r["id"]), "count": n(r["count"], "count")} for r in self._rows(run["loot"], 1, 8, "Prêmio mostrado")])]
        if boss["name"] != old["boss"]["name"]:
            out.append(("boss/name", self._name(boss["name"], "Nome do chefe")))
        if sp["packMin"] > sp["packMax"]:
            raise PlanError("O menor grupo passa do maior.")
        for k, name in (("bossHealth", "Vida do chefe por dificuldade"), ("trashHealth", "Vida dos monstros por dificuldade")):
            v = run[k]
            if not isinstance(v, list) or len(v) != 6 or any(isinstance(q, bool) or not isinstance(q, int) or not 1 <= q <= 2000 for q in v) or v != sorted(v):
                raise PlanError(f"{name}: seis números de 1 a 2000, cada um igual ou maior que o anterior.")
            out.append((f"dungeon/{k}", v))
        if run.get("chest"):
            out.append(("dungeon/chest/gold", n(run["chest"]["gold"], "chest")))
        if old.get("forge"):
            lv = n(run["level"], "level")
            out += [("dungeon/level", lv), ("spawns/level", [lv, lv + 50]), ("boss/level", lv + 100)]
        elif run["level"] != old["dungeon"]["level"]:
            raise PlanError("O nível desta masmorra é fixo: conquistas, textos e balanço dependem dele.")
        return out

    def _item(self, i: Any) -> int:
        if isinstance(i, bool) or not isinstance(i, int) or not self.items.get(i):
            raise PlanError(f"Não há item {str(i)[:20]}.")
        return i

    @staticmethod
    def _name(v: Any, what: str) -> str:
        s = re.sub(r"\s+", " ", str(v or "")).strip()
        if not NAME.match(s):
            raise PlanError(f"{what}: de 3 a 40 letras, sem acento.")
        return s

    def _raid(self, g: Dict[str, Any], old: Dict[str, Any]) -> List[Tuple[str, Any]]:
        n, foes = self._n, {m["name"] for m in self._of("raid") if not m["boss"] and m["name"] != "Hex Effigy"}
        bosses = self._rows(g["bosses"], len(old["bosses"]), len(old["bosses"]), "Chefes")
        out: List[Tuple[str, Any]] = []
        for i, (b, was) in enumerate(zip(bosses, old["bosses"])):
            if b["key"] != was["key"]:
                raise PlanError("A ordem dos chefes é fixa: as travas da semana e as conquistas contam por ela.")
            out += [(f"bosses/{i}/enrageAt", n(b["enrageAt"], "enrageAt")), (f"bosses/{i}/intro", self._text(b["intro"], "História")), (f"bosses/{i}/roles", self._text(b["roles"], "Composição"))]
            phases = []
            for p in self._rows(b["phases"], 1, 4, f"Fases de {b['name']}"):
                mech = [self._among(m, MECHS, "Mecânica") for m in self._rows(p["mech"], 1, 6, "Mecânicas da fase")]
                if "adds" in mech and not was.get("add") or "totem" in mech and not was.get("totem"):
                    raise PlanError(f"{b['name']} não tem {'ajudantes' if 'adds' in mech and not was.get('add') else 'efígies'}: escolha outra mecânica.")
                phases.append({"at": n(p["at"], "at"), "name": self._text(p["name"], "Nome da fase", 40), "mech": list(dict.fromkeys(mech)), "yell": self._text(p["yell"], "Grito", 120)})
            out.append((f"bosses/{i}/phases", phases))
            gear = self._rows(b["gear"], 1, 12, f"Equipamento de {b['name']}")
            if any(isinstance(q, bool) or not isinstance(q, int) or not GEAR[0] <= q <= GEAR[1] for q in gear):
                raise PlanError("O equipamento da raide é o dos chefes do fim do jogo.")
            out.append((f"bosses/{i}/gear", list(dict.fromkeys(gear))))
        for i, t in enumerate(self._rows(g["trash"], len(old["trash"]), len(old["trash"]), "Corredores")):
            packs = [[self._among(m, foes, "Monstro da raide") for m in self._rows(p, 1, 4, "Monstros do grupo")] for p in self._rows(t["packs"], 1, 3, "Grupos do corredor")]
            out.append((f"trash/{i}/packs", packs))
        out += [("trashPack/base", n(g["trashPack"]["base"], "base")), ("trashPack/perPlayers", n(g["trashPack"]["perPlayers"], "perPlayers")), ("trashPack/max", n(g["trashPack"]["max"], "max"))]
        out += [(f"trashTiers/{k}", n(g["trashTiers"][k], "tier")) for k in ("magic", "rare", "legendary")]
        for k in ("boss", "final"):
            out += [(f"loot/{k}/{q}", n(g["loot"][k][q], q)) for q in ("gold", "gearRolls", "uniqueChance", "marks")]
            out += [(f"loot/{k}/orbs/{i}/count", n(o["count"], "count")) for i, o in enumerate(self._rows(g["loot"][k]["orbs"], len(old["loot"][k]["orbs"]), len(old["loot"][k]["orbs"]), "Orbs"))]
        return out

    def _side(self, f: Dict[str, Any]) -> Dict[str, Any]:
        """the monsters and bosses of a faction"""
        known = self._known
        out = {k: [{"name": self._among(m["name"], known, "Monstro"), "level": self._n(m["level"], "monsterLevel"), **({"rename": self._name(m["rename"], "Nome do comandante")} if k == "bosses" and m.get("rename") else {})}
                   for m in self._rows(f[k], *((3, 30) if k == "monsters" else (1, 6)), "Monstros da facção" if k == "monsters" else "Comandantes")] for k in ("monsters", "bosses")}
        for rows in out.values():
            if len({m["name"] for m in rows}) != len(rows):
                raise PlanError("O mesmo monstro aparece duas vezes na facção.")
            rows.sort(key=lambda m: m["level"])
        return out

    def _invasion(self, g: Dict[str, Any], old: Dict[str, Any]) -> List[Tuple[str, Any]]:
        n, w = self._n, g["waves"]
        self._known = set(self._names()) | {m["name"] for f in old["factions"].values() for m in [*f["monsters"], *f["bosses"]]}
        out = [("waves/count", n(w["count"], "waves")), *((f"waves/{k}", n(w[k], k)) for k in ("base", "perWave", "nextAtLeft", "maxWaveSeconds")),
               ("waves/packSize", self._pair(w["packSize"], None, 1, 12, "Tamanho do grupo")), ("boss/hpPerLevel", n(g["boss"]["hpPerLevel"], "hpPerLevel")), ("boss/minHealth", n(g["boss"]["minHealth"], "minHealth")),
               *((f"rewards/{k}", n(g["rewards"][k], k)) for k in ("goldBase", "goldPool", "uniqueChance"))]
        out += [(f"tiers/{k}", [n(q, "tier") for q in self._rows(g["tiers"][k], 2, 2, "Chance de tipo")]) for k in ("magic", "rare", "legendary")]
        for key, f in g["factions"].items():
            if key not in old["factions"]:
                continue
            side = self._side(f)
            was = {k: sorted(old["factions"][key][k], key=lambda m: m["level"]) for k in side}
            out += [(f"factions/{key}/{k}", v) for k, v in side.items() if v != was[k]]
            if f["name"] != old["factions"][key]["name"]:
                out.append((f"factions/{key}/name", self._name(f["name"], "Nome da facção")))
            if f["color"] != old["factions"][key]["color"]:
                out.append((f"factions/{key}/color", self._color(f["color"])))
        if set(old["factions"]) - set(g["factions"]):
            raise PlanError("Uma facção não sai por aqui: a reputação e o calendário podem usar o nome dela.")
        return out

    @staticmethod
    def _color(v: Any) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)):
            raise PlanError("Cor: # e seis letras ou números.")
        return str(v).lower()

    def _mini(self, g: Dict[str, Any], old: Dict[str, Any], d: Dict[str, Any]) -> List[Tuple[str, Any]]:
        n = self._n
        if sorted(g["rotation"]) != sorted(old["rotation"]):
            raise PlanError("Cada evento aparece uma vez na ordem.")
        names = set(self._names()) | {b["champion"] for b in old["huntBands"]}
        places = {p["key"] for p in d["places"]}
        bands = [{"area": self._among(b["area"], places, "Lugar"), "level": n(b["level"], "monsterLevel"), "champion": self._among(b["champion"], names, "Campeão")} for b in self._rows(g["huntBands"], 2, 8, "Lugares de caça")]
        if len({b["area"] for b in bands}) != len(bands) or [b["level"] for b in bands] != sorted({b["level"] for b in bands}):
            raise PlanError("Os lugares de caça não se repetem e sobem de nível.")
        out: List[Tuple[str, Any]] = [("rotation", g["rotation"]), ("huntBands", bands), ("dailyRewards", n(g["dailyRewards"], "dailyRewards"))]
        for k, was in old["kinds"].items():
            q = g["kinds"][k]
            out += [(f"kinds/{k}/{f}", n(q[f], f)) for f in ("minutes", "goldMult", "minScore")]
            if was.get("goblins"):
                out += [(f"kinds/{k}/goblins/{f}", n(q["goblins"][f], f)) for f in ("count", "perPlayer", "max", "waveSeconds", "radius")]
        return out

    # ---------------------------------------------------------------- writing
    @staticmethod
    def _at(root: lua_tree.Node, path: str) -> lua_tree.Node:
        for k in path.split("/"):
            root = root.items[int(k)] if k.isdigit() else root.child(k)  # type: ignore[assignment]
            if root is None:
                raise PlanError("O arquivo mudou de forma. Abra de novo.")
        return root

    def _write(self, text: str, root: lua_tree.Node, sets: List[Tuple[str, Any]]) -> str:
        spans: List[Tuple[int, int, str]] = []
        for path, value in sets:
            node = self._at(root, path)
            lua_tree.merge(node, value, text, spans, max(0, lua_tree._tabs(text, node) - 1))
        return lua_tree.apply(text, spans)

    @staticmethod
    def _table(text: str, *keys: str) -> lua_tree.Node:
        return next(n for n in lua_tree.parse(text).walk() if n.kind == "table" and all(n.child(k) is not None for k in keys))

    def _areas(self, text: str) -> lua_tree.Node:
        return next(n for n in lua_tree.parse(text).walk() if n.key == "areas" and n.kind == "table" and n.items and n.items[0].child("origin") is not None)

    def _new_dungeon(self, text: str, g: Dict[str, Any], d: Dict[str, Any]) -> Tuple[str, str]:
        """a whole new row after the last area: the shape of the generated dungeons, its own cell of the map block"""
        plots = self._plots(d)
        if not plots:
            raise PlanError("Os lugares de masmorra acabaram.")
        name = self._name(g["name"], "Nome da masmorra")
        key = "forge_" + re.sub(r"[^a-z0-9]+", "_", re.sub(r"\Athe ", "", name.lower())).strip("_")
        if any(q["id"] == key or q["name"].lower() == name.lower() for q in d["dungeons"]):
            raise PlanError("Já existe uma masmorra com este nome.")
        like, lv = next(q for q in d["dungeons"] if q["id"] == "throne"), self._n(g["dungeon"]["level"], "level")
        full = {**g, "id": key, "forge": True, "boss": {**g["boss"], "level": lv + 100}, "dungeon": {**g["dungeon"], "chest": g["dungeon"].get("chest") or {"gold": 15000}}}
        v = dict(self._dungeon(full, {**full, "boss": {"name": ""}}, d))
        q, row, one = lua_tree.quote, lambda x: lua_tree.to_lua(x, 9, 900), lambda *k: ", ".join(f"{a} = {lua_tree.to_lua(b, 9, 900)}" for a, b in k)
        s, o = like["spawns"], plots[0]
        lines = [
            "{", "\t-- made in the Forge (O1150): tests/areagen_test.lua holds it to the same times as the others",
            f"\tid = {q(key)}, name = {q(name)}, kind = \"dungeon\", theme = {q(v['theme'])}, enabled = true, forge = true, seed = {v['seed']},",
            f"\torigin = {{x = {o['x']}, y = {o['y']}, z = {o['z']}}}, size = {{104, 84}}, floors = 1,",
            f"\tlayout = {{{one(*((k, v[f'layout/{k}']) for k in ('rooms', 'room', 'gap', 'corridor', 'loops', 'bossRoom')))}}},",
            "\tarrival = {8, 8}, exit = {0, -1},",
            f"\tspawns = {{{one(('density', v['spawns/density']), ('minDistance', s['minDistance']), ('packChance', s['packChance']), ('packMin', v['spawns/packMin']), ('packMax', v['spawns/packMax']), ('safeRadius', s['safeRadius']), ('roomCap', v['spawns/roomCap']))},",
            f"\t\tspawntime = 0, level = {row(v['spawns/level'])},", f"\t\tmonsters = {row(v['spawns/monsters'])}}},",
            f"\tboss = {{{one(('monster', v['boss/monster']), ('name', v['boss/name']), ('level', v['boss/level']))},", f"\t\t{one(('healthMult', v['boss/healthMult']), ('damageMult', v['boss/damageMult']))}}},",
            f"\tdungeon = {{id = {max(d['weekId'], *(q['dungeon']['id'] for q in d['dungeons'])) + 1}, level = {lv}, party = 1, time = 900, title = {q(name)},",
            f"\t\t{one(('bossHealth', v['dungeon/bossHealth']), ('trashHealth', v['dungeon/trashHealth']))},", f"\t\tloot = {row(v['dungeon/loot'])},", f"\t\tchest = {{gold = {v['dungeon/chest/gold']}}},",
            "\t\tchallenges = {", "\t\t\t{key = \"speed\", title = \"Speed Runner\", points = 5, desc = \"Finish in under 6 minutes.\",", "\t\t\t\tmaxMs = 6 * 60 * 1000},",
            "\t\t\t{key = \"flawless\", title = \"Flawless\", points = 10, desc = \"Finish without anyone dying.\"}", "\t\t}}", "}"]
        last = self._areas(text).items[-1]
        return lua_tree.apply(text, [(last.end, last.end, ",\n" + "\n".join("\t\t" + x for x in lines))]), key

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        part, g = body.get("part"), body.get("data")
        if part not in FILES or not isinstance(g, dict):
            raise PlanError("Conteúdo sem dados.")
        old = self._texts()
        d, rel, key = self._lua(old, "read"), FILES[part], str(body.get("id") or "")
        text, name = old[rel], {"raid": "Raide", "invasion": "Invasões", "mini": "Mini-eventos"}.get(part, "")
        try:
            if part == "dungeon" and body.get("fresh"):
                text, key = self._new_dungeon(text, g, d)
                name = f"Masmorra {g['name']}"
            elif part == "dungeon":
                was = next((q for q in d["dungeons"] if q["id"] == key), None)
                if was is None:
                    raise PlanError("Esta masmorra não está no arquivo.")
                node = next(n for n in self._areas(text).items if n.child("id") is not None and n.child("id").value == key)  # type: ignore[union-attr]
                text, name = self._write(text, node, self._dungeon(g, was, d)), f"Masmorra {was['name']}"
            elif part == "raid":
                text = self._write(text, self._table(text, "bosses", "trash", "loot"), self._raid(g, d["raid"]))
            elif part == "invasion":
                text = self._write(text, self._table(text, "factions", "waves"), self._invasion(g, d["invasion"]))
                text = self._new_factions(text, g, d["invasion"])
            else:
                text = self._write(text, self._table(text, "kinds", "rotation"), self._mini(g, d["mini"], d))
        except (KeyError, TypeError, IndexError, AttributeError) as exc:
            raise PlanError("Falta um campo. Abra de novo.") from exc
        files: Dict[str, Tuple[Optional[str], Optional[str]]] = {rel: (old[rel], text)}
        texts, got = {**old, rel: text}, None
        problems = self._say(g, body.get("words") or {}, files) if part == "raid" else []
        if part == "raid":
            loot, was = g["loot"], self._read(CONQUEST)
            week = (len(g["bosses"]) - 1) * loot["boss"]["marks"] + loot["final"]["marks"]
            files[CONQUEST] = (was, self._write(was, self._table(was, "raid_marks", "boss_raid"), [("raid_marks/cap", week)]))
        if part == "dungeon":
            got = self._lua(texts, "dungeon", key)
            held = self._read(SUMS)
            files[SUMS] = (held, self._sum(held, key, got["sum"]))
        return {"name": name, "files": files, "problems": problems, "id": key, "part": part, "texts": texts, "got": got}

    @staticmethod
    def _sum(text: str, key: str, value: int) -> str:
        m = re.search(r"local SUMS = \{[^}]*\}", text)
        if not m:
            raise PlanError("O teste dos desenhos mudou de forma.")
        block, n = re.subn(rf"\b{key} = \d+", f"{key} = {value}", m[0])
        return text[:m.start()] + (block if n else f"{m[0][:-1]},\n\t{key} = {value}}}") + text[m.end():]

    def _new_factions(self, text: str, g: Dict[str, Any], old: Dict[str, Any]) -> str:
        for key, f in g["factions"].items():
            if key in old["factions"]:
                continue
            if not re.fullmatch(r"[a-z][a-z0-9_]{2,19}", key):
                raise PlanError("Chave da facção: letras minúsculas, números e _.")
            like, side, q = old["factions"].get(f.get("like")) or old["factions"]["undead"], self._side(f), lua_tree.quote
            rows = lambda v, pad: (",\n" + pad).join(lua_tree.to_lua(m, 9, 900) for m in v)  # noqa: E731
            block = (f"\t\t{key} = {{name = {q(self._name(f['name'], 'Nome da facção'))}, color = {q(self._color(f['color']))}, clashHit = {q(like['clashHit'])}, clashShot = {q(like['clashShot'])}, monsters = {{\n"
                     f"\t\t\t{rows(side['monsters'], chr(9) * 3)}\n\t\t}}, bosses = {{\n\t\t\t{rows(side['bosses'], chr(9) * 3)}\n\t\t}}}}")
            last = self._table(text, "factions", "waves").child("factions").items[-1]  # type: ignore[union-attr]
            text = lua_tree.apply(text, [(last.end, last.end, ",\n" + block)])
        return text

    def _say(self, g: Dict[str, Any], words: Dict[str, Any], files: Dict[str, Any]) -> List[str]:
        """the pt-BR side of the raid's texts: a changed or new one goes to i18n_strings.lua, one without words is a problem"""
        have, was, missing = self._pt(), self._read(WORDS), []
        now = was
        for b in g["bosses"]:
            for t in (b["intro"], b["roles"], *(q for p in b["phases"] for q in (p["name"], p["yell"]))):
                en = re.sub(r"\s+", " ", t).strip()
                pt = re.sub(r"\s+", " ", str(words.get(en) or words.get(t) or have.get(en) or "")).strip()
                if not pt:
                    missing.append(f"Falta em português: {en}")
                elif pt != have.get(en):
                    _, now, v = self.texts._apply_change("server", en, pt, is_new=en not in have, text=now)
                    if not v["ok"]:
                        raise PlanError(f"Texto em português: {v['errors'][0]['message']}")
                    have[en] = pt
        files[WORDS] = (was, now)
        return missing

    # ---------------------------------------------------------------- how it plays
    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        got, bad, warn = self._judge(p, body)
        return {"id": p["id"], "problems": p["problems"] + bad, "warnings": warn, "changed": sorted(r for r, (a, b) in p["files"].items() if a != b), "got": got}

    def fit(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the drawing and the health that give a dungeon the times of the others"""
        if body.get("part") != "dungeon":
            raise PlanError("Só uma masmorra se ajusta sozinha.")
        p = self.plan(body)
        seed = self._lua(p["texts"], "dungeon", p["id"], "seed")["seed"]
        data = json.loads(json.dumps(body["data"]))
        data["seed"] = seed
        for _ in range(2):  # the packs' time hangs on the boss's
            got = self._lua(self.plan({**body, "data": data})["texts"], "dungeon", p["id"])["fit"]
            data["boss"]["healthMult"], data["dungeon"]["trashHealth"] = got["healthMult"], got["trash"]
        return {"data": data}

    def _ready(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = super()._ready(body)
        bad = self._judge(p, body)[1]
        if bad:
            raise PlanError(bad[0])
        return p

    def _judge(self, p: Dict[str, Any], body: Dict[str, Any]) -> Tuple[Any, List[str], List[str]]:
        """what the game's own tests hold, said before the trial"""
        part, bad, warn = p["part"], [], []
        if part == "dungeon":
            got = p["got"]
            one, six = got["runs"][0], got["runs"][5]
            for wrong, say in (
                    (got["monsters"] < 100, f"São {got['monsters']} monstros. Uma masmorra pede pelo menos 100: aumente a densidade ou as salas."),
                    (got["monsters"] < 4 * got["packs"], "Os grupos ficam com menos de 4 monstros. Aumente o grupo."),
                    (not 480 <= one["total"] <= 660, f"A corrida na dificuldade 1 leva {self._min(one['total'])}. O certo é de 8 a 11 minutos."),
                    (six["total"] > 828, f"A corrida na dificuldade 6 leva {self._min(six['total'])}. O limite é 13 minutos e 48."),
                    (not 120 <= one["boss"] <= 180, f"O chefe na dificuldade 1 leva {self._min(one['boss'])}. O certo é de 2 a 3 minutos."),
                    (not 270 <= six["boss"] <= 390, f"O chefe na dificuldade 6 leva {self._min(six['boss'])}. O certo é de 4 minutos e 30 a 6 e 30.")):
                if wrong:
                    bad.append(say)
        elif part == "raid":
            got = self._lua(p["texts"], "raid")
            bosses = body["data"]["bosses"]
            for b, r in zip(bosses, got["bosses"]):
                ph, mechs = b["phases"], r["mechs"]
                if ph[0]["at"] != 1 or any(y["at"] >= x["at"] for x, y in zip(ph, ph[1:])):
                    bad.append(f"{b['name']}: a primeira fase começa com a vida cheia e cada outra com menos vida que a anterior.")
                if (len(mechs) < 4) if b.get("final") else not 2 <= len(mechs) <= 3:
                    bad.append(f"{b['name']}: {'o último chefe pede 4 mecânicas ou mais' if b.get('final') else 'são 2 ou 3 mecânicas diferentes'}. Agora são {len(mechs)}.")
                if not r["median"] * 1.15 <= b["enrageAt"] <= r["median"] * 1.25:
                    bad.append(f"{b['name']}: a fúria fica 20% depois da morte típica. O certo é perto de {round(r['median'] * 1.2 / 10) * 10} segundos.")
            bad += [f"Regra da raide: {t}" for t in got["problems"] if not bad]
        elif part == "invasion":
            key = str(body.get("faction") or "undead")
            data = self._lua(p["texts"], "read")["invasion"]
            area = str(body.get("area") or data["areas"][0]["key"])
            self._among(area, {a["key"] for a in data["areas"]}, "Lugar")
            self._among(key, data["factions"], "Facção")
            got = self._lua(p["texts"], "invasion", area, key, str(max(1, min(50, int(body.get("players") or 1)))))
            total = 30 + data["waves"]["count"] * data["waves"]["maxWaveSeconds"]
            if total > data["time"] * 60:
                bad.append(f"As ondas podem levar {self._min(total)} e a invasão dura {data['time']} minutos. Diminua as ondas ou o tempo de cada uma.")
            top = max(m["level"] for m in data["factions"][key]["monsters"])
            if top < 0.35 * got["level"]:
                warn.append(f"O monstro mais forte da facção é de nível {top} e o lugar é de nível {got['level']}. O jogo aumenta a vida deles para compensar.")
        else:
            got = self._lua(p["texts"], "mini")
        return got, bad, warn

    @staticmethod
    def _min(s: float) -> str:
        return f"{int(s) // 60}min{int(s) % 60:02d}"
