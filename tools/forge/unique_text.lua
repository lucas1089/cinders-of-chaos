-- Cinders Forge, the maker of uniques (O1156): the server's own words and model for one passive that is not in the game yet.
-- Run from server/: luajit ../tools/forge/unique_text.lua open | judge LEVEL CRIT < the entry as a Lua table
-- open: family KEY JSON-less defaults ("family\tKEY\tfield\tvalue"), mod\tKEY\tlabel\tcap\tpower. judge: en\tTEXT, pt\tTEXT,
-- gain\tLINE\tVALUE (server/tools/unique_passives_model.lua), limit\tMIN\tMAX. The config files are not touched.
local mode = arg[1]
local out, say = {}, print
local function line(...)
	local t = {...}
	for i = 1, #t do t[i] = tostring(t[i]) end
	out[#out + 1] = table.concat(t, "\t")
end
if mode == "open" then
	dofile("data/scripts/chaos/unique_passives_config.lua")
	dofile("data/lib/chaos_item_mods.lua")
	local cfg = ChaosUniquePassivesConfig
	for key, t in pairs(cfg.families) do
		line("family", key)
		for k, v in pairs(t) do line("field", key, k, type(v), v) end
	end
	for key, def in pairs(ChaosItemMods.byKey) do
		line("mod", key, def.label, def.cap or 0, ChaosItemMods.isPower(def) and 1 or 0)
	end
else
	local ID = 899999
	local entry = assert((loadstring or load)("return " .. io.read("*a")))()
	local real, crit = dofile, tonumber(arg[3]) or 0
	function dofile(path)
		local r = real(path)
		if path:find("unique_passives_config", 1, true) then
			ChaosUniquePassivesConfig.passives[ID] = entry
		elseif path:find("chaos_unique_specs", 1, true) then
			ChaosUniqueSpecs[ID] = {custom = {rarity_criticalHitChance = crit}}
		end
		return r
	end
	arg = {[0] = "unique_passives_model.lua", "--list"}
	local exit = os.exit
	os.exit = function() error("model done", 0) end
	print = function(text)
		text = tostring(text)
		if text:match("^" .. ID .. " ") then
			for name, v in text:gmatch("(%l%l%l) (%d+%.%d+)") do line("gain", name, v) end
		end
	end
	local ok, why = pcall(dofile, "tools/unique_passives_model.lua")
	os.exit, print = exit, say
	if not ok and why ~= "model done" then error(why, 0) end
	local C, cfg = ChaosUniquePassivesCore, ChaosUniquePassivesConfig
	local e = C.entry(cfg, ID)
	line("en", C.text(cfg, e, "en"))
	line("pt", C.text(cfg, e, "pt-BR"))
	line("limit", cfg.model.minGain, cfg.model.maxGain)
end
io.write(table.concat(out, "\n"), "\n")
