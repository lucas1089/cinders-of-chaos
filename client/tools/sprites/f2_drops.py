"""Build the F2 candidate in a copy of pair 121. Pixel rows are centred on the missile pivot."""
import os, struct, sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from datspr import Dat, Spr, sprite_index
from gen_effects import encode_sprite

COLORS = dict(x='100e21',d='232338',s='434962',b='697d98',h='a3c6e0',w='effbff',
              y='ffcf51',o='e97920',r='943511',a='572129',c='a05432',f='df9250',
              i='fff4ca',m='ba9066',v='55347f',p='a96bea',t='66ffe4')
IRON = """
...........xxxxxxxxxxxxxxxxxxxx
...........xwwwwwwwwwwwwwwwwwwx
xxxxxxxxxxxxhhhhhhhhhhhhhhhhhhx
xwhhhhhhhhhbbbbbbbbbbbbbbbbbbbx
.xhbbbbbbbbsssssssssssssssssssx
..xhbbbbbssdddddddddddddddddddx
...xhbssssdddddsssssssddxxxxxxx
....xxbsssdddsbbbbbbsddx.......
......xxxxxxxshhbbbsddx........
............xshhbbsdxx.........
............xshhbbssx..........
...........xshhbbbsddx.........
..........xshhbbbbbssdx........
.........xshhbbbbbbbssdx.......
.......xxhhbbbbbbbbbbssxxx.....
......xwwwwhhhhhhhhhhhhhbbx....
......xbbbssssssssssssssddx....
......xssdddddddddddddddddx....
......xxxxxxxxxxxxxxxxxxxxx....
"""
FALCON = """
...xx
...xfxx
...xifffxx
..xxcfiiffxx
..xfaccfiiffxx
..xxfcaccfiiffxx
...xcfcacccfiiffxx
...xxafcaccocfiiffx
....xcafcaaccocfiffx
....xxcafcaccoccfifx
.....xdcaafcaccoocffx
.....xxdcaaccacccocfx
xx.....xxdaaccacccccxx..xxxxx
xifxxx..xxddaacaccacaxxdsbbhsxx
.xccffxxxxssddaacacaxdsbhhhbbbx
..xddcccbbsbbssdaaxdsbhbbbbsssx
.xifccddssbbhhbssdsshbbbbdddddx
.xccddxxdsmmiiimmbbbiissdxyxxox
.xddxx..xxmiiciiiiiifiiidxxxyyox
..xx......xmciiiciciifiiidixxyox
...........xxmmciiiiciiidiiixox
.............xxmiiiciiiidiix.x
...............xxmmifiiiixx
.................xxmmxxix
..................xoyx.xx
..................xyoyxx
.................xoyxyoyx
.................xyxxxxyx
..................x.....x
"""
BONE = """
...................xxxxx
..................xwwwix
..................xwiimx
..................xwiimx
.................xwwwiixx
................xwwwiiimx
...............xwwiimmmmx
..............xwwiimxxxx
.............xwwiimx
............xwwiimx
...........xwwiimx
..........xwwiimx
.........xwwiimx
........xwwiimx
.......xwwiimx
......xwwiimx
..xxxxxwiimx
.xwwwwwiimx
.xwwiiiimx
.xmiiiiiix
..xxxwiimx
....xwiimx
....xmiimx
.....xxxx
"""
SKULL = """
....xxxxxxx
..xxwwwwwwwxx
.xwwwiiiiiwwmx
.xwwiiiiiiiimx
xwwiiiiiiiiimmx
xwiixxxixxxiimx
xiixvvxxxvvximx
xiixxtxix txxmx
.xiixxiiixximx
..xmiixxxiimx
...xiixiximx
...xmiiiiimx
...xixixixix
....xxxxxxx
""".replace('x t','xxt')

def tile(rows):
    lines = rows.strip().splitlines()
    w = max(map(len,lines))
    assert max(w,len(lines)) <= 32
    out = np.zeros((32,32,4),dtype=np.uint8)
    for y,row in enumerate(lines,(32-len(lines))//2):
        for x,c in enumerate(row,(32-w)//2):
            if c!='.':
                out[y,x] = list(bytes.fromhex(COLORS[c]+'ff'))
    return out

def records(dat):
    out = {}
    for idx, art in [(365,[IRON]),(378,[FALCON,FALCON]),(398,[BONE,SKULL])]:
        m = dat.missiles[idx-1]
        print('F2',idx,m,flush=True)
        assert m.id == idx and m.w == m.h == m.layers == 1 and m.phases >= len(art)
        for phase, rows in enumerate(art):
            sid = m.sprites[sprite_index(m,0,0,phase=phase)]
            assert sid and sid not in out, (idx,phase,sid)
            # Phase 0 faces east, phase 1 faces west. Mirror around the tile centre.
            cel = tile(rows)
            out[sid] = np.fliplr(cel).copy() if idx == 378 and phase == 1 else cel
    for group in (dat.items,dat.outfits,dat.effects,dat.missiles):
        for obj in group:
            if group is dat.missiles and obj.id in (365,378,398):
                continue
            assert all(out.keys().isdisjoint(g[8]) for g in obj.groups), obj
    return out

def build(dat_path, src_path, dest):
    dat = Dat(dat_path)
    cells = records(dat)
    src = Spr(src_path)
    if not src.alpha or not src.u32count or max(cells) > src.count:
        raise ValueError('incompatible SPR')
    with open(dest, 'xb') as f:
        with open(src_path, 'rb') as old:
            shutil.copyfileobj(old, f, 2**20)
        for sid, tile in sorted(cells.items()):
            addr = f.seek(0, os.SEEK_END)
            f.write(encode_sprite(tile))
            f.seek(8 + 4 * (sid - 1))
            f.write(struct.pack('<I', addr))
    spr = Spr(dest)
    changed = set((np.flatnonzero(src.offs != spr.offs) + 1).tolist())
    if changed != set(cells) or any(not np.array_equal(t, spr.sprite(s)) for s, t in cells.items()):
        raise ValueError('sprite round-trip failed')
    print('F2 drops verified', len(changed))
if __name__ == '__main__':
    build(*sys.argv[1:])
