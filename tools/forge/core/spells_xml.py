"""Surgical reader/writer for server/data/spells/chaos/spells_chaos.xml.

Guarantees byte-exact preservation of comments and untouched <instant> entries
across all 361 Chaos player spells.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

SPELL_BLOCK_RE = re.compile(r"(?ms)^([ \t]*)<instant\b([^>]*?)>(.*?)</instant>[ \t]*")
HEAD_ATTR_RE = re.compile(r'([a-zA-Z_][a-zA-Z0-9_-]*)="([^"]*)"')
VOC_TAG_RE = re.compile(r'<vocation\b[^>]*\bname="([^"]*)"[^>]*/?>')

ATTR_ORDER = (
    "group",
    "spellid",
    "name",
    "words",
    "level",
    "mana",
    "premium",
    "range",
    "needtarget",
    "selftarget",
    "blockwalls",
    "direction",
    "params",
    "needweapon",
    "aggressive",
    "cooldown",
    "groupcooldown",
    "needlearn",
    "script",
)


def _attr_escape(value: Any) -> str:
    return xml_escape(str(value), {'"': "&quot;"})


def read_spells_file(path: Path) -> Dict[str, Any]:
    raw_bytes = path.read_bytes()
    return {
        "raw_bytes": raw_bytes,
        "raw_text": raw_bytes.decode("utf-8"),
        "encoding": "utf-8",
    }


def parse_spells_xml(raw_text: str) -> List[Dict[str, Any]]:
    """Return ordered list of <instant> spell entries with raw_block preserved."""
    out: List[Dict[str, Any]] = []
    for m in SPELL_BLOCK_RE.finditer(raw_text):
        indent, head, body = m.group(1), m.group(2), m.group(3)
        attrs = {k: html.unescape(v) for k, v in HEAD_ATTR_RE.findall(head)}  # plain text: the writer escapes it again
        attr_order = [k for k, _ in HEAD_ATTR_RE.findall(head)]
        raw_id = attrs.get("spellid", "").strip()
        if not raw_id.isdigit():
            continue
        vocations = [html.unescape(v) for v in VOC_TAG_RE.findall(body)]
        entry: Dict[str, Any] = {
            "spellid": int(raw_id),
            "attrs": attrs,
            "attr_order": attr_order,
            "vocations": vocations,
            "raw_block": m.group(0),
            "indent": indent,
            "span": (m.start(), m.end()),
        }
        out.append(entry)
    return out


def find_spell_entry(raw_text: str, spell_id: int) -> Optional[Dict[str, Any]]:
    target = int(spell_id)
    for entry in parse_spells_xml(raw_text):
        if entry["spellid"] == target:
            return entry
    return None


def _normalize_attrs(attrs: Dict[str, Any], spell_id: int) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for k, v in (attrs or {}).items():
        key = str(k).strip()
        if not key:
            continue
        val = "" if v is None else str(v).strip()
        if val != "":
            out[key] = val
    out["spellid"] = str(int(spell_id))
    return out


def _normalize_vocations(vocs: List[Any]) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for v in vocs or []:
        name = str(v or "").strip()
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out


def render_spell_block(entry: Dict[str, Any], indent: str = "\t", nl: str = "\n", attr_order: Optional[List[str]] = None) -> str:
    sid = int(entry["spellid"])
    attrs = _normalize_attrs(entry.get("attrs") or {}, sid)
    ordered_keys: List[str] = []
    for k in (attr_order or []):
        if k in attrs and k not in ordered_keys:
            ordered_keys.append(k)
    for k in ATTR_ORDER:
        if k in attrs and k not in ordered_keys:
            ordered_keys.append(k)
    for k in sorted(attrs.keys()):
        if k not in ordered_keys:
            ordered_keys.append(k)
    parts = [f'{k}="{_attr_escape(attrs[k])}"' for k in ordered_keys]
    inner = indent + ("\t" if "\t" in indent or not indent else "  ")
    lines = [f'{indent}<instant {" ".join(parts)}>']
    for voc in _normalize_vocations(entry.get("vocations") or []):
        lines.append(f'{inner}<vocation name="{_attr_escape(voc)}" />')
    lines.append(f"{indent}</instant>")
    return nl.join(lines)


def apply_spell_edit(raw_text: str, spell_id: int, new_entry: Dict[str, Any]) -> str:
    """Replace only the changed <instant spellid=...> block, keeping neighbors byte-exact."""
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    cur = find_spell_entry(raw_text, spell_id)
    if cur is None:
        raise KeyError(f"Spell id {spell_id} not found in spells_chaos.xml")

    cur_attrs = _normalize_attrs(cur["attrs"], spell_id)
    new_attrs = _normalize_attrs(new_entry.get("attrs") or {}, spell_id)
    cur_vocs = _normalize_vocations(cur["vocations"])
    new_vocs = _normalize_vocations(new_entry.get("vocations") or [])
    if cur_attrs == new_attrs and cur_vocs == new_vocs:
        return raw_text

    merged = {"spellid": int(spell_id), "attrs": new_attrs, "vocations": new_vocs}
    rendered = render_spell_block(merged, indent=cur.get("indent") or "\t", nl=nl, attr_order=cur.get("attr_order"))
    start, end = cur["span"]
    return raw_text[:start] + rendered + raw_text[end:]


def validate_raw_spell_xml(raw_block: str, expected_id: int) -> Dict[str, Any]:
    """Validate a hand-edited <instant> block and return normalized entry dict."""
    text = (raw_block or "").strip()
    if not text:
        raise ValueError("XML da magia não pode ficar vazio.")
    try:
        el = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"XML inválido: {exc}") from exc
    if el.tag != "instant":
        raise ValueError(f"Tag raiz deve ser <instant>, recebeu <{el.tag}>.")
    raw_id = (el.get("spellid") or "").strip()
    if not raw_id.isdigit() or int(raw_id) != int(expected_id):
        raise ValueError(f"O atributo spellid deve continuar {expected_id} (recebeu {raw_id!r}).")
    attrs = {str(k): str(v) for k, v in el.attrib.items()}
    vocs: List[str] = []
    for child in el:
        if child.tag != "vocation":
            raise ValueError(f"Elemento filho não suportado em <instant>: <{child.tag}>.")
        vname = (child.get("name") or "").strip()
        if vname:
            vocs.append(vname)
    return {
        "spellid": int(expected_id),
        "attrs": attrs,
        "vocations": _normalize_vocations(vocs),
    }


def apply_spell_raw_xml(raw_text: str, spell_id: int, raw_block: str) -> str:
    """Replace a single <instant> block with validated hand-edited XML."""
    validate_raw_spell_xml(raw_block, spell_id)
    cur = find_spell_entry(raw_text, spell_id)
    if cur is None:
        raise KeyError(f"Spell id {spell_id} not found in spells_chaos.xml")
    stripped = raw_block.strip()
    if stripped == cur["raw_block"].strip():
        return raw_text
    indent = cur.get("indent") or "\t"
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    lines = stripped.splitlines()
    if lines and not lines[0].startswith((" ", "\t")):
        reindented = nl.join(indent + ln if ln.strip() else ln for ln in lines)
    else:
        reindented = nl.join(lines)
    start, end = cur["span"]
    return raw_text[:start] + reindented + raw_text[end:]


def append_spell_xml(raw_text: str, new_entry: Dict[str, Any], comment: str = "") -> str:
    """Insert a new <instant> block right before <!-- END new spells --> or at EOF."""
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    sid = int(new_entry["spellid"])
    if find_spell_entry(raw_text, sid) is not None:
        raise ValueError(f"Spell id {sid} já existe em spells_chaos.xml.")
    block = render_spell_block(new_entry, indent="\t", nl=nl)
    prefix = f"\t<!-- {comment.strip()} -->{nl}" if comment and comment.strip() else ""
    insert = prefix + block + nl
    marker = re.search(r"(?m)^[ \t]*<!--\s*END new spells\s*-->", raw_text)
    if marker:
        return raw_text[: marker.start()] + insert + raw_text[marker.start() :]
    sep = "" if (not raw_text or raw_text.endswith(("\n", "\r\n"))) else nl
    return raw_text + sep + insert
