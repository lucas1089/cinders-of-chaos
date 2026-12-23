#!/usr/bin/env python3
"""Guard for client base patch 0269: the arrows walk beside WASD and Chat Off is the default on a computer (owner 2026-12-23,
client/BASE.md "0269").

Checks the file list and the hunk shape, applies the patch with patch --fuzz=0 on the three files rebuilt from its own old
lines (BASE_TREE=DIR dry-runs it on a real tree with 0001-0267), then runs the new Lua under LuaJIT and Lua 5.3: the keys
bound and released on a computer and on a phone, the chat default once per options file, and the stock M of the old map.
Run: python3 -I client/tools/arrows_chat_off_patch_test.py (standard library; a missing tool: tools/ci/testskip.py)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0269-arrows-and-chat-off.patch'
WALK = 'modules/game_walking/walking.lua'
KEYS = 'modules/corelib/keybinds.lua'
OPTIONS = 'modules/client_options/options.lua'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.startswith('0269-'))
check(files == [NAME], 'one patch numbered 0269')
with open(os.path.join(PATCHES, NAME), encoding='utf-8', newline='') as fh:
    text = fh.read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == [OPTIONS, KEYS, WALK], 'files: %r' % touched)
parts = dict((re.match(r'(\S+)', p).group(1), p) for p in re.split(r'^--- a/', text, flags=re.M)[1:])


def hunks(path):
    out = []
    for m in re.finditer(r'^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@.*\n((?:[ +\-].*\n?)*)', parts[path], re.M):
        out.append((int(m.group(1)), [l for l in m.group(2).split('\n') if l]))
    return out


def side(path, sign):
    """the lines of each hunk of a file before ('-') or after ('+') the patch"""
    return ['\n'.join(l[1:].rstrip('\r') for l in body if l[0] in (' ', sign)) for _, body in hunks(path)]


if testskip.which('patch', part='the apply'):
    with tempfile.TemporaryDirectory() as d:
        for path in touched:
            lines = []
            for start, body in hunks(path):
                lines += ['-- filler'] * (start - 1 - len(lines))
                lines += [l[1:] for l in body if l[0] in ' -']
            full = os.path.join(d, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'w', encoding='utf-8', newline='') as fh:
                fh.write('\n'.join(lines + ['-- filler'] * 5) + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', d, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies with --fuzz=0: ' + r.stdout + r.stderr)
    base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
    if base:
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-d', base, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies on BASE_TREE: ' + r.stdout + r.stderr)

bind, unbind = side(WALK, '+')
bind = bind[bind.index('function bindKeys()'):] + '\nend\n'
unbind = unbind[unbind.index('function unbindKeys()'):] + '\nend\n'
opts = side(OPTIONS, '+')
once = opts[0][opts[0].index('local function chatOffOnce'):opts[0].index('function init()')]
check('Options.chatOptions = Options.array["chatOptions"]\n\tchatOffOnce(Options.chatOptions)\n'
      '\tOptions.isChatOnEnabled = Options.chatOptions["chatModeOn"]' in opts[1], 'the default is set before it is read')
keys = side(KEYS, '+')[0]
branch = re.search(r"elseif action == 'ShowCyclopediaMap' and item\.keysequence == 'M' then\n +table\.remove\(list, i\)", keys)
check(branch is not None, 'only the stock M of the old map goes')
again = side(KEYS, '+')[1]
again = again[again.index("  local walking = modules.game_walking"):again.index('function KeyBinds:setup()')].rstrip()

LUA = r'''
local mobile = false
g_app = { isMobile = function() return mobile end }
North, East, South, West, NorthEast, SouthEast, NorthWest, SouthWest = 'n', 'e', 's', 'w', 'ne', 'se', 'nw', 'sw'
local held = {}
function bindWalkKey(key, dir) assert(not held[key], key .. ' twice') held[key] = dir end
function unbindWalkKey(key, dir) assert(held[key] == dir, key .. ' was not bound') held[key] = nil end
%s
%s
%s
local function count() local n = 0 for _ in pairs(held) do n = n + 1 end return n end
bindKeys()
assert(count() == 4 and held.Up == North and held.Right == East and held.Down == South and held.Left == West, 'the four arrows')
unbindKeys()
assert(count() == 0, 'the arrows are released')
mobile = true
bindKeys()
assert(count() > 4 and held.Up == North and held.NUp == North, 'the phone keeps the keypad')
mobile = false

local chat = { chatModeOn = true, other = 1 }
chatOffOnce(chat)
assert(chat.chatModeOn == false and chat.chaosChatOffV1 == true and chat.other == 1, 'off by default')
chat.chatModeOn = true
chatOffOnce(chat)
assert(chat.chatModeOn == true, 'the choice of the player stays')
mobile = true
local phone = { chatModeOn = true }
chatOffOnce(phone)
assert(phone.chatModeOn == true and phone.chaosChatOffV1 == nil, 'the phone is not touched')

local on, calls = true, 0
modules = { game_walking = { isEnableWSAD = function() return on end, enableWSAD = function(force) assert(force) calls = calls + 1 end } }
local function endOfReset(chatType)
%s
endOfReset('chatOff') assert(calls == 1, 'WASD comes back after the reset of a Chat Off set')
endOfReset('chatOn') on = false endOfReset('chatOff') assert(calls == 1, 'and only while WASD is on')
modules = {} endOfReset('chatOff')
''' % (bind, unbind, once, again)
found = [lua for lua in ('luajit', 'lua5.3') if testskip.which(lua, part='the new Lua in ' + lua)]
for lua in found:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'm.lua')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(LUA)
        r = subprocess.run([lua, path], capture_output=True, text=True)
        check(r.returncode == 0, 'the new Lua in %s: %s' % (lua, r.stdout + r.stderr))

if fails:
    print('arrows_chat_off_patch_test: %d failed' % fails)
    sys.exit(1)
print('arrows_chat_off_patch_test: OK')
