"""Field ownership map: tune_monsters.py TUNING, look CSVs, and idle metadata."""
from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

MONSTER_FAMILIES_PICKS = ("world", "omen", "raid", "hunt", "dungeonboss", "catacombs", "harvest", "lairboss")

# Maps tune_monsters.TUNING dict keys to logical form field prefixes.
TUNING_KEY_FIELDS = {
    "name": ["root.name"],
    "desc": ["root.nameDescription"],
    "experience": ["root.experience"],
    "speed": ["root.speed"],
    "health": ["health.now", "health.max"],
    "level": ["level.min", "level.max"],
    "elements": ["elements"],
    "attack": ["attacks"],
    "attacks_xml": ["attacks"],
    "hit": ["attacks"],
    "drop_melee": ["attacks"],
    "summons_xml": ["summons"],
    "armor": ["defenses.armor", "defenses.defense"],
    "heal": ["defenses.spells"],
    "heal_spell": ["defenses.spells"],
    "coins": ["loot"],
    "loot": ["loot"],
    "look": ["look.head", "look.body", "look.legs", "look.feet"],
}


class OwnershipMap:
    def __init__(self, repo_dir: Path) -> None:
        self.repo_dir = repo_dir
        self.tuning: Dict[str, Dict[str, Any]] = {}
        self.look_owners: Dict[str, Dict[str, str]] = {}
        self.look_idle: Dict[int, Dict[str, Any]] = {}
        self.no_idle_allow: Dict[str, str] = {}
        self.resist_cap_normal = 40
        self.resist_cap_boss = 75
        self.fire_resist_percent = 90
        self.load()

    def load(self) -> None:
        self.tuning.clear()
        self.look_owners.clear()
        self.look_idle.clear()
        self.no_idle_allow.clear()

        tools_dir = str(self.repo_dir / "server" / "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        sys.dont_write_bytecode = True

        try:
            import tune_monsters as tm  # type: ignore

            self.tuning = dict(tm.TUNING)
            self.resist_cap_normal = int(tm.resists.CAP_NORMAL)
            self.resist_cap_boss = int(tm.resists.CAP_BOSS)
            self.fire_resist_percent = int(tm.fire.FIRE_RESIST_PERCENT)
        except Exception:
            self.tuning = {}

        # 1. picks.csv (apply_monster_looks.py)
        picks_path = self.repo_dir / "client" / "tools" / "sprites" / "monster_looks" / "picks.csv"
        if picks_path.is_file():
            with picks_path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    if (row.get("family") or "").strip() in MONSTER_FAMILIES_PICKS:
                        mname = (row.get("monsters") or "").strip().lower()
                        if mname:
                            self.look_owners[mname] = {
                                "owner_file": "client/tools/sprites/monster_looks/picks.csv",
                                "key": row.get("key") or "",
                                "look": row.get("look") or "",
                                "summary": f"lookType={row.get('look')} via apply_monster_looks.py",
                            }

        # 2. server/data/monster/monster_*_looks.csv
        mdir = self.repo_dir / "server" / "data" / "monster"
        if mdir.is_dir():
            for csv_path in sorted(mdir.glob("monster_*_looks.csv")):
                rel_csv = f"server/data/monster/{csv_path.name}"
                try:
                    with csv_path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                        for row in csv.DictReader(fh):
                            mname = (row.get("monster") or row.get("name") or "").strip().lower()
                            new_look = (row.get("new_look") or row.get("look") or "").strip()
                            if mname and mname not in self.look_owners:
                                self.look_owners[mname] = {
                                    "owner_file": rel_csv,
                                    "key": "new_look",
                                    "look": new_look,
                                    "summary": f"Substituído para lookType={new_look} no install ({csv_path.name})",
                                }
                except OSError:
                    continue

        # 3. look_idle.csv
        idle_path = mdir / "look_idle.csv"
        if idle_path.is_file():
            with idle_path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    raw_look = (row.get("look") or "").strip()
                    if not raw_look.isdigit():
                        continue
                    self.look_idle[int(raw_look)] = {
                        "idle": (row.get("idle") or "").strip().lower() == "yes",
                        "phases": int(row["phases"]) if (row.get("phases") or "").isdigit() else 1,
                        "frames": int(row["frames"]) if (row.get("frames") or "").isdigit() else 1,
                        "walk_frames": int(row["walk_frames"]) if (row.get("walk_frames") or "").isdigit() else 1,
                        "how": (row.get("how") or "").strip(),
                    }

        # 4. no_idle_allow.csv
        allow_path = mdir / "no_idle_allow.csv"
        if allow_path.is_file():
            with allow_path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    nm = (row.get("name") or "").strip().lower()
                    if nm:
                        self.no_idle_allow[nm] = (row.get("reason") or "").strip()

    def locked_fields(self, rel_path: str, monster_name: str) -> List[Dict[str, str]]:
        """Return lock descriptors for a monster XML relative to monsters/chaos/."""
        rel_norm = rel_path.replace("\\", "/")
        out: List[Dict[str, str]] = []
        row = self.tuning.get(rel_norm)
        if row:
            for key, val in row.items():
                if key == "flags" and isinstance(val, dict):
                    for fk, fv in val.items():
                        out.append({
                            "field": f"flags.{fk}",
                            "owner_file": "server/tools/tune_monsters.py",
                            "key": f"TUNING['{rel_norm}']['flags']['{fk}']",
                            "summary": f"{fk} = {fv}",
                        })
                    continue
                fields = TUNING_KEY_FIELDS.get(key, [])
                summary = self._summarize(key, val)
                for field in fields:
                    out.append({
                        "field": field,
                        "owner_file": "server/tools/tune_monsters.py",
                        "key": f"TUNING['{rel_norm}']['{key}']",
                        "summary": summary,
                    })
        look_owner = self.look_owners.get((monster_name or "").strip().lower())
        if look_owner:
            out.append({
                "field": "look.type",
                "owner_file": look_owner["owner_file"],
                "key": look_owner["key"],
                "summary": look_owner["summary"],
            })
        return out

    def idle_info(self, look_type: int, monster_name: str = "") -> Dict[str, Any]:
        info = self.look_idle.get(int(look_type)) if look_type > 0 else None
        allow = self.no_idle_allow.get((monster_name or "").strip().lower(), "")
        if info is None:
            return {
                "known": False,
                "idle": False,
                "phases": 1,
                "frames": 1,
                "walk_frames": 1,
                "how": "unknown",
                "allow_reason": allow,
            }
        return {
            "known": True,
            "idle": bool(info["idle"]),
            "phases": info["phases"],
            "frames": info["frames"],
            "walk_frames": info["walk_frames"],
            "how": info["how"],
            "allow_reason": allow,
        }

    @staticmethod
    def _summarize(key: str, val: Any) -> str:
        if isinstance(val, tuple):
            return f"{key} = {val[0]}–{val[1]}"
        if isinstance(val, dict):
            return f"{key} = " + ", ".join(f"{k}:{v}" for k, v in list(val.items())[:4])
        if isinstance(val, list):
            return f"{key} ({len(val)} entradas)"
        s = str(val).replace("\n", " ").strip()
        if len(s) > 48:
            s = s[:45] + "..."
        return f"{key} = {s}"
