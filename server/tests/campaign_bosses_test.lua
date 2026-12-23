-- Run from the server/ folder: luajit tests/campaign_bosses_test.lua (or lua5.3; CI runs both)
-- The act bosses of the campaign (O966): the config against the campaign world's zone bosses and the monster files, a
-- boss_mechanics profile for each, the three phases of Caelith through boss_mechanics_core G.update (the phase element
-- and the mechanics of each phase), the balance of each profile, and campaign_bosses.lua on a mocked engine (H once at the
-- first think, the health share kept); the effect layers (O981): the generated shader list against the config and the fight phases,
-- K.shaderFor, the layer set at the first think and swapped at Caelith's phases (only from client pair 120).
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
loadstring = loadstring or load
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/campaign_bosses_core.lua")
local K = ChaosCampaignBossesCore
local cfg = dofile("data/scripts/chaos/campaign_bosses_config.lua")
local G = dofile("data/scripts/chaos/boss_mechanics_core.lua")
local mech = dofile("data/scripts/chaos/boss_mechanics_config.lua")

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function read(path)
	local f = io.open(path, "rb")
	if not f then
		return nil
	end
	local s = f:read("*a")
	f:close()
	return s
end

-- the seven act bosses and the four chapter bosses of the Reaches (O1083, `post`), in order, with the names of the campaign world's zones
eq(#cfg.bosses, 11, "seven act bosses and four chapter bosses")
local ACTS = 7 -- the bosses of the story; the chapters II to V are the acts 8 to 11 (chapter I, act 7, is Vharzul)
local world = read("tools/areaplan/world/examples/campaign_world.json") or ""
local levels = {}
for i, b in ipairs(cfg.bosses) do
	eq(b.act, i <= ACTS and i - 1 or i, b.name .. ": the act in order")
	eq(b.post == true, i > ACTS, b.name .. ": post marks the chapters of the Reaches")
	check(world:find('"boss": "' .. b.name .. '"', 1, true) ~= nil, b.name .. ": a zone boss of campaign_world.json")
	levels[#levels + 1] = b.level
	if i > 1 then
		check(b.level > cfg.bosses[i - 1].level, b.name .. ": above the act before")
	end
	-- the monster file: the name, one level, the stand-in look, a boss, no healing defense
	local x = read("data/monster/monsters/chaos/campaign_bosses/" .. b.file)
	check(x ~= nil, b.name .. ": the monster file " .. b.file)
	x = x or ""
	check(x:find('<monster name="' .. b.name .. '"', 1, true) ~= nil, b.name .. ": the file's monster name")
	check(x:find('<level min="' .. b.level .. '" max="' .. b.level .. '"/>', 1, true) ~= nil, b.name .. ": <level> min = max = " .. b.level)
	check(x:find('<look type="' .. b.look .. '"', 1, true) ~= nil, b.name .. ": the stand-in look " .. b.look)
	check(x:find('<flag isboss="1"/>', 1, true) ~= nil, b.name .. ": a boss")
	check(x:find('name="healing"', 1, true) == nil, b.name .. ": no healing defense (the model has none)")
	-- the lookup by name
	eq(K.bossOf(cfg, b.name), b, b.name .. ": bossOf")
	eq(K.bossOf(cfg, b.name:lower()), b, b.name .. ": bossOf in lower case")
	-- the profile: solo, the fight's numbers, and the kill time kept by the health factor (G.balance)
	local p = mech.profiles[b.name:lower()]
	check(p ~= nil, b.name .. ": a boss_mechanics profile")
	if p then
		check(p.ref and p.ref.solo == true and p.ref.players == 1 and (p.ref.heal or 0) == 0, b.name .. ": a solo ref, no heal")
		eq(p.fair and p.fair.refLevel, b.level, b.name .. ": fairness at the zone's level")
		local ok, xh = pcall(function()
			return tonumber(x:match('<health now="(%d+)"'))
		end)
		check(ok and xh and math.abs(p.ref.health / (xh * (1 + 0.0074 * b.level)) - 1) < 0.002,
			b.name .. ": ref health = the file health x the engine's level factor")
		local r = G.balance(p, G.refFor(p.ref))
		check(r.final >= 120 and r.final <= 180, b.name .. string.format(": the solo kill %.0f s in 120-180 s", r.final))
		check(r.hpMult >= (p.minHpMult or 0.6), b.name .. ": the health factor above its floor")
	end
end
eq(K.bossOf(cfg, "Grael the Second"), nil, "another name is no act boss")
eq(K.bossOf(cfg, nil), nil, "no name")

-- the stand-in looks: every one in the look map csv, none of them twice
local csv = read("data/monster/monster_campaign_looks.csv") or ""
local seen = {}
for _, b in ipairs(cfg.bosses) do
	-- a chapter boss has no outfit of its own yet: no row, it keeps the look of its file
	eq(csv:find("\n" .. b.name .. "," .. b.look .. ",", 1, true) ~= nil, not b.post, b.name .. ": a row of monster_campaign_looks.csv")
	check(not seen[b.look], b.name .. ": the look " .. b.look .. " is no other act boss's")
	seen[b.look] = true
end

-- Caelith: three phases, fire, holy, void (death); each mechanic runs only in its phase
local p = mech.profiles["caelith"]
local st = G.newFight(p, {now = 0, difficulty = p.difficulty, solo = true})
st.rand = function(a)
	return a
end
eq(st.phase, 1, "Caelith starts in phase 1")
eq(G.elementOf(st), "fire", "phase 1 is fire")
local function phaseOf(actions)
	for _, a in ipairs(actions) do
		if a.kind == "phase" then
			return a.phase
		end
	end
	return nil
end
local function telegraphsIn(hp, from, to)
	local keys = {}
	for t = from, to, 250 do
		for _, a in ipairs(G.update(st, t, hp, 0)) do
			if a.kind == "telegraph" then
				keys[a.spec.key] = true
			elseif a.kind == "channel" then
				keys[a.spec.key] = true
			end
		end
	end
	return keys
end
local k1 = telegraphsIn(0.9, 0, 120000)
check(k1.flame_cone or k1.cinder_fall, "phase 1 draws the fire telegraphs")
check(not (k1.white_cross or k1.faceless_gaze or k1.void_ring or k1.void_rays or k1.faceless_rite), "phase 1 draws nothing of later phases")
local out = G.update(st, 120250, 0.65, 0)
eq(phaseOf(out), 2, "at 65% the fight enters phase 2")
eq(G.elementOf(st), "holy", "phase 2 is holy")
local warned = false
for _, a in ipairs(out) do
	warned = warned or (a.kind == "warn" and a.text == p.phases[1].text)
end
check(warned, "phase 2 is announced")
eq(phaseOf(G.update(st, 120500, 0.65, 0)), nil, "a phase comes once")
local k2 = telegraphsIn(0.6, 121000, 240000)
check(k2.white_cross or k2.faceless_gaze, "phase 2 draws the holy telegraphs")
check(not (k2.flame_cone or k2.cinder_fall or k2.void_ring or k2.void_rays or k2.faceless_rite), "phase 2 draws nothing of phases 1 and 3")
eq(phaseOf(G.update(st, 240250, 0.3, 0)), 3, "at 30% the fight enters phase 3")
eq(G.elementOf(st), "death", "phase 3 is void (death)")
local k3 = telegraphsIn(0.2, 241000, 400000)
check(k3.void_ring or k3.void_rays, "phase 3 draws the void telegraphs")
check(k3.faceless_rite, "phase 3 casts the Faceless Rite")
check(not (k3.flame_cone or k3.white_cross), "phase 3 draws nothing of phases 1 and 2")
-- a fight that drops past both thresholds at once goes to phase 3 with both announcements
local st2 = G.newFight(p, {now = 0, solo = true})
local n2 = 0
for _, a in ipairs(G.update(st2, 1000, 0.1, 0)) do
	if a.kind == "phase" then
		n2 = n2 + 1
	end
end
eq(n2, 2, "both phases at once")
eq(st2.phase, 3, "then phase 3")
-- a profile without phases keeps its element and phase 1
local st3 = G.newFight(mech.profiles["thraxas"], {now = 0, solo = true})
G.update(st3, 1000, 0.1, 0)
eq(st3.phase, 1, "no phases: phase 1")
eq(G.elementOf(st3), "fire", "no phases: the profile's element")

-- the core's health rule: H keeps the share
local m1, h1 = K.scaled(1000, 500, 1.08)
eq(m1, 1080, "the new maximum")
eq(h1, 540, "the share kept")
eq(K.scaled(1000, 1000, 1), nil, "H 1 moves nothing")
eq(K.scaled(0, 0, 1.1), nil, "no maximum")

-- O981: the effect layers. The generated list names every boss of the config, in order, one shader id a phase that turns the
-- accent (Caelith: phases 2 and 3 of its fight), ids without a gap from 27 (shaders.xml)
local FX = dofile("data/lib/chaos_campaign_boss_fx.lua")
eq(FX.pair, 120, "the layers come with the outfits of pair 120")
eq(#FX.bosses, ACTS, "one row an act boss (the chapter bosses have no layer of their own)")
local nextId = 27
for i, b in ipairs(FX.bosses) do
	eq(b.name, cfg.bosses[i].name, "fx row " .. i .. " is the config's boss")
	local prof = mech.profiles[b.name:lower()]
	eq(#b.phases, 1 + (prof and prof.phases and #prof.phases or 0), b.name .. ": a shader for its own accent and each fight phase")
	for _, p in ipairs(b.phases) do
		eq(p.id, nextId, b.name .. ": shader id in order")
		nextId = nextId + 1
		check(p.shader:match("^chaos_boss_") ~= nil, b.name .. ": shader name " .. p.shader)
		check(({ember = true, frost = true, drip = true, void = true})[p.theme], b.name .. ": a particle theme of CLAUDE.md")
		check(read("../client/overlay/data/shaders/chaos_outfit_boss_" .. p.shader:sub(12) .. ".frag") ~= nil,
			b.name .. ": the client has the shader file of " .. p.shader)
	end
end
eq(FX.bosses[7].phases[3].element, "death", "Caelith phase 3: the void of its fight")
eq(K.shaderFor(FX, "Caelith", 1, 120), 33, "Caelith phase 1")
eq(K.shaderFor(FX, "caelith", 2, 120), 34, "phase 2, any case")
eq(K.shaderFor(FX, "Caelith", 3, 121), 35, "phase 3")
eq(K.shaderFor(FX, "Caelith", 9, 120), 35, "a phase past the last keeps the last")
eq(K.shaderFor(FX, "Grael", 2, 120), 28, "a boss without phases keeps its own")
eq(K.shaderFor(FX, "Caelith", 1, 119), nil, "below pair 120: no layer (a stand-in look)")
eq(K.shaderFor(FX, "Caelith", 1, nil), nil, "no recorded pair: no layer")
eq(K.shaderFor(FX, "Grave Rat", 1, 120), nil, "another monster")
eq(K.shaderFor(FX, "Noctivar the Last Horizon", 1, 122), nil, "a chapter boss: no layer")
eq(K.shaderFor(nil, "Caelith", 1, 120), nil, "no fx table")
eq(K.parsePair("-- x\nchaosClientPair = 120 -- note\n"), 120, "the pair of config.lua")
eq(K.parsePair("chaosClientPair = 98"), 98, "on the first line")
eq(K.parsePair("foo = 1"), nil, "no pair line")
-- O981 b: every phase's shader of a boss, for the tester bots
local ids = K.phaseShaders(FX, "Caelith", 120)
eq(ids and table.concat(ids, ","), "33,34,35", "Caelith: the shader of each phase")
eq(table.concat(K.phaseShaders(FX, "grael", 120), ","), "28", "Grael: one phase")
eq(K.phaseShaders(FX, "Caelith", 119), nil, "below pair 120: none")
eq(K.phaseShaders(FX, "Grave Rat", 120), nil, "another monster: none")

-- campaign_bosses.lua on a mocked engine
local events, spawnCb = {}, nil
EventCallback = setmetatable({}, {__index = {register = function(self) spawnCb = rawget(self, "onSpawn") end}})
function CreatureEvent(name)
	local ev = {name = name}
	function ev.register(self)
		events[name] = self
	end
	return setmetatable(ev, {__index = function(t, k) return rawget(t, k) end})
end
local factor = 1.05
local realFactor = Chaos.healthFactor
Chaos.healthFactor = function(level)
	return factor
end
dofile("data/scripts/chaos/campaign_bosses.lua")
local nextId = 0
local function monster(name, max, hp, master)
	nextId = nextId + 1
	local m = {name = name, max = max, hp = hp, reg = {}, id = 0x40000000 + nextId}
	function m:getId() return self.id end
	function m:isMonster() return true end
	function m:getName() return self.name end
	function m:getMaster() return master end
	function m:getMaxHealth() return self.max end
	function m:getHealth() return self.hp end
	function m:setMaxHealth(v) self.max = v end
	function m:setHealth(v) self.hp = math.min(v, self.max) end
	function m:registerEvent(e) self.reg[e] = true end
	function m:unregisterEvent(e) self.reg[e] = nil end
	m.outfit = {lookType = 3772, lookShader = 0}
	m.sets = 0
	function m:getOutfit()
		local o = {}
		for k, v in pairs(self.outfit) do o[k] = v end
		return o
	end
	function m:setOutfit(o) self.outfit = o; self.sets = self.sets + 1 end
	return m
end
check(spawnCb ~= nil and events.ChaosCampaignBossHealth ~= nil, "the spawn callback and the think event are registered")
local boss = monster("Caelith", 45868, 45868)
check(spawnCb(boss, nil, false, false) == true, "the spawn goes on")
check(boss.reg.ChaosCampaignBossHealth, "an act boss gets the health event")
events.ChaosCampaignBossHealth.onThink(boss, 100)
eq(boss.max, math.floor(45868 * factor + 0.5), "the maximum x H")
eq(boss.hp, boss.max, "full health kept full")
check(not boss.reg.ChaosCampaignBossHealth, "the event runs once")
local hurt = monster("Grael", 10000, 4000)
events.ChaosCampaignBossHealth.onThink(hurt, 100)
eq(hurt.max, 10500, "a hurt boss: the maximum x H")
eq(hurt.hp, 4200, "a hurt boss keeps its share")
local other = monster("Grave Rat", 100, 100)
spawnCb(other, nil, false, false)
check(not other.reg.ChaosCampaignBossHealth, "another monster gets no event")
local summon = monster("Grael", 100, 100, {})
spawnCb(summon, nil, false, false)
check(not summon.reg.ChaosCampaignBossHealth, "a summon by the name gets no event")
factor = 1
local plain = monster("Velkara", 32371, 32371)
eq(ChaosCampaignBosses.applyHealth(plain), nil, "H 1 (the ranks off) moves nothing")
eq(plain.max, 32371, "the file health kept")
Chaos.healthFactor = realFactor

-- the layer on the mocked engine: none below pair 120, the boss's own at the first think, swapped at the phases
eq(boss.outfit.lookShader, 0, "no recorded pair (tests): no layer at the think")
ChaosCampaignBosses.pair = 120
local cael = monster("Caelith", 1000, 1000)
events.ChaosCampaignBossHealth.onThink(cael, 100)
eq(cael.outfit.lookShader, 33, "pair 120: the layer of its accent at the first think")
eq(cael.outfit.lookType, 3772, "the look kept")
eq(ChaosCampaignBosses.onPhase(cael, 2), 34, "phase 2: the holy turn")
eq(cael.outfit.lookShader, 34, "phase 2 set")
eq(ChaosCampaignBosses.onPhase(cael, 3), 35, "phase 3: the void turn")
local sets = cael.sets
eq(ChaosCampaignBosses.onPhase(cael, 3), 35, "the same phase again")
eq(cael.sets, sets, "no second outfit packet for the same shader")
local log = ChaosCampaignBosses.layers[cael:getId()]
eq(log and #log, 3, "O981 b: one note per layer set (the same shader again is no note)")
eq(log and (log[1].phase .. ":" .. log[1].id .. " " .. log[2].phase .. ":" .. log[2].id .. " " .. log[3].phase .. ":" .. log[3].id),
	"1:33 2:34 3:35", "the notes in order, phase and shader")
eq(table.concat(ChaosCampaignBosses.phaseShaders("Caelith"), ","), "33,34,35", "X.phaseShaders at the recorded pair")
local th = monster("Thraxas", 1000, 1000)
eq(ChaosCampaignBosses.onPhase(th, 2), 32, "a boss without phases keeps its own")
eq(ChaosCampaignBosses.onPhase(monster("Grave Rat", 10, 10), 2), nil, "another monster: nothing")
ChaosCampaignBosses.pair = 119
local old = monster("Malchior", 1000, 1000)
eq(ChaosCampaignBosses.applyLayer(old, 1), nil, "pair 119: nothing")
eq(old.sets, 0, "no outfit change below pair 120")
eq(ChaosCampaignBosses.layers[old:getId()], nil, "no note below pair 120")
eq(ChaosCampaignBosses.phaseShaders("Caelith"), nil, "X.phaseShaders: nil below pair 120")

-- O989: the hit cap of the act bosses (campaign_bosses_config.lua hitCap, a source of ChaosHitCap). The numbers are the reasoned ones of
-- campaign_boss_balance_config.lua (tools/campaign_boss_model.py --check holds them); the rule here
local bal = dofile("data/scripts/chaos/campaign_boss_balance_config.lua")
check(cfg.hitCap and cfg.hitCap.enabled == true, "O989: the hit cap is on")
eq(cfg.hitCap.share, bal.hitCap.share, "O989: the plain share is the balance config's")
eq(cfg.hitCap.telegraph, bal.hitCap.telegraph, "O989: the marked share is the balance config's")
eq(K.hitCapShare(cfg, false), 0.40, "O989: a plain hit 40% of the pool")
eq(K.hitCapShare(cfg, true), 0.60, "O989: a marked hit 60%")
eq(K.hitCapShare({hitCap = {enabled = false, share = 0.4, telegraph = 0.6}}, false), nil, "O989: off: no cap")
eq(K.hitCapShare({hitCap = {enabled = true, share = 1.5, telegraph = 0.6}}, false), nil, "O989: a share above 1: no cap")
eq(K.hitCapShare({}, false), nil, "O989: no block: no cap")
local facts = {victimPlayer = true, attackerMonster = true, attackerMaster = false, name = "Caelith"}
eq(K.capShare(cfg, facts), 0.40, "O989: Caelith on a player")
facts.scripted = true
eq(K.capShare(cfg, facts), 0.60, "O989: Caelith's marked attack")
eq(K.capShare(cfg, {victimPlayer = true, attackerMonster = true, name = "velkara"}), 0.40, "O989: the name in any case")
eq(K.capShare(cfg, {victimPlayer = true, attackerMonster = true, name = "Grave Rat"}), nil, "O989: another monster: not this source")
eq(K.capShare(cfg, {victimPlayer = true, attackerMonster = true, attackerMaster = true, name = "Caelith"}), nil, "O989: a summon: nil")
eq(K.capShare(cfg, {victimPlayer = false, attackerMonster = true, name = "Caelith"}), nil, "O989: on a monster: nil")
eq(K.capShare(cfg, {victimPlayer = true, attackerMonster = false, name = "Caelith"}), nil, "O989: a player attacker (PvP): nil")
eq(K.capShare(cfg, nil), nil, "O989: no facts: nil")
-- the engine side: the source is registered and reads the creatures
check(ChaosHitCap and ChaosHitCap.sources and ChaosHitCap.sources.campaign == ChaosCampaignBosses.capShare, "O989: source \"campaign\" registered")
local function player()
	local p = {}
	function p:isPlayer() return true end
	return p
end
local cb = monster("Caelith", 1000, 1000)
eq(ChaosCampaignBosses.capShare(cb, player()), 0.40, "O989: X.capShare: Caelith on a player")
ChaosBossMech = {scriptedHit = function(a) return a == cb end}
eq(ChaosCampaignBosses.capShare(cb, player()), 0.60, "O989: X.capShare: while its scripted hit is dealt")
ChaosBossMech = nil
eq(ChaosCampaignBosses.capShare(monster("Caelith", 1000, 1000, player()), player()), nil, "O989: X.capShare: a summon named so: nil")
eq(ChaosCampaignBosses.capShare(monster("Grave Rat", 10, 10), player()), nil, "O989: X.capShare: another monster: nil")
eq(ChaosHitCap.shareOf(cb, player()), 0.40, "O989: ChaosHitCap.shareOf sees the campaign source")
-- the cut itself (hitcap_core.lua): a 57% hit (the O981 c live hit) of a 10,000 health Mystic is cut to 4,000
local p1, s1, limit, capped = ChaosHitCapCore.cutHealth(0.40, -5700, 0, 10000, 10000, 0)
eq(p1, -4000, "O989: the 57% hit is cut to 40% of the health")
check(capped and limit == 4000, "O989: capped at 4,000")

print(string.format("campaign_bosses_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
