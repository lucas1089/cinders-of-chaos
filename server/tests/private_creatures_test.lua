-- Unit test: the helper of private creatures on an engine with and without src-patch 0122 (data/lib/chaos_private_creatures.lua,
-- O1354). The engine's side: tools/private_creatures_patch_test.py. Run from server/: luajit tests/private_creatures_test.lua
local P = dofile("data/lib/chaos_private_creatures.lua")
local calls = {}
local function log(name, answer)
	return function(a, b, c)
		calls[#calls + 1] = {name = name, a = a, b = b, c = c}
		return answer
	end
end
local function last() return calls[#calls] or {} end

local npc = {addViewer = log("add", true), removeViewer = log("remove", true)}
local pos, viewers = {x = 1, y = 2, z = 7}, {11}

-- the engine without the patch: nothing, or a public NPC when the caller asked for it; never a monster in public
Game = {createNpc = log("public", npc), createMonster = log("publicMonster", {})}
assert(not P.on())
assert(P.npc("Oracle", pos, viewers) == nil and P.npc("Oracle", pos, viewers, "none") == nil and #calls == 0)
local got, private = P.npc("Oracle", pos, viewers, "public")
assert(got == npc and private == false and last().name == "public" and last().a == "Oracle" and last().b == pos)
assert(P.monster("Demon", pos, viewers) == nil and #calls == 1)
assert(P.show(npc, 11) == false and P.hide(npc, 11) == false and #calls == 1)

-- with the patch: private, with the viewers
Game.createPrivateNpc = log("npc", npc)
Game.createPrivateMonster = log("monster", "boss")
assert(P.on())
got, private = P.npc("Oracle", pos, viewers, "public")
assert(got == npc and private == true and last().name == "npc" and last().c == viewers)
assert(P.monster("Demon", pos, viewers) == "boss" and last().name == "monster" and last().c == viewers)
assert(P.show(npc, 12) == true and last().name == "add" and last().b == 12)
assert(P.hide(npc, 12) == true and last().name == "remove" and last().b == 12)

-- a refused place is nil, never a public one in its stead
Game.createPrivateNpc = log("npc", nil)
assert(P.npc("Oracle", pos, viewers, "public") == nil and last().name == "npc")

-- a wrong call says so at once
assert(not pcall(P.npc, "Oracle", pos, 11) and not pcall(P.npc, "Oracle", pos, nil) and not pcall(P.monster, "Demon", pos))
assert(not pcall(P.npc, "Oracle", pos, viewers, "everyone"))

print("private_creatures_test: OK")
