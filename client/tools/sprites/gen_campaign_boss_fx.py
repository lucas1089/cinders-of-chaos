#!/usr/bin/env python3
"""The effect layers of the seven act bosses of the campaign (O981; client/MANIFEST.md "Act boss effect layers (O981)"; server/README.md
"Act boss effect layers (O981)"). CLAUDE.md "Monster art": effects are code layers, not drawn into the body.

    python3 -I gen_campaign_boss_fx.py check                  # the table, the shaders and both Lua lists are what the art and words give
    python3 -I gen_campaign_boss_fx.py write                  # measure the art, write the table, the shaders and the Lua lists
    python3 -I gen_campaign_boss_fx.py preview OUT.mp4 --dat D --spr S   # every boss of the pair with its layer on a pair floor (never committed)

What it makes. One outfit shader a boss and one more a fight phase that turns the accent (Caelith: phase 2 holy, phase 3 void), the
mechanism of the Chaos outfit shaders (game_chaosshaders registers them by name, the server sets `lookShader` on the monster, shaders.xml
names the id; nemesis.lua does the same for its Heartblood shader). The outfits of pair 120 stay as they are. Each shader:
  pulse     the accent pixels (saturation >= S_MIN and value >= V_MIN: on a dark low-key body only the accent is that bright) brighten
            and dim by PULSE over PERIOD s, the idle loop of the boss (4 phases of 300 ms)
  particles a theme by the boss's words (art_import/campaign_bosses_words.csv, the accent sentence): ember rises (fire, flame, molten,
            gold, scarlet), frost falls (frost, ice, snow), plague drips (drip, bile, plague), void sways up (violet, void, shadow); in
            the accent colour measured on the art (the pixels of the accent's hue across every frame), a light head and a darker tail
            (void: a nearly white head and a tail of the accent itself, THEME_LOOK)
  alpha     the body keeps its own alpha (hard, 0 or 255); a particle beside the body is drawn at alpha 255 (head) or 144 (tail) on a
            transparent pixel with the body within NEAR px; nothing else is written outside the body, so alpha is 0, 144 or 255 only
  phase     a fight phase turns the accent hue (the accent pixels and the particles) to the phase element's hue (ELEMENT_TURN), read
            from boss_mechanics_config.lua `phases` of the boss; the server swaps the shader when the fight enters the phase
Generated: art_import/campaign_boss_fx.csv (key, phase, shader, id, element, theme, accent hue and colour, turn, share of accent
pixels), client/overlay/data/shaders/chaos_outfit_boss_*.frag (from TEMPLATE), client/overlay/modules/game_chaosshaders/bossfxlist.lua
(the client's registration list) and server/data/lib/chaos_campaign_boss_fx.lua (name -> phase -> shader id; the pair gate 120).
Shader ids FIRST_ID.. in shaders.xml (server/tools/install_outfits.py reads the server list). Needs numpy and Pillow (the fx venv) for
`write` and the art half of `check`; `preview` needs ffmpeg and the pair 120 (its outfits 3766-3772).
"""
import colorsys
import csv
import io
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_campaign_bosses as B  # noqa: E402

REPO = B.REPO
ART = B.ROOT
WORDS = B.WORDS
TABLE = os.path.join(B.ART, 'campaign_boss_fx.csv')
SHADER_DIR = os.path.join(REPO, 'client', 'overlay', 'data', 'shaders')
CLIENT_LIST = os.path.join(REPO, 'client', 'overlay', 'modules', 'game_chaosshaders', 'bossfxlist.lua')
SERVER_LIST = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_campaign_boss_fx.lua')
MECH = os.path.join(REPO, 'server', 'data', 'scripts', 'chaos', 'boss_mechanics_config.lua')
PAIR = B.PAIR                       # 120: the bosses wear outfits 3766-3772 from this pair
FIRST_ID = 27                       # shaders.xml: 1-17 base, 18 ember_pixent, 19-24 cosmetics, 25-26 season pass
HEADER = ['key', 'phase', 'shader', 'id', 'element', 'theme', 'hue', 'accent', 'turn', 'share']
S_MIN, V_MIN = 0.45, 0.35           # an accent pixel (the shader and the measure use the same rule)
PULSE = 0.35                        # brightness swing of the accent pixels
PERIOD = 1.2                        # s: the idle loop (4 x 300 ms)
NEAR = 4                            # px: a particle on a transparent pixel needs the body this close (same 32 px tile)
BAND = 0.07                         # hue distance from the words' colour that counts as the accent when it is measured
# the colour word of the accent sentence -> its hue (0..1); the longest word that is in the sentence wins
COLOUR_HUE = (
    ('yellow-green', 0.20), ('blue-white', 0.58), ('pale blue', 0.58), ('scarlet', 0.99), ('violet', 0.78),
    ('orange', 0.07), ('golden', 0.12), ('gold', 0.12), ('green', 0.33), ('blue', 0.60), ('red', 0.99),
)
# the particle theme of the accent sentence: the first rule with a word in it (CLAUDE.md: ember rises, frost falls, plague drips,
# void sways up)
THEME_WORDS = (
    ('drip', ('drip', 'bile', 'plague', 'venom')),
    ('frost', ('frost', 'ice', 'snow', 'rime')),
    ('void', ('void', 'violet', 'shadow')),
    ('ember', ('fire', 'flame', 'molten', 'ember', 'gold', 'scarlet', 'lava')),
)
# a fight phase element -> (hue of the turned accent, saturation factor, particle theme); fire keeps the boss's own
ELEMENT_TURN = {
    'holy': (0.14, 0.45, 'ember'),
    'death': (0.78, 1.0, 'void'),
    'void': (0.78, 1.0, 'void'),
    'energy': (0.55, 1.0, 'ember'),
    'ice': (0.55, 0.6, 'frost'),
    'earth': (0.25, 1.0, 'drip'),
}
# theme -> (rise 1 / fall -1, speed in loops a second, sway px, tail px, density threshold)
THEMES = {
    'ember': (1, 0.22, 0.0, 2, 0.78),
    'frost': (-1, 0.12, 1.0, 1, 0.80),
    'drip': (-1, 0.30, 0.0, 2, 0.84),
    'void': (1, 0.14, 1.4, 2, 0.56),
}
# theme -> (head: share of the way from the accent to white, tail: factor on the accent, size: px wide and px long of the head). A
# one-pixel violet mote on a dark robe hardly shows (Velkara, owner 2026-12-11): the void mote is 2 x 2, its head nearly white lavender,
# its tail the accent itself; the others keep 0.55 / 0.7 / 1
THEME_LOOK = {
    'ember': (0.55, 0.7, 1),
    'frost': (0.55, 0.7, 1),
    'drip': (0.55, 0.7, 1),
    'void': (0.78, 1.0, 2),
}
# the void look of the first O981 commit (one pixel, 0.55 / 0.7, density 0.70): only the preview's before / after of Velkara reads it
VOID_FIRST = ((1, 0.14, 1.4, 1, 0.70), (0.55, 0.7, 1))


# ---------------------------------------------------------------------------------------------------- words and config
def words():
    """[(key, monster, description)] of art_import/campaign_bosses_words.csv"""
    with open(WORDS, newline='', encoding='utf-8') as f:
        return [(r['key'], r['monster'], r['description']) for r in csv.DictReader(f)]


def accent_sentence(desc):
    """the part of the words after "one saturated accent:" up to the next sentence of shading (the accent's own words)"""
    m = re.search(r'one saturated accent:\s*(.*)', desc)
    text = m.group(1) if m else desc
    return text.split('hue-shifted')[0].lower()


def colour_hue(desc):
    s = accent_sentence(desc)
    for w, h in sorted(COLOUR_HUE, key=lambda x: -len(x[0])):
        if w in s:
            return w, h
    raise ValueError('no colour word in the accent sentence: %r' % s[:80])


def theme_of(desc):
    s = accent_sentence(desc)
    first = s.split(',')[0]
    for th, ws in THEME_WORDS:
        if any(w in first for w in ws):
            return th
    for th, ws in THEME_WORDS:
        if any(w in s for w in ws):
            return th
    return 'ember'


def mech_phases(key, path=MECH):
    """the elements of the boss's fight phases 2.. in boss_mechanics_config.lua (`phases = {{at, element, ...}, ...}`), [] when none"""
    text = open(path, encoding='utf-8').read()
    m = re.search(r'\["%s"\]\s*=\s*\{' % re.escape(key), text)
    if not m:
        return []
    nxt = re.search(r'\n\t\t\["[^"]+"\]\s*=\s*\{', text[m.end():])
    block = text[m.end():m.end() + (nxt.start() if nxt else len(text))]
    p = re.search(r'\n\t\t\tphases = \{(.*?)\n\t\t\t\}', block, re.S)
    if not p:
        return []
    return re.findall(r'\{at = [\d.]+, element = "(\w+)"', p.group(1))


# ---------------------------------------------------------------------------------------------------- measure
def hue_dist(a, b):
    d = abs(a - b) % 1.0
    return min(d, 1.0 - d)


def frames_of(key, root=None):
    """every committed frame of the boss (idle and walk, four directions) as RGBA arrays"""
    import numpy as np
    from PIL import Image
    base = os.path.join(root or ART, key)
    out = []
    for grp in ('idle', 'walk'):
        for d in ('north', 'east', 'south', 'west'):
            gd = os.path.join(base, grp, d)
            if not os.path.isdir(gd):
                continue
            for fn in sorted(os.listdir(gd)):
                if fn.endswith('.png'):
                    out.append(np.array(Image.open(os.path.join(gd, fn)).convert('RGBA')))
    return out


def measure(key, nominal, root=None):
    """(hue centre, (r, g, b), share of the body's pixels that are accent) of the accent pixels whose hue is within BAND of the words'
    colour, over every frame; the colour is the mean of the brighter half"""
    import numpy as np
    fr = frames_of(key, root)
    if not fr:
        raise ValueError('%s: no frames under art_import/campaign_bosses' % key)
    px = np.concatenate([f[f[..., 3] > 127][:, :3] for f in fr]).astype(float) / 255
    mx, mn = px.max(1), px.min(1)
    s = np.where(mx > 0, (mx - mn) / (mx + 1e-9), 0)
    acc = (s >= S_MIN) & (mx >= V_MIN)
    hs = np.array([colorsys.rgb_to_hsv(*c)[0] for c in px[acc]]) if acc.any() else np.zeros(0)
    near = np.array([hue_dist(h, nominal) <= BAND for h in hs], bool)
    sel = px[acc][near]
    if len(sel) < 5:
        sel, hsel = px[acc], hs
    else:
        hsel = hs[near]
    ang = hsel * 2 * math.pi
    centre = (math.atan2(np.sin(ang).mean(), np.cos(ang).mean()) / (2 * math.pi)) % 1.0
    v = sel.max(1)
    bright = sel[v >= np.median(v)]
    rgb = tuple(int(round(x * 255)) for x in bright.mean(0))
    return round(centre, 3), rgb, round(float(acc.sum()) / len(px), 4)


def turn_rgb(rgb, shift, satmul):
    h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in rgb])
    r, g, b = colorsys.hsv_to_rgb((h + shift) % 1.0, min(1.0, s * satmul), v)
    return tuple(int(round(x * 255)) for x in (r, g, b))


def shader_name(key, phase):
    return 'chaos_boss_%s' % key if phase == 1 else 'chaos_boss_%s_p%d' % (key, phase)


def rows(root=None):
    """the table rows measured from the art, the words and the fight phases, in act order then phase order"""
    out = []
    sid = FIRST_ID
    for key, monster, desc in words():
        word, nominal = colour_hue(desc)
        centre, rgb, share = measure(key, nominal, root)
        theme = theme_of(desc)
        out.append({'key': key, 'phase': '1', 'shader': shader_name(key, 1), 'id': str(sid), 'element': 'own', 'theme': theme,
                    'hue': '%.3f' % centre, 'accent': '%02x%02x%02x' % rgb, 'turn': '0.000:1.00', 'share': '%.4f' % share})
        sid += 1
        for i, el in enumerate(mech_phases(monster.lower())):
            if el not in ELEMENT_TURN:
                continue
            th, sm, them = ELEMENT_TURN[el]
            shift = round(((th - centre + 0.5) % 1.0) - 0.5, 3)
            out.append({'key': key, 'phase': str(i + 2), 'shader': shader_name(key, i + 2), 'id': str(sid), 'element': el, 'theme': them,
                        'hue': '%.3f' % centre, 'accent': '%02x%02x%02x' % turn_rgb(rgb, shift, sm), 'turn': '%.3f:%.2f' % (shift, sm),
                        'share': '%.4f' % share})
            sid += 1
    return out


def read_table(path=TABLE):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def table_text(rs):
    b = io.StringIO()
    w = csv.DictWriter(b, HEADER, lineterminator='\n')
    w.writeheader()
    for r in rs:
        w.writerow(r)
    return b.getvalue()


# ---------------------------------------------------------------------------------------------------- the shader
def rgb3(hexs):
    return tuple(int(hexs[i:i + 2], 16) / 255 for i in (0, 2, 4))


def head_tail(row):
    a = rgb3(row['accent'])
    lift, tmul, _size = THEME_LOOK[row['theme']]
    head = tuple(min(1.0, x + (1 - x) * lift) for x in a)
    tail = tuple(min(1.0, x * tmul) for x in a)
    return head, tail


TEMPLATE = '''// Cinders of Chaos outfit shader (game_chaosshaders; generated by client/tools/sprites/gen_campaign_boss_fx.py, do not edit by hand).
// Act boss effect layers (O981): %(monster)s, %(what)s. The accent pixels pulse over the idle loop, %(theme_text)s in the accent colour.
// Alpha stays 0, 144 or 255: the body keeps its own, a particle beside the body is 255 (head) or 144 (tail). Vertex stage chaos_outfit_vertex.frag.
uniform mat4 u_Color;
uniform sampler2D u_Tex0;
uniform float u_Time;
varying vec2 v_TexCoord;
varying vec2 v_TexCoord2;
varying vec2 v_Px;
varying vec2 v_Texel;

const float S_MIN = %(s_min).3f;
const float V_MIN = %(v_min).3f;
const float PULSE = %(pulse).3f;
const float PERIOD = %(period).3f;
const float HUE_SHIFT = %(shift).3f;
const float SAT_MUL = %(satmul).3f;
const float DIR = %(dir).1f;
const float SPEED = %(speed).3f;
const float SWAY = %(sway).3f;
const float TAIL = %(tail).1f;
const float DENSITY = %(density).3f;
const float SIZE = %(size).1f;
const vec3 HEAD = vec3(%(head)s);
const vec3 TAILC = vec3(%(tailc)s);

vec4 dressedAt(vec2 sh)
{
    vec4 c = texture2D(u_Tex0, v_TexCoord + sh);
    vec4 m = texture2D(u_Tex0, v_TexCoord2 + sh);
    if (m.r > 0.9) {
        c *= m.g > 0.9 ? u_Color[0] : u_Color[1];
    } else if (m.g > 0.9) {
        c *= u_Color[2];
    } else if (m.b > 0.9) {
        c *= u_Color[3];
    }
    return c;
}

float cellHash(vec2 c)
{
    c = fract(c * vec2(0.2713, 0.4127) + vec2(0.11, 0.73));
    c += dot(c, c.yx + 23.17);
    return fract((c.x + 0.37) * (c.y + 0.61) * 47.3);
}

vec3 rgb2hsv(vec3 c)
{
    float mx = max(c.r, max(c.g, c.b));
    float mn = min(c.r, min(c.g, c.b));
    float d = mx - mn;
    float h = 0.0;
    if (d > 0.00001) {
        if (mx == c.r) {
            h = mod((c.g - c.b) / d, 6.0);
        } else if (mx == c.g) {
            h = (c.b - c.r) / d + 2.0;
        } else {
            h = (c.r - c.g) / d + 4.0;
        }
        h = h / 6.0;
    }
    return vec3(h, mx > 0.0 ? d / mx : 0.0, mx);
}

vec3 hsv2rgb(vec3 c)
{
    vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}

// 1 when an opaque pixel of the body lies within r px left, right, above or below in this 32 px tile (beyond the tile counts as
// empty: the atlas holds another picture there)
float nearBody(float r)
{
    vec2 lp = fract(v_Px / 32.0) * 32.0;
    float n = 0.0;
    for (int k = 1; k <= 2; k++) {
        float s = r * float(k) * 0.5;
        if (lp.x + s < 32.0) n = max(n, texture2D(u_Tex0, v_TexCoord + vec2(v_Texel.x * s, 0.0)).a);
        if (lp.x - s >= 0.0) n = max(n, texture2D(u_Tex0, v_TexCoord - vec2(v_Texel.x * s, 0.0)).a);
        if (lp.y + s < 32.0) n = max(n, texture2D(u_Tex0, v_TexCoord + vec2(0.0, v_Texel.y * s)).a);
        if (lp.y - s >= 0.0) n = max(n, texture2D(u_Tex0, v_TexCoord - vec2(0.0, v_Texel.y * s)).a);
    }
    return step(0.5, n);
}

// 2 on a particle head, 1 on its tail, 0 elsewhere: three columns of cells as the Chaos outfit shaders draw their sparks
float particle(float t)
{
    float px = floor(v_Px.x);
    float row = floor(fract(v_Px.y / 32.0) * 32.0);
    float hit = 0.0;
    for (int k = 0; k < 3; k++) {
        float kk = float(k);
        float w = 4.0 + kk;
        float h = cellHash(vec2(floor(v_Px.x / w), kk * 13.0 + floor(v_Px.y / 32.0) * 7.0));
        float life = fract(t * (SPEED + 0.10 * h) + h * 9.0 + kk * 0.31);
        float sway = floor(SWAY * sin(6.2832 * (life * 2.0 + h)) + 0.5);
        float tx = floor(cellHash(vec2(floor(v_Px.x / w), kk * 13.0 + 5.0)) * w);
        float dx = px - floor(v_Px.x / w) * w - tx - sway;
        float onCol = step(-0.5, dx) * step(dx, SIZE - 0.5) * step(DENSITY, h);
        float yy = DIR > 0.0 ? floor(31.0 * (1.0 - life)) : floor(31.0 * life);
        float d = (row - yy) * DIR;
        float head = step(-0.5, d) * step(d, SIZE - 0.5);
        float tail = step(SIZE - 0.5, d) * step(d, SIZE - 0.5 + TAIL);
        hit = max(hit, onCol * max(head * 2.0, tail) * step(life, 0.9));
    }
    return hit;
}

void main()
{
    vec4 c = dressedAt(vec2(0.0));
    float t = u_Time;
    float p = particle(t);
    if (c.a < 0.5) {
        if (p < 0.5 || nearBody(float(%(near)d)) < 0.5)
            discard;
        gl_FragColor = p > 1.5 ? vec4(HEAD, 1.0) : vec4(TAILC, 144.0 / 255.0);
        return;
    }
    vec3 col = c.rgb;
    vec3 hsv = rgb2hsv(col);
    if (hsv.y >= S_MIN && hsv.z >= V_MIN) {
        hsv.x = fract(hsv.x + HUE_SHIFT);
        hsv.y = min(1.0, hsv.y * SAT_MUL);
        float k = 1.0 + PULSE * sin(6.2832 * t / PERIOD);
        hsv.z = min(1.0, hsv.z * k);
        col = hsv2rgb(hsv);
    }
    if (p > 0.5)
        col = p > 1.5 ? HEAD : mix(col, TAILC, 0.6);
    gl_FragColor = vec4(min(col, vec3(1.0)), c.a);
}
'''

THEME_TEXT = {'ember': 'embers rise', 'frost': 'frost falls', 'drip': 'drops drip down', 'void': 'void motes sway up'}


def shader_file(row):
    return os.path.join(SHADER_DIR, 'chaos_outfit_boss_%s.frag' % row['shader'][len('chaos_boss_'):])


def shader_text(row, monster):
    shift, satmul = (float(x) for x in row['turn'].split(':'))
    d, sp, sw, tl, den = THEMES[row['theme']]
    head, tail = head_tail(row)
    what = 'its own accent' if row['phase'] == '1' else 'fight phase %s (%s): the accent hue turned' % (row['phase'], row['element'])
    return TEMPLATE % {
        'monster': monster, 'what': what, 'theme_text': THEME_TEXT[row['theme']], 's_min': S_MIN, 'v_min': V_MIN, 'pulse': PULSE,
        'period': PERIOD, 'shift': shift, 'satmul': satmul, 'dir': d, 'speed': sp, 'sway': sw, 'tail': tl, 'density': den,
        'head': ', '.join('%.3f' % x for x in head), 'tailc': ', '.join('%.3f' % x for x in tail), 'near': NEAR,
        'size': THEME_LOOK[row['theme']][2]}


def client_list_text(rs):
    lines = ['-- The act boss effect layers (O981), generated by client/tools/sprites/gen_campaign_boss_fx.py: do not edit by hand.',
             '-- {shader name, vertex, fragment}; game_chaosshaders registers them as outfit shaders. Lua 5.1 / LuaJIT and Lua 5.3.',
             'ChaosBossFxList = {']
    for r in rs:
        f = os.path.splitext(os.path.basename(shader_file(r)))[0]
        lines.append('  { "%s", "/shaders/chaos_outfit_vertex", "/shaders/%s" },' % (r['shader'], f))
    lines.append('}')
    return '\n'.join(lines) + '\n'


def server_list_text(rs):
    by = {}
    order = []
    for r in rs:
        if r['key'] not in by:
            by[r['key']] = []
            order.append(r['key'])
        by[r['key']].append(r)
    names = {k: m for k, m, _d in words()}
    lines = ['-- The act boss effect layers (O981), generated by client/tools/sprites/gen_campaign_boss_fx.py: do not edit by hand.',
             '-- The outfit shader of each act boss and of each fight phase that turns its accent (shaders.xml ids by',
             '-- server/tools/install_outfits.py; client game_chaosshaders draws them). campaign_bosses.lua sets phase 1 at the first',
             '-- think and boss_mechanics.lua the next at a phase, only from config.lua chaosClientPair `pair` on (the outfits of pair 120).',
             '-- Plain table, Lua 5.1 / LuaJIT and Lua 5.3.',
             'return {',
             '\tpair = %d,' % PAIR,
             '\tbosses = {']
    for k in order:
        ph = ', '.join('{id = %s, shader = "%s", element = "%s", theme = "%s"}' % (r['id'], r['shader'], r['element'], r['theme'])
                       for r in by[k])
        lines.append('\t\t{key = "%s", name = "%s", phases = {%s}},' % (k, names[k], ph))
    lines.append('\t}')
    lines.append('}')
    return '\n'.join(lines) + '\n'


def outputs(rs):
    """{path: text} of every generated file"""
    names = {k: m for k, m, _d in words()}
    out = {TABLE: table_text(rs), CLIENT_LIST: client_list_text(rs), SERVER_LIST: server_list_text(rs)}
    for r in rs:
        out[shader_file(r)] = shader_text(r, names[r['key']])
    return out


def problems(rs=None, measured=True):
    """the generated files are current; with `measured` also the table is what the art gives now"""
    out = []
    t = read_table() if os.path.exists(TABLE) else None
    if t is None:
        return ['art_import/campaign_boss_fx.csv is missing (run gen_campaign_boss_fx.py write)']
    if measured:
        try:
            m = rows() if rs is None else rs
        except ImportError:
            m = None
        if m is not None and m != t:
            out.append('art_import/campaign_boss_fx.csv is not what the art and the words give now (run gen_campaign_boss_fx.py write)')
    if [r['key'] for r in t if r['phase'] == '1'] != [k for k, _m, _d in words()]:
        out.append('art_import/campaign_boss_fx.csv: one phase 1 row a boss of the words, in act order')
    if [int(r['id']) for r in t] != list(range(FIRST_ID, FIRST_ID + len(t))):
        out.append('art_import/campaign_boss_fx.csv: the ids run from %d without a gap' % FIRST_ID)
    for path, text in outputs(t).items():
        old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
        if old != text:
            out.append('%s is not up to date (run gen_campaign_boss_fx.py write)' % os.path.relpath(path, REPO))
    known = {os.path.basename(shader_file(r)) for r in t}
    for fn in os.listdir(SHADER_DIR):
        if fn.startswith('chaos_outfit_boss_') and fn not in known:
            out.append('client/overlay/data/shaders/%s is no row of the table (a stale shader)' % fn)
    return out


def write():
    rs = rows()
    for path, text in outputs(rs).items():
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
    known = {os.path.basename(shader_file(r)) for r in rs}
    for fn in os.listdir(SHADER_DIR):
        if fn.startswith('chaos_outfit_boss_') and fn not in known:
            os.remove(os.path.join(SHADER_DIR, fn))
    return rs


# ---------------------------------------------------------------------------------------------------- emulation (the preview)
def _hash(cx, cy):
    """cellHash of the shader in float64 (numpy arrays or floats)"""
    import numpy as np
    x = np.mod(np.asarray(cx, float) * 0.2713 + 0.11, 1.0)
    y = np.mod(np.asarray(cy, float) * 0.4127 + 0.73, 1.0)
    d = x * (y + 23.17) + y * (x + 23.17)
    x, y = x + d, y + d
    return np.mod((x + 0.37) * (y + 0.61) * 47.3, 1.0)


def emulate(im, t, row):
    """the shader on one outfit canvas (RGBA uint8, its 32 px tiles on the canvas grid) at time t: a new RGBA canvas. numpy, the same
    rules as TEMPLATE (GPU float precision aside)"""
    import numpy as np
    shift, satmul = (float(x) for x in row['turn'].split(':'))
    dr, sp, sw, tl, den = THEMES[row['theme']]
    head, tail = head_tail(row)
    size = THEME_LOOK[row['theme']][2]
    H, W_ = im.shape[:2]
    out = im.copy()
    ys, xs = np.mgrid[0:H, 0:W_]
    px = xs.astype(float)
    row_ = (ys % 32).astype(float)
    cell_y = (ys // 32).astype(float)
    hit = np.zeros((H, W_))
    for k in range(3):
        w = 4.0 + k
        cx = np.floor(px / w)
        h = _hash(cx, k * 13.0 + cell_y * 7.0)
        life = np.mod(t * (sp + 0.10 * h) + h * 9.0 + k * 0.31, 1.0)
        sway = np.floor(sw * np.sin(6.2832 * (life * 2.0 + h)) + 0.5)
        tx = np.floor(_hash(cx, k * 13.0 + 5.0) * w)
        dx = px - cx * w - tx - sway
        on = (dx >= -0.5) & (dx <= size - 0.5) & (h >= den)
        yy = np.floor(31.0 * (1.0 - life)) if dr > 0 else np.floor(31.0 * life)
        d = (row_ - yy) * dr
        hd = (d >= -0.5) & (d <= size - 0.5)
        tt = (d >= size - 0.5) & (d <= size - 0.5 + tl)
        v = np.where(hd, 2.0, np.where(tt, 1.0, 0.0)) * on * (life <= 0.9)
        hit = np.maximum(hit, v)
    a = im[..., 3] > 127
    rgb = im[..., :3].astype(float) / 255
    mx, mn = rgb.max(2), rgb.min(2)
    s = np.where(mx > 0, (mx - mn) / (mx + 1e-9), 0)
    acc = a & (s >= S_MIN) & (mx >= V_MIN)
    if acc.any():
        k = 1.0 + PULSE * math.sin(6.2832 * t / PERIOD)
        sel = rgb[acc]
        hsv = np.array([colorsys.rgb_to_hsv(*c) for c in sel])
        hsv[:, 0] = np.mod(hsv[:, 0] + shift, 1.0)
        hsv[:, 1] = np.minimum(1.0, hsv[:, 1] * satmul)
        hsv[:, 2] = np.minimum(1.0, hsv[:, 2] * k)
        rgb[acc] = np.array([colorsys.hsv_to_rgb(*c) for c in hsv])
    near = np.zeros_like(a)
    lx = xs % 32
    ly = ys % 32
    for s_ in (NEAR * 0.5, NEAR * 1.0):
        s_ = int(round(s_))
        for dy, dx in ((0, s_), (0, -s_), (s_, 0), (-s_, 0)):
            sh = np.roll(np.roll(a, -dy, 0), -dx, 1)
            inside = (lx + dx >= 0) & (lx + dx < 32) & (ly + dy >= 0) & (ly + dy < 32)
            near |= sh & inside
    hd, tt = hit > 1.5, (hit > 0.5) & (hit <= 1.5)
    rgb[a & hd] = head
    rgb[a & tt] = rgb[a & tt] * 0.4 + np.array(tail) * 0.6
    out[..., :3] = np.clip(np.rint(rgb * 255), 0, 255).astype(np.uint8)
    out[~a & hd & near] = np.array([int(round(x * 255)) for x in head] + [255], np.uint8)
    out[~a & tt & near] = np.array([int(round(x * 255)) for x in tail] + [144], np.uint8)
    out[~a & ~((hd | tt) & near)] = 0
    return out


def preview(out_mp4, dat_path, spr_path, log=print, seconds=8):
    """OUT.mp4: every boss of the pair (outfits 3766-3772) on a stone floor of the pair (item 431), true size: its outfit without the
    layer (left) and with it (right), idle in four directions; then Caelith's three phases side by side at x3; then Velkara's void
    motes before (VOID_FIRST) and after, south and east, x3. ffmpeg, nearest x2."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from datspr import Dat, Spr, render_thing
    P = B.D.P
    d, sp = Dat(dat_path), Spr(spr_path)
    if len(d.outfits) < B.FIRST_NEW + len(B.MONSTERS) - 1:
        raise SystemExit('the pair has %d outfits: the act bosses need pair %d' % (len(d.outfits), PAIR))
    font = ImageFont.load_default(size=11)
    ground = render_thing(d.items[431 - 100], sp).convert('RGB')
    t = read_table()
    first = {r['key']: r for r in t if r['phase'] == '1'}
    phases = [r for r in t if r['key'] == 'caelith']
    tb = {r['key']: r for r in B.rows()}
    data = []
    for k, m, _f, _a in B.MONSTERS:
        r = tb[k]
        fr = P.outfit_frames(d, sp, int(r['new']), 4)[0]
        data.append((B.D.P.disp_of_text(r['disp']), fr, first[k], m))
    import unicodedata

    def ascii_(x):
        return unicodedata.normalize('NFKD', x).encode('ascii', 'ignore').decode()

    tmp = tempfile.mkdtemp(prefix='o981prev', dir=os.environ.get('O981_TMP'))
    fps, cell, LAB = 20, 150, 28
    W_ = cell * 2 * 4 + 20
    H_ = LAB + cell * len(data) + 40
    W_ += W_ % 2
    H_ += H_ % 2

    def put(im, a, tx, ty, disp):
        img = Image.fromarray(a, 'RGBA')
        im.paste(img, (tx - 3 * 32 - disp[0], ty - 3 * 32 - disp[1]), img)

    def floor(im):
        for y in range(0, im.size[1], 32):
            for x in range(0, im.size[0], 32):
                im.paste(ground, (x, y))

    count = 0
    for tt in range(fps * seconds):
        ms = tt * 1000 // fps
        tsec = ms / 1000.0
        im = Image.new('RGB', (W_, H_), (24, 24, 28))
        floor(im)
        dr = ImageDraw.Draw(im)
        dr.rectangle((0, 0, W_, LAB - 2), fill=(16, 16, 20))
        for i, dd in enumerate((B.D.SOUTH, 1, 0, 3)):
            dr.text((i * 2 * cell + 8, 8), '%s: without / with the layer' % B.D.DIRS[dd], font=font, fill=(230, 230, 230))
        for row_i, (disp, fr, rr, m) in enumerate(data):
            for i, dd in enumerate((B.D.SOUTH, 1, 0, 3)):
                lst = fr.get(('idle', dd)) or fr.get(('walk', dd))
                a = lst[(ms // 300) % len(lst)]
                ty = LAB + row_i * cell + cell - 24
                tx = i * 2 * cell + cell - 40
                put(im, a, tx, ty, disp)
                put(im, emulate(a, tsec, rr), tx + cell, ty, disp)
            dr.text((4, LAB + row_i * cell + 4), '%s (%s)' % (ascii_(m), rr['theme']), font=font, fill=(240, 240, 240))
        im.save(os.path.join(tmp, 'f%05d.png' % count))
        count += 1
    disp, fr, _rr, _m = data[-1]
    for tt in range(fps * 6):
        ms = tt * 1000 // fps
        im = Image.new('RGB', (W_ // 3, H_ // 3), (24, 24, 28))
        floor(im)
        lst = fr[('idle', B.D.SOUTH)]
        a = lst[(ms // 300) % len(lst)]
        for i, rr in enumerate(phases):
            put(im, emulate(a, ms / 1000.0, rr), 60 + i * (W_ // 9) + 40, H_ // 3 - 120, disp)
        canvas = im.resize((im.size[0] * 3, im.size[1] * 3), Image.NEAREST)
        canvas = canvas.crop((0, 0, W_, H_)) if canvas.size != (W_, H_) else canvas
        dr = ImageDraw.Draw(canvas)
        dr.rectangle((0, 0, W_, LAB - 2), fill=(16, 16, 20))
        for i, rr in enumerate(phases):
            dr.text((i * (W_ // 3) + 20, 8), 'Caelith phase %s (%s, %s), x3' % (rr['phase'], rr['element'], rr['theme']), font=font,
                    fill=(230, 230, 230))
        canvas.save(os.path.join(tmp, 'f%05d.png' % count))
        count += 1
    # Velkara's void motes: the first look of O981 (VOID_FIRST) beside today's, south and east, x3
    vi = [i for i, (_d, _f, rr, _m) in enumerate(data) if rr['key'] == 'velkara']
    if vi:
        disp, fr, rr, _m = data[vi[0]]
        for tt in range(fps * 6):
            ms = tt * 1000 // fps
            im = Image.new('RGB', (W_ // 3, H_ // 3), (24, 24, 28))
            floor(im)
            for j, dd in enumerate((B.D.SOUTH, 1)):
                lst = fr.get(('idle', dd)) or fr.get(('walk', dd))
                a = lst[(ms // 300) % len(lst)]
                for i, first in enumerate((True, False)):
                    keep = THEMES['void'], THEME_LOOK['void']
                    if first:
                        THEMES['void'], THEME_LOOK['void'] = VOID_FIRST
                    try:
                        put(im, emulate(a, ms / 1000.0, rr), 52 + (j * 2 + i) * (W_ // 12), H_ // 3 - 190, disp)
                    finally:
                        THEMES['void'], THEME_LOOK['void'] = keep
            canvas = im.resize((im.size[0] * 3, im.size[1] * 3), Image.NEAREST)
            canvas = canvas.crop((0, 0, W_, H_)) if canvas.size != (W_, H_) else canvas
            dr = ImageDraw.Draw(canvas)
            dr.rectangle((0, 0, W_, LAB - 2), fill=(16, 16, 20))
            for j, word in enumerate(('south', 'east')):
                for i, when in enumerate(('before', 'after')):
                    dr.text(((j * 2 + i) * (W_ // 4) + 20, 8), 'Velkara %s, void motes %s, x3' % (word, when), font=font,
                            fill=(230, 230, 230))
            canvas.save(os.path.join(tmp, 'f%05d.png' % count))
            count += 1
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(tmp, 'f%05d.png'),
                           '-vf', 'scale=-2:min(ih*2\\,1440):flags=neighbor', '-c:v', 'libx264', '-crf', '32', '-an', '-pix_fmt',
                           'yuv420p', out_mp4])
    shutil.rmtree(tmp, ignore_errors=True)
    log('preview: %s, %d frames' % (out_mp4, count))
    return out_mp4


def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    if cmd == 'check':
        p = problems()
        for line in p:
            print('PROBLEM', line)
        print('campaign_boss_fx: %d shaders, %d problems' % (len(read_table()) if os.path.exists(TABLE) else 0, len(p)))
        return 1 if p else 0
    if cmd == 'write':
        rs = write()
        print('wrote %d shaders, the table and the two lists' % len(rs))
        return 0
    if cmd == 'preview' and a:
        opt = B.W.opt
        dat, spr = opt(a, '--dat'), opt(a, '--spr')
        if not (dat and spr and len(a) == 1):
            print(__doc__)
            return 2
        preview(a[0], dat, spr)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
