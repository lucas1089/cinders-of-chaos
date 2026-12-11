-- Run from the server/ folder: luajit tests/hunt_hitcap_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- O831: one hit of a common hunt monster on a player takes at most hunt_hitcap_config.lua share x the pool. The pure rule
-- (hunt_hitcap_core.lua K.share: who is capped), the config, and hunt_hitcap.lua against a mocked engine: the facts it reads,
-- the source "hunt" of ChaosHitCap next to the others (the smallest share wins), the login that puts the cap events last
-- (ChaosRift.capLast at once and again later), and the Frost Larva hit of tester round 3 cut by hitcap_core.lua H.cut.
local checks, fails = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. tostring(what))
	end
end
local function eq(a, b, what)
	ok(a == b, tostring(what) .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

local cfg = dofile("data/scripts/chaos/hunt_hitcap_config.lua")
dofile("data/scripts/chaos/hunt_hitcap_core.lua")
local K = ChaosHuntHitCap

-- ------------------------------------------------------------------ the config
eq(cfg.enabled, true, "the cap is on")
eq(cfg.share, 0.60, "share 0.60, the rift guardian's and the Nemesis's")
local rift = dofile("data/scripts/chaos/rift_config.lua")
eq(cfg.share, rift.guardian.hitCap.share, "the same share as the rift guardian")
local balance = dofile("data/scripts/chaos/onehit_balance_config.lua")
ok(cfg.share <= balance.limit, "the cap holds the model's rule (" .. balance.limit .. ")")
ok(cfg.ranks.normal and cfg.ranks.magic, "normal and magic ranks are covered")
ok(not cfg.ranks.rare and not cfg.ranks.legendary and not cfg.ranks.nemesis and not cfg.ranks.boss, "no elite rank, no boss")
-- O970: the elite ranks of a hunt monster at their own share, no rank in both lists, the Nemesis and the boss in neither
ok(cfg.eliteRanks.rare and cfg.eliteRanks.legendary, "rare and legendary at the elite share")
ok(not cfg.eliteRanks.nemesis and not cfg.eliteRanks.boss and not cfg.eliteRanks.normal and not cfg.eliteRanks.magic,
	"the elite list holds the elite ranks only")
eq(cfg.eliteShare, balance.limit, "the elite share is the model's rule (0.70)")
ok(cfg.eliteShare > cfg.share, "an elite still hits harder than a common monster")

-- ------------------------------------------------------------------ the pure rule
local function facts(over)
	local f = {victimPlayer = true, attackerMonster = true, paced = true, boss = false, tier = "normal"}
	for k, v in pairs(over or {}) do
		f[k] = v
	end
	return f
end
eq(K.share(cfg, facts()), 0.60, "a paced normal monster on a player: capped")
eq(K.share(cfg, facts({tier = "magic"})), 0.60, "a magic one: capped")
eq(K.share(cfg, facts({tier = nil})), 0.60, "no tier counts as normal")
eq(K.share(cfg, facts({tier = "rare"})), 0.70, "rare (elite): the elite share (O970)")
eq(K.share(cfg, facts({tier = "legendary"})), 0.70, "legendary (elite): the elite share (O970)")
eq(K.share(cfg, facts({tier = "legendary", paced = false})), nil, "an unpaced legendary: not capped here")
eq(K.share(cfg, facts({tier = "legendary", boss = true})), nil, "a legendary boss: not capped here")
eq(K.share({enabled = true, share = 0.6, ranks = cfg.ranks}, facts({tier = "rare"})), nil, "no eliteRanks: the rule before O970")
eq(K.share({enabled = true, share = 0.6, ranks = cfg.ranks, eliteRanks = cfg.eliteRanks}, facts({tier = "rare"})), nil,
	"eliteRanks without eliteShare caps nothing")
eq(K.share(cfg, facts({tier = "nemesis"})), nil, "the Nemesis: its own source")
eq(K.share(cfg, facts({tier = "boss"})), nil, "the boss tier: not capped")
eq(K.share(cfg, facts({boss = true})), nil, "a boss: not capped")
eq(K.share(cfg, facts({paced = false})), nil, "an unpaced monster (rift, Descent, tower, arena, raid, pinnacle...): not capped")
eq(K.share(cfg, facts({victimPlayer = false})), nil, "a monster victim: not capped")
eq(K.share(cfg, facts({attackerMonster = false})), nil, "a player attacker (PvP): not capped")
eq(K.share(cfg, facts({masterPlayer = true})), nil, "a player's summon: not capped")
eq(K.share({enabled = false, share = 0.6, ranks = cfg.ranks}, facts()), nil, "the off switch")
eq(K.share({enabled = true, share = 0, ranks = cfg.ranks}, facts()), nil, "a share of 0 caps nothing")
eq(K.share(cfg, nil), nil, "no facts: nothing")
eq(K.share(nil, facts()), nil, "no config: nothing")

-- ------------------------------------------------------------------ hunt_hitcap.lua on a mocked engine
local events, timers = {}, {}
CreatureEvent = function(name)
	local e = {name = name}
	e.register = function() events[name] = e end
	return e
end
addEvent = function(f, ms, ...)
	timers[#timers + 1] = {f = f, ms = ms, args = {...}}
end
local creatures = {}
Player = function(cid)
	local c = creatures[cid]
	return c and c.player and c or nil
end
local nextId = 100
local function creature(kind, opts)
	nextId = nextId + 1
	local c = {id = nextId, player = kind == "player", monster = kind == "monster", master = opts and opts.master,
		boss = opts and opts.boss}
	function c:getId() return self.id end
	function c:isPlayer() return self.player end
	function c:isMonster() return self.monster end
	function c:getMaster() return self.master end
	function c:getType()
		local me = self
		return {isBoss = function() return me.boss == true end, isRewardBoss = function() return false end}
	end
	creatures[c.id] = c
	return c
end
local pacedIds, tiers = {}, {}
ChaosPace = {isPaced = function(m) return pacedIds[m:getId()] == true end}
ChaosTierOf = function(m)
	if not m:isMonster() then return "normal" end
	return tiers[m:getId()] or (m.boss and "boss" or "normal")
end
local capLastCalls = {}
ChaosRift = {capLast = function(p) capLastCalls[#capLastCalls + 1] = p:getId() end}

dofile("data/scripts/chaos/hitcap_core.lua")
local S, H = ChaosHitCap, ChaosHitCapCore
-- the other sources as their files register them (rift.lua first, then nemesis.lua; pinnacle.lua is the same shape)
local guardianIds, nemesisIds = {}, {}
S.setSource("rift", function(a) return guardianIds[a:getId()] and 0.60 or nil end)
S.setSource("nemesis", function(a) return nemesisIds[a:getId()] and 0.60 or nil end)
dofile("data/scripts/chaos/hunt_hitcap.lua")
ok(S.sources.hunt ~= nil, "hunt_hitcap.lua registers the source \"hunt\"")
local n = 0
for _, key in ipairs(S.order) do
	if key == "hunt" then n = n + 1 end
end
eq(n, 1, "the source is listed once")
dofile("data/scripts/chaos/hunt_hitcap.lua")
n = 0
for _, key in ipairs(S.order) do
	if key == "hunt" then n = n + 1 end
end
eq(n, 1, "a reload adds nothing")

local victim = creature("player")
local larva = creature("monster")
pacedIds[larva.id] = true
eq(S.shareOf(larva, victim), 0.60, "a paced Frost Larva on a player: 0.60")
tiers[larva.id] = "magic"
eq(S.shareOf(larva, victim), 0.60, "magic: 0.60")
tiers[larva.id] = "rare"
eq(S.shareOf(larva, victim), 0.70, "rare: the elite share")
tiers[larva.id] = "legendary"
eq(S.shareOf(larva, victim), 0.70, "legendary: the elite share")
tiers[larva.id] = nil

local boss = creature("monster", {boss = true})
pacedIds[boss.id] = true -- even if something paced it
eq(S.shareOf(boss, victim), nil, "a boss is never capped by the hunt source")

local guardian = creature("monster")
guardianIds[guardian.id] = true
eq(S.shareOf(guardian, victim), 0.60, "a rift guardian keeps its own source")
ok(K.capShare(guardian, victim) == nil, "the hunt source does not cap a rift guardian (not paced)")
local nem = creature("monster")
nemesisIds[nem.id] = true
tiers[nem.id] = "nemesis"
pacedIds[nem.id] = true
ok(K.capShare(nem, victim) == nil, "the hunt source does not cap the Nemesis")
eq(S.shareOf(nem, victim), 0.60, "the Nemesis keeps its own source")

local pk = creature("player")
eq(S.shareOf(pk, victim), nil, "PvP: no cap")
local pet = creature("monster", {master = pk})
eq(S.shareOf(pet, victim), nil, "a player's summon: no cap")
local spawnling = creature("monster", {master = larva})
eq(S.shareOf(spawnling, victim), 0.60, "a summon of a paced monster: judged by its master")
local loose = creature("monster")
eq(S.shareOf(loose, victim), nil, "an unpaced monster: no cap")
eq(S.shareOf(larva, creature("monster")), nil, "a monster victim: no cap")

-- an error in the facts never breaks the hit (S.shareOf wraps every source in pcall)
local broken = creature("monster")
function broken:getMaster() error("boom") end
eq(S.shareOf(broken, victim), nil, "a source that fails counts as not capped")

-- the off switch at runtime
ChaosHuntHitCapConfig.enabled = false
eq(S.shareOf(larva, victim), nil, "enabled = false: the hunt source caps nothing")
ChaosHuntHitCapConfig.enabled = true

-- ------------------------------------------------------------------ the login puts the cap events last, twice
ok(events.ChaosHuntHitCapLogin ~= nil, "the login event is registered")
eq(events.ChaosHuntHitCapLogin.onLogin(victim), true, "the login goes on")
eq(#capLastCalls, 1, "ChaosRift.capLast at once")
eq(capLastCalls[1], victim.id, "for the player that logged in")
eq(#timers, 1, "and once more later")
eq(timers[1].ms, cfg.relogMs, "after relogMs")
timers[1].f((table.unpack or unpack)(timers[1].args))
eq(#capLastCalls, 2, "the second call")
creatures[victim.id] = nil
timers[1].f((table.unpack or unpack)(timers[1].args))
eq(#capLastCalls, 2, "a character gone by then is skipped")
creatures[victim.id] = victim
ChaosHuntHitCapConfig.enabled = false
capLastCalls, timers = {}, {}
events.ChaosHuntHitCapLogin.onLogin(victim)
eq(#capLastCalls + #timers, 0, "the cap off: the login moves nothing")
ChaosHuntHitCapConfig.enabled = true

-- ------------------------------------------------------------------ the tester round 3 hit
-- a level 248 character with 1,407 health (no mana shield) and one Frost Larva hit of 1,509: cut to 60% of 1,407 = 844
do
	local share = S.shareOf(larva, victim)
	local pool = H.pool(1407, 1300, false)
	local p, s, limit, capped = H.cut(share, -1509, 0, pool, 0)
	ok(capped and p == -844 and s == 0 and limit == 844, "the 1,509 hit lands as 844 (" .. tostring(p) .. ")")
	ok(1407 + p > 0, "the character lives")
	-- with a mana shield up the pool counts the mana as well
	p = H.cut(share, -1509, 0, H.pool(1407, 1300, true), 0)
	eq(p, -1509, "a mana shield up (pool 2,707, limit 1,624): the hit is not cut")
	-- a small hit is never touched or raised
	p = H.cut(share, -300, 0, pool, 0)
	eq(p, -300, "a small hit is untouched")
end

print(string.format("hunt_hitcap_test: %d checks, %s", checks, fails == 0 and "OK" or (fails .. " failure(s)")))
os.exit(fails == 0 and 0 or 1)
