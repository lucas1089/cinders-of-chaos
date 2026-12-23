-- Run from the server/ folder: luajit tests/brews_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- Brews and vault keys (O1104): the configs against the item tables, the rules (level, refill, loot rows), the engine file on a mocked
-- engine (drink, one at a time, PvP, refill, no gold), the item sentences in pt-BR. The keys on a chest: tests/cursedchest_test.lua.
local checks, fails = 0, 0
local function ok(c, what)
	checks = checks + 1
	if not c then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what) ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

local cfg, K = dofile("data/scripts/chaos/brews_config.lua"), dofile("data/scripts/chaos/brews_core.lua")
local vcfg, V = dofile("data/scripts/chaos/vaultkeys_config.lua"), dofile("data/scripts/chaos/vaultkeys_core.lua")
local names, cats = {}, {}
for _, f in ipairs({"chaos_loot_icons_ids", "chaos_loot_icons2_ids"}) do
	for _, e in pairs(dofile("data/lib/" .. f .. ".lua").items) do
		names[e.id], cats[e.id] = e.name, e.category
	end
end

-- every flask has a use, every key is a key
local full, empty = K.byId(cfg), K.empties(cfg)
local potions, n = 0, 0
for id, cat in pairs(cats) do
	if cat == "potion" then
		potions = potions + 1
		ok(full[id] or empty[id], "a use for " .. names[id])
	end
	if names[id]:find("Key$") then
		n = n + 1
		ok(V.byId(vcfg)[id] ~= nil, "a use for " .. names[id])
	end
end
eq(potions, 30, "30 flasks")
eq(n, 14, "14 keys")
eq(#vcfg.keys, 14, "no other key")
for grade, id in ipairs({cfg.grades[1].empty, cfg.grades[2].empty, cfg.grades[3].empty}) do
	ok(names[id]:find("^Empty"), "grade " .. grade .. " leaves an empty flask")
end
for _, k in ipairs(cfg.kinds) do
	ok(k.bonus[1] <= k.bonus[2] and k.bonus[2] <= k.bonus[3], k.key .. ": a higher grade is no weaker")
	ok((k.params and 1 or 0) + (k.regen and 1 or 0) + (k.haste and 1 or 0) == 1, k.key .. ": one kind of effect")
end

-- the rules
ok(K.canDrink(cfg, full[51895], 20) and not K.canDrink(cfg, full[51895], 19), "the level of a grade")
eq(K.gradeFor(cfg, 19), nil, "a small monster carries none")
eq(K.gradeFor(cfg, 200), 2, "grade by level")
for grade = 1, 3 do
	for i = 1, #cfg.kinds do
		eq(full[K.refill(cfg, grade, function() return i end)].grade, grade, "a refill keeps the grade")
	end
end
local pool = {}
for _, m in ipairs(dofile("data/scripts/chaos/bounty_pool.lua").hunt) do
	pool[#pool + 1] = {m.name, tonumber(m.level) or 0}
end
local function given(rows, limit)
	local by, sum = {}, {}
	for _, r in ipairs(rows) do
		by[r[2]] = (by[r[2]] or 0) + 1
		sum[r[1]] = (sum[r[1]] or 0) + r[3]
	end
	for name, s in pairs(sum) do
		ok(s % limit == 0 and s <= limit * 3, "the share of " .. name)
	end
	return by
end
local by = given(K.lootRows(cfg, pool), cfg.drop.perMonster * cfg.drop.chance)
for id in pairs(full) do
	ok((by[id] or 0) >= 5, "enough monsters carry " .. names[id])
end
by = given(V.lootRows(vcfg, pool), vcfg.drop.chance)
for _, k in ipairs(vcfg.keys) do
	ok((by[k.id] or 0) >= 10, "enough monsters carry " .. names[k.id])
end

-- the piece of a key: its element, near the chest, never a unique
local P = dofile("data/lib/chaos_item_packs.lua")
for _, k in ipairs(vcfg.keys) do
	if k.piece then
		for _, level in ipairs({k.level, 300, 1000, 2400}) do
			local list = V.pieces(k, P.items.pieces, level, 6)
			ok(#list > 0, names[k.id] .. " finds gear at level " .. level)
			for _, p in ipairs(list) do
				ok((k.piece == "any" or p.element == k.piece) and p.tier ~= "unique" and p.level <= level * 1.2 + 5, "the right piece")
			end
		end
	end
end

-- ---- the engine file
MESSAGE_STATUS_SMALL, CONDITION_ATTRIBUTES, CONDITION_REGENERATION, CONDITION_HASTE, CONDITIONID_COMBAT = 1, "attr", "regen", "haste", 0
CONST_ME_MAGIC_BLUE, CONST_ME_MAGIC_GREEN = 1, 2
for _, name in ipairs({"SUBID", "TICKS", "SPEED", "HEALTHGAIN", "MANAGAIN", "HEALTHTICKS", "MANATICKS"}) do
	_G["CONDITION_PARAM_" .. name] = name
end
for _, k in ipairs(cfg.kinds) do
	for _, name in ipairs(k.params or {}) do
		_G[name] = name
	end
end
Chaos = {t = function(_, text, ...) return select("#", ...) > 0 and string.format(text, ...) or text end}
function Condition(kind) return {kind = kind, p = {}, setParameter = function(self, k, v) assert(k, "a known parameter"); self.p[k] = v end} end
function ItemType(id) return {getName = function() return names[id] end, getId = function() return id end} end
local action
function Action()
	return {ids = {}, id = function(self, id) self.ids[id] = true end, register = function(self) action = self end}
end
function GlobalEvent() return {register = function() end} end
ChaosItemPacks = {recorded = 113, huntMonsters = P.huntMonsters}
dofile("data/scripts/chaos/brews.lua")
local on, gold, said = {}, 0, ""
local player = {
	getLevel = function() return 250 end,
	sendTextMessage = function(_, _, text) said = text end,
	removeCondition = function(_, kind) on[kind] = nil end,
	addCondition = function(_, c) on[c.kind] = c end,
	getPosition = function() return {sendMagicEffect = function() end} end,
	getMoney = function() return gold end,
	removeMoney = function(_, v) gold = gold - v; return true end
}
local function flask(id) return {id = id, getId = function(self) return self.id end, transform = function(self, to) self.id = to end} end
for id in pairs(full) do
	ok(action.ids[id], "an action on " .. id)
end
local it = flask(51894)
action.onUse(player, it)
eq(it.id, cfg.grades[2].empty, "the empty flask stays")
eq(on.attr.p.CONDITION_PARAM_STAT_MAXHITPOINTSPERCENT, 104, "4% health")
eq(on.attr.p.TICKS, 600000, "ten minutes")
eq(on.attr.p.SUBID, cfg.subId, "its sub id")
action.onUse(player, flask(51909))
ok(on.attr == nil and on.haste.p.SPEED == 20, "one brew at a time")
action.onUse(player, flask(51917))
ok(on.haste == nil and on.regen.p.HEALTHGAIN == 20 and on.regen.p.HEALTHTICKS == 3000, "a healing brew")
it = flask(51893)
action.onUse(player, it)
ok(it.id == 51893 and said:find("800"), "too low a level keeps the flask")
ChaosCursedChest = {pvpPlace = function() return "arena" end}
it = flask(51894)
action.onUse(player, it)
eq(it.id, 51894, "no brew in a PvP place")
it = flask(51921)
action.onUse(player, it)
eq(it.id, 51921, "no gold, no brew")
gold = 14000
action.onUse(player, it)
ok(full[it.id] and full[it.id].grade == 2 and gold == 1000, "a refill costs its gold")

-- ---- the buff bar and the pt-BR sentences
dofile("data/lib/chaos_buffs.lua")
for _, key in ipairs({"brew", "brew_regen", "brew_haste"}) do
	eq(ChaosBuffs.byKey[key].cond.sub, cfg.subId, "buff bar row " .. key)
end
Chaos = nil
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
dofile("data/scripts/chaos/itemdesc_i18n_core.lua")
local function tr(text) return ChaosI18n.translate("pt-BR", text) end
-- every sentence of a text: a sentence D leaves as it was has no pt-BR
local function pt(text)
	local parts = ChaosItemDescI18n.split(text)
	for i = 1, #parts, 2 do
		local s = parts[i]
		ok(ChaosItemDescI18n.translate(s, tr) ~= s, "pt-BR: " .. s)
	end
end
for _, k in ipairs(cfg.kinds) do
	for grade, b in ipairs(k.bonus) do
		pt("Drink it: " .. string.format(k.text, b) .. " for " .. cfg.minutes .. " minutes. One brew works at a time. (Requires level " .. cfg.grades[grade].level .. ".)")
		pt("Use it to fill it with a random brew for " .. cfg.grades[grade].refill .. " gold.")
	end
	ok(ChaosI18n.text("pt-BR", k.text, 3) ~= string.format(k.text, 3), "pt-BR in the message: " .. k.text)
end
for _, k in ipairs(vcfg.keys) do
	pt("Use it beside an unsealed cursed chest. It adds " .. k.text .. ".")
	ok(tr(k.text) ~= k.text, "pt-BR in the message: " .. k.text)
end
print(string.format("brews_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
