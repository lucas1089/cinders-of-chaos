-- Run from the server/ folder: luajit tests/mail_save_test.lua (and lua5.3; CI runs both). Mock engine API.
-- mail_save.lua: a parcel or letter dropped on a mailbox saves the sender (the engine already saved an offline receiver,
-- so a crash before the sender's next save doubled the parcel), then an online receiver; nothing else saves.
local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

CONTAINER_POSITION = 0xFFFF
ITEM_ATTRIBUTE_TEXT = 1
local callback
EventCallback = setmetatable({}, {__newindex = function(_, k, v) if k == "onItemMoved" then callback = v end end,
	__index = function() return function() return true end end})

local tiles = {}
function Tile(pos) return tiles[pos.x .. "," .. pos.y] end
local function item(id, text, children)
	return {getId = function() return id end, getAttribute = function() return text end,
		getItems = function() return children or {} end}
end
tiles["10,10"] = {getItems = function() return {item(4526), item(2593)} end} -- ground, a mailbox
tiles["20,20"] = {getItems = function() return {item(4526)} end} -- a plain tile

local saved, online = {}, {}
local function player(guid, name)
	local p = {getGuid = function() return guid end, getName = function() return name end}
	online[name] = p
	return p
end
function Player(name) return online[name] end

dofile("data/scripts/chaos/chaos_constants.lua")
Chaos.saveCharacter = function(p) saved[#saved + 1] = p:getName() return true end
dofile("data/scripts/chaos/mail_save.lua")
local MS = ChaosMailSave
eq(type(callback), "function", "the onItemMoved callback is set")

local sender = player(1, "Ash")
local mailbox, plain, bag = {x = 10, y = 10, z = 7}, {x = 20, y = 20, z = 7}, {x = 0xFFFF, y = 64, z = 0}
local function run(it, to)
	saved = {}
	callback(sender, it, 1, {x = 0xFFFF, y = 3, z = 0}, to, nil, nil)
	return table.concat(saved, ",")
end

-- an offline receiver: the engine saved its row, only the sender is left to save
local parcel = item(2596, nil, {item(2599, "Ember\nThe Ashen Gate"), item(2160)})
eq(run(parcel, mailbox), "Ash", "a stamped parcel to an offline receiver saves the sender")
-- an online receiver holds it in memory: saved after the sender
player(2, "Ember")
eq(run(parcel, mailbox), "Ash,Ember", "an online receiver is saved too, after the sender")
eq(run(item(2598, "  Ember  \nhello"), mailbox), "Ash,Ember", "a stamped letter: the first line, trimmed, names the receiver")
eq(run(item(2597, "Ember"), mailbox), "Ash,Ember", "an unstamped letter counts the same")
eq(run(item(2596, nil, {item(2599, "Ash")}), mailbox), "Ash", "mail to oneself saves once")
eq(run(item(2596, nil, {}), mailbox), "Ash", "a parcel without a label still saves the sender")
-- nothing else saves
eq(run(parcel, plain), "", "a parcel on a plain tile")
eq(run(parcel, bag), "", "a parcel into a container")
eq(run(item(2160), mailbox), "", "another item on a mailbox tile")
eq(MS.onMoved(sender, nil, mailbox), 0, "no item")
eq(MS.receiverOf(item(2595, nil, {item(2599, "\n")})), nil, "an empty label names nobody")

print(string.format("mail_save_test: %d checks OK", checks))
