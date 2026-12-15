-- chaos_owner_outfits.lua: the six owner outfits of client pair 122 on the server side, behind one gate (O1024). Loaded with
-- ChaosOwnerOutfits = dofile("data/lib/chaos_owner_outfits.lua")  (shop_config.lua does so; server/tools/install_outfits.py reads the
-- M.outfits lines of data/lib/chaos_owner_outfits_ids.lua behind the same gate). Plain Lua, no engine calls at load
-- (server/tests/owner_outfits_test.lua).
--
-- Gate: config.lua `chaosClientPair` (README "Client pair guard") is 122 or more, read from the file at load (M.PAIR122). A client on
-- pair 121 or older has no outfits 3773-3778 (it would draw nothing), so below 122 nothing here changes anything: no outfits.xml lines,
-- no store offers. The install step (outfits) waits for the same record (client_pair.py PAIR_OWNER_OUTFITS).
--
-- Art: the owner's outfit sheets of 2026-12-15 (client/tools/sprites/gen_owner_outfits.py, table and sums only). One look for both
-- sexes, both addons, no colour mask (final colours). Price: 750 coins, the store's full outfit with both addons (docs/PRICES.md
-- "Cosmetics": outfits 300 / 500 / 750, the pair 37 moon outfits are 750 too). Sold at the end of Cosmetics > Outfits.

local M = {}

M.PAIR = 122
M.CATEGORY = "Outfits"

-- the pair recorded in a config.lua text, or nil (the same reading as server/tools/client_pair.py parse)
function M.parsePair(text)
	if type(text) ~= "string" then
		return nil
	end
	local v = text:match("^%s*chaosClientPair%s*=%s*(%d+)%s*%-?%-?[^\n]*$") or text:match("\n%s*chaosClientPair%s*=%s*(%d+)%s*%-?%-?[^\n]*")
	return v and tonumber(v) or nil
end

-- the recorded pair of the server's config.lua (nil when it cannot be read: no engine, a test, a missing key)
function M.recordedPair(path)
	local f = io.open(path or "config.lua", "r")
	if not f then
		return nil
	end
	local text = f:read("*a")
	f:close()
	return M.parsePair(text)
end

-- the gate, read once at load; tests set it by hand
M.PAIR122 = (M.recordedPair() or 0) >= M.PAIR

local ok, data = pcall(dofile, "data/lib/chaos_owner_outfits_ids.lua")
M.outfits = ok and type(data) == "table" and type(data.outfits) == "table" and data.outfits or {}

-- the store offers; empty while the gate is off
function M.storeOffers()
	local out = {}
	if not M.PAIR122 then
		return out
	end
	for _, o in ipairs(M.outfits) do
		out[#out + 1] = {kind = "outfit", key = "outfit:" .. o.male, looktype = o.male, lookfemale = o.female,
			name = o.name, cost = o.cost, description = o.desc .. " One look for both sexes, both addons."}
	end
	return out
end

-- shop_config.lua: the outfits go to the end of its Outfits category. None while the gate is off.
function M.addStore(cfg)
	if not M.PAIR122 then
		return cfg
	end
	for _, c in ipairs(cfg.categories or {}) do
		if c.name == M.CATEGORY then
			for _, o in ipairs(M.storeOffers()) do
				c.offers[#c.offers + 1] = o
			end
		end
	end
	return cfg
end

return M
