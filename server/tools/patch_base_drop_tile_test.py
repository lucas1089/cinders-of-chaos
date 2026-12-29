#!/usr/bin/env python3
"""Test of patch_base_drop_tile.py (O1271) on the base player.lua lines, run in Lua on mock tiles before and after the patch: a tile with only
its ground (Tile:getItems() is nil there, as in the engine), with an item, with a pad as an item or as the ground; idempotent, CRLF, a file
without the loop left alone, --dry-run, bad args, the install step.
Run: python3 -I server/tools/patch_base_drop_tile_test.py"""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'patch_base_drop_tile.py')
sys.path.insert(0, HERE)
import patch_base_drop_tile as P  # noqa: E402

# the base lines (data/events/scripts/player.lua), onMoveItem cut to the pad's refusal; isPadId and its ids are stand-ins
STOCK = '''local PAD_AID = 46201
local function isPadId(id)
  return id == 500
end

local function isPadItem(it)
  return it and it:isItem() and isPadId(it:getId()) and it:getActionId() == PAD_AID
end

local function tileHasPad(tile)
  if not tile then return false end

  local g = tile:getGround()
  if isPadItem(g) then
    return true
  end

  if tile.getItems then
    for _, it in ipairs(tile:getItems()) do
      if isPadItem(it) then
        return true
      end
    end
  else
    local n = tile:getThingCount()
    for i = 0, n - 1 do
      local th = tile:getThing(i)
      if isPadItem(th) then
        return true
      end
    end
  end

  return false
end

function Player:onMoveItem(item, count, fromPosition, toPosition, fromCylinder, toCylinder)
	if toPosition.x ~= CONTAINER_POSITION then
		local tile = (toCylinder and toCylinder.isTile and toCylinder:isTile()) and toCylinder or Tile(toPosition)
		if tile and tileHasPad(tile) then
		self:sendCancelMessage("You cannot drop items on a portal.")
		toPosition:sendMagicEffect(CONST_ME_POFF)
		return RETURNVALUE_NOTPOSSIBLE
		end
	end
	return RETURNVALUE_NOERROR
end
'''

RUN = r'''
Player, CONTAINER_POSITION, CONST_ME_POFF, RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE = {}, 65535, 3, "moved", "refused"
local function item(id, aid)
	return {isItem = function() return true end, getId = function() return id end, getActionId = function() return aid or 0 end}
end
local function tile(ground, items) -- items nil: no item list, as Tile:getItems() answers in the engine
	return {isTile = function() return true end, getGround = function() return ground end, getItems = function() return items end}
end
dofile(arg[1])
local said = 0
local me = setmetatable({sendCancelMessage = function() said = said + 1 end}, {__index = Player})
local to = {x = 100, y = 100, z = 7, sendMagicEffect = function() end}
for _, t in ipairs({tile(item(1)), tile(item(1), {}), tile(item(1), {item(2), item(500)}), tile(item(1), {item(2), item(500, 46201)}),
		tile(item(500, 46201)), tile(nil)}) do
	local ok, res = pcall(me.onMoveItem, me, item(7), 1, to, to, nil, t)
	io.write(ok and res or "ERROR", " ") -- luajit: "bad argument #1 to 'ipairs' (table expected, got nil)"; 5.3 says it otherwise
end
print(said)
'''
#        bare  empty list  items  pad item  pad ground  no ground
OLD = 'ERROR moved moved refused refused ERROR 2'
FIXED = 'moved moved moved refused refused moved 2'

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
        f, r = os.path.join(d, 'player.lua'), os.path.join(d, 'run.lua')
        with open(f, 'w', newline='') as h:
            h.write(text)
        with open(r, 'w') as h:
            h.write(RUN)
        p = subprocess.run([lua, r, f], capture_output=True, text=True, timeout=30)
        return p.stdout.strip() if p.returncode == 0 else 'ERR ' + p.stderr.strip()[:200]
    finally:
        shutil.rmtree(d)


def main():
    new, status = P.patch(STOCK)
    check(status == 'patched' and new == STOCK.replace('tile:getItems())', 'tile:getItems() or {})'), 'only the loop changed: %s' % status)
    check(P.patch(new) == (new, 'already'), 'idempotent')
    crlf, st = P.patch(STOCK.replace('\n', '\r\n'))
    check(st == 'patched' and crlf == new.replace('\n', '\r\n'), 'CRLF kept')
    check(P.patch(crlf) == (crlf, 'already'), 'idempotent on CRLF')
    other = 'local function other(tile)\n  for _, it in ipairs(tile:getItems()) do end\nend\n'
    for what, text in (('no tileHasPad', other), ('a loop outside tileHasPad', 'local function tileHasPad(tile)\n  return false\nend\n' + other)):
        check(P.patch(text) == (text, 'nothing'), what + ': left alone')

    ran = 0
    for lua in ('luajit', 'lua5.3'):
        if not testskip.which(lua):
            continue
        ran += 1
        for what, text, want in (('stock', STOCK, OLD), ('patched', new, FIXED), ('patched CRLF', crlf, FIXED)):
            got = lua_run(text, lua)
            check(got == want, '%s %s:\n  %s\n  %s' % (lua, what, got, want))
    check(ran > 0, 'luajit or lua5.3 found')

    d = tempfile.mkdtemp()
    try:
        path = os.path.join(d, *P.FILE)
        os.makedirs(os.path.dirname(path))
        with open(path, 'w', newline='') as f:
            f.write(STOCK)

        def tool(*args):
            return subprocess.run([sys.executable, '-I', TOOL, *args], capture_output=True, text=True)

        def held():
            with open(path, newline='') as f:
                return f.read()
        out = tool(d, '--dry-run')
        check(out.returncode == 0 and 'dry run' in out.stdout and held() == STOCK, 'a dry run writes nothing')
        out = tool(d)
        check(out.returncode == 0 and held() == new, 'written')
        check('already' in tool(d).stdout and held() == new, 'second run: already')
        check(tool().returncode == 1, 'bad args')
        check(tool(os.path.join(d, 'none')).returncode == 1, 'no player.lua')
    finally:
        shutil.rmtree(d)

    with open(os.path.join(HERE, 'install_all.py'), encoding='utf-8') as f:
        inst = f.read()
    check("tool('patch_base_drop_tile.py')" in inst and "'droptile'" in inst, 'install_all.py step droptile')

    if fails:
        print('patch_base_drop_tile_test: %d FAILED' % fails)
        return 1
    print('patch_base_drop_tile_test: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
