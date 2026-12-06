-- questguide_core.lua: pure rules of the quest guide wisp (O890; engine questguide.lua, numbers questguide_config.lua; tests
-- tests/questguide_test.lua; server/README.md "Quest guide wisp (O890)"). No engine calls. Lua 5.1 / LuaJIT / 5.3.
--
-- A target is {x, y, z, n, s}: a tile of the world, a name to show and the source that named it ("mainquest", "quests").
-- The client draws the wisp toward it; a map marker the player picks on the client wins over it there.

ChaosQuestGuideCore = ChaosQuestGuideCore or {}
local G = ChaosQuestGuideCore

local floor = math.floor

local function int(v)
	v = tonumber(v)
	if not v or v ~= v or v == math.huge or v == -math.huge then
		return nil
	end
	return floor(v)
end

-- the name cut to `max` characters (whole UTF-8 characters), control characters out
function G.name(s, max)
	s = tostring(s or ""):gsub("[%z\1-\31\127]", " ")
	s = s:gsub("^%s+", ""):gsub("%s+$", "")
	max = max or 60
	local out, count = {}, 0
	for ch in s:gmatch("[%z\1-\127\194-\244][\128-\191]*") do
		count = count + 1
		if count > max then
			break
		end
		out[#out + 1] = ch
	end
	return table.concat(out)
end

-- a clean target, or nil: x and y in 0..65535, z in 0..15
function G.clean(t, src, max)
	if type(t) ~= "table" then
		return nil
	end
	local p = type(t.pos) == "table" and t.pos or t
	local x, y, z = int(p.x), int(p.y), int(p.z)
	if not x or not y or not z or x < 0 or x > 65535 or y < 0 or y > 65535 or z < 0 or z > 15 then
		return nil
	end
	return {x = x, y = y, z = z, n = G.name(t.n or t.label or t.title, max), s = tostring(src or t.s or "")}
end

-- the main quest's open step -> a target. view: mainquest_core.lua M.view (rows[1] the open step), its `where` already
-- resolved to a place by mainquest.lua (w.pos, w.label); nil when the step names no place
function G.fromMainQuest(view, max)
	local row = type(view) == "table" and type(view.rows) == "table" and view.rows[1]
	if type(row) ~= "table" or row.state == "done" then
		return nil
	end
	local w = row.where
	if type(w) ~= "table" or type(w.pos) ~= "table" then
		return nil
	end
	local t = G.clean({pos = w.pos, n = (w.label and w.label ~= "") and w.label or row.title}, "mainquest", max)
	return t
end

-- the quest goals of the map markers (poi_core.lua P.goals: {k = "questgoal", x, y, z, n}) -> the first as a target
function G.fromGoals(list, max)
	for _, m in ipairs(type(list) == "table" and list or {}) do
		local t = G.clean(m, "quests", max)
		if t then
			return t
		end
	end
	return nil
end

-- the first source of `order` that gives a target. sources: name -> fn() -> target or nil (an error is skipped)
function G.pick(order, sources)
	for _, name in ipairs(order or {}) do
		local fn = sources and sources[name]
		if type(fn) == "function" then
			local ok, t = pcall(fn)
			if ok and type(t) == "table" then
				return t
			end
		end
	end
	return nil
end

-- what the client gets: {x, y, z, n, s} or {} (no target: the wisp rests)
function G.payload(t)
	if type(t) ~= "table" then
		return {}
	end
	return {x = t.x, y = t.y, z = t.z, n = t.n, s = t.s}
end

-- a short signature: the engine sends again only when it changed
function G.sig(t)
	if type(t) ~= "table" then
		return "none"
	end
	return string.format("%d,%d,%d|%s|%s", t.x, t.y, t.z, tostring(t.n), tostring(t.s))
end

-- the client's hello / set: {on = true | false}; anything else is nil (ignored)
function G.parseSwitch(msg)
	if type(msg) ~= "table" or (msg.action ~= "hello" and msg.action ~= "set") then
		return nil
	end
	local d = type(msg.data) == "table" and msg.data or {}
	if d.on == true then
		return true
	elseif d.on == false then
		return false
	end
	return nil
end

return G
