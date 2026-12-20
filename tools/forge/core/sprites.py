"""Optional sprite pair reader (wraps client/tools/sprites/datspr.py).

Degrades cleanly to None when pair_dir is not configured or Pillow/numpy
are not installed.
"""
from __future__ import annotations

import io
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


class SpriteProvider:
    def __init__(self, repo_dir: Path, pair_dir: Optional[Path]) -> None:
        self.repo_dir = repo_dir
        self.pair_dir = pair_dir
        self._lock = threading.Lock()
        self._loaded = False
        self._available = False
        self._reason = "not_configured"
        self._dat = None
        self._spr = None
        self._datspr = None
        self._cache: Dict[Tuple[str, int, str, int], bytes] = {}
        self._max_cache = 256

    def status(self) -> Dict[str, object]:
        if not self.pair_dir:
            return {"available": False, "reason": "pair_dir not configured"}
        dat_path = self.pair_dir / "Tibia.dat"
        spr_path = self.pair_dir / "Tibia.spr"
        if not (dat_path.is_file() and spr_path.is_file()):
            return {"available": False, "reason": "Tibia.dat/Tibia.spr not found in pair_dir"}
        try:
            import numpy  # noqa: F401
            import PIL.Image  # noqa: F401
        except ImportError:
            return {"available": False, "reason": "Pillow/numpy not installed (optional fx venv)"}
        return {"available": True, "reason": "ready", "pair_dir": str(self.pair_dir)}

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
                self._available = True
                self._reason = "ready"
            except Exception as exc:  # pragma: no cover - requires real pair
                self._available = False
                self._reason = str(exc)
            return self._available

    def render_outfit_png(self, look_type: int, direction: str = "s", phase: int = 0) -> Optional[bytes]:
        if look_type <= 0 or not self._ensure_loaded():
            return None
        dname = DIR_MAP.get(direction.lower(), "south")
        key = ("outfit", int(look_type), dname, max(0, int(phase)))
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            try:
                thing = self._dat.outfit(int(look_type))
                if thing is None:
                    return None
                ph = int(phase) % max(1, thing.phases)
                img = self._datspr.render_thing(thing, self._spr, direction=dname, layers="all", phase=ph)
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                data = buf.getvalue()
                if len(self._cache) >= self._max_cache:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[key] = data
                return data
            except Exception:
                return None

    def render_item_png(self, item_id: int) -> Optional[bytes]:
        if item_id <= 0 or not self._ensure_loaded():
            return None
        key = ("item", int(item_id), "s", 0)
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            try:
                thing = self._dat.items.get(int(item_id)) if hasattr(self._dat, "items") else None
                if thing is None and hasattr(self._dat, "item"):
                    thing = self._dat.item(int(item_id))
                if thing is None:
                    return None
                img = self._datspr.render_thing(thing, self._spr, direction="south", layers="all", phase=0)
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                data = buf.getvalue()
                if len(self._cache) >= self._max_cache:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[key] = data
                return data
            except Exception:
                return None
