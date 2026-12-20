#!/usr/bin/env python3
"""Offline tests for the vendored nb3-pixel-character-craft Python toolchain (CC0/MIT)."""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PYTHON = sys.executable


def make_synthetic_2x4(path, gw=180, gh=135, scale=8):
    """Build a crisp synthetic 4:3 2x4 sprite sheet on #FF00FF matching studio_64 slot centers."""
    canvas = np.zeros((gh, gw, 3), dtype=np.uint8)
    canvas[..., 0] = 255
    canvas[..., 2] = 255
    centers = (23, 68, 113, 158)
    row_base_y = (60, 127)
    for r, by in enumerate(row_base_y):
        for c, cx in enumerate(centers):
            bob = -1 if (r * 4 + c) % 2 == 1 else 0
            # simple humanoid silhouette with dark outline and distinct body/legs
            for y in range(by - 50 + bob, by + 1):
                for x in range(cx - 8, cx + 9):
                    if 0 <= y < gh and 0 <= x < gw:
                        if y == by - 50 + bob or y == by or x in (cx - 8, cx + 8):
                            canvas[y, x] = (12, 10, 14)
                        elif y < by - 32 + bob:
                            canvas[y, x] = (46, 48, 60)
                        elif y < by - 10 + bob:
                            canvas[y, x] = (220, 96, 32) if (y == by - 22 + bob) else (36, 38, 48)
                        else:
                            # alternate left/right stride
                            leg = ((r * 4 + c) % 2 == 0 and x < cx) or ((r * 4 + c) % 2 == 1 and x > cx)
                            if leg and abs(x - cx) >= 2:
                                canvas[y, x] = (72, 52, 40)
    up = np.repeat(np.repeat(canvas, scale, axis=0), scale, axis=1)
    Image.fromarray(up, mode='RGB').save(path)


def main():
    with tempfile.TemporaryDirectory(prefix='nb3-test-') as tmp:
        raw = os.path.join(tmp, 'hero_S_2x4.png')
        strips = os.path.join(tmp, 'strips')
        out = os.path.join(tmp, 'out')
        os.makedirs(strips)
        os.makedirs(out)
        make_synthetic_2x4(raw)

        # 1. Extract all 3 canonical topdown4 directions from synthetic 2x4 cards
        for d in ('S', 'E', 'N'):
            dst = os.path.join(strips, f'hero_{d}_2x4.png')
            res = subprocess.run(
                [PYTHON, '-I', os.path.join(HERE, 'extract_nb3_strip.py'),
                 '--input', raw, '--archetype', 'studio_64', '--output', dst],
                capture_output=True, text=True, check=False,
            )
            assert res.returncode == 0, f'extract {d} failed: {res.stdout}\n{res.stderr}'
            with Image.open(dst) as im:
                assert im.size == (64 * 8, 64), f'unexpected strip size {im.size}'
                assert im.mode == 'RGBA'

        # 2. Assemble topdown4 sheet and verify emitted metadata JSON
        sheet = os.path.join(out, 'hero_walk.png')
        meta_path = os.path.join(out, 'hero_walk.meta.json')
        res = subprocess.run(
            [PYTHON, '-I', os.path.join(HERE, 'assemble_sheet.py'),
             '--perspective', 'topdown4', '--archetype', 'studio_64',
             '--input-dir', strips, '--prefix', 'hero',
             '--output', sheet, '--emit-meta'],
            capture_output=True, text=True, check=False,
        )
        assert res.returncode == 0, f'assemble failed: {res.stdout}\n{res.stderr}'
        with Image.open(sheet) as im:
            assert im.size == (64 * 8, 64 * 4), f'unexpected sheet size {im.size}'
        assert os.path.isfile(meta_path), 'metadata JSON was not emitted'
        meta = json.load(open(meta_path, encoding='utf-8'))
        assert meta.get('rows') == ['S', 'E', 'N', 'W'] and meta.get('cols') == 8, f'bad meta: {meta}'
        assert meta.get('cellSize') == [64, 64], f'bad cellSize meta: {meta}'
        assert meta.get('qc', {}).get('pass') is True, f'qc failed: {meta.get("qc")}'

        # 3. Verify custom quadruped rig generation compiles with zero clips
        rig_dir = os.path.join(tmp, 'rig')
        res = subprocess.run(
            [PYTHON, '-I', os.path.join(HERE, 'build_quad_mannequins.py'),
             '--preset', 'dog_shiba', '--name', 'hound_test',
             '--body-length', '1.08', '--leg-length', '0.92',
             '--out-dir', rig_dir],
            capture_output=True, text=True, check=False,
        )
        assert res.returncode == 0, f'build_quad_mannequins failed: {res.stdout}\n{res.stderr}'
        assert os.path.isdir(os.path.join(rig_dir, 'cards')), 'custom rig cards folder missing'
        assert len(os.listdir(os.path.join(rig_dir, 'cards'))) > 0, 'no rig cards generated'

        # 4. Verify Cinders oblique 64x64 mannequin generation, extraction, and non-mirrored assembly
        obl_dir = os.path.join(tmp, 'oblique')
        res = subprocess.run(
            [PYTHON, '-I', os.path.join(HERE, 'build_cinders_oblique_mannequins.py'),
             '--out-dir', obl_dir],
            capture_output=True, text=True, check=False,
        )
        assert res.returncode == 0, f'build_cinders_oblique_mannequins failed: {res.stdout}\n{res.stderr}'
        obl_metrics = json.load(open(os.path.join(obl_dir, 'mannequin_metrics.json'), encoding='utf-8'))
        for d in ('S', 'E', 'N', 'W'):
            wm = obl_metrics['walk'][d]
            assert 14.0 <= wm['lean'] <= 25.0, f'walk {d} lean out of range: {wm}'
            assert 122.0 <= wm['axis_deg'] <= 146.0, f'walk {d} axis out of range: {wm}'
            assert wm['clip_frames'] == 0, f'walk {d} clipped: {wm}'
            im_m = obl_metrics['idle'][d]
            assert 14.0 <= im_m['lean'] <= 25.0, f'idle {d} lean out of range: {im_m}'
            assert im_m['clip_frames'] == 0, f'idle {d} clipped: {im_m}'

        obl_strips = os.path.join(tmp, 'obl_strips')
        obl_idle_strips = os.path.join(tmp, 'obl_idle_strips')
        os.makedirs(obl_strips)
        os.makedirs(obl_idle_strips)
        for d in ('S', 'E', 'N', 'W'):
            card_w = os.path.join(obl_dir, 'cards', f'ref2_walk_{d}_2x4.png')
            dst_w = os.path.join(obl_strips, f'cult_{d}_2x4.png')
            res = subprocess.run(
                [PYTHON, '-I', os.path.join(HERE, 'extract_nb3_strip.py'),
                 '--input', card_w, '--archetype', 'cinders_oblique_64', '--output', dst_w],
                capture_output=True, text=True, check=False,
            )
            assert res.returncode == 0, f'extract oblique walk {d} failed: {res.stdout}\n{res.stderr}'
            card_i = os.path.join(obl_dir, 'cards', f'ref2_idle_{d}_1x4.png')
            dst_i = os.path.join(obl_idle_strips, f'cult_{d}.png')
            res = subprocess.run(
                [PYTHON, '-I', os.path.join(HERE, 'extract_nb3_strip.py'),
                 '--input', card_i, '--archetype', 'cinders_oblique_64', '--layout', '1x4', '--output', dst_i],
                capture_output=True, text=True, check=False,
            )
            assert res.returncode == 0, f'extract oblique idle {d} failed: {res.stdout}\n{res.stderr}'

        obl_sheet = os.path.join(out, 'cult_oblique_walk.png')
        obl_meta_path = os.path.join(out, 'cult_oblique_walk.meta.json')
        res = subprocess.run(
            [PYTHON, '-I', os.path.join(HERE, 'assemble_sheet.py'),
             '--perspective', 'oblique4', '--archetype', 'cinders_oblique_64',
             '--input-dir', obl_strips, '--prefix', 'cult',
             '--output', obl_sheet, '--emit-meta'],
            capture_output=True, text=True, check=False,
        )
        assert res.returncode == 0, f'assemble oblique4 failed: {res.stdout}\n{res.stderr}'
        obl_meta = json.load(open(obl_meta_path, encoding='utf-8'))
        assert obl_meta.get('rows') == ['S', 'E', 'N', 'W'], f'bad oblique rows: {obl_meta}'
        assert obl_meta.get('qc', {}).get('pass') is True, f'oblique qc failed: {obl_meta.get("qc")}'

        # Check oblique lean survived extraction & assembly on all 4 rows
        arr = np.array(Image.open(obl_sheet).convert('RGBA'))
        for r_idx, d in enumerate(('S', 'E', 'N', 'W')):
            f0 = arr[r_idx * 64:(r_idx + 1) * 64, 0:64]
            m = f0[..., 3] > 0
            ys, xs = np.where(m)
            cm = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            k = max(1, cm.shape[0] // 4)
            cxs = np.arange(cm.shape[1])
            ln = float((cm[-k:].sum(0) * cxs).sum() / cm[-k:].sum() - (cm[:k].sum(0) * cxs).sum() / cm[:k].sum())
            assert 14.0 <= ln <= 25.0, f'assembled oblique row {d} lost lean: {ln}'

        obl_idle_sheet = os.path.join(out, 'cult_oblique_idle.png')
        res = subprocess.run(
            [PYTHON, '-I', os.path.join(HERE, 'assemble_sheet.py'),
             '--perspective', 'oblique4_idle', '--archetype', 'cinders_oblique_64',
             '--input-dir', obl_idle_strips, '--prefix', 'cult',
             '--output', obl_idle_sheet, '--emit-meta'],
            capture_output=True, text=True, check=False,
        )
        assert res.returncode == 0, f'assemble oblique4_idle failed: {res.stdout}\n{res.stderr}'
        with Image.open(obl_idle_sheet) as im:
            assert im.size == (64 * 4, 64 * 4), f'unexpected oblique idle size {im.size}'

    print('nb3_tools_test: ok')


if __name__ == '__main__':
    main()
