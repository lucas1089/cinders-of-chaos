-- unlocks_core.lua: the pure rules of the level-gated top menu (unlocks_config.lua; server/README.md "The top menu reveals
-- systems by level (O259)"). No engine calls; unlocks.lua is the engine side. tests/unlocks_test.lua covers it.
-- Lua 5.1 / LuaJIT and 5.3 compatible.

ChaosUnlocksCore = ChaosUnlocksCore or {}
local M = ChaosUnlocksCore

local floor = math.floor

function M.cfg()
	if not M.config then
		local ok, t = pcall(dofile, "data/scripts/chaos/unlocks_config.lua")
		M.config = ok and type(t) == "table" and t or nil
	end
	return M.config
end

-- O984: an entry whose system is switched off (its `switch` config says enabled = false). Read once a config file.
M.switches = M.switches or {}
function M.off(e)
	local f = e and e.switch
	if not f then
		return false
	end
	if M.switches[f] == nil then
		local ok, t = pcall(dofile, "data/scripts/chaos/" .. f)
		M.switches[f] = ok and type(t) == "table" and t.enabled == false
	end
	return M.switches[f]
end

-- bit i (1-based) of a stored mask (-1 = never stored = nothing set)
function M.has(mask, i)
	mask = floor(tonumber(mask) or 0)
	if mask < 0 then
		return false
	end
	return floor(mask / 2 ^ (i - 1)) % 2 == 1
end

function M.set(mask, i)
	mask = math.max(0, floor(tonumber(mask) or 0))
	if M.has(mask, i) then
		return mask
	end
	return floor(mask + 2 ^ (i - 1))
end

function M.all(n)
	return floor(2 ^ n - 1)
end

function M.index(key)
	for i, e in ipairs(M.cfg().entries) do
		if e.key == key then
			return i
		end
	end
	return nil
end

-- O1192: the level entry i asks of a character. `reached(actId)` says whether its story came to an act (nil: a map without
-- the campaign, the level alone decides). An entry it already has keeps its plain level.
function M.levelFor(i, mask, reached)
	local e = M.cfg().entries[i]
	if not e.act or not reached or M.has(mask, i) or reached(e.act) then
		return e.level
	end
	return math.max(e.level, e.late or e.level)
end

-- O1192: the task of an entry just done? value = the floors, rooms, waves or rifts of one run; missions = the bits done
-- -> the new bits, or nil
function M.missionDone(key, value, missions)
	local i = M.index(key)
	local m = i and M.cfg().entries[i].mission
	if not m or (tonumber(value) or 0) < m.need or M.has(missions, m.bit) then
		return nil
	end
	return M.set(missions, m.bit)
end

-- the entries a character at `level` has reached and not unlocked yet: indexes, lowest level first (ties by index)
function M.due(mask, level, reached)
	local out = {}
	local entries = M.cfg().entries
	for i, e in ipairs(entries) do
		if M.levelFor(i, mask, reached) <= (tonumber(level) or 0) and not M.has(mask, i) and not M.off(e) then
			out[#out + 1] = i
		end
	end
	table.sort(out, function(a, b)
		if entries[a].level ~= entries[b].level then
			return entries[a].level < entries[b].level
		end
		return a < b
	end)
	return out
end

-- the next entry to unlock: the lowest level above the character's that is not unlocked yet -> {key, level} or nil.
-- (An entry at or below the level that waits for its announcement is not "next": it is about to appear.)
function M.nextLocked(mask, level, reached)
	local best, bestLevel
	local entries = M.cfg().entries
	for i, e in ipairs(entries) do
		local need = M.levelFor(i, mask, reached)
		if need > (tonumber(level) or 0) and not M.has(mask, i) and not M.off(e) then
			if not best or need < bestLevel then
				best, bestLevel = i, need
			end
		end
	end
	if not best then
		return nil
	end
	return {key = entries[best].key, level = bestLevel, index = best}
end

-- entries added after the character's masks were made (index known+1 .. count) at a level it already passed: set in the
-- mask, silently. Returns the new mask.
function M.sync(mask, known, count, levelOf, level)
	mask = math.max(0, floor(tonumber(mask) or 0))
	level = tonumber(level) or 0
	for i = math.max(1, floor(tonumber(known) or 0) + 1), count do
		if levelOf(i) <= level then
			mask = M.set(mask, i)
		end
	end
	return mask
end

-- a character first seen: above quietAbove it gets every entry of its level unlocked and seen, silently
function M.firstMasks(level)
	local c = M.cfg()
	if (tonumber(level) or 0) > (c.quietAbove or 0) then
		local m = M.sync(0, 0, #c.entries, function(i) return c.entries[i].level end, level)
		return m, m
	end
	return 0, 0
end

function M.pace()
	local p = M.cfg().pace or {}
	return math.max(1, floor(tonumber(p.perRun) or 1)), math.max(1000, floor(tonumber(p.gapMs) or 75000))
end

local function pick(pair, lang)
	return (lang == "pt" or lang == "pt-BR") and pair[2] or pair[1]
end

-- the `state` message: the whole table (the client filters its menu by it), what is unlocked and seen, the next one.
-- all = true: the whole menu (staff, or the module off)
-- `unlocked` is what the menu opens: the entries announced (the mask) and the ones whose level the character has reached
-- and that still wait for their "New" callout (V34: the quiet first login of O761 holds the callouts until level 11 or a
-- main quest step, then one every 75 s; the menu kept them hidden all that time, so the Season Pass a level 8 character saw
-- grey "Unlocks at level 10" vanished at level 10). A waiting one is never seen yet, so it shows its "New" badge.
-- O1192: actName(actId) gives the shown name of an act: an entry the story still holds back carries it as `act`
function M.state(unlockedMask, seenMask, level, all, reached, actName)
	local c = M.cfg()
	local entries, unlocked, seen = {}, {}, {}
	level = tonumber(level) or 0
	for i, e in ipairs(c.entries) do
		local need = M.levelFor(i, unlockedMask, reached)
		entries[i] = {key = e.key, level = need, menu = e.menu,
			act = need > e.level and level < need and actName and actName(e.act) or nil}
		if M.off(e) then -- O984: switched off: listed, never unlocked (the client has no card for it)
			entries[i].off = true
		elseif not M.has(unlockedMask, i) and need <= level then
			unlocked[#unlocked + 1] = e.key
		elseif M.has(unlockedMask, i) then
			unlocked[#unlocked + 1] = e.key
			if M.has(seenMask, i) then
				seen[#seen + 1] = e.key
			end
		end
	end
	local data = {entries = entries, unlocked = unlocked, seen = seen}
	local nxt = M.nextLocked(unlockedMask, level, reached)
	if nxt then
		data.next = {key = nxt.key, level = nxt.level, act = entries[nxt.index].act}
	end
	if all then
		data.all = true
	end
	return data
end

function M.title(e, lang)
	return pick(e.title, lang)
end

-- the `new` message of entry i: the screen text and the small window
function M.announcement(i, lang)
	local e = M.cfg().entries[i]
	return {key = e.key, level = e.level, menu = e.menu, title = pick(e.title, lang),
		why = {pick(e.why[1], lang), pick(e.why[2], lang)}}
end

return M
