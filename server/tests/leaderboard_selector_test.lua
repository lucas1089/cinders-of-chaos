-- Run from server/. Exercise the real revscript, including a same-week reload.
local root = "data/scripts/chaos/"
local race = dofile(root .. "ssf_race_config.lua").board
local default = dofile(root .. "leaderboard_config.lua").boards[1].key
local events, sent = {}, {}
local function noop() end
local function event(name)
	local e = {register = noop, type = noop, interval = noop, separator = noop}
	events[name] = e
	return e
end
CreatureEvent, GlobalEvent, TalkAction = event, event, event
EventCallback = event("look")
ChaosOpcodes = {leaderboard = 229}
local player = {
	getGuid = function() return 7 end,
	getVocation = function() return {getId = function() return 1 end} end
}
local reads, writes, seasons = 0, 0, 0
Chaos = {
	t = noop,
	decode = function(msg) return msg end,
	toInt = function(n, low) return n or low end,
	send = function(p, opcode, action, data)
		assert(p == player and opcode == ChaosOpcodes.leaderboard)
		sent[#sent + 1] = {action = action, data = data}
	end,
	select = function(sql)
		if not sql:find("s.`board`", 1, true) then return {} end -- guild lookup
		reads = reads + 1
		return {{board = race, player_id = 7, value = 80, count = 2, updated_at = 100,
			name = "Racer", group_id = 1, vocation = 0}}
	end
}
db = {
	storeQuery = function() return 1 end,
	escapeString = function(s) return "'" .. s .. "'" end,
	asyncQuery = function() writes = writes + 1 end
}
result = {
	getString = function() return "Racer" end,
	getNumber = function(_, key) return key == "group_id" and 1 or 0 end,
	free = noop
}
ChaosSeason = {sendBoard = function(p, key, group, mode)
	seasons = seasons + 1
	assert(mode == "ssf")
	Chaos.send(p, ChaosOpcodes.leaderboard, "board", {key = key, season = true})
	return true
end}

local function reload(on)
	local original = dofile
	function dofile(path)
		local data = original(path)
		if path == root .. "ssf_race_config.lua" then data.enabled = on end
		return data
	end
	dofile(root .. "leaderboard.lua")
	dofile = original
	ChaosLeaderboard.groupsCache = {}
	ChaosLeaderboard.now = function() return 1798000000 end
end

local function request(action, key, season)
	sent = {}
	events.ChaosLeaderboardExtended.onExtendedOpcode(player, ChaosOpcodes.leaderboard,
		{action = action, data = {board = key, season = season, mode = "ssf"}})
end

local function checkSelector(on)
	request("open", race)
	assert(#sent == 2 and sent[1].action == "meta" and sent[1].data.open)
	local count = 0
	for _, b in ipairs(sent[1].data.boards) do
		if b.key == race then count = count + 1 end
	end
	assert(count == (on and 1 or 0), "race visibility in selector")
	assert(sent[2].action == "board" and sent[2].data.key == (on and race or default), "saved selection")
	request("get", race)
	assert(#sent == (on and 1 or 0), "direct weekly request")
	if on then assert(sent[1].data.key == race and sent[1].data.own.value == 80) end
	local before = seasons
	request("get", race, true)
	assert(seasons == before + (on and 1 or 0), "guard before season dispatch")
	assert(#sent == (on and 1 or 0), "direct seasonal request")
	if on then assert(sent[1].data.key == race and sent[1].data.season) end
	request("get", default, true)
	assert(#sent == 1 and sent[1].data.key == default, "seasonal Self-Found remains available")
end

reload(false)
checkSelector(false)
local LB = ChaosLeaderboard
local other = LB.current.scores[default]
assert(other and not LB.current.scores[race] and reads == 1)
reload(true)
local e = LB.record(race, 7, 50)
assert(e.value == 80 and e.count == 3 and writes == 1, "restore the persisted maximum before recording")
assert(LB.current.scores[default] == other and reads == 2, "preserve the other cached boards")
checkSelector(true)
reload(false)
checkSelector(false)
reload(true)
checkSelector(true)
assert(reads == 2 and LB.current.scores[race][7] == e, "reuse the warm race cache")
print("leaderboard_selector_test: OK")
