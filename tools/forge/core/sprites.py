"""Optional sprite pair reader (wraps client/tools/sprites/datspr.py).

Degrades cleanly to None when pair_dir is not configured or Pillow/numpy
are not installed.
"""
from __future__ import annotations

import csv
import io
import re
import struct
import sys
import threading
from pathlib import Path
from typing import Dict, Optional, Tuple


DIR_MAP = {
    "n": "north",
    "north": "north",
    "e": "east",
    "east": "east",
    "s": "south",
    "south": "south",
    "w": "west",
    "west": "west",
}

_OTB_TOK_RE = re.compile(rb"\xfd.|\xfe|\xff", re.S)
_OTB_UNESC_RE = re.compile(rb"\xfd(.)", re.S)


def _iter_otb_nodes(data: bytes, start: int = 4):
    pending = None
    for m in _OTB_TOK_RE.finditer(data, start):
        tok = m.group()
        if len(tok) == 2:
            continue
        pos = m.start()
        if pending is not None:
            yield pending[0], pending[1], pos
            pending = None
        if tok == b"\xfe" and pos + 1 < len(data):
            pending = (data[pos + 1], pos + 2)


def _parse_otb_server_to_client(otb_path: Path) -> Dict[int, int]:
    """Parse server_id (attr 0x10) -> client_id (attr 0x11) from an items.otb file."""
    raw = otb_path.read_bytes()
    mapping: Dict[int, int] = {}
    first = True
    for _ntype, a, b in _iter_otb_nodes(raw, 4):
        chunk = raw[a:b]
        pl = _OTB_UNESC_RE.sub(rb"\1", chunk) if b"\xfd" in chunk else chunk
        if first:
            first = False
            continue
        if len(pl) < 4:
            continue
        k = 4
        sid = 0
        cid = 0
        while k + 3 <= len(pl):
            at = pl[k]
            ln = struct.unpack_from("<H", pl, k + 1)[0]
            k += 3
            val = pl[k : k + ln]
            k += ln
            if at == 0x10 and len(val) >= 2:
                sid = struct.unpack_from("<H", val, 0)[0]
            elif at == 0x11 and len(val) >= 2:
                cid = struct.unpack_from("<H", val, 0)[0]
        if sid > 0 and cid > 0:
            mapping[sid] = cid
    return mapping


FLAG_PICKUPABLE = 1 << 5


def parse_otb_pickupable_ids(otb_path: Path) -> set[int]:
    """Return server_id set for items with FLAG_PICKUPABLE (1 << 5) in items.otb."""
    raw = otb_path.read_bytes()
    out: set[int] = set()
    first = True
    for _ntype, a, b in _iter_otb_nodes(raw, 4):
        chunk = raw[a:b]
        pl = _OTB_UNESC_RE.sub(rb"\1", chunk) if b"\xfd" in chunk else chunk
        if first:
            first = False
            continue
        if len(pl) < 4:
            continue
        flags = struct.unpack_from("<I", pl, 0)[0]
        if not (flags & FLAG_PICKUPABLE):
            continue
        k = 4
        sid = 0
        while k + 3 <= len(pl):
            at = pl[k]
            ln = struct.unpack_from("<H", pl, k + 1)[0]
            k += 3
            val = pl[k : k + ln]
            k += ln
            if at == 0x10 and len(val) >= 2:
                sid = struct.unpack_from("<H", val, 0)[0]
                break
        if sid > 0:
            out.add(sid)
    return out


def apply_outfit_mask_rgba(
    w: int,
    h: int,
    base_rgba: bytes,
    mask_rgba: bytes,
    head_rgb: Tuple[int, int, int],
    body_rgb: Tuple[int, int, int],
    legs_rgb: Tuple[int, int, int],
    feet_rgb: Tuple[int, int, int],
) -> bytes:
    """Apply standard 10.98 4-channel RGBY outfit mask tinting to RGBA bytes (pure stdlib)."""
    total = w * h * 4
    out = bytearray(base_rgba[:total])
    n = min(total, len(mask_rgba))
    for i in range(0, n, 4):
        ma = mask_rgba[i + 3]
        if ma == 0:
            continue
        mr, mg, mb = mask_rgba[i], mask_rgba[i + 1], mask_rgba[i + 2]
        if mr > 0 and mg > 0 and mb == 0:
            tint = head_rgb
        elif mr > 0 and mg == 0 and mb == 0:
            tint = body_rgb
        elif mr == 0 and mg > 0 and mb == 0:
            tint = legs_rgb
        elif mr == 0 and mg == 0 and mb > 0:
            tint = feet_rgb
        else:
            continue
        out[i] = (out[i] * tint[0]) // 255
        out[i + 1] = (out[i + 1] * tint[1]) // 255
        out[i + 2] = (out[i + 2] * tint[2]) // 255
    return bytes(out)


class SpriteProvider:
    def __init__(self, repo_dir: Path, pair_dir: Optional[Path], base_dir: Optional[Path] = None) -> None:
        self.repo_dir = repo_dir
        self.pair_dir = pair_dir
        self.base_dir = base_dir
        self._lock = threading.Lock()
        self._loaded = False
        self._available = False
        self._reason = "not_configured"
        self._dat = None
        self._spr = None
        self._datspr = None
        self._otb_path: Optional[Path] = None
        self._server_to_client: Dict[int, int] = {}
        self._cache: Dict[Tuple[object, ...], bytes] = {}
        self._max_cache = 384

    def _find_otb_path(self) -> Optional[Path]:
        candidates = []
        if self.base_dir:
            candidates.append(self.base_dir / "items" / "items.otb")
        if self.pair_dir:
            candidates.append(self.pair_dir / "items.otb")
        for p in candidates:
            if p.is_file():
                return p
        return None

    def _load_server_to_client(self) -> Dict[int, int]:
        mapping: Dict[int, int] = {}
        otb = self._find_otb_path()
        self._otb_path = otb
        if otb is not None:
            try:
                mapping.update(_parse_otb_server_to_client(otb))
            except Exception:
                pass
        items_dir = self.repo_dir / "server" / "data" / "items"
        if items_dir.is_dir():
            for csv_path in sorted(items_dir.glob("*.csv")):
                if csv_path.name in ("base_item_names.csv", "base_item_values.csv"):
                    continue
                try:
                    with csv_path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                        reader = csv.DictReader(fh)
                        fields = set(reader.fieldnames or [])
                        if csv_path.name.startswith("item_wire") and {"server", "client"} <= fields:
                            skey, ckey = "server", "client"
                        elif {"server_id", "client_id"} <= fields:
                            skey, ckey = "server_id", "client_id"
                        else:
                            continue
                        for row in reader:
                            sr = (row.get(skey) or "").strip()
                            cr = (row.get(ckey) or "").strip()
                            if sr.isdigit() and cr.isdigit():
                                sid, cid = int(sr), int(cr)
                                if sid > 0 and cid > 0:
                                    mapping[sid] = cid
                except OSError:
                    continue
        for p in (self.repo_dir / "server" / "data" / "lib").glob("chaos_loot_icons*_ids.lua"):  # server id = client id + 4000
            for sid in re.findall(r"\{id = (\d+), category", p.read_text(encoding="utf-8", errors="ignore")):
                mapping[int(sid)] = int(sid) - 4000
        return mapping

    def status(self) -> Dict[str, object]:
        if not self.pair_dir:
            return {"available": False, "reason": "pair_dir not configured", "otb_found": self._find_otb_path() is not None}
        dat_path = self.pair_dir / "Tibia.dat"
        spr_path = self.pair_dir / "Tibia.spr"
        if not (dat_path.is_file() and spr_path.is_file()):
            return {"available": False, "reason": "Tibia.dat/Tibia.spr not found in pair_dir", "otb_found": self._find_otb_path() is not None}
        try:
            import numpy  # noqa: F401
            import PIL.Image  # noqa: F401
        except ImportError:
            return {"available": False, "reason": "Pillow/numpy not installed (optional fx venv)", "otb_found": self._find_otb_path() is not None}
        out: Dict[str, object] = {
            "available": True,
            "reason": "ready",
            "pair_dir": str(self.pair_dir),
            "otb_found": self._otb_path is not None if self._loaded else (self._find_otb_path() is not None),
        }
        if self._loaded and self._dat is not None:
            out["item_map_size"] = len(self._server_to_client)
            out["counts"] = {
                "items": len(self._dat.items),
                "outfits": len(self._dat.outfits),
                "effects": len(self._dat.effects),
                "missiles": len(self._dat.missiles),
            }
        return out

    def _ensure_loaded(self) -> bool:
        with self._lock:
            if self._loaded:
                return self._available
            self._loaded = True
            if not self.pair_dir:
                self._reason = "pair_dir not configured"
                return False
            dat_path = self.pair_dir / "Tibia.dat"
            spr_path = self.pair_dir / "Tibia.spr"
            if not (dat_path.is_file() and spr_path.is_file()):
                self._reason = "Tibia.dat/Tibia.spr missing"
                return False
            try:
                sprites_dir = str(self.repo_dir / "client" / "tools" / "sprites")
                if sprites_dir not in sys.path:
                    sys.path.insert(0, sprites_dir)
                sys.dont_write_bytecode = True
                import datspr  # type: ignore

                self._dat = datspr.Dat(str(dat_path))
                self._spr = datspr.Spr(str(spr_path))
                self._datspr = datspr
                self._server_to_client = self._load_server_to_client()
                self._available = True
                self._reason = "ready"
            except Exception as exc:  # pragma: no cover - requires real pair
                self._available = False
                self._reason = str(exc)
            return self._available

    def _cache_put(self, key: Tuple[object, ...], data: bytes) -> bytes:
        if len(self._cache) >= self._max_cache:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = data
        return data

    def _encode_thing_png(self, thing: object, direction: str = "south", phase: int = 0) -> Optional[bytes]:
        ph = int(phase) % max(1, thing.phases)  # type: ignore[attr-defined]
        img = self._datspr.render_thing(thing, self._spr, direction=direction, layers="base", phase=ph)
        if img is None or img.getbbox() is None:
            return None
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def _render_layer(self, thing: object, direction: str, phase: int, y: int, layer: int):
        from PIL import Image  # type: ignore

        x = {"north": 0, "east": 1, "south": 2, "west": 3}[direction] if thing.px >= 4 else 0  # type: ignore[attr-defined]
        w, h = int(thing.w), int(thing.h)  # type: ignore[attr-defined]
        canvas = Image.new("RGBA", (w * 32, h * 32), (0, 0, 0, 0))
        for hh in range(h):
            for ww in range(w):
                sid = thing.sprites[self._datspr.sprite_index(thing, x, y, 0, layer, phase, ww, hh)]  # type: ignore[attr-defined]
                arr = self._spr.sprite(sid)
                if arr is None:
                    continue
                canvas.alpha_composite(Image.fromarray(arr, "RGBA"), ((w - 1 - ww) * 32, (h - 1 - hh) * 32))
        return canvas

    def render_wear_png(self, look: int, kind: str, direction: str = "s", body: int = 128, anchor: Optional[Tuple[int, int]] = None, shift: Tuple[int, int] = (0, 0)) -> Optional[bytes]:
        """a wing, cape, head piece or aura on a character: the piece's tile `anchor` on the wearer's tile, moved by `shift`; wings and capes lie
        behind the body, and over it when it is seen from the back"""
        if look <= 0 or not self._ensure_loaded():
            return None
        dname = DIR_MAP.get(direction.lower(), "south")
        key: Tuple[object, ...] = ("wear", look, kind, dname, body, anchor, shift)
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            try:
                from PIL import Image  # type: ignore
                piece, who = self._dat.outfit(look), self._dat.outfit(body)
                if piece is None or who is None:
                    return None
                side = 224
                at = side - 96  # the wearer's tile, room for a big piece on every side
                canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))

                def lay(thing: object, spot: Optional[Tuple[int, int]], move: Tuple[int, int]) -> None:
                    disp = getattr(thing, "flags", {}).get("displacement", (0, 0))
                    ax, ay = spot or (int(thing.w) - 1, int(thing.h) - 1)  # type: ignore[attr-defined]
                    img = self._render_layer(thing, dname, 0, 0, 0)
                    whole = Image.new("RGBA", (side, side), (0, 0, 0, 0))
                    whole.paste(img, (at - ax * 32 - int(disp[0]) + move[0], at - ay * 32 - int(disp[1]) + move[1]))
                    canvas.alpha_composite(whole)
                over = kind == "head" or kind in ("wings", "cape") and dname == "north"
                for thing, spot, move in (((who, None, (0, 0)), (piece, anchor, shift)) if over else ((piece, anchor, shift), (who, None, (0, 0)))):
                    lay(thing, spot, move)
                box = canvas.getbbox()
                if box is None:
                    return None
                buf = io.BytesIO()
                canvas.crop(box).save(buf, format="PNG")
                return self._cache_put(key, buf.getvalue())
            except Exception:
                return None

    def outfit_meta(self, look_type: int) -> Optional[Dict[str, object]]:
        if look_type <= 0 or not self._ensure_loaded():
            return None
        with self._lock:
            thing = self._dat.outfit(int(look_type))
            if thing is None:
                return None
            return {
                "look_type": int(look_type),
                "w": int(thing.w),
                "h": int(thing.h),
                "layers": int(thing.layers),
                "px": int(thing.px),
                "py": int(thing.py),
                "pz": int(thing.pz),
                "phases": int(thing.phases),
                "groups": len(thing.groups) if getattr(thing, "groups", None) else 1,
                "has_mask": int(thing.layers) >= 2,
                "has_addons": int(thing.py) >= 2,
            }

    def render_outfit_png(
        self,
        look_type: int,
        direction: str = "s",
        phase: int = 0,
        head: int = -1,
        body: int = -1,
        legs: int = -1,
        feet: int = -1,
        addons: int = 0,
        show_mask: bool = False,
    ) -> Optional[bytes]:
        if look_type <= 0 or not self._ensure_loaded():
            return None
        dname = DIR_MAP.get(direction.lower(), "south")
        h_idx = max(-1, min(132, int(head)))
        b_idx = max(-1, min(132, int(body)))
        l_idx = max(-1, min(132, int(legs)))
        f_idx = max(-1, min(132, int(feet)))
        ad = max(0, min(3, int(addons)))
        mk = bool(show_mask)
        key: Tuple[object, ...] = ("outfit", int(look_type), dname, max(0, int(phase)), h_idx, b_idx, l_idx, f_idx, ad, mk)
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            try:
                thing = self._dat.outfit(int(look_type))
                if thing is None:
                    return None
                use_tint = any(c >= 0 for c in (h_idx, b_idx, l_idx, f_idx))
                if not use_tint and ad == 0 and not mk:
                    data = self._encode_thing_png(thing, direction=dname, phase=phase)
                    return self._cache_put(key, data) if data is not None else None

                from PIL import Image  # type: ignore
                from .closed_lists import outfit_color_rgb

                ph = int(phase) % max(1, thing.phases)
                w_px, h_px = int(thing.w) * 32, int(thing.h) * 32
                ys = [0]
                if (ad & 1) and int(thing.py) >= 2:
                    ys.append(1)
                if (ad & 2) and int(thing.py) >= 3:
                    ys.append(2)

                if mk:
                    layer_idx = 1 if int(thing.layers) >= 2 else 0
                    canvas = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
                    for y in ys:
                        canvas.alpha_composite(self._render_layer(thing, dname, ph, y, layer_idx))
                else:
                    h_rgb = outfit_color_rgb(h_idx if h_idx >= 0 else 0)
                    b_rgb = outfit_color_rgb(b_idx if b_idx >= 0 else 0)
                    l_rgb = outfit_color_rgb(l_idx if l_idx >= 0 else 0)
                    f_rgb = outfit_color_rgb(f_idx if f_idx >= 0 else 0)
                    canvas = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
                    for y in ys:
                        base_img = self._render_layer(thing, dname, ph, y, 0)
                        if use_tint and int(thing.layers) >= 2:
                            mask_img = self._render_layer(thing, dname, ph, y, 1)
                            tinted = apply_outfit_mask_rgba(
                                w_px, h_px, base_img.tobytes(), mask_img.tobytes(), h_rgb, b_rgb, l_rgb, f_rgb
                            )
                            base_img = Image.frombytes("RGBA", (w_px, h_px), tinted)
                        canvas.alpha_composite(base_img)

                if canvas.getbbox() is None:
                    return None
                buf = io.BytesIO()
                canvas.save(buf, format="PNG")
                return self._cache_put(key, buf.getvalue())
            except Exception:
                return None

    def render_item_png(self, item_id: int) -> Optional[bytes]:
        if item_id <= 0 or not self._ensure_loaded():
            return None
        sid = int(item_id)
        key = ("item", sid, "south", 0)
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            try:
                cid = self._server_to_client.get(sid, sid)
                idx = cid - 100
                if not (0 <= idx < len(self._dat.items)):
                    return None
                thing = self._dat.items[idx]
                data = self._encode_thing_png(thing, direction="south", phase=0)
                return self._cache_put(key, data) if data is not None else None
            except Exception:
                return None

    def render_effect_png(self, effect_id: int, phase: int = 0) -> Optional[bytes]:
        if effect_id <= 0 or not self._ensure_loaded():
            return None
        eid = int(effect_id)
        ph = max(0, int(phase))
        key = ("effect", eid, "south", ph)
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            try:
                idx = eid - 1
                if not (0 <= idx < len(self._dat.effects)):
                    return None
                thing = self._dat.effects[idx]
                data = self._encode_thing_png(thing, direction="south", phase=ph)
                return self._cache_put(key, data) if data is not None else None
            except Exception:
                return None

    def render_missile_png(self, missile_id: int, direction: str = "s") -> Optional[bytes]:
        if missile_id <= 0 or not self._ensure_loaded():
            return None
        mid = int(missile_id)
        dname = DIR_MAP.get(direction.lower(), "south")
        key = ("missile", mid, dname, 0)
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            try:
                idx = mid - 1
                if not (0 <= idx < len(self._dat.missiles)):
                    return None
                thing = self._dat.missiles[idx]
                data = self._encode_thing_png(thing, direction=dname, phase=0)
                return self._cache_put(key, data) if data is not None else None
            except Exception:
                return None
