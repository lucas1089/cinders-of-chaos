"""The server's *_config.lua files as forms: read as a tree, changed in place, tried in a throwaway copy, then written.

The page sends only places and plain values. No Lua text of a request ever reaches a file.
"""
from __future__ import annotations

import concurrent.futures
import difflib
import hashlib
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import lua_tree
from .config import ForgeConfig, ensure_under
from .jobs import JobManager, JobRecord
from .undo import put_back, seal, write_files

FOLDER = "server/data/scripts/chaos"
MAX_CHECKS = 40
CHECK_SECONDS = 240


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def read_lua(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def unified(old: str, new: str, rel: str) -> str:
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True), f"a/{rel}", f"b/{rel}", n=2))


def compiles(text: str) -> str:
    """what the Lua compilers of this machine say of the text; '' when they take it (or none is here)"""
    for tool in (["luajit", "-b", "-", os.devnull], ["luac5.3", "-p", "-"]):
        exe = shutil.which(tool[0])
        if not exe:
            continue
        r = subprocess.run([exe, *tool[1:]], input=text.encode("utf-8"), capture_output=True, timeout=30)
        if r.returncode and b"unknown luaJIT command" not in r.stderr:
            return r.stderr.decode("utf-8", "replace").strip()[:400]
    return ""


class LuaFile:
    """one file of the repository behind the forms"""

    def __init__(self, cfg: ForgeConfig, rel: str) -> None:
        self.cfg = cfg
        self.rel = rel
        repo = cfg.resolved_repo_dir()
        self.path = ensure_under(repo / rel, repo / "server" / "data")

    def text(self) -> str:
        return read_lua(self.path)

    def changed(self, sha: str, edits: Any) -> Tuple[str, str]:
        """(old, new) text; the page's places only fit the text it was shown"""
        old = self.text()
        if digest(old) != sha:
            raise lua_tree.LuaError("O arquivo mudou no disco. Abra de novo antes de gravar.")
        if not isinstance(edits, list) or not 0 < len(edits) <= 2000 or not all(isinstance(e, dict) for e in edits):
            raise lua_tree.LuaError("Nada para gravar.")
        safe = []
        for e in edits:
            q = {k: e[k] for k in ("at", "op", "value", "index") if k in e}
            if q.get("op") == "add":
                if not isinstance(q.get("value"), (dict, list, str, int, float, bool)):
                    raise lua_tree.LuaError("Linha nova sem valor.")
                q["row"] = q.pop("value")
            safe.append(q)
        new = lua_tree.change(old, safe)
        bad = compiles(new)
        if bad:
            raise lua_tree.LuaError(f"O Lua não aceitou a mudança: {bad}")
        return old, new

    def write(self, old: str, new: str, kind: str) -> Dict[str, Any]:
        stamp = time.strftime("%Y%m%d_%H%M%S")
        folder = self.cfg.backups_dir()
        folder.mkdir(parents=True, exist_ok=True)
        backup = folder / f"{stamp}_{self.path.name}.bak"
        rows = write_files(self.path.parent, {self.path.name: (old.encode("utf-8"), new.encode("utf-8"))}, folder, stamp)
        return seal({"kind": kind, "name": self.path.name, "backup": str(backup), "timestamp": stamp, "files": rows})


def restore(cfg: ForgeConfig, entry: Dict[str, Any]) -> Dict[str, Any]:
    root = cfg.resolved_repo_dir() / "server"
    put_back(entry["files"], root)
    return {"ok": True, "name": entry.get("name", ""), "message": f"Desfeito: {entry.get('name', '')}"}


LINKED = ("client/tools/sprites/", "docs/")  # the source art, which no maker of a tab writes: a trial links it, 90 MB less to copy
NEEDS_MORE = re.compile(r"usage:[^\n]*\.py +(--check +)?[A-Z][A-Z_]{2,}|python3 -I [^\n]*--check [a-z]+/")  # a tool that asks for the installed server or a file never runs alone


NEEDS_ART = ("client/tools/gen_dungeon_banners.py",)  # it writes only with the pair and the item tables in hand: `plan`, then `build`


class ConfigsStore:
    def __init__(self, cfg: ForgeConfig, jobs: JobManager) -> None:
        self.cfg = cfg
        self.jobs = jobs
        self.repo = cfg.resolved_repo_dir()
        self._lock = threading.Lock()
        self._users: Optional[Dict[str, List[Dict[str, Any]]]] = None
        self.saves: Callable[[], List[Dict[str, Any]]] = list  # every save that can still be undone, of every tab (forge.py)

    def file(self, name: str) -> LuaFile:
        if not re.fullmatch(r"[a-z0-9_]+_config\.lua", str(name)) or not (self.repo / FOLDER / name).is_file():
            raise KeyError(f"Config desconhecido: {name}")
        return LuaFile(self.cfg, f"{FOLDER}/{name}")

    def tree(self, name: str) -> Dict[str, Any]:
        f = self.file(name)
        text = f.text()
        head = []
        for line in text.splitlines():
            if not line.startswith("--"):
                break
            head.append(line.lstrip("- ").rstrip())
        return {"name": name, "rel_path": f.rel, "sha": digest(text), "lines": text.count("\n") + 1, "about": " ".join(head)[:1500],
                "tree": lua_tree.view(lua_tree.parse(text), text), "checks": [{k: c[k] for k in ("label", "kind")} for c in self.checks_of(name)]}

    def diff(self, name: str, sha: str, edits: Any) -> Dict[str, Any]:
        f = self.file(name)
        old, new = f.changed(sha, edits)
        return {"ok": True, "changed": old != new, "diff": unified(old, new, f.rel)}

    def save(self, name: str, sha: str, edits: Any) -> Dict[str, Any]:
        f = self.file(name)
        with self._lock:
            old, new = f.changed(sha, edits)
            if old == new:
                return {"ok": True, "changed": False, "message": "Nada mudou."}
            entry = f.write(old, new, "config_save")
        return {"ok": True, "changed": True, "undo_entry": entry, "detail": self.tree(name)}

    # ---------------------------------------------------------------- what reads a config
    def checks_of(self, name: str) -> List[Dict[str, Any]]:
        """the tests, models and generators of the repository that name this file"""
        if self._users is None:
            self._users = self._scan()
        stem = re.sub(r"_(config|data)\.lua$", "", name)
        rows = sorted(self._users.get(name, []), key=lambda c: (not c["label"].split("/")[-1].startswith(stem), c["kind"] != "teste", c["label"]))
        return rows[:MAX_CHECKS]

    def _scan(self) -> Dict[str, List[Dict[str, Any]]]:
        repo, out = self.repo, {}
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        wanted = re.compile(r"\b([a-z0-9_]+_config\.lua|achievements_data\.lua)\b")
        places = [("server/tests", "*_test.lua", "teste"), ("server/tools", "*_model.py", "modelo"), ("server/tools", "*_model.lua", "modelo"),
                  ("server/tools", "gen_*.py", "gerado"), ("server/tools", "gen_*.lua", "gerado"), ("server/tools", "*_coverage.lua", "modelo"),
                  ("client/tools", "gen_*.py", "gerado"), ("tools/forge", "gen_*.py", "gerado"), ("tools/ci", "check_*.py", "checagem")]
        for folder, glob, kind in places:
            for path in sorted((repo / folder).glob(glob)):
                if path.name.endswith("_test.py"):
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
                names = set(wanted.findall(text))
                if not names or (kind in ("modelo", "gerado") and "--check" not in text) or NEEDS_MORE.search(text):
                    continue
                rel = f"{folder}/{path.name}"
                if path.suffix == ".py":
                    cmd, cwd = [sys.executable, "-I", rel] + (["--check"] if kind != "checagem" else []), ""
                elif lua:
                    cmd, cwd = [lua, rel.split("/", 1)[1]] + (["--check"] if kind != "teste" else []), "server"
                else:
                    continue
                row = {"label": rel, "kind": kind, "cmd": cmd, "cwd": cwd}
                if kind == "gerado" and rel in NEEDS_ART:
                    row["again"] = f"python3 -I {rel} build --dat Tibia.dat --spr Tibia.spr"
                elif kind == "gerado":
                    row["again"] = ("cd server && luajit " + rel.split("/", 1)[1] if path.suffix == ".lua" else f"python3 -I {rel}") + (" --write" if '"--write"' in text or "'--write'" in text else "")
                for n in names:
                    out.setdefault(n, []).append(row)
        return out

    def makers_of(self, name: str) -> Tuple[Dict[str, Any], ...]:
        """what makes the generated files that read this config, ready to run"""
        out = []
        for c in self.checks_of(name):
            if c["kind"] == "gerado" and c["label"] not in NEEDS_ART:
                cmd = [a for a in c["cmd"] if a != "--check"] + (["--write"] if c["again"].endswith(" --write") else [])
                out.append({"label": c["label"], "kind": "gerado", "cmd": cmd, "cwd": c["cwd"]})
        return tuple(out)

    def _moved(self) -> Dict[str, Optional[bytes]]:
        """the tracked files that differ from the last commit, with their bytes"""
        r = subprocess.run(["git", "diff", "--name-only", "-z", "HEAD"], cwd=self.repo, capture_output=True, timeout=60)
        return {n: (self.repo / n).read_bytes() if (self.repo / n).is_file() else None for n in r.stdout.decode("utf-8", "replace").split("\0") if n}

    def start_remake(self, tools: Tuple[Dict[str, Any], ...], undo: Any, kind: str, label: str) -> Dict[str, Any]:
        """runs generators in the repository; `undo(kind, entry)` gets what they moved"""
        def run(rec: JobRecord) -> None:
            was, rows, saves = self._moved(), [], self.saved()
            for c in tools:
                if not rec.cancel_requested:
                    rows += self._side_by_side(rec, self.repo, [c])
            moved = []
            for rel, now in self._moved().items():
                if rel in was:
                    old = was[rel]
                else:
                    old = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=self.repo, capture_output=True, timeout=60).stdout
                if old is not None and old != now:
                    moved.append({"path": str(self.repo / rel), "old_bytes": old, "existed": True})
            for rel in set(was) - set(self._moved()):  # made again as it was committed
                moved.append({"path": str(self.repo / rel), "old_bytes": was[rel], "existed": True})
            now = self.saved()  # what another tab saved or took back meanwhile is that tab's, never part of this undo
            theirs = {Path(f["path"]).resolve() for key in set(saves) ^ set(now) for f in {**saves, **now}[key].get("files") or ()}
            moved = [f for f in moved if Path(f["path"]).resolve() not in theirs]
            if moved:
                undo(kind, seal({"kind": kind, "name": label, "files": moved, "timestamp": time.strftime("%Y%m%d_%H%M%S")}))
            rec.result = {"checks": rows, "moved": [str(Path(f["path"]).relative_to(self.repo)) for f in moved]}
            rec.status = "canceled" if rec.cancel_requested else "failed" if any(q["status"] == "failed" for q in rows) else "passed"
        return self.jobs.start(kind=f"{kind}:remake", label=label, runner=run, assignee=f"forge-{kind}")

    def saved(self) -> Dict[int, Dict[str, Any]]:
        """the saves that can be undone now, by identity"""
        return {id(e): e for e in self.saves()}

    # ---------------------------------------------------------------- trying a change
    def try_change(self, rel: str, old: str, new: str, checks: List[Dict[str, Any]], label: str) -> Dict[str, Any]:
        return self.try_files({rel: (old, new)}, checks, label)

    def try_files(self, files: Dict[str, Tuple[Optional[str], Optional[str]]], checks: List[Dict[str, Any]], label: str, before: Tuple[Dict[str, Any], ...] = ()) -> Dict[str, Any]:
        """`before`: what makes generated files again in the copy first, one after another. Runs the checks on a copy of the repository that holds the change; the real files are not touched"""
        trials = self.repo / "tools" / "forge" / "out" / "trial"
        for left in trials.iterdir() if trials.is_dir() else ():  # a Forge that was closed during a trial leaves its copy
            if re.fullmatch(r"[0-9a-f]{12}", left.name) and not left.is_symlink() and time.time() - left.stat().st_mtime > 3600:
                shutil.rmtree(left, ignore_errors=True)
        folder = trials / uuid.uuid4().hex[:12]

        def run(rec: JobRecord) -> None:
            try:
                self._copy(folder)
                for rel, (_, new) in files.items():
                    self._put(folder / rel, new)
                for c in before:
                    if not rec.cancel_requested:
                        self._side_by_side(rec, folder, [c])
                rows = self._side_by_side(rec, folder, checks)
                red = [r for r in rows if r["status"] == "failed"]
                if red and not rec.cancel_requested:  # was it red before the change too?
                    for rel, (old, _) in files.items():
                        self._put(folder / rel, old)
                    for c in before:
                        self._side_by_side(None, folder, [c])
                    was = {r["label"]: r["status"] for r in self._side_by_side(None, folder, [c for c in checks if c["label"] in {r["label"] for r in red}])}
                    for r in red:
                        if was.get(r["label"]) == "failed":
                            r["status"], r["before"] = "skipped", True
                rec.result = {"checks": rows}
                rec.output = "\n\n".join(f"$ {r['command']}\n{r['output']}" for r in rows if r["status"] == "failed")
            finally:
                shutil.rmtree(folder, ignore_errors=True)
            # last: whoever waits for the job finds the copy gone
            rec.status = "canceled" if rec.cancel_requested else "failed" if any(r["status"] == "failed" for r in rows) else "passed"

        return self.jobs.start(kind="config:try", label=label, runner=run, assignee="forge-config")

    def start_try(self, name: str, sha: str, edits: Any) -> Dict[str, Any]:
        f = self.file(name)
        old, new = f.changed(sha, edits)
        checks = self.checks_of(name)
        if not checks:
            raise lua_tree.LuaError("Nenhum teste ou modelo do repositório lê este arquivo.")
        return self.try_change(f.rel, old, new, checks, f"Testar {name}")

    def _copy(self, folder: Path) -> None:
        r = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=self.repo, capture_output=True, timeout=60)
        names = [n for n in r.stdout.decode("utf-8", "replace").split("\0") if n and not n.startswith(("unity/", "android/", "mapeditor/", "launcher/", "desktop/"))]
        if r.returncode or not names:
            raise lua_tree.LuaError("O teste numa cópia precisa do git e do repositório.")
        made = set()
        for n in names:
            src, dst = self.repo / n, folder / n
            if src.is_symlink() or not src.is_file():
                continue
            if dst.parent not in made:
                dst.parent.mkdir(parents=True, exist_ok=True)
                made.add(dst.parent)
            if not n.startswith(LINKED) or n.endswith((".lua", ".xml", ".json", ".csv", ".py", ".md", ".sums", ".txt")):
                shutil.copyfile(src, dst)  # a tool that writes in the copy never reaches the real file
            else:
                try:
                    os.link(src, dst)
                except OSError:
                    shutil.copyfile(src, dst)

    @staticmethod
    def _put(path: Path, text: Any) -> None:
        """None: the file is not there"""
        if text is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink(missing_ok=True)  # the copy may hold a link to the real file (_copy)
            path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))

    def _side_by_side(self, rec: Optional[JobRecord], folder: Path, checks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        done = [0]

        def one(c: Dict[str, Any]) -> Dict[str, Any]:
            row = {"label": c["label"], "kind": c["kind"], "command": c.get("again") or " ".join(c["cmd"][1 if "-I" not in c["cmd"] else 0:]), "output": ""}
            if rec and rec.cancel_requested:
                return dict(row, status="canceled")
            p = subprocess.Popen(c["cmd"], cwd=folder / c["cwd"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            end = time.time() + CHECK_SECONDS
            out = b""
            while True:
                try:
                    out, _ = p.communicate(timeout=0.5)
                    break
                except subprocess.TimeoutExpired:
                    if time.time() > end or (rec and rec.cancel_requested):
                        p.kill()
                        out, _ = p.communicate()
                        break
            said = out.decode("utf-8", "replace").strip()
            row["output"] = said[-1500:]
            if rec and rec.cancel_requested:
                row["status"] = "canceled"
            elif time.time() > end:
                row["status"], row["output"] = "skipped", f"Passou de {CHECK_SECONDS} segundos."
            elif p.returncode == 0:
                row["status"] = "passed"
            elif "ModuleNotFoundError" in said or "No module named" in said:
                row["status"] = "skipped"
            else:
                row["status"] = "failed"
            done[0] += 1
            if rec:
                rec.progress = int(done[0] * 95 / len(checks))
                rec.steps.append({"key": row["label"], "label": row["label"], "command": row["command"], "status": row["status"], "exit_code": p.returncode, "output": row["output"]})
            return row

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(4, (os.cpu_count() or 2)))) as pool:
            return list(pool.map(one, checks))
