-- Forge, store and pass (O1160): the store as the server builds it, with its own rules (shop_core.lua). Run from the server folder:
-- shop.lua FOLDER_OF_THIS_FILE OVERLAY WEEKS (OVERLAY: a folder whose files are read first, or "-"). Prints one JSON:
--- {offers = {{cat, parent, key, kind, name, cost, desc, price, was?, tags, parts?, look = {kind, id}?}, ...}, weeks = {{start, items = {{key, price}, ...}}, ...}}.
local J = dofile(arg[1] .. "/jsonout.lua")
local over, WEEKS = arg[2], tonumber(arg[3])
dofile(arg[1] .. "/shop_overlay.lua")(over)

ChaosTimezone = nil
dofile("data/scripts/chaos/timezone_core.lua")
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/shop_core.lua")
local C = ChaosShopCore
local cfg = dofile("data/scripts/chaos/shop_config.lua")
local SF, now = cfg.storefront or {}, os.time()

-- what a wing, a head piece or a cape is called and drawn as (the base server's own wings and auras have no table here)
local art = {wings = {}, aura = {}, unlock = {}}
local function lib(name)
	local ok, m = pcall(dofile, "data/lib/" .. name .. ".lua")
	return ok and type(m) == "table" and m or {}
end
local pack, wear, drawn, own = lib("chaos_pack33_cosmetics"), lib("chaos_wst_wear_ids"), lib("chaos_drawn_wings_ids"), lib("chaos_owner_art")
for _, l in ipairs({pack.wings or {}, wear.wings or {}, drawn.wings or {}, own.wings or {}}) do
	for _, p in ipairs(l) do art.wings[p.id] = {p.look, p.name} end
end
for kind, l in pairs({head = pack.heads or {}, cape = pack.capes or {}}) do
	for _, p in ipairs(l) do art.aura[p.id] = {p.look, p.name, kind} end
end
for kind, l in pairs({head = wear.heads or {}, cape = wear.capes or {}}) do
	for _, p in ipairs(l) do art.unlock["cosmetic_" .. p.key], art.unlock["cosmetic_" .. kind .. "_" .. p.key] = {p.look, p.name, kind}, {p.look, p.name, kind} end
end

local function context(t)
	local featured, keys = {}, C.featured(SF.featured and SF.featured.pool, C.weekKey(t, SF.weekHour or 6), SF.featured and SF.featured.count or 0)
	for _, k in ipairs(keys) do featured[k] = SF.featured.pct or 0 end
	return {now = t, sales = SF.sales, new = SF.new, featured = featured}, keys
end

local offers, by = {}, {}
local ctx = context(now)
for _, cat in ipairs(cfg.categories) do
	for _, o in ipairs(cat.offers or {}) do
		local key = C.offerKey(o)
		local a = (o.kind == "wings" and art.wings[o.id]) or (o.kind == "aura" and art.aura[o.id]) or (o.kind == "unlock" and art.unlock[o.unlock]) or nil
		local l = C.lookOf(o, {})
		local look = a and {kind = a[3] or o.kind, id = a[1]} or (l and l.look and {kind = l.kind, id = l.look})
		local cost = o.cost
		if not cost and o.kind == "bundle" then
			local sum = 0
			for _, p in ipairs(o.parts or {}) do
				local q = type(p) == "table" and p or by[p] and by[p].o
				sum = sum + (q and q.cost or 0)
			end
			o.sum = sum
		end
		local row = {cat = cat.name, parent = cat.parent, rotation = cat.rotationOnly and true or nil, key = key, kind = o.kind, name = o.name or (a and a[2]) or nil, cost = cost, desc = o.description,
			look = look or nil, count = o.count, from = o.availableFrom, untilWhen = o.availableUntil, soon = o.availableSoon and true or nil}
		offers[#offers + 1] = row
		by[key] = by[key] or {o = o, row = row, cat = cat}
	end
end
-- a set names offers that may stand after it, so its price waits for all of them
for _, row in ipairs(offers) do
	local o = by[row.key].o
	if o.kind == "bundle" then
		local names, sum = {}, 0
		for _, p in ipairs(o.parts or {}) do
			local q = type(p) == "table" and {o = p, row = {name = p.name or p.kind}} or by[p]
			if q then
				names[#names + 1] = q.row.name or p
				sum = sum + (q.o.cost or 0)
			end
		end
		row.parts, row.sum = names, sum
		if not o.cost then row.cost, row.made = C.bundleCost(o, sum), true end
	end
	if row.cost then
		local cat = by[row.key].cat
		local price, was, tags = C.price({kind = o.kind, noSale = o.noSale, cost = row.cost, key = row.key, id = o.id, unlock = o.unlock, count = o.count, service = o.service, frame = o.frame, days = o.days}, cat.name, ctx, cat.parent)
		row.price, row.was, row.tags = price, was, tags
	end
end

local weeks = {}
for i = 0, WEEKS - 1 do
	local t = now + i * 604800
	local c, keys = context(t)
	local items = {}
	for _, k in ipairs(keys) do
		local q = by[k]
		if q and q.row.cost then
			items[#items + 1] = {key = k, price = (C.price(q.o, q.cat.name, c, q.cat.parent))}
		else
			items[#items + 1] = {key = k}
		end
	end
	weeks[#weeks + 1] = {start = os.date("!%Y-%m-%d", C.weekEnds(t, SF.weekHour or 6) - 604800), items = items}
end
print(J.json({offers = offers, weeks = weeks}))
