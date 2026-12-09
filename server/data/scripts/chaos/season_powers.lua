-- season_powers.lua: the engine glue of the seasonal powers (O873 item 10). Rules in season_powers_core.lua, numbers in
-- season_powers_config.lua. Off while the config says enabled = false: hitFactor is then 1 for everyone (on since 2026-12-09).
-- PvE only: a hit on a player gets no power (pvp_model.py holds PvP without them; a season is no edge in a duel).
-- ChaosPassiveDealt (passivetree_effects.lua) asks hitFactor for every spell hit of a player with the spell of the cast
-- context; the season of the player is ChaosSeason.realmOf (0 = a standard character: no power).

if not ChaosSeasonPowersCore then
	dofile("data/scripts/chaos/season_powers_core.lua")
end
ChaosSeasonPowers = ChaosSeasonPowers or {}
local M = ChaosSeasonPowers
local P = ChaosSeasonPowersCore

local ELEMENT = {}
for k, v in pairs({COMBAT_PHYSICALDAMAGE = "physical", COMBAT_FIREDAMAGE = "fire", COMBAT_ICEDAMAGE = "ice",
		COMBAT_EARTHDAMAGE = "earth", COMBAT_ENERGYDAMAGE = "energy", COMBAT_DEATHDAMAGE = "death", COMBAT_HOLYDAMAGE = "holy"}) do
	if _G[k] then
		ELEMENT[_G[k]] = v
	end
end

-- the season id of a player (0 for none or when the season system is not loaded)
function M.seasonOf(player)
	local S = rawget(_G, "ChaosSeason")
	if not S or not S.realmOf then
		return 0
	end
	local ok, realm = pcall(S.realmOf, player)
	return ok and tonumber(realm) or 0
end

-- the factor of one hit value of a player's spell (1 while off, for a heal, a hit on a player, no season or no match)
function M.hitFactor(player, spellId, ctype, vsPlayer)
	if not P.enabled() or ctype == COMBAT_HEALING or vsPlayer then
		return 1
	end
	local season = M.seasonOf(player)
	if season == 0 then
		return 1
	end
	return P.factor(season, ELEMENT[ctype], spellId, true)
end

-- the powers list of the Season window (game_season, opcode 246 state field `powers`): the rows of the season the window
-- shows, in the player's language, or nil while off or when that season has no power (the client hides the section).
function M.windowRows(player, seasonId)
	if not P.enabled() or not seasonId or seasonId == 0 then
		return nil
	end
	local C = rawget(_G, "Chaos")
	local lang = C and C.lang and C.lang(player) or "en"
	local rows = P.list(seasonId, lang == "pt-BR")
	if #rows == 0 then
		return nil
	end
	return rows
end
