"""Local integration checks using the locked packages and synthetic sheets."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("walk", ROOT / "walk.py")
walk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(walk)


class Kit(unittest.TestCase):
    def test_walk(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.png"
            for layout, size, count in [("cinders", (256, 1024), 4),
                                        ("cinders", (512, 576), 8),
                                        ("w8", (576, 256), 4)]:
                sheet = Image.new("RGBA", size)
                draw = ImageDraw.Draw(sheet)
                order = "S N E W" if layout == "w8" else "N E S W NE SE SW NW"
                for d in range(count):
                    for i in range(8):
                        x, y = ((64 * (i + 1), 64 * d) if layout == "w8"
                                else (64 * d, size[1] - 512 + 64 * i))
                        draw.rectangle((x+10+i, y+10, x+42+i, y+50+d), fill="orange")
                sheet.save(path)
                before = path.read_bytes()
                result = walk.inspect(path, layout)
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(list(result), order.split()[:count])
                for d, row in enumerate(result.values()):
                    self.assertEqual(row["ground_rows"], [50 + d] * 8)
            with self.assertRaises(ValueError):
                walk.inspect(path, "cinders")
            Image.new("RGBA", size).save(path)
            with self.assertRaisesRegex(ValueError, "Empty"):
                walk.inspect(path, "w8")

    @patch.dict("os.environ", {"GITHUB_STEP_SUMMARY": ""})
    def test_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                walk.audit(root)
            for group, size in [("pixellab_monsters", (384, 2208)),
                                ("autosprite", (1024, 1152)), ("sprgen_w8", (576, 256))]:
                (root / group).mkdir()
                Image.new("RGBA", size).save(root / group / "empty.png")
            report = walk.audit(root)
            self.assertEqual(len(report), 3)
            for row in report.values():
                self.assertIn("Empty walk frame", row["error"])
            self.assertEqual(walk.summarize(report), 3)
            flagged = {"seam": "repeat", "holds": [], "jumps": []}
            self.assertEqual(walk.summarize({"example": {"directions": {"S": flagged}}}), 0)

    def test_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "output"
            subprocess.run(["node", ROOT / "cues.cjs", folder], check=True)
            for cue in ("focus", "accept", "cancel"):
                stats = walk.toolbox("audio", "info", folder / (cue + ".wav"))
                self.assertEqual(stats["clipped_samples"], 0)
                self.assertTrue(-30 < stats["peak_db"] < -3)
                self.assertTrue(0.05 < stats["duration"] < 0.4)

    def test_palette(self):
        lines = (ROOT / "cinders.gpl").read_text().splitlines()
        self.assertEqual(lines[0], "GIMP Palette")
        self.assertEqual(len(lines[4:]), 97)
        for line in lines[4:]:
            r, g, b, family, code = line.split()
            self.assertEqual(bytes(map(int, (r, g, b))).hex(), code[1:])


if __name__ == "__main__":
    unittest.main()
