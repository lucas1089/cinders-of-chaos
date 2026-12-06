-- Pure logic of the Self-Found race (O876; ssf_race.lua, ssf_race_config.lua; tests/ssf_race_test.lua). No engine calls.
-- Lua 5.1 / LuaJIT and Lua 5.3.
--   R.offer(cfg, info)          -> true when the first-login question is asked. info = {level, answered, staff, tester, seasonMode}
--   R.answer(cfg, info, yes)    -> "join" | "decline" | nil (nothing: closed, already answered, too high)
--   R.flags(cfg, row)           -> the mode flags of a racer ({key = "ssf", ssf = true, race = true}) or nil
--   R.merge(base, race)         -> the flags a character plays: a season mode wins, then the race, then the base
--   R.active(cfg, season)       -> true when ssf_race.lua applies the isolation itself (race on and no season running)
--   R.best(row, level)          -> the best level to store, or nil when it did not grow
--   R.ladder(rows, n)           -> the race ladder: racers still in the race by best level, then the earliest to reach it
--   R.canLeave(row, confirm)    -> true, or false and a reason ("not" | "confirm")
ChaosSsfRaceCore = ChaosSsfRaceCore or {}
local R = ChaosSsfRaceCore

function R.offer(cfg, info)
	if not cfg or not cfg.enabled or not info then
		return false
	end
	if info.staff or info.tester or info.seasonMode then
		return false
	end
	if (tonumber(info.answered) or 0) > 0 then
		return false
	end
	return (tonumber(info.level) or 0) <= (tonumber(cfg.offerMaxLevel) or 0)
end

function R.answer(cfg, info, yes)
	if not R.offer(cfg, info) then
		return nil
	end
	return yes and "join" or "decline"
end

local function inRace(row)
	return row ~= nil and (tonumber(row.joined_at) or 0) > 0 and (tonumber(row.left_at) or 0) == 0
end
R.inRace = inRace

function R.flags(cfg, row)
	if not cfg or not cfg.enabled or not inRace(row) then
		return nil
	end
	return {key = "ssf", ssf = true, hc = false, fallen = false, race = true}
end

function R.merge(base, race)
	base = base or {key = "standard", ssf = false, hc = false, fallen = false}
	if base.ssf or base.hc or not race then
		return base -- a season mode (Self-Found or Hardcore) keeps its own flags
	end
	local out = {}
	for k, v in pairs(base) do
		out[k] = v
	end
	for k, v in pairs(race) do
		out[k] = v
	end
	return out
end

function R.active(cfg, season)
	return cfg ~= nil and cfg.enabled == true and not season
end

function R.best(row, level)
	level = tonumber(level) or 0
	if not inRace(row) or level <= (tonumber(row.best_level) or 0) then
		return nil
	end
	return level
end

function R.ladder(rows, n)
	local list = {}
	for _, r in ipairs(rows or {}) do
		if inRace(r) then
			list[#list + 1] = r
		end
	end
	table.sort(list, function(a, b)
		local la, lb = tonumber(a.best_level) or 0, tonumber(b.best_level) or 0
		if la ~= lb then
			return la > lb
		end
		local ta, tb = tonumber(a.best_at) or 0, tonumber(b.best_at) or 0
		if ta ~= tb then
			return ta < tb
		end
		return (tonumber(a.player_id) or 0) < (tonumber(b.player_id) or 0)
	end)
	local out = {}
	for i = 1, math.min(#list, tonumber(n) or #list) do
		out[i] = list[i]
	end
	return out
end

function R.canLeave(row, confirm)
	if not inRace(row) then
		return false, "not"
	end
	if not confirm then
		return false, "confirm"
	end
	return true
end

return R
