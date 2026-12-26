"""The studio of posts (O1163): a picture and a text about a zone, a boss or a unique item, in both languages, drawn from the site's own backdrop,
fonts and wordmark (website/tools/gen_site_art.py, gen_streamer_kit.py) and the client pair the owner has. Nothing is sent or published: the owner
takes the picture and the text, reads them and posts them. The owner's background stays in tools/forge/out/studio."""
from __future__ import annotations

import base64
import binascii
import importlib.util
import io
import json
import re
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

FORMATS = {"square": ("Quadrado, para o feed", 1080, 1080), "portrait": ("Retrato, para o feed", 1080, 1350), "story": ("Story", 1080, 1920), "wide": ("Paisagem, para vídeo e Discord", 1920, 1080), "banner": ("Faixa de perfil", 1500, 500)}
LANGS = ("pt-BR", "en")
KINDS = {"zone": "Zona", "boss": "Chefe ou monstro", "item": "Item único"}
KICKER = {"zone": ("ZONA DA CAMPANHA", "CAMPAIGN ZONE"), "boss": ("CHEFE", "BOSS"), "monster": ("MONSTRO", "MONSTER"), "item": ("ITEM ÚNICO", "UNIQUE ITEM")}
SOURCE = "website/tools/promo_source.json"
BIG, PIXELS = 7 * 1024 * 1024, 40_000_000  # a background: bytes, pixels
TEXT = re.compile(r"[^\x00-\x08\x0b-\x1f<>]*\Z")


class StudioError(ValueError):
    pass


def _and(words: List[str], last: str) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + f" {last} " + words[-1] if words else ""


def _first(text: str, most: int = 150) -> str:
    """the whole sentences of a text that fit a picture"""
    out = ""
    for q in re.split(r"(?<=[.!?])\s+", text.strip()):  # a decimal point has no space after it
        if out and len(out) + len(q) > most:
            break
        out += " " + q
    return out.strip()


class StudioStore:
    def __init__(self, repo: Path, items: Any, monsters: Any, sprites: Callable[[], Any], zones: Callable[[], List[Dict[str, Any]]], targets: Callable[[], Dict[str, List[Dict[str, Any]]]], bosses: Callable[[], Dict[str, Dict[str, Any]]]) -> None:
        self.repo, self.items, self.monsters, self.sprites, self.zones, self.targets, self.bosses = Path(repo), items, monsters, sprites, zones, targets, bosses
        self.dir, self.lock, self._art, self._mods = self.repo / "tools" / "forge" / "out" / "studio", threading.Lock(), None, {}

    # ---------------------------------------------------------------- what a post can be about
    def subjects(self) -> Dict[str, Any]:
        t, known = self.targets(), self.bosses()
        rows = {"zone": [{"key": z["key"], "pt": z["pt"], "en": z["en"], "level": z["level"]} for z in t["zone"]],
                "boss": sorted(({"key": m["key"], "pt": m["pt"], "en": m["en"], "level": m["level"], "boss": bool((known.get(m["key"].lower()) or {}).get("boss"))} for m in t["monster"] if m["key"].lower() in known), key=lambda r: (not r["boss"], r["level"], r["en"])),
                "item": sorted(({"key": str(i), "pt": u["name"], "en": u["name"], "level": self._item_level(u)} for i, u in self.items.uniques.items()), key=lambda r: (r["level"], r["en"]))}
        s = self.sprites().status()
        return {"subjects": rows, "kinds": KINDS, "formats": {k: list(v) for k, v in FORMATS.items()}, "pair": bool(s.get("available")), "background": self._background().is_file()}

    @staticmethod
    def _item_level(u: Dict[str, Any]) -> int:
        m = re.search(r"level (\d+)", next((a["value"] for a in u["attributes"] if a["key"] == "description"), ""))
        return int(m.group(1)) if m else 0

    def _look(self, name: str) -> Optional[Dict[str, int]]:
        k = self.bosses().get(name.lower())
        if not k:
            return None
        look: Dict[str, Any] = {"type": k["look"]}
        if k["id"]:
            look = {**self.monsters.detail(k["id"])["model"]["look"]}
        num = {q: int(look[q]) if str(look.get(q) or "").isdigit() else -1 for q in ("type", "head", "body", "legs", "feet", "addons")}
        return num if num["type"] > 0 else None

    def facts(self, kind: Any, key: Any) -> Dict[str, Any]:
        """the drafts of one subject: the words on the picture and the post, from the game's own data"""
        t, src = self.targets(), json.loads((self.repo / SOURCE).read_text(encoding="utf-8"))
        name_pt = {m["key"].lower(): m["pt"] for m in t["monster"]}
        who: List[str] = []
        if kind == "zone":
            z = next((q for q in self.zones() if q["id"] == key), None)
            if z is None:
                raise StudioError("Escolha uma zona da lista.")
            row, (lo, hi) = next(q for q in t["zone"] if q["key"] == key), z["level"]
            crowd = ([z["boss"]] if z.get("boss") else []) + [m for m in z.get("monsters", []) if m != z.get("boss")]
            who = [m for m in crowd if self._look(m)]
            name, kick = (row["pt"], row["en"]), KICKER["zone"]
            line = (f"Nível {lo} a {hi}", f"Level {lo} to {hi}")
            live = [m for m in crowd if m != z.get("boss")][:4]
            post = (f"{row['pt']}, nível {lo} a {hi}.\n\nQuem vive lá: {_and([name_pt.get(m.lower(), m) for m in live], 'e')}." + (f"\nNo fim espera {name_pt.get(z['boss'].lower(), z['boss'])}." if z.get("boss") else ""),
                    f"{row['en']}, level {lo} to {hi}.\n\nWho lives there: {_and(live, 'and')}." + (f"\nAt the end waits {z['boss']}." if z.get("boss") else ""))
        elif kind == "boss":
            row = next((q for q in t["monster"] if q["key"] == key), None)
            k = self.bosses().get(str(key).lower())
            if row is None or k is None:
                raise StudioError("Escolha um chefe ou monstro da lista.")
            who = [row["key"]]
            name, kick, lv = (row["pt"], row["en"]), KICKER["boss" if k["boss"] else "monster"], k["level"]
            home = [z for z in self.zones() if z.get("boss") == row["key"] or (not k["boss"] and row["key"] in z.get("monsters", []))][:1]
            place = next((q for q in t["zone"] if home and q["key"] == home[0]["id"]), None)
            line = (f"Nível {lv}" + (f", {place['pt']}" if place else ""), f"Level {lv}" + (f", {place['en']}" if place else ""))
            post = (f"{row['pt']}, nível {lv}." + (f"\nVocê encontra em {place['pt']}." if place else "") + ("\n\nQuem vai com você nessa luta?" if k["boss"] else ""),
                    f"{row['en']}, level {lv}." + (f"\nFound in {place['en']}." if place else "") + ("\n\nWho goes with you to this fight?" if k["boss"] else ""))
        elif kind == "item":
            if not str(key).isdigit() or int(key) not in self.items.uniques:
                raise StudioError("Escolha um item único da lista.")
            d = self.items.detail(int(key))
            tip, u = d["tooltip"], self.items.uniques[int(key)]
            name, kick, lv = (u["name"], u["name"]), KICKER["item"], self._item_level(u)
            bare = [re.sub(r"\s*\((?:Requ[^()]*|[^()]*\.)\)(?=\s|$)", "", tip.get(q) or "").strip() for q in ("description_pt", "description_en")]
            bare = [_first(q) for q in bare]
            line = (bare[0] or f"Nível {lv}", bare[1] or f"Level {lv}")
            post = tuple(f"{u['name']}{w % lv if lv else '.'}\n\n{b}\n\n{p}".strip() for w, b, p in ((", nível %d.", bare[0], tip.get("passive_pt") or ""), (", level %d.", bare[1], tip.get("passive_en") or "")))
        else:
            raise StudioError("Escolha uma zona, um chefe ou um item.")
        out = {}
        for i, lang in enumerate(LANGS):
            dates, words = src["dates"][lang], src["text"][lang]
            when = f"{words['beta'].capitalize()}: {dates['beta']}" + (f". {dates['beta_label']}." if dates.get("beta_label") else ".") if dates.get("beta") else ""
            out[lang] = {"kicker": kick[i], "title": name[i], "line": line[i], "post": post[i], "date": when, "site": src["site"]}
        return {"kind": kind, "key": str(key), "words": out, "who": [{"key": m, "name": name_pt.get(m.lower(), m)} for m in who]}

    # ---------------------------------------------------------------- the words
    def _module(self, rel: str) -> Any:
        if rel not in self._mods:
            spec = importlib.util.spec_from_file_location(Path(rel).stem + "_studio", self.repo / rel)
            mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
            spec.loader.exec_module(mod)  # type: ignore[union-attr]
            self._mods[rel] = mod
        return self._mods[rel]

    def read(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """what the repository's own rules say of a text"""
        text, lang = str(body.get("text") or "")[:4000], body.get("lang")
        told = []
        if self._module("tools/ci/check_names.py").name_hit(text):
            told.append("O texto cita o nome de outro servidor, jogo ou pacote de arte.")
        if lang == "pt-BR":
            terms = self._module("tools/ci/check_pt_terms.py")
            told += [f"Palavra trocada no projeto: {re.sub(r'^.*?: ', '', p)}" for p in terms.patchnote_problems("texto", text, terms.place_names(str(self.repo)))]
        return {"told": told, "letters": len(text)}

    # ---------------------------------------------------------------- the owner's background
    def _background(self) -> Path:
        return self.dir / "background.jpg"

    def background(self, body: Dict[str, Any]) -> Dict[str, Any]:
        if body.get("drop"):
            self._background().unlink(missing_ok=True)
            return {"background": False}
        Image = self._pil()
        data = str(body.get("data") or "")
        try:
            raw = base64.b64decode(data.partition(",")[2] if data.startswith("data:") else data, validate=True)
        except (binascii.Error, ValueError):
            raise StudioError("A imagem não chegou inteira.") from None
        if not raw or len(raw) > BIG:
            raise StudioError("A imagem vai até 7 MB.")
        try:
            im = Image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "WEBP"))
            if im.width * im.height > PIXELS or min(im.size) < 200:
                raise StudioError("A imagem precisa ter de 200 pontos de lado a 40 milhões no total.")
            im = im.convert("RGB")
        except StudioError:
            raise
        except Exception:
            raise StudioError("Não consegui abrir a imagem. Use PNG, JPG ou WebP.") from None
        with self.lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            im.save(self._background(), "JPEG", quality=94)
        return {"background": True}

    # ---------------------------------------------------------------- the picture
    @staticmethod
    def _pil() -> Any:
        try:
            import numpy  # noqa: F401
            from PIL import Image
        except ImportError:
            raise StudioError("O estúdio precisa de Pillow e numpy: python3 -m pip install pillow numpy.") from None
        return Image

    def _tools(self) -> Tuple[Any, Any]:
        if self._art is None:
            p = str(self.repo / "website" / "tools")
            if p not in sys.path:
                sys.path.insert(0, p)
            import gen_streamer_kit as gsk
            self._art = (gsk, gsk.load_art())
        return self._art

    def _figures(self, kind: str, key: str, who: List[str]) -> List[Any]:
        Image, pics = self._pil(), []
        if kind == "item":
            pics = [self.sprites().render_item_png(int(key))]
        else:
            for n in who:
                k = self._look(n)
                if k:
                    pics.append(self.sprites().render_outfit_png(k["type"], "s", 0, k["head"], k["body"], k["legs"], k["feet"], max(0, k["addons"])))
        out = []
        for data in pics:
            im = Image.open(io.BytesIO(data)).convert("RGBA") if data else None
            box = im.getchannel("A").getbbox() if im else None
            if box:
                out.append(im.crop(box))
        return out

    def picture(self, body: Dict[str, Any]) -> Dict[str, Any]:
        kind, key, lang, form = body.get("kind"), str(body.get("key") or ""), body.get("lang"), body.get("format")
        if lang not in LANGS or form not in FORMATS:
            raise StudioError("Escolha o idioma e o formato.")
        words = {k: str(body.get(k) or "").strip() for k in ("kicker", "title", "line", "date")}
        if not words["title"] or len(words["title"]) > 60 or len(words["line"]) > 220 or len(words["kicker"]) > 40 or len(words["date"]) > 90 or not all(TEXT.match(v) for v in words.values()):
            raise StudioError("Revise os textos da imagem: título até 60 letras, frase até 220.")
        can = [m["key"] for m in self.facts(kind, key)["who"]]  # an unknown subject stops here
        asked = body.get("who") if isinstance(body.get("who"), list) else can
        who = [m for m in can if m in asked][:3]
        if body.get("own") and not self._background().is_file():
            raise StudioError("Mande a imagem de fundo primeiro.")
        Image = self._pil()
        with self.lock:
            im = self._draw(Image, kind, key, form, words, bool(body.get("own")), max(0.0, min(0.8, float(body.get("dark") if isinstance(body.get("dark"), (int, float)) else 0.35))), who if kind != "item" else [key])
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=False, compress_level=4)
        return {"image": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"), "width": im.width, "height": im.height, "name": re.sub(r"[^a-z0-9]+", "-", f"{key}-{form}-{lang}".lower()).strip("-") + ".png"}

    def _draw(self, Image: Any, kind: str, key: str, form: str, w: Dict[str, str], own: bool, dark: float, who: List[str]) -> Any:
        import numpy as np
        from PIL import ImageFilter
        gsk, gsa = self._tools()
        _, W, H = FORMATS[form]
        flat = W > H * 1.2  # the figure on the left, the words on the right
        if own:
            img = gsa.cover(Image.open(self._background()).convert("RGB"), W, H)
            a = np.asarray(img).astype(np.float32) * (1 - dark)
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            a *= (1 - 0.55 * np.clip((xx / W - 0.35) / 0.5, 0, 1) if flat else 1 - 0.6 * np.clip((yy / H - 0.42) / 0.4, 0, 1))[..., None]  # the words stand on the dark side
            img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        else:
            img = gsk.scene(gsa, W, H, 0.35, 0.25 + dark * 0.6, 40)
        s = min(W, H) / 1080 if not flat else max(0.62, H / 1080)
        pics = self._figures(kind, key, who) if who else []
        pad = int(24 * max(s, 0.5))
        gsa.panel(img, (pad, pad, W - pad, H - pad), corner=int(48 * max(s, 0.5)), fill_alpha=0, gold=True)
        cx, width = (int(W * 0.7), int(W * 0.5)) if flat else (W // 2, W - 150)
        if not pics:
            cx, width = W // 2, W - 150
        # the words from the bottom up, so a long sentence pushes the title and never leaves the picture
        body_font, y = gsa.font(int(40 * s) or 9, "italic"), H - pad - int(46 * s)
        foot = json.loads((self.repo / SOURCE).read_text(encoding="utf-8"))["site"]
        if form != "banner":  # the profile has its own link
            gsa.plain_text(img, (cx, y), foot, gsa.fit(int(34 * s), "heading", foot, width), fill=gsa.TEXT, anchor="mm")
            y -= int(56 * s)
        if w["date"]:
            gsa.plain_text(img, (cx, y), w["date"], gsa.fit(int(36 * s), "heading", w["date"], width), fill=gsa.GOLD_3, anchor="mm")
            y -= int(64 * s)
        lines = gsa.wrap(w["line"], body_font, width - int(40 * s))[:5] if w["line"] else []
        for q in reversed(lines):
            gsa.plain_text(img, (cx, y), q, gsa.fit(body_font.size, "italic", q, width), fill=gsa.TEXT, anchor="mm")
            y -= int(52 * s)
        y -= int(18 * s)
        gsa.divider(img, cx, y, int(280 * s))
        y -= int(74 * s)
        title = w["title"].upper()
        rows = [title]
        if gsa.font(int(66 * s), "display").getlength(title) > width and " " in title:  # two lines for a long name
            cut = min((i for i, c in enumerate(title) if c == " "), key=lambda i: abs(i - len(title) / 2))
            rows = [title[:cut], title[cut + 1:]]
        size = min(gsa.fit(int((96 if len(rows) == 1 else 80) * s), "display", r, width).size for r in rows)
        for r in reversed(rows):
            gsa.gold_text(img, (cx, y), r, gsa.font(size, "display"), anchor="mm", glow=0.5, spacing=2)
            y -= int(size * 1.12)
        y -= int(6 * s)
        if w["kicker"]:
            gsa.plain_text(img, (cx, y), w["kicker"], gsa.font(max(12, int(32 * s)), "heading"), fill=gsa.GOLD_3, anchor="mm")
            y -= int(40 * s)
        logo = gsk.wordmark(gsa, int((420 if not flat else 400) * s), tagline=False)
        img.alpha_composite(logo, ((cx if flat else W // 2) - logo.width // 2, pad + int(30 * s)))
        if pics:
            top = pad + int(30 * s) + (0 if flat else logo.height + int(26 * s))
            box = (int(W * 0.05), top, int(W * 0.42), H - pad - int(60 * s)) if flat else (int(W * 0.09), top, int(W * 0.91), y - int(10 * s))
            self._stand(Image, ImageFilter, np, img, pics, box)
        return img.convert("RGB")

    @staticmethod
    def _stand(Image: Any, ImageFilter: Any, np: Any, img: Any, pics: List[Any], box: Tuple[int, int, int, int]) -> None:
        """the figures on one ground line, whole pixels, the first one in the middle and in front"""
        x0, y0, x1, y1 = box
        room, tall = x1 - x0, y1 - y0
        order = [pics[i] for i in ((1, 0, 2) if len(pics) > 2 else range(len(pics))) if i < len(pics)]
        step = 0.72 if len(order) > 1 else 1  # neighbours overlap a little
        wide = sum(p.width for p in order) * step + max(p.width for p in order) * (1 - step)
        k = max(1, int(min(room / wide, tall * 0.94 / max(p.height for p in order))))
        total, x, foot, at = wide * k, 0.0, y1 - int(tall * 0.04), []
        for p in order:
            at.append((p, int(x0 + (room - total) / 2 + x)))
            x += p.width * k * step
        shade = Image.new("L", img.size, 0)
        for p, px in at:
            h = max(6, int(p.width * k * 0.16))
            shade.paste(150, (px + int(p.width * k * 0.12), foot - h // 2, px + int(p.width * k * 0.88), foot + h // 2))
        shade = shade.filter(ImageFilter.GaussianBlur(max(4, k * 3)))
        img.alpha_composite(Image.merge("RGBA", (*[Image.new("L", img.size, 0)] * 3, shade)))
        for p, px in sorted(at, key=lambda q: q[0] is order[len(order) // 2]):
            big = p.resize((p.width * k, p.height * k), Image.NEAREST)
            glow = Image.new("L", img.size, 0)
            glow.paste(big.getchannel("A"), (px, foot - big.height))
            glow = glow.filter(ImageFilter.GaussianBlur(k * 5)).point(lambda v: int(v * 0.4))
            img.alpha_composite(Image.merge("RGBA", (Image.new("L", img.size, 196), Image.new("L", img.size, 74), Image.new("L", img.size, 30), glow)))
            img.alpha_composite(big, (px, foot - big.height))
