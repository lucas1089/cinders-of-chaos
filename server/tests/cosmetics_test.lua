-- Run from the server/ folder: luajit tests/cosmetics_test.lua (and lua5.3; CI runs both)
-- Cosmetics (cosmetics_core.lua, cosmetics_config.lua, cosmetics_store.lua, cosmetics.lua, the skin hook of
-- data/spells/chaos/_common.lua): the shipped config against the real effect catalogues of the client pair (every swap
-- is a recolour inside one family, every variant exists), the spells of each line, the achievements, the store
-- categories, readable colours; ownership, choosing, the spell skin lookup; then cosmetics.lua on a mocked engine
-- (store unlock, choosing, the cast hook, kill effects on the killing blow only, chat name colours for everybody, the
-- label accent, previews to the asking player only) and _common.lua's swap during a cast with the default fallback.
CONST_ME_FIREWORK_YELLOW = CONST_ME_FIREWORK_YELLOW or 29 -- shop_config.lua reads it
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/cosmetics_core.lua")
local K = ChaosCosmeticsCore
local cfg = dofile("data/scripts/chaos/cosmetics_config.lua")
local shop = dofile("data/scripts/chaos/shop_config.lua")
local achievementsData = dofile("data/scripts/chaos/achievements_data.lua")

local n = 0
local function eq(a, b, m)
	n = n + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

local function readFile(path)
	local f = io.open(path, "r")
	if not f then
		return nil
	end
	local s = f:read("*a")
	f:close()
	return s
end

-- ---------------------------------------------------------------- the client pair's effects (catalogues)
local function csv(path)
	local rows, header = {}, nil
	for line in (readFile(path) or ""):gmatch("[^\r\n]+") do
		local cells, i = {}, 1
		-- simple CSV: quoted cells may hold commas
		while i <= #line do
			if line:sub(i, i) == '"' then
				local j = line:find('"', i + 1, true)
				cells[#cells + 1] = line:sub(i + 1, j - 1)
				i = j + 2
			else
				local j = line:find(",", i, true) or (#line + 1)
				cells[#cells + 1] = line:sub(i, j - 1)
				i = j + 1
			end
		end
		if not header then
			header = cells
		else
			local row = {}
			for k, h in ipairs(header) do
				row[h] = cells[k]
			end
			rows[#rows + 1] = row
		end
	end
	return rows
end
local catalog = {fx = {}, missile = {}, vfx = {}, vmissile = {}}
local style, size = {fx = {}, missile = {}}, {vfx = {}, vmissile = {}}
for _, r in ipairs(csv("data/spells/effects_catalog.csv")) do
	local t = r.category == "missile" and "missile" or "fx"
	catalog[t][r.name] = true
	style[t][r.name] = r.style
end
for _, path in ipairs({"data/spells/vfx_catalog.csv", "data/spells/vfx_art_catalog.csv"}) do
	for _, r in ipairs(csv(path)) do
		local t = r.kind == "missile" and "vmissile" or (r.kind == "effect" and "vfx" or nil)
		if t then
			catalog[t][r.name] = true
			size[t][r.name] = r.size .. "/" .. r.frames
		end
	end
end
eq(catalog.vfx.aura_burst_god, true, "the catalogue was read")
eq(catalog.fx.shadow_ring, true, "the procedural catalogue was read")

-- a recolour family is one picture: the same style (procedural) or the same size and frame count (pack effects)
for t, fams in pairs(cfg.families) do
	for fam, members in pairs(fams) do
		local first
		for _, m in ipairs(members) do
			local shape = (style[t] or size[t])[m]
			eq(shape ~= nil, true, t .. " " .. m .. " is in the pair")
			first = first or shape
			eq(shape, first, "family " .. t .. "." .. fam .. ": " .. m .. " has the shape of the others")
		end
	end
end

-- spells of the lines (spells_chaos.xml): spell id -> {[vocation] = true}
local spellVocations = {}
local xml = readFile("data/spells/chaos/spells_chaos.xml")
for attrs, body in xml:gmatch("<instant ([^>]-)>(.-)</instant>") do
	local id = tonumber(attrs:match('spellid="(%d+)"'))
	if id then
		spellVocations[id] = {}
		for v in body:gmatch('vocation name="([^"]+)"') do
			spellVocations[id][v] = true
		end
	end
end
local achievements = {}
for _, a in ipairs(achievementsData.list) do
	achievements[a.id] = a.name
end

-- ---------------------------------------------------------------- the shipped config
local problems, warnings = K.validate(cfg, {catalog = catalog, achievements = achievements, shop = shop,
	spellVocations = spellVocations})
for _, p in ipairs(problems) do
	print("problem: " .. p)
end
for _, w in ipairs(warnings) do
	print("note: " .. w)
end
eq(#problems, 0, "shipped config validates")
eq(#warnings, 0, "every store cosmetic is sold")
eq(cfg.opcode, ChaosOpcodes.cosmetics, "opcode in chaos_constants.lua")
local usedOpcodes = {}
for name, op in pairs(ChaosOpcodes) do
	eq(usedOpcodes[op], nil, "opcode " .. op .. " used once (" .. name .. ")")
	usedOpcodes[op] = name
end
-- storages in the Chaos range, inside the reserved block, distinct
local st, seen = cfg.storage, {}
for _, key in ipairs({st.killfx, st.lootbeam, st.chatcolor}) do
	eq(key >= 7100940 and key <= 7100949 and not seen[key], true, "storage " .. key)
	seen[key] = true
end
for _, l in ipairs(cfg.lines) do
	local key = st.skinBase + l.slot
	eq(key >= 7100940 and key <= 7100949 and not seen[key], true, "line storage " .. key)
	seen[key] = true
end

-- counts and prices (README "Cosmetics")
local count, store = {}, {}
for _, c in ipairs(cfg.cosmetics) do
	count[c.kind] = (count[c.kind] or 0) + 1
	if c.source == "store" and K.COMBAT_KINDS and K.COMBAT_KINDS[c.kind] then
		-- combat cosmetics others see (O318): 150-250 coins, docs/PRICES.md
		eq(c.price >= 80 and c.price <= 800, true, "combat cosmetic price in the store band: " .. c.key) -- O1160: the owner changes it in the Forge
	elseif c.source == "store" then
		-- the owner prices each look in the Forge (O1160); the first of a kind stands for it in the counts below
		local tier = c.kind .. (c.premium and ":premium" or "")
		store[tier] = store[tier] or c.price
		eq(c.price >= 80 and c.price <= 800, true, "a price in the store band: " .. c.key)
	end
end
-- the orbiting auras (O927): 20, ids 910-929, 300 each, the three premium particle auras 450 (docs/PRICES.md); O1119: The Ten
-- Pages, only for all ten chapters of the Tale of Cinderhold
do
	local n, prem = 0, {}
	for _, c in ipairs(cfg.cosmetics) do
		if c.key == "orbit_ledger" then
			eq(c.id, 930, "The Ten Pages") eq(c.source, "achievement", "never sold") eq(c.achievement, "cinderhold_10", "the whole saga")
			eq(c.price, nil, "no price")
		elseif c.kind == "orbit" then
			n = n + 1
			eq(c.id >= 910 and c.id <= 929, true, "orbit id in 910-929: " .. c.key)
			eq(c.price >= 80 and c.price <= 800, true, "orbit price: " .. c.key)
			if c.premium then prem[#prem + 1] = c.art end
		end
	end
	eq(n, 20, "20 orbiting auras") eq(#cfg.orbits, 21, "20 orbit arts and the prize")
	eq(table.concat(prem, ","), "prism,comet,galaxy", "the premium tier")
end
eq(count.spellskin, 26, "26 spell skins (12 first, 14 for the spells of the starter builds, O563)")
eq(count.killfx, 10, "10 kill effects (the five store ones of the first generation were removed, O715, and the 17 earned plain ones, O723: Honor Brand, Verdigris Splash, Pact Ember, 4 store dissolves, 3 achievement dissolves)")
eq(count.lootbeam, 20, "20 label accents (three PvP, 4 reward track, 3 Pact months, 1 Candlemarks, the 7-day streak, the season pass free track O871, 2 anniversary candles O925)")
eq(count.chatcolor, 25, "25 chat colours (three PvP, 5 reward track, the Pact's, 1 Candlemarks, the collection reward, the season pass free track O871, 4 Uber pinnacle first kills O876, 3 anniversary candles O925)")
-- the Chaos Pact (VIP) perks: never sold, every monthly key and the chat colour are pact cosmetics
local pactCfg = dofile("data/scripts/chaos/pact_config.lua")
local byKeyC = {}
for _, c in ipairs(cfg.cosmetics) do
	byKeyC[c.key] = c
end
eq(byKeyC[pactCfg.perks.chatColor].source, "pact", "the Pact chat colour is a pact cosmetic")
local nMonthly = 0
for month, key in pairs(pactCfg.perks.monthly) do
	nMonthly = nMonthly + 1
	eq(byKeyC[key] ~= nil and byKeyC[key].source, "pact", "monthly " .. month .. ": a pact cosmetic")
	eq(byKeyC[key].price, nil, "monthly " .. month .. ": never sold")
end
eq(nMonthly, 4, "four months planned (January and March 2027 had a kill effect each, removed O723)")
eq(K.how(byKeyC.kill_pact_ember), "Chaos Pact: Chaos Pact, November 2026", "the window's line")
-- the price of a look is the owner's to change in the Forge (O1160); store_balance_config.lua cosmetics holds the band
eq(store.spellskin >= 80 and store.spellskin <= 800, true, "skins") eq(store.killfx >= 80 and store.killfx <= 800, true, "kill effects")
eq(store.lootbeam >= 80 and store.lootbeam <= 800, true, "label accents") eq(store.chatcolor >= 80 and store.chatcolor <= 800, true, "chat colours")
eq(count.footprint, 14, "14 footprints (9 store, an achievement, the reward track, two boss drops, the collection reward)")
eq(count.outline, 13, "13 outlines (9 store, an achievement, the reward track, two boss drops)")
eq(store.footprint >= 80 and store.footprint <= 800, true, "footprints") eq(store.outline >= 80 and store.outline <= 800, true, "outlines")
-- every line has 1 to 8 skins (O563: the Necromancer line has two, the Mystic line seven)
for _, l in ipairs(cfg.lines) do
	local skins = K.index(cfg).skinsOfLine[l.key]
	eq(skins ~= nil and #skins >= 1 and #skins <= 8, true, l.key .. ": skins")
end

-- the validator refuses what is not a recolour, unknown effects, power, unreadable colours, a wrong store price
local function broken(change)
	local copy = {}
	for k, v in pairs(cfg) do
		copy[k] = v
	end
	copy.cosmetics = {}
	for i, c in ipairs(cfg.cosmetics) do
		local cc = {}
		for k, v in pairs(c) do
			cc[k] = v
		end
		copy.cosmetics[i] = cc
	end
	change(copy.cosmetics)
	local p = K.validate(copy, {catalog = catalog, achievements = achievements, shop = shop, spellVocations = spellVocations})
	return table.concat(p, "\n")
end
local function kfx(l)
	for _, c in ipairs(l) do
		if c.key == "kill_emberfade" then
			return c
		end
	end
end
eq(broken(function(l) l[1].vfx = {aura_burst_gold = "dome_blast_fire"} end):find("not a recolour", 1, true) ~= nil, true,
	"another picture is refused")
eq(broken(function(l) l[1].fx = {blood_rune = "no_such_rune"} end):find("not a recolour", 1, true) ~= nil, true,
	"an unknown variant is refused")
eq(broken(function(l) l[1].damage = 10 end):find("not cosmetic", 1, true) ~= nil, true, "power is refused")
eq(broken(function(l) l[1].spells = {200} end):find("not a spell of", 1, true) ~= nil, true, "a spell of another line")
eq(broken(function(l) l[1].spells = {223, 222, 247, 220} end):find("1 to 3 spells", 1, true) ~= nil, true, "3 spells at most")
eq(broken(function(l) kfx(l).vfx = "no_such_effect" end):find("not an effect", 1, true) ~= nil, true, "kill effect unknown")
eq(broken(function(l) l[15].accent = "#c0c0c0f0" end):find("unreadable", 1, true) ~= nil, true, "a light accent")
eq(broken(function(l) l[15].accent = "#46180940" end):find("transparent", 1, true) ~= nil, true, "a see-through accent")
eq(broken(function(l) l[20].color = "#303030" end):find("not readable", 1, true) ~= nil, true, "a dark chat colour")
eq(broken(function(l) l[1].price = 999 end):find("store price", 1, true) ~= nil, true, "price mismatch with the store")
eq(broken(function(l) kfx(l).achievement = "nope" end):find("does not exist", 1, true) ~= nil, true, "unknown achievement")
eq(broken(function(l) l[2].id = 1 end):find("used twice", 1, true) ~= nil, true, "id twice")

-- colours: contrast maths
eq(math.floor(K.contrast("#ffffff", "#000000") + 0.5), 21, "white on black is 21")
eq(K.contrast("#123456", "#123456"), 1, "same colour is 1")
eq(K.contrast("nope", "#000000"), nil, "bad colour")

-- ---------------------------------------------------------------- the store categories (cosmetics_store.lua)
local cats = {}
for _, c in ipairs(shop.categories) do
	cats[c.name] = c
end
for _, k in ipairs(cfg.kinds) do
	local cat = cats[k.store]
	eq(cat ~= nil, true, "store category " .. k.store)
	for _, o in ipairs(cat.offers) do
		local c = K.ofUnlock(cfg, o.unlock)
		eq(c ~= nil and c.kind == k.key, true, "offer " .. o.unlock .. " is a " .. k.key)
		eq(o.gift, false, "not giftable (unlocks run on the buyer)")
		eq(type(o.icon), "number", "icon")
		eq(#o.description <= 140, true, "description fits the offer: " .. o.unlock)
	end
end
eq(K.ofUnlock(cfg, "cosmetic_kill_emberfade"), nil, "an achievement cosmetic is no store unlock")
eq(K.ofUnlock(cfg, "transmog_falconer"), nil, "other unlocks are not ours")
eq(cats["Name Plates"] ~= nil and #cats["Name Plates"].offers, 13, "13 frames in the store")
-- the transmog store sets (follow-up): offers at the sets' prices
local tm = {}
for _, o in ipairs(cats["Appearances"].offers) do
	tm[o.unlock] = o.cost
end
for _, k in ipairs({"transmog_falconer", "transmog_lionguard"}) do eq(tm[k] >= 80 and tm[k] <= 800, true, k .. ": the store band") end
-- every store and exclusive frame exists everywhere a frame must (shop_core.lua FRAMES is shop.lua's list)
dofile("data/scripts/chaos/nameplate_core.lua")
dofile("data/scripts/chaos/shop_core.lua")
local framesSold = {}
for _, o in ipairs(cats["Name Plates"].offers) do
	framesSold[o.frame] = true
end
for i, f in ipairs(ChaosShopCore.FRAMES) do
	eq(ChaosNameplate.FRAMES[f], true, "nameplate_core frame " .. f)
	eq(readFile("../client/overlay/modules/game_nameplate/images/plate_" .. f .. ".png") ~= nil, true, "art plate_" .. f)
	eq(ChaosShopCore.frameStorage(Chaos.storage, i) ~= nil, true, "a storage slot for " .. f)
	eq(framesSold[f] == true, i <= 13, f .. ": the first 13 are sold, the exclusives never")
end
for f in pairs(framesSold) do
	eq(ChaosShopCore.frameIndex(f) ~= nil, true, "shop_core.lua FRAMES has " .. f)
end
eq(ChaosShopCore.frameStorage(Chaos.storage, 8), 7100768, "slot 8 in the first block")
eq(ChaosShopCore.frameStorage(Chaos.storage, 9), 7102010, "slot 9 in the wardrobe block")
eq(ChaosShopCore.frameStorage(Chaos.storage, 39), nil, "past the block")
-- the store unlock hooks of shop_services.lua
local services = readFile("data/scripts/chaos/shop_services.lua")
eq(services:find("ChaosTransmog.storeUnlock(name)", 1, true) ~= nil, true, "unlockEntry asks the transmog sets")
eq(services:find("ChaosCosmetics.storeUnlock(name)", 1, true) ~= nil, true, "unlockEntry asks the cosmetics")

-- ---------------------------------------------------------------- Chaos outfit shaders (cfg.outfitShaders, on and priced)
do
	local os_ = cfg.outfitShaders
	eq(os_.enabled, true, "the outfit shaders are on sale (owner approval 2026-10-13)")
	eq(#os_.list, 6, "six outfit shaders")
	local ids, priced = {}, 0
	for _, s in ipairs(os_.list) do
		ids[s.shaderId] = true
		priced = priced + (s.price and 1 or 0)
		eq(s.price >= 80 and s.price <= 800, true, s.key .. ": a price in the store band")
	end
	eq(priced, 6, "every one priced")
	for id = 19, 24 do
		eq(ids[id], true, "shaders.xml id " .. id)
	end
	local sold = dofile("data/scripts/chaos/cosmetics_store.lua")("outfitshader")
	eq(#sold.offers, 6, "on: six store offers")
	for _, o in ipairs(sold.offers) do
		eq(o.kind .. ":" .. tostring(o.gift), "unlock:false", o.name .. ": an account unlock, not giftable")
	end
	-- sold in the Outfit Shaders subcategory (Cosmetics), after the base shaders (a category of their own before
	-- the store clean-up of 2026-10-21)
	local inShop = 0
	for _, c in ipairs(shop.categories) do
		for _, o in ipairs(c.offers) do
			for _, s in ipairs(sold.offers) do
				if o.unlock == s.unlock then
					inShop = inShop + 1
					eq(c.name .. "/" .. tostring(c.parent), "Outfit Shaders/Cosmetics", o.name .. ": under Cosmetics > Outfit Shaders")
				end
			end
		end
	end
	eq(inShop, 6, "the six Chaos shaders are in shop_config.lua")
	eq(readFile("data/scripts/chaos/cosmetics_config.lua"):find("PLACEHOLDER PRICES", 1, true) ~= nil, true, "prices flagged")
	-- off (a copy with the switch off): nothing listed, granted, sold or added
	local off = {cosmetics = cfg.cosmetics, outfitShaders = {enabled = false, list = os_.list}}
	eq(#K.outfitShaderList(off), 0, "off: no list")
	eq(K.outfitShaderByKey(off, "shader_ember_glow"), nil, "off: no key")
	eq(#K.outfitShaderIds(off, {shader_ember_glow = true}), 0, "off: an owned one is not added")
	eq(#K.outfitShaderRows(off, {}), 0, "off: no Collection rows")
	eq(K.outfitShaderOfUnlock(off, "cosmetic_shader_ember_glow"), nil, "off: not a store unlock")
	eq(K.outfitShaderOfUnlock(cfg, "cosmetic_shader_ember_glow").shaderId, 19, "on: a store unlock")
	-- the client registers every shader name (game_chaosshaders) and has its fragment file
	local client = readFile("../client/overlay/modules/game_chaosshaders/chaosshaders.lua") or ""
	local clientShaders = {}
	for name, frag in client:gmatch('{ "([%w_ ]+)", "/shaders/[%w_]+", "/shaders/([%w_]+)" }') do
		clientShaders[name] = frag
	end
	for _, s in ipairs(os_.list) do
		eq(clientShaders[s.shader] ~= nil, true, s.shader .. " registered by the client")
		eq(readFile("../client/overlay/data/shaders/" .. (clientShaders[s.shader] or "?") .. ".frag") ~= nil, true,
			s.shader .. ": its fragment file")
	end
	-- no shaders.xml id of the exclusives or the store's shader offers
	local taken = {}
	for _, cat in ipairs(shop.categories) do
		for _, o in ipairs(cat.offers or {}) do
			if o.kind == "shader" then taken[o.id] = true end
		end
	end
	for _, line in ipairs({readFile("data/scripts/chaos/exclusives_config.lua") or ""}) do
		for id in line:gmatch('kind = "shader", id = (%d+)') do taken[tonumber(id)] = true end
	end
	eq(#K.validateOutfitShaders(cfg, {clientShaders = clientShaders, takenShaderIds = taken}), 0, "the shipped list is valid")
	-- switched on (a copy): listed, owned ids, rows in the Collection format, only priced ones sold
	local on = {cosmetics = cfg.cosmetics, outfitShaders = {enabled = true, list = {}}}
	for i, s in ipairs(os_.list) do
		local c = {}
		for k, v in pairs(s) do c[k] = v end
		on.outfitShaders.list[i] = c
	end
	on.outfitShaders.list[1].price = 300
	on.outfitShaders.list[2].price = nil -- an unpriced one is listed but not sold
	eq(#K.outfitShaderList(on), 6, "on: listed")
	eq(K.outfitShaderByKey(on, "shader_frost_rime").shaderId, 20, "on: by key")
	local owned = K.outfitShaderIds(on, {shader_frost_rime = true, shader_spectral_ghost = true, kill_windswept = true})
	eq(#owned, 2, "on: the owned ones only") eq(owned[1], 20, "frost id") eq(owned[2], 24, "ghost id")
	local rows = K.outfitShaderRows(on, {shader_frost_rime = true})
	eq(#rows, 6, "on: six Collection rows") eq(rows[2].owned, true, "owned row") eq(rows[1].owned, nil, "missing row")
	eq(rows[2].kind, "shader", "shown like a shader exclusive") eq(rows[2].with, "shader", "on the character's outfit")
	eq(rows[2].shader, "chaos_frost_rime", "the shader's name") eq(rows[1].how, "Store: 300 Chaos Coins", "priced how")
	eq(rows[2].how, "Store: not on sale yet", "unpriced how")
	eq(K.outfitShaderOfUnlock(on, "cosmetic_shader_ember_glow").shaderId, 19, "a priced one is a store unlock")
	eq(K.outfitShaderOfUnlock(on, "cosmetic_shader_frost_rime"), nil, "an unpriced one is not")
	-- the validator
	local function badShaders(change)
		local c = {cosmetics = cfg.cosmetics, outfitShaders = {enabled = false, list = {}}}
		for i, s in ipairs(os_.list) do
			local cc = {}
			for k, v in pairs(s) do cc[k] = v end
			c.outfitShaders.list[i] = cc
		end
		change(c.outfitShaders.list, c)
		return table.concat(K.validateOutfitShaders(c, {clientShaders = clientShaders, takenShaderIds = taken}), "\n")
	end
	eq(badShaders(function(l) l[2].shaderId = 19 end):find("used twice", 1, true) ~= nil, true, "id twice")
	eq(badShaders(function(l) l[1].shaderId = 16 end):find("19..255", 1, true) ~= nil, true, "a base / exclusive id")
	eq(badShaders(function(l) l[1].shader = "chaos_nope" end):find("not registered", 1, true) ~= nil, true, "unknown to the client")
	eq(badShaders(function(l) l[1].key = "kill_windswept" end):find("key used twice", 1, true) ~= nil, true, "a cosmetic's key")
	eq(badShaders(function(l) l[1].price = 0 end):find("price", 1, true) ~= nil, true, "a zero price")
	eq(badShaders(function(l) l[1].damage = 5 end):find("not cosmetic", 1, true) ~= nil, true, "power")
	eq(badShaders(function(l, c) c.outfitShaders.enabled = "yes" end):find("enabled = true / false", 1, true) ~= nil, true,
		"the switch is a boolean")
end

-- ---------------------------------------------------------------- core rules
local owned = {skin_warrior_void = true, kill_ashfall = true, chat_frost = true}
eq(K.owns(owned, K.byKey(cfg, "kill_ashfall")), true, "owned")
eq(K.owns(owned, K.byKey(cfg, "kill_windswept")), false, "not owned")
local c, why = K.choose(cfg, owned, "killfx", 122)
eq(c, nil, "not owned: refused") eq(why:find("Store > Kill Effects", 1, true) ~= nil, true, "where to get it")
eq(K.choose(cfg, owned, "killfx", 124).key, "kill_ashfall", "owned: chosen")
eq(K.choose(cfg, owned, "killfx", 0), false, "0 = the default")
eq(K.choose(cfg, owned, "chatcolor", 124), nil, "an id of another kind")
eq(K.choose(cfg, owned, "stats", 1), nil, "unknown kind")
c, why = K.choose(cfg, owned, "killfx", 126)
eq(why, "Emberfade is not unlocked yet.", "achievement cosmetic text")
-- the achievement syncs
local syncs = K.syncs(cfg, function(id) return id == "level_300" or id == "goblin_10" end, {loot_gilded = true})
eq(#syncs, 1, "one to grant") eq(syncs[1], "chat_veteran", "Veteran's Gold")
-- footprints and outlines from achievements and the track; boss ones only through exclusives.lua
syncs = K.syncs(cfg, function(id) return id == "bounty_week_10" or id == "paragon_282" end, {}, {points = 2000})
local got = {}
for _, k in ipairs(syncs) do got[k] = true end
eq(got.foot_hunter and got.glow_absolute and got.foot_chronicle and got.glow_chronicle, true, "achievement and track looks")
eq(got.foot_rime or got.glow_cinder, nil, "boss looks are never synced")
eq(K.earned(K.byKey(cfg, "glow_corona"), function() return true end, {points = 99999}), false, "a boss look is never earned")
eq(K.how(K.byKey(cfg, "glow_cinder")), "Boss: Ysgrath the Cinderheart", "boss line of the window")
c, why = K.choose(cfg, {}, "outline", 554)
eq(why, "Cinderheart Blaze is not unlocked yet.", "a boss outline not owned")
eq(K.choose(cfg, {glow_cinder = true}, "outline", 554).art, "cinder", "owned: chosen")
eq(K.choose(cfg, {glow_cinder = true}, "footprint", 554), nil, "an outline is no footprint")
local fp = K.offerPreview(K.byKey(cfg, "foot_ember"))
eq(fp.effect, true, "footprints: the SHOW button") eq(fp.color, "#ff8a3a", "and the swatch colour")
eq(K.storageOf(cfg, "footprint"), 7102000, "footprint storage") eq(K.storageOf(cfg, "outline"), 7102001, "outline storage")
eq(K.storageOf(cfg, "footprint"), Chaos.storage.wardrobe, "the wardrobe block of chaos_constants.lua")

-- ---------------------------------------------------------------- the reward track (achievement points, categories)
dofile("data/scripts/chaos/achievements_core.lua")
local AK = ChaosAchievementsCore
local aIndex = AK.build(achievementsData)
local catSet = {}
for _, cat in ipairs(achievementsData.categories) do
	catSet[cat.key] = true
end
local trackProblems = K.validate(cfg, {achievements = achievements, categories = catSet, maxPoints = AK.maxPoints(aIndex)})
eq(#trackProblems, 0, "the reward track validates: " .. table.concat(trackProblems, "; "))
local steps = K.trackSteps(cfg)
local milestones = {100, 250, 500, 750, 1000, 2000, 2500}
eq(#steps, #milestones, "seven point milestones (1750 Arcane Vortex and 3500 Gilded Ascent were removed, O723; 750 Inkstep footprints, 2000 Chronicler's Halo outline)")
for i, p in ipairs(milestones) do
	eq(steps[i].points, p, "milestone " .. i)
	eq(steps[i].cosmetic.source, "achievement", "milestone " .. p .. " is an achievement cosmetic")
end
eq(steps[#steps].points <= AK.maxPoints(aIndex), true, "the last milestone can be reached")
for _, cat in ipairs(achievementsData.categories) do
	local cc = K.categoryCosmetic(cfg, cat.key)
	-- O723: the kill effects of the track were removed, so combat, milestones, monsters, bosses, rifts and secrets give a title only
	local titleOnly = {combat = true, milestones = true, monsters = true, bosses = true, rifts = true, secrets = true}
	eq(cc == nil or cc.source == "achievement", true, "category " .. cat.key .. " gives an achievement cosmetic or none")
	eq(cc == nil, titleOnly[cat.key] == true, "category " .. cat.key .. (titleOnly[cat.key] and " gives a title only" or " gives a cosmetic"))
	eq(aIndex.categoryRewards[cat.key] ~= nil, true, "category " .. cat.key .. " gives a title")
end
-- never sold: no price, no store unlock, in no store category (shop_config.lua and cosmetics_store.lua)
local storeGen = dofile("data/scripts/chaos/cosmetics_store.lua")
local offered = {}
for _, cat in ipairs(shop.categories) do
	for _, o in ipairs(cat.offers or {}) do
		offered[o.unlock or ""] = true
	end
end
for _, k in ipairs(cfg.kinds) do
	for _, o in ipairs(storeGen(k.key).offers) do
		offered[o.unlock] = true
	end
end
local trackCount = 0
for _, tc in ipairs(cfg.cosmetics) do
	if tc.points or tc.category then
		trackCount = trackCount + 1
		eq(tc.source, "achievement", tc.key .. ": source achievement")
		eq(tc.price, nil, tc.key .. ": no price")
		eq(K.ofUnlock(cfg, K.unlockName(tc)), nil, tc.key .. ": no store unlock")
		eq(offered[K.unlockName(tc)], nil, tc.key .. ": not in the store")
	end
end
eq(trackCount, 12, "12 reward track cosmetics (7 milestones, 5 categories; the kill effects of the track were removed, O723)")
-- the last category cosmetic of the list (Sepulchre Labels)
local function starfall(l)
	for _, c in ipairs(l) do
		if c.key == "loot_sepulchre" then
			return c
		end
	end
end
eq(broken(function(l) starfall(l).price = 100 end):find("no price", 1, true) ~= nil, true, "a priced track cosmetic is refused")
eq(broken(function(l) starfall(l).points = 100 end):find("one of achievement, points or category", 1, true) ~= nil, true,
	"one way to earn it")
-- footprints and outlines: art of the client's list, one per cosmetic, pulse for outlines only, boss ones named
local function byKeyIn(l, key)
	for _, c in ipairs(l) do
		if c.key == key then
			return c
		end
	end
end
eq(broken(function(l) byKeyIn(l, "foot_ember").art = "nope" end):find("art nope is not in cfg.prints", 1, true) ~= nil, true,
	"unknown print art")
eq(broken(function(l) byKeyIn(l, "foot_ember").art = "frost" end):find("art frost used by", 1, true) ~= nil, true,
	"one picture per footprint")

-- dissolve kill effects (O563): config rules, rows, offers, payload, throttle, viewers
eq(broken(function(l) byKeyIn(l, "kill_windswept").dissolve = "plasma" end):find("not a mode", 1, true) ~= nil, true,
	"an unknown dissolve mode is refused")
eq(broken(function(l) byKeyIn(l, "kill_windswept").tint = 8 end):find("tint is a whole number", 1, true) ~= nil, true,
	"a tint beyond the palette is refused")
eq(broken(function(l) byKeyIn(l, "kill_windswept").tint = 1.5 end):find("tint is a whole number", 1, true) ~= nil, true,
	"a fractional tint is refused")
eq(broken(function(l) byKeyIn(l, "loot_ember").dissolve = "sand" end):find("only for kill effects", 1, true) ~= nil, true,
	"only a kill effect dissolves")
eq(broken(function(l) (function() local c = byKeyIn(l, "kill_windswept") c.dissolve = nil c.tint = 2 end)() end):find("not a mode", 1, true) ~= nil, true,
	"a tint without a dissolve is refused")
do
	local dissolving = {}
	for _, c in ipairs(cfg.cosmetics) do
		if c.kind == "killfx" and c.dissolve then
			dissolving[#dissolving + 1] = c.key
			eq(K.dissolveKnown(cfg, c.dissolve), true, c.key .. ": a known mode")
			eq(type(c.vfx), "string", c.key .. ": keeps its plain effect for the fallback")
			eq((c.tint or 0) >= 0 and (c.tint or 0) < cfg.dissolve.tints, true, c.key .. ": tint in the palette")
		end
	end
	table.sort(dissolving)
	-- the three replaced ones keep their ids and owners; seven are new; at least four are sold or earned in new ways
	eq(#dissolving, 10, "ten dissolve kill effects")
	eq(K.byKey(cfg, "kill_verdigris").id, 112, "Verdigris Splash keeps its id") eq(K.byKey(cfg, "kill_verdigris").source, "achievement", "and its owner rule")
	eq(K.byKey(cfg, "kill_verdigris").points, 500, "and its points")
	eq(K.byKey(cfg, "kill_pact_ember").id, 130, "Pact Ember keeps its id") eq(K.byKey(cfg, "kill_pact_ember").source, "pact", "and its source")
	eq(K.byKey(cfg, "kill_honorbrand").id, 110, "Honor Brand keeps its id") eq(K.byKey(cfg, "kill_honorbrand").source, "pvp", "and its source")
	local modes = {}
	for _, c in ipairs(cfg.cosmetics) do
		if c.dissolve then modes[c.dissolve] = true end
	end
	for _, m in ipairs(cfg.dissolve.modes) do
		eq(modes[m], true, "mode " .. m .. " is used by a kill effect")
	end
	local d, t = K.dissolveOf(K.byKey(cfg, "kill_gildeddust"))
	eq(d, "gold", "dissolveOf mode") eq(t, 4, "dissolveOf tint")
	eq(K.dissolveOf({kind = "killfx", vfx = "ember_crown"}), nil, "a plain kill effect has none")
	eq(K.dissolveOf(K.byKey(cfg, "skin_mystic_ember")), nil, "a skin has none")
	-- the window rows and the store offer carry it
	local drows = K.rows(cfg, {}, {}, {})
	local byId = {}
	for _, r in ipairs(drows) do byId[r.id] = r end
	eq(byId[122].dissolve, "sand", "row: mode") eq(byId[122].tint, nil, "row: tint 0 is not sent")
	eq(byId[128].dissolve, "gold", "row: mode") eq(byId[128].tint, 4, "row: tint")
	eq(byId[106], nil, "a removed plain kill effect has no row (O723)")
	local look = K.offerLook(cfg, "cosmetic_kill_windswept", function() return {id = 1, dx = 0, dy = 0, ms = 100} end)
	eq(look.kind, "effects", "offer look") eq(look.killfx, true, "on a dying monster") eq(look.dissolve, "sand", "offer: mode")
	local tinted = {}
	for k, v in pairs(cfg) do tinted[k] = v end
	tinted.cosmetics = {}
	for i, c in ipairs(cfg.cosmetics) do
		tinted.cosmetics[i] = c
		if c.key == "kill_windswept" then
			local copy = {}
			for k, v in pairs(c) do copy[k] = v end
			copy.tint = 4
			tinted.cosmetics[i] = copy
		end
	end
	look = K.offerLook(tinted, "cosmetic_kill_windswept", function() return {id = 1, dx = 0, dy = 0, ms = 100} end)
	eq(look.dissolve, "sand", "offer: sand") eq(look.tint, 4, "offer: tint")
	eq(K.offerLook(cfg, "cosmetic_kill_emberfade", function() return {id = 1, dx = 0, dy = 0, ms = 100} end), nil, "an earned effect is no store offer (the plain store ones were removed, O715)")
end
do
	local out = {outfit = {lookType = 15, lookHead = 1, lookBody = 2, lookLegs = 3, lookFeet = 4, lookAddons = 0}}
	local msg = K.dissolvePayload(cfg, 9001, {x = 200, y = 210, z = 7}, "sand", 0, out.outfit, 3, {id = 468, dx = 1, dy = 1})
	eq(msg.action, "kdis", "action") eq(msg.data.i, 9001, "creature id") eq(msg.data.x, 200, "x") eq(msg.data.y, 210, "y") eq(msg.data.z, 7, "z")
	eq(msg.data.m, "sand", "mode") eq(msg.data.t, nil, "tint 0 is left out") eq(msg.data.o.l, 15, "look") eq(msg.data.o.g, 3, "legs")
	eq(msg.data.d, 3, "direction") eq(msg.data.v.id, 468, "plain effect id") eq(msg.data.v.dx, 1, "plain dx")
	msg = K.dissolvePayload(cfg, 1, {x = 1, y = 1, z = 7}, "burn", 7, out.outfit, nil, {id = 9, dx = 0, dy = 0})
	eq(msg.data.t, 7, "tint sent") eq(msg.data.d, 2, "south by default") eq(msg.data.v.dx, nil, "dx 0 is left out")
	eq(K.dissolvePayload(cfg, 1, {x = 1, y = 1, z = 7}, "plasma", 0, out.outfit, 2, nil), nil, "unknown mode: no payload")
	eq(K.dissolvePayload(cfg, 1, {x = 1, y = 1, z = 7}, "sand", 0, {lookType = 0, lookTypeEx = 2400}, 2, nil), nil, "an item look: plain effect")
	eq(K.dissolvePayload(cfg, 1, {x = 1, y = 1, z = 7}, "sand", 0, {lookType = 15, lookTypeEx = 2400}, 2, nil), nil, "a look with an item: plain effect")
	eq(K.dissolvePayload(cfg, 1, nil, "sand", 0, out.outfit, 2, nil), nil, "no place")
	eq(K.dissolvePayload(cfg, 1, {x = 1, y = 1, z = 7}, "sand", 0, out.outfit, 2, nil).data.v, nil, "no plain effect known: none sent")
	-- the rate: perSec per killer and second, then the plain effect; a new second starts again
	local st = {}
	for i = 1, cfg.dissolve.perSec do
		eq(K.dissolveAllowed(cfg, st, 7, 1000), true, "dissolve " .. i .. " of the second")
	end
	eq(K.dissolveAllowed(cfg, st, 7, 1000), false, "over the rate: plain effect")
	eq(K.dissolveAllowed(cfg, st, 8, 1000), true, "another killer has its own count")
	eq(K.dissolveAllowed(cfg, st, 7, 1001), true, "the next second starts again")
	-- the viewers: the killer first, at most maxViewers
	local near = {}
	for i = 1, 30 do near[i] = {id = 100 + i} end
	local picked = K.dissolveViewers(cfg, near, 120)
	eq(#picked, cfg.dissolve.maxViewers, "at most maxViewers") eq(picked[1].id, 120, "the killer first")
	eq(#K.dissolveViewers(cfg, {{id = 5}}, 5), 1, "alone") eq(#K.dissolveViewers(cfg, {}, 5), 0, "nobody")
	eq(#K.dissolveViewers(cfg, {{id = 6}, {id = 7}}, 5), 2, "the killer out of range is not added")
end

eq(broken(function(l) byKeyIn(l, "foot_ember").pulse = true end):find("only for outlines", 1, true) ~= nil, true,
	"a footprint does not pulse")
eq(broken(function(l) byKeyIn(l, "glow_cinder").boss = nil end):find("needs the boss's name", 1, true) ~= nil, true,
	"a boss cosmetic names its boss")
eq(broken(function(l) byKeyIn(l, "glow_cinder").price = 300 end):find("a boss cosmetic has no price", 1, true) ~= nil, true,
	"a boss cosmetic is never sold")
eq(table.concat(K.validate(cfg, {maxPoints = 2400}), "\n"):find("above the 2400", 1, true) ~= nil, true,
	"an unreachable milestone is refused")
eq(table.concat(K.validate(cfg, {categories = {combat = true}}), "\n"):find("category raids does not exist", 1, true) ~= nil,
	true, "an unknown category is refused")
-- thresholds: granted at the milestone, not before
local function track(points, cats, have)
	return K.syncs(cfg, function() return false end, have or {}, {points = points, categories = cats or {}})
end
eq(#track(0), 0, "0 points: nothing") eq(#track(99), 0, "99 points: nothing")
eq(#track(100), 1, "100 points: one") eq(track(100)[1], "chat_ashen", "Ashen Name at 100")
eq(#track(999), 4, "999 points: four") eq(#track(1000), 5, "1000 points: five")
eq(#track(AK.maxPoints(aIndex)), 7, "every milestone at the maximum")
-- idempotent: what the account owns is not granted again; never taken back (fewer points grant nothing, revoke nothing)
local have = {}
for _, key in ipairs(track(1000)) do
	have[key] = true
end
eq(#track(1000, nil, have), 0, "a second sync grants nothing")
eq(#track(2000, nil, have), 1, "the next milestone only") eq(track(2000, nil, have)[1], "glow_chronicle", "Chronicle Glow at 2000")
eq(#track(0, nil, have), 0, "points went down: nothing to grant")
eq(K.owns(have, K.byKey(cfg, "chat_ashen")), true, "and nothing taken back")
-- category completion
eq(#track(0, {raids = true}), 1, "one completed category: one cosmetic")
eq(track(0, {raids = true})[1], "loot_sepulchre", "Raids: Sepulchre Labels")
eq(#track(0, {rifts = true}), 0, "Rifts: a title only (Rift Sigil removed, O723)")
eq(#track(0, catSet), 5, "every category: five (the kill effects of the track were removed, O723)")
eq(K.earned(K.byKey(cfg, "chat_veteran"), function(id) return id == "level_300" end), true, "an achievement cosmetic")
eq(K.earned(K.byKey(cfg, "kill_windswept"), function() return true end, {points = 99999}), false, "a store one is never earned")
eq(#K.syncs(cfg, function(id) return id == "level_300" end, {}), 1, "without track facts: the achievement cosmetics only")
-- the window's view (one message: fits an extended opcode)
local tv = K.trackView(cfg, 640, {chat_ashen = true, loot_chronicle = true, loot_sepulchre = true},
	AK.categoryTrack(aIndex, {raid_first = true}))
eq(tv.ap, 640, "account points") eq(#tv.steps, 7, "seven steps") eq(tv.steps[1].p, 100, "lowest first")
eq(tv.steps[4].k, "footprint", "750: footprints") eq(tv.steps[4].c, "#5cc8c0", "with the swatch colour")
eq(tv.steps[1].o, 1, "owned") eq(tv.steps[3].o, nil, "not owned") eq(tv.steps[1].c, "#cfc4b4", "the colour for the preview")
eq(tv.steps[2].a, "#0b2626f0", "the accent for the preview") eq(tv.steps[3].k, "killfx", "the kind")
eq(#tv.cats, #achievementsData.categories, "a row per category")
local rifts, raids
for _, e in ipairs(tv.cats) do
	if e.key == "rifts" then
		rifts = e
	elseif e.key == "raids" then
		raids = e
	end
end
eq(raids.dn, 1, "one raid achievement done") eq(raids.ti, "Sepulchre Lord", "the title") eq(raids.n, "Sepulchre Labels", "the cosmetic")
eq(raids.x, nil, "not complete") eq(raids.o, 1, "owned anyway (granted before)")
eq(rifts.ti, "Riftwarden", "a category without a cosmetic keeps its title") eq(rifts.n, nil, "and has no cosmetic row (O723)")
local function jsonSize(v)
	if type(v) == "table" then
		local n = 2
		for k, x in pairs(v) do
			n = n + #tostring(k) + 4 + jsonSize(x)
		end
		return n
	end
	return #tostring(v) + 2
end
local fullView = K.trackView(cfg, 99999, {}, AK.categoryTrack(aIndex, {}))
eq(jsonSize({action = "track", data = fullView}) < 7000, true, "the track message fits one opcode (" ..
	jsonSize({action = "track", data = fullView}) .. ")")
-- spell skins: only the listed spells, only the swapped effects
local void = K.byKey(cfg, "skin_warrior_void")
eq(K.swap(void, 223, "vfx", "aura_burst_gold"), "aura_burst_violet", "Iron Bellow burst")
eq(K.swap(void, 223, "fx", "blood_rune"), "arcane_circle", "Iron Bellow rune")
eq(K.swap(void, 223, "fx", "aura_ring"), nil, "an effect the skin leaves alone")
eq(K.swap(void, 220, "vfx", "aura_burst_gold"), nil, "a spell the skin leaves alone")
eq(K.swap(void, 223, "missile", "aura_burst_gold"), nil, "another effect type")
local chosenLines = {warrior = 1}
eq(K.skinForSpell(cfg, 222, function(line) return chosenLines[line] end), void, "Red Frenzy uses the warrior skin")
eq(K.skinForSpell(cfg, 63, function(line) return chosenLines[line] end), nil, "the monk line has none chosen")
chosenLines.warrior = 8 -- a monk skin stored in the warrior slot is ignored
eq(K.skinForSpell(cfg, 222, function(line) return chosenLines[line] end), nil, "a skin of another line is ignored")
eq(K.lineOfVocation(cfg, "Iron Sage"), "monk", "Iron Sage is the monk line")
eq(K.lineOfVocation(cfg, "Lich"), "necromancer", "Lich is the necromancer line (O563)")
eq(K.storageOf(cfg, "spellskin", "necromancer"), 7100949, "necromancer slot storage, the last of the block")
eq(K.storageOf(cfg, "spellskin", "templar"), 7100948, "templar slot storage")
eq(K.storageOf(cfg, "chatcolor"), 7100942, "chat colour storage")
-- previews
local pv = K.previewOf(K.byKey(cfg, "skin_mystic_voidfire"))
eq(#pv, 3, "Voidfire preview: three variants")
eq(K.previewOf(K.byKey(cfg, "kill_frostmelt"))[1].name, "px195_ice", "kill effect preview")
eq(#K.previewOf(K.byKey(cfg, "chat_rose")), 0, "a colour has no effect preview")
-- the window's preview stage (client game_lookpreview): stock and skin effect of every swap, resolved to ids
local fakeIds = {vfx = {aura_burst_gold = {id = 524, dx = 1, dy = 1, ms = 600}, aura_burst_red = {id = 525, dx = 1, dy = 1, ms = 600},
	aura_burst_violet = {id = 526, dx = 1, dy = 1, ms = 600}, px195_ice = {id = 468, dx = 1, dy = 1, ms = 996}},
	fx = {blood_rune = 388, arcane_circle = 406}, missile = {blood_spear = 122, holy_bolt = 121}}
local function fakeLookup(t, name) return fakeIds[t] and fakeIds[t][name] end
local play = K.playOf(K.byKey(cfg, "skin_warrior_void"))
eq(#play, 3, "Voidborn War Cries: three swaps to play")
eq(play[1].type .. ":" .. play[1].from .. ">" .. play[1].to, "fx:blood_rune>arcane_circle", "fx swaps first")
eq(play[2].from, "aura_burst_gold", "then the vfx swaps, sorted")
local pr = K.playRows(K.byKey(cfg, "skin_warrior_void"), fakeLookup)
eq(#pr, 3, "three play rows")
eq(pr[1].a.id, 388, "stock effect id")
eq(pr[1].b.id, 406, "skin effect id")
eq(pr[1].b.n, "fx_arcane_circle", "icon name by type and name")
eq(pr[2].b.dx .. "," .. pr[2].b.dy .. "," .. pr[2].b.ms, "1,1,600", "big effect offset and length")
eq(pr[2].b.m, nil, "an effect is no missile")
local sun = K.playRows(K.byKey(cfg, "skin_ranger_sunfire"), fakeLookup)
eq(sun[1].b.m, 1, "a missile swap is a missile")
eq(sun[1].b.n, "missile_holy_bolt", "missile icon name")
local kill = K.playRows(K.byKey(cfg, "kill_frostmelt"), fakeLookup)
eq(#kill, 1, "a kill effect: one step")
eq(kill[1].a, nil, "a kill effect has no stock effect")
eq(kill[1].b.id, 468, "kill effect id")
eq(#K.playRows(K.byKey(cfg, "chat_rose"), fakeLookup), 0, "a colour plays nothing")
eq(#K.playRows(K.byKey(cfg, "kill_emberfade"), fakeLookup), 0, "an effect the server does not know is left out")
eq(K.offerPreview(K.byKey(cfg, "chat_rose")).color, "#ff8fb0", "colour preview in the store")
eq(K.offerPreview(K.byKey(cfg, "loot_azure")).accent, "#0f2250f0", "accent preview in the store")
eq(K.offerPreview(K.byKey(cfg, "kill_frostmelt")).effect, true, "effect preview button")
-- window rows
local rows = K.rows(cfg, owned, {killfx = 124, lines = {warrior = 1}}, {line = "warrior",
	achievementName = function(id) return achievements[id] end})
eq(#rows, #cfg.cosmetics, "a row per cosmetic")
local byKey = {}
for _, r in ipairs(rows) do
	byKey[r.key] = r
end
eq(byKey.kill_ashfall.selected, true, "chosen kill effect") eq(byKey.skin_warrior_void.selected, true, "chosen skin")
eq(byKey.skin_warrior_void.mine, true, "the character's line") eq(byKey.skin_monk_void.mine, nil, "another line")
eq(byKey.kill_emberfade.how, "Achievement: Keeper of the Ashes", "how to get it")
eq(byKey.kill_windswept.how, "Store: " .. K.byKey(cfg, "kill_windswept").price .. " Chaos Coins", "store price")
eq(byKey.chat_ashen.how, "Achievements: 100 account points", "reward track: points")
eq(byKey.loot_sepulchre.how, "Achievements: complete raids", "reward track: category (no name known)")
for _, r in ipairs(K.rows(cfg, owned, {}, {categoryName = function(key) return key == "raids" and "Raids" or nil end})) do
	if r.key == "loot_sepulchre" then
		eq(r.how, "Achievements: complete Raids", "reward track: the category's name")
	end
end
eq(byKey.chat_frost.color, "#7fc8ff", "colour in the row")
-- SQL
eq(K.sqlInsert(cfg, 7, "kill';drop", "st;ore", 1):find("'killdrop', 'store'", 1, true) ~= nil, true, "keys sanitised")
eq(K.sqlSelect(cfg, "3 or 1"), "SELECT `cosmetic` FROM `chaos_cosmetics` WHERE `account_id` = 0", "account id numeric")
eq(readFile("sql/chaos_cosmetics.sql"):find("CREATE TABLE IF NOT EXISTS `chaos_cosmetics`", 1, true) ~= nil, true, "sql file")

-- ---------------------------------------------------------------- cosmetics.lua on a mocked engine
local inbox, seq = {}, 0
json = {
	encode = function(t)
		seq = seq + 1
		local k = "{J" .. seq .. "}"
		inbox[k] = t
		return k
	end,
	decode = function(s)
		return inbox[s]
	end
}
local effects, distance, sent = {}, {}, {}
Position = function(x, y, z)
	if type(x) == "table" then
		x, y, z = x.x, x.y, x.z
	end
	return {x = x, y = y, z = z,
		sendMagicEffect = function(self, id, only)
			effects[#effects + 1] = {x = self.x, y = self.y, id = id, only = only and only:getName() or nil}
		end,
		sendDistanceEffect = function(self, to, id, only)
			distance[#distance + 1] = {id = id, only = only and only:getName() or nil}
		end}
end
local storages, players = {}, {}
local function newPlayer(id, name, account, vocation)
	local p = {id = id, name = name, account = account, events = {}}
	storages[id] = storages[id] or {}
	function p:getId() return self.id end
	function p:getName() return self.name end
	function p:getAccountId() return self.account end
	function p:getGuid() return self.id end
	function p:isPlayer() return true end
	function p:getStorageValue(k) return storages[self.id][k] or -1 end
	function p:setStorageValue(k, v) storages[self.id][k] = v end
	function p:getVocation() return {getName = function() return vocation end} end
	function p:getPosition() return Position(100, 100, 7) end
	function p:registerEvent(e) self.events[e] = true end
	function p:getGroup() return {getId = function() return 1 end} end
	function p:sendTextMessage(_, text) sent[#sent + 1] = {to = self.name, text = text} end
	function p:sendExtendedOpcode(op, payload)
		sent[#sent + 1] = {to = self.name, op = op, msg = inbox[payload]}
	end
	players[id] = p
	return p
end
Player = function(id)
	if type(id) == "string" then
		for _, p in pairs(players) do
			if p.name == id then
				return p
			end
		end
		return nil
	end
	return players[id]
end
Game = {getPlayers = function()
	local out = {}
	for _, p in pairs(players) do
		out[#out + 1] = p
	end
	table.sort(out, function(a, b) return a.id < b.id end)
	return out
end}
local queries, rows = {}, {} -- rows[account] = {keys}
db = {query = function(q)
	queries[#queries + 1] = q
	local acc, key = q:match("VALUES %((%d+), '([%w_]+)'")
	if acc then
		rows[tonumber(acc)] = rows[tonumber(acc)] or {}
		table.insert(rows[tonumber(acc)], key)
	end
	return true
end, storeQuery = function(q)
	local acc = tonumber(q:match("`account_id` = (%d+)"))
	if acc and rows[acc] and #rows[acc] > 0 then
		return {acc = acc, i = 1}
	end
	return false
end, escapeString = function(s) return "'" .. s .. "'" end}
result = {
	getString = function(r) return rows[r.acc][r.i] end,
	next = function(r) r.i = r.i + 1; return r.i <= #rows[r.acc] end,
	free = function() end
}
local timers = {}
addEvent = function(fn, ms, ...)
	timers[#timers + 1] = {fn = fn, ms = ms, args = {...}}
	return #timers
end
local function runTimers()
	local list = timers
	timers = {}
	for _, t in ipairs(list) do
		t.fn((unpack or table.unpack)(t.args))
	end
end
os.mtime = os.mtime or function() return os.time() * 1000 end
MESSAGE_INFO_DESCR, MESSAGE_EVENT_ADVANCE = 22, 19
local registered = {}
local function event(kind)
	return function(name)
		local e = {name = name}
		function e:register() registered[name] = self end
		function e:type() end
		function e:separator() end
		return e
	end
end
CreatureEvent, GlobalEvent, TalkAction = event("creature"), event("global"), event("talk")
EventCallback = nil -- the onSpawn registration is engine-only
ChaosAchievements = {has = function(player, id) return player.name == "Vet" and id == "level_300" end,
	data = achievementsData}
ChaosRateLimit = nil

dofile("data/scripts/chaos/cosmetics.lua")
local M = ChaosCosmetics
-- O872: the free element death of every monster is off for the paid kill effect blocks; its own block turns it on
eq(type(ChaosCombatFeel), "table", "combat_feel.lua loaded by cosmetics.lua")
ChaosCombatFeel.config.enabled = false
eq(type(M.swapFor), "function", "cosmetics.lua loaded")
eq(registered.ChaosCosmeticsStartup.onStartup(), true, "startup validates") -- prints nothing on the shipped config

local ann = newPlayer(1, "Ann", 10, "Juggernaut")
local bob = newPlayer(2, "Bob", 20, "Monk")
registered.ChaosCosmeticsLogin.onLogin(ann)
registered.ChaosCosmeticsLogin.onLogin(bob)
eq(ann.events.ChaosCosmeticsExtended, true, "opcode event registered")

-- the store unlock (shop_services.lua) and ownership
local u = M.storeUnlock("cosmetic_skin_warrior_void")
eq(u.name, "Voidborn War Cries", "store unlock name")
eq(u.owned(ann), false, "not owned yet")
eq(u.grant(ann), true, "bought")
eq(u.owned(ann), true, "owned now")
eq(M.storeUnlock("cosmetic_kill_emberfade"), nil, "achievement cosmetics are not sold")
eq(M.storeUnlock("transmog_falconer"), nil, "not ours")
local ok, err = u.grant(ann)
eq(ok, false, "a second purchase is refused") eq(err:find("already", 1, true) ~= nil, true, "owned already")
M.owned = {} -- the cache is rebuilt from the table
eq(M.owns(10, "skin_warrior_void"), true, "kept in chaos_cosmetics")

-- choosing through the opcode
local function opcode(p, action, data)
	registered.ChaosCosmeticsExtended.onExtendedOpcode(p, cfg.opcode, json.encode({action = action, data = data}))
end
local function lastTo(name, action)
	for i = #sent, 1, -1 do
		local s = sent[i]
		if s.to == name and s.msg and s.msg.action == action then
			return s.msg.data
		end
	end
end
opcode(ann, "open", {})
local state = lastTo("Ann", "state")
eq(state.open, true, "window opens") eq(state.line, "warrior", "Ann's line")
opcode(ann, "select", {kind = "spellskin", id = 9})
eq(lastTo("Ann", "result").ok, false, "a skin not owned is refused")
opcode(ann, "select", {kind = "spellskin", id = 1})
eq(lastTo("Ann", "result").ok, true, "the owned skin is chosen")
eq(storages[1][7100943], 1, "stored in the warrior slot")
eq(M.swapFor(1, 223, "vfx", "aura_burst_gold"), "aura_burst_violet", "Iron Bellow casts violet")
eq(M.swapFor(1, 225, "fx", "ground_slam"), nil, "Colossus Fall unchanged")
eq(M.swapFor(2, 223, "vfx", "aura_burst_gold"), nil, "Bob has no skin")

-- the cast hook in _common.lua: the variant during a cast, the default outside it and when the pair lacks the variant
NORTH, EAST, SOUTH, WEST, SOUTHWEST, SOUTHEAST, NORTHWEST, NORTHEAST = 0, 1, 2, 3, 4, 5, 6, 7
local castPid, castSpell
-- the pair 27 layer stays off here: it comes first for Iron Bellow and has its own test (pack27_fx_test.lua)
dofile("data/lib/chaos_pack27_fx.lua")
ChaosPack27Fx.PAIR27_FX = false
ChaosSupportsSpell = {cast = function() return castPid, castSpell end}
dofile("data/spells/chaos/_common.lua")
local function lastEffect()
	return effects[#effects].id
end
castPid, castSpell = 1, 223
ChaosSpell.vfx({x = 50, y = 50, z = 7}, "aura_burst_gold")
eq(lastEffect(), ChaosVfx.aura_burst_violet.id, "a cast of Iron Bellow sends the violet burst")
ChaosSpell.fx({x = 50, y = 50, z = 7}, "blood_rune", 1)
eq(lastEffect(), ChaosFx.arcane_circle, "and the arcane rune (Fx is swapped)")
eq(Fx("blood_rune", 1), ChaosFx.arcane_circle, "Fx inside the cast")
castPid, castSpell = 2, 223
ChaosSpell.vfx({x = 50, y = 50, z = 7}, "aura_burst_gold")
eq(lastEffect(), ChaosVfx.aura_burst_gold.id, "another caster: the default")
castPid, castSpell = nil, nil
eq(Fx("blood_rune", 1), ChaosFx.blood_rune, "outside a cast: the default")
castPid, castSpell = 1, 223
local saved = ChaosVfx.aura_burst_violet
ChaosVfx.aura_burst_violet = nil -- a pair without the variant
ChaosSpell.vfx({x = 50, y = 50, z = 7}, "aura_burst_gold")
eq(lastEffect(), ChaosVfx.aura_burst_gold.id, "missing variant: the default effect")
ChaosVfx.aura_burst_violet = saved
castPid, castSpell = nil, nil

-- kill effects: the killing blow only, seen by everybody
local kill = M.storeUnlock("cosmetic_kill_frostmelt")
kill.grant(ann)
opcode(ann, "select", {kind = "killfx", id = 125})
local monster = {getPosition = function() return Position(200, 200, 7) end}
local before = #effects
registered.ChaosCosmeticsDeath.onDeath(monster, nil, ann, bob)
eq(#effects, before + 1, "Ann's killing blow shows the effect")
eq(effects[#effects].id, ChaosVfx.px195_ice.id, "Frostmelt") eq(effects[#effects].only, nil, "everybody sees it")
eq(effects[#effects].x, 200 + ChaosVfx.px195_ice.dx, "at the monster, at the effect's offset")
before = #effects
registered.ChaosCosmeticsDeath.onDeath(monster, nil, bob, ann)
eq(#effects, before, "Ann did most damage, Bob the last hit: nothing")
registered.ChaosCosmeticsDeath.onDeath(monster, nil, {isPlayer = function() return false end}, ann)
eq(#effects, before, "a monster's last hit: nothing")
opcode(ann, "select", {kind = "killfx", id = 0})
registered.ChaosCosmeticsDeath.onDeath(monster, nil, ann, ann)
eq(#effects, before, "back to the default: nothing")

-- dissolve kill effects (O563): the clients near the kill get the monster's look, no server effect plays
do
	M.storeUnlock("cosmetic_kill_windswept").grant(ann)
	opcode(ann, "select", {kind = "killfx", id = 122})
	eq(M.active[ann:getId()].killdis.mode, "sand", "Ann wears Windswept") eq(M.active[ann:getId()].killdis.tint, 0, "its tint")
	eq(M.active[ann:getId()].killfx, "px586_white", "its plain effect stays the fallback")
	local function dying(x, outfit)
		return {getId = function() return 9001 end, getPosition = function() return Position(x, 200, 7) end,
			getOutfit = function() return outfit end, getDirection = function() return 3 end}
	end
	local look = {lookType = 15, lookHead = 1, lookBody = 2, lookLegs = 3, lookFeet = 4, lookAddons = 0}
	local nearby = {bob, ann}
	Game.getSpectators = function() return nearby end
	local realTime = os.time
	os.time = function() return 5000 end
	local b4, s4 = #effects, #sent
	registered.ChaosCosmeticsDeath.onDeath(dying(200, look), nil, ann, ann)
	eq(#effects, b4, "a dissolve plays no server effect")
	eq(#sent, s4 + 2, "two clients are told")
	local toAnn, toBob = lastTo("Ann", "kdis"), lastTo("Bob", "kdis")
	eq(toAnn ~= nil and toBob ~= nil, true, "the killer and the player near it")
	eq(toAnn.m, "sand", "mode") eq(toAnn.o.l, 15, "look") eq(toAnn.x, 200, "place") eq(toAnn.i, 9001, "creature") eq(toAnn.v.id, ChaosVfx.px586_white.id, "plain effect id")
	eq(sent[s4 + 1].to, "Ann", "the killer is told first")
	-- a monster with no creature look: the plain effect
	b4 = #effects
	registered.ChaosCosmeticsDeath.onDeath(dying(200, {lookType = 0, lookTypeEx = 2400}), nil, ann, ann)
	eq(#effects, b4 + 1, "an item look plays the plain effect")
	-- the rate: perSec dissolves a second, the next kill plays the plain effect
	s4, b4 = #sent, #effects
	for i = 1, cfg.dissolve.perSec + 2 do
		registered.ChaosCosmeticsDeath.onDeath(dying(200 + i, look), nil, ann, ann)
	end
	eq(#sent, s4 + (cfg.dissolve.perSec - 1) * 2, "the rest of the second's dissolves go out (one was spent above)")
	eq(#effects, b4 + 3, "the kills over the rate play the plain effect")
	os.time = function() return 5001 end
	s4 = #sent
	registered.ChaosCosmeticsDeath.onDeath(dying(200, look), nil, ann, ann)
	eq(#sent, s4 + 2, "a new second dissolves again")
	-- nobody to tell: the plain effect
	nearby = {}
	b4, s4 = #effects, #sent
	os.time = function() return 5002 end
	registered.ChaosCosmeticsDeath.onDeath(dying(200, look), nil, ann, ann)
	eq(#sent, s4, "nobody told") eq(#effects, b4 + 1, "the plain effect plays")
	os.time = realTime
	Game.getSpectators = nil
	-- no plain kill effect is left (O723): a retired id (Void Ring, 106) is refused and nothing is sent
	opcode(ann, "select", {kind = "killfx", id = 0})
	opcode(ann, "select", {kind = "killfx", id = 106})
	eq(M.active[ann:getId()].killdis, nil, "a retired kill effect is not chosen (O723)")
	s4 = #sent
	registered.ChaosCosmeticsDeath.onDeath(dying(200, look), nil, ann, ann)
	eq(#sent, s4, "a retired kill effect sends no message")
	opcode(ann, "select", {kind = "killfx", id = 0})
end

-- the free element death of every monster (O872): no kill effect worn, the killing element picks the dissolve; the paid
-- dissolve stays the look on top; the overkill burst rides on the same message
do
	ChaosCombatFeel.config.enabled = true
	ChaosCombatFeel.state = ChaosCombatFeelCore.newState()
	local function dying(id, x, health, maxHealth)
		return {getId = function() return id end, getPosition = function() return Position(x, 200, 7) end,
			getOutfit = function() return {lookType = 21, lookHead = 0, lookBody = 0, lookLegs = 0, lookFeet = 0, lookAddons = 0} end,
			getDirection = function() return 2 end, isMonster = function() return true end,
			getHealth = function() return health end, getMaxHealth = function() return maxHealth end}
	end
	Game.getSpectators = function() return {ann, bob} end
	local realTime = os.time
	os.time = function() return 7000 end
	opcode(ann, "select", {kind = "killfx", id = 0})
	-- a fire hit that leaves the monster with less health than it takes: burns, no overkill
	local m1 = dying(9101, 300, 80, 1000)
	eq(ChaosCombatFeel.noteHit(m1, ann, -120, COMBAT_FIREDAMAGE or 8, 0, COMBAT_NONE or 0), true, "Ann's fire hit is noted")
	local s4, b4 = #sent, #effects
	registered.ChaosCosmeticsDeath.onDeath(m1, nil, ann, ann)
	eq(#sent, s4 + 2, "the free death goes to the killer and the player near")
	eq(#effects, b4, "no server effect")
	local d = lastTo("Ann", "kdis")
	eq(d.m, "burn", "fire burns") eq(d.e, "fire", "the element") eq(d.f, 1, "free") eq(d.w, ann:getId(), "the killer")
	eq(d.k, nil, "no overkill") eq(d.v, nil, "no plain effect") eq(d.p, nil, "no ground overlay") eq(d.s, 0.75, "shorter")
	-- an ice blow far past the health left: shatters with the overkill burst
	os.time = function() return 7001 end
	local m2 = dying(9102, 301, 100, 400)
	ChaosCombatFeel.noteHit(m2, ann, 0, COMBAT_PHYSICALDAMAGE or 1, -500, COMBAT_ICEDAMAGE or 512)
	registered.ChaosCosmeticsDeath.onDeath(m2, nil, ann, ann)
	d = lastTo("Bob", "kdis")
	eq(d.m, "frost", "ice shatters") eq(d.k, 1, "overkill") eq(d.b.id, ChaosVfx.frost_nova.id, "the ice burst")
	-- another player's last hit: Bob is the killer, Ann's note does not count; the fallback mode
	os.time = function() return 7002 end
	local m3 = dying(9103, 302, 100, 400)
	ChaosCombatFeel.noteHit(m3, ann, -500, COMBAT_FIREDAMAGE or 8, 0, 0)
	registered.ChaosCosmeticsDeath.onDeath(m3, nil, bob, bob)
	d = lastTo("Bob", "kdis")
	eq(d.m, ChaosCombatFeel.config.fallback, "unknown element: the fallback") eq(d.e, nil, "no element") eq(d.w, bob:getId(), "Bob")
	-- a paid dissolve: the paid mode and its plain effect, the element and the burst on top, not free
	os.time = function() return 7003 end
	opcode(ann, "select", {kind = "killfx", id = 122})
	local m4 = dying(9104, 303, 10, 400)
	ChaosCombatFeel.noteHit(m4, ann, -400, COMBAT_DEATHDAMAGE or 2048, 0, 0)
	s4 = #sent
	registered.ChaosCosmeticsDeath.onDeath(m4, nil, ann, ann)
	eq(#sent, s4 + 2, "one message per viewer, no second free death")
	d = lastTo("Ann", "kdis")
	eq(d.m, "sand", "the paid look") eq(d.f, nil, "not free") eq(d.e, "death", "the element") eq(d.k, 1, "overkill")
	eq(d.v.id, ChaosVfx.px586_white.id, "the paid plain effect stays")
	opcode(ann, "select", {kind = "killfx", id = 0})
	-- switched off: nothing
	ChaosCombatFeel.config.enabled = false
	os.time = function() return 7004 end
	s4 = #sent
	registered.ChaosCosmeticsDeath.onDeath(dying(9105, 304, 10, 100), nil, ann, ann)
	eq(#sent, s4, "off: no free death")
	os.time = realTime
	Game.getSpectators = nil
end

-- chat name colours: for every online character, sent at login and on a change
M.storeUnlock("cosmetic_chat_frost").grant(bob)
opcode(bob, "select", {kind = "chatcolor", id = 302})
eq(M.colors.Bob, "#7fc8ff", "Bob's name colour")
eq(lastTo("Ann", "colors").names.Bob, "#7fc8ff", "Ann's client learns it")
local carl = newPlayer(3, "Carl", 30, "Ranger")
registered.ChaosCosmeticsLogin.onLogin(carl)
local full = lastTo("Carl", "colors")
eq(full.full, true, "full list at login") eq(full.names.Bob, "#7fc8ff", "with Bob's colour")
opcode(bob, "select", {kind = "chatcolor", id = 0})
eq(lastTo("Carl", "colors").names.Bob, false, "switched off: removed everywhere")
registered.ChaosCosmeticsLogout.onLogout(carl)
eq(M.active[3], nil, "logout clears the cache")

-- footprints and outlines: who wears what goes to every client (each client draws them), a change to everyone
M.storeUnlock("cosmetic_foot_ember").grant(bob)
M.storeUnlock("cosmetic_glow_radiant").grant(bob)
opcode(bob, "select", {kind = "footprint", id = 401})
eq(storages[2][7102000], 401, "footprint stored in the wardrobe block")
eq(lastTo("Ann", "looks").names.Bob.f, "ember", "Ann's client learns Bob's footprints")
opcode(bob, "select", {kind = "outline", id = 508})
local lk = lastTo("Ann", "looks").names.Bob
eq(lk.f, "ember", "footprints kept") eq(lk.o, "radiant", "and the outline") eq(lk.p, 1, "a pulsing one")
opcode(bob, "select", {kind = "outline", id = 503})
eq(lastTo("Bob", "result").ok, false, "an outline not owned is refused")
eq(lastTo("Ann", "looks").names.Bob.o, "radiant", "still the owned outline")
local carl2 = newPlayer(5, "Cid", 30, "Ranger")
registered.ChaosCosmeticsLogin.onLogin(carl2)
local fullLooks = lastTo("Cid", "looks")
eq(fullLooks.full, true, "full looks at login") eq(fullLooks.names.Bob.o, "radiant", "with Bob's outline")
-- the client's hello once it is in the game: the full lists again (a login send can arrive too early, a reconnect
-- into a character still online runs no login event)
opcode(carl2, "hello", {})
local again = lastTo("Cid", "looks")
eq(again.full, true, "hello: full looks again") eq(again.names.Bob.o, "radiant", "hello: with Bob's outline")
eq(lastTo("Cid", "colors").full, true, "hello: full colours again")
-- a reconnect: the old session of Bob logs out after the new one logged in; Bob's look stays known
local bob2 = newPlayer(6, "Bob", 20, "Warrior")
storages[6] = storages[2]
registered.ChaosCosmeticsLogin.onLogin(bob2)
registered.ChaosCosmeticsLogout.onLogout(bob)
eq(M.looks.Bob ~= nil and M.looks.Bob.o, "radiant", "the old session's logout keeps the new session's look")
players[6] = nil
opcode(bob, "select", {kind = "footprint", id = 0})
opcode(bob, "select", {kind = "outline", id = 0})
eq(lastTo("Cid", "looks").names.Bob, false, "both off: removed everywhere")
registered.ChaosCosmeticsLogout.onLogout(carl2)
-- the store's SHOW button: the buyer's own client draws it (no effect sent to anybody)
local beforeFx = #effects
M.storePreview(carl2, "cosmetic_glow_abyssal")
local try = lastTo("Cid", "tryfx")
eq(try ~= nil and try.kind, "outline", "a preview to the asking client") eq(try.art, "abyssal", "its art")
eq(try.pulse, 1, "pulsing") eq(#effects, beforeFx, "no magic effect")
eq(M.offerPreview("cosmetic_foot_petal").effect, true, "footprint offers have the SHOW button")
-- the state carries the Collection rows when exclusives.lua is loaded
ChaosExclusives = {rows = function(p) return {{key = "x", kind = "mount", name = "X", owned = true}} end}
opcode(ann, "open", {})
eq(lastTo("Ann", "state").collection[1].key, "x", "collection rows in the state")
ChaosExclusives = nil
opcode(ann, "open", {})
local col = lastTo("Ann", "state").collection
eq(col and #col, 6, "no exclusives: the collection holds the six Chaos outfit shaders (on sale)")
eq(col and col[1].kind, "shader", "shader rows")

-- the label accent: only the character's own client
M.storeUnlock("cosmetic_loot_azure").grant(bob)
opcode(bob, "select", {kind = "lootbeam", id = 203})
eq(lastTo("Bob", "style").accent, "#0f2250f0", "Bob's accent")
eq(lastTo("Bob", "colors") ~= nil, true, "Bob got colour updates")

-- achievement cosmetics are granted at login
local vet = newPlayer(4, "Vet", 40, "Templar")
registered.ChaosCosmeticsLogin.onLogin(vet)
eq(M.owns(40, "chat_veteran"), true, "Veteran's Gold granted from the achievement")
eq(M.owns(40, "kill_emberfade"), false, "not the other ones")

-- the reward track at login and when the account's achievements change (achievements.lua calls ChaosCosmetics.sync)
local accounts = {[50] = {ids = {}, points = 120}}
ChaosAchievements.index = aIndex
ChaosAchievements.accountOf = function(who)
	local id = type(who) == "number" and who or who:getAccountId()
	return accounts[id] or {ids = {}, points = 0}
end
local hero = newPlayer(5, "Hero", 50, "Mystic")
registered.ChaosCosmeticsLogin.onLogin(hero)
eq(M.owns(50, "chat_ashen"), true, "120 points: Ashen Name at login")
eq(M.owns(50, "loot_chronicle"), false, "not the 250 one")
local toldHero = false
for _, m in ipairs(sent) do
	if m.to == "Hero" and m.text and m.text:find("Cosmetic unlocked: Ashen Name", 1, true) then
		toldHero = true
	end
end
eq(toldHero, true, "told in chat")
accounts[50].points = 260
local riftIds = {}
for _, def in ipairs(aIndex.list) do
	if def.cat == "raids" then
		riftIds[def.id] = true
	end
end
accounts[50].ids = riftIds
local granted = M.sync(hero)
eq(#granted, 2, "points and a category changed: two") eq(M.owns(50, "loot_chronicle"), true, "Chronicle Labels at 250")
eq(M.owns(50, "loot_sepulchre"), true, "every raid achievement: Sepulchre Labels")
local inserts = #queries
eq(#M.sync(hero), 0, "a second sync grants nothing") eq(#queries, inserts, "and writes nothing")
accounts[50].points, accounts[50].ids = 0, {} -- a staff reset of the achievements
eq(#M.sync(hero), 0, "fewer points: nothing") eq(M.owns(50, "loot_chronicle"), true, "never taken back")
M.owned = {}
eq(M.owns(50, "loot_sepulchre"), true, "kept in chaos_cosmetics")
opcode(hero, "select", {kind = "lootbeam", id = 210})
eq(lastTo("Hero", "result").ok, true, "a track label accent can be chosen")
eq(M.storeUnlock("cosmetic_loot_sepulchre"), nil, "a track cosmetic is no store unlock")

-- previews: to the asking player only, one after the other, rate limited
effects = {}
eq(M.storePreview(ann, "cosmetic_skin_mystic_voidfire"), true, "store preview")
eq(M.storePreview(ann, "cosmetic_skin_mystic_voidfire"), false, "again at once: refused")
runTimers()
eq(#effects, 3, "Voidfire: its three variants")
for _, e in ipairs(effects) do
	eq(e.only, "Ann", "only Ann sees the preview")
end
eq(M.storePreview(bob, "cosmetic_chat_frost"), false, "a colour has no effect preview")
eq(M.offerPreview("cosmetic_chat_frost").color, "#7fc8ff", "the store shows the colour")
eq(M.offerPreview("transmog_falconer"), nil, "nothing for other unlocks")

-- staff
local gm = newPlayer(9, "Gm", 90, "Warrior")
gm.getGroup = function() return {getId = function() return 6 end, getAccess = function() return true end} end
-- a gamemaster (group 4) may not grant (docs/GM_HANDBOOK.md: staff never give value); sync and revoke stay at group 4
local gm4 = newPlayer(19, "Gmfour", 91, "Warrior")
gm4.getGroup = function() return {getId = function() return 4 end, getAccess = function() return true end} end
gm4.sendCancelMessage = function(self, text) self.cancel = text end
db.storeQuery = (function(old)
	return function(q)
		if q:find("FROM `players`", 1, true) then
			return {player = q:match("'([^']+)'")}
		end
		return old(q)
	end
end)(db.storeQuery)
result.getNumber = function(r) return Player(r.player) and Player(r.player).account or nil end
registered["/cosmetic"].onSay(gm4, "/cosmetic", "Carl, kill_windswept")
eq(M.owns(30, "kill_windswept"), false, "a gamemaster cannot grant")
eq(gm4.cancel ~= nil, true, "and is told why")
registered["/cosmetic"].onSay(gm, "/cosmetic", "Carl, kill_windswept")
eq(M.owns(30, "kill_windswept"), true, "/cosmetic grants")
registered["/cosmetic"].onSay(gm4, "/cosmetic", "Carl, kill_windswept, revoke")
eq(M.owns(30, "kill_windswept"), false, "/cosmetic revokes (a gamemaster may)")
-- /cosmetic <character>, sync: the account's achievement cosmetics and reward track (idempotent)
accounts[30] = {ids = {}, points = 600}
registered["/cosmetic"].onSay(gm, "/cosmetic", "Carl, sync")
eq(M.owns(30, "kill_verdigris"), true, "/cosmetic sync grants the 500 milestone")
eq(sent[#sent].text:find("Synced the account of Carl", 1, true) ~= nil, true, "the staff member is told")
registered["/cosmetic"].onSay(gm, "/cosmetic", "Carl, sync")
eq(sent[#sent].text:find("every cosmetic it earned", 1, true) ~= nil, true, "a second sync changes nothing")

-- the Chaos outfit shaders on the engine: off (as shipped) nothing; switched on, a priced one is sold, added to the
-- buyer and to the account's other characters at login, and listed in the Collection tab
do
	local shaders = {}
	local dee = newPlayer(40, "Dee", 50, "Monk")
	function dee:addShader(id) shaders[#shaders + 1] = id end
	local live = ChaosCosmeticsConfig.outfitShaders
	local shipped = {enabled = live.enabled, prices = {}}
	for i, s in ipairs(live.list) do
		shipped.prices[i] = s.price
	end
	live.enabled = false -- switched off: nothing
	eq(M.storeUnlock("cosmetic_shader_ember_glow"), nil, "off: not sold")
	eq(M.grant(50, "shader_ember_glow"), false, "off: not granted")
	registered.ChaosCosmeticsLogin.onLogin(dee)
	eq(#shaders, 0, "off: nothing added at login")
	live.enabled = true
	live.list[1].price = 300
	live.list[2].price = nil
	local u2 = M.storeUnlock("cosmetic_shader_ember_glow")
	eq(u2 ~= nil and u2.name, "Ember Glow", "on and priced: a store unlock")
	eq(M.storeUnlock("cosmetic_shader_frost_rime"), nil, "on but unpriced: not sold")
	eq(u2.grant(dee), true, "bought")
	eq(shaders[#shaders], 19, "added to the buyer")
	eq(u2.owned(dee), true, "owned by the account")
	local state
	for i = #sent, 1, -1 do
		if sent[i].to == "Dee" and sent[i].msg and sent[i].msg.action == "state" then state = sent[i].msg.data break end
	end
	local found
	for _, r in ipairs(state and state.collection or {}) do
		if r.key == "shader_ember_glow" then found = r end
	end
	eq(found ~= nil and found.owned, true, "in the Collection tab, owned")
	eq(found and found.icon, nil, "the icon became a client item id")
	local dee2 = newPlayer(41, "Dee Two", 50, "Monk")
	local shaders2 = {}
	function dee2:addShader(id) shaders2[#shaders2 + 1] = id end
	registered.ChaosCosmeticsLogin.onLogin(dee2)
	eq(shaders2[1], 19, "the account's other character gets it at login")
	live.enabled = shipped.enabled
	for i, s in ipairs(live.list) do
		s.price = shipped.prices[i]
	end
end

-- ---------------------------------------------------------------- combat cosmetics others see (O318)
do
	dofile("data/lib/chaos_rarity.lua")
	SKILL_LEVEL, TALKTYPE_MONSTER_SAY = 8, 34
	-- the pure rules: throttle, rare check
	local last = {}
	eq(K.allowFx(last, "a", 1000, 500), true, "first play") eq(K.allowFx(last, "a", 1200, 500), false, "too soon")
	eq(K.allowFx(last, "a", 1500, 500), true, "after the wait") eq(K.allowFx(last, "b", 1500, 500), true, "another key")
	eq(K.allowFx(last, "a", 100, 500), true, "a clock that went back plays")
	eq(K.hasRare({0, 4, 5}, 5, ChaosRarity.rank), true, "Legendary found") eq(K.hasRare({0, 4}, 5, ChaosRarity.rank), false, "Rare is not")
	eq(K.hasRare({}, 5, ChaosRarity.rank), false, "nothing dropped") eq(K.hasRare({0}, 0, ChaosRarity.rank), false, "none is no rarity")
	-- the shipped combat cosmetics: visual only, 150-250, a real effect, one price band, store offers, rewards
	local kinds = {levelfx = 0, rarefx = 0}
	for _, c in ipairs(cfg.cosmetics) do
		if kinds[c.kind] then
			kinds[c.kind] = kinds[c.kind] + 1
			eq(c.source == "store" or c.source == "achievement" or c.source == "daily", true, c.key .. " is sold or a milestone or login streak reward (O378, O409)") eq(ChaosVfx[c.vfx] ~= nil, true, c.key .. " plays a known effect")
			eq(c.say, nil, c.key .. " says nothing (the emotes are gone, O564)")
		end
	end
	eq(kinds.levelfx >= 3 and kinds.rarefx >= 3, true, "three or more of each kind")
	eq(cfg.storage.levelfx >= 7102000 and cfg.storage.rarefx <= 7102009, true, "storages in the wardrobe block")
	eq(cfg.storage.levelfx ~= cfg.storage.rarefx and cfg.storage.emote == nil, true, "storages differ, the emote one is retired")
	eq(broken(function(l) for _, c in ipairs(l) do if c.key == "lvl_dawn" then c.say = "Hi" end end end)
		:find("say was only", 1, true) ~= nil, true, "a line on an effect is refused")
	eq(broken(function(l) for _, c in ipairs(l) do if c.key == "lvl_dawn" then c.vfx = "no_such" end end end)
		:find("not an effect", 1, true) ~= nil, true, "an unknown effect is refused")
	eq(broken(function(l) for _, c in ipairs(l) do if c.key == "foot_collector" then c.price = 100 end end end)
		:find("no price", 1, true) ~= nil, true, "a collection reward is never sold")

	local eve, fay = newPlayer(70, "Eve", 70, "Monk"), newPlayer(71, "Fay", 71, "Ranger")
	local said = {}
	local party
	for _, p in ipairs({eve, fay}) do
		function p:say(text, _, _, target) said[#said + 1] = {who = self.name, text = text, to = target and target.name} end
		function p:getParty() return party end
	end
	party = {getMembers = function() return {eve, fay} end, getLeader = function() return eve end}
	registered.ChaosCosmeticsLogin.onLogin(eve)
	registered.ChaosCosmeticsLogin.onLogin(fay)
	for _, key in ipairs({"lvl_dawn", "rare_gilded"}) do
		eq(M.storeUnlock("cosmetic_" .. key).grant(eve), true, key .. " bought")
	end
	eq(M.storeUnlock("cosmetic_emote_salute"), nil, "the emotes are not on sale any more")
	opcode(eve, "select", {kind = "levelfx", id = 601}) eq(lastTo("Eve", "result").ok, true, "level-up effect chosen")
	opcode(eve, "select", {kind = "rarefx", id = 701})
	opcode(eve, "select", {kind = "emote", id = 801}) eq(lastTo("Eve", "result").ok, false, "an emote cannot be chosen")
	eq(storages[70][cfg.storage.levelfx], 601, "stored")
	opcode(eve, "select", {kind = "levelfx", id = 602}) eq(lastTo("Eve", "result").ok, false, "one not owned is refused")
	eq(lastTo("Eve", "state").rows[1].id ~= nil, true, "rows still sent")

	-- level up: everybody near sees it, once per levelMs, only for a gained character level
	local before = #effects
	registered.ChaosCosmeticsAdvance.onAdvance(eve, 0, 20, 21)
	eq(#effects, before, "a skill is no level")
	registered.ChaosCosmeticsAdvance.onAdvance(eve, SKILL_LEVEL, 21, 20)
	eq(#effects, before, "a lost level plays nothing")
	registered.ChaosCosmeticsAdvance.onAdvance(fay, SKILL_LEVEL, 20, 21)
	eq(#effects, before, "no level-up effect chosen: nothing")
	registered.ChaosCosmeticsAdvance.onAdvance(eve, SKILL_LEVEL, 20, 21)
	eq(#effects, before + 1, "the level-up effect") eq(effects[#effects].id, ChaosVfx.holy_smite.id, "Dawn Ascent")
	eq(effects[#effects].only, nil, "seen by players nearby")
	registered.ChaosCosmeticsAdvance.onAdvance(eve, SKILL_LEVEL, 21, 22)
	eq(#effects, before + 1, "throttled")

	-- rare loot: Legendary or better, on the corpse, once per rareMs; a Rare plays nothing
	local function corpseOf(rarities, nested)
		local function item(r, children)
			return {getCustomAttribute = function() return r end, isContainer = function() return children ~= nil end,
				getItems = function() return children or {} end}
		end
		local list = {}
		for _, r in ipairs(rarities) do
			list[#list + 1] = nested and item(0, {item(r)}) or item(r)
		end
		return {getItems = function() return list end, getPosition = function() return Position(300, 310, 7) end}
	end
	before = #effects
	eq(M.rareDrop(eve, corpseOf({0, 4})), false, "a Rare drop plays nothing") eq(#effects, before, "no effect")
	eq(M.rareDrop(fay, corpseOf({5})), false, "no rare-loot effect chosen") eq(#effects, before, "none")
	eq(M.rareDrop(eve, corpseOf({1, 5}, true)), true, "a Legendary in a bag plays") eq(#effects, before + 1, "one effect")
	eq(effects[#effects].id, ChaosVfx.aura_burst_gold.id, "Gilded Glint") eq(effects[#effects].x, 300 + ChaosVfx.aura_burst_gold.dx, "at the corpse")
	eq(M.rareDrop(eve, corpseOf({10})), false, "throttled") eq(#effects, before + 1, "still one")

	registered.ChaosCosmeticsLogout.onLogout(eve)
	registered.ChaosCosmeticsLogout.onLogout(fay)
	eq(M.active[70], nil, "logout clears the cache")
end

-- the client side files exist
for _, f in ipairs({"game_cosmetics/game_cosmetics.otmod", "game_cosmetics/cosmetics.lua", "game_cosmetics/cosmeticslogic.lua"}) do
	eq(readFile("../client/overlay/modules/" .. f) ~= nil, true, "client " .. f)
end

-- O597: the five dissolves of client pair 73 exist only while the pair gate is on; their message names the ground overlay
do
	eq(K.byKey(cfg, "kill_meltdown"), nil, "pair below 73: no Meltdown")
	eq(#cfg.dissolve.modes, 7, "pair below 73: seven modes")
	local ids = dofile("data/lib/chaos_status_vfx_ids.lua")
	eq(ids.on, false, "the gate is off without a config.lua record")
	ids.on = true
	local cfg73 = dofile("data/scripts/chaos/cosmetics_config.lua")
	ids.on = false
	eq(#cfg73.cosmetics, #cfg.cosmetics + 5, "pair 73: five more cosmetics")
	eq(#cfg73.dissolve.modes, 12, "pair 73: twelve modes")
	local used = {}
	for _, c in ipairs(cfg73.cosmetics) do
		if c.dissolve then used[c.dissolve] = true end
	end
	local seenId = {}
	for _, c in ipairs(cfg73.cosmetics) do
		eq(seenId[c.id], nil, "cosmetic id used once: " .. c.id)
		seenId[c.id] = true
	end
	for _, key in ipairs({"kill_meltdown", "kill_swallowed", "kill_barebones", "kill_boiloff", "kill_stonebreak"}) do
		local c = K.byKey(cfg73, key)
		eq(c ~= nil and c.kind, "killfx", key .. " is a kill effect")
		eq(c.source, "store", key .. " is sold") eq(c.price, 200, key .. " costs what the other dissolves cost") eq(c.pair, 73, key .. " needs pair 73")
		eq(K.dissolveKnown(cfg73, c.dissolve), true, key .. ": its mode is known")
		eq(ids.kill[c.dissolve] ~= nil, true, key .. ": its mode has a ground overlay")
		eq(K.dissolveKnown(cfg, c.dissolve), false, key .. ": unknown below pair 73")
	end
	for _, m in ipairs(cfg73.dissolve.modes) do
		eq(used[m], true, "pair 73: mode " .. m .. " is used by a kill effect")
	end
	local outfit = {lookType = 15, lookHead = 1, lookBody = 2, lookLegs = 3, lookFeet = 4, lookAddons = 0}
	local msg = K.dissolvePayload(cfg73, 1, {x = 1, y = 1, z = 7}, "melt", 0, outfit, 2, nil, ids.kill.melt)
	eq(msg.data.p.id, ids.kill.melt.id, "the overlay id") eq(msg.data.p.dx, 1, "its shift") eq(msg.data.p.dy, nil, "dy 0 is left out")
	eq(K.dissolvePayload(cfg73, 1, {x = 1, y = 1, z = 7}, "sand", 0, outfit, 2, nil, nil).data.p, nil, "no overlay: none sent")
end

-- O649: the twenty effect footprints of client pair 75 exist only while the pair gate is on; the clients get the effect with the look
do
	eq(K.byKey(cfg, "foot_heart"), nil, "pair below 75: no effect footprint")
	local ids = dofile("data/lib/chaos_footprint_fx_ids.lua")
	eq(ids.on, false, "the gate is off without a config.lua record")
	ids.on = true
	ids.merge()
	local cfg75 = dofile("data/scripts/chaos/cosmetics_config.lua")
	eq(#cfg75.cosmetics, #cfg.cosmetics + 20, "pair 75: twenty more cosmetics")
	eq(#cfg75.dissolve.modes, #cfg.dissolve.modes, "the dissolve modes of pair 73 stay shut: the other gate is off")
	local names, count, seenId = {}, 0, {}
	for name in pairs(ids.effects) do names[name] = true count = count + 1 end
	eq(count, 20, "the ids file holds twenty effects") eq(ids.FIRST, 5334, "from 5334") eq(ids.PAIR, 75, "of pair 75")
	local used = {}
	for _, c in ipairs(cfg75.cosmetics) do
		eq(seenId[c.id], nil, "cosmetic id used once: " .. c.id)
		seenId[c.id] = true
		if c.kind == "footprint" and c.fx then
			used[c.fx] = c.key
			eq(c.kind, "footprint", c.key .. " is a footprint") eq(c.source, "store", c.key .. " is sold")
			eq(c.price >= 80 and c.price <= 800, true, c.key .. ": a price in the store band") eq(c.pair, 75, c.key .. " needs pair 75")
			eq(c.art, nil, c.key .. " has no picture") eq(ids.effects[c.fx] ~= nil, true, c.key .. ": its effect is in the ids file")
			eq(ChaosVfx[c.fx].id, ids.effects[c.fx].id, c.key .. ": the effect is in ChaosVfx")
			eq(c.id >= 410 and c.id <= 429, true, c.key .. " in the store block 410..429")
		end
	end
	for name in pairs(names) do eq(used[name] ~= nil, true, "effect " .. name .. " is worn by a footprint") end
	-- the config validates (every effect is in the catalogue the startup reads, one cosmetic each) and the store sells each at its price
	local cat75 = {fx = catalog.fx, missile = catalog.missile, vmissile = catalog.vmissile, vfx = {}}
	for k in pairs(catalog.vfx) do cat75.vfx[k] = true end
	for name in pairs(names) do cat75.vfx[name] = true end
	local shop75 = dofile("data/scripts/chaos/shop_config.lua")
	local p75, w75 = K.validate(cfg75, {catalog = cat75, achievements = achievements, shop = shop75, spellVocations = spellVocations})
	eq(table.concat(p75, "\n"), "", "the config of pair 75 has no problem")
	eq(#w75, 0, "and no warning: every effect footprint has its offer")
	local offers = 0
	for _, cat in ipairs(shop75.categories) do
		for _, o in ipairs(cat.offers or {}) do
			if o.unlock and o.unlock:match("^cosmetic_foot_") and K.byKey(cfg75, o.unlock:sub(10)) and K.byKey(cfg75, o.unlock:sub(10)).kind == "footprint" and K.byKey(cfg75, o.unlock:sub(10)).fx then
				offers = offers + 1
				eq(o.cost, 200, o.unlock .. " at 200")
			end
		end
	end
	eq(offers, 20, "twenty store offers in the Footprints category")
	local bad = {}
	for k, v in pairs(cfg75) do bad[k] = v end
	bad.cosmetics = {}
	for i, c in ipairs(cfg75.cosmetics) do
		bad.cosmetics[i] = c
		if c.key == "foot_heart" then
			local d = {}
			for k, v in pairs(c) do d[k] = v end
			bad.cosmetics[i] = d
		end
	end
	local function problemsOf(fn)
		local l = {}
		for i, c in ipairs(bad.cosmetics) do
			l[i] = {}
			for k, v in pairs(c) do l[i][k] = v end
		end
		for _, c in ipairs(l) do if c.key == "foot_heart" then fn(c) end end
		local copy = {}
		for k, v in pairs(cfg75) do copy[k] = v end
		copy.cosmetics = l
		return table.concat(K.validate(copy, {catalog = cat75}), "\n")
	end
	eq(problemsOf(function(c) c.art = "ember" end):find("an effect footprint has no art", 1, true) ~= nil, true, "no art with fx")
	eq(problemsOf(function(c) c.pair = nil end):find("needs `pair`", 1, true) ~= nil, true, "an effect footprint needs its pair")
	eq(problemsOf(function(c) c.fx = "fp_nope" end):find("is not an effect of the client pair", 1, true) ~= nil, true, "an unknown effect")
	eq(problemsOf(function(c) c.fx = "fp_ghost" end):find("used by", 1, true) ~= nil, true, "one cosmetic per effect")
	eq(problemsOf(function(c) c.fx = "no way" end):find("fx is a name of letters", 1, true) ~= nil, true, "a bad name")
	-- the helpers
	local heart = K.byKey(cfg75, "foot_heart")
	local look = function(t, name) return t == "vfx" and ChaosVfx[name] or nil end
	local e = K.footEffect(heart, look)
	eq(e[1], 5334, "the effect id") eq(e[2], 0, "dx") eq(e[3], 0, "dy") eq(e[4], 800, "the whole play in ms")
	eq(K.footEffect(K.byKey(cfg75, "foot_ember"), look), nil, "a picture footprint has none")
	eq(K.footEffect(heart, function() return nil end), nil, "an effect the server does not know")
	eq(K.playOf(heart)[1].type .. ":" .. K.playOf(heart)[1].to, "vfx:fp_heart", "the window plays the effect")
	eq(#K.playOf(K.byKey(cfg75, "foot_ember")), 0, "a picture footprint plays nothing")
	local ol = K.offerLook(cfg75, "cosmetic_foot_heart", look)
	eq(ol.kind, "effects", "the store shows the effect") eq(ol.footfx, true, "on the figure's tile") eq(ol.play[1].b.id, 5334, "its id")
	eq(K.offerLook(cfg75, "cosmetic_foot_ember", look).kind, "footprint", "a picture footprint stays a footprint")
	eq(K.offerLook(cfg75, "cosmetic_foot_heart", function() return nil end), nil, "no effect: no look")
	local rows75 = K.rows(cfg75, {}, {}, {})
	local hr
	for _, r in ipairs(rows75) do if r.key == "foot_heart" then hr = r end end
	eq(hr.art, nil, "the row has no art") eq(hr.preview, true, "and a preview") eq(hr.how, "Store: 200 Chaos Coins", "how to get it")
	-- cosmetics.lua with the gate on: the choice reaches every client with the effect, the window row and SHOW carry it
	dofile("data/scripts/chaos/cosmetics.lua")
	local dan = newPlayer(7, "Dan", 70, "Monk")
	registered.ChaosCosmeticsLogin.onLogin(dan)
	local u = M.storeUnlock("cosmetic_foot_heart")
	eq(u.name, "Lovestruck Steps", "the unlock is named") eq(u.owned(dan), false, "not owned yet")
	opcode(dan, "select", {kind = "footprint", id = 410})
	eq(lastTo("Dan", "result").ok, false, "not owned: refused")
	eq(u.grant(dan), true, "bought")
	opcode(dan, "select", {kind = "footprint", id = 410})
	eq(storages[7][7102000], 410, "stored in the wardrobe block")
	local lk75 = lastTo("Ann", "looks").names.Dan
	eq(lk75.f, "fp_heart", "the effect's name is the print key") eq(lk75.e[1], 5334, "the effect id goes with the look")
	eq(lk75.e[2], 0, "dx") eq(lk75.e[3], 0, "dy") eq(lk75.e[4], 800, "its length")
	eq(lk75.o, nil, "no outline") eq(lk75.p, nil, "no pulse")
	local eve = newPlayer(8, "Eve", 80, "Ranger")
	registered.ChaosCosmeticsLogin.onLogin(eve)
	eq(lastTo("Eve", "looks").names.Dan.e[1], 5334, "a client logging in gets it in the full list")
	opcode(dan, "open", {})
	local hrow
	for _, r in ipairs(lastTo("Dan", "state").rows) do if r.id == 410 then hrow = r end end
	eq(hrow.e[1], 5334, "the window row carries the effect") eq(hrow.play[1].b.id, 5334, "and its play step") eq(hrow.art, nil, "no art")
	eq(hrow.selected, true, "selected")
	M.storePreview(dan, "cosmetic_foot_heart")
	local try = lastTo("Dan", "tryfx")
	eq(try.kind, "footprint", "SHOW: a footprint") eq(try.art, "fp_heart", "its key") eq(try.e[1], 5334, "with the effect")
	local off = M.offerLook("cosmetic_foot_heart")
	eq(off.kind == "effects" and off.footfx, true, "the store icon and preview play the effect")
	-- a picture footprint is unchanged on the wire
	M.storeUnlock("cosmetic_foot_ember").grant(dan)
	opcode(dan, "select", {kind = "footprint", id = 401})
	local lk401 = lastTo("Ann", "looks").names.Dan
	eq(lk401.f, "ember", "a picture print") eq(lk401.e, nil, "has no effect")
	opcode(dan, "select", {kind = "footprint", id = 0})
	registered.ChaosCosmeticsLogout.onLogout(eve)
	registered.ChaosCosmeticsLogout.onLogout(dan)
	ids.on = false
end

-- O762: the Store button of the Customise Character window. Every cosmetic on sale names the store category that sells it
-- (wardrobe_core.lua W.storeIndex on the store's categories, as cosmetics.lua sendState sends it), the effect footprints of pair
-- 75 included; a cosmetic not on sale (achievement, boss, collection ...) names none and its row still says how it is got.
do
	dofile("data/scripts/chaos/wardrobe_core.lua")
	local ids = dofile("data/lib/chaos_footprint_fx_ids.lua")
	ids.on = true
	ids.merge()
	ChaosFootprintFxIds = ids
	local cfgOn = dofile("data/scripts/chaos/cosmetics_config.lua")
	local shopOn = dofile("data/scripts/chaos/shop_config.lua")
	ChaosFootprintFxIds = nil
	local idx = ChaosWardrobeCore.storeIndex(shopOn)
	local kinds = {}
	for _, k in ipairs(cfgOn.kinds) do kinds[k.key] = k.store end
	local sold, notSold = 0, 0
	for _, c in ipairs(cfgOn.cosmetics) do
		local cat = idx.unlock[K.UNLOCK_PREFIX .. c.key]
		if c.source == "store" and c.price then
			sold = sold + 1
			eq(type(cat), "string", c.key .. " is on sale: its store category")
		elseif c.source ~= "store" then
			notSold = notSold + 1
			eq(cat, nil, c.key .. " is not sold: no store link")
			local how = K.how(c, "x", "y")
			eq(type(how) == "string" and how ~= "", true, c.key .. " says how it is got")
		end
	end
	eq(sold >= 20 and notSold > 0, true, "store and other cosmetics checked: " .. sold .. " / " .. notSold)
	eq(idx.unlock.cosmetic_foot_heart, kinds.footprint, "an effect footprint links to the Footprints category")
	ids.on = false
end

print(string.format("cosmetics_test: %d checks OK", n))
