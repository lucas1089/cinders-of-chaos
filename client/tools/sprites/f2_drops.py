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

# Ring pommel, cord wrapping and a double-edged, tapered steel blade. Points east.
KUNAI = """
..............xx
..............xwxxx
.............xxhwwwxxx
..xxxx.......xihhhhwwwxxx
.xwhbhxxxxxxxxyhhhhhhhwwwxxx
xwbxxbxorororxyhbbbbbbbhhhhhxxx
xhxxxhxfcccccxybbbbbbbbbbbbbbhhx
xbhxxbxrororoxyssssssssssbbbxxx
.xbbbsxxxxxxxxyddddddsssbxxx
..xxxx.......xosdddddxxxx
.............xxssdxxx
..............xsxx
..............xx
"""

def cage(phase):
    # Two serrated elliptical conductors and eight independently arcing bars.
    from PIL import Image, ImageDraw
    import math, random
    rng = random.Random(34600+phase)
    im = Image.new('RGBA',(96,96))
    draw = ImageDraw.Draw(im)
    paths = []
    def ring(y,theta):
        return (round(47.5+40*math.cos(theta)),round(y+13*math.sin(theta)))
    for h in [17,79]:
        pts=[]
        for n in range(48):
            x,y=ring(h,n*math.pi/24)
            pts.append((x,y+(rng.randint(-2,2) if n%3 else 0)))
        paths.append(pts+[pts[0]])
    pins=[]
    for n in range(8):
        a=(n+.5)*math.pi/4
        x,y=ring(17,a)
        pins.extend([(x,y),(x,y+62)])
        pts=[(x,y)]
        for j in range(1,10):
            off=rng.choice([-1,1])*rng.randint(1,5)
            pts.append((x+off,y+6*j+rng.randint(-1,1)))
            if j in (3,7):
                pts.append((x-off//2,y+6*j-1))
        pts.append((x,y+62))
        paths.append(pts)
    for width,tint in [(7,(39,50,255,62)),(4,(34,102,255,164)),(2,(62,226,255,245)),(1,(244,255,255,255))]:
        for pts in paths:
            draw.line(pts,tint,width=width)
    for x,y in pins:
        draw.polygon([(x,y-4),(x+3,y),(x,y+4),(x-3,y)],(104,248,255,255))
        draw.line((x-1,y,x+1,y),'white')
        draw.line((x,y-2,x,y+2),'white')
    arr=np.array(im)
    if phase in (0,9):
        arr[:,:,3]//=2
    return arr

def add_effects(dat,src,cells):
    from datspr import render_thing
    from PIL import Image
    # Media pair only. The active rune uses 8166. Use its idle 3x3 backing
    # strip so the DAT, phase timing and all equipment stay untouched.
    # Pick the most complete, unshared legacy backing strip. Blank
    # cells in the DAT have no address and cannot take a replacement.
    from collections import Counter
    pool = [9442,9440,9441,9450,9460,9469,9443,9444,9445,9459,9323,9332,9334,9379,9389,9398,9506,9522,9523,9527,9581,9635,9646,9660,9661,9699,9708]
    used=Counter(s for group in (dat.items,dat.outfits,dat.effects,dat.missiles)
                 for obj in group for g in obj.groups for s in g[8] if s)
    def quality(obj):
        if obj.w!=3 or obj.h!=3 or obj.px*obj.py*obj.pz*obj.layers!=1:
            return -1
        complete=sum(all(used[s]==1 for s in obj.sprites[i:i+9]) for i in range(0,len(obj.sprites),9))
        return 100*min(complete,10)-abs(obj.phases-10)
    grid=max((dat.effects[n-1] for n in pool),key=quality)
    print('F2 cage coverage',quality(grid),flush=True)
    assert quality(grid)>0
    if len(sys.argv)==5:
        import re
        ids=Path(sys.argv[4]).read_text()
        key=re.search(r'(nsf_\w+) = \{id = '+str(grid.id)+r',',ids)[1]
        fx=Path(sys.argv[4]).with_name('chaos_new_spell_fx.lua')
        fx.write_text(fx.read_text().replace('C.ids().effects.nsf_mystic_rune_energy','C.ids().effects.'+key))
    focus=dat.effects[9528-1]
    swords=dat.effects[8303-1]
    print('F2 effects',grid,focus,swords,flush=True)
    assert grid.w==grid.h==3 and focus.w==focus.h==1
    def put(obj,k,arr):
        for y in range(obj.h):
            for x in range(obj.w):
                sid=obj.sprites[sprite_index(obj,phase=k,ww=obj.w-1-x,hh=obj.h-1-y)]
                if not sid or used[sid]!=1: continue
                assert sid not in cells,(obj,k,sid)
                cells[sid]=arr[32*y:32*y+32,32*x:32*x+32].copy()
    for k in range(grid.phases):
        if all(used[s]==1 for s in grid.sprites[k*9:k*9+9]):
            put(grid,k,cage(k))
        else:
            put(grid,k,np.zeros((96,96,4),dtype=np.uint8))
    # Crossed gold swords. Pin the crossing to the outfit, never to a
    # changing per-frame bounding box (sparks move independently).
    from PIL import ImageDraw
    for k in range(focus.phases):
        cel=Image.new('RGBA',(32,32))
        pen=ImageDraw.Draw(cel)
        for sign in (1,-1):
            def point(a,b=0):
                return (11+sign*(a+b),21-a+b)
            def line(a,b,c,d,color,width):
                pen.line([point(a,b),point(c,d)],color,width=width)
            gold='#ffcf4a'
            pen.polygon([point(-3,-2),point(6,-2),point(10,0),point(6,2),point(-3,2)],'#392335')
            pen.polygon([point(-3,-1),point(6,-1),point(9,0),point(6,1),point(-3,1)],gold)
            line(-3,0,8,0,'#fffce2',1)
            line(-3,1,5,1,'#d78021',1)
            line(-8,0,-4,0,'#22162c',4)
            line(-8,0,-4,0,'#bf571c',2)
            line(-4,-3,-4,3,'#22162c',4)
            line(-4,-3,-4,3,gold,2)
            line(-8,-1,-8,1,gold,2)
        for x,y in [(3,13),(19,13),(11,21)]:
            if (k+x)%4<2:
                pen.line((x-2,y,x+2,y),'white')
                pen.line((x,y-2,x,y+2),'white')
        if k==focus.phases-1:
            cel.putalpha(cel.getchannel('A').point(lambda v:v//2))
        put(focus,k,np.array(cel))
    for group in (dat.items,dat.outfits,dat.effects,dat.missiles):
        for obj in group:
            if obj is grid or obj is focus or group is dat.missiles and obj.id in (365,378,389,398):
                continue
            assert all(cells.keys().isdisjoint(g[8]) for g in obj.groups), obj

def records(dat):
    out = {}
    for idx, art in [(365,[IRON]),(378,[FALCON,FALCON]),(389,[KUNAI]),(398,[BONE,SKULL])]:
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
            if group is dat.missiles and obj.id in (365,378,389,398):
                continue
            assert all(out.keys().isdisjoint(g[8]) for g in obj.groups), obj
    return out

def build(dat_path, src_path, dest):
    dat = Dat(dat_path)
    cells = records(dat)
    src = Spr(src_path)
    add_effects(dat,src,cells)
    if not src.alpha or not src.u32count or max(cells) > src.count:
        raise ValueError('incompatible SPR')
    with open(dest, 'xb') as f:
        with open(src_path, 'rb') as old:
            shutil.copyfileobj(old, f, 2**20)
        for sid, tile in sorted(cells.items()):
            addr = f.seek(0, os.SEEK_END)
            record=encode_sprite(tile)
            if record:
                f.write(record)
            else:
                addr=0
            f.seek(8 + 4 * (sid - 1))
            f.write(struct.pack('<I', addr))
    spr = Spr(dest)
    changed = set((np.flatnonzero(src.offs != spr.offs) + 1).tolist())
    if changed != set(cells) or any(not np.array_equal(t, spr.sprite(s)) if t.any() else spr.sprite(s) is not None for s, t in cells.items()):
        raise ValueError('sprite round-trip failed')
    print('F2 drops verified', len(changed))
if __name__ == '__main__':
    build(*sys.argv[1:4])
