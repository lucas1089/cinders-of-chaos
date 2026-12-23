"""What every maker of the Forge does with a planned change of several files: the difference, one save with a backup, undo, a trial on a copy.
A store gives `plan(body)` -> {"files": {path in the repository: (old text or None, new text or None)}, "problems": [text, ...], "name": ...}."""
from __future__ import annotations

import hashlib
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .config import ForgeConfig, ensure_under
from .configs_store import ConfigsStore, digest, unified


class PlanError(ValueError):
    pass


def raw(v: Any) -> bytes:
    """a file of a plan is text, or the bytes of a sound"""
    return v if isinstance(v, bytes) else v.encode("utf-8")


def mark(v: Any) -> Any:
    return hashlib.sha256(v).hexdigest() if isinstance(v, bytes) else v


def side(a: Any, b: Any, rel: str) -> str:
    if isinstance(a, bytes) or isinstance(b, bytes):
        size = lambda v: f"{len(v) / 1000:.1f} kB".replace(".", ",") if v else "nada"  # noqa: E731
        return f"--- a/{rel}\n+++ b/{rel}\n-arquivo de {size(a)}\n+arquivo de {size(b)}\n"
    return unified(a or "", b or "", rel)


class FilePlan:
    KIND = ""
    MAKERS: Tuple[Dict[str, Any], ...] = ()  # what makes generated files again from the saved ones
    MAKERS_LABEL = "Refazer os arquivos gerados"

    ACTIONS = ("play", "diff", "try")  # what the page may ask besides save and remake

    def act(self, name: str, body: Dict[str, Any]) -> Dict[str, Any]:
        return self.start_try(body) if name == "try" else getattr(self, name)(body)

    def __init__(self, cfg: ForgeConfig, configs: ConfigsStore) -> None:
        self.cfg, self.configs, self.repo, self.lock = cfg, configs, cfg.resolved_repo_dir(), threading.RLock()

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def reload(self) -> None:
        """after a save or an undo"""

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        return []

    def _read(self, rel: str) -> str:
        return (self.repo / rel).read_bytes().decode("utf-8")

    def _ready(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self.plan(body)
        p["files"] = {rel: (a, b) for rel, (a, b) in p["files"].items() if a != b}
        if p["problems"]:
            raise PlanError(p["problems"][0])
        if not p["files"]:
            raise PlanError("Nada mudou.")
        return p

    @staticmethod
    def _sign(p: Dict[str, Any]) -> str:
        return digest("\0".join(f"{rel}\0{mark(a)}\0{mark(b)}" for rel, (a, b) in sorted(p["files"].items())))

    def diff(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._ready(body)
        return {"ok": True, "changed": True, "diff": "\n".join(side(a, b, rel) for rel, (a, b) in p["files"].items()), "sha": self._sign(p), "validation": {"ok": True, "errors": [], "warnings": []}}

    def save(self, body: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            p = self._ready(body)
            if body.get("sha") != self._sign(p):
                raise PlanError("Os arquivos mudaram desde a comparação. Veja a diferença de novo.")
            stamp, folder, rows = time.strftime("%Y%m%d_%H%M%S"), self.cfg.backups_dir(), []
            folder.mkdir(parents=True, exist_ok=True)
            for rel, (old, new) in p["files"].items():
                path = ensure_under(self.repo / rel, self.repo)
                if old is not None:
                    (folder / f"{stamp}_{path.name}.bak").write_bytes(raw(old))
                rows.append({"path": str(path), "old_bytes": raw(old or ""), "existed": old is not None})
                if new is None:
                    path.unlink()
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(path.name + ".forge.tmp")
                tmp.write_bytes(raw(new))
                os.replace(tmp, path)
            self.reload()
        return {"ok": True, "files": sorted(p["files"]), "undo_entry": {"kind": self.KIND, "name": p["name"], "timestamp": stamp, "files": rows}}

    def restore(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            for f in entry["files"]:
                path = ensure_under(Path(f["path"]), self.repo)
                if f["existed"]:
                    path.write_bytes(f["old_bytes"])
                else:
                    path.unlink(missing_ok=True)
            self.reload()
        return {"ok": True, "name": entry["name"], "message": f"Desfeito: {entry['name']}"}

    def start_try(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._ready(body)
        return self.configs.try_files(p["files"], self.checks(body, p), f"Testar: {p['name']}", self.MAKERS)

    def start_remake(self, undo: Any) -> Dict[str, Any]:
        return self.configs.start_remake(self.MAKERS, undo, self.KIND, self.MAKERS_LABEL)
