"""Create CSV and HD assets for a disposable client. No network or credentials."""
import argparse
import csv
from pathlib import Path
import sys
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[2] / 'client/tools/sprites'
sys.path.insert(0, str(TOOLS))
import walk_sheet as walk


def convert(strip):
    if strip.size != (576, 256):
        raise ValueError('Expected the 4-direction 64px W8 strip.png (576x256)')
    pixels = np.asarray(strip.convert('RGBA'))
    out = walk.to_engine(pixels, walk.parse_order('snew'), 9)
    frames = out.reshape(9, 64, 4, 64, 4).transpose(2, 0, 1, 3, 4)
    for direction, group in enumerate(frames):
        for frame in group:
            if not np.any(frame[:, :, 3] > 0):
                raise ValueError('Empty W8 frame')
            if direction in (1, 2) and not 9 <= walk.lean(frame) <= 26:
                raise ValueError('Review oblique angle before importing')
    return Image.fromarray(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output', type=Path)
    ap.add_argument('--strip', type=Path, help='Owned Sprgen W8 export, already aligned for displacement 6')
    args = ap.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    if args.strip:
        sheet = convert(Image.open(args.strip))
    else:
        # Round-trip the original body layer through Sprgen's W8 strip layout.
        body = np.asarray(Image.open(TOOLS / 'art_import/class_redraw/warborn.png').convert('RGBA'))[:, :256]
        frames = body.reshape(9, 64, 4, 64, 4).transpose(2, 0, 1, 3, 4)
        strip = frames[[2, 0, 1, 3]].transpose(0, 2, 1, 3, 4).reshape(256, 576, 4)
        sheet = convert(Image.fromarray(strip))
        if not np.array_equal(np.asarray(sheet), body):
            raise ValueError('W8 round-trip changed the artwork')
    sheet.save(out / 'pilot.png')
    with (out / 'pilot.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow('key cat kind name atlas x y w h patterns phases flags mode server_id extra'.split())
        w.writerow(['pilot', 'outfit', 'class', 'Pilot', 'pilot', 0, 0, 2, 2, 4, '1+8',
                    'displacement:6:6', 'replace', '',
                    'gtypes=0+1|layers=1|addons=1|mounts=1|exact=64+64|walk_ms=100|anim1=0:0:0|look=1551'])
    for key in ('fireball', 'chain-lightning', 'cinder-shower'):
        image = Image.open(HERE / (key + '.png')).convert('RGBA')
        if image.size != (512, 384) or not set(np.unique(np.asarray(image)[:, :, 3])) <= {0, 144, 255}:
            raise ValueError('Bad HD grid or alpha: ' + key)
        image.save(out / (key + '.png'))


if __name__ == '__main__':
    main()
