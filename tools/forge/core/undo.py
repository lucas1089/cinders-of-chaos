"""Undo of what the Forge wrote. An entry keeps, for each file, the bytes of before and a digest of what was written, so a file that
changed since (by hand, by Atualizar, by a tool) is never overwritten: the undo is refused and nothing is touched."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .config import ensure_under


class UndoError(ValueError):
    pass


def moved_on(name: str) -> UndoError:
    return UndoError(f"Nada foi desfeito: {name} mudou depois desta gravação.")


def mark(path: Path) -> str:
    """what the file holds now; empty when it is not there"""
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def seal(entry: Dict[str, Any]) -> Dict[str, Any]:
    """right after the write: each row {path, old_bytes, existed} learns what was written"""
    for f in entry["files"]:
        f["wrote"] = mark(Path(f["path"]))
    return entry


def put_back(files: Iterable[Dict[str, Any]], root: Path) -> List[str]:
    """every file as it was before the save, or none: the first one that changed since stops it"""
    todo = []
    for f in reversed(list(files)):
        path = ensure_under(Path(f["path"]), root)
        now = mark(path)
        if now == (hashlib.sha256(f["old_bytes"]).hexdigest() if f["existed"] else ""):
            continue  # it is already as before
        if now != f["wrote"]:
            raise moved_on(path.name)
        todo.append((path, f))
    for path, f in todo:
        if f["existed"]:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".forge.tmp")
            tmp.write_bytes(f["old_bytes"])
            os.replace(tmp, path)
        else:
            path.unlink(missing_ok=True)
    return [str(path) for path, _ in todo]
