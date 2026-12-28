-- O1038: Warden Ysolde on a campaign map (data/npc/scripts/chaos_faction_npc.lua, the NPC's own Lua state): the main quest
-- rests there (state -1), so "quest" / "oath" / "missão" names the act the character is on (campaign_config.lua quests.talk,
-- by the first act bit not set), in English and pt-BR (i18n_strings.lua), then the tracker hint; a finished campaign hears
-- talkDone; a character with no campaign progress hears the main quest's own greeting. Run from server/: luajit and lua5.3.
local count, failures = 0, 0
local function check(cond, what)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL: " .. tostring(what))
	end
end

local said = {}
local handler = {}
function handler:say(text) said[#said + 1] = text end
function handler:isFocused() return true end
function handler:setCallback(cb, f) self[cb] = f end
function handler:getCallback(cb) return self[cb] end
function handler:getMessage() return nil end
function handler:setMessage() end
function handler:addModule() end
function handler:onCreatureAppear() end
KeywordHandler = {new = function() return {} end}
NpcHandler = {new = function() return handler end}
NpcSystem = {parseParameters = function() end}
FocusModule = {new = function() return {} end}
CALLBACK_MESSAGE_DEFAULT, CALLBACK_GREET, CALLBACK_FAREWELL, CALLBACK_CREATURE_DISAPPEAR, CALLBACK_ONTRADEREQUEST = 1, 2, 3, 4, 5
MESSAGE_GREET, MESSAGE_FAREWELL, MESSAGE_WALKAWAY, MESSAGE_SENDTRADE = 1, 2, 3, 4
FACTION_KEY = "vigil"

local byCid = {}
Player = function(cid) return byCid[cid] end
local function newPlayer(cid, lang)
	local p = {store = {}}
	function p:getStorageValue(k) return self.store[k] or -1 end
	function p:setStorageValue(k, v) self.store[k] = v end
	function p:getLevel() return 50 end
	function p:getId() return cid end
	byCid[cid] = p
	dofile("data/scripts/chaos/i18n_core.lua")
	if lang == "pt-BR" then
		p.store[ChaosI18n.STORAGE] = 1
	end
	return p
end

dofile("data/npc/scripts/chaos_faction_npc.lua")
local say = handler[CALLBACK_MESSAGE_DEFAULT]
check(type(say) == "function", "the NPC's say callback")
local cc = dofile("data/scripts/chaos/campaign_config.lua")
local st, q = cc.storage, cc.quests

local function ask(p, cid, msg)
	said = {}
	check(say(cid, 1, msg) == true, "Ysolde answers " .. msg)
	return said
end

local en = newPlayer(1, "en")
en.store[st.base + st.step] = 1
local out = ask(en, 1, "quest")
check(out[1] == q.talk[1], "the prologue's line: " .. tostring(out[1]))
check(out[2] == q.talkHint, "then the tracker hint")
en.store[st.base + st.acts] = 1 + 2
out = ask(en, 1, "oath")
check(out[1] == q.talk[3], "acts 1 and 2 done: the third act's line")
en.store[st.base + st.finished] = 1
out = ask(en, 1, "quest")
check(out[1] == q.talkDone and #out == 1, "a finished campaign: talkDone")
check(#q.talk >= 7, "a line an act place (7): " .. #q.talk)

local pt = newPlayer(2, "pt-BR")
pt.store[st.base + st.step] = 2
out = ask(pt, 2, "missão")
check(out[1] ~= q.talk[1] and out[1] == ChaosI18n.text("pt-BR", q.talk[1]), "pt-BR line of the prologue: " .. tostring(out[1]))
check(out[2] == ChaosI18n.text("pt-BR", q.talkHint) and out[2] ~= q.talkHint, "pt-BR hint")
for i, line in ipairs(q.talk) do
	check(ChaosI18n.text("pt-BR", line) ~= line, "pt-BR of act line " .. i)
end
check(ChaosI18n.text("pt-BR", q.talkDone) ~= q.talkDone, "pt-BR of talkDone")

local fresh = newPlayer(3, "en")
out = ask(fresh, 3, "quest")
local mq = dofile("data/scripts/chaos/mainquest_config.lua")
check(out[1] ~= q.talk[1], "no campaign progress: the main quest's greeting, not an act line")
check(out[1] ~= nil and out[1]:find(mq.ysolde.greet.en:sub(1, 12), 1, true) ~= nil, "the main quest greeting: " .. tostring(out[1]))

-- ---------------------------------------------------------------- O1193: the quest first
do
	dofile("data/scripts/chaos/campaign_core.lua")
	local K = ChaosCampaignCore
	local function zone(id, act, lo, hi, x, boss)
		return {id = id, name = id, act = act, hub = "brenmoor", level = {lo, hi}, start = {x + 5, 40005, 7},
			boss = boss and {name = boss, room = {x + 30, 40010, x + 40, 40020, 7}, at = {x + 35, 40015, 7}} or nil,
			copies = {{copy = 0, area = id, dx = 0, dy = 0, box = {x, 40000, x + 49, 40039}, start = {x + 5, 40005, 7}, cap = 50}}}
	end
	local idx, err = K.index({schema = "chaos-campaign/1", world = "w", name = "W", gate_block = {47110, 47129},
		acts = {{id = "prologo", name = "Prólogo", cont = "terra", city = "brenmoor", zones = {"Campos", "Fundo"}}},
		zones = {zone("Campos", "prologo", 1, 5, 40000), zone("Fundo", "prologo", 60, 70, 40100, "The Well Ghoul")},
		gates = {}, cities = {{id = "brenmoor", name = "Brenmoor", act = "prologo", cont = "terra", temple = {40050, 40500, 7}, town = 1,
			npcs = {{name = "Warden Ysolde", kind = "quest", pos = {40052, 40500, 7}}}}}}, cc)
	check(idx ~= nil, "the small campaign: " .. tostring(err))
	ItemType = function(id) return {getName = function() return "item" .. id end} end
	local p = newPlayer(4, "en")
	local function brief(step, kills)
		p.store[st.base + st.step], p.store[st.base + st.kills] = step, kills
		return CampaignBrief(p, idx)
	end
	local steps = K.questSteps(idx, idx.acts[1], q)
	local shift = steps[1].kind == "talk" and 1 or 0
	local b = brief(1, 0)
	check(b[1] == "Prologue: go to Campos (level 1 to 5) and slay 30 monsters there. You have 0.", "a new character hears where and what: " .. tostring(b[1]))
	check(b[2]:find("^When the act is done you win [%d,]+ gold and 1x item29851, "), "and what it wins: " .. tostring(b[2]))
	check(brief(1 + shift, 12)[1]:find("You have 12.", 1, true), "the count of the open kill step")
	check(brief(2 + shift, 0)[1] == "Prologue: reach level 60 first. Hunt in Campos." or brief(2 + shift, 0)[1] == "Prologue: reach level 60 first.",
		"below the level: hunt first: " .. brief(2 + shift, 0)[1])
	p.getLevel = function() return 65 end
	check(brief(2 + shift, 0)[1] == "Prologue: go to Fundo (level 60 to 70) and find its last room.", brief(2 + shift, 0)[1])
	check(brief(3 + shift, 0)[1] == "Prologue: defeat the Well Ghoul, the boss at the end of the act."
		or brief(3 + shift, 0)[1] == "Prologue: defeat The Well Ghoul, the boss at the end of the act.", brief(3 + shift, 0)[1])
	p.store[ChaosI18n.STORAGE] = 1
	local pb = brief(1 + shift, 3)
	check(pb[1] == "Prólogo: vá até Campos (nível 1 a 5) e derrote 30 monstros lá. Você já tem 3.", pb[1])
	check(pb[2]:find("^Ao terminar o ato você ganha"), pb[2])
	p.store[st.base + st.finished] = 1
	check(CampaignBrief(p, idx) == nil, "a finished campaign has no step")
	for name, line in pairs(q.brief) do
		check(ChaosI18n.text("pt-BR", line) ~= line, "pt-BR of quests.brief." .. name)
	end
	-- the greeting carries the step
	local realBrief, set = CampaignBrief, nil
	CampaignBrief = function() return {"STEP", "PAY"} end
	handler.setMessage = function(_, _, text) set = text end
	handler[CALLBACK_GREET](4)
	check(set and set:find("STEP PAY", 1, true) and set:find("{contratos}", 1, true) and set:find("|PLAYERNAME|", 1, true), "the greeting: " .. tostring(set))
	CampaignBrief = realBrief
end

print(string.format("campaign_npc_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
