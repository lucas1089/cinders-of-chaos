-- Cinders Forge, the season on one screen (O1090): what the season's configs hold and what the game's own checks say. Run from server/.
-- Input: the texts of seasonpass_config.lua, season_config.lua and season_powers_config.lua, "\n--NEXT--\n" between them. Output: JSON.
local J = dofile(arg[0]:gsub("[^/\\]*$", "") .. "jsonout.lua")
local texts = {}
for part in (io.read("*a") .. "\n--NEXT--\n"):gmatch("(.-)\n%-%-NEXT%-%-\n") do
	texts[#texts + 1] = part
end
local function run(text, name)
	return assert((loadstring or load)(text, "=" .. name))()
end
dofile("data/scripts/chaos/seasonpass_core.lua")
local P, pass, season, powers = ChaosSeasonPassCore, run(texts[1], "seasonpass_config.lua"), run(texts[2], "season_config.lua"), run(texts[3], "season_powers_config.lua")
local out = {passes = {_map = true}, seasons = {}, powers = {_map = true}, problems = P.validate(pass), maxXp = P.maxXp(pass)}
for id, p in pairs(pass.passes) do
	out.passes[id] = {name = p.name, premium = p.premium, tiers = p.tiers, packs = p.packs}
end
for i, s in ipairs(season.seasons) do
	out.seasons[i] = {id = s.id, name = s.name, tag = s.tag, lengthDays = s.lengthDays, mechanic = s.mechanic, modifier = s.modifier}
end
for id, list in pairs(powers.seasons) do
	out.powers[id] = list
end
out.pass = {tierXp = pass.tierXp, coinWeekCap = pass.coinWeekCap, sources = pass.sources, challenges = pass.challenges, storeSeason = pass.storeSeason, bankDays = pass.bankDays, cosmetics = pass.cosmetics}
out.track, out.cap, out.classCap, out.maxPowers, out.powersOn = season.track, powers.cap, powers.classCap, powers.maxPowers, powers.enabled
-- titles and looks other systems give: never twice
local taken = {}
local seen = {}
local function walk(t)
	if type(t) ~= "table" or seen[t] then
		return
	end
	seen[t] = true
	if type(t.title) == "string" then
		taken[#taken + 1] = t.title
	end
	for _, v in pairs(t) do
		walk(v)
	end
end
local ok, a = pcall(dofile, "data/scripts/chaos/achievements_data.lua")
walk(ok and a or {})
table.sort(taken)
out.taken = taken
print(J.json(out))
