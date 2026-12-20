"""NPC store for Cinders Forge Phase 4 (30 XMLs, 32 Lua scripts, shops & gold-loop checks)."""
from __future__ import annotations

import difflib
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import ForgeConfig, ensure_under
from . import npc_xml as nx

ADD_BUY_RE = re.compile(r'addBuyableItem\(\s*"([^"]+)"\s*,\s*(\d+)\s*,\s*(\d+)')
ADD_SELL_RE = re.compile(r'addSellableItem\(\s*"([^"]+)"\s*,\s*(\d+)\s*,\s*(\d+)')
ADD_KW_RE = re.compile(r'addKeyword\(\s*\{([^}]+)\}')
MSG_CONTAINS_RE = re.compile(r'msgcontains\(\s*\w+\s*,\s*"([^"]+)"\s*\)')
KW_STR_RE = re.compile(r'"([^"]+)"')
CREATE_NPC_RE = re.compile(r'createNpc\(\s*"([^"]+)"')


def _diff_text(old: str, new: str, label: str) -> str:
    if old == new:
        return ""
    return "".join(difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"a/{label}",
        tofile=f"b/{label}",
    ))


def _parse_shop_param(raw: str, kind: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for entry in (raw or "").split(";"):
        entry = entry.strip()
        if not entry:
            continue
        parts = [p.strip() for p in entry.split(",")]
        if len(parts) >= 3:
            try:
                out.append({
                    "name": parts[0],
                    "item_id": int(parts[1]),
                    "price": int(parts[2]),
                    "kind": kind,
                    "source": "xml",
                })
            except ValueError:
                continue
    return out


class NpcStore:
    def __init__(self, cfg: ForgeConfig, items_index: Any = None):
        self.cfg = cfg
        self.items_index = items_index
        self._lock = threading.RLock()
        self.undo_stack: List[Dict[str, Any]] = []
        self.known_xmls: Dict[str, Path] = {}
        self.known_scripts: Dict[str, Path] = {}
        self.npcs: Dict[str, Dict[str, Any]] = {}
        self.spawns_by_name: Dict[str, List[str]] = {}
        self.reload()

    def _repo(self) -> Path:
        return self.cfg.resolved_repo_dir()

    def reload(self) -> None:
        with self._lock:
            self.known_xmls = {}
            self.known_scripts = {}
            self.npcs = {}
            self.spawns_by_name = {}
            self._scan_spawns()
            self._load_scripts()
            self._load_xmls()

    def _scan_spawns(self) -> None:
        chaos_dir = self._repo() / "server" / "data" / "scripts" / "chaos"
        if not chaos_dir.is_dir():
            return
        for p in sorted(chaos_dir.glob("*.lua")):
            txt = p.read_text(encoding="utf-8", errors="replace")
            if "createNpc" not in txt and "npc =" not in txt:
                continue
            rel = f"server/data/scripts/chaos/{p.name}"
            for m in CREATE_NPC_RE.finditer(txt):
                name = m.group(1).strip().lower()
                if name:
                    self.spawns_by_name.setdefault(name, [])
                    if rel not in self.spawns_by_name[name]:
                        self.spawns_by_name[name].append(rel)

    def _load_scripts(self) -> None:
        sdir = self._repo() / "server" / "data" / "npc" / "scripts"
        if not sdir.is_dir():
            return
        for p in sorted(sdir.glob("*.lua")):
            self.known_scripts[p.name] = p.resolve()

    def _load_xmls(self) -> None:
        ndir = self._repo() / "server" / "data" / "npc"
        if not ndir.is_dir():
            return
        for p in sorted(ndir.glob("*.xml")):
            rp = p.resolve()
            self.known_xmls[p.name] = rp
            try:
                info = nx.read_npc_file(rp)
                parsed = nx.parse_npc_xml(info["raw_text"])
            except Exception:
                continue
            script_name = (parsed.get("script") or "").strip()
            script_info = self._inspect_script(script_name)
            params = parsed.get("parameters") or []
            pmap = {x["key"]: x["value"] for x in params}
            buy = list(script_info["buy"]) + _parse_shop_param(pmap.get("shop_buyable", ""), "buy")
            sell = list(script_info["sell"]) + _parse_shop_param(pmap.get("shop_sellable", ""), "sell")
            loops = self._find_gold_loops(buy, sell)
            spawns = list(self.spawns_by_name.get(parsed["name"].strip().lower()) or [])
            self.npcs[p.name] = {
                "id": p.name,
                "file": f"server/data/npc/{p.name}",
                "entry": parsed,
                "raw_xml": info["raw_text"],
                "script_exists": script_info["exists"],
                "script_file": script_info["file"],
                "keywords": script_info["keywords"],
                "buy": buy,
                "sell": sell,
                "gold_loops": loops,
                "spawns": spawns,
            }

    def _inspect_script(self, script_name: str) -> Dict[str, Any]:
        p = self.known_scripts.get(script_name)
        if p is None:
            return {"exists": False, "file": f"server/data/npc/scripts/{script_name}" if script_name else "", "keywords": [], "buy": [], "sell": []}
        txt = p.read_text(encoding="utf-8", errors="replace")
        kws: List[str] = []
        seen_kw: set[str] = set()
        for m in ADD_KW_RE.finditer(txt):
            for sm in KW_STR_RE.finditer(m.group(1)):
                kw = sm.group(1).strip().lower()
                if kw and kw not in seen_kw:
                    seen_kw.add(kw)
                    kws.append(kw)
        for m in MSG_CONTAINS_RE.finditer(txt):
            kw = m.group(1).strip().lower()
            if kw and kw not in seen_kw:
                seen_kw.add(kw)
                kws.append(kw)
        buy = [{"name": m.group(1), "item_id": int(m.group(2)), "price": int(m.group(3)), "kind": "buy", "source": "lua"} for m in ADD_BUY_RE.finditer(txt)]
        sell = [{"name": m.group(1), "item_id": int(m.group(2)), "price": int(m.group(3)), "kind": "sell", "source": "lua"} for m in ADD_SELL_RE.finditer(txt)]
        return {
            "exists": True,
            "file": f"server/data/npc/scripts/{p.name}",
            "keywords": sorted(kws)[:60],
            "buy": buy,
            "sell": sell,
        }

    @staticmethod
    def _find_gold_loops(buy: List[Dict[str, Any]], sell: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        min_buy: Dict[int, Dict[str, Any]] = {}
        for b in buy:
            iid = int(b["item_id"])
            if iid not in min_buy or int(b["price"]) < int(min_buy[iid]["price"]):
                min_buy[iid] = b
        loops: List[Dict[str, Any]] = []
        for s in sell:
            iid = int(s["item_id"])
            if iid in min_buy and int(s["price"]) >= int(min_buy[iid]["price"]):
                loops.append({
                    "item_id": iid,
                    "name": s["name"],
                    "buy_price": int(min_buy[iid]["price"]),
                    "sell_price": int(s["price"]),
                })
        return loops

    def list_npcs(self, query: str = "", filter_key: str = "all", sort_key: str = "name") -> Dict[str, Any]:
        q = (query or "").strip().lower()
        fk = (filter_key or "all").strip().lower()
        with self._lock:
            rows = []
            for nid, rec in self.npcs.items():
                e = rec["entry"]
                rows.append({
                    "id": nid,
                    "name": e["name"],
                    "script": e["script"],
                    "script_exists": rec["script_exists"],
                    "look_type": e["look"].get("type", "0"),
                    "shop_count": len(rec["buy"]) + len(rec["sell"]),
                    "keywords_count": len(rec["keywords"]),
                    "spawns_count": len(rec["spawns"]),
                    "gold_loops": len(rec["gold_loops"]),
                })

        counts = {
            "all": len(rows),
            "shop": sum(1 for r in rows if r["shop_count"] > 0),
            "spawned": sum(1 for r in rows if r["spawns_count"] > 0),
            "with_script": sum(1 for r in rows if r["script_exists"]),
        }

        filtered = []
        for r in rows:
            if fk == "shop" and r["shop_count"] <= 0:
                continue
            if fk == "spawned" and r["spawns_count"] <= 0:
                continue
            if fk == "with_script" and not r["script_exists"]:
                continue
            if q:
                hay = f"{r['name']} {r['id']} {r['script']}".lower()
                if q not in hay:
                    continue
            filtered.append(r)

        if sort_key == "shop-desc":
            filtered.sort(key=lambda r: (-r["shop_count"], r["name"].lower()))
        else:
            filtered.sort(key=lambda r: r["name"].lower())

        return {"items": filtered, "total": len(filtered), "counts": counts}

    def detail(self, npc_id: str) -> Dict[str, Any]:
        with self._lock:
            rec = self.npcs.get(npc_id)
            if not rec:
                raise KeyError(f"NPC não encontrado: {npc_id}")
            return {
                "id": rec["id"],
                "file": rec["file"],
                "editable": True,
                "entry": rec["entry"],
                "raw_xml": rec["raw_xml"],
                "script_exists": rec["script_exists"],
                "script_file": rec["script_file"],
                "keywords": rec["keywords"],
                "buy": rec["buy"],
                "sell": rec["sell"],
                "gold_loops": rec["gold_loops"],
                "spawns": rec["spawns"],
                "available_scripts": sorted(self.known_scripts.keys()),
            }

    def validate_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        errors: List[Dict[str, str]] = []
        warnings: List[Dict[str, str]] = []
        name = str(entry.get("name") or "").strip()
        script = str(entry.get("script") or "").strip()
        if not name:
            errors.append({"field": "name", "message": "Nome do NPC é obrigatório."})
        if script and script not in self.known_scripts:
            warnings.append({"field": "script", "message": f"Script '{script}' não encontrado em server/data/npc/scripts/."})
        look = entry.get("look") or {}
        try:
            lt = int(str(look.get("type") or "0"))
            if lt < 0 or lt > 20000:
                errors.append({"field": "look.type", "message": "look type fora da faixa 0..20000."})
        except ValueError:
            errors.append({"field": "look.type", "message": "look type deve ser inteiro."})
        params = {str(p.get("key") or ""): str(p.get("value") or "") for p in (entry.get("parameters") or [])}
        buy = _parse_shop_param(params.get("shop_buyable", ""), "buy")
        sell = _parse_shop_param(params.get("shop_sellable", ""), "sell")
        loops = self._find_gold_loops(buy, sell)
        for lp in loops:
            errors.append({"field": "shop", "message": f"Laço de ouro em {lp['name']} (#{lp['item_id']}): venda {lp['sell_price']} >= compra {lp['buy_price']}."})
        return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}

    def preview_diff(self, npc_id: str, entry: Optional[Dict[str, Any]] = None, raw_xml: Optional[str] = None) -> Dict[str, Any]:
        path = self.known_xmls.get(npc_id)
        if path is None:
            raise KeyError(f"NPC não encontrado: {npc_id}")
        info = nx.read_npc_file(path)
        old_text = info["raw_text"]
        if raw_xml is not None:
            parsed = nx.validate_raw_npc_xml(raw_xml)
            new_text = nx.apply_npc_raw_xml(old_text, raw_xml)
        elif entry is not None:
            parsed = entry
            new_text = nx.apply_npc_edit(old_text, entry)
        else:
            raise ValueError("Informe entry ou raw_xml.")
        validation = self.validate_entry(parsed)
        diff = _diff_text(old_text, new_text, f"server/data/npc/{npc_id}")
        return {
            "id": npc_id,
            "changed": old_text != new_text,
            "diff": diff,
            "new_text": new_text,
            "validation": validation,
            "entry": parsed,
        }

    def save_npc(self, npc_id: str, entry: Optional[Dict[str, Any]] = None, raw_xml: Optional[str] = None) -> Dict[str, Any]:
        preview = self.preview_diff(npc_id, entry=entry, raw_xml=raw_xml)
        if not preview["validation"]["ok"]:
            return {"ok": False, "error": "Corrija os erros antes de gravar.", **preview}
        if not preview["changed"]:
            return {"ok": True, "changed": False, "message": "Nenhuma alteração.", **preview}
        npc_root = (self._repo() / "server" / "data" / "npc").resolve()
        target = ensure_under(self.known_xmls[npc_id], npc_root)
        old_bytes = target.read_bytes()
        bdir = self.cfg.backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", target.stem)
        backup_path = bdir / f"{stamp}_npc_{safe_stem}.bak"
        backup_path.write_bytes(old_bytes)

        tmp = target.with_suffix(".xml.forge.tmp")
        tmp.write_bytes(preview["new_text"].encode("utf-8"))
        os.replace(tmp, target)

        undo_entry = {
            "kind": "npc_save",
            "name": preview["entry"].get("name") or npc_id,
            "files": [{"path": str(target), "old_bytes": old_bytes, "existed": True}],
            "backup": str(backup_path),
            "timestamp": stamp,
        }
        self.undo_stack.append(undo_entry)
        self.reload()
        return {"ok": True, "changed": True, "backup": str(backup_path), "undo_entry": undo_entry, **preview}

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        npc_root = (self._repo() / "server" / "data" / "npc").resolve()
        restored = []
        for f in reversed(entry["files"]):
            p = ensure_under(Path(f["path"]), npc_root)
            if f["existed"]:
                p.write_bytes(f["old_bytes"])
                restored.append(str(p))
        self.reload()
        return {"ok": True, "kind": entry["kind"], "name": entry["name"], "restored": restored}
