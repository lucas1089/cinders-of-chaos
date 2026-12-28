-- Run from the server/ folder: luajit tests/item_uses_test.lua (and lua5.3; CI runs both)
-- O1242: what a plain item is for (data/lib/chaos_item_uses.lua) in its tooltip, and the tooltip of an item of an NPC's shop
-- (item_tooltip.lua, opcode npcCurrency, action `tip`): the item found from its look and name, the answer, the budget.
local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

-- ---------------------------------------------------------------- a small engine
local TYPES = {
	[2261] = {name = "destroy field rune", cid = 3148, stackable = true},
	[2293] = {name = "magic wall rune", cid = 3180, stackable = true},
	[2006] = {name = "vial", cid = 2874, fluid = true},
	[1988] = {name = "backpack", cid = 2854, capacity = 20},
	[2173] = {name = "amulet of loss", cid = 3057, slot = 2, charges = 1},
	[2666] = {name = "meat", cid = 3577, stackable = true},
	[26733] = {name = "nimble life potion", cid = 24000, stackable = true},
	[2464] = {name = "chain armor", cid = 3358, armor = 6, slot = 8, description = "Rings of iron."},
	[9900] = {name = "old look", cid = 7000}, [9901] = {name = "new look", cid = 7000}, -- two items of one look
	[9902] = {name = "nobody knows", cid = 7001},
}
local byNameCalls = 0
function ItemType(key)
	local id = key
	if type(key) == "string" then
		byNameCalls = byNameCalls + 1
		id = 0
		for i, t in pairs(TYPES) do
			if t.name == key:lower() and t.name ~= "new look" then id = i end
		end
	end
	local t = TYPES[id]
	if not t then id, t = 0, {} end
	local it = {}
	function it:getId() return id end
	function it:getClientId() return t.cid or 0 end
	function it:getName() return t.name or "" end
	function it:getDescription() return t.description or "" end
	function it:isContainer() return t.capacity ~= nil end
	function it:getCapacity() return t.capacity or 0 end
	function it:isStackable() return t.stackable == true end
	function it:getCharges() return t.charges or 0 end
	function it:getSlotPosition() return t.slot or 0 end
	function it:getArmor() return t.armor or 0 end
	function it:getVocationString() return "" end
	function it:getAbilities() return {} end
	for _, zero in ipairs({"getWeaponType", "getAttack", "getDefense", "getExtraDefense", "getHitChance", "getShootRange", "getAttackSpeed",
		"getElementDamage", "getElementType", "getMinReqLevel", "getMinReqMagicLevel", "getAmmoType"}) do
		it[zero] = function() return 0 end
	end
	return it
end
local created = {}
Game = {getPlayers = function() return {} end, broadcastMessage = function() end, createItem = function(id, count)
	created[#created + 1] = {id = id, count = count}
	local item = {}
	function item:getId() return id end
	function item:getCount() return 1 end
	function item:getName() return TYPES[id].name end
	function item:getWeight() return 260 end
	function item:getAttribute() return 0 end
	function item:hasAttribute() return false end
	function item:getCustomAttribute() return nil end
	function item:getType() return ItemType(id) end
	function item:isItem() return true end
	return item
end}
local events = {}
function CreatureEvent(name)
	local ev = {}
	function ev:type() end
	function ev:register() events[name] = self end
	return ev
end
json = {decode = function() return {} end, encode = function() return "" end}
for i, name in ipairs({"ATTACK", "DEFENSE", "EXTRADEFENSE", "ARMOR", "HITCHANCE", "SHOOTRANGE", "ATTACK_SPEED", "CHARGES", "NAME"}) do
	_G["ITEM_ATTRIBUTE_" .. name] = i
end
COMBAT_PHYSICALDAMAGE, COMBAT_ENERGYDAMAGE, COMBAT_EARTHDAMAGE, COMBAT_FIREDAMAGE = 1, 2, 4, 8
COMBAT_ICEDAMAGE, COMBAT_HOLYDAMAGE, COMBAT_DEATHDAMAGE, COMBAT_LIFEDRAIN, COMBAT_MANADRAIN = 512, 1024, 2048, 32, 64
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
dofile("data/scripts/chaos/itemdesc_i18n_core.lua")
dofile("data/scripts/chaos/item_tooltip.lua")
local T, U = ChaosItemTooltip, ChaosItemTooltip.uses()
check(U ~= nil, "the uses are loaded")

-- ---------------------------------------------------------------- the texts
local strings = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
local function tx(t)
	return strings[t] or t
end
local function pt(text) return ChaosItemDescI18n.translate(text, tx) end
local rows = 0
local function sentences(text)
	local out = {}
	for s in (text .. " "):gmatch("(.-%.) ") do out[#out + 1] = s end
	return out
end
for id, text in pairs(U.text) do
	rows = rows + 1
	check(#text <= 300, id .. ": the text fits the tooltip")
	for _, s in ipairs(sentences(text)) do
		check(pt(s) ~= s, id .. " has a pt-BR text: " .. s)
	end
	check(not pt(text):find("[Yy]ou ") and not pt(text):find(" the "), id .. " is all pt-BR: " .. pt(text))
end
check(rows > 150, "the list is there: " .. rows)
eq(pt(U.textOf(2666)), "Comida: você recupera vida e mana aos poucos por 180 segundos.", "the seconds of a food")
eq(pt(U.textOf(1988, 20)), "Guarda até 20 itens.", "a backpack")
eq(U.textOf(9902), nil, "an unknown item has no text")
-- every rune the vendors sell says what it does
local supply = dofile("data/lib/chaos_rune_supply.lua")
for _, r in ipairs(supply.runes) do
	check(U.text[r.id] ~= nil, "rune " .. r.id .. " " .. r.name .. " has a text")
end
check(U.text[supply.blankRune.id] ~= nil, "the unscribed rune has a text")
for id in pairs(U.magic) do check(U.text[id] ~= nil, "magic level of " .. id .. " belongs to a text") end
for id in pairs(U.level) do check(U.text[id] ~= nil, "level of " .. id .. " belongs to a text") end

-- ---------------------------------------------------------------- in the tooltip
local function build(id) return T.build(Game.createItem(id, 1), {}) end
local tip = build(2293)
eq(tip.desc, U.text[2293], "a rune says what it does"); eq(tip.req and tip.req.magic, 9, "and the magic level it asks")
eq(build(26733).req.level, 100, "a potion's level")
eq(build(1988).desc, "Holds up to 20 items.", "a backpack's room")
eq(build(2464).desc, "Rings of iron.", "an item with a text of its own keeps it")
eq(build(9902).desc, nil, "nothing is invented")

-- ---------------------------------------------------------------- which item a shop's row is
local function find(cid, name) return T.shopItemId(cid, name, ItemType, ItemType, 30000) end
eq(find(3180, "Magic Wall Rune"), 2293, "by name and look")
eq(find(7000, "New Look"), 9901, "the name decides between two items of one look")
eq(find(7000, "another name"), nil, "one of two: no guess")
eq(find(2874, "empty vial"), 2006, "a name of the NPC's own: the look's only item")
eq(find(3148, "magic wall rune"), 2261, "the look wins over a name of another item")
eq(find(5, "nothing"), nil, "an unknown look"); eq(find(0, "vial"), nil, "no look"); eq(find("x", "vial"), nil, "a bad look")
eq(find(3180, ("a"):rep(200)), nil, "a name too long")

-- ---------------------------------------------------------------- the answer on the wire
local sent = {}
Chaos.send = function(_, opcode, action, data) sent[#sent + 1] = {opcode, action, data} end
Chaos.decode = function(b) return b end
local clock = 1000000
os.mtime = function() return clock end
local player = {}
function player:getId() return 9 end
function player:getSlotItem() return nil end
function player:getVocation() return nil end
function player:getStorageValue() return -1 end
Chaos.lang = function() return "pt-BR" end
Chaos.tx = function(_, t) return tx(t) end
local ext, shopExt = events.ChaosItemTooltipExtended, events.ChaosItemTooltipShop
local function ask(opcode, action, data)
	ext.onExtendedOpcode(player, opcode, {action = action, data = data})
	shopExt.onExtendedOpcode(player, opcode, {action = action, data = data})
end
-- the server's dispatch files a handler under its upvalue OPCODE: each of the two answers its own
local function filed(fn)
	for i = 1, 255 do
		local name, value = debug.getupvalue(fn, i)
		if name == nil or name == "OPCODE" then return value end
	end
end
check(filed(ext.onExtendedOpcode) == 242 and filed(shopExt.onExtendedOpcode) == 113, "each opcode has its own handler")
created = {}
ask(113, "tip", {cid = 3180, name = "Magic Wall Rune"})
eq(#sent, 1, "one answer"); eq(sent[1][1], 113, "on the shop's opcode"); eq(sent[1][2], "tip", "action")
eq(sent[1][3].cid, 3180, "the look is echoed"); eq(sent[1][3].name, "Magic Wall Rune", "and the name")
eq(sent[1][3].tip.desc, "Levanta uma parede mágica em um quadrado. Ninguém passa até ela sumir.", "in the player's language")
eq(created[1].count, 1, "one piece of a stackable item")
ask(113, "tip", {cid = 2874, name = "vial"}); eq(created[2].count, 0, "an empty vial")
ask(113, "tip", {cid = 5, name = "nothing"}); eq(sent[3][3].tip, false, "an unknown item: false")
ask(113, "currency", {cid = 3180, name = "vial"}); ask(113, "get", {items = {{}}}); ask(242, "tip", {cid = 3180, name = "vial"})
ask(113, "tip", {cid = 3180}); ask(113, "tip", {name = "vial"}); ask(113, "tip", {cid = 1, name = ("a"):rep(200)}); ask(113, "tip", nil)
eq(#sent, 3, "anything else is not answered")
for _ = 1, 40 do ask(113, "tip", {cid = 3180, name = "Magic Wall Rune"}) end
eq(#sent, T.config.bucketSize, "the budget stops a flood"); clock = clock + 1000
ask(113, "tip", {cid = 3180, name = "Magic Wall Rune"}); eq(#sent, T.config.bucketSize + 1, "and fills again")

if failures > 0 then
	print(string.format("item_uses_test: %d of %d checks FAILED", failures, checks))
	os.exit(1)
end
print(string.format("item_uses_test: %d checks OK", checks))
