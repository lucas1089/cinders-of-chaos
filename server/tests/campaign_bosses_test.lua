-- Run from the server/ folder: luajit tests/campaign_bosses_test.lua (or lua5.3; CI runs both)
-- The act bosses of the campaign (O966): the config against the campaign world's zone bosses and the monster files, a
-- boss_mechanics profile for each, the three phases of Caelith through boss_mechanics_core G.update (the phase element
-- and the mechanics of each phase), the balance of each profile, and campaign_bosses.lua on a mocked engine (H once at the
-- first think, the health share kept).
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

-- the seven bosses, one per act, in order, with the names of the campaign world's zones
eq(#cfg.bosses, 7, "seven act bosses")
local world = read("tools/areaplan/world/examples/campaign_world.json") or ""
local levels = {}
for i, b in ipairs(cfg.bosses) do
	eq(b.act, i - 1, b.name .. ": the act in order")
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
	check(csv:find("\n" .. b.name .. "," .. b.look .. ",", 1, true) ~= nil, b.name .. ": a row of monster_campaign_looks.csv")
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
local function monster(name, max, hp, master)
	local m = {name = name, max = max, hp = hp, reg = {}}
	function m:isMonster() return true end
	function m:getName() return self.name end
	function m:getMaster() return master end
	function m:getMaxHealth() return self.max end
	function m:getHealth() return self.hp end
	function m:setMaxHealth(v) self.max = v end
	function m:setHealth(v) self.hp = math.min(v, self.max) end
	function m:registerEvent(e) self.reg[e] = true end
	function m:unregisterEvent(e) self.reg[e] = nil end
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

print(string.format("campaign_bosses_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
