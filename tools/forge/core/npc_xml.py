"""Surgical byte-exact reader/writer for server/data/npc/*.xml (Phase 4)."""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

NPC_TAG_RE = re.compile(r"(<npc\b[^>]*>)", re.S)
HEALTH_TAG_RE = re.compile(r"(<health\b[^>]*/>|<health\b[^>]*></health>)")
LOOK_TAG_RE = re.compile(r"(<look\b[^>]*/>|<look\b[^>]*></look>)")
PARAMS_BLOCK_RE = re.compile(r"(?ms)^([ \t]*)<parameters>(.*?)</parameters>[ \t]*")
PARAM_TAG_RE = re.compile(r'<parameter\b[^>]*\bkey="([^"]*)"[^>]*\bvalue="([^"]*)"[^>]*/?>')
ATTR_RE = re.compile(r'([a-zA-Z_][a-zA-Z0-9_-]*)="([^"]*)"')

NPC_ATTR_ORDER = ("name", "script", "walkinterval", "floorchange")
LOOK_ATTR_ORDER = ("type", "head", "body", "legs", "feet", "addons", "mount")


def _attr_esc(val: Any) -> str:
    return xml_escape(str(val), {'"': "&quot;"})


def _attrs(tag: str) -> Dict[str, str]:
    """the attributes of a tag as plain text: the writer escapes them again"""
    return {k: html.unescape(v) for k, v in ATTR_RE.findall(tag)}


def read_npc_file(path: Path) -> Dict[str, Any]:
    raw_bytes = path.read_bytes()
    return {
        "raw_bytes": raw_bytes,
        "raw_text": raw_bytes.decode("utf-8"),
        "encoding": "utf-8",
    }


def parse_npc_xml(raw_text: str) -> Dict[str, Any]:
    nm = NPC_TAG_RE.search(raw_text)
    if not nm:
        raise ValueError("Tag <npc> não encontrada no XML.")
    npc_attrs = _attrs(nm.group(1))

    hm = HEALTH_TAG_RE.search(raw_text)
    health_attrs = _attrs(hm.group(1)) if hm else {"now": "100", "max": "100"}

    lm = LOOK_TAG_RE.search(raw_text)
    look_attrs = _attrs(lm.group(1)) if lm else {"type": "128", "head": "0", "body": "0", "legs": "0", "feet": "0", "addons": "0"}

    params: List[Dict[str, str]] = []
    pm = PARAMS_BLOCK_RE.search(raw_text)
    if pm:
        for km in PARAM_TAG_RE.finditer(pm.group(2)):
            params.append({"key": html.unescape(km.group(1)), "value": html.unescape(km.group(2))})

    return {
        "name": npc_attrs.get("name", ""),
        "script": npc_attrs.get("script", ""),
        "walkinterval": npc_attrs.get("walkinterval", "0"),
        "floorchange": npc_attrs.get("floorchange", "0"),
        "extra_attrs": {k: v for k, v in npc_attrs.items() if k not in NPC_ATTR_ORDER},
        "health": {"now": health_attrs.get("now", "100"), "max": health_attrs.get("max", "100")},
        "look": {k: look_attrs.get(k, "") for k in LOOK_ATTR_ORDER if k in look_attrs or k in ("type", "head", "body", "legs", "feet", "addons")},
        "parameters": params,
    }


def _render_attrs(d: Dict[str, Any], order: tuple[str, ...]) -> str:
    keys: List[str] = []
    for k in order:
        if k in d and d[k] is not None and str(d[k]) != "":
            keys.append(k)
    for k in sorted(d.keys()):
        if k not in keys and d[k] is not None and str(d[k]) != "":
            keys.append(k)
    return " ".join(f'{k}="{_attr_esc(d[k])}"' for k in keys)


def _norm_params(params: List[Dict[str, Any]]) -> List[tuple[str, str]]:
    out: List[tuple[str, str]] = []
    for p in params or []:
        k = str(p.get("key") or "").strip()
        v = "" if p.get("value") is None else str(p.get("value"))
        if k:
            out.append((k, v))
    return out


def apply_npc_edit(raw_text: str, new_entry: Dict[str, Any]) -> str:
    """Surgically update changed sections of an NPC XML while keeping comments byte-exact."""
    cur = parse_npc_xml(raw_text)
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    out = raw_text

    # 1. <npc ...>
    cur_head = {
        "name": str(cur.get("name") or ""),
        "script": str(cur.get("script") or ""),
        "walkinterval": str(cur.get("walkinterval") or "0"),
        "floorchange": str(cur.get("floorchange") or "0"),
        **(cur.get("extra_attrs") or {}),
    }
    new_head = {
        "name": str(new_entry.get("name") or cur_head["name"]),
        "script": str(new_entry.get("script") if new_entry.get("script") is not None else cur_head["script"]),
        "walkinterval": str(new_entry.get("walkinterval") if new_entry.get("walkinterval") is not None else cur_head["walkinterval"]),
        "floorchange": str(new_entry.get("floorchange") if new_entry.get("floorchange") is not None else cur_head["floorchange"]),
        **(new_entry.get("extra_attrs") if new_entry.get("extra_attrs") is not None else (cur.get("extra_attrs") or {})),
    }
    if new_head != cur_head:
        nm = NPC_TAG_RE.search(out)
        if nm:
            tag = f"<npc {_render_attrs(new_head, NPC_ATTR_ORDER)}>"
            out = out[: nm.start()] + tag + out[nm.end() :]

    # 2. <health ... />
    cur_hp = {"now": str(cur["health"].get("now", "100")), "max": str(cur["health"].get("max", "100"))}
    nh = new_entry.get("health") or cur_hp
    new_hp = {"now": str(nh.get("now", cur_hp["now"])), "max": str(nh.get("max", cur_hp["max"]))}
    if new_hp != cur_hp:
        hm = HEALTH_TAG_RE.search(out)
        if hm:
            tag = f'<health now="{_attr_esc(new_hp["now"])}" max="{_attr_esc(new_hp["max"])}" />'
            out = out[: hm.start()] + tag + out[hm.end() :]

    # 3. <look ... />
    cur_look = {k: str(v) for k, v in (cur.get("look") or {}).items() if v is not None and str(v) != ""}
    nlk = new_entry.get("look") or cur_look
    new_look = {k: str(v) for k, v in nlk.items() if v is not None and str(v) != ""}
    if new_look != cur_look:
        lm = LOOK_TAG_RE.search(out)
        if lm:
            tag = f"<look {_render_attrs(new_look, LOOK_ATTR_ORDER)} />"
            out = out[: lm.start()] + tag + out[lm.end() :]

    # 4. <parameters>...</parameters>
    cur_params = _norm_params(cur.get("parameters") or [])
    new_params = _norm_params(new_entry.get("parameters") if new_entry.get("parameters") is not None else (cur.get("parameters") or []))
    if new_params != cur_params:
        pm = PARAMS_BLOCK_RE.search(out)
        if pm:
            indent = pm.group(1) or "\t"
            inner = indent + ("\t" if "\t" in indent or not indent else "  ")
            lines = [f"{indent}<parameters>"]
            for k, v in new_params:
                lines.append(f'{inner}<parameter key="{_attr_esc(k)}" value="{_attr_esc(v)}" />')
            lines.append(f"{indent}</parameters>")
            out = out[: pm.start()] + nl.join(lines) + out[pm.end() :]
        elif new_params:
            end_m = re.search(r"(?m)^([ \t]*)</npc>", out)
            if end_m:
                lines = ["\t<parameters>"]
                for k, v in new_params:
                    lines.append(f'\t\t<parameter key="{_attr_esc(k)}" value="{_attr_esc(v)}" />')
                lines.append("\t</parameters>")
                out = out[: end_m.start()] + nl.join(lines) + nl + out[end_m.start() :]

    return out


def validate_raw_npc_xml(raw_xml: str) -> Dict[str, Any]:
    text = (raw_xml or "").strip()
    if not text:
        raise ValueError("XML do NPC não pode ficar vazio.")
    try:
        el = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"XML inválido: {exc}") from exc
    if el.tag != "npc":
        raise ValueError(f"Tag raiz deve ser <npc>, recebeu <{el.tag}>.")
    if not (el.get("name") or "").strip():
        raise ValueError("Atributo name é obrigatório em <npc>.")
    return parse_npc_xml(text)


def apply_npc_raw_xml(old_text: str, raw_xml: str) -> str:
    validate_raw_npc_xml(raw_xml)
    if raw_xml.strip() == old_text.strip():
        return old_text
    return raw_xml.rstrip() + ("\r\n" if "\r\n" in old_text else "\n")
