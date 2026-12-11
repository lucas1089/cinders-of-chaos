#!/usr/bin/env python3
"""The map editor's Cinders UI theme (patch 0350) from the game client's design system tokens.

usage: python3 -I mapeditor/tools/gen_editor_theme.py            rewrite CindersTokens.js inside patch 0350
       python3 -I mapeditor/tools/gen_editor_theme.py --check    fail when the patch's CindersTokens.js differs
       python3 -I mapeditor/tools/gen_editor_theme.py --map      print every wrapped colour and what it becomes

The client's look lives once in client/tools/gen_ui_kit.py (TOKENS, SPACE, SIZES, FONT_ROLES;
docs/UI_DESIGN_SYSTEM.md). Patch 0350 adds the editor style "cinders" (Cinders UI). It reuses the flat layout of the
editor's gray style and wraps the colour literals of the chrome, the gray controls and our own docks in
CindersTheme.g("#hex"). g() returns the literal unchanged in every other style; in Cinders UI it returns the colour of
the role the literal plays, from the table this script writes into editor/qml/themes/cinders/CindersTokens.js:

  neutral greys     by lightness (CIE L*) onto the neutral ramp: inset, base, raised, hover, borders, text
  named colours     by meaning (OVERRIDES): ember for selection, focus and the primary action, red for loss,
                    green for done, yellow for attention, blue for information
  8 digit literals  Qt order #AARRGGBB: the alpha is kept, the colour is mapped
  everything else   kept (map legends, overlay and data colours)

The literals are read from every theme patch (THEME_PATCHES: 0350 and its follow-up 0351); the table lives in 0350.
Patch 0351 also routes the fluent palette (themes/fluent/Colors.js c(key), used by panels in every style) through
CindersTheme.f(key): FLUENT names the token of each fluent role, written as `fluent` into CindersTokens.js.

The tokens are read from gen_ui_kit.py by ast (no Pillow needed). Deterministic; no other input than the two files.
"""
import ast
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
KIT = os.path.join(ROOT, 'client', 'tools', 'gen_ui_kit.py')
PATCH = os.path.join(ROOT, 'mapeditor', 'patches', '0350-cinders-ui-theme.patch')
# every patch whose CindersTheme.g("#hex") literals the table holds (the table itself is in PATCH)
THEME_PATCHES = [PATCH, os.path.join(ROOT, 'mapeditor', 'patches', '0351-cinders-ui-theme-gaps.patch')]
TOKENS_PATH = 'editor/qml/themes/cinders/CindersTokens.js'
STYLE_ID = 'cinders'

WRAP = re.compile(r'CindersTheme\.g\("(#[0-9a-fA-F]{3,8})"\)')


def kit_values(path=KIT):
    """TOKENS, SPACE, SIZES, FONT_ROLES of gen_ui_kit.py, read without running it."""
    want = {'TOKENS', 'SPACE', 'SIZES', 'FONT_ROLES'}
    out = {}
    with open(path, encoding='utf-8') as f:
        tree = ast.parse(f.read(), path)
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in want:
                out[name] = ast.literal_eval(node.value)
    missing = want - set(out)
    if missing:
        raise SystemExit('gen_ui_kit.py has no %s' % ', '.join(sorted(missing)))
    return out


# ---------------------------------------------------------------------- colour maths
def parse(lit):
    """'#abc' / '#aabbcc' / '#AARRGGBB' (Qt order) -> (alpha hex or None, 'rrggbb')."""
    h = lit.lstrip('#').lower()
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    if len(h) == 6:
        return None, h
    if len(h) == 8:
        return h[:2], h[2:]
    raise ValueError('not a colour literal: %r' % lit)


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lstar(h):
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb(h))
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return 116 * (y ** (1 / 3.0)) - 16 if y > 0.008856 else 903.3 * y


def chroma(h):
    c = rgb(h)
    return max(c) - min(c)


# ---------------------------------------------------------------------- the role table
NEUTRAL_CHROMA = 30      # max - min below this: a grey (the editor's greys and the cool dark blue-greys)
# lightness bands of the source grey -> neutral token (upper bound of L*, exclusive)
NEUTRAL_BANDS = [
    (3.0, 'border.outer'),
    (9.5, 'surface.inset'),         # #0d1117, #111111, #151515: wells, canvas
    (14.0, 'surface.base'),         # #161b22, #1a1a1a, #202020: window and dock bodies
    (18.0, 'surface.raised'),       # #21262d, #242424, #262626, #2a2a2a: buttons, cards, title bars
    (22.0, 'surface.raisedHover'),  # #303030, #2d3743: hovered things
    (31.0, 'border.subtle'),        # #3a4655, #424242, #484848: lines and dividers
    (38.0, 'border.strong'),        # #505050, #555555, #595959: control edges
    (45.0, 'text.disabled'),        # #666666, #6e6e6e
    (66.0, 'text.muted'),           # #6e7681, #8b949e, #929292, #999999: hints, captions
    (78.0, 'text.secondary'),       # #a7b1bc, #b8b8b8: descriptions
    (101.0, 'text.primary'),        # #c9d1d9, #e0e0e0, #e6edf3, #f0f0f0, #ffffff: labels, titles
]

# colours by meaning (6 digit rgb -> token). Ember: act here, focus, selection. Red: loss. Green: done.
# Yellow: attention. Blue: information.
OVERRIDES = {
    # the gray style's gold accent and the selection colours of every flat style -> ember
    'c79a3b': 'accent', 'e3bc62': 'accent', 'd8aa48': 'accent', 'ddb24f': 'accent.hover', 'a87928': 'accent.pressed',
    '4a3a1f': 'surface.selected', '5a4721': 'surface.selected', '59451f': 'surface.selected',
    '1f6feb': 'accent', '0a64ad': 'accent', '0067c0': 'accent', '399ee8': 'accent', '4a9ec7': 'accent',
    '2ea043': 'accent',             # the dark style's green primary button: the primary action is ember here
    '163b2c': 'surface.selected', '174d2b': 'surface.selected', '2f6f4f': 'surface.selected',
    '234f3a': 'surface.selected', '12301c': 'surface.selected',
    # information
    '58a6ff': 'info', '4aa3ff': 'info', '4a90e2': 'info',
    # done
    '3fb950': 'success', '7fdc8f': 'success', '7ee787': 'success', '56d364': 'success', '58bd87': 'success',
    '48b883': 'success', '4fae62': 'success',
    # attention
    'f0a020': 'warning', 'e3b341': 'warning', 'd29922': 'warning', 'f0c040': 'warning', 'f0a030': 'warning',
    # loss
    'f85149': 'danger.text', 'ff6b6b': 'danger.text', 'ff7b72': 'danger.text',
    'da3633': 'danger.hover', 'b62324': 'danger', 'e81123': 'danger', '8e1f22': 'danger.pressed',
    '4b2328': 'danger.edge',
    # state greys of the controls that the bands would place one step off
    '353535': 'surface.raisedPressed',   # pressed button: one step darker than resting
    '3a3a3a': 'border.strong',           # the gray style's control edge
    '30363d': 'border.subtle',           # the dark style's dividers
    # 0351: the Find Item dialog's own blue accent, the Preferences error line
    '4a9fc2': 'accent', 'ff8b8b': 'danger.text',
}

# whole literals with their own target (Qt reads #AARRGGBB; these were written as #RRGGBBAA)
LITERALS = {
    '#1f6feb33': ('33', 'accent'), '#1f6feb44': ('44', 'accent'), '#1f6feb55': ('55', 'accent'),
    '#1f6feb88': ('88', 'accent'), '#f0a02033': ('33', 'warning'),
    '#99000000': (None, 'scrim'),     # the modal dim behind a dialog
}


# the roles of the fluent palette (themes/fluent/Colors.js) -> token: CindersTheme.f(key), patch 0351. Colors.c(key)
# colours panels in every style (the procedural brush bar, Preferences, the fluent status bar), so in Cinders UI it
# answers from here; a key not named keeps its fluent colour.
FLUENT = [
    ('loading', 'accent'), ('titleBar', 'surface.title'), ('toolbar', 'surface.title'),
    ('background', 'surface.base'), ('base', 'surface.base'), ('surface', 'surface.raised'),
    ('popup', 'surface.raised'), ('button', 'surface.raised'), ('field', 'surface.inset'),
    ('hover', 'surface.raisedHover'), ('pressed', 'surface.raisedPressed'), ('border', 'border.strong'),
    ('separator', 'border.subtle'), ('text', 'text.primary'), ('heading', 'text.primary'),
    ('buttonText', 'text.primary'), ('muted', 'text.secondary'), ('placeholder', 'text.muted'),
    ('disabled', 'text.disabled'), ('accent', 'accent'), ('selected', 'surface.selected'),
    ('selectedHover', 'surface.selected'), ('selectedBorder', 'accent'), ('cell', 'surface.raised'),
    ('cellBorder', 'border.subtle'), ('selectedCell', 'surface.selected'), ('scrollTrack', 'surface.inset'),
    ('scrollThumb', 'border.strong'), ('lightingOn', 'accent'), ('lightingOff', 'surface.raisedHover'),
    ('lightingBorder', 'accent'), ('lightingKnob', 'text.primary'), ('lightingText', 'text.primary'),
    ('sliderFill', 'accent'), ('sliderHandle', 'text.secondary'), ('sliderHandleHover', 'text.primary'),
    ('sliderHandlePressed', 'accent.hover'),
]


def token_qt(tokens, name, alpha=None):
    """A token's colour as a Qt literal: #rrggbb, or #AARRGGBB when it or the source carries alpha."""
    h = tokens[name].lstrip('#').lower()
    if len(h) == 8:
        h, a = h[:6], h[6:]
        alpha = alpha or a
    return '#' + (alpha or '') + h


def role_of(lit):
    """The token a literal plays in Cinders UI (with an alpha), or None when it stays as it is."""
    key = lit.lower()
    if key in LITERALS:
        return LITERALS[key]
    alpha, h = parse(lit)
    if alpha == '00':
        return None
    if h in OVERRIDES:
        return alpha, OVERRIDES[h]
    if chroma(h) < NEUTRAL_CHROMA:
        L = lstar(h)
        for top, name in NEUTRAL_BANDS:
            if L < top:
                return alpha, name
    return None


def map_literal(lit, tokens):
    """What CindersTheme.g(lit) returns in Cinders UI (lower case), or None when it is unchanged."""
    role = role_of(lit)
    if role is None:
        return None
    alpha, name = role
    out = token_qt(tokens, name, alpha)
    a0, h0 = parse(lit)
    if out == '#' + (a0 or '') + h0:
        return None
    return out


def map_key(lit):
    """The key g() looks up: the literal in lower case, 3 digits spelled out."""
    alpha, h = parse(lit)
    return '#' + (alpha or '') + h


# ---------------------------------------------------------------------- the JS file
def js_string(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def render(literals, kit=None):
    """Text of CindersTokens.js for the wrapped literals."""
    kit = kit or kit_values()
    tokens = dict(kit['TOKENS'])
    lines = [
        '.pragma library',
        '// Generated by mapeditor/tools/gen_editor_theme.py from client/tools/gen_ui_kit.py: do not edit.',
        '// Tokens of the game client\'s design system (docs/UI_DESIGN_SYSTEM.md) for the Cinders UI style.',
        'var style = %s;' % js_string(STYLE_ID),
        'var color = {',
    ]
    for name, value in kit['TOKENS']:
        h = value.lstrip('#').lower()
        qt = '#' + h[6:] + h[:6] if len(h) == 8 else '#' + h
        lines.append('    %s: %s,' % (js_string(name), js_string(qt)))
    lines.append('};')
    lines.append('var space = { %s };' % ', '.join('%s: %d' % (k, v) for k, v in kit['SPACE']))
    lines.append('var size = { %s };' % ', '.join('%s: %d' % (n, d) for n, d, _m in kit['SIZES']))
    lines.append('var font = { %s };' % ', '.join('%s: %s' % (k, js_string(v)) for k, v in kit['FONT_ROLES']))
    lines.append('// type sizes in px for the editor (system font): the roles of section 4 at desktop size')
    lines.append('var fontSize = { display: 16, title: 14, body: 12, label: 12, caption: 11 };')
    lines.append('var radius = { control: 2, window: 2 };   // chamfered 1-2 px corners of the kit')
    lines.append('// a role of the fluent palette (Colors.c) -> its token in Cinders UI (CindersTheme.f, patch 0351)')
    lines.append('var fluent = {')
    for key, name in FLUENT:
        lines.append('    %s: %s,   // %s' % (key, js_string(token_qt(tokens, name)), name))
    lines.append('};')
    lines.append('// a wrapped literal -> its role colour in Cinders UI (Qt order #AARRGGBB where alpha)')
    lines.append('var map = {')
    seen = set()
    for lit in sorted({map_key(x) for x in literals}):
        out = map_literal(lit, tokens)
        if out is None or lit in seen:
            continue
        seen.add(lit)
        lines.append('    %s: %s,   // %s' % (js_string(lit), js_string(out), role_of(lit)[1]))
    lines.append('};')
    return '\n'.join(lines) + '\n'


# ---------------------------------------------------------------------- the patch
def wrapped_literals(patch_text):
    out = []
    for line in patch_text.splitlines():
        if line.startswith('+') and not line.startswith('+++'):
            out.extend(WRAP.findall(line))
    return out


def blob_hash(text):
    data = text.encode('utf-8')
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def section_re():
    return re.compile(
        r'(diff --git a/%s b/%s\nnew file mode \d+\nindex 0+\.\.)([0-9a-f]+)(\n--- /dev/null\n\+\+\+ b/%s\n)'
        r'@@ -0,0 \+1(?:,\d+)? @@\n((?:\+.*\n)*)' % ((re.escape(TOKENS_PATH),) * 3))


def tokens_in_patch(patch_text):
    m = section_re().search(patch_text)
    if not m:
        return None
    return ''.join(line[1:] + '\n' for line in m.group(4).splitlines())


def replace_tokens(patch_text, js):
    m = section_re().search(patch_text)
    if not m:
        raise SystemExit('%s: no new file %s' % (PATCH, TOKENS_PATH))
    body = ''.join('+' + line + '\n' for line in js.splitlines())
    short = blob_hash(js)[:7]
    head = m.group(1) + short + m.group(3) + '@@ -0,0 +1,%d @@\n' % len(js.splitlines())
    return patch_text[:m.start()] + head + body + patch_text[m.end():]


def theme_literals():
    """The wrapped literals of every theme patch that exists."""
    out = []
    for path in THEME_PATCHES:
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                out.extend(wrapped_literals(f.read()))
    return out


def main(argv):
    with open(PATCH, encoding='utf-8') as f:
        patch = f.read()
    lits = theme_literals()
    if '--map' in argv:
        tokens = dict(kit_values()['TOKENS'])
        for lit in sorted({map_key(x) for x in lits}):
            print('%-11s -> %-11s %s' % (lit, map_literal(lit, tokens), (role_of(lit) or (None, 'kept'))[1]))
        return 0
    js = render(lits)
    if '--check' in argv:
        have = tokens_in_patch(patch)
        if have != js:
            print('%s: %s differs from the client tokens; run python3 -I mapeditor/tools/gen_editor_theme.py'
                  % (os.path.relpath(PATCH, ROOT), TOKENS_PATH))
            return 1
        print('editor theme matches the client tokens (%d wrapped colours)' % len(set(map_key(x) for x in lits)))
        return 0
    new = replace_tokens(patch, js)
    if new != patch:
        with open(PATCH, 'w', encoding='utf-8', newline='\n') as f:
            f.write(new)
        print('wrote %s' % os.path.relpath(PATCH, ROOT))
    else:
        print('up to date')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
