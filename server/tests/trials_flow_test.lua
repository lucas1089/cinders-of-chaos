-- Run from the server/ folder: luajit tests/trials_flow_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- The Vocation Trials with a mocked engine: trials.lua and trials_effects.lua load without errors and without clashing names
-- (a table of one file was once overwritten by a function of the other), and the choice / switch / bonus flow works
-- against a fake player: first pick free, the other node refused without a token, the switch costs a token and gold, the
-- node stats reach the passive bonus table, the picks survive a "tree reset" and are per vocation. Percent hits take
-- Chaos.percentBase (a Hollow Vessel: health + maximum energy shield).
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z][A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then fails = fails + 1; print("FAIL " .. what) end
end
local function eq(a, b, what) ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

-- engine mocks: only what the two files touch while loading
local registered = {}
local function eventMock(kind)
	return function(name)
		local e = setmetatable({name = name, kind = kind}, {__index = function() return function() end end})
		e.register = function() registered[#registered + 1] = e end
		return e
	end
end
CreatureEvent, GlobalEvent, TalkAction = eventMock("creature"), eventMock("global"), eventMock("talk")
EventCallback = setmetatable({}, {__index = function() return function() end end})
local spawnCallbacks = {}
function EventCallback.register(self, index) spawnCallbacks[#spawnCallbacks + 1] = rawget(self, "onSpawn") end
ChaosTierConfig = {skip = {}} -- monster_tiers.lua's table (the trial's monsters are never tiered)
Game = {}
dofile("data/lib/chaos_spell_events.lua")

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/trials_core.lua")
local ok1, e1 = pcall(dofile, "data/scripts/chaos/trials.lua")
ok(ok1, "trials.lua loads: " .. tostring(e1))
local ok2, e2 = pcall(dofile, "data/scripts/chaos/trials_effects.lua")
ok(ok2, "trials_effects.lua loads: " .. tostring(e2))
local T, M = ChaosTrials, ChaosTrialsCore
eq(type(T.state), "function", "T.state is trials.lua's client state")
eq(type(T.nodeState), "table", "T.nodeState is the effects file's per-player table")
eq(type(T.hooks.preHit) .. type(T.hooks.catch), "functionfunction", "the run's combat hooks are set")
eq(type(T.addBonuses), "function", "addBonuses")
ok(#registered >= 8, "events registered: " .. #registered)
-- spell event handlers are registered for cost and cooldown
local found = {}
for _, kind in ipairs({"cost", "cooldown"}) do
	for _, h in ipairs(ChaosSpellEvents.handlers[kind]) do
		if h.key == "chaostrials" then found[kind] = true end
	end
end
ok(found.cost and found.cooldown, "spell event handlers")
local cost = ChaosSpellEvents.handlers.cost[1]
ChaosPassiveCache = {[1] = {trialNodes = 1, spellCost = -20, spellCd = -15}}
local fake = {getId = function() return 1 end}
local mana = select(1, ChaosSpellEvents.onSpellCost(fake, "x", 1, 1, true, 1000, 0))
eq(mana, 800, "spellCost -20% applies")
eq(ChaosSpellEvents.onSpellCooldown(fake, "x", 1, 1, true, 1, 4000), 3400, "spellCd -15% applies")
ChaosPassiveCache = {[1] = {trialNodes = 1, spellCd = -50}}
eq(ChaosSpellEvents.onSpellCooldown(fake, "x", 1, 1, true, 1, 1500), 1000, "a cooldown never drops below 1 s")
ChaosPassiveCache = {}

-- a fake player
local function newPlayer(voc, level, gold)
	local p = {voc = voc, level = level, gold = gold, storage = {}, applied = 0}
	p.getVocation = function() return {getId = function() return p.voc end} end
	p.getLevel = function() return p.level end
	p.getId = function() return 77 end
	p.getStorageValue = function(_, k) return p.storage[k] or -1 end
	p.setStorageValue = function(_, k, v) p.storage[k] = v end
	p.removeTotalMoney = function(_, amount) if p.gold >= amount then p.gold = p.gold - amount return true end return false end
	p.getMoney = function() return p.gold end
	p.removeMoney = p.removeTotalMoney
	p.isPzLocked = function() return false end
	p.hasCondition = function() return false end
	p.sendExtendedOpcode = function() end
	return p
end
local applied = 0
ChaosPassiveTree = ChaosPassiveTree or {}
ChaosPassiveTree.apply = function() applied = applied + 1 end
local achieved = {}
ChaosAchievements = {progress = function(_, k, v) achieved[k] = (achieved[k] or 0) + v end, set = function(_, k, v) achieved[k] = v end}

local S = Chaos.trials.storage
local p = newPlayer(8, 300, 1000000) -- a Juggernaut
local done, text = T.choose(p, 1, 1)
ok(not done and text:find("Locked"), "nothing is open before a clear: " .. tostring(text))
p:setStorageValue(S.tierBase + 8, 1) -- Normal cleared
done, text = T.choose(p, 1, 1)
ok(done and text:find("is yours"), "the first pick is free: " .. tostring(text))
eq(p.gold, 1000000, "free: no gold taken"); eq(applied, 1, "bonuses re-applied")
eq(achieved.trial_nodes, 1, "achievement stat: nodes held")
done, text = T.choose(p, 1, 2)
ok(not done and text:find("Trial Token"), "the other node is refused without a token: " .. tostring(text))
eq(T.picks(p, 8)[1], 1, "still holding the first")
-- the node reaches the bonus table
local pre = {takeAll = 3, dealAll = 5}
local bonuses = {takeAll = 3, dealAll = 5}
T.addBonuses(p, bonuses)
local held = M.pairsOf(8)[1].a
for key, v in pairs(held.fx) do eq(bonuses[key], (pre[key] or 0) + v, "fx " .. key .. " summed into the bonus table") end
for key, v in pairs(held.cost) do eq(bonuses[key], (pre[key] or 0) + v, "cost " .. key .. " summed into the bonus table") end
eq(bonuses.trialNodes, 1, "one node held")
-- a token and not enough gold
p:setStorageValue(S.tokens, 1)
p.gold = 100
done, text = T.choose(p, 1, 2)
ok(not done and text:find("gold"), "not enough gold: " .. tostring(text))
eq(p:getStorageValue(S.tokens), 1, "the token is kept when the gold is missing")
p.gold = 1000000
done, text = T.choose(p, 1, 2)
ok(done, "the switch works with a token and gold: " .. tostring(text))
eq(p.gold, 1000000 - 300 * Chaos.trials.switch.goldPerLevel, "gold taken by level")
eq(p:getStorageValue(S.tokens), 0, "token spent")
eq(T.picks(p, 8)[1], 2, "now holding the other node")
eq(achieved.trial_switches, 1, "achievement: a switch")
-- Steelblood (Juggernaut pair 2 B, +8% max health) reaches the bonus table apart from the tree's sum (outside its cap) and
-- leaves it again when the other node is chosen
do
	local jp = newPlayer(8, 300, 1000000)
	jp:setStorageValue(S.tierBase + 8, 2)
	jp:setStorageValue(S.tokens, 2)
	ok(T.choose(jp, 2, 1), "Juggernaut pair 2: the first node")
	ok(T.choose(jp, 2, 2), "Juggernaut pair 2: switched to Steelblood")
	local vb = {vitality = 55}
	T.addBonuses(jp, vb)
	eq(vb.vitality, 63, "Steelblood adds to the tree's vitality")
	eq(vb.trialVitality, 8, "and is named apart for the cap")
	ok(T.choose(jp, 2, 1), "switched back")
	vb = {vitality = 55}
	T.addBonuses(jp, vb)
	eq(vb.vitality, 55, "the old node's vitality is gone")
	eq(vb.trialVitality, nil, "no trial vitality left")
end
-- a locked pair, the same node, a bad pair
ok(not T.choose(p, 3, 1), "pair 3 is locked")
ok(not T.choose(p, 1, 2), "holding it already")
ok(not T.choose(p, 9, 1) and not T.choose(p, 1, 5), "out of range")
-- tier 3: all three pairs
p:setStorageValue(S.tierBase + 8, 3)
ok(T.choose(p, 2, 1) and T.choose(p, 3, 2), "free picks of pairs 2 and 3")
local b2 = {}
T.addBonuses(p, b2)
eq(b2.trialNodes, 3, "three nodes held")
eq(achieved.trial_nodes, 3, "three nodes achievement stat")
-- other vocations do not see these picks, the picks survive a tree reset (nothing in the passive tree touches them)
local q = newPlayer(14, 300, 0)
q.storage = p.storage
local b3 = {}
T.addBonuses(q, b3)
eq(b3.trialNodes, nil, "another vocation holds nothing of the Juggernaut's")
local u = newPlayer(99, 300, 0)
local b4 = {}
T.addBonuses(u, b4)
eq(next(b4), nil, "a vocation without a trial gets nothing")
-- giving a pair up costs the same as a switch
p:setStorageValue(S.tokens, 1)
done = T.choose(p, 3, 0)
ok(done and T.picks(p, 8)[3] == 0, "giving a pair up")
eq(p:getStorageValue(S.tokens), 0, "...costs a token")
-- state for the client
local st = T.state(p)
ok(st.supported and st.tier == 3 and #st.pairs == 3, "client state")
-- during a run nothing changes
T.runs[77] = {over = false}
done, text = T.choose(p, 1, 1)
ok(not done and text:find("during a trial"), "no changes during a trial")
T.runs[77] = nil

-- O871 phase 2: the Trial Tokens merged into Conquest Tokens (currency_merge_config.lua trial_tokens). A switch costs the merge's
-- price (10 Conquest Tokens) and gold; the old storage is not read; a repeat clear pays the Conquest source trial_tokens
do
	ok(not T.merged(), "no merge system loaded: the old Trial Tokens")
	dofile("data/scripts/chaos/currency_merge_core.lua")
	local mcfg = dofile("data/scripts/chaos/currency_merge_config.lua")
	ChaosCurrencyMerge = {
		on = function(k) return ChaosCurrencyMergeCore.row(mcfg, k) ~= nil end,
		rate = function(k) local r = ChaosCurrencyMergeCore.row(mcfg, k) return r and r.rate end,
		price = function(k, old) return ChaosCurrencyMergeCore.price(mcfg, k, old) end
	}
	local wallet, spent, grants, failSpend = {}, {}, {}, false
	ChaosConquest = {
		balance = function(pl) return wallet[pl] or 0 end,
		spend = function(pl, price, what)
			if failSpend or (wallet[pl] or 0) < price then return false end
			wallet[pl] = wallet[pl] - price
			spent[#spent + 1] = what
			return true
		end,
		grant = function(pl, key, amount, detail)
			grants[#grants + 1] = {key = key, amount = amount, detail = detail}
			wallet[pl] = (wallet[pl] or 0) + amount
			return amount
		end
	}
	ok(T.merged(), "the merge is live")
	local cp = newPlayer(8, 300, 1000000)
	cp.bank = 0
	cp.getBankBalance = function() return cp.bank end
	cp.setBankBalance = function(_, v) cp.bank = v end
	cp:setStorageValue(S.tierBase + 8, 1)
	cp:setStorageValue(S.tokens, 5) -- old Trial Tokens: the migration's, never spent here
	ok(T.choose(cp, 1, 1), "first pick free")
	local d, tx = T.choose(cp, 1, 2)
	ok(not d and tx:find("10 Conquest Tokens", 1, true), "a switch needs 10 Conquest Tokens: " .. tostring(tx))
	wallet[cp] = 12
	d, tx = T.choose(cp, 1, 2)
	ok(d and tx:find("10 Conquest Tokens", 1, true), "the switch is paid in Conquest Tokens: " .. tostring(tx))
	eq(wallet[cp], 2, "10 Conquest Tokens spent")
	eq(spent[#spent], "trial:switch", "the Conquest log names the switch")
	eq(cp:getStorageValue(S.tokens), 5, "the old storage is not touched")
	eq(cp.gold, 1000000 - 300 * Chaos.trials.switch.goldPerLevel, "the gold too")
	-- a balance spent elsewhere between the check and the spend: the gold comes back
	wallet[cp] = 10
	failSpend = true
	local goldBefore = cp.gold
	d, tx = T.choose(cp, 1, 1)
	ok(not d, "the spend failed: no switch")
	eq(cp.bank, goldBefore - cp.gold, "the gold went back to the bank")
	eq(T.picks(cp, 8)[1], 2, "still the switched node")
	failSpend = false
	local cst = T.state(cp)
	eq(cst.currency, "conquest", "client state: merged")
	eq(cst.switchTokens, 10, "client state: the switch price")
	eq(cst.repeatTokens, 10, "client state: a repeat pays 10")
	eq(cst.tokens, 10, "client state: the Conquest balance")
	eq(cst.maxTokens, nil, "client state: no hold")
	-- a repeat clear (the week's repeat rewards used up: no gold, no orbs) pays the Conquest source, not the storage
	do
		local said = {}
		cp.getMaxHealth, cp.getHealth = function() return 100 end, function() return 100 end
		cp.getMaxMana, cp.getMana, cp.addMana = function() return 10 end, function() return 10 end, function() end
		cp.removeCondition, cp.unregisterEvent, cp.save = function() end, function() end, function() end
		cp.sendTextMessage = function(_, _, t) said[#said + 1] = t end
		cp.getPosition = function() return {x = 1, y = 1, z = 7, sendMagicEffect = function() end} end
		local oldPlayer, oldMonster, oldAdd, oldHeal, oldSend = Player, Monster, addEvent, Chaos.heal, Chaos.send
		Chaos.send = function() end
		Player, Monster, addEvent = function() return cp end, function() return nil end, function() end
		Chaos.heal = function() end
		cp:setStorageValue(S.weekKey, M.weekKey())
		cp:setStorageValue(S.weekCount, 99)
		cp:setStorageValue(S.weekBank, 0)
		T.runs[88] = {pid = 88, voc = 8, tier = 1, tierDef = Chaos.trials.tiers[1], adds = {}, back = {x = 1, y = 1, z = 7}, slot = 1,
			L = {x1 = 0, y1 = 0, x2 = 1, y2 = 1, z = 7}}
		local before = #grants
		local okF, errF = pcall(T.finish, 88, "won")
		ok(okF, "a won repeat clear finishes: " .. tostring(errF))
		eq(#grants, before + 1, "one Conquest grant")
		local g = grants[#grants] or {}
		eq(g.key, "trial_tokens", "the Conquest source trial_tokens")
		eq(g.amount, 10, "1 Trial Token = 10 Conquest Tokens")
		eq(cp:getStorageValue(S.tokens), 5, "no Trial Token added to the old storage")
		local all = table.concat(said, "\n")
		ok(all:find("+10 Conquest Tokens", 1, true) ~= nil, "the clear names the tokens: " .. all)
		ok(all:find("Trial Token", 1, true) == nil, "no Trial Token text while merged: " .. all)
		Player, Monster, addEvent, Chaos.heal, Chaos.send = oldPlayer, oldMonster, oldAdd, oldHeal, oldSend
		T.runs[88] = nil
	end
	ChaosCurrencyMerge, ChaosConquest = nil, nil
	ok(not T.merged(), "merge off again")
end

-- instance limits (instance_limits.lua): every chamber in use -> the wait of the first run to end and a place in line;
-- the staff list shows each trial with its time left
do
	Player = function() return nil end
	Tile = function() return nil end
	Position = function(x, y, z) return {x = x, y = y, z = z} end
	addEvent = function() return 0 end
	dofile("data/scripts/chaos/instance_limits.lua")
	local mc, pz = Chaos.isMultiClient, Chaos.trials.enter.needProtectionZone
	Chaos.isMultiClient = function() return false end
	Chaos.trials.enter.needProtectionZone = false
	local ms = os.mtime and os.mtime() or os.time() * 1000
	for i = 1, Chaos.trials.room.grid.slots do
		T.runs[1000 + i] = {over = false, deadline = ms + (60 + i * 30) * 1000, slot = i, phase = "fight",
			tierDef = Chaos.trials.tiers[1]}
		T.slotBusy[i] = 1000 + i
	end
	p.getPosition = function() return {x = 100, y = 100, z = 7} end
	p.getGuid = function() return 77 end
	p.getName = function() return "Jugg" end
	local entered, why = T.enter(p, 1, {})
	ok(not entered and (why or ""):find("All trial chambers are busy. Try again in ~2 min. You are 1st in line", 1, true),
		"limits: busy with the wait: " .. tostring(why))
	local listed = 0
	for _, r in ipairs(ChaosInstanceLimits.runs()) do
		if r.key == "trials" and r.left and r.left > 0 then listed = listed + 1 end
	end
	eq(listed, Chaos.trials.room.grid.slots, "limits: every trial listed with its time left")
	for i = 1, Chaos.trials.room.grid.slots do
		T.runs[1000 + i], T.slotBusy[i] = nil, nil
	end
	Chaos.isMultiClient, Chaos.trials.enter.needProtectionZone = mc, pz
end

-- percent hits (the chamber's telegraphs and the monsters' scaled hits) take Chaos.percentBase: a Hollow Vessel counts
-- health + maximum energy shield, anyone else the maximum health
do
	local vessel = {getId = function() return 501 end, getMaxHealth = function() return 100 end, shield = 2000}
	local other = {getId = function() return 502 end, getMaxHealth = function() return 5000 end}
	local savedA, savedRandom = ChaosArchetypes, math.random
	ChaosArchetypes = {percentBase = function(pl) return pl:getMaxHealth() + (pl.shield or 0) end}
	Monster = function() return nil end
	local hits = {}
	doTargetCombat = function(_, target, _, mn, mx) hits[#hits + 1] = {id = target:getId(), mn = mn, mx = mx} end
	local tr = {raw = false}
	T.hurt(tr, vessel, 0.25)
	T.hurt(tr, other, 0.25)
	eq(hits[1] and hits[1].mn, -525, "trials telegraph: 25% of 100 health + 2000 shield")
	eq(hits[2] and hits[2].mn, -1250, "trials telegraph: 25% of 5000 health")
	eq(tr.raw, false, "raw flag cleared after the hit")
	math.random = function() return 0.5 end -- the hit's spread at its middle (x1.0)
	local add = {getId = function() return 9001 end, isMonster = function() return true end}
	for _, pl in ipairs({vessel, other}) do
		T.runs[pl:getId()] = {over = false, pid = pl:getId(), bossId = 9000, scale = {hit = 0.3, addHit = 0.1}}
	end
	T.monsterRun[9001] = vessel:getId()
	eq(T.hooks.preHit(vessel, add, -50, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_MELEE), -210,
		"trials monster hit: 10% of 100 health + 2000 shield")
	T.monsterRun[9001] = other:getId()
	eq(T.hooks.preHit(other, add, -50, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_MELEE), -500,
		"trials monster hit: 10% of 5000 health")
	-- the mana shield part (manashield.lua): the run's scaling too, so a mana shield never meets the monster's raw hit;
	-- 0 while the fallen player is shielded; the health event leaves the rest of a scaled hit alone
	local trialShield = ChaosManaShield.providers.trials
	local ctx = {primaryType = COMBAT_PHYSICALDAMAGE, secondaryType = COMBAT_NONE, origin = ORIGIN_MELEE}
	eq(trialShield.hit(other, add, 50, ctx), 500, "mana shield part: 10% of 5000 health")
	T.runs[502].shieldUntil = math.huge
	eq(trialShield.hit(other, add, 50, ctx), 0, "mana shield part: nothing while shielded after a fall")
	T.runs[502].shieldUntil = nil
	local outside = {getId = function() return 503 end}
	eq(trialShield.hit(outside, add, 50, ctx), nil, "outside a Trial, no nodes: does not apply")
	local nodeEvent
	for _, e in ipairs(registered) do
		if e.name == "ChaosTrialNodes" then nodeEvent = e end
	end
	other.isPlayer, other.getHealth = function() return true end, function() return 100000 end
	add.isPlayer, add.getMaster = function() return false end, function() return nil end
	ChaosManaShield.mark(502, 9001, ChaosManaShield.now(), {"trials"})
	eq(nodeEvent.onHealthChange(other, add, -40, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_MELEE), -40,
		"the rest of a mana shield hit is not replaced again")
	eq(nodeEvent.onHealthChange(other, add, -40, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_MELEE), -500,
		"the next hit is")
	T.runs[501], T.runs[502], T.monsterRun[9001] = nil, nil, nil
	ChaosArchetypes, math.random = savedA, savedRandom
end

-- O474: the Trials' "damage over time" nodes (dealDot) reach a scripted tick of a dot spell; "spell damage" (dealSpell) does not
do
	dofile("data/scripts/chaos/dot_config.lua")
	dofile("data/scripts/chaos/dot_core.lua")
	local nodeEvent
	for _, e in ipairs(registered) do
		if e.name == "ChaosTrialNodes" then nodeEvent = e end
	end
	local store = {}
	local owner = {getId = function() return 610 end, isPlayer = function() return true end, getHealth = function() return 1000 end,
		getMaxHealth = function() return 1000 end, getMaster = function() return nil end,
		getStorageValue = function(_, k) local v = store[k]; if v == nil then return -1 end return v end,
		setStorageValue = function(_, k, v) store[k] = v end}
	local foe = {getId = function() return 9610 end, isPlayer = function() return false end, getHealth = function() return 1000 end,
		getMaxHealth = function() return 1000 end, getMaster = function() return nil end}
	local savedCache = ChaosPassiveCache
	ChaosPassiveCache = {[610] = {trialNodes = 1, dealSpell = 10, dealDot = 50}}
	local plain = nodeEvent.onHealthChange(foe, owner, -100, COMBAT_FIREDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
	eq(plain, -110, "a plain spell hit takes the spell damage node (+10%)")
	local tick
	ChaosDot.run(owner, foe, function()
		tick = nodeEvent.onHealthChange(foe, owner, -100, COMBAT_FIREDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
	end)
	eq(tick, -150, "O474: a scripted tick takes the damage over time node (+50%) and not the spell one")
	eq(nodeEvent.onHealthChange(foe, owner, -100, COMBAT_FIREDAMAGE, 0, COMBAT_NONE, ORIGIN_CONDITION), -150,
		"an engine condition tick takes it as before")
	ChaosPassiveCache = savedCache
end

-- O187: the Marked Cutthroat and the other trial monsters. Kills are credited, nothing else stands in a running chamber.
do
	eq(ChaosTierConfig.skip["trial thrall"], true, "the thralls get no tier (so no ambush copy)")
	eq(ChaosTierConfig.skip["trial warden"], true, "the warden gets no tier")
	local L = M.layout(3)
	local inside = {x = L.center.x, y = L.center.y, z = L.z}
	local outside = {x = 100, y = 100, z = 7}
	local savedPlayer = Player
	Player = function() return nil end
	local tr = {pid = 4401, L = L, famKey = "thief", fam = {}, tier = 3, tierDef = Chaos.trials.tiers[3], stage = {kind = "marks", count = 5},
		stages = {}, adds = {}, risen = {}, killed = 0, total = 6, markIdx = 1, markFlees = 0, killBase = 0, scale = {addHp = 100}}
	T.runs[4401] = tr
	eq(T.runAt(inside), tr, "runAt: the chamber of a running trial")
	eq(T.runAt(outside), nil, "runAt: nil outside")
	tr.over = true
	eq(T.runAt(inside), nil, "runAt: nil once the trial is over")
	tr.over = nil
	local function creature(id)
		return {getId = function() return id end, getPosition = function() return inside end}
	end
	eq(T.isTrialMonster(creature(8801)), false, "isTrialMonster: unknown id")
	T.monsterRun[8801] = 4401
	eq(T.isTrialMonster(creature(8801)), true, "isTrialMonster: a trial monster")
	T.monsterRun[8801] = nil
	-- the map's own respawn is refused in the chamber; a monster made by a script (the trial's own) is not
	local guard
	for _, cb in ipairs(spawnCallbacks) do
		if cb(nil, outside, false, false) == true and cb(nil, inside, false, false) == false then guard = cb end
	end
	ok(guard ~= nil, "a spawn callback refuses the map respawn inside a running trial")
	if guard then
		eq(guard(nil, inside, false, true), true, "a script-made monster (the trial's own) is allowed")
		eq(guard(nil, inside, true, false), true, "the server start is allowed")
		eq(guard(nil, outside, false, false), true, "outside: allowed")
	end
	-- the death event credits a mark
	local death
	for _, e in ipairs(registered) do
		if e.name == "ChaosTrialMonsterDeath" then death = e end
	end
	ok(death ~= nil, "death event registered")
	T.monsterRun[8802], tr.adds[8802], tr.markId = 4401, true, 8802
	death.onDeath(creature(8802), nil, nil, nil)
	eq(tr.killed, 1, "a mark kill is credited")
	eq(tr.markId, nil, "the mark is cleared")
	eq(tr.adds[8802], nil, "and no longer an add")
	eq(T.monsterRun[8802], nil, "and no longer a trial monster")
	-- a wave thrall counts; one that stood up again (necromancer) does not count a second time
	tr.famKey, tr.stage, tr.killed = "warrior", {kind = "wave"}, 0
	T.monsterRun[8803], tr.adds[8803] = 4401, true
	death.onDeath(creature(8803), nil, nil, nil)
	eq(tr.killed, 1, "a wave thrall is credited")
	T.monsterRun[8804], tr.adds[8804], tr.risen[8804] = 4401, true, true
	death.onDeath(creature(8804), nil, nil, nil)
	eq(tr.killed, 1, "a risen thrall was counted when it fell the first time")
	-- O187 seen in a client (2026-11-26, V22): a Marked Cutthroat showed "[2]" (its type's estimate); a thrall is made
	-- with the level the trial is scaled to
	local savedCreate, savedLook, shown = Game.createMonster, ChaosArenaLook, "none"
	ChaosArenaLook = ChaosArenaLook or {}
	local savedSpot = ChaosArenaLook.freeSpot
	ChaosArenaLook.freeSpot = function(_, q) return q end
	Game.createMonster = function()
		shown = Chaos.spawnLevel
		return nil -- nothing made: spawnThrall returns before touching the monster
	end
	tr.scale.level = 800
	T.spawnThrall(tr, inside, 100)
	eq(shown, 800, "a thrall is made at the trial's level (shown over its name)")
	ChaosArenaLook.freeSpot, Game.createMonster = savedSpot, savedCreate
	ChaosArenaLook = savedLook
	T.runs[4401] = nil
	Player = savedPlayer
end

print(string.format("trials_flow_test: %d checks, %d failures", checks, fails))
if fails > 0 then os.exit(1) end
