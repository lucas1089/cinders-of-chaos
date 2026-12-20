"""Local configuration for Cinders Forge (tools/forge/forge.json, ignored by git).

Stores no secrets, tokens, or passwords. All writes under repo_dir are
restricted to server/data/monster/ (or the explicit Forge backups dir).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Optional

FORGE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = FORGE_DIR / "forge.json"
VALID_LANGS = ("pt-BR", "en")


def default_repo_dir() -> Path:
    return FORGE_DIR.parent.parent


@dataclass
class ForgeConfig:
    repo_dir: str = ""
    base_dir: str = ""
    pair_dir: str = ""
    lang: str = "pt-BR"
    port: int = 8765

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

    def to_public_dict(self) -> Dict[str, Any]:
        base = self.resolved_base_dir()
        pair = self.resolved_pair_dir()
        dat_ok = False
        if pair is not None:
            dat_ok = (pair / "Tibia.dat").is_file() and (pair / "Tibia.spr").is_file()
        return {
            "repo_dir": str(self.resolved_repo_dir()),
            "repo_dir_raw": self.repo_dir,
            "base_dir": self.base_dir,
            "base_dir_exists": base is not None,
            "pair_dir": self.pair_dir,
            "pair_dir_exists": pair is not None,
            "pair_ready": dat_ok,
            "lang": self.lang if self.lang in VALID_LANGS else "pt-BR",
            "port": int(self.port) if self.port else 8765,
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
        lang=lang,
        port=port,
    )


def validate_config_update(payload: Dict[str, Any], current: ForgeConfig) -> ForgeConfig:
    repo_dir = str(payload.get("repo_dir", current.repo_dir) or "").strip()
    if repo_dir:
        rp = Path(repo_dir).expanduser().resolve()
        if not (rp / "server" / "data" / "monster").is_dir():
            raise ValueError(f"repo_dir does not contain server/data/monster: {rp}")
    base_dir = str(payload.get("base_dir", current.base_dir) or "").strip()
    if base_dir:
        bp = Path(base_dir).expanduser().resolve()
        if not bp.is_dir():
            raise ValueError(f"base_dir is not a directory: {bp}")
    pair_dir = str(payload.get("pair_dir", current.pair_dir) or "").strip()
    if pair_dir:
        pp = Path(pair_dir).expanduser().resolve()
        if not pp.is_dir():
            raise ValueError(f"pair_dir is not a directory: {pp}")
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
        repo_dir=repo_dir,
        base_dir=base_dir,
        pair_dir=pair_dir,
        lang=lang,
        port=port,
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
    resolved_root = root.resolve()
    resolved_path = path.resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(f"Path {resolved_path} escapes allowed root {resolved_root}") from exc
    return resolved_path
