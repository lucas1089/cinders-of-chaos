-- Only the nearest NPC answers a greeting (live test 2026-10-14: the Loot Buyer stood next to the Gambler, and "hi" /
-- "trade" opened both their windows). Every NPC within its talk radius hears a player; our NPC scripts
-- (data/npc/scripts/*.lua) now pass a line on to their handler only when the player is already talking to them, or
-- when no other NPC within the talk radius stands nearer the player (same distance: the one in the straighter line, the
-- smaller sum of squares, answers; then the lower creature id). The straighter line (2026-10-21): NPCs in booths 2 apart
-- are as near by squares (2) to a player in front of one of them (the hub's stalls, npc_booths_config.lua, stand 6 apart).
-- The startup placement keeps our NPCs apart as well (data/scripts/chaos/npc_place_core.lua).
-- O1007: a line that names an NPC in the radius ("hi ysolde", "hi warden ysolde") reaches that NPC and no other, however
-- near the other stands: in a city plaza a player beside Mordecai Ashwager could not greet Warden Ysolde 3 tiles away
-- (live run 49094677243, Ostenvale). A name word is a word of the NPC's name of 3 letters or more that is not a common word
-- (of, the, da, ...); a word two NPCs of the radius share names neither of them. Only a greeting ("hi", "oi", ...) is read
-- for a name: the rest of a talk goes by focus as before.
--   ChaosNpcFocus.answers(me, others, player, radius, msg) -> bool   pure: me / others = {id, x, y, name}, player = {x, y}
--   ChaosNpcFocus.named(me, others, msg) -> true | false | nil     the name rule alone (nil: the line names no NPC near)
--   ChaosNpcFocus.hears(cid, npcHandler, msg) -> bool              in an NPC script's onCreatureSay
-- Runs in the NPC scripts' Lua state (dofile) and in server/tests/npc_place_test.lua. Lua 5.1 / LuaJIT and 5.3.
ChaosNpcFocus = ChaosNpcFocus or {}
local F = ChaosNpcFocus

F.RADIUS = 3 -- the base NPC library's talkRadius

local abs, max = math.abs, math.max

local function dist(a, p)
	return max(abs(a.x - p.x), abs(a.y - p.y))
end

local function sq(a, p)
	return (a.x - p.x) * (a.x - p.x) + (a.y - p.y) * (a.y - p.y)
end

F.COMMON = {["of"] = true, ["the"] = true, ["and"] = true, ["da"] = true, ["de"] = true, ["do"] = true, ["dos"] = true,
	["das"] = true}

local function words(text)
	local out = {}
	for w in string.gmatch(string.lower(tostring(text or "")), "[%a\128-\255]+") do
		out[#out + 1] = w
	end
	return out
end

-- the name words of an NPC (lower case, 3 letters or more, not a common word)
function F.nameWords(name)
	local out = {}
	for _, w in ipairs(words(name)) do
		if #w >= 3 and not F.COMMON[w] then
			out[w] = true
		end
	end
	return out
end

-- does the line name `me` (true), another NPC of `others` and not me (false), or no NPC (nil)? Each NPC takes its name
-- words that no other NPC of the list shares
function F.named(me, others, msg)
	if not me or not me.name or not msg then
		return nil
	end
	local said = {}
	for _, w in ipairs(words(msg)) do
		said[w] = true
	end
	local all = {me}
	for _, o in ipairs(others or {}) do
		if o.id ~= me.id and o.name then
			all[#all + 1] = o
		end
	end
	local count = {}
	local wordsOf = {}
	for i, n in ipairs(all) do
		wordsOf[i] = F.nameWords(n.name)
		for w in pairs(wordsOf[i]) do
			count[w] = (count[w] or 0) + 1
		end
	end
	local function says(i)
		for w in pairs(wordsOf[i]) do
			if count[w] == 1 and said[w] then
				return true
			end
		end
		return false
	end
	if says(1) then
		return true
	end
	for i = 2, #all do
		if says(i) then
			return false
		end
	end
	return nil
end

function F.answers(me, others, player, radius, msg)
	radius = radius or F.RADIUS
	if msg and F.greeting(msg) then
		local near = {}
		for _, o in ipairs(others or {}) do
			if o.id ~= me.id and math.max(math.abs(o.x - player.x), math.abs(o.y - player.y)) <= radius then
				near[#near + 1] = o
			end
		end
		local by = F.named(me, near, msg)
		if by ~= nil then
			return by
		end
	end
	local mine, mineSq = dist(me, player), sq(me, player)
	for _, o in ipairs(others or {}) do
		if o.id ~= me.id then
			local d = dist(o, player)
			local e = d == mine and sq(o, player) or 0
			if d <= radius and (d < mine or (d == mine and (e < mineSq or (e == mineSq and o.id < me.id)))) then
				return false
			end
		end
	end
	return true
end

F.GREET = {["hi"] = true, ["hello"] = true, ["oi"] = true, ["ola"] = true, ["olá"] = true}

-- is the line a greeting (its first word)?
function F.greeting(msg)
	local w = words(msg)[1]
	return w ~= nil and F.GREET[w] == true
end

-- the NPCs within `radius` of a position on its floor: {id, x, y, name}
function F.near(pp, radius)
	local others = {}
	for _, c in ipairs(Game.getSpectators(pp, false, false, radius, radius, radius, radius) or {}) do
		if c:isNpc() then
			local p = c:getPosition()
			if p.z == pp.z then
				others[#others + 1] = {id = c:getId(), x = p.x, y = p.y, name = c.getName and c:getName() or nil}
			end
		end
	end
	return others
end

function F.hears(cid, npcHandler, msg)
	local ok, res = pcall(function()
		local npc, player = Npc(), Player(cid)
		if npcHandler and npcHandler.isFocused and npcHandler:isFocused(cid) then
			-- O1007: a player talking to this NPC who greets another one near by its name ("hi ysolde") turns to that one;
			-- the rest of a talk (a word that is also a word of a near NPC's name) stays with this NPC
			if msg and npc and player and F.greeting(msg) then
				local others = F.near(player:getPosition(), npcHandler and npcHandler.talkRadius or F.RADIUS)
				local np = npc:getPosition()
				local me = {id = npc:getId(), x = np.x, y = np.y, name = npc.getName and npc:getName() or nil}
				if F.named(me, others, msg) == false then
					if npcHandler.releaseFocus then
						npcHandler:releaseFocus(cid)
					elseif npcHandler.removeFocus then
						npcHandler:removeFocus(cid)
					end
					return false
				end
			end
			return true
		end
		if not npc or not player then
			return true
		end
		local radius = npcHandler and npcHandler.talkRadius or F.RADIUS
		local pp, np = player:getPosition(), npc:getPosition()
		local others = F.near(pp, radius)
		return F.answers({id = npc:getId(), x = np.x, y = np.y, name = npc.getName and npc:getName() or nil}, others,
			{x = pp.x, y = pp.y}, radius, msg)
	end)
	return not ok or res
end
