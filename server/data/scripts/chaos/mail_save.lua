-- Mail is saved at once (server/README.md "Save before a database credit"). The base engine sends a parcel or a letter
-- dropped on a mailbox from Mailbox::sendItem, inside the move: to an online receiver it goes into that player's inbox
-- in memory; to an offline one the engine loads the receiver, moves it into the inbox and saves the receiver at once.
-- The sender is not saved, so a crash before the sender's next save brought the sender back with the parcel while the
-- offline receiver's row kept it too: the parcel and everything in it twice. EventCallback onItemMoved cannot catch it:
-- the engine calls it only when the moved item is not removed (game.cpp internalMoveItem, about line 1268), and the
-- offline receiver's temporary player takes the item's parent with it, so the move that doubles never reaches it.
-- Here, BEFORE the move (the depot move hook of Player:onMoveItem, chained as testers.lua does; it never refuses), a mail
-- item going onto a mailbox schedules a save of the sender and of an online receiver for the next dispatcher tick, after
-- the move. Nothing reads the item after the move: delivered to an offline receiver, the engine frees it with that
-- receiver. A move refused later only costs a harmless save. One save per sender every MS.GAP_MS: a request inside the
-- gap joins the save at its end, so mail in a loop cannot keep the dispatcher saving.
-- Stamped ids are the unstamped ones + 1; the receiver is the first line of the letter or of a label in the parcel, the
-- engine's rule (season_core.lua S.mailReceiver). Tests: server/tests/mail_save_test.lua. Lua 5.1 / LuaJIT and 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end

ChaosMailSave = ChaosMailSave or {}
local MS = ChaosMailSave

local iso = (Chaos.seasonConfig or dofile("data/scripts/chaos/season_config.lua")).isolation
local CONTAINER_POS = CONTAINER_POSITION or 0xFFFF
MS.GAP_MS = 2000

local mailboxes = {}
for _, id in ipairs(iso.mailboxIds) do
	mailboxes[id] = true
end
local parcels = {[iso.parcelId] = true, [iso.parcelId + 1] = true}
local letters = {[iso.letterId] = true, [iso.letterId + 1] = true}

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function firstLine(text)
	if type(text) ~= "string" then
		return nil
	end
	local line = (text:match("^([^\r\n]*)") or ""):gsub("^%s+", ""):gsub("%s+$", "")
	return line ~= "" and line or nil
end

local function isMailbox(pos)
	local tile = pos and pos.x ~= CONTAINER_POS and Tile(pos)
	for _, it in ipairs(tile and tile:getItems() or {}) do
		if mailboxes[it:getId()] then
			return true
		end
	end
	return false
end

-- the receiver's name of a mail item, or nil
function MS.receiverOf(item)
	local id = item:getId()
	if letters[id] then
		return firstLine(item:getAttribute(ITEM_ATTRIBUTE_TEXT))
	end
	for _, it in ipairs(parcels[id] and item:getItems() or {}) do
		if it:getId() == iso.labelId then
			local name = firstLine(it:getAttribute(ITEM_ATTRIBUTE_TEXT))
			if name then
				return name
			end
		end
	end
	return nil
end

MS.last = MS.last or {} -- sender guid -> nowMs of its last save
MS.queued = MS.queued or {} -- sender guid -> {receiver name = true} of the save waiting for its tick

-- the scheduled save: the sender (by creature id, checked against its guid), then every online receiver it mailed (by
-- name); no item and no creature is kept between the move and the save
function MS.flush(guid, cid)
	local names = MS.queued[guid] or {}
	MS.queued[guid] = nil
	MS.last[guid] = nowMs()
	local saves = 0
	local sender = Player(cid)
	if sender and sender:getGuid() == guid and Chaos.saveCharacter(sender) then
		saves = saves + 1
	end
	for name in pairs(names) do
		local receiver = Player(name)
		if receiver and receiver:getGuid() ~= guid and Chaos.saveCharacter(receiver) then
			saves = saves + 1
		end
	end
	return saves
end

-- before a move: a mail item going onto a mailbox schedules the save; returns true when one was scheduled or joined
function MS.beforeMove(player, item, toPosition)
	if not player or not item or not toPosition or not isMailbox(toPosition) then
		return false
	end
	local id = item:getId()
	if not parcels[id] and not letters[id] then
		return false
	end
	local guid, cid = player:getGuid(), player:getId()
	local name = MS.receiverOf(item)
	local q = MS.queued[guid]
	if q then
		if name then
			q[name] = true
		end
		return true
	end
	MS.queued[guid] = name and {[name] = true} or {}
	local wait = math.max(0, (MS.last[guid] or -math.huge) + MS.GAP_MS - nowMs())
	addEvent(function()
		local ok, err = pcall(MS.flush, guid, cid)
		if not ok then
			MS.queued[guid] = nil
			print("[Chaos mail save] " .. tostring(err))
		end
	end, wait)
	return true
end

-- /reload scripts runs depot.lua again first (data/scripts loads in path order), and it puts its plain hook back: wrap
-- whatever hook is there unless it is already this wrapper (testers.lua, loaded after, wraps this one the same way).
-- Each wrapper calls the hook it wrapped (a local), never MS.rawDepotMove of a later run: a reload where depot.lua does
-- not put its hook back then doubles the chain, not loops
if ChaosDepot and ChaosDepot.onMoveItem and ChaosDepot.onMoveItem ~= MS.depotMove then
	local raw = ChaosDepot.onMoveItem
	MS.rawDepotMove = raw
	MS.depotMove = function(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
		local ret = raw(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
		if ret == nil or ret == (RETURNVALUE_NOERROR or 0) then
			local ok, err = pcall(MS.beforeMove, player, item, toPosition)
			if not ok then
				print("[Chaos mail save] " .. tostring(err))
			end
		end
		return ret
	end
	ChaosDepot.onMoveItem = MS.depotMove
elseif not ChaosDepot then
	print("[Chaos mail save] ChaosDepot is not loaded (depot.lua): mail does not save the sender")
end
