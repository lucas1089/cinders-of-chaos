"""Tasks and ideas (O1162): one board for what the owner wants to do and what the players reported. The list of the admin app (chaos-ctl.sh
feedback: reports of the game with their place, bugs and suggestions of Discord) is pasted here, and every card names the tool of the Forge that
fits it, found by the names in its text. Kept in tools/forge/out on this machine; the list holds no name, account or address of a player."""
from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

COLS = {"new": "Chegou", "todo": "A fazer", "doing": "Fazendo", "done": "Feito", "no": "Não vai entrar"}
KINDS = {"task": "Tarefa", "idea": "Ideia", "bug": "Bug", "map": "Mapa", "typo": "Texto errado"}
HEAD = re.compile(r"#(\d{1,9}) \| (\d{4}-\d{2}-\d{2}) \d{2}:\d{2} UTC \| ([a-z]{3,12}) \| (open|closed) \| pos (\d{1,5}),(\d{1,5}),(\d{1,2})(?: \| (.{1,60}))?$")
DISCORD, IDEAS = 900_000_000, 800_000_000  # server/tools/feedback_discord.py ID_BASE, IDEA_BASE
MOST, LONG = 2000, 500
# the words of a text that name a part of the game, the most telling first; the tab of the Forge
WORDS: Tuple[Tuple[str, str], ...] = (
    (r"cutscene|cenas? ", "cutscenes"), (r"conquista|achievement|titulo do personagem", "feats"), (r"passiva|passive|talento", "tree"), (r"passe |season|temporada", "season"), (r"forja|craft|gema|orbe?s? |essencia|encant|carta", "crafts"),
    (r"loja|store|coins?\b|preco da loja|cosmetic", "shop"), (r"masmorra|dungeon|raide?\b|invasao|invasion|evento", "groups"), (r"\bquests?\b|missao|missoes|historia", "quests"), (r"magia|spell|feitico|cooldown|runa", "spells"), (r"classe|vocac|vocation", "vocations"),
    (r"drop|loot|saque|autoloot|item|itens|arma|espada|escudo|armadura|sword|helmet|armor", "items"), (r"\bnpcs?\b|vendedor", "npcs"), (r"boss|chefe|monstr|creature|criatura", "monsters"), (r"\bsom\b|\bsons\b|musica|sound|barulho", "sounds"), (r"sprite|outfit|visual|aparencia|montaria", "sprites"),
    (r"hunt|cacada|spawn|respawn", "campaign"), (r"parede|tile|buraco|escada|porta|preso|stuck|mapa|casa\b", "editor"), (r"gold|ouro|economia|market|mercado", "economy"), (r"traduc|texto|ingles|portugues|typo", "texts"))
PLURAL_MOST = 4


class IdeasError(ValueError):
    pass


def low(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(c)).lower()


def read_list(text: str) -> List[Dict[str, Any]]:
    """the blocks of chaos-ctl.sh feedback (feedback_format.py, FeedbackInfo.java) in a copied text"""
    out: List[Dict[str, Any]] = []
    cur: Optional[Dict[str, Any]] = None
    for line in str(text or "").replace("\r", "").split("\n")[:20000]:
        m = HEAD.match(line.strip())
        if m:
            ref, cat = int(m.group(1)), m.group(3)
            cur = {"ref": ref, "when": m.group(2), "kind": "idea" if cat == "suggestion" else cat if cat in ("map", "typo") else "bug", "open": m.group(4) == "open",
                   "at": [int(m.group(5)), int(m.group(6)), int(m.group(7))], "who": (m.group(8) or "").strip(), "text": "", "note": ""}
            cur["from"] = "discord" if ref > IDEAS else "game"
            if cur["at"] == [0, 0, 0]:
                cur["at"] = None
            out.append(cur)
        elif cur is not None and line[:1] in (" ", "\t"):
            q = line.strip()
            if cur["text"] and q.startswith("closed: "):
                cur["note"] = q[8:][:LONG]
            elif not cur["text"]:
                cur["text"] = q[:LONG]
        elif line.strip():
            cur = None
    return out


class IdeasStore:
    def __init__(self, repo: Path, names: Callable[[], List[Tuple[str, str, str, str]]], tabs: Callable[[], List[str]]) -> None:
        """names: (a name in the game, what it is, the tab, the key there)"""
        self.repo, self.names, self.tabs, self.lock = Path(repo), names, tabs, threading.RLock()
        self.path = self.repo / "tools" / "forge" / "out" / "ideas.json"

    # ---------------------------------------------------------------- the file
    def _load(self) -> Dict[str, Any]:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("cards"), list):
                return d
        except FileNotFoundError:
            return {"next": 1, "cards": []}
        except (OSError, ValueError):
            pass
        raise IdeasError("O arquivo do quadro está estragado: tools/forge/out/ideas.json.")

    def _keep(self, d: Dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    # ---------------------------------------------------------------- the tool of a card
    def _known(self) -> Dict[str, List[Tuple[str, str, str, str]]]:
        out: Dict[str, List[Tuple[str, str, str, str]]] = {}
        for q in self.names():
            key = " ".join(re.findall(r"[a-z0-9']+", low(q[0])))
            if len(key) > 3:
                out.setdefault(key, []).append(q)
        return out

    @staticmethod
    def tools(text: str, kind: str, at: Any, known: Dict[str, List[Tuple[str, str, str, str]]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []

        def put(tab: str, key: str = "", name: str = "") -> None:
            if len(out) < PLURAL_MOST and not any(o["tab"] == tab and (o["at"] == key or not key) for o in out):
                out.append({"tab": tab, "at": key, "name": name})
        spans = [(m.group(0), m.start()) for m in re.finditer(r"[^\W_]+(?:'[^\W_]+)*", text)]
        words, i = [low(w) for w, _ in spans], 0
        while i < len(words):
            for n in range(min(7, len(words) - i), 0, -1):
                hits = known.get(" ".join(words[i:i + n]), [])
                # one word alone is a name only when written as one: "Demon", not "sword"
                if hits and (n > 1 or (i and spans[i][0][:1].isupper() and len(words[i]) > 4)):
                    for name, _what, tab, key in hits[:2]:
                        put(tab, key, name)
                    i += n - 1
                    break
            i += 1
        if at:
            put("editor", ",".join(str(v) for v in at))
        if kind == "typo":
            put("texts")
        plain = low(text) + " "
        for rule, tab in WORDS:
            if re.search(rule, plain):
                put(tab)
        return out

    def overview(self) -> Dict[str, Any]:
        with self.lock:
            d = self._load()
        known = self._known() if d["cards"] else {}
        cards = [{**c, "tools": ([c["tool"]] if c.get("tool") else []) + [t for t in self.tools(f"{c['title']}. {c['text']}", c["kind"], c.get("at"), known) if t != c.get("tool")]} for c in d["cards"]]
        return {"cards": cards, "cols": COLS, "kinds": KINDS, "pasted": d.get("pasted")}

    # ---------------------------------------------------------------- what the page asks
    def paste(self, text: Any) -> Dict[str, Any]:
        rows = read_list(str(text or ""))
        if not rows:
            raise IdeasError("Não achei relatos neste texto. No app admin, use Painel > Bugs e sugestões > Copiar tudo.")
        new = moved = 0
        with self.lock:
            d = self._load()
            by = {c["ref"]: c for c in d["cards"] if c.get("ref")}
            for r in rows:
                head, _, rest = r["text"].partition(": ") if r["from"] == "discord" else (r["text"], "", "")
                title = head[:120] if rest or len(head) <= 120 else head[:117].rsplit(" ", 1)[0] + "..."
                body = rest if rest else ("" if title == head else r["text"])
                c = by.get(r["ref"])
                shut = "no" if r["note"].startswith(("Não entra", "Não é bug", "Duplicado")) else "done"
                if c is None:
                    if not r["open"]:
                        continue
                    if len(d["cards"]) >= MOST:
                        raise IdeasError(f"O quadro guarda até {MOST} cartões. Apague os que já terminaram.")
                    c = {"id": d["next"], "ref": r["ref"], "from": r["from"], "kind": r["kind"], "col": "todo" if r["kind"] == "idea" and " Entra " in f" {r['who']} " and "Não entra" not in r["who"] else "new", "at": r["at"], "when": r["when"], "note": ""}
                    d["next"] += 1
                    d["cards"].append(c)
                    by[r["ref"]] = c
                    new += 1
                elif not r["open"] and c["col"] not in ("done", "no"):
                    c["col"], moved = shut, moved + 1
                if not c.get("own"):  # the owner's own words stay
                    c["title"], c["text"] = title or "Sem texto", body
                c["who"] = r["who"]
            d["pasted"] = int(time.time())
            self._keep(d)
        return {**self.overview(), "told": {"new": new, "moved": moved, "read": len(rows)}}

    @staticmethod
    def _text(v: Any, most: int, what: str, empty: bool = False) -> str:
        v = "".join(c for c in str(v or "") if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Cn")).strip()
        if len(v) > most or (not v and not empty):
            raise IdeasError(f"{what}: escreva até {most} letras.")
        return v

    def _fill(self, c: Dict[str, Any], body: Dict[str, Any]) -> None:
        if "title" in body:
            c["title"] = self._text(body["title"], 120, "Título")
            c["own"] = True
        if "text" in body:
            c["text"] = self._text(body["text"], 4000, "Texto", True)
            c["own"] = True
        if "note" in body:
            c["note"] = self._text(body["note"], 4000, "Anotação", True)
        for k, table in (("col", COLS), ("kind", KINDS)):
            if k in body:
                if body[k] not in table:
                    raise IdeasError("Essa coluna ou esse tipo não existe.")
                c[k] = body[k]
        if "tab" in body:
            if body["tab"] and body["tab"] not in self.tabs():
                raise IdeasError("Essa aba não existe.")
            c["tool"] = {"tab": body["tab"], "at": "", "name": ""} if body["tab"] else None

    def add(self, body: Dict[str, Any]) -> Dict[str, Any]:
        c: Dict[str, Any] = {"kind": "task", "col": "todo", "from": "own", "at": None, "who": "", "text": "", "note": "", "when": time.strftime("%Y-%m-%d")}
        self._fill(c, {**body, "title": body.get("title")})
        with self.lock:
            d = self._load()
            if len(d["cards"]) >= MOST:
                raise IdeasError(f"O quadro guarda até {MOST} cartões. Apague os que já terminaram.")
            c["id"] = d["next"]
            d["next"] += 1
            d["cards"].append(c)
            self._keep(d)
        return self.overview()

    def set(self, body: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            d = self._load()
            c = next((q for q in d["cards"] if q["id"] == body.get("id")), None)
            if c is None:
                raise IdeasError("Esse cartão não existe mais.")
            self._fill(c, body)
            self._keep(d)
        return self.overview()

    def remove(self, body: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            d = self._load()
            left = [q for q in d["cards"] if q["id"] != body.get("id")]
            if len(left) == len(d["cards"]):
                raise IdeasError("Esse cartão não existe mais.")
            d["cards"] = left
            self._keep(d)
        return self.overview()
