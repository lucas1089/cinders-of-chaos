-- Run from the server/ folder: luajit tests/world_npc_test.lua (and lua5.3; CI runs both)
-- The NPCs of a generated world (O860, server/tools/world_gen.py; tools/areaplan/world/lua/world_npc.lua, written to
-- <out>/npc/scripts/chaos_world_npc.lua): what each role understands in English and pt-BR (ChaosWorldNpc.answer), and
-- the engine glue on a mocked NPC library: the priest heals out of a fight only (two-argument heal), the banker opens
-- the bank window, the travel NPC asks, takes the fare and moves the player to the other temple, never in a fight, the
-- greeting in the player's language.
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

local LIB = "tools/areaplan/world/lua/world_npc.lua"
dofile(LIB)
local W = ChaosWorldNpc

-- ---- the pure part
check(W.word("yes please", {"yes"}) and not W.word("i know", {"no"}) and not W.word("simple", {"sim"}),
	"whole words only for the short answers")
eq(W.pick({en = "a", pt = "b"}, "pt"), "b", "pick the pt-BR line")
eq(W.pick("plain", "pt"), "plain", "a plain string stands for both")

local temple = {role = "temple", continent = "Terra", job = {en = "I keep the altar.", pt = "Eu guardo o altar."}}
local t, a = W.answer(temple, "heal me", {}, "en")
check(t == nil and a and a.kind == "heal", "the priest heals")
t, a = W.answer(temple, "pode me curar?", {}, "pt")
check(a and a.kind == "heal", "the priest heals in pt-BR")
t = W.answer(temple, "job", {}, "pt")
eq(t, "Eu guardo o altar.", "the job in pt-BR")
t = W.answer(temple, "town", {}, "en")
check(t and t:find("Terra", 1, true), "the priest names the town")
t, a = W.answer(temple, "dragons", {}, "en")
check(t == nil and a == nil, "an unknown word gets no answer (the library's default)")

local banker = {role = "banker", job = "bank"}
t, a = W.answer(banker, "open my account", {}, "en")
eq(a and a.kind, "bank", "the banker opens the window")
t, a = W.answer(banker, "saldo", {}, "pt")
eq(a and a.kind, "balance", "the banker tells the balance")

local dest = {name = "Inferno", id = "inferno", words = {"inferno"}, x = 3000, y = 2000, z = 7}
local travel = {role = "travel", cost = 0, destinations = {dest}, job = "travel"}
local st = {}
t, a = W.answer(travel, "inferno", st, "en")
check(t and t:find("{Inferno}", 1, true) and st.pending == dest and a == nil, "the travel NPC asks first")
t, a = W.answer(travel, "yes", st, "en")
check(a and a.kind == "travel" and a.to == dest and st.pending == nil, "yes: the passage")
W.answer(travel, "inferno", st, "pt")
t, a = W.answer(travel, "não", st, "pt")
check(a == nil and st.pending == nil and t:find("estrada", 1, true), "no: the passage is called off")
t = W.answer(travel, "travel", {}, "en")
check(t and t:find("{Inferno}", 1, true), "the travel NPC names the temples")
t = W.answer({role = "travel", destinations = {}}, "travel", {}, "en")
check(t and t:find("No road", 1, true), "one continent: no road leaves")
t = W.answer({role = "travel", cost = 120, destinations = {dest}}, "inferno", {}, "pt")
check(t and t:find("120", 1, true), "the fare is named")

local keeper = {role = "tproom", hunts = {{name = "Terra Hunt 1", level = {8, 30}}, {name = "Terra Hunt 2", level = {30, 60}}},
	quest = "The Rootbound Cache", hall = "Terra Hall"}
t = W.answer(keeper, "hunts", {}, "en")
check(t and t:find("{Terra Hunt 1} (8-30)", 1, true) and t:find("{Terra Hunt 2} (30-60)", 1, true), "the keeper names every hunt")
t = W.answer(keeper, "terra hunt 2", {}, "pt")
check(t and t:find("30 a 60", 1, true), "one hunt and its levels, pt-BR")
t = W.answer(keeper, "quest", {}, "en")
check(t and t:find("Rootbound", 1, true), "the keeper tells of the quest")
t = W.answer(keeper, "salão", {}, "pt")
check(t and t:find("Terra Hall", 1, true), "the keeper tells of the hall")

-- O1216: the world keeps its places in pt-BR; an English reader hears the English names (owner 2026-12-28: "This is the
-- temple of Acampamento de Brenmoor")
eq(W.places("Acampamento de Brenmoor", "en"), "Acampamento de Brenmoor", "no language table: the text as it came")
dofile("data/scripts/chaos/i18n_core.lua")
local camp = {role = "temple", continent = "Acampamento de Brenmoor",
	job = {en = "I keep the altar of Acampamento de Brenmoor.", pt = "Eu guardo o altar de Acampamento de Brenmoor."},
	greet = {en = "I am the priest of Acampamento de Brenmoor.", pt = "Sou o sacerdote de Acampamento de Brenmoor."}}
eq(W.answer(camp, "town", {}, "en"), "This is the temple of Brenmoor Camp. Those who fall here wake at this altar.",
	"the temple names the town in English")
eq(W.answer(camp, "cidade", {}, "pt"),
	"Este é o templo de Acampamento de Brenmoor. Quem cai aqui desperta neste altar.", "and in pt-BR as before")
eq(W.answer(camp, "job", {}, "en"), "I keep the altar of Brenmoor Camp.", "the job in English")
local fields = {role = "tproom", hunts = {{name = "Campos de Varn", level = {15, 35}}}}
for _, asked in ipairs({"varn's fields", "campos de varn"}) do
	t = W.answer(fields, asked, {}, "en")
	check(t and t:find("Varn's Fields", 1, true), "a hunt answers to both names: " .. asked)
end
local ferry = {role = "travel", destinations = {{name = "Acampamento de Brenmoor", x = 1, y = 1, z = 7}}}
t = W.answer(ferry, "brenmoor camp", {}, "en")
check(t and t:find("{Brenmoor Camp}", 1, true), "a passage asked by its English name")

local guide = {role = "guide"}
for _, w in ipairs({"bank", "shop", "travel", "quest", "hunt", "banco", "loja", "missão", "caça"}) do
	local g = W.answer(guide, w, {}, w:find("[^%w]") and "pt" or "en")
	check(type(g) == "string" and #g > 10, "the guide answers " .. w)
end

-- ---- the engine glue on a mocked NPC library
local CONST = 0
setmetatable(_G, {__index = function(tbl, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then
		CONST = CONST + 1
		rawset(tbl, k, CONST)
		return CONST
	end
end})
local said, messages, callbacks = {}, {}, {}
KeywordHandler = {new = function() return {} end}
NpcSystem = {parseParameters = function() end}
FocusModule = {new = function() return {} end}
NpcHandler = {new = function()
	local h = {}
	function h:setCallback(cb, fn) callbacks[cb] = fn end
	function h:setMessage(k, v) messages[k] = v end
	function h:say(text) said[#said + 1] = text end
	function h:isFocused() return true end
	function h:addModule() end
	return h
end}
ChaosNpcFocus = {hears = function() return true end}
local healed = {}
Chaos = {heal = function(p, n) healed[#healed + 1] = n end}
local moved, effects = nil, 0
Position = function(x, y, z) return {x = x, y = y, z = z, sendMagicEffect = function() effects = effects + 1 end} end
local function mkPlayer(opts)
	local p = {storage = {[7101830] = opts.pt and 1 or -1}, hp = opts.hp or 50, money = opts.money or 0}
	function p:getStorageValue(k) return self.storage[k] or -1 end
	function p:isPzLocked() return opts.fight or false end
	function p:getMaxHealth() return 100 end
	function p:getHealth() return self.hp end
	function p:getPosition() return Position(1, 1, 7) end
	function p:teleportTo(to) moved = to end
	function p:removeMoney(n)
		if self.money < n then return false end
		self.money = self.money - n
		return true
	end
	function p:getBankBalance() return 777 end
	return p
end
local current
Player = function() return current end

local function load(npc)
	said, messages, callbacks = {}, {}, {}
	WORLD_NPC = npc
	dofile(LIB)
	return callbacks[CALLBACK_MESSAGE_DEFAULT], callbacks[CALLBACK_GREET]
end
local function say(cb, msg)
	said = {}
	cb(1, 1, msg)
	return said[#said]
end

local cb, greet = load({role = "temple", continent = "Terra", job = "j",
	greet = {en = "Peace, |PLAYERNAME|.", pt = "Paz, |PLAYERNAME|."}, farewell = {en = "Bye.", pt = "Tchau."}})
current = mkPlayer({pt = true, hp = 40})
greet(1)
eq(messages[MESSAGE_GREET], "Paz, |PLAYERNAME|.", "the greeting in pt-BR")
eq(messages[MESSAGE_FAREWELL], "Tchau.", "the farewell in pt-BR")
-- two players in turn (O1337): the end of a talk has the language of who leaves, not of who greeted last
do
	local ptPlayer, enPlayer, one = current, mkPlayer({}), Player
	Player = function(cid) return cid == 1 and ptPlayer or cid == 2 and enPlayer or nil end
	for _, id in ipairs({"CALLBACK_FAREWELL", "CALLBACK_CREATURE_DISAPPEAR"}) do
		local message = id == "CALLBACK_FAREWELL" and MESSAGE_FAREWELL or MESSAGE_WALKAWAY
		greet(1)
		greet(2)
		check(callbacks[_G[id]](1) == true, id .. ": the talk may end")
		eq(messages[message], "Tchau.", id .. ": pt-BR after an English greeting")
		greet(1)
		callbacks[_G[id]](2)
		eq(messages[message], "Bye.", id .. ": English after a pt-BR greeting")
		check(callbacks[_G[id]](nil) == true and callbacks[_G[id]](3) == true, id .. ": nobody there, no error")
	end
	Player = one
end
local r = say(cb, "cura")
check(healed[1] == 60 and r:find("feridas", 1, true), "the priest heals the missing health")
current = mkPlayer({fight = true, hp = 10})
r = say(cb, "heal")
check(#healed == 1 and r:find("fight is over", 1, true), "no heal in a fight")

local _cb, greetCamp = load(camp)
current = mkPlayer({})
greetCamp(1)
eq(messages[MESSAGE_GREET], "I am the priest of Brenmoor Camp.", "the greeting names the town in English")

cb = load({role = "banker", job = "j"})
current = mkPlayer({})
ChaosServiceNpcsRun = {open = function(_p, key) return key == "banker" end}
r = say(cb, "bank")
eq(r, "Your account is open.", "the banker opens the window")
r = say(cb, "balance")
check(r:find("777", 1, true), "the balance")

cb = load({role = "travel", cost = 100, destinations = {dest}, job = "j"})
current = mkPlayer({money = 50})
say(cb, "inferno")
r = say(cb, "yes")
check(moved == nil and r:find("enough gold", 1, true), "no fare, no passage")
current = mkPlayer({money = 150, fight = true})
say(cb, "inferno")
r = say(cb, "yes")
check(moved == nil and r:find("fighting", 1, true) and current.money == 150, "never in a fight, the fare kept")
current = mkPlayer({money = 150})
say(cb, "inferno")
say(cb, "yes")
check(moved and moved.x == 3000 and moved.y == 2000 and moved.z == 7 and current.money == 50,
	"the passage: the fare taken, the player at the other temple")

WORLD_NPC = nil
print(string.format("world_npc_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
