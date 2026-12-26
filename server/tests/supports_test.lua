-- Run from the server/ folder: luajit tests/supports_test.lua (and lua5.3; CI runs both)
-- Spell supports: data/lib/chaos_supports.lua (ids, names, texts, socket counts, compatibility, caps, combat maths,
-- the cast context, spells.xml parsing, drops and rewards), the spell side data/spells/chaos/_supports.lua (the
-- onCastSpell wrapper: context while the script and its delayed events run, Thrift and Quickening after the cast,
-- Reprisal storages) and data/scripts/chaos/supports.lua against a mocked engine (socketing, removing for gold or
-- shattering, the third socket, combining, the hit effects: brand, Sunder, Keen Edge, Hex, Mercy, the extra hits of
-- Fork / Shatter / Breadth / Deathburst / Surge / Echo, Bloodthirst, Siphon, Reprisal).

local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local function ok(v, m)
	checks = checks + 1
	if not v then
		error(m or "expected true", 2)
	end
end

-- ---------------------------------------------------------------- engine mock
COMBAT_PHYSICALDAMAGE, COMBAT_ENERGYDAMAGE, COMBAT_EARTHDAMAGE, COMBAT_FIREDAMAGE = 1, 2, 4, 8
COMBAT_HEALING, COMBAT_ICEDAMAGE, COMBAT_HOLYDAMAGE, COMBAT_DEATHDAMAGE = 256, 512, 1024, 2048
ORIGIN_NONE, ORIGIN_CONDITION, ORIGIN_SPELL, ORIGIN_MELEE, ORIGIN_RANGED = 0, 1, 2, 3, 4
CONST_ME_NONE, CONST_ME_MAGIC_BLUE, CONST_ME_MAGIC_GREEN, CONST_ME_BLOCKHIT = 0, 1, 2, 3
CONST_ME_ENERGYAREA, CONST_ME_EXPLOSIONHIT, CONST_ME_EXPLOSIONAREA, CONST_ME_ENERGYHIT = 4, 5, 6, 7
CONST_ME_HITAREA, CONST_ME_PURPLEENERGY, CONST_ANI_ENERGY = 8, 9, 10
CONDITION_SPELLCOOLDOWN, CONDITIONID_DEFAULT, CONDITION_PARAM_SUBID, CONDITION_PARAM_TICKS = 1, 0, 1, 2
MESSAGE_INFO_DESCR, MESSAGE_STATUS_CONSOLE_BLUE, SKILL_LEVEL, TILESTATE_PROTECTIONZONE = 1, 2, 8, 1
RETURNVALUE_NOERROR, INDEX_WHEREEVER, FLAG_NOLIMIT = 0, -1, 1
ITEM_ATTRIBUTE_DESCRIPTION, ITEM_ATTRIBUTE_NAME, ITEM_ATTRIBUTE_ATTACK_SPEED = 1, 2, 3
SLOTP_TWO_HAND = 2048

function ItemType(id)
	return {getClientId = function() return 20000 + id % 1000 end, getName = function() return "item" end,
		getSlotPosition = function() return 0 end, getWeaponType = function() return 0 end,
		isStackable = function() return true end, getAbilities = function() return {} end}
end

-- deferred events: run by flushEvents (delay ignored, in order)
local events = {}
function addEvent(fn, delay, ...)
	events[#events + 1] = {fn = fn, args = {n = select("#", ...), ...}}
	return #events
end
local function flushEvents()
	local guard = 0
	while #events > 0 do
		guard = guard + 1
		assert(guard < 1000, "event loop")
		local e = table.remove(events, 1)
		e.fn((table.unpack or unpack)(e.args, 1, e.args.n))
	end
end

local creatures = {}
local hits = {} -- doTargetCombat log
local nextId = 1

local Cr = {}
Cr.__index = Cr
function Cr:getId() return self.id end
function Cr:isPlayer() return self.player == true end
function Cr:isMonster() return not self.player end
function Cr:getMaster() return nil end
function Cr:getHealth() return self.health end
function Cr:getMaxHealth() return self.maxHealth or 1000 end
function Cr:getName() return self.name or "Demon" end
function Cr:getPosition()
	local p = self.pos
	return Position(p.x, p.y, p.z)
end
function Cr:getTile() return {hasFlag = function() return false end} end
function Cr:registerEvent(name) self.events = self.events or {}; self.events[name] = true return true end
function Cr:getType()
	local res = self.res
	return {getElementList = function() return res or {} end}
end
-- player parts
function Cr:getLevel() return self.level end
function Cr:getStorageValue(k) return self.storage[k] or -1 end
function Cr:setStorageValue(k, v)
	if v == -1 then self.storage[k] = nil else self.storage[k] = v end
end
function Cr:getItemCount(id) return self.items[id] or 0 end
function Cr:removeItem(id, n)
	if (self.items[id] or 0) < n then return false end
	self.items[id] = self.items[id] - n
	return true
end
function Cr:addItem(id, n) self.items[id] = (self.items[id] or 0) + (n or 1) return true end
function Cr:getBankBalance() return self.bank or 0 end
function Cr:setBankBalance(v) self.bank = v end
function Cr:removeMoney(v)
	if (self.gold or 0) < v then return false end
	self.gold = self.gold - v
	return true
end
function Cr:getMaxMana() return self.maxMana or 1000 end
function Cr:addMana(n) self.mana = (self.mana or 0) + n end
function Cr:getVocation() local v = self.voc return {getId = function() return v end} end
function Cr:sendTextMessage(_, text) self.lastText = text end
function Cr:sendCancelMessage(text) self.lastCancel = text end
function Cr:sendExtendedOpcode(op, buffer) self.sent = self.sent or {}; self.sent[#self.sent + 1] = buffer end
function Cr:getInbox() return nil end
function Cr:getGroup() return {getAccess = function() return false end} end
function Cr:getCondition(t, id, sub)
	return self.conditions and self.conditions[sub]
end
function Cr:removeCondition(t, id, sub) if self.conditions then self.conditions[sub] = nil end end
function Cr:addCondition(c) self.conditions = self.conditions or {}; self.conditions[c.sub] = c end

local function newCreature(t)
	t.id = nextId
	nextId = nextId + 1
	t.storage = t.storage or {}
	t.items = t.items or {}
	setmetatable(t, Cr)
	creatures[t.id] = t
	return t
end
function Creature(id)
	if type(id) == "table" then return id end
	local c = creatures[id]
	return c and c.health > 0 and c or nil
end
function Player(id)
	local c = Creature(id)
	return c and c.player and c or nil
end

function Position(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function() end, sendDistanceEffect = function() end}
end

Game = {getSpectators = function(center, _, _, rx)
	local out = {}
	for _, c in pairs(creatures) do
		if c.health > 0 and c.pos.z == center.z and math.abs(c.pos.x - center.x) <= rx
				and math.abs(c.pos.y - center.y) <= rx then
			out[#out + 1] = c
		end
	end
	table.sort(out, function(a, b) return a.id < b.id end)
	return out
end}

function doTargetCombat(attacker, target, ctype, min, max, effect, origin)
	hits[#hits + 1] = {attacker = attacker, target = target, type = ctype, amount = min, origin = origin}
	if ctype ~= COMBAT_HEALING then
		target.health = target.health + min
	end
	return true
end

local function Condition(t, id)
	local c = {t = t, ticks = 0, sub = 0}
	function c:setParameter(k, v)
		if k == CONDITION_PARAM_SUBID then self.sub = v elseif k == CONDITION_PARAM_TICKS then self.ticks = v end
	end
	function c:getTicks() return self.ticks end
	return c
end
_G.Condition = Condition

local registered = {}
function CreatureEvent(name)
	local e = {name = name}
	function e:register() registered[name] = self end
	function e:type() end
	return e
end
EventCallback = setmetatable({}, {__index = function() return function() end end})
function EventCallback:register() registered.targetCombat = self.onTargetCombat end
local actions = 0
function Action()
	return {id = function() actions = actions + 1 end, allowFarUse = function() end, register = function() end}
end
function TalkAction() return {separator = function() end, register = function() end} end
function GlobalEvent(name)
	local e = {name = name}
	function e:register() registered[name] = self end
	return e
end
json = {encode = function() return "{}" end, decode = function() return {} end}

-- ---------------------------------------------------------------- the libraries
dofile("data/scripts/chaos/chaos_constants.lua")
ChaosCrafting = {} -- keep supports.lua from loading the whole crafting library
dofile("data/lib/chaos_gems.lua")
dofile("data/lib/chaos_supports.lua")
local S = ChaosSupports
local cfg = S.config

-- ---------------------------------------------------------------- ids and names
eq(S.TYPES, 20, "twenty supports")
eq(S.LEVELS, 5, "five levels")
eq(S.runeId(1, 1), 32101, "first rune")
eq(S.lastId, 32200, "last rune")
for i = 1, S.TYPES do
	for l = 1, S.LEVELS do
		local r = S.runeOf(S.runeId(i, l))
		eq(r.type.index, i, "type of rune")
		eq(r.level, l, "level of rune")
	end
end
eq(S.runeOf(32100), nil, "below range")
eq(S.runeOf(32201), nil, "above range")
eq(S.isRune(32035), false, "a gem is no rune")
local fork = S.byKey.fork
local epicFork = S.runeId(fork.index, 3)
eq(epicFork, 32148, "epic fork id")
eq(S.runeName(epicFork), "Epic Fork Rune", "rune name")
eq(S.itemName(fork.index, 3, true), "epic fork runes", "items.xml plural")
eq(S.effectText(epicFork), "The hit forks to 2 more enemies within 3 sqm for 45% of it", "effect text")
eq(S.effectText(S.runeId(1, 5)), "20% of the spell's damage is added as extra fire damage", "brand text: O701, a Mythic brand is 20")
eq(S.effectText(S.runeId(1, 4)), "16% of the spell's damage is added as extra fire damage", "the Legendary brand")
eq(S.effectText(S.runeId(1, 3)), "13% of the spell's damage is added as extra fire damage", "the Epic brand")
eq(S.levelsText("quickening"), "Cooldown -6/9/12/15/18%", "levels text")
eq(S.levelColor(S.runeId(1, 5)), cfg.levelColors[5], "mythic colour")
ok(S.description(fork.index, 5):find("Fits single target spells%.") ~= nil, "description fits")
ok(S.description(fork.index, 5):find("combine") == nil, "mythic does not combine")
ok(S.description(fork.index, 4):find("use the stack, then left%-click the same stack") ~= nil, "the text says how to combine")
ok(S.description(1, 1):find("^A support rune for a spell socket: 7%% of") ~= nil, "description starts lower case")
-- every support: values rise, fits are known kinds, sprite exists, a group-mate never fits nothing
local kinds = {single = true, area = true, heal = true, buff = true}
for _, t in ipairs(cfg.supports) do
	eq(#t.values, 5, t.key .. " values")
	for l = 2, 5 do
		ok(t.values[l] >= t.values[l - 1], t.key .. " values rise")
	end
	ok(#t.fits > 0, t.key .. " fits something")
	for _, k in ipairs(t.fits) do
		ok(kinds[k], t.key .. " kind " .. k)
	end
	ok(cfg.sprites[t.sprite], t.key .. " sprite")
end

-- ---------------------------------------------------------------- socket counts
eq(S.socketCount(29, 30, false), 0, "below the spell level")
eq(S.socketCount(30, 30, false), 1, "one socket")
eq(S.socketCount(89, 30, false), 1, "second at 90")
eq(S.socketCount(90, 30, false), 2, "second socket")
eq(S.socketCount(20, 15, false), 1, "second at least 80")
eq(S.socketCount(80, 15, false), 2, "second at 80")
eq(S.socketCount(500, 30, false), 2, "third needs the orbs")
eq(S.socketCount(199, 30, true), 2, "third at least 200")
eq(S.socketCount(200, 30, true), 3, "third socket")
eq(S.socketCount(449, 300, true), 2, "third at spell level + 150")
eq(S.socketCount(450, 300, true), 3, "third at 450 for a level 300 spell")

-- ---------------------------------------------------------------- compatibility
local function sock(a, b, c)
	return {opened = false, runes = {a or 0, b or 0, c or 0}}
end
local ember, rime = S.runeId(1, 2), S.runeId(2, 1)
local mercy = S.runeId(S.byKey.mercy.index, 1)
local quick = S.runeId(S.byKey.quickening.index, 4)
local breadth = S.runeId(S.byKey.breadth.index, 1)
eq(S.canSocket(sock(), 1, ember, "area"), 1, "brand in an area spell")
eq(S.canSocket(sock(), 1, ember, "single"), 1, "brand in a single target spell")
ok(select(2, S.canSocket(sock(), 1, ember, "heal")):find("does not fit"), "no brand in a heal")
ok(select(2, S.canSocket(sock(), 1, mercy, "area")):find("does not fit"), "mercy only heals")
eq(S.canSocket(sock(), 1, mercy, "heal"), 1, "mercy in a heal")
eq(S.canSocket(sock(), 1, quick, "buff"), 1, "quickening in a buff")
ok(select(2, S.canSocket(sock(), 1, breadth, "single")):find("does not fit"), "breadth is area only")
ok(select(2, S.canSocket(sock(), 1, epicFork, "area")):find("does not fit"), "fork is single only")
eq(select(2, S.canSocket(sock(ember), 2, rime, "area")), S.reasons.group, "one brand per spell")
ok(select(2, S.canSocket(sock(ember), 2, S.runeId(1, 4), "area")):find("already has"), "one of a kind")
eq(S.canSocket(sock(ember), 2, quick, "area"), 2, "second socket")
eq(select(2, S.canSocket(sock(ember), 1, quick, "area")), S.reasons.full, "full")
eq(select(2, S.canSocket(sock(), 1, quick, "area", 2)), S.reasons.locked, "closed socket")
eq(select(2, S.canSocket(sock(), 1, 12345, "area")), S.reasons.notRune, "not a rune")
eq(select(2, S.canSocket(sock(), 1, quick, nil)), S.reasons.noSpell, "no kind")

-- ---------------------------------------------------------------- O471: the damage runes count at most their level 4 value
do
	local ceil = cfg.levelCeiling
	local want = {keenedge = 4, echo = 4, hex = 4}
	for key, lv in pairs(want) do
		eq(ceil[key], lv, key .. " has a ceiling at level 4")
	end
	local n = 0
	for _ in pairs(ceil) do n = n + 1 end
	eq(n, 3, "Keen Edge, Echo and Hex have one, nothing else (O701: the brands have none)")
	for _, key in ipairs({"emberbrand", "rimebrand", "dawnbrand", "gravebrand", "stormbrand"}) do
		local t = S.byKey[key]
		eq(table.concat(t.values, "/"), "7/10/13/16/20", key .. ": O701 curve, the top is 20")
		eq(S.values(S.runeId(t.index, 5)), 20, key .. ": a Mythic brand counts 20")
		eq(ceil[key], nil, key .. ": no ceiling")
		eq(S.ceilingNote(S.runeId(t.index, 5)), "", key .. ": no Counts-as note")
	end
	for key in pairs(want) do
		local t = S.byKey[key]
		local mythic, legendary = S.runeId(t.index, 5), S.runeId(t.index, 4)
		local m1, m2 = S.values(mythic)
		local l1, l2 = S.values(legendary)
		eq(m1, l1, key .. ": a Mythic rune counts as a Legendary one"); eq(m2, l2, key .. ": the second value too")
		eq(m1, t.values[4], key .. ": the value of level 4"); ok(t.values[5] > t.values[4], key .. ": level 5 stays in the table")
		eq(S.runeOf(mythic).level, 5, key .. ": the rune stays Mythic"); ok(S.runeName(mythic):find("Mythic", 1, true), key .. ": its name")
		eq(S.levelColor(mythic), cfg.levelColors[5], key .. ": its colour")
		eq(S.effectText(mythic), S.effectText(legendary), key .. ": the text names the value that counts")
		ok(S.ceilingNote(mythic):find("Counts as Legendary", 1, true) ~= nil, key .. ": the Mythic tooltip says which value counts")
		eq(S.ceilingNote(legendary), "", key .. ": a Legendary rune needs no note")
		eq(S.ceilingNote(S.runeId(t.index, 1)), "", key .. ": nor a Common one")
		local fxm = S.effects({mythic})[key]
		eq(fxm.value, math.min(t.values[4], cfg.caps[key] or 1e9), key .. ": the summed effect counts level 4")
		eq(fxm.level, 5, key .. ": the effect still reports the rune's level")
	end
	eq(S.levelsText("emberbrand"), "7/10/13/16/20% of the spell's damage is added as extra fire damage", "the levels text shows what counts")
	eq(S.levelsText("hex"), "Monsters hit take +3/4/5/6/6% damage from everyone for 4 s (the strongest hex counts)", "hex levels text")
		eq(S.values(S.runeId(S.byKey.echo.index, 5)), 30, "echo 30, not 35")
	eq(S.values(S.runeId(S.byKey.hex.index, 5)), 6, "hex 6, not 8")
	eq(S.values(S.runeId(S.byKey.keenedge.index, 5)), 6, "keen edge 6, not 8")
	-- the other supports keep their level 5 values
	eq(S.values(S.runeId(S.byKey.quickening.index, 5)), 18, "quickening level 5 unchanged")
	eq(S.values(S.runeId(S.byKey.fork.index, 5)), 3, "fork level 5 unchanged")
	eq(S.values(S.runeId(S.byKey.sunder.index, 5)), 18, "sunder level 5 unchanged (it counts into the penetration cap)")
	eq(S.values(S.runeId(S.byKey.mercy.index, 5)), 18, "mercy unchanged")
	-- two Mythic brands never exist (one brand per spell); a Mythic echo and a Legendary echo add the counted values
	eq(S.effects({S.runeId(S.byKey.echo.index, 5), S.runeId(S.byKey.echo.index, 5)}).echo.value, cfg.caps.echo, "two echoes: 60, cap 40")
	-- the free support of a mastery counts at the ceiling too (its tier is level 1: nothing changes)
	for key in pairs(S.mastery.reduce) do
		local t, freeE = S.byKey[key], S.freeEffect(key)
		if t and freeE then
			eq(freeE.value >= 1, true, key .. ": a free effect")
			ok(S.mastery.tier <= (cfg.levelCeiling[key] or 5), key .. ": the mastery tier is under the ceiling, nothing changes")
		end
	end
end

-- ---------------------------------------------------------------- effects and caps
local fx = S.effects({ember, quick, 0})
eq(fx.emberbrand.value, 10, "brand value")
eq(fx.emberbrand.element, "fire", "brand element")
eq(fx.quickening.value, 15, "quickening value")
local capped = S.effects({S.runeId(S.byKey.quickening.index, 5), S.runeId(S.byKey.quickening.index, 5)})
eq(capped.quickening.value, cfg.caps.quickening, "summed and capped")
eq(S.effects({ember, quick}, 1).quickening, nil, "a closed socket does not count")

-- ---------------------------------------------------------------- combat maths
eq(S.scale(100, 12), 112, "scale")
eq(S.scale(-100, 12), -112, "scale keeps the sign")
eq(S.part(-101, 50), -50, "part toward zero")
local cpd, _, csd = S.convert(100, COMBAT_PHYSICALDAMAGE, 0, 0, 40, COMBAT_FIREDAMAGE)
eq(cpd, 60, "convert (cards) still moves"); eq(csd, 40, "convert moved part")
-- brand (O277): the original part stays whole, the element is added on top
local pd, pt, sd, st, over = S.addElement(100, COMBAT_PHYSICALDAMAGE, 0, 0, 40, COMBAT_FIREDAMAGE)
eq(pd, 100, "primary stays whole"); eq(sd, 40, "40 fire added"); eq(st, COMBAT_FIREDAMAGE, "fire type"); eq(over, 0, "no overflow")
pd, pt, sd, st = S.addElement(100, COMBAT_PHYSICALDAMAGE, 0, 0, 40, COMBAT_FIREDAMAGE, function(t)
	return t == COMBAT_FIREDAMAGE and 50 or 0
end)
eq(pd, 100, "primary whole under resistance"); eq(sd, 20, "the added part takes the fire resistance")
pd, pt, sd, st = S.addElement(80, COMBAT_PHYSICALDAMAGE, 0, 0, 50, COMBAT_FIREDAMAGE, function(t)
	return t == COMBAT_PHYSICALDAMAGE and 20 or (t == COMBAT_FIREDAMAGE and -10 or 0)
end)
eq(pd, 80, "primary whole"); eq(sd, 55, "loses 20% physical, takes 10% fire weakness")
pd, pt, sd, st = S.addElement(-100, COMBAT_PHYSICALDAMAGE, 0, 0, 30, COMBAT_ICEDAMAGE)
eq(pd, -100, "negative hits keep the sign"); eq(sd, -30, "negative extra"); eq(st, COMBAT_ICEDAMAGE, "ice")
pd, pt, sd, st, over = S.addElement(100, COMBAT_PHYSICALDAMAGE, 30, COMBAT_ICEDAMAGE, 40, COMBAT_FIREDAMAGE)
eq(pd, 100, "another element in the secondary part: hit unchanged"); eq(sd, 30, "secondary stays"); eq(st, COMBAT_ICEDAMAGE, "secondary type")
eq(over, 40, "the extra comes back as overflow")
pd, pt, sd, st, over = S.addElement(100, COMBAT_PHYSICALDAMAGE, 30, COMBAT_FIREDAMAGE, 40, COMBAT_FIREDAMAGE)
eq(sd, 70, "same element in the secondary part: added to it"); eq(over, 0, "no overflow")
pd, pt, sd, st = S.addElement(100, COMBAT_FIREDAMAGE, 0, 0, 40, COMBAT_FIREDAMAGE)
eq(pd, 140, "primary already fire: it simply grows"); eq(sd, 0, "no secondary")
pd, pt, sd, st = S.addElement(0, COMBAT_PHYSICALDAMAGE, 20, COMBAT_FIREDAMAGE, 40, COMBAT_ICEDAMAGE)
eq(sd, 20, "no primary part, nothing added")
eq(S.penetrate(50, 50, 18), 68, "sunder 18 of 50%")
eq(S.penetrate(50, 10, 18), 55, "sunder never below 0 resistance")
eq(S.penetrate(50, 0, 18), 50, "no resistance, nothing")
eq(S.penetrate(50, -20, 18), 50, "weakness stays")
eq(S.penetrate(0, 100, 18), 0, "immune stays immune")

-- ---------------------------------------------------------------- context
local serial, id = S.ctxDecode(S.ctxEncode(1234, 201))
eq(serial, 1234, "serial"); eq(id, 201, "spell id")
eq(S.ctxDecode(-1), nil, "no context")
eq(select(2, S.ctxDecode(S.ctxEncode(1000001, 7))), 7, "serial wraps")

-- ---------------------------------------------------------------- spells.xml
local xml = [[<spells>
	<instant group="attack" spellid="201" name="Witchfire Bolt" words="kah pyr vesh" level="30" mana="70" cooldown="4000" script="chaos/sorcerer/hexfire_bolt.lua">
		<vocation name="Mystic" />
	</instant>
	<instant group="healing" spellid="1" name="Light Healing" words="exura" lvl="8" mana="20" cooldown="1000" script="healing/light_healing.lua" />
	<instant group="support" name="Unscribed Rune" words="rhun nul" level="20" mana="50" script="conjuring/blank_rune.lua" />
	<instant spellid="7" name="A" words="a b" level="1" script="attack/a.lua" />
	<instant spellid="7" name="B" words="b c" level="1" script="attack/b.lua" />
	<instant spellid="9" name="House" words="aleta sio" script="house/edit.lua" />
	<!-- <instant spellid="10" name="Old" words="x" script="x.lua" /> -->
	<instant spellid="11" name="Monster" words="#####" script="monster/x.lua" />
	<instant spellid="12" name="Mana" words="m" manapercent="20" script="support/m.lua" />
</spells>]]
local entries = S.parseSpellsXml(xml)
eq(#entries, 8, "instants parsed, comments skipped")
eq(entries[1].mana, 70, "mana"); eq(entries[1].cooldown, 4000, "cooldown"); eq(entries[2].level, 8, "lvl attribute")
local el = S.eligible(entries)
ok(el[201] and el[1] and el[12], "chaos, stock and mana-percent spells")
eq(el[7], nil, "a shared id gets no sockets")
eq(el[9], nil, "no house spells")
eq(el[11], nil, "no monster spells")
eq(el[12].manaPercent, 20, "mana percent")
cfg.stockSpells = false
eq(S.eligible(entries)[1], nil, "stockSpells = false: Chaos spells only")
ok(S.eligible(entries)[201], "chaos spell stays")
cfg.stockSpells = true
-- utility spells (cfg.none, owner 2026-11-06): no sockets; runes in them come back at login
local util = S.parseSpellsXml([[<spells><instant spellid="20" name="Fleetfoot" words="ruan ul" level="14" script="support/haste.lua" />
	<instant spellid="254" name="Town Portal" words="ash domh" level="1" script="chaos/town_portal.lua" /></spells>]])
local uel = S.eligible(util)
eq(uel[20], nil, "haste: no sockets"); eq(uel[254], nil, "Town Portal: no sockets")
do
	local p = newCreature({level = 300})
	creatures[p.id] = nil -- not on the map
	local r1, r2 = S.runeId(1, 1), S.runeId(2, 3)
	S.setRune(p, 254, 1, r1); S.setRune(p, 254, 2, r2); S.setOpened(p, 254)
	S.setRune(p, 201, 1, r1)
	local runes, opened = S.releaseUtility(p)
	eq(#runes, 2, "two runes back"); eq(opened, 1, "one third socket closed")
	eq(S.read(p, 254).runes[1], 0, "socket emptied"); eq(S.read(p, 254).opened, false, "third socket closed")
	eq(S.read(p, 201).runes[1], r1, "a non-utility spell keeps its rune")
	local again = S.releaseUtility(p)
	eq(#again, 0, "nothing the second time")
end
eq(S.kindOf(201, "damage", "single"), "single", "kind single")
eq(S.kindOf(206, "damage", "area"), "area", "kind area")
eq(S.kindOf(208, "heal", "self"), "heal", "kind heal")
eq(S.kindOf(209, "buff", "self"), "buff", "kind buff")
eq(S.kindOf(211, "summon", "self"), "buff", "summon is a buff")
eq(S.kindOf(202, "damage", "area"), "single", "override")
eq(S.kindOf(1, "conjure", "self"), nil, "conjure: none")

-- ---------------------------------------------------------------- drops and rewards
local seq = {}
local function dice(a, b)
	local v = table.remove(seq, 1)
	if v == nil then return a end
	assert(v >= a and v <= b, "dice " .. v .. " outside " .. a .. ".." .. b)
	return v
end
seq = {1000001 - 1}
eq(#S.rollDrop("normal", 10, 1, dice), 0, "a normal monster mostly drops nothing")
seq = {1, 1, 1}
local drop = S.rollDrop("normal", 10, 1, dice)
eq(#drop, 1, "a drop"); eq(drop[1], S.runeId(1, 1), "level 1 emberbrand")
seq = {1, 1, 1, 1}
eq(S.rollDrop("boss", 10, 1, dice)[1], S.runeId(1, 2), "a boss drop can be a level better")
eq(#S.rollDrop("normal", 10, 0, dice), 0, "rate 0")
eq(S.dropLevelMult(10), 1, "no level bonus below 500"); eq(S.dropLevelMult(499), 1, "499 plain")
eq(S.dropLevelMult(500), 2, "x2 from monster level 500"); eq(S.dropLevelMult(800), 2.5, "x2.5 from 800")
seq = {2001}
eq(#S.rollDrop("normal", 600, 1, dice), 0, "a level 600 normal: chance 0.2% misses at 2001")
seq = {2000, 1, 1}
eq(#S.rollDrop("normal", 600, 1, dice), 1, "a level 600 normal: twice the base chance (0.1%)")
seq = {1, 1, 1}
local rr = S.rewardRunes("rift", {tier = 7}, dice)
eq(#rr, 1, "rift tier 7: one rune (1.0)"); eq(S.runeOf(rr[1].id).level, 1, "lowest level with dice 1")
seq = {}
eq(#S.rewardRunes("bounty", {type = "hunt", band = 1}, function(a, b) return b end), 0, "bounty chance missed")
ok(#S.rewardRunes("bounty", {type = "boss", band = 3}, function(a, b) return a end) == 1, "bounty boss")
eq(S.listText({{id = epicFork, count = 2}, {id = S.runeId(1, 1), count = 1}}),
	"2 Epic Fork Runes, Common Emberbrand Rune", "list text")
eq(S.combineResult(S.runeId(3, 4)), S.runeId(3, 5), "combine")
eq(select(2, S.combineResult(S.runeId(3, 5))), "mythic", "mythic does not combine")
eq(S.removeCost(S.runeId(3, 4)), 60000, "remove cost")

-- ---------------------------------------------------------------- the spell side (_supports.lua)
local caster = newCreature({player = true, level = 300, voc = 1, pos = {x = 100, y = 100, z = 7}, health = 3000,
	maxHealth = 3000, maxMana = 2000, mana = 0})
ChaosSupportsSpell = nil
dofile("data/spells/chaos/_supports.lua")
local W = ChaosSupportsSpell
ok(W and W.wrap and W.install, "spell side loaded")
-- spells.xml of the test: script -> spell
local spellsXml = {["chaos/sorcerer/hexfire_bolt.lua"] = {id = 201, name = "Witchfire Bolt", level = 30, mana = 200,
	cooldown = 10000}}
local castCtx, delayedCtx
local original = function(creature, variant)
	castCtx = creature:getStorageValue(cfg.storageContext)
	addEvent(function()
		delayedCtx = creature:getStorageValue(cfg.storageContext)
		addEvent(function() end, 10)
	end, 100)
	return true
end
local wrapped = W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], original)
-- Thrift 3 (12%) and Quickening 2 (9%) in the spell, Reprisal 1
S.setRune(caster, 201, 1, S.runeId(S.byKey.thrift.index, 3))
S.setRune(caster, 201, 2, S.runeId(S.byKey.quickening.index, 2))
caster.conditions = {[201] = Condition(CONDITION_SPELLCOOLDOWN)}
caster.conditions[201].sub, caster.conditions[201].ticks = 201, 10000
eq(wrapped(caster, {}), true, "the wrapper returns the script's result")
local s1, sp1 = S.ctxDecode(castCtx)
eq(sp1, 201, "context while the script runs"); eq(s1, 1, "first serial")
eq(caster.storage[cfg.storageContext], nil, "context cleared after the script")
flushEvents()
eq(select(2, S.ctxDecode(delayedCtx)), 201, "context in the delayed event of the cast")
eq(caster.storage[cfg.storageContext], nil, "context cleared after the delayed event")
eq(caster.mana, 24, "Thrift: 12% of 200 mana back")
eq(caster.conditions[201].ticks, 9100, "Quickening: 9% of the 10 s cooldown off")
-- a third socket of Reprisal is closed (no orbs): nothing
S.setRune(caster, 201, 3, S.runeId(S.byKey.reprisal.index, 1))
wrapped(caster, {})
eq(caster.storage[cfg.storageReprisal], nil, "a closed socket does nothing")
S.setOpened(caster, 201)
wrapped(caster, {})
eq(caster.storage[cfg.storageReprisal], 201, "Reprisal: spell remembered")
ok(caster.storage[cfg.storageReprisalUntil] >= os.time() + 7, "Reprisal: window")
flushEvents()
-- a cancelled cast: no refund
caster.mana = 0
eq(W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], function() return false end)(caster, {}), false, "cancel")
flushEvents()
eq(caster.mana, 0, "no refund on a cancelled cast")
-- monsters casting the spell: untouched
local monster0 = newCreature({pos = {x = 1, y = 1, z = 7}, health = 10})
eq(W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], function(c) return c == monster0 end)(monster0, {}), true,
	"monster cast passes through")
-- errors of the script surface and the context is cleared
local okErr = pcall(W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], function() error("boom") end), caster, {})
eq(okErr, false, "error passes through")
eq(caster.storage[cfg.storageContext], nil, "context cleared after an error")
-- O505: the monster defence layer reads W.cast() to know a spell hit is the player's own (a weapon class's spell is a weapon-size hit,
-- monster_defence.lua): the player id of the cast whose code, or whose addEvent callback, runs now. It must be nil outside a cast, never
-- another player's, restored after an error and after a nested cast, and the same in a delayed event of the cast
do
	local inside, delayed, nested
	local cid = caster:getId()
	eq(select(1, W.cast()), nil, "O505: no cast outside a spell")
	W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], function()
		inside = {W.cast()}
		addEvent(function() delayed = {W.cast()} end, 50)
		return true
	end)(caster, {})
	eq(inside[1], cid, "O505: cast() is the casting player's id inside the cast"); eq(inside[2], 201, "O505: and the spell id")
	eq(select(1, W.cast()), nil, "O505: nil right after the cast")
	flushEvents()
	eq(delayed and delayed[1], cid, "O505: the delayed event of the cast still names the player")
	eq(select(1, W.cast()), nil, "O505: nil after the delayed event")
	pcall(W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], function() error("boom") end), caster, {})
	eq(select(1, W.cast()), nil, "O505: nil after a cast that failed")
	-- a hit that another player's script deals while this cast runs is not this player's: the pid is the caster's, the layer compares it
	local second = newCreature({player = true, level = 300, voc = 4, pos = {x = 101, y = 100, z = 7}, health = 3000, maxHealth = 3000, maxMana = 2000, mana = 0})
	W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], function()
		W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], function() nested = {W.cast()} end)(second, {})
		inside = {W.cast()}
		return true
	end)(caster, {})
	eq(nested and nested[1], second:getId(), "O505: a nested cast names its own player")
	eq(inside[1], cid, "O505: and the outer cast is the outer player's again after it")
	flushEvents()
end
-- O468: W.context() is the context of the cast that runs now; W.run raises one that was kept (snares: _snares.lua)
do
	local kept
	W.wrap(spellsXml["chaos/sorcerer/hexfire_bolt.lua"], function() kept = W.context(); return true end)(caster, {})
	ok(kept and kept.spell == 201 and kept.pid == caster:getId(), "context(): the running cast")
	eq(W.context(), nil, "no context outside a cast")
	local inside, nested
	W.run(caster:getId(), kept, function() inside = caster:getStorageValue(cfg.storageContext); nested = W.context() end)
	eq(select(2, S.ctxDecode(inside)), 201, "run(): the kept context is the one the hit events read")
	ok(nested == kept, "and context() sees it")
	eq(caster.storage[cfg.storageContext], nil, "cleared after run()")
	eq(W.context(), nil, "and nothing is left")
end
for i = 1, 3 do S.setRune(caster, 201, i, 0) end
-- the hook: a chunk loaded with the engine's chunk name defines onCastSpell on a private env -> wrapped when the
-- script is a known spell, left alone otherwise
eq(W.scriptOf(1), nil, "no script path outside a spell file")
local function loadAs(src, name, env)
	if setfenv then
		local f = loadstring(src, name)
		setfenv(f, env)
		return f
	end
	return load(src, name, "t", env)
end
local env = {}
W.install(env)
local realList = W.spellsByScript
W.spellsByScript = function() return spellsXml end
local before = W.wrapped
loadAs("function onCastSpell(c, v) return c:getStorageValue(" .. cfg.storageContext .. ") end",
	"@data/spells/scripts/chaos/sorcerer/hexfire_bolt.lua", env)()
eq(W.wrapped, before + 1, "known script wrapped")
eq(select(2, S.ctxDecode(env.onCastSpell(caster, {}))), 201, "the wrapped script runs with the context")
env.onCastSpell = nil -- the engine clears the global after reading it
loadAs("function onCastSpell(c, v) return 'orig' end", "@data/spells/scripts/attack/unknown.lua", env)()
eq(env.onCastSpell(caster, {}), "orig", "unknown script: not wrapped")
eq(W.wrapped, before + 1, "count unchanged")
W.spellsByScript = realList
flushEvents()
-- ---------------------------------------------------------------- the same through the spell events (engine patch 0008)
local E = ChaosSpellEvents
ok(E and E.onSpellCost and E.onSpellCooldown, "ChaosSpellEvents loaded with the spell side")
W.spellsByScript = function() return spellsXml end
S.setRune(caster, 201, 1, S.runeId(S.byKey.thrift.index, 3)) -- 12%
S.setRune(caster, 201, 2, S.runeId(S.byKey.quickening.index, 2)) -- 9%
E.live = false
local mana, health = E.onSpellCost(caster, "Witchfire Bolt", 201, 1, true, 200)
eq(mana, 176, "Thrift: a real discount, 200 - 12%"); eq(health, 0)
eq(E.live, true, "the first event marks the events as live")
eq(E.onSpellCooldown(caster, "Witchfire Bolt", 201, 1, true, "spell", 10000), 9100, "Quickening on the spell cooldown")
eq(E.onSpellCooldown(caster, "Witchfire Bolt", 201, 1, true, "group", 2000), 2000, "the group cooldown stays")
eq(E.onSpellCost(caster, "Unknown", 999, 1, true, 100), 100, "a spell without supports: unchanged")
-- the item modifiers join under the support caps (ChaosItemMods totals of the player)
local savedBonus = W.itemBonus
W.itemBonus = function() return {cdr = 25, manacost = 10} end
eq(E.onSpellCost(caster, "Witchfire Bolt", 201, 1, true, 200), 156, "12% + 10% = 22% off")
eq(E.onSpellCost(caster, "Unknown", 999, 1, true, 100), 90, "items alone on any spell")
eq(E.onSpellCooldown(caster, "Witchfire Bolt", 201, 1, true, "spell", 10000), 7000, "9% + 25% capped at 30%")
eq(E.onSpellCooldown(caster, "Unknown", 999, 1, true, "spell", 1200), 1000, "never below the 1 s floor")
eq(E.onSpellCooldown(caster, "Unknown", 999, 1, true, "spell", 800), 800, "a shorter cooldown stays")
-- with the events live the wrapper gives nothing back afterwards (no double discount)
caster.mana = 0
caster.conditions[201].ticks = 10000
wrapped(caster, {})
flushEvents()
eq(caster.mana, 0, "no refund tick when the events are live")
eq(caster.conditions[201].ticks, 10000, "no cooldown rewrite either")
E.live = false
wrapped(caster, {})
flushEvents()
eq(caster.mana, 44, "fallback without the events: (12% + 10%) of 200 back")
W.itemBonus = savedBonus
-- chaining: handlers in order, each sees the previous result; a broken one is skipped
E.set("cost", "test_double", function(p, n, id, g, a, m, h) return m * 2, h + 3 end)
E.set("cost", "test_broken", function() error("boom") end)
local m2, h2 = E.onSpellCost(caster, "Unknown", 999, 1, true, 100)
eq(m2, 200, "chained"); eq(h2, 3, "health cost from a handler")
eq(E.remove("cost", "test_double"), true); E.remove("cost", "test_broken")
eq(E.onSpellPreCast(caster, "x", 1, 1, true, 10, 0), true, "no pre-cast handler: go on")
E.set("precast", "test_no", function() return false end)
eq(E.onSpellPreCast(caster, "x", 1, 1, true, 10, 0), false, "a handler can cancel")
E.remove("precast", "test_no")
eq(E.discount(200, 12), 176); eq(E.shorten(10000, 9, 1000), 9100)
for i = 1, 3 do S.setRune(caster, 201, i, 0) end
W.spellsByScript = realList


-- ---------------------------------------------------------------- the scripts side (supports.lua)
dofile("data/scripts/chaos/supports.lua")
eq(actions, 100, "one use action per rune")
local catalog = {
	[201] = {id = 201, name = "Witchfire Bolt", words = "kah pyr vesh", level = 30, kind = "single", element = "fire",
		vocations = {[1] = true}, mana = 70, cooldown = 4000},
	[206] = {id = 206, name = "Doomtide", words = "drai zhul infr doma", level = 300, kind = "area", vocations = {[5] = true},
		mana = 1500, cooldown = 45000},
	[208] = {id = 208, name = "Purifying Wellspring", words = "saen vas aquen", level = 40, kind = "heal",
		vocations = {[1] = true}, mana = 160, cooldown = 6000},
}
S.catalog = function() return catalog end
local hit = registered.ChaosSupportsHit.onHealthChange
ok(hit, "hit event")

local me = newCreature({player = true, level = 100, voc = 1, pos = {x = 50, y = 50, z = 7}, health = 2000,
	maxHealth = 2000, maxMana = 1000, mana = 0, bank = 0, gold = 0})
registered.ChaosSupportsLogin.onLogin(me)
ok(me.events.ChaosSupportsHit, "hit event on the player")
-- socketing
local brand = S.runeId(S.byKey.emberbrand.index, 3) -- 13%
me.items[brand] = 1
local okS, text = S.socket(me, 201, brand)
ok(okS, text)
eq(me.items[brand], 0, "the rune is used")
eq(S.read(me, 201).runes[1], brand, "stored in socket 1")
ok(text:find("Epic Emberbrand Rune socketed into Witchfire Bolt %(socket 1%)"), text)
me.items[brand] = 1
eq(select(2, S.socket(me, 201, brand)), string.format(S.reasons.same, "Emberbrand"), "one of a kind")
eq(select(2, S.socket(me, 206, brand)), S.reasons.noSpell, "not in the class kit")
me.items[mercy] = 1
ok(select(2, S.socket(me, 201, mercy)):find("does not fit"), "mercy does not fit a bolt")
local keen = S.runeId(S.byKey.keenedge.index, 5) -- 8%, +50%
me.items[keen] = 1
ok(S.socket(me, 201, keen), "keen edge into socket 2 (level 100 >= 90)")
local hexR = S.runeId(S.byKey.hex.index, 5) -- 8%
me.items[hexR] = 1
eq(select(2, S.socket(me, 201, hexR)), S.reasons.full, "two sockets at level 100")
ok(select(2, S.unlock(me, 201)):find("needs level 200"), "third socket needs level 200")
me.level = 200
ok(select(2, S.unlock(me, 201)):find("takes 2"), "third socket needs orbs")
me.items[ChaosGems.config.socketOrb.id] = 2
ok(S.unlock(me, 201), "third socket opened")
eq(me.items[ChaosGems.config.socketOrb.id], 0, "orbs used")
eq(select(2, S.unlock(me, 201)), S.reasons.opened, "only once")
ok(S.socket(me, 201, hexR), "hex into socket 3")
ok(registered.targetCombat, "target callback")

-- a hit of the spell: brand 40% fire added, monster resists fire 50%: 100 phys -> 100 phys + 20 fire (nothing taken away)
local demon = newCreature({pos = {x = 52, y = 50, z = 7}, health = 5000, res = {[COMBAT_FIREDAMAGE] = 50}})
registered.targetCombat(me, demon)
ok(demon.events and demon.events.ChaosSupportsHit, "event on the target of a player with runes")
S.random = function(a, b) return b end -- no Keen Edge
me.storage[cfg.storageContext] = S.ctxEncode(5, 201)
local a, at, b, bt = hit(demon, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
eq(a, 100, "physical part stays whole"); eq(b, 6, "fire part added after the fire resistance"); eq(bt, COMBAT_FIREDAMAGE, "fire")
-- the hit hexed the demon: +6% from anyone (the Mythic hex counts as Legendary) (also without a context)
me.storage[cfg.storageContext] = nil
local other = newCreature({player = true, level = 50, pos = {x = 53, y = 50, z = 7}, health = 100})
eq((hit(demon, other, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_MELEE)), 106, "hexed: +6% from everyone (a Mythic hex counts as Legendary: O471)")
-- O686 phase 6b (Psychic Shatter): a live hex is renewed, a target with no hex has nothing to renew
eq(S.renewHex(demon), true, "renewHex: a live hex lasts its full time again")
eq(S.renewHex(newCreature({pos = {x = 54, y = 50, z = 7}, health = 5000})), false, "renewHex: a monster with no hex")
eq(S.renewHex(nil), false, "renewHex: no creature")
eq((hit(demon, other, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_MELEE)), 106, "renewed: still +6%")
-- no context: no brand
eq((hit(demon, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_MELEE)), 106, "weapon hit: only the hex")
-- Keen Edge crits
S.random = function(a, b) return a end
me.storage[cfg.storageContext] = S.ctxEncode(6, 201)
a, at, b = hit(demon, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
-- hex first (106), brand 13% (13 added, 6 after the fire resistance), then the crit +50% on both parts
eq(a, 159, "crit on the whole physical part"); eq(b, 9, "crit on the added fire part")
me.storage[cfg.storageContext] = nil
flushEvents()

-- brands add up and add, never convert (O277): fire 13% in socket 1, ice 10% in socket 2 (set past the window rule)
S.setRune(me, 201, 2, S.runeId(S.byKey.rimebrand.index, 2))
S.refreshActive(me)
S.random = function(a, b) return b end
local plain = newCreature({name = "Plain Golem", pos = {x = 55, y = 55, z = 7}, health = 5000})
registered.targetCombat(me, plain)
hits = {}
me.storage[cfg.storageContext] = S.ctxEncode(20, 201)
a, at, b, bt = hit(plain, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
eq(a, 100, "two brands: the original hit stays whole"); eq(at, COMBAT_PHYSICALDAMAGE, "still physical")
eq(b, 13, "the first brand (fire 13%) rides in the same event"); eq(bt, COMBAT_FIREDAMAGE, "fire in the secondary slot")
me.storage[cfg.storageContext] = nil
flushEvents()
eq(#hits, 1, "only the overflow is a separate hit (no extra event for the brand in the slot)")
eq(hits[1].type, COMBAT_ICEDAMAGE, "the second brand is a hit of ice"); eq(hits[1].amount, -10, "10% of the ORIGINAL hit, not of 113")
eq(hits[1].target.id, plain.id, "on the same monster")
-- one brand alone: one combat event, nothing dealt apart (leech and crit see one hit)
S.setRune(me, 201, 2, 0)
S.refreshActive(me)
local solo = newCreature({name = "Plain Golem", pos = {x = 56, y = 55, z = 7}, health = 5000})
registered.targetCombat(me, solo)
hits = {}
me.storage[cfg.storageContext] = S.ctxEncode(21, 201)
a, at, b, bt = hit(solo, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
eq(a, 100, "one brand: whole"); eq(b, 13, "one brand: +13 fire")
me.storage[cfg.storageContext] = nil
flushEvents()
eq(#hits, 0, "no separate hit, so no second leech or crit roll")
-- a hit that is already the element grows in place
me.storage[cfg.storageContext] = S.ctxEncode(22, 201)
local fresh = newCreature({name = "Plain Golem", pos = {x = 58, y = 55, z = 7}, health = 5000})
a, at, b = hit(fresh, me, 100, COMBAT_FIREDAMAGE, 0, 0, ORIGIN_SPELL)
eq(a, 113, "a fire spell with a fire brand: 113"); eq(b, 0, "no secondary part")
-- PvP: a player is not hit harder
local pvp = newCreature({player = true, level = 100, pos = {x = 57, y = 55, z = 7}, health = 3000})
a, at, b = hit(pvp, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
eq(a, 100, "PvP: hit whole"); eq(b, 0, "PvP: nothing added")
me.storage[cfg.storageContext] = nil
flushEvents()
S.setRune(me, 201, 2, keen)
S.refreshActive(me)

-- the extra hits: fork / shatter on a single target spell (swap the runes)
for i = 1, 3 do S.setRune(me, 201, i, 0) end
S.setRune(me, 201, 1, S.runeId(S.byKey.fork.index, 5)) -- 3 targets, 55%
S.setRune(me, 201, 2, S.runeId(S.byKey.shatter.index, 5)) -- 40%
S.setRune(me, 201, 3, S.runeId(S.byKey.bloodthirst.index, 5)) -- 6%
S.refreshActive(me)
local t1 = newCreature({pos = {x = 60, y = 60, z = 7}, health = 1000})
local n1 = newCreature({pos = {x = 61, y = 60, z = 7}, health = 1000}) -- next to t1
local n2 = newCreature({pos = {x = 63, y = 60, z = 7}, health = 1000}) -- 3 sqm
local far = newCreature({pos = {x = 70, y = 60, z = 7}, health = 1000})
hits = {}
me.health = 1000
me.storage[cfg.storageContext] = S.ctxEncode(7, 201)
hit(t1, me, 200, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
me.storage[cfg.storageContext] = nil
flushEvents()
local byTarget = {}
for _, h in ipairs(hits) do
	byTarget[h.target.id] = (byTarget[h.target.id] or 0) + h.amount
end
eq(byTarget[n1.id], -110, "fork 55% to the neighbour")
eq(byTarget[n2.id], -110, "fork 55% to the one 3 sqm away")
eq(byTarget[far.id], nil, "nothing to the far one")
eq(byTarget[demon.id], nil, "the demon is too far")
eq(byTarget[me.id], 12, "bloodthirst 6% of 200")

-- area spell at level 300: Breadth, Deathburst, Echo
catalog[206].vocations[1] = true
me.level = 460
local echoR = S.runeId(S.byKey.echo.index, 5) -- 35%, 50%
for _, r in ipairs({S.runeId(S.byKey.breadth.index, 5), S.runeId(S.byKey.deathburst.index, 5), echoR}) do
	me.items[r] = 1
	ok(S.socket(me, 206, r) or true, "socket " .. r)
end
me.items[ChaosGems.config.socketOrb.id] = 2
ok(S.unlock(me, 206), "open the third socket of Doomtide")
ok(S.socket(me, 206, echoR), "echo into socket 3")
local x1 = newCreature({pos = {x = 80, y = 80, z = 7}, health = 50})
local x2 = newCreature({pos = {x = 81, y = 80, z = 7}, health = 1000})
local x3 = newCreature({pos = {x = 83, y = 80, z = 7}, health = 1000}) -- 2 sqm from x2, missed
hits = {}
S.random = function(a, b) return a end -- echo procs
me.storage[cfg.storageContext] = S.ctxEncode(8, 206)
hit(x1, me, 100, COMBAT_FIREDAMAGE, 0, 0, ORIGIN_SPELL) -- kills x1 (50 health)
x1.health = 0
hit(x2, me, 300, COMBAT_FIREDAMAGE, 0, 0, ORIGIN_SPELL)
me.storage[cfg.storageContext] = nil
flushEvents()
byTarget = {}
for _, h in ipairs(hits) do
	byTarget[h.target.id] = (byTarget[h.target.id] or 0) + h.amount
end
-- breadth: 2 sqm (level 5), 55% of the average 200 = 110 to x3; deathburst 50% of 100 = 50 to x2 (2 sqm of x1);
-- echo: x2 again for 50% of 300 = 150 (x1 is dead)
eq(byTarget[x3.id], -110, "breadth to the missed one")
eq(byTarget[x2.id], -50 - 150, "deathburst + echo on x2")
eq(byTarget[x1.id], nil, "nothing on the dead one")

-- Mercy on a heal
me.items[mercy] = 1
me.level = 400
ok(S.socket(me, 208, mercy), "mercy into the heal")
me.storage[cfg.storageContext] = S.ctxEncode(9, 208)
eq((hit(me, me, 100, COMBAT_HEALING, 0, 0, ORIGIN_SPELL)), 105, "mercy +5%")
me.storage[cfg.storageContext] = nil
eq((hit(me, me, 100, COMBAT_HEALING, 0, 0, ORIGIN_SPELL)), 100, "a heal of another source")

-- Reprisal: hit taken within the window strikes back
S.setRune(me, 208, 2, 0)
local repr = S.runeId(S.byKey.reprisal.index, 5) -- 100%
me.items[repr] = 1
ok(S.socket(me, 208, repr), "reprisal into the heal")
me.storage[cfg.storageReprisal] = 208
me.storage[cfg.storageReprisalUntil] = os.time() + 5
local biter = newCreature({pos = {x = 51, y = 50, z = 7}, health = 1000})
hits = {}
S.random = function(a, b) return a end
hit(me, biter, 200, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_MELEE)
flushEvents()
eq(#hits, 1, "struck back once"); eq(hits[1].target, biter, "at the attacker"); eq(hits[1].amount, -200, "100% of 200")
hit(me, biter, 200, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_MELEE)
flushEvents()
eq(#hits, 1, "internal cooldown")

-- removing: keep for gold, shatter for free
local sockNow = S.read(me, 208)
eq(sockNow.runes[1], mercy, "mercy in socket 1")
local okR, why = S.unsocket(me, 208, 1, true)
ok(not okR and why:find("2000 gold"), "removal costs gold")
me.bank = 5000
ok(S.unsocket(me, 208, 1, true), "removed for gold")
eq(me.bank, 3000, "paid from the bank"); eq(me.items[mercy], 1, "the rune comes back")
ok(S.unsocket(me, 208, 2, false), "shattered")
eq(me.items[repr], 0, "a shattered rune is gone")
eq(select(2, S.unsocket(me, 208, 2, false)), S.reasons.empty, "nothing left")
-- combining
me.items[S.runeId(4, 2)] = 3
ok(S.combine(me, S.runeId(4, 2)), "three combine")
eq(me.items[S.runeId(4, 3)], 1, "one of the next level")
eq(select(2, S.combine(me, S.runeId(4, 2))), S.reasons.needThree, "needs three")
-- combining a stack used on itself (right-click, then left-click the same stack) wherever the player keeps it.
-- me.items is what the engine's getItemCount / removeItem see (equipment, backpack, bags: slots 1-10); the purse
-- (store inbox 26052, slot 11), the depot inbox (14404) and the depot chest (in the locker 2589) are outside it, so a
-- stack there was refused with "You need three runes" (combine_core.lua, the same fix as the gems)
local rid, rnext = S.runeId(5, 1), S.runeId(5, 2)
local function rstack(parent, count, holder, locked)
	local st = {id = rid, count = count, parent = parent, holder = holder, custom = {chaos_locked = locked}}
	function st:getId() return self.id end
	function st:getCount() return self.count end
	function st:isItem() return true end
	function st:getParent() return self.parent end
	function st:getTopParent() return self.holder end
	function st:getCustomAttribute(k) return self.custom[k] end
	function st:remove(n) self.count = self.count - n return true end
	return st
end
local function rbox(id, parent)
	return {id = id, parent = parent, isItem = function() return true end, getId = function(b) return b.id end,
		getParent = function(b) return b.parent end}
end
local rpurse, rlocker = rbox(26052, me), rbox(2589, {})
local rinbox = rbox(14404, rlocker)
local rs = rstack(rpurse, 3, me)
me.items[rid], me.items[rnext] = 0, 0
ok(S.combine(me, rid, rs, rs), "purse: a stack used on itself combines")
eq(rs.count, 0, "purse: three used"); eq(me.items[rnext], 1, "purse: one of the next level")
rs = rstack(rinbox, 2, nil); me.items[rid] = 4
ok(S.combine(me, rid, rs, rs), "depot inbox: combines")
eq(rs.count, 0, "depot inbox: the clicked stack first"); eq(me.items[rid], 3, "one carried"); eq(me.items[rnext], 2, "two now")
rs = rstack(rbox(2594, rlocker), 3, nil)
ok(S.combine(me, rid, rs, rs), "depot chest: combines"); eq(rs.count, 0, "depot chest: three used")
me.items[rid] = 3
local carriedStack = rstack(rbox(1988, me), 3, me)
ok(S.combine(me, rid, carriedStack, carriedStack), "backpack: combines"); eq(me.items[rid], 0, "backpack: taken once")
rs = rstack(rpurse, 2, me)
eq(select(2, S.combine(me, rid, rs, rs)), S.reasons.needThree, "two are not enough"); eq(rs.count, 2, "nothing taken")
rs = rstack({}, 3, {})
eq(select(2, S.combine(me, rid, rs, rs)), S.reasons.notYours, "ground refused"); eq(rs.count, 3, "ground: untouched")
rs = rstack(rpurse, 3, me, 1)
eq(select(2, S.combine(me, rid, rs, rs)), S.reasons.runeLocked, "locked refused"); eq(rs.count, 3, "locked: untouched")
rs = rstack(rpurse, 1, me); me.items[rid] = 2
local rmItem = me.removeItem
me.removeItem = function() return false end
eq(select(2, S.combine(me, rid, rs, rs)), S.reasons.needThree, "failed removal refused")
me.removeItem = rmItem
eq(rs.count + me.items[rid], 3, "failed removal: the taken rune given back"); me.items[rid] = 0
-- the Rune Bag in the purse (O509, engine src-patch 0092). Before the patch the purse is all "box": the stack is taken by
-- hand (the tests above). With the patch the engine's getItemCount / removeItem also walk the items directly inside a Rune Bag
-- that lies directly in the purse (pouches.lua sets ChaosCombine.runeBagId / runeBagEngine), so that stack is "carried": it is
-- counted once (by the engine), taken by removeItem, and the clicked stack is not taken by hand as well.
local RUNE_BAG = 32096
local rbag = rbox(RUNE_BAG, rpurse)
eq(ChaosCombine.placeOf(me, rstack(rbag, 3, me)), "box", "old engine: a stack in the Rune Bag in the purse is box")
ChaosCombine.runeBagId, ChaosCombine.runeBagEngine = RUNE_BAG, true
local inBag = rstack(rbag, 3, me)
eq(ChaosCombine.placeOf(me, inBag), "carried", "new engine: a stack directly in the Rune Bag in the purse is carried")
eq(ChaosCombine.placeOf(me, rstack(rpurse, 3, me)), "box", "new engine: a stack lying loose in the purse is still box")
eq(ChaosCombine.placeOf(me, rstack(rbox(1987, rpurse), 3, me)), "box", "new engine: a stack in a plain bag in the purse is still box")
eq(ChaosCombine.placeOf(me, rstack(rbox(RUNE_BAG, rbox(1987, rpurse)), 3, me)), "box", "new engine: a Rune Bag inside a bag in the purse is not the engine's walk")
eq(ChaosCombine.placeOf(me, rstack(rbox(1987, rbag), 3, me)), "box", "new engine: a bag inside the Rune Bag: only its direct items are walked")
eq(ChaosCombine.placeOf(me, rstack(rbox(RUNE_BAG, rbox(1988, me)), 3, me)), "carried", "a Rune Bag in the backpack: carried as ever")
eq(ChaosCombine.placeOf(me, rstack(rbox(RUNE_BAG, rinbox), 3, nil)), "box", "a Rune Bag in the depot inbox: box")
eq(ChaosCombine.placeOf({getId = function() return 99 end}, rstack(rbag, 3, me)), nil, "someone else's Rune Bag: nobody's")
me.items[rid], me.items[rnext] = 3, 0 -- the engine counts the 3 in the purse bag
ok(S.combine(me, rid, inBag, inBag), "new engine: three in the Rune Bag in the purse combine")
eq(me.items[rid], 0, "taken once, by removeItem") eq(me.items[rnext], 1, "one of the next level")
eq(inBag.count, 3, "the clicked stack is not taken by hand a second time (the engine took it)")
-- one in the purse bag, two in the backpack: all counted once
me.items[rid], me.items[rnext] = 3, 0
local oneInBag = rstack(rbag, 1, me)
ok(S.combine(me, rid, oneInBag, oneInBag), "new engine: one in the bag and two carried")
eq(me.items[rid], 0, "three taken") eq(oneInBag.count, 1, "by the engine, not by hand")
-- not enough: two in the bag, the engine counts two
me.items[rid] = 2
local twoInBag = rstack(rbag, 2, me)
eq(select(2, S.combine(me, rid, twoInBag, twoInBag)), S.reasons.needThree, "new engine: two are not enough") eq(me.items[rid], 2, "nothing taken")
ChaosCombine.runeBagId, ChaosCombine.runeBagEngine = nil, nil
me.items[rid], me.items[rnext] = 0, 0
-- the window answer lists the class kit and the runes
me.sent = {}
local sentState = false
json.encode = function(t)
	if t.action == "state" then
		sentState = t.data
	end
	return "{}"
end
S.sendState(me)
ok(sentState and #sentState.spells == 3, "three spells in the window")
eq(sentState.spells[1].id, 201, "sorted by level")
eq(sentState.spells[1].count, 3, "three sockets on the bolt")
ok(#sentState.runes >= 2, "carried runes")
-- a big answer goes out in parts of at most 6000 bytes, one per tick
local big = string.rep("x", 13000)
json.encode = function(t) return t.action == "part" and ("P" .. t.data.index .. "/" .. t.data.total .. ":" .. #t.data.text) or big end
me.sent = {}
local sends = {}
Chaos.send = function(p, op, action, data) sends[#sends + 1] = data return true end
S.sendBig(me, "state", {})
flushEvents()
eq(#sends, 3, "three parts"); eq(sends[1].total, 3, "total"); eq(#sends[1].text, 6000, "first part")
eq(#sends[3].text, 1000, "last part"); eq(sends[1].text .. sends[2].text .. sends[3].text, big, "joined again")
eq(#me.sent, 0, "nothing sent whole")

-- ---------------------------------------------------------------- spell modifier masteries (O451), the glue
-- The tree listener writes the id of the held choice to cfg-independent storage S.mastery.storage; every place that asks for the
-- effects of a spell reads it through S.spellEffects. Choice 7 = Crimson Fork: spell 203, Fork at reduced strength (1 enemy, 26%).
local mcfg = S.mastery
eq(mcfg.storage, 7109993, "the storage of the held choice")
catalog[203] = {id = 203, name = "Crimson Covenant", words = "tor nyx cruor", level = 200, kind = "single",
	vocations = {[1] = true}, mana = 450, cooldown = 10000}
me.level = 300
for i = 1, 3 do S.setRune(me, 203, i, 0) end
me.storage[mcfg.storage] = nil
S.refreshActive(me)
eq(next(S.effectsFor(me, 203)), nil, "no choice held: no effect on the spell")
-- the listener side: the storage is written and the hit effects are on for a player without any rune
dofile("data/scripts/chaos/spell_masteries.lua")
for i = 1, 3 do S.setRune(me, 201, i, 0) end
S.refreshActive(me)
eq(ChaosSpellMasteries.apply(me, {spellMod = 7}), 7, "the listener returns the id")
eq(me.storage[mcfg.storage], 7, "and writes it")
local fx7 = S.effectsFor(me, 203)
ok(fx7.fork and fx7.fork.free, "Fork on Crimson Covenant, free")
eq(fx7.fork.value, 1, "one enemy"); eq(fx7.fork.value2, 26, "26% of the hit (the Common rune gives 35%)")
eq(next(S.effectsFor(me, 201)), nil, "no other spell gets anything")
-- the window's line (O451): the spell's view names the free support while it counts
local fv = S.freeView(me, catalog[203])
ok(fv ~= nil, "the window view of Crimson Covenant carries the free support")
eq(fv and fv.choice, 7, "its choice id (the client words it: treespellmods.lua)") eq(fv and fv.name, "Crimson Fork", "the choice's name")
eq(fv and fv.support, "fork", "the support key") eq(fv and fv.supportName, "Fork", "the rune's name") eq(fv and fv.active, true, "it counts")
eq(S.freeView(me, catalog[201]), nil, "another spell's view: no free line")
do
	local seen
	json.encode = function(t) if t.action == "state" then seen = t.data end return "{}" end
	S.sendState(me)
	local row
	for _, sp in ipairs(seen and seen.spells or {}) do if sp.id == 203 then row = sp end end
	ok(row and row.free and row.free.choice == 7, "the state answer carries the free line on its spell")
	for _, sp in ipairs(seen and seen.spells or {}) do if sp.id ~= 203 then ok(sp.free == nil, "no free line on spell " .. sp.id) end end
end
local fm1 = newCreature({pos = {x = 60, y = 100, z = 7}, health = 1000})
local fm2 = newCreature({pos = {x = 61, y = 100, z = 7}, health = 1000})
local fm3 = newCreature({pos = {x = 63, y = 100, z = 7}, health = 1000})
registered.targetCombat(me, fm1)
hits = {}
me.storage[cfg.storageContext] = S.ctxEncode(30, 203)
hit(fm1, me, 200, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
me.storage[cfg.storageContext] = nil
flushEvents()
local forked = 0
for _, h in ipairs(hits) do
	forked = forked + 1
	eq(h.amount, -52, "the forked hit is 26% of 200")
end
eq(forked, 1, "forks to ONE more enemy, not two")
-- a real rune of the same support: the stronger one counts, no sum
S.setRune(me, 203, 1, S.runeId(S.byKey.fork.index, 1)) -- Common Fork: 1 enemy, 35%
S.refreshActive(me)
local fxr = S.effectsFor(me, 203)
eq(fxr.fork.value, 1, "real Common Fork and the free one: 1 enemy, not 2"); eq(fxr.fork.value2, 35, "the rune is the stronger one")
ok(not fxr.fork.free, "the real rune stays")
eq(S.freeView(me, catalog[203]).active, false, "the window says the stronger rune counts instead of the free one")
S.setRune(me, 203, 1, 0)
-- a different choice id: another spell; the same player
me.storage[mcfg.storage] = 8
S.refreshActive(me)
eq(next(S.effectsFor(me, 203)), nil, "choice 8 is for Prismatic Rupture, not Crimson Covenant")
-- the storage drops: the effect is gone, no leftover
ChaosSpellMasteries.apply(me, {})
eq(me.storage[mcfg.storage], nil, "no spell modifier: storage -1")
eq(next(S.effectsFor(me, 203)), nil, "and no effect")
eq(ChaosSpellMasteries.idOf({spellMod = 99}), -1, "an id the config does not know is none")

-- O473: a damage choice (a brand) is a pool entry while its spell is cast, no free support
do
	local demon2 = newCreature({pos = {x = 55, y = 50, z = 7}, health = 5000})
	me.storage[mcfg.storage] = 5 -- Hallowed Ground: Blessed Earth (spell 216), dawnbrand
	S.refreshActive(me)
	eq(next(S.effectsFor(me, 216)), nil, "choice 5: no free brand on Blessed Earth (O473)")
	eq(S.freeView(me, {id = 216, level = 1}), nil, "a brand choice: no free line in the window (a pool entry, O473)")
	me.storage[cfg.storageContext] = S.ctxEncode(9, 216)
	eq(S.masteryPoolRaw(me, demon2, ORIGIN_SPELL), 3, "while Blessed Earth is cast: +3 raw")
	eq(ChaosDamagePool.raws({attacker = me, creature = demon2, origin = ORIGIN_SPELL, cache = {}}, COMBAT_HOLYDAMAGE, "primary").masteries, 3,
		"the provider of the damage pool")
	eq(S.masteryPoolRaw(me, demon2, ORIGIN_CONDITION), 0, "never on a tick")
	eq(S.masteryPoolRaw(me, me, ORIGIN_SPELL), 0, "never on oneself")
	me.storage[cfg.storageContext] = S.ctxEncode(9, 201)
	eq(S.masteryPoolRaw(me, demon2, ORIGIN_SPELL), 0, "another spell: nothing")
	me.storage[cfg.storageContext] = S.ctxEncode(9, 216)
	me.storage[mcfg.storage] = 1 -- Gorehook fork: a free support, not increased damage
	eq(S.masteryPoolRaw(me, demon2, ORIGIN_SPELL), 0, "a free support choice adds nothing to the pool")
	me.storage[mcfg.storage] = nil
	me.storage[cfg.storageContext] = nil
	S.refreshActive(me)
end

-- O471: Sunder counts into the elemental penetration cap of 20 (the worn pieces first), Keen Edge into the critical chance cap
-- of 45 (the engine's own chance first). Both ask the item module (ChaosItemMods.penLeft / critRoom) and crit_cap.lua.
do
	local savedIM, savedCC = ChaosItemMods, ChaosCritCap
	dofile("data/lib/chaos_item_mods.lua")
	local IM = ChaosItemMods
	IM.playerBonus = function(p, key) return p.pen and p.pen[key] or 0 end
	ChaosCritCap = {engineTotals = function(p) return p.engineCrit or 0, 0 end}
	for i = 1, 3 do S.setRune(me, 201, i, 0) end
	S.setRune(me, 201, 1, S.runeId(S.byKey.sunder.index, 5)) -- 18 points off the resistance of the spell's element
	S.refreshActive(me)
	local golem = newCreature({name = "Cap Golem", pos = {x = 80, y = 80, z = 7}, health = 90000, res = {[COMBAT_FIREDAMAGE] = 50}})
	registered.targetCombat(me, golem)
	me.storage[cfg.storageContext] = S.ctxEncode(60, 201)
	me.pen = nil
	local f1 = hit(golem, me, 100, COMBAT_FIREDAMAGE, 0, 0, ORIGIN_SPELL)
	eq(f1, S.penetrate(100, 50, 18), "no worn penetration: Sunder gives its 18 points (100 -> 136)")
	me.pen = {elepen = 12}
	local f2 = hit(golem, me, 100, COMBAT_FIREDAMAGE, 0, 0, ORIGIN_SPELL)
	eq(f2, S.penetrate(100, 50, 8), "12 worn points: Sunder gets the 8 that are left of the 20")
	me.pen = {elepen = 20}
	eq((hit(golem, me, 100, COMBAT_FIREDAMAGE, 0, 0, ORIGIN_SPELL)), 100, "20 worn points: Sunder adds nothing")
	me.pen = {elepen = 5, physpen = 20}
	eq((hit(golem, me, 100, COMBAT_FIREDAMAGE, 0, 0, ORIGIN_SPELL)), S.penetrate(100, 50, 15), "physical penetration is another kind: it does not count")
	me.pen = nil
	-- Keen Edge: 8% (Mythic counts 6), dice that always crit
	for i = 1, 3 do S.setRune(me, 201, i, 0) end
	S.setRune(me, 201, 1, S.runeId(S.byKey.keenedge.index, 5))
	S.refreshActive(me)
	local chances = {}
	local oldRoll = S.roll
	S.roll = function(chance) chances[#chances + 1] = chance return false end
	me.engineCrit = 0
	hit(golem, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
	eq(chances[#chances], 6, "no engine chance: Keen Edge rolls its own 6 (a Mythic rune counts as Legendary)")
	me.engineCrit = 42
	hit(golem, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
	ok(math.abs(chances[#chances] - (45 - 42) / (1 - 0.42)) < 1e-9, "42 from the engine: the room that keeps the total at 45 (" .. tostring(chances[#chances]) .. ")")
	me.engineCrit = 45
	hit(golem, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
	eq(chances[#chances], 0, "at the cap: Keen Edge has no room")
	me.engineCrit = 90
	hit(golem, me, 100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
	eq(chances[#chances], 0, "over it: none")
	S.roll = oldRoll
	me.engineCrit = nil
	me.storage[cfg.storageContext] = nil
	flushEvents()
	ChaosItemMods, ChaosCritCap = savedIM, savedCC
end

-- the loot hook
local corpseItems = {}
local corpse = {addItem = function(_, id, n) corpseItems[#corpseItems + 1] = id return true end}
local names = S.lootDrop(corpse, "boss", 400, 1000, function(a, b) return a end)
eq(#names, 1, "a boss with a huge rate drops a rune"); ok(S.isRune(corpseItems[1]), "into the corpse")

-- O1168: /reload scripts keeps who has runes (the hit event is put on the next monster only for them)
do
	local held = ChaosSupports.active
	ok(type(held) == "table" and next(held) ~= nil, "somebody has runes")
	dofile("data/scripts/chaos/supports.lua")
	eq(ChaosSupports.active, held, "kept over a reload")
end

print(string.format("supports_test: %d checks OK", checks))
