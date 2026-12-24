"""Sprite refinement that runs (O1088): the tab Sprites asks for a change, sees the request and what it costs in pictures, sends it, and
compares before and after. Two ways:

  - `code`: our own drawing rules on the frames, on this computer, free (specks, outline, palette, the lean, a breath);
  - `redraw`: the Gemini image model through client/tools/sprites/gemini_redraw.py and nothing else, so its guard decides what may
    leave the machine (only our committed art of OWN_ART, held to HEAD pixel for pixel). One sheet a direction (docs/FORGE.md 3.8.1,
    3.8.2), the south first as the pilot.

A run lives in out/refine/ID: run.json, the sheets, the answers, the cut frames and `result`. Nothing of the repository changes except the
request log gemini_redraw.send_ref writes. Accepting copies the result to out/refined/SLUG, a sprite of the catalog; the assembler (O1075)
takes it from there into a pair. The key is a credential of the environment: the page never asks for it and never sees it."""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .config import ForgeConfig, ensure_under
from .jobs import JobManager, JobRecord
from .sprite_studio_store import COL_MAP_CLASS_REDRAW, DIR_NAMES, DIRS, REFINEMENT_SHORTCUTS, SLUG_RE

WORD = {"N": "norte", "E": "leste", "S": "sul", "W": "oeste"}
IN_PT = {DIR_NAMES[d]: w for d, w in WORD.items()}
ID_RE = re.compile(r"^[0-9a-f]{10}$")
PILOT = "S"  # the direction that shows the face goes first
MAX_PROMPT = 6000
GRID = 4
KEEP = ("Redraw the same figure as the reference sheet: same pose, same frames, same size, same place in each cell, same feet line, same light from the "
        "upper left and same pixel grid, on the same flat magenta #FF00FF. Keep the camera angle of every frame exactly as drawn. Never mirror a frame and "
        "never move it in its cell. The held things stay in the hand, whole and the same size, in every frame.")
FACES = {
    "N": "Every frame faces north, away from the viewer: only the back of the head and the back of the body, no eyes and no face.",
    "E": "Every frame faces east, to the right: the face and the eyes are seen.",
    "S": "Every frame faces south, to the viewer: the face and the eyes are seen.",
    "W": "Every frame faces west, away to the left: the back of the head seen from its side, at most one eye pixel at the left edge.",
}
# what a shortcut asks of the model, in our words
ASKS = {
    "hair_silhouette": "Give the hair and the outline of the figure a cleaner, more readable shape.",
    "face_eyes": "Redraw the face, the eyes and what is worn on the head more clearly.",
    "shading_folds": "Improve the shading and the folds of the cloth: few clear shades, cool shadows, warm lights.",
    "arms_posture": "Correct the arms and the hands so that they join the body naturally.",
    "outfit_seams": "Improve the clothes: clearer materials, seams and colours.",
    "anim_stand_walk": "Make the legs and the arms of the walk read clearly from frame to frame.",
    "stray_pixels": "No loose pixels around the figure.",
    "cinders_clip": "The whole figure stays inside its cell, nothing is cut at an edge.",
    "cinders_weapon_lock": "The weapon or staff is held by the same hand in every frame, whole and the same length.",
    "cinders_rim_light": "A dark outline all round, light from the upper left.",
    "cinders_facing_fix": "Correct which way the head looks, as said below for this direction.",
    "cinders_north_back": "Seen from behind there is no eye and no face at all.",
}
# the rules by code, in the order they run
CODE: List[Dict[str, str]] = [
    {"id": "stray_pixels", "label": "Tirar pixels soltos e tapar furinhos"},
    {"id": "cinders_lean", "label": "Inclinar para o ângulo do jogo", "hint": "Só para bicho ou coisa desenhada reta. Figura de gente se redesenha."},
    {"id": "outline", "label": "Contorno escuro em toda a volta", "hint": "Escurece as bordas claras com as cores escuras da própria sprite."},
    {"id": "tone", "label": "Sombra fria e luz quente"},
    {"id": "palette", "label": "Reduzir para 40 cores"},
    {"id": "breath", "label": "Refazer a respiração parada, 4 quadros"},
]
CODE_IDS = tuple(c["id"] for c in CODE)
NEW_COLOUR = 0.02  # the share of a redrawn direction far from every colour of the kept ones that makes it a new colour
NEW_SHADES = 10  # the shades a new colour may bring
LEAN_TOP = 22  # px: a direction made to lean by code stops here, the top of the sweet spot (docs/SPRITE_STYLE.md)
# the craft measures (craft_check.py) as the page says them
MEASURE = {
    "art_h": "altura", "cluster": "tamanho das manchas de cor", "colour_density": "quantidade de cores", "dither": "pontilhado", "flat_runs": "áreas lisas demais", "hue_turn": "cor da sombra igual à da luz",
    "lean": "inclinação", "lit_x": "luz do lado errado", "lone": "pixels sozinhos", "luma_p95": "falta de brilho", "margin_b": "espaço embaixo", "margin_r": "espaço à direita", "noise": "contraste entre pixels vizinhos",
    "outline_black": "contorno preto demais", "ramp_main": "poucos tons por cor", "rim_dark": "contorno fraco", "sat_mean": "saturação", "specks": "pontos soltos",
}


class RefineError(ValueError):
    pass


class RefineStore:
    def __init__(self, cfg: ForgeConfig, studio: Any, jobs: JobManager) -> None:
        self.cfg, self.studio, self.jobs, self.repo = cfg, studio, jobs, cfg.resolved_repo_dir()
        self.lock, self.opener, self.log = threading.RLock(), None, None  # the last two stand in for the service in tests
        self.busy: set[str] = set()

    # ---------------------------------------------------------------- the tools
    @property
    def gr(self) -> Any:
        tools = str(self.repo / "client" / "tools" / "sprites")
        if tools not in sys.path:
            sys.path.insert(0, tools)
        try:
            import gemini_redraw
        except ImportError as exc:
            raise RefineError("O refino precisa do numpy e do Pillow: pip install numpy pillow") from exc
        return gemini_redraw

    @property
    def root(self) -> Path:
        return self.cfg.out_dir() / "refine"

    def _dir(self, rid: str) -> Path:
        if not ID_RE.match(str(rid)):
            raise KeyError("Refino desconhecido.")
        return ensure_under(self.root / rid, self.root)

    def _read(self, rid: str) -> Dict[str, Any]:
        try:
            return json.loads((self._dir(rid) / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise KeyError("Refino desconhecido.") from exc

    def _write(self, run: Dict[str, Any]) -> Dict[str, Any]:
        path = self._dir(run["id"]) / "run.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
        return run

    # ---------------------------------------------------------------- the frames
    def frames(self, slug: str) -> Dict[str, Dict[str, List[Any]]]:
        """{direction: {"stand": [a], "walk": [...], "idle": [...]}} as pictures"""
        import numpy as np
        got = self.studio._decode_sprite(slug)
        cell = int(got["cell"])
        pic = lambda b: np.frombuffer(b, np.uint8).reshape(cell, cell, 4).copy()  # noqa: E731
        return {d: {"stand": [pic(got["stand"][d])], "walk": [pic(b) for b in got["walk"][d]], "idle": [pic(b) for b in got["idle"][d]]} for d in DIRS}

    def specs(self, slug: str, d: str) -> Tuple[List[str], List[Tuple[str, int]]]:
        """(the frames of a direction as crops of the committed files, which frame each one is), at most a sheet of 16"""
        info = self.studio.known_sprites[slug]
        path, fmt, out, where = Path(info["path"]), info["format"], [], []
        if fmt == "class_redraw":
            from .obd_export import decode_png_rgba
            w, h, _ = decode_png_rgba(path.read_bytes())
            cell = w // 8 if w * 9 == h * 8 else 64
            idle = max(1, h // cell - 8)
            x = COL_MAP_CLASS_REDRAW[d] * cell
            rows = [("walk", i, idle + i) for i in range(min(8, h // cell - idle))] + [("idle", i, i) for i in range(idle)]
            for part, i, r in rows:
                out.append(f"{path}@{x},{r * cell},{cell},{cell}")
                where.append((part, i))
        elif fmt == "struct_ref":
            from .obd_export import decode_png_rgba
            w, h, _ = decode_png_rgba(path.read_bytes())
            cw, ch = w // 4, h // 7
            for r in range(7):
                out.append(f"{path}@{COL_MAP_CLASS_REDRAW[d] * cw},{r * ch},{cw},{ch}")
                where.append(("walk", r))
        else:
            for part in ("walk", "idle"):
                for i, f in enumerate(sorted((path / part / DIR_NAMES[d]).glob("frame_*.png"))):
                    out.append(str(f))
                    where.append((part, i))
        if not out:
            raise RefineError("Esta sprite não tem quadros nessa direção.")
        if len(out) > GRID * GRID:
            raise RefineError(f"São {len(out)} quadros por direção, e a folha leva {GRID * GRID}.")
        return out, where

    # ---------------------------------------------------------------- what the page asks
    def why_not(self, slug: str) -> str:
        """why this sprite may not go to the model, "" when it may"""
        info = self.studio.known_sprites.get(slug)
        if not info:
            raise KeyError(f"Sprite desconhecida: {slug}")
        rel = info["rel_path"].replace(os.sep, "/")
        if rel.startswith("tools/forge/out/"):
            return "Este resultado só existe neste computador. O gerador só recebe arte nossa que já está no projeto."
        if not any((rel + "/").startswith(d) for d in self.gr.OWN_ART):
            return "Esta pasta não está na lista de arte nossa que pode ir para um gerador. Use os consertos por código."
        return ""

    def key_ready(self) -> bool:
        return bool(os.environ.get(self.gr.KEY_ENV))

    def view(self, slug: str) -> Dict[str, Any]:
        why = self.why_not(slug)
        runs = []
        for p in self.root.glob("*/run.json") if self.root.is_dir() else []:
            try:
                r = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if r.get("slug") == slug:
                runs.append(self.public(r))
        runs.sort(key=lambda r: -r["ts"])
        return {"slug": slug, "can_send": not why, "why": why, "key_ready": self.key_ready(), "key_env": self.gr.KEY_ENV, "model": self.gr.MODEL, "code": CODE, "asks": sorted(ASKS), "runs": runs[:12]}

    def public(self, run: Dict[str, Any]) -> Dict[str, Any]:
        d = self._dir(run["id"])
        return {**run, "busy": run["id"] in self.busy, "ready": (d / "result" / "walk").is_dir(), "left": [q for q in run["dirs"] if q not in run["done"]] if run["way"] == "redraw" else []}

    def _dirs(self, raw: Any) -> List[str]:
        got = [d for d in DIRS if d in (raw or DIRS)]
        if not got:
            raise RefineError("Escolha pelo menos uma direção.")
        return got

    def _mark(self, slug: str, mark: Any) -> str:
        """the place the red pen marked, in words: [direction, x0, y0, x1, y1] in shares of the cell"""
        import numpy as np
        if not mark:
            return ""
        try:
            d, box = str(mark[0]), [min(1.0, max(0.0, float(v))) for v in mark[1:5]]
        except (TypeError, ValueError, IndexError) as exc:
            raise RefineError("Marca inválida.") from exc
        if d not in DIRS or len(box) != 4:
            raise RefineError("Marca inválida.")
        a = self.frames(slug)[d]["stand"][0]
        ys, xs = np.nonzero(a[..., 3])
        if not len(ys):
            return ""
        side = a.shape[0]
        x = ((box[0] + box[2]) / 2 * side - xs.min()) / max(1, xs.max() - xs.min())
        y = ((box[1] + box[3]) / 2 * side - ys.min()) / max(1, ys.max() - ys.min())
        row = "top" if y < 0.33 else "middle" if y < 0.67 else "bottom"
        col = "left" if x < 0.33 else "centre" if x < 0.67 else "right"
        return f"The change is about the {row} {col} part of the figure as seen facing {DIR_NAMES[d]}; leave the rest as it is."

    def prompt(self, slug: str, d: str, mode: str, shortcuts: List[str], note: str, mark: str = "") -> str:
        lines = [KEEP, FACES[d]]
        lines += [ASKS[s] for s in shortcuts if s in ASKS]
        if mark:
            lines.append(mark)
        if mode == "variation":
            lines.append("Dress this same body as a new figure. What it wears and holds, the same in every frame: " + (note or "the same clothes in other colours") + ".")
        else:
            if note:
                lines.append("What to change: " + note + ".")
            lines.append("Everything not named here stays as drawn, with the same colours.")
        lines.append("Dark, low key body colours with one saturated accent colour on the edges. Hard pixels, few colours, no blur, no text, no background, no grid lines.")
        return "\n".join(lines)

    def draft(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the sheets and the words of a redraw, nothing sent"""
        slug = str(body.get("slug") or "")
        why = self.why_not(slug)
        if why:
            raise RefineError(why)
        mode = "variation" if body.get("mode") == "variation" else "improve"
        valid = {s["id"] for s in REFINEMENT_SHORTCUTS}
        shortcuts = [str(s) for s in body.get("shortcuts") or [] if str(s) in valid]
        note = " ".join(str(body.get("note") or "").split()).rstrip(".")[:800]
        dirs = self._dirs(None if mode == "variation" else body.get("dirs"))
        mark = self._mark(slug, body.get("mark"))
        if mode == "variation" and not note:
            raise RefineError("Descreva a variação: o que a figura veste e segura.")
        if mode == "improve" and not (note or mark or any(s in ASKS for s in shortcuts)):
            raise RefineError("Diga o que mudar: um atalho, a nota ou a caneta vermelha.")
        rid = uuid.uuid4().hex[:10]
        folder = self._dir(rid)
        folder.mkdir(parents=True)
        try:
            parts = {}
            for d in dirs:
                specs, where = self.specs(slug, d)
                self.gr.write_ref(str(folder / f"ref_{d}.png"), specs, grid=GRID, tight=True, repo=str(self.repo), one_dir=DIR_NAMES[d])
                bad = self.gr.provenance_problems(str(folder / f"ref_{d}.png"), str(self.repo))
                if bad:
                    raise RefineError("O gerador só recebe arte nossa igual à do projeto: " + bad[0])
                parts[d] = where
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        run = {"id": rid, "ts": int(time.time()), "slug": slug, "way": "redraw", "mode": mode, "dirs": dirs, "done": [], "sent": 0, "shortcuts": shortcuts, "note": note, "model": self.gr.MODEL,
               "parts": parts, "prompts": {d: self.prompt(slug, d, mode, shortcuts, note, mark) for d in dirs}, "report": [], "accepted": ""}
        return self.public(self._write(run))

    # ---------------------------------------------------------------- the request
    def send(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """sends the named directions, one paid picture each; `pay` is the number of pictures the person agreed to"""
        run = self._read(str(body.get("id") or ""))
        if run["way"] != "redraw":
            raise RefineError("Este refino é por código, não tem envio.")
        dirs = [d for d in run["dirs"] if d in (body.get("dirs") or [])]
        if not dirs:
            raise RefineError("Escolha a direção para enviar.")
        if body.get("pay") != len(dirs):
            raise RefineError(f"Confirme o envio de {len(dirs)} imagem(ns).")
        if not self.key_ready():
            raise RefineError(f"Falta a chave do gerador. Defina {self.gr.KEY_ENV} no ambiente e abra a Forge de novo. A Forge não pede nem guarda a chave.")
        for d, text in (body.get("prompts") or {}).items():
            if d in run["prompts"]:
                text = str(text).strip()
                if not text or len(text) > MAX_PROMPT:
                    raise RefineError("O pedido está vazio ou longo demais.")
                run["prompts"][d] = text
        with self.lock:
            if run["id"] in self.busy:
                raise RefineError("Este refino já está em andamento.")
            self.busy.add(run["id"])
        self._write(run)

        def go(rec: JobRecord) -> None:
            try:
                self._send_all(run["id"], dirs, rec)
            finally:
                self.busy.discard(run["id"])
        return self.jobs.start(kind="sprite_refine", label=f"refino: {run['slug']}", runner=go, assignee="gemini")

    def _send_all(self, rid: str, dirs: List[str], rec: JobRecord) -> None:
        import numpy as np
        from PIL import Image
        gr, folder = self.gr, self._dir(rid)
        kw: Dict[str, Any] = {"repo": str(self.repo)}
        if self.opener:
            kw["opener"] = self.opener
        if self.log:
            kw["log"] = self.log
        for i, d in enumerate(dirs):
            if rec.cancel_requested:
                break
            run = self._read(rid)
            rec.output, rec.progress = f"Gerando {WORD[d]}, {i + 1} de {len(dirs)}", int(100 * i / len(dirs))
            try:
                raw = gr.send_ref(str(folder / f"ref_{d}.png"), run["prompts"][d], **kw)
            except SystemExit as exc:  # the tool's own refusal
                raise RefineError(str(exc)) from exc
            except OSError as exc:
                raise RefineError(f"O gerador não respondeu: {exc}") from exc
            run["sent"] += 1  # paid from here on, whatever comes next
            self._write(run)
            (folder / f"answer_{d}.png").write_bytes(raw)
            rgb = np.array(Image.open(io.BytesIO(raw)).convert("RGB"))
            lay = json.loads((folder / f"ref_{d}.json").read_text(encoding="utf-8"))
            try:
                frames, facts = gr.cut(rgb, lay)
            except ValueError as exc:
                raise RefineError(f"A resposta de {WORD[d]} não serve: {exc}") from exc
            empty = [n for n, a in enumerate(frames) if not a[..., 3].any()]
            if empty:
                raise RefineError(f"A resposta de {WORD[d]} veio com {len(empty)} quadro(s) vazio(s). Ela está em {folder / f'answer_{d}.png'}.")
            shutil.rmtree(folder / "cut" / d, ignore_errors=True)
            for n, a in enumerate(frames):
                gr.save(a, str(folder / "cut" / d / f"{n:03d}.png"))
            run["done"] = [q for q in DIRS if q in run["done"] or q == d]
            rec.steps.append({"label": WORD[d], "status": "passed", "detail": f"{facts['colours']} cores"})
            self._write(run)
            self._build(rid)
        rec.output = "Pronto. Compare antes e depois."

    def _build(self, rid: str) -> None:
        """the result from the cut frames and, for what was not asked, the old ones, all four directions on one palette"""
        import numpy as np
        gr, run, folder = self.gr, self._read(rid), self._dir(rid)
        old = self.frames(run["slug"])
        new: Dict[str, Dict[str, List[Any]]] = {d: {k: [a.copy() for a in v] for k, v in old[d].items()} for d in DIRS}
        cell = old["S"]["stand"][0].shape[0]
        fresh, recoloured = [], False
        for d in run["done"]:
            for n, (part, i) in enumerate(run["parts"][d]):
                a = gr.load(str(folder / "cut" / d / f"{n:03d}.png"))
                if a.shape[0] != cell or a.shape[1] != cell:  # a structural sheet: the frame in the middle of its square, as the catalog shows it
                    sq = np.zeros((cell, cell, 4), np.uint8)
                    y, x = cell - a.shape[0], (cell - a.shape[1]) // 2
                    sq[y:y + a.shape[0], x:x + a.shape[1]] = a
                    a = sq
                new[d][part][i] = a
                fresh.append((d, part, i))
        kept = [a for d in DIRS if d not in run["done"] for part in ("walk", "idle") for a in new[d][part]]
        pal = np.unique(np.concatenate([a[a[..., 3] > 0][:, :3] for a in kept]), axis=0) if kept else None
        if run["mode"] == "improve" and pal is not None and len(pal) <= 64:
            rgb, lab = pal.astype(int), gr.PG.to_lab(pal)  # the redrawn frames take the colours of the ones that stay
            row = np.concatenate([new[d][p][i] for d, p, i in fresh], 1)
            px = row[row[..., 3] > 0][:, :3]
            seen, at = np.unique(px, axis=0, return_inverse=True)
            from_old = gr.PG.to_lab(seen)
            far = (np.linalg.norm(from_old - lab[gr.PG._nearest(from_old, lab)], axis=1) > gr.FAR_DE)[at.reshape(-1)]
            if far.mean() >= NEW_COLOUR:  # a colour that was asked for and no kept direction has: it stays
                add_rgb, add_lab = gr.PG.reduce_colours(px[far], NEW_SHADES)
                rgb, lab = np.concatenate([rgb, add_rgb]), np.concatenate([lab, add_lab])
                recoloured = True
        else:
            row = np.concatenate([new[d][p][i] for d, p, i in fresh], 1)
            _, rgb, lab = gr.reduce_sheet(row)
        for d, p, i in fresh:
            new[d][p][i] = gr.art_pass(gr.to_palette(new[d][p][i], rgb, lab), rgb, lab)
        for d in run["done"]:
            if run["parts"][d] and not any(p == "idle" for p, _ in run["parts"][d]):
                new[d]["idle"] = [new[d]["walk"][0].copy() for _ in new[d]["idle"]] if len(new[d]["idle"]) < 2 else [new[d]["walk"][i % len(new[d]["walk"])].copy() for i in (0, 4)]
            new[d]["stand"] = [new[d]["idle"][0]]
        rest = ", ".join(WORD[d] for d in DIRS if d not in run["done"])
        self._finish(run, new, f"Cor nova que as outras direções ainda não têm. Gere também: {rest}." if recoloured else "")

    def _finish(self, run: Dict[str, Any], new: Dict[str, Dict[str, List[Any]]], warn: str = "") -> None:
        folder = self._dir(run["id"])
        tmp = folder / "result.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        for d in DIRS:
            self.gr.save(new[d]["stand"][0], str(tmp / f"{DIR_NAMES[d]}.png"))
            for part in ("walk", "idle"):
                for i, a in enumerate(new[d][part]):
                    self.gr.save(a, str(tmp / part / DIR_NAMES[d] / f"frame_{i:03d}.png"))
        shutil.rmtree(folder / "result", ignore_errors=True)
        os.replace(tmp, folder / "result")
        run["report"] = self.compare(self.report(self.frames(run["slug"])), self.report(new))
        if warn:
            run["report"].insert(0, {"ok": False, "text": warn})
        self._write(run)

    def report(self, new: Dict[str, Dict[str, List[Any]]]) -> List[Dict[str, Any]]:
        """the craft bar, the lean and the colours of the walk, one line each"""
        import numpy as np
        px = max(int(np.nonzero(a[..., 3].any(0))[0].max() - np.nonzero(a[..., 3].any(0))[0].min()) + 1 for d in DIRS for a in new[d]["walk"])
        py = max(int(np.nonzero(a[..., 3].any(1))[0].max() - np.nonzero(a[..., 3].any(1))[0].min()) + 1 for d in DIRS for a in new[d]["walk"])
        kind = "outfit_%d" % min(4, max(1, -(-max(px, py) // 32)))
        lines, _ = self.gr.report({DIR_NAMES[d]: new[d]["walk"] for d in DIRS}, kind)
        out = []
        for ln in lines:
            text = ln.split("  ", 1)[-1]
            m = re.match(r"craft \S+ (\w+): (\d+) of (\d+) rows off ?(.*)", text)
            if m:
                names = [MEASURE.get(w.split("=")[0], w) for w in m[4].strip("() ").split()]
                text = f"Acabamento, {IN_PT[m[1]]}: {m[2]} de {m[3]} medidas fora do padrão" + (f" ({', '.join(names)})" if names else "")
            elif text.startswith("lean "):
                text = "Inclinação em px: " + re.sub(r"\b(north|east|south|west)\b", lambda w: IN_PT[w[1]], text[5:].split(" px (")[0]) + ". O padrão é 9 a 26 no sul ou no leste"
            elif text.startswith("colours "):
                text = re.sub(r"colours (\d+), figure height (\S+) px", r"\1 cores, altura \2 px", text)
            out.append({"ok": not ln.startswith("FAIL"), "text": text})
        return out

    @staticmethod
    def compare(old: List[Dict[str, Any]], new: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """the report of the result, a line on top when the sprite of before did better or worse"""
        a, b = (sum(not r["ok"] for r in q) for q in (old, new))
        if b > a:
            return [{"ok": False, "text": f"Piorou: avisos agora {b}, antes {a}. Compare bem antes de guardar."}] + new
        if b < a:
            return [{"ok": True, "text": f"Melhorou: avisos agora {b}, antes {a}."}] + new
        return new

    def _dark_rim(self, a: Any) -> Any:
        """the light pixels of the rim take the nearest dark colour the picture already has (the game's outfits have a dark outline)"""
        import numpy as np
        import gen_class_redraw as CR
        b = CR.outline(a)
        hit = (a != b).any(-1)
        own = np.unique(a[a[..., 3] > 0][:, :3], axis=0)
        own = own[CR.luma(own.astype(float)) < CR.RIM_LUMA]
        if hit.any() and len(own):
            b[hit, :3] = own[((b[hit][:, None, :3].astype(int) - own[None].astype(int)) ** 2).sum(-1).argmin(1)]
        return b

    # ---------------------------------------------------------------- by code
    def code(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """our own rules on the frames, free, nothing leaves the computer"""
        import numpy as np
        slug = str(body.get("slug") or "")
        if slug not in self.studio.known_sprites:
            raise KeyError(f"Sprite desconhecida: {slug}")
        ops = [c for c in CODE_IDS if c in (body.get("ops") or [])]
        if not ops:
            raise RefineError("Escolha pelo menos um conserto.")
        dirs, gr = self._dirs(body.get("dirs")), self.gr
        import craft_fix as CF
        import fix_monster_craft as FM
        import fun_costume_motion as FC
        import gen_chest_looks as CL
        import oblique_lean as OL
        new, notes = self.frames(slug), []
        each: Dict[str, Callable[[Any], Any]] = {"stray_pixels": lambda a: CL.merge_lone(CL.fill_pinholes(FM.despeck(a))), "outline": self._dark_rim, "tone": CF.tone}
        for op in ops:
            if op in each:
                for d in dirs:
                    new[d] = {p: [each[op](a) for a in v] for p, v in new[d].items()}
            elif op == "cinders_lean":
                leaned: List[str] = []
                lean_of = lambda q: float(np.median([OL.lean(a) or 0 for a in q["stand"] + q["walk"]]))  # noqa: E731 (a pose alone may lean less than the walk)
                for d in dirs:
                    if max(OL.lean(new[d]["stand"][0]) or 0, lean_of(new[d])) >= OL.LEANING:
                        leaned.append(WORD[d])
                        continue
                    feet = OL.feet_row(new[d]["stand"][0])
                    for hund in range(round(OL.K * 100), 9, -1):  # the most lean that fits the canvas and does not pass the band
                        try:
                            got = {p: [OL.shear(a, hund / 100, feet) for a in v] for p, v in new[d].items()}
                        except ValueError:
                            continue
                        if lean_of(got) <= LEAN_TOP:
                            new[d] = got
                            break
                    else:
                        raise RefineError(f"A figura não cabe inclinada na direção {WORD[d]}.")
                if leaned:
                    notes.append(f"Já no ângulo: {', '.join(leaned)}.")
            elif op == "palette":
                row = np.concatenate([a for d in DIRS for p in ("walk", "idle", "stand") for a in new[d][p]], 1)
                if gr.colour_count(row) > gr.COLOURS:
                    _, rgb, lab = gr.reduce_sheet(row)
                    new = {d: {p: [gr.to_palette(a, rgb, lab) for a in v] for p, v in new[d].items()} for d in DIRS}
                else:
                    notes.append(f"Já são {gr.colour_count(row)} cores.")
            elif op == "breath":
                for d in dirs:
                    new[d]["idle"] = FC.lock_palette(FC.breath_cycle(new[d]["stand"][0], 4, FC.BREATH_ROWS), [new[d]["stand"][0]], 1)
        if "breath" in ops and len({len(new[d]["idle"]) for d in DIRS}) > 1:
            raise RefineError("A respiração precisa ser refeita nas quatro direções juntas.")
        old = self.frames(slug)
        if all(len(old[d][p]) == len(new[d][p]) and all(np.array_equal(a, b) for a, b in zip(old[d][p], new[d][p])) for d in DIRS for p in ("walk", "idle")):
            raise RefineError("Nada mudou. " + " ".join(notes) if notes else "Nada mudou: a sprite já está assim.")
        run = {"id": uuid.uuid4().hex[:10], "ts": int(time.time()), "slug": slug, "way": "code", "mode": "improve", "dirs": dirs, "done": dirs, "sent": 0, "shortcuts": ops, "note": " ".join(notes), "model": "",
               "parts": {}, "prompts": {}, "report": [], "accepted": ""}
        self._dir(run["id"]).mkdir(parents=True)
        self._finish(run, new)
        return self.public(run)

    # ---------------------------------------------------------------- before and after
    def strip(self, rid: str, side: str, part: str) -> bytes:
        """a row a direction (N E S W), a column a frame"""
        import numpy as np
        from PIL import Image
        run, part = self._read(rid), "idle" if part == "idle" else "walk"
        if side == "after":
            base = self._dir(rid) / "result" / part
            got = {d: [self.gr.load(str(f)) for f in sorted((base / DIR_NAMES[d]).glob("frame_*.png"))] for d in DIRS}
            if not all(got.values()):
                raise KeyError("Ainda não há resultado.")
        else:
            got = {d: v[part] for d, v in self.frames(run["slug"]).items()}
        rows = [np.concatenate(got[d], 1) for d in DIRS]
        out = io.BytesIO()
        Image.fromarray(np.concatenate(rows, 0), "RGBA").save(out, "PNG")
        return out.getvalue()

    def picture(self, rid: str, name: str) -> bytes:
        """a sheet that would go, or the answer as it came"""
        if not re.match(r"^(ref|answer)_[NESW]$", str(name)):
            raise KeyError("Figura desconhecida.")
        path = self._dir(rid) / f"{name}.png"
        if not path.is_file():
            raise KeyError("Figura desconhecida.")
        return path.read_bytes()

    def accept(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the result becomes a sprite of the catalog, waiting for approval"""
        run = self._read(str(body.get("id") or ""))
        folder = self._dir(run["id"])
        if not (folder / "result" / "walk").is_dir() or run["id"] in self.busy:
            raise RefineError("Ainda não há resultado para guardar.")
        if run["way"] == "redraw" and run["mode"] == "variation" and len(run["done"]) < len(DIRS):
            raise RefineError("Faltam direções. Uma variação só fica igual a si mesma com as quatro.")
        if run["accepted"]:
            raise RefineError("Este resultado já está no catálogo.")
        base = self.studio.known_sprites[run["slug"]]
        name = " ".join(str(body.get("name") or "").split())[:60] or f"{base['name']} refinado"
        stem, n = re.sub(r"_r\d+$", "", run["slug"])[:56], 1
        while f"{stem}_r{n}" in self.studio.known_sprites:
            n += 1
        slug = f"{stem}_r{n}"
        if not SLUG_RE.match(slug):
            raise RefineError("Nome inválido.")
        done = self.cfg.out_dir() / "refined"
        to = ensure_under(done / slug, done)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(folder / "result", to)
        words = "\n\n".join(run["prompts"].get(d, "") for d in run["done"]).strip()
        (to / "refined.json").write_text(json.dumps({"name": name, "from": run["slug"], "run": run["id"], "way": run["way"], "model": run["model"], "prompt": words, "ops": run["shortcuts"]}, ensure_ascii=False, indent=1), encoding="utf-8")
        run["accepted"] = slug
        self._write(run)
        self.studio.reload()
        undo = self.studio.note_revision(run["slug"], {"mode": run["mode"], "executor": "gemini_redraw" if run["way"] == "redraw" else "code_fix", "shortcuts": run["shortcuts"], "note": run["note"], "result": slug, "sent": run["sent"]})
        return {"ok": True, "slug": slug, "run": self.public(run), "undo_entry": undo}

    def drop(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """throws a run away; an accepted sprite stays in the catalog"""
        run = self._read(str(body.get("id") or ""))
        if run["id"] in self.busy:
            raise RefineError("Espere o envio terminar.")
        shutil.rmtree(self._dir(run["id"]))
        return {"ok": True}
