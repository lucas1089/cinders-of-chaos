#!/usr/bin/env python3
"""Teaches the Forge from many maps at once and writes the model it ships with, `data/map_model.json`.

    python3 -I tools/forge/learn_maps.py [--out FILE] [--ours] PATH...      maps (.otbm, .otbm.xz), minimaps (.otmm), pictures, zips or folders of them
    python3 -I tools/forge/learn_maps.py --looks PATH...                    also trains the picture reader: needs the base server and the pair
    python3 -I tools/forge/learn_maps.py --add PATH...                      more maps or pictures on top of the shipped model
    python3 -I tools/forge/learn_maps.py --add NEW... --beside OLD...       the places NEW shares with the maps already taught do not count again
    python3 -I tools/forge/learn_maps.py --add NEW --otb ITEMS.otb          NEW comes from a server with an item list of its own: this one
    python3 -I tools/forge/learn_maps.py --check                            the shipped model is counters only and complete

Paths after `--ours` are maps of this project, where ids past the stock items are our own art. The model holds counters: no position,
no map name, no picture (core/map_learn.py). The same place in two maps counts once.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import multiprocessing as mp
import os
import random
import sys
import time
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import map_learn as L  # noqa: E402

MODEL = Path(__file__).resolve().parent / "data" / "map_model.json"
PICTURES = (".png", ".jpg", ".jpeg", ".webp")
PICTURE_WEIGHT = 10  # one picture shows about one window, a map shows hundreds
_facts: Dict[bool, L.Kinds] = {}
_store: Any = None
_dirs: Dict[str, str] = {"base": "", "pair": ""}
Source = Tuple[str, str, bool]  # file, member of a zip, ours
_otb: Dict[str, Any] = {"of": set(), "raw": b"", "client": False, "kinds": None}


def store() -> Any:
    global _store
    if _store is None:
        from core.config import load_config
        from core.editor_store import ItemFacts
        from core.items_index import ItemsIndex
        from core.sprites import SpriteProvider

        cfg = load_config()
        repo, base, pair = cfg.resolved_repo_dir(), Path(_dirs["base"] or cfg.resolved_base_dir() or "."), _dirs["pair"] or cfg.resolved_pair_dir()
        _store = ItemFacts(repo, base, SpriteProvider(repo, Path(pair) if pair else None, base), ItemsIndex(repo, base))
        _store.load()
        if not _store.otb:
            raise SystemExit("Preciso do items.otb: aponte a base na Config da Forge ou em --base.")
    return _store


def kinds(ours: bool) -> L.Kinds:
    if ours not in _facts:
        _facts[ours] = L.Kinds(store().get, ours)
    return _facts[ours]


def sources(paths: List[str], ours: bool) -> Iterator[Source]:
    for p in paths:
        path = Path(p)
        files = sorted(q for q in path.rglob("*") if q.is_file()) if path.is_dir() else [path]
        for f in files:
            n = f.name.lower()
            if n.endswith((".otbm", ".otbm.xz", ".otmm") + PICTURES):
                yield str(f), "", ours
            elif n.endswith(".zip"):
                with zipfile.ZipFile(f) as z:
                    for i in z.infolist():
                        if i.filename.lower().endswith((".otbm", ".otmm") + PICTURES):
                            yield str(f), i.filename, ours


def read(src: Source) -> bytes:
    if src[1]:
        with zipfile.ZipFile(src[0]) as z:
            return z.read(src[1])
    raw = Path(src[0]).read_bytes()
    return lzma.decompress(raw) if src[0].endswith(".xz") else raw


def _windows(src: Source) -> Dict[Tuple[int, int, int], L.Window]:
    if src in _otb["of"]:
        if _otb["kinds"] is None:
            _otb["kinds"] = kinds(False).with_otb(_otb["raw"], store().from_client(), _otb["client"])
        return L.windows_of(read(src), _otb["kinds"], store().from_client())
    return L.windows_of(read(src), kinds(src[2]), store().from_client())


def _marks(src: Source) -> Tuple[Source, Optional[Dict[str, Tuple[Tuple[int, int, int], bytes]]], str]:
    """mark of each window -> its place and cells"""
    try:
        return src, {hashlib.blake2b(bytes(w.cell), digest_size=8).hexdigest(): (k, bytes(w.cell)) for k, w in _windows(src).items()}, ""
    except (ValueError, OSError, lzma.LZMAError, zipfile.BadZipFile) as e:
        return src, None, str(e)


def _learn(job: Tuple[Source, Set[str]]) -> Dict[str, Any]:
    src, seen = job
    m, n = L.new_model(), 0
    for (z, _x, _y), w in sorted(_windows(src).items(), key=lambda kv: kv[0]):
        n += L.learn_window(m, w, z, seen) is not None
    m["sources"]["maps"] = int(n > 0)
    return m


def _shots(job: Tuple[int, Source]) -> Any:
    """windows of a map drawn with our sprites, as rows of numbers with the right answer beside each"""
    import numpy as np
    from core import image_learn as I
    from core.otbm_edit import OtbmDoc, item_id

    n, src = job
    raw, facts = read(src), store()
    if not facts.pair:
        raise SystemExit('Preciso do par de sprites: aponte-o em --pair.')
    try:
        doc = OtbmDoc(raw)
    except ValueError:
        return None
    ds, spr, cache = facts.sprites._datspr, facts.sprites._spr, {}

    def pic(i: int, x: int, y: int) -> Any:
        t = facts.thing(i)
        if t is None:
            return None
        k = (i, x % t.px, y % t.py)
        if k not in cache:
            im = np.zeros((t.h * 32, t.w * 32, 4), np.float32)
            for hh in range(t.h):
                for ww in range(t.w):
                    s = spr.sprite(t.sprites[ds.sprite_index(t, k[1], k[2], 0, 0, 0, ww, hh)])
                    if s is not None:
                        im[(t.h - 1 - hh) * 32:(t.h - hh) * 32, (t.w - 1 - ww) * 32:(t.w - ww) * 32] = s
            cache[k] = im
        return cache[k]

    def draw(z: int, cx: int, cy: int) -> Any:
        side = L.W * 32 + 64
        out = np.zeros((side, side, 3), np.float32)
        tiles = [(x, y, doc.get((cx * L.W + x, cy * L.W + y, z))) for y in range(L.W) for x in range(L.W)]
        for ground in (True, False):
            for x, y, t in tiles:
                up = 0
                for it in t[2] if t else ():
                    f = facts.get(item_id(it))
                    p = pic(item_id(it), cx * L.W + x, cy * L.W + y) if (f["o"] == 0) == ground else None
                    if p is None:
                        continue
                    dx, dy = f.get("d", (0, 0))
                    x1, y1 = 64 + (x + 1) * 32 - dx - up, 64 + (y + 1) * 32 - dy - up
                    x0, y0 = x1 - p.shape[1], y1 - p.shape[0]
                    if x0 >= 0 and y0 >= 0:
                        a = p[..., 3:] / 255
                        out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - a) + p[..., :3] * a
                    up += f.get("e", 0)
        return out[64:, 64:]

    rnd, by, xs, ys = random.Random(n), defaultdict(list), [], []
    for k, w in _windows(src).items():
        fam = L.classify(bytes(w.cell), w.house, k[0] > 7) if w.seen > 1500 and k[0] >= 6 else None
        if fam:
            by[fam].append((k, w))
    for fam, rows in sorted(by.items()):
        rnd.shuffle(rows)
        good = 0
        for (z, cx, cy), w in rows[:12]:
            px = draw(z, cx, cy)
            if good == 3 or (fam in ("costa", "natureza", "montanha", "cidade") and float((px.sum(axis=2) == 0).mean()) > 0.35):
                continue  # grounds this client has no look for
            good += 1
            xs.append(I.features(px, 32)[0])
            ys.append(np.frombuffer(bytes(w.cell), np.uint8).astype(int) * 16 + np.frombuffer(bytes(w.biome), np.uint8))
    return (np.concatenate(xs), np.concatenate(ys)) if xs else None


def train_looks(maps: List[Source], pool: Any) -> List[List[int]]:
    import numpy as np
    from core import image_learn as I

    some = [s for s in maps if not s[2]]
    random.Random(3).shuffle(some)
    got = [g for g in pool.imap(_shots, list(enumerate(some[:40])), 1) if g]
    return I.train(np.concatenate([g[0] for g in got]), np.concatenate([g[1] for g in got]))


def check() -> List[str]:
    m = json.loads(MODEL.read_text(encoding="utf-8"))
    out = L.problems(m)
    out += [f"família sem lição: {f}" for f in L.FAMILIES if not (m["families"].get(f) or {}).get("windows")]
    if not m.get("looks"):
        out.append("o leitor de imagens não foi treinado")
    if any(len(r) != 12 or not 0 <= r[0] < 8 or not 0 <= r[1] < len(L.BIOMES) for r in m.get("looks", [])):
        out.append("aparência inválida")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--ours", nargs="*", default=[])
    ap.add_argument("--out", default=str(MODEL))
    ap.add_argument("--base", default="", help="the base server's data folder (default: the Forge's Config)")
    ap.add_argument("--pair", default="", help="folder of Tibia.dat and Tibia.spr (default: the Forge's Config)")
    ap.add_argument("--looks", action="store_true")
    ap.add_argument("--add", action="store_true", help="on top of the shipped model, without the maps it came from; give each file once")
    ap.add_argument("--beside", nargs="*", default=[], help="maps already in the model: only compared")
    ap.add_argument("--otb", default="", help="items.otb of the server the maps to learn come from, when it is not the stock one (not for --beside or --ours)")
    ap.add_argument("--client-ids", action="store_true", help="with --otb: the maps hold client ids although their version says server ids")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        bad = check()
        print("\n".join(bad) or "map_model.json: OK")
        return 1 if bad else 0
    _dirs.update(base=a.base, pair=a.pair)
    store()
    all_src = list(sources(a.ours, True)) + list(sources(a.paths, False))
    if not all_src:
        ap.error("diga de onde aprender")
    maps = [s for s in all_src if not (s[1] or s[0]).lower().endswith(PICTURES)]
    pictures = [s for s in all_src if s not in maps]
    if a.otb:
        _otb.update(of={s for s in maps if not s[2]}, raw=Path(a.otb).read_bytes(), client=a.client_ids)
    t0, seen, plan, total = time.time(), set(), [], L.new_model()
    if a.add:
        old = json.loads(MODEL.read_text(encoding="utf-8"))
        old.pop("looks", None)
        L.merge(total, old)
    with mp.get_context("fork").Pool(min(4, os.cpu_count() or 1), maxtasksperchild=6) as pool:
        looks = json.loads(MODEL.read_text(encoding="utf-8")).get("looks", []) if MODEL.is_file() else []
        if a.looks:
            looks = train_looks(maps, pool)
        places: Dict[Tuple[int, int, int], List[bytes]] = {}
        old_maps = [s for s in sources(a.beside, False) if not (s[1] or s[0]).lower().endswith(PICTURES)]
        for n, (src, marks, why) in enumerate(pool.imap(_marks, old_maps + maps, 1)):
            if marks is None:
                print(f"fora: {src[1] or src[0]}: {why}")
                continue
            skip = {m for m in marks if m in seen}
            if a.beside:
                for m, (k, cell) in marks.items():
                    if m not in skip:
                        if n >= len(old_maps) and any(L.twins(cell, c) for c in places.get(k, ())):
                            skip.add(m)
                        else:
                            places.setdefault(k, []).append(cell)
            if n >= len(old_maps):
                plan.append((src, skip))
                print(f"{os.path.basename(src[1] or src[0])}: {len(marks) - len(skip)} de {len(marks)} trechos novos")
            seen |= set(marks)
        for m in pool.imap(_learn, plan, 1):
            L.merge(total, m)
    if pictures:
        from core import image_learn as I

        known: Set[str] = set()
        for s in pictures:
            m = L.new_model()
            try:
                if I.learn_picture(m, I.read_picture(read(s), looks), known):
                    L.merge(total, m, PICTURE_WEIGHT)
            except ValueError as e:
                print(f"fora: {os.path.basename(s[1] or s[0])}: {e}")
    L.prune(total)
    total["looks"] = looks
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(total, separators=(",", ":"), ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(total["sources"]), {k: f["windows"] for k, f in total["families"].items()}, f"{out.stat().st_size // 1024} KB, {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
