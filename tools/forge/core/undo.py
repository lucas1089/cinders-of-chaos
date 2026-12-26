"""Undo of what the Forge wrote. An entry keeps, for each file, the bytes of before and a digest of what was written, so a file that
changed since (by hand, by Atualizar, by a tool) is never overwritten: the undo is refused and nothing is touched."""
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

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


def _swap(tmp: Path, path: Path) -> None:
    """on Windows an editor or an antivirus may hold the file for a moment"""
    for wait in (0.1, 0.3, 0.6, None):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def write_files(root: Path, files: Dict[str, Tuple[Optional[bytes], Optional[bytes]]], backups: Path, stamp: str) -> List[Dict[str, Any]]:
    """every file of a save {path in the repository: (bytes it was planned on or None, new bytes or None)}, or none. -> the rows of its undo entry"""
    paths = {rel: ensure_under(root / rel, root) for rel in files}
    for rel, (old, _) in files.items():  # another tab may have written since the plan was made
        now = paths[rel].read_bytes() if paths[rel].is_file() else None
        if now != old:
            raise UndoError(f"Nada foi gravado: {paths[rel].name} mudou enquanto a gravação era preparada. Grave de novo.")
    backups.mkdir(parents=True, exist_ok=True)
    temps: Dict[str, Path] = {}
    done: List[str] = []
    try:
        for rel, (old, new) in files.items():
            if old is not None:
                (backups / f"{stamp}_{paths[rel].name}.bak").write_bytes(old)
            if new is not None:
                paths[rel].parent.mkdir(parents=True, exist_ok=True)
                temps[rel] = paths[rel].with_name(paths[rel].name + ".forge.tmp")
                temps[rel].write_bytes(new)
        for rel in files:
            if rel in temps:
                _swap(temps[rel], paths[rel])
            else:
                paths[rel].unlink()
            done.append(rel)
    except OSError as e:
        left = []
        for rel in done:
            old = files[rel][0]
            try:
                if old is None:
                    paths[rel].unlink()
                else:
                    paths[rel].write_bytes(old)
            except OSError:
                left.append(paths[rel].name)
        name = next((paths[rel].name for rel in files if rel not in done), "")
        tail = f" Estes ficaram gravados: {', '.join(left)}." if left else " Nada foi gravado."
        raise UndoError(f"O arquivo {name} está em uso por outro programa ou o disco não deixou gravar ({type(e).__name__}).{tail}") from e
    finally:
        for tmp in temps.values():
            tmp.unlink(missing_ok=True)
    return [{"path": str(paths[rel]), "old_bytes": old or b"", "existed": old is not None} for rel, (old, _) in files.items()]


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
