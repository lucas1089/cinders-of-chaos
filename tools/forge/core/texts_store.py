"""EN / PT-BR translation store for Cinders Forge Phase 4 (server i18n_strings.lua + client pt_br.lua)."""
from __future__ import annotations

import bisect
import difflib
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import ForgeConfig, ensure_under

VALID_SOURCES = ("server", "client")

SOURCE_REL = {
    "server": "server/data/scripts/chaos/i18n_strings.lua",
    "client": "client/overlay/modules/client_chaos_locale/pt_br.lua",
}

ENTRY_RE = re.compile(
    r'(?m)^([ \t]*)\["((?:[^"\\]|\\.)*)"\]\s*=\s*(\n[ \t]*)?"((?:[^"\\]|\\.)*)"([ \t]*,?)'
)
PRINTF_RE = re.compile(r"%%|(%[-+0#]*\d*(?:\.\d+)?[diuoxXeEfFgGcsp])")  # no space flag: "30% chance" is prose
BRACE_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")


def _lua_unescape(s: str) -> str:
    out = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] == "\\" and i + 1 < n:
            nxt = s[i + 1]
            if nxt == "n":
                out.append("\n")
            elif nxt == "r":
                out.append("\r")
            elif nxt == "t":
                out.append("\t")
            elif nxt == '"':
                out.append('"')
            elif nxt == "\\":
                out.append("\\")
            else:
                out.append(nxt)
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _lua_escape(s: str) -> str:
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )


def _placeholders(text: str) -> Tuple[List[str], List[str]]:
    return ([q for q in PRINTF_RE.findall(text) if q], sorted(BRACE_RE.findall(text)))


def check_placeholders(en: str, pt: str) -> Optional[str]:
    if not pt.strip():
        return None
    en_pf, _ = _placeholders(en)
    pt_pf, _ = _placeholders(pt)
    if en_pf != pt_pf:
        return f"Placeholders % diferentes: EN={en_pf} vs PT={pt_pf}"
    return None


def _diff_text(old: str, new: str, label: str) -> str:
    if old == new:
        return ""
    return "".join(difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"a/{label}",
        tofile=f"b/{label}",
    ))


class TextsStore:
    def __init__(self, cfg: ForgeConfig):
        self.cfg = cfg
        self._lock = threading.RLock()
        self.undo_stack: List[Dict[str, Any]] = []
        self.entries: Dict[str, List[Dict[str, Any]]] = {"server": [], "client": []}
        self.raw_cache: Dict[str, str] = {"server": "", "client": ""}
        self.reload()

    def _repo(self) -> Path:
        return self.cfg.resolved_repo_dir()

    def _file_path(self, source: str) -> Path:
        src = source if source in VALID_SOURCES else "server"
        return self._repo() / SOURCE_REL[src]

    def reload(self) -> None:
        with self._lock:
            for src in VALID_SOURCES:
                p = self._file_path(src)
                if not p.is_file():
                    self.entries[src] = []
                    self.raw_cache[src] = ""
                    continue
                txt = p.read_text(encoding="utf-8", errors="replace")
                self.raw_cache[src] = txt
                newlines = [i for i, ch in enumerate(txt) if ch == "\n"]
                rows: List[Dict[str, Any]] = []
                for m in ENTRY_RE.finditer(txt):
                    en = _lua_unescape(m.group(2))
                    pt = _lua_unescape(m.group(4))
                    ph_err = check_placeholders(en, pt)
                    pf, br = _placeholders(en)
                    rows.append({
                        "key": en,
                        "pt": pt,
                        "line": bisect.bisect_left(newlines, m.start()) + 1,
                        "missing": not pt.strip(),
                        "same_as_en": bool(pt.strip()) and pt.strip() == en.strip(),
                        "placeholder_err": ph_err or "",
                        "has_placeholders": bool(pf or br),
                        "span": (m.start(), m.end()),
                    })
                self.entries[src] = rows

    def list_texts(
        self,
        source: str = "server",
        query: str = "",
        filter_key: str = "all",
        page: int = 1,
        page_size: int = 50,
    ) -> Dict[str, Any]:
        src = source if source in VALID_SOURCES else "server"
        q = (query or "").strip().lower()
        fk = (filter_key or "all").strip().lower()
        with self._lock:
            rows = list(self.entries.get(src) or [])
            server_n = len(self.entries.get("server") or [])
            client_n = len(self.entries.get("client") or [])

        counts = {
            "all": len(rows),
            "missing": sum(1 for r in rows if r["missing"]),
            "same_as_en": sum(1 for r in rows if r["same_as_en"]),
            "placeholder_err": sum(1 for r in rows if r["placeholder_err"]),
            "has_placeholders": sum(1 for r in rows if r["has_placeholders"]),
            "server_total": server_n,
            "client_total": client_n,
        }

        filtered = []
        for r in rows:
            if fk == "missing" and not r["missing"]:
                continue
            if fk == "same_as_en" and not r["same_as_en"]:
                continue
            if fk == "placeholder_err" and not r["placeholder_err"]:
                continue
            if fk == "has_placeholders" and not r["has_placeholders"]:
                continue
            if q:
                if q not in r["key"].lower() and q not in r["pt"].lower():
                    continue
            filtered.append({
                "key": r["key"],
                "pt": r["pt"],
                "line": r["line"],
                "missing": r["missing"],
                "same_as_en": r["same_as_en"],
                "placeholder_err": r["placeholder_err"],
                "has_placeholders": r["has_placeholders"],
            })

        page_size = max(15, min(200, int(page_size or 50)))
        total = len(filtered)
        total_pages = max(1, (total + page_size - 1) // page_size)
        page = max(1, min(total_pages, int(page or 1)))
        start = (page - 1) * page_size
        return {
            "source": src,
            "file": SOURCE_REL[src],
            "items": filtered[start : start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "counts": counts,
        }

    def _apply_change(self, source: str, key: str, pt_value: str, is_new: bool = False, text: Optional[str] = None) -> Tuple[str, str, Dict[str, Any]]:
        src = source if source in VALID_SOURCES else "server"
        p = self._file_path(src)
        old_text = p.read_text(encoding="utf-8") if text is None else text
        en = str(key or "")
        pt = str(pt_value if pt_value is not None else "")
        errors: List[Dict[str, str]] = []
        warnings: List[Dict[str, str]] = []
        if not en:
            errors.append({"field": "key", "message": "Chave EN não pode ficar vazia."})
        ph_err = check_placeholders(en, pt)
        if ph_err:
            errors.append({"field": "pt", "message": ph_err})
        if not pt.strip():
            warnings.append({"field": "pt", "message": "Tradução pt-BR vazia."})

        new_text = old_text
        if not errors:
            nl = "\r\n" if "\r\n" in old_text else "\n"
            escaped_en = _lua_escape(en)
            escaped_pt = _lua_escape(pt)
            if is_new:
                existing = {r["key"] for r in self.entries.get(src) or []}
                if en in existing:
                    errors.append({"field": "key", "message": "Essa chave EN já existe neste arquivo."})
                else:
                    indent = "\t\t" if src == "server" else "  "
                    line = f'{indent}["{escaped_en}"] = "{escaped_pt}",{nl}'
                    # the server's words stand one table deeper, under ["pt-BR"]: its own brace, not the file's
                    begin = old_text.find('["pt-BR"] = {') if src == "server" else 0
                    end_m = re.compile(r"(?m)^([ \t]*)\},?[ \t]*$").search(old_text, max(0, begin))
                    if end_m:
                        new_text = old_text[: end_m.start()] + line + old_text[end_m.start() :]
                    else:
                        new_text = old_text + ("" if old_text.endswith(("\n", "\r\n")) else nl) + line
            else:
                found = None
                for m in ENTRY_RE.finditer(old_text):
                    if _lua_unescape(m.group(2)) == en:
                        found = m
                        break
                if found is None:
                    errors.append({"field": "key", "message": "Chave EN não encontrada no arquivo."})
                else:
                    indent = found.group(1)
                    sep = found.group(3) or ""
                    comma = found.group(5) or ","
                    if sep:
                        replacement = f'{indent}["{escaped_en}"] ={sep}"{escaped_pt}"{comma}'
                    else:
                        replacement = f'{indent}["{escaped_en}"] = "{escaped_pt}"{comma}'
                    new_text = old_text[: found.start()] + replacement + old_text[found.end() :]

        validation = {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}
        return old_text, new_text, validation

    def preview_diff(self, source: str, key: str, pt_value: str, is_new: bool = False) -> Dict[str, Any]:
        src = source if source in VALID_SOURCES else "server"
        old_text, new_text, validation = self._apply_change(src, key, pt_value, is_new=is_new)
        diff = _diff_text(old_text, new_text, SOURCE_REL[src])
        return {
            "source": src,
            "file": SOURCE_REL[src],
            "changed": old_text != new_text,
            "diff": diff,
            "validation": validation,
        }

    def save_text(self, source: str, key: str, pt_value: str, is_new: bool = False) -> Dict[str, Any]:
        src = source if source in VALID_SOURCES else "server"
        old_text, new_text, validation = self._apply_change(src, key, pt_value, is_new=is_new)
        diff = _diff_text(old_text, new_text, SOURCE_REL[src])
        if not validation["ok"]:
            return {"ok": False, "error": "Corrija os erros antes de gravar.", "diff": diff, "validation": validation, "changed": False}
        if old_text == new_text:
            return {"ok": True, "changed": False, "diff": "", "validation": validation}

        root = self._repo().resolve()
        target = ensure_under(self._file_path(src), root)
        old_bytes = target.read_bytes()
        bdir = self.cfg.backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backup_path = bdir / f"{stamp}_texts_{src}.bak"
        backup_path.write_bytes(old_bytes)

        tmp = target.with_suffix(".lua.forge.tmp")
        tmp.write_bytes(new_text.encode("utf-8"))
        os.replace(tmp, target)

        undo_entry = {
            "kind": "text_save",
            "name": f"{src}: {key[:40]}",
            "files": [{"path": str(target), "old_bytes": old_bytes, "existed": True}],
            "backup": str(backup_path),
            "timestamp": stamp,
        }
        self.undo_stack.append(undo_entry)
        self.reload()
        return {"ok": True, "changed": True, "diff": diff, "validation": validation, "backup": str(backup_path), "undo_entry": undo_entry}

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        root = self._repo().resolve()
        restored = []
        for f in reversed(entry["files"]):
            p = ensure_under(Path(f["path"]), root)
            if f["existed"]:
                p.write_bytes(f["old_bytes"])
                restored.append(str(p))
        self.reload()
        return {"ok": True, "kind": entry["kind"], "name": entry["name"], "restored": restored}
