-- Cinders Forge, content health (O1081): every weapon and piece of gear of the server and where a player gets it, one line each:
--   id TAB name TAB level TAB origin TAB sources (comma separated, empty when nothing gives it)
-- Run from server/. The rules are the coverage audits' own (tools/weapon_coverage.lua, tools/gear_coverage.lua).
GEAR_COVERAGE_NO_MAIN = true
WEAPON_COVERAGE_NO_MAIN = true
local weapons, gear = dofile("tools/weapon_coverage.lua"), dofile("tools/gear_coverage.lua")
local wcfg, gcfg = dofile("tools/weapon_coverage_config.lua"), dofile("tools/gear_coverage_config.lua")
local out = {}
local function add(list)
	for _, it in ipairs(list) do
		if it.id then
			local from = {}
			for k in pairs(it.sources or {}) do
				from[#from + 1] = tostring(k)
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
