-- What the tales of the campaign world ask for (O1119, tales_campaign_config.lua): read by tools/world_campaign.py tale_faults, which
-- holds it to the hunts of a built world. Usage (from server/): luajit tools/tale_targets.lua -> one line a row:
-- tale<TAB>level<TAB>zone<TAB>hunt or boss<TAB>monster|monster (a row with no kill of its own: "-"). Lua 5.1 / LuaJIT and 5.3.
local rows = dofile("data/scripts/chaos/tales_campaign_config.lua")
local base = {}
for _, t in ipairs(dofile("data/scripts/chaos/tales_config.lua").tales) do
	base[t.key] = t
end
local function line(key, level, zone, count, monsters)
	print(table.concat({key, level, zone, count > 1 and "hunt" or count == 1 and "boss" or "-", table.concat(monsters, "|")}, "\t"))
end
local keys = {}
for k in pairs(rows.tales) do
	keys[#keys + 1] = k
end
table.sort(keys)
for _, k in ipairs(keys) do
	local t = assert(base[k], "tales_campaign_config.lua: no tale " .. k)
	line(k, t.minLevel, rows.tales[k].zone, 0, {})
	for i, s in ipairs(t.steps) do
		local own = (rows.tales[k].steps or {})[i]
		if own and own.monsters then
			line(k, t.minLevel, rows.tales[k].zone, s.count, own.monsters)
		end
	end
end
for _, t in ipairs(rows.high) do
	for _, s in ipairs(t.steps) do
		if s.kind == "kill" then
			line(t.key, t.minLevel, t.zone, s.count, s.monsters)
		end
	end
end
