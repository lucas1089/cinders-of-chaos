"""Inspect each Cinders walk separately. Never repack or modify a sheet."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parent
CLI = ROOT / "node_modules/@ludoai/cli/dist/cli.js"


def toolbox(*args):
    env = dict(os.environ, LUDO_OFFLINE="1", LUDO_AUTO_UPDATE="0", LUDO_TELEMETRY="0")
    return json.loads(subprocess.check_output(
        ["node", CLI, "toolbox", *args, "--json"], env=env, timeout=30))


def inspect(sheet, layout):
    with Image.open(sheet) as source:
        if source.format != "PNG":
            raise ValueError("Expected PNG")
        if layout == "w8":
            if source.size != (576, 256):
                raise ValueError("W8 needs 9 columns x 4 rows of 64px")
            frame = lambda d, i: (i + 1, d)
        else:
            if source.size not in ((256, 1024), (512, 576)):
                raise ValueError("Expected 4x16 or 8x9 Cinders grid of 64px")
            frame = lambda d, i: (d, source.height // 64 - 8 + i)
        image = source.convert("RGBA")
    directions = "S N E W" if layout == "w8" else "N E S W NE SE SW NW"
    result = {}
    with tempfile.TemporaryDirectory() as temp:
        for d, direction in enumerate(directions.split()[:4 if layout == "w8" else image.width // 64]):
            strip = Image.new("RGBA", (64, 512))
            for i in range(8):
                x, y = (v * 64 for v in frame(d, i))
                tile = image.crop((x, y, x + 64, y + 64))
                if tile.getchannel("A").getextrema()[1] < 128:
                    raise ValueError(f"Empty walk frame {direction} {i+1}")
                strip.paste(tile, (0, i * 64))
            filename = Path(temp) / "walk.png"
            strip.save(filename)
            args = (filename, "--grid", "1x8")
            loop = toolbox("sprite", "loop", *args)
            metrics = toolbox("sprite", "metrics", *args)
            rows = [f["ground_row"] for f in metrics["frames"]]
            result[direction] = {
                "quality": loop["quality"], "seam": loop["seam"]["verdict"],
                "holds": loop["holds"], "jumps": loop["jumps"],
                "ground_rows": rows, "ground_range_px": max(rows) - min(rows),
            }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--layout", choices=["cinders", "w8"], default="cinders")
    options = parser.parse_args()
    print(json.dumps(inspect(options.sheet, options.layout), indent=2))
