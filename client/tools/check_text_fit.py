#!/usr/bin/env python3
"""Text fit: fixed-width labels whose words are measured in the bitmap font they are drawn in, English and pt-BR.

The client measures a text like BitmapFont does: each glyph is as wide as the last column of its cell with any alpha
(calculateGlyphsWidthsAutomatically), the space is the .otfont space-width, and each glyph adds the spacing's x.
Only fonts whose sheet is in the overlay can be measured here (data/fonts/*.otfont pointing into data/fonts/chaos/).

Checked now:
  Options menu sub-entries (base patch 0104, NOptionButton: 115 px, no icon, verdana-9px-bold): every name of the
  OPTION_LABELS table of base patch 0056 but the four top entries, and its pt-BR text (client_chaos_locale/pt_br.lua).
  The "Layout options" entry game_hotbar adds under the last menu entry (hotbar_options.lua): same font and width.
  The four top entries (Controls, Interface, Graphics, Misc.) keep $var-cip-font, a stock sheet not in the repo.
  UI_TEXTS: texts the UI tour stills showed cut (Auto Seller check box, map overlay strip, Info & Services field
  placeholder, leaderboard open podium place) against their room; help_rows: the Help search rows' route beside a title.
  dungeon_tiles: every line of the six difficulty tiles of the Dungeons window, in width and in height; WRAPPED_TEXTS:
  texts of more than one line against the width and height of their label (UI tour 2026-12-22).

Usage: python3 client/tools/check_text_fit.py   (Pillow; exit 1 when a text does not fit)
"""
import os
import re
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.dirname(HERE)
FONTS = os.path.join(CLIENT, 'overlay', 'data', 'fonts')
PT_BR = os.path.join(CLIENT, 'overlay', 'modules', 'client_chaos_locale', 'pt_br.lua')
PATCHES = os.path.join(CLIENT, 'base-patches')

MENU_TOP = {'controls', 'interface', 'graphics', 'misc'}
SUBENTRY_FONT = 'verdana-9px-bold'
SUBENTRY_WIDTH = 115
SUBENTRY_PAD = 4  # each side: the button's bevel
LAYOUT_ENTRY = 'Layout options'  # game_hotbar's entry under the last menu entry


def otfont(path):
    """the .otfont's fields: texture, glyph-size, first-glyph, spacing x, space-width"""
    txt = open(path, encoding='utf-8').read()

    def field(key, default=None):
        m = re.search(r'^\s*' + re.escape(key) + r':\s*(.+?)\s*$', txt, re.M)
        return m.group(1) if m else default
    cw, ch = (int(v) for v in field('glyph-size').split())
    return {'texture': field('texture'), 'cell': (cw, ch), 'first': int(field('first-glyph', '32')),
            'spacing': int(field('spacing', '0 0').split()[0]), 'space': int(field('space-width', '4'))}


def glyph_widths(sheet, cell, first):
    """byte -> advance width from a glyph sheet (an RGBA image): the last column with any alpha, plus one"""
    cw, ch = cell
    cols = sheet.width // cw
    alpha = sheet.getchannel('A').load()
    widths = {}
    for b in range(first, 256):
        i = b - first
        x0, y0 = (i % cols) * cw, (i // cols) * ch
        if y0 + ch > sheet.height:
            break
        w = 0
        for x in range(cw - 1, -1, -1):
            if any(alpha[x0 + x, y0 + y] for y in range(ch)):
                w = x + 1
                break
        widths[b] = w
    return widths


def measurer(widths, spacing, space):
    """text -> pixel width, the text drawn byte by byte in cp1252 like the client"""
    def measure(text):
        data = text.encode('cp1252')
        total = sum((space if b == 32 else widths.get(b, 0)) + spacing for b in data)
        return total - spacing if data else 0
    return measure


def load_font(name):
    f = otfont(os.path.join(FONTS, name + '.otfont'))
    sheet = Image.open(os.path.join(FONTS, f['texture'] + '.png')).convert('RGBA')
    return measurer(glyph_widths(sheet, f['cell'], f['first']), f['spacing'], f['space'])


def lua_string(s):
    return s.replace('\\"', '"').replace("\\'", "'").replace('\\n', '\n').replace('\\\\', '\\')


def pt_br_table(text):
    """the pt-BR locale's ["English"] = "Portuguese" pairs"""
    pair = re.compile(r'\[\s*"((?:[^"\\]|\\.)*)"\s*\]\s*=\s*"((?:[^"\\]|\\.)*)"')
    return {lua_string(a): lua_string(b) for a, b in pair.findall(text)}


def option_labels(patch_text):
    """id -> English name from the OPTION_LABELS table base patch 0056 adds to client_settings/settings.lua"""
    m = re.search(r'OPTION_LABELS = \{(.*?)\n\+\}', patch_text, re.S)
    if not m:
        return {}
    return dict(re.findall(r"(\w+) = '([^']*)'", m.group(1)))


def subentry_font_in_patches():
    """the NOptionButton font the last base patch that sets it leaves (None when none does)"""
    font = None
    for name in sorted(os.listdir(PATCHES)):
        if not name.endswith('.patch'):
            continue
        text = open(os.path.join(PATCHES, name), encoding='utf-8').read()
        for block in re.split(r'^@@', text, flags=re.M):
            if 'image-clip: 0 0 115 20' in block or 'NOptionButton' in block.split('\n', 1)[0]:
                for line in block.splitlines():
                    m = re.match(r'^\+\s+font:\s*(\S+)', line)
                    if m:
                        font = m.group(1)
    return font


FORGE_TABS = ('Shape', 'Add', 'Whole item', 'Sockets')  # forgeview.lua V.tabLabel (Salvage and Guide: window tabs, batch 7)
FORGE_TAB_PAD = 26   # forge.lua: the text width + 26 px per tab
FORGE_TAB_GAP = 4    # forge.otui: margin-left 4 between tabs
FORGE_ROW = 916      # the Forge page's width on a phone (the Crafting window 940 wide less 2 x 12 padding; 936 on a desktop)
FORGE_TAB_FONT = 'verdana-11px-rounded'  # ChaosKitTab's font
CRAFT_TABS = ('Forge', 'Salvage', 'Recipe Cube', 'Guide')  # crafting.otui: the window's tabs (CraftTab)
CRAFT_TAB_TEXT = 140 - 24  # CraftTab: 140 px wide (160 on a phone), padding 12 each side


def forge_tabs(tr):
    """the Forge page's tab row (O481) fits the page, English and pt-BR, with a count like (10/10); the Crafting
    window's own tabs (UI revamp batch 7) fit their 140 px"""
    problems = []
    measure = load_font(FORGE_TAB_FONT)
    for lang in ('en', 'pt-BR'):
        total = 0
        for key in FORGE_TABS:
            text = key if lang == 'en' else tr.get(key)
            if text is None:
                problems.append('no pt-BR text for the forge tab "%s"' % key)
                continue
            text += ' (10/10)'
            total += measure(text) + FORGE_TAB_PAD + FORGE_TAB_GAP
        if total > FORGE_ROW:
            problems.append('the forge tabs are %d px in %s, the page has %d: shorten a label' % (total, lang, FORGE_ROW))
        for key in CRAFT_TABS:
            text = key if lang == 'en' else tr.get(key)
            if text is None:
                problems.append('no pt-BR text for the Crafting tab "%s"' % key)
                continue
            if measure(text) > CRAFT_TAB_TEXT:
                problems.append('the Crafting tab "%s" is %d px in %s, the tab has %d' % (text, measure(text), lang, CRAFT_TAB_TEXT))
    return problems


BAG_FONT = 'verdana-11px-rounded'  # a stand-in: the panel uses verdana-11px-antialised, whose sheet is not in the overlay
BAG_BUTTON_PAD = 4                 # BagPanelButton padding 2 each side
BAG_ROW = 144                      # the buttons row: the contents of the 164 px dock window with the scrollbar shown (V40); Purse takes what Sort and Pin leave
BAG_PAGE_WORST = '13/13'           # the Loot Bag's last page (13 client pages per engine page, two engine pages)


def bag_panel(tr):
    """the inventory panel (O557): the loot page text fits its label between the arrows, the Sort / Purse / Pin buttons fit their text, English and pt-BR"""
    problems = []
    otui = open(os.path.join(CLIENT, 'overlay', 'modules', 'game_bagpanel', 'bagpanel.otui'), encoding='utf-8').read()
    measure = load_font(BAG_FONT)

    def width_of(widget_id, default_style=None):
        m = re.search(r'id: %s\n(?:(?!\n\n).)*?\n\s+width: (\d+)' % widget_id, otui, re.S)
        if m:
            return int(m.group(1))
        m = re.search(r'^%s < \w+\n\s+size: (\d+)' % default_style, otui, re.M) if default_style else None
        return int(m.group(1)) if m else None
    page_w = width_of('lootPage')
    if page_w is None or measure(BAG_PAGE_WORST) + 4 > page_w:
        problems.append('bag panel: the loot page text "%s" is %s px, its label is %s px' % (BAG_PAGE_WORST, measure(BAG_PAGE_WORST), page_w))
    sort_w, pin_w = width_of('sortButton', 'BagPanelButton'), width_of('pinButton', 'BagPanelButton')
    gaps = re.search(r'id: purseButton\n(?:(?!\n\n).)*?margin-left: (\d+)\n\s+margin-right: (\d+)', otui, re.S)
    purse_w = None if None in (sort_w, pin_w) or not gaps else BAG_ROW - sort_w - pin_w - int(gaps.group(1)) - int(gaps.group(2))
    for wid, key in (('sortButton', 'Sort'), ('purseButton', 'Purse'), ('pinButton', 'Pin')):
        room = purse_w if wid == 'purseButton' else width_of(wid, 'BagPanelButton')
        for lang in ('en', 'pt-BR'):
            text = key if lang == 'en' else tr.get(key)
            if text is None:
                problems.append('bag panel: no pt-BR text for "%s"' % key)
                continue
            if room is None or measure(text) > room - BAG_BUTTON_PAD:
                problems.append('bag panel: button "%s" is %s px in %s, its text room is %s' % (text, measure(text), lang, None if room is None else room - BAG_BUTTON_PAD))
    return problems


TRAINER_ROW = 248                  # trainerDps 260 wide, the card's padding 6 each side (UI revamp batch 3)
TRAINER_TEXT_OFFSET = 24           # ChaosKitCheckBox text-offset x: the box picture, then the text


def trainer_panel(tr):
    """the Trainer DPS panel's two check boxes (O720, seen in a client 2026-11-25: "Manter aberto" was cut): each text fits
    its box after the text offset, both boxes fit the row, English and pt-BR (stand-in font as in bag_panel)"""
    problems = []
    otui = open(os.path.join(CLIENT, 'overlay', 'modules', 'game_trainerdps', 'trainerdps.otui'), encoding='utf-8').read()
    measure = load_font(BAG_FONT)
    total = 0
    for wid, key in (('keepBox', 'Keep open'), ('autoBox', 'Open by itself')):
        m = re.search(r'id: %s\n(?:(?!\n\n).)*?\n\s+width: (\d+)' % wid, otui, re.S)
        if not m:
            problems.append('trainer panel: no width for %s' % wid)
            continue
        w = int(m.group(1))
        mm = re.search(r'id: %s\n(?:(?!\n\n).)*?\n\s+margin-left: (\d+)' % wid, otui, re.S)
        total += w + (int(mm.group(1)) if mm else 0)
        for lang in ('en', 'pt-BR'):
            text = key if lang == 'en' else tr.get(key)
            if text is None:
                problems.append('trainer panel: no pt-BR text for "%s"' % key)
                continue
            if measure(text) > w - TRAINER_TEXT_OFFSET:
                problems.append('trainer panel: check box "%s" is %s px in %s, its text room is %s' % (text, measure(text), lang, w - TRAINER_TEXT_OFFSET))
    if total > TRAINER_ROW:
        problems.append('trainer panel: the check boxes take %d px, the row has %d' % (total, TRAINER_ROW))
    return problems


TEXT_FONT = 'verdana-11px-rounded'   # ChaosKitLabel, ChaosKitCheckBox, ChaosKitTextEdit
CAPTION_FONT = 'verdana-9px-rounded'  # ChaosKitCaption on a desktop (verdana-11px-rounded on a phone)
# Texts the UI tour (960 x 540 and 1280 x 720 stills) showed cut, made shorter: (where, font, English key, text room px).
UI_TEXTS = (
    # game_pouches autoseller.otui corpseCheck: the 780 px Loot window, 756 inside, half less 4 is the card, its
    # padding 8 each side, the box 24 before the text: 334 (the phone window is 900 wide); the sentence is the tooltip
    ('Auto Seller check box', TEXT_FONT, "Also sell my list's items as they drop", 334),
    # game_mapoverlay MapOverlayStrip status: 300 px strip less the margins 6 + 4 (desktop caption font) ...
    ('map overlay strip hint', CAPTION_FONT, 'Shift+wheel: zoom  Ctrl+wheel: opacity', 290),
    ('map overlay strip panned', CAPTION_FONT, 'Panned - Centre button or Home to return', 290),
    # ... and the 356 px phone strip in the phone caption font
    ('map overlay strip hint (phone)', TEXT_FONT, 'Shift+wheel: zoom  Ctrl+wheel: opacity', 346),
    ('map overlay strip panned (phone)', TEXT_FONT, 'Panned - Centre button or Home to return', 346),
    # game_chaosinfo text fields: 60 px at the least (chaosinfo.lua fieldWidth), the input's padding 4 each side
    ('Info & Services field placeholder', TEXT_FONT, 'Name', 52),
    # game_leaderboard podium card: 196 wide, padding 8 each side, the place 26, margin 6
    ('leaderboard open podium place', TEXT_FONT, 'No one yet', 148),
    # game_itemfinder itemSub: the 820 px window, 796 inside, less the list 280 and the gap 8 is the frame 508; the icon
    # 10 + 36, the margins 10 and 8, and the frame's 10 at the right edge of Back
    ('Item Finder hint', TEXT_FONT, 'Search an item, or right-click one and choose "Where to find".', 434),
    ('Item Finder no source', TEXT_FONT, 'No known source: no monster, NPC, recipe or reward gives it.', 434),
)


def ui_texts(tr):
    """the texts of UI_TEXTS fit their room, English and pt-BR"""
    problems = []
    fonts = {}
    for where, font, key, room in UI_TEXTS:
        measure = fonts.setdefault(font, load_font(font))
        for lang in ('en', 'pt-BR'):
            text = key if lang == 'en' else tr.get(key)
            if text is None:
                problems.append('%s: no pt-BR text for "%s"' % (where, key))
                continue
            if measure(text) > room:
                problems.append('%s: "%s" is %d px in %s, the room is %d' % (where, text, measure(text), lang, room))
    return problems


LINE = {TEXT_FONT: (14, 13), CAPTION_FONT: (12, 12)}  # px of the first line and of each next one (glyph and spacing y)
SERVER_PT = os.path.join(CLIENT, '..', 'server', 'data', 'scripts', 'chaos', 'i18n_strings.lua')


def wrap_lines(measure, text, width):
    """the lines BitmapFont::wrapText makes of a text in a label of a width: greedy words, one longer than a line alone"""
    lines = 0
    for part in text.split('\n'):
        line = ''
        lines += 1
        for word in part.split(' '):
            trial = word if not line else line + ' ' + word
            # the engine counts the spacing (-1) of the last glyph too: 1 px of difference, taken as if it did not
            if line and measure(trial) > width:
                lines += 1
                line = word
            else:
                line = trial
    return lines


def text_height(font, lines):
    first, following = LINE[font]
    return first + following * (lines - 1)


# Texts that wrap: (where, font, English key, values of its %s in English and pt-BR, label width, room in height px)
WRAPPED_TEXTS = (
    # game_carddeck CardLockedText in activeList (82 high): the 268 px side panel less its padding of 8 each side; the text
    # is the server's (cards_core.lua K.TEXT.locked) with the title of the main quest step (mainquest_config.lua)
    ('Deck of Cards lock', TEXT_FONT, 'Your Deck of Cards is locked. It opens with the main quest step "%s" (Adventure > Main '
     'Quest): your cards are kept, they work once it is open.', ('Open the Deck of Cards', 'Abra o Deck of Cards'), 252, 82),
    # its line under the cards, one line: the 876 px window less the 120 px button and its margin
    ('Deck of Cards locked hint', TEXT_FONT, 'The Deck is locked: the panel on the right says how to open it.', None, 748, 16),
    # game_professions brokerState: the 820 px window less padding 12 each side, the 300 px left column and 8
    ('Material Broker place', TEXT_FONT, 'Sell at a Material Broker (next to every temple; in Cinderhold in the market of the '
     'teleport room).', None, 488, 28),
    ('Material Broker here', TEXT_FONT, 'You are at a Material Broker: sell here.', None, 488, 28),
)


def wrapped_texts(tr):
    """the texts of WRAPPED_TEXTS fit their label in height, English and pt-BR (client or server table)"""
    problems = []
    server = pt_br_table(open(SERVER_PT, encoding='utf-8').read())
    for where, font, key, values, width, room in WRAPPED_TEXTS:
        measure = load_font(font)
        for i, lang in enumerate(('en', 'pt-BR')):
            text = key if lang == 'en' else tr.get(key, server.get(key))
            if text is None:
                problems.append('%s: no pt-BR text for "%s"' % (where, key))
                continue
            if values:
                text = text % values[i]
            height = text_height(font, wrap_lines(measure, text, width))
            if height > room:
                problems.append('%s: %d px of text in %s, the label has %d' % (where, height, lang, room))
    return problems


DUNGEONS = os.path.join(CLIENT, 'overlay', 'modules', 'game_dungeons')
DUNGEON_PANEL = 906   # the difficulty row in the short layout: the 940 px window less its padding 12 and the panel's 5 a side
DUNGEON_LINES = (('Monster Health %d%%', 4), ('Boss Health %d%%', 4), ('Monster Damage %d%%', 3), ('Bonus XP +%d%%', 3),
                 ('Gold Drop +%d%%', 3), ('Loot Chance +%d%%', 2))  # dungeonsview.lua V.panelText: key, digits of its number


def dungeon_tiles(tr):
    """the six difficulty tiles of the Dungeons window: every line of V.panelText with its widest number fits the text room,
    the six tiles fit their row, six lines fit under the name in every layout, English and pt-BR (UI tour 2026-12-22: at
    116 px "Monster Damage 130%" lost both ends, with the percent, when the font got wider)"""
    problems = []
    otui = open(os.path.join(DUNGEONS, 'dungeons.otui'), encoding='utf-8').read()
    view = open(os.path.join(DUNGEONS, 'dungeonsview.lua'), encoding='utf-8').read()
    tile = re.search(r'^DifficultyButton < Panel\n(.*?)\n\n', otui, re.M | re.S)
    info = re.search(r'^DifficultyInfo < Label\n(.*?)\n\n', otui, re.M | re.S)
    if not tile or not info:
        return ['dungeon tiles: DifficultyButton or DifficultyInfo not found in dungeons.otui']

    def number(block, field):
        return int(re.search(r'^  %s: (\d+)' % field, block.group(1), re.M).group(1))
    width, gap = number(tile, 'width'), number(tile, 'margin-right')
    font = re.search(r'^  font: (\S+)', info.group(1), re.M).group(1)
    room = width - number(info, 'margin-left') - number(info, 'margin-right')
    if 6 * (width + gap) > DUNGEON_PANEL:
        problems.append('dungeon tiles: six take %d px, the row has %d' % (6 * (width + gap), DUNGEON_PANEL))
    measure = load_font(font)
    for key, digits in DUNGEON_LINES:
        if "tr('%s'" % key not in view:
            problems.append('dungeon tiles: V.panelText has no "%s"' % key)
        for lang in ('en', 'pt-BR'):
            text = key if lang == 'en' else tr.get(key)
            if text is None:
                problems.append('dungeon tiles: no pt-BR text for "%s"' % key)
                continue
            line = max((text % int(d * digits) for d in '123456789'), key=measure)
            if measure(line) > room:
                problems.append('dungeon tiles: "%s" is %d px in %s, the room is %d' % (line, measure(line), lang, room))
    layouts = re.findall(r'\btile = (\d+), tileIcon = \w+, iconTop = (\d+), iconHeight = (\d+)', view)
    if len(layouts) != 3:
        problems.append('dungeon tiles: %d layouts found in dungeonsview.lua, not 3' % len(layouts))
    for height, top, icon in layouts:
        need = int(top) + int(icon) + 4 + text_height(font, len(DUNGEON_LINES))
        if need > int(height):
            problems.append('dungeon tiles: the text ends at %d px, the tile has %s' % (need, height))
    return problems


HELP_DATA = os.path.join(CLIENT, 'overlay', 'modules', 'game_helpsearch', 'helpsearch_data.lua')
HELP_ROW = 690       # a HelpResult row on a phone: 940 px window, 24 padding, the 180 px rail, gap, scroll bar, margins
HELP_GAP = 16        # margins of the title (10) and between title and where (6)


def help_rows(tr):
    """the Help search rows (game_helpsearch): `where` is as wide as its text (it had a fixed 220 px that cut the start of
    "Level 10+  |  Character > Passive Tree"); the widest where, with the highest level, beside the longest title, fits
    the row, English and pt-BR"""
    problems = []
    data = open(HELP_DATA, encoding='utf-8').read()
    menus = re.findall(r'menu = "([^"]*)"', data)
    levels = [int(v) for v in re.findall(r'level = (\d+)', data)]
    titles = re.findall(r'title = \{en = "([^"]*)", pt = "([^"]*)"\}', data)
    if not menus or not levels or not titles:
        return ['help rows: no menu, level or title found in helpsearch_data.lua']
    measure = load_font(TEXT_FONT)
    for lang in ('en', 'pt-BR'):
        lvl = 'Level %d+' if lang == 'en' else tr.get('Level %d+')
        if lvl is None:
            problems.append('help rows: no pt-BR text for "Level %d+"')
            continue
        where = max(measure((lvl % max(levels)) + '  |  ' + m) for m in menus)
        title = max(measure(t[0] if lang == 'en' else t[1]) for t in titles)
        if where + HELP_GAP + title > HELP_ROW:
            problems.append('help rows: where %d + title %d px in %s, the row has %d' % (where, title, lang, HELP_ROW))
    return problems


def check():
    problems = []
    patched = subentry_font_in_patches()
    if patched != SUBENTRY_FONT:
        problems.append('NOptionButton font in the base patches is %s, this check measures %s' % (patched, SUBENTRY_FONT))
    patch = [n for n in os.listdir(PATCHES) if n.startswith('0056-')]
    labels = option_labels(open(os.path.join(PATCHES, patch[0]), encoding='utf-8').read()) if patch else {}
    if not labels:
        problems.append('OPTION_LABELS not found in base patch 0056')
    tr = pt_br_table(open(PT_BR, encoding='utf-8').read())
    measure = load_font(SUBENTRY_FONT)
    room = SUBENTRY_WIDTH - 2 * SUBENTRY_PAD
    widest = (0, '')
    for key, english in sorted(labels.items()):
        if key in MENU_TOP:
            continue
        if english not in tr:
            problems.append('no pt-BR text for options menu entry "%s"' % english)
        for text in (english, tr.get(english)):
            if text is None:
                continue
            w = measure(text)
            widest = max(widest, (w, text))
            if w > room:
                problems.append('options menu sub-entry "%s" is %d px in %s, the button has %d' % (text, w, SUBENTRY_FONT, room))
    # the "Layout options" entry game_hotbar adds under the last menu entry (hotbar_options.lua), same font and button
    hb = open(os.path.join(CLIENT, 'overlay', 'modules', 'game_hotbar', 'hotbar_options.lua'), encoding='utf-8').read()
    if "setFont, b, '%s'" % SUBENTRY_FONT not in hb:
        problems.append('hotbar_options.lua: the Layout options entry is not drawn in %s' % SUBENTRY_FONT)
    if "b:setText(tr('%s'))" % LAYOUT_ENTRY not in hb:
        problems.append('hotbar_options.lua: the Layout options entry text is not tr(\'%s\')' % LAYOUT_ENTRY)
    if LAYOUT_ENTRY not in tr:
        problems.append('no pt-BR text for the options menu entry "%s"' % LAYOUT_ENTRY)
    for text in (LAYOUT_ENTRY, tr.get(LAYOUT_ENTRY)):
        if text is None:
            continue
        w = measure(text)
        widest = max(widest, (w, text))
        if w > room:
            problems.append('options menu entry "%s" is %d px in %s, the button has %d' % (text, w, SUBENTRY_FONT, room))
    problems += forge_tabs(tr)
    problems += bag_panel(tr)
    problems += trainer_panel(tr)
    problems += ui_texts(tr)
    problems += help_rows(tr)
    problems += dungeon_tiles(tr)
    problems += wrapped_texts(tr)
    return problems, widest, room


def main():
    problems, widest, room = check()
    for p in problems:
        print('text fit:', p)
    if problems:
        return 1
    print('text fit: ok (options menu sub-entries: widest "%s" %d of %d px)' % (widest[1], widest[0], room))
    return 0


if __name__ == '__main__':
    sys.exit(main())
