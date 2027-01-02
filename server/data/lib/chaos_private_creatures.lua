-- chaos_private_creatures.lua: a figure of a scene that only chosen players see (O1354; engine src-patch 0122; server/README.md
-- "Private creatures (O1354)"). An NPC or a standing monster on the shared map: other players see nothing, hear nothing and walk
-- through its tile. Staff always sees it. Nobody fights it and it fights nobody: a boss fight still needs its own room.
--   local P = dofile("data/lib/chaos_private_creatures.lua")
--   local npc, private = P.npc(name, position, viewers, without)
--   local monster = P.monster(name, position, viewers)
-- `viewers`: players or character guids, at most 64. An empty table means staff only.
-- `without`: what an engine without the patch does with an NPC. "none" (the default): nothing stands there and the answer is nil.
-- "public": everybody sees it. A monster is never placed in public, where it could be fought.
-- Keep creature:getId(), never the userdata. Game.getSpectators, Tile:getCreatures and a search by name do not find it: a script
-- that lost the id cannot remove it, so remove it in the same script that placed it.
-- Plain Lua, no engine call at load (server/tests/private_creatures_test.lua).

local P = {}

-- true on an engine with src-patch 0122
function P.on()
	return Game.createPrivateNpc ~= nil and Game.createPrivateMonster ~= nil
end

-- the NPC and true when it is private; nil when it was not placed
function P.npc(name, position, viewers, without)
	assert(type(viewers) == "table", "viewers: a table of players or guids")
	assert(without == nil or without == "none" or without == "public", 'without: "none" or "public"')
	if P.on() then
		local npc = Game.createPrivateNpc(name, position, viewers)
		if npc then
			return npc, true
		end
		return nil
	end
	if without == "public" then
		local npc = Game.createNpc(name, position)
		if npc then
			return npc, false
		end
	end
	return nil
end

function P.monster(name, position, viewers)
	assert(type(viewers) == "table", "viewers: a table of players or guids")
	return P.on() and Game.createPrivateMonster(name, position, viewers) or nil
end

-- One more or one less viewer, a player or a guid. false for a creature everybody sees.
function P.show(creature, viewer)
	return P.on() and creature:addViewer(viewer) or false
end

function P.hide(creature, viewer)
	return P.on() and creature:removeViewer(viewer) or false
end

return P
