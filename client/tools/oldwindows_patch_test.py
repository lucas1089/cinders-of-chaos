#!/usr/bin/env python3
"""Guard for client base patch 0244: the bug report, Quest Log and Loot Splitter windows on the ChaosKit (owner 2026-12-08,
"faça a correção das janelas antigas também"; client/BASE.md "0244").

Checks on the patch text:
  * it is the only patch numbered 0244 and touches exactly the nine files of game_bugreport, game_lootsplitter and
    game_questlog (otmod, otui, lua),
  * it applies with patch -p1 --fuzz=0 to a tree rebuilt from its own hunks (old lines at their line numbers),
  * every id of the old windows stays, except the Close buttons the kit X replaces (questlog closeButton, the two
    Loot Splitter `cancel` buttons),
  * the three .otmod files list client_chaos_theme (the kit styles are imported by it),
  * questlog.lua: no row painted in the old greys, row text in kit tokens, the empty state shown when the server sent no
    quest line, openJournal opens game_goals' Journal on the Main Quest after the log hides (its input lock goes),
    show() fits the window to a screen lower than it (960 x 540 on a desktop) before it shows (fitShrink in Lua),
  * bugreport.lua: the chosen category is the kit row's on state, nothing painted by a $var colour,
  * every tr() key the new windows read has its pt-BR entry,
  * no anchor cycle in the three new .otui files, nor in the Quest Log with game_chaosdock's column anchors on it (the
    engine aborts the layout of a widget that waits on itself through its anchors, on any axis: completQuestsValue
    once centred on prev = completQuestsLabel, whose right side sat on completQuestsValue.left),
then runs kitColor and openJournal, cut from the patch, in LuaJIT (or Lua 5.3) against fakes. The kit rules of the
windows (tokens, styles, one kit X, one primary) are held by gen_ui_kit_test.py test_oldwindows_tokens.
With BASE_TREE=<client source root with 0001-0243 applied> it also applies the patch there and parses the three Lua files.
Run: python3 -I client/tools/oldwindows_patch_test.py (standard library; the Lua part is skipped when no Lua is found)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.dirname(HERE)
PATCHES = os.path.join(CLIENT, 'base-patches')
NAME = '0244-old-windows-on-kit.patch'
FILES = ['modules/game_bugreport/bugreport.otmod', 'modules/game_bugreport/bugreport.otui',
         'modules/game_bugreport/bugreport.lua', 'mods/game_lootsplitter/lootsplitter.otmod',
         'mods/game_lootsplitter/lootsplitter.otui', 'mods/game_lootsplitter/advanced.otui',
         'mods/game_questlog/questlog.otmod', 'mods/game_questlog/questlog.otui', 'mods/game_questlog/questlog.lua']
# the Close buttons next to which the kit X now sits (docs/UI_DESIGN_SYSTEM.md: no Close next to a kit X)
GONE = {'mods/game_questlog/questlog.otui': {'closeButton'},
        'mods/game_lootsplitter/lootsplitter.otui': {'cancel'},
        'mods/game_lootsplitter/advanced.otui': {'cancel'}}
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def sections(text):
    """{file: [(old start, [hunk lines])]} of a unified diff"""
    res, cur, hunk = {}, None, None
    lines = text.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('--- a/') and i + 1 < len(lines) and lines[i + 1].startswith('+++ b/'):
            cur = res.setdefault(lines[i + 1][6:], [])
            hunk = None
            i += 2
            continue
        m = re.match(r'@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@', line)
        if cur is not None and m:
            hunk = (int(m.group(1)), [])
            cur.append(hunk)
        elif hunk is not None and line[:1] in (' ', '+', '-', '\\'):
            hunk[1].append(line)
        i += 1
    return res


def side(hunks, keep):
    """the lines of one side of a file's hunks: keep ' -' for the old file, ' +' for the new one"""
    return [l[1:] for _, h in hunks for l in h if l[:1] in keep]


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0244-')] == [NAME], 'one patch numbered 0244')
text = read(os.path.join(PATCHES, NAME))
secs = sections(text)
check(list(secs) == FILES, 'files: %r' % list(secs))

# ---- apply to a tree rebuilt from the hunks: each old line at its own line number, filler lines between
patch = shutil.which('patch')
if patch:
    tmp = tempfile.mkdtemp()
    try:
        for f, hunks in secs.items():
            out, no_eol = [], False
            for start, h in hunks:
                while len(out) < start - 1:
                    out.append('// filler %d' % (len(out) + 1))
                prev = None
                for l in h:
                    if l.startswith('\\'):
                        if prev == '-' or prev == ' ':
                            no_eol = True
                        continue
                    prev = l[:1]
                    if l[:1] in (' ', '-'):
                        out.append(l[1:])
            path = os.path.join(tmp, f)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(out) + ('' if no_eol else '\n'))
        r = subprocess.run([patch, '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tmp,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies to a tree of its own hunks: ' + r.stdout + r.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
else:
    print('oldwindows_patch_test: no patch tool, the apply part skipped')

# ---- ids kept
for f in FILES:
    if not f.endswith('.otui'):
        continue
    old = side(secs[f], ' -')
    new = side(secs[f], ' +')
    ids = lambda ls: {m.group(1) for l in ls for m in [re.match(r'\s*id:\s*(\w+)', l)] if m}
    lost = ids(old) - ids(new) - GONE.get(f, set())
    check(not lost, '%s keeps every id: lost %r' % (f, sorted(lost)))
    for g in GONE.get(f, set()):
        check(g not in ids(new), '%s: the Close button %s went for the kit X' % (f, g))

for wid, f in (('questLogWindow', 'mods/game_questlog/questlog.otui'), ('lootSplitter', 'mods/game_lootsplitter/lootsplitter.otui'),
               ('advancedOptionsWindow', 'mods/game_lootsplitter/advanced.otui')):
    check(any(l.strip() == 'id: %s' % wid for l in side(secs[f], ' +')), '%s keeps the window id %s' % (f, wid))
# ids other code reads: game_analyser (huntLogContent), lootsplitter.lua, questlog.lua, the side dock's column rules
NEED = {'mods/game_lootsplitter/lootsplitter.otui': ['contentPanel', 'huntLogContent', 'resultLogContent'],
        'mods/game_lootsplitter/advanced.otui': ['contentPanel', 'playersList', 'playerNameLabel', 'extraCostText',
                                                 'removePlayer'],
        'mods/game_questlog/questlog.otui': ['questLines', 'questContent', 'filterQuests', 'searchfilter',
                                             'completQuestsLabel', 'completQuestsValue', 'hiddenQuestsLabel',
                                             'hiddenQuestsValue', 'questTitle', 'missionContentPanel', 'missionsPanel',
                                             'missionTitle', 'missionContent', 'missionDesc', 'showInTracker',
                                             'showCompleted', 'showHidden', 'noteText', 'pinIcon', 'hideIcon',
                                             'completeIcon', 'emptyState', 'journalButton'],
        'modules/game_bugreport/bugreport.otui': [
    'contentPanel', 'bugTextEdit', 'sendButton', 'map', 'type', 'technical', 'other', 'reportTypeCategory']}
for f, need in NEED.items():
    new = '\n'.join(side(secs[f], ' +'))
    for wid in need:
        check(re.search(r'^\s*id: %s$' % wid, new, re.M) is not None, '%s has id %s' % (f, wid))


def direct_children(lines, parent_id):
    """ids of the direct children of the widget with id parent_id (by indentation)"""
    out, depth = [], None
    for i, l in enumerate(lines):
        m = re.match(r'(\s*)id:\s*(\w+)', l)
        if m and m.group(2) == parent_id:
            depth = len(m.group(1))
            continue
        if depth is None:
            continue
        ind = len(l) - len(l.lstrip())
        if l.strip() and ind < depth:
            break
        if m and len(m.group(1)) == depth + 2:
            out.append(m.group(2))
    return out


# getChildById reads direct children only: lootsplitter.lua, advanced options, game_analyser, bugreport.lua
ls = side(secs['mods/game_lootsplitter/lootsplitter.otui'], ' +')
kids = direct_children(ls, 'contentPanel')
check('huntLogContent' in kids and 'resultLogContent' in kids, 'lootsplitter: the logs are direct children of contentPanel')
ad = side(secs['mods/game_lootsplitter/advanced.otui'], ' +')
check('playersList' in direct_children(ad, 'contentPanel'), 'advanced: playersList is a direct child of contentPanel')
br = side(secs['modules/game_bugreport/bugreport.otui'], ' +')
check('bugTextEdit' in direct_children(br, 'contentPanel'), 'bugreport: bugTextEdit is a direct child of contentPanel')

# ---- otmod dependencies
for f in FILES:
    if f.endswith('.otmod'):
        added = '\n'.join(l[1:] for _, h in secs[f] for l in h if l.startswith('+'))
        check(re.search(r'dependencies:\s*\n\s+- client_chaos_theme', added) is not None,
              '%s lists client_chaos_theme' % f)

# ---- Lua
ql_old = '\n'.join(side(secs['mods/game_questlog/questlog.lua'], ' -'))
ql_add = '\n'.join(l[1:] for _, h in secs['mods/game_questlog/questlog.lua'] for l in h if l.startswith('+'))
ql_new = '\n'.join(side(secs['mods/game_questlog/questlog.lua'], ' +'))
check('#414141' in ql_old and '#414141' not in ql_new and '#484848' not in ql_new, 'questlog.lua: no row in the old greys')
check('#c0c0c0' not in ql_new and '#f4f4f4' not in ql_new, 'questlog.lua: row text in kit tokens')
check("kitColor('text.secondary')" in ql_new and "kitColor('text.primary')" in ql_new, 'questlog.lua: kit text tokens')
check('emptyState:setVisible(#questsData == 0)' in ql_add, 'questlog.lua: the empty state when no quest line came')
check(re.search(r"function openJournal\(\)\n\thide\(\)", ql_add) is not None, 'openJournal hides the log first')
check("goals.openJournal('mainquest')" in ql_add, "openJournal opens the Journal on the Main Quest")
# the window fits a 960 x 540 desktop: show() fits it before it shows (client_chaos_screenfit sees a window that fits),
# the four parts that shrink are ids of the .otui, and the numbers the Lua test reads are the patch's own
check(re.search(r'filterWidget:setCurrentIndex\(1, true\)\n\tfitScreen\(\)\n\tquestlog:show\(\)', ql_new) is not None,
      'show() fits the window to the screen before it shows')
check("local FIT_PARTS = { 'questLines', 'missionsPanel', 'questContent', 'missionContent' }" in ql_add,
      'the fit shrinks the two panels and the two tall lists')
check('local FIT_ROOM = 8\n' in ql_add and 'local FIT_MAX_SHRINK = 160\n' in ql_add, 'the fit numbers the test reads')
check('questlog:getParent() ~= root' in ql_add, 'no fit in the side dock (its column rules size the parts)')
br_new = '\n'.join(side(secs['modules/game_bugreport/bugreport.lua'], ' +'))
check('widget:setOn(widget:isFocused())' in br_new, 'bugreport.lua: the chosen category is the row on state')
check('$var-textlist' not in br_new, 'bugreport.lua: no $var colour painted')

# ---- anchor cycles: UIAnchorLayout lays out first every sibling a widget is anchored to (any edge, any axis; the parent
# is not waited on) and aborts with "anchor dependency cycle detected" when that chain comes back to the widget
ANCHOR = re.compile(r'anchors\.(top|bottom|left|right|verticalCenter|horizontalCenter|fill|centerIn):\s*(\w+)')


def widget_tree(lines):
    """the widget tree of an .otui by indentation: node = {'id', 'anchors': {edge: target id}, 'kids': [node]}"""
    root = {'id': None, 'anchors': {}, 'kids': [], 'ind': -1}
    stack = [root]
    for l in lines:
        st = l.strip()
        if not st or st.startswith('//'):
            continue
        ind = len(l) - len(l.lstrip())
        while stack[-1]['ind'] >= ind:
            stack.pop()
        if re.match(r'^[A-Z]\w*(\s*<\s*\w+)?\s*$', st):  # a widget (or a style) line
            node = {'id': None, 'anchors': {}, 'kids': [], 'ind': ind}
            stack[-1]['kids'].append(node)
            stack.append(node)
            continue
        if re.match(r'^[$@!]?[\w.-]+:\s*\|?\s*$', st):  # a state or script block ($mobile:, @onSetup: |)
            stack.append({'id': None, 'anchors': {}, 'kids': [], 'ind': ind, 'state': True})
            continue
        owner = stack[-1]
        if owner.get('state'):
            continue
        m = re.match(r'id:\s*(\w+)$', st)
        if m:
            owner['id'] = m.group(1)
        m = ANCHOR.match(st)
        if m:
            owner['anchors'][m.group(1)] = m.group(2)
    return root


def anchor_cycles(root, extra=None):
    """the anchor cycles among the siblings of every widget; extra = {id: {edge: target id or None}} over the anchors"""
    found = []

    def walk(node):
        kids = node['kids']
        deps = {}
        for i, k in enumerate(kids):
            anchors = dict(k['anchors'])
            for edge, tgt in ((extra or {}).get(k['id']) or {}).items():
                if tgt is None:
                    anchors.pop(edge, None)
                else:
                    anchors[edge] = tgt
            ds = set()
            for tgt in anchors.values():
                if tgt == 'prev':
                    if i > 0:
                        ds.add(i - 1)
                elif tgt == 'next':
                    if i + 1 < len(kids):
                        ds.add(i + 1)
                elif tgt != 'parent':
                    ds |= {j for j, o in enumerate(kids) if o['id'] == tgt}
            deps[i] = ds
        state = {}

        def visit(i, path):
            if state.get(i) == 1:
                cyc = path[path.index(i):] + [i]
                found.append([kids[j]['id'] or '#%d' % j for j in cyc])
                return
            if state.get(i) == 2:
                return
            state[i] = 1
            for j in sorted(deps[i]):
                visit(j, path + [i])
            state[i] = 2
        for i in range(len(kids)):
            visit(i, [])
        for k in kids:
            walk(k)
    walk(root)
    return found


for f in FILES:
    if f.endswith('.otui'):
        cyc = anchor_cycles(widget_tree(side(secs[f], ' +')))
        check(not cyc, '%s has no anchor cycle: %r' % (f, cyc))
# the side dock's column anchors over the Quest Log (game_chaosdock/chaosdockcolumn.lua, the col edges of its rules)
dock = read(os.path.join(CLIENT, 'overlay', 'modules', 'game_chaosdock', 'chaosdockcolumn.lua'))
qblock = dock[dock.index("['Quest Log']"):]
qblock = qblock[:qblock.index('\n  } },\n')]
extra = {}
for m in re.finditer(r"\{ id = '(\w+)', col = \{([^}]*)\}", qblock):
    for e in re.finditer(r"\b(top|bottom|left|right) = (?:'(\w+)\.\w+'|false)", m.group(2)):
        extra.setdefault(m.group(1), {})[e.group(1)] = e.group(2)
check(len(extra) >= 5, 'dock column anchors of the Quest Log found: %r' % sorted(extra))
qnew = side(secs['mods/game_questlog/questlog.otui'], ' +')
cyc = anchor_cycles(widget_tree(qnew), extra)
check(not cyc, 'questlog.otui in the dock column has no anchor cycle: %r' % cyc)
# the check itself: the first 0244 form (each count value centred on prev, its label) is found
bad = [l.replace('showCompleted.verticalCenter', 'prev.verticalCenter').replace('showHidden.verticalCenter',
                                                                                  'prev.verticalCenter') for l in qnew]
bad_cyc = anchor_cycles(widget_tree(bad))
check(any('completQuestsValue' in c for c in bad_cyc) and any('hiddenQuestsValue' in c for c in bad_cyc),
      'the cycle check finds the old cycles: %r' % bad_cyc)

# ---- pt-BR of every tr() key the new windows read
ptbr = read(os.path.join(CLIENT, 'overlay', 'modules', 'client_chaos_locale', 'pt_br.lua'))
keys = set()
for f in FILES:
    if f.endswith('.otmod'):
        continue
    new = '\n'.join(side(secs[f], ' +'))
    if f.endswith('questlog.otui') and 'QuestTrackerLabel <' in new:
        new = new.split('QuestTrackerLabel <')[0]  # the tracker mini window is not part of the patch
    keys |= {m.group(2) for m in re.finditer(r"""tr\(\s*(['"])((?:(?!\1).)*)\1""", new)}
for key in sorted(keys):
    check('["%s"]' % key in ptbr, 'pt-BR of %r' % key[:60])
check(len(keys) > 30, 'only %d tr() keys found: the windows moved?' % len(keys))


# ---- kitColor and openJournal in Lua
def cut(src, head):
    start = src.index(head)
    end = src.index('\nend', start) + 4
    return src[start:end]


LUA = r'''
local hidden, opened = 0, nil
function hide() hidden = hidden + 1 end
modules = { game_goals = { openJournal = function(key) opened = key; assert(hidden == 1, 'hidden first') end } }
%s
%s
%s
local fails = 0
local function eq(a, b, what) if a ~= b then fails = fails + 1; print('FAIL ' .. what .. ': ' .. tostring(a)) end end
eq(kitColor('text.primary'), '#f0e4d0', 'no kit: the text.primary hex')
eq(kitColor('text.secondary'), '#b5a68e', 'no kit: the text.secondary hex')
ChaosKit = { color = function(n) return n == 'text.primary' and '#000001' or '#000002' end }
eq(kitColor('text.primary'), '#000001', 'the kit token')
openJournal()
eq(opened, 'mainquest', 'the Journal on the Main Quest')
modules.game_goals = nil
openJournal()
eq(hidden, 2, 'no game_goals: the log still hides, nothing breaks')
-- the fit to a low screen: 560 tall on 540 is 28 lower (532: 8 px of room), 720 and a 524 phone window keep their size
eq(fitShrink(560, 540), 28, 'desktop window on 960 x 540: 28 px lower')
eq(fitShrink(560, 720), 0, 'desktop at 1280 x 720: no change')
eq(fitShrink(524, 540), 0, 'phone window ($mobile 524) on 540: no change')
eq(fitShrink(560, 300), 160, 'a tiny screen: at most 160, the rest scrolls')
eq(fitShrink(560, nil), 0, 'no screen yet: no change')
os.exit(fails == 0 and 0 or 1)
''' % (cut(ql_add, 'local function kitColor(name)').replace('local function', 'function', 1),
       cut(ql_add, 'function openJournal()'),
       'local FIT_ROOM = 8\nlocal FIT_MAX_SHRINK = 160\n' + cut(ql_add, 'function fitShrink('))

lua = shutil.which('luajit') or shutil.which('lua5.3')
if lua:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'q.lua')
        with open(path, 'w') as fh:
            fh.write(LUA)
        r = subprocess.run([lua, path], capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr)
        check(r.returncode == 0, 'kitColor and openJournal in ' + os.path.basename(lua))
else:
    print('oldwindows_patch_test: no luajit or lua5.3, the Lua part skipped')

# ---- a real tree
base = os.environ.get('BASE_TREE')
if base and patch:
    tmp = tempfile.mkdtemp()
    try:
        tree = os.path.join(tmp, 't')
        os.makedirs(tree)
        for f in FILES:
            os.makedirs(os.path.join(tree, os.path.dirname(f)), exist_ok=True)
            shutil.copy(os.path.join(base, f), os.path.join(tree, f))
        r = subprocess.run([patch, '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tree,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies on BASE_TREE: ' + r.stdout + r.stderr)
        for lua_bin in [b for b in (shutil.which('luajit'), shutil.which('lua5.3')) if b]:
            for f in FILES:
                if f.endswith('.lua'):
                    r = subprocess.run([lua_bin, '-e', "assert(loadfile('%s'))" % os.path.join(tree, f)],
                                       capture_output=True, text=True)
                    check(r.returncode == 0, '%s parses in %s: %s' % (f, os.path.basename(lua_bin), r.stderr))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print('oldwindows_patch_test: %d failed' % fails)
    sys.exit(1)
print('oldwindows_patch_test: OK')
