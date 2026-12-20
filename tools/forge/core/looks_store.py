"""Read-only Looks browser & reverse-lookup store for Cinders Forge Phase 7.

Indexes outfits, mounts, wings, and outfit shaders from repo tables/configs
plus monster and NPC lookTypes, and provides reverse lookup ("used by")
without modifying any repository file.
"""
from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import ForgeConfig

_LOOK_LINE_RE = re.compile(r"lookType\s*=\s*(\d+)(?:\s*,\s*name\s*=\s*\"([^\"]+)\")?")
_KEY_LOOK_NAME_RE = re.compile(
    r"\{[^}]*?\b(?:look|male)\s*=\s*(\d+)[^}]*?\bname\s*=\s*\"([^\"]+)\"[^}]*\}"
)
_NAME_LOOK_RE = re.compile(
    r"\{[^}]*?\bname\s*=\s*\"([^\"]+)\"[^}]*?\b(?:look|male|lookType)\s*=\s*(\d+)[^}]*\}"
)
_FEMALE_RE = re.compile(r"\bfemale\s*=\s*(\d+)")
_MOUNT_TUPLE_RE = re.compile(r"\(\s*(\d+)\s*,\s*(\d+)\s*,\s*'([^']+)'\s*,\s*(\d+)\s*\)")
_EXCLUSIVE_RE = re.compile(r"\{[^{}]*\bkind\s*=\s*\"(outfit|mount|wings|shader)\"[^{}]*\}")
_SHADER_ENTRY_RE = re.compile(
    r"\{[^{}]*\bshaderId\s*=\s*(\d+)[^{}]*\bshader\s*=\s*\"([^\"]+)\"[^{}]*\bname\s*=\s*\"([^\"]+)\"[^{}]*\}"
)
_ID_REF_RE = re.compile(r"\b(?:lookType|look|male|female|mount|clientid)\s*=\s*(\d+)\b")


def _extract_attr(block: str, key: str) -> str:
    m = re.search(rf'\b{re.escape(key)}\s*=\s*"([^"]+)"', block)
    return m.group(1) if m else ""


def _extract_int(block: str, key: str) -> int:
    m = re.search(rf"\b{re.escape(key)}\s*=\s*(\d+)", block)
    return int(m.group(1)) if m else 0


class LooksStore:
    def __init__(
        self,
        cfg: ForgeConfig,
        monsters: Any = None,
        npcs: Any = None,
        sprite_provider: Any = None,
        closed_lists: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.cfg = cfg
        self.repo = cfg.resolved_repo_dir()
        self.monsters = monsters
        self.npcs = npcs
        self.sprite_provider = sprite_provider
        self.closed_lists = closed_lists or {}
        self.entries: Dict[Tuple[str, int], Dict[str, Any]] = {}
        self.used_monsters: Dict[int, List[Dict[str, Any]]] = {}
        self.used_npcs: Dict[int, List[Dict[str, Any]]] = {}
        self.used_scripts: Dict[int, Set[str]] = {}
        self._load()

    def _upsert(
        self,
        kind: str,
        look_id: int,
        name: str = "",
        source: str = "",
        size: str = "",
        head: int = 0,
        body: int = 0,
        legs: int = 0,
        feet: int = 0,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        if look_id <= 0:
            return
        key = (kind, int(look_id))
        cur = self.entries.get(key)
        if cur is None:
            cur = {
                "kind": kind,
                "id": int(look_id),
                "name": name or f"{kind.capitalize()} #{look_id}",
                "source": source or "repo",
                "sources": [source] if source else [],
                "size": size,
                "head": head,
                "body": body,
                "legs": legs,
                "feet": feet,
                "extra": dict(extra or {}),
            }
            self.entries[key] = cur
            return
        if name and (cur["name"].startswith(f"{kind.capitalize()} #") or source in ("chaos_constants", "class_looks", "owner_outfits")):
            cur["name"] = name
        if source and source not in cur["sources"]:
            cur["sources"].append(source)
        if size and not cur["size"]:
            cur["size"] = size
        if (head or body or legs or feet) and not (cur["head"] or cur["body"] or cur["legs"] or cur["feet"]):
            cur["head"], cur["body"], cur["legs"], cur["feet"] = head, body, legs, feet
        if extra:
            cur["extra"].update(extra)

    def _record_script(self, look_id: int, rel_path: str) -> None:
        if look_id <= 0:
            return
        self.used_scripts.setdefault(int(look_id), set()).add(rel_path)

    def _load(self) -> None:
        self.entries.clear()
        self.used_monsters.clear()
        self.used_npcs.clear()
        self.used_scripts.clear()

        # 1. Seed classic player outfits (128-142) so tinting is immediately testable.
        for oid, oname in (
            (128, "Citizen (male)"), (129, "Hunter (male)"), (130, "Mage (male)"), (131, "Knight (male)"),
            (132, "Nobleman"), (133, "Summoner (male)"), (134, "Warrior (male)"), (136, "Citizen (female)"),
            (137, "Hunter (female)"), (138, "Mage (female)"), (139, "Knight (female)"), (140, "Noblewoman"),
            (141, "Summoner (female)"), (142, "Warrior (female)"),
        ):
            self._upsert("outfit", oid, name=oname, source="base_citizen")

        # 2. Class & ascension outfits in chaos_constants.lua
        cc_path = self.repo / "server" / "data" / "scripts" / "chaos" / "chaos_constants.lua"
        if cc_path.is_file():
            txt = cc_path.read_text(encoding="utf-8", errors="ignore")
            rel = "server/data/scripts/chaos/chaos_constants.lua"
            for m in _LOOK_LINE_RE.finditer(txt):
                lid = int(m.group(1))
                nm = m.group(2) or ""
                if lid >= 100:
                    self._upsert("outfit", lid, name=nm, source="chaos_constants")
                    self._record_script(lid, rel)

        # 3. Class looks, owner outfits, pair37 & pair72 costumes
        for rel, src in (
            ("server/data/scripts/chaos/class_looks_core.lua", "class_looks"),
            ("server/data/lib/chaos_owner_outfits_ids.lua", "owner_outfits"),
            ("server/data/lib/chaos_pack37_looks.lua", "pack37_looks"),
            ("server/data/lib/chaos_fun_costumes.lua", "fun_costumes"),
        ):
            fp = self.repo / rel
            if not fp.is_file():
                continue
            txt = fp.read_text(encoding="utf-8", errors="ignore")
            for m in _KEY_LOOK_NAME_RE.finditer(txt):
                lid, nm = int(m.group(1)), m.group(2)
                self._upsert("outfit", lid, name=nm, source=src)
                self._record_script(lid, rel)
            for m in _NAME_LOOK_RE.finditer(txt):
                nm, lid = m.group(1), int(m.group(2))
                self._upsert("outfit", lid, name=nm, source=src)
                self._record_script(lid, rel)
                fm = _FEMALE_RE.search(m.group(0))
                if fm:
                    flid = int(fm.group(1))
                    self._upsert("outfit", flid, name=f"{nm} (female)", source=src)
                    self._record_script(flid, rel)

        # 4. CSV outfit tables
        for rel, src in (
            ("server/data/items/art_outfits.csv", "art_outfits"),
            ("server/data/items/pack30_outfits.csv", "pack30_outfits"),
            ("server/data/items/pair50_outfits.csv", "pair50_outfits"),
        ):
            fp = self.repo / rel
            if not fp.is_file():
                continue
            with fp.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    raw_id = (row.get("look_type") or "").strip()
                    if not raw_id.isdigit():
                        continue
                    lid = int(raw_id)
                    self._upsert(
                        "outfit",
                        lid,
                        name=(row.get("name") or row.get("key") or "").strip(),
                        source=src,
                        size=(row.get("size") or "").strip(),
                        head=int(row["head"]) if (row.get("head") or "").isdigit() else 0,
                        body=int(row["body"]) if (row.get("body") or "").isdigit() else 0,
                        legs=int(row["legs"]) if (row.get("legs") or "").isdigit() else 0,
                        feet=int(row["feet"]) if (row.get("feet") or "").isdigit() else 0,
                    )
                    self._record_script(lid, rel)

        om_path = self.repo / "server" / "data" / "monster" / "outfit_mapping.csv"
        if om_path.is_file():
            with om_path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    raw_new = (row.get("new_lookType") or "").strip()
                    if raw_new.isdigit():
                        lid = int(raw_new)
                        nm = (row.get("monsters") or "").split(";")[0].strip().title()
                        self._upsert("outfit", lid, name=nm, source="outfit_mapping")
                        self._record_script(lid, "server/data/monster/outfit_mapping.csv")

        # 5. Mounts from install_outfits.py MOUNTS tuple list
        inst_path = self.repo / "server" / "tools" / "install_outfits.py"
        if inst_path.is_file():
            txt = inst_path.read_text(encoding="utf-8", errors="ignore")
            for m in _MOUNT_TUPLE_RE.finditer(txt):
                mid, clook, mname, spd = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))
                self._upsert("mount", clook, name=mname, source="install_outfits", extra={"mount_id": mid, "speed": spd})
                self._record_script(clook, "server/tools/install_outfits.py")

        # 6. Exclusives (outfit, mount, wings, shader)
        ex_rel = "server/data/scripts/chaos/exclusives_config.lua"
        ex_path = self.repo / ex_rel
        if ex_path.is_file():
            txt = ex_path.read_text(encoding="utf-8", errors="ignore")
            for m in _EXCLUSIVE_RE.finditer(txt):
                blk = m.group(0)
                k = m.group(1)
                nm = _extract_attr(blk, "name")
                src_tag = _extract_attr(blk, "source") or "exclusive"
                if k == "outfit":
                    ml = _extract_int(blk, "male")
                    fl = _extract_int(blk, "female")
                    if ml:
                        self._upsert("outfit", ml, name=nm, source="exclusives", extra={"exclusive": src_tag})
                        self._record_script(ml, ex_rel)
                    if fl and fl != ml:
                        self._upsert("outfit", fl, name=f"{nm} (female)", source="exclusives", extra={"exclusive": src_tag})
                        self._record_script(fl, ex_rel)
                elif k in ("mount", "wings"):
                    lk = _extract_int(blk, "look")
                    xid = _extract_int(blk, "id")
                    if lk:
                        self._upsert(k, lk, name=nm, source="exclusives", extra={"entry_id": xid, "exclusive": src_tag})
                        self._record_script(lk, ex_rel)
                elif k == "shader":
                    sid = _extract_int(blk, "id")
                    sname = _extract_attr(blk, "shader")
                    if sid:
                        self._upsert("shader", sid, name=nm or sname, source="exclusives", extra={"shader": sname, "exclusive": src_tag})
                        self._record_script(sid, ex_rel)

        # 7. Store outfit shaders (cosmetics_config.lua)
        co_rel = "server/data/scripts/chaos/cosmetics_config.lua"
        co_path = self.repo / co_rel
        if co_path.is_file():
            txt = co_path.read_text(encoding="utf-8", errors="ignore")
            for m in _SHADER_ENTRY_RE.finditer(txt):
                sid, sname, nm = int(m.group(1)), m.group(2), m.group(3)
                self._upsert("shader", sid, name=nm, source="cosmetics_config", extra={"shader": sname})

        # 8. Optional read-only base mounts.xml / outfits.xml
        base_dir = self.cfg.resolved_base_dir()
        if base_dir is not None:
            mounts_xml = base_dir / "XML" / "mounts.xml"
            if mounts_xml.is_file():
                try:
                    root = ET.fromstring(mounts_xml.read_text(encoding="latin-1", errors="ignore"))
                    for el in root.findall("mount"):
                        cid = int(el.get("clientid") or "0")
                        mid = int(el.get("id") or "0")
                        if cid > 0:
                            self._upsert(
                                "mount",
                                cid,
                                name=el.get("name") or "",
                                source="base_mounts_xml",
                                extra={"mount_id": mid, "speed": int(el.get("speed") or "0")},
                            )
                except (ET.ParseError, ValueError):
                    pass

        # 9. Reverse usage from MonsterStore
        if self.monsters is not None:
            for meta in getattr(self.monsters, "entries", {}).values():
                lt = int(meta.get("look_type") or 0)
                if lt <= 0:
                    continue
                self.used_monsters.setdefault(lt, []).append({
                    "id": str(meta.get("id") or ""),
                    "name": str(meta.get("name") or ""),
                    "level": int(meta.get("level") or 0),
                    "source": str(meta.get("source") or ""),
                })
                self._upsert("outfit", lt, name=str(meta.get("name") or ""), source="monsters")

        # 10. Reverse usage from NpcStore
        if self.npcs is not None:
            for nid, rec in getattr(self.npcs, "npcs", {}).items():
                parsed = rec.get("entry") or {}
                look = parsed.get("look") or {}
                raw_lt = str(look.get("type") or "0")
                lt = int(raw_lt) if raw_lt.isdigit() else 0
                if lt <= 0:
                    continue
                self.used_npcs.setdefault(lt, []).append({
                    "id": str(nid),
                    "name": str(parsed.get("name") or nid),
                })
                self._upsert(
                    "outfit",
                    lt,
                    name="",
                    source="npcs",
                    head=int(look["head"]) if str(look.get("head") or "").isdigit() else 0,
                    body=int(look["body"]) if str(look.get("body") or "").isdigit() else 0,
                    legs=int(look["legs"]) if str(look.get("legs") or "").isdigit() else 0,
                    feet=int(look["feet"]) if str(look.get("feet") or "").isdigit() else 0,
                )

    def _idle_info(self, kind: str, look_id: int, name: str) -> Dict[str, Any]:
        if kind != "outfit" or self.monsters is None:
            return {"idle": False, "walk_frames": 1}
        ownership = getattr(self.monsters, "ownership", None)
        if ownership is None:
            return {"idle": False, "walk_frames": 1}
        return ownership.idle_info(int(look_id), name)

    def overview(self) -> Dict[str, Any]:
        counts = {"all": len(self.entries), "outfit": 0, "mount": 0, "wings": 0, "shader": 0, "used": 0, "idle": 0}
        for (kind, lid), entry in self.entries.items():
            counts[kind] = counts.get(kind, 0) + 1
            if self.used_monsters.get(lid) or self.used_npcs.get(lid):
                counts["used"] += 1
            if self._idle_info(kind, lid, entry["name"]).get("idle"):
                counts["idle"] += 1
        return {
            "counts": counts,
            "pair_status": self.sprite_provider.status() if self.sprite_provider else {"available": False, "reason": "not_configured"},
            "outfit_palette": list(self.closed_lists.get("outfit_palette") or []),
            "pair_name": self.closed_lists.get("pair_name", ""),
        }

    def list_looks(
        self,
        kind: str = "all",
        query: str = "",
        only_used: bool = False,
        only_idle: bool = False,
        page: int = 1,
        page_size: int = 48,
    ) -> Dict[str, Any]:
        k = kind if kind in ("all", "outfit", "mount", "wings", "shader") else "all"
        qn = (query or "").strip().lower()
        rows: List[Dict[str, Any]] = []
        for (ek, lid), entry in self.entries.items():
            if k != "all" and ek != k:
                continue
            m_cnt = len(self.used_monsters.get(lid) or []) if ek != "shader" else 0
            n_cnt = len(self.used_npcs.get(lid) or []) if ek != "shader" else 0
            used_total = m_cnt + n_cnt
            if only_used and used_total == 0:
                continue
            idle = self._idle_info(ek, lid, entry["name"])
            if only_idle and not idle.get("idle"):
                continue
            if qn:
                hay = f"{lid} {entry['name']} {ek} {' '.join(entry['sources'])}".lower()
                if qn not in hay:
                    continue
            rows.append({
                "kind": ek,
                "id": lid,
                "name": entry["name"],
                "source": entry["source"],
                "sources": entry["sources"],
                "size": entry["size"],
                "used_monsters": m_cnt,
                "used_npcs": n_cnt,
                "used_scripts": len(self.used_scripts.get(lid) or ()),
                "idle": bool(idle.get("idle")),
                "head": entry["head"],
                "body": entry["body"],
                "legs": entry["legs"],
                "feet": entry["feet"],
                "extra": entry["extra"],
            })
        rows.sort(key=lambda r: (0 if (r["used_monsters"] + r["used_npcs"]) > 0 else 1, r["kind"], r["id"]))
        total = len(rows)
        ps = max(12, min(120, int(page_size)))
        pg = max(1, int(page))
        start = (pg - 1) * ps
        return {
            "items": rows[start : start + ps],
            "total": total,
            "page": pg,
            "page_size": ps,
            "total_pages": max(1, (total + ps - 1) // ps),
            "pair_status": self.sprite_provider.status() if self.sprite_provider else {"available": False},
        }

    def detail(self, look_id: int, kind: str = "outfit") -> Dict[str, Any]:
        k = kind if kind in ("outfit", "mount", "wings", "shader") else "outfit"
        key = (k, int(look_id))
        entry = self.entries.get(key)
        if entry is None:
            entry = {
                "kind": k,
                "id": int(look_id),
                "name": f"{k.capitalize()} #{look_id}",
                "source": "lookup",
                "sources": [],
                "size": "",
                "head": 78,
                "body": 69,
                "legs": 58,
                "feet": 76,
                "extra": {},
            }
        pair_meta = None
        if k in ("outfit", "mount", "wings") and self.sprite_provider is not None:
            pair_meta = self.sprite_provider.outfit_meta(int(look_id))
        monsters = sorted(self.used_monsters.get(int(look_id), []), key=lambda x: x["name"].lower()) if k != "shader" else []
        npcs = sorted(self.used_npcs.get(int(look_id), []), key=lambda x: x["name"].lower()) if k != "shader" else []
        scripts = sorted(self.used_scripts.get(int(look_id), set())) if k != "shader" else []
        xml_snippet = (
            f'<look type="{int(look_id)}" head="{entry["head"]}" body="{entry["body"]}" '
            f'legs="{entry["legs"]}" feet="{entry["feet"]}" addons="0" />'
        )
        return {
            **entry,
            "pair_meta": pair_meta,
            "idle_info": self._idle_info(k, int(look_id), entry["name"]),
            "used_by": {
                "monsters": monsters,
                "npcs": npcs,
                "scripts": scripts,
            },
            "xml_snippet": xml_snippet,
        }
