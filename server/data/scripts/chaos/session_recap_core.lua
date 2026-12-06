-- Session recap on reconnect (O889), the pure part: session_recap.lua is the engine side, session_recap_config.lua the
-- numbers; tests/session_recap_test.lua. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- At logout the hunt tracker's session (hunt.lua, ChaosHunt.sessions) is stored as one row per character. At the next
-- login the client's hello (game_recap, on = 1 while its option is on) is answered with the recap: the session's time,
-- experience, loot value, profit, kills, the most killed monster and the best drop, plus notes of what happened while away
-- (market sales of the login delivery). The row is marked shown, so a recap opens once.
--   client -> server  hello {on = 1 | 0}
--   server -> client  recap {s, xp, loot, profit, kills, top = [name, n] | nil, drop = name | nil, at, away, notes = [text]}
ChaosSessionRecapCore = ChaosSessionRecapCore or {}
local K = ChaosSessionRecapCore

local function num(v)
	v = tonumber(v)
	if not v or v ~= v or v == math.huge or v == -math.huge then
		return 0
	end
	return math.floor(v)
end

local function clean(s, max)
	if type(s) ~= "string" then
		return nil
	end
	s = s:gsub("[%c]", " "):gsub("^%s+", ""):gsub("%s+$", "")
	if s == "" then
		return nil
	end
	return s:sub(1, max or 60)
end

function K.validate(cfg)
	local out = {}
	if type(cfg) ~= "table" then
		return {"config is not a table"}
	end
	if type(cfg.table) ~= "string" or not cfg.table:match("^chaos_[%w_]+$") then
		out[#out + 1] = "table must be chaos_*"
	end
	for _, k in ipairs({"minSeconds", "maxAgeDays", "minAwaySeconds", "maxNotes", "noteSeconds"}) do
		if type(cfg[k]) ~= "number" or cfg[k] < 0 then
			out[#out + 1] = k .. " must be a number >= 0"
		end
	end
	return out
end

-- a hunt session (hunt_core.lua: exp, lootValue, supplyValue, killCount, kills = {name = n}, loot = {key = entry}) and
-- its elapsed seconds -> the summary; isSpecial(entry) marks a Chaos drop (the best one by rarity, then value)
function K.summary(session, seconds, isSpecial)
	if type(session) ~= "table" then
		return nil
	end
	local top
	for name, n in pairs(session.kills or {}) do
		n = num(n)
		if type(name) == "string" and n > 0 and (not top or n > top[2] or (n == top[2] and name < top[1])) then
			top = {name, n}
		end
	end
	local drop, dropRank, dropValue
	for _, e in pairs(session.loot or {}) do
		if type(e) == "table" and isSpecial and isSpecial(e) then
			local rank = (e.u and 100 or 0) + num(e.r)
			local value = num(e.value)
			if not drop or rank > dropRank or (rank == dropRank and value > dropValue) then
				drop, dropRank, dropValue = clean(e.name), rank, value
			end
		end
	end
	local loot = num(session.lootValue)
	return {
		s = math.max(0, num(seconds)), xp = math.max(0, num(session.exp)), loot = math.max(0, loot),
		profit = loot - num(session.supplyValue), kills = math.max(0, num(session.killCount)),
		top = top and {clean(top[1]), top[2]} or nil, drop = drop
	}
end

-- is the summary worth keeping: long enough, and something happened
function K.worth(cfg, sum)
	if type(sum) ~= "table" then
		return false
	end
	if sum.s < (cfg.minSeconds or 120) then
		return false
	end
	return sum.xp > 0 or sum.kills > 0 or sum.loot > 0
end

local function q(s)
	s = tostring(s or "")
	return "'" .. s:gsub("\\", "\\\\"):gsub("'", "\\'") .. "'"
end

function K.createSql(tbl)
	return "CREATE TABLE IF NOT EXISTS `" .. tbl .. "` (`player_id` int(11) NOT NULL, `ended_at` int(10) unsigned NOT NULL DEFAULT 0, "
		.. "`seconds` int(10) unsigned NOT NULL DEFAULT 0, `xp` bigint(20) NOT NULL DEFAULT 0, `loot` bigint(20) NOT NULL DEFAULT 0, "
		.. "`profit` bigint(20) NOT NULL DEFAULT 0, `kills` int(10) unsigned NOT NULL DEFAULT 0, `top_name` varchar(64) NOT NULL DEFAULT '', "
		.. "`top_count` int(10) unsigned NOT NULL DEFAULT 0, `drop_name` varchar(64) NOT NULL DEFAULT '', "
		.. "`shown` tinyint(1) unsigned NOT NULL DEFAULT 0, PRIMARY KEY (`player_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8"
end

-- the row of a character's last session (one per character, replaced at every kept logout)
function K.saveSql(tbl, guid, sum, now)
	guid = num(guid)
	local top = sum.top or {}
	return string.format("REPLACE INTO `%s` (`player_id`, `ended_at`, `seconds`, `xp`, `loot`, `profit`, `kills`, `top_name`, "
		.. "`top_count`, `drop_name`, `shown`) VALUES (%d, %d, %d, %d, %d, %d, %d, %s, %d, %s, 0)", tbl, guid, num(now), num(sum.s),
		num(sum.xp), num(sum.loot), num(sum.profit), num(sum.kills), q(clean(top[1]) or ""), num(top[2]), q(sum.drop or ""))
end

function K.loadSql(tbl, guid)
	return string.format("SELECT `ended_at`, `seconds`, `xp`, `loot`, `profit`, `kills`, `top_name`, `top_count`, `drop_name` "
		.. "FROM `%s` WHERE `player_id` = %d AND `shown` = 0", tbl, num(guid))
end

function K.shownSql(tbl, guid)
	return string.format("UPDATE `%s` SET `shown` = 1 WHERE `player_id` = %d", tbl, num(guid))
end

-- a row read back -> summary (nil for an old or empty row)
function K.fromRow(cfg, row, now)
	if type(row) ~= "table" then
		return nil
	end
	local at = num(row.ended_at)
	if at <= 0 or num(now) - at > (cfg.maxAgeDays or 14) * 86400 then
		return nil
	end
	local top = clean(row.top_name)
	return {at = at, s = num(row.seconds), xp = num(row.xp), loot = num(row.loot), profit = num(row.profit),
		kills = num(row.kills), top = top and {top, num(row.top_count)} or nil, drop = clean(row.drop_name)}
end

-- the message: nil when there is nothing to show (no session and no note, or back too soon with no note)
function K.message(cfg, sum, notes, now, lastLogout)
	notes = notes or {}
	local away = (num(lastLogout) > 0) and math.max(0, num(now) - num(lastLogout)) or nil
	local list = {}
	for i = 1, math.min(#notes, cfg.maxNotes or 4) do
		local t = clean(notes[i], 200)
		if t then
			list[#list + 1] = t
		end
	end
	if sum and away and away < (cfg.minAwaySeconds or 60) and #list == 0 then
		return nil
	end
	if not sum and #list == 0 then
		return nil
	end
	local out = {notes = list, away = away}
	if sum then
		out.s, out.xp, out.loot, out.profit, out.kills = sum.s, sum.xp, sum.loot, sum.profit, sum.kills
		out.top, out.drop, out.at = sum.top, sum.drop, sum.at
	end
	return out
end

-- hello {on}: on unless it says 0 / false
function K.helloOn(data)
	if type(data) ~= "table" then
		return true
	end
	local on = data.on
	return not (on == 0 or on == false or on == "0")
end

return K
