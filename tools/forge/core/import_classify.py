"""Deterministic offline classifier for Cinders Forge auto-import drag-and-drop.

Classifies dropped files into the right study bucket (maps, sprites, art_ui, audio)
and category using extension, filename cues, and lightweight pixel inspection
(Pillow when available, pure-stdlib PNG fallback otherwise).

Strictly local and read-only on bytes; never touches the network or repo files.
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from . import map_png_learn
from .config import IMPORT_ALLOWED_EXTS, VALID_MAP_STYLE_CATEGORIES

ALL_ALLOWED_EXTS: Set[str] = {
    ext for exts in IMPORT_ALLOWED_EXTS.values() for ext in exts
}

MAP_CAT_KEYWORDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("navios", ("navio", "ship", "boat", "barco", "porto", "port", "doca", "dock", "costa", "coast", "harbor", "ilha", "island")),
    ("casas", ("casa", "house", "taverna", "tavern", "inn", "shop", "loja", "quarto", "room", "guildhall")),
    ("cidades", ("cidade", "city", "town", "vila", "village", "plaza", "praca", "ostenvale", "brenmoor", "depot", "mercado", "market")),
    ("cavernas", ("caverna", "cave", "mina", "mine", "crypt", "cripta", "catacomb", "catacumba", "dungeon", "tomb", "tumba", "subterraneo", "underground", "sewer", "esgoto", "hollow", "deep")),
    ("quests", ("quest", "missao", "boss", "arena", "templo", "temple", "altar", "sanctum", "trono", "throne", "catedral", "cathedral", "reliquary")),
    ("hunts", ("hunt", "caca", "forest", "floresta", "swamp", "pantano", "marsh", "desert", "deserto", "ice", "gelo", "snow", "neve", "lava", "volcano", "field", "campo")),
)

SPRITE_NAME_WORDS = (
    "sprite", "sheet", "walk", "walking", "idle", "breathing", "stand", "outfit",
    "monster", "monstro", "creature", "criatura", "boss", "npc", "item", "weapon",
    "arma", "armor", "armadura", "shield", "escudo", "sword", "espada", "helm",
    "oblique", "nb3", "ref1", "ref2", "char", "hero", "frame", "anim", "mount",
    "montaria", "wing", "asa", "aura", "missile", "effect", "fx", "addon", "look",
    "knight", "mage", "archer", "ranger", "lich", "ghoul", "cultist", "undead",
)

MAP_NAME_WORDS = (
    "map", "mapa", "minimap", "minimapa", "hunt", "caca", "cave", "caverna",
    "city", "cidade", "town", "vila", "house", "casa", "quest", "dungeon",
    "cripta", "crypt", "catacomb", "catacumba", "ship", "navio", "porto",
    "biome", "bioma", "floor", "andar", "otbm", "tile", "world", "mundo",
    "terrain", "terreno", "forest", "floresta", "swamp", "pantano", "arena",
    "camp", "acampamento", "ruin", "ruina", "fort", "fortaleza", "castle", "castelo",
)

UI_NAME_WORDS = (
    "ui", "hud", "menu", "tela", "screen", "screenshot", "panel", "painel",
    "janela", "window", "modal", "button", "botao", "banner", "logo", "concept",
    "arte", "art", "mockup", "layout", "wallpaper", "login", "atlas", "forge",
    "card", "cartao", "icon", "icone", "frame_ui", "bar", "barra", "inventory",
    "inventario", "tooltip",
)

MUSIC_NAME_WORDS = ("music", "musica", "theme", "tema", "bgm", "ambient", "ambiente", "loop", "trilha", "ost")


def _stem_tokens(filename: str) -> List[str]:
    base = os.path.basename(str(filename or "").replace("\\", "/"))
    stem = os.path.splitext(base)[0].lower()
    return [t for t in re.split(r"[^a-z0-9]+", stem) if t]


def _has_any(tokens: List[str], stem_lower: str, words: Tuple[str, ...]) -> bool:
    tset = set(tokens)
    for w in words:
        if "_" in w:
            if w in stem_lower:
                return True
        elif w in tset or (len(w) >= 4 and w in stem_lower):
            return True
    return False


def _inspect_image_bytes(ext_l: str, raw: bytes) -> Optional[Dict[str, Any]]:
    """Decode lightweight image cues (dimensions, transparency, #FF00FF, palette size, mean luma)."""
    w = h = 0
    rgba_px: List[Tuple[int, int, int, int]] = []
    try:
        from io import BytesIO
        from PIL import Image  # type: ignore

        with Image.open(BytesIO(raw)) as im:
            rgba = im.convert("RGBA")
            w, h = rgba.size
            sample = rgba
            if max(w, h) > 256:
                ratio = 256.0 / float(max(w, h))
                sample = rgba.resize((max(1, int(w * ratio)), max(1, int(h * ratio))), Image.NEAREST)
            sw, sh = sample.size
            buf = sample.tobytes()
            rgba_px = [(buf[i], buf[i + 1], buf[i + 2], buf[i + 3]) for i in range(0, len(buf), 4)]
    except Exception:
        if ext_l != ".png":
            return None
        try:
            w, h, px = map_png_learn._decode_png_stdlib(raw)
            sw, sh = w, h
            if len(px) > 65536:
                step = max(1, int((len(px) / 65536.0) ** 0.5))
                rgba_px = [(r, g, b, 255) for r, g, b in px[::step]]
            else:
                rgba_px = [(r, g, b, 255) for r, g, b in px]
        except Exception:
            return None

    if w <= 0 or h <= 0 or not rgba_px:
        return None
    total = float(len(rgba_px))
    transparent = 0
    magenta = 0
    opaque_colors: Set[Tuple[int, int, int]] = set()
    luma_sum = 0.0
    opaque_count = 0
    for r, g, b, a in rgba_px:
        if a < 128:
            transparent += 1
            continue
        if r >= 248 and g <= 12 and b >= 248:
            magenta += 1
        opaque_count += 1
        luma_sum += 0.2126 * r + 0.7152 * g + 0.0722 * b
        if len(opaque_colors) <= 512:
            opaque_colors.add((r, g, b))

    return {
        "width": w,
        "height": h,
        "sample_w": sw,
        "sample_h": sh,
        "transparent_share": transparent / total,
        "magenta_share": magenta / total,
        "palette_colors": len(opaque_colors),
        "mean_luma": (luma_sum / opaque_count) if opaque_count else 0.0,
        "tile_multiple": (w % 32 == 0 and h % 32 == 0),
        "aspect": max(w / float(h), h / float(w)),
    }


def classify_map_category(filename: str, raw: Optional[bytes] = None, cues: Optional[Dict[str, Any]] = None) -> Tuple[str, str]:
    """Choose one of VALID_MAP_STYLE_CATEGORIES from filename keywords and optional luminance cue."""
    base = os.path.basename(str(filename or "").replace("\\", "/"))
    stem_l = os.path.splitext(base)[0].lower()
    tokens = _stem_tokens(filename)
    for cat, words in MAP_CAT_KEYWORDS:
        if _has_any(tokens, stem_l, words):
            if cat in VALID_MAP_STYLE_CATEGORIES:
                return cat, f"nome sugere {cat}"
    if cues is None and raw is not None:
        ext_l = os.path.splitext(base)[1].lower()
        if ext_l in (".png", ".webp"):
            cues = _inspect_image_bytes(ext_l, raw)
    if cues is not None:
        ml = float(cues.get("mean_luma") or 0.0)
        if 0.0 < ml < 42.0:
            return "cavernas", "imagem escura (caverna)"
    return "hunts", "categoria padrão de mapa"


def _sprite_category(cues: Optional[Dict[str, Any]], ext_l: str, stem_l: str) -> str:
    if ext_l == ".obd":
        return "objeto"
    if ext_l in (".dat", ".spr", ".otb"):
        return "pacote"
    if cues:
        w, h = cues["width"], cues["height"]
        if max(w, h) <= 48:
            return "item"
        if (w >= 128 and h >= 64) and (w % 64 == 0 or w % 32 == 0) and (w >= h * 1.5 or h >= w * 1.5):
            return "folha"
        if max(w, h) <= 512 and (cues["transparent_share"] >= 0.1 or cues["magenta_share"] >= 0.04):
            return "outfit"
    if any(k in stem_l for k in ("sheet", "walk", "idle", "strip", "folha")):
        return "folha"
    return "referencia"


def classify_file(filename: str, raw: bytes, active_hint: str = "") -> Dict[str, Any]:
    """Return {bucket, category, confidence, reason} for an uploaded study/reference file."""
    base = os.path.basename(str(filename or "").replace("\\", "/")).strip()
    stem_l = os.path.splitext(base)[0].lower()
    ext_l = os.path.splitext(base)[1].lower()
    if ext_l not in ALL_ALLOWED_EXTS:
        allowed_txt = ", ".join(sorted(ALL_ALLOWED_EXTS))
        raise ValueError(f"Extensão {ext_l or '(sem ext.)'} não suportada. Aceitos: {allowed_txt}")

    if ext_l == ".otbm":
        cat, why = classify_map_category(filename)
        return {"bucket": "maps", "category": cat, "confidence": "alta", "reason": f".otbm ({why})"}

    if ext_l in (".obd", ".dat", ".spr", ".otb"):
        return {"bucket": "sprites", "category": _sprite_category(None, ext_l, stem_l), "confidence": "alta", "reason": f"extensão {ext_l}"}

    if ext_l == ".otui":
        return {"bucket": "art_ui", "category": "layout", "confidence": "alta", "reason": "interface .otui"}

    if ext_l in (".ogg", ".wav", ".mp3"):
        tokens = _stem_tokens(filename)
        is_music = len(raw) >= 1024 * 1024 or _has_any(tokens, stem_l, MUSIC_NAME_WORDS)
        return {
            "bucket": "audio",
            "category": "musica" if is_music else "sfx",
            "confidence": "alta",
            "reason": "áudio longo/música" if is_music else "efeito sonoro",
        }

    # Image classification (.png / .webp): combine pixel cues + filename keywords + subtle active-tab tie-breaker.
    cues = _inspect_image_bytes(ext_l, raw)
    tokens = _stem_tokens(filename)
    scores: Dict[str, float] = {"sprites": 0.0, "maps": 0.0, "art_ui": 0.0}
    reasons: Dict[str, List[str]] = {"sprites": [], "maps": [], "art_ui": []}

    if _has_any(tokens, stem_l, SPRITE_NAME_WORDS):
        scores["sprites"] += 4.5
        reasons["sprites"].append("nome de sprite")
    if _has_any(tokens, stem_l, MAP_NAME_WORDS):
        scores["maps"] += 4.5
        reasons["maps"].append("nome de mapa")
    if _has_any(tokens, stem_l, UI_NAME_WORDS):
        scores["art_ui"] += 4.5
        reasons["art_ui"].append("nome de UI/arte")

    if cues:
        w, h = cues["width"], cues["height"]
        if cues["magenta_share"] >= 0.05:
            scores["sprites"] += 5.0
            reasons["sprites"].append("fundo #FF00FF")
        if cues["transparent_share"] >= 0.15:
            scores["sprites"] += 4.0
            reasons["sprites"].append("fundo transparente")
        if max(w, h) <= 128:
            scores["sprites"] += 3.5
            reasons["sprites"].append(f"{w}×{h}px")
        elif cues["tile_multiple"] and max(w, h) <= 1024 and (cues["transparent_share"] >= 0.04 or cues["palette_colors"] <= 64):
            scores["sprites"] += 3.0
            reasons["sprites"].append("grade 32/64px")
        if cues["palette_colors"] <= 48 and max(w, h) <= 512:
            scores["sprites"] += 2.0
            reasons["sprites"].append("paleta curta")
        if cues["transparent_share"] < 0.02 and cues["magenta_share"] < 0.02:
            if w >= 320 and h >= 240 and cues["palette_colors"] > 48:
                scores["maps"] += 2.5
                reasons["maps"].append("cena opaca")
                if cues["tile_multiple"]:
                    scores["maps"] += 1.5
                    reasons["maps"].append("múltiplo 32px")
            if w >= 800 and h >= 450:
                scores["art_ui"] += 1.5
                reasons["art_ui"].append("resolução alta")
            if cues["aspect"] >= 2.2:
                scores["art_ui"] += 2.0
                reasons["art_ui"].append("formato banner/UI")
            if 0.0 < cues["mean_luma"] < 34.0 and cues["palette_colors"] <= 120:
                scores["art_ui"] += 1.0
                reasons["art_ui"].append("paleta escura UI")

    hint = str(active_hint or "").strip().lower()
    if hint in scores:
        scores[hint] += 0.5

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    best_bucket, best_score = ranked[0]
    second_score = ranked[1][1]
    if best_score <= 0.5:
        if cues and cues["transparent_share"] >= 0.05:
            best_bucket = "sprites"
            reasons["sprites"].append("transparência")
        elif cues and max(cues["width"], cues["height"]) <= 256:
            best_bucket = "sprites"
            reasons["sprites"].append("imagem pequena")
        else:
            best_bucket = hint if hint in scores else "art_ui"
            reasons[best_bucket].append("referência geral")

    gap = best_score - second_score
    confidence = "alta" if gap >= 3.0 else ("media" if gap >= 1.0 else "baixa")
    if best_bucket == "maps":
        cat, cat_why = classify_map_category(filename, cues=cues)
        rsn = ", ".join(reasons["maps"][:2] + [cat_why])
    elif best_bucket == "sprites":
        cat = _sprite_category(cues, ext_l, stem_l)
        rsn = ", ".join(reasons["sprites"][:2]) or "sprite"
    else:
        cat = "ui" if _has_any(tokens, stem_l, ("ui", "hud", "menu", "tela", "panel", "janela", "mockup", "layout")) else "arte"
        rsn = ", ".join(reasons["art_ui"][:2]) or "referência visual"

    return {
        "bucket": best_bucket,
        "category": cat,
        "confidence": confidence,
        "reason": rsn,
    }
