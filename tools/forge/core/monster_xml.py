"""Surgical reader/writer for TFS monster XML files.

Guarantees byte-exact preservation of untouched sections, comments, encoding
(UTF-8 or ISO-8859-1), line endings, and dominant indentation across all 318
Chaos monster XML files.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

ROOT_ATTR_KEYS = ("name", "nameDescription", "race", "experience", "speed", "manacost", "skull", "script")
LOOK_ATTR_KEYS = ("type", "typeex", "head", "body", "legs", "feet", "addons", "mount", "corpse")
SPELL_CORE_KEYS = (
    "name",
    "script",
    "interval",
    "speed",
    "chance",
    "min",
    "max",
    "range",
    "radius",
    "length",
    "spread",
    "ring",
    "target",
    "skill",
    "attack",
    "duration",
    "speedchange",
    "minspeedchange",
    "maxspeedchange",
    "tick",
    "start",
    "monster",
)
LOOT_CORE_KEYS = ("id", "name", "chance", "countmax", "countmin", "subtype", "actionId")

CANONICAL_ORDER = (
    "health",
    "look",
    "level",
    "targetchange",
    "flags",
    "attacks",
    "script",
    "defenses",
    "elements",
    "immunities",
    "summons",
    "voices",
    "loot",
)


def detect_encoding(raw_bytes: bytes) -> str:
    m = re.search(rb'encoding=["\']([^"\']+)["\']', raw_bytes[:160])
    if m:
        enc = m.group(1).decode("ascii", errors="ignore").lower()
        if "8859" in enc or "latin" in enc:
            return "iso-8859-1"
    return "utf-8"


def read_monster_file(path: Path) -> Dict[str, Any]:
    raw_bytes = path.read_bytes()
    encoding = detect_encoding(raw_bytes)
    raw_text = raw_bytes.decode(encoding)
    newline = "\r\n" if "\r\n" in raw_text else "\n"
    indent = "\t"
    m = re.search(r"(?m)^([ \t]+)<(?:health|look|flags)\b", raw_text)
    if m:
        indent = m.group(1)
    return {
        "path": str(path),
        "encoding": encoding,
        "newline": newline,
        "indent": indent,
        "raw_text": raw_text,
        "raw_bytes": raw_bytes,
    }


def _strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def _attr_escape(value: Any) -> str:
    return xml_escape(str(value), {'"': "&quot;"})


def _parse_spell(el: ET.Element) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    extra: Dict[str, str] = {}
    for k, v in el.attrib.items():
        if k in SPELL_CORE_KEYS:
            out[k] = v
        else:
            extra[k] = v
    for k in SPELL_CORE_KEYS:
        out.setdefault(k, "")
    out["areaEffect"] = ""
    out["shootEffect"] = ""
    extra_attrs: List[Dict[str, str]] = []
    for attr in el.findall("attribute"):
        ak = (attr.get("key") or "").strip()
        av = attr.get("value") or ""
        if ak.lower() == "areaeffect":
            out["areaEffect"] = av
        elif ak.lower() == "shooteffect":
            out["shootEffect"] = av
        else:
            extra_attrs.append({"key": ak, "value": av})
    if extra:
        out["extra"] = extra
    if extra_attrs:
        out["extra_attrs"] = extra_attrs
    return out


def _extract_loot_comments(raw_text: str) -> List[str]:
    m = re.search(r"<loot\b[^>]*>(.*?)</loot>", raw_text, re.S)
    if not m:
        return []
    body = m.group(1)
    comments: List[str] = []
    for lm in re.finditer(r"<item\b[^>]*(?:/>|>.*?</item>)([ \t]*<!--(.*?)-->)?", body, re.S):
        comments.append((lm.group(2) or "").strip() if lm.group(2) is not None else "")
    return comments


def parse_monster_xml(raw_text: str) -> Dict[str, Any]:
    # ET requires encoding declaration to match Unicode str; strip header safely for parsing.
    parse_src = re.sub(r"^\s*<\?xml[^>]*\?>", "", raw_text, count=1)
    root = ET.fromstring(parse_src)

    root_data: Dict[str, Any] = {k: root.get(k, "") for k in ROOT_ATTR_KEYS}
    root_extra = {k: v for k, v in root.attrib.items() if k not in ROOT_ATTR_KEYS}
    if root_extra:
        root_data["extra"] = root_extra

    h_el = root.find("health")
    health = {
        "now": h_el.get("now", "") if h_el is not None else "",
        "max": h_el.get("max", "") if h_el is not None else "",
    }

    lv_el = root.find("level")
    level = (
        {"min": lv_el.get("min", ""), "max": lv_el.get("max", "")}
        if lv_el is not None
        else None
    )

    lk_el = root.find("look")
    look: Dict[str, Any] = {k: (lk_el.get(k, "") if lk_el is not None else "") for k in LOOK_ATTR_KEYS}
    if lk_el is not None:
        lk_extra = {k: v for k, v in lk_el.attrib.items() if k not in LOOK_ATTR_KEYS}
        if lk_extra:
            look["extra"] = lk_extra

    tc_el = root.find("targetchange")
    if tc_el is not None:
        attr_name = "speed" if (tc_el.get("interval") is None and tc_el.get("speed") is not None) else "interval"
        targetchange: Optional[Dict[str, str]] = {
            "attr_name": attr_name,
            "interval": tc_el.get(attr_name, ""),
            "chance": tc_el.get("chance", ""),
        }
    else:
        targetchange = None

    flags: List[Dict[str, str]] = []
    fl_el = root.find("flags")
    if fl_el is not None:
        for child in fl_el.findall("flag"):
            for k, v in child.attrib.items():
                flags.append({"key": k, "value": v})

    attacks: List[Dict[str, Any]] = []
    at_el = root.find("attacks")
    if at_el is not None:
        for child in at_el:
            if child.tag == "attack":
                attacks.append(_parse_spell(child))

    df_el = root.find("defenses")
    def_spells: List[Dict[str, Any]] = []
    if df_el is not None:
        for child in df_el:
            if child.tag == "defense":
                def_spells.append(_parse_spell(child))
    defenses = {
        "armor": df_el.get("armor", "") if df_el is not None else "",
        "defense": df_el.get("defense", "") if df_el is not None else "",
        "spells": def_spells,
    }

    elements: List[Dict[str, str]] = []
    el_block = root.find("elements")
    if el_block is not None:
        for child in el_block.findall("element"):
            for k, v in child.attrib.items():
                elements.append({"key": k, "value": v})

    immunities: List[Dict[str, str]] = []
    im_block = root.find("immunities")
    if im_block is not None:
        for child in im_block.findall("immunity"):
            if "name" in child.attrib:
                immunities.append({"key": child.attrib["name"], "value": "1", "style": "name"})
            else:
                for k, v in child.attrib.items():
                    immunities.append({"key": k, "value": v, "style": "attr"})

    su_el = root.find("summons")
    if su_el is not None:
        entries = []
        for s in su_el.findall("summon"):
            entries.append({
                "name": s.get("name", ""),
                "interval": s.get("interval", s.get("speed", "")),
                "chance": s.get("chance", ""),
                "max": s.get("max", ""),
            })
        summons: Optional[Dict[str, Any]] = {
            "maxSummons": su_el.get("maxSummons", ""),
            "entries": entries,
        }
    else:
        summons = None

    vo_el = root.find("voices")
    if vo_el is not None:
        v_attr = "speed" if (vo_el.get("interval") is None and vo_el.get("speed") is not None) else "interval"
        ventries = []
        for v in vo_el.findall("voice"):
            ventries.append({
                "sentence": v.get("sentence", ""),
                "yell": v.get("yell", ""),
            })
        voices: Optional[Dict[str, Any]] = {
            "attr_name": v_attr,
            "interval": vo_el.get(v_attr, ""),
            "chance": vo_el.get("chance", ""),
            "entries": ventries,
        }
    else:
        voices = None

    events: List[str] = []
    sc_el = root.find("script")
    if sc_el is not None:
        for ev in sc_el.findall("event"):
            if ev.get("name"):
                events.append(ev.get("name", ""))

    loot: List[Dict[str, Any]] = []
    comments = _extract_loot_comments(raw_text)
    lt_el = root.find("loot")
    if lt_el is not None:
        for idx, it in enumerate(lt_el.findall("item")):
            row: Dict[str, Any] = {k: it.get(k, "") for k in LOOT_CORE_KEYS}
            extra = {k: v for k, v in it.attrib.items() if k not in LOOT_CORE_KEYS}
            if extra:
                row["extra"] = extra
            row["comment"] = comments[idx] if idx < len(comments) else ""
            loot.append(row)

    return {
        "root": root_data,
        "health": health,
        "level": level,
        "look": look,
        "targetchange": targetchange,
        "flags": flags,
        "attacks": attacks,
        "defenses": defenses,
        "elements": elements,
        "immunities": immunities,
        "summons": summons,
        "voices": voices,
        "events": events,
        "loot": loot,
    }


def _set_or_remove_attr(tag: str, key: str, value: str) -> str:
    rx = re.compile(rf'(\s+{re.escape(key)}\s*=\s*")([^"]*)(")')
    val_s = "" if value is None else str(value)
    if val_s == "":
        return rx.sub("", tag, count=1)
    esc = _attr_escape(val_s)
    if rx.search(tag):
        return rx.sub(lambda m: m.group(1) + esc + m.group(3), tag, count=1)
    end = re.search(r"\s*/?>$", tag)
    if not end:
        return tag
    return tag[: end.start()] + f' {key}="{esc}"' + tag[end.start() :]


def _patch_single_tag(raw: str, tag_name: str, orig_dict: Dict[str, Any], new_dict: Dict[str, Any], keys: Tuple[str, ...]) -> str:
    # For <monster>, always match opening root tag; for others match self-closing or opening tag.
    rx = re.compile(rf"<{tag_name}\b[^>]*>", re.S)
    m = rx.search(raw)
    if not m:
        return raw
    tag = m.group(0)
    changed = False
    for k in keys:
        ov = "" if orig_dict.get(k) is None else str(orig_dict.get(k))
        nv = "" if new_dict.get(k) is None else str(new_dict.get(k))
        if ov != nv:
            tag = _set_or_remove_attr(tag, k, nv)
            changed = True
    if not changed:
        return raw
    return raw[: m.start()] + tag + raw[m.end() :]


def _insert_tag_or_block(raw: str, tag_name: str, rendered_line_or_block: str, nl: str) -> str:
    """Insert a new tag/block at its canonical position before </monster>."""
    if tag_name in CANONICAL_ORDER:
        pos = CANONICAL_ORDER.index(tag_name)
        for later in CANONICAL_ORDER[pos + 1 :]:
            m = re.search(rf"(?m)^[ \t]*<{later}\b", raw)
            if m:
                return raw[: m.start()] + rendered_line_or_block + nl + raw[m.start() :]
    end_m = re.search(r"(?m)^([ \t]*)</monster>", raw)
    if end_m:
        return raw[: end_m.start()] + rendered_line_or_block + nl + raw[end_m.start() :]
    return raw


def _find_block_span(raw: str, tag_name: str) -> Optional[Tuple[int, int]]:
    """Find line-aligned span covering <tag ...>...</tag> or self-closing <tag .../>."""
    m_pair = re.search(rf"(?ms)^[ \t]*<{tag_name}\b[^>]*?(?<!/)>.*?</{tag_name}>[ \t]*", raw)
    if m_pair:
        return m_pair.start(), m_pair.end()
    m_self = re.search(rf"(?m)^[ \t]*<{tag_name}\b[^>]*/>[ \t]*", raw)
    if m_self:
        return m_self.start(), m_self.end()
    return None


def _replace_or_insert_block(raw: str, tag_name: str, block_text: Optional[str], nl: str) -> str:
    span = _find_block_span(raw, tag_name)
    if block_text is None:
        if span is None:
            return raw
        start, end = span
        # Consume trailing newline of the removed block cleanly
        if raw[end : end + len(nl)] == nl:
            end += len(nl)
        return raw[:start] + raw[end:]
    if span is not None:
        return raw[: span[0]] + block_text + raw[span[1] :]
    return _insert_tag_or_block(raw, tag_name, block_text, nl)


def _render_spell(tag_name: str, s: Dict[str, Any], indent: str, nl: str) -> str:
    attrs: List[str] = []
    for k in SPELL_CORE_KEYS:
        v = s.get(k)
        if v is not None and str(v) != "":
            attrs.append(f'{k}="{_attr_escape(v)}"')
    for k, v in (s.get("extra") or {}).items():
        if v is not None and str(v) != "":
            attrs.append(f'{k}="{_attr_escape(v)}"')
    children: List[str] = []
    if s.get("shootEffect"):
        children.append(f'{indent}{indent}{indent}<attribute key="shootEffect" value="{_attr_escape(s["shootEffect"])}" />')
    if s.get("areaEffect"):
        children.append(f'{indent}{indent}{indent}<attribute key="areaEffect" value="{_attr_escape(s["areaEffect"])}" />')
    for ea in s.get("extra_attrs") or []:
        if ea.get("key"):
            children.append(f'{indent}{indent}{indent}<attribute key="{_attr_escape(ea["key"])}" value="{_attr_escape(ea.get("value", ""))}" />')
    head = f"{indent}{indent}<{tag_name}" + (" " + " ".join(attrs) if attrs else "")
    if children:
        return head + ">" + nl + nl.join(children) + nl + f"{indent}{indent}</{tag_name}>"
    return head + " />"


def _render_flags(flags: List[Dict[str, str]], indent: str, nl: str) -> str:
    if not flags:
        return f"{indent}<flags />"
    lines = [f"{indent}<flags>"]
    for fl in flags:
        k = (fl.get("key") or "").strip()
        v = "" if fl.get("value") is None else str(fl.get("value"))
        if k:
            lines.append(f'{indent}{indent}<flag {k}="{_attr_escape(v)}" />')
    lines.append(f"{indent}</flags>")
    return nl.join(lines)


def _render_attacks(attacks: List[Dict[str, Any]], indent: str, nl: str) -> str:
    if not attacks:
        return f"{indent}<attacks />"
    lines = [f"{indent}<attacks>"]
    for sp in attacks:
        lines.append(_render_spell("attack", sp, indent, nl))
    lines.append(f"{indent}</attacks>")
    return nl.join(lines)


def _render_defenses(defenses: Dict[str, Any], indent: str, nl: str) -> str:
    attrs = []
    if str(defenses.get("armor", "")) != "":
        attrs.append(f'armor="{_attr_escape(defenses["armor"])}"')
    if str(defenses.get("defense", "")) != "":
        attrs.append(f'defense="{_attr_escape(defenses["defense"])}"')
    head = f"{indent}<defenses" + (" " + " ".join(attrs) if attrs else "")
    spells = defenses.get("spells") or []
    if not spells:
        return head + " />"
    lines = [head + ">"]
    for sp in spells:
        lines.append(_render_spell("defense", sp, indent, nl))
    lines.append(f"{indent}</defenses>")
    return nl.join(lines)


def _render_elements(elements: List[Dict[str, str]], indent: str, nl: str) -> Optional[str]:
    if not elements:
        return None
    lines = [f"{indent}<elements>"]
    for el in elements:
        k = (el.get("key") or "").strip()
        v = "" if el.get("value") is None else str(el.get("value"))
        if k:
            lines.append(f'{indent}{indent}<element {k}="{_attr_escape(v)}" />')
    lines.append(f"{indent}</elements>")
    return nl.join(lines)


def _render_immunities(immunities: List[Dict[str, str]], indent: str, nl: str) -> Optional[str]:
    if not immunities:
        return None
    lines = [f"{indent}<immunities>"]
    for im in immunities:
        k = (im.get("key") or "").strip()
        v = "1" if im.get("value") is None or str(im.get("value")) == "" else str(im.get("value"))
        if not k:
            continue
        if im.get("style") == "name":
            lines.append(f'{indent}{indent}<immunity name="{_attr_escape(k)}" />')
        else:
            lines.append(f'{indent}{indent}<immunity {k}="{_attr_escape(v)}" />')
    lines.append(f"{indent}</immunities>")
    return nl.join(lines)


def _render_summons(summons: Optional[Dict[str, Any]], indent: str, nl: str) -> Optional[str]:
    if not summons or not (summons.get("entries") or []):
        return None
    ms = str(summons.get("maxSummons") or "1")
    lines = [f'{indent}<summons maxSummons="{_attr_escape(ms)}">']
    for s in summons["entries"]:
        nm = (s.get("name") or "").strip()
        if not nm:
            continue
        attrs = [f'name="{_attr_escape(nm)}"']
        for k in ("interval", "chance", "max"):
            v = s.get(k)
            if v is not None and str(v) != "":
                attrs.append(f'{k}="{_attr_escape(v)}"')
        lines.append(f"{indent}{indent}<summon {' '.join(attrs)} />")
    lines.append(f"{indent}</summons>")
    return nl.join(lines)


def _render_voices(voices: Optional[Dict[str, Any]], indent: str, nl: str) -> Optional[str]:
    if not voices or not (voices.get("entries") or []):
        return None
    an = voices.get("attr_name") or "interval"
    iv = str(voices.get("interval") or "5000")
    ch = str(voices.get("chance") or "10")
    lines = [f'{indent}<voices {an}="{_attr_escape(iv)}" chance="{_attr_escape(ch)}">']
    for v in voices["entries"]:
        sent = str(v.get("sentence") or "")
        if not sent.strip():
            continue
        yell = f' yell="{_attr_escape(v["yell"])}"' if str(v.get("yell") or "") != "" else ""
        lines.append(f'{indent}{indent}<voice sentence="{_attr_escape(sent)}"{yell} />')
    lines.append(f"{indent}</voices>")
    return nl.join(lines)


def _render_script_events(events: List[str], indent: str, nl: str) -> Optional[str]:
    clean = [e.strip() for e in (events or []) if e and e.strip()]
    if not clean:
        return None
    lines = [f"{indent}<script>"]
    for ev in clean:
        lines.append(f'{indent}{indent}<event name="{_attr_escape(ev)}" />')
    lines.append(f"{indent}</script>")
    return nl.join(lines)


def _render_loot(loot: List[Dict[str, Any]], indent: str, nl: str) -> Optional[str]:
    if not loot:
        return f"{indent}<loot />"
    lines = [f"{indent}<loot>"]
    for it in loot:
        attrs = []
        for k in LOOT_CORE_KEYS:
            v = it.get(k)
            if v is not None and str(v) != "":
                attrs.append(f'{k}="{_attr_escape(v)}"')
        for k, v in (it.get("extra") or {}).items():
            if v is not None and str(v) != "":
                attrs.append(f'{k}="{_attr_escape(v)}"')
        comment = (it.get("comment") or "").strip()
        tail = f" <!-- {comment} -->" if comment else ""
        lines.append(f"{indent}{indent}<item {' '.join(attrs)} />{tail}")
    lines.append(f"{indent}</loot>")
    return nl.join(lines)


def _normalize_spell_list(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    norm = []
    for s in items or []:
        row = {k: ("" if s.get(k) is None else str(s.get(k))) for k in SPELL_CORE_KEYS}
        row["areaEffect"] = "" if s.get("areaEffect") is None else str(s.get("areaEffect"))
        row["shootEffect"] = "" if s.get("shootEffect") is None else str(s.get("shootEffect"))
        if s.get("extra"):
            row["extra"] = {k: str(v) for k, v in s["extra"].items()}
        if s.get("extra_attrs"):
            row["extra_attrs"] = [{"key": str(a.get("key", "")), "value": str(a.get("value", ""))} for a in s["extra_attrs"]]
        norm.append(row)
    return norm


def _normalize_loot_list(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    norm = []
    for it in items or []:
        row = {k: ("" if it.get(k) is None else str(it.get(k))) for k in LOOT_CORE_KEYS}
        row["comment"] = (it.get("comment") or "").strip()
        if it.get("extra"):
            row["extra"] = {k: str(v) for k, v in it["extra"].items()}
        norm.append(row)
    return norm


def _normalize_kv(items: List[Dict[str, Any]], with_style: bool = False) -> List[Dict[str, str]]:
    out = []
    for row in items or []:
        d = {"key": str(row.get("key", "")), "value": str(row.get("value", ""))}
        if with_style:
            d["style"] = str(row.get("style") or "attr")
        out.append(d)
    return out


def apply_edits(raw_text: str, orig: Dict[str, Any], new: Dict[str, Any]) -> str:
    """Apply only changed sections of new vs orig to raw_text."""
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    im = re.search(r"(?m)^([ \t]+)<(?:health|look|flags)\b", raw_text)
    indent = im.group(1) if im else "\t"

    text = raw_text

    # 1. Scalar tags
    text = _patch_single_tag(text, "monster", orig.get("root") or {}, new.get("root") or {}, ROOT_ATTR_KEYS)
    text = _patch_single_tag(text, "health", orig.get("health") or {}, new.get("health") or {}, ("now", "max"))
    text = _patch_single_tag(text, "look", orig.get("look") or {}, new.get("look") or {}, LOOK_ATTR_KEYS)

    # 2. Optional scalar tag: level
    ol, nl_val = orig.get("level"), new.get("level")
    if ol != nl_val:
        if nl_val is None or (str(nl_val.get("min", "")) == "" and str(nl_val.get("max", "")) == ""):
            text = _replace_or_insert_block(text, "level", None, nl)
        elif ol is None:
            lmin = _attr_escape(nl_val.get("min", ""))
            lmax = _attr_escape(nl_val.get("max", ""))
            text = _insert_tag_or_block(text, "level", f'{indent}<level min="{lmin}" max="{lmax}" />', nl)
        else:
            text = _patch_single_tag(text, "level", ol, nl_val, ("min", "max"))

    # 3. Optional scalar tag: targetchange
    otc, ntc = orig.get("targetchange"), new.get("targetchange")
    if otc != ntc:
        if ntc is None or (str(ntc.get("interval", "")) == "" and str(ntc.get("chance", "")) == ""):
            text = _replace_or_insert_block(text, "targetchange", None, nl)
        else:
            an = ntc.get("attr_name") or (otc.get("attr_name") if otc else "interval") or "interval"
            iv = _attr_escape(ntc.get("interval", "4000"))
            ch = _attr_escape(ntc.get("chance", "10"))
            if otc is None:
                text = _insert_tag_or_block(text, "targetchange", f'{indent}<targetchange {an}="{iv}" chance="{ch}" />', nl)
            else:
                text = _replace_or_insert_block(text, "targetchange", f'{indent}<targetchange {an}="{iv}" chance="{ch}" />', nl)

    # 4. Block sections (untouched blocks stay byte-identical!)
    if _normalize_kv(orig.get("flags") or []) != _normalize_kv(new.get("flags") or []):
        text = _replace_or_insert_block(text, "flags", _render_flags(new.get("flags") or [], indent, nl), nl)

    if _normalize_spell_list(orig.get("attacks") or []) != _normalize_spell_list(new.get("attacks") or []):
        text = _replace_or_insert_block(text, "attacks", _render_attacks(new.get("attacks") or [], indent, nl), nl)

    o_def = orig.get("defenses") or {}
    n_def = new.get("defenses") or {}
    if (
        str(o_def.get("armor", "")) != str(n_def.get("armor", ""))
        or str(o_def.get("defense", "")) != str(n_def.get("defense", ""))
        or _normalize_spell_list(o_def.get("spells") or []) != _normalize_spell_list(n_def.get("spells") or [])
    ):
        text = _replace_or_insert_block(text, "defenses", _render_defenses(n_def, indent, nl), nl)

    if _normalize_kv(orig.get("elements") or []) != _normalize_kv(new.get("elements") or []):
        text = _replace_or_insert_block(text, "elements", _render_elements(new.get("elements") or [], indent, nl), nl)

    if _normalize_kv(orig.get("immunities") or [], with_style=True) != _normalize_kv(new.get("immunities") or [], with_style=True):
        text = _replace_or_insert_block(text, "immunities", _render_immunities(new.get("immunities") or [], indent, nl), nl)

    if orig.get("summons") != new.get("summons"):
        text = _replace_or_insert_block(text, "summons", _render_summons(new.get("summons"), indent, nl), nl)

    if orig.get("voices") != new.get("voices"):
        text = _replace_or_insert_block(text, "voices", _render_voices(new.get("voices"), indent, nl), nl)

    if list(orig.get("events") or []) != list(new.get("events") or []):
        text = _replace_or_insert_block(text, "script", _render_script_events(new.get("events") or [], indent, nl), nl)

    if _normalize_loot_list(orig.get("loot") or []) != _normalize_loot_list(new.get("loot") or []):
        text = _replace_or_insert_block(text, "loot", _render_loot(new.get("loot") or [], indent, nl), nl)

    return text


def render_new_monster_xml(model: Dict[str, Any], encoding: str = "UTF-8") -> str:
    nl = "\n"
    indent = "\t"
    r = model.get("root") or {}
    rattrs = []
    for k in ROOT_ATTR_KEYS:
        v = r.get(k)
        if v is not None and str(v) != "":
            rattrs.append(f'{k}="{_attr_escape(v)}"')
    lines = [
        f'<?xml version="1.0" encoding="{encoding}"?>',
        f"<monster {' '.join(rattrs)}>",
        f'{indent}<health now="{_attr_escape((model.get("health") or {}).get("now", "100"))}" max="{_attr_escape((model.get("health") or {}).get("max", "100"))}" />',
    ]
    lk = model.get("look") or {}
    lkattrs = [f'{k}="{_attr_escape(lk[k])}"' for k in LOOK_ATTR_KEYS if lk.get(k) is not None and str(lk.get(k)) != ""]
    lines.append(f"{indent}<look {' '.join(lkattrs)} />")
    lv = model.get("level")
    if lv and (str(lv.get("min", "")) != "" or str(lv.get("max", "")) != ""):
        lines.append(f'{indent}<level min="{_attr_escape(lv.get("min", ""))}" max="{_attr_escape(lv.get("max", ""))}" />')
    tc = model.get("targetchange")
    if tc and str(tc.get("interval", "")) != "":
        an = tc.get("attr_name") or "interval"
        lines.append(f'{indent}<targetchange {an}="{_attr_escape(tc.get("interval", "4000"))}" chance="{_attr_escape(tc.get("chance", "10"))}" />')
    lines.append(_render_flags(model.get("flags") or [], indent, nl))
    lines.append(_render_attacks(model.get("attacks") or [], indent, nl))
    lines.append(_render_defenses(model.get("defenses") or {}, indent, nl))
    for block in (
        _render_elements(model.get("elements") or [], indent, nl),
        _render_immunities(model.get("immunities") or [], indent, nl),
        _render_summons(model.get("summons"), indent, nl),
        _render_voices(model.get("voices"), indent, nl),
        _render_script_events(model.get("events") or [], indent, nl),
        _render_loot(model.get("loot") or [], indent, nl),
    ):
        if block:
            lines.append(block)
    lines.append("</monster>")
    return nl.join(lines) + nl
