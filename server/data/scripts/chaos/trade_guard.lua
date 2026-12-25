-- The trade window: an item is traded only as it was offered (server/README.md "The offered item stays as it was offered").
-- Tests: tests/trade_guard_test.lua; the signature of an item: ChaosItemCodec.signature (item_codec.lua).
--
-- The engine closes a trade when an offered item is moved, split or used up. A script that changes it in place (a gem taken
-- out, an orb, the bench, a stone) only sends an update, so a seller could offer a piece with a Perfect gem, wait for the
-- buyer to accept, take the gem out and accept. The signature of the item, and of everything in an offered container, is
-- kept at the offer and compared when the second player accepts; a difference on either side ends the trade.
--
-- The events are on since tools/patch_season_events.py. Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosItemCodec or not ChaosItemCodec.signature then
	dofile("data/scripts/chaos/item_codec.lua")
end

ChaosTradeGuard = ChaosTradeGuard or {}
local TG = ChaosTradeGuard

TG.KEEP = 20 -- offers kept per player; the engine asks onTradeRequest before it refuses a second offer, so one trade has many
TG.TEXT = "The offered item changed. Trade again."
-- player id -> {list = {{item, sig}...} (oldest first), lost = true when an offer fell out of the list}
TG.offers = TG.offers or {}

-- the item handles are only compared (the engine compares the pointers), never read: an old one may point nowhere
local function find(o, item)
	for i, row in ipairs(o and o.list or {}) do
		if row.item == item then
			return row, i
		end
	end
	return nil
end

function TG.offer(player, item)
	local o = TG.offers[player:getId()] or {list = {}}
	TG.offers[player:getId()] = o
	local _, i = find(o, item)
	if i then
		table.remove(o.list, i)
	end
	o.list[#o.list + 1] = {item = item, sig = ChaosItemCodec.signature(item)}
	if #o.list > TG.KEEP then
		table.remove(o.list, 1)
		o.lost = true
	end
end

-- true when the item is as it was offered. An item without an offer is the document of a house sale (!sellhouse starts the
-- trade itself), unless offers of this player fell out of the list
function TG.same(player, item)
	local o = TG.offers[player:getId()]
	local row = find(o, item)
	if not row then
		return not (o and o.lost)
	end
	return row.sig == ChaosItemCodec.signature(item)
end

local request = EventCallback
request.onTradeRequest = function(player, target, item)
	TG.offer(player, item)
	return true
end
request:register(1)

-- both players accepted: the trade ends here either way, so their offers are forgotten
local accept = EventCallback
accept.onTradeAccept = function(player, target, item, targetItem)
	local same = TG.same(player, item) and TG.same(target, targetItem)
	TG.offers[player:getId()], TG.offers[target:getId()] = nil, nil
	if not same then
		for _, p in ipairs({player, target}) do
			p:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(p, TG.TEXT))
		end
		return false
	end
	return true
end
accept:register(1)

local logout = CreatureEvent("ChaosTradeGuardLogout")
function logout.onLogout(player)
	TG.offers[player:getId()] = nil
	return true
end
logout:register()

return TG
