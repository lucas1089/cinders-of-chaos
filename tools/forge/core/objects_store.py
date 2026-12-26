"""Pair object assembler (O1075, O1078): an approved sprite of ours, or a PNG the owner says is ours, becomes an item, an outfit, an effect
or a projectile of the next pair. The Forge only prepares the object (art_import/forge_objects); client/tools/sprites/forge_objects.py builds the pair. Nothing here
writes to a pair, and the picture leaves this machine for nowhere."""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import io
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

from .config import ForgeConfig, ensure_under
from .jobs import JobManager, JobRecord
from .undo import put_back, seal

MAX_SIDE = 8192
CRAFT_KIND = {"decor": "decor_small", "solid": "decor_large", "tall": "wall", "top": "decor_large", "wall": "hangable", "border": "border", "ground": "ground", "void": "ground", "pickup": "item", "stack": "item"}
FIRSTS = ("first_item", "first_outfit", "first_effect", "first_missile")
FX_WORDS = {"fire": "fogo", "ice": "gelo", "energy": "energia", "earth": "terra", "holy": "sagrado", "death": "morte", "arcane": "arcano", "physical": "físico"}
SOUNDS = "client/overlay/modules/game_chaossound/effectsounds.lua"
OPTIONAL = ("light", "speed", "minimap", "weight")


def _libs() -> Tuple[Any, Any]:
    try:
        import numpy as np
        from PIL import Image
    except ImportError as exc:
        raise ValueError("O montador precisa do numpy e do Pillow: pip install numpy pillow") from exc
    return np, Image


class ObjectsStore:
    def __init__(self, cfg: ForgeConfig, sprites: Any, studio: Any, jobs: JobManager):
        self.cfg, self.sprites, self.studio, self.jobs = cfg, sprites, studio, jobs
        self.repo = cfg.resolved_repo_dir()
        self.tools = self.repo / "client" / "tools" / "sprites"
        self.root = self.tools / "art_import" / "forge_objects"
        self.table = self.repo / "server" / "data" / "items" / "forge_objects.csv"
        self._lock = threading.RLock()
        self._mod: Any = None
        self._pending: Any = None

    @property
    def fo(self) -> Any:
        """client/tools/sprites/forge_objects.py: the one place of the rules"""
        if self._mod is None:
            path = self.tools / "forge_objects.py"
            if not path.is_file():
                raise ValueError("Este repositório não tem client/tools/sprites/forge_objects.py.")
            if str(self.tools) not in sys.path:
                sys.path.append(str(self.tools))
            spec = importlib.util.spec_from_file_location("forge_objects_tool", path)
            self._mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
            spec.loader.exec_module(self._mod)  # type: ignore[union-attr]
        return self._mod

    # ---------------------------------------------------------------- the lots
    def _pairs(self) -> Tuple[int, int]:
        """(PAIR_ASSETS, the highest pair any gate names)"""
        path = self.repo / "server" / "tools" / "client_pair.py"
        named = {k: int(v) for k, v in re.findall(r"^(PAIR_\w+) = (\d+)", path.read_text(encoding="utf-8"), re.M)} if path.is_file() else {}
        return named.get("PAIR_ASSETS", 0), max(named.values(), default=0)

    def _read(self) -> Dict[str, Any]:
        self.fo
        return self.fo.read(str(self.root))

    def _open_lot(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """the lot that still takes objects; a new one when the last is in a published pair"""
        assets, top = self._pairs()
        last = data["lots"][-1]
        if last["pair"] > assets:
            return last
        ends = self.fo.ends(last)
        if self.sprites._ensure_loaded():  # another builder may have added things since
            ends = tuple(max(a, b) for a, b in zip(ends, self.sprites._dat.counts))
        lot = {"pair": max(top, last["pair"], assets) + 1, **{k: v + 1 for k, v in zip(FIRSTS, ends) if k in last}, "objects": []}
        data["lots"].append(lot)
        return data["lots"][-1]

    def overview(self) -> Dict[str, Any]:
        with self._lock:
            data = self._read()
            assets, _ = self._pairs()
            lots = [{"pair": q["pair"], "live": q["pair"] <= assets, "objects": [{**o, "id": i, "server_id": i + self.fo.SERVER_OFFSET if o["cat"] == "item" else None} for o, i in self.fo.with_ids(q)]} for q in data["lots"]]
            nxt = self._open_lot(data)
            last = self.fo.ends(nxt)
            ready = self.sprites._ensure_loaded()
            counts = list(self.sprites._dat.counts) if ready else None
            return {"lots": lots, "assets": assets, "next": {"pair": nxt["pair"], "item": last[0] + 1, "outfit": last[1] + 1, "effect": last[2] + 1, "missile": last[3] + 1},
                    "kinds": [{"key": k, "text": v[0]} for k, v in self.fo.KINDS.items()], "elements": [{"key": k, "text": FX_WORDS.get(k, "nenhum")} for k in self.fo.FALLBACK], "problems": self.fo.problems(str(self.root), str(self.table), str(self.repo)),
                    "pair": {"available": ready, "counts": counts, "fits": bool(counts) and all(c == nxt.get(k, c + 1) - 1 for c, k in zip(counts, FIRSTS))}, "trial": self.trial()}

    # ---------------------------------------------------------------- the picture
    def _studio_sheet(self, slug: str) -> Tuple[Any, Dict[str, Any], List[str]]:
        """an approved sprite of the studio as an outfit sheet; the feet go on the standing point of the tile"""
        np, _Image = _libs()
        row = self.studio.detail(slug)
        if row["status"] != "approved":
            raise ValueError("Só uma sprite aprovada vira objeto. Aprove no Catálogo antes.")
        notes = [f"Esta sprite já tem um lugar no par: {row['look_id']}."] if str(row.get("look_id") or "").strip().isdigit() else []
        got = self.studio._decode_sprite(slug)
        cell, dirs = int(got["cell"]), "NESW"
        pic = lambda b: np.frombuffer(b, np.uint8).reshape(cell, cell, 4)  # noqa: E731
        idle = {d: [pic(b) for b in (got["idle"].get(d) or [got["stand"][d]])] for d in dirs}
        walk = {d: [pic(b) for b in got["walk"].get(d) or []] for d in dirs}
        n = [min(len(idle[d]) for d in dirs), min(len(walk[d]) for d in dirs)]
        if not all(a[..., 3].any() for d in dirs for a in idle[d][:n[0]] + walk[d][:n[1]]):
            raise ValueError("A sprite tem um quadro vazio.")
        self.fo  # the sprite tools are on the path
        import gen_pixellab_monsters as P
        # the canvas, the dat displacement and the shift that put the feet on the standing point of the tile, as for our other monsters
        pics = {("idle", k): idle[d][:n[0]] for k, d in enumerate(dirs)}
        pics.update({("walk", k): walk[d][:n[1]] for k, d in enumerate(dirs) if n[1]})
        try:
            size, disp, (dx, dy) = P.fit(pics, False)
        except ValueError as exc:
            raise ValueError(f"A figura não cabe numa roupa de até {P.MAX_TILES} tiles.") from exc
        side = size * 32
        sheet = np.zeros((side * sum(n), side * 4, 4), np.uint8)
        for x, d in enumerate(dirs):
            for y, a in enumerate(idle[d][:n[0]] + walk[d][:n[1]]):
                ys, xs = np.nonzero(a[..., 3])
                sheet[y * side + ys + dy, x * side + xs + dx] = a[ys, xs]
        frames = [v for v in n if v]
        return sheet, {"cat": "outfit", "w": size, "h": size, "layers": 1, "frames": frames, "ms": [300, 100][:len(frames)], "offset": [int(v) for v in disp],
                       "from": f"{row['rel_path']} (catálogo da Forge)"}, notes

    def _picture(self, spec: Dict[str, Any]) -> Tuple[Any, Dict[str, Any], List[str]]:
        np, Image = _libs()
        if spec.get("recipe"):  # drawn from the pair again at the build: the lot keeps no picture (O1116)
            self.fo
            import forge_recipes as R
            if not self.sprites._ensure_loaded():
                raise ValueError("Aponte a pasta do par (Tibia.dat e Tibia.spr) em Ajustes.")
            bad = R.errors(spec["recipe"])
            if bad:
                raise ValueError("A receita não serve: " + "; ".join(bad) + ".")
            with self.sprites._lock:
                sheet, nums = R.render(self.sprites._dat, self.sprites._spr, spec["recipe"])
            nums.pop("flags")
            return sheet, {**nums, "cat": "item", "from": f"item {spec['recipe']['item']} do par, mudado no ateliê da Forge", "recipe": spec["recipe"]}, []
        if spec.get("slug"):
            sheet, auto, notes = self._studio_sheet(str(spec["slug"]))
        else:
            try:
                raw = base64.b64decode(str(spec.get("png") or ""), validate=True)
                im = Image.open(io.BytesIO(raw))
                if im.format != "PNG" or max(im.size) > MAX_SIDE:
                    raise ValueError
                sheet = np.asarray(im.convert("RGBA")).copy()
            except Exception as exc:
                raise ValueError("Escolha uma sprite aprovada ou um arquivo PNG de até 8192 px.") from exc
            auto, notes = {}, []
        if spec.get("harden"):  # alpha to 0 / 255, the house rule
            sheet = sheet.copy()
            sheet[..., 3] = np.where(sheet[..., 3] >= 128, 255, 0)
        sheet[sheet[..., 3] == 0] = 0
        return sheet, auto, notes

    # ---------------------------------------------------------------- effects and projectiles (O1078)
    def _fx(self, cat: str, f: Dict[str, Any], sheet: Any) -> Tuple[Any, Dict[str, Any]]:
        """(the sheet to keep, its numbers) of a picture of frames; layout `ready` is a sheet this very function made"""
        from . import fx_sheet as X
        num = lambda k, d=0: int(f[k]) if isinstance(f.get(k), (int, float)) and not isinstance(f.get(k), bool) else d  # noqa: E731
        if f.get("layout") == "ready":
            return sheet, {k: f.get(k) for k in ("w", "h", "dx", "dy", "frames", "headings") if k != "headings" or cat == "effect"}
        layout, want = f.get("layout") or "one", 8 if cat == "missile" else num("headings", 1)
        if layout not in X.LAYOUTS or want not in self.fo.HEADINGS:
            raise ValueError("Escolha como a folha está arrumada e quantas direções o efeito tem.")
        fw, fh = num("fw", 32), num("fh", 32)
        rows = X.cut(sheet, fw, fh, len(X.LAYOUTS[layout]), num("first", 1), num("last"))
        a = f.get("anchor")
        anchor = (float(a[0]), float(a[1])) if isinstance(a, list) and len(a) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in a) else (fw / 2, fh / 2)
        if not (0 <= anchor[0] <= fw and 0 <= anchor[1] <= fh):
            raise ValueError("O centro fica dentro do quadro.")
        by, at = X.headings(rows, layout, str(f.get("facing") or "e"), want, anchor)
        by, w, h, dx, dy = X.place(by, at, X.POINTS.get(str(f.get("point")), X.POINTS["body" if cat == "missile" else "middle"]), 3 if cat == "missile" else 8)
        out = {"w": w, "h": h, "dx": dx, "dy": dy, "frames": [len(next(iter(by.values())))]}
        return X.sheet_of(cat, by, self.fo.DIRS9), {**out, "headings": want} if cat == "effect" else out

    def _measure_fx(self, o: Dict[str, Any], sheet: Any) -> Tuple[List[str], List[str]]:
        np, _ = _libs()
        from . import fx_sheet as X
        bad, look = self._pixels(sheet)
        by = X.split(o["cat"], o, sheet, self.fo.HEADINGS[o.get("headings") or 1], self.fo.DIRS9)
        for d, v in by.items():
            where = f" para {d.upper()}" if d else ""
            blank = [k + 1 for k, a in enumerate(v) if not a[..., 3].any()]
            if len(blank) == len(v):
                bad.append(f"A direção{where} está vazia.")
            elif blank and blank != [len(v)]:
                look.append(f"Quadro vazio no meio{where}: {', '.join(map(str, blank[:5]))}.")
        first = next(iter(by.values()))
        if len(first) > 1 and len({a.tobytes() for a in first}) == 1:
            bad.append(f"A animação não se move: os {len(first)} quadros são iguais.")
        total = o["frames"][0] * o["ms"][0]
        if o["cat"] == "effect":
            look.append(f"Toca uma vez, em {total / 1000:.1f} s." + (" É longo para um golpe." if total > 1500 else ""))
        if any(a[..., 3].any() for a in first):
            import gen_spellcraft3_fx as S
            hue = S.colour([a for v in by.values() for a in v])
            if o["element"] != "any" and not S.hue_ok(o["element"], *hue):
                look.append(f"A cor da arte não lembra {FX_WORDS[o['element']]}. Confira o elemento.")
            if o["cat"] == "effect":
                ys, xs = np.nonzero(np.any([a[..., 3] > 0 for a in first], 0))
                off = (xs.mean() + 0.5 - (o["w"] - 1 - o["dx"]) * 32 - 16, ys.mean() + 0.5 - (o["h"] - 1 - o["dy"]) * 32 - 16)
                look.append(f"O meio da arte fica a {abs(off[0]):.0f} px na horizontal e {abs(off[1]):.0f} px na vertical do meio do alvo.")
            import craft_check as C
            live = [a for a in first if a[..., 3].any()]
            res = C.measure(live, o["cat"], [o["ms"][0]] * len(live) if len(live) > 1 else None)
            look += self._bar(o["cat"], C.check(res, o["cat"], C.load_bar()) if res else [])
        return bad, look

    @staticmethod
    def _cells(o: Dict[str, Any], sheet: Any) -> List[Tuple[int, int, Any]]:
        """[(row of pictures or direction, frame, picture)] of the first layer"""
        W, H, out = o["w"] * 32, o["h"] * 32, []
        cols = o["frames"][0] if o["cat"] == "item" else 4
        for y in range(sheet.shape[0] // H):
            for x in range(cols):
                a = sheet[y * H:(y + 1) * H, x * W:(x + 1) * W]
                out.append((y, x, a) if o["cat"] == "item" else (x, y, a))
        return out

    @staticmethod
    def _pixels(sheet: Any) -> Tuple[List[str], List[str]]:
        """the rules every picture keeps: hard alpha and nothing of the pink background"""
        np, _ = _libs()
        bad: List[str] = []
        levels = sorted(set(np.unique(sheet[..., 3]).tolist()) - {0, 144, 255})
        if levels:
            bad.append(f"A transparência usa {len(levels)} níveis fora de 0, 144 e 255. Marque Endurecer a borda.")
        rgb = sheet[..., :3].astype(int)
        pink = int(((rgb[..., 0] > 240) & (rgb[..., 1] < 16) & (rgb[..., 2] > 240) & (sheet[..., 3] > 0)).sum())
        if pink:
            bad.append(f"Sobraram {pink} pixels do fundo rosa.")
        return bad, []

    def _measure(self, o: Dict[str, Any], sheet: Any) -> Tuple[List[str], List[str]]:
        """(what stops the object, what is only worth a look)"""
        if o["cat"] in self.fo.FX:
            return self._measure_fx(o, sheet)
        bad, look = self._pixels(sheet)
        cells = self._cells(o, sheet)
        for row, f, a in cells:
            if not a[..., 3].any():
                bad.append(f"O quadro {f + 1} da {'linha' if o['cat'] == 'item' else 'direção'} {row + 1} está vazio.")
        edge = sum(1 for _r, _f, a in cells if o.get("kind") not in ("ground", "void", "border") and (a[0, :, 3].any() or a[:, 0, 3].any()))
        if edge:
            look.append(f"{edge} quadros encostam em cima ou à esquerda do espaço: veja se a arte não foi cortada.")
        start = 0
        for n, word in zip(o["frames"], ("A animação", "A caminhada") if o["cat"] == "item" else ("O parado", "A caminhada")):
            rows = sorted({r for r, _f, _a in cells})
            same = [r for r in rows if n > 1 and len({a.tobytes() for q, f, a in cells if q == r and start <= f < start + n}) == 1]
            if same:
                bad.append(f"{word} não se move: os {n} quadros são iguais.")
            start += n
        if o["cat"] == "outfit":
            from oblique_lean import lean
            stand = {x: a for x, f, a in cells if f == 0}
            got = [lean(stand[x]) for x in range(4)]
            look.append("Inclinação N, L, S, O: " + ", ".join("-" if v is None else f"{v:.0f} px" for v in got) + ". " + ("Dentro do ângulo do jogo." if any(v is not None and 9 <= v <= 26 for v in (got[1], got[2])) else "O ângulo do jogo pede de 9 a 26 px no sul ou no leste."))
        look += self._craft(o, cells)
        return list(dict.fromkeys(bad)), look

    def _craft(self, o: Dict[str, Any], cells: List[Tuple[int, int, Any]]) -> List[str]:
        """the craft bar of docs/SPRITE_CRAFT.md, for information"""
        import craft_check as C
        kind = CRAFT_KIND[o["kind"]] if o["cat"] == "item" else f"outfit_{min(4, max(1, o['w'], o['h']))}"
        want = 0 if o["cat"] == "item" else 2
        frames = [a for r, _f, a in cells if r == want][-o["frames"][-1]:]
        res = C.measure(frames, kind, [o["ms"][-1]] * len(frames) if len(frames) > 1 else None)
        rows = C.check(res, kind, C.load_bar()) if res else []
        return self._bar(kind, rows)

    @staticmethod
    def _bar(kind: str, rows: List[Any]) -> List[str]:
        off = [r for r in rows if not r[4]]
        return [f"Barra de acabamento ({kind}): {len(rows) - len(off)} de {len(rows)} medidas na faixa." + (" Fora: " + ", ".join(str(r[0]) for r in off[:6]) + "." if off else "")] if rows else []

    def _object(self, spec: Dict[str, Any]) -> Tuple[Dict[str, Any], Any, List[str], List[str]]:
        """(object, sheet, what stops it, notes)"""
        sheet, auto, notes = self._picture(spec)
        f = spec.get("fields") or {}
        cat = auto.get("cat") or f.get("cat")
        if cat in self.fo.FX:
            sheet, auto = self._fx(cat, f, sheet)
            auto["ms"] = f.get("ms")
        o: Dict[str, Any] = {"key": f.get("key"), "cat": cat, "name": f.get("name"), "name_pt": f.get("name_pt")}
        if cat == "item":
            o["kind"] = f.get("kind")
        for k in ("w", "h", "frames", "ms", "offset") if cat not in self.fo.FX else ():
            o[k] = auto[k] if k in auto and not (k == "ms" and isinstance(f.get(k), list) and len(f[k]) >= len(auto[k])) else f.get(k)
        if cat in self.fo.FX:
            o.update(auto, element=f.get("element"))
        elif auto:
            o["ms"] = o["ms"][:len(o["frames"])]
        if cat == "item":
            o["patterns"] = auto.get("patterns") or f.get("patterns")
            if auto.get("recipe"):
                o["recipe"] = auto["recipe"]
            o.update({k: f[k] for k in OPTIONAL if f.get(k) is not None})
        elif cat not in self.fo.FX:
            o["layers"] = auto.get("layers", f.get("layers"))
        o["from"] = auto.get("from") or f.get("from")
        o["owner"] = "%s: receita, a arte já está no par" % time.strftime("%Y-%m-%d") if auto.get("recipe") else "%s: é arte nossa" % time.strftime("%Y-%m-%d") if spec.get("slug") or spec.get("ours") is True else ""
        bad = [b for b in self.fo.object_errors(o) if not b.startswith("falta ")]
        for k, word in (("name", "o nome em inglês"), ("name_pt", "o nome em português"), ("from", "de onde veio a arte")):
            if not isinstance(o[k], str) or not o[k].strip():
                bad.append(f"Falta {word}.")
            elif re.search(r'["<>&\r\n]', o[k]):
                bad.append(f"Há um sinal que não pode em {word}: \" < > &.")
        if not o["owner"]:
            bad.append("Confirme que a arte é nossa.")
        if not any("tamanho" in b or "quadros" in b or "padrões" in b or "camadas" in b or "tempo" in b or "tipo" in b or "elemento" in b or "direções" in b or "centro" in b or "projétil" in b for b in bad):
            want, have = self.fo.sheet_size(o), (sheet.shape[1], sheet.shape[0])
            if want != have:
                bad.append(f"A folha tem {have[0]} x {have[1]} px. Com estes números ela teria {want[0]} x {want[1]} px.")
            else:
                stops, look = self._measure(o, sheet)
                bad += stops
                notes += look
        return o, sheet, bad, notes

    def _png(self, sheet: Any) -> bytes:
        _np, Image = _libs()
        buf = io.BytesIO()
        Image.fromarray(sheet, "RGBA").save(buf, "PNG", optimize=True)
        return buf.getvalue()

    def check(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """the object as it would be saved, its sheet and what is wrong; writes nothing"""
        with self._lock:
            o, sheet, bad, notes = self._object(spec)
            return {"object": o, "problems": bad, "notes": notes, "size": [sheet.shape[1], sheet.shape[0]], "sheet": "data:image/png;base64," + base64.b64encode(self._png(sheet)).decode()}

    # ---------------------------------------------------------------- writing
    def _state(self) -> Dict[str, Any]:
        return {"files": {p: (self.repo / p).read_bytes() if (self.repo / p).is_file() else None for p in self._files()}}

    def _files(self) -> List[str]:
        rel = [str(p.relative_to(self.repo)) for p in (self.root / "objects.json", self.table)]
        rel += [p for p in (self.fo.FX_LUA, self.fo.FX_TAGS, self.fo.FX_HD, self.fo.FX_WIDE, SOUNDS) if (self.repo / p).parent.is_dir()]
        return rel + [str(p.relative_to(self.repo)) for p in sorted(self.root.glob("*.png"))]

    def _put(self, rel: str, raw: Optional[bytes]) -> None:
        path = ensure_under(self.repo / rel, self.repo)
        if raw is None:
            path.unlink(missing_ok=True)
            return
        tmp = path.with_name(path.name + ".forge-tmp")
        tmp.write_bytes(raw)
        tmp.replace(path)

    def _write(self, data: Dict[str, Any], pictures: Dict[str, Optional[bytes]]) -> Dict[str, Any]:
        """writes the lot and its pictures, checks it with the tool, puts everything back when the check is not clean"""
        before = self._state()
        base = self.root.relative_to(self.repo)
        try:
            for key, raw in pictures.items():
                self._put(str(base / f"{key}.png"), raw)
            self._put(str(base / "objects.json"), self.fo.text_of(data).encode("utf-8"))
            self._put(str(self.table.relative_to(self.repo)), self.fo.table_text(data).encode("utf-8"))
            tags = (self.repo / self.fo.FX_TAGS)
            old_tags = tags.read_bytes() if tags.is_file() else b""
            for rel, text in self.fo.fx_files(data, str(self.repo)).items():
                if (self.repo / rel).parent.is_dir():
                    self._put(rel, text.encode("utf-8"))
            sounds = self.repo / "client" / "tools" / "gen_effect_sounds.py"
            if sounds.is_file() and tags.is_file() and tags.read_bytes() != old_tags:  # the sound of an effect comes from its element
                got = subprocess.run([sys.executable, "-I", "-X", "utf8", str(sounds)], cwd=str(self.repo), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
                if got.returncode:
                    raise ValueError("gen_effect_sounds.py falhou: " + (got.stdout + got.stderr)[-400:])
            bad = self.fo.problems(str(self.root), str(self.table), str(self.repo) if (self.repo / self.fo.FX_LUA).is_file() else None)
            if bad:
                raise ValueError("O lote não passou na conferência: " + "; ".join(bad[:3]))
        except BaseException:
            self._put_state(before)
            raise
        now = self._state()["files"]
        moved = {p: (before["files"].get(p), now.get(p)) for p in {**before["files"], **now}}
        return seal({"files": [{"path": str(self.repo / p), "old_bytes": a or b"", "existed": a is not None} for p, (a, b) in moved.items() if a != b]})

    def _put_state(self, state: Dict[str, Any]) -> None:
        for rel in self._files():
            if rel not in state["files"]:
                self._put(rel, None)
        for rel, raw in state["files"].items():
            self._put(rel, raw)

    def restore(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            put_back(entry["files"], self.repo)
            return {"ok": True}

    def save(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            o, sheet, bad, notes = self._object(spec)
            if bad:
                raise ValueError(" ".join(bad[:4]))
            data = self._read()
            lot = self._open_lot(data)
            old = str(spec.get("replace") or "")
            self._free(data, o, old)
            raw = self._sign(o, sheet)
            pictures: Dict[str, Optional[bytes]] = {}
            if old:
                at = next((n for n, q in enumerate(lot["objects"]) if q["key"] == old), None)
                if at is None:
                    raise ValueError("Esse objeto não está no lote aberto.")
                if lot["objects"][at]["cat"] != o["cat"]:
                    raise ValueError("Um item não vira roupa nem efeito no mesmo lugar: os ids dos outros mudariam. Tire e monte de novo.")
                pictures[old] = None
                lot["objects"][at] = o
            else:
                lot["objects"].append(o)
            pictures[o["key"]] = raw
            entry = self._write(data, pictures)
            return {"ok": True, "key": o["key"], "id": dict((q["key"], i) for q, i in self.fo.with_ids(lot))[o["key"]], "pair": lot["pair"], "notes": notes, "undo_entry": entry}

    @staticmethod
    def _free(data: Dict[str, Any], o: Dict[str, Any], old: str = "") -> None:
        for q in data["lots"]:
            for other in q["objects"]:
                if other["key"] != old and (other["key"] == o["key"] or (other["cat"], other["name"].lower()) == (o["cat"], o["name"].lower())):
                    raise ValueError(f"Já existe um objeto com essa chave ou esse nome: {other['key']}.")

    def _sign(self, o: Dict[str, Any], sheet: Any) -> Optional[bytes]:
        """the digest into the object; the PNG to keep, None for a recipe"""
        if o.get("recipe"):
            o["sha256"] = self.fo.digest_of(sheet)
            return None
        raw = self._png(sheet)
        o["sha256"] = hashlib.sha256(raw).hexdigest()
        return raw

    def save_many(self, specs: List[Dict[str, Any]]) -> Dict[str, Any]:
        """new objects in one go, all or none"""
        with self._lock:
            data = self._read()
            lot = self._open_lot(data)
            pictures: Dict[str, Optional[bytes]] = {}
            made = []
            for spec in specs:
                o, sheet, bad, _notes = self._object(spec)
                if bad:
                    raise ValueError(f"{o.get('name_pt') or o.get('key')}: " + " ".join(bad[:3]))
                self._free(data, o)
                pictures[o["key"]] = self._sign(o, sheet)
                lot["objects"].append(o)
                made.append(o["key"])
            entry = self._write(data, pictures)
            ids = dict((q["key"], i) for q, i in self.fo.with_ids(lot))
            return {"ok": True, "keys": made, "ids": [ids[k] for k in made], "pair": lot["pair"], "undo_entry": entry}

    def pending(self) -> Dict[int, Tuple[Any, Dict[str, Any]]]:
        """the items of the lots this pair does not hold yet, as things of a pair whose sprites are the pixels themselves: {server id: (thing, object)}"""
        with self._lock:
            path = self.root / "objects.json"
            if not path.is_file() or not self.sprites._ensure_loaded():
                return {}
            stamp = (path.stat().st_mtime_ns, id(self.sprites._dat))
            if self._pending and self._pending[0] == stamp:
                return self._pending[1]
            out: Dict[int, Tuple[Any, Dict[str, Any]]] = {}
            for lot in self._read()["lots"]:
                for o, i in self.fo.with_ids(lot):
                    if o["cat"] != "item" or i <= self.sprites._dat.counts[0]:
                        continue
                    try:
                        out[i + self.fo.SERVER_OFFSET] = (self._thing(o), o)
                    except (ValueError, OSError, SystemExit):
                        continue  # the pair of this computer is not the one the recipe came from
            self._pending = (stamp, out)
            return out

    def _thing(self, o: Dict[str, Any]) -> Any:
        sheet = self._sheet_of(o)
        W, H, (px, py), n = o["w"] * 32, o["h"] * 32, o["patterns"], o["frames"][0]
        t = SimpleNamespace(w=o["w"], h=o["h"], layers=1, px=px, py=py, pz=1, phases=n, flags={}, anim=None, sprites=[None] * (px * py * n * o["w"] * o["h"]))
        t.anim = (0, 0, 0, [o["ms"][0]] * n) if n > 1 else None
        for word in self.fo.dat_flags(o).split():
            k, *v = word.split(":")
            t.flags[k] = True if not v else int(v[0]) if len(v) == 1 else tuple(int(q) for q in v)
        for f in range(n):
            for y in range(py):
                for x in range(px):
                    for hh in range(o["h"]):
                        for ww in range(o["w"]):
                            y0, x0 = (y * px + x) * H + (o["h"] - 1 - hh) * 32, f * W + (o["w"] - 1 - ww) * 32
                            t.sprites[self.sprites._datspr.sprite_index(t, x, y, 0, 0, f, ww, hh)] = sheet[y0:y0 + 32, x0:x0 + 32].copy()
        return t

    def _sheet_of(self, o: Dict[str, Any]) -> Any:
        """the sheet of a kept object"""
        np, Image = _libs()
        if not o.get("recipe"):
            return np.asarray(Image.open(ensure_under(self.root / f"{o['key']}.png", self.root)).convert("RGBA"))
        if not self.sprites._ensure_loaded():
            raise ValueError("Aponte a pasta do par (Tibia.dat e Tibia.spr) em Ajustes.")
        with self.sprites._lock:
            return self.fo.draw_recipe(self.sprites._dat, self.sprites._spr, o)

    def remove(self, key: str) -> Dict[str, Any]:
        with self._lock:
            data = self._read()
            lot = self._open_lot(data)
            hit = next((q for q in lot["objects"] if q["key"] == key), None)
            if hit is None:
                raise ValueError("Esse objeto não está no lote aberto. O que já está num par publicado não sai.")
            was = dict((q["key"], i) for q, i in self.fo.with_ids(lot))
            lot["objects"].remove(hit)
            moved = [q["key"] for q, i in self.fo.with_ids(lot) if was[q["key"]] != i]
            entry = self._write(data, {key: None})
            return {"ok": True, "moved": moved, "undo_entry": entry}

    def picture(self, key: str) -> bytes:
        o = next((o for q in self._read()["lots"] for o in q["objects"] if o["key"] == key), None)
        if o is None:
            raise KeyError(f"objeto desconhecido: {key}")
        if o.get("recipe"):
            try:
                return self._png(self._sheet_of(o))
            except SystemExit as exc:
                raise ValueError("O par deste computador não é o par de onde a receita saiu.") from exc
        return ensure_under(self.root / f"{key}.png", self.root).read_bytes()

    # ---------------------------------------------------------------- the pair
    def _trial_dir(self) -> Path:
        return self.cfg.out_dir() / "pair_objects"

    def trial(self) -> Optional[Dict[str, Any]]:
        out = self._trial_dir()
        if not (out / "Tibia.dat").is_file():
            return None
        return {"path": str(out), "mb": round(sum(p.stat().st_size for p in out.iterdir() if p.is_file()) / 1e6)}

    def drop_trial(self) -> Dict[str, Any]:
        """deletes the pair the last build left in the Forge's own out folder"""
        if any(j["kind"] == "objects:build" and j["status"] == "running" for j in self.jobs.list()):
            raise ValueError("Espere a montagem terminar.")
        out = self._trial_dir()
        for name in ("Tibia.dat", "Tibia.spr"):
            (out / name).unlink(missing_ok=True)
        if out.is_dir() and not any(out.iterdir()):
            out.rmdir()
        return {"ok": True}

    def build(self) -> Dict[str, Any]:
        _libs()
        view = self.overview()
        pair = self.cfg.resolved_pair_dir()
        if view["problems"]:
            raise ValueError("O lote tem problemas: " + "; ".join(view["problems"][:3]))
        if view["lots"][-1]["live"] or not view["lots"][-1]["objects"]:
            raise ValueError("O lote aberto está vazio. Guarde um objeto antes.")
        if not view["pair"]["available"] or pair is None:
            raise ValueError("Aponte a pasta do par (Tibia.dat e Tibia.spr) em Ajustes.")
        dat, spr, out = pair / "Tibia.dat", pair / "Tibia.spr", self._trial_dir()
        if pair.resolve() == out.resolve():
            raise ValueError("A pasta do par é a própria montagem. Aponte o par de origem em Ajustes.")
        self.drop_trial()
        out.parent.mkdir(parents=True, exist_ok=True)
        need = dat.stat().st_size + spr.stat().st_size + 200_000_000
        if shutil.disk_usage(out.parent).free < need:
            raise ValueError(f"Falta espaço em disco: a montagem precisa de {need / 1e9:.1f} GB livres.")
        if out.exists():
            raise ValueError(f"A pasta {out} tem arquivos que não são da montagem. Olhe antes de apagar.")
        cmd = [sys.executable, "-I", str(self.tools / "forge_objects.py"), "build", str(dat), str(spr), str(out)] + ([] if view["pair"]["fits"] else ["--trial"])

        def run(rec: JobRecord) -> None:
            for left in out.parent.glob("forge_objects_*"):  # the work folder of a build that was cancelled
                if left.is_dir() and not left.is_symlink():
                    shutil.rmtree(left, ignore_errors=True)
            rc, text = self.jobs.run_command(rec, cmd, cwd=str(self.repo), timeout=1800)
            rec.output = text[-12000:]
            rec.result = {"trial": self.trial(), "fits": view["pair"]["fits"]}
            rec.status = "canceled" if rec.cancel_requested else "passed" if rc == 0 else "failed"

        return self.jobs.start(kind="objects:build", label=f"Montar o par {view['lots'][-1]['pair']}", runner=run, assignee="forge-pair")
