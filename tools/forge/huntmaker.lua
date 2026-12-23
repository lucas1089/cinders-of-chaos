-- Cinders Forge, a whole hunt in one go (O1086): what the server's rules say of forge_hunts_config.lua (forge_hunts_core.lua). Run from
-- server/. Input: the text of the config, a line "--ZONES--", then "id TAB low TAB high TAB monster|monster" lines. Argument: a level.
-- Output, tab separated: fault KEY CODE VALUE | worth GOLD XPLEVELS REP OVER (what the tales pay at that level)
local H = dofile("data/scripts/chaos/forge_hunts_core.lua")
local text = io.read("*a")
local cut = text:find("--ZONES--", 1, true)
local cfg, zones = assert((loadstring or load)(text:sub(1, cut - 1)))(), {}
for id, lo, hi, list in text:sub(cut):gmatch("([a-z0-9_]+)\t(%d+)\t(%d+)\t([^\n]*)") do
	local mons = {}
	for n in list:gmatch("[^|]+") do
		mons[n:lower()] = true
	end
	zones[id] = {low = tonumber(lo), high = tonumber(hi), monsters = mons}
end
for _, e in ipairs(H.faults(cfg, zones)) do
	print(table.concat({"fault", e[1], e[2], e[3]}, "\t"))
end
local gold, xp, rep = H.worth(cfg, tonumber(arg[1]) or 1)
print(table.concat({"worth", gold, string.format("%.2f", xp), rep, cfg.over}, "\t"))
