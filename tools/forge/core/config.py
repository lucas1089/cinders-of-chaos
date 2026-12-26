"""Local configuration for Cinders Forge (tools/forge/forge.json, ignored by git).

Stores no secrets, tokens, or passwords. All writes under repo_dir are
restricted to server/data/monster/ (or the explicit Forge backups dir).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional

FORGE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = FORGE_DIR / "forge.json"
VALID_LANGS = ("pt-BR", "en")
VALID_MAP_STYLE_CATEGORIES = ("hunts", "cidades", "casas", "quests", "cavernas", "navios")
VALID_IMPORT_BUCKETS = ("maps", "sprites", "art_ui", "audio")
IMPORT_ALLOWED_EXTS: Dict[str, tuple[str, ...]] = {
    "maps": (".otbm", ".png", ".webp"),
    "sprites": (".png", ".webp", ".obd", ".dat", ".spr", ".otb"),
    "art_ui": (".png", ".webp", ".otui"),
    "audio": (".ogg", ".wav", ".mp3"),
}
IMPORT_MAX_BYTES: Dict[str, int] = {
    ".otbm": 64 * 1024 * 1024,
    ".dat": 64 * 1024 * 1024,
    ".spr": 64 * 1024 * 1024,
    ".otb": 32 * 1024 * 1024,
    ".obd": 16 * 1024 * 1024,
    ".png": 16 * 1024 * 1024,
    ".webp": 16 * 1024 * 1024,
    ".otui": 4 * 1024 * 1024,
    ".ogg": 24 * 1024 * 1024,
    ".wav": 32 * 1024 * 1024,
    ".mp3": 24 * 1024 * 1024,
}


def default_repo_dir() -> Path:
    return FORGE_DIR.parent.parent


def _clean_dir_entries(raw: Any, allowed_cats: Optional[tuple[str, ...]] = None) -> List[Dict[str, str]]:
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, str]] = []
    for entry in raw:
        if isinstance(entry, str):
            p = entry.strip()
            cat = allowed_cats[0] if allowed_cats else "geral"
        elif isinstance(entry, dict):
            p = str(entry.get("path") or "").strip()
            cat = str(entry.get("category") or (allowed_cats[0] if allowed_cats else "geral")).strip().lower()
        else:
            continue
        if not p:
            continue
        if allowed_cats and cat not in allowed_cats:
            cat = allowed_cats[0]
        out.append({"path": p, "category": cat})
    return out


@dataclass
class ForgeConfig:
    repo_dir: str = ""
    base_dir: str = ""
    pair_dir: str = ""
    game_dir: str = ""
    lang: str = "pt-BR"
    port: int = 8765
    auto_update: bool = True
    map_style_dirs: List[Dict[str, str]] = field(default_factory=list)
    study_dirs: List[Dict[str, str]] = field(default_factory=list)

    def resolved_repo_dir(self) -> Path:
        raw = (self.repo_dir or "").strip()
        if raw:
            return Path(raw).expanduser().resolve()
        return default_repo_dir().resolve()

    def resolved_base_dir(self) -> Optional[Path]:
        raw = (self.base_dir or "").strip()
        if not raw:
            return None
        p = Path(raw).expanduser().resolve()
        return p if p.exists() else None

    def resolved_pair_dir(self) -> Optional[Path]:
        raw = (self.pair_dir or "").strip()
        if not raw:
            return None
        p = Path(raw).expanduser().resolve()
        return p if p.exists() else None

    def monster_root(self) -> Path:
        return (self.resolved_repo_dir() / "server" / "data" / "monster").resolve()

    def backups_dir(self) -> Path:
        return (FORGE_DIR / "backups").resolve()

    def out_dir(self) -> Path:
        return (FORGE_DIR / "out").resolve()

    def data_dir(self) -> Path:
        return (FORGE_DIR / "data").resolve()

    def imports_dir(self) -> Path:
        return (FORGE_DIR / "data" / "imports").resolve()

    def to_public_dict(self) -> Dict[str, Any]:
        base = self.resolved_base_dir()
        pair = self.resolved_pair_dir()
        dat_ok = False
        if pair is not None:
            dat_ok = (pair / "Tibia.dat").is_file() and (pair / "Tibia.spr").is_file()
        style_dirs = [
            {"label": Path(e["path"]).name or e["path"], "category": e.get("category", "hunts")}
            for e in (self.map_style_dirs or [])
        ]
        study_dirs = [
            {"label": Path(e["path"]).name or e["path"], "category": e.get("category", "geral")}
            for e in (self.study_dirs or [])
        ]
        return {
            "repo_dir": str(self.resolved_repo_dir()),
            "repo_dir_raw": self.repo_dir,
            "base_dir": self.base_dir,
            "base_dir_exists": base is not None,
            "pair_dir": self.pair_dir,
            "pair_dir_exists": pair is not None,
            "pair_ready": dat_ok,
            "game_dir": self.game_dir,
            "lang": self.lang if self.lang in VALID_LANGS else "pt-BR",
            "port": int(self.port) if self.port else 8765,
            "auto_update": bool(self.auto_update),
            "map_style_dirs_count": len(style_dirs),
            "map_style_dirs": style_dirs,
            "study_dirs_count": len(study_dirs),
            "study_dirs": study_dirs,
        }


def load_config(path: Optional[Path] = None) -> ForgeConfig:
    cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
    if not cfg_path.is_file():
        return ForgeConfig()
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return ForgeConfig()
    lang = str(data.get("lang") or "pt-BR")
    if lang not in VALID_LANGS:
        lang = "pt-BR"
    try:
        port = int(data.get("port") or 8765)
    except (TypeError, ValueError):
        port = 8765
    port = port if 1 <= port <= 65535 else 8765
    return ForgeConfig(
        repo_dir=str(data.get("repo_dir") or ""),
        base_dir=str(data.get("base_dir") or ""),
        pair_dir=str(data.get("pair_dir") or ""),
        game_dir=str(data.get("game_dir") or ""),
        lang=lang,
        port=port,
        auto_update=data.get("auto_update") is not False,
        map_style_dirs=_clean_dir_entries(data.get("map_style_dirs"), VALID_MAP_STYLE_CATEGORIES),
        study_dirs=_clean_dir_entries(data.get("study_dirs")),
    )


def validate_config_update(payload: Dict[str, Any], current: ForgeConfig) -> ForgeConfig:
    """Only allow safe UI preferences (lang, port, auto_update) to be changed via HTTP.

    Directory roots (repo_dir, base_dir, pair_dir, map_style_dirs, study_dirs)
    stay controlled by the local tools/forge/forge.json file on disk to avoid
    exposing arbitrary filesystem probing through the HTTP endpoint.
    """
    lang = str(payload.get("lang", current.lang) or "pt-BR")
    if lang not in VALID_LANGS:
        raise ValueError(f"Invalid lang: {lang!r} (expected pt-BR or en)")
    try:
        port = int(payload.get("port", current.port))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid port: {exc}") from exc
    if not (1 <= port <= 65535):
        raise ValueError("port must be between 1 and 65535")
    return ForgeConfig(
        repo_dir=current.repo_dir,
        base_dir=current.base_dir,
        pair_dir=current.pair_dir,
        game_dir=current.game_dir,
        lang=lang,
        port=port,
        auto_update=payload.get("auto_update", current.auto_update) is not False,
        map_style_dirs=list(current.map_style_dirs or []),
        study_dirs=list(current.study_dirs or []),
    )


def save_config(cfg: ForgeConfig, path: Optional[Path] = None) -> Path:
    cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cfg_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(asdict(cfg), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, cfg_path)
    return cfg_path


def ensure_under(path: Path, root: Path) -> Path:
    """Resolve both paths and raise ValueError if path escapes root."""
    root_real = os.path.realpath(str(root))
    full_norm = os.path.normpath(os.path.abspath(str(path)))
    if not (full_norm == root_real or full_norm.startswith(root_real + os.sep)):
        raise ValueError(f"Path {full_norm} escapes allowed root {root_real}")
    resolved_path = os.path.realpath(full_norm)
    if not (resolved_path == root_real or resolved_path.startswith(root_real + os.sep)):
        raise ValueError(f"Path {resolved_path} escapes allowed root {root_real}")
    return Path(resolved_path)
