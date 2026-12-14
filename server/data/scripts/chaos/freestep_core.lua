-- freestep_core.lua: pure logic of Freestep (O1004; engine file freestep.lua, settings freestep_config.lua, engine rule
-- src-patch 0101 src/chaosfreestep.h, tests tests/freestep_test.lua). No engine call here.
--
--   F.SOLID, F.PVP_OPEN               the flags of player:setFreestep (src/chaosfreestep.h FLAG_SOLID, FLAG_PVP_OPEN)
--   F.inBox(box, pos)                 pos inside {x1, y1, x2, y2, zFrom, zTo}
--   F.flags(cfg, ctx)                 the flags of one player. ctx {place, frontier, pvpOn}: place = the PvP place it
--                                     stands in (ChaosBlessings.pvpPlace name) or nil, frontier = inside a Frontier zone
--                                     box while the Realm War is on, pvpOn = its PvP switch is on (O986)
--   F.rivals(cfg, wars, gid)          the sorted guild ids gid is at war with (active wars of guildwar.lua W.wars:
--                                     {status, guild1, guild2}), at most cfg.maxRivals
--   F.same(a, b)                      two {flags, rivals} states are equal (setFreestep is sent only on a change)
--   F.playerPasses(mover, other, pair, tile)   the engine's rule (chaosfreestep.h playerPasses), mirrored for tools and
--                                     tests: mover / other {flags, guild, rivals, pvpTile}, pair {fighting, war, sameGuild},
--                                     tile {ground, walkStack, depot, houseDoor, pvpZone}
--   F.sameStepOf(keys, manager)       the engine's playerDiagonalSameStep (src-patch 0101): configKeys / configManager;
--                                     false when the engine has no such key (an engine without 0101 walks 7/5)
--   F.walkRules(sameStep)             the payload of the walk rules message (opcode 112, client game_walkrules): {d = 1 | 0}
-- Lua 5.1 / LuaJIT and Lua 5.3.

ChaosFreestepCore = ChaosFreestepCore or {}
local F = ChaosFreestepCore

F.SOLID = 1
F.PVP_OPEN = 2

local function hasBit(v, bit)
	return math.floor((v or 0) / bit) % 2 == 1
end

function F.inBox(box, pos)
	if type(box) ~= "table" or type(pos) ~= "table" then
		return false
	end
	local x, y, z = pos.x, pos.y, pos.z
	if not (x and y and z) then
		return false
	end
	return x >= box[1] and x <= box[3] and y >= box[2] and y <= box[4] and z >= (box[5] or z) and z <= (box[6] or box[5] or z)
end

function F.flags(cfg, ctx)
	ctx = ctx or {}
	if cfg.enabled == false then
		return F.SOLID
	end
	local flags = 0
	local places = cfg.places or {}
	if (ctx.place and places[ctx.place]) or (ctx.frontier and cfg.frontier ~= false) then
		flags = flags + F.SOLID
	end
	if ctx.pvpOn and cfg.pvpSwitch ~= false then
		flags = flags + F.PVP_OPEN
	end
	return flags
end

function F.rivals(cfg, wars, gid)
	local out, seen = {}, {}
	gid = tonumber(gid) or 0
	if cfg.wars == false or gid <= 0 or type(wars) ~= "table" then
		return out
	end
	for _, w in pairs(wars) do
		if type(w) == "table" and w.status == "active" then
			local other = (w.guild1 == gid and w.guild2) or (w.guild2 == gid and w.guild1) or nil
			other = tonumber(other)
			if other and other > 0 and other ~= gid and not seen[other] then
				seen[other] = true
				out[#out + 1] = other
			end
		end
	end
	table.sort(out)
	local max = cfg.maxRivals or 32
	while #out > max do
		out[#out] = nil
	end
	return out
end

function F.same(a, b)
	if not a or not b or a.flags ~= b.flags then
		return false
	end
	local ra, rb = a.rivals or {}, b.rivals or {}
	if #ra ~= #rb then
		return false
	end
	for i = 1, #ra do
		if ra[i] ~= rb[i] then
			return false
		end
	end
	return true
end

local function rivalOf(side, gid)
	if not gid or gid == 0 then
		return false
	end
	for _, g in ipairs(side.rivals or {}) do
		if g == gid then
			return true
		end
	end
	return false
end

function F.playerPasses(mover, other, pair, tile)
	pair, tile = pair or {}, tile or {}
	if not (tile.ground and tile.walkStack) or tile.depot or tile.houseDoor or tile.pvpZone then
		return false
	end
	if tile.protectionZone then
		return true
	end
	if hasBit(mover.flags, F.SOLID) or hasBit(other.flags, F.SOLID) then
		return false
	end
	if mover.pvpTile or other.pvpTile then
		return false
	end
	if hasBit(mover.flags, F.PVP_OPEN) and hasBit(other.flags, F.PVP_OPEN) and not pair.sameGuild then
		return false
	end
	if pair.fighting or pair.war then
		return false
	end
	if not pair.sameGuild and (rivalOf(mover, other.guild) or rivalOf(other, mover.guild)) then
		return false
	end
	return true
end

function F.sameStepOf(keys, manager)
	local key = type(keys) == "table" and keys.PLAYER_DIAGONAL_SAME_STEP or nil
	if not key or type(manager) ~= "table" or type(manager.getBoolean) ~= "function" then
		return false
	end
	local ok, v = pcall(manager.getBoolean, key)
	return ok and v == true
end

function F.walkRules(sameStep)
	return {d = sameStep and 1 or 0}
end

return F
