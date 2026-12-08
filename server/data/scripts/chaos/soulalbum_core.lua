-- The Soul Album (O930): pure rules, no engine calls. Numbers: soulalbum_config.lua; engine glue: soulalbum.lua; tests:
-- tests/soulalbum_test.lua; the sizing: tools/soulalbum_model.py. server/README.md "Soul Album (O930)". Lua 5.1 / LuaJIT and 5.3.
--
-- An entry is a Bestiary catalogue entry (bestiary_core.lua C.buildEntry: key, name, cat, diff, level, spawns, boss, th).
--   K.validate(cfg)                         -> list of problems (empty when the config is sound)
--   K.killsPerSoul(cfg, entry)              -> kills a soul on average (the Mastered stage's kills / perStage, at least minKills)
--   K.soulChance(cfg, entry)                -> the chance of one credited kill (0 .. 1)
--   K.rollSoul(cfg, entry, rand)            -> true when this kill gives the soul (rand() in [0, 1))
--   K.pages(entries, cfg, bestiaryCfg)      -> {list = {{key, cat, diff, slots = {monster keys}}}, byMonster = {[key] = page}}
--   K.pageState(page, souls)                -> {have, total, full}
--   K.filledByCat(pages, souls)             -> {[cat] = filled pages of the family}, total filled
--   K.familyBonus(cfg, filled)              -> percent damage against the family (filled pages of it)
--   K.addSoul(cfg, souls, key)              -> souls after one more (never above maxCopies), first (bool)
--   K.recycleSouls(cfg, souls)              -> dust gained, {[key] = copies taken}: every copy above one
--   K.recycleCards(cfg, cards)              -> dust gained, {[id] = copies taken}; cards = {{id, owned, rarity}}
--   K.buyCheck(cfg, entry, page, stage, souls, dust) -> true, price | nil, reason key
--   K.titlesOf(cfg, pagesFilled)            -> titles held ({key, text}), the highest tier index
--   K.summary(cfg, pages, souls, catNames)  -> the album list the client shows

ChaosSoulAlbumCore = ChaosSoulAlbumCore or {}
local K = ChaosSoulAlbumCore

local floor, max, min = math.floor, math.max, math.min

local function num(v, d)
	v = tonumber(v)
	if v == nil or v ~= v then
		return d
	end
	return v
end

local DIFFS = {"harmless", "easy", "medium", "hard", "challenging", "deadly"}
K.DIFFS = DIFFS

function K.validate(cfg)
	local out = {}
	local function bad(s)
		out[#out + 1] = s
	end
	if type(cfg) ~= "table" then
		return {"no config"}
	end
	local st = cfg.storage or {}
	if num(st.base, 0) ~= 7103350 or num(st.last, 0) ~= 7103359 then
		bad("storage block must be 7103350 - 7103359")
	end
	for _, k in ipairs({"dust", "pages", "titleSeen"}) do
		local v = num(st[k], -1)
		if v < 0 or st.base + v > st.last then
			bad("storage." .. k .. " outside the block")
		end
	end
	local s = cfg.soul or {}
	if num(s.perStage, 0) <= 0 or num(s.minKills, 0) < 1 or num(s.maxCopies, 0) < 2 then
		bad("soul: perStage > 0, minKills >= 1, maxCopies >= 2")
	end
	local p = cfg.page or {}
	if num(p.slots, 0) < num(p.minSlots, 1) or num(p.minSlots, 0) < 2 then
		bad("page: slots >= minSlots >= 2")
	end
	local b = cfg.bonus or {}
	if num(b.perPage, 0) <= 0 or num(b.maxPerFamily, 0) < num(b.perPage, 0) or num(b.maxTotal, 0) < num(b.maxPerFamily, 0) then
		bad("bonus: 0 < perPage <= maxPerFamily <= maxTotal")
	end
	local d = cfg.dust or {}
	for _, key in ipairs(DIFFS) do
		local price = num((d.soulPrice or {})[key], 0)
		if price < 1 then
			bad("dust.soulPrice." .. key .. " missing")
		elseif price <= num(d.soulRecycle, 0) then
			-- a bought soul recycled back must never pay: price above what a copy gives
			bad("dust.soulPrice." .. key .. " must be above soulRecycle")
		end
	end
	if num(d.buyStage, 0) < 1 or num(d.buyStage, 0) > 4 then
		bad("dust.buyStage 1..4")
	end
	for _, r in ipairs({"Common", "Rare", "Epic", "Mythic", "Legendary"}) do
		if (d.cardRecycle or {})[r] == nil then
			bad("dust.cardRecycle." .. r .. " missing")
		end
	end
	if num((d.cardRecycle or {}).Legendary, 0) ~= 0 then
		bad("Legendary cards are never recycled")
	end
	local last = 0
	for i, t in ipairs(cfg.titles or {}) do
		if num(t.pages, 0) <= last or type(t.text) ~= "string" or #t.text > 24 or type(t.key) ~= "string" then
			bad("titles[" .. i .. "]: rising pages, a text of at most 24 characters, a key")
		end
		last = num(t.pages, 0)
	end
	return out
end

-- ---------------------------------------------------------------- souls
function K.killsPerSoul(cfg, entry)
	local s = cfg.soul or {}
	local mastered = num(entry and entry.th and entry.th[3], 0)
	if mastered <= 0 then
		return nil
	end
	return max(num(s.minKills, 1), mastered / num(s.perStage, 1))
end

function K.soulChance(cfg, entry)
	if not entry or entry.boss then
		return 0
	end
	local k = K.killsPerSoul(cfg, entry)
	return k and min(1, 1 / k) or 0
end

function K.rollSoul(cfg, entry, rand)
	local p = K.soulChance(cfg, entry)
	if p <= 0 then
		return false
	end
	return (rand and rand() or math.random()) < p
end

function K.addSoul(cfg, souls, key)
	local cur = max(0, floor(num(souls[key], 0)))
	souls[key] = min(num((cfg.soul or {}).maxCopies, 99), cur + 1)
	return souls, cur == 0
end

-- ---------------------------------------------------------------- pages
local function pageKey(cat, diff)
	return cat .. ":" .. diff
end
K.pageKey = pageKey

function K.pages(entries, cfg, bestiaryCfg)
	local p = cfg.page or {}
	local skip = p.skipCats or {}
	local groups, order = {}, {}
	for _, e in ipairs(entries or {}) do
		if not e.boss and num(e.spawns, 0) > 0 and e.cat and not skip[e.cat] and e.diff then
			local key = pageKey(e.cat, e.diff)
			if not groups[key] then
				groups[key] = {key = key, cat = e.cat, diff = e.diff, all = {}}
				order[#order + 1] = key
			end
			table.insert(groups[key].all, e)
		end
	end
	-- the families in the Bestiary's order, the bands from harmless to deadly
	local catIndex, diffIndex = {}, {}
	for i, c in ipairs((bestiaryCfg and bestiaryCfg.categories) or {}) do
		catIndex[c.key] = i
	end
	for i, d in ipairs(DIFFS) do
		diffIndex[d] = i
	end
	table.sort(order, function(a, b)
		local ga, gb = groups[a], groups[b]
		local ca, cb = catIndex[ga.cat] or 99, catIndex[gb.cat] or 99
		if ca ~= cb then
			return ca < cb
		end
		local da, db = diffIndex[ga.diff] or 99, diffIndex[gb.diff] or 99
		if da ~= db then
			return da < db
		end
		return a < b
	end)
	local out = {list = {}, byKey = {}, byMonster = {}}
	local slots, minSlots = floor(num(p.slots, 8)), floor(num(p.minSlots, 3))
	for _, key in ipairs(order) do
		local g = groups[key]
		table.sort(g.all, function(a, b)
			if num(a.level, 0) ~= num(b.level, 0) then
				return num(a.level, 0) < num(b.level, 0)
			end
			return a.key < b.key
		end)
		if #g.all >= minSlots then
			local page = {key = key, cat = g.cat, diff = g.diff, slots = {}}
			for i = 1, min(slots, #g.all) do
				page.slots[i] = g.all[i].key
				out.byMonster[g.all[i].key] = page
			end
			out.list[#out.list + 1] = page
			out.byKey[key] = page
		end
	end
	return out
end

function K.pageState(page, souls)
	local have = 0
	for _, key in ipairs(page.slots) do
		if num(souls[key], 0) > 0 then
			have = have + 1
		end
	end
	return {have = have, total = #page.slots, full = have == #page.slots and #page.slots > 0}
end

function K.filledByCat(pages, souls)
	local byCat, total = {}, 0
	for _, page in ipairs(pages.list or {}) do
		if K.pageState(page, souls).full then
			byCat[page.cat] = (byCat[page.cat] or 0) + 1
			total = total + 1
		end
	end
	return byCat, total
end

function K.familyBonus(cfg, filled)
	local b = cfg.bonus or {}
	return min(num(b.maxPerFamily, 0), num(filled, 0) * num(b.perPage, 0))
end

-- ---------------------------------------------------------------- Soul Dust
function K.recycleSouls(cfg, souls)
	local per = num((cfg.dust or {}).soulRecycle, 0)
	local dust, taken = 0, {}
	for key, n in pairs(souls) do
		local extra = floor(num(n, 0)) - 1
		if extra > 0 then
			taken[key] = extra
			dust = dust + extra * per
		end
	end
	return dust, taken
end

function K.recycleCards(cfg, cards)
	local rates = (cfg.dust or {}).cardRecycle or {}
	local dust, taken = 0, {}
	for _, c in ipairs(cards or {}) do
		local rate = num(rates[c.rarity or ""], 0)
		local extra = floor(num(c.owned, 0)) - 1
		if rate > 0 and extra > 0 then
			taken[c.id] = extra
			dust = dust + extra * rate
		end
	end
	return dust, taken
end

function K.price(cfg, page)
	return num(((cfg.dust or {}).soulPrice or {})[page and page.diff or ""], nil)
end

function K.buyCheck(cfg, entry, page, stage, souls, dust)
	if not entry or not page then
		return nil, "noPage"
	end
	if num(souls[entry.key], 0) > 0 then
		return nil, "owned"
	end
	if num(stage, 0) < num((cfg.dust or {}).buyStage, 2) then
		return nil, "notStudied"
	end
	local price = K.price(cfg, page)
	if not price then
		return nil, "noPage"
	end
	if num(dust, 0) < price then
		return nil, "noDust"
	end
	return true, price
end

-- ---------------------------------------------------------------- titles
function K.titlesOf(cfg, pagesFilled)
	local out, tier = {}, 0
	for i, t in ipairs(cfg.titles or {}) do
		if num(pagesFilled, 0) >= t.pages then
			out[#out + 1] = {key = t.key, text = t.text}
			tier = i
		end
	end
	return out, tier
end

-- ---------------------------------------------------------------- the client
-- one row a page: {k = key, c = family name, d = band, h = have, t = total, f = 1 when full}; bonus per family
function K.summary(cfg, pages, souls, catNames)
	local rows = {}
	for _, page in ipairs(pages.list or {}) do
		local s = K.pageState(page, souls)
		rows[#rows + 1] = {k = page.key, c = catNames and catNames[page.cat] or page.cat, cat = page.cat, d = page.diff,
			h = s.have, t = s.total, f = s.full and 1 or nil}
	end
	local byCat, total = K.filledByCat(pages, souls)
	local bonus = {}
	for cat, n in pairs(byCat) do
		bonus[#bonus + 1] = {cat = cat, c = catNames and catNames[cat] or cat, p = K.familyBonus(cfg, n)}
	end
	table.sort(bonus, function(a, b)
		return a.cat < b.cat
	end)
	return {pages = rows, filled = total, bonus = bonus}
end

return K
