"""Sprite and tile maker (O1144): the owner says in words what to draw, the Gemini image model answers with one picture of several designs, and
the code here cuts, measures and fits them to the game: items, decoration, floors (with their 12 edges) and walls.

What leaves the computer: our words and, for items and decoration when asked, a style sheet of OWN_ART through gemini_redraw.send_ref and its guard.
Floors and walls send words alone. An answer the owner made on the model's own page is taken too (`take`), and costs nothing here.
What it learns: the light and the number of colours of our own committed pieces (OURS below), the palettes of our sets, and the pieces the owner
keeps, which count three times. Nothing of the pair, of a pack or of a library is read, so no number of theirs reaches a request.
Floors and walls are made of a texture: the code closes it on itself and builds edges and wall pieces, so they always join (core/maker_art.py).

A run lives in out/maker/ID: run.json, ref.png, answer.png, cut/N.png (as cut) and opt/N.png (as fitted). Keeping one puts it in the open lot of the
assembler (O1075); a floor or a wall also becomes a brush of the map editor."""
from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from .atelier_store import SIDE_EN, SIDE_PT, AtelierStore, key_of
from .config import ForgeConfig, ensure_under
from .jobs import JobManager, JobRecord
from .refine_store import MEASURE, RefineError, RefineStore

ART = "client/tools/sprites/art_import"
ID_RE = re.compile(r"^[0-9a-f]{10}$")
MAX_WORDS, MAX_PROMPT = 600, 6000
TONES, TONE_STEP = 40, 2.0  # colours of a texture, and how near two may be: its stones differ by a tint alone
TEXTURE = 80  # px asked of a floor or a wall; 64 stay, the rest closes it
# grid: designs a side; px: the most a piece may take at each size in tiles; craft: the bar of docs/SPRITE_CRAFT.md
KINDS: Dict[str, Dict[str, Any]] = {
    "item": {"label": "Item", "grid": 3, "sizes": {1: 30}, "craft": "item", "ref": True, "hint": "Ex.: adaga de osso com fio de brasa"},
    "decor": {"label": "Decoração", "grid": 3, "sizes": {1: 30, 2: 62, 3: 94}, "craft": "decor_small", "ref": True, "hint": "Ex.: altar de pedra rachada com velas roxas"},
    "ground": {"label": "Chão com bordas", "grid": 2, "sizes": {1: 64}, "craft": "ground", "ref": False, "hint": "Ex.: lajes de cripta com musgo escuro"},
    "wall": {"label": "Parede", "grid": 2, "sizes": {1: 64}, "craft": "wall", "ref": False, "hint": "Ex.: tijolos negros com veios de brasa"},
}
VIEW = ("Oblique 45 degree view from above, the front aligned horizontally and the depth going up and to the left, light from the upper left. Crisp black pixel outlines, "
        "dark high contrast clustered shading, hard square pixels, no antialiasing, a few bright highlight pixels on the lit upper left side.")
PLAIN = "Dark fantasy, low key body colours with one saturated accent colour. No text, no letters, no frames, no grid lines."
ASK = {
    "item": "Create one square pixel art atlas of RPG inventory icons, an exact {g} x {g} evenly spaced grid of {n} separate designs on flat magenta #FF00FF, one icon centred in each cell with wide empty "
            "margins. Every icon is drawn on a 32 x 32 pixel grid and is at most {px} pixels wide and {px} pixels tall. All of them are different designs of this: {words}.",
    "decor": "Create one square pixel art sheet of RPG map objects, an exact {g} x {g} evenly spaced grid of {n} separate designs on flat magenta #FF00FF, one object centred in each cell with wide empty "
             "margins. Every object is about {px} pixels wide or tall and never more, all drawn at the same pixel size. No ground and no shadow outside the object. All of them are different designs of this: {words}.",
    "ground": "Create one square pixel art sheet with exactly {n} square floor textures in a {g} x {g} grid, with wide flat magenta #FF00FF gaps between them and round them. Each texture is a square of {px} x {px} "
              "pixels, seen straight from above, flat, without perspective, evenly lit, and the pattern goes on past every side, so it has no border, no frame and no centre piece. Small detail that reads "
              "at 32 pixels a tile. They are {n} different designs of this floor: {words}.",
    "wall": "Create one square pixel art sheet with exactly {n} square wall textures in a {g} x {g} grid, with wide flat magenta #FF00FF gaps between them and round them. Each texture is a square of {px} x {px} "
            "pixels: the face of a wall seen straight from the front, flat, without perspective, evenly lit, and the pattern goes on past every side, so it has no base, no top, no border and no frame. "
            "Bricks or stones 8 to 16 pixels long. They are {n} different designs of this wall: {words}.",
}
# our own committed pieces each kind is measured on: PixelLab and code art made for us and the owner's sets, never the pair
OURS: Dict[str, List[str]] = {"item": ["gear_sets/*.png"], "decor": ["crypt_kit/*.png", "nb3_tests/tutorial_cenario/pieces/*.png", "chest_looks/ref/*.png"], "ground": [], "wall": []}
OUR_LOTS = {"decor": ("decor", "solid"), "ground": ("ground",), "wall": ("tall",)}  # and our objects of the assembler drawn by code or from our words
KEPT_WEIGHT = 3


class MakerStore:
    def __init__(self, cfg: ForgeConfig, refine: RefineStore, atelier: AtelierStore, jobs: JobManager) -> None:
        self.cfg, self.refine, self.atelier, self.objects, self.jobs, self.repo = cfg, refine, atelier, atelier.objects, jobs, cfg.resolved_repo_dir()
        self.lock, self.busy, self._ours = threading.RLock(), set(), {}  # type: threading.RLock, set, Dict[str, Any]

    # ---------------------------------------------------------------- tools and files
    @property
    def gr(self) -> Any:
        return self.refine.gr

    @property
    def art(self) -> Any:
        self.gr  # says what is missing when numpy or Pillow is
        from . import maker_art
        return maker_art

    @property
    def root(self) -> Path:
        return self.cfg.out_dir() / "maker"

    def _dir(self, rid: Any) -> Path:
        if not ID_RE.match(str(rid)):
            raise KeyError("Criação desconhecida.")
        return ensure_under(self.root / str(rid), self.root)

    def _read(self, rid: Any) -> Dict[str, Any]:
        try:
            return json.loads((self._dir(rid) / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise KeyError("Criação desconhecida.") from exc

    def _write(self, run: Dict[str, Any]) -> Dict[str, Any]:
        path = self._dir(run["id"]) / "run.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
        return run

    def _public(self, run: Dict[str, Any]) -> Dict[str, Any]:
        return {**run, "busy": run["id"] in self.busy, "answered": (self._dir(run["id"]) / "answer.png").is_file()}

    # ---------------------------------------------------------------- what we learn from
    def _kept(self, kind: str) -> List[Dict[str, Any]]:
        try:
            rows = json.loads((self.root / "kept.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [r for r in rows if r.get("kind") == kind]

    def _pictures(self, kind: str) -> List[Any]:
        """our own pieces of a kind, one picture each"""
        gr, base, out = self.gr, self.repo / ART, []
        for pattern in OURS[kind]:
            for path in sorted(base.glob(pattern)):
                a = gr.load(str(path))
                out += [a[y:y + 32, x:x + 32] for y in range(0, a.shape[0], 32) for x in range(0, a.shape[1], 32)] if kind == "item" else [a]
        lots = self.objects._read()["lots"] if (self.objects.root / "objects.json").is_file() else []
        for o in (o for q in lots for o in q["objects"]):
            path = self.objects.root / f"{o['key']}.png"
            if o.get("kind") in OUR_LOTS.get(kind, ()) and o["w"] <= 3 and "recipe" not in o and path.is_file():
                out.append(gr.load(str(path))[:o["h"] * 32, :o["w"] * 32])
        return [a for a in out if (a[..., 3] > 0).sum() >= 60]

    def learned(self, kind: str) -> Dict[str, Any]:
        """the usual numbers of our pieces of this kind, the kept ones counted three times"""
        if kind not in self._ours:
            rows = [self.art.numbers(a) for a in self._pictures(kind)]
            self._ours[kind] = [r for r in rows if r]
        kept = [r["numbers"] for r in self._kept(kind) if r.get("numbers")]
        return {"pieces": len(self._ours[kind]), "kept": len(kept), "want": self.art.typical(self._ours[kind] + kept * KEPT_WEIGHT)}

    def palettes(self) -> List[Dict[str, Any]]:
        """colours to ask for: our seven sets, our two realms and crypt, and what the owner kept"""
        path = self.repo / "client" / "tools" / "sprites" / "style_palettes.json"
        themes = json.loads(path.read_text(encoding="utf-8"))["themes"] if path.is_file() else {}
        name = {"cinderwrought": "Fogo e brasa", "wyrmscale": "Dragão verde", "rimewraith": "Gelo espectral", "azurevigil": "Azul e ouro", "bloodmoon": "Carmim e sangue", "gildcrown": "Ouro", "blightfang": "Veneno escuro"}
        out = [{"key": k, "label": name.get(k, k), "words": t["words"], "colours": self._ramp(t["palette"], t["counts"])} for k, t in themes.items()]
        seen = set()
        for r in [r for kind in KINDS for r in self._kept(kind)][::-1]:
            if r["id"] not in seen and len(seen) < 12:
                seen.add(r["id"])
                out.append({"key": "kept_" + r["id"], "label": r["name_pt"], "words": "", "colours": r["colours"], "kept": True})
        return out

    @staticmethod
    def _ramp(palette: List[str], counts: List[int], n: int = 10) -> List[str]:
        """n colours that cover a set's palette, dark to bright, each the most used of its stretch"""
        rows = list(zip(palette, counts))
        size = max(1, len(rows) / n)
        parts = [rows[int(i * size):int((i + 1) * size)] for i in range(n)]
        return [max(p, key=lambda q: q[1])[0].lstrip("#") for p in parts if p]

    def view(self) -> Dict[str, Any]:
        gr, runs = self.gr, []
        for p in self.root.glob("*/run.json") if self.root.is_dir() else []:
            try:
                runs.append(self._public(json.loads(p.read_text(encoding="utf-8"))))
            except (OSError, ValueError, KeyError):
                continue
        runs.sort(key=lambda r: -r["ts"])
        kinds = [{"key": k, "label": v["label"], "designs": v["grid"] ** 2, "sizes": list(v["sizes"]), "ref": v["ref"], "hint": v["hint"], "learned": self.learned(k)} for k, v in KINDS.items()]
        return {"kinds": kinds, "palettes": self.palettes(), "runs": runs[:40], "model": gr.MODEL, "key_ready": self.refine.key_ready(), "key_env": gr.KEY_ENV}

    # ---------------------------------------------------------------- the request
    def _style_specs(self, kind: str, palette: str) -> List[str]:
        """the frames of the style sheet: a set of ours for items, our two chests for decoration (the sheet the tutorial proved)"""
        base = self.repo / ART
        if kind == "item":
            path = base / "gear_sets" / f"{palette}.png"
            path = path if path.is_file() else base / "gear_sets" / "cinderwrought.png"
            a, out = self.gr.load(str(path)), []
            for y in range(0, a.shape[0], 32):  # one of each row first, so the sheet shows different things
                cells = [x for x in range(0, a.shape[1], 32) if (a[y:y + 32, x:x + 32, 3] > 0).sum() > 60]
                out += [f"{path}@{x},{y},32,32" for x in cells[:2]]
            return out[:9]
        return [str(p) for p in sorted((base / "chest_looks" / "ref").glob("*.png"))][:9]

    def prompt(self, kind: str, words: str, size: int, palette: Optional[Dict[str, Any]], ref: bool) -> str:
        k, want = KINDS[kind], self.learned(kind)["want"]
        px = TEXTURE if kind in ("ground", "wall") else k["sizes"][size]
        lines = [ASK[kind].format(g=k["grid"], n=k["grid"] ** 2, px=px, words=words)]
        lines.append(VIEW if kind in ("item", "decor") else "Crisp clustered pixel shading, hard square pixels, no antialiasing, no blur.")
        if ref:
            lines.append("The picture sent with this is our own style guide: take its pixel size, outline, shading and light, and never copy the things it shows.")
        if want:
            lines.append(f"About {int(min(24, want['colours']))} colours in each design.")
        if palette:
            lines.append("Colours, dark to bright: " + ", ".join("#" + c for c in palette["colours"]) + ".")
        return "\n".join(lines + [PLAIN])

    def draft(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the words and the style sheet of a new creation; nothing is sent"""
        kind = str(body.get("kind") or "")
        if kind not in KINDS:
            raise RefineError("Escolha o que criar.")
        words = " ".join(str(body.get("words") or "").split()).rstrip(".")[:MAX_WORDS]
        if len(words) < 3:
            raise RefineError("Descreva o que você quer.")
        size = int(body.get("size") or 0)
        size = size if size in KINDS[kind]["sizes"] else list(KINDS[kind]["sizes"])[0]
        palette = next((p for p in self.palettes() if p["key"] == body.get("palette")), None)
        ref = bool(body.get("ref")) and KINDS[kind]["ref"]
        rid = uuid.uuid4().hex[:10]
        folder = self._dir(rid)
        folder.mkdir(parents=True)
        try:
            if ref:
                specs = self._style_specs(kind, str(body.get("palette") or ""))
                self.gr.write_ref(str(folder / "ref.png"), specs, grid=3, cell=40 if kind == "item" else 128, repo=str(self.repo), one_dir="south")
                bad = self.gr.provenance_problems(str(folder / "ref.png"), str(self.repo))
                if bad:
                    raise RefineError("A folha de estilo só leva arte nossa igual à do projeto: " + bad[0])
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        run = {"id": rid, "ts": int(time.time()), "kind": kind, "words": words, "size": size, "palette": palette["key"] if palette else "", "colours": palette["colours"] if palette else [], "ref": ref, "model": self.gr.MODEL,
               "prompt": self.prompt(kind, words, size, palette, ref), "sent": 0, "by": "", "options": [], "light": True, "snap": False, "kept": {}}
        return self._public(self._write(run))

    def _start(self, rid: str) -> None:
        with self.lock:
            if rid in self.busy:
                raise RefineError("Esta criação já está em andamento.")
            self.busy.add(rid)

    def send(self, body: Dict[str, Any]) -> Any:
        """one paid picture; `pay` is the number of pictures the person agreed to"""
        run = self._read(body.get("id"))
        if body.get("pay") != 1:
            raise RefineError("Confirme o envio de 1 imagem.")
        if not self.refine.key_ready():
            raise RefineError(f"Falta a chave do gerador. Defina {self.gr.KEY_ENV} no ambiente e abra a Forge de novo. A Forge não pede nem guarda a chave.")
        text = str(body.get("prompt") or run["prompt"]).strip()
        if not text or len(text) > MAX_PROMPT:
            raise RefineError("O pedido está vazio ou longo demais.")
        self._start(run["id"])
        run["prompt"] = text
        self._write(run)

        def go(rec: JobRecord) -> None:
            try:
                rec.output = "Gerando"
                self._ask(run["id"])
                rec.output = "Cortando"
                self._cut(run["id"])
                rec.output = "Pronto. Escolha o que guardar."
            finally:
                self.busy.discard(run["id"])
        return self.jobs.start(kind="sprite_maker", label=f"criar: {run['words'][:40]}", runner=go, assignee="gemini")

    def _ask(self, rid: str) -> None:
        gr, run, folder = self.gr, self._read(rid), self._dir(rid)
        kw: Dict[str, Any] = {k: v for k, v in (("opener", self.refine.opener), ("log", self.refine.log)) if v}
        try:
            raw = gr.send_ref(str(folder / "ref.png"), run["prompt"], repo=str(self.repo), **kw) if run["ref"] else gr.send_words(run["prompt"], **kw)
        except SystemExit as exc:  # the tool's own refusal
            raise RefineError(str(exc)) from exc
        except OSError as exc:
            raise RefineError(f"O gerador não respondeu: {exc}") from exc
        run["sent"] += 1  # paid from here on, whatever comes next
        run["by"] = "api"
        self._write(run)
        (folder / "answer.png").write_bytes(raw)

    def take(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """an answer the owner made on the model's own page with this prompt"""
        from PIL import Image
        run = self._read(body.get("id"))
        try:
            raw = base64.b64decode(str(body.get("png") or "").split(",")[-1], validate=True)
            im = Image.open(io.BytesIO(raw))
            if im.format not in ("PNG", "JPEG", "WEBP") or not 256 <= min(im.size) or max(im.size) > 4096 or abs(im.size[0] - im.size[1]) > max(im.size) * 0.02:
                raise ValueError
            im = im.convert("RGB")
        except Exception as exc:
            raise RefineError("Escolha a imagem quadrada que o gerador devolveu, de 256 a 4096 px.") from exc
        self._start(run["id"])
        try:
            im.save(self._dir(run["id"]) / "answer.png", "PNG")
            run["by"] = "page"
            self._write(run)
            return self._public(self._cut(run["id"]))
        finally:
            self.busy.discard(run["id"])

    # ---------------------------------------------------------------- from the answer to pieces
    def _piece(self, cell: Any, most: int) -> Any:
        """one design at our pixel size: at the size it was drawn, or smaller when that is over the size asked for"""
        self.gr  # puts the sprite tools on the path
        import ai_sheet_cells as SC
        gr = self.gr
        block, px, py, n = SC.find_block(cell)
        a = gr.sample(cell, block, (px, py), n)
        side = self._side(a)
        if side > most:
            block = block * side / most
            for _ in range(4):
                a = gr.sample(cell, block, (0.0, 0.0), int(max(cell.shape[:2]) / block))
                if self._side(a) <= most:
                    break
                block *= 1.03
        if not a[..., 3].any():
            return None
        a, rgb, lab = gr.reduce_sheet(a, SC.COLOURS)
        a, _fringe = SC.drop_fringe(gr.art_pass(a, rgb, lab))
        return a if (a[..., 3] > 0).sum() >= 24 else None

    @staticmethod
    def _side(a: Any) -> int:
        import numpy as np
        ys, xs = np.nonzero(a[..., 3])
        return int(max(ys.max() - ys.min(), xs.max() - xs.min())) + 1 if len(ys) else 0

    def _texture(self, cell: Any) -> Any:
        """one closed 64 x 64 texture out of a cell"""
        import numpy as np
        self.gr  # puts the sprite tools on the path
        import ai_sheet_cells as SC
        gr, art = self.gr, self.art
        key = gr.CL.key_mask(cell[..., :3].astype(int))
        ys, xs = np.nonzero((~key).mean(1) > 0.5)[0], np.nonzero((~key).mean(0) > 0.5)[0]
        if len(ys) < 64 or len(xs) < 64:
            return None
        cut = cell[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
        trim = max(2, min(cut.shape[:2]) // 60)  # the rim the magenta bled into
        cut = cut[trim:-trim, trim:-trim]
        block, px, py, n = SC.find_block(cut)
        need, least = art.SIDE + art.OVER, min(cut.shape[:2])
        if not need <= least / block - 1 <= 128:  # drawn coarser or finer than asked: read it at our size
            block, px, py = least / TEXTURE, 0.0, 0.0
            n = TEXTURE
        a = gr.sample(cut, block, (px, py), n)
        rows, cols = int((cut.shape[0] - py) // block), int((cut.shape[1] - px) // block)
        a = a[:rows, :cols]
        if min(a.shape[:2]) < need:
            return None
        hole = a[..., 3] == 0
        if hole.any():  # a key pixel inside a texture: the usual colour round it
            a[hole, :3] = np.median(a[~hole][:, :3], 0) if (~hole).any() else 0
        a[..., 3] = 255
        rgb, lab = gr.PG.reduce_colours(a.reshape(-1, 4)[:, :3], TONES, TONE_STEP)
        return art.seamless(gr.to_palette(a, rgb, lab)[..., :3])

    def _cut(self, rid: str) -> Dict[str, Any]:
        import numpy as np
        self.gr  # puts the sprite tools on the path
        import ai_sheet_cells as SC
        from PIL import Image
        gr, run, folder = self.gr, self._read(rid), self._dir(rid)
        k = KINDS[run["kind"]]
        cells = SC.cells(np.array(Image.open(folder / "answer.png").convert("RGBA")), k["grid"])
        shutil.rmtree(folder / "cut", ignore_errors=True)
        got = 0
        for n, cell in enumerate(cells):
            if run["kind"] in ("ground", "wall"):
                a = self._texture(cell)
                a = None if a is None else np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])
            else:
                a = self._piece(cell, k["sizes"][run["size"]])
            if a is not None:
                gr.save(a, str(folder / "cut" / f"{n}.png"))
                got += 1
        if not got:
            raise RefineError("Não achei nenhuma peça na resposta. O fundo precisa ser magenta liso, com espaço entre as peças.")
        run["kept"] = {}
        return self._fit(run)

    def _place(self, a: Any, size: int) -> Any:
        """a design where the client draws it: one tile centred, more tiles at the bottom right"""
        import numpy as np
        ys, xs = np.nonzero(a[..., 3])
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        h, w = a.shape[:2]
        side = max(32, min(size * 32, -(-(max(h, w) + 1) // 32) * 32))
        out = np.zeros((side, side, 4), np.uint8)
        y, x = side - 1 - h, (side - w) // 2 if side == 32 else side - 1 - w
        out[max(0, y):max(0, y) + h, max(0, x):max(0, x) + w] = a
        return out

    def _fit(self, run: Dict[str, Any]) -> Dict[str, Any]:
        """the free step: our light, the chosen colours, the place in the tile, the measures"""
        gr, art, folder = self.gr, self.art, self._dir(run["id"])
        want = self.learned(run["kind"])["want"]
        shutil.rmtree(folder / "opt", ignore_errors=True)
        run["options"] = []
        for path in sorted((folder / "cut").glob("*.png"), key=lambda p: int(p.stem)):
            a = gr.load(str(path))
            if run["light"]:
                a = art.relight(a, want)
            if run["snap"] and run["colours"]:
                a = self._snap(a, run["colours"])
            if run["kind"] not in ("ground", "wall"):
                a = self._place(a, run["size"])
            gr.save(a, str(folder / "opt" / path.name))
            run["options"].append({"n": int(path.stem), "side": int(a.shape[0]), **self._judge(run["kind"], a)})
        return self._write(run)

    def _snap(self, a: Any, colours: List[str]) -> Any:
        """every pixel to the ramp of the asked colours, the darkest of the piece to its first and the brightest to its last, three steps between two"""
        import numpy as np
        ramp = np.array([[int(c[i:i + 2], 16) for i in (0, 2, 4)] for c in colours], float)
        ramp = ramp[np.argsort(self.art.luma(ramp))]
        out, on = a.copy(), a[..., 3] > 0
        y = self.art.luma(a[on][:, :3])
        lo, hi = np.percentile(y, (3, 99))
        at = np.rint(np.clip((y - lo) / max(hi - lo, 1), 0, 1) * (len(ramp) - 1) * 3) / 3
        out[on, :3] = np.rint(np.stack([np.interp(at, np.arange(len(ramp)), ramp[:, k]) for k in range(3)], -1)).astype(np.uint8)
        return out

    def _judge(self, kind: str, a: Any) -> Dict[str, Any]:
        """how many craft measures are in the band and which are not, and the seam of a texture"""
        self.gr
        import craft_check as CC
        craft = KINDS[kind]["craft"] if a.shape[0] == 32 or kind != "decor" else "decor_large"
        pic = self.art.wall(a[..., :3], "h") if kind == "wall" else a[:32, :32] if kind == "ground" else a
        res = CC.measure([pic], craft)
        rows = CC.check(res, craft, CC.load_bar()) if res else []
        off = [str(r[0]) for r in rows if not r[4]]
        out = {"good": len(rows) - len(off), "of": len(rows), "off": [MEASURE.get(m.split("=")[0], m) for m in off]}
        if kind in ("ground", "wall"):
            out["seam"] = round(self.art.seam(a[..., :3]), 2)
        return out

    def finish(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the free step again with other choices"""
        run = self._read(body.get("id"))
        if not (self._dir(run["id"]) / "cut").is_dir():
            raise RefineError("Ainda não há resposta para ajustar.")
        run["light"], run["snap"] = bool(body.get("light")), bool(body.get("snap"))
        if "palette" in body:
            p = next((p for p in self.palettes() if p["key"] == body["palette"]), None)
            run["palette"], run["colours"] = (p["key"], p["colours"]) if p else ("", [])
        return self._public(self._fit(run))

    # ---------------------------------------------------------------- pictures
    def _option(self, rid: Any, n: Any) -> Any:
        path = self._dir(rid) / "opt" / f"{int(n)}.png"
        if not path.is_file():
            raise KeyError("Opção desconhecida.")
        return self.gr.load(str(path))

    def picture(self, rid: str, name: str) -> bytes:
        if not re.match(r"^(ref|answer|opt/\d{1,2})$", str(name)):
            raise KeyError("Figura desconhecida.")
        path = self._dir(rid) / f"{name}.png"
        if not path.is_file():
            raise KeyError("Figura desconhecida.")
        return path.read_bytes()

    def _floor(self) -> Any:
        """our own dark floor under a preview"""
        path = self.objects.root / "ab_floor.png"
        import numpy as np
        return self.gr.load(str(path))[:32, :32, :3] if path.is_file() else np.full((32, 32, 3), 34, np.uint8)

    def _edges(self, a: Any, seed: int = 1) -> List[Any]:
        rec = self.atelier.rec
        return [rec.edge(a[:32, :32], {"piece": p, "seed": seed, "rough": 2, "wide": 9}) for p in rec.PIECES]

    def scene(self, rid: str, n: Any) -> bytes:
        """the option in use: on a floor, a patch of ground with its edges, or a room"""
        import numpy as np
        run, a, art, floor = self._read(rid), self._option(rid, n), self.art, self._floor()
        if run["kind"] == "wall":
            out = art.room({k: art.wall_sheet(a[..., :3], k) for k in art.SHAPES}, floor)
        else:
            out = np.tile(floor, (7, 9, 1))
            if run["kind"] == "ground":
                self._patch(out, a)
            else:
                s = a.shape[0]
                for x, y in ((4, 4), (7, 5)) if s == 32 else ((5, 4),):
                    spot = out[(y + 1) * 32 - s:(y + 1) * 32, (x + 1) * 32 - s:(x + 1) * 32]
                    on = a[..., 3] > 0
                    spot[on] = a[on][:, :3]
        from PIL import Image
        buf = io.BytesIO()
        Image.fromarray(out).save(buf, "PNG")
        return buf.getvalue()

    def _patch(self, out: Any, a: Any) -> None:
        """an uneven patch of the ground with its edges, by the places the area generator lays them"""
        rows = (".........", "..###....", ".#####.#.", ".#######.", "..#.####.", ".....##..", ".........")
        on = lambda x, y: 0 <= y < 7 and 0 <= x < 9 and rows[y][x] == "#"  # noqa: E731
        edge = dict(zip(self.atelier.rec.PIECES, self._edges(a)))
        for y in range(7):
            for x in range(9):
                spot = out[y * 32:y * 32 + 32, x * 32:x * 32 + 32]
                if on(x, y):
                    spot[:] = a[(y % 2) * 32:(y % 2) * 32 + 32, (x % 2) * 32:(x % 2) * 32 + 32, :3]
                    continue
                n, e, s, w = on(x, y - 1), on(x + 1, y), on(x, y + 1), on(x - 1, y)
                bends = [k for k, p, q in (("dnw", n, w), ("dne", n, e), ("dse", s, e), ("dsw", s, w)) if p and q]
                in_bend = {c for b in bends for c in b[1:]}
                lay = bends + [k for k, p in zip("nesw", (n, e, s, w)) if p and k not in in_bend]
                lay += [k for k, p, q, r in (("cnw", n, w, on(x - 1, y - 1)), ("cne", n, e, on(x + 1, y - 1)), ("csw", s, w, on(x - 1, y + 1)), ("cse", s, e, on(x + 1, y + 1))) if r and not p and not q]
                for k in lay:
                    m = edge[k][..., 3] > 0
                    spot[m] = edge[k][m][:, :3]

    # ---------------------------------------------------------------- keeping
    def keep(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """an option into the open lot of the assembler; a floor and a wall become a brush too"""
        run, n = self._read(body.get("id")), int(body.get("n") or 0)
        a, kind, art = self._option(run["id"], n), run["kind"], self.art
        name, pt = (" ".join(str(body.get(k) or "").split()) for k in ("name", "name_pt"))
        if not name or not pt:
            raise RefineError("Dê um nome em português e um em inglês.")
        if str(n) in run["kept"]:
            raise RefineError(f"Esta opção já foi guardada como {run['kept'][str(n)]}.")
        key = key_of(name)[:28]
        origin = "Gemini, texto nosso: " + re.sub(r'["<>&\r\n]', "", run["words"])[:80]
        spec = lambda sheet, **f: {"fields": {"cat": "item", "w": 1, "h": 1, "frames": [1], "ms": [120], "patterns": [1, 1], "offset": [0, 0], "from": origin, **f},  # noqa: E731
                                   "png": base64.b64encode(self.objects._png(sheet)).decode(), "ours": True}
        if kind == "ground":
            tiles = [a[y * 32:y * 32 + 32, x * 32:x * 32 + 32] for y in range(2) for x in range(2)]
            import numpy as np
            speed, solid = min(1000, max(1, int(body.get("speed") or 150))), body.get("solid") is True
            specs = [spec(np.concatenate(tiles, 0), key=f"{key}_g1", name=name, name_pt=pt, kind="void" if solid else "ground", patterns=[2, 2], speed=speed, minimap=self.atelier._minimap(a))]
            specs += [spec(e, key=f"{key}_{p}", name=f"{name} edge, {SIDE_EN[p]}", name_pt=f"borda de {pt}, {SIDE_PT[p]}", kind="border", minimap=self.atelier._minimap(a))
                      for p, e in zip(self.atelier.rec.PIECES, self._edges(a, int(body.get("seed") or 1)))]
            make = lambda ids: {"grounds": {"items": [[ids[0], 1]], "z": 3000, "solid": solid, "group": "Minhas", "custom": True, "friends": [], "borders": [{"align": "outer", "border": pt.lower(), "to": "*"}]}, "borders": ids[1:]}  # noqa: E731
            res = self.atelier.keep_brush(pt.lower(), specs, make)
        elif kind == "wall":
            words = {"h": ("running west to east", "de oeste a leste"), "v": ("running north to south", "de norte a sul"), "corner": ("corner", "canto"), "pole": ("post", "poste")}
            specs = [spec(art.wall_sheet(a[..., :3], k), key=f"{key}_{k}", name=f"{name}, {en}", name_pt=f"{pt}, {br}", kind="tall", w=2, h=2, patterns=list(art.SHAPES[k])) for k, (en, br) in words.items()]
            doors = self.atelier.editor.catalog().get("pieces") or {}
            make = lambda ids: {"walls": {"horizontal": [[ids[0], 1]], "vertical": [[ids[1], 1]], "corner": [[ids[2], 1]], "pole": [[ids[3], 1]], "custom": True, "door": {"h": doors.get("door_h"), "v": doors.get("door_v")}}}  # noqa: E731
            res = self.atelier.keep_brush(pt.lower(), specs, make)
        else:
            want = str(body.get("as") or ("pickup" if kind == "item" else "solid"))
            if want not in (("pickup", "stack") if kind == "item" else ("decor", "solid", "tall", "top", "wall")):
                raise RefineError("Escolha como a peça funciona no mapa.")
            t = a.shape[0] // 32
            more = {"weight": min(1000000, max(1, int(body.get("weight") or 100)))} if kind == "item" else {}
            res = self.objects.save(spec(a, key=key, name=name, name_pt=pt, kind=want, w=t, h=t, **more))
        run["kept"][str(n)] = pt
        self._write(run)
        self._remember({"id": f"{run['id']}{n}", "kind": kind, "name_pt": pt, "words": run["words"], "numbers": art.numbers(a), "colours": art.main_colours([a], 10, self.gr.PG.reduce_colours), "key": key})
        return {**res, "run": self._public(run)}

    def _remember(self, row: Dict[str, Any]) -> None:
        with self.lock:
            path = self.root / "kept.json"
            try:
                rows = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                rows = []
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps([r for r in rows if r["id"] != row["id"]] + [row], ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, path)

    def forget(self, entry: Dict[str, Any]) -> None:
        """an undone keep: the option is free again and no longer teaches"""
        gone = {Path(f["path"]).stem for f in entry.get("files") or [] if not f.get("existed")}
        with self.lock:
            path = self.root / "kept.json"
            try:
                rows = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return
            out = [r for r in rows if not gone & {r["key"], r["key"] + "_g1", r["key"] + "_h"}]
            for r in rows:
                if r not in out:
                    try:
                        run = self._read(r["id"][:10])
                        run["kept"].pop(r["id"][10:], None)
                        self._write(run)
                    except KeyError:
                        pass
            if len(out) != len(rows):
                path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    def drop(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """throws a creation away; what was kept stays in the lot"""
        run = self._read(body.get("id"))
        if run["id"] in self.busy:
            raise RefineError("Espere o envio terminar.")
        shutil.rmtree(self._dir(run["id"]))
        return {"ok": True}


__all__ = ["KINDS", "MakerStore"]
