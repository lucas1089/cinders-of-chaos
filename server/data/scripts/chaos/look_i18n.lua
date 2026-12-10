-- look_i18n.lua: the engine's own phrases of a look text ("You see ...", weight, wield line, player lines) in pt-BR
-- for a pt-BR player (look_i18n_core.lua; ROADMAP 147). English players see the text as before.
if not ChaosLookI18n then
	dofile("data/scripts/chaos/look_i18n_core.lua")
end
local K = ChaosLookI18n

-- the text for the player `self`: rewritten for pt-BR, else as it came
local function forPlayer(self, description)
	if not (Chaos and Chaos.lang) or type(description) ~= "string" then
		return description
	end
	if Chaos.lang(self) ~= "pt-BR" then
		return description
	end
	local ok, text = pcall(K.translate, description)
	return ok and type(text) == "string" and text or description
end

local look = EventCallback
look.onLook = function(self, thing, position, distance, description)
	return forPlayer(self, description)
end
-- last: after the base default_onLook (0) and every Chaos look line (100-130); itemdesc_i18n (130) finds the English
-- item description before this rewrites the text round it
look:register(200)

-- the same text from the battle list and the trade window (a base without these callbacks keeps its own: the pcall)
pcall(function()
	local battle = EventCallback
	battle.onLookInBattleList = function(self, creature, distance, description)
		return forPlayer(self, description)
	end
	battle:register(200)
end)
pcall(function()
	local trade = EventCallback
	trade.onLookInTrade = function(self, partner, item, distance, description)
		return forPlayer(self, description)
	end
	trade:register(200)
end)
