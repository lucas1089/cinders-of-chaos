"""Parser and formatter for the pipe-delimited `extra` column in item CSVs.

Example format:
    article=a|weight=600|attack=42|loot=Monk:900;Dark Monk:700|description=Text.
"""
from __future__ import annotations

from typing import Dict, List, Tuple


def parse_extra(text: str) -> List[Tuple[str, str]]:
    """Parse `key=value|key2=value2` into ordered (key, value) pairs."""
    if not text:
        return []
    out: List[Tuple[str, str]] = []
    for part in str(text).split("|"):
        p = part.strip()
        if not p:
            continue
        if "=" in p:
            k, v = p.split("=", 1)
            out.append((k.strip(), v))
        else:
            out.append((p, ""))
    return out


def parse_extra_dict(text: str) -> Dict[str, str]:
    """Convenience dict view of parse_extra (last value wins on duplicate keys)."""
    return {k: v for k, v in parse_extra(text)}


def format_extra(pairs: List[Tuple[str, str]]) -> str:
    """Format ordered (key, value) pairs back into `key=value|...`."""
    parts: List[str] = []
    for k, v in pairs:
        ks = str(k).strip().replace("|", " ").replace("=", " ")
        if not ks:
            continue
        vs = str(v if v is not None else "").replace("|", " ").replace("\r", " ").replace("\n", " ")
        parts.append(f"{ks}={vs}")
    return "|".join(parts)
