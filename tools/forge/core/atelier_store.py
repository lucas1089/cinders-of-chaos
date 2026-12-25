"""The sprite workshop (O1116): an item of the pair, or a ground of the owner's own picture, recoloured and painted by hand, one item or a whole
ground with its 12 edges. What comes out are objects of the open lot (core/objects_store.py): of an item of the pair only the recipe is kept
(client/tools/sprites/forge_recipes.py), of an own picture the picture. A whole ground also becomes a brush of the map editor's library."""
from __future__ import annotations

import base64
import io
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from .objects_store import ObjectsStore, _libs
from .undo import moved_on

MOST = 40
SIDE_PT = {"n": "norte", "e": "leste", "s": "sul", "w": "oeste", "cnw": "canto noroeste", "cne": "canto nordeste", "csw": "canto sudoeste", "cse": "canto sudeste",
           "dnw": "curva noroeste", "dne": "curva nordeste", "dse": "curva sudeste", "dsw": "curva sudoeste"}
SIDE_EN = {"n": "north", "e": "east", "s": "south", "w": "west", "cnw": "north-west corner", "cne": "north-east corner", "csw": "south-west corner", "cse": "south-east corner",
           "dnw": "north-west bend", "dne": "north-east bend", "dse": "south-east bend", "dsw": "south-west bend"}


def key_of(text: str) -> str:
    plain = unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"^[_0-9]+|_+$", "", re.sub(r"[^a-z0-9]+", "_", plain))


class AtelierStore:
    def __init__(self, objects: ObjectsStore, editor: Any):
        self.objects, self.editor = objects, editor

    @property
    def rec(self) -> Any:
        self.objects.fo  # the sprite tools are on the path
        import forge_recipes
        return forge_recipes

    def _pair(self) -> Tuple[Any, Any, Any]:
        sp = self.objects.sprites
        if not sp._ensure_loaded():
            raise ValueError("Aponte a pasta do par (Tibia.dat e Tibia.spr) em Ajustes.")
        return sp._dat, sp._spr, sp._lock

    def _client(self, sid: int) -> int:
        facts = self.editor.facts
        facts.load()
        cid = facts.client.get(sid) or (sid - self.objects.fo.SERVER_OFFSET if sid >= 48000 else 0)
        if not 100 <= cid <= self._pair()[0].counts[0]:
            raise ValueError(f"O item {sid} não está no par.")
        return cid

    # ---------------------------------------------------------------- opening
    def _family(self, sid: int) -> Optional[Dict[str, Any]]:
        """the ground brush that holds the item, on its floor or in its edge"""
        c = self.editor.catalog()
        lib = c.get("library") or {}
        grounds, borders = {**c["grounds"], **lib.get("grounds", {})}, {**c["borders"], **lib.get("borders", {})}
        ids = lambda v: [q[0] for q in v] if isinstance(v, list) else [v] if v else []  # noqa: E731
        for name, g in grounds.items():
            own = next((b["border"] for b in g.get("borders") or [] if b.get("to") in (None, "*") and b.get("border") in borders), None)
            edge = [(ids(v) or [0])[0] for v in borders[own]] if own else []
            if sid in [i for i, _w in g["items"]] or sid in edge:
                try:
                    return {"name": re.sub(r"^cinders ", "", name), "z": g.get("z") or 3000, "solid": bool(g.get("solid")),
                            "items": [[self._client(i), w] for i, w in g["items"]][:16], "edge": [self._client(i) for i in edge] if len(edge) == 12 and all(edge) else []}
                except ValueError:
                    return None
        return None

    def open(self, sid: int) -> Dict[str, Any]:
        dat, spr, lock = self._pair()
        cid = self._client(sid)
        with lock:
            _sheet, nums = self.rec.sheet_of(dat, spr, cid)
        f = nums["flags"]
        kind = next((k for k, on in (("ground", "ground" in f), ("border", "clip" in f), ("tall", "bottom" in f), ("top", "top" in f), ("wall", "hangable" in f), ("stack", "stackable" in f),
                                     ("pickup", "pickupable" in f), ("solid", "notwalkable" in f)) if on), "decor")
        name = self.editor.facts.get(sid).get("n") or ""
        return {"sid": sid, "cid": cid, "name": "" if name.startswith("item #") else name, "kind": kind, "speed": f.get("ground") or 150, "light": list(f["light"]) if "light" in f else None,
                "minimap": f.get("minimap"), "offset": list(f.get("displacement", (0, 0))), "family": self._family(sid)}

    # ---------------------------------------------------------------- drawing
    @staticmethod
    def _texture(b64: Any) -> Any:
        """an own picture as floor tiles: 32 px high, one tile or more side by side, solid"""
        np, Image = _libs()
        try:
            im = Image.open(io.BytesIO(base64.b64decode(str(b64 or ""), validate=True)))
            ok = im.format == "PNG" and im.size[1] == 32 and im.size[0] % 32 == 0 and 32 <= im.size[0] <= 512
            a = np.asarray(im.convert("RGBA")) if ok else None
        except Exception as exc:
            raise ValueError("Escolha um PNG de 32 px de altura, com um ladrilho de 32 px ou vários lado a lado.") from exc
        if a is None or not (a[..., 3] == 255).all():
            raise ValueError("Escolha um PNG de 32 px de altura, com um ladrilho de 32 px ou vários lado a lado, sem transparência.")
        return a

    def draw(self, r: Dict[str, Any], texture: Any = None) -> Tuple[Any, Dict[str, Any]]:
        """(sheet, numbers) of a recipe; with a texture `item` is the number of its tile"""
        R = self.rec
        if not isinstance(r, dict):
            raise ValueError("Receita inválida.")
        probe = {**r, "item": 100} if texture is not None else r
        bad = R.errors(probe)
        if bad:
            raise ValueError("A receita não serve: " + "; ".join(bad) + ".")
        try:
            if texture is None:
                dat, spr, lock = self._pair()
                with lock:
                    return R.render(dat, spr, r)
            n = r.get("item")
            if not isinstance(n, int) or not 0 <= n < texture.shape[1] // 32:
                raise ValueError("a imagem não tem esse ladrilho")
            sheet = R.colour(texture[:, n * 32:n * 32 + 32].copy(), r.get("colour"))
            if r.get("edge"):
                sheet = R.edge(sheet, r["edge"])
            return R.paint(sheet, r.get("paint")), {"w": 1, "h": 1, "frames": [1], "ms": [120], "patterns": [1, 1], "flags": {}}
        except ValueError as exc:
            text = str(exc)
            raise ValueError(text[:1].upper() + text[1:] + ("" if text.endswith(".") else ".")) from exc

    def render(self, body: Dict[str, Any]) -> Dict[str, Any]:
        rows = body.get("recipes")
        if not isinstance(rows, list) or not 1 <= len(rows) <= MOST:
            raise ValueError("Escolha o que desenhar.")
        tex = self._texture(body["texture"]) if body.get("texture") else None
        out = []
        for r in rows:
            sheet, nums = self.draw(r, tex)
            out.append({"png": base64.b64encode(self.objects._png(sheet)).decode(), **{k: nums[k] for k in ("w", "h", "frames", "ms", "patterns")}})
        return {"sheets": out}

    # ---------------------------------------------------------------- keeping
    def _minimap(self, sheet: Any) -> int:
        on = sheet[sheet[..., 3] > 0][:, :3]
        r, g, b = (int(round(float(v) / 51)) for v in on.mean(0))
        return r * 36 + g * 6 + b

    def _spec(self, r: Dict[str, Any], tex: Any, fields: Dict[str, Any], ours: bool, origin: str) -> Dict[str, Any]:
        """what the assembler takes: the recipe, or the picture when it is the owner's own"""
        sheet, nums = self.draw(r, tex)
        f = {**fields, **{k: nums[k] for k in ("w", "h", "frames", "ms", "patterns")}, "cat": "item"}
        if f["kind"] == "ground" or f["kind"] == "border":
            f["minimap"] = self._minimap(sheet)
        if tex is None:
            return {"fields": f, "recipe": {k: r[k] for k in ("item", "colour", "edge", "paint") if r.get(k)}}
        return {"fields": {**f, "from": origin}, "png": base64.b64encode(self.objects._png(sheet)).decode(), "ours": ours}

    def save(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """{recipes: [...], fields, texture, ours, from, replace} -> one object; {family: {items: [[recipe, weight]], edge: [12 recipes], z, solid}} -> a ground and its brush"""
        fields = dict(body.get("fields") or {})
        name, pt = str(fields.get("name") or "").strip(), str(fields.get("name_pt") or "").strip()
        if not name or not pt:
            raise ValueError("Dê um nome em português e um em inglês.")
        tex = self._texture(body["texture"]) if body.get("texture") else None
        ours, origin, key = body.get("ours") is True, str(body.get("from") or "").strip(), key_of(name)[:32]
        fam = body.get("family")
        if not fam:
            rows = body.get("recipes")
            if not isinstance(rows, list) or len(rows) != 1:
                raise ValueError("Escolha o que guardar.")
            spec = self._spec(rows[0], tex, {"key": key, **fields}, ours, origin)
            return self.objects.save({**spec, "replace": body.get("replace")})
        items, edge = fam.get("items"), fam.get("edge")
        if not isinstance(items, list) or not 1 <= len(items) <= 16 or not isinstance(edge, list) or len(edge) not in (0, 12):
            raise ValueError("Um chão tem de 1 a 16 variações e 12 bordas, ou nenhuma borda.")
        lib = self.editor.library()
        brush = pt.lower()
        c = self.editor.catalog()
        if brush in {**c["grounds"], **lib.get("grounds", {})}:
            raise ValueError(f"Já existe um chão chamado {brush}.")
        specs = []
        for n, (r, _w) in enumerate(items, 1):
            more = f" {n}" if len(items) > 1 else ""
            specs.append(self._spec(r, tex, {"key": f"{key}_g{n}", "name": name + more, "name_pt": pt + more, "kind": "ground", "offset": [0, 0], "speed": int(fields.get("speed") or 150)}, ours, origin))
        for r, side in zip(edge, self.rec.PIECES):
            specs.append(self._spec(r, tex, {"key": f"{key}_{side}", "name": f"{name} edge, {SIDE_EN[side]}", "name_pt": f"borda de {pt}, {SIDE_PT[side]}", "kind": "border", "offset": [0, 0]}, ours, origin))
        def make(ids: List[int]) -> Dict[str, Any]:
            ground = {"items": [[i, max(1, int(w))] for i, (_r, w) in zip(ids, items)], "z": int(fam.get("z") or 3000), "solid": bool(fam.get("solid")),
                      "group": "Minhas", "custom": True, "friends": [], "borders": [{"align": "outer", "border": brush, "to": "*"}] if edge else []}
            return {"grounds": ground, **({"borders": ids[len(items):]} if edge else {})}
        return self.keep_brush(brush, specs, make)

    def keep_brush(self, brush: str, specs: List[Dict[str, Any]], make: Any) -> Dict[str, Any]:
        """new objects and the brush of them in the map editor's library, in one step to undo; make(server ids) -> {grounds, borders or walls: its row}"""
        c, lib = self.editor.catalog(), self.editor.library()
        if any(brush in {**(c.get(k) or {}), **(lib.get(k) or {})} for k in ("grounds", "walls")):
            raise ValueError(f"Já existe um pincel chamado {brush}.")
        got = self.objects.save_many(specs)
        rows = make([i + self.objects.fo.SERVER_OFFSET for i in got["ids"]])
        lib = {**lib, **{k: {**(lib.get(k) or {}), brush: row} for k, row in rows.items()}}
        self.editor.set_library(lib)
        got["undo_entry"]["brush"] = brush
        got["undo_entry"]["wrote_brushes"] = {k: {brush: row} for k, row in rows.items()}
        return {**got, "brush": brush, "library": lib}

    def remove(self, key: str) -> Dict[str, Any]:
        """an object out of the open lot; the brushes of the library follow the ids that moved"""
        ids = lambda: {o["key"]: o["server_id"] for q in self.objects.overview()["lots"] if not q["live"] for o in q["objects"] if o["cat"] == "item"}  # noqa: E731
        was = ids()
        res = self.objects.remove(key)
        now = ids()
        moved = {i: now.get(k, 0) for k, i in was.items() if now.get(k, 0) != i}
        lib = self.editor.library()
        old: Dict[str, Any] = {"grounds": {}, "borders": {}, "walls": {}}
        for name, g in list((lib.get("grounds") or {}).items()):
            if any(i in moved for i, _w in g["items"]):
                old["grounds"][name] = g
                rows = [[moved.get(i, i), w] for i, w in g["items"] if moved.get(i, i)]
                lib["grounds"].update({name: {**g, "items": rows}}) if rows else lib["grounds"].pop(name)
        for name, v in list((lib.get("borders") or {}).items()):
            if any(isinstance(i, int) and i in moved for i in v):
                old["borders"][name] = v
                lib["borders"][name] = [moved.get(i, i) if isinstance(i, int) else i for i in v]
        for name, v in list((lib.get("walls") or {}).items()):
            parts = [k for k in ("horizontal", "vertical", "corner", "pole") if isinstance(v.get(k), list)]
            if any(i in moved for k in parts for i, _w in v[k]):
                old["walls"][name] = v
                lib["walls"][name] = {**v, **{k: [[moved.get(i, i), w] for i, w in v[k] if moved.get(i, i)] for k in parts}}
        if any(old.values()):
            self.editor.set_library(lib)
            res["undo_entry"]["brushes"] = old
            res["undo_entry"]["wrote_brushes"] = {k: {n: (lib.get(k) or {}).get(n) for n in old[k]} for k in old if old[k]}
        return res

    def restore(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        now = self.editor.library()
        for k, rows in (entry.get("wrote_brushes") or {}).items():
            for name, was in rows.items():
                if (now.get(k) or {}).get(name) not in (None, was):  # the owner changed the brush since; one taken out is no loss
                    raise moved_on(name)
        res = self.objects.restore(entry)
        if entry.get("brush"):
            lib = self.editor.library()
            for k in entry.get("wrote_brushes") or ("grounds", "borders"):
                (lib.get(k) or {}).pop(entry["brush"], None)
            self.editor.set_library(lib)
        if entry.get("brushes"):
            lib = self.editor.library()
            for k, v in ((k, v) for k, v in entry["brushes"].items() if v):
                lib[k] = {**(lib.get(k) or {}), **v}
            self.editor.set_library(lib)
        return res


__all__ = ["AtelierStore"]
