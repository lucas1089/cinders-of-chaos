#!/usr/bin/env python3
"""Test of patch_expedition_coins.py (O1331): base-like expedition scripts are run in Lua before and after: every balance but the two that
are paid stays, the reward is added to the balance of the same town, one never set starts at 0. An unknown script stops the step with
nothing written; a second run changes nothing; CRLF. Run: python3 -I server/tools/patch_expedition_coins_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_expedition_coins.py')
sys.path.insert(0, HERE)
import install_all  # noqa: E402

BASE = """function talk(player)
    local townStorage = player:getStorageValue(%d)
            player:setStorageValue(%d, townStorage + 200)
            local townCoin = player:getStorageValue(%d)
            player:setStorageValue(%d, townCoin + 90)
            playSoundPlayer(player, "expedition_complete.ogg")
end
"""
SCRIPTS = {'fine': BASE % (343587, 343587, 48078, 48078), 'coins': BASE % (343587, 343587, 48080, 48078), 'reputation': BASE % (343588, 343586, 48079, 48079)}
OTHERS = {'gift': 'function talk(player)\n\tplaySoundPlayer(player, "expedition_complete.ogg")\n\tplayer:addItem(1, 1)\nend\n',
          'shop': 'local had = player:getStorageValue(48078)\nplayer:setStorageValue(48078, had + 5)\n'}
RUN = """
local bad = {}
for _, row in ipairs({{"fine", 48078, 343587}, {"coins", 48078, 343587}, {"reputation", 48079, 343588}}) do
	for _, start in ipairs({-1, 0, 70}) do
		local held = {} for i = 0, 4 do held[48076 + i], held[343585 + i] = 1000 + i, 5000 + i end
		held[row[2]], held[row[3]] = start, start
		local want = {} for k, v in pairs(held) do want[k] = v end
		want[row[2]], want[row[3]] = math.max(0, start) + 90, math.max(0, start) + 200
		playSoundPlayer = function() end
		dofile(DATA .. "/npc/scripts/" .. row[1] .. ".lua")
		talk({getStorageValue = function(_, k) return held[k] end, setStorageValue = function(_, k, v) held[k] = v end})
		for k, v in pairs(want) do if held[k] ~= v then bad[#bad + 1] = row[1] .. " from " .. start .. ": " .. k .. " is " .. held[k] .. " instead of " .. v end end
	end
end
print(#bad == 0 and "ok" or table.concat(bad, "; "))
"""
failures = []


def check(ok, what):
    if not ok:
        failures.append(what)
        print('FAIL ' + what)


def tree(crlf=False, **more):
    data = tempfile.mkdtemp()
    os.makedirs(os.path.join(data, 'npc', 'scripts'))
    for name, text in dict(SCRIPTS, **dict(OTHERS, **more)).items():
        with open(os.path.join(data, 'npc', 'scripts', name + '.lua'), 'w', encoding='utf-8', newline='') as f:
            f.write(text.replace('\n', '\r\n') if crlf else text)
    return data


def read_all(data):
    folder = os.path.join(data, 'npc', 'scripts')
    out = {}
    for n in os.listdir(folder):
        with open(os.path.join(folder, n), encoding='utf-8', newline='') as f:
            out[n[:-4]] = f.read()
    return out


def tool(*args):
    r = subprocess.run([sys.executable, '-I', TOOL] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def play(lua, data):
    r = subprocess.run([lua, '-'], input='DATA = [[%s]]\n' % data.replace(os.sep, '/') + RUN, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


luas = [x for x in ('luajit', 'lua5.3') if testskip.which(x)]
data = tree()
before = read_all(data)
for lua in luas:
    check(play(lua, data) != 'ok', 'the test sees the base scripts')
check('3 script(s) changed' in tool(data, '--dry-run')[1] and read_all(data) == before, '--dry-run writes nothing')
code, out = tool(data)
after = read_all(data)
check(code == 0 and '3 script(s) changed, 0 already' in out, 'three scripts: ' + out)
check(all(after[n] == OTHERS[n] for n in OTHERS), 'the others are left alone')
for lua in luas:
    got = play(lua, data)
    check(got == 'ok', '%s: %s' % (lua, got))
code, out = tool(data)
check(code == 0 and '0 script(s) changed, 3 already' in out and read_all(data) == after, 'a second run changes nothing: ' + out)
shutil.rmtree(data)
data = tree(odd=SCRIPTS['fine'].replace('townCoin + 90', '90 + townCoin'))
before = read_all(data)
code, out = tool(data)
check(code == 1 and 'odd.lua' in out and read_all(data) == before, 'an unknown script: named, nothing written: ' + out)
shutil.rmtree(data)
data = tree(crlf=True)
check(tool(data)[0] == 0 and all('\n' not in t.replace('\r\n', '') for t in read_all(data).values()), 'CRLF kept')
shutil.rmtree(data)
check(tool()[0] == 1 and tool(tempfile.gettempdir())[0] == 1, 'bad args')
check(install_all.STEPS.count('expeditioncoins') == 1 and hasattr(install_all, 'step_expeditioncoins'), 'the install step')
print('patch_expedition_coins_test: %d failure(s)%s' % (len(failures), '' if luas else ' (no Lua: the rewards did not run)'))
sys.exit(1 if failures else 0)
