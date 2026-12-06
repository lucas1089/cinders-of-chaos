-- Run from the server/ folder: luajit tests/villain_lines_test.lua (and lua5.3; CI runs both)
-- Villain voice lines (O876): the config (every pinnacle boss has every line in English and pt-BR, short enough for a speech bubble), the
-- core (language, phases crossed once, the majority language), villain_lines.lua on a mocked engine (the bubble and every player's line in
-- their language, one line per gap) and Vael Ashmourn's phase lines of mainquest_config.lua (both languages, said on each phase change).
local checks, failures = 0, 0
local function eq(a, b, msg)
	checks = checks + 1
	if a ~= b then
		failures = failures + 1
		print(string.format("FAIL %s: %s ~= %s", msg, tostring(a), tostring(b)))
	end
end
local function ok(v, msg)
	eq(v and true or false, true, msg)
end

dofile("data/scripts/chaos/villain_lines_core.lua")
local V = ChaosVillainLinesCore
local cfg = dofile("data/scripts/chaos/villain_lines_config.lua")
local pcfg = dofile("data/scripts/chaos/pinnacle_config.lua")

-- every pinnacle boss has every line, in both languages, and no line of another boss
local EVENTS = {"spawn", "uber", "p75", "p50", "p25", "death", "timeout"}
local bossKeys = {}
for _, b in ipairs(pcfg.bosses) do
	bossKeys[b.key] = true
	local lines = cfg.bosses[b.key]
	ok(lines, b.key .. ": has lines")
	for _, ev in ipairs(EVENTS) do
		local pair = lines and lines[ev]
		ok(type(pair) == "table" and type(pair[1]) == "string" and type(pair[2]) == "string", b.key .. " " .. ev .. ": English and pt-BR")
		if type(pair) == "table" then
			ok(pair[1] ~= pair[2], b.key .. " " .. ev .. ": the pt-BR line is a translation")
			ok(#pair[1] <= 90 and #pair[2] <= 100, b.key .. " " .. ev .. ": short enough for a speech bubble")
			ok(not pair[1]:find("%%"), b.key .. " " .. ev .. ": no format sign")
			ok(not pair[1]:find("\226\128\148", 1, true) and not pair[2]:find("\226\128\148", 1, true), b.key .. " " .. ev .. ": no em-dash")
		end
	end
end
for key in pairs(cfg.bosses) do
	ok(bossKeys[key], key .. ": a pinnacle boss of pinnacle_config.lua")
end
for i = 2, #cfg.phases do
	ok(cfg.phases[i] < cfg.phases[i - 1], "the phases go down")
end

-- the core
eq(V.lang("pt-BR"), "pt", "pt-BR")
eq(V.lang("pt"), "pt", "pt")
eq(V.lang("en"), "en", "en")
eq(V.lang(nil), "en", "no language")
eq(V.line(cfg, "vhoss", "p50", "pt-BR"), cfg.bosses.vhoss.p50[2], "the pt-BR line")
eq(V.line(cfg, "vhoss", "p50", "en"), cfg.bosses.vhoss.p50[1], "the English line")
eq(V.line(cfg, "nobody", "p50", "en"), nil, "an unknown boss")
eq(V.line(cfg, "vhoss", "nothing", "en"), nil, "an unknown event")
local said = {}
eq(#V.crossed(cfg, said, 90), 0, "90%: nothing")
local c = V.crossed(cfg, said, 70)
eq(#c, 1, "70%: one phase")
eq(c[1], "p75", "the 75% line")
eq(#V.crossed(cfg, said, 70), 0, "said once")
c = V.crossed(cfg, said, 10)
eq(#c, 2, "one big hit to 10%: two phases")
eq(c[1], "p50", "highest first")
eq(c[2], "p25", "then the next")
eq(V.majority({"pt-BR", "en", "pt"}), "pt", "most speak pt-BR")
eq(V.majority({"pt-BR", "en"}), "en", "a tie is English")
eq(V.majority({}), "en", "nobody")

-- villain_lines.lua on a mocked engine
Chaos = {}
local LANGS = {}
Chaos.lang = function(p) return LANGS[p.id] or "en" end
TALKTYPE_MONSTER_SAY = 36
MESSAGE_EVENT_ADVANCE = 19
local CLOCK = 100000
os.mtime = function() return CLOCK end
local players = {}
local function newPlayer(id)
	local p = {id = id, msgs = {}}
	function p:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
	players[id] = p
	return p
end
Player = function(id) return players[id] end
dofile("data/scripts/chaos/villain_lines.lua")
local VL = ChaosVillainLines
local a, b2 = newPlayer(1), newPlayer(2)
LANGS[1], LANGS[2] = "pt-BR", "en"
local boss = {hp = 1000, max = 1000, said = {}}
function boss:getHealth() return self.hp end
function boss:getMaxHealth() return self.max end
function boss:say(text, kind) self.said[#self.said + 1] = {text = text, kind = kind} end
local run = {boss = {key = "talath", name = "Ascended Talath", short = "Talath"}, players = {[1] = true, [2] = true}}
ok(VL.onSpawn(boss, run), "the arrival line")
eq(boss.said[1].text, cfg.bosses.talath.spawn[1], "a tie of languages: the bubble in English")
eq(boss.said[1].kind, TALKTYPE_MONSTER_SAY, "a monster's speech")
eq(a.msgs[1], "Ascended Talath: " .. cfg.bosses.talath.spawn[2], "the pt-BR player reads it in pt-BR")
eq(b2.msgs[1], "Ascended Talath: " .. cfg.bosses.talath.spawn[1], "the English player in English")
boss.hp = 400 -- one hit past two phases
CLOCK = CLOCK + 100
eq(VL.onTick(boss, run), false, "inside the gap: the line waits")
CLOCK = CLOCK + cfg.gapMs
eq(VL.onTick(boss, run), true, "after the gap: the 75% line")
eq(a.msgs[#a.msgs], "Ascended Talath: " .. cfg.bosses.talath.p75[2], "75% in pt-BR")
CLOCK = CLOCK + cfg.gapMs
eq(VL.onTick(boss, run), true, "then the 50% line")
eq(b2.msgs[#b2.msgs], "Ascended Talath: " .. cfg.bosses.talath.p50[1], "50% in English")
CLOCK = CLOCK + cfg.gapMs
eq(VL.onTick(boss, run), false, "nothing more until 25%")
ok(VL.onDeath(boss, run), "the last words")
eq(a.msgs[#a.msgs], "Ascended Talath: " .. cfg.bosses.talath.death[2], "the death line in pt-BR")
LANGS[2] = "pt-BR"
local urun = {uber = true, boss = run.boss, players = {[1] = true, [2] = true}}
VL.onSpawn(boss, urun)
eq(boss.said[#boss.said].text, cfg.bosses.talath.uber[2], "the Uber line; everyone speaks pt-BR, so the bubble does too")
eq(a.msgs[#a.msgs], "Uber Talath: " .. cfg.bosses.talath.uber[2], "the Uber name")
ok(VL.onTimeout(boss, urun), "the time-out line")
cfg.enabled = false
Chaos.villainLinesConfig.enabled = false
eq(VL.onDeath(boss, run), false, "off: silent")
Chaos.villainLinesConfig.enabled = true

-- pinnacle.lua calls the hooks
local f = io.open("data/scripts/chaos/pinnacle.lua", "r")
local src = f:read("*a")
f:close()
for _, hook in ipairs({"onSpawn", "onTick", "onDeath", "onTimeout"}) do
	ok(src:find("ChaosVillainLines." .. hook, 1, true), "pinnacle.lua calls " .. hook)
end

-- Vael Ashmourn: his phase lines in English and pt-BR (mainquest_config.lua vael), said by mainquest_boss.lua on each phase change
local mq = dofile("data/scripts/chaos/mainquest_config.lua")
for _, ev in ipairs({"enter", "phase1", "phase2", "phase3", "phase4", "enrage", "defeat", "victory"}) do
	local pair = mq.vael[ev]
	ok(type(pair) == "table" and type(pair.en) == "string" and type(pair.pt) == "string" and pair.en ~= pair.pt,
		"Vael " .. ev .. ": English and pt-BR")
end
local bf = io.open("data/scripts/chaos/mainquest_boss.lua", "r")
local bsrc = bf:read("*a")
bf:close()
ok(bsrc:find("vael(player, phase.say)", 1, true) and bsrc:find("boss:say(text, TALKTYPE_MONSTER_SAY)", 1, true),
	"Vael says his phase line on each phase change, in the player's language")

if failures > 0 then
	print(string.format("villain_lines_test: %d of %d checks FAILED", failures, checks))
	os.exit(1)
end
print(string.format("villain_lines_test: %d checks ok", checks))
