"""Read-only operations, credits, client/site, configs Lua, and admin reference store (Phase 7).

All executable jobs are strictly allowlisted in WHITELISTED_OPS_JOBS; HTTP callers
never supply shell strings or filesystem paths.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .config import ForgeConfig
from .jobs import JobManager, JobRecord

_BEGIN_MARK = "<!-- credits:begin -->"
_END_MARK = "<!-- credits:end -->"
_HEADING_RE = re.compile(r"^##\s+(.+?)\s*\{pt-BR:\s*(.+?)\s*\}\s*$")
_ENTRY_RE = re.compile(r"^-\s+\*\*(.+?)\*\*\s*$")
_FIELD_RE = re.compile(r"^\s+-\s+([A-Za-z ]+):\s*(.+?)\s*$")
_TR_CALL_RE = re.compile(r'\btr\(\s*(?:"([^"]+)"|\'([^\']+)\')')
_PT_KEY_RE = re.compile(r'^\s*\["([^"]+)"\]\s*=', re.M)
_LUA_SCALAR_RE = re.compile(r"^\s*(?:M\.)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^,\n{}]+?)(?:\s*--.*)?$")
_ADMIN_BULLET_RE = re.compile(r"^-\s+\*\*([^*]+)\*\*\s*\((.+)$")
_CTL_CMD_RE = re.compile(r"`((?:chaos-ctl\.sh\s+|sudo\s+[^`]*chaos-ctl\.sh\s+)[a-z0-9_-][^`]*)`")


def _plain(text: str) -> str:
    return re.sub(r"\*\*|`", "", text).strip()


def parse_credits_md(text: str) -> List[Dict[str, Any]]:
    if text.count(_BEGIN_MARK) != 1 or text.count(_END_MARK) != 1:
        return []
    body = text[text.index(_BEGIN_MARK) + len(_BEGIN_MARK) : text.index(_END_MARK)]
    sections: List[Dict[str, Any]] = []
    sec: Optional[Dict[str, Any]] = None
    entry: Optional[Dict[str, Any]] = None
    for raw in body.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("#"):
            m = _HEADING_RE.match(line)
            if m:
                sec = {"title": _plain(m.group(1)), "pt": _plain(m.group(2)), "entries": []}
                sections.append(sec)
                entry = None
            continue
        if sec is None:
            continue
        em = _ENTRY_RE.match(line)
        if em:
            entry = {"name": _plain(em.group(1)), "author": "", "licence": "", "credit": "", "use": "", "source": "", "soon": ""}
            sec["entries"].append(entry)
            continue
        fm = _FIELD_RE.match(line)
        if fm and entry is not None:
            k = fm.group(1).strip().lower()
            mapped = {"author": "author", "licence": "licence", "credit": "credit", "used for": "use", "source": "source", "soon": "soon"}.get(k)
            if mapped:
                entry[mapped] = _plain(fm.group(2))
    return sections


def _build_whitelisted_jobs(repo: Path) -> Dict[str, Dict[str, Any]]:
    py = sys.executable
    return {
        # Credits
        "credits_check": {
            "group": "credits",
            "label": "check_credits.py",
            "cmd": [py, "-I", str(repo / "tools" / "ci" / "check_credits.py")],
            "desc": "Confere se todos os pacotes usados constam em docs/CREDITS.md.",
            "safe_mode": "check",
        },
        "gen_credits_check": {
            "group": "credits",
            "label": "gen_credits.py --check",
            "cmd": [py, "-I", str(repo / "client" / "tools" / "gen_credits.py"), "--check"],
            "desc": "Confere se credits_data.lua e credits_data.json estão em dia.",
            "safe_mode": "check",
        },
        "gen_credits_run": {
            "group": "credits",
            "label": "gen_credits.py",
            "cmd": [py, "-I", str(repo / "client" / "tools" / "gen_credits.py")],
            "desc": "Regenera credits_data.lua (cliente) e credits_data.json (site).",
            "safe_mode": "generate",
        },
        # Audio
        "gen_sound_levels_check": {
            "group": "audio",
            "label": "gen_sound_levels.py --check",
            "cmd": [py, "-I", str(repo / "client" / "tools" / "gen_sound_levels.py"), "--check"],
            "desc": "Valida a tabela de volumes soundlevels.lua (146 entradas).",
            "safe_mode": "check",
        },
        "gen_footstep_sfx_test": {
            "group": "audio",
            "label": "gen_footstep_sfx_test.py",
            "cmd": [py, "-I", str(repo / "client" / "tools" / "gen_footstep_sfx_test.py")],
            "desc": "Testa o gerador procedural de passos.",
            "safe_mode": "test",
        },
        "gen_monster_sfx_test": {
            "group": "audio",
            "label": "gen_monster_sfx_test.py",
            "cmd": [py, "-I", str(repo / "client" / "tools" / "gen_monster_sfx_test.py")],
            "desc": "Testa o gerador procedural de sons de monstros.",
            "safe_mode": "test",
        },
        "gen_world_sfx_test": {
            "group": "audio",
            "label": "gen_world_sfx_test.py",
            "cmd": [py, "-I", str(repo / "client" / "tools" / "gen_world_sfx_test.py")],
            "desc": "Testa o gerador procedural de sons do mundo.",
            "safe_mode": "test",
        },
        # QA checks
        "check_modules": {
            "group": "qa",
            "label": "check_modules.py",
            "cmd": [py, "-I", str(repo / "tools" / "ci" / "check_modules.py")],
            "desc": "Audita todos os módulos em client/overlay/modules/.",
            "safe_mode": "check",
        },
        "check_locales": {
            "group": "qa",
            "label": "check_locales.py",
            "cmd": [py, "-I", str(repo / "tools" / "ci" / "check_locales.py")],
            "desc": "Confere todas as chaves tr() contra pt_br.lua.",
            "safe_mode": "check",
        },
        "check_topbar_widgets": {
            "group": "qa",
            "label": "check_topbar_widgets.py",
            "cmd": [py, "-I", str(repo / "tools" / "ci" / "check_topbar_widgets.py")],
            "desc": "Valida widgets da barra superior do cliente.",
            "safe_mode": "check",
        },
        "check_window_close": {
            "group": "qa",
            "label": "check_window_close.py",
            "cmd": [py, "-I", str(repo / "tools" / "ci" / "check_window_close.py")],
            "desc": "Garante que janelas fecham corretamente com Esc e X.",
            "safe_mode": "check",
        },
        "check_names": {
            "group": "qa",
            "label": "check_names.py",
            "cmd": [py, "-I", str(repo / "tools" / "ci" / "check_names.py")],
            "desc": "Bloqueia nomes externos proibidos no repositório.",
            "safe_mode": "check",
        },
        "check_content": {
            "group": "qa",
            "label": "check_content.py",
            "cmd": [py, "-I", str(repo / "tools" / "ci" / "check_content.py")],
            "desc": "Audita consistência de monstros, itens e tabelas.",
            "safe_mode": "check",
        },
        "check_pt_terms": {
            "group": "qa",
            "label": "check_pt_terms.py",
            "cmd": [py, "-I", str(repo / "tools" / "ci" / "check_pt_terms.py")],
            "desc": "Valida glossário e termos pt-BR.",
            "safe_mode": "check",
        },
        # Packaging (read-only / selftest / dry-run only)
        "encrypt_pair_selftest": {
            "group": "packaging",
            "label": "encrypt_pair.py selftest",
            "cmd": [py, "-I", str(repo / "client" / "tools" / "encrypt_pair.py"), "selftest"],
            "desc": "Teste ida e volta em memória com chave descartável (não grava nada).",
            "safe_mode": "dry-run",
        },
    }


AUDIO_SCRIPTS = [
    ("gen_music.py", "Músicas regionais sintetizadas (sem samples)"),
    ("gen_ambience.py", "Ambientes por bioma e clima"),
    ("gen_sfx.py", "Efeitos sonoros de combate e UI"),
    ("gen_monster_sfx.py", "Sons procedurais de monstros"),
    ("gen_footstep_sfx.py", "Passos por tipo de piso"),
    ("gen_world_sfx.py", "Sons ambientais do mundo"),
    ("gen_sound_levels.py", "Tabela soundlevels.lua (146 entradas)"),
]

QA_TOOLS_CATALOG = [
    ("tools/ci/ui_tour.sh", "Tour visual automatizado das janelas do cliente", "bash tools/ci/ui_tour.sh"),
    ("tools/ci/boss_video.sh", "Gravação MP4 de combate contra chefe", "bash tools/ci/boss_video.sh"),
    ("tools/ci/spells_video.sh", "Gravação MP4 de magias por classe", "bash tools/ci/spells_video.sh"),
    ("tools/ci/loot_video.sh", "Gravação MP4 de loot e feixes no chão", "bash tools/ci/loot_video.sh"),
    ("tools/ci/dock_video.sh", "Gravação MP4 da barra e painéis", "bash tools/ci/dock_video.sh"),
    ("server/tools/game_health.py", "Painel de saúde do jogo (só leitura)", "python3 -I server/tools/game_health.py --pt"),
]

PACKAGING_TOOLS = [
    ("client/tools/pack_client.py", "Empacota a árvore do cliente em chaos.pack (AES-256-GCM)", "python3 -I client/tools/pack_client.py verify OUT.pack GAME_DIR"),
    ("client/tools/encrypt_pair.py", "Cifra Tibia.dat / Tibia.spr com chave do servidor (O827)", "python3 -I client/tools/encrypt_pair.py info Tibia.dat"),
    ("client/tools/make_update_manifest.py", "Gera e assina manifest.json do atualizador (Ed25519)", "python3 -I client/tools/make_update_manifest.py build CLIENT_DIR --out OUT --dry-run"),
    ("client/tools/slim_client.py", "Remove arquivos não usados e checa referências estáticas", "python3 -I client/tools/slim_client.py check GAME_DIR"),
]


class OpsStore:
    def __init__(self, cfg: ForgeConfig) -> None:
        self.cfg = cfg
        self.repo = cfg.resolved_repo_dir()
        self.jobs_catalog = _build_whitelisted_jobs(self.repo)
        self.known_configs: Dict[str, Path] = {}
        self.client_modules: List[Dict[str, Any]] = []
        self.website_plugins: List[Dict[str, Any]] = []
        self.admin_actions: List[Dict[str, Any]] = []
        self.credits_sections: List[Dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        # 1. Credits
        cr_path = self.repo / "docs" / "CREDITS.md"
        if cr_path.is_file():
            self.credits_sections = parse_credits_md(cr_path.read_text(encoding="utf-8", errors="ignore"))
        else:
            self.credits_sections = []

        # 2. Configs Lua allowlist
        self.known_configs = {}
        chaos_dir = self.repo / "server" / "data" / "scripts" / "chaos"
        if chaos_dir.is_dir():
            for fp in sorted(chaos_dir.glob("*_config.lua")):
                self.known_configs[fp.name] = fp.resolve()

        # 3. Client modules & pt-BR coverage
        pt_keys: Set[str] = set()
        pt_path = self.repo / "client" / "overlay" / "modules" / "client_chaos_locale" / "pt_br.lua"
        if pt_path.is_file():
            pt_keys = set(_PT_KEY_RE.findall(pt_path.read_text(encoding="utf-8", errors="ignore")))

        self.client_modules = []
        mod_root = self.repo / "client" / "overlay" / "modules"
        if mod_root.is_dir():
            for mod_dir in sorted(p for p in mod_root.iterdir() if p.is_dir()):
                lua_files = list(mod_dir.glob("*.lua"))
                otui_files = list(mod_dir.glob("*.otui"))
                otmod_files = list(mod_dir.glob("*.otmod"))
                tr_keys: Set[str] = set()
                for lf in lua_files + otui_files:
                    txt = lf.read_text(encoding="utf-8", errors="ignore")
                    for m in _TR_CALL_RE.finditer(txt):
                        tr_keys.add(m.group(1) or m.group(2))
                missing = sorted(k for k in tr_keys if k not in pt_keys)
                self.client_modules.append({
                    "name": mod_dir.name,
                    "otmod": len(otmod_files),
                    "lua": len(lua_files),
                    "otui": len(otui_files),
                    "tr_keys": len(tr_keys),
                    "missing_pt": len(missing),
                    "missing_sample": missing[:5],
                })

        # 4. Website plugins
        self.website_plugins = []
        web_root = self.repo / "website" / "overlay" / "plugins" / "chaos"
        if web_root.is_dir():
            for entry in sorted(web_root.iterdir()):
                if entry.name.startswith("."):
                    continue
                if entry.is_dir():
                    files = list(entry.rglob("*"))
                    php_files = [f for f in files if f.suffix == ".php"]
                    test_files = [f for f in php_files if "test" in f.name.lower()]
                    self.website_plugins.append({
                        "name": entry.name,
                        "kind": "dir",
                        "files": len([f for f in files if f.is_file()]),
                        "php": len(php_files),
                        "tests": len(test_files),
                    })
                elif entry.is_file():
                    self.website_plugins.append({
                        "name": entry.name,
                        "kind": "file",
                        "files": 1,
                        "php": 1 if entry.suffix == ".php" else 0,
                        "tests": 1 if "test" in entry.name.lower() else 0,
                    })

        # 5. Admin reference (App Admin path FIRST, chaos-ctl.sh SECOND)
        self.admin_actions = []
        adm_path = self.repo / "docs" / "ADMIN_APP.md"
        if adm_path.is_file():
            for raw in adm_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                m = _ADMIN_BULLET_RE.match(raw.strip())
                if not m:
                    continue
                title = m.group(1).strip()
                tail = m.group(2)
                depth, cut = 1, len(tail)
                for ci, ch in enumerate(tail):
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            cut = ci
                            break
                paren = tail[:cut].strip()
                rest = tail[cut + 1 :].strip()
                combined = paren + " " + rest
                ctl_match = _CTL_CMD_RE.search(combined)
                ctl_cmd = ctl_match.group(1).strip() if ctl_match else ""
                if not ctl_cmd:
                    bt = re.search(r"`([a-z][a-z0-9_-]*(?:\s+[^`]+)?)`", paren)
                    if bt:
                        ctl_cmd = f"chaos-ctl.sh {bt.group(1).strip()}"
                parts = [p.strip() for p in paren.split(";") if p.strip()]
                app_path = ""
                for p in parts:
                    if any(k in p for k in ("Painel", "Comandos", "Logs", "Config", "aba ", "cartão ", "botão ")):
                        app_path = re.sub(r"`[^`]*`,?\s*", "", p).strip(" ,")
                        break
                if not app_path:
                    # Try pulling path from rest text when paren only had the CLI command.
                    rm = re.search(r"((?:aba\s+)?(?:Painel|Comandos|Logs|Config)\s*>\s*[^.;\n]+)", rest)
                    if rm:
                        app_path = rm.group(1).strip(" ,.`")
                if not app_path and not ctl_cmd:
                    continue
                if not app_path:
                    app_path = "Consulte docs/ADMIN_APP.md"
                self.admin_actions.append({
                    "title": title,
                    "app_path": app_path,
                    "terminal_cmd": ctl_cmd or "—",
                })

    def credits_overview(self) -> Dict[str, Any]:
        lua_out = self.repo / "client" / "overlay" / "modules" / "client_chaos_credits" / "credits_data.lua"
        json_out = self.repo / "website" / "overlay" / "plugins" / "chaos" / "credits" / "credits_data.json"
        total_entries = sum(len(s["entries"]) for s in self.credits_sections)
        return {
            "sections": self.credits_sections,
            "sections_count": len(self.credits_sections),
            "entries_count": total_entries,
            "generated_files": [
                {"path": "client/overlay/modules/client_chaos_credits/credits_data.lua", "exists": lua_out.is_file()},
                {"path": "website/overlay/plugins/chaos/credits/credits_data.json", "exists": json_out.is_file()},
            ],
            "jobs": [
                {"key": k, "label": v["label"], "desc": v["desc"], "safe_mode": v["safe_mode"]}
                for k, v in self.jobs_catalog.items()
                if v["group"] == "credits"
            ],
        }

    def overview(self, config_query: str = "") -> Dict[str, Any]:
        cq = (config_query or "").strip().lower()
        configs_list: List[Dict[str, Any]] = []
        for name, fp in self.known_configs.items():
            if cq and cq not in name.lower():
                continue
            try:
                txt = fp.read_text(encoding="utf-8", errors="ignore")
                lines = txt.splitlines()
                scalars = sum(1 for ln in lines if _LUA_SCALAR_RE.match(ln))
            except OSError:
                lines, scalars = [], 0
            stem = name.replace("_config.lua", "")
            model_hint = ""
            cand = self.repo / "server" / "tools" / f"{stem}_model.py"
            if cand.is_file():
                model_hint = f"server/tools/{stem}_model.py"
            configs_list.append({
                "name": name,
                "rel_path": f"server/data/scripts/chaos/{name}",
                "lines": len(lines),
                "scalars": scalars,
                "model_hint": model_hint,
            })

        missing_mods = sum(1 for m in self.client_modules if m["missing_pt"] > 0)
        total_tr = sum(m["tr_keys"] for m in self.client_modules)
        return {
            "credits": self.credits_overview(),
            "jobs": {
                grp: [
                    {"key": k, "label": v["label"], "desc": v["desc"], "safe_mode": v["safe_mode"]}
                    for k, v in self.jobs_catalog.items()
                    if v["group"] == grp
                ]
                for grp in ("credits", "audio", "qa", "packaging")
            },
            "audio_scripts": [{"name": n, "desc": d, "exists": (self.repo / "client" / "tools" / n).is_file()} for n, d in AUDIO_SCRIPTS],
            "qa_catalog": [{"path": p, "desc": d, "cmd": c, "exists": (self.repo / p).is_file()} for p, d, c in QA_TOOLS_CATALOG],
            "packaging_tools": [{"path": p, "desc": d, "cmd": c, "exists": (self.repo / p).is_file()} for p, d, c in PACKAGING_TOOLS],
            "client_modules": self.client_modules,
            "client_summary": {
                "modules": len(self.client_modules),
                "missing_modules": missing_mods,
                "tr_keys": total_tr,
            },
            "website_plugins": self.website_plugins,
            "configs": configs_list,
            "configs_total": len(self.known_configs),
            "admin_actions": self.admin_actions,
        }

    def config_detail(self, name: str) -> Dict[str, Any]:
        fp = self.known_configs.get(name)
        if fp is None:
            raise KeyError(f"Unknown config file: {name}")
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        lines = txt.splitlines()
        scalars: List[Dict[str, str]] = []
        for idx, ln in enumerate(lines, 1):
            m = _LUA_SCALAR_RE.match(ln)
            if m:
                scalars.append({"line": str(idx), "key": m.group(1), "value": m.group(2).strip()})
                if len(scalars) >= 80:
                    break
        return {
            "name": name,
            "rel_path": f"server/data/scripts/chaos/{name}",
            "lines": len(lines),
            "scalars": scalars,
            "preview": "\n".join(lines[:160]),
        }

    def start_job(self, jobs: JobManager, job_key: str) -> Dict[str, Any]:
        spec = self.jobs_catalog.get(job_key)
        if spec is None:
            raise ValueError(f"Job não permitido: {job_key!r}")

        def _run(rec: JobRecord) -> None:
            rc, out = jobs.run_command(rec, spec["cmd"], cwd=str(self.repo))
            rec.progress = 100
            rec.output = out[-12000:] if len(out) > 12000 else out
            rec.steps.append({
                "key": job_key,
                "label": spec["label"],
                "command": " ".join(spec["cmd"]),
                "status": "canceled" if rec.cancel_requested else ("passed" if rc == 0 else "failed"),
                "exit_code": rc,
                "output": rec.output,
            })
            if rec.cancel_requested:
                rec.status = "canceled"
            else:
                rec.status = "passed" if rc == 0 else "failed"

        return jobs.start(kind=f"ops:{spec['group']}", label=spec["label"], runner=_run, assignee="forge-ops")
