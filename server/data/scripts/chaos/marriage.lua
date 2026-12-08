-- Marriage (O935): the base priest Melys (script data/npc/scripts/Lynda.lua) proposes, weds and divorces; this file adds
-- what players see of it: "He is married to X." on Look (pt-BR by Chaos.t) and, at login, a line to both spouses when
-- the other one is online. The globals the script calls and the table: data/lib/chaos_marriage.lua; rules:
-- marriage_core.lua (tests/marriage_test.lua); numbers: marriage_config.lua. server/README.md "Marriage (O935)".
-- No opcode, no storage. Lua 5.1 / LuaJIT / 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosI18n then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/lib/chaos_marriage.lua")
local X = ChaosMarriage
local M = ChaosMarriageCore

X.ensureTable()

-- ------------------------------------------------------------------ look
local look = EventCallback
look.onLook = function(self, thing, position, distance, description)
	if thing and thing.isPlayer and thing:isPlayer() then
		local ok, line = pcall(function()
			local name = X.spouseName(thing:getGuid())
			if not name then
				return nil
			end
			local key = M.lookKey(thing:getId() == self:getId(), thing:getSex() == PLAYERSEX_FEMALE)
			return X.text(self, key, name)
		end)
		if ok and line then
			description = (description or "") .. "\n" .. line
		end
	end
	return description
end
-- after the base default_onLook (0), the leaderboard titles (100) and the season line (101)
look:register(103)

-- ------------------------------------------------------------------ login
local login = CreatureEvent("ChaosMarriageLogin")
function login.onLogin(player)
	pcall(function()
		local guid = player:getGuid()
		M.forget(X.book, guid) -- a partner deleted while this one was away: read the table again
		if not X.config.loginNotice then
			return
		end
		local name = X.spouseName(guid)
		local spouse = name and Player(name)
		if not spouse then
			return
		end
		local kind = MESSAGE_STATUS_CONSOLE_BLUE or MESSAGE_INFO_DESCR
		player:sendTextMessage(kind, X.text(player, "Your spouse %s is online.", spouse:getName()))
		spouse:sendTextMessage(kind, X.text(spouse, "Your spouse %s has just logged in.", player:getName()))
	end)
	return true
end
login:register()
