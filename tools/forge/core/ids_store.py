"""Storages, opcodes, action IDs, revscript scaffold, and calendar store (Phase 4)."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import ForgeConfig, ensure_under
from .undo import put_back, seal

STORAGE_MIN = 7100000
STORAGE_MAX = 7127999
SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{1,32}$")

STORAGE_ROW_RE = re.compile(r"^\|\s*(71\d{5})(?:\s*-\s*(71\d{5}))?\s*\|\s*(.+?)\s*\|$", re.M)
OPCODES_BLOCK_RE = re.compile(r"ChaosOpcodes\s*=\s*\{(.*?)\n\}", re.S)
OPCODE_ENTRY_RE = re.compile(r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(\d+)\s*,?(?:\s*--\s*(.*))?$", re.M)
OPCODE_LINE_RE = re.compile(r"^ChaosOpcodes\.(\w+)\s*=\s*(\d+)[^\S\n]*(?:--[^\S\n]*(.*))?$", re.M)  # the ones added after the first table
AID_LINE_RE = re.compile(r"\b(aid|AID|\w*[aA]ctionId|action_id|gateBlock)\s*=\s*(?:\{\s*(\d+)\s*,\s*(\d+)\s*\}|(\d+))")
AID_TABLE_RE = re.compile(r"\b(aid|actionId|action_id)\s*=\s*\{([^{}]*)\}")
AID_NAMED_RE = re.compile(r"\b(\w+)\s*=\s*(\d+)")
AID_BLOCK_RE = re.compile(r"\b(47\d{3})(?:\s*(?:-|\.\.|to)\s*(47\d{3}))?\b")  # the 47xxx numbers are the action ids of ours
MINIEVENTS_SLOTS_RE = re.compile(r"slots\s*=\s*\{([^}]+)\}")
MINIEVENTS_ROT_RE = re.compile(r"rotation\s*=\s*\{([^}]+)\}")
QUOTED_STR_RE = re.compile(r'"([^"]+)"')


class IdsStore:
    def __init__(self, cfg: ForgeConfig):
        self.cfg = cfg
        self._lock = threading.RLock()
        self.storages: List[Dict[str, Any]] = []
        self.storage_collisions: List[Dict[str, Any]] = []
        self.opcodes: List[Dict[str, Any]] = []
        self.opcode_collisions: List[Dict[str, Any]] = []
        self.aids: List[Dict[str, Any]] = []
        self.aid_tens: set[int] = set()
        self.reload()

    def _repo(self) -> Path:
        return self.cfg.resolved_repo_dir()

    def reload(self) -> None:
        with self._lock:
            self._load_storages()
            self._load_opcodes()
            self._load_aids()

    def _load_storages(self) -> None:
        readme = self._repo() / "server" / "README.md"
        blocks: List[Dict[str, Any]] = []
        if readme.is_file():
            txt = readme.read_text(encoding="utf-8", errors="replace")
            for m in STORAGE_ROW_RE.finditer(txt):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else start
                desc = m.group(3).strip()
                if start == STORAGE_MIN and end == 7100999:
                    # Umbrella row describing sub-blocks inside 7100000-7100999
                    umbrella = True
                else:
                    umbrella = False
                blocks.append({"start": start, "end": end, "size": end - start + 1, "desc": desc[:200], "umbrella": umbrella})
        blocks.sort(key=lambda b: (b["start"], b["end"]))

        # Check overlaps between non-umbrella blocks
        concrete = [b for b in blocks if not b["umbrella"]]
        collisions: List[Dict[str, Any]] = []
        for i, a in enumerate(concrete):
            for b in concrete[i + 1 :]:
                if b["start"] <= a["end"]:
                    collisions.append({
                        "range": f"{max(a['start'], b['start'])}-{min(a['end'], b['end'])}",
                        "a": f"{a['start']}-{a['end']}",
                        "b": f"{b['start']}-{b['end']}",
                    })
                else:
                    break
        self.storages = blocks
        self.storage_collisions = collisions

    def next_free_storage_block(self, size: int = 10) -> int:
        sz = max(1, min(1000, int(size or 10)))
        concrete = sorted(
            [(b["start"], b["end"]) for b in self.storages if not b["umbrella"]],
            key=lambda x: x[0],
        )
        # Start scanning above 7101000 to avoid the umbrella 7100000-7100999 region
        cur = 7101000
        for s, e in concrete:
            if e < cur:
                continue
            if cur + sz - 1 < s:
                return cur
            if s <= cur <= e or cur <= s <= cur + sz - 1:
                cur = e + 1
                # Align to 10s
                rem = cur % 10
                if rem:
                    cur += 10 - rem
        if cur + sz - 1 <= STORAGE_MAX:
            return cur
        return STORAGE_MAX - sz + 1

    def _load_opcodes(self) -> None:
        p = self._repo() / "server" / "data" / "scripts" / "chaos" / "chaos_constants.lua"
        ops: List[Dict[str, Any]] = []
        collisions: List[Dict[str, Any]] = []
        if p.is_file():
            txt = p.read_text(encoding="utf-8", errors="replace")
            bm = OPCODES_BLOCK_RE.search(txt)
            by_val: Dict[int, List[str]] = {}
            for m in [*(OPCODE_ENTRY_RE.finditer(bm.group(1)) if bm else ()), *OPCODE_LINE_RE.finditer(txt)]:
                name = m.group(1)
                val = int(m.group(2))
                note = (m.group(3) or "").strip()
                ops.append({"name": name, "opcode": val, "note": note[:160]})
                by_val.setdefault(val, []).append(name)
            for val, names in sorted(by_val.items()):
                if len(names) > 1:
                    collisions.append({"opcode": val, "names": names})
        ops.sort(key=lambda x: x["opcode"])
        self.opcodes = ops
        self.opcode_collisions = collisions

    def next_free_opcode(self) -> int:
        used = {o["opcode"] for o in self.opcodes}
        for code in range(130, 255):
            if code not in used:
                return code
        for code in range(50, 255):
            if code not in used:
                return code
        return 0

    def _load_aids(self) -> None:
        data = self._repo() / "server" / "data"
        out: List[Dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()
        tens: set[int] = set()  # the blocks of ten a number of ours falls in, whatever its line calls it

        def take(numbers: str) -> None:
            for m in AID_BLOCK_RE.finditer(numbers):
                tens.update(range(int(m.group(1)) // 10, int(m.group(2) or m.group(1)) // 10 + 1))

        for p in [*sorted((data / "scripts" / "chaos").rglob("*.lua")), *sorted((data / "lib").glob("*.lua"))]:
            txt = p.read_text(encoding="utf-8", errors="replace")
            take(txt)
            rows = [(m.group(1), int(m.group(2) or m.group(4)), int(m.group(3) or m.group(4))) for m in AID_LINE_RE.finditer(txt)]
            rows += [(f"{t.group(1)}.{m.group(1)}", int(m.group(2)), int(m.group(2))) for t in AID_TABLE_RE.finditer(txt) for m in AID_NAMED_RE.finditer(t.group(2))]
            for key, lo, hi in rows:
                val = f"{lo}-{hi}" if hi != lo else str(lo)
                sig = (p.name, key, val)
                if lo < 100 or lo > 65535 or sig in seen:
                    continue
                seen.add(sig)
                out.append({"file": p.relative_to(self._repo()).as_posix(), "key": key, "start": lo, "end": hi, "value": val})
        readme = self._repo() / "server" / "README.md"
        for line in readme.read_text(encoding="utf-8", errors="replace").splitlines() if readme.is_file() else ():
            if "action id" in line:
                take(line)
        out.sort(key=lambda x: (x["start"], x["file"]))
        self.aids, self.aid_tens = out, tens

    def next_free_aid(self) -> int:
        """the first of ten numbers nothing of ours names; 0 when 47200-47999 is full"""
        return next((t * 10 for t in range(4720, 4800) if t not in self.aid_tens), 0)

    def overview(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "storage_range": f"{STORAGE_MIN} – {STORAGE_MAX}",
                "storages": list(self.storages),
                "storage_collisions": list(self.storage_collisions),
                "next_storage_10": self.next_free_storage_block(10),
                "next_storage_20": self.next_free_storage_block(20),
                "next_storage_50": self.next_free_storage_block(50),
                "opcodes": list(self.opcodes),
                "opcode_collisions": list(self.opcode_collisions),
                "next_opcode": self.next_free_opcode(),
                "aids": list(self.aids),
                "next_aid": self.next_free_aid(),
            }

    def calendar_overview(self) -> Dict[str, Any]:
        repo = self._repo()
        cal_path = repo / "website" / "overlay" / "plugins" / "chaos" / "calendar" / "calendar_data.json"
        events: List[Dict[str, Any]] = []
        timezone = "UTC-3"
        tz_name = "America/Sao_Paulo"
        if cal_path.is_file():
            try:
                data = json.loads(cal_path.read_text(encoding="utf-8"))
                timezone = str(data.get("timezone") or timezone)
                tz_name = str(data.get("timezoneName") or tz_name)
                events = list(data.get("events") or [])
            except Exception:
                pass

        mini_path = repo / "server" / "data" / "scripts" / "chaos" / "minievents_config.lua"
        slots: List[str] = []
        rotation: List[str] = []
        if mini_path.is_file():
            txt = mini_path.read_text(encoding="utf-8", errors="replace")
            sm = MINIEVENTS_SLOTS_RE.search(txt)
            if sm:
                slots = QUOTED_STR_RE.findall(sm.group(1))
            rm = MINIEVENTS_ROT_RE.search(txt)
            if rm:
                rotation = QUOTED_STR_RE.findall(rm.group(1))

        return {
            "timezone": timezone,
            "timezone_name": tz_name,
            "label": "Horário de Brasília (UTC-3)",
            "events": events[:40],
            "minievents_slots": slots,
            "minievents_rotation": rotation,
        }

    def scaffold_revscript(
        self,
        slug: str,
        storage_size: int = 10,
        need_opcode: bool = False,
        dry_run: bool = True,
    ) -> Dict[str, Any]:
        s = (slug or "").strip().lower()
        if not SLUG_RE.match(s):
            return {"ok": False, "error": "Slug inválido. Use apenas [a-z][a-z0-9_]{1,32}."}

        base_storage = self.next_free_storage_block(storage_size)
        last_storage = base_storage + max(1, int(storage_size or 10)) - 1
        opcode = self.next_free_opcode() if need_opcode else 0
        mod_name = "Chaos" + "".join(p.capitalize() for p in s.split("_"))

        cfg_rel = f"server/data/scripts/chaos/{s}_config.lua"
        core_rel = f"server/data/scripts/chaos/{s}_core.lua"
        eng_rel = f"server/data/scripts/chaos/{s}.lua"
        test_rel = f"server/tests/{s}_test.lua"

        op_line = f"\topcode = {opcode}, -- registrar em ChaosOpcodes (chaos_constants.lua)\n" if need_opcode else ""
        cfg_txt = (
            f"-- Configuration for {s} (generated by Cinders Forge).\n"
            f"-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.\n"
            f"return {{\n"
            f"\tenabled = false,\n"
            f"{op_line}"
            f"\tstorage = {{base = {base_storage}, count = 0, last = {last_storage}}},\n"
            f"}}\n"
        )
        core_txt = (
            f"-- Pure logic for {s} (no engine calls). Lua 5.1 / LuaJIT and Lua 5.3 compatible.\n"
            f"local M = {{}}\n\n"
            f"function M.nextCount(current, delta)\n"
            f"\tlocal cur = tonumber(current) or 0\n"
            f"\tif cur < 0 then cur = 0 end\n"
            f"\treturn cur + (tonumber(delta) or 1)\n"
            f"end\n\n"
            f"return M\n"
        )
        eng_txt = (
            f"-- Engine glue for {s}. Keep rules in {s}_core.lua and values in {s}_config.lua.\n"
            f"if not Chaos then dofile('data/scripts/chaos/chaos_constants.lua') end\n"
            f"local cfg = dofile('data/scripts/chaos/{s}_config.lua')\n"
            f"local core = dofile('data/scripts/chaos/{s}_core.lua')\n"
            f"if not cfg.enabled then return end\n\n"
            f"{mod_name} = {mod_name} or {{cfg = cfg, core = core}}\n"
        )
        test_txt = (
            f"-- Unit tests for {s}_core.lua (runs on luajit and lua5.3).\n"
            f"local core = dofile('data/scripts/chaos/{s}_core.lua')\n"
            f"assert(core.nextCount(0, 1) == 1)\n"
            f"assert(core.nextCount(-5, 2) == 2)\n"
            f"print('{s}_test: OK')\n"
        )

        files = [
            {"rel": cfg_rel, "content": cfg_txt},
            {"rel": core_rel, "content": core_txt},
            {"rel": eng_rel, "content": eng_txt},
            {"rel": test_rel, "content": test_txt},
        ]

        repo = self._repo().resolve()
        conflicts = [f["rel"] for f in files if (repo / f["rel"]).exists()]
        if conflicts:
            return {"ok": False, "error": "Arquivos já existem: " + ", ".join(conflicts), "files": files}

        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "slug": s,
                "storage_block": f"{base_storage}-{last_storage}",
                "opcode": opcode,
                "files": files,
            }

        created: List[Dict[str, Any]] = []
        for f in files:
            target = ensure_under(repo / f["rel"], repo)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f["content"], encoding="utf-8")
            created.append({"path": str(target), "old_bytes": b"", "existed": False})

        return {
            "ok": True,
            "dry_run": False,
            "slug": s,
            "storage_block": f"{base_storage}-{last_storage}",
            "opcode": opcode,
            "files": files,
            "undo_entry": seal({"kind": "scaffold_create", "name": f"revscript {s}", "files": created}),
        }

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        repo = self._repo().resolve()
        removed = put_back(entry["files"], repo)
        return {"ok": True, "kind": entry["kind"], "name": entry["name"], "removed": removed}
