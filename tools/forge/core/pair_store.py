"""The whole sprite pair, read only (O1074): every id of items, outfits, effects and missiles with its size, frames, flags and who
uses it, and its frames as one picture for the page to play. The pair stays on this machine; nothing here writes to it."""
from __future__ import annotations

import csv
import hashlib
import io
import re
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import ForgeConfig
from .sprites import SpriteProvider

KINDS = {"items": 100, "outfits": 1, "effects": 1, "missiles": 1}  # kind -> its first id
MAX_COLS = 12  # frames a row of a strip
FLAGS = {
    "ground": "chão", "clip": "borda", "bottom": "no fundo da pilha", "top": "por cima de tudo", "container": "recipiente", "stackable": "empilha", "forceuse": "usar sempre", "multiuse": "usar com",
    "writable": "escreve", "writableonce": "só leitura", "fluid": "líquido", "splash": "poça", "notwalkable": "bloqueia a passagem", "notmoveable": "não se move", "blockmissile": "bloqueia tiro",
    "blockpath": "bloqueia caminho", "nomoveanim": "sem animação ao mover", "pickupable": "se pega", "hangable": "pendura", "hookS": "gancho sul", "hookE": "gancho leste", "rotateable": "gira",
    "light": "luz", "donthide": "não esconde", "translucent": "translúcido", "displacement": "deslocado", "elevation": "eleva", "lying": "deitado", "animateAlways": "anima sempre", "minimap": "cor no minimapa",
    "lenshelp": "ajuda da lente", "fullground": "chão inteiro", "look": "ignora olhar", "cloth": "veste", "market": "mercado", "defaultaction": "ação padrão", "wrappable": "embrulha", "unwrappable": "desembrulha",
    "topeffect": "efeito por cima", "usable": "usável",
}


class PairStore:
    def __init__(self, cfg: ForgeConfig, sprites: SpriteProvider, items_index: Any, looks: Any):
        self.cfg, self.sprites, self.items_index, self.looks = cfg, sprites, items_index, looks
        self._lock = threading.RLock()
        self._servers: Optional[Dict[int, List[int]]] = None
        self._names: Dict[str, Dict[int, Tuple[str, str]]] = {}
        self._moved: Optional[Dict[int, List[str]]] = None
        self.beside: Optional["PairStore"] = None  # another pair, opened only to be compared (O1345)
        self.changed: Dict[str, Dict[int, str]] = {}

    # ---------------------------------------------------------------- what is known of an id
    def things(self, kind: str) -> List[Any]:
        if kind not in KINDS:
            raise KeyError(f"tipo desconhecido: {kind}")
        return getattr(self.sprites._dat, kind) if self.sprites._ensure_loaded() else []

    def servers(self) -> Dict[int, List[int]]:
        """client item id -> the server items that wear it"""
        with self._lock:
            if self._servers is None:
                out: Dict[int, List[int]] = {}
                if self.sprites._ensure_loaded():
                    for sid, cid in sorted(self.sprites._server_to_client.items()):
                        out.setdefault(cid, []).append(sid)
                self._servers = out
            return self._servers

    def forget(self) -> None:
        with self._lock:
            self._servers = self._moved = None
            self._names = {}
            self.beside, self.changed = None, {}

    def names(self, kind: str) -> Dict[int, Tuple[str, str]]:
        """id -> (name, more words) of the effects and missiles, from the tables of the repository"""
        with self._lock:
            if kind not in self._names:
                out: Dict[int, Tuple[str, str]] = {}
                spells = self.cfg.resolved_repo_dir() / "server" / "data" / "spells"
                files = [spells / "spell_fx_elements.csv", *sorted(spells.glob("*_catalog.csv"))] if spells.is_dir() else []
                want = {"effects": ("effect", ""), "missiles": ("missile", "shoot", "distance")}[kind]
                for path in files:
                    if not path.is_file():
                        continue
                    with path.open(encoding="utf-8", errors="replace", newline="") as fh:
                        for row in csv.DictReader(fh):
                            raw = (row.get("id") or "").strip()
                            if raw.isdigit() and (row.get("category") or row.get("kind") or "").strip().lower() in want:
                                was = out.get(int(raw), ("", ""))
                                out[int(raw)] = (was[0] or row.get("name") or "", was[1] or row.get("element") or row.get("theme") or "")
                consts = self.cfg.resolved_repo_dir() / "tools" / "ci" / "engine_consts.lua"  # the engine's own names come first
                tag = {"effects": "ME", "missiles": "ANI"}[kind]
                body = re.search(r"^\t" + tag + r" = \{(.*?)^\t\}", consts.read_text(encoding="utf-8"), re.S | re.M) if consts.is_file() else None
                for word, raw in re.findall(r"(\w+) = (\d+)", body.group(1) if body else ""):
                    if int(raw):
                        out[int(raw)] = (f"CONST_{tag}_{word}", out.get(int(raw), ("", ""))[1])
                self._names[kind] = out
            return self._names[kind]

    def moved(self) -> Dict[int, List[str]]:
        """look -> the monsters a look table of the repository moves to it (they wait for their pair)"""
        with self._lock:
            if self._moved is None:
                self._moved = {}
                for path in sorted((self.cfg.resolved_repo_dir() / "server" / "data" / "monster").glob("monster_*looks.csv")):
                    with path.open(encoding="utf-8", errors="replace", newline="") as fh:
                        for row in csv.DictReader(fh):
                            if (row.get("new_look") or "").isdigit() and row.get("monster"):
                                self._moved.setdefault(int(row["new_look"]), []).append(row["monster"])
            return self._moved

    def in_xml(self, sid: int) -> bool:
        return sid in self.items_index.base_ids or sid in self.items_index.our_ids

    @staticmethod
    def drawn(thing: Any) -> bool:
        return any(any(g[8]) for g in thing.groups)

    def row(self, kind: str, thing: Any) -> Dict[str, Any]:
        out: Dict[str, Any] = {"id": thing.id, "w": thing.w, "h": thing.h, "phases": max(g[7] for g in thing.groups), "drawn": self.drawn(thing), "name": "", "more": ""}
        if kind == "items":
            wear = self.servers().get(thing.id, [])
            recs = [(s, (self.items_index.items.get(s) or {}).get("name") or "") for s in wear]
            out.update(servers=wear[:8], count=len(wear), xml=any(self.in_xml(s) for s in wear), name=next((n for _, n in recs if n), ""))
        elif kind == "outfits":
            who = [q["name"] for q in [*self.looks.used_monsters.get(thing.id, []), *self.looks.used_npcs.get(thing.id, [])]]
            who += [n for n in self.moved().get(thing.id, []) if n not in who]
            out.update(count=len(who), name=", ".join(who[:3]))
        else:
            out["name"], out["more"] = self.names(kind).get(thing.id, ("", ""))
        return out

    # ---------------------------------------------------------------- the list
    def browse(self, kind: str = "outfits", query: str = "", only: str = "all", flag: str = "", page: int = 1, size: int = 60) -> Dict[str, Any]:
        """only: all, moves (more than one frame), free (nobody wears or names it), noxml (server items with no items.xml row), blank"""
        things, q = self.things(kind), (query or "").strip().lower()
        first, last = KINDS[kind], KINDS[kind] + len(things) - 1
        counts = {"all": 0, "moves": 0, "free": 0, "noxml": 0, "blank": 0}
        hits = []
        for t in things:
            r = self.row(kind, t)
            of = {"all": r["drawn"], "blank": not r["drawn"], "moves": r["drawn"] and r["phases"] > 1,
                  "free": r["drawn"] and not (r.get("count") or r["name"]), "noxml": kind == "items" and r["drawn"] and bool(r["count"]) and not r["xml"]}
            for k, yes in of.items():
                counts[k] += yes
            if not of.get(only, r["drawn"]) or (flag and flag not in t.flags):
                continue
            if q and not (q in r["name"].lower() or q in r["more"].lower() or q.lstrip("#") == str(t.id) or (q.isdigit() and int(q) in self.servers().get(t.id, []) if kind == "items" else False)):
                continue
            hits.append(r)
        size = max(12, min(200, int(size)))
        pages = max(1, (len(hits) + size - 1) // size)
        page = max(1, min(pages, int(page)))
        return {"kind": kind, "items": hits[(page - 1) * size:page * size], "total": len(hits), "page": page, "total_pages": pages, "counts": counts, "first": first, "last": last,
                "flags": sorted(({"key": f, "text": FLAGS.get(f, f)} for f in {f for t in things for f in t.flags}), key=lambda f: f["text"]), "pair_status": self.sprites.status()}

    def _thing(self, kind: str, tid: int) -> Any:
        things, i = self.things(kind), int(tid) - KINDS[kind]
        if not 0 <= i < len(things):
            raise KeyError(f"{kind} {tid} não existe no par")
        return things[i]

    # ---------------------------------------------------------------- beside another pair
    def _digests(self, kind: str) -> Dict[int, Tuple[str, str]]:
        """id -> (what it draws, its flags, size and timing); the pictures by their bytes in the file, a sprite id never counts"""
        spr = self.sprites._spr
        raw, offs, of = spr.m, [int(o) for o in spr.offs], {}

        def picture(s: int) -> bytes:
            if s not in of:
                o = offs[s - 1] if 0 < s <= spr.count else 0
                of[s] = hashlib.blake2b(raw[o + 3:o + 5 + int.from_bytes(raw[o + 3:o + 5], "little")], digest_size=12).digest() if o and raw[o + 3:o + 5] != b"\0\0" else b""
            return of[s]
        out = {}
        for t in self.things(kind):
            art, form = hashlib.blake2b(digest_size=12), hashlib.blake2b(repr(sorted((k, str(v)) for k, v in t.flags.items())).encode(), digest_size=12)
            for g in t.groups:
                form.update(repr((g[:8], g[9])).encode())
                art.update(b"|".join(picture(s) for s in g[8]))
            out[t.id] = (art.hexdigest() if self.drawn(t) else "", form.hexdigest())
        return out

    def compare(self, folder: str, tick: Any = None) -> Dict[str, Any]:
        """the open pair against the one in `folder`: new (drawn here only), gone (drawn there only), art (another picture), form (flags, size or time)"""
        path = Path(str(folder).strip().strip('"')).expanduser()
        if not ((path / "Tibia.dat").is_file() and (path / "Tibia.spr").is_file()):
            raise ValueError("A pasta precisa ter Tibia.dat e Tibia.spr.")
        other = PairStore(self.cfg, SpriteProvider(self.cfg.resolved_repo_dir(), path), self.items_index, self.looks)
        for store, word in ((self, "aberto"), (other, "da outra pasta")):
            if not store.sprites._ensure_loaded():
                raise ValueError(f"O par {word} não abriu. {store.sprites.status().get('reason') or ''}".strip())
        found: Dict[str, Dict[int, str]] = {}
        for n, kind in enumerate(KINDS):
            a, b = self._digests(kind), other._digests(kind)
            blank = ("", "")
            found[kind] = {}
            for i in sorted(set(a) | set(b)):
                (here, form), (there, was) = a.get(i, blank), b.get(i, blank)
                how = "" if not here and not there else "gone" if not here else "new" if not there else "art" if here != there else "form" if form != was else ""
                if how:
                    found[kind][i] = how
            if tick:
                tick(n + 1, len(KINDS))
        with self._lock:
            self.beside, self.changed = other, found
        return {"folder": str(path), "kinds": {k: {h: sum(1 for v in rows.values() if v == h) for h in ("new", "gone", "art", "form")} for k, rows in found.items()}}

    def differs(self, kind: str, how: str = "", page: int = 1, size: int = 60) -> Dict[str, Any]:
        """one page of what the comparison found"""
        if self.beside is None:
            raise ValueError("Compare com outro par antes.")
        rows = [(i, h) for i, h in self.changed.get(kind, {}).items() if not how or h == how]
        size = max(12, min(200, int(size)))
        pages = max(1, (len(rows) + size - 1) // size)
        page = max(1, min(pages, int(page)))
        out = []
        for i, h in rows[(page - 1) * size:page * size]:
            here = (self if h != "gone" else self.beside)
            out.append({"id": i, "how": h, "name": here.row(kind, here._thing(kind, i))["name"]})
        return {"items": out, "total": len(rows), "page": page, "total_pages": pages}

    # ---------------------------------------------------------------- one thing
    def detail(self, kind: str, tid: int) -> Dict[str, Any]:
        t = self._thing(kind, tid)
        groups = []
        for g in t.groups:
            w, h, exact, layers, px, py, pz, ph, sp, anim = g
            durs = [round((anim[3][2 * i] + anim[3][2 * i + 1]) / 2) for i in range(ph)] if anim else [100 if kind != "effects" else 75] * ph
            groups.append({"w": w, "h": h, "layers": layers, "px": px, "py": py, "pz": pz, "phases": ph, "ms": durs, "timed": bool(anim), "cols": min(MAX_COLS, ph), "sprites": len({s for s in sp if s})})
        out = {**self.row(kind, t), "kind": kind, "groups": groups, "flags": [{"key": k, "text": FLAGS.get(k, k), "value": self._value(v)} for k, v in t.flags.items()], "users": []}
        if kind == "items":
            out["users"] = [{"id": s, "name": (self.items_index.items.get(s) or {}).get("name") or "", "xml": self.in_xml(s)} for s in self.servers().get(t.id, [])[:60]]
        elif kind == "outfits":
            out["users"] = [{"name": q["name"], "what": what} for what, of in (("monstro", self.looks.used_monsters), ("NPC", self.looks.used_npcs)) for q in of.get(t.id, [])][:60]
            out["users"] += [{"name": n, "what": "tabela de looks"} for n in self.moved().get(t.id, [])]
            out["users"] += [{"name": f, "what": "arquivo"} for f in sorted(self.looks.used_scripts.get(t.id, ()))[:20]]
        elif out["name"]:
            out["users"] = [{"name": f, "what": "arquivo"} for f in self._files_with(out["name"])]
        return out

    @staticmethod
    def _value(v: Any) -> str:
        return "" if v is True or isinstance(v, (bytes, bytearray)) else " x ".join(str(q - 65536 if q > 32767 else q) for q in v) if isinstance(v, tuple) else str(v)

    def _files_with(self, name: str) -> List[str]:
        data, word, out = self.cfg.resolved_repo_dir() / "server" / "data", re.compile(r"\b" + re.escape(name) + r"\b"), []
        for folder in ("scripts/chaos", "lib", "spells/chaos"):
            for path in sorted((data / folder).rglob("*.lua")):
                text = path.read_text(encoding="utf-8", errors="replace")
                if name in text and word.search(text):
                    out.append(path.relative_to(data).as_posix())
        return out[:40]

    # ---------------------------------------------------------------- its frames
    def strip(self, kind: str, tid: int, group: int = 0, x: int = 0, y: int = 0, z: int = 0, first: bool = False) -> bytes:
        """every frame of one direction or pattern side by side, MAX_COLS a row; first: one frame alone, the fullest"""
        t = self._thing(kind, tid)
        key = ("strip", kind, int(tid), group, x, y, z, first)
        with self.sprites._lock:
            hit = self.sprites._cache.get(key)
            if hit is not None:
                return hit
            from PIL import Image  # type: ignore

            g = t.groups[max(0, min(len(t.groups) - 1, int(group)))]
            w, h, _, layers, px, py, pz, ph, sp = g[:9]
            x, y, z = int(x) % px, int(y) % py, int(z) % pz
            n = 1 if first else ph
            cols = min(MAX_COLS, n)
            img = Image.new("RGBA", (cols * w * 32, (n + cols - 1) // cols * h * 32), (0, 0, 0, 0))
            full = max(range(ph), key=lambda f: (sum(1 for s in sp[len(sp) // ph * f:len(sp) // ph * (f + 1)] if s), -abs(f - ph // 3))) if first and kind in ("effects", "missiles") else 0
            for f in range(n):
                for layer in range(1 if kind == "outfits" else layers):
                    for hh in range(h):
                        for ww in range(w):
                            a = self.sprites._spr.sprite(sp[(((((((f or full) * pz + z) * py + y) * px + x) * layers + layer) * h + hh) * w + ww)])
                            if a is not None:
                                img.alpha_composite(Image.fromarray(a, "RGBA"), ((f % cols * w + w - 1 - ww) * 32, (f // cols * h + h - 1 - hh) * 32))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return self.sprites._cache_put(key, buf.getvalue())
