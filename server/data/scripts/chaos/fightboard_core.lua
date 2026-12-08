-- Fight board (O928): the live damage ranking of a boss fight, pure rules (no engine API; tests/fightboard_test.lua runs
-- them under LuaJIT and Lua 5.3). The engine file fightboard.lua reads the tallies the fights already keep (world boss
-- state.stats, guild boss run.damage / run.healing) or its own (raid bosses, through the combat log) and sends each
-- fighter a board at most once a second.
--
-- A tally is {[guid] = {name, damage, healing}}. A board for one viewer:
--   {k = fight key, t = title, total = all damage, top = {{n, d, h, s}, ...}, me = {r, d, h, s} | nil, heal = 1 | nil}
-- s is the share of all damage in tenths of a percent (0-1000); h only when the fight tracks healing.
ChaosFightBoardCore = ChaosFightBoardCore or {}
local F = ChaosFightBoardCore

local floor = math.floor

local function num(v)
	v = tonumber(v) or 0
	if v ~= v or v < 0 or v == math.huge then
		return 0
	end
	return floor(v)
end

-- the rows of a tally, most damage first; ties by name so every viewer sees the same order. skip(guid) -> true leaves a
-- row out (a tester on a players' board, O592). Rows with no damage and no healing are left out.
function F.rows(tally, skip)
	local out = {}
	for guid, e in pairs(type(tally) == "table" and tally or {}) do
		if type(e) == "table" and not (skip and skip(guid)) then
			local d, h = num(e.damage), num(e.healing)
			if d > 0 or h > 0 then
				out[#out + 1] = {guid = guid, n = tostring(e.name or "?"), d = d, h = h}
			end
		end
	end
	table.sort(out, function(a, b)
		if a.d ~= b.d then
			return a.d > b.d
		end
		return a.n < b.n
	end)
	return out
end

-- share of `part` in `total`, tenths of a percent
function F.share(part, total)
	if not total or total <= 0 then
		return 0
	end
	return math.min(1000, floor(part * 1000 / total + 0.5))
end

-- the board one viewer gets from sorted rows: the top `n` and the viewer's own line (also when it is in the top)
function F.board(rows, viewerGuid, opts)
	opts = opts or {}
	local n = math.max(1, num(opts.top) > 0 and num(opts.top) or 8)
	local total = 0
	for _, r in ipairs(rows) do
		total = total + r.d
	end
	local heal = opts.healing == true
	local top = {}
	for i = 1, math.min(n, #rows) do
		local r = rows[i]
		top[i] = {n = r.n, d = r.d, s = F.share(r.d, total), h = heal and r.h or nil}
	end
	local me
	for i, r in ipairs(rows) do
		if r.guid == viewerGuid then
			me = {r = i, d = r.d, s = F.share(r.d, total), h = heal and r.h or nil}
			break
		end
	end
	return {k = opts.key, t = opts.title, total = total, top = top, me = me, heal = heal and 1 or nil, of = #rows}
end

-- a short text of a board, to skip a send that would change nothing
function F.signature(b)
	local parts = {tostring(b.k), tostring(b.total), tostring(b.of)}
	for _, r in ipairs(b.top or {}) do
		parts[#parts + 1] = r.n .. ":" .. r.d .. ":" .. tostring(r.h)
	end
	if b.me then
		parts[#parts + 1] = "me" .. b.me.r .. ":" .. b.me.d .. ":" .. tostring(b.me.h)
	end
	return table.concat(parts, "|")
end

-- may a viewer be sent a board now? last = {at = ms, sig}; at most one send per interval, none when nothing changed
-- (a quiet fight still sends once every `quietMs`, so a late joiner's client keeps it)
function F.due(last, nowMs, sig, intervalMs, quietMs)
	if not last then
		return true
	end
	if nowMs - (last.at or 0) < (intervalMs or 1000) then
		return false
	end
	if last.sig == sig then
		return nowMs - (last.at or 0) >= (quietMs or 10000)
	end
	return true
end

-- add `amount` to a tally entry (the raid's own tally; healing with key "healing")
function F.add(tally, guid, name, key, amount)
	amount = num(amount)
	if amount <= 0 or guid == nil then
		return
	end
	local e = tally[guid]
	if not e then
		e = {name = name, damage = 0, healing = 0}
		tally[guid] = e
	end
	e[key] = (e[key] or 0) + amount
end

return F
