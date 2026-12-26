"""Store and pass (O1160): every offer of the Chaos Coins store with its price, what it looks like and which place of which file holds the
price; the weekly rotation, the sales and what is off the shelf. shop.lua builds the store with the server's own rules, and the server's
store_model.lua says at once when a price breaks a rule or an offer gives power."""
from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import lua_tree
from .config import ForgeConfig
from .configs_store import ConfigsStore, digest
from .file_plan import FilePlan, PlanError

HERE = Path(__file__).resolve().parent.parent
CONFIG = "server/data/scripts/chaos/shop_config.lua"
LOOKS = "server/data/scripts/chaos/shop_cosmetics.lua"
PACT = "server/data/scripts/chaos/pact_config.lua"
LOOKS_TOOL = "server/tools/gen_shop_cosmetics.py"
WEAR = "client/overlay/modules/client_chaos_wingfit/wear_pieces.lua"
MADE = {"server/data/lib/chaos_pack33_cosmetics.lua", "server/data/lib/chaos_wst_wear_ids.lua", "server/data/lib/chaos_owner_outfits_ids.lua"}  # written by a generator from the art's table
PRICE = re.compile(r"(^|\.|_)(cost|price)$", re.I)
KEY = re.compile(r"[\w:. ]{1,80}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")
MARK, STEP = 1_000_000, 1_000
WEEKS = 8
GAIN = {"Potions": "supply", "Runes": "supply", "Blessings": "death", "Training": "train", "Everfull Potions": "supply"}


class ShopStore(FilePlan):
    KIND = "shop"
    MAKERS_LABEL = "Refazer o que lê a loja"

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore) -> None:
        super().__init__(cfg, configs)
        self._places: Tuple[str, Dict[str, Dict[str, Any]], Dict[str, str]] = ("", {}, {})
        self._wear: Optional[Dict[str, Any]] = None

    def _names(self) -> List[str]:
        return [Path(rel).name for rel in self.files()]

    @property
    def MAKERS(self) -> Tuple[Dict[str, Any], ...]:  # type: ignore[override]
        rows: Dict[str, Dict[str, Any]] = {}
        for name in self._names():
            rows.update({m["label"]: m for m in self.configs.makers_of(name)})
        return tuple(rows.values())

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        rows = {c["label"]: c for c in self.configs.checks_of("shop_config.lua")}
        for rel in plan["files"]:
            rows.update({c["label"]: c for c in self.configs.checks_of(Path(rel).name)})
        return list(rows.values())

    # ---------------------------------------------------------------- running the server's own scripts
    def files(self) -> List[str]:
        """the config of the store and every file it reads"""
        todo, seen = [CONFIG], []
        while todo:
            rel = todo.pop(0)
            if rel in seen or not (self.repo / rel).is_file():
                continue
            seen.append(rel)
            todo += ["server/" + m for m in re.findall(r'dofile,?\s*\(?\s*"(data/[\w/]+\.lua)"', self._read(rel)) if not m.endswith(("_core.lua", "constants.lua"))]
        return seen

    def _pair(self) -> int:
        m = re.search(r"^PAIR_ASSETS\s*=\s*(\d+)", (self.repo / "server/tools/client_pair.py").read_text(encoding="utf-8"), re.M)
        return int(m.group(1)) if m else 0

    def _run(self, texts: Dict[str, str], *args: str) -> str:
        """a script of the server with these texts in place of its files; the pair is the one the players have"""
        exe = shutil.which("luajit") or shutil.which("lua5.3")
        if not exe:
            raise PlanError("Falta o luajit ou o lua5.3 para montar a loja.")
        with tempfile.TemporaryDirectory() as tmp:
            for rel, text in texts.items():
                p = Path(tmp) / rel.split("/", 1)[1]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding="utf-8", newline="")
            (Path(tmp) / "config.lua").write_text(f"chaosClientPair = {self._pair()}\n", encoding="utf-8")
            r = subprocess.run([exe, *(a.replace("\0", tmp) for a in args)], cwd=self.repo / "server", capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode and args[0] != "-e":
            raise PlanError("O servidor não aceitou esta loja: " + (r.stderr.strip().splitlines() or ["sem mensagem"])[0][-240:])
        return r.stdout + (r.stderr if r.returncode else "")

    def _shop(self, texts: Dict[str, str], weeks: int = WEEKS) -> Dict[str, Any]:
        return json.loads(self._run(texts, str(HERE / "shop.lua"), str(HERE), "\0", str(weeks)))

    def rules(self, texts: Dict[str, str]) -> List[str]:
        """what the server's store model says against these prices"""
        out = self._run(texts, "-e", f'dofile([[{HERE.as_posix()}/shop_overlay.lua]])([[\0]])', "tools/store_model.lua", "--check")
        return [q.split("FAIL", 1)[1].strip(" :") for q in out.splitlines() if "FAIL" in q] or ([] if "prices consistent" in out else [q.strip() for q in out.splitlines()[-2:]])

    # ---------------------------------------------------------------- where a price stands
    def places(self) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
        """({offer key: {file, at, value, locked?}}, the texts). Every price in the files gets a number of its own once; the store built from them
        says which one each offer reads"""
        texts = {rel: self._read(rel) for rel in self.files()}
        sign = digest("\0".join(f"{k}\0{v}" for k, v in sorted(texts.items())))
        if self._places[0] == sign:
            return self._places[1], self._places[2]
        marks: Dict[int, Dict[str, Any]] = {}
        probe: Dict[str, str] = {}
        for rel, text in texts.items():
            edits = []
            for n in lua_tree.parse(text).walk():
                if n.kind == "num" and PRICE.search(str(n.key or "")) and float(n.value) > 0:
                    mark = MARK + STEP * (len(marks) + 1)
                    marks[mark] = {"file": rel, "at": n.at, "value": int(float(n.value)), **({"locked": True} if rel in MADE else {})}
                    edits.append({"at": n.at, "value": mark})
            if edits:
                probe[rel] = lua_tree.change(text, edits)
        potions = self._potions(texts[CONFIG])
        found: Dict[str, Dict[str, Any]] = {}
        for o in self._shop(probe, 1)["offers"]:
            if o.get("cost") in marks and not o.get("made"):
                found[o["key"]] = marks[o["cost"]]
            elif re.fullmatch(r"item:\d+x100", o["key"]) and o["key"][5:-4] in potions:
                found[o["key"]] = potions[o["key"][5:-4]]
        self._places = (sign, found, texts)
        return found, texts

    @staticmethod
    def _potions(text: str) -> Dict[str, Dict[str, Any]]:
        table = next((n for n in lua_tree.parse(text).items if n.key == "POTION_PACKS"), None)
        return {str(r.items[0].value): {"file": CONFIG, "at": r.items[1].at, "value": int(float(r.items[1].value))} for r in (table.items if table else []) if r.kind == "table" and len(r.items) > 1}

    @staticmethod
    def _front(text: str) -> Dict[str, lua_tree.Node]:
        root = lua_tree.parse(text)
        cfg = next(n for n in root.items if n.key == "cfg")
        sf = cfg.child("storefront")
        if sf is None:
            raise PlanError("A vitrine mudou de lugar no arquivo da loja.")
        f = sf.child("featured")
        return {"pool": next(n for n in root.items if n.key == "ROTATION"), "count": f.child("count"), "pct": f.child("pct"), "sales": sf.child("sales"), "new": sf.child("new"), "retired": cfg.child("retired")}  # type: ignore[union-attr,return-value,dict-item]

    # ---------------------------------------------------------------- the page
    def overview(self) -> Dict[str, Any]:
        places, texts = self.places()
        text = texts[CONFIG]
        front = {k: lua_tree.plain(n, text) for k, n in self._front(text).items()}
        return {"places": {k: {"value": p["value"], "locked": bool(p.get("locked")), "file": p["file"].rsplit("/", 1)[1], "shared": sum(1 for q in places.values() if q is p or (q["file"], q["at"]) == (p["file"], p["at"]))} for k, p in places.items()},
                "front": front, "hour": int(float(next(n for n in lua_tree.parse(text).walk() if n.key == "weekHour").value)), "gain": GAIN, "shop": self._shop({}), "rules": self.rules({}), "limits": {"pct": [1, 90], "count": [0, 12], "price": [1, 20000]}}

    def play(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        if p["problems"]:
            raise PlanError(p["problems"][0])
        texts = {rel: new for rel, (old, new) in p["files"].items() if rel.endswith(".lua") and old != new}
        return {"shop": self._shop(texts), "rules": self.rules(texts), "linked": p["linked"]}

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        places, texts = self.places()
        prices, front = body.get("prices") or {}, body.get("front") or {}
        if not isinstance(prices, dict) or not isinstance(front, dict):
            raise PlanError("Nada para gravar.")
        problems: List[str] = []
        edits: Dict[str, Dict[str, int]] = {}
        looks: Dict[str, int] = {}
        for key, v in prices.items():
            p = places.get(key)
            if p is None or p.get("locked"):
                raise PlanError("O preço desta oferta não se muda por aqui.")
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 20000:
                problems.append("Um preço vai de 1 a 20.000 coins, sem centavos.")
                continue
            if edits.setdefault(p["file"], {}).setdefault(p["at"], v) != v:
                problems.append("Duas ofertas que dividem o mesmo preço receberam valores diferentes.")
            if p["file"] == LOOKS:
                looks[key] = v
        linked = self._marks(texts[PACT], prices, edits)
        files = {rel: (texts[rel], lua_tree.change(texts[rel], [{"at": at, "value": v} for at, v in rows.items()])) for rel, rows in edits.items()}
        if looks:  # this list is made again by a tool, which keeps the owner's prices in PRICE
            tool = self._read(LOOKS_TOOL)
            files[LOOKS_TOOL] = (tool, self._keep(tool, looks))
        if front:
            text = files.get(CONFIG, (texts[CONFIG],) * 2)[1]
            files[CONFIG] = (texts[CONFIG], self._shelf(text, front, problems))
        return {"files": files, "problems": problems, "name": "Loja", "linked": linked}

    @staticmethod
    def _marks(text: str, prices: Dict[str, Any], edits: Dict[str, Dict[str, int]]) -> List[str]:
        """a look on the shelf of the Pact costs in Marks from one to one and a half times its coins: it goes along when the price leaves that"""
        out = []
        for n in lua_tree.parse(text).walk():
            if n.kind != "table" or n.child("marks") is None or n.child("key") is None or n.child("marks").kind != "num":  # type: ignore[union-attr]
                continue
            name, marks = n.child("key").value, n.child("marks")  # type: ignore[union-attr]
            v = prices.get(f"unlock:cosmetic_{name}")
            if isinstance(v, int) and not v <= float(marks.value) <= v * 1.5:  # type: ignore[union-attr]
                edits.setdefault(PACT, {})[marks.at] = v  # type: ignore[union-attr]
                out.append("O preço em Marcas do Pacto acompanha o preço em coins.")
        return out[:1]

    @staticmethod
    def _keep(tool: str, looks: Dict[str, int]) -> str:
        m = re.search(r"^PRICE = \{([^{}]*)\}", tool, re.M)
        if m is None:
            raise PlanError("A lista de preços da ferramenta das aparências mudou de lugar.")
        have = {k: int(v) for k, v in re.findall(r"'([\w:]+)': (\d+)", m.group(1))}
        have.update(looks)
        rows, line = [], "PRICE = {"
        for i, (k, v) in enumerate(sorted(have.items())):
            one = f"'{k}': {v}" + ("," if i < len(have) - 1 else "}")
            if len(line) + len(one) > 116:
                rows.append(line.rstrip())
                line = "         "
            line += one + " "
        return tool[:m.start()] + "\n".join([*rows, line.rstrip()]) + tool[m.end():]

    def _shelf(self, text: str, front: Dict[str, Any], problems: List[str]) -> str:
        offers = self._shop({}, 1)["offers"]
        keys, cats = {o["key"] for o in offers}, {c for o in offers for c in (o["cat"], o.get("parent")) if c}
        now = {k: lua_tree.plain(n, text) for k, n in self._front(text).items()}

        def strings(v: Any, known: set, was: List[str], word: str) -> List[str]:
            if not isinstance(v, list) or not all(isinstance(q, str) and KEY.fullmatch(q) for q in v) or len(set(v)) != len(v):
                raise PlanError("A lista de ofertas não foi entendida.")
            bad = next((q for q in v if q not in known and q not in was), None)
            if bad:
                problems.append(f"{word} {bad} não existe na loja.")
            return v

        for k, lo, hi, name in (("count", 0, 12, "O número de destaques"), ("pct", 1, 90, "O desconto dos destaques")):
            v = front.get(k, now[k])
            if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
                problems.append(f"{name} vai de {lo} a {hi}.")
            elif v != now[k]:
                text = lua_tree.change(text, [{"at": self._front(text)[k].at, "value": v}])
        for k, word in (("pool", "A oferta"), ("retired", "A oferta")):
            if k in front:
                text = self._list(text, k, strings(front[k], keys | set(now["retired"]), now[k], word))
        for k in ("sales", "new"):
            if k not in front:
                continue
            rows = front[k]
            if not isinstance(rows, list) or len(rows) > 30 or not all(isinstance(r, dict) for r in rows):
                raise PlanError("As promoções não foram entendidas.")
            for r in rows:
                if set(r) - {"categories", "offers", "kinds", "pct", "from", "to", "tag", "until"}:
                    raise PlanError("As promoções não foram entendidas.")
                for part, known, word in (("categories", cats, "A categoria"), ("offers", keys, "A oferta")):
                    if part in r:
                        strings(r[part], known, [q for w in now[k] for q in w.get(part, [])], word)
                if not any(r.get(q) for q in ("categories", "offers", "kinds")):
                    problems.append("Escolha o que entra na promoção." if k == "sales" else "Escolha o que recebe a marca de novidade.")
                for q in ("from", "to", "until"):
                    if q in r and not self._date(r[q]):
                        problems.append("Uma data usa o ano, o mês, o dia e a hora.")
                if r.get("from") and r.get("to") and str(r["from"]) >= str(r["to"]):
                    problems.append("A promoção termina antes de começar.")
                if k == "sales":
                    if isinstance(r.get("pct"), bool) or not isinstance(r.get("pct"), int) or not 1 <= r["pct"] <= 90:
                        problems.append("O desconto de uma promoção vai de 1 a 90.")
                    if "tag" in r and not (isinstance(r["tag"], str) and re.fullmatch(r"[A-Za-z][A-Za-z' ]{1,23}", r["tag"])):
                        problems.append("O nome da promoção tem de 2 a 24 letras, em inglês.")
            if not problems and rows != now[k]:
                spans: List[Tuple[int, int, str]] = []
                node = self._front(text)[k]
                if rows:
                    lua_tree.merge(node, rows, text, spans, 2)
                else:
                    spans.append((node.start, node.end, "{}"))
                text = lua_tree.apply(text, spans)
        return text

    @staticmethod
    def _date(v: Any) -> bool:
        try:
            return bool(isinstance(v, str) and DATE.fullmatch(v) and datetime.datetime.strptime(v, "%Y-%m-%d %H:%M"))
        except ValueError:
            return False

    def _list(self, text: str, which: str, want: List[str]) -> str:
        """a list of names changed row by row, so the rest of it keeps its lines"""
        for name in [q.value for q in self._front(text)[which].items if q.value not in want]:
            node = next(q for q in self._front(text)[which].items if q.value == name)
            text = lua_tree.change(text, [{"at": node.at, "op": "del"}])
        have = {q.value for q in self._front(text)[which].items}
        for name in want:
            if name not in have:
                text = lua_tree.change(text, [{"at": self._front(text)[which].at, "op": "add", "row": name}])
        return text

    # ---------------------------------------------------------------- a piece on a character
    def wear(self) -> Dict[str, Any]:
        """{anchor: {look: (x, y)}, shift: {(look, direction): (dx, dy)}} as the client places the pieces"""
        if self._wear is None:
            p = self.repo / WEAR
            text = p.read_text(encoding="utf-8") if p.is_file() else ""
            head, _, rest = text.partition("shifts = {")
            self._wear = {"anchor": {int(a): (int(x), int(y)) for a, x, y in re.findall(r"^\s*\{(\d+),(\d+),(\d+)\}", head, re.M)},
                          "shift": {(int(a), int(d)): (int(x), int(y)) for a, d, x, y in re.findall(r"^\s*\{(\d+),(\d),(-?\d+),(-?\d+)\}", rest, re.M)}}
        return self._wear


if __name__ == "__main__":
    sys.exit("run tools/forge/shop_test.py")
