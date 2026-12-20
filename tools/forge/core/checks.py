"""Subprocess wrappers for repository CI checks and safe git commit."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import ForgeConfig
from .jobs import JobManager, JobRecord


def build_check_specs(cfg: ForgeConfig, target: str = "all") -> List[Dict[str, Any]]:
    repo = cfg.resolved_repo_dir()
    base = cfg.resolved_base_dir()
    luajit = shutil.which("luajit")
    specs: List[Dict[str, Any]] = [
        {
            "key": "tune_monsters",
            "label": "tune_monsters.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "tune_monsters.py"), "--check"],
            "cwd": str(repo),
        },
        {
            "key": "check_content",
            "label": "check_content.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_content.py")]
            + (["--base", str(base)] if base is not None else []),
            "cwd": str(repo),
        },
        {
            "key": "onehit_model",
            "label": "onehit_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "onehit_model.py"), "--check"],
            "cwd": str(repo),
        },
        {
            "key": "audit_monster_loot",
            "label": "audit_monster_loot.py",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "audit_monster_loot.py"), str(base)]
            if base is not None
            else None,
            "skip_reason": "base_dir not configured in forge.json",
            "cwd": str(repo),
        },
        {
            "key": "check_names",
            "label": "check_names.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_names.py")],
            "cwd": str(repo),
            "group": "common",
        },
        {
            "key": "gen_item_prices",
            "label": "gen_item_prices.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "gen_item_prices.py"), "--check"],
            "cwd": str(repo),
            "group": "items",
        },
        {
            "key": "check_npc_prices",
            "label": "check_npc_prices.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_npc_prices.py")],
            "cwd": str(repo),
            "group": "items",
        },
        {
            "key": "audit_weapon_types",
            "label": "audit_weapon_types.py",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "audit_weapon_types.py")],
            "cwd": str(repo),
            "group": "items",
        },
        # Phase 3: Spells checks
        {
            "key": "check_attack_counts",
            "label": "check_attack_counts.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_attack_counts.py")],
            "cwd": str(repo),
            "group": "spells",
        },
        {
            "key": "check_class_access",
            "label": "check_class_access.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_class_access.py")],
            "cwd": str(repo),
            "group": "spells",
        },
        {
            "key": "check_rotation_kit",
            "label": "check_rotation_kit.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_rotation_kit.py")],
            "cwd": str(repo),
            "group": "spells",
        },
        {
            "key": "check_spell_fx",
            "label": "check_spell_fx.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_spell_fx.py")],
            "cwd": str(repo),
            "group": "spells",
        },
        {
            "key": "check_spell_icons",
            "label": "check_spell_icons.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_spell_icons.py")],
            "cwd": str(repo),
            "group": "spells",
        },
        {
            "key": "gen_spell_data",
            "label": "gen_spell_data.py --check",
            "cmd": [sys.executable, "-I", str(repo / "client" / "tools" / "gen_spell_data.py"), "--check"],
            "cwd": str(repo),
            "group": "spells",
        },
        {
            "key": "spell_inputs_test",
            "label": "spell_inputs_test.lua (luajit)",
            "cmd": [luajit, "tests/spell_inputs_test.lua"] if luajit else None,
            "skip_reason": "luajit não encontrado no ambiente",
            "cwd": str(repo / "server"),
            "group": "spells",
        },
        {
            "key": "class_dps_model",
            "label": "class_dps_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "class_dps_model.py"), "--check"],
            "cwd": str(repo),
            "group": "spells",
        },
        {
            "key": "survival_model",
            "label": "survival_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "survival_model.py"), "--check"],
            "cwd": str(repo),
            "group": "spells",
        },
        {
            "key": "pvp_model",
            "label": "pvp_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "pvp_model.py"), "--check"],
            "cwd": str(repo),
            "group": "spells",
        },
        # Phase 3: Cinders systems models (allowlisted single checks)
        {
            "key": "greater_rift_model",
            "label": "greater_rift_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "greater_rift_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        {
            "key": "descent_model",
            "label": "descent_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "descent_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        {
            "key": "tower_model",
            "label": "tower_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "tower_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        {
            "key": "pinnacle_model",
            "label": "pinnacle_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "pinnacle_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        {
            "key": "realm_war_model",
            "label": "realm_war_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "realm_war_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        {
            "key": "rarityforge_model",
            "label": "rarityforge_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "rarityforge_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        {
            "key": "soulalbum_model",
            "label": "soulalbum_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "soulalbum_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        {
            "key": "trophies_model",
            "label": "trophies_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "trophies_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        {
            "key": "tree_jewels_model",
            "label": "tree_jewels_model.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "tree_jewels_model.py"), "--check"],
            "cwd": str(repo),
            "group": "systems",
        },
        # Phase 4: NPCs, quests, texts, IDs & calendar
        {
            "key": "check_quest_npcs",
            "label": "check_quest_npcs.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_quest_npcs.py")],
            "cwd": str(repo),
            "group": "npcs",
        },
        {
            "key": "check_pt_terms",
            "label": "check_pt_terms.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_pt_terms.py")],
            "cwd": str(repo),
            "group": "texts",
        },
        {
            "key": "check_locales",
            "label": "check_locales.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_locales.py")],
            "cwd": str(repo),
            "group": "texts",
        },
        {
            "key": "gen_calendar_data",
            "label": "gen_calendar_data.py --check",
            "cmd": [sys.executable, "-I", str(repo / "website" / "tools" / "gen_calendar_data.py"), "--check"],
            "cwd": str(repo),
            "group": "ids",
        },
        # Phase 5: Map generator & style library
        {
            "key": "area_style_learn_test",
            "label": "area_style_learn_test.py",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "area_style_learn_test.py")],
            "cwd": str(repo),
            "group": "map",
        },
        {
            "key": "audit_plan_look",
            "label": "audit_plan_look.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "audit_plan_look.py"), "--check"],
            "cwd": str(repo),
            "group": "map",
        },
        {
            "key": "audit_map_plans",
            "label": "audit_map_plans.py --check",
            "cmd": [sys.executable, "-I", str(repo / "server" / "tools" / "audit_map_plans.py"), "--check"],
            "cwd": str(repo),
            "group": "map",
        },
        # Phase 6: Sprite Studio & quality gate
        {
            "key": "sprite_gate_test",
            "label": "sprite_gate_test.py",
            "cmd": [sys.executable, "-I", str(repo / "client" / "tools" / "sprites" / "sprite_gate_test.py")],
            "cwd": str(repo),
            "group": "sprites",
        },
        {
            "key": "craft_check_test",
            "label": "craft_check_test.py",
            "cmd": [sys.executable, "-I", str(repo / "client" / "tools" / "sprites" / "craft_check_test.py")],
            "cwd": str(repo),
            "group": "sprites",
        },
        {
            "key": "gemini_redraw_test",
            "label": "gemini_redraw_test.py",
            "cmd": [sys.executable, "-I", str(repo / "client" / "tools" / "sprites" / "gemini_redraw_test.py")],
            "cwd": str(repo),
            "group": "sprites",
        },
        # Phase 7: Credits & client/site checks
        {
            "key": "check_credits",
            "label": "check_credits.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_credits.py")],
            "cwd": str(repo),
            "group": "credits",
        },
        {
            "key": "gen_credits_check",
            "label": "gen_credits.py --check",
            "cmd": [sys.executable, "-I", str(repo / "client" / "tools" / "gen_credits.py"), "--check"],
            "cwd": str(repo),
            "group": "credits",
        },
        {
            "key": "check_modules",
            "label": "check_modules.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_modules.py")],
            "cwd": str(repo),
            "group": "client_site",
        },
        {
            "key": "check_topbar_widgets",
            "label": "check_topbar_widgets.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_topbar_widgets.py")],
            "cwd": str(repo),
            "group": "client_site",
        },
        {
            "key": "check_window_close",
            "label": "check_window_close.py",
            "cmd": [sys.executable, "-I", str(repo / "tools" / "ci" / "check_window_close.py")],
            "cwd": str(repo),
            "group": "client_site",
        },
    ]
    if target == "items":
        specs = [s for s in specs if s.get("group") == "items" or s["key"] in ("check_content", "check_names")]
    elif target == "spells":
        specs = [s for s in specs if s.get("group") == "spells"]
    elif target == "vocations":
        specs = [s for s in specs if s["key"] in ("class_dps_model", "survival_model", "pvp_model") or s.get("group") == "systems"]
    elif target == "npcs":
        specs = [s for s in specs if s["key"] in ("check_quest_npcs", "check_npc_prices", "check_content")]
    elif target == "texts":
        specs = [s for s in specs if s.get("group") == "texts"]
    elif target == "ids":
        specs = [s for s in specs if s["key"] in ("gen_calendar_data", "check_names")]
    elif target == "map":
        specs = [s for s in specs if s.get("group") == "map"]
    elif target == "sprites":
        specs = [s for s in specs if s.get("group") == "sprites" or s["key"] == "check_names"]
    elif target == "study":
        specs = [s for s in specs if s["key"] in ("check_names", "check_pt_terms", "area_style_learn_test")]
    elif target == "credits":
        specs = [s for s in specs if s.get("group") == "credits" or s["key"] == "check_names"]
    elif target == "client_site":
        specs = [s for s in specs if s.get("group") == "client_site" or s["key"] == "check_locales"]
    elif target and target != "all":
        specs = [s for s in specs if s["key"] == target]
    return specs


def start_checks_job(jobs: JobManager, cfg: ForgeConfig, target: str = "all") -> Dict[str, Any]:
    specs = build_check_specs(cfg, target=target)
    if not specs:
        raise ValueError(f"Unknown check target: {target!r}")
    if target == "items":
        label = "Checagens de itens e preços"
    elif target == "spells":
        label = "Checagens de magias e equilíbrio"
    elif target == "vocations":
        label = "Modelos de vocações e sistemas"
    elif target == "npcs":
        label = "Checagens de NPCs e missões"
    elif target == "texts":
        label = "Checagens de textos e traduções"
    elif target == "ids":
        label = "Checagens de calendário e nomes"
    elif target == "map":
        label = "Checagens de planos e visual de mapa"
    elif target == "sprites":
        label = "Checagens de sprites e gate oficial"
    elif target == "study":
        label = "Checagens da Central de Estudo"
    elif target == "credits":
        label = "Checagens de créditos e fontes"
    elif target == "client_site":
        label = "Checagens de módulos e interface do cliente"
    elif target != "all":
        label = f"Checagens ({target})"
    else:
        label = "Checagens de monstros, itens e conteúdo"

    def _run(rec: JobRecord) -> None:
        total = len(specs)
        any_fail = False
        lines: List[str] = []
        for idx, spec in enumerate(specs, 1):
            if rec.cancel_requested:
                rec.status = "canceled"
                return
            cmd = spec["cmd"]
            if cmd is None:
                step = {
                    "key": spec["key"],
                    "label": spec["label"],
                    "command": "",
                    "status": "skipped",
                    "exit_code": None,
                    "output": spec.get("skip_reason", "skipped"),
                }
            else:
                rc, out = jobs.run_command(rec, cmd, cwd=spec["cwd"])
                status = "canceled" if rec.cancel_requested else ("passed" if rc == 0 else "failed")
                if status == "failed":
                    any_fail = True
                step = {
                    "key": spec["key"],
                    "label": spec["label"],
                    "command": " ".join(cmd),
                    "status": status,
                    "exit_code": rc,
                    "output": out[-8000:] if len(out) > 8000 else out,
                }
            rec.steps.append(step)
            rec.progress = int(idx * 100 / total)
            lines.append(f"[{step['status'].upper()}] {step['label']}")
            if step["output"]:
                lines.append(step["output"][:1200])
            rec.output = "\n".join(lines)
        if rec.cancel_requested:
            rec.status = "canceled"
        elif any_fail:
            rec.status = "failed"
        else:
            rec.status = "passed"

    return jobs.start(kind="checks", label=label, runner=_run, assignee="forge-ci")


def git_status(repo_dir: Path) -> Dict[str, Any]:
    res = subprocess.run(
        ["git", "status", "--porcelain=v1"],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        return {"ok": False, "dirty": False, "files": [], "error": res.stderr.strip() or res.stdout.strip()}
    files: List[Dict[str, str]] = []
    for line in res.stdout.splitlines():
        if len(line) < 4:
            continue
        code = line[:2].strip()
        path = line[3:].strip()
        files.append({"status": code, "path": path})
    br = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return {
        "ok": True,
        "branch": br.stdout.strip(),
        "dirty": bool(files),
        "files": files,
    }


def git_commit_with_checks(
    cfg: ForgeConfig,
    message: str,
    files: Optional[List[str]] = None,
) -> Dict[str, Any]:
    msg = (message or "").strip()
    if not msg:
        return {"ok": False, "error": "Commit message is required.", "checks": []}
    repo = cfg.resolved_repo_dir()
    st = git_status(repo)
    if not st.get("ok"):
        return {"ok": False, "error": st.get("error", "git status failed"), "checks": []}
    available = {f["path"] for f in st["files"]}
    target_files = list(files) if files else sorted(available)
    target_files = [f for f in target_files if f in available]
    if not target_files:
        return {"ok": False, "error": "No modified files selected to commit.", "checks": []}

    checks_out: List[Dict[str, Any]] = []
    for spec in build_check_specs(cfg, target="all"):
        if spec["key"] not in ("tune_monsters", "check_content"):
            continue
        res = subprocess.run(
            spec["cmd"],
            cwd=spec["cwd"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
        )
        checks_out.append({
            "key": spec["key"],
            "label": spec["label"],
            "status": "passed" if res.returncode == 0 else "failed",
            "exit_code": res.returncode,
            "output": ((res.stdout or "") + (res.stderr or "")).strip()[-6000:],
        })
        if res.returncode != 0:
            return {
                "ok": False,
                "error": f"Check failed: {spec['label']}",
                "checks": checks_out,
            }

    add = subprocess.run(
        ["git", "add", "--"] + target_files,
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if add.returncode != 0:
        return {"ok": False, "error": add.stderr.strip() or add.stdout.strip(), "checks": checks_out}
    commit = subprocess.run(
        ["git", "commit", "-m", msg],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if commit.returncode != 0:
        return {"ok": False, "error": commit.stderr.strip() or commit.stdout.strip(), "checks": checks_out}
    rev = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return {
        "ok": True,
        "commit": rev.stdout.strip(),
        "files": target_files,
        "output": commit.stdout.strip(),
        "checks": checks_out,
    }
