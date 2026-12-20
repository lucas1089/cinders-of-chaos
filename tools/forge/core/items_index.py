"""In-memory item name and price index from repo data (plus optional base items.xml)."""
from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional

COIN_DEFAULTS = {
    2148: ("gold coin", 1),
    2152: ("platinum coin", 100),
    2160: ("crystal coin", 10000),
}


class ItemsIndex:
    def __init__(self, repo_dir: Path, base_dir: Optional[Path] = None) -> None:
        self.repo_dir = repo_dir
        self.base_dir = base_dir
        self.items: Dict[int, Dict[str, Any]] = {}
        self.prices: Dict[int, int] = {}
        self.our_ids: set[int] = set()
        self.base_ids: set[int] = set()
        self.load()

    def _upsert(self, item_id: int, name: str = "", source: str = "", article: str = "", container: Optional[bool] = None) -> None:
        if item_id <= 0:
            return
        cur = self.items.get(item_id)
        if cur is None:
            cur = {"id": item_id, "name": "", "article": "", "source": source, "price": 0, "container": False}
            self.items[item_id] = cur
        if name and (not cur["name"] or source in ("chaos_items", "base_items_xml")):
            cur["name"] = name.strip()
        if article and not cur["article"]:
            cur["article"] = article.strip()
        if source and not cur["source"]:
            cur["source"] = source
        if container is not None:
            cur["container"] = cur["container"] or container

    def load(self) -> None:
        self.items.clear()
        self.prices.clear()
        self.our_ids.clear()
        self.base_ids.clear()

        for cid, (cname, cval) in COIN_DEFAULTS.items():
            self._upsert(cid, cname, source="coin")
            self.prices[cid] = cval

        items_dir = self.repo_dir / "server" / "data" / "items"

        # 1. Base item names (CSV)
        base_names = items_dir / "base_item_names.csv"
        if base_names.is_file():
            with base_names.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    raw_id = (row.get("id") or "").strip()
                    if raw_id.isdigit():
                        self._upsert(int(raw_id), row.get("name") or "", source="base_names", article=row.get("article") or "")

        # 2. All repo item CSVs (track our_ids like check_content.py)
        if items_dir.is_dir():
            for csv_path in sorted(items_dir.glob("*.csv")):
                if csv_path.name == "base_item_names.csv":
                    continue
                try:
                    with csv_path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                        reader = csv.DictReader(fh)
                        for row in reader:
                            for k in ("server_id", "id"):
                                val = (row.get(k) or "").strip()
                                if val.isdigit():
                                    iid = int(val)
                                    self.our_ids.add(iid)
                                    nm = (row.get("name") or row.get("label") or row.get("title") or "").strip()
                                    self._upsert(iid, nm, source=csv_path.stem)
                except OSError:
                    continue

        # 3. chaos_items.xml (unique items)
        chaos_xml = items_dir / "chaos_items.xml"
        if chaos_xml.is_file():
            raw = chaos_xml.read_text(encoding="utf-8", errors="ignore")
            try:
                root = ET.fromstring(raw)
                for el in root.findall("item"):
                    raw_id = (el.get("id") or "").strip()
                    if raw_id.isdigit():
                        iid = int(raw_id)
                        self.our_ids.add(iid)
                        self._upsert(iid, el.get("name") or "", source="chaos_items", article=el.get("article") or "")
            except ET.ParseError:
                pass

        # 4. Prices from chaos_item_prices_data.lua
        prices_lua = self.repo_dir / "server" / "data" / "lib" / "chaos_item_prices_data.lua"
        if prices_lua.is_file():
            txt = prices_lua.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"\bprices\s*=\s*\{(.*?)\n\t\}", txt, re.S)
            body = m.group(1) if m else txt
            for raw_id, raw_val in re.findall(r"\[(\d+)\]\s*=\s*(\d+)", body):
                iid, val = int(raw_id), int(raw_val)
                if iid not in COIN_DEFAULTS:
                    self.prices[iid] = val

        # 5. Fallback prices from base_item_values.csv
        vals_csv = items_dir / "base_item_values.csv"
        if vals_csv.is_file():
            with vals_csv.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    raw_id = (row.get("id") or "").strip()
                    if not raw_id.isdigit():
                        continue
                    iid = int(raw_id)
                    if iid not in self.prices:
                        smax = int(row["sell_max"]) if (row.get("sell_max") or "").isdigit() else 0
                        bmed = int(row["buy_med"]) if (row.get("buy_med") or "").isdigit() else 0
                        if smax > 0:
                            self.prices[iid] = smax
                        elif bmed > 0:
                            self.prices[iid] = bmed

        # 6. Optional read-only base items.xml
        if self.base_dir is not None:
            base_xml = self.base_dir / "items" / "items.xml"
            if base_xml.is_file():
                try:
                    raw = base_xml.read_text(encoding="latin-1", errors="ignore")
                    root = ET.fromstring(raw)
                    for el in root.iter("item"):
                        cont = any((a.get("key") or "").lower() == "containersize" for a in el.iter("attribute"))
                        nm = el.get("name") or ""
                        art = el.get("article") or ""
                        if (el.get("id") or "").isdigit():
                            iid = int(el.get("id"))  # type: ignore[arg-type]
                            self.base_ids.add(iid)
                            self._upsert(iid, nm, source="base_items_xml", article=art, container=cont)
                        elif (el.get("fromid") or "").isdigit() and (el.get("toid") or "").isdigit():
                            lo = int(el.get("fromid"))  # type: ignore[arg-type]
                            hi = int(el.get("toid"))  # type: ignore[arg-type]
                            for iid in range(lo, min(hi, lo + 5000) + 1):
                                self.base_ids.add(iid)
                                self._upsert(iid, nm, source="base_items_xml", article=art, container=cont)
                except ET.ParseError:
                    pass

        for iid, rec in self.items.items():
            rec["price"] = self.prices.get(iid, 0)

    def name_of(self, item_id: int) -> str:
        rec = self.items.get(item_id)
        return rec["name"] if rec and rec["name"] else f"item #{item_id}"

    def price_of(self, item_id: int) -> int:
        return self.prices.get(item_id, 0)

    def get(self, item_id: int) -> Optional[Dict[str, Any]]:
        rec = self.items.get(item_id)
        if rec is None and item_id in self.prices:
            return {"id": item_id, "name": f"item #{item_id}", "article": "", "source": "prices", "price": self.prices[item_id], "container": False}
        return rec

    def search(self, query: str = "", limit: int = 40) -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        limit = max(1, min(200, int(limit or 40)))
        if not q:
            sample = sorted(self.items.values(), key=lambda r: (0 if r["name"] else 1, -r["price"], r["id"]))
            return sample[:limit]
        scored: List[tuple[int, int, Dict[str, Any]]] = []
        is_num = q.isdigit()
        q_int = int(q) if is_num else -1
        for iid, rec in self.items.items():
            nm = (rec.get("name") or "").lower()
            score = -1
            if is_num and iid == q_int:
                score = 0
            elif is_num and str(iid).startswith(q):
                score = 1
            elif nm == q:
                score = 2
            elif nm.startswith(q):
                score = 3
            elif q in nm:
                score = 4
            elif is_num and q in str(iid):
                score = 5
            if score >= 0:
                scored.append((score, iid, rec))
        scored.sort(key=lambda t: (t[0], t[1]))
        return [t[2] for t in scored[:limit]]
