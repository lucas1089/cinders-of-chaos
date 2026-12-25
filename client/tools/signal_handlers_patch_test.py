#!/usr/bin/env python3
"""Guard for client base patch 0273: base handlers that ended a signal our modules listen to (client/BASE.md "0273").

Checks the file list, applies the patch with patch --fuzz=0 on the two files rebuilt from its own old lines
(BASE_TREE=DIR dry-runs it on a real tree with 0001-0272), then runs the handlers of before and after under LuaJIT and
Lua 5.3 behind the rule of corelib's signalcall: a handler that returns true ends the signal. After the patch a module
connected later hears each signal, and the map panel gets the same handler back at the disconnect.
Run: python3 -I client/tools/signal_handlers_patch_test.py (standard library; a missing tool: tools/ci/testskip.py)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0273-handlers-without-a-return.patch'
BAR = 'modules/game_actionbar/actionbar.lua'
CIRCLE = 'modules/game_healthcircle/game_healthcircle.lua'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


check([f for f in os.listdir(PATCHES) if f.startswith('0273-')] == [NAME], 'one patch numbered 0273')
with open(os.path.join(PATCHES, NAME), encoding='utf-8', newline='') as fh:
    text = fh.read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == [BAR, CIRCLE], 'files: %r' % touched)
parts = dict((re.match(r'(\S+)', p).group(1), p) for p in re.split(r'^--- a/', text, flags=re.M)[1:])


def hunks(path):
    out = []
    for m in re.finditer(r'^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@.*\n((?:[ +\-].*\n?)*)', parts[path], re.M):
        out.append((int(m.group(1)), [l for l in m.group(2).split('\n') if l]))
    return out


def side(path, sign):
    """the lines of each hunk of a file before ('-') or after ('+') the patch"""
    return ['\n'.join(l[1:] for l in body if l[0] in (' ', sign)) for _, body in hunks(path)]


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


def head(path, name, sign):
    """the first `if` of a function of the patch, closed: all these handlers do with the options off or no bar"""
    for part in side(path, sign):
        m = re.search(r'^function %s\(.*?^\tend$' % name, part, re.M | re.S)
        if m:
            return m.group(0) + '\nend\n'
    raise SystemExit('no function %s in the patch' % name)


def program(sign):
    circle = side(CIRCLE, sign)[0]
    circle = circle[re.search(r'^(-- Chaos 0273|function initOnGeometryChange)', circle, re.M).start():]
    return """
local m_settings = { getOption = function() return false end }
local activeActionBars = {}
%s
-- a list of handlers as corelib keeps it, and its rule
local function connect(object, slots)
  for signal, slot in pairs(slots) do
    object[signal] = object[signal] or {}
    table.insert(object[signal], slot)
  end
end
local function disconnect(object, slots)
  for signal, slot in pairs(slots) do
    for i, f in ipairs(object[signal] or {}) do if f == slot then table.remove(object[signal], i) break end end
  end
end
local function signalcall(list, ...)
  for _, f in ipairs(list) do if f(...) then return true end end
  return false
end
local function heard(first, ...)
  local n = 0
  signalcall({ first, function() n = n + 1 end }, ...)
  return n
end
io.write(heard(onSpellCooldown, 5, 2000), heard(onSpellGroupCooldown, 1, 2000), heard(onUpdateActionBarStatus), ' ')

local map, seen, placed = {}, {}, 0
modules = { game_interface = { getMapPanel = function() return map end } }
function whenMapResizeChange(arg) seen[#seen + 1] = arg == map return true end
%s
initOnGeometryChange()
connect(map, { onGeometryChange = function() placed = placed + 1 end })
signalcall(map.onGeometryChange, map)
signalcall(map.onVisibleDimensionChange, map)
io.write(placed, #seen, seen[1] and seen[2] and 1 or 0, ' ')
terminateOnGeometryChange()
io.write(#map.onGeometryChange, #map.onVisibleDimensionChange)
""" % (''.join(head(BAR, f, sign) for f in ('onSpellCooldown', 'onSpellGroupCooldown', 'onUpdateActionBarStatus')), circle)


# cooldown, group, mana heard behind the bar; resize heard behind the circle, the circle placed twice with the map panel as
# its argument as before; at the end only the other module's handler is left
for sign, want in (('-', '000 021 10'), ('+', '111 121 10')):
    for lua in ('luajit', 'lua5.3'):
        if not testskip.which(lua, part='the handlers in ' + lua):
            continue
        with tempfile.NamedTemporaryFile('w', suffix='.lua', encoding='utf-8') as fh:
            fh.write(program(sign))
            fh.flush()
            r = subprocess.run([lua, fh.name], capture_output=True, text=True)
        check(r.returncode == 0 and r.stdout == want,
              '%s, %s the patch: %r in place of %r %s' % (lua, 'after' if sign == '+' else 'before', r.stdout, want, r.stderr))

if fails:
    print('signal_handlers_patch_test: %d failed' % fails)
    sys.exit(1)
print('signal_handlers_patch_test: OK')
