-- Run from the server/ folder: luajit tests/i18n_test.lua (and lua5.3; CI runs both)
-- Server texts in the player's language (server/README.md "Server texts in pt-BR (Chaos.t)"): i18n_core.lua (lookup,
-- formats, fallbacks, deferred texts, the language of a player, broadcasts) on a mocked engine, i18n.lua (the hello
-- on opcode 157 sets the language), the NPC helpers (langOf, npcText, npcMessages), and the strings table
-- (i18n_strings.lua, one table, no key twice): every pt-BR entry keeps the % conversions of its key in order, and every key the
-- converted sites use (Chaos.t, ChaosI18n.msg, Chaos.broadcast, ChaosI18n.text, a core's T(lang, ...), an NPC's
-- t(cid, ...), the helpers listed per file, the boss warnings of boss_mechanics_config.lua, the raid call-outs K.ANNOUNCE,
-- the config texts the converted sites read, the NPC XML lines) has a pt-BR entry. English is the key itself.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

-- ---------------------------------------------------------------- mocked engine
local storages = {}
local sent = {}
local function newPlayer(id)
	local p = {id = id}
	function p:getId() return self.id end
	function p:getStorageValue(k) return storages[self.id .. ":" .. k] or -1 end
	function p:setStorageValue(k, v) storages[self.id .. ":" .. k] = v end
	function p:sendTextMessage(t, text) sent[#sent + 1] = {id = self.id, type = t, text = text} end
	function p:registerEvent() end
	return p
end
local online = {}
local broadcasts = {}
Game = {
	getPlayers = function() return online end,
	broadcastMessage = function(text, t) broadcasts[#broadcasts + 1] = text end
}
local events = {}
function CreatureEvent(name)
	local ev = {name = name}
	function ev:type(t) self.t = t end
	function ev:register() events[self.name] = self end
	return ev
end
json = {decode = function(s)
	local action = s:match('"action"%s*:%s*"([^"]*)"')
	local lang = s:match('"lang"%s*:%s*"([^"]*)"')
	return {action = action, lang = lang}
end}

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
local I = ChaosI18n

-- ---------------------------------------------------------------- the lookup
eq(I.normalize("pt-BR"), "pt-BR", "pt-BR")
eq(I.normalize("pt_br"), "pt-BR", "pt_br")
eq(I.normalize("PT"), "pt-BR", "pt")
-- O1037: the pt-BR words of the NPC keywords reach the handler as the English ones, the rest of the line kept
eq(I.npcWords("sim"), "yes", "sim -> yes")
eq(I.npcWords("Troca"), "trade", "troca -> trade")
eq(I.npcWords("comprar Casa da Colina"), "buy Casa da Colina", "comprar and the house name")
eq(I.npcWords("vender Aldo"), "sell Aldo", "vender and the buyer")
eq(I.npcWords("abrir"), "open", "abrir")
eq(I.npcWords("melhorar"), "upgrade", "melhorar")
eq(I.npcWords("lista"), "list", "lista")
eq(I.npcWords("hi"), "hi", "other words kept")
eq(I.npcWords("simples"), "simples", "whole words only")
eq(I.npcWords(nil), nil, "nil kept")
-- O1037: numbers as the language writes them
eq(I.num(1234567, "en"), "1,234,567", "num: English groups with a comma")
eq(I.num(1234567, "pt-BR"), "1.234.567", "num: pt-BR groups with a dot")
eq(I.num(999, "pt-BR"), "999", "num: no group under a thousand")
eq(I.num(1.5, "en"), "1.5", "num: English decimal point")
eq(I.num(1.5, "pt-BR"), "1,5", "num: pt-BR decimal comma")
eq(I.num(-12000.25, "pt-BR"), "-12.000,25", "num: negative with decimals")
eq(I.num(2.0, "en"), "2", "num: no trailing zeros")
eq(I.num("x", "en"), "nil", "num: not a number")
eq(I.normalize("en-US"), "en", "en-US")
eq(I.normalize("de"), nil, "an unknown language")
eq(I.normalize(nil), nil, "nil")
eq(I.text("en", "Removed %s.", "Gold Coin"), "Removed Gold Coin.", "English is the key")
eq(I.text("pt-BR", "Removed %s.", "Gold Coin"), "Gold Coin removido.", "pt-BR")
eq(I.text("pt-BR", "Not in the table %d.", 5), "Not in the table 5.", "a key without a translation: English")
eq(I.text("de", "Removed %s.", "x"), "Removed x.", "an unknown language: English")
eq(I.text("pt-BR", "List cleared."), "Lista limpa.", "no arguments")
eq(I.text("pt-BR", "Removed %s."), "%s removido.", "no arguments: the pattern as it is")
local fm = I.formats("%d of %s, 5%% and %.1f")
eq(#fm, 3, "formats: three") eq(fm[1], "d", "d") eq(fm[2], "s", "s") eq(fm[3], "f", "f")

-- deferred texts
local m = I.msg("%s is slain by %s!", "Ysgrath", "Ann")
eq(tostring(m), "Ysgrath is slain by Ann!", "a deferred text is English for tostring")
eq(I.resolve(m, "pt-BR"), "Ysgrath foi morto por Ann!", "and pt-BR when resolved")
local nested = I.msg("%s, raid #%d: %d of %d bosses slain this week. %s", "The Ashen Sepulchre", 3, 1, 4,
	I.msg("Next: %s.", "Ossarch"))
eq(I.resolve(nested, "pt-BR"), "The Ashen Sepulchre, raid #3: 1 de 4 chefes mortos nesta semana. Próximo: Ossarch.",
	"a deferred argument is resolved in the same language")
eq(I.resolve("Time is up!", "pt-BR"), "O tempo acabou!", "a plain key resolves")
eq(I.resolve("Unknown words", "pt-BR"), "Unknown words", "an unknown plain text stays")

-- ---------------------------------------------------------------- players
local a, b = newPlayer(1), newPlayer(2)
eq(Chaos.lang(a), "en", "English by default")
check(Chaos.setLang(a, "pt-BR"), "setLang")
eq(Chaos.lang(a), "pt-BR", "the session's language")
eq(storages["1:" .. I.STORAGE], 1, "kept in the storage")
I.players[1] = nil
eq(Chaos.lang(a), "pt-BR", "after a relog: from the storage")
check(not Chaos.setLang(a, "xx"), "an unknown language is refused")
eq(Chaos.lang(a), "pt-BR", "and changes nothing")
eq(Chaos.t(a, "Removed %s.", "X"), "X removido.", "Chaos.t in pt-BR")
eq(Chaos.t(b, "Removed %s.", "X"), "Removed X.", "Chaos.t in English")
eq(Chaos.t(a, I.msg("Next: %s.", "Y")), "Próximo: Y.", "Chaos.t of a deferred text")
eq(Chaos.t(nil, "Removed %s.", "X"), "Removed X.", "no player: English")

-- broadcasts: one Game.broadcastMessage while everyone reads English, else one line per player
online = {b}
local english = Chaos.broadcast(1, "%s is slain!", "Boss")
eq(#broadcasts, 1, "everyone English: the engine broadcast") eq(broadcasts[1], "Boss is slain!", "its text")
eq(english, "Boss is slain!", "the English text is returned")
online = {a, b}
sent = {}
Chaos.broadcast(1, "%s is slain!", "Boss")
eq(#broadcasts, 1, "a pt-BR reader: no engine broadcast")
eq(#sent, 2, "one line each")
eq(sent[1].text, "Boss foi morto!", "pt-BR line") eq(sent[2].text, "Boss is slain!", "English line")
sent = {}
Chaos.broadcast(1, function(lang) return lang == "pt-BR" and "oi" or "hi" end)
eq(sent[1].text, "oi", "a builder: pt-BR") eq(sent[2].text, "hi", "a builder: English")
-- the tester filter (testers.lua sets Chaos.broadcastBlocked): a broadcast naming a tester goes to nobody on either path
Chaos.broadcastBlocked = function(text) return text:find("Tester Abc", 1, true) ~= nil end
sent = {}
Chaos.broadcast(1, "%s is slain!", "Tester Abc")
eq(#sent, 0, "blocked: no line to a pt-BR or English reader")
Chaos.broadcast(1, "%s is slain!", "Boss")
eq(#sent, 2, "not blocked: one line each")
online, sent = {b}, {}
local before = #broadcasts
Chaos.broadcast(1, "%s is slain!", "Tester Abc")
eq(#broadcasts, before, "blocked: no engine broadcast either")
sent = {}
Chaos.broadcast(1, function(lang) return lang == "pt-BR" and "Tester Abc venceu" or "a winner" end)
online = {a, b}
sent = {}
Chaos.broadcast(1, function(lang) return lang == "pt-BR" and "Tester Abc venceu" or "a winner" end)
eq(#sent, 1, "a text that names a tester only in one language is held back from that reader")
Chaos.broadcastBlocked = nil

-- ---------------------------------------------------------------- the hello (i18n.lua)
ChaosOpcodes.displayScale = 157
dofile("data/scripts/chaos/i18n.lua")
local c = newPlayer(3)
check(events.ChaosI18nOpcode ~= nil, "the opcode event")
events.ChaosI18nOpcode.onExtendedOpcode(c, 157, '{"action":"hello","lang":"pt-BR"}')
eq(Chaos.lang(c), "pt-BR", "the hello sets the language")
events.ChaosI18nOpcode.onExtendedOpcode(c, 157, '{"action":"hello"}')
eq(Chaos.lang(c), "pt-BR", "a hello without a language changes nothing")
events.ChaosI18nOpcode.onExtendedOpcode(c, 158, '{"action":"hello","lang":"en"}')
eq(Chaos.lang(c), "pt-BR", "another opcode changes nothing")
events.ChaosI18nOpcode.onExtendedOpcode(c, 157, '{"action":"hello","lang":"en"}')
eq(Chaos.lang(c), "en", "back to English")
-- O1064: a change of the language calls the hooks (poi.lua sends the map marks again), the same language does not; one that
-- fails stops nothing
do
	local calls, realPrint = {}, print
	local keep = I.onLang
	I.onLang = {bad = function() error("boom") end, good = function(p) calls[#calls + 1] = Chaos.lang(p) end}
	print = function() end
	for _, lang in ipairs({"en", "pt-BR", "pt-BR", "en"}) do
		events.ChaosI18nOpcode.onExtendedOpcode(c, 157, '{"action":"hello","lang":"' .. lang .. '"}')
	end
	print = realPrint
	I.onLang = keep
	eq(table.concat(calls, ","), "pt-BR,en", "the language hooks run on a change only")
end
events.ChaosI18nLogout.onLogout(c)
eq(I.players[3], nil, "the session's language is forgotten at logout")

-- ---------------------------------------------------------------- the table
local pt = I.strings["pt-BR"]
local n = 0
for key, text in pairs(pt) do
	n = n + 1
	check(type(text) == "string" and text ~= "", "pt-BR text of " .. key)
	local fk, ft = I.formats(key), I.formats(text)
	local same = #fk == #ft
	for i = 1, #fk do
		same = same and fk[i] == ft[i]
	end
	check(same, "the same % conversions in the same order: " .. key)
	check(select(2, key:gsub("{spell}", "")) == select(2, text:gsub("{spell}", "")), "{spell} kept: " .. key)
end
check(n >= 150, "the pt-BR table has its entries (" .. n .. ")")
-- one table: no key written twice in i18n_strings.lua (a Lua table constructor would keep the last one silently)
do
	local fh = io.open("data/scripts/chaos/i18n_strings.lua", "r")
	local src = fh:read("*a")
	fh:close()
	local seen, entries = {}, 0
	for key in src:gmatch('\n\t\t%[("[^\n]-")%] =') do
		entries = entries + 1
		check(not seen[key], "i18n_strings.lua: key written twice: " .. key)
		seen[key] = true
	end
	eq(entries, n, "every entry of i18n_strings.lua is one key of the table")
end

-- every key a converted site uses has a pt-BR entry. The first argument of Chaos.t / ChaosI18n.msg /
-- Chaos.broadcast / ChaosI18n.text and of a core's T(...) helper: its literals (a `cond and "a" or "b"` gives both).
local function literals(seg)
	local out = {}
	local i = 1
	while i <= #seg do
		local c = seg:sub(i, i)
		if c == '"' then
			local j = i + 1
			local buf = {}
			while seg:sub(j, j) ~= '"' do
				if seg:sub(j, j) == "\\" then
					local e = seg:sub(j + 1, j + 1)
					buf[#buf + 1] = e == "n" and "\n" or e
					j = j + 2
				else
					buf[#buf + 1] = seg:sub(j, j)
					j = j + 1
				end
			end
			out[#out + 1] = table.concat(buf)
			i = j + 1
		elseif c == "(" or c == "{" or c == "[" then
			break -- a nested call or table: the first argument ends being a plain literal choice
		elseif c == "," or c == ")" then
			break
		else
			i = i + 1
		end
	end
	return out
end
local COMMON = {"Chaos%.t%([^,]+,%s*", "ChaosI18n%.msg%(%s*", "Chaos%.broadcast%([%w_.]+,%s*", "ChaosI18n%.text%(%s*lang,%s*"}
local RUN = {"fail%(run,%s*", "say%(run,%s*", "alert%(run,%s*"}
local CORE_T = {"[^%w_.]T%(%s*lang,%s*", "[^%w_.:]T%(%s*"}
local TR = {"[^%w_.]tr%([^,]+,%s*"} -- lib and spell files: a local tr() that calls Chaos.t when it is loaded
local SITES = {
	["autosell.lua"] = {}, ["autosell_core.lua"] = CORE_T, ["boss_mechanics.lua"] = {}, ["records.lua"] = {},
	["records_core.lua"] = CORE_T, ["leaderboard_core.lua"] = CORE_T, ["worldboss.lua"] = {"pushBack%(player, fromPosition,%s*"},
	["invasion.lua"] = {},
	["minievents.lua"] = {"tell%([^,]+,%s*", "return false,%s*"},
	["worldevents.lua"] = {}, ["rift.lua"] = RUN, ["raid.lua"] = RUN, ["season.lua"] = {}, ["arena_season.lua"] = {},
	["daily.lua"] = {}, ["descent.lua"] = {}, ["itemsets.lua"] = {}, ["guildwar.lua"] = {}, ["uber.lua"] = {},
	["ascension.lua"] = {}, ["season_modes.lua"] = {}, ["shop_services.lua"] = {},
	-- the store, quests, achievements, new players, instances and the systems' chat lines
	["shop.lua"] = {"message%(player,%s*"}, ["shop_core.lua"] = CORE_T, ["ascension_quest.lua"] = {},
	["ascension_quest_core.lua"] = CORE_T, ["spellquest.lua"] = {}, ["spellquest_core.lua"] = CORE_T, ["spellquest_tracker_core.lua"] = CORE_T, ["trials.lua"] = {"say%(tr,%s*", "box%(player,%s*"}, ["trials_core.lua"] = CORE_T,
	["achievements_core.lua"] = CORE_T, ["daily_core.lua"] = CORE_T, ["newplayer.lua"] = {}, ["newplayer_core.lua"] = CORE_T,
	["newplayer_tutorial.lua"] = {}, ["instance_limits.lua"] = {}, ["instance_limits_core.lua"] = CORE_T, ["stash.lua"] = {},
	["bank.lua"] = {}, ["townportal.lua"] = {}, ["pouches.lua"] = {}, ["store_food.lua"] = {}, ["potions.lua"] = {},
	["pact.lua"] = {"message%(player,%s*"},
	["pact_perks.lua"] = {}, ["hideout.lua"] = {}, ["autoloot.lua"] = {}, ["lootfilter.lua"] = {}, ["notifications.lua"] = {},
	["class_unlocks.lua"] = {}, ["professions.lua"] = {"msg%(player,%s*"}, ["charms.lua"] = {}, ["pets.lua"] = {}, ["necro_minions.lua"] = {},
	["pack_items.lua"] = {}, ["nameplate.lua"] = {}, ["guild.lua"] = {}, ["guild_hall.lua"] = {}, ["season_journey.lua"] = {},
	["infinitytower.lua"] = {}, ["infinitytower_run.lua"] = {}, ["arena.lua"] = {"msg%(%w+,%s*"},
	["battleground.lua"] = {"msg%(%w+,%s*"}, ["mentor.lua"] = {}, ["referral.lua"] = {}, ["beta.lua"] = {},
	["pvpzone.lua"] = {}, ["multiclient.lua"] = {}, ["antibot.lua"] = {}, ["events_schedule.lua"] = {}, ["weekend.lua"] = {},
	["commands_ui.lua"] = {}, ["spellbook.lua"] = {}, ["supports.lua"] = {}, ["loadouts.lua"] = {}, ["loadouts_core.lua"] = CORE_T, ["bounty.lua"] = {}, ["crafting.lua"] = {},
	["chronicle.lua"] = {}, ["atlas.lua"] = {}, ["emberatlas.lua"] = {}, ["siege.lua"] = {"pushBack%(player, fromPosition,%s*", "[^%w_.:]T%(%s*"}, ["guildboss.lua"] = {},
	["leaderboard.lua"] = {},
	["market.lua"] = {}, ["hideout.lua"] = {}, ["gamble.lua"] = {}, ["cosmetics.lua"] = {}, ["transmog.lua"] = {},
	["trials_effects.lua"] = {}, ["paragon.lua"] = {}, ["passivetree.lua"] = {}, ["bosspoints.lua"] = {}, ["gems.lua"] = {},
	["salvage.lua"] = {}, ["archery.lua"] = {}, ["blessings.lua"] = {},
	["cursedchest.lua"] = {"say%(%w+,%s*", "toast%(%w+,%s*", "tellAll%(ev,%s*"}, ["candlemarks.lua"] = {}, ["catchup.lua"] = {},
	["pocketboss.lua"] = {"tell%(run,%s*", "fail%(run,%s*", "K%.T%(%s*"}, ["pocketboss_core.lua"] = CORE_T,
	-- factions, bestiary, season pass, community goal, dungeons, goblins and Chaos loot; reasons returned to the window
	["factions.lua"] = {"return nil,%s*"}, ["factions_core.lua"] = CORE_T, ["bestiary.lua"] = {},
	["bestiary_core.lua"] = CORE_T, ["seasonpass.lua"] = {"notice%(player,%s*"}, ["seasonpass_core.lua"] = CORE_T,
	["community.lua"] = {}, ["community_core.lua"] = CORE_T, ["dungeons.lua"] = {},
	["treasure_goblin.lua"] = {}, ["loot.lua"] = {}, ["rift_core.lua"] = CORE_T, ["infinitytower_run.lua"] = {},
	["conquest.lua"] = {"result%(player,%s*%a+,%s*"}, ["harvest_event.lua"] = {"tell%(player,%s*"}, ["xmas_event.lua"] = {"tell%(player,%s*"}, ["easter_event.lua"] = {"tell%(player,%s*"},
	["waystone_tiers.lua"] = {},
	["exercise_training.lua"] = {"say%(player,%s*", "stop%(pid,%s*gen,%s*"},
	-- staff command replies (O147) and the small lines of spells and the casting lib
	["achievements.lua"] = {}, ["admin/actions_pack30_gallery.lua"] = {}, ["admin/testkit.lua"] = {},
	["creator_codes.lua"] = {}, ["exclusives.lua"] = {}, ["orbexchange.lua"] = {}, ["patchnotes.lua"] = {},
	["treestats.lua"] = {}, ["reports.lua"] = {},
	["../../lib/chaos_casting.lua"] = TR, ["../../spells/chaos/_snares.lua"] = TR,
	["../../spells/chaos/ironsage/chi_ward.lua"] = TR, ["../../spells/chaos/sentinel/aegis_of_faith.lua"] = TR,
	["../../spells/chaos/shared/sense_prey.lua"] = TR, ["prizes.lua"] = {}, ["prizes_core.lua"] = {"K%.TEXT_[%u_]+%s*=%s*"}, ["trade_guard.lua"] = {"TG%.TEXT%s*=%s*"}, ["respec.lua"] = {}, ["vigils.lua"] = {},
	["admin/actions_players.lua"] = {}, ["../../lib/chaos_unique_items.lua"] = TR,
	["groupqueue.lua"] = {"dropped%(%w+[%w.]*,%s*", "return nil,%s*", "refuse%(player,%s*"}, ["groupqueue_core.lua"] = {"return nil,%s*"},
	["classes.lua"] = CORE_T, ["class_unlocks_core.lua"] = CORE_T, ["class_migration.lua"] = {}, ["partyframes.lua"] = {},
	["../../lib/chaos_archery_core.lua"] = {}, ["buffbar.lua"] = {},
	["weekly_class.lua"] = {}, ["weekly_class_core.lua"] = CORE_T,
	["spell_milestones.lua"] = {"[^%w_.:]t%(%s*"},
}
local used = 0
for f, extra in pairs(SITES) do
	local fh = io.open("data/scripts/chaos/" .. f, "r")
	check(fh ~= nil, "source " .. f)
	if fh then
		local src = fh:read("*a")
		fh:close()
		local prefixes = {}
		for _, x in ipairs(COMMON) do prefixes[#prefixes + 1] = x end
		for _, x in ipairs(extra) do prefixes[#prefixes + 1] = x end
		for _, pre in ipairs(prefixes) do
			for seg in src:gmatch(pre .. "([^\n]*\n?[^\n]*)") do
				for _, lit in ipairs(literals(seg)) do
					if lit:find("%a%a") then
						used = used + 1
						check(pt[lit] ~= nil, f .. ": no pt-BR for \"" .. lit .. "\"")
					end
				end
			end
		end
	end
end
check(used >= 100, "the sites use their keys (" .. used .. ")")

-- Cores and engine files whose reasons are returned as English text and translated where they are shown
-- (Chaos.tx / ChaosI18n.translate: an exact key, else the pt-BR template the formatted text came from). Every English
-- sentence they return or format needs a pt-BR entry. REASONS lists the files; the value is a list of Lua patterns of
-- sentences that stay English on purpose (staff lines, log rows, item descriptions of one text for all viewers).
local REASONS = {
	["guild_core.lua"] = {"^This portal$"}, ["guild_stash_core.lua"] = {"^%%s %%[", "^ %%[tab"},
	["guild.lua"] = {"^Guild level $", "^%%s: ", "^%%s %(%%d%): ", "^That guild has no hall", "^/guild", "^Teleported",
		"^Use it to travel", "^%%s %(%%d%) reached guild level", "^guild "},
	["guild_hall.lua"] = {"^The banner of $", "^Teleport to ", "^The guild's crafting bench", "^The Guild Stash%. Drop", "^Guild Siege",
		"^World bosses", "^ The Ashen", "^Records: ", "^Guild level %%d %(", "^Rent of %%s: ", "^That guild has no hall", "^Guild bank$",
		"^%%d way", "^%%d guild hall"},
	["buildshare_core.lua"] = {"^Preset ", "^class "}, ["buildshare.lua"] = {},
	["reports_core.lua"] = {"^New bug report", "^New player report", "^Character position", "^Reported map tile", "^Level %%d"},
	["salvage_core.lua"] = {}, ["salvage.lua"] = {"^Main backpack", "^Set piece$"}, ["crafting.lua"] = {"^Rift Key$"},
	["guildwar_core.lua"] = {}, ["guildwar.lua"] = {"^War declared$", "^%%s declares war: ", "^%%s %%(%%d%%) offered war", "^%%d: ", "^No war offers",
		"^%%d war offer", "^War %%d ended", "^Offer %%d expired", "^Chaos guildwar"},
	["pvpzone_core.lua"] = {}, ["pvpzone.lua"] = {"^%%d embers of ", "^%%d inside", "^%%s instance %%d ready", "^Marches: "},
	["passivetree_core.lua"] = {"^Boss points"}, ["passivetree.lua"] = {"^Error saving", "^Boss points", "^Reset$", "^Preset "},
	["transmog_core.lua"] = {"^Achievement reward", "^Season reward", "^Exclusive: events"},
	["transmog.lua"] = {"^Unknown appearance set", "^The account already has", "^Could not save the set", "^Unlocked ", "^%%s the set"},
	["season_core.lua"] = {"^That character$", "^This offer$", "^%%s %%s is running", "^%%s starts in", "^No season is configured", "^Season of Ash"},
	["season.lua"] = {"^No season is configured", "^%%s %%s is running", "^%%s %%s starts in", "^%%s has ended%.$", "^Modifier ", "^This character is a season", "^This character can join", "^%%s running", "^%%d character", "^%%s is already running", "^No upcoming season", "^No season is running%. Migration", "^%%s's end date", "^%%s: season"},
	["market_core.lua"] = {}, ["market_config.lua"] = {}, ["market_orders_core.lua"] = {},
	["market_notify_core.lua"] = {"^While you were away", "^Market sales", "^Orb Exchange", "^Chaos Coin", "^your "},
	["market.lua"] = {"^Market sweep", "^Buy orders%%s", "^Offer %%d", "^No such offer", "^/market", "^Chaos Coins$"},
	-- mentor, memorial, guild boss
	["mentor_core.lua"] = {}, ["mentor.lua"] = {"^Mentor: %%d marks", "^Apprentice of ", "^No mentor data"},
	["memorial_core.lua"] = {"^The Ember Memorial", "^Remember me", "^Lembrar", "^The Memorial will", "^Memorial: ", "^A statue%.", "^A memorial stone%."},
	["candlemarks_core.lua"] = {}, ["candlemarks.lua"] = {},
	["uber_core.lua"] = {"^Ascended Sigil", "^Cinderheart Sigil", "^Ascended Relic", "^Unique Charm"},
	["uber.lua"] = {"^It opens the arena of ", "^Level %%d, ", "^Torn from ", "^Game%.createTile", "^Ascended run ", "^No running Ascended",
		"^No Ascended arena", "^Ascended Omen of the ", "^Ascended Sigil", "^Cinderheart Sigil", "^Ascended Relic", "^Time is up: $"},
	["siege_core.lua"] = {"^Guild leaders sign up in Adventure"},
	["siege.lua"] = {"^Guild siege started", "^Not started", "^The gates are open%.$", "^The siege is not gathering", "^Guild siege ended",
		"^No guild siege is running", "^Guild siege cancelled", "^Guild siege stopped", "^Siege portal placed", "^No portal placed",
		"^Arena not built", "^No guild named", "^Sign%-ups for $", "^Game%.createTile"},
	["charms_core.lua"] = {"^Unique Charm", "^Place it in your charm grid"}, ["charms.lua"] = {},
	["pets_core.lua"] = {}, ["pets.lua"] = {"^Character not online", "^Unknown species", "^Call a pet first", "^Pet level", "^All pets of this", "^Usage: /pet"},
	["lootfilter_core.lua"] = {}, ["lootfilter.lua"] = {"^Item Level "}, ["loadouts_core.lua"] = {}, ["loadouts.lua"] = {},
	["bounty_core.lua"] = {}, ["bounty.lua"] = {},
	["class_looks_core.lua"] = {" Class$"}, ["class_looks.lua"] = {}, ["goals_core.lua"] = {}, ["goals.lua"] = {},
	["raid_core.lua"] = {"^Hex Effigy$"}, ["raid.lua"] = {"^Game%.createTile", "^No open raid", "^Bone Bloom$", "^Crushing Verdict$", "^Bought with ", "^Raid "},
	["guildboss_core.lua"] = {},
	["craftcube_core.lua"] = {"^%%s Essence of %%s$", "^unknown essence$"}, ["craftcube.lua"] = {"^Recipe Cube$"},
	-- round 5: party frames, inspect, class locks and ascension, respec, Paragon, atlas, gems and supports, casting
	["partyframes_core.lua"] = {}, ["inspect_core.lua"] = {"^That player$"}, ["respec_core.lua"] = {}, ["itemlink_core.lua"] = {},
	["store_food_core.lua"] = {}, ["necro_core.lua"] = {}, ["monk_chi_core.lua"] = {},
	["class_unlocks_core.lua"] = {"^Unknown class", "^Tried to"}, ["classes.lua"] = {},
	["../../lib/chaos_casting.lua"] = {"^ChaosCasting"}, ["../../lib/chaos_gems.lua"] = {}, ["../../lib/chaos_supports.lua"] = {},
	["guildboss.lua"] = {"^The banner of ", "^The %%s of %%s: Gorvath", "^The Summoning Stone%. Feed", "^Game%.createTile", "^Guild boss run ",
		"^No running guild boss", "^No guild boss arena"},
	-- round 7: the item descriptions (translated at the look, itemdesc_i18n.lua), hideout, pocket boss, Tower, new player
	["hideout.lua"] = {"^Game%.createTile", "^%%s%%s?$"},
	["hideout_core.lua"] = {"^That would wall off the $", "^That tile is kept free %($"}, -- whole sentences are keys below
	["pocketboss.lua"] = {"^Game%.createTile", "^Pocket run ", "^No pocket run ", "^A gamemaster closed the pocket", "^No pocket is open"},
	["infinitytower.lua"] = {},
	["newplayer.lua"] = {"^No kit: ", "^Welcome shown to ", "^Unknown milestone", "^New%-player flags of ", "^Unknown option "},
	["community.lua"] = {"^The week's modifiers come", "^This week's modifiers: ", "^Community goal %(realm"},
}
local SQL = {"^SELECT", "^INSERT", "^UPDATE", "^DELETE", "^WHERE", "^FROM", "^ON DUP", "^CREATE", "^ALTER"}
local nReason = 0
for f, skips in pairs(REASONS) do
	local fh = io.open("data/scripts/chaos/" .. f, "r")
	check(fh ~= nil, "source " .. f)
	if fh then
		local src = fh:read("*a")
		fh:close()
		for line in src:gmatch("[^\n]+") do
			if not line:find("^%s*%-%-") then
				local pos = 1
				while true do
					local a, b = line:find('"', pos, true)
					if not a then break end
					local j, buf = b + 1, {}
					while j <= #line and line:sub(j, j) ~= '"' do
						if line:sub(j, j) == "\\" then
							buf[#buf + 1] = line:sub(j + 1, j + 1)
							j = j + 2
						else
							buf[#buf + 1] = line:sub(j, j)
							j = j + 1
						end
					end
					pos = j + 1
					local lit = table.concat(buf)
					local sentence = lit:find("^%u[%l ]") and lit:find("%a+[ ]%a") and not lit:find("`") and not lit:find("^%u+ ")
					for _, x in ipairs(SQL) do
						if lit:find(x) then sentence = false end
					end
					for _, x in ipairs(skips) do
						if lit:find(x) then sentence = false end
					end
					if sentence then
						nReason = nReason + 1
						check(pt[lit] ~= nil, f .. ": no pt-BR for \"" .. lit .. "\"")
					end
				end
			end
		end
	end
end
check(nReason >= 80, "the returned reasons are found (" .. nReason .. ")")

-- round 7: texts built from pieces (the whole sentences are the keys), and fixed texts with a literal percent sign
for _, k in ipairs({"That would wall off the training dummies.", "That would wall off the %s.", "That tile is kept free (a light).",
		"That tile is kept free (a dummy).", "That tile is kept free (the waystone).", "That tile is kept free (%s).",
		"Under your %s aura: %d%% less damage taken", ", %.1f%% of your maximum health back every second", " (Bastion)",
		"Your %s Aura", "%s's Aura", "Infinity Tower Season %d has ended. Top Rank Rewards: %s. Season %d begins.",
		"Infinity Tower Season %d has ended. Season %d begins.", "1st", "2nd", "3rd", "%s is locked: %s.", "%s moved.", "%s removed.",
		"Your hideout is now the %s.", "Visitors: %s.", "Prefixes:", "Suffixes:", "Item Level: %d", "Attack Speed +%d%%"}) do
	check(pt[k] ~= nil, "round 7 key: " .. k)
end
eq(I.translate("pt-BR", "Under your Templar aura: 20% less damage taken"), "Sob a sua aura de Templar: 20% menos dano sofrido",
	"translate: a template with a literal percent sign")
eq(I.translate("pt-BR", "Under Ann's Sentinel aura: 25% less damage taken"), "Sob a aura de Ann (Sentinel): 25% menos dano sofrido",
	"translate: the aura of another player")
eq(I.text("pt-BR", "Under a Templar's %s aura: %d%% less damage taken", "Inquisitor", 18),
	"Sob a aura de um Templário (Inquisitor): 18% menos dano sofrido", "text: the aura of an unknown Templar")

-- translate: the formatted English text a core returned finds its pt-BR template
eq(I.translate("pt-BR", "Unknown upgrade."), "Melhoria desconhecida.", "translate: an exact key")
eq(I.translate("pt-BR", "Your guild needs guild level 7 for a guild hall."),
	"Sua guild precisa do nível da guild 7 para um guild hall.", "translate: a number taken out of the text")
eq(I.translate("pt-BR", "The guild bank holds 1,500 gold; the hall costs 50,000."),
	"O banco da guild tem 1,500 de ouro; o hall custa 50,000.", "translate: two texts")
eq(I.translate("pt-BR", "Ashen Wolf needs level 120."), "Ashen Wolf precisa do nível 120.", "translate: a name in the text")
eq(I.translate("pt-BR", "Nothing like this in the table."), "Nothing like this in the table.", "translate: unknown stays English")
eq(I.translate("en", "Unknown upgrade."), "Unknown upgrade.", "translate: English is the text")
eq(I.translate("pt-BR", I.msg("Removed %s.", "Gold Coin")), "Gold Coin removido.", "translate: a deferred text")
eq(I.translate("pt-BR", ""), "", "translate: empty")
eq(I.translate("pt-BR", nil), nil, "translate: nil")
do
	local pl = newPlayer(77)
	pl:setStorageValue(I.STORAGE, 1)
	eq(Chaos.tx(pl, "Unknown upgrade."), "Melhoria desconhecida.", "Chaos.tx in the player's language")
	eq(Chaos.tx(newPlayer(78), "Unknown upgrade."), "Unknown upgrade.", "Chaos.tx: English player")
end

-- the boss warnings and the raid call-outs are keys too
local cfg = dofile("data/scripts/chaos/boss_mechanics_config.lua")
local function walk(t, seen)
	if seen[t] then
		return
	end
	seen[t] = true
	for k, v in pairs(t) do
		if (k == "text" or k == "doneText") and type(v) == "string" then
			check(pt[v] ~= nil, "boss warning without pt-BR: " .. v)
		elseif type(v) == "table" then
			walk(v, seen)
		end
	end
end
walk(cfg, {})
local rh = io.open("data/scripts/chaos/raid_core.lua", "r")
local rsrc = rh:read("*a")
rh:close()
local announce = rsrc:match("K%.ANNOUNCE = (%b{})")
check(announce ~= nil, "raid K.ANNOUNCE found")
for lit in (announce or ""):gmatch('"([^"]+)"') do
	check(pt[lit] ~= nil, "raid call-out without pt-BR: " .. lit)
end
local aq = dofile("data/scripts/chaos/ascension_quest_config.lua")
check(pt[aq.broadcast] ~= nil, "the ascension broadcast has pt-BR")

-- the "stays behind" reasons (rift, Ascended arena, Descent, raid): the third person and, through ChaosI18n.you,
-- the second
local nReasons = 0
for _, f in ipairs({"rift.lua", "uber.lua", "descent.lua", "raid.lua"}) do
	local fh = io.open("data/scripts/chaos/" .. f, "r")
	local src = fh:read("*a")
	fh:close()
	for seg in src:gmatch('ChaosI18n%.msg%(([^\n]*\n?[^\n]*)') do
		for _, lit in ipairs(literals(seg)) do
			if lit:find("^is ") or lit:find("^needs ") or lit:find("^has ") then
				nReasons = nReasons + 1
				check(pt[lit] ~= nil, f .. ": reason without pt-BR: " .. lit)
				local you = I.you(lit)
				check(pt[you.key] ~= nil, f .. ": second person without pt-BR: " .. you.key)
			end
		end
	end
end
check(nReasons >= 20, "the stays-behind reasons are found (" .. nReasons .. ")")
eq(tostring(I.you(I.msg("needs level %d for a tier %d rift", 80, 5))), "need level 80 for a tier 5 rift", "you: the arguments kept")
eq(tostring(I.you("has used today's free descent and carries no Ember Sigil")),
	"have used today's free descent and carry no Ember Sigil", "you: carries -> carry")
eq(I.resolve(I.msg("You stay behind from %s's rift: you %s.", "Ana", I.you(I.msg("is in a fight"))), "pt-BR"),
	"Você fica fora da rift de Ana: você está em luta.", "a stays-behind line in pt-BR")

-- texts that come from configs: the Oracle's paths and the guardians' hints, the Trials' stories, the tutorial, the
-- welcome, the achievements' categories and descriptions, the factions' lore, the world buffs
for _, p in pairs(aq.paths) do check(pt[p] ~= nil, "ascension path without pt-BR: " .. p) end
for _, g in pairs(aq.guardians) do check(pt[g.hint] ~= nil, "guardian hint without pt-BR: " .. g.hint) end
for _, fam in pairs(dofile("data/scripts/chaos/trials_config.lua").families or {}) do
	check(pt[fam.story] ~= nil, "trial story without pt-BR: " .. tostring(fam.story))
end
local npcfg = dofile("data/scripts/chaos/newplayer_config.lua")
for _, k in ipairs({npcfg.welcome.title, npcfg.welcome.text, npcfg.welcome.toast, npcfg.welcome.firstToast,
		npcfg.welcome.campaign.text, npcfg.welcome.campaign.firstToast,
		npcfg.welcome.helper.hint}) do
	check(pt[k] ~= nil, "welcome text without pt-BR: " .. k)
end
for _, k in ipairs({npcfg.tutorial.arrival.title, npcfg.tutorial.arrival.text, npcfg.tutorial.arrival.toast}) do
	check(pt[k] ~= nil, "tutorial arrival text without pt-BR: " .. k)
end
for _, l in ipairs(npcfg.tutorial.lessons) do
	for _, k in ipairs({l.title, l.text, l.toast, l.craftHint}) do
		check(pt[k] ~= nil, "tutorial lesson text without pt-BR: " .. k)
	end
end
-- the season pass challenges, the community goal's stages, token reward and week modifiers, the unique drop and
-- goblin lines, the bestiary's stage names, the rift coffer's directions
for _, kind in pairs(dofile("data/scripts/chaos/seasonpass_config.lua").challenges) do
	if type(kind) == "table" then
		for _, pool in pairs(kind) do
			for _, c in pairs(type(pool) == "table" and pool or {}) do
				if type(c) == "table" and c.text then
					check(pt[c.text] ~= nil, "season pass challenge without pt-BR: " .. c.text)
				end
			end
		end
	end
end
local cc = dofile("data/scripts/chaos/community_config.lua")
for _, st in ipairs(cc.goal.stages) do check(pt[st.text] ~= nil, "community stage without pt-BR: " .. st.text) end
check(pt[cc.goal.rewards.token.text] ~= nil, "community token reward without pt-BR")
for _, m in ipairs(cc.week.pool) do check(pt[m.text] ~= nil, "week modifier without pt-BR: " .. m.text) end
local lc = dofile("data/scripts/chaos/loot_config.lua")
check(pt[lc.unique.message] ~= nil and pt[lc.unique.broadcastText] ~= nil, "the unique drop lines have pt-BR")
local gc = dofile("data/scripts/chaos/treasure_goblin_config.lua")
for _, k in ipairs({gc.appearText, gc.escapeText, gc.killText}) do check(pt[k] ~= nil, "goblin line without pt-BR: " .. k) end
local bc = dofile("data/scripts/chaos/bestiary_config.lua")
for i = 2, 3 do check(pt[bc.stageNames[i]:lower()] ~= nil, "bestiary stage without pt-BR: " .. bc.stageNames[i]) end
for _, d in ipairs({"north", "south", "east", "west", "north-east", "north-west", "south-east", "south-west", "centre",
		"far side"}) do
	check(pt[d] ~= nil, "rift coffer direction without pt-BR: " .. d)
end
local ach = dofile("data/scripts/chaos/achievements_data.lua")
for _, c in ipairs(ach.categories) do check(pt[c.name] ~= nil, "achievement category without pt-BR: " .. tostring(c.name)) end
for _, a in ipairs(ach.list) do check(pt[a.desc] ~= nil, "achievement description without pt-BR: " .. tostring(a.desc)) end
for _, a in ipairs(ach.list) do check(pt[a.name] ~= nil, "achievement name without pt-BR: " .. tostring(a.name)) end
-- Conquest Tokens: the labels of the sources, the pity groups and the vendor groups
do
	local cq = dofile("data/scripts/chaos/conquest_config.lua")
	for _, tbl in ipairs({cq.sources, cq.pity, cq.vendor.groups}) do
		for _, e in pairs(tbl) do check(pt[e.label] ~= nil, "conquest label without pt-BR: " .. tostring(e.label)) end
	end
end
-- the Seasonal Journey: journey, chapter and objective texts, the appearance / outfit / mount reward lines
for _, j in pairs(dofile("data/scripts/chaos/season_journey_config.lua").journeys) do
	check(pt[j.name] ~= nil, "journey name without pt-BR: " .. j.name)
	for _, ch in ipairs(j.chapters) do
		check(pt[ch.name] ~= nil, "journey chapter without pt-BR: " .. ch.name)
		check(pt[ch.text] ~= nil, "journey chapter text without pt-BR: " .. tostring(ch.text))
		for _, o in ipairs(ch.objectives) do check(pt[o.text] ~= nil, "journey objective without pt-BR: " .. o.text) end
		for _, r in ipairs(ch.rewards or {}) do
			if r.kind ~= "items" and r.kind ~= "passxp" and r.kind ~= "title" then
				check(pt[r.name] ~= nil, "journey reward without pt-BR: " .. tostring(r.name))
			end
		end
	end
end
for _, f in ipairs(dofile("data/scripts/chaos/factions_config.lua").factions) do
	check(pt[f.lore] ~= nil, "faction lore without pt-BR: " .. f.name)
end
for _, b in ipairs(Chaos.shopServices.worldBuffs) do check(pt[b.text] ~= nil, "world buff text without pt-BR: " .. b.id) end
-- mentor.lua and referral.lua send their config's messages as deferred texts (say); stash.lua its config's messages
-- and the Stow Everything reasons
for _, cfgFile in ipairs({"mentor_config.lua", "referral_config.lua", "stash_config.lua", "xmas_event_config.lua",
		"altar_config.lua", "bargain_config.lua", "easter_event_config.lua", "aniversario_config.lua", "soulalbum_config.lua",
		"rarityforge_config.lua", "trophies_config.lua", "tree_jewels_config.lua"}) do
	for k, v in pairs(dofile("data/scripts/chaos/" .. cfgFile).messages) do
		check(pt[v] ~= nil, cfgFile .. " message " .. k .. " without pt-BR")
	end
end
-- O1038: Warden Ysolde's campaign lines (chaos_faction_npc.lua reads them through ChaosI18n.npcText)
do
	local cq = dofile("data/scripts/chaos/campaign_config.lua").quests
	for i, line in ipairs(cq.talk) do check(pt[line] ~= nil, "campaign_config.lua quests.talk " .. i .. " without pt-BR") end
	check(pt[cq.talkDone] ~= nil and pt[cq.talkHint] ~= nil, "campaign_config.lua talkDone / talkHint without pt-BR")
	for k, v in pairs(dofile("data/scripts/chaos/campaign_config.lua").messages) do
		check(k == "off" or pt[v] ~= nil, "campaign_config.lua message " .. k .. " without pt-BR") -- off: staff, English
	end
	-- a campaign waypoint is "ponto de passagem" everywhere (the client's waypoint window says the same)
	for k, v in pairs(dofile("data/scripts/chaos/campaign_config.lua").messages) do
		if v:lower():find("waypoint", 1, true) and pt[v] then
			check(pt[v]:lower():find("ponto de passagem", 1, true) ~= nil, "campaign_config.lua message " .. k ..
				": a waypoint is \"ponto de passagem\" in pt-BR: " .. pt[v])
		end
	end
end
for k, v in pairs(dofile("data/scripts/chaos/stash_config.lua").reasons) do
	check(pt[v] ~= nil, "stash_config.lua reason " .. k .. " without pt-BR")
end

-- the NPCs: their XML greet / farewell / walk away / trade lines (ChaosI18n.npcMessages) and their scripts' lines
local NPC_XML = {"Ascendant Oracle", "Archivist Odrenna", "Loot Buyer", "Material Broker", "Mordecai Ashwager", "Keeper of Trials",
	"Wandering Merchant", "Warden Ysolde", "Forgemaster Brannoc", "Cantor Velith", "Elder Bramwyn",
	"Osric the Chandler", "Iselde Varrow", "Widow Hessa", "Veyra the Apothecary", "Ovidia the Egg Keeper", "Celebrant Ilwen"}
for _, name in ipairs(NPC_XML) do
	local fh = io.open("data/npc/" .. name .. ".xml", "r")
	check(fh ~= nil, "npc xml " .. name)
	if fh then
		local xml = fh:read("*a")
		fh:close()
		for key, value in xml:gmatch('<parameter key="message_(%w+)" value="([^"]*)"') do
			check(pt[value] ~= nil, name .. ".xml message_" .. key .. " without pt-BR: " .. value)
		end
	end
end
for _, f in ipairs({"loot_buyer.lua", "ascendant_oracle.lua", "material_broker.lua", "mordecai_ashwager.lua",
		"chaos_faction_npc.lua", "keeper_of_trials.lua", "wandering_merchant.lua", "osric_the_chandler.lua", "iselde_varrow.lua", "widow_hessa.lua", "veyra_the_apothecary.lua", "easter_keeper.lua",
		"aniversario_celebrant.lua"}) do
	local fh = io.open("data/npc/scripts/" .. f, "r")
	check(fh ~= nil, "npc script " .. f)
	if fh then
		local src = fh:read("*a")
		fh:close()
		check(src:find("ChaosI18n.npcMessages(npcHandler)", 1, true) ~= nil, f .. ": the XML lines in the player's language")
		for _, pre in ipairs({"[^%w_.:]t%(%s*cid,%s*", "[^%w_.:]t%(%s*player,%s*", "ChaosI18n%.text%(%s*lang,%s*"}) do
			for seg in src:gmatch(pre .. "([^\n]*\n?[^\n]*)") do
				for _, lit in ipairs(literals(seg)) do
					if lit:find("%a%a") then
						check(pt[lit] ~= nil, f .. ": no pt-BR for \"" .. lit .. "\"")
					end
				end
			end
		end
	end
end

-- ---------------------------------------------------------------- NPC scripts (their own Lua state: the stored language)
local npcP = newPlayer(9)
eq(I.langOf(npcP), "en", "an NPC reads English by default")
storages["9:" .. I.STORAGE] = 1
eq(I.langOf(npcP), "pt-BR", "and the stored language")
eq(I.npcText(npcP, "Your loss."), "Azar o seu.", "npcText")
Player = function(cid) return cid == 9 and npcP or nil end
eq(I.langOf(9), "pt-BR", "langOf a creature id")
local handler = {messages = {}, callbacks = {}}
function handler:getMessage(t) return self.messages[t] end
function handler:setMessage(t, v) self.messages[t] = v end
function handler:getCallback(t) return self.callbacks[t] end
function handler:setCallback(t, f) self.callbacks[t] = f end
MESSAGE_GREET, MESSAGE_FAREWELL, MESSAGE_WALKAWAY, MESSAGE_SENDTRADE = 1, 2, 3, 4
CALLBACK_GREET, CALLBACK_FAREWELL, CALLBACK_CREATURE_DISAPPEAR, CALLBACK_ONTRADEREQUEST = 11, 12, 13, 14
handler.messages[MESSAGE_GREET] = "Bring me more, |PLAYERNAME|."
handler.messages[MESSAGE_WALKAWAY] = "Your loss."
local oldGreet = 0
handler.callbacks[CALLBACK_GREET] = function(cid) oldGreet = oldGreet + 1 return false end
I.npcMessages(handler)
eq(handler.callbacks[CALLBACK_GREET](9), false, "the script's own greet callback still decides")
eq(oldGreet, 1, "and runs")
eq(handler.messages[MESSAGE_GREET], "Traga mais, |PLAYERNAME|.", "greet in pt-BR")
eq(handler.messages[MESSAGE_WALKAWAY], "Azar o seu.", "walk away in pt-BR")
eq(handler.callbacks[CALLBACK_FAREWELL](8), true, "no callback before: true")
eq(handler.messages[MESSAGE_GREET], "Bring me more, |PLAYERNAME|.", "another (unknown) player: English again")
Player = nil

-- a few converted texts end to end in pt-BR
dofile("data/scripts/chaos/ascension_quest_core.lua")
local Q = ChaosAscensionQuestCore
eq(Q.formatWait(600, "pt-BR"), "10 minutos", "ascension wait in pt-BR")
eq(Q.formatWait(600), "10 minutes", "and English by default")
check(Q.proofText(3, "pt-BR"):find("Você tem 3 de", 1, true) ~= nil, "the Proof text in pt-BR")
dofile("data/scripts/chaos/instance_limits_core.lua")
eq(ChaosInstanceLimitsCore.busyText("rifts", 240, 2, "pt-BR"),
	"Sem vaga livre em rifts. Tente de novo em ~4 min. Você é o 2º da fila: vai ser avisado quando uma vaga ficar livre.",
	"busy text in pt-BR")
dofile("data/scripts/chaos/shop_core.lua")
eq(ChaosShopCore.coinGiftProblem({perDay = 100}, {now = 0, amount = 101}, "pt-BR"),
	"Você pode presentear no máximo 100 Chaos Coins por dia (restam 100 hoje).", "a store refusal in pt-BR")

dofile("data/scripts/chaos/factions_core.lua")
local FK = ChaosFactionsCore
local lab = {lab = {"Deliver %s", {"3 Ember Shards"}, "5,000"}}
lab.label = FK.label(lab)
eq(lab.label, "Deliver 3 Ember Shards and 5,000 gold", "a delivery contract in English")
eq(FK.label(lab, "pt-BR"), "Entregue 3 Ember Shards e 5,000 de ouro", "and in pt-BR")
dofile("data/scripts/chaos/bestiary_core.lua")
eq(select(2, ChaosBestiaryCore.canAccept(nil, {}, {}, "pt-BR")), "Essa tarefa de caça não está no seu quadro.", "a kill task refusal in pt-BR")
dofile("data/scripts/chaos/rift_core.lua")
eq(ChaosRiftCore.atlasNote({density = 12, lives = 1}, "pt-BR"), "Atlas: +12% packs, +1 vida", "the atlas HUD note in pt-BR")
eq(ChaosRiftCore.atlasNote({density = 12, lives = 2}), "Atlas: +12% packs, +2 lives", "and in English")
dofile("data/scripts/chaos/achievements_core.lua")
eq(ChaosAchievementsCore.nameOf({name = "Blooded"}, "pt-BR"), "Batizado em Sangue", "an achievement name in pt-BR")
eq(ChaosAchievementsCore.nameOf({name = "Blooded"}), "Blooded", "and in English")
eq(select(1, ChaosAchievementsCore.toast({name = "Hardened", points = 10}, "", "pt-BR")), "Calejado", "the unlock toast title in pt-BR")
dofile("data/scripts/chaos/season_journey_core.lua")
do
	local JK = ChaosSeasonJourneyCore
	local jj = {chapters = {{key = "a", name = "First Embers", level = 0, text = "Face the heart of the fire.", objectives = {
		{key = "o1", text = "Reach level 100", stat = "level", target = 100}}, rewards = {{kind = "passxp", amount = 5},
		{kind = "look", id = 1, slot = "x", name = "Magma Monocle appearance"}}},
		{key = "b", name = "Ash and Iron", level = 150, objectives = {}}}, name = "The Ashen Pilgrimage"}
	local header, chapters = JK.view(jj, {level = 10, stats = {}, flags = {}, done = {}, claimed = {}}, {lang = "pt-BR"})
	eq(header.name, "A Peregrinação das Cinzas", "journey name in pt-BR")
	eq(chapters[1].name, "Primeiras Brasas", "chapter name in pt-BR")
	eq(chapters[1].objectives[1].text, "Chegue ao nível 100", "objective in pt-BR")
	eq(chapters[1].rewards[1].text, "5 de XP do passe", "pass XP reward in pt-BR")
	eq(chapters[1].rewards[2].text, "Aparência Magma Monocle", "appearance reward in pt-BR")
	eq(chapters[2].lockedWhy, "Termine Primeiras Brasas primeiro.", "locked reason in pt-BR")
	local h2, c2 = JK.view(jj, {level = 10, stats = {}, flags = {}, done = {}, claimed = {}}, {})
	eq(c2[2].lockedWhy, "Finish First Embers first.", "and in English")
end

-- Party Finder: the refusals of the core are keys the engine translates on display (O147)
dofile("data/scripts/chaos/party_finder_core.lua")
do
	local PK = ChaosPartyFinderCore or Chaos.partyFinderCore
	check(PK ~= nil and PK.reasons ~= nil, "party finder core is loaded")
	for k, text in pairs(PK and PK.reasons or {}) do
		check(pt[text] ~= nil, "party finder reason " .. k .. " has a pt-BR text")
	end
	for k, text in pairs(PK and PK.closeText or {}) do
		check(pt[text] ~= nil, "party finder close text " .. k .. " has a pt-BR text")
	end
	eq(I.text("pt-BR", "Leave your party first."), "Saia do seu grupo primeiro.", "a refusal in pt-BR")
	eq(I.text("en", "Leave your party first."), "Leave your party first.", "and in English")
end

-- Hideout: the refusals of hideout_core.lua are English keys hideout.lua translates when it sends them (O147)
do
	local fh = io.open("data/scripts/chaos/hideout_core.lua", "r")
	local src = fh:read("*a")
	fh:close()
	local n = 0
	for lit in src:gmatch('return [%w, ]-"([%u][^"\n]-%.)"') do
		if not lit:find("%.%.") and not lit:find("^%u%l+ %l+$") then
			n = n + 1
			check(pt[lit] ~= nil, "hideout_core refusal has a pt-BR text: " .. lit)
		end
	end
	check(n >= 15, "hideout_core refusals found (" .. n .. ")")
end

-- Town Portal: K.blockReason takes the translator (townportal.lua passes Chaos.t); the keys are in the table (O147)
dofile("data/scripts/chaos/townportal_core.lua")
dofile("data/scripts/chaos/mentor_core.lua")
do
	local TK = ChaosTownPortalCore
	local function T(key, ...) return I.text("pt-BR", key, ...) end
	eq(TK.blockReason({skull = true}, T), "Você não pode abrir um town portal com skull.", "portal refusal in pt-BR")
	eq(TK.blockReason({skull = true}), "You cannot open a town portal while you carry a skull.", "and in English")
	eq(TK.blockReason({cooldownLeft = 1}, T), "Seu Town Portal estará pronto de novo em 1 segundo.", "one second in pt-BR")
	eq(TK.blockReason({cooldownLeft = 7}, T), "Seu Town Portal estará pronto de novo em 7 segundos.", "seconds in pt-BR")
	eq(TK.blockReason({cooldownLeft = 7}), "Your Town Portal is ready again in 7 seconds.", "seconds in English")
	eq(TK.blockReason({instance = "a raid"}, T), "Você não pode abrir um town portal em a raid: saia pela saída própria.", "instance label")
	for _, f in ipairs({"casting", "tutorial", "noTown", "arena", "worldBoss", "siege", "rift", "dungeon", "tower", "hideout",
		"marches", "pzLocked", "skull", "pz"}) do
		local text = TK.blockReason({[f] = true})
		check(text ~= nil and pt[text] ~= nil, "town portal refusal " .. f .. " has a pt-BR text")
	end
end

-- the window of the mentor system: milestone names, shop texts, the bonus line and the refusal notes in pt-BR (view takes the language)
do
	local MC = ChaosMentorCore
	local mcfg = dofile("data/scripts/chaos/mentor_config.lua")
	for _, m in ipairs(mcfg.milestones) do check(pt[m.name] ~= nil, "mentor milestone without pt-BR: " .. m.name) end
	for _, o in ipairs(mcfg.shop) do check(pt[o.desc] ~= nil, "mentor shop text without pt-BR: " .. o.desc) end
	for _, t in pairs(MC.BONUS_TEXT) do check(pt[t] ~= nil, "mentor bonus text without pt-BR: " .. t) end
	local rows = MC.milestoneRows({}, mcfg, "pt-BR")
	eq(rows[1].name, "Nível 25", "milestone row in pt-BR")
	eq(rows[#rows].name, "Nível 200: formatura", "graduation row in pt-BR")
	eq(MC.milestoneRows({}, mcfg)[1].name, "Level 25", "milestone row in English")
	local v = MC.view({apprentice = {guid = 1, name = "A", bonus = false, bonusReason = "offline"}}, mcfg, 1000, "pt-BR")
	eq(v.apprentice.bonusText, "O seu mentor está offline.", "bonus note in pt-BR")
	eq(MC.view({apprentice = {guid = 1, name = "A", bonus = true}}, mcfg, 1000, "pt-BR").apprentice.bonusText,
		"Bônus ativo: +" .. v.rules.exp .. "% de experiência, " .. v.rules.dmg .. "% menos dano recebido.", "bonus line in pt-BR")
end

-- Ascended arenas, guild siege and charms: the texts their cores build take the language
do
	dofile("data/scripts/chaos/uber_core.lua")
	local U, ucfg = ChaosUberCore, dofile("data/scripts/chaos/uber_config.lua")
	local sang = U.kind(ucfg, "bloodmoon")
	local h = U.hud({def = sang, phase = 2, phases = 3, phaseName = "Blood Pools", left = 300, limit = 780, enraged = false,
		toEnrage = 200, lives = 3, livesMax = 3, boss = "alive", state = "running", hp = 55, adds = 0, waiting = 1}, "pt-BR")
	eq(h.notes[1], "Fase 2 de 3: Blood Pools", "uber HUD phase note") eq(h.notes[2], "Vida: 55%", "uber HUD health note")
	eq(h.notes[3], "Enrage em " .. U.clockText(200), "uber HUD enrage note") eq(h.notes[4], "1 no Ember Gate.", "uber HUD gate note")
	eq(U.hud({def = sang, phase = 1, phases = 3, left = 1, limit = 2, boss = "alive", state = "running", hp = 1}).notes[2],
		"Health: 1%", "uber HUD in English")
	check(U.partyNote(ucfg, sang, 3, "pt-BR"):find("^Grupo de 3: vida do chefe x"), "uber party note in pt-BR")
	dofile("data/scripts/chaos/siege_core.lua")
	local at = ChaosTimezone.time({year = 2026, month = 10, day = 24, hour = 20, min = 0})
	eq(ChaosSiege.whenText(at, "pt-BR"), "Sábado 20:00", "siege date in pt-BR")
	eq(ChaosSiege.whenText(at), "Saturday 20:00", "siege date in English")
	dofile("data/scripts/chaos/charms_core.lua")
	local CC, ccfg = ChaosCharmsCore, dofile("data/scripts/chaos/charms_config.lua")
	eq(CC.text(ccfg, "dmg_undead", 3, "pt-BR"), "Dano aumentado a Mortos-vivos +3%", "charm modifier in pt-BR")
	eq(CC.text(ccfg, "rifttime", 20, "pt-BR"), "Tempo do Rift +20 s", "charm text with its own format in pt-BR")
	eq(CC.text(ccfg, "lifeonkill", 8, "pt-BR"), "Vida ao Abater +8", "flat charm modifier in pt-BR")
	eq(CC.text(ccfg, "dmg_undead", 3), "Increased damage to Undead +3%", "charm modifier in English (O473: increased damage)")
	for _, u in pairs(ccfg.unlocks) do check(pt[u.text] ~= nil, "charm unlock without pt-BR: " .. u.text) end
	for _, def in ipairs(ccfg.pool) do check(pt[def.text or def.label] ~= nil, "charm modifier without pt-BR: " .. (def.text or def.label)) end
	for _, def in pairs(ccfg.extraKeys) do check(pt[def.label] ~= nil, "charm extra modifier without pt-BR: " .. def.label) end
	for _, u in pairs(ccfg.uniques) do check(pt[u.signatureText] ~= nil, "charm signature without pt-BR: " .. u.signatureText) end
end

-- loadouts and the loot filter: the texts their cores build take the language
do
	dofile("data/scripts/chaos/loadouts_core.lua")
	local LC = ChaosLoadoutsCore
	local rem = {{why = "unknown"}, {why = "unknown"}, {why = "class"}}
	eq(LC.refundText(rem, 1, "pt-BR"), "Devolvido de graça: 2 nós que saíram da árvore, 1 nó que a sua classe não pode ter, 1 ponto de Paragon acima do que você tem.", "refund text in pt-BR")
	eq(LC.refundText(rem, 0), "Refunded for free: 2 nodes that left the tree, 1 node your class cannot hold.", "refund text in English")
	dofile("data/scripts/chaos/lootfilter_core.lua")
	for _, p in ipairs(ChaosLootFilter.PRESETS or {}) do
		check(pt[p.name] ~= nil and pt[p.desc] ~= nil, "loot filter preset without pt-BR: " .. p.name)
	end
	for _, r in ipairs(ChaosLootFilter.RULES or {}) do check(pt[r.name] ~= nil, "loot filter rule without pt-BR: " .. r.name) end
end

-- raid: the journal of the window takes the language
do
	dofile("data/scripts/chaos/raid_core.lua")
	local RK, rcfg = ChaosRaidCore, dofile("data/scripts/chaos/raid_config.lua")
	local jp, je = RK.journal(rcfg, "pt-BR"), RK.journal(rcfg)
	check(jp[1].mech[2]:find("^Golpe Frontal: um cone"), "raid mechanic text in pt-BR")
	check(je[1].mech[2]:find("^Frontal Cleave: a cone"), "raid mechanic text in English")
	eq(jp[1].n, je[1].n, "raid boss name stays English")
	for _, b in ipairs(rcfg.bosses) do
		check(pt[b.intro] ~= nil and pt[b.roles] ~= nil, "raid journal text without pt-BR: " .. b.key)
		for _, ph in ipairs(b.phases) do check(pt[ph.name] ~= nil, "raid phase name without pt-BR: " .. ph.name) end
	end
end

-- round 5: class locks and ascension, party frame refusals, the bow refund and the buff texts take the language
do
	dofile("data/scripts/chaos/classes.lua")
	local CL = ChaosClasses
	local _, why = CL.ascensionFor(CL.migrationFor and 0 or 0, 1, "x", true, false, nil, "pt-BR")
	eq(why, "Sua vocação não tem ascensão.", "ascension refusal in pt-BR")
	_, why = CL.ascensionFor(0, 1, "x", true, false)
	eq(why, "Your vocation has no ascension.", "ascension refusal in English")
	eq(CL.migrationMessage("Druid", "Mystic", nil, true, "pt-BR"),
		"As classes foram refeitas: seu Druid agora é Mystic. Sua árvore passiva foi reiniciada de graça; distribua seus pontos de novo.",
		"migration message in pt-BR")
	dofile("data/scripts/chaos/class_unlocks_core.lua")
	local UK = ChaosClassUnlocksCore
	local ucfg = {table = "t", bypass = {minGroup = 4, minAccountType = 5}, login = {mode = "restrict"}, classes = {monk = {name = "Monk",
		vocations = {40}, locked = true, unlock = {store = {offer = "unlockM", cost = 500}, level = {min = 100}}}}}
	check(UK.lockMessage("monk", ucfg, "pt-BR"):find("^A classe Monk está bloqueada nesta conta%. Para jogar com ela, chegue ao nível 100 com qualquer personagem da sua conta, ou compre o desbloqueio de Monk na loja"),
		"class lock in pt-BR")
	check(UK.lockMessage("monk", ucfg):find("^The Monk is locked on this account%. To play it, reach level 100 with any character of your account, or buy the Monk unlock"), "class lock in English")
	dofile("data/scripts/chaos/partyframes_core.lua")
	local PF = ChaosPartyFramesCore or ChaosPartyFrames
	if PF and PF.canInvite then
		local _, r = PF.canInvite(1, nil, "Zed", nil, 5)
		eq(ChaosI18n.translate("pt-BR", r), "Não há nenhum jogador chamado Zed online.", "party invite refusal in pt-BR")
	end
	dofile("data/lib/chaos_archery_core.lua")
	check(ChaosArchery and ChaosArchery.refundText(2, 10, "pt-BR"):find("^Arcos e bestas não precisam mais de munição: 2 flechas"), "bow refund in pt-BR")
	eq(ChaosI18n.translate("pt-BR", "Experience from monsters is increased for everyone."),
		"A experiência dos monstros está maior para todos.", "buff description in pt-BR")
	eq(ChaosI18n.translate("pt-BR", "Each stack: +5% damage (up to 3 stacks). A stack fades 8 s after the kill."),
		"Cada acúmulo: +5% de dano (até 3 acúmulos). Um acúmulo some 8 s depois da morte.", "buff description with numbers in pt-BR")
end

-- round 8: the descriptions scripts write (rift key and coffer, charms, cursed chest, Memorial, faction offers, store offers),
-- the party loot line and the voices of our own monster scripts
do
	dofile("data/scripts/chaos/itemdesc_i18n_core.lua")
	local D = ChaosItemDescI18n
	local function trp(t)
		return I.translate("pt-BR", t)
	end
	-- the sentences of a text that have no pt-BR (a sentence counts as known when it changes)
	local function left(text)
		local out = {}
		for i, part in ipairs(D.split(text)) do
			if i % 2 == 1 and part:find("%a") and D.translate(part, trp) == part and pt[(D.normalize((part:gsub("%.$", ""))))] == nil then
				out[#out + 1] = part -- no change and no entry (a name kept in English has an entry that equals its key)
			end
		end
		return out
	end
	local function full(text, label)
		local l = left(text)
		check(#l == 0, label .. ": no pt-BR for \"" .. tostring(l[1]) .. "\"")
	end

	-- rift key: every modifier at both ends of its range, the labels, the rewards and the opening sentences
	local rcfg = dofile("data/scripts/chaos/rift_config.lua")
	local RC = ChaosRiftCore
	local nMods = 0
	for _, d in ipairs(rcfg.mods) do
		for _, v in ipairs({d.range[1], d.range[2]}) do
			local m = RC.modText(rcfg, {key = d.key, value = v})
			local text = "Modifiers: " .. m .. " (II)."
			local out = D.translate(text, trp)
			check(out ~= text and not out:find(m, 1, true), "rift modifier in pt-BR: " .. d.key .. " " .. v)
			nMods = nMods + 1
		end
	end
	check(nMods >= 60, "the rift modifiers are checked (" .. nMods .. ")")
	local key = {tier = 3, mods = {{key = rcfg.mods[1].key, value = rcfg.mods[1].tiers[2]}, {key = rcfg.mods[2].key, value = rcfg.mods[2].tiers[1]}}}
	local d = RC.describe(rcfg, key)
	full(d, "rift key text")
	check(D.translate(d, trp):find("^Modificadores: Monstros têm %+45%% de vida %(II%); Monstros causam %+20%% de dano %(I%)%. Recompensas:"),
		"rift key text in pt-BR: " .. D.translate(d, trp))
	full(RC.describe(rcfg, {tier = 1, mods = {}}), "rift key without modifiers")
	check(D.translate(RC.describe(rcfg, {tier = 1, mods = {}}), trp):find("^Modificadores: nenhum%. Recompensas: normais%. Abre um rift de tier 1"),
		"rift key without modifiers in pt-BR")
	-- the omen key, the rift chests and the coffer (the texts rift.lua writes)
	for _, t in ipairs({"It hums with the name Ghorak. Opens the Ember guardian's arena (level 150+, 20 minutes). Use it in a protection zone; your party within 8 sqm comes along.",
			"The guardian's hoard. Every finisher may open it once.", "The spoils of the rift. Every finisher may open it once.",
			"A coffer sealed by the rift. Breaking the seal wakes its guards.", "The seal is broken. Its spoils are free for the taking."}) do
		full(t, "rift text")
	end
	eq(D.translate("It hums with the name Ghorak. Opens the Ember guardian's arena (level 150+, 20 minutes). Use it in a protection zone; your party within 8 sqm comes along.", trp),
		"Ele zumbe com o nome Ghorak. Abre a arena do guardião Ember (nível 150+, 20 minutos). Use numa zona de proteção; o seu grupo num raio de 8 sqm vai junto.",
		"the omen key text keeps every sentence")

	-- cursed chest
	local ccfg = dofile("data/scripts/chaos/cursedchest_config.lua")
	full(ccfg.chest.description, "cursed chest")
	full("The curse is lifted. Use it to take your share.", "cursed chest opened")

	-- charms: every effect, every unique, the header and the closing sentence
	local chcfg = dofile("data/scripts/chaos/charms_config.lua")
	dofile("data/scripts/chaos/charms_core.lua")
	local CC = ChaosCharmsCore
	local nCh = 0
	for _, def in ipairs(chcfg.pool) do
		full(table.concat(CC.describe(chcfg, {shape = "small", rarity = 1, ilvl = 10, mods = {{key = def.key, value = 3}}}), " "), "charm " .. def.key)
		nCh = nCh + 1
	end
	for k in pairs(chcfg.extraKeys or {}) do
		full(table.concat(CC.describe(chcfg, {shape = "small", rarity = 1, ilvl = 10, mods = {{key = k, value = 3}}}), " "), "charm " .. k)
	end
	for k, u in pairs(chcfg.uniques) do
		full(table.concat(CC.describe(chcfg, {unique = k, shape = u.shape, ilvl = 1, mods = {}}), " "), "unique charm " .. k)
		nCh = nCh + 1
	end
	check(nCh >= 20, "the charms are checked (" .. nCh .. ")")
	eq(D.translate("Radiant, item level 12, 2x2 cells. Increased damage to Dragons +3%. Place it in your charm grid (Hero > Charms).", trp),
		"Radiant, nível de item 12, 2x2 células. Dano aumentado a Dragões +3%. Coloque na sua grade de charms (Personagem > Charms).", "a charm look in pt-BR")

	-- faction offers: the gear line, the aura and the mount, the recipe gold
	eq(D.translate("Issued by the quartermaster of Veiled Choir. Item Level: 5.", trp), "Emitido pelo intendente de Veiled Choir. Nível do item: 5.",
		"faction gear description")
	for _, t in ipairs({"The faction tabard: an aura around your character.", "A faction mount, yours for good.", "%s gold"}) do
		check(pt[t] ~= nil, "faction offer text: " .. t)
	end

	-- the Memorial plaza: the texts in each language
	dofile("data/scripts/chaos/memorial_core.lua")
	local MC = ChaosMemorialCore
	local t0 = ChaosTimezone.time({year = 2026, month = 11, day = 14, hour = 12})
	local grp = {title = "Ashen Sepulchre", names = {"Vexa", "Mira"}, hidden = 2, at = t0}
	eq(MC.firstText(grp, "Season of Ash", "pt-BR"),
		"Uma estátua guardiã. Primeiro do reino em Season of Ash: Ashen Sepulchre, derrotado por Vexa, Mira e 2 outros em 14 Nov 2026.", "statue in pt-BR")
	eq(MC.firstText(grp, "Season of Ash"), "A guardian statue. Realm first of Season of Ash: Ashen Sepulchre, slain by Vexa, Mira and 2 others on 14 Nov 2026.",
		"statue in English")
	eq(MC.dateText(ChaosTimezone.time({year = 2026, month = 10, day = 3, hour = 12}), "pt-BR"), "3 Out 2026", "date in pt-BR")
	eq(MC.recordText({shown = false, title = "Fastest clear", detail = "3:21", at = t0}, "Season of Ash", "pt-BR"),
		"Uma estátua. Recorde de Season of Ash em Fastest clear: 3:21, um herói que mantém o nome em segredo. Estabelecido em 14 Nov 2026.", "record in pt-BR")
	eq(MC.fallenText({name = "High", level = 300, class = "Ranger", detail = "killed by a dragon lord", at = t0}, "Season of Ash", "pt-BR"),
		"Uma pedra memorial. Aqui jaz High, nível 300 de Ranger, killed by a dragon lord em 14 Nov 2026. Caiu no Hardcore, Season of Ash.", "fallen in pt-BR")
	eq(MC.stoneText("Season of Ash", {first = 1, record = 2, fallen = 3}, 2, 4, 600, "pt-BR"),
		"O Ember Memorial, Season of Ash. 1 primeiro do reino, 2 recordes e 3 dos caídos são lembrados aqui. As estátuas giram a cada 10 minutos (página 2 de 4). Temporadas passadas: a página do Memorial no site.",
		"stone in pt-BR")

	-- store offers: every description of the store config, sentence by sentence
	local count = 0
	local mt = getmetatable(_G)
	setmetatable(_G, {__index = function(t, k)
		if type(k) == "string" and k:match("^[A-Z_0-9]+$") then
			count = count + 1
			rawset(t, k, count)
			return count
		end
	end})
	local okShop, shopCfg = pcall(dofile, "data/scripts/chaos/shop_config.lua")
	setmetatable(_G, mt)
	check(okShop, "shop_config.lua loads: " .. tostring(shopCfg))
	if okShop then
		local seen, n = {}, 0
		local function walk(t, depth)
			if depth > 8 then
				return
			end
			for k, v in pairs(t) do
				if k == "description" and type(v) == "string" and not seen[v] then
					seen[v] = true
					n = n + 1
					full(v, "store offer")
				elseif type(v) == "table" then
					walk(v, depth + 1)
				end
			end
		end
		walk(shopCfg, 0)
		check(n >= 400, "the store descriptions are checked (" .. n .. ")")
	end
	for _, t in ipairs({"Owned. Then use it in System > Services, in a protection zone.", "Wings for every outfit, yours for good.",
			"An aura around your character, yours for good.", "You own 2 of its parts: they are left out of the price.", "+30 days of Chaos Pact."}) do
		full(t, "store text")
	end
	eq(D.translate("Use the chest to get a melee training weapon with 500 charges. Trains melee. Warrior, Thief and Templar lines.", trp),
		"Use o baú para receber uma arma de treino corpo a corpo com 500 cargas. Treina melee. Linhas Guerreiro, Gatuno e Templário.", "a store description")

	-- the party loot line: each member reads it in own language, all English is the one broadcast
	local lootMsgs = {}
	local function member(id, lang)
		local m = newPlayer(id)
		if lang == "pt-BR" then
			m:setStorageValue(I.STORAGE, 1)
		end
		function m:sendTextMessage(t, text) lootMsgs[#lootMsgs + 1] = {id = id, type = t, text = text} end
		return m
	end
	local broadcastLoot
	local function party(leader, others)
		return {getLeader = function() return leader end, getMembers = function() return others end,
			broadcastPartyLoot = function(_, text) broadcastLoot = text end}
	end
	local pEn, pPt = member(801), member(802, "pt-BR")
	local msgText = I.msg("%s hoard: %s", "Treasure Goblin", "120 gold coins")
	eq(Chaos.partyMessage(party(pEn, {pPt}), 7, msgText), "Treasure Goblin hoard: 120 gold coins", "party message returns English")
	eq(#lootMsgs, 2, "party message: one line per member")
	eq(lootMsgs[1].text, "Treasure Goblin hoard: 120 gold coins", "party message: English member")
	eq(lootMsgs[2].text, "Tesouro de Treasure Goblin: 120 gold coins", "party message: pt-BR member")
	eq(lootMsgs[1].type, 7, "party message: the message type")
	lootMsgs, broadcastLoot = {}, nil
	Chaos.partyMessage(party(pEn, {member(803)}), 7, msgText)
	eq(broadcastLoot, "Treasure Goblin hoard: 120 gold coins", "party message: all English is the party broadcast")
	eq(#lootMsgs, 0, "party message: nothing sent one by one")
	eq(Chaos.partyMessage(party(pPt, {}), 7, "%s hoard: %s", "Gem Goblin", "x"), "Gem Goblin hoard: x", "party message with a key and arguments")
	eq(lootMsgs[1].text, "Tesouro de Gem Goblin: x", "party message with a key: pt-BR")

	-- voices of our own monster scripts (Chaos.yell): the goblin taunts and the Monk stun shout
	local gcfg = dofile("data/scripts/chaos/treasure_goblin_config.lua")
	local voices = {gcfg.appearLine, gcfg.escapeLine, "Stunned!"}
	for _, t in ipairs(gcfg.taunts) do
		voices[#voices + 1] = t
	end
	for _, t in ipairs(voices) do
		check(pt[t] ~= nil, "monster voice without pt-BR: " .. t)
	end
	local said = {}
	local creature = {say = function(_, text, ty, ghost, who) said[#said + 1] = {text = text, who = who and who.id} end,
		getPosition = function() return {} end}
	Game.getSpectators = function() return {pEn, pPt} end
	TALKTYPE_MONSTER_YELL, TALKTYPE_MONSTER_SAY = 1, 2
	Chaos.yell(creature, "Mine! All mine!", TALKTYPE_MONSTER_SAY)
	eq(said[1] and said[1].text, "Mine! All mine!", "goblin taunt: English listener")
	eq(said[2] and said[2].text, "Meu! Tudo meu!", "goblin taunt: pt-BR listener")
end

-- the Recipe Cube (O870): every modifier line an essence or a recipe can roll (the key of each affix of
-- ChaosCrafting.affixes(), ChaosCraftCube.modLineKeys) and the parts of its result line have a pt-BR entry; the result
-- line comes out in pt-BR piece by piece
do
	local savedItemType = ItemType
	ItemType = ItemType or function(id)
		return {getId = function() return id end, getClientId = function() return id end, getName = function() return "" end,
			isContainer = function() return false end, isStackable = function() return false end,
			getWeaponType = function() return 0 end, getSlotPosition = function() return 0 end,
			getArmor = function() return 0 end, getAttack = function() return 0 end, getDefense = function() return 0 end,
			getHitChance = function() return 0 end, getElementDamage = function() return 0 end,
			getAbilities = function() return {} end}
	end
	dofile("data/lib/chaos_crafting.lua")
	dofile("data/scripts/chaos/craftcube_core.lua")
	local K = ChaosCraftCube
	local keys = K.modLineKeys()
	check(#keys >= 100, "Recipe Cube: the affix lines are listed (" .. #keys .. ")")
	for _, key in ipairs(K.TEXT_KEYS) do
		check(pt[key] ~= nil, "Recipe Cube result part without pt-BR: " .. key)
	end
	for _, key in ipairs(keys) do
		check(pt[key] ~= nil, "Recipe Cube modifier line without pt-BR: " .. key)
	end
	local M = ChaosItemMods
	local lines = {
		{group = "chaos", chaosKey = "lifeleechw", label = M.byKey.lifeleechw.label, value = 4, tier = 3, side = "suffix"},
		{group = "chaos", chaosKey = "maxlife", label = M.byKey.maxlife.label, value = 120, tier = 5, side = "prefix", bound = true},
		{group = "absorb", label = "Fire", value = 5, tier = 2, side = "suffix"}
	}
	local function inPt(key, ...)
		return ChaosI18n.text("pt-BR", key, ...)
	end
	local text = K.resultText({name = "magic sword", rarity = 4, mod = lines[1], mods = lines}, inPt)
	check(text:find("Roubo de vida com arma +0.4% (T3)", 1, true) ~= nil, "Recipe Cube result: the guaranteed line in pt-BR: " .. text)
	check(text:find("Prefixos: Vida máxima +120 (T5, vinculado)", 1, true) ~= nil, "Recipe Cube result: a prefix in pt-BR: " .. text)
	check(text:find("magic sword agora é Raro com", 1, true) == 1, "Recipe Cube result: the sentence in pt-BR: " .. text)
	ItemType = savedItemType
end

-- ---------------------------------------------------------------- boss names in pt-BR (O1045)
do
	local BI = ChaosI18n
	check(type(BI.bossNames) == "table" and BI.bossNames["the well ghoul"] == "O Carniçal do Poço", "boss names loaded")
	eq(BI.bossName("pt-BR", "The Well Ghoul"), "O Carniçal do Poço", "boss name in pt-BR")
	eq(BI.bossName("pt-BR", "Malgrath, the Drowned Crown"), "Malgrath, a Coroa Afogada", "epithet translated")
	eq(BI.bossName("en", "The Well Ghoul"), "The Well Ghoul", "English keeps the name")
	eq(BI.bossName("pt-BR", "Rat"), "Rat", "not a boss: kept")
	BI.strings["pt-BR"]["Test O1045: %s has been slain by %s!"] = "Teste O1045: %s foi derrotado por %s!"
	eq(BI.text("pt-BR", "Test O1045: %s has been slain by %s!", "The Well Ghoul", "Ana"),
		"Teste O1045: O Carniçal do Poço foi derrotado por Ana!", "a boss argument of a pt-BR text")
	eq(BI.text("en", "Test O1045: %s has been slain by %s!", "The Well Ghoul", "Ana"),
		"Test O1045: The Well Ghoul has been slain by Ana!", "English text keeps the English name")
	eq(BI.text("pt-BR", "Test O1045: %s has %d lives", "The Rotmother", 3), "Test O1045: A Mãe da Podridão has 3 lives",
		"no translation yet: the pt-BR name in the English line")
	BI.resetMatchers()
	eq(BI.translate("pt-BR", "Test O1045: Grael has been slain by Ana!"), "Teste O1045: Grael foi derrotado por Ana!",
		"a formatted text: a proper name stays")
	eq(BI.translate("pt-BR", "Test O1045: Vharok the Blood Colossus has been slain by Ana!"),
		"Teste O1045: Vharok, o Colosso de Sangue foi derrotado por Ana!", "a formatted text: the capture swapped")
	BI.strings["pt-BR"]["Test O1045: %s has been slain by %s!"] = nil
	BI.resetMatchers()
end

print(string.format("i18n_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
