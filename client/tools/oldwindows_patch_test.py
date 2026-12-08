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
  * bugreport.lua: the chosen category is the kit row's on state, nothing painted by a $var colour,
  * every tr() key the new windows read has its pt-BR entry,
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
br_new = '\n'.join(side(secs['modules/game_bugreport/bugreport.lua'], ' +'))
check('widget:setOn(widget:isFocused())' in br_new, 'bugreport.lua: the chosen category is the row on state')
check('$var-textlist' not in br_new, 'bugreport.lua: no $var colour painted')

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
os.exit(fails == 0 and 0 or 1)
''' % (cut(ql_add, 'local function kitColor(name)').replace('local function', 'function', 1),
       cut(ql_add, 'function openJournal()'))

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
