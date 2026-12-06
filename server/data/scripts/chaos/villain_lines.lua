-- Villain voice lines (O876; numbers and texts villain_lines_config.lua, logic villain_lines_core.lua; server/README.md "Villain voice lines
-- (O876)"). The four pinnacle bosses speak when they appear (the Uber fight has its own line), at 75 / 50 / 25% of their health, when they
-- fall and when the time runs out. pinnacle.lua calls ChaosVillainLines.onSpawn / onTick / onDeath / onTimeout with the boss and its run.
-- The boss says the line over its head (TALKTYPE_MONSTER_SAY) in the language most of the arena speaks; every player of the run also reads
-- it in their own language (Chaos.lang). Vael Ashmourn's phase lines are said by mainquest_boss.lua from mainquest_config.lua `vael`.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/villain_lines_core.lua")
Chaos.villainLinesConfig = dofile("data/scripts/chaos/villain_lines_config.lua")

ChaosVillainLines = ChaosVillainLines or {}
local VL = ChaosVillainLines
local V = ChaosVillainLinesCore

local function C()
	return Chaos.villainLinesConfig
end

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function langOf(player)
	if Chaos.lang then
		local ok, l = pcall(Chaos.lang, player)
		if ok then
			return V.lang(l)
		end
	end
	return "en"
end

local function playersOf(run)
	local out = {}
	for id in pairs(run and run.players or {}) do
		local p = Player(id)
		if p then
			out[#out + 1] = p
		end
	end
	return out
end

-- one line: over the boss's head and to every player of the run in their language
local function speak(boss, run, event)
	local cfg = C()
	if not cfg.enabled or not run or not run.boss then
		return false
	end
	local key = run.boss.key
	if not V.line(cfg, key, event, "en") then
		return false
	end
	local players = playersOf(run)
	local langs = {}
	for _, p in ipairs(players) do
		langs[#langs + 1] = langOf(p)
	end
	local name = run.uber and ("Uber " .. tostring(run.boss.short)) or tostring(run.boss.name)
	if boss and boss.say then
		pcall(function() boss:say(V.line(cfg, key, event, V.majority(langs)), TALKTYPE_MONSTER_SAY) end)
	end
	for _, p in ipairs(players) do
		p:sendTextMessage(MESSAGE_EVENT_ADVANCE, name .. ": " .. V.line(cfg, key, event, langOf(p)))
	end
	run.villainAt = nowMs()
	return true
end
VL.speak = speak

function VL.onSpawn(boss, run)
	if not run then
		return false
	end
	run.villainSaid = {}
	run.villainQueue = {}
	return speak(boss, run, run.uber and "uber" or "spawn")
end

-- every tick of the fight: a phase crossed since the last tick is queued, one line per `gapMs`
function VL.onTick(boss, run)
	if not run or not boss or not run.villainSaid then
		return false
	end
	local pct = boss:getHealth() * 100 / math.max(1, boss:getMaxHealth())
	for _, ev in ipairs(V.crossed(C(), run.villainSaid, pct)) do
		run.villainQueue[#run.villainQueue + 1] = ev
	end
	if #run.villainQueue > 0 and nowMs() - (run.villainAt or 0) >= (C().gapMs or 2500) then
		return speak(boss, run, table.remove(run.villainQueue, 1))
	end
	return false
end

function VL.onDeath(boss, run)
	return speak(boss, run, "death")
end

function VL.onTimeout(boss, run)
	return speak(boss, run, "timeout")
end
