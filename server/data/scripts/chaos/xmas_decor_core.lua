-- Christmas decor of Cinderhold, the pure part (O792; xmas_decor.lua is the engine side, numbers and rows in
-- xmas_decor_config.lua, items in data/lib/chaos_xmas_decor_ids.lua; server/README.md "Christmas decor (O792)").
-- No engine calls: tests/xmas_decor_test.lua runs it under LuaJIT and Lua 5.3.
--   D.localDate(t, offset)          {year, month, day, hour} of time t in the server's zone (offset hours from UTC)
--   D.inWindow(cfg, t)              the calendar day of t (cfg.utcOffsetHours) is inside cfg.window (wraps over the new year)
--   D.forceOf(text)                 "on" / "off" / "auto" -> the stored state (1, 2, 0), or nil
--   D.wanted(cfg, t, force, pairOk) the decor should stand: the pair gate, then cfg.mode ("on" / "off" / "auto"), then the
--                                   forced state, else the window
--   D.footprint(row, item)          the tiles of a row's item: fw x fh with the item on the south-east tile (a wall piece: 1)
--   D.parseRows(cfg, ids)           rows, problems: each row {x, y, z, key, zone, id, item, tiles}; a bad or unknown row is a
--                                   problem and left out; of two rows on one tile the second one is
--   D.step(placed, want)            "place", "remove" or nil: what the tick does with the decor
--   D.status(cfg, t, force, pairOk, placed, n, skipped)   one pt-BR line for staff (/natal, the admin panel)
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

ChaosXmasDecorCore = ChaosXmasDecorCore or {}
local D = ChaosXmasDecorCore

local floor = math.floor

-- offset nil: the game clock (Brasilia, timezone_config.lua through ChaosTimezone.date)
function D.localDate(t, offset)
	local d
	if offset == nil then
		d = ChaosTimezone.date("*t", floor(t))
	else
		d = os.date("!*t", floor(t + offset * 3600))
	end
	return {year = d.year, month = d.month, day = d.day, hour = d.hour}
end

local function md(month, day)
	return month * 100 + day
end

function D.inWindow(cfg, t)
	local w = cfg.window or {}
	local d = D.localDate(t, cfg.utcOffsetHours)
	local now = md(d.month, d.day)
	local a = md(w.fromMonth or 12, w.fromDay or 1)
	local b = md(w.toMonth or 1, w.toDay or 6)
	if a <= b then
		return now >= a and now <= b
	end
	return now >= a or now <= b
end

local FORCE = {auto = 0, on = 1, off = 2}

function D.forceOf(text)
	return FORCE[tostring(text or ""):lower()]
end

function D.wanted(cfg, t, force, pairOk)
	if not pairOk then
		return false
	end
	if cfg.mode == "on" then
		return true
	elseif cfg.mode == "off" then
		return false
	end
	if force == 1 then
		return true
	elseif force == 2 then
		return false
	end
	return D.inWindow(cfg, t)
end

function D.footprint(row, item)
	local out = {}
	local fw, fh = item.fw or 1, item.fh or 1
	if item.kind == "wall" then
		fw, fh = 1, 1
	end
	for dy = 0, fh - 1 do
		for dx = 0, fw - 1 do
			out[#out + 1] = {x = row.x - dx, y = row.y - dy, z = row.z}
		end
	end
	return out
end

local function key(p)
	return p.x .. "," .. p.y .. "," .. p.z
end

function D.parseRows(cfg, ids)
	local rows, problems, taken = {}, {}, {}
	local items = (ids and ids.items) or {}
	for i, r in ipairs(cfg.rows or {}) do
		local x, y, z, k, zone = r[1], r[2], r[3], r[4], r[5]
		local it = type(k) == "string" and items[k] or nil
		if type(x) ~= "number" or type(y) ~= "number" or type(z) ~= "number" or type(k) ~= "string" then
			problems[#problems + 1] = "row " .. i .. ": not {x, y, z, key, zone}"
		elseif not it then
			problems[#problems + 1] = "row " .. i .. ": unknown key " .. k
		else
			local row = {x = x, y = y, z = z, key = k, zone = zone or "", id = it.id, item = it}
			row.tiles = D.footprint(row, it)
			local layer = it.kind == "wall" and "w" or "f"
			local clash
			for _, p in ipairs(row.tiles) do
				if taken[layer .. key(p)] then
					clash = key(p)
					break
				end
			end
			if clash then
				problems[#problems + 1] = "row " .. i .. ": " .. k .. " on a tile already taken (" .. clash .. ")"
			else
				for _, p in ipairs(row.tiles) do
					taken[layer .. key(p)] = true
				end
				rows[#rows + 1] = row
			end
		end
	end
	return rows, problems
end

-- O1038: the campaign rows: cfg.campaign offsets round each temple {x, y, z} (rows of the same shape as D.parseRows).
-- tree {x, y, z, key} (optional): the tree of the Christmas event, the first row; a piece on one of its tiles is left out
function D.campaignRows(cfg, ids, temples, tree)
	local out = {}
	if tree then
		out[1] = {tree.x, tree.y, tree.z, tree.key, "tree"}
	end
	for _, t in ipairs(temples or {}) do
		for _, o in ipairs(cfg.campaign or {}) do
			out[#out + 1] = {t.x + o[1], t.y + o[2], t.z, o[3], "campaign"}
		end
	end
	return D.parseRows({rows = out}, ids)
end

function D.step(placed, want)
	if want and not placed then
		return "place"
	elseif placed and not want then
		return "remove"
	end
	return nil
end

local MODE = {[0] = "a janela decide", [1] = "forçada ligada", [2] = "forçada desligada"}

function D.status(cfg, t, force, pairOk, placed, n, skipped)
	local why
	if not pairOk then
		why = "cliente abaixo do par " .. tostring(cfg.pair or 93)
	elseif cfg.mode == "on" or cfg.mode == "off" then
		why = "config mode = " .. cfg.mode
	else
		why = (MODE[force or 0] or MODE[0]) .. (D.inWindow(cfg, t) and ", dentro da janela" or ", fora da janela")
	end
	return string.format("Decoração de Natal %s (%s): %d itens no lugar, %d linhas puladas", placed and "montada" or
		"desmontada", why, n or 0, skipped or 0)
end

return D
