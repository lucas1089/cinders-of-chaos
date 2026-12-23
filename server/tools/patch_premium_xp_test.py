#!/usr/bin/env python3
"""Test of patch_premium_xp.py (O868) on the stock Player:onGainExperience: the premium branch off, the low stamina branch
kept, both orders of the test, idempotent, CRLF, a player.lua without the bonus left alone, an unexpected one refused,
--dry-run, bad args; the patched function runs in luajit / lua5.3 when one is installed; the install_all.py step is wired.
Run: python3 -I server/tools/patch_premium_xp_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_premium_xp.py')
sys.path.insert(0, HERE)
import patch_premium_xp as P  # noqa: E402

STOCK = '''function Player:onGainExperience(source, exp, rawExp)
	if not source or source:isPlayer() then
		return exp
	end

	-- Apply experience stage multiplier
	exp = exp * Game.getExperienceStage(self:getLevel())

	-- Stamina modifier
	if configManager.getBoolean(configKeys.STAMINA_SYSTEM) then
		useStamina(self)

		local staminaMinutes = self:getStamina()
		if staminaMinutes > 2340 and self:isPremium() then
			exp = exp * 1.5
		elseif staminaMinutes <= 840 then
			exp = exp * 0.5
		end
	end

	return exp
end

function Player:onLoseExperience(exp)
	return exp
end
'''

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


def run(folder, *extra):
    p = subprocess.run([sys.executable, '-I', TOOL, folder] + list(extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode()


new, status = P.patch(STOCK)
check(status == 'patched', 'the stock bonus found')
check(P.MARKER in new and 'if false and staminaMinutes > 2340 and self:isPremium() then' in new, 'the premium branch off')
check('elseif staminaMinutes <= 840 then\n\t\t\texp = exp * 0.5' in new, 'the low stamina branch kept')
check(new.replace('\t\t' + P.MARKER + '\n', '').replace('if false and ', 'if ') == STOCK, 'nothing else changed')
check(P.patch(new) == (new, 'already'), 'idempotent')
swapped = STOCK.replace('staminaMinutes > 2340 and self:isPremium()', 'self:isPremium() and staminaMinutes > 2340')
check('if false and self:isPremium() and staminaMinutes > 2340 then' in P.patch(swapped)[0], 'the other order found')
crlf = STOCK.replace('\n', '\r\n')
out, st = P.patch(crlf)
check(st == 'patched' and out.count('\r\n') == crlf.count('\r\n') + 1 and '\n' not in out.replace('\r\n', ''), 'CRLF kept')
plain = STOCK.replace('staminaMinutes > 2340 and self:isPremium()', 'staminaMinutes > 2340')
check(P.patch(plain) == (plain, 'none'), 'no premium bonus: nothing to do')
odd = STOCK.replace('staminaMinutes > 2340 and self:isPremium()', 'self:isPremium()')
check(P.patch(odd)[1].startswith('unexpected'), 'another premium rule is refused')
check(P.patch('function Player:onLoseExperience(exp)\nend\n')[1] == 'Player:onGainExperience not found', 'no function')
base2400 = STOCK.replace('staminaMinutes > 2340', 'staminaMinutes > 2400')  # the base server's threshold (40 h)
out, st = P.patch(base2400)
check(st == 'patched' and 'if false and staminaMinutes > 2400 and self:isPremium() then' in out, 'any green stamina threshold found')
outside = STOCK + '\nfunction X()\n\tif staminaMinutes > 2340 and self:isPremium() then\n\tend\nend\n'
check(P.patch(outside)[0].count('if false and') == 1, 'only inside Player:onGainExperience')

# the patched function runs: a premium player at green stamina gets x1, a low stamina one x0.5
LUA_RUN = r'''
local f = assert(io.open(arg[1])):read('*a')
Game = {getExperienceStage = function() return 1 end}
configManager = {getBoolean = function() return true end}
configKeys = {STAMINA_SYSTEM = 1}
function useStamina() end
Player = {}
assert((loadstring or load)(f))()
local function pl(st)
	return {getLevel = function() return 10 end, getStamina = function() return st end, isPremium = function() return true end}
end
local src = {isPlayer = function() return false end}
print(Player.onGainExperience(pl(2400), src, 100, 100), Player.onGainExperience(pl(600), src, 100, 100))
'''
with tempfile.TemporaryDirectory() as d:
    runner = os.path.join(d, 'run.lua')
    with open(runner, 'w', encoding='utf-8') as f:
        f.write(LUA_RUN)
    for lua in ('luajit', 'lua5.3'):
        if not shutil.which(lua):
            check(os.environ.get('CI') != 'true', '%s is missing on the CI runner: the patched function did not run' % lua)
            continue
        for name, text, want in (('stock', STOCK, '150'), ('patched', new, '100')):
            src = os.path.join(d, name + '.lua')
            with open(src, 'w', encoding='utf-8') as f:
                f.write(text)
            p = subprocess.run([lua, runner, src], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            got = p.stdout.decode().split()
            check(p.returncode == 0 and len(got) == 2 and got[0].split('.')[0] == want and got[1].split('.')[0] == '50',
                  '%s %s: premium green %s, low stamina 50: %s' % (lua, name, want, got))

    ev = os.path.join(d, 'data', 'events', 'scripts')
    os.makedirs(ev)
    path = os.path.join(ev, 'player.lua')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(STOCK)
    data = os.path.join(d, 'data')
    code, text = run(data, '--dry-run')
    check(code == 0 and 'dry run' in text, 'dry run reports')
    check(open(path, encoding='utf-8').read() == STOCK, 'dry run writes nothing')
    code, text = run(data)
    check(code == 0 and 'is off' in text, 'first run patches: ' + text)
    after = open(path, encoding='utf-8').read()
    check(after == new, 'the file is the patched text')
    code, text = run(data)
    check(code == 0 and 'already' in text and open(path, encoding='utf-8').read() == after, 'second run changes nothing')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(odd)
    check(run(data)[0] == 1 and open(path, encoding='utf-8').read() == odd, 'an unexpected file is refused, untouched')
    check(run(os.path.join(d, 'nope'))[0] == 1, 'no player.lua')
    check(run(data, 'extra')[0] == 1, 'bad args')

with open(os.path.join(HERE, 'install_all.py'), encoding='utf-8') as f:
    inst = f.read()
check('def step_premiumxp(' in inst and 'patch_premium_xp.py' in inst, 'install_all.py has the step')
check("'premiumxp'" in inst and '  premiumxp ' in inst, 'the step is in the docstring and the order')

print('patch_premium_xp_test:', 'OK' if not fails else '%d failure(s)' % fails)
sys.exit(1 if fails else 0)
