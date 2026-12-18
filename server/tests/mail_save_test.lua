-- Run from the server/ folder: luajit tests/mail_save_test.lua (and lua5.3; CI runs both). Mock engine API.
-- mail_save.lua: a parcel or letter going onto a mailbox schedules, BEFORE the move, a save of the sender (the engine
-- already saved an offline receiver, so a crash before the sender's next save doubled the parcel) and of an online
-- receiver for the next tick. The save never reads the item (delivered to an offline receiver, the engine frees it): the
-- mock item throws on any call after the move. One save per sender every 2 s; nothing else saves; nothing is refused.
local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

CONTAINER_POSITION = 0xFFFF
ITEM_ATTRIBUTE_TEXT = 1
RETURNVALUE_NOERROR = 0
RETURNVALUE_NOTPOSSIBLE = 1
local clock = 100000
os.mtime = function() return clock end
local events = {}
function addEvent(fn, delay) events[#events + 1] = {fn = fn, at = clock + delay} return #events end
local function tick(ms) -- the dispatcher: time passes, due events run in order
	clock = clock + (ms or 0)
	local i = 1
	while i <= #events do
		local e = events[i]
		if e.at <= clock then
			table.remove(events, i)
			e.fn()
		else
			i = i + 1
		end
	end
end

local tiles = {}
function Tile(pos) return tiles[pos.x .. "," .. pos.y] end
local freed = false -- true once the move is done: the engine may have freed the item with an offline receiver
local function item(id, text, children)
	local it = {}
	local function guard(v) return function() if freed then error("item read after the move") end return v end end
	it.getId, it.getAttribute, it.getItems = guard(id), guard(text), guard(children or {})
	return it
end
tiles["10,10"] = {getItems = function() return {item(4526), item(2593)} end} -- ground, a mailbox
tiles["20,20"] = {getItems = function() return {item(4526)} end} -- a plain tile

local saved, byName, byCid = {}, {}, {}
local function player(cid, guid, name)
	local p = {getId = function() return cid end, getGuid = function() return guid end, getName = function() return name end,
		sendTextMessage = function() end}
	byName[name], byCid[cid] = p, p
	return p
end
function Player(k) return type(k) == "number" and byCid[k] or byName[k] end

local depotRet = RETURNVALUE_NOERROR
ChaosDepot = {onMoveItem = function() return depotRet end}
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/mail_save.lua")
-- after the load: season_config.lua's launch_core.lua loads chaos_constants.lua again
Chaos.saveCharacter = function(p) saved[#saved + 1] = p:getName() return true end
local MS = ChaosMailSave
eq(type(MS.rawDepotMove), "function", "the depot move hook is chained")
eq(rawget(_G, "EventCallback"), nil, "no onItemMoved callback: the engine skips it for an offline receiver (item removed)")

local sender = player(268435457, 1, "Ash")
local mailbox, plain, bag = {x = 10, y = 10, z = 7}, {x = 20, y = 20, z = 7}, {x = 0xFFFF, y = 64, z = 0}
-- one move: the hook, then the move frees the item, then the next ticks
local function send(it, to, ms)
	saved, freed = {}, false
	local ret = ChaosDepot.onMoveItem(sender, it, 1, {x = 0xFFFF, y = 3, z = 0}, to, nil, nil)
	eq(ret, depotRet, "the hook keeps the depot's answer")
	freed = true
	tick(ms or 0)
	return table.concat(saved, ",")
end
local function label(name) return item(2599, name) end

-- an offline receiver: the engine saved its row; the sender is saved on the next tick, the item is never read again
local parcel = function(name) return item(2595, nil, {label(name), item(2160)}) end
eq(send(parcel("Ember\nThe Ashen Gate"), mailbox), "Ash", "a parcel to an offline receiver saves the sender, item freed")
-- inside 2 s: joined into one save at the end of the gap
eq(send(item(2597, "Ember"), mailbox, 500), "", "a second letter inside the gap does not save at once")
eq(#events, 1, "one save waits")
eq(send(item(2597, "Ember"), mailbox, 500), "", "a third letter joins the same save")
eq(#events, 1, "still one save")
tick(1000)
eq(table.concat(saved, ","), "Ash", "the waiting save runs at the end of the gap, once")
-- an online receiver holds the mail in memory: saved after the sender
player(268435458, 2, "Ember")
tick(2000)
eq(send(parcel("Ember"), mailbox), "Ash,Ember", "an online receiver is saved too, after the sender")
tick(2000)
eq(send(item(2598, "  Ember  \nhello"), mailbox), "Ash,Ember", "a stamped letter: the first line, trimmed, names the receiver")
tick(2000)
eq(send(item(2596, nil, {label("Ash")}), mailbox), "Ash", "mail to oneself saves once")
tick(2000)
eq(send(item(2595, nil, {}), mailbox), "Ash", "a parcel without a label still saves the sender")
-- the sender logged out before the tick: nothing is saved (the logout saved it), another creature id is not used
tick(2000)
saved, freed = {}, false
ChaosDepot.onMoveItem(sender, parcel("Ember"), 1, {x = 0xFFFF, y = 3, z = 0}, mailbox)
freed = true
byCid[268435457] = nil
tick(0)
eq(table.concat(saved, ","), "Ember", "a sender gone before the tick is not saved, the online receiver is")
byCid[268435457] = sender
-- nothing else saves
tick(2000)
eq(send(parcel("Ember"), plain), "", "a parcel on a plain tile")
eq(send(parcel("Ember"), bag), "", "a parcel into a container")
eq(send(item(2160), mailbox), "", "another item on a mailbox tile")
eq(#events, 0, "nothing waits")
-- a move the depot hook (or the tester mail rule before it) refuses schedules nothing
depotRet = RETURNVALUE_NOTPOSSIBLE
eq(send(parcel("Ember"), mailbox), "", "a refused move schedules no save")
eq(#events, 0, "nothing waits after a refusal")
depotRet = RETURNVALUE_NOERROR
eq(MS.beforeMove(sender, nil, mailbox), false, "no item")
freed = false
eq(MS.receiverOf(item(2595, nil, {label("\n")})), nil, "an empty label names nobody")

-- /reload scripts: depot.lua runs again and puts a new plain hook back, then mail_save.lua: the save wraps the new hook,
-- reload after reload, the old hook is no longer called, and a second run of mail_save.lua alone wraps nothing more
local hook, calls = ChaosDepot.onMoveItem, {}
for round = 1, 2 do
	calls[round] = 0
	ChaosDepot.onMoveItem = function() calls[round] = calls[round] + 1 return depotRet end
	dofile("data/scripts/chaos/mail_save.lua")
	Chaos.saveCharacter = function(p) saved[#saved + 1] = p:getName() return true end
	local reloaded = ChaosDepot.onMoveItem
	local before = calls[round - 1]
	eq(reloaded ~= hook, true, "reload " .. round .. ": a new wrapper")
	tick(2000)
	eq(send(parcel("Ember"), mailbox), "Ash,Ember", "reload " .. round .. ": a parcel still saves the sender and the receiver")
	eq(calls[round], 1, "reload " .. round .. ": the new depot hook runs once")
	eq(calls[round - 1], before, "reload " .. round .. ": the old depot hook never again")
	depotRet = RETURNVALUE_NOTPOSSIBLE
	eq(send(parcel("Ember"), mailbox), "", "reload " .. round .. ": a refusal of the new hook still schedules nothing")
	depotRet = RETURNVALUE_NOERROR
	dofile("data/scripts/chaos/mail_save.lua")
	eq(ChaosDepot.onMoveItem, reloaded, "reload " .. round .. ": a second run of mail_save.lua alone wraps nothing more")
	hook = reloaded
end
-- a reload where depot.lua does not put its hook back (it failed to load): testers.lua's wrapper stands over this one,
-- then mail_save.lua wraps it. The chain is longer, never a loop: the old wrapper calls the hook it wrapped
do
	local base, outer = 0, 0
	ChaosDepot.onMoveItem = function() base = base + 1 return depotRet end
	dofile("data/scripts/chaos/mail_save.lua")
	local first = ChaosDepot.onMoveItem
	ChaosDepot.onMoveItem = function(...) outer = outer + 1 return first(...) end -- testers.lua's wrapper
	dofile("data/scripts/chaos/mail_save.lua")
	Chaos.saveCharacter = function(p) saved[#saved + 1] = p:getName() return true end
	tick(2000)
	saved, freed = {}, false
	local ok, ret = pcall(ChaosDepot.onMoveItem, sender, parcel("Ember"), 1, {x = 0xFFFF, y = 3, z = 0}, mailbox)
	freed = true
	eq(ok, true, "no depot hook from the reload: a move ends (" .. tostring(ret) .. ")")
	eq(ret, RETURNVALUE_NOERROR, "no depot hook from the reload: the depot's answer")
	eq(outer, 1, "the wrapper between runs once")
	eq(base, 1, "the depot hook runs once")
	tick(0)
	eq(table.concat(saved, ","), "Ash,Ember", "the doubled chain still saves once (the second request joins the first)")
	eq(#events, 0, "nothing else waits")
end

print(string.format("mail_save_test: %d checks OK", checks))
