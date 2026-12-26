-- Run from the server/ folder: luajit tests/rarityforge_test.lua (or lua5.3; CI runs both)
-- Rarity Forge (O931, rarityforge_core.lua, rarityforge_config.lua, rarityforge.lua): the config, the opcode and storages of
-- chaos_constants.lua, the steps (one rarity up, Divine the last), the checks (the refinement's), the gold (by item level,
-- never under 1.25 x the NPC gain: no loop with a Loot Buyer), the essences (any family, the most held first), the Divine
-- try (its chance from the chase pity, the certain n-th try); then rarityforge.lua on a mocked engine: a step, a refusal for
-- gold or essences (nothing taken), a Divine miss (the pity counts, the item stays), the certain try, the window.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/rarityforge_config.lua")
local layer = dofile("data/lib/chaos_craftlayer_config.lua")
dofile("data/scripts/chaos/rarityforge_core.lua")
dofile("data/scripts/chaos/chase_pity_core.lua")
local K = ChaosRarityForgeCore
local PC = ChaosChasePityCore
local pityCfg = dofile("data/scripts/chaos/chase_pity_config.lua")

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

-- ---------------------------------------------------------------- config and constants
local problems = K.validate(cfg)
eq(#problems, 0, "config problems (" .. table.concat(problems, "; ") .. ")")
eq(ChaosOpcodes.rarityForge, 180, "opcode in chaos_constants.lua")
eq(cfg.opcode, 180, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "rarityForge" then
		check(op ~= 180, "opcode 180 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 180, "180 is a reserved opcode " .. op)
end
eq(Chaos.storage.rarityForge, cfg.storage.base, "storage block")
for name, v in pairs(Chaos.storage) do
	if name ~= "rarityForge" and type(v) == "number" then
		check(v < 7103360 or v > 7103369, "storage block 7103360-7103369 also used by " .. name)
	end
end
local readme = io.open("README.md"):read("*a")
check(readme:find("| 7103360 - 7103369 | Rarity Forge", 1, true) ~= nil, "README storage row")
check(readme:find("Rarity Forge (O931)", 1, true) ~= nil, "README section")
local f = io.open("../client/overlay/modules/game_rarityforge/rarityforge.lua")
check(f ~= nil and f:read("*a"):find("180", 1, true) ~= nil, "the client module names 180")
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
for k, v in pairs(cfg.messages) do
	check(pt[v] ~= nil, "message " .. k .. " without pt-BR")
end
for k, v in pairs(K.reasons) do
	check(pt[v] ~= nil, "reason " .. k .. " without pt-BR")
end
local sinks = dofile("data/scripts/chaos/metrics_config.lua").goldSinks
local found = false
for _, s in ipairs(sinks) do
	found = found or s == cfg.sink
end
check(found, "the gold sink is listed in metrics_config.lua")
-- the chase pity source and its n
local src = PC.source(pityCfg, cfg.divine.pity)
check(src ~= nil, "the chase pity has the divine source")
eq(src.p, cfg.divine.chance, "the source's p is the Divine chance")
eq(src.n, PC.deriveN(cfg.divine.chance, src.ramp, pityCfg.maxShift), "n is the smallest that holds the 10% shift")
check(cfg.npcFloor >= 1.25, "the NPC floor")
-- the essence tiers exist
for i, s in ipairs(cfg.steps) do
	check(layer.essences.tiers[s.tier] ~= nil, "step " .. i .. ": an essence tier of the craft layer")
end

-- a broken config is told
check(#K.validate({storage = {}, steps = {{gold = 5, tier = 9, count = 0}}, divine = {chance = 2}, npcFloor = 1}) >= 5,
	"a broken config gives problems")

-- numbers of this test's own from here on: the config's are held above and by its model, and change without a change here
local function pin(c)
	c.steps = {{gold = 10000, tier = 1, count = 1}, {gold = 30000, tier = 1, count = 2}, {gold = 100000, tier = 2, count = 2},
		{gold = 300000, tier = 3, count = 2}, {gold = 600000, tier = 4, count = 1}}
	c.minLevel, c.npcFloor = 100, 1.25
	return c
end
pin(cfg)

-- ---------------------------------------------------------------- steps and checks
eq(K.step(cfg, 1), cfg.steps[1], "Common: the first step")
eq(K.step(cfg, 5), cfg.steps[5], "Legendary: the Divine step")
eq(K.step(cfg, 10), nil, "Divine: no step")
eq(K.step(cfg, 0), nil, "no rarity: no step")
eq(K.step(cfg, 7), cfg.steps[5], "an old Mythic counts as Legendary")
check(K.isDivineStep(5) and not K.isDivineStep(4), "the Divine step is the last")
local gear = {gear = true, rarity = 3}
check(K.check(cfg, gear, 200), "a Magic piece can be forged")
local _, why = K.check(cfg, gear, 50)
eq(why, "level", "under the level")
_, why = K.check(cfg, {gear = true, rarity = 3, unique = true}, 200)
eq(why, "unique", "a unique")
_, why = K.check(cfg, {gear = true, rarity = 3, ruined = true}, 200)
eq(why, "ruined", "ruined")
_, why = K.check(cfg, {gear = true, rarity = 3, corrupted = true}, 200)
eq(why, "corrupted", "corrupted")
_, why = K.check(cfg, {gear = true, rarity = 10}, 200)
eq(why, "max", "already Divine")
_, why = K.check(cfg, {gear = false, rarity = 3}, 200)
eq(why, "notGear", "not gear")

-- ---------------------------------------------------------------- gold
local g, fl = K.gold(cfg, 3, 0, 0, 0)
eq(g, cfg.steps[3].gold, "item level 0: the base")
check(not fl, "the floor is not set")
g = K.gold(cfg, 3, 100, 0, 0)
eq(g, cfg.steps[3].gold * 2, "item level 100: x2")
g = K.gold(cfg, 3, 400, 0, 0)
eq(g, math.ceil(cfg.steps[3].gold * 2.5), "the item level stops at 150")
g, fl = K.gold(cfg, 1, 0, 1000, 100000)
eq(g, math.ceil(1.25 * 99000), "the NPC gain sets the floor")
check(fl, "the floor is told")
-- no loop: the gold of a step is never under 1.25 x what an NPC pays more after it
for rank = 1, 5 do
	for _, ilvl in ipairs({0, 50, 150}) do
		for _, base in ipairs({100, 5000, 33834}) do
			local mult = {1, 1.5, 3, 6, 12, 24}
			local L = 1 + ilvl / 200
			local now, nextP = math.floor(base * mult[rank] * L), math.floor(base * mult[rank + 1] * L)
			local gg = K.gold(cfg, ChaosRarity.idOfRank(rank), ilvl, now, nextP)
			check(gg >= 1.25 * (nextP - now), "no NPC loop rank " .. rank .. " ilvl " .. ilvl .. " base " .. base)
		end
	end
end

-- ---------------------------------------------------------------- essences
eq(K.essenceId(layer, 1, 1), 60001, "the first essence")
eq(K.essenceId(layer, 6, 4), 60024, "the last essence")
local held = {[K.essenceId(layer, 2, 2)] = 1, [K.essenceId(layer, 5, 2)] = 3}
local function counter(id) return held[id] or 0 end
local plan, have = K.essencePlan(cfg, layer, {tier = 2, count = 2}, counter)
eq(have, 4, "four Lucid held")
eq(#plan, 1, "one family covers it")
eq(plan[1].id, K.essenceId(layer, 5, 2), "the family held most first")
plan = K.essencePlan(cfg, layer, {tier = 2, count = 4}, counter)
eq(#plan, 2, "two families")
eq(plan[1].n + plan[2].n, 4, "four taken")
plan, have = K.essencePlan(cfg, layer, {tier = 3, count = 1}, counter)
check(plan == nil and have == 0, "no Vivid held")

-- ---------------------------------------------------------------- the Divine try
local d = K.divine(cfg, PC, src, 0)
eq(d.chance, cfg.divine.chance, "the first try: the base chance")
eq(d.left, src.n, "n tries to the certain one")
check(not d.certain, "not certain")
d = K.divine(cfg, PC, src, src.n - 1)
check(d.certain and d.chance == 1 and d.left == 1, "the n-th try is certain")
d = K.divine(cfg, PC, src, 10)
check(d.chance > cfg.divine.chance, "the chance grows with the misses")
d = K.divine(cfg, PC, nil, 5)
eq(d.chance, cfg.divine.chance, "no pity: the plain chance")

-- ---------------------------------------------------------------- rarityforge.lua on a mocked engine
local sent, msgs, stor = {}, {}, {}
local events = {}
local function event(name)
	local e = {name = name}
	function e:type() end
	function e:register() events[name] = self end
	return e
end
CreatureEvent = event
Chaos.t = function(_, text, ...) if select("#", ...) > 0 then return string.format(text, ...) end return text end
Chaos.send = function(_, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} end
Chaos.decode = function(b) return b end
Chaos.limited = function() return false end
Chaos.saveCharacter = function() return true end
local paid, sinkName = 0, nil
local purse = 10000000
Chaos.pay = function(_, amount, _, sink)
	if purse < amount then return false end
	purse = purse - amount
	paid = paid + amount
	sinkName = sink
	return true
end
ChaosPay = {canPay = function(_, a) return purse >= a end, total = function() return purse end}
ItemType = function(id) return {getClientId = function() return id - 100 end} end
ChaosCraftLayerConfig = layer
local item = {id = 2400, rarity = 3, custom = {chaos_ilvl = 100}}
function item:getId() return self.id end
function item:getCustomAttribute(k) return self.custom[k] end
ChaosCrafting = {itemName = function() return "a fine blade" end, rarityName = function(r) return ChaosRarity.name(r) end}
local raised = 0
ChaosConquest = {
	refineInfo = function(it) return {gear = true, rarity = it.rarity, unique = false, ruined = false, corrupted = false} end,
	raiseRarity = function(_, it, from)
		raised = raised + 1
		it.rarity = ChaosRarity.idOfRank(ChaosRarity.rank(from) + 1)
		return it.rarity, " New modifier: x."
	end
}
ChaosItemPrices = {instanceInfo = function(it) return {rarity = it.rarity, ilvl = 100} end,
	priceFor = function(_, info) return 1000 * ({1, 1.5, 3, 6, 12, 24})[ChaosRarity.rank(info.rarity)] end}
local bag = {}
local player = {}
function player:getGuid() return 9 end
function player:getLevel() return 500 end
function player:getStorageValue(k) return stor[k] or -1 end
function player:setStorageValue(k, v) stor[k] = v end
function player:sendTextMessage(_, t) msgs[#msgs + 1] = t end
function player:registerEvent() end
function player:getSlotItem(s) return s == CONST_SLOT_LEFT and item or nil end
function player:getItemCount(id) return bag[id] or 0 end
function player:removeItem(id, c)
	if (bag[id] or 0) < c then return false end
	bag[id] = bag[id] - c
	return true
end
function player:addItem(id, c) bag[id] = (bag[id] or 0) + c end
-- the chase pity glue
ChaosChasePity = nil
TalkAction = function() local t = {} function t:separator() end function t:register() end return t end
dofile("data/scripts/chaos/chase_pity.lua")

local realDofile = dofile
dofile = function(path)
	local r = realDofile(path)
	if path == "data/scripts/chaos/rarityforge_config.lua" then
		pin(r).enabled = true
	end
	return r
end
dofile("data/scripts/chaos/rarityforge.lua")
dofile = realDofile
local X = ChaosRarityForge
local function op(action, data)
	events.ChaosRarityForgeExtended.onExtendedOpcode(player, 180, {action = action, data = data or {}})
end
local function last(action)
	for i = #sent, 1, -1 do
		if sent[i].action == action then
			return sent[i].data
		end
	end
end

-- the window
op("open")
local st = last("state")
check(st and #st.rows == 1, "one worn item")
local row = st.rows[1]
eq(row.r, 3, "Magic")
eq(row.g, cfg.steps[3].gold * 2, "the gold at item level 100")
eq(row.et, "Lucid", "the essence tier")
eq(row.ec, 2, "two of them")
eq(row.eh, 0, "none held")
check(row.ok == nil and row.why ~= nil, "not ready: the reason")
eq(row.ch, 1, "a certain step")
-- as the client: the slot with the client id, the rarity and the gold of its row
local function forge(change)
	op("open")
	local r = last("state").rows[1] or {}
	local d = {slot = CONST_SLOT_LEFT, c = r.c, r = r.r, g = r.g}
	for k, v in pairs(change or {}) do d[k] = v end
	op("forge", d)
end
-- no essences: nothing taken
forge()
check(last("result").ok == false, "refused without essences")
eq(paid, 0, "no gold taken")
eq(item.rarity, 3, "the item stays")
-- essences held: the step
bag[K.essenceId(layer, 1, 2)] = 5
forge()
check(last("result").ok == true, "forged")
eq(item.rarity, 4, "Magic -> Rare")
eq(paid, cfg.steps[3].gold * 2, "the gold paid")
eq(sinkName, "rarityforge", "as the rarityforge sink")
eq(bag[K.essenceId(layer, 1, 2)], 3, "two essences taken")
eq(stor[cfg.storage.base + cfg.storage.steps], 1, "a step counted")
-- O1168: another item, rarity or price than the row showed, or none told: nothing is taken and the new state is sent
bag[K.essenceId(layer, 3, 3)] = 4
for what, change in pairs({c = {c = 1}, r = {r = 3}, g = {g = 5}}) do
	local gold = paid
	forge(change)
	check(last("result").ok == false, "refused: another " .. what)
	eq(paid, gold, "no gold taken") eq(bag[K.essenceId(layer, 3, 3)], 4, "no essence taken")
	eq(item.rarity, 4, "the item stays") eq(sent[#sent].action, "state", "the new state is sent")
end
op("forge", {slot = CONST_SLOT_LEFT})
check(last("result").ok == false and item.rarity == 4, "refused without the facts of the row")
-- not enough gold: essences are not taken
purse = 10
bag[K.essenceId(layer, 3, 3)] = 4
forge()
check(last("result").ok == false, "refused for gold")
eq(bag[K.essenceId(layer, 3, 3)], 4, "the essences stay")
eq(item.rarity, 4, "the item stays")
purse = 100000000
forge()
eq(item.rarity, 5, "Rare -> Legendary")
-- the Divine step: a miss counts in the chase pity, the item stays
bag[K.essenceId(layer, 4, 4)] = 100
X.random = function() return 0.99 end
local before = raised
forge()
eq(item.rarity, 5, "a missed Divine try keeps the item")
eq(raised, before, "nothing raised")
eq(ChaosChasePity.misses(player, "divine"), 1, "the miss is counted")
check(last("result").ok == false, "the miss is told")
st = last("state")
check(st.rows[1].dv == 1 and st.rows[1].ch > cfg.divine.chance, "the next chance shown, higher")
eq(st.rows[1].left, src.n - 1, "the tries to the certain one")
-- the certain try
stor[pityCfg.storage.base + src.slot] = src.n - 1
forge()
eq(item.rarity, 10, "the n-th try is Divine")
eq(ChaosChasePity.misses(player, "divine"), 0, "the count resets")
eq(stor[cfg.storage.base + cfg.storage.divine], 1, "a Divine step counted")
-- Divine: no more steps
op("open")
st = last("state")
check(st.rows[1].g == nil and st.rows[1].ok == nil, "Divine: nothing to forge")
-- another opcode is ignored
local b = #sent
events.ChaosRarityForgeExtended.onExtendedOpcode(player, 179, {action = "open", data = {}})
eq(#sent, b, "another opcode")

-- login hello: sent only when enabled (the client hides the Rarity tab while off)
b = #sent
events.ChaosRarityForgeLogin.onLogin(player)
check(#sent == b + 1 and sent[#sent].op == 180 and sent[#sent].action == "hello", "login sends hello while enabled")
X.config.enabled = false
b = #sent
events.ChaosRarityForgeLogin.onLogin(player)
eq(#sent, b, "login sends no hello while disabled")
X.config.enabled = true

print(string.format("rarityforge_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
