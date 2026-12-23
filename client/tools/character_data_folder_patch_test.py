#!/usr/bin/env python3
"""Guard for client base patch 0260: one folder per character under /characterdata (client/BASE.md "0260"; seen
2026-12-15 in the lab: the server gives a player a new creature id at every login, so sidebars.json and the other files
under /characterdata/<id> went to a new folder each session and were never read back).

Checks on the patch text:
  * it is the only patch numbered 0260 and touches exactly the files below, with line counts that match the hunk
    headers,
  * every removed line builds a path from "/characterdata/" and a getId(), and every added line outside player.lua is
    that line with LoadedPlayer:getDataDir() in place of the id and nothing else changed,
then runs LoadedPlayer from player.lua, old and new, in LuaJIT and Lua 5.3:
  * two logins of one character with different creature ids give the same folder (the old file: two folders, the
    negative control),
  * two characters and one name on two servers give different folders, the case of the name does not matter,
  * a name with a space, an accent, a slash, dots and the characters Windows reserves gives one plain folder name,
  * a creature passed in names the folder before LoadedPlayer is set; without a name the folder is the old one.
With BASE_TREE=DIR (a tree with 0001-0260 applied) it also checks that no module there still builds a /characterdata
path from a creature id (the base helper and battle pass are removed by assemble_client.sh).
Run: python3 -I client/tools/character_data_folder_patch_test.py (standard library; skips the Lua part when no Lua is
found)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0260-character-data-folder.patch'
PLAYER = 'modules/gamelib/core/player.lua'
FILES = [PLAYER, 'modules/gamelib/items.lua', 'modules/game_npctrade/npctrade.lua', 'modules/game_topbar/topbar.lua',
         'modules/game_outfit/outfit.lua', 'modules/client_options/options.lua', 'mods/game_sidebars/sidebars.lua',
         'mods/game_cyclopedia/classes/items.lua', 'mods/game_cyclopedia/classes/magical_archive/magical_archive.lua',
         'mods/game_wheel/classes/wheelclass.lua', 'mods/game_quickloot/quickloot.lua',
         'mods/game_questlog/questlog.lua', 'mods/game_analyser/analyser.lua',
         'mods/game_analyser/classes/DropTrackerAnalyser.lua', 'mods/game_analyser/classes/HuntingAnalyser.lua',
         'mods/game_analyser/classes/ImpactAnalyser.lua', 'mods/game_analyser/classes/XPAanalyser.lua',
         'mods/game_analyser/classes/InputAnalyser.lua']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0260-')] == [NAME], 'one patch numbered 0260')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == FILES, 'files: %r' % touched)

per_file = {}
for part in re.split(r'^--- a/', text, flags=re.M)[1:]:
    per_file[part.split('\n', 1)[0].strip()] = part
old_player, new_player = [], []
for name in FILES:
    part = per_file.get(name, '')
    heads = re.findall(r'^@@ -(\d+),(\d+) \+(\d+),(\d+) @@', part, re.M)
    body = re.split(r'^@@ .*@@.*$', part, flags=re.M)[1:]
    hunks = [[l for l in h.split('\n') if l[:1] in (' ', '+', '-') and not l.startswith(('---', '+++'))] for h in body]
    check(len(hunks) >= 1, 'a hunk in %s' % name)
    for head, lines in zip(heads, hunks):
        old = sum(1 for l in lines if l[:1] in (' ', '-'))
        new = sum(1 for l in lines if l[:1] in (' ', '+'))
        check((old, new) == (int(head[1]), int(head[3])), 'hunk line counts of %s: %r against %r' % (name, (old, new), head))
        if name == PLAYER:
            check(not any(l[:1] == '-' for l in lines), 'player.lua only gains lines')
            continue
        minus = [l[1:] for l in lines if l[:1] == '-']
        plus = [l[1:] for l in lines if l[:1] == '+']
        check(len(minus) == len(plus) and minus, 'one new line for each old line in %s' % name)
        for a, b in zip(minus, plus):
            check('/characterdata/' in a and 'getId()' in a, '%s: the old line builds an id path: %s' % (name, a))
            back = re.sub(r'LoadedPlayer:getDataDir\((\w*)\)', lambda m: '"/characterdata/" .. %s:getId()' % (m.group(1) or 'LoadedPlayer'), b)
            norm = lambda s: re.sub(r'\s+', '', s)
            check(norm(back) == norm(a), '%s: only the folder changes: %s -> %s' % (name, a, b))
            check('getId' not in b, '%s: no id in the new line: %s' % (name, b))
    if name == PLAYER:
        for h in hunks:
            old_player += [l[1:] for l in h if l[:1] in (' ', '-')]
            new_player += [l[1:] for l in h if l[:1] in (' ', '+')]

LUA = r'''
local DIR, SIDE = arg[1], arg[2]
fails = 0
local function eq(a, b, what) if a ~= b then fails = fails + 1; print('FAIL ' .. SIDE .. ' ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)) end end
local function ok(c, what) if not c then fails = fails + 1; print('FAIL ' .. SIDE .. ' ' .. what) end end
G = {host = '127.0.0.1:38171'}
local saved = {host = 'beta.example:7171'}
g_settings = {getString = function(k) return saved[k] end}
LoadedPlayer = {playerId = 0, playerName = '', playerVocation = 0}
LoadedPlayer.__index = LoadedPlayer
local f = assert(io.open(DIR .. '/' .. SIDE .. '.lua', 'r')); local src = f:read('*a'); f:close()
assert((loadstring or load)(src))()
local function login(id, name) LoadedPlayer:setId(id); LoadedPlayer.playerName = name end
local function dir() if SIDE == 'new' then return LoadedPlayer:getDataDir() end return '/characterdata/' .. LoadedPlayer:getId() end
login(268435457, 'Lab Vigil'); local first = dir()
login(268435502, 'Lab Vigil'); local second = dir()
if SIDE == 'old' then
  ok(first ~= second, 'the old folder changes with the id (the defect)')
  if fails > 0 then os.exit(1) end
  print('ok old (the id folder changes at every login)')
  os.exit(0)
end
eq(first, second, 'two logins, one folder')
eq(first, '/characterdata/lab_20vigil@127_2e0_2e0_2e1_3a38171', 'the folder of Lab Vigil on the lab server')
login(268435503, 'LAB VIGIL'); eq(dir(), first, 'the case of the name')
login(268435504, 'Lab Echo'); ok(dir() ~= first, 'two characters, two folders')
G.host = 'beta.example:7171'; login(268435505, 'Lab Vigil'); local beta = dir()
ok(beta ~= first, 'one name on two servers, two folders')
G = nil; eq(dir(), beta, 'the saved host when G is gone')
G = {host = '127.0.0.1:38171'}
for _, name in ipairs({'Lab Vigil', 'Jo\195\163o', '../..\\x', 'a/b', 'CON', 'x<>:"|?*', 'name.', ' '}) do
  login(268435506, name)
  local leaf = dir():match('^/characterdata/(.*)$')
  ok(leaf and leaf ~= '', 'a folder for ' .. name)
  ok(not leaf:find('[^%w%-_@]'), 'only letters, digits, -, _ and @ for ' .. name .. ': ' .. tostring(leaf))
  ok(select(2, leaf:gsub('@', '')) == 1, 'one @ for ' .. name)
end
login(268435507, 'Jo\195\163o'); eq(dir(), '/characterdata/jo_c3_a3o@127_2e0_2e0_2e1_3a38171', 'a name with an accent')
LoadedPlayer.playerId = 0; LoadedPlayer.playerName = ''
local creature = {getName = function() return 'Lab Vigil' end, getId = function() return 268435599 end}
eq(LoadedPlayer:getDataDir(creature), first, 'a creature names the folder before LoadedPlayer is set')
eq(LoadedPlayer:getDataDir(), '/characterdata/0', 'no name: the old folder by id')
local nameless = {getName = function() return '' end, getId = function() return 77 end}
eq(LoadedPlayer:getDataDir(nameless), '/characterdata/77', 'a nameless creature: its id')
if fails > 0 then os.exit(1) end
print('ok new')
'''


def run_lua():
    interpreters = [i for i in ('luajit', 'lua5.3') if testskip.which(i)]
    if not interpreters:
        return
    tmp = tempfile.mkdtemp(prefix='chardata-folder-')
    try:
        for side, lines in (('old', old_player), ('new', new_player)):
            # the hunk holds whole functions (getId to setName); the table at the head of player.lua is set up by LUA
            src = '\n'.join(lines) + '\n'
            with open(os.path.join(tmp, side + '.lua'), 'w', encoding='utf-8') as f:
                f.write(src)
        script = os.path.join(tmp, 'run.lua')
        with open(script, 'w', encoding='utf-8') as f:
            f.write(LUA)
        for lua in interpreters:
            for side in ('old', 'new'):
                r = subprocess.run([lua, script, tmp, side], capture_output=True, text=True)
                out = (r.stdout + r.stderr).strip()
                check(r.returncode == 0, '%s %s: %s' % (lua, side, out))
                if r.returncode == 0:
                    print('%s: %s' % (lua, out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def scan_tree(base):
    left = []
    for top in ('modules', 'mods'):
        for root, _, names in os.walk(os.path.join(base, top)):
            rel = os.path.relpath(root, base).replace(os.sep, '/')
            if rel.startswith(('modules/game_battlepass', 'mods/game_battlepass', 'mods/game_helper')):
                continue
            for n in names:
                if n.endswith('.lua'):
                    for i, line in enumerate(open(os.path.join(root, n), encoding='utf-8', errors='replace'), 1):
                        if re.search(r'characterdata/"\s*\.\.\s*\w+:getId\(\)', line):
                            left.append('%s/%s:%d' % (rel, n, i))
    check(not left, 'id folders left in BASE_TREE: %r' % left)
    check('function LoadedPlayer:getDataDir' in open(os.path.join(base, PLAYER), encoding='utf-8').read(),
          'BASE_TREE has getDataDir')


run_lua()
if testskip.given('BASE_TREE', 'the dry run on the real client tree'):
    scan_tree(os.environ['BASE_TREE'])
if fails:
    print('%d failure(s)' % fails)
    sys.exit(1)
print('character_data_folder_patch_test: OK')
