"""Closed engine/content lists exported directly from repository sources."""
from __future__ import annotations

import csv
import glob
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

NUMERIC_FLAGS = {"targetdistance", "staticattack", "runonhealth", "lightlevel", "lightcolor"}

# Mirrors tools/ci/check_content.py without executing its top-level checks.
RACES = ["blood", "energy", "fire", "undead", "venom"]
SKULLS = ["none", "yellow", "green", "white", "red", "black", "orange"]
IMMUNITIES = [
    "arcane",
    "bleed",
    "death",
    "drown",
    "drunk",
    "earth",
    "energy",
    "fire",
    "holy",
    "ice",
    "invisibility",
    "invisible",
    "lifedrain",
    "manadrain",
    "outfit",
    "paralyze",
    "physical",
    "poison",
    "water",
]
ELEMENT_TYPE = {
    "physicalPercent": "physical",
    "icePercent": "ice",
    "poisonPercent": "earth",
    "earthPercent": "earth",
    "firePercent": "fire",
    "energyPercent": "energy",
    "holyPercent": "holy",
    "deathPercent": "death",
    "waterPercent": "water",
    "arcanePercent": "arcane",
    "drownPercent": "drown",
    "lifedrainPercent": "lifedrain",
    "manadrainPercent": "manadrain",
}
IMMUNITY_TYPE = {"poison": "earth", "invisibility": "invisible"}
DEFAULT_BAG_IDS = {1987, 6068, 26691}
DEFAULT_MAX_HIT = 100000
DEFAULT_MAX_SPEED = 2000
LEVEL_HEALTH = 0.0074
LEVEL_SPEED = 0.0085
BASE_MAX_ITEM = 29926

# Fallback pair metadata aligned with check_content.py; parsed dynamically when possible.
DEFAULT_PAIR_NAME = "pair 121"
DEFAULT_PAIR_OUTFITS = 3772


def outfit_color_rgb(c: int) -> tuple[int, int, int]:
    """The client's 133-colour outfit palette (matches client/tools/outfit_art/rig.py)."""
    S, H = 7, 19
    if c < 0 or c >= H * S:
        c = 0
    if c % H != 0:
        l1 = (c % H) / 18.0
        l2, l3 = {
            0: (0.25, 1.0),
            1: (0.25, 0.75),
            2: (0.5, 0.75),
            3: (0.667, 0.75),
            4: (1.0, 1.0),
            5: (1.0, 0.75),
            6: (1.0, 0.5),
        }[c // H]
    else:
        l1, l2, l3 = 0.0, 0.0, 1.0 - (c / H / S)
    if l3 == 0:
        return (0, 0, 0)
    if l2 == 0:
        g = int(l3 * 255)
        return (g, g, g)
    if l1 < 1 / 6:
        r_ = l3
        b = l3 * (1 - l2)
        g = b + (l3 - b) * 6 * l1
    elif l1 < 2 / 6:
        g = l3
        b = l3 * (1 - l2)
        r_ = g - (l3 - b) * (6 * l1 - 1)
    elif l1 < 3 / 6:
        g = l3
        r_ = l3 * (1 - l2)
        b = r_ + (l3 - r_) * (6 * l1 - 2)
    elif l1 < 4 / 6:
        b = l3
        r_ = l3 * (1 - l2)
        g = b - (l3 - r_) * (6 * l1 - 3)
    elif l1 < 5 / 6:
        b = l3
        g = l3 * (1 - l2)
        r_ = g + (l3 - g) * (6 * l1 - 4)
    else:
        r_ = l3
        g = l3 * (1 - l2)
        b = r_ - (l3 - g) * (6 * l1 - 5)
    return (int(r_ * 255), int(g * 255), int(b * 255))


def build_outfit_palette() -> List[str]:
    out = []
    for i in range(133):
        r, g, b = outfit_color_rgb(i)
        out.append(f"#{r:02x}{g:02x}{b:02x}")
    return out


def _expand_ranges(text: str) -> Set[int]:
    out: Set[int] = set()
    for part in (text or "").split():
        a, _, b = part.partition("-")
        if a.isdigit():
            lo = int(a)
            hi = int(b) if b.isdigit() else lo
            out.update(range(lo, hi + 1))
    return out


def _read_check_content_constants(repo_dir: Path) -> Dict[str, Any]:
    """Safely extract scalar constants from tools/ci/check_content.py without importing it."""
    path = repo_dir / "tools" / "ci" / "check_content.py"
    info: Dict[str, Any] = {
        "pair_name": DEFAULT_PAIR_NAME,
        "pair_outfits": DEFAULT_PAIR_OUTFITS,
        "blank_outfits": set(),
        "lootless_ok": set(),
        "base_max_item": BASE_MAX_ITEM,
        "max_hit": DEFAULT_MAX_HIT,
        "max_speed": DEFAULT_MAX_SPEED,
    }
    if not path.is_file():
        return info
    text = path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"PAIR_NAME,\s*PAIR_OUTFITS\s*=\s*'([^']+)',\s*(\d+)", text)
    if m:
        info["pair_name"] = m.group(1)
        info["pair_outfits"] = int(m.group(2))
    bm = re.search(r"PAIR_BLANK\s*=\s*\((.*?)\)", text, re.S)
    if bm:
        joined = " ".join(re.findall(r"'([^']+)'", bm.group(1)))
        info["blank_outfits"] = _expand_ranges(joined)
    lm = re.search(r"LOOTLESS_OK\s*=\s*\{(.*?)\}", text, re.S)
    if lm:
        info["lootless_ok"] = {s.lower() for s in re.findall(r"'([^']+)'", lm.group(1))}
    for key, var in (("base_max_item", "BASE_MAX_ITEM"), ("max_hit", "MAX_HIT"), ("max_speed", "MAX_SPEED")):
        vm = re.search(rf"^{var}\s*=\s*(\d+)", text, re.M)
        if vm:
            info[key] = int(vm.group(1))
    return info


def _read_throwable_ids(repo_dir: Path) -> Set[int]:
    path = repo_dir / "server" / "data" / "lib" / "chaos_throwables.lua"
    if not path.is_file():
        return set()
    text = re.sub(r"--[^\n]*", "", path.read_text(encoding="utf-8", errors="ignore"))
    m = re.search(r"T\.items\s*=\s*\{(.*?)\n\}", text, re.S)
    if not m:
        return set()
    return {int(i) for i in re.findall(r"\[(\d+)\]\s*=\s*\"", m.group(1))}


def _load_fix_monster_xml(repo_dir: Path):
    tools_dir = str(repo_dir / "server" / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    sys.dont_write_bytecode = True
    import fix_monster_xml as fmx  # type: ignore

    return fmx


def _scan_events(repo_dir: Path) -> List[str]:
    events: Set[str] = set()
    root = repo_dir / "server" / "data" / "scripts"
    if root.is_dir():
        for p in glob.glob(str(root / "**" / "*.lua"), recursive=True):
            try:
                txt = Path(p).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            events.update(re.findall(r'CreatureEvent\(\s*"([^"]+)"', txt))
    return sorted(events)


def _scan_monster_scripts(repo_dir: Path) -> List[str]:
    root = repo_dir / "server" / "data" / "monster" / "scripts"
    if not root.is_dir():
        return []
    out: List[str] = []
    for p in sorted(root.rglob("*.lua")):
        out.append(str(p.relative_to(root)).replace(os.sep, "/"))
    return out


def _scan_families(repo_dir: Path) -> List[str]:
    p = repo_dir / "server" / "data" / "monster" / "monster_families.csv"
    if not p.is_file():
        return []
    fams: Set[str] = set()
    with p.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            f = (row.get("family") or "").strip()
            if f:
                fams.add(f)
    return sorted(fams)


def _scan_chaos_folders(repo_dir: Path) -> List[str]:
    root = repo_dir / "server" / "data" / "monster" / "monsters" / "chaos"
    if not root.is_dir():
        return [""]
    out = [""]
    for p in sorted(root.rglob("*")):
        if p.is_dir():
            out.append(str(p.relative_to(root)).replace(os.sep, "/"))
    return out


def load_closed_lists(repo_dir: Path) -> Dict[str, Any]:
    fmx = _load_fix_monster_xml(repo_dir)
    all_flags = sorted(fmx.known_flags())
    bool_flags = [f for f in all_flags if f.lower() not in NUMERIC_FLAGS]
    num_flags = [f for f in all_flags if f.lower() in NUMERIC_FLAGS]
    cc = _read_check_content_constants(repo_dir)
    return {
        "flags": all_flags,
        "bool_flags": bool_flags,
        "numeric_flags": num_flags,
        "elements": list(fmx.ELEMENTS),
        "magic_effects": sorted(fmx.MAGIC_EFFECTS),
        "shoot_effects": sorted(fmx.SHOOT_EFFECTS),
        "effect_hashes": sorted(fmx.MAGIC_EFFECT_HASHES | fmx.SHOOT_EFFECT_HASHES),
        "spells": sorted(fmx.known_spells()),
        "builtin_spells": sorted(fmx.BUILTIN_SPELLS),
        "damage_spells": sorted(fmx.DAMAGE_SPELLS),
        "races": list(RACES),
        "skulls": list(SKULLS),
        "immunities": list(IMMUNITIES),
        "events": _scan_events(repo_dir),
        "monster_scripts": _scan_monster_scripts(repo_dir),
        "families": _scan_families(repo_dir),
        "folders": _scan_chaos_folders(repo_dir),
        "outfit_palette": build_outfit_palette(),
        "throwable_ids": sorted(_read_throwable_ids(repo_dir)),
        "bag_ids": sorted(DEFAULT_BAG_IDS),
        "pair_name": cc["pair_name"],
        "pair_outfits": cc["pair_outfits"],
        "blank_outfits": sorted(cc["blank_outfits"]),
        "lootless_ok": sorted(cc["lootless_ok"]),
        "base_max_item": cc["base_max_item"],
        "max_hit": cc["max_hit"],
        "max_speed": cc["max_speed"],
    }


def public_closed_lists(data: Dict[str, Any]) -> Dict[str, Any]:
    """Serializable view returned by GET /api/closed-lists."""
    return data
