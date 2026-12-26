"""Surgical reader/writer for server/data/items/chaos_items.xml.

Guarantees byte-exact preservation of comments and untouched <item> entries
across all 273 unique items.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

ITEM_BLOCK_RE = re.compile(r"(?ms)^([ \t]*)<item\b([^>]*?)(?<!/)>(.*?)</item>[ \t]*")
ATTR_TAG_RE = re.compile(r'<attribute\b[^>]*\bkey="([^"]*)"[^>]*\bvalue="([^"]*)"[^>]*/?>')
HEAD_ATTR_RE = re.compile(r'\b(\w+)="([^"]*)"')


def _attr_escape(value: Any) -> str:
    return xml_escape(str(value), {'"': "&quot;"})


def parse_chaos_items_xml(raw_text: str) -> List[Dict[str, Any]]:
    """Return ordered list of unique item entries with raw_block preserved."""
    out: List[Dict[str, Any]] = []
    for m in ITEM_BLOCK_RE.finditer(raw_text):
        indent, head, body = m.group(1), m.group(2), m.group(3)
        head_attrs = {k: html.unescape(v) for k, v in HEAD_ATTR_RE.findall(head)}  # plain text: the writer escapes it again
        raw_id = head_attrs.get("id", "").strip()
        if not raw_id.isdigit():
            continue
        attrs: List[Dict[str, str]] = []
        for am in ATTR_TAG_RE.finditer(body):
            attrs.append({"key": html.unescape(am.group(1)), "value": html.unescape(am.group(2))})
        extra_head = {k: v for k, v in head_attrs.items() if k not in ("id", "article", "name")}
        entry: Dict[str, Any] = {
            "id": int(raw_id),
            "article": head_attrs.get("article", ""),
            "name": head_attrs.get("name", ""),
            "attributes": attrs,
            "raw_block": m.group(0),
            "indent": indent,
            "span": (m.start(), m.end()),
        }
        if extra_head:
            entry["extra_head"] = extra_head
        out.append(entry)
    return out


def _normalize_attrs(attrs: List[Dict[str, Any]]) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    for a in attrs or []:
        k = str(a.get("key") or "").strip()
        v = "" if a.get("value") is None else str(a.get("value"))
        if k:
            out.append((k, v))
    return out


def render_item_block(entry: Dict[str, Any], indent: str = "\t", nl: str = "\n") -> str:
    iid = int(entry["id"])
    name = str(entry.get("name") or "")
    article = str(entry.get("article") or "")
    head_parts = [f'id="{iid}"']
    if article:
        head_parts.append(f'article="{_attr_escape(article)}"')
    head_parts.append(f'name="{_attr_escape(name)}"')
    for k, v in (entry.get("extra_head") or {}).items():
        if v is not None and str(v) != "":
            head_parts.append(f'{k}="{_attr_escape(v)}"')
    lines = [f'{indent}<item {" ".join(head_parts)}>']
    inner = indent + ("\t" if "\t" in indent or not indent else "  ")
    for k, v in _normalize_attrs(entry.get("attributes") or []):
        lines.append(f'{inner}<attribute key="{_attr_escape(k)}" value="{_attr_escape(v)}" />')
    lines.append(f"{indent}</item>")
    return nl.join(lines)


def find_item_entry(raw_text: str, item_id: int) -> Optional[Dict[str, Any]]:
    for entry in parse_chaos_items_xml(raw_text):
        if entry["id"] == int(item_id):
            return entry
    return None


def apply_item_edit(raw_text: str, item_id: int, new_entry: Dict[str, Any]) -> str:
    """Replace only the changed <item id=...> block, keeping neighbors byte-exact."""
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    cur = find_item_entry(raw_text, item_id)
    if cur is None:
        raise KeyError(f"Unique item id {item_id} not found in chaos_items.xml")

    same_head = (
        str(cur.get("name") or "") == str(new_entry.get("name") or "")
        and str(cur.get("article") or "") == str(new_entry.get("article") or "")
        and (cur.get("extra_head") or {}) == (new_entry.get("extra_head") or {})
    )
    same_attrs = _normalize_attrs(cur.get("attributes") or []) == _normalize_attrs(new_entry.get("attributes") or [])
    if same_head and same_attrs:
        return raw_text

    merged = dict(new_entry)
    merged["id"] = int(item_id)
    if "extra_head" not in merged and "extra_head" in cur:
        merged["extra_head"] = cur["extra_head"]
    rendered = render_item_block(merged, indent=cur.get("indent") or "\t", nl=nl)
    start, end = cur["span"]
    return raw_text[:start] + rendered + raw_text[end:]


def validate_raw_item_xml(raw_block: str, expected_id: int) -> Dict[str, Any]:
    """Validate a hand-edited <item> block and return normalized entry dict."""
    text = (raw_block or "").strip()
    if not text:
        raise ValueError("XML do item não pode ficar vazio.")
    try:
        el = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"XML inválido: {exc}") from exc
    if el.tag != "item":
        raise ValueError(f"Tag raiz deve ser <item>, recebeu <{el.tag}>.")
    raw_id = (el.get("id") or "").strip()
    if not raw_id.isdigit() or int(raw_id) != int(expected_id):
        raise ValueError(f"O atributo id deve continuar {expected_id} (recebeu {raw_id!r}).")
    attrs = [{"key": a.get("key") or "", "value": a.get("value") or ""} for a in el.findall("attribute")]
    extra_head = {k: v for k, v in el.attrib.items() if k not in ("id", "article", "name")}
    out: Dict[str, Any] = {
        "id": int(expected_id),
        "article": el.get("article") or "",
        "name": el.get("name") or "",
        "attributes": attrs,
    }
    if extra_head:
        out["extra_head"] = extra_head
    return out


def apply_item_raw_xml(raw_text: str, item_id: int, raw_block: str) -> str:
    """Replace a single <item> block with validated hand-edited XML."""
    validate_raw_item_xml(raw_block, item_id)
    cur = find_item_entry(raw_text, item_id)
    if cur is None:
        raise KeyError(f"Unique item id {item_id} not found in chaos_items.xml")
    stripped = raw_block.strip()
    indent = cur.get("indent") or "\t"
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    if stripped == cur["raw_block"].strip():
        return raw_text
    lines = stripped.splitlines()
    # Keep first line aligned with file indent if user pasted unindented XML
    if lines and not lines[0].startswith((" ", "\t")):
        reindented = nl.join(indent + ln if ln.strip() else ln for ln in lines)
    else:
        reindented = nl.join(lines)
    start, end = cur["span"]
    return raw_text[:start] + reindented + raw_text[end:]


def append_item_xml(raw_text: str, new_entry: Dict[str, Any], comment: str = "") -> str:
    """Insert a new unique <item> block right before </items>."""
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    iid = int(new_entry["id"])
    if find_item_entry(raw_text, iid) is not None:
        raise ValueError(f"Item id {iid} já existe em chaos_items.xml.")
    end_m = re.search(r"(?m)^([ \t]*)</items>", raw_text)
    if not end_m:
        raise ValueError("Tag de fechamento </items> não encontrada em chaos_items.xml.")
    block = render_item_block(new_entry, indent="\t", nl=nl)
    prefix = f"\t<!-- {comment.strip()} -->{nl}" if comment and comment.strip() else ""
    insert = prefix + block + nl
    return raw_text[: end_m.start()] + insert + raw_text[end_m.start() :]


def read_chaos_items_file(path: Path) -> Dict[str, Any]:
    raw_bytes = path.read_bytes()
    return {
        "raw_bytes": raw_bytes,
        "raw_text": raw_bytes.decode("utf-8"),
        "encoding": "utf-8",
    }
