"""A sentence becomes a hunt's draft (O1152): the place, the levels, the size, who lives there and the foe at the end, in pt-BR or English.
No service and no model: word tables of our own (data/hunt_words.json). What a word gave is told back, and so is what gave nothing."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

TABLE: Dict[str, Any] = json.loads((Path(__file__).resolve().parent.parent / "data" / "hunt_words.json").read_text(encoding="utf-8"))
# words (no accents) -> biome, its families, its name in pt-BR (gender m, f, plural p of f, q of m) and in English. The longest phrase wins.
PLACES: List[List[str]] = TABLE["places"]
MOODS: Dict[str, List[str]] = TABLE["moods"]  # stem (no accents) -> pt-BR stem, English
MOODS_EN = {en.lower(): stem for stem, (_pt, en) in MOODS.items()}
FAMILY: Dict[str, str] = TABLE["families"]
SIZES, COUNT, NOISE = TABLE["sizes"], TABLE["numbers"], set(TABLE["noise"].split())
WET = re.compile(r"shark|jellyfish|squid|fish|crab", re.I)  # no walker of a hunt a word gave


def flat(text: str) -> str:
    return unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode().lower()


def _has(text: str, words: str) -> Optional[str]:
    """the longest of the words standing whole in the text"""
    return next((w for w in sorted(words.split("|"), key=len, reverse=True) if re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", text)), None)


def _named(text: str, heads: str) -> Optional[str]:
    """a name written after one of the words: in quotes, or its words with a capital letter"""
    start = rf"(?i:\b(?:{heads}))(?i:\s+(?:{TABLE['name_links']}))*\s*[:,]?"
    m = re.search(start + r"\s*[\"“'‘]([^\"”’]{3,40})[\"”'’]", text)
    if m:
        return m[1].strip()
    cap = TABLE["name_word"]
    m = re.search(rf"{start}\s+((?:(?:o|a|the|O|A|The)\s+)?{cap}(?:\s+(?:(?:{TABLE['name_joins']})\s+)?{cap})*)", text)
    return m[1].strip()[:40] if m else None


def _levels(low: str) -> Tuple[Optional[List[int]], str]:
    word = r"(?:nivel|niveis|level|levels|lvl|lv)"
    for rx in (rf"{word}\s*(\d{{1,4}})\s*(?:a|ate|ao|to|e|-|–)\s*(?:o\s+)?(?:{word}\s*)?(\d{{1,4}})", rf"(\d{{1,4}})\s*(?:a|ate|ao|to|-|–)\s*(\d{{1,4}})\s*(?:de\s+)?{word}?", rf"{word}\s*(\d{{1,4}})\s*\+?", rf"(\d{{1,4}})\s*\+"):
        m = re.search(rf"(?<!\d){rx}(?!\d)", low)
        if m:
            a = max(1, min(2500, int(m[1])))
            b = max(1, min(2500, int(m[2]))) if m.lastindex and m.lastindex > 1 else min(2500, a + max(5, round(a * 0.12)))
            return sorted((a, b)), m[0]
    return None, ""


def _mood(stem: str, gender: str) -> str:
    pt = MOODS[stem][0]
    if pt.endswith("e"):
        return pt + ("s" if gender in "pq" else "")
    return pt + {"m": "o", "f": "a", "p": "as", "q": "os"}[gender]


def pick(monsters: List[Dict[str, Any]], level: List[int], families: List[str], most: int) -> List[str]:
    """who lives there: the families asked for, inside the band, one of each in turn, the ones nearest its middle first"""
    mid = (level[0] + level[1]) / 2
    for slack in (0.0, 0.08, 0.2, 0.4):
        near = sorted((m for m in monsters if level[0] * (1 - slack) <= m["level"] <= level[1] * (1 + slack) and m["family"] in families and not WET.search(m["name"])), key=lambda m: (abs(m["level"] - mid), m["name"]))
        rows = [[m["name"] for m in near if m["family"] == f] for f in families]
        out = [r[i] for i in range(most) for r in rows if i < len(r)][:most]
        if len(out) >= min(3, most):
            return out
    return out


def read(text: str, monsters: List[Dict[str, Any]], limits: Dict[str, Any], used: Set[str]) -> Dict[str, Any]:
    """-> {zone, lord, count, said: [[what, value], ...], missed: [words that gave nothing], problems}"""
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:600]
    low = re.sub(r"[^a-z0-9'+–-]+", " ", flat(text).replace("morto-vivo", "morto vivo").replace("mortos-vivos", "mortos vivos"))
    said: List[List[str]] = []
    eaten: List[str] = []
    zone: Dict[str, Any] = {"floors": 1, "size": [min(168, limits["size"][1]), 140]}
    level, piece = _levels(low)
    if not level:
        return {"zone": None, "said": [], "missed": [], "problems": ["Diga o nível, como em: nível 300 a 350."]}
    eaten.append(piece)
    zone["level"] = level
    said.append(["Nível", f"{level[0]} a {level[1]}"])
    lord, name = _named(text, TABLE["name_after"]["lord"]), _named(text, TABLE["name_after"]["place"])
    if name and lord and (name in lord or lord in name):
        name = None
    hits = [(len(w), row) for row in PLACES for w in [_has(low, row[0])] if w]
    place = max(hits, key=lambda h: h[0])[1] if hits else None
    if place:
        eaten += [w for _n, row in hits for w in [_has(low, row[0])] if w]
        zone["biome"] = place[1]
    names = [m["name"] for m in sorted(monsters, key=lambda m: -len(m["name"])) if len(m["name"]) > 3 and re.search(rf"(?<![a-z0-9]){re.escape(flat(m['name']))}(?:s|es)?(?![a-z0-9])", low)]
    names = [n for i, n in enumerate(names) if not any(flat(n) in flat(q) for q in names[:i])][: limits["monsters"]]
    asked = [f for f, w in FAMILY.items() if _has(low, w)]
    eaten += names + [w for f in asked for w in [_has(low, FAMILY[f])] if w]
    if not place:  # the creatures say where they live
        by = {m["name"]: m["family"] for m in monsters}
        first = next(iter(asked), None) or (by[names[0]] if names else None)
        place = next((row for row in PLACES if first and row[2].split()[0] == first), next(row for row in PLACES if row[1] == "cave"))
        zone["biome"] = place[1]
    families = asked or place[2].split()
    if not names:
        names = pick(monsters, level, families, 4) or pick(monsters, level, sorted({m["family"] for m in monsters}), 4)
    zone["monsters"] = names
    stems = [s for s in MOODS if re.search(rf"\b{s}[a-z]*\b", low)] + [s for en, s in MOODS_EN.items() if re.search(rf"\b{en}\b", low)]
    stems = list(dict.fromkeys(stems))[:1]
    eaten += [w for s in MOODS for w in re.findall(rf"\b{s}[a-z]*\b", low)] + [en for en in MOODS_EN if re.search(rf"\b{en}\b", low)]
    if name:
        zone["name"], zone["en"] = name, "" if re.search(r"\bnivel|\bniveis|\bcom\b", low) else name  # a pt-BR sentence gives no English name
    else:
        for extra in [*stems, *(q for q in ("esquecid", "perdid", "sombri", "silencios", "proibid") if q not in stems)]:
            pt, en = f"{place[3]} {_mood(extra, place[4])}", f"{MOODS[extra][1]} {place[5]}"
            if flat(pt) not in used:
                break
        zone["name"], zone["en"] = pt, en
    for stem, size in SIZES.items():
        w = re.search(rf"\b{stem}[a-z]*\b", low)
        if w:
            zone["size"] = [max(limits["size"][0], min(limits["size"][1], v)) for v in size]
            eaten.append(w[0])
            break
    m = re.search(r"\b(\d|um|uma|dois|duas|tres|one|two|three)\s+(?:andar(?:es)?|floors?)\b", low)
    if m:
        zone["floors"] = max(1, min(limits["floors"], COUNT.get(m[1]) or int(m[1])))
        eaten.append(m[0])
    if re.search(r"\b(rios?|lagos?|agua|river|lake|water)\b", low):
        zone["water"] = True
    if re.search(r"\b(platos?|penhascos?|montanhas?|plateaus?|cliffs)\b", low):
        zone["plateaus"] = True
    m = re.search(r"\b(?:mate|matar|kill)\s+(\d{2,3})\b", low)
    count = max(10, min(200, int(m[1]))) if m else None
    eaten += [m[0]] if m else []
    said += [["Lugar", zone["name"]], ["Monstros", ", ".join(names)]]
    if lord:
        lord = unicodedata.normalize("NFD", lord).encode("ascii", "ignore").decode()
        said.append(["Inimigo do fim", lord])
    said += [[k, str(v)] for k, v in (("Andares", zone["floors"] if zone["floors"] > 1 else 0), ("Água", "sim" if zone.get("water") else 0), ("Platôs", "sim" if zone.get("plateaus") else 0), ("Quantos matar", count)) if v]
    rest = low
    for w in [*eaten, lord or "", name or ""]:
        rest = re.sub(rf"(?<![a-z0-9]){re.escape(flat(w).strip())}(?:s|es)?(?![a-z0-9])", " ", rest) if w.strip() else rest
    missed = [w for w in dict.fromkeys(re.findall(r"[a-z]{3,}", rest)) if w not in NOISE]
    return {"zone": zone, "lord": lord or "", "count": count, "said": said, "missed": missed[:12], "problems": [] if names else ["Nenhum monstro vive nesta faixa de nível."]}
