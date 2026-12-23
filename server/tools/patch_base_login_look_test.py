#!/usr/bin/env python3
"""Test of patch_base_login_look.py (O822) on the base login.lua lines: the stored-look restore runs in Lua on a mock player
before and after the patch (before: a death left the storages of an older session and the login put look 128 back over the
saved 137; after: the saved look stays, a ship look saved after a crash aboard still gets the stored look back), the marker,
idempotent, CRLF, a file without the line left alone, --dry-run, bad args; and the install_all.py step is wired.
Run: python3 -I server/tools/patch_base_login_look_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_base_login_look.py')
sys.path.insert(0, HERE)
import patch_base_login_look as P  # noqa: E402

# the base lines (data/creaturescripts/scripts/login.lua of the base server), cut to the restore
STOCK = '''local function setStoredOutfit(player, storedLookType, storedLookAddons, storedLookWings, storedLookAura, storedLookShader)
    local playerOutfit = player:getOutfit()

    if storedLookType > 0 then
        playerOutfit.lookType = storedLookType
    end
    if storedLookAddons > 0 then
        playerOutfit.lookAddons = storedLookAddons
    end
    if storedLookWings > 0 then
        playerOutfit.lookWings = storedLookWings
    end
    if storedLookAura > 0 then
        playerOutfit.lookAura = storedLookAura
    end
    if storedLookShader > 0 then
        playerOutfit.lookShader = storedLookShader
    end

    player:setOutfit(playerOutfit)
end

function onLogin(player)
	local storedLookType = player:getStorageValue(709919)
	local storedLookAddons = player:getStorageValue(709920)
	local storedLookWings = player:getStorageValue(709921)
	local storedLookAura = player:getStorageValue(709922)
	local storedLookShader = player:getStorageValue(709923)

if storedLookType > 0 or storedLookAddons > 0 or storedLookWings > 0 or storedLookAura > 0 or storedLookShader > 0 then
    setStoredOutfit(player, storedLookType, storedLookAddons, storedLookWings, storedLookAura, storedLookShader)
end

	return true
end
'''

# a mock player: the saved outfit, the storages and the looks it can wear (Player:hasOutfit); prints the look after the login
RUN = r'''
dofile(arg[1])
local function mk(look, stored, wearable)
	local p = {o = {lookType = look, lookHead = 5, lookBody = 62, lookLegs = 58, lookFeet = 36, lookAddons = 0}}
	function p:getOutfit()
		local c = {}
		for k, v in pairs(self.o) do c[k] = v end
		return c
	end
	function p:setOutfit(o) self.o = o end
	function p:getStorageValue(k) return stored[k] or -1 end
	function p:hasOutfit(l) return wearable[l] == true end
	return p
end
-- a death after the change to 137: the storages still hold 128 of the first session's logout
local a = mk(137, {[709919] = 128, [709920] = 0}, {[128] = true, [137] = true})
onLogin(a)
-- a ship look (1110, not an outfit) saved after a crash aboard: the stored look (the one before boarding) comes back
local b = mk(1110, {[709919] = 137, [709920] = 0}, {[137] = true})
onLogin(b)
-- a normal logout: the storages hold the saved look
local c = mk(139, {[709919] = 139, [709920] = 0}, {[139] = true})
onLogin(c)
print(a.o.lookType .. " " .. a.o.lookBody .. " " .. b.o.lookType .. " " .. c.o.lookType)
'''

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)
    return cond


def lua_run(text, lua):
    d = tempfile.mkdtemp()
    try:
        f, r = os.path.join(d, 'login.lua'), os.path.join(d, 'run.lua')
        with open(f, 'w') as h:
            h.write(text)
        with open(r, 'w') as h:
            h.write(RUN)
        p = subprocess.run([lua, r, f], capture_output=True, text=True, timeout=30)
        return p.stdout.strip() if p.returncode == 0 else 'ERR ' + p.stderr.strip()[:200]
    finally:
        shutil.rmtree(d)


def main():
    new, status = P.patch(STOCK)
    check(status == 'patched', 'patched: %s' % status)
    check(P.MARKER in new, 'marker')
    check(new.count('    setStoredOutfit(player, storedLookType') == 1, 'the restore call kept')
    check(STOCK.replace(STOCK[STOCK.index('if storedLookType > 0 or'):STOCK.index('    setStoredOutfit(player, storedLookType')], '')
          == new.replace(new[new.index(P.MARKER):new.index('    setStoredOutfit(player, storedLookType')], ''), 'only the condition changed')
    again, st2 = P.patch(new)
    check(st2 == 'already' and again == new, 'idempotent')
    crlf, st3 = P.patch(STOCK.replace('\n', '\r\n'))
    check(st3 == 'patched' and '\n' not in crlf.replace('\r\n', ''), 'CRLF kept')
    check(P.patch('function onLogin(player)\n\treturn true\nend\n')[1] == 'nothing', 'a file without the line is left alone')

    ran = 0
    for lua in ('luajit', 'lua5.3'):
        if not testskip.which(lua):
            continue
        ran += 1
        # before: the stale storages put look 128 back over the saved 137 (colours kept): the bug of the tester report
        check(lua_run(STOCK, lua) == '128 62 137 139', '%s stock: %s' % (lua, lua_run(STOCK, lua)))
        # after: the saved look stays; the ship look still gets the stored look back
        check(lua_run(new, lua) == '137 62 137 139', '%s patched: %s' % (lua, lua_run(new, lua)))
    check(ran > 0, 'luajit or lua5.3 found')

    d = tempfile.mkdtemp()
    try:
        sd = os.path.join(d, 'creaturescripts', 'scripts')
        os.makedirs(sd)
        path = os.path.join(sd, 'login.lua')
        with open(path, 'w', newline='') as f:
            f.write(STOCK)
        out = subprocess.run([sys.executable, '-I', TOOL, d, '--dry-run'], capture_output=True, text=True)
        check(out.returncode == 0 and 'dry run' in out.stdout, 'dry run: %s' % out.stdout)
        check(open(path).read() == STOCK, 'dry run writes nothing')
        out = subprocess.run([sys.executable, '-I', TOOL, d], capture_output=True, text=True)
        check(out.returncode == 0 and P.MARKER in open(path).read(), 'written')
        out = subprocess.run([sys.executable, '-I', TOOL, d], capture_output=True, text=True)
        check('already' in out.stdout, 'second run: already')
        out = subprocess.run([sys.executable, '-I', TOOL], capture_output=True, text=True)
        check(out.returncode == 1, 'bad args')
        out = subprocess.run([sys.executable, '-I', TOOL, os.path.join(d, 'none')], capture_output=True, text=True)
        check(out.returncode == 1, 'no login.lua')
    finally:
        shutil.rmtree(d)

    with open(os.path.join(HERE, 'install_all.py')) as f:
        inst = f.read()
    check("tool('patch_base_login_look.py')" in inst and "'loginlook'" in inst, 'install_all.py step loginlook')

    if fails:
        print('patch_base_login_look_test: %d FAILED' % fails)
        return 1
    print('patch_base_login_look_test: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
