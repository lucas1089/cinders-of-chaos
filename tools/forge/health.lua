-- Cinders Forge, content health (O1081): every weapon and piece of gear of the server and where a player gets it, one line each:
--   id TAB name TAB level TAB origin TAB sources (comma separated, empty when nothing gives it)
-- Run from server/. The rules are the coverage audits' own (tools/weapon_coverage.lua, tools/gear_coverage.lua).
GEAR_COVERAGE_NO_MAIN = true
WEAPON_COVERAGE_NO_MAIN = true
local weapons, gear = dofile("tools/weapon_coverage.lua"), dofile("tools/gear_coverage.lua")
local wcfg, gcfg = dofile("tools/weapon_coverage_config.lua"), dofile("tools/gear_coverage_config.lua")
local out = {}
-- the pack pieces drop by chaos_item_packs.lua (O867, O1103), which the audits do not read
local packs = {}
for _, file in ipairs({"chaos_item_packs_gear", "chaos_loot_icons2_gear"}) do
	for _, p in ipairs(dofile("data/lib/" .. file .. ".lua").pieces) do
		packs[p.id] = true
	end
end
local function add(list)
	for _, it in ipairs(list) do
		if it.id then
			local from = {}
			for k in pairs(it.sources or {}) do
				from[#from + 1] = tostring(k)
			end
			if packs[it.id] then
				from[#from + 1] = "pack"
			end
			table.sort(from)
			out[#out + 1] = table.concat({it.id, (tostring(it.name or ""):gsub("%s+", " ")), it.level or 0, it.origin or "", table.concat(from, ",")}, "\t")
		end
	end
end
add(weapons.load(wcfg).weapons)
add(gear.load(gcfg, wcfg).items)
table.sort(out)
print(table.concat(out, "\n"))
