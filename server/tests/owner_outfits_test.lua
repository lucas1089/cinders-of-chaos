-- Run from the server/ folder: luajit tests/owner_outfits_test.lua (and lua5.3; CI runs both)
-- The six owner outfits of client pair 122 (O1026, data/lib/chaos_owner_outfits.lua and the generated chaos_owner_outfits_ids.lua):
-- the looks follow pair 121's last outfit (3772) in order and match the art table of client/tools/sprites/gen_owner_outfits.py, the
-- gate is config.lua chaosClientPair >= 122 (nothing changes below it), and when it is on the store sells them at the end of
-- Cosmetics > Outfits at 750 coins.
local n = 0
local function eq(a, b, m)
	n = n + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

local M = dofile("data/lib/chaos_owner_outfits.lua")
eq(M.PAIR, 122, "pair 122")
eq(M.PAIR122, false, "no config.lua next to the tests: the gate is off")
eq(M.parsePair("x = 1\nchaosClientPair = 122 -- shipped\n"), 122, "the record")
eq(M.parsePair("x = 1\n"), nil, "no key")
eq(#M.storeOffers(), 0, "gate off: no offer")
local cfg = {categories = {{name = "Outfits", offers = {}}}}
M.addStore(cfg)
eq(#cfg.categories[1].offers, 0, "gate off: the store is unchanged")

local IDS = dofile("data/lib/chaos_owner_outfits_ids.lua")
eq(IDS.PAIR, 122, "the ids file names pair 122")
eq(#M.outfits, 6, "six outfits")
local keys, names = {}, {}
for i, o in ipairs(M.outfits) do
	eq(o.male, 3772 + i, o.key .. ": looks follow pair 121's 3772 outfits in order")
	eq(o.female, o.male, o.key .. ": one look for both sexes")
	eq(keys[o.key], nil, o.key .. ": unique key") keys[o.key] = true
	eq(names[o.name], nil, o.name .. ": unique name") names[o.name] = true
	eq(type(o.namePt) == "string" and #o.namePt > 3, true, o.key .. ": a pt-BR name")
	eq(o.cost, 750, o.key .. ": 750 coins, a full outfit with both addons")
	eq(o.category, "Outfits", o.key .. ": sold in Outfits")
	eq(#o.desc > 20, true, o.key .. ": a description")
end

-- the same rows as the art table (client/tools/sprites/art_import/owner_outfits.csv: key,src,new,...)
local f = io.open("../client/tools/sprites/art_import/owner_outfits.csv", "r")
eq(f ~= nil, true, "the art table is there")
local rows = {}
for line in f:lines() do
	local key, new = line:match("^([%w_]+),%x+,(%d+),")
	if key then rows[#rows + 1] = {key = key, look = tonumber(new)} end
end
f:close()
eq(#rows, #M.outfits, "the art table has the same rows")
for i, r in ipairs(rows) do
	eq(r.key, M.outfits[i].key, r.key .. ": key")
	eq(r.look, M.outfits[i].male, r.key .. ": look")
end

-- the gate on: the offers at the end of Outfits
M.PAIR122 = true
cfg = {categories = {{name = "Wings", offers = {}}, {name = "Outfits", offers = {{key = "outfit:1"}}}}}
M.addStore(cfg)
eq(#cfg.categories[2].offers, 7, "gate on: six offers after the old one")
eq(#cfg.categories[1].offers, 0, "other categories unchanged")
local o = cfg.categories[2].offers[2]
eq(o.kind, "outfit", "an outfit offer")
eq(o.key, "outfit:3773", "its key")
eq(o.looktype, 3773, "male look")
eq(o.lookfemale, 3773, "female look")
eq(o.cost, 750, "price")

print("owner_outfits_test: " .. n .. " checks OK")
