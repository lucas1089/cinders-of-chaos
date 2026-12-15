"""Rebuild the demo grids using a local SFX Lab checkout and its compiled binary."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import shutil
import subprocess
import numpy as np
from PIL import Image

NAMES = ('cinder-shower', 'chain-lightning', 'fireball')


def isolate(name, source):
    if name == 'cinder-shower':
        return source[:source.index('fn effect(')] + (
            'fn effect(ro:vec3f,rd:vec3f,time:f32)->vec3f{ return sparks(ro,rd,time); }\n')
    if name == 'chain-lightning':
        if 'var col=studio(rd);' not in source:
            raise ValueError('Unexpected Chain Lightning shader')
        return source.replace('var col=studio(rd);', 'var col=vec3f(0.0);')
    return source[:source.index('var col=fxFloor')] + 'var col=vec3f(0.0);\n' + source[source.index('    let span='):]


def cell(path):
    with Image.open(path) as image:
        rgb = np.asarray(image.convert('RGB').resize((128, 128), Image.Resampling.LANCZOS)).astype(float) / 255
    value = rgb.max(2)
    alpha = np.where(value > .48, 255, np.where(value > .045, 144, 0))
    color = rgb / np.maximum(.42, value[:, :, None]) * (.42 + .58 * value[:, :, None] ** .5)
    return np.dstack([np.where(alpha[:, :, None] > 0, color * 255, 0), alpha]).astype('uint8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('sfxlab', 'binary', 'output'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        for name in NAMES:
            src = args.sfxlab / 'effects' / name
            effect = tmp / 'effects' / name
            effect.mkdir(parents=True)
            shutil.copyfile(src / 'effect.toml', effect / 'effect.toml')
            code = isolate(name, (src / 'effect.wgsl').read_text())
            (effect / 'effect.wgsl').write_text(code)
        subprocess.run([str(args.binary.resolve()), '--root', str(tmp / 'effects'),
                        '--capture', str(tmp / 'shots'), '--pitch', '34', '--yaws', '0', '--zoom', '0.92',
                        '--times', ','.join(f'{.1 + .075 * i:.3f}' for i in range(12)), '--jobs', '1', *NAMES],
                       check=True)
        args.output.mkdir(parents=True, exist_ok=False)
        for name in NAMES:
            cells = [cell(p) for p in sorted((tmp / 'shots').glob('run-*/' + name + '/*.png'))]
            if len(cells) != 12 or len({c.tobytes() for c in cells}) != 12:
                raise ValueError('Expected 12 distinct frames for ' + name)
            grid = Image.fromarray(np.vstack([np.hstack(cells[i:i + 4]) for i in range(0, 12, 4)]))
            grid.quantize(128, method=Image.Quantize.FASTOCTREE).convert('RGBA').save(
                args.output / (name + '.png'), optimize=True)


if __name__ == '__main__':
    main()
