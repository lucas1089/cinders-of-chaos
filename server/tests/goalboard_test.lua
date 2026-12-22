-- Run from the server/ folder: luajit tests/goalboard_test.lua (and lua5.3; CI runs both).
-- Goal Board (O876: goalboard_core.lua, goalboard_config.lua, goalboard.lua): the opcode (no collision), the goals of every
-- source (the next unlock, the pinnacle fragments and Uber sigils, the Greater Rift, the waystone tiers, the set pieces, the level),
-- the order and the 3-5 rows, both languages, the waystone tier reader, then goalboard.lua against a mocked engine (open, the rate
-- limit, the facts read from guarded systems, a missing system gives no row).
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("goalboard_test", "ls")
local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local function ok(c, m)
	eq(c and true or false, true, m)
end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/goalboard_core.lua")
local K = ChaosGoalBoardCore
local cfg = dofile("data/scripts/chaos/goalboard_config.lua")

-- ---------------------------------------------------------------- the opcode
eq(ChaosOpcodes.goalBoard, 128, "opcode 128")
eq(cfg.opcode, ChaosOpcodes.goalBoard, "the config names the same opcode")
local seen = {}
for name, v in pairs(ChaosOpcodes) do
	ok(seen[v] == nil, "opcode " .. tostring(v) .. " is used twice (" .. name .. ", " .. tostring(seen[v]) .. ")")
	seen[v] = name
end
for _, v in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 120, 126, 127, 140, 144, 145, 146, 210, 212, 213, 230, 246}) do
	ok(ChaosOpcodes.goalBoard ~= v, "not an opcode of the reference server or client: " .. v)
end
local function readFile(path)
	local f = io.open(path, "r")
	if not f then return nil end
	local s = f:read("*a")
	f:close()
	return s
end
local scanned = 0
local ls = io.popen("ls ../client/overlay/modules 2>/dev/null")
local others = 0
for dir in ls:lines() do
	if dir ~= "game_goalboard" then
		local ph = io.popen("ls ../client/overlay/modules/" .. dir .. "/*.lua 2>/dev/null")
		for file in ph:lines() do
			scanned = scanned + 1
			local s = readFile(file)
			if s and not file:find("_test.lua", 1, true) and (s:find("[Oo][Pp][Cc][Oo][Dd][Ee][%w_]*%s*=%s*128%f[%D]") or s:find("xtended[%w]*Opcode%(%s*128%f[%D]")) then
				others = others + 1
				print("opcode 128 in " .. file)
			end
		end
		ph:close()
	end
end
POSIX.found(scanned, "the client module scripts")
ls:close()
eq(others, 0, "no other client module on 128")
local client = readFile("../client/overlay/modules/game_goalboard/goalboardlogic.lua")
ok(client and client:find("OPCODE = 128", 1, true), "the client module listens on 128")

-- ---------------------------------------------------------------- helpers
eq(K.lang("pt-BR"), "pt", "pt-BR")
eq(K.lang(nil), "en", "default English")
eq(K.text({en = "a %d", pt = "b %d"}, "pt-BR", 3), "b 3", "format in pt")
eq(K.text({en = "a %d", pt = "b %d"}, "en", 3), "a 3", "format in en")
eq(K.waystoneBest({["m1.3"] = true, ["m4.11"] = true, r12 = true, ["m2.7"] = false}), 12, "waystone best: the rare marker counts")
eq(K.waystoneBest({}), 0, "no waystone map")
eq(K.waystoneBest(nil), 0, "nil done")
eq(K.nextBonus({count = 2, bonuses = {2, 4, 6}}), 4, "next set bonus")
eq(K.nextBonus({count = 6, bonuses = {2, 4, 6}}), nil, "every bonus on")

-- every text has both languages and keeps its % conversions
for key, t in pairs(cfg.texts) do
	if key ~= "kinds" then
		ok(type(t.en) == "string" and t.en ~= "" and type(t.pt) == "string" and t.pt ~= "", "both languages: " .. key)
		local function convs(s)
			local o = {}
			for c in s:gmatch("%%(%a)") do o[#o + 1] = c end
			return table.concat(o)
		end
		eq(convs(t.pt), convs(t.en), "the conversions of " .. key)
	end
end
eq(#cfg.texts.kinds, 4, "four fragment kinds")
ok(cfg.min >= 3 and cfg.max <= 5 and cfg.min <= cfg.max, "3-5 rows")
for source in pairs(cfg.weights) do
	ok(cfg.where[source], "a button for " .. source)
end

-- ---------------------------------------------------------------- sources
local bosses = {
	{key = "malgrath", name = "Ascended Malgrath", minLevel = 1800, have = {1, 0, 2, 0}, uber = 0},
	{key = "vhoss", name = "Ascended Vhoss", minLevel = 2000, have = {1, 1, 1, 1}, uber = 1},
	{key = "talath", name = "Ascended Talath", minLevel = 2200, have = {0, 0, 0, 0}, uber = 0}
}

-- a level 900 character: the next unlock and the level; no pinnacle (too far), no waystone (below 1100)
local low = K.pick(cfg, {level = 900, cap = 2500, unlock = {level = 950, title = {en = "Rifts", pt = "Fendas"}},
	pinnacle = {bosses = bosses}, waystone = {best = 0, tiers = 15, fromLevel = 1100}, greater = {best = 0, firstTier = 16, open = false}})
eq(low[1].kind, "unlock", "the unlock first")
eq(#low, 2, "the unlock and the level filler (nothing else applies)")
eq(low[2].kind, "level", "the level fills a short board")
eq(low[2].max, 1000, "the next hundred")

-- a level 1250 character: the first pinnacle is within 600 levels, the waystone, the sets
local mid = K.candidates(cfg, {level = 1250, pinnacle = {bosses = bosses}, waystone = {best = 4, tiers = 15, fromLevel = 1100},
	sets = {{key = "ember", name = "Ember Regalia", count = 3, total = 6, bonuses = {2, 4, 6}}}})
local byKey = {}
for _, g in ipairs(mid) do byKey[g.key] = g end
ok(byKey.pinnacle_next, "the next pinnacle boss within reach")
eq(byKey.pinnacle_next.args[1], 1800, "opens at 1800")
eq(byKey.waystone.args[1], 5, "the next waystone tier")
eq(byKey.waystone.cur, 4, "waystone progress")
eq(byKey.set_ember.max, 4, "the next set bonus at 4")
ok(not byKey.greater, "no Greater Rift before it is open")

-- a level 2050 character: two open bosses, one whole set, an Uber sigil, the Greater Rift
local high = K.candidates(cfg, {level = 2050, pinnacle = {bosses = bosses}, greater = {best = 21, firstTier = 16, open = true},
	waystone = {best = 15, tiers = 15, fromLevel = 1100}})
byKey = {}
for _, g in ipairs(high) do byKey[g.key] = g end
eq(byKey.pinnacle_malgrath.kind, "pinnacle", "malgrath: fragments still missing")
eq(byKey.pinnacle_malgrath.cur, 2, "two kinds held")
eq(#byKey.pinnacle_malgrath.missing, 2, "two kinds missing")
eq(byKey.pinnacle_vhoss.kind, "pinnacleReady", "vhoss: a whole set")
ok(byKey.uber_vhoss, "an Uber sigil of vhoss")
ok(not byKey.pinnacle_talath, "talath is not open at 2050")
eq(byKey.greater.args[1], 22, "the next Greater Rift tier")
ok(not byKey.waystone, "every waystone tier cleared: no row")

local picked = K.pick(cfg, {level = 2050, cap = 2500, pinnacle = {bosses = bosses}, greater = {best = 21, firstTier = 16, open = true},
	waystone = {best = 15, tiers = 15, fromLevel = 1100}, unlock = nil,
	sets = {{key = "a", name = "A", count = 1, total = 6, bonuses = {2}}, {key = "b", name = "B", count = 1, total = 6, bonuses = {2}},
		{key = "c", name = "C", count = 1, total = 6, bonuses = {2}}}})
eq(#picked, 5, "at most five rows")
eq(picked[1].kind, "uber", "the Uber fight first (heaviest)")
eq(picked[2].kind, "pinnacleReady", "a whole set next")
for i = 2, #picked do
	ok(picked[i - 1].score >= picked[i].score, "sorted by score " .. i)
end

-- a capped character with nothing to show: the "none" text
local none = K.view(cfg, {level = 2500, cap = 2500}, "pt-BR")
eq(#none.rows, 0, "no row at the cap with no system")
eq(none.none, cfg.texts.none.pt, "the empty text in pt-BR")
eq(none.title, "Quadro de metas", "the title in pt-BR")

-- the view in both languages
local view = K.view(cfg, {level = 2050, cap = 2500, pinnacle = {bosses = bosses}, greater = {best = 21, firstTier = 16, open = true}}, "en")
local vrow = {}
for _, r in ipairs(view.rows) do vrow[r.key] = r end
eq(vrow.pinnacle_malgrath.title, "Fragments of Ascended Malgrath: 2 of 4 kinds", "the fragment row")
eq(vrow.pinnacle_malgrath.why, "Missing: kind 2, the keystone.", "the missing kinds")
eq(vrow.pinnacle_malgrath.where, "Rifts", "the button opens the Rifts window")
eq(vrow.greater.title, "Seal Greater Rift tier 22", "the Greater Rift row")
eq(vrow.greater.why, "Your best this season: tier 21.", "its why")
local pview = K.view(cfg, {level = 2050, cap = 2500, pinnacle = {bosses = bosses}}, "pt-BR")
for _, r in ipairs(pview.rows) do vrow[r.key] = r end
eq(vrow.pinnacle_malgrath.why, "Faltam: tipo 2, a pedra-chave.", "the missing kinds in pt-BR")
eq(vrow.uber_vhoss.title, "Enfrente Ascended Vhoss Uber", "the Uber row in pt-BR")
local unlockView = K.view(cfg, {level = 900, unlock = {level = 950, title = {en = "Rifts", pt = "Fendas"}}}, "pt-BR")
eq(unlockView.rows[1].title, "Alcance o nível 950: Fendas", "the unlock title takes the language of the pair")
ok(K.sig(view) ~= K.sig(pview), "the signature follows what is shown")
eq(K.sig(view), K.sig(K.view(cfg, {level = 2050, cap = 2500, pinnacle = {bosses = bosses}, greater = {best = 21, firstTier = 16, open = true}}, "en")),
	"the same facts give the same signature")

-- a bad fact never breaks the board
local odd = K.view(cfg, {level = "x", pinnacle = {bosses = "no"}, sets = {{count = "?"}}, greater = {open = true, best = "?"}}, "en")
ok(type(odd.rows) == "table", "odd facts: a board")

-- ---------------------------------------------------------------- goalboard.lua on a mocked engine
local sent, events = {}, {}
local function eventStub(kind)
	return function(name)
		local e = {name = name, kind = kind}
		function e:register() events[name] = self end
		function e:type() end
		return e
	end
end
CreatureEvent = eventStub("creature")
json = {encode = function(t) return t end}
Chaos.send = function(player, opcode, action, data)
	sent[#sent + 1] = {player = player, opcode = opcode, action = action, data = data}
	return true
end
Chaos.decode = function(b) return b end
Chaos.lang = function(p) return p.lang end
local allow = true
ChaosRateLimit = {allow = function() return allow end}
Chaos.pinnacleConfig = {enabled = true}
ChaosPinnacle = {bosses = function() return bosses end, have = function(_, i) return bosses[i].have end,
	uberKeys = function(_, i) return bosses[i].uber end}
ChaosWaystoneAtlas = {get = function() return {done = {["m2.6"] = true}} end}
dofile("data/scripts/chaos/goalboard.lua")
local GB = ChaosGoalBoard
local player = {lang = "en", level = 2050, guid = 7}
function player:getLevel() return self.level end
function player:getGuid() return self.guid end
function player:registerEvent(n) self.reg = n end
events.ChaosGoalBoardLogin.onLogin(player)
eq(player.reg, "ChaosGoalBoardExtended", "the opcode event at login")
events.ChaosGoalBoardExtended.onExtendedOpcode(player, 128, {action = "open"})
eq(#sent, 1, "open answers")
eq(sent[1].action, "board", "a board")
eq(sent[1].opcode, 128, "on its opcode")
local got = {}
for _, r in ipairs(sent[1].data.rows) do got[r.key] = r end
ok(got.uber_vhoss and got.pinnacle_vhoss, "the pinnacle facts were read")
eq(got.waystone.title, "Clear a waystone map of tier 7", "the waystone atlas was read")
eq(got.waystone.where, nil, "map progress without an atlas action")
ChaosWaystoneAtlas.on = function() return true end
for _, row in ipairs(GB.view(player).rows) do
	if row.key == "waystone" then eq(row.where, cfg.where.waystone, "atlas action returns") end
end
ok(not got.greater, "no Greater Rift system: no row")
events.ChaosGoalBoardExtended.onExtendedOpcode(player, 127, {action = "open"})
eq(#sent, 1, "another opcode is ignored")
allow = false
events.ChaosGoalBoardExtended.onExtendedOpcode(player, 128, {action = "refresh"})
eq(#sent, 1, "the rate limit")
allow = true
ChaosPinnacle = nil
ChaosWaystoneAtlas = nil
events.ChaosGoalBoardExtended.onExtendedOpcode(player, 128, {action = "refresh"})
eq(#sent, 2, "refresh answers")
for _, r in ipairs(sent[2].data.rows) do
	ok(r.kind ~= "pinnacle" and r.kind ~= "uber" and r.kind ~= "waystone", "a missing system gives no row: " .. r.key)
end

print(string.format("goalboard_test: %d checks ok", checks))
