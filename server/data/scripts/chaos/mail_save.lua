-- Mail is saved at once (server/README.md "Save before a database credit"). The base engine sends a parcel or a letter
-- dropped on a mailbox from Mailbox::sendItem, inside the move: to an online receiver it goes into that player's inbox
-- in memory; to an offline one the engine loads the receiver, moves it into the inbox and saves the receiver at once.
-- The sender is not saved, so a crash before the sender's next save brought the sender back with the parcel while the
-- offline receiver's row kept it too: the parcel and everything in it twice. Here, after the move (EventCallback
-- onItemMoved, the engine runs it only for a move that succeeded), the sender is saved, then an online receiver.
-- Stamped ids are the unstamped ones + 1 (the engine stamps what it sent); the receiver is the first line of the
-- letter or of a label in the parcel, the engine's rule (season_core.lua S.mailReceiver).
-- Tests: server/tests/mail_save_test.lua. Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end

ChaosMailSave = ChaosMailSave or {}
local MS = ChaosMailSave

local iso = (Chaos.seasonConfig or dofile("data/scripts/chaos/season_config.lua")).isolation
local CONTAINER_POS = CONTAINER_POSITION or 0xFFFF

local mailboxes = {}
for _, id in ipairs(iso.mailboxIds) do
	mailboxes[id] = true
end
local parcels = {[iso.parcelId] = true, [iso.parcelId + 1] = true}
local letters = {[iso.letterId] = true, [iso.letterId + 1] = true}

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

-- after a move: a mail item dropped on a mailbox saves the sender, then an online receiver; returns the saves made
function MS.onMoved(player, item, toPosition)
	if not player or not item or not toPosition or not isMailbox(toPosition) then
		return 0
	end
	local id = item:getId()
	if not parcels[id] and not letters[id] then
		return 0
	end
	local saves = Chaos.saveCharacter(player) and 1 or 0
	local okR, name = pcall(MS.receiverOf, item)
	local receiver = okR and name and Player(name) or nil
	if receiver and receiver:getGuid() ~= player:getGuid() and Chaos.saveCharacter(receiver) then
		saves = saves + 1
	end
	return saves
end

local moved = EventCallback
moved.onItemMoved = function(player, item, count, fromPosition, toPosition, fromCylinder, toCylinder)
	local ok, err = pcall(MS.onMoved, player, item, toPosition)
	if not ok then
		print("[Chaos mail save] " .. tostring(err))
	end
end
moved:register(60) -- after the season, season mode and SSF race tags (50-52)
