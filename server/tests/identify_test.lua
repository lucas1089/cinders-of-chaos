-- Run from the server/ folder: luajit tests/identify_test.lua (and lua5.3; CI runs both)
-- Unidentified items (O1176) on a mocked engine: which rarities drop unidentified, that nothing is rolled before the
-- identification, that no orb, forge or fusion takes such an item, the roll and the unique's numbers at the identification,
-- the scroll (the best first, the count), Auto Identify (the store, every way in, the old infinite scroll), the first drop's help.
local count, failures = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

ITEM_ATTRIBUTE_DESCRIPTION, ITEM_ATTRIBUTE_NAME, ITEM_ATTRIBUTE_ARTICLE = 1, 2, 3
ITEM_ATTRIBUTE_ATTACK, ITEM_ATTRIBUTE_ARMOR = 11, 12
for i, k in ipairs({"DEFENSE", "EXTRADEFENSE", "HITCHANCE", "SHOOTRANGE", "ATTACK_SPEED", "CHARGES", "DURATION", "ACTIONID"}) do
	_G["ITEM_ATTRIBUTE_" .. k] = 20 + i
end
MESSAGE_EVENT_ADVANCE, CONST_ME_MAGIC_BLUE, RETURNVALUE_NOERROR = 19, 13, 0
local TYPES = {[2400] = {name = "magic sword", weaponType = 1, attack = 48, slot = 48},
	[2466] = {name = "golden armor", armor = 14, slot = 8}, [1988] = {name = "backpack", container = true, slot = 4},
	[60421] = {name = "scroll of identify", stackable = true}, [60422] = {name = "infinite scroll of identify"}}
function ItemType(id)
	local t = TYPES[id] or {}
	return {getId = function() return TYPES[id] and id or 0 end, getName = function() return t.name or "" end,
		isContainer = function() return t.container == true end, isStackable = function() return t.stackable == true end,
		getWeaponType = function() return t.weaponType or 0 end, getSlotPosition = function() return t.slot or 0 end,
		getArmor = function() return t.armor or 0 end, getAttack = function() return t.attack or 0 end,
		getDefense = function() return 0 end, getHitChance = function() return 0 end, getElementDamage = function() return 0 end,
		getAbilities = function() return {} end}
end
local Item = {}
Item.__index = Item
local function newItem(id, n)
	return setmetatable({id = id, count = n or 1, attrs = {}, custom = {}, items = {}}, Item)
end
function Item:getId() return self.id end
function Item:isItem() return true end
function Item:getCount() return self.count end
function Item:isContainer() return TYPES[self.id] ~= nil and TYPES[self.id].container == true end
function Item:getItems() return self.items end
function Item:getName() return self.attrs[ITEM_ATTRIBUTE_NAME] or ItemType(self.id):getName() end
function Item:getCustomAttribute(k) return self.custom[k:lower()] end
function Item:setCustomAttribute(k, v) self.custom[k:lower()] = v end
function Item:removeCustomAttribute(k) self.custom[k:lower()] = nil return true end
function Item:getAttribute(k) return self.attrs[k] or (k == ITEM_ATTRIBUTE_DESCRIPTION and "" or nil) end
function Item:setAttribute(k, v) self.attrs[k] = v end
function Item:removeAttribute(k) self.attrs[k] = nil end
function Item:getActionId() return 0 end
function Item:remove(n) self.count = self.count - (n or self.count) self.removed = self.count <= 0 return true end
Game = {createItem = function(id, n) return newItem(id, n) end, getTowns = function() return {} end}

dofile("data/lib/chaos_crafting.lua")
local C, I, M = ChaosCrafting, ChaosIdentify, ChaosItemMods

-- ---------------------------------------------------------------- the rule
for _, r in ipairs({1, 2, 3, 4}) do check(not I.wants(r), "rarity " .. r .. " drops identified") end
for _, r in ipairs({5, 10, ChaosRarity.UNIQUE}) do check(I.wants(r), "rarity " .. r .. " drops unidentified") end

-- ---------------------------------------------------------------- a corpse drop
local sword = newItem(2400)
sword:setCustomAttribute("rarity", 5)
C.forgeDrop(sword, 80)
check(I.is(sword), "a Legendary drop is unidentified")
eq(#C.readMods(sword), 0, "nothing is rolled yet")
eq(C.levelOf(sword), 80, "it has its item level") eq(C.rarityOf(sword), 5, "and its rarity")
eq(type(sword.custom.rarity), "string", "shielded from the engine's own roll")
check(sword.attrs[1]:find("Unidentified: use a Scroll of Identify", 1, true), "the look says so: " .. sword.attrs[1])
eq(sword:getName(), "magic sword", "the name gives nothing away")
C.unshield(sword)
for _, orb in ipairs(C.config.orbs) do
	local ok, why = C.check(orb.key, sword)
	check(not ok and why == "unidentified", "no orb works on it: " .. orb.key .. " " .. tostring(why))
end
check(C.reasons.unidentified ~= nil, "the refusal has a text")
check(C.hasFixedValues(sword), "fusion and the cube refuse it")
eq(C.upgradeItem(sword), false, "no later upgrade rolls it")
eq(#C.readMods(sword), 0, "still nothing after a read")
local rare = newItem(2400)
rare:setCustomAttribute("rarity", 4)
C.forgeDrop(rare, 80)
check(not I.is(rare) and #C.readMods(rare) > 0, "a Rare drop is rolled at once")

check(I.reveal(sword), "identified")
check(not I.is(sword), "the mark is gone") check(#C.readMods(sword) > 0, "the modifiers are there")
eq(#C.readMods(sword), M.modCount(5), "as many as a Legendary has") eq(C.levelOf(sword), 80, "at the level of the drop")
check(not sword.attrs[1]:find("Unidentified", 1, true), "the look follows") eq(I.reveal(sword), false, "once only")

-- ---------------------------------------------------------------- chests, and what is no drop
check(I.is(C.dropItem(2400, 10, 200)), "a Divine chest piece is unidentified")
check(not I.is(C.dropItem(2400, 4, 200)), "a Rare one is not") check(not I.is(C.createItem(2400, 5, 200)), "a made item is not")
local piece = C.dropItem(2466, 5, 200)
eq(C.levelOf(piece), 200, "the level is kept") I.reveal(piece) check(#C.readMods(piece) > 0, "and rolls later")
I.config.enabled = false
check(not I.is(C.dropItem(2400, 10, 200)), "switched off: as before") I.config.enabled = true

-- ---------------------------------------------------------------- uniques
if not ChaosUniqueSpecs then dofile("data/lib/chaos_unique_specs.lua") end
dofile("data/lib/chaos_unique_items.lua")
local uid, spec
for id, s in pairs(ChaosUniqueSpecs) do
	if s.set and s.mods and (not uid or id < uid) then uid, spec = id, s end
end
TYPES[uid] = {name = "base", slot = 8, armor = 10}
local u, plain = newItem(uid), newItem(uid)
ChaosDropUnique(u) ChaosMakeUnique(plain)
check(I.is(u) and C.isUnique(u), "a unique drop is unidentified and still a unique") eq(u:getName(), spec.name, "with its name")
eq(#C.readMods(u), 0, "without its modifiers") eq(ChaosItemSets.setKeyOf(u), nil, "and counts for no set")
check(I.reveal(u), "identified") eq(#C.readMods(u), #C.readMods(plain), "the same unique as before")
eq(u.attrs[1], plain.attrs[1], "the same text") eq(ChaosItemSets.setKeyOf(u), spec.set, "a set piece again")
for k, v in pairs(plain.custom) do eq(u.custom[k], v, "unique attribute " .. k) end
local drop = newItem(uid) ChaosDropUnique(drop) ChaosMakeUnique(drop)
check(not I.is(drop), "whoever writes the numbers identifies it")

-- ---------------------------------------------------------------- the scrolls
Chaos = {t = function(_, text, ...) return select("#", ...) > 0 and string.format(text, ...) or text end}
ChaosShopServices = {services = {}}
local events = {}
local function event() return setmetatable({}, {__index = function(self, k) return function() events[#events + 1] = self return true end end}) end
local action
function Action() action = {ids = {}, id = function(self, id) self.ids[id] = true end, register = function() end} return action end
function GlobalEvent() return event() end
local loginEvent
function CreatureEvent() loginEvent = event() return loginEvent end
local later, players = {}, {}
local function tick() local list = later later = {} for _, f in ipairs(list) do f() end end
addEvent = function(f, _, ...) local a = {...} later[#later + 1] = function() f((table.unpack or unpack)(a)) end end
function Player(id) return players[id] end
EventCallback = event()
dofile("data/scripts/chaos/identify.lua")
check(action.ids[60421] and action.ids[60422], "both scrolls are used by it")
local function newPlayer(guid)
	local p = {store = {}, said = {}, bag = newItem(1988), purse = newItem(1988), given = 0}
	p.getGuid = function() return guid end
	p.getId = function() return guid end
	players[guid] = p
	p.getSlotItem = function(_, s) return s == 3 and p.bag or nil end
	p.getStoreInbox = function() return p.purse end
	p.getInbox = function() return nil end
	p.getStorageValue = function(_, k) return p.store[k] or -1 end
	p.setStorageValue = function(_, k, v) p.store[k] = v end
	p.sendTextMessage = function(_, _, text) p.said[#p.said + 1] = text end
	p.getPosition = function() return {sendMagicEffect = function() end} end
	p.addItem = function(_, id, n) p.given = p.given + n return newItem(id, n) end
	return p
end
local function put(p, ...) for _, i in ipairs({...}) do p.bag.items[#p.bag.items + 1] = i end end
local A = newPlayer(7)
local leg, div, uni, inner = C.dropItem(2400, 5, 90), C.dropItem(2400, 10, 90), newItem(uid), newItem(1988)
ChaosDropUnique(uni)
inner.items = {uni}
put(A, leg, div, inner, rare)
local scroll = newItem(60421, 2)
action.onUse(A, scroll, nil, nil)
check(not I.is(uni) and not I.is(div) and I.is(leg), "two scrolls: the unique in the inner bag and the Divine first")
check(scroll.removed, "two scrolls used up") check(A.said[1]:find("Identified: [Unique] " .. spec.name, 1, true), "told: " .. A.said[1])
scroll = newItem(60421, 5)
action.onUse(A, scroll, nil, nil)
check(not I.is(leg), "the last one") eq(scroll.count, 4, "one item left, one scroll") action.onUse(A, scroll, nil, nil)
eq(scroll.count, 4, "nothing to identify costs nothing") eq(A.said[#A.said], "You carry nothing to identify.", "and says so")

-- Auto Identify, the store's
local B = newPlayer(8)
eq(I.storeCheck(A), nil, "for sale") put(A, C.dropItem(2400, 5, 90)) eq(I.storeGive(A), true, "bought") tick()
check(I.storeCheck(A) ~= nil and I.owned(A), "one per character") eq(#I.find({A.bag}), 0, "what was carried is identified at once")
local function picked(p, item) put(p, item) EventCallback.onItemMoved(p, item) end
for _ = 1, 12 do picked(A, C.dropItem(2466, 5, 50)) end
eq(#later, 1, "one look for a burst of pickups") tick()
eq(#I.find({A.bag}), 0, "picked up: identified, all twelve") check(A.said[#A.said]:find("+7", 1, true), "five names and the rest as a number")
local before = #A.said
picked(A, newItem(2400)) eq(#later, 0, "a plain item asks for nothing") eq(#A.said, before, "and says nothing")
local loot = newItem(1988) loot.items = {C.dropItem(2400, 5, 50)} A.purse.items = {loot}
I.dropped(A) tick() eq(#I.find({A.purse}), 0, "a drop that a pouch took") eq(A.given, 0, "no scrolls and no lesson for the owner")
local gift = C.dropItem(2400, 5, 50) I.given(A, gift) put(A, gift) tick() check(not I.is(gift), "a chest reward")
picked(B, C.dropItem(2400, 5, 50)) tick() eq(#I.find({B.bag}), 1, "nobody else's") B.bag.items = {}
local old, other = newItem(60422), newItem(60422)
old.custom.chaos_identify_owner = 7 other.custom.chaos_identify_owner = 9
A.purse.items = {old, other} put(A, C.dropItem(2400, 5, 90)) loginEvent.onLogin(A) tick()
check(old.removed and not other.removed, "the old infinite scroll goes away at the login") eq(#I.find({A.bag}), 0, "and the login looks too")
A.purse.items = {} before = #A.said loginEvent.onLogin(A) tick() eq(#A.said, before, "a quiet login after that")
local lx = assert(io.open("data/scripts/chaos/loot_explosion.lua")) check(lx:read("*a"):find("ChaosIdentify.auto(player)", 1, true), "Loot all asks too") lx:close()

-- the first drop
local windows = {}
function ModalWindow(id, title, text)
	local w = {id = id, title = title, text = text, buttons = 0}
	return {addButton = function() w.buttons = w.buttons + 1 end, setDefaultEnterButton = function() end,
		setDefaultEscapeButton = function() end, sendToPlayer = function(_, p) w.player = p windows[#windows + 1] = w end}
end
I.given(B, C.dropItem(2400, 4, 90)) eq(#windows + B.given, 0, "a Rare piece explains nothing")
I.given(B, C.dropItem(2400, 5, 90)) eq(B.given, 3, "three scrolls with the first one, out of a chest too")
local w = windows[1]
check(w and w.player == B and w.buttons == 1 and w.id == I.config.modalId, "a window that waits for an Ok")
for _, part in ipairs({"rolled when you identify it", "choose Use", "You got 3 scrolls.", "Veyra the Apothecary", "for 50 gold"}) do
	check(w.text:find(part, 1, true) and B.said[#B.said]:find(part, 1, true), "the window and the chat say: " .. part)
end
I.dropped(B) eq(B.given + #windows, 4, "once a character")
-- every script that hands out such a drop asks for the explanation
for _, f in ipairs({"loot", "retention_loot", "treasure_goblin", "content_rewards", "slaughter", "pocketboss", "areagen", "pinnacle", "uber",
	"raid", "invasion", "worldboss", "descent", "rift", "cursedchest"}) do
	local h = assert(io.open("data/scripts/chaos/" .. f .. ".lua")) local text = h:read("*a") h:close()
	check(text:find("ChaosIdentify.given(", 1, true), f .. ".lua explains the first one")
end

print(string.format("identify_test: %d checks, %d failures", count, failures))
os.exit(failures == 0 and 0 or 1)
