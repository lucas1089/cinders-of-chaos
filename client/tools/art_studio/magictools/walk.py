"""Inspect each Cinders walk separately. Never repack or modify a sheet."""
import argparse
from concurrent.futures import ThreadPoolExecutor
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
        width, height = source.size
        if layout == "w8":
            if source.size != (576, 256):
                raise ValueError("W8 needs 9 columns x 4 rows of 64px")
            cell = 64
            directions = "S N E W"
        elif width in (512, 1024) and layout != "pixellab_monsters":
            cell = width // 8
            if height != 9 * cell:
                raise ValueError("AutoSprite needs 8 columns x 9 rows")
            directions = "N E S W NE SE SW NW"
        else:
            cell = width // 4
            if (layout == "autosprite" or width not in (256, 384)
                    or height % cell or not 12 <= height // cell <= 40):
                raise ValueError("Expected PixelLab grid with 4 columns and 4-32 idle rows")
            directions = "N E S W"
        image = source.convert("RGBA")
    result = {}
    with tempfile.TemporaryDirectory() as temp:
        for d, direction in enumerate(directions.split()):
            strip = Image.new("RGBA", (cell, 8 * cell))
            for i in range(8):
                if layout == "w8":
                    x, y = (i + 1) * cell, d * cell
                else:
                    x, y = d * cell, height - (8 - i) * cell
                tile = image.crop((x, y, x + cell, y + cell))
                if tile.getchannel("A").getextrema()[1] < 128:
                    raise ValueError(f"Empty walk frame {direction} {i+1}")
                strip.paste(tile, (0, i * cell))
            filename = Path(temp) / "walk.png"
            strip.save(filename)
            args = (filename, "--grid", "1x8")
            loop = toolbox("sprite", "loop", *args)
            metrics = toolbox("sprite", "metrics", *args)
            rows = [f["ground_row"] for f in metrics["frames"]]
            result[direction] = {
                "repeats": loop["seam"]["repeats"], "quality": loop["quality"], "seam": loop["seam"]["verdict"],
                "holds": loop["holds"], "jumps": loop["jumps"],
                "ground_rows": rows, "ground_range_px": max(rows) - min(rows),
            }
    return result


def review(job):
    sheet, layout = job
    try:
        return {"directions": inspect(sheet, layout)}
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return {"error": str(error)}


def audit(folder):
    jobs = {}
    for group in ("pixellab_monsters", "autosprite", "sprgen_w8"):
        sheets = sorted((folder / group).rglob("*.png"))
        if not sheets and group != "sprgen_w8":
            raise ValueError(f"No PNG sheets in {group}")
        for sheet in sheets:
            if sheet.is_symlink() or not sheet.resolve().is_relative_to(folder.resolve()):
                raise ValueError("Expected local files inside the art directory")
            jobs[sheet.relative_to(folder).as_posix()] = (
                sheet, "w8" if group == "sprgen_w8" else group)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(zip(jobs, pool.map(review, jobs.values())))


def summarize(report):
    lines = ["## Walk review", "", "| Sheet | Inspect visually |", "|---|---|"]
    errors = 0
    for name, item in report.items():
        flags = []
        if "error" in item:
            errors += 1
            flags.append("ERROR (see JSON)")
        for direction, data in item.get("directions", {}).items():
            reasons = [data["seam"]] if data["seam"] != "smooth" else []
            for key in ("holds", "jumps"):
                if data[key]:
                    reasons.append(key)
            if reasons:
                flags.append(direction + " " + "/".join(reasons))
        safe = "".join(c if c.isalnum() or c in "/._-" else "_" for c in name)
        lines.append(f"| {safe} | {', '.join(flags) or 'OK'} |")
    lines.append(f"\n{len(report)} sheets, {errors} errors. Motion flags are advisory.")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            print("\n".join(lines), file=out)
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("sheet", type=Path, nargs="?")
    inputs.add_argument("--audit", type=Path, metavar="ART_IMPORT")
    parser.add_argument("--layout", choices=["cinders", "w8"], default="cinders")
    options = parser.parse_args()
    if options.audit:
        report = audit(options.audit)
        print(json.dumps(report, indent=2))
        raise SystemExit(int(bool(summarize(report))))
    print(json.dumps(inspect(options.sheet, options.layout), indent=2))
