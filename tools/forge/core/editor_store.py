"""Map editor of the Forge (tab Editor): the open map, its files, bulk work in jobs, notes and the user's own brushes.

Everything is written under tools/forge/out/editor/ (never in git, never the base server's own world folder):
    NAME/NAME.otbm, NAME/<spawn file>, NAME/<house file>, NAME/notes.json, NAME/backups/STAMP-label/, _library.json, _learned.json, _looks.npz, _images/
The browser edits tiles and sends them back (`apply`); work over the whole map runs here as a job and leaves an entry the browser
can undo (`undo_bulk`).
"""
from __future__ import annotations

import base64
import csv
import io
import gzip
import hashlib
import json
import lzma
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import zipfile
from collections import Counter, defaultdict
from functools import partial
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

from . import editor_aids as aids
from . import editor_catalog as cat
from . import map_learn, mechs
from .config import ensure_under
from .otbm_edit import (FLAG_NOLOGOUT, FLAG_NOPVP, FLAG_PVP, FLAG_PZ, OtbmDoc, OtbmError, Pos, Tile, check_tile, item_id, read_houses,
                        read_spawns, write_houses, write_spawns)
from .sprites import _OTB_UNESC_RE, _iter_otb_nodes

MAX_JOURNAL = 80 * 1024 * 1024
KEEP_BACKUPS = 20
MAX_UPLOAD = 512 * 1024 * 1024
MODEL = Path(__file__).resolve().parent.parent / "data" / "map_model.json"
PICTURES = (".png", ".jpg", ".jpeg", ".webp")
LESSON_WEIGHT = 20  # what the user teaches counts more than the thousands of windows the Forge ships with
LESSON_KEEP = {"l1": 12000, "l0": 6000, "sizes": 600, "decor": 400}
# a creature's body ("dead rat", "slain orc"), never a dead tree or an old skeleton laid out as decoration
CORPSE = re.compile(r"^(dead (?!(\w+ )*(tree|trees|oak|palm|sapling|sibang|snag|stump|pine|fir|bush|plant|branch|branches|grass|flower|flowers|coral|leaves|olive|wood|root|roots|vine)\b)"
                    r"|slain |remains of )", re.I)
OTB_SOLID, OTB_STACK, OTB_TOP = 1, 1 << 7, 1 << 13


def clean_name(name: str) -> str:
    n = re.sub(r"[^A-Za-z0-9_\- ]+", "_", os.path.basename(str(name or ""))).strip(" _")[:60]
    if not n:
        raise ValueError("Dê um nome ao mapa (letras, números, - e _).")
    return n


def _atomic(path: Path, raw: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, path)


def item_ids(items: Iterable[Any]) -> Iterable[Tuple[Any, bool]]:
    """(item, inside a container) of a tile's items, containers opened"""
    stack = [(i, False) for i in items]
    while stack:
        it, inside = stack.pop(0)
        yield it, inside
        if isinstance(it, dict):
            stack = [(c, True) for c in it.get("c") or []] + stack


class ItemFacts:
    """what the editor knows of an item type: items.otb, the sprite pair's dat, the minimap swatches, items.xml"""

    def __init__(self, repo: Path, base_dir: Optional[Path], sprites: Any, names: Any) -> None:
        self.repo, self.base_dir, self.sprites, self.names = repo, base_dir, sprites, names
        self._lock = threading.Lock()
        self._ready = False
        self.otb: Dict[int, Tuple[int, int]] = {}
        self.client: Dict[int, int] = {}
        self.fc: Dict[int, str] = {}
        self.colour: Dict[int, int] = {}
        self._facts: Dict[int, Dict[str, Any]] = {}
        self.pending: Callable[[], Dict[int, Any]] = lambda: {}  # the items of the next pair (core/objects_store.py), shown before it is built

    def load(self) -> None:
        with self._lock:
            if self._ready:
                return
            self._ready = True
            self.colour = cat.swatches(self.repo)
            self.fc = cat.floor_changes(self.base_dir)
            self.client = dict(self.sprites._load_server_to_client())
            otb = self.sprites._find_otb_path()
            if otb is not None:
                raw = otb.read_bytes()
                for n, (group, a, b) in enumerate(_iter_otb_nodes(raw, 4)):
                    pl = _OTB_UNESC_RE.sub(rb"\1", raw[a:b])
                    if not n or len(pl) < 8 or pl[4] != 0x10:
                        continue
                    self.otb[struct.unpack_from("<H", pl, 7)[0]] = (group, struct.unpack_from("<I", pl, 0)[0])

    def from_client(self) -> Dict[int, int]:
        """client id -> lowest server id with that look, for maps saved with client ids"""
        self.load()
        out: Dict[int, int] = {}
        for sid in sorted(self.client):
            out.setdefault(self.client[sid], sid)
        return out

    @property
    def pair(self) -> bool:
        return bool(self.sprites._ensure_loaded())

    def thing(self, sid: int) -> Any:
        if not self.pair:
            return None
        # our own art past the stock items: client id + 4000 = server id, also when the base server has no copy of it yet
        n = (self.client.get(sid) or (sid - 4000 if sid >= 48000 else 0)) - 100
        items = self.sprites._dat.items
        if 0 <= n < len(items):
            return items[n]
        soon = self.pending().get(sid)
        return soon[0] if soon else None

    def get(self, sid: int) -> Dict[str, Any]:
        """n name, o drawing order (0 ground, 1 edge, 2 bottom, 3 top, 5 thing), b blocks, c minimap colour, ... only what is set"""
        self.load()
        soon = self.pending().get(sid)
        hit = self._facts.get(sid) if soon is None else None
        if hit is not None:
            return hit
        out: Dict[str, Any] = {"n": soon[1]["name_pt"] if soon else self.names.name_of(sid) or "", "o": 5}
        group, flags = self.otb.get(sid, (-1, 0))
        t = self.thing(sid)
        f = t.flags if t is not None else {}
        if group == 1 or "ground" in f:
            out["o"] = 0
        elif "clip" in f:
            out["o"] = 1
        elif "bottom" in f:
            out["o"] = 2
        elif "top" in f or (t is None and flags & OTB_TOP):
            out["o"] = 3
        if flags & OTB_SOLID or "notwalkable" in f:
            out["b"] = 1
        if group == 2 or "container" in f:
            out["ct"] = 1
        if flags & OTB_STACK or "stackable" in f:
            out["st"] = 1
        if "pickupable" in f or flags & (1 << 5):
            out["pk"] = 1
        if "hangable" in f:
            out["hg"] = 1
        if "hookS" in f or "hookE" in f:
            out["hk"] = "s" if "hookS" in f else "e"
        if "elevation" in f:
            out["e"] = f["elevation"]
        if "displacement" in f:
            out["d"] = list(f["displacement"])
        if "light" in f:
            out["l"] = list(f["light"])
        c = f.get("minimap", self.colour.get(self.client.get(sid, -1)))
        if c is not None:
            out["c"] = c
        if sid in self.fc:
            out["fc"] = self.fc[sid]
        if self.otb and sid not in self.otb and (t is None or not out["n"]):
            out["unk"] = 1  # the server does not know this id (our own art that this base has not installed yet has a name and a look)
        elif self.pair and t is None:
            out["unk"] = 2  # the client has no look for it
        if soon is None:
            self._facts[sid] = out
        return out

    def sheet(self, ids: List[int]) -> Dict[str, Any]:
        """facts of items `ids` and their pictures"""
        return self._sheet(ids, self.thing, lambda sid: dict(self.get(sid)))

    def effect_sheet(self, ids: List[int]) -> Dict[str, Any]:
        """our magic effects, for the arrivals of the editor (the client's own art: it stays on this computer)"""
        def thing(eid: int) -> Any:
            if not self.pair:
                return None
            things = self.sprites._dat.effects
            return things[eid - 1] if 0 < eid <= len(things) else None
        got = self._sheet(ids, thing, lambda _eid: {})
        got["meta"] = {k: {**m, "ms": m.get("ms", 100)} for k, m in got["meta"].items() if m.get("w")}
        return got

    def _sheet(self, ids: List[int], thing: Callable[[int], Any], facts: Callable[[int], Dict[str, Any]]) -> Dict[str, Any]:
        """facts of `ids`, and one picture with every pattern and phase of each: rows of patterns, columns of phases"""
        meta: Dict[str, Any] = {}
        todo = []
        for sid in ids:
            m = facts(sid)
            t = thing(sid)
            if t is not None:
                ph = min(t.phases, 24)
                cells = t.px * t.py * t.pz
                m.update(w=t.w, h=t.h, p=[t.px, t.py, t.pz], f=ph)
                if all(isinstance(q, int) and not q for q in t.sprites):
                    m["nv"] = 1  # nothing to see: an invisible helper item
                if t.anim and ph > 1:
                    m["ms"] = max(40, int(t.anim[3][0]))
                todo.append((sid, t, ph, cells))
            meta[str(sid)] = m
        if not todo:
            return {"meta": meta, "png": ""}
        from PIL import Image  # type: ignore

        ds, spr = self.sprites._datspr, self.sprites._spr
        width, x, y, row, rects = 2048, 0, 0, 0, []
        cellset = []
        for sid, t, ph, cells in todo:
            w, h = t.w * 32, t.h * 32
            cols = max(1, min(cells * ph, width // w))
            bw, bh = cols * w, -(-cells * ph // cols) * h
            if x + bw > width:
                x, y, row = 0, y + row, 0
            rects.append((x, y))
            meta[str(sid)].update(x=x, y=y, cols=cols)
            cellset.append((sid, t, ph, cols, x, y))
            x += bw
            row = max(row, bh)
        img = Image.new("RGBA", (width, max(1, y + row)), (0, 0, 0, 0))
        with self.sprites._lock:
            for sid, t, ph, cols, x0, y0 in cellset:
                n = 0
                for phase in range(ph):
                    for pz in range(t.pz):
                        for py in range(t.py):
                            for px in range(t.px):
                                ox, oy = x0 + (n % cols) * t.w * 32, y0 + (n // cols) * t.h * 32
                                n += 1
                                for layer in range(t.layers):
                                    for hh in range(t.h):
                                        for ww in range(t.w):
                                            a = t.sprites[ds.sprite_index(t, px, py, pz, layer, phase, ww, hh)]
                                            a = spr.sprite(a) if isinstance(a, int) else a
                                            if a is not None:
                                                img.alpha_composite(Image.fromarray(a, "RGBA"),
                                                                    (ox + (t.w - 1 - ww) * 32, oy + (t.h - 1 - hh) * 32))
        buf = io.BytesIO()
        img.save(buf, format="PNG", compress_level=1)
        return {"meta": meta, "png": base64.b64encode(buf.getvalue()).decode("ascii")}


class EditorStore:
    def __init__(self, cfg: Any, sprites: Any, items: Any, jobs: Any, out_dir: Optional[Path] = None) -> None:
        self.jobs = jobs
        self.root = Path(out_dir) if out_dir else cfg.out_dir() / "editor"
        self.lock = threading.RLock()
        self.attach(cfg, sprites, items)
        self.doc: Optional[OtbmDoc] = None
        self.name = ""
        self.spawns: List[Dict[str, Any]] = []
        self.houses: List[Dict[str, Any]] = []
        self.dirty = False
        self.rev = 0
        self.logged = 0
        self.bulk: List[Dict[str, Any]] = []
        self.aux: Optional[Tuple[OtbmDoc, List[Dict[str, Any]], str]] = None
        self.other: Optional[Tuple[OtbmDoc, List[Dict[str, Any]], List[Dict[str, Any]], str]] = None  # the map it is compared with (O1345)
        self.diff: List[Dict[str, Any]] = []

    def attach(self, cfg: Any, sprites: Any, items: Any) -> None:
        """what it reads from the repository and the pair; the open map stays when the settings are saved"""
        with self.lock:
            self.cfg, self.sprites, self.items = cfg, sprites, items
            self.repo = cfg.resolved_repo_dir()
            self.base_dir = cfg.resolved_base_dir()
            self.facts = ItemFacts(self.repo, self.base_dir, sprites, items)
            self._catalog: Optional[Dict[str, Any]] = None

    # ------------------------------------------------------------ files
    def _dir(self, name: str) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        return ensure_under(self.root / clean_name(name), self.root)

    def maps(self) -> Dict[str, Any]:
        out = []
        for p in sorted(self.root.glob("*/*.otbm")) if self.root.is_dir() else []:
            if p.parent.name == p.stem:
                st = p.stat()
                out.append({"name": p.stem, "size": st.st_size, "time": int(st.st_mtime), "backups": len(self.backups(p.stem))})
        base = []
        world = self.base_dir / "world" if self.base_dir else None
        if world is not None and world.is_dir():
            base = [{"name": p.stem, "size": p.stat().st_size} for p in sorted(world.glob("*.otbm"))]
        return {"maps": out, "base": base, "open": self.name}

    def _read_set(self, otbm: Path) -> Tuple[OtbmDoc, List[Dict[str, Any]], List[Dict[str, Any]]]:
        doc = OtbmDoc(otbm.read_bytes())
        parts: List[List[Dict[str, Any]]] = []
        for word, given, read in (("spawn", doc.spawnfile, read_spawns), ("house", doc.housefile, read_houses)):
            rows: List[Dict[str, Any]] = []
            for n in (given, f"{otbm.stem}-{word}.xml", f"{otbm.stem}-{word}s.xml"):
                p = otbm.parent / os.path.basename(n or "")
                if n and p.is_file():
                    rows = read(p.read_bytes())
                    break
            parts.append(rows)
        return doc, parts[0], parts[1]

    def _install(self, name: str, doc: OtbmDoc, spawns: List[Dict[str, Any]], houses: List[Dict[str, Any]], dirty: bool) -> Dict[str, Any]:
        with self.lock:
            self.doc, self.name, self.spawns, self.houses, self.dirty = doc, clean_name(name), spawns, houses, dirty
            self.bulk = []
            self.other, self.diff = None, []
            self.rev += 1
            self.logged = 0
            folder = self._dir(self.name)
            log, left = folder / "journal.jsonl", folder / "recover.jsonl"
            if log.is_file():  # the edits of a session that ended without saving wait here until the owner answers
                with left.open("ab") as fh:
                    fh.write(log.read_bytes())
                log.unlink()
            return self.state()

    def state(self) -> Dict[str, Any]:
        with self.lock:
            if self.doc is None:
                return {"open": "", **self.maps()}
            d = self.doc
            return {"open": self.name, "rev": self.rev, "dirty": self.dirty, "width": d.width, "height": d.height, "version": d.version,
                    "items": [d.items_major, d.items_minor], "description": d.descriptions, "towns": d.towns, "waypoints": d.waypoints,
                    "spawns": self.spawns, "houses": self.houses, "pair": self.facts.pair, "otb": self.sprites._find_otb_path() is not None,
                    "notes": self.notes(), "mechs": mechs.read(self), "recover": self._left(), **d.bounds()}

    def new(self, name: str, width: int = 1024, height: int = 1024) -> Dict[str, Any]:
        n = clean_name(name)
        if (self._dir(n) / f"{n}.otbm").exists():
            raise ValueError("Já existe um mapa com esse nome.")
        w, h = max(64, min(65000, int(width))), max(64, min(65000, int(height)))
        return self._begin(n, OtbmDoc(None, w, h, name=n), [], [])

    def _begin(self, name: str, doc: OtbmDoc, spawns: List[Dict[str, Any]], houses: List[Dict[str, Any]]) -> Dict[str, Any]:
        """a new project: on the disk from the start, so the work of a session that ends has a map to come back to"""
        with self.lock:
            self._install(self._free(name), doc, spawns, houses, True)
            self.save()
            return self.state()

    def open(self, name: str, base: bool = False) -> Dict[str, Any]:
        n = clean_name(name)
        if base:
            world = (self.base_dir or Path("/nonexistent")) / "world"
            src = next((p for p in world.glob("*.otbm") if p.stem == name), None)
            if src is None:
                raise ValueError("Mapa da base não encontrado.")
            return self._begin(n, *self._read_set(src))
        path = self._dir(n) / f"{n}.otbm"
        if not path.is_file():
            raise ValueError(f"Mapa {n} não encontrado.")
        return self._install(n, *self._read_set(path), False)

    # what was drawn since the last save, one line an edit, so a closed window or a power cut loses nothing
    def _log(self, body: Dict[str, Any]) -> None:
        folder = self._dir(self.name)
        if self.logged < 0 or not (folder / f"{self.name}.otbm").is_file():
            return
        row = (json.dumps(body, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        self.logged += len(row)
        if self.logged > MAX_JOURNAL:
            self.logged = -1  # a session this big is what the save button and the timed copies are for
            return
        with (folder / "journal.jsonl").open("ab") as fh:
            fh.write(row)

    def _left(self) -> Optional[Dict[str, Any]]:
        p = self._dir(self.name) / "recover.jsonl"
        if not p.is_file():
            return None
        n = sum(1 for line in p.read_bytes().split(b"\n") if line)
        return {"edits": n, "time": int(p.stat().st_mtime)} if n else None

    def recover(self, take: bool) -> Dict[str, Any]:
        """lays the edits of the lost session on the open map again, or throws them away"""
        with self.lock:
            self._need()
            p = self._dir(self.name) / "recover.jsonl"
            done = 0
            if take and p.is_file():
                for line in p.read_bytes().split(b"\n"):
                    try:
                        body = json.loads(line) if line else None
                    except ValueError:
                        break  # the line the power cut stopped in
                    if body:
                        self.apply({**body, "open": self.name})
                        done += 1
                self.rev += 1
            p.unlink(missing_ok=True)
            return {**self.state(), "recovered": done}

    def _free(self, n: str) -> str:
        k, out = 2, n
        while (self._dir(out) / f"{out}.otbm").exists():
            out, k = f"{n}-{k}", k + 1
        return out

    @staticmethod
    def _unpack(filename: str, raw: bytes) -> Tuple[bytes, Dict[str, bytes]]:
        """the map and the XML files of an upload: .otbm, .otgz / .tar.gz or .zip"""
        files: Dict[str, bytes] = {}

        def take(n: str, size: int, read: Callable[[], bytes]) -> None:
            if size > MAX_UPLOAD:
                raise ValueError("Arquivo grande demais dentro do pacote.")
            if n.lower().endswith((".otbm", ".xml")):
                files[os.path.basename(n)] = read()

        if raw[:2] == b"\x1f\x8b":
            try:
                with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
                    for m in tf:
                        if m.isfile():
                            take(m.name, m.size, lambda m=m: tf.extractfile(m).read())  # type: ignore[union-attr]
            except tarfile.ReadError:
                with gzip.open(io.BytesIO(raw)) as fh:
                    one = fh.read(MAX_UPLOAD + 1)
                take("map.otbm", len(one), lambda: one)
        elif raw[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                for zi in zf.infolist():
                    take(zi.filename, zi.file_size, lambda zi=zi: zf.read(zi))
        else:
            files[os.path.basename(filename) or "map.otbm"] = raw
        maps = [n for n in files if n.lower().endswith(".otbm")]
        if not maps:
            raise ValueError("Nenhum mapa .otbm no arquivo.")
        return files[maps[0]], {n: b for n, b in files.items() if n.lower().endswith(".xml")}

    @staticmethod
    def _xmls(xmls: Dict[str, bytes]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        spawns: List[Dict[str, Any]] = []
        houses: List[Dict[str, Any]] = []
        for raw in xmls.values():
            if b"<spawns" in raw[:2000]:
                spawns = read_spawns(raw)
            elif b"<houses" in raw[:2000]:
                houses = read_houses(raw)
        return spawns, houses

    def upload(self, filename: str, raw: bytes, mode: str = "open") -> Dict[str, Any]:
        """mode: open (a new project), xml (spawns or houses of the open map), import (a map to bring into the open one),
        compare (a map to put beside the open one), teach (maps or pictures to learn from), pictureN (a picture read as a grid; N is its tile size in pixels, none finds it)"""
        if mode == "teach":
            return self.teach({"filename": filename}, raw)
        if mode.startswith("picture"):
            return self.read_picture(raw, int(mode[7:] or 0))
        if mode == "xml":
            spawns, houses = self._xmls({filename: raw})
            if not spawns and not houses:
                raise ValueError("O XML não tem spawns nem casas.")
            with self.lock:
                self._need()
                self.spawns, self.houses = spawns or self.spawns, houses or self.houses
                self.dirty = True
                return self.state()
        data, xmls = self._unpack(filename, raw)
        doc = OtbmDoc(data)
        spawns, houses = self._xmls(xmls)
        if mode == "import":
            return self._set_aux(doc, spawns, filename)
        if mode == "compare":
            self._need()
            self.other = (doc, spawns, houses, os.path.basename(filename))
            return {"compare": self.other[3]}
        return self._begin(clean_name(re.sub(r"\.(otbm|otgz|zip|tar\.gz|gz)$", "", os.path.basename(filename), flags=re.I)), doc, spawns, houses)

    def _set_aux(self, doc: OtbmDoc, spawns: List[Dict[str, Any]], label: str) -> Dict[str, Any]:
        box = None
        n = 0
        for (x, y, z), _t in doc.tiles():
            n += 1
            if box is None:
                box = [x, y, z, x, y, z]
            else:
                box = [min(box[0], x), min(box[1], y), min(box[2], z), max(box[3], x), max(box[4], y), max(box[5], z)]
        if box is None:
            raise ValueError("O mapa importado está vazio.")
        self.aux = (doc, spawns, label)
        return {"import": label, "box": box, "tiles": n, "spawns": len(spawns)}

    def import_view(self, most: int = 9000) -> Dict[str, Any]:
        """what the page shows under the mouse before an imported map is placed: the colours of its fullest floor, at most 512 a side,
        and every tile of a small one, counted from its north-west corner"""
        with self.lock:
            if self.aux is None:
                raise ValueError("Escolha antes o mapa a importar.")
            src = self.aux[0]
            rows = list(src.tiles())
            floors = Counter(p[2] for p, _t in rows)
            main = max(floors, key=lambda z: (floors[z], z))
            box = [f(p[i] for p, _t in rows) for f in (min, max) for i in range(3)]
            step = max(1, -(-max(box[3] - box[0] + 1, box[4] - box[1] + 1) // 512))
            w, h = (box[3] - box[0]) // step + 1, (box[4] - box[1]) // step + 1
            pic = bytearray(w * h)
            for (x, y, z), t in rows:
                if z != main or (x - box[0]) % step or (y - box[1]) % step:
                    continue
                c = 0
                for it in t[2]:
                    c = self.facts.get(item_id(it)).get("c") or c
                pic[(y - box[1]) // step * w + (x - box[0]) // step] = c or (1 if t[2] else 0)
            return {"box": box, "main": main, "count": len(rows), "w": w, "h": h, "data": base64.b64encode(bytes(pic)).decode("ascii"),
                    "tiles": [[p[0] - box[0], p[1] - box[1], p[2] - box[2], t[0], t[2]] for p, t in rows] if len(rows) <= most else None}

    def import_from(self, name: str) -> Dict[str, Any]:
        n = clean_name(name)
        return self._set_aux(*(lambda r: (r[0], r[1], n))(self._read_set(self._dir(n) / f"{n}.otbm")))

    def _need(self) -> OtbmDoc:
        if self.doc is None:
            raise ValueError("Abra ou crie um mapa primeiro.")
        return self.doc

    def save(self, label: str = "") -> Dict[str, Any]:
        with self.lock:
            d = self._need()
            folder = self._dir(self.name)
            folder.mkdir(parents=True, exist_ok=True)
            main = folder / f"{self.name}.otbm"
            if main.is_file():
                self._backup(self.name, label or "salvar")
            if not d.spawnfile or not d.housefile:
                d.spawnfile, d.housefile = d.spawnfile or f"{self.name}-spawn.xml", d.housefile or f"{self.name}-house.xml"
                d.meta_dirty = True
            sizes: Counter = Counter()
            if self.houses:
                for _p, t in d.tiles():
                    if t[1]:
                        sizes[t[1]] += 1
            raw = d.to_bytes()
            fresh = OtbmDoc(raw)
            _atomic(main, raw)
            _atomic(folder / os.path.basename(d.spawnfile), write_spawns(self.spawns))
            _atomic(folder / os.path.basename(d.housefile), write_houses(self.houses, sizes))
            keep = [b for b in self.bulk if len(b["before"]) < 200000]
            self.doc, self.dirty, self.bulk = fresh, False, keep
            (folder / "journal.jsonl").unlink(missing_ok=True)
            self.logged = 0
            return {"ok": True, "name": self.name, "size": len(raw), "path": str(main), "backups": self.backups(self.name)}

    def _backup(self, name: str, label: str) -> Path:
        folder = self._dir(name)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        same = [b["n"] for b in self.backups(name) if b["when"] == stamp]  # saves of one second never share a folder
        dst = folder / "backups" / f"{stamp}-{max(same, default=-1) + 1:03d}-{re.sub(r'[^A-Za-z0-9_]+', '_', label)[:30]}"
        dst.mkdir(parents=True)
        for p in folder.iterdir():
            if p.is_file() and p.suffix in (".otbm", ".xml", ".json"):
                shutil.copy2(p, dst / p.name)
        for old in self.backups(name)[KEEP_BACKUPS:]:
            shutil.rmtree(ensure_under(folder / "backups" / old["id"], folder / "backups"))
        return dst

    def backups(self, name: str) -> List[Dict[str, Any]]:
        folder = self._dir(name) / "backups"
        out = []
        for p in folder.iterdir() if folder.is_dir() else []:
            m = re.fullmatch(r"(\d{8}-\d{6})-(?:(\d{3})-)?(\w*)", p.name)  # older backups have no number
            if m and p.is_dir():
                out.append({"id": p.name, "when": m.group(1), "n": int(m.group(2) or 0), "label": m.group(3), "size": sum(f.stat().st_size for f in p.iterdir())})
        return sorted(out, key=lambda b: (b["when"], b["n"], b["id"]), reverse=True)

    def restore(self, name: str, backup: str) -> Dict[str, Any]:
        n = clean_name(name)
        if backup not in {b["id"] for b in self.backups(n)}:
            raise ValueError("Backup não encontrado.")
        folder = self._dir(n)
        src = ensure_under(folder / "backups" / backup, folder / "backups")
        doc = self._read_set(src / f"{n}.otbm")
        held = {p.name: p.read_bytes() for p in src.iterdir() if p.is_file()}  # the next lines may drop the oldest backup, this one
        with self.lock:
            lost = folder / "recover.jsonl"  # edits of a lost session nobody answered yet: they go aside with the version they fit
            rows = lost.read_bytes() if lost.is_file() else b""
            if n == self.name and self.dirty:
                self.save("antes_de_restaurar")  # the open map has edits that are in no file: the backup below takes them
            aside = self._backup(n, "antes_de_restaurar")
            if rows:
                _atomic(aside / "recover.jsonl", rows)
            for left in ("journal.jsonl", "recover.jsonl"):
                (folder / left).unlink(missing_ok=True)
            for file, raw in held.items():
                _atomic(folder / file, raw)
            return self._install(n, *doc, False)

    def download(self) -> Tuple[bytes, str]:
        with self.lock:
            d = self._need()
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(f"{self.name}.otbm", d.to_bytes())
                zf.writestr(os.path.basename(d.spawnfile) or f"{self.name}-spawn.xml", write_spawns(self.spawns))
                zf.writestr(os.path.basename(d.housefile) or f"{self.name}-house.xml", write_houses(self.houses))
            return buf.getvalue(), f"{self.name}.zip"

    # ------------------------------------------------------------ side data
    def _side(self, path: Path, default: Any) -> Any:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default

    def notes(self) -> List[Dict[str, Any]]:
        return self._side(self._dir(self.name) / "notes.json", []) if self.name else []

    def set_notes(self, notes: Any) -> Dict[str, Any]:
        self._need()
        if not isinstance(notes, list) or len(notes) > 5000:
            raise ValueError("Notas inválidas.")
        folder = self._dir(self.name)
        folder.mkdir(parents=True, exist_ok=True)
        _atomic(folder / "notes.json", json.dumps(notes, ensure_ascii=False, indent=1).encode("utf-8"))
        return {"ok": True}

    def library(self) -> Dict[str, Any]:
        return self._side(self.root / "_library.json", {})

    def set_library(self, lib: Any) -> Dict[str, Any]:
        if not isinstance(lib, dict):
            raise ValueError("Biblioteca inválida.")
        self.root.mkdir(parents=True, exist_ok=True)
        _atomic(self.root / "_library.json", json.dumps(lib, ensure_ascii=False).encode("utf-8"))
        return {"ok": True}

    def catalog(self) -> Dict[str, Any]:
        if self._catalog is None:
            self._catalog = cat.build_catalog(self.repo)
        return {**self._catalog, "library": self.library()}

    def effects(self) -> List[List[Any]]:
        """[id, name, element] of our magic effects that this client pair draws"""
        n = len(self.sprites._dat.effects) if self.facts.pair else 0
        src = self.repo / "server" / "data" / "spells" / "spell_fx_elements.csv"
        if not n or not src.is_file():
            return []
        with src.open(encoding="utf-8", newline="") as fh:
            return [[int(r["id"]), r["name"], r["element"]] for r in csv.DictReader(fh) if r["id"].isdigit() and 0 < int(r["id"]) <= n]

    def export_text(self, name: str, text: str) -> Dict[str, Any]:
        """a snippet for the server (a boss profile, a hunt band), written beside the map in out/, never into server/data"""
        if not re.fullmatch(r"[a-z0-9_]{1,60}\.(lua|txt|json)", name) or len(text) > 400_000:
            raise ValueError("Nome de arquivo inválido.")
        with self.lock:
            self._need()
            folder = ensure_under(self.root / self.name, self.root)
            folder.mkdir(parents=True, exist_ok=True)
            target = ensure_under(folder / name, self.root)
            target.write_text(text, encoding="utf-8")
        return {"file": str(target)}

    # ------------------------------------------------------------ tiles
    def chunks(self, wanted: List[List[int]]) -> Dict[str, Any]:
        if len(wanted) > 1200:
            raise ValueError("Pedaços demais de uma vez.")
        with self.lock:
            d = self._need()
            return {"rev": self.rev, "chunks": [[cx, cy, z, d.chunk(int(cx), int(cy), int(z))] for cx, cy, z in wanted]}

    def minimap(self, ax: int, ay: int, z: int) -> bytes:
        """the colours of one 256 x 256 area, a byte a tile (0 = nothing there)"""
        out = bytearray(65536)
        with self.lock:
            d = self._need()
            pos = set(d._area((ax, ay, z)))
            pos |= {p for p in d.edits if p[0] >> 8 == ax and p[1] >> 8 == ay and p[2] == z}
            for p in pos:
                t = d.get(p)
                if not t:
                    continue
                c = 0
                for it in t[2]:
                    c = self.facts.get(item_id(it)).get("c") or c
                out[(p[1] & 255) * 256 + (p[0] & 255)] = c or (1 if t[2] else 0)
        return bytes(out)

    def apply(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """tiles: [[x, y, z, flags, house, items] | [x, y, z]]; spawns, houses, towns, waypoints replace the whole list when present.
        A tile or a list that cannot be written stays out and is named in `bad`: one wrong value never holds the rest back"""
        checked: List[Tuple[Pos, Optional[Tile]]] = []
        bad: List[Dict[str, Any]] = []
        for r in body.get("tiles") or []:
            pos = (int(r[0]), int(r[1]), int(r[2]))
            try:
                checked.append((pos, check_tile(r[3:6]) if len(r) > 3 else None))
            except OtbmError as exc:
                bad.append({"at": list(pos), "why": str(exc)})
        with self.lock:
            d = self._need()
            if body.get("open") not in (None, self.name):
                raise ValueError("Outro mapa foi aberto; recarregue o editor.")
            for pos, tile in checked:
                d.set(pos, tile)
            taken: Dict[str, Any] = {"tiles": [[*p, *(t or [])] for p, t in checked]}
            for side in ("spawns", "houses", "towns", "waypoints"):
                if side not in body:
                    continue
                on = self if side in ("spawns", "houses") else d
                old = getattr(on, side)
                setattr(on, side, body[side])
                try:
                    if on is d:
                        getattr(d, f"_{side}_bytes")()
                        setattr(d, side + "_dirty", True)
                    else:
                        (write_spawns if side == "spawns" else write_houses)(body[side])
                except (ValueError, TypeError, LookupError, AttributeError, struct.error) as exc:
                    setattr(on, side, old)
                    bad.append({"side": side, "why": str(exc)})
                    continue
                taken[side] = body[side]
            self.dirty = True
            self._log(taken)
            return {"ok": True, "tiles": len(checked), "bad": bad}

    def _bulk(self, label: str, after: Dict[Pos, Optional[Tile]], spawns: Optional[List[Dict[str, Any]]] = None,
              houses: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        d = self._need()
        before = {p: d.get(p) for p in after}
        entry = {"id": f"b{int(time.time() * 1000)}{len(self.bulk)}", "label": label, "before": before}
        if spawns is not None:
            entry["spawns"] = self.spawns
            self.spawns = spawns
        if houses is not None:
            entry["houses"] = self.houses
            self.houses = houses
        for p, t in after.items():
            d.set(p, t)
        self.bulk.append(entry)
        self._log_map(after, spawns, houses)
        self.dirty = True
        self.rev += 1
        out = {"op": entry["id"], "label": label, "tiles": len(after)}
        if spawns is not None:
            out["spawns"] = self.spawns
        if houses is not None:
            out["houses"] = self.houses
        return out

    def undo_bulk(self, op: str) -> Dict[str, Any]:
        """takes back one whole-map operation; asked again it puts it back"""
        with self.lock:
            d = self._need()
            entry = next((b for b in self.bulk if b["id"] == op), None)
            if entry is None:
                raise ValueError("Essa operação não pode mais ser desfeita; use um ponto de restauração.")
            now = {p: d.get(p) for p in entry["before"]}
            for p, t in entry["before"].items():
                d.set(p, t)
            entry["before"] = now
            out: Dict[str, Any] = {"ok": True, "op": op}
            if "spawns" in entry:
                entry["spawns"], self.spawns = self.spawns, entry["spawns"]
                out["spawns"] = self.spawns
            if "houses" in entry:
                entry["houses"], self.houses = self.houses, entry["houses"]
                out["houses"] = self.houses
            self._log_map({p: d.get(p) for p in now}, out.get("spawns"), out.get("houses"))
            self.dirty = True
            self.rev += 1
            return out

    def _log_map(self, after: Dict[Pos, Optional[Tile]], spawns: Optional[List[Dict[str, Any]]],
                 houses: Optional[List[Dict[str, Any]]] = None) -> None:
        self._log({"tiles": [[*p, *(t or [])] for p, t in after.items()], **({} if spawns is None else {"spawns": spawns}),
                   **({} if houses is None else {"houses": houses})})

    # ------------------------------------------------------------ jobs over the whole map
    def job(self, kind: str, body: Dict[str, Any]) -> Dict[str, Any]:
        work = {"search": self._search, "diagnose": self._diagnose, "clean": self._clean, "replace": self._replace, "import": self._import,
                "learn": self._learn, "looks": self._looks, "alike": self._alike, "client-map": self._client_map, "world": self._world, "send": self._send,
                "house": self._house, "house-top": self._house_top,
                **{k: partial(f, self) for k, f in (("compare", aids.compare), ("compare-take", aids.take), ("path", aids.path), ("free-ids", aids.free_ids))}}.get(kind)
        if work is None:
            raise ValueError("Tarefa desconhecida.")
        if kind not in ("world", "looks", "alike"):
            self._need()

        def run(rec: Any) -> None:
            def tick(a: int, b: int) -> None:
                rec.progress = int(98 * a / max(1, b))
                if rec.cancel_requested:
                    raise RuntimeError("Cancelado.")
            if kind == "world":
                rec.result = self._world(body, tick, rec)
            elif kind in ("search", "diagnose", "learn", "looks", "send", "house-top", "compare", "path", "free-ids", "alike", "client-map"):  # only reads: the map stays usable meanwhile
                rec.result = work(body, tick)
            else:
                with self.lock:
                    rec.result = work(body, tick)

        return self.jobs.start("editor_" + kind, "Editor: " + kind, run)

    def _send(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        from . import send_map
        return send_map.send(self, q, tick)

    def _search(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        d, kind, text = self._need(), str(q.get("what") or "item"), str(q.get("text") or "").strip().lower()
        z_only, limit, inside_only = q.get("z"), max(1, min(5000, int(q.get("limit") or 500))), bool(q.get("containers"))
        ids: Set[int] = set()
        ranges: List[Tuple[int, int]] = []
        for part in re.split(r"[,; ]+", text) if re.fullmatch(r"[\d,; \-]+", text) else []:
            m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
            if m:
                ranges.append((int(m.group(1)), int(m.group(2) or m.group(1))))
        hits: List[Dict[str, Any]] = []
        total = 0

        def add(pos: Pos, label: str, it: Any = None, inside: bool = False) -> None:
            nonlocal total
            total += 1
            if len(hits) < limit:
                hits.append({"pos": list(pos), "text": label[:200], "id": item_id(it) if it is not None else 0, "in": inside})

        def num(v: int) -> bool:
            return not ranges and not text or any(a <= v <= b for a, b in ranges)

        if kind == "creature":
            for s in self.spawns:
                for m in s["m"]:
                    if text in m[0].lower() and (z_only is None or s["z"] == z_only):
                        add((s["x"] + m[1], s["y"] + m[2], s["z"]), f"{m[0]} · {m[3]} s")
            return {"hits": hits, "total": total}
        if kind == "item" and not ranges:
            if not text:
                raise ValueError("Escreva o nome ou o id do item.")
            ids = {i for i, r in self.items.items.items() if text in (r.get("name") or "").lower()}
        lockers = set(cat.PIECES["lockers"])
        for pos, t in d.tiles(tick):
            if z_only is not None and pos[2] != z_only:
                continue
            for it, inside in item_ids(t[2]):
                if inside_only and not inside:
                    continue
                e = it if isinstance(it, dict) else {}
                sid = item_id(it)
                name = self.items.name_of(sid) or f"item {sid}"
                if kind == "item":
                    if sid in ids or any(a <= sid <= b for a, b in ranges):
                        add(pos, name, it, inside)
                elif kind == "aid" and e.get("a") and num(e["a"]):
                    add(pos, f"AID {e['a']} · {name}", it, inside)
                elif kind == "uid" and e.get("u") and num(e["u"]):
                    add(pos, f"UID {e['u']} · {name}", it, inside)
                elif kind == "text" and (e.get("t") or e.get("s")) and text in (e.get("t", "") + " " + e.get("s", "")).lower():
                    add(pos, f"{name}: {e.get('t') or e.get('s')}", it, inside)
                elif kind == "teleport" and e.get("to"):
                    add(pos, f"{name} → {', '.join(map(str, e['to']))}", it, inside)
                elif kind == "depot" and (e.get("dp") or sid in lockers):
                    add(pos, f"{name} · depot {e.get('dp', 0)}", it, inside)
        return {"hits": hits, "total": total}

    def _walk_info(self, items: List[Any]) -> Tuple[bool, bool]:
        """(a player can stand there, it may lead to another floor)"""
        ground = blocked = change = False
        for it in items:
            f = self.facts.get(item_id(it))
            ground = ground or f["o"] == 0
            blocked = blocked or bool(f.get("b"))
            change = change or bool(f.get("fc")) or item_id(it) in (cat.PIECES["ladder"], cat.PIECES["hole"])
        return ground and not blocked, change

    def _reach(self, tick: Callable[[int, int], None], first: Optional[List[Pos]] = None) -> Tuple[Set[Pos], Set[Pos]]:
        """(every tile a player can stand on, the ones reached from `first`, else from the towns, waypoints and teleports); doors count as open"""
        d = self._need()
        walk, change, ways, _doors = aids.graph(self, tick)
        start: List[Pos] = list(first) if first else [tuple(t["pos"]) for t in d.towns + d.waypoints]  # type: ignore[misc]
        if not first:  # every teleport is a place to start from; from `first`, only the ones that can be walked to
            start += [to for l in ways.values() for to in l]
        seen: Set[Pos] = set()
        todo = [p for p in start if p in walk]
        seen.update(todo)
        while todo:
            x, y, z = todo.pop()
            near = [(x + i, y + j, z) for i in (-1, 0, 1) for j in (-1, 0, 1)] + ways.get((x, y, z), [])
            for p in list(near):
                if p in change:
                    near += [(p[0] + i, p[1] + j, z + k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 1)]
            for p in near:
                if p in walk and p not in seen:
                    seen.add(p)
                    todo.append(p)
        return walk, seen

    def _diagnose(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        d = self._need()
        floors: Counter = Counter()
        ids: Counter = Counter()
        zones: Counter = Counter()
        n = no_ground = 0
        special: Counter = Counter()
        box = [65535, 65535, 0, 0]
        most: Tuple[int, Optional[Pos]] = (0, None)
        issues: Dict[str, List[Any]] = defaultdict(list)
        counts: Counter = Counter()
        uids: Dict[int, Pos] = {}
        tele: List[Tuple[Pos, List[int]]] = []
        house_tiles: Counter = Counter()

        def issue(code: str, pos: Pos, text: str) -> None:
            counts[code] += 1
            if len(issues[code]) < 200:
                issues[code].append({"pos": list(pos), "text": text})

        for pos, t in d.tiles(tick):
            n += 1
            floors[pos[2]] += 1
            box = [min(box[0], pos[0]), min(box[1], pos[1]), max(box[2], pos[0]), max(box[3], pos[1])]
            for bit, key in ((FLAG_PZ, "pz"), (FLAG_NOPVP, "nopvp"), (FLAG_PVP, "pvp"), (FLAG_NOLOGOUT, "nologout")):
                zones[key] += bool(t[0] & bit)
            if t[1]:
                house_tiles[t[1]] += 1
            if len(t[2]) > most[0]:
                most = (len(t[2]), pos)
            ground = False
            last = None
            for it, inside in item_ids(t[2]):
                sid = item_id(it)
                ids[sid] += 1
                f = self.facts.get(sid)
                if not inside:
                    ground = ground or f["o"] == 0
                    if it == last and f["o"] != 5:
                        issue("dup", pos, f"{f['n'] or sid} repetido")
                    last = it
                if f.get("unk"):
                    issue("unknown", pos, f"id {sid} " + ("que o servidor não conhece" if f["unk"] == 1 else "sem visual no cliente"))
                if CORPSE.search(f["n"]):
                    issue("corpse", pos, f["n"])
                special["container"] += bool(f.get("ct"))
                special["door"] += "door" in f["n"]
                if isinstance(it, dict):
                    special["text"] += bool(it.get("t") or it.get("s"))
                    special["aid"] += bool(it.get("a"))
                    special["depot"] += bool(it.get("dp"))
                    if it.get("u"):
                        special["uid"] += 1
                        if it["u"] in uids:
                            issue("uid", pos, f"UID {it['u']} também em {', '.join(map(str, uids[it['u']]))}")
                        uids[it["u"]] = pos
                    if it.get("to"):
                        special["teleport"] += 1
                        tele.append((pos, it["to"]))
            if not ground and t[2]:
                no_ground += 1
                issue("noground", pos, "itens sem chão")
        for pos, to in tele:
            if not any(to):
                issue("tele", pos, "teleporte sem destino")
                continue
            dst = d.get(tuple(to))  # type: ignore[arg-type]
            if dst is None or not self._walk_info(dst[2])[0]:
                issue("tele", pos, f"teleporte para {', '.join(map(str, to))}, onde não se anda")
        monsters = npcs = 0
        for s in self.spawns:
            for m in s["m"]:
                p = (s["x"] + m[1], s["y"] + m[2], s["z"])
                npcs += bool(m[4])
                monsters += not m[4]
                t = d.get(p)
                if t is None:
                    issue("spawn", p, f"{m[0]} fora do mapa")
                elif not m[4] and t[0] & FLAG_PZ:
                    issue("spawnpz", p, f"{m[0]} em zona de proteção")
                elif not self._walk_info(t[2])[0]:
                    issue("spawnstuck", p, f"{m[0]} em tile bloqueado")
        known = {h["id"] for h in self.houses}
        for hid, c in house_tiles.items():
            if hid not in known:
                issue("house", (0, 0, 7), f"casa {hid} tem {c} tiles e nenhum registro")
        for h in self.houses:
            if not house_tiles.get(h["id"]):
                issue("house", tuple(h["entry"]), f"{h['name']} sem tiles")  # type: ignore[arg-type]
        for tw in d.towns:
            t = d.get(tuple(tw["pos"]))  # type: ignore[arg-type]
            if t is None or not self._walk_info(t[2])[0]:
                issue("town", tuple(tw["pos"]), f"templo de {tw['name']} onde não se anda")  # type: ignore[arg-type]
        aids.faults(self, issue, tick)
        unreached = None
        if q.get("reach") and (d.towns or d.waypoints):
            walk, seen = self._reach(tick)
            lost = walk - seen
            unreached = len(lost)
            for p in sorted(lost)[:200]:
                issues["reach"].append({"pos": list(p), "text": "ninguém chega aqui"})
            if lost:
                counts["reach"] = len(lost)
        weight = {"unknown": 3, "tele": 3, "town": 3, "spawn": 2, "spawnstuck": 2, "uid": 2, "house": 2, "noground": 1, "dup": 1, "spawnpz": 1,
                  "corpse": 0.2, "reach": 0.05, **aids.WEIGHT}
        score = max(0, round(100 - sum(min(20.0, 1000.0 * weight[c] * k / max(1000, n)) for c, k in counts.items())))
        grounds = [[i, c] for i, c in ids.most_common() if self.facts.get(i)["o"] == 0][:12]
        loot = [[i, c] for i, c in ids.most_common() if self.facts.get(i).get("pk")][:12]
        return {"score": score, "tiles": n, "items": sum(ids.values()), "kinds": len(ids), "floors": dict(sorted(floors.items())),
                "box": box if n else None, "zones": dict(zones), "special": dict(special), "noground": no_ground, "most": [most[0], most[1]],
                "monsters": monsters, "npcs": npcs, "spawns": len(self.spawns), "houses": len(self.houses), "towns": d.towns,
                "waypoints": d.waypoints, "grounds": grounds, "loot": loot, "unreached": unreached,
                "names": {str(i): self.items.name_of(i) for i, _c in grounds + loot},
                "issues": {k: {"n": counts[k], "rows": v} for k, v in issues.items()}}

    def _clean(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        """what: corpse, dup, unknown, noground, reach, spawn (off the map, stuck, in a protection zone), group (nearby spawns)"""
        d, what = self._need(), str(q.get("what") or "")
        after: Dict[Pos, Optional[Tile]] = {}
        removed = 0
        if what in ("corpse", "dup", "unknown", "noground"):
            for pos, t in d.tiles(tick):
                keep: List[Any] = []
                for it in t[2]:
                    f = self.facts.get(item_id(it))
                    drop = (what == "corpse" and CORPSE.search(f["n"]) and not isinstance(it, dict)) or (what == "unknown" and f.get("unk")) or (
                        what == "dup" and keep and keep[-1] == it and f["o"] != 5)
                    if not drop:
                        keep.append(it)
                if what == "noground" and t[2] and not any(self.facts.get(item_id(i))["o"] == 0 for i in t[2]):
                    keep = []
                if len(keep) != len(t[2]):
                    removed += len(t[2]) - len(keep)
                    after[pos] = [t[0], t[1], keep]
            return {**self._bulk("limpar " + what, after), "removed": removed}
        if what == "reach":
            if not (d.towns or d.waypoints):
                raise ValueError("Sem templo nem waypoint não dá para saber o que é alcançável.")
            walk, seen = self._reach(tick)
            # what a player still sees from where they can stand stays (8 tiles across, 6 up and down): a hole there would be black
            near = {(x // 10, y // 8, z) for x, y, z in seen}
            for p in walk - seen:
                cx, cy = p[0] // 10, p[1] // 8
                if not any((cx + a, cy + b, p[2]) in near for a in (-1, 0, 1) for b in (-1, 0, 1)):
                    after[p] = None
            return {**self._bulk("limpar ilhas sem acesso", after), "removed": len(after), "kept": len(walk - seen) - len(after)}
        if what == "spawn":
            out = []
            for s in self.spawns:
                ms = []
                for m in s["m"]:
                    t = d.get((s["x"] + m[1], s["y"] + m[2], s["z"]))
                    if t is None or not self._walk_info(t[2])[0] or (not m[4] and t[0] & FLAG_PZ):
                        removed += 1
                    else:
                        ms.append(m)
                if ms:
                    out.append({**s, "m": ms})
            return {**self._bulk("limpar spawns", {}, out), "removed": removed}
        if what == "group":
            return self._group(int(q.get("radius") or 5))
        raise ValueError("Limpeza desconhecida.")

    def _group(self, radius: int) -> Dict[str, Any]:
        """creatures keep their place and time; spawns whose creatures all fit in one square of `radius` become one, never two with
        different marks of the install tools"""
        r = max(1, min(12, radius))
        cells: Dict[Tuple[int, int, int, str], List[Tuple[int, int, List[Any]]]] = defaultdict(list)
        for s in self.spawns:
            for m in s["m"]:
                x, y = s["x"] + m[1], s["y"] + m[2]
                cells[(x // (2 * r + 1), y // (2 * r + 1), s["z"], json.dumps(s.get("a") or {}, sort_keys=True))].append((x, y, m))
        out = []
        for (cx, cy, z, marks), rows in sorted(cells.items(), key=lambda kv: (kv[0][2], kv[0][1], kv[0][0], kv[0][3])):
            x0, x1 = min(a[0] for a in rows), max(a[0] for a in rows)
            y0, y1 = min(a[1] for a in rows), max(a[1] for a in rows)
            mx, my = (x0 + x1) // 2, (y0 + y1) // 2
            out.append({"x": mx, "y": my, "z": z, "r": max(1, x1 - mx, y1 - my), "m": [[m[0], x - mx, y - my, *m[3:]] for x, y, m in rows], **({"a": json.loads(marks)} if marks != "{}" else {})})
        if len(out) > len(self.spawns):
            out = self.spawns
        n = len(self.spawns)
        return {**self._bulk("agrupar spawns", {}, out), "removed": n - len(out)}

    def _replace(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        src = {int(i) for i in q.get("from") or []}
        dst = int(q["to"]) if q.get("to") else None
        if not src:
            raise ValueError("Diga o que trocar.")
        z_only = q.get("z")
        after: Dict[Pos, Optional[Tile]] = {}
        n = 0
        for pos, t in self._need().tiles(tick):
            if z_only is not None and pos[2] != z_only:
                continue
            if not any(item_id(i) in src for i in t[2]):
                continue
            keep: List[Any] = []
            for it in t[2]:
                if item_id(it) not in src:
                    keep.append(it)
                    continue
                n += 1
                if dst:
                    keep.append({**it, "i": dst} if isinstance(it, dict) else dst)
            after[pos] = [t[0], t[1], keep]
        return {**self._bulk("trocar itens", after), "replaced": n}

    def _house(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        """takes one house out of the list and its number off every tile of the map, seen by the page or not"""
        hid = int(q.get("id") or 0)
        if not hid:
            raise ValueError("Escolha a casa.")
        after: Dict[Pos, Optional[Tile]] = {p: [t[0], 0, t[2]] for p, t in self._need().tiles(tick) if t[1] == hid}
        return self._bulk("excluir casa", after, houses=[h for h in self.houses if h["id"] != hid])

    def _house_top(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        """the highest house number a tile holds, with a house in the list or not"""
        return {"top": max((t[1] for _, t in self._need().tiles(tick)), default=0)}

    def _import(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        """at: where the imported map's north-west corner goes; mode: replace, empty (only free tiles), add (things on top)"""
        if self.aux is None:
            raise ValueError("Escolha antes o mapa a importar.")
        src, spawns, label = self.aux
        d, mode = self._need(), str(q.get("mode") or "empty")
        box = [int(v) for v in q["box"]]
        dx, dy, dz = (int(a) - b for a, b in zip(q["at"], box[:3]))
        after: Dict[Pos, Optional[Tile]] = {}
        placed: Set[Pos] = set()
        for (x, y, z), t in src.tiles(tick):
            p = (x + dx, y + dy, z + dz)
            if not (0 <= p[0] < d.width and 0 <= p[1] < d.height and 0 <= p[2] <= 15):
                raise ValueError(f"O mapa importado sai do mapa em {p[0]}, {p[1]}, {p[2]}.")
            old = d.get(p)
            items = [{**i, "to": [i["to"][0] + dx, i["to"][1] + dy, i["to"][2] + dz]} if isinstance(i, dict) and i.get("to") and any(i["to"]) else i
                     for i in t[2]]
            if old is None or mode == "replace":
                after[p] = [t[0], 0, items]
            elif mode == "add":
                have = [item_id(i) for i in old[2]]
                after[p] = [old[0] | t[0], old[1], old[2] + [i for i in items if self.facts.get(item_id(i))["o"] != 0 and item_id(i) not in have]]
            else:
                continue
            placed.add(p)
        moved = [{**s, "x": s["x"] + dx, "y": s["y"] + dy, "z": s["z"] + dz} for s in spawns]
        moved = [s for s in moved if (s["x"], s["y"], s["z"]) in placed]
        out = self._bulk(f"importar {label}", after, self.spawns + moved)
        self.aux = None
        return {**out, "spawn_count": len(moved)}

    def _learn(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        """ground families with their 12 edges, walls and loose groups read off the map by votes; a proposal, saved only by the user"""
        d = self._need()
        cat_ = self.catalog()
        known = {i for g in cat_["grounds"].values() for i, _w in g["items"]}
        known_wall = {i for w in cat_["walls"].values() for k in ("horizontal", "vertical", "corner", "pole") for i, _w in w[k]}
        box = q.get("box")
        cap = 500000
        grid: Dict[Pos, Tuple[int, List[int]]] = {}
        gcount: Counter = Counter()
        for pos, t in d.tiles(tick):
            if box and not (box[0] <= pos[0] <= box[2] and box[1] <= pos[1] <= box[3] and pos[2] == box[4]):
                continue
            g = 0
            rest = []
            for it in t[2]:
                i = item_id(it)
                if self.facts.get(i)["o"] == 0:
                    g = i
                else:
                    rest.append(i)
            grid[pos] = (g, rest)
            gcount[g] += 1
            if len(grid) >= cap:
                break
        # grounds that lie next to each other and share a name are variants of one floor
        family: Dict[int, int] = {}

        def root(i: int) -> int:
            while family.get(i, i) != i:
                i = family[i]
            return i

        for (x, y, z), (g, _r) in grid.items():
            for nb in ((x + 1, y, z), (x, y + 1, z)):
                h = grid.get(nb, (0, []))[0]
                if g and h and g != h and self.items.name_of(g) and self.items.name_of(g) == self.items.name_of(h) and abs(g - h) <= 40:
                    a, b = root(g), root(h)
                    if a != b:
                        family[max(a, b)] = min(a, b)
        votes: Dict[int, Dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
        side = (("n", 0, -1), ("e", 1, 0), ("s", 0, 1), ("w", -1, 0), ("nw", -1, -1), ("ne", 1, -1), ("sw", -1, 1), ("se", 1, 1))
        walls: Dict[int, Counter] = defaultdict(Counter)
        for (x, y, z), (g, rest) in grid.items():
            near = {k: root(grid.get((x + a, y + b, z), (0, []))[0]) for k, a, b in side}
            me = root(g)
            edges = [i for i in rest if self.facts.get(i)["o"] == 1]
            for other in {v for v in near.values() if v and v != me} if edges else ():
                on = {k for k, v in near.items() if v == other}
                card = on & {"n", "e", "s", "w"}
                slot = {frozenset("nw"): "dnw", frozenset("ne"): "dne", frozenset("se"): "dse", frozenset("sw"): "dsw"}.get(frozenset(card))
                if len(card) == 1:
                    slot = next(iter(card))
                elif not card and len(on) == 1:
                    slot = "c" + next(iter(on))
                if slot and len(edges) == 1:
                    votes[other][slot][edges[0]] += 1
            for i in rest:
                if self.facts.get(i)["o"] == 2 and self.facts.get(i).get("b") and "wall" in (self.items.name_of(i) or ""):
                    same = {k for k, a, b in side[:4] if any("wall" in (self.items.name_of(j) or "") for j in grid.get((x + a, y + b, z), (0, []))[1])}
                    kind = "horizontal" if same and same <= {"e", "w"} else "vertical" if same and same <= {"n", "s"} else (
                        "corner" if {"n", "w"} <= same else "pole" if not same or same == {"e", "s"} else "")
                    if kind:
                        walls[i][kind] += 1
        grounds = []
        groups: Dict[int, List[int]] = defaultdict(list)
        for g, c in gcount.items():
            if g and c >= 8:
                groups[root(g)].append(g)
        for r, ids_ in groups.items():
            row: Dict[str, Any] = {"name": f"{self.items.name_of(r) or 'chão'} {r}", "items": [[i, gcount[i]] for i in ids_],
                                   "tiles": sum(gcount[i] for i in ids_), "known": all(i in known for i in ids_), "border": [], "score": 0}
            if r in votes:
                share = []
                for slot in cat.SLOTS:
                    v = votes[r].get(slot)
                    top = v.most_common(1)[0] if v else (0, 0)
                    row["border"].append(top[0])
                    share.append(top[1] / sum(v.values()) if v else 0.0)
                row["score"] = round(100 * sum(share) / 12)
            grounds.append(row)
        by_name: Dict[str, Dict[str, Any]] = {}
        for i, v in walls.items():
            kind, top = v.most_common(1)[0]
            if sum(v.values()) < 4:
                continue
            w = by_name.setdefault(self.items.name_of(i) or str(i), {"horizontal": [], "vertical": [], "corner": [], "pole": [], "votes": 0, "all": 0})
            w[kind].append([i, top])
            w["votes"] += top
            w["all"] += sum(v.values())
        found = [{"name": k, "score": round(100 * w["votes"] / w["all"] * sum(bool(w[s]) for s in ("horizontal", "vertical", "corner", "pole")) / 4),
                  "known": all(i in known_wall for s in ("horizontal", "vertical", "corner", "pole") for i, _c in w[s]),
                  **{s: w[s] for s in ("horizontal", "vertical", "corner", "pole")}} for k, w in by_name.items() if w["horizontal"] and w["vertical"]]
        things: Dict[str, Counter] = defaultdict(Counter)
        for _p, (_g, rest) in grid.items():
            for i in rest:
                f = self.facts.get(i)
                if f["o"] in (2, 5) and f["n"] and not f.get("pk") and "wall" not in f["n"] and "door" not in f["n"]:
                    things[f["n"]][i] += 1
        doodads = [{"name": k, "items": [[i, c] for i, c in v.most_common(24)], "tiles": sum(v.values()),
                    "score": 100 if sum(v.values()) >= 20 else 5 * sum(v.values())} for k, v in things.items() if sum(v.values()) >= 4]
        key = lambda r: (-r["score"], r["name"])  # noqa: E731
        return {"tiles": len(grid), "grounds": sorted(grounds, key=key)[:300], "walls": sorted(found, key=key)[:100],
                "doodads": sorted(doodads, key=key)[:400]}

    def _looks(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        """every item of the pair put together by how it looks (core/look_groups.py)"""
        from . import look_groups
        strict = str(q.get("strict") or "parecido")
        if strict not in look_groups.STRICT:
            raise ValueError("Escolha igual, parecido ou solto.")
        looks = self._measured(tick)
        lib, cat_ = self.library(), self.catalog()
        known: Set[int] = set()

        def note(v: Any) -> None:  # an id, or [id, chance] rows
            if isinstance(v, int):
                known.add(v)
            elif isinstance(v, list):
                for r in v:
                    note(r[0] if isinstance(r, list) and r else r)
        for src in (cat_, lib):
            for g in [*(src.get("grounds") or {}).values(), *(src.get("doodads") or {}).values()]:
                note(g.get("items"))
            for b in (src.get("borders") or {}).values():
                note(b)
            for w in (src.get("walls") or {}).values():
                for k in ("horizontal", "vertical", "corner", "pole"):
                    note(w.get(k))
        return look_groups.report(looks, self.items.name_of, known.__contains__, strict, lambda a, b: tick(9 * b + a, 10 * b))

    def _measured(self, tick: Callable[[int, int], None]) -> Any:
        """the numbers of every picture of the pair, kept for the next time"""
        if not self.facts.pair:
            raise ValueError("Falta o par de sprites: escolha a pasta dele em Ajustes.")
        from . import look_groups
        spr, ds, items = self.sprites._spr, self.sprites._datspr, self.sprites._dat.items
        files = [self.sprites.pair_dir / "Tibia.dat", self.sprites.pair_dir / "Tibia.spr", self.sprites._find_otb_path()]
        key = "|".join([str(look_groups.VERSION), *(f"{p.stat().st_size}.{p.stat().st_mtime_ns}" if p else "" for p in files)])
        wear = {c: s for c, s in self.facts.from_client().items() if 100 <= c < 100 + len(items)}
        for c in range(44000, 100 + len(items)):  # our own art: client id + 4000, also before the base server knows it
            wear.setdefault(c, c + 4000)
        key += "|" + hashlib.sha1(repr(sorted(wear.items())).encode()).hexdigest()
        store = self.root / "_looks.npz"
        looks = look_groups.Looks.load(store, key)
        if looks is None:
            import numpy as np  # type: ignore

            def picture(client: int) -> Any:
                t = items[client - 100]
                out = np.zeros((t.h * 32, t.w * 32, 4), np.uint8)
                with self.sprites._lock:
                    for hh in range(t.h):
                        for ww in range(t.w):
                            sid = t.sprites[ds.sprite_index(t, 0, 0, 0, 0, 0, ww, hh)]
                            had = sid in spr._cache
                            a = spr.sprite(sid)
                            if a is not None:
                                y, x = (t.h - 1 - hh) * 32, (t.w - 1 - ww) * 32
                                out[y:y + 32, x:x + 32] = a
                                if not had:  # the whole pair does not fit in the memory of a small computer
                                    spr._cache.pop(sid, None)
                return out
            rows = [(c, s, look_groups.kind_of(self.facts.get(s)), (items[c - 100].w, items[c - 100].h)) for c, s in wear.items()]
            looks = look_groups.Looks.read(rows, picture, lambda a, b: tick(9 * a, 10 * b))
            looks.save(store, key)
        return looks

    def _alike(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        """the items that look most like one: same kind and size, the closest first"""
        looks, sid = self._measured(tick), int(q.get("id") or 0)
        if sid not in looks.at:
            raise ValueError("Esse item não tem imagem no par de sprites.")
        return {"id": sid, "items": [{"i": s, "like": n, "name": self.items.name_of(s)} for s, n in looks.near(sid, max(1, min(60, int(q.get("n") or 24))))]}

    def _client_map(self, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        """the open map as the explored minimap of our client, by the tool that makes the one of the beta (server/tools/gen_revealed_map.py)"""
        items = self.facts.base_dir / "items" if self.facts.base_dir else None
        if not items or not (items / "items.otb").is_file():
            raise ValueError("Falta a pasta data do servidor: escolha em Ajustes.")
        with self.lock:
            raw, name = self._need().to_bytes(), self.name
        out = self._dir(name) / "minimap"
        tick(1, 4)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "map.otbm").write_bytes(raw)
            r = subprocess.run([sys.executable, "-I", str(self.repo / "server/tools/gen_revealed_map.py"), "--map", str(Path(tmp) / "map.otbm"), "--items", str(items), "--out", tmp],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
            made = sorted(Path(tmp).glob("*.otmm"))
            if r.returncode or not made:
                raise ValueError("O minimapa não saiu: " + ((r.stderr or r.stdout).strip().splitlines() or ["sem resposta"])[-1][:300])
            out.mkdir(parents=True, exist_ok=True)
            _atomic(out / f"{name}.otmm", made[0].read_bytes())
        return {"file": str(out / f"{name}.otmm"), "size": (out / f"{name}.otmm").stat().st_size}

    def _world(self, q: Dict[str, Any], tick: Callable[[int, int], None], rec: Any) -> Dict[str, Any]:
        """the repository's own world generator (server/tools/world_gen.py), its result opened in the editor"""
        tools = self.repo / "server" / "tools"
        example = str(q.get("example") or "three_realms")
        if not re.fullmatch(r"\w+", example):
            raise ValueError("Exemplo inválido.")
        spec = tools / "areaplan" / "world" / "examples" / f"{example}.json"
        if not spec.is_file():
            raise ValueError("Exemplo de mundo não encontrado.")
        if not (shutil.which("luajit") or shutil.which("lua5.3")):
            raise ValueError("O gerador de mundo do servidor precisa do luajit no PATH.")
        out = self.root / "_world" / f"{example}-{int(q.get('seed') or 0)}"
        out.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-I", str(tools / "world_gen.py"), str(spec), "--out", str(out), "--quiet"]
        if q.get("seed"):
            cmd += ["--seed", str(int(q["seed"]))]
        code, text = self.jobs.run_command(rec, cmd, str(self.repo), timeout=3600)
        found = sorted(out.glob("**/*.otbm"), key=lambda p: -p.stat().st_size)
        if not found:
            raise ValueError(f"O gerador terminou com código {code}: {text[-800:]}")
        self._install(self._free(clean_name(found[0].stem)), *self._read_set(found[0]), True)
        return {"name": self.name, "opened": True, "code": code}

    # ------------------------------------------------------------ learning to generate (core/map_learn.py)
    def _lesson(self) -> Dict[str, Any]:
        """what this user taught, beside the model the Forge ships with"""
        got = self._side(self.root / "_learned.json", {})
        return got if isinstance(got, dict) and got.get("model", {}).get("v") == map_learn.VERSION else {"model": map_learn.new_model(), "known": []}

    def _shipped(self) -> Dict[str, Any]:
        try:
            m = json.loads(MODEL.read_text(encoding="utf-8"))
            return m if m.get("v") == map_learn.VERSION else map_learn.new_model()
        except (OSError, ValueError):
            return map_learn.new_model()

    def learned(self) -> Dict[str, Any]:
        own = self._lesson()["model"]
        m = map_learn.merge(self._shipped(), own, LESSON_WEIGHT)
        m.pop("looks", None)
        m["own"] = {"sources": own["sources"], "families": {k: f["windows"] for k, f in own["families"].items()}}
        return m

    def forget(self) -> Dict[str, Any]:
        with self.lock:
            (self.root / "_learned.json").unlink(missing_ok=True)
        return self.learned()

    def read_picture(self, raw: bytes, size: int = 0) -> Dict[str, Any]:
        from . import image_learn

        return image_learn.read_picture(raw, self._shipped().get("looks") or [], size or None)

    def _teach_sources(self, body: Dict[str, Any], raw: Optional[bytes]) -> List[Tuple[str, Callable[[], bytes], bool]]:
        """(name, reader, whether ids past the stock items are our own art) of everything to study"""
        out: List[Tuple[str, Callable[[], bytes], bool]] = []

        def add(name: str, size: int, reader: Callable[[], bytes], ours: bool = False) -> None:
            if name.lower().endswith((".otbm", ".otbm.xz", ".otmm") + PICTURES) and size <= MAX_UPLOAD:
                out.append((os.path.basename(name), reader, ours))

        def zipped(zf: zipfile.ZipFile) -> None:
            for zi in zf.infolist():
                add(zi.filename, zi.file_size, lambda zi=zi: zf.read(zi))

        if raw is not None:
            if raw[:2] == b"PK":
                zipped(zipfile.ZipFile(io.BytesIO(raw)))
            else:
                add(str(body.get("filename") or ""), len(raw), lambda: raw)
        elif body.get("what") == "open":
            doc = self._need()
            out.append((self.name, doc.to_bytes, True))
        elif body.get("what") == "ours":
            plans = self.repo / "server" / "tools" / "areaplan"
            for f in sorted(plans.glob("imports/*.otbm.xz")) + sorted(plans.glob("realm_frontier/*.otbm.xz")):
                add(f.name, f.stat().st_size, f.read_bytes, True)
            for f in sorted((self.base_dir or Path("/nonexistent")).glob("world/*.otbm")):
                add(f.name, f.stat().st_size, f.read_bytes, True)
        else:
            roots = [Path(e["path"]) for e in (self.cfg.map_style_dirs or []) if e.get("path")]
            if not roots:
                raise ValueError("Nenhuma pasta de mapas na configuração. Ponha uma em map_style_dirs, no arquivo forge.json.")
            files = [f for root in roots if root.is_dir() for f in sorted(root.rglob("*"))]
            for f in files:
                if f.is_file() and f.suffix.lower() == ".zip":
                    zipped(zipfile.ZipFile(f))
                elif f.is_file():
                    add(f.name, f.stat().st_size, f.read_bytes)
        if not out:
            raise ValueError("Nada para estudar: mande mapas .otbm, minimapas .otmm, imagens ou um .zip com eles.")
        return out

    def _teach(self, body: Dict[str, Any], raw: Optional[bytes], tick: Callable[[int, int], None]) -> Dict[str, Any]:
        self.facts.load()
        kinds = {ours: map_learn.Kinds(self.facts.get, ours) for ours in (False, True)}
        remap, looks = self.facts.from_client(), self._shipped().get("looks") or []
        todo, lesson = self._teach_sources(body, raw), self._lesson()
        known, rows, gain = set(lesson["known"]), [], map_learn.new_model()
        for n, (name, reader, ours) in enumerate(todo):
            step = lambda a, b, n=n: tick(n * 1000 + 1000 * a // max(1, b), len(todo) * 1000)  # noqa: E731
            step(0, 1)
            try:
                data = reader()
                if name.lower().endswith(".xz"):
                    data = lzma.decompress(data)
                if name.lower().endswith(PICTURES):
                    from . import image_learn

                    got = image_learn.learn_picture(gain, image_learn.read_picture(data, looks), known)
                else:
                    got = map_learn.learn_map(gain, data, kinds[ours], known, remap, step)
                rows.append({"name": name, "windows": sum(got.values()), "why": "" if got else "já conhecido, vazio ou sem forma clara"})
            except (ValueError, OSError, lzma.LZMAError, zipfile.BadZipFile) as e:
                rows.append({"name": name, "windows": 0, "why": str(e)})
        with self.lock:
            lesson = self._lesson()
            map_learn.prune(map_learn.merge(lesson["model"], gain), LESSON_KEEP)
            lesson["known"] = sorted(set(lesson["known"]) | known)
            self.root.mkdir(parents=True, exist_ok=True)
            _atomic(self.root / "_learned.json", json.dumps(lesson, separators=(",", ":")).encode("utf-8"))
        return {"files": rows, "gain": gain["sources"], "families": {k: f["windows"] for k, f in gain["families"].items()}}

    def teach(self, body: Dict[str, Any], raw: Optional[bytes] = None) -> Any:
        def run(rec: Any) -> None:
            def tick(a: int, b: int) -> None:
                rec.progress = int(98 * a / max(1, b))
                if rec.cancel_requested:
                    raise RuntimeError("Cancelado.")
            rec.result = self._teach(body, raw, tick)
        return self.jobs.start("editor_teach", "Editor: aprender", run)

    # ------------------------------------------------------------ HTTP
    def http_get(self, path: str, q: Callable[..., str]) -> Any:
        if path == "state":
            return self.state()
        if path == "send":
            from . import send_map
            return send_map.state(self)
        if path == "mech-rules":
            return mechs.rules(self)
        if path == "maps":
            return self.maps()
        if path == "catalog":
            return self.catalog()
        if path == "learned":
            return self.learned()
        if path == "scripts":  # the examples of the owner's scripts (O1350)
            return json.loads((Path(__file__).resolve().parent.parent / "data" / "editor_scripts.json").read_text(encoding="utf-8"))
        if path == "mechanics":
            return json.loads((Path(__file__).resolve().parent.parent / "data" / "mechanics.json").read_text(encoding="utf-8"))
        if path == "sound":  # the game's own music and biome sounds, by name from a closed list
            for sub in ("game_chaosmusic/music", "game_chaosambience/ambience"):
                for f in sorted((self.repo / "client/overlay/modules" / sub).glob("*.ogg")):
                    if f.stem == q("name"):
                        return f.read_bytes(), "audio/ogg", ""
            raise ValueError("Som desconhecido.")
        if path == "fxlist":
            return {"effects": self.effects()}
        if path == "minimap":
            return self.minimap(int(q("ax")), int(q("ay")), int(q("z"))), "application/octet-stream", ""
        if path == "download":
            raw, name = self.download()
            return raw, "application/zip", name
        if path == "client-map":
            self._need()
            file = self._dir(self.name) / "minimap" / f"{self.name}.otmm"
            if not file.is_file():
                raise ValueError("Faça o minimapa antes.")
            return file.read_bytes(), "application/octet-stream", file.name
        if path == "backups":
            return {"backups": self.backups(q("name") or self.name)}
        raise KeyError(path)

    def http_post(self, path: str, body: Dict[str, Any]) -> Any:
        if path == "new":
            return self.new(str(body.get("name") or ""), int(body.get("width") or 1024), int(body.get("height") or 1024))
        if path == "open":
            return self.open(str(body.get("name") or ""), bool(body.get("base")))
        if path == "chunks":
            return self.chunks(body.get("chunks") or [])
        if path == "items":
            ids = [int(i) for i in body.get("ids") or []][:400]
            return self.facts.sheet([i for i in ids if 0 < i <= 65535])
        if path == "effects":
            ids = [int(i) for i in body.get("ids") or []][:40]
            return self.facts.effect_sheet([i for i in ids if 0 < i <= 65535])
        if path == "export":
            return self.export_text(str(body.get("file") or ""), str(body.get("text") or ""))
        if path == "apply":
            return self.apply(body)
        if path == "save":
            return self.save(str(body.get("label") or ""))
        if path == "recover":
            return self.recover(bool(body.get("take")))
        if path == "restore":
            return self.restore(str(body.get("name") or self.name), str(body.get("backup") or ""))
        if path == "notes":
            return self.set_notes(body.get("notes"))
        if path == "mechs":
            return mechs.write(self, body.get("mechs"), _atomic)
        if path == "library":
            return self.set_library(body.get("library"))
        if path == "undo":
            return self.undo_bulk(str(body.get("op") or ""))
        if path == "import-view":
            return self.import_view()
        if path == "compare-see":
            with self.lock:
                return aids.see(self, int(body.get("id") or 0))
        if path == "import-from":
            return self.import_from(str(body.get("name") or ""))
        if path == "teach":
            return self.teach({"what": str(body.get("what") or "")})
        if path == "forget":
            return self.forget()
        if path == "send-drop":
            from . import send_map
            return send_map.drop(self, str(body.get("id") or ""))
        if path == "job":
            return self.job(str(body.get("kind") or ""), body)
        raise KeyError(path)


__all__ = ["EditorStore", "OtbmError", "MAX_UPLOAD"]
