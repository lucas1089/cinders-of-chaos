#!/usr/bin/env python3
"""Test of patch_base_chest_storage.py (O1038): the patch on the shape of the base quest chest script, what the patched
script does for chest uid 37121 and another chest (run in Lua against a mock), idempotent, CRLF, dry run, a refusal on
unknown code, the install_all.py step, the storage key free in chaos_constants.lua. When CHAOS_BASE_DATA names a base
server data folder the real file is checked too. Run: python3 -I server/tools/patch_base_chest_storage_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch_base_chest_storage as P  # noqa: E402

BASE = testskip.given('CHAOS_BASE_DATA', 'the checks on the real base data')
fails = 0


def ok(c, m):
    global fails
    if not c:
        fails += 1
        print('FAIL', m)


SCRIPT = '''local specialQuests = {
	[2215] = 50001
}

function onUse(player, item, fromPosition, target, toPosition, isHotkey)
	local storage = specialQuests[item.actionid]
	if not storage then
		storage = item.uid
		if storage > 65535 then
			return false
		end
	end

	if player:getStorageValue(storage) > 0 then
		return "empty"
	end
	player:setStorageValue(storage, 1)
	return "looted"
end
'''

tmp = tempfile.mkdtemp()
try:
    d = os.path.join(tmp, 'data')
    os.makedirs(os.path.join(d, 'actions', 'scripts', 'quests'))
    path = os.path.join(d, P.TARGET)
    with open(path, 'w', newline='') as f:
        f.write(SCRIPT)
    run = lambda *a: subprocess.run([sys.executable, '-I', os.path.join(HERE, 'patch_base_chest_storage.py')] + list(a),
                                    capture_output=True, text=True)
    r = run(d, '--dry-run')
    ok(r.returncode == 0 and 'would change' in r.stdout, 'dry run: ' + r.stdout)
    ok(open(path).read() == SCRIPT, 'the dry run writes nothing')
    r = run(d)
    ok(r.returncode == 0 and '1 file changed' in r.stdout, 'run: ' + r.stdout)
    text = open(path).read()
    ok(P.MARKER in text and 'storage = 7101090' in text, 'patched')
    r = run(d)
    ok('nothing to change' in r.stdout and open(path).read() == text, 'idempotent')
    lua = testskip.which('luajit', 'lua5.3')
    if lua:
        probe = os.path.join(tmp, 'probe.lua')
        with open(probe, 'w') as f:
            f.write('dofile(%r)\n' % path + '''
local store = {[37121] = 1}
local p = {getStorageValue = function(_, k) return store[k] or -1 end, setStorageValue = function(_, k, v) store[k] = v end}
local a = onUse(p, {actionid = 2000, uid = 37121})
local b = onUse(p, {actionid = 2000, uid = 37121})
local c = onUse(p, {actionid = 2000, uid = 5000})
print(a, b, c, store[7101090], store[37121], store[5000])
''')
        out = subprocess.run([lua, probe], capture_output=True, text=True).stdout.split()
        ok(out == ['looted', 'empty', 'looted', '1', '1', '1'],
           'a ship owner loots chest 37121 once, its mark in 7101090, another chest as before: %s' % out)
    # CRLF
    with open(path, 'w', newline='') as f:
        f.write(SCRIPT.replace('\n', '\r\n'))
    r = run(d)
    crlf = open(path, newline='').read()
    ok(r.returncode == 0 and P.MARKER in crlf and crlf.count('\n') == crlf.count('\r\n'), 'CRLF kept')
    # refusal
    with open(path, 'w', newline='') as f:
        f.write('function onUse() return true end\n')
    r = run(d)
    ok(r.returncode == 1 and 'REFUSED' in r.stdout, 'unknown code is refused')
    # missing file
    r = run(os.path.join(tmp, 'nothing'))
    ok(r.returncode == 0 and 'skipped' in r.stdout, 'no file: skipped')
finally:
    shutil.rmtree(tmp)

with open(os.path.join(HERE, 'install_all.py'), encoding='utf-8') as f:
    inst = f.read()
ok('def step_cheststorage(' in inst and 'patch_base_chest_storage.py' in inst, 'install_all.py has the step')
ok("'cheststorage'" in inst and '  cheststorage ' in inst, 'the step is in the docstring and the order')
with open(os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'chaos_constants.lua'), encoding='utf-8') as f:
    const = f.read()
ok('chestRemap = 7101090' in const, 'chaos_constants.lua names the storage')
if BASE:
    real = os.path.join(BASE, P.TARGET)
    if os.path.isfile(real):
        with open(real, encoding='utf-8', errors='surrogateescape') as f:
            t = f.read().replace('\r\n', '\n')
        ok(P.MARKER in t or t.count(P.ANCHOR) == 1, 'the real base script has the anchor or the patch')

print('patch_base_chest_storage_test: %s' % ('ok' if fails == 0 else '%d failures' % fails))
sys.exit(1 if fails else 0)
