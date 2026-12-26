"""Visual history (O1154): any content file as it was, beside what it is now, cut into named parts, and only the chosen parts put back.

A version is a commit of the repository or a backup of a Forge save. The parts are the changed lines, cut by git's own diff, so putting
one back is exact; each part is named after the block of the file it stands in. Reads git, writes only through core/file_plan.py."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from xml.etree import ElementTree

from .configs_store import digest
from .file_plan import FilePlan, PlanError
from .publish_store import AREAS, SECRET_PATH, area_of, parse_status

CONTENT = ("monsters", "spells", "npcs", "quests", "items", "map", "texts", "configs", "sprites")
LOADS = "if not (loadstring or load)(io.read('*a')) then os.exit(1) end"
LABEL = {a[0]: a[1] for a in AREAS}
TEXT, PICTURE, SOUND = (".lua", ".xml", ".json", ".csv", ".tsv", ".md", ".txt", ".sums"), (".png", ".webp"), (".ogg",)
ROOTS = ("server/data", "server/tools/areaplan", "client/overlay", "client/tools/sprites/art_import", "website/plugins/chaos/assets")
MOST_PARTS, MOST_BYTES = 400, 8 * 1024 * 1024
CHECKS = {"monsters": ("server/tools/tune_monsters.py --check", "tools/ci/check_content.py", "server/tools/onehit_model.py --check"), "items": ("tools/ci/check_content.py", "server/tools/gen_item_prices.py --check"),
          "npcs": ("tools/ci/check_npc_prices.py", "tools/ci/check_quest_npcs.py"), "spells": ("tools/ci/check_content.py", "tools/ci/check_attack_counts.py", "tools/ci/check_class_access.py", "tools/ci/check_spell_forms.py"),
          "texts": ("tools/ci/check_pt_terms.py", "tools/ci/check_locales.py"), "quests": ("tools/ci/check_quest_npcs.py", "tools/ci/check_pt_terms.py"), "map": ("server/tools/campaign_spec_test.py",)}


def lines_of(text: str) -> List[str]:
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def deep(line: str) -> int:
    return len(line) - len(line.lstrip(" \t")) if line.strip() else 10 ** 6


def named(line: str) -> str:
    """the name a line gives its block: name = "X", "name": "X", <monster name="X", id = "x", key = {"""
    found = {k.lower(): v for k, v in re.findall(r'"?\b(id|name|key|monster|title)"?\s*[=:]\s*"((?:[^"\\]|\\.){1,80})"', line, re.I)}
    if found:
        return found.get("name") or found.get("monster") or found.get("title") or found.get("id") or found.get("key") or ""
    m = re.match(r'\s*(?:\["?([^"\]]+)"?\]|"([^"]+)"|([\w.]+))\s*[=:]\s*[\[{(]', line) or re.match(r"\s*<([\w-]+)[\s>]", line)
    return next((g for g in m.groups() if g), "") if m else ""


def owner(lines: List[str], at: int) -> List[str]:
    """the names of the blocks round a line, the outer one first"""
    out: List[str] = []
    if at >= len(lines):
        return out
    here = deep(lines[at])
    if here >= 10 ** 6:
        here = min((deep(q) for q in lines[max(0, at - 3): at + 4]), default=0)
    j = at - 1
    while j >= 0 and here > 0:
        d = deep(lines[j])
        if d < here and not re.match(r"\s*(?:[\]})]+[,;]?|</[\w-]+>)\s*$", lines[j]):
            name = named(lines[j])
            if not name or not re.search(r'\b(id|name)"?\s*[=:]\s*"', lines[j]):  # the first lines inside may carry the name of the block
                inner = deep(lines[j + 1]) if j + 1 < len(lines) else 0
                for q in lines[j + 1: j + 9]:
                    if deep(q) == inner and re.match(r'\s*"?(id|name|key)"?\s*[=:]\s*"', q):
                        name = named(q)
                        if re.match(r'\s*"?name"?\s*[=:]', q):
                            break
            if name:
                out.append(name)
            here = d
        j -= 1
    return out[::-1]


def fields(old: str, new: str) -> List[List[str]]:
    """[name, before, after] of the values that differ, when both sides hold the same names"""
    rx = re.compile(r'(?:"(\w+)"|\b([A-Za-z_][\w-]*))\s*[=:]\s*("(?:[^"\\]|\\.)*"|-?[\w.]+)')
    a, b = ([(m[1] or m[2], m[3].strip('"')) for m in rx.finditer(t)] for t in (old, new))
    if not a or [k for k, _ in a] != [k for k, _ in b] or rx.sub("", old) != rx.sub("", new):
        return []
    return [[k, v, w] for (k, v), (_, w) in zip(a, b) if v != w][:20]


class HistoryStore(FilePlan):
    KIND = "history"
    ACTIONS = ("recent", "find", "versions", "compare", "diff", "try")

    def __init__(self, cfg: Any, configs: Any, item_name: Callable[[int], str], again: Callable[[], None] = lambda: None) -> None:
        super().__init__(cfg, configs)
        self.item_name, self.again = item_name, again

    def reload(self) -> None:
        self.again()

    # ---------------------------------------------------------------- git and the backups
    def _git(self, *args: str) -> Optional[bytes]:
        try:
            r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=self.repo, capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            raise PlanError("O histórico precisa do git neste computador.")
        return r.stdout if r.returncode == 0 else None

    @staticmethod
    def holds(path: str) -> bool:
        return path.startswith(tuple(r + "/" for r in ROOTS)) and path.endswith(TEXT + PICTURE + SOUND) and area_of(path) in CONTENT and not SECRET_PATH.search(path)

    def _path(self, v: Any) -> str:
        if not isinstance(v, str) or ".." in v.split("/") or "\\" in v or not self.holds(v):
            raise PlanError("Escolha um arquivo da lista.")
        return v

    def _now(self, path: str) -> Optional[bytes]:
        p = self.repo / path
        return p.read_bytes() if p.is_file() and not p.is_symlink() else None

    def content(self, path: str, version: Any) -> Optional[bytes]:
        """the bytes of a file in a version; None when it was not there"""
        if version == "now":
            return self._now(path)
        if isinstance(version, str) and re.fullmatch(r"[0-9a-f]{40}", version):
            return self._git("show", f"{version}:{path}")
        if isinstance(version, str) and version in {b["id"] for b in self._backups(path)}:
            return (self.cfg.backups_dir() / version[4:]).read_bytes()
        raise PlanError("Esta versão não existe mais.")

    def _backups(self, path: str) -> List[Dict[str, Any]]:
        """what the Forge kept before its own saves; a backup knows only the file's name, so a name two files share has none"""
        name, folder = Path(path).name, self.cfg.backups_dir()
        same = (self._git("ls-files", "--", f"*/{name}") or b"").decode("utf-8", "replace").split("\n")
        if not folder.is_dir() or len([q for q in same if q]) > 1:
            return []
        out = []
        for p in folder.glob(f"*_{name}.bak"):
            m = re.fullmatch(r"(\d{8}_\d{6})_" + re.escape(name) + r"\.bak", p.name)
            if m:
                out.append({"id": f"bak:{p.name}", "at": int(time.mktime(time.strptime(m[1], "%Y%m%d_%H%M%S"))), "what": "", "kind": "save"})
        return out

    # ---------------------------------------------------------------- what the page lists
    def overview(self) -> Dict[str, Any]:
        return {"areas": [[a, LABEL[a]] for a in CONTENT], **self.recent({})}

    def _row(self, path: str, kind: str = "changed") -> Dict[str, Any]:
        p = Path(path)
        return {"path": path, "name": p.stem.replace("_", " ") if p.suffix in (".xml", ".png", ".webp", ".ogg") else p.name, "area": area_of(path), "kind": kind}

    def recent(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """the changes that are not published yet, then the last commits that touched content"""
        skip = body.get("skip") if type(body.get("skip")) is int and 0 <= body["skip"] < 100000 else 0
        raw = (self._git("log", "--no-merges", f"--skip={skip}", "-n", "60", "--format=%x01%H%x09%ct%x09%s", "--name-status", "--no-renames", "HEAD", "--", *ROOTS) or b"").decode("utf-8", "replace")
        out = []
        for block in raw.split("\x01")[1:]:
            head, *rows = block.strip("\n").split("\n")
            sha, at, what = head.split("\t", 2)
            files = [self._row(r.split("\t", 1)[1], {"A": "new", "D": "removed"}.get(r[0], "changed")) for r in rows if "\t" in r and self.holds(r.split("\t", 1)[1])]
            if files:
                out.append({"sha": sha, "at": int(at), "what": what, "files": files[:200], "more": max(0, len(files) - 200)})
        mine = [] if skip else [self._row(f["path"], f["kind"]) for f in parse_status((self._git("status", "--porcelain=v1", "-z", "-uall", "--", *ROOTS) or b"").decode("utf-8", "replace")) if self.holds(f["path"])]
        return {"mine": mine, "log": out, "skip": skip + 60, "end": raw.count("\x01") < 60}

    def find(self, body: Dict[str, Any]) -> Dict[str, Any]:
        words = re.findall(r"[\w'-]+", str(body.get("text") or "").lower())
        if not words:
            return {"files": []}
        names = (self._git("ls-files", "--", *ROOTS) or b"").decode("utf-8", "replace").split("\n")
        hits = [n for n in names if n and all(w in Path(n).name.lower() for w in words) and self.holds(n)]
        return {"files": [self._row(n) for n in sorted(hits, key=lambda n: (len(Path(n).name), n))[:80]]}

    def versions(self, body: Dict[str, Any]) -> Dict[str, Any]:
        path = self._path(body.get("path"))
        now = self._now(path)
        raw = (self._git("log", "-n", "60", "--format=%H%x09%ct%x09%s", "HEAD", "--", path) or b"").decode("utf-8", "replace")
        rows = [dict(zip(("id", "at", "what"), q.split("\t", 2)), kind="commit") for q in raw.splitlines()]
        for r in rows:
            r["at"] = int(r["at"])
        rows = sorted(rows + self._backups(path), key=lambda r: -r["at"])[:80]
        if not rows:
            raise PlanError("Este arquivo ainda não tem histórico.")
        pick = str(body.get("before") or "")
        if re.fullmatch(r"[0-9a-f]{40}", pick):  # opened from a publication: the file as it was before it
            older = [r["id"] for r in rows if r["kind"] == "commit"]
            pick = older[older.index(pick) + 1] if pick in older[:-1] else ""
        at = pick or next((r["id"] for r in rows if self.content(path, r["id"]) != now), rows[0]["id"])
        return {**self._row(path), "versions": rows, "at": at, "here": now is not None, "form": self._form(path), "compare": self.compare({"path": path, "from": at})}

    @staticmethod
    def _form(path: str) -> str:
        return "picture" if path.endswith(PICTURE) else "sound" if path.endswith(SOUND) else "text"

    # ---------------------------------------------------------------- the parts
    def _hunks(self, old: str, new: str) -> List[Tuple[int, int, int, int]]:
        """(first line, lines) of the old and of the new text, from git's diff"""
        with tempfile.TemporaryDirectory() as d:
            for name, text in (("a", old), ("b", new)):
                (Path(d) / name).write_bytes(text.encode("utf-8"))
            r = subprocess.run(["git", "-c", "core.autocrlf=false", "diff", "--no-index", "--no-color", "--no-ext-diff", "--text", "-U0", "--histogram", "a", "b"], cwd=d, capture_output=True, timeout=60)
        out = []
        for m in re.finditer(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", r.stdout, re.M):
            a, n, b, k = int(m[1]), int(m[2] or 1), int(m[3]), int(m[4] or 1)
            a, b = a - (1 if n else 0), b - (1 if k else 0)
            if n == k and 1 < n <= 60:  # rows changed side by side are parts of their own
                out += [(a + i, 1, b + i, 1) for i in range(n)]
            else:
                out.append((a, n, b, k))
        return out

    def parts(self, path: str, old: str, new: str) -> List[Dict[str, Any]]:
        a, b, out = lines_of(old), lines_of(new), []
        for i, n, j, k in self._hunks(old, new):
            was, now = "".join(a[i:i + n]), "".join(b[j:j + k])
            where = owner(b, j) if k else owner(a, i)
            own = next((named(q) for q in (b[j:j + k] or a[i:i + n]) if named(q) and re.search(r'\b(id|name|key|monster)"?\s*[=:]\s*"', q)), "")
            ids = {int(q) for t in (was, now) for q in (re.findall(r'<item\b[^>]*\bid="(\d+)"', t) if path.endswith(".xml") else re.findall(r"\{(\d{4,5}), ", t) if re.search(r"loot|drop|gear", path) else [])}
            looks = [re.search(r'<look\b[^>]*\btype="(\d+)"', t) for t in (was, now)]
            out.append({"at": [i, n, j, k], "kind": "changed" if n and k else "removed" if n else "new", "where": [*where, *([own] if own and not own.isdigit() and own not in where else [])][-4:], "line": j + 1, "old": was[:6000], "new": now[:6000],
                        "fields": fields(was, now) if n == k else [], "items": {str(q): self.item_name(q) for q in sorted(ids)[:30] if not (self.item_name(q) or "item #").startswith("item #")}, "looks": [int(q[1]) if q else 0 for q in looks] if any(looks) and (looks[0] and looks[0][1]) != (looks[1] and looks[1][1]) else None})
        return out

    @staticmethod
    def _mark(a: Optional[bytes], b: Optional[bytes]) -> str:
        return digest((a or b"\1").hex() + "\0" + (b or b"\1").hex())

    @staticmethod
    def _made(path: str, data: Optional[bytes]) -> bool:
        head = (data or b"")[:600].decode("utf-8", "replace")
        return "GENERATED" in head or "do not edit by hand" in head.lower()

    def compare(self, body: Dict[str, Any]) -> Dict[str, Any]:
        path = self._path(body.get("path"))
        old, new = self.content(path, body.get("from")), self._now(path)
        out = {"from": body.get("from"), "mark": self._mark(old, new), "same": old == new, "made": self._made(path, new if new is not None else old), "had": old is not None, "size": [len(old or b""), len(new or b"")], "parts": [], "more": 0, "whole": ""}
        if self._form(path) != "text" or old is None or new is None:
            return out
        if max(len(old), len(new)) > MOST_BYTES:
            return {**out, "whole": "O arquivo é grande demais para separar em partes."}
        try:
            rows = self.parts(path, old.decode("utf-8"), new.decode("utf-8"))
        except UnicodeDecodeError:
            return {**out, "whole": "O arquivo não é um texto que eu saiba separar em partes."}
        return {**out, "parts": rows[:MOST_PARTS], "more": max(0, len(rows) - MOST_PARTS)}

    # ---------------------------------------------------------------- putting back
    def _sound(self, path: str, text: str) -> None:
        """the file must still be one: a part that needs another one is refused here"""
        why = PlanError("Só com estas partes o arquivo fica quebrado. Volte também as partes vizinhas.")
        try:
            if path.endswith(".json"):
                json.loads(text)
            elif path.endswith(".xml"):
                ElementTree.fromstring(text.encode("utf-8"))
        except (ValueError, ElementTree.ParseError):
            raise why
        lua = shutil.which("luajit") or shutil.which("lua5.3")
        if path.endswith(".lua") and lua:
            r = subprocess.run([lua, "-e", LOADS], input=text.encode("utf-8"), capture_output=True, timeout=30)
            if r.returncode:
                raise why

    def plan(self, body: Dict[str, Any]) -> Dict[str, Any]:
        path = self._path(body.get("path"))
        old, new = self.content(path, body.get("from")), self._now(path)
        if body.get("mark") != self._mark(old, new):
            raise PlanError("O arquivo mudou desde a comparação. Abra de novo.")
        if self._made(path, new if new is not None else old) or area_of(path) == "generated":
            raise PlanError("Este arquivo é feito por um gerador. Volte o arquivo de onde ele sai.")
        if old is None:
            raise PlanError("O arquivo ainda não existia nesta versão.")
        name = f"{Path(path).name}, versão anterior"
        text = self._form(path) == "text"
        if body.get("all") or not text or new is None:
            done: Any = old.decode("utf-8") if text else old
            if text:
                self._sound(path, done)
            return {"files": {path: ((new.decode("utf-8") if text else new) if new is not None else None, done)}, "problems": [], "name": name}
        a, b = old.decode("utf-8"), new.decode("utf-8")
        rows, want = self.parts(path, a, b), body.get("parts")
        if not isinstance(want, list) or not want or any(type(q) is not int or not 0 <= q < len(rows) for q in want):
            raise PlanError("Marque o que deve voltar.")
        was, lines = lines_of(a), lines_of(b)
        for q in sorted(set(want), reverse=True):
            i, n, j, k = rows[q]["at"]
            lines[j:j + k] = was[i:i + n]
        done = "".join(lines)
        self._sound(path, done)
        return {"files": {path: (b, done)}, "problems": [], "name": name}

    def checks(self, body: Dict[str, Any], plan: Dict[str, Any]) -> List[Dict[str, Any]]:
        path = next(iter(plan["files"]))
        names = [*CHECKS.get(area_of(path), ()), "tools/ci/check_names.py"]
        rows = [{"label": n.split(" ")[0], "kind": "checagem", "cmd": [sys.executable, "-I", *n.split(" ")], "cwd": ""} for n in names if (self.repo / n.split(" ")[0]).is_file()]
        have = {r["label"] for r in rows}
        return rows + ([c for c in self.configs.checks_of(Path(path).name) if c["label"] not in have] if path.endswith("_config.lua") else [])

    def start_try(self, body: Dict[str, Any]) -> Dict[str, Any]:
        p = self._ready(body)
        name = Path(next(iter(p["files"]))).name
        return self.configs.try_files(p["files"], self.checks(body, p), f"Testar: {p['name']}", self.configs.makers_of(name) if name.endswith("_config.lua") else ())
