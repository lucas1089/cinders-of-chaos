#!/usr/bin/env python3
"""python3 -I tools/forge/studio_test.py : the studio of posts of the Forge (O1163): a draft in both languages for every zone, every boss and every
unique item, a picture of the right size in every format with the long names inside the frame, the owner's background, the word rules, refusals, and
that nothing on this path opens a connection. The figures are drawn in the test: no client pair needed. Needs Pillow, numpy and luajit or lua5.3."""
from __future__ import annotations

import base64
import io
import re
import socket
import sys
import tempfile
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(FORGE_DIR.parent / "ci"))
import page_run  # noqa: E402
import testskip  # noqa: E402
import numpy as np  # noqa: E402
import forge  # noqa: E402
from core.studio_store import FORMATS, LANGS, StudioError, StudioStore  # noqa: E402


def png(w: int, h: int, colour: tuple) -> bytes:
    from PIL import Image
    im = Image.new("RGBA", (w + 8, h + 8))
    im.paste(colour, (4, 4, 4 + w, 4 + h))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


class Sprites:
    def status(self) -> dict:
        return {"available": True}

    def render_outfit_png(self, look: int, *_: object) -> bytes:
        return png(40, 52, (0, 255, 0, 255))

    def render_item_png(self, item: int) -> bytes:
        return png(26, 26, (0, 255, 0, 255))


class StudioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        testskip.which("luajit", "lua5.3", part="the studio")
        cls.dir = tempfile.TemporaryDirectory()
        server, app = forge.create_server(port=0, config_path=Path(cls.dir.name) / "config.json")
        server.server_close()
        a = app.studio
        cls.s = StudioStore(a.repo, a.items, a.monsters, lambda: Sprites(), a.zones, a.targets, a.bosses)
        cls.s.dir = Path(cls.dir.name) / "studio"
        cls.o = cls.s.subjects()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def draw(self, kind: str, key: str, form: str, **more: object):  # noqa: ANN201
        from PIL import Image
        lang = str(more.pop("lang", "pt-BR"))
        w = self.s.facts(kind, key)["words"][lang]
        p = self.s.picture({"kind": kind, "key": key, "format": form, "lang": lang, **{k: w[k] for k in ("kicker", "title", "line", "date")}, **more})
        return Image.open(io.BytesIO(base64.b64decode(p["image"].partition(",")[2]))).convert("RGB")

    def test_a_draft_of_everything(self) -> None:
        some = [("zone", r) for r in self.o["subjects"]["zone"]] + [("item", r) for r in self.o["subjects"]["item"]][::2] + [("boss", r) for r in self.o["subjects"]["boss"] if r["boss"]][::4]
        self.assertGreater(len(some), 200)
        for kind, r in some:
            w = self.s.facts(kind, r["key"])["words"]
            for lang in LANGS:
                self.assertFalse(kind == "zone" and len(w[lang]["post"].split("\n\n")[1]) < 25, w[lang]["post"])
                for k in ("title", "line", "post", "kicker", "date"):
                    self.assertTrue(w[lang][k], (kind, r["key"], lang, k))
                self.assertLessEqual(len(w[lang]["line"]), 220, r)
                self.assertNotRegex(w[lang]["line"] + w[lang]["post"], r"\(Requ|\.\.", r["key"])
                self.assertIsNone(re.search(r"\bNone\b|nil|%s|\{|  ", w[lang]["post"]), w[lang]["post"])
                self.assertEqual(self.s.read({"text": w[lang]["post"], "lang": lang})["told"], [], w[lang]["post"])

    def test_every_format(self) -> None:
        zone, item = self.o["subjects"]["zone"][3]["key"], max(self.o["subjects"]["item"], key=lambda r: len(r["pt"]))["key"]
        for form, (_, w, h) in FORMATS.items():
            for kind, key in (("zone", zone), ("item", item)):
                im = self.draw(kind, key, form)
                self.assertEqual(im.size, (w, h))
                a = np.asarray(im).astype(int)
                green = (a[..., 1] > 200) & (a[..., 0] < 60) & (a[..., 2] < 60)
                ys, xs = np.nonzero(green)
                self.assertGreater(len(xs), 2000, f"{form} {kind}: the figure is on it")
                self.assertTrue(xs.min() > 20 and xs.max() < w - 20 and ys.min() > 20 and ys.max() < h - 20, f"{form} {kind}: inside the frame")
        bare = np.asarray(self.draw("zone", zone, "square", who=[])).astype(int)
        self.assertEqual(int(((bare[..., 1] > 200) & (bare[..., 0] < 60) & (bare[..., 2] < 60)).sum()), 0, "nobody chosen, nobody drawn")

    def test_background(self) -> None:
        zone = self.o["subjects"]["zone"][0]["key"]
        with self.assertRaises(StudioError):
            self.draw("zone", zone, "square", own=True)
        self.s.background({"data": "data:image/png;base64," + base64.b64encode(png(600, 400, (0, 0, 255, 255))).decode()})
        im = np.asarray(self.draw("zone", zone, "square", own=True, dark=0, who=[])).astype(int)
        self.assertGreater(int((im[300:360, 60:200, 2] > 200).mean() * 100), 90, "the owner's picture is behind")
        for bad in ("", "x", base64.b64encode(b"GIF89a" * 40).decode(), base64.b64encode(png(20, 20, (1, 1, 1, 255))).decode()):
            with self.assertRaises(StudioError, msg=bad[:20]):
                self.s.background({"data": bad})
        self.assertFalse(self.s.background({"drop": True})["background"])

    def test_refusals_and_words(self) -> None:
        zone = self.o["subjects"]["zone"][0]["key"]
        for kind, key in (("zone", "nowhere"), ("boss", "Nobody"), ("item", "abc"), ("item", "1"), ("x", "y")):
            with self.assertRaises(StudioError, msg=key):
                self.s.facts(kind, key)
        for more in ({"title": ""}, {"title": "x" * 61}, {"line": "y" * 221}, {"format": "poster"}, {"title": "<b>"}):
            form = more.pop("format", "square")
            with self.assertRaises(StudioError, msg=str(more)):
                self.draw("zone", zone, form, **more)
        self.assertTrue(self.s.read({"text": "Entre no level 10", "lang": "pt-BR"})["told"], "a replaced word is named")

    def test_nothing_leaves(self) -> None:
        real = socket.socket.connect
        socket.socket.connect = lambda *a: self.fail("a connection was opened")  # type: ignore[method-assign,assignment]
        try:
            self.draw("boss", self.o["subjects"]["boss"][0]["key"], "banner", lang="en")
        finally:
            socket.socket.connect = real  # type: ignore[method-assign]
        self.assertFalse(re.search(r"urllib|requests|http\.client|socket|webhook", (FORGE_DIR / "core" / "studio_store.py").read_text(encoding="utf-8")))


class PageTest(unittest.TestCase):
    def test_the_old_picture_is_not_saved(self) -> None:
        page_run.run(self, "studio_old_picture")


if __name__ == "__main__":
    unittest.main(verbosity=1)
