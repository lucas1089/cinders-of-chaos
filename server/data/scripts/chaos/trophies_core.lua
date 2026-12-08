-- Boss trophies (O932): pure rules, no engine calls (tests/trophies_test.lua). Numbers: trophies_config.lua; engine
-- glue: trophies.lua. Lua 5.1 / LuaJIT and 5.3.
--   K.itemId(cfg, b, g)        the server id of boss index b, grade g
--   K.parse(cfg, id)           boss index, grade of a trophy id (nil when it is not one)
--   K.bossOfStat(cfg, stat)    boss index of an achievement stat
--   K.bossOfKey(cfg, key)      boss index of a hideout decoration key
--   K.name(cfg, b, g)          "Silver Trophy of Gravewarden Ulthar"
--   K.dropChance(cfg, total)   the chance of a trophy on a kill that made the stat `total`
--   K.fusePrice(cfg, g)        gold to fuse grade g into g + 1 (nil at the top)
--   K.fuseCheck(cfg, g, copies, canPay)  true or false, reason
--   K.dedicateCheck(cfg, g, shown, unlocked)  true or false, reason
--   K.text(cfg, grade, owner, boss, kills) the look text of the hideout decoration with its grade (pattern, args)

ChaosTrophiesCore = ChaosTrophiesCore or {}
local K = ChaosTrophiesCore

local floor = math.floor

local function num(v, d)
	v = tonumber(v)
	if not v or v ~= v or v == math.huge or v == -math.huge then
		return d or 0
	end
	return v
end

local function int(v)
	return floor(num(v))
end

function K.grades(cfg)
	return #(cfg.grades or {})
end

function K.itemId(cfg, b, g)
	b, g = int(b), int(g)
	if b < 1 or b > #cfg.bosses or g < 1 or g > K.grades(cfg) then
		return nil
	end
	return cfg.firstItem + (b - 1) * K.grades(cfg) + (g - 1)
end

function K.parse(cfg, id)
	id = int(id)
	local n = K.grades(cfg)
	local off = id - cfg.firstItem
	if n < 1 or off < 0 or off >= #cfg.bosses * n then
		return nil
	end
	return floor(off / n) + 1, off % n + 1
end

function K.bossOfStat(cfg, stat)
	for i, b in ipairs(cfg.bosses) do
		if b.stat == stat then
			return i
		end
	end
	return nil
end

function K.bossOfKey(cfg, key)
	for i, b in ipairs(cfg.bosses) do
		if b.key == key then
			return i
		end
	end
	return nil
end

function K.name(cfg, b, g)
	local boss, grade = cfg.bosses[int(b)], cfg.grades[int(g)]
	if not boss or not grade then
		return "?"
	end
	return grade .. " Trophy of " .. boss.boss
end

function K.dropChance(cfg, total)
	local d = cfg.drop or {}
	if d.first and int(total) == 1 then
		return 1
	end
	local c = num(d.chance)
	if c < 0 then
		return 0
	end
	return c > 1 and 1 or c
end

function K.fusePrice(cfg, g)
	g = int(g)
	if g < 1 or g >= K.grades(cfg) then
		return nil
	end
	return int(((cfg.fuse or {}).gold or {})[g])
end

K.reasons = {
	top = "top",
	copies = "copies",
	gold = "gold",
	noItem = "noItem",
	noHideout = "noHideout",
	lower = "lower"
}

function K.fuseCheck(cfg, g, copies, canPay)
	local price = K.fusePrice(cfg, g)
	if not price then
		return false, K.reasons.top
	end
	if int(copies) < int((cfg.fuse or {}).copies or 3) then
		return false, K.reasons.copies
	end
	if not canPay then
		return false, K.reasons.gold
	end
	return true, nil, price
end

-- g: the grade of the item given; shown: the grade the hideout shows now (0 none); unlocked: the decoration is the
-- character's (hideout_core.lua sources)
function K.dedicateCheck(cfg, g, shown, unlocked)
	if int(g) < 1 or int(g) > K.grades(cfg) then
		return false, K.reasons.noItem
	end
	if not unlocked then
		return false, K.reasons.noHideout
	end
	if int(shown) >= int(g) then
		return false, K.reasons.lower
	end
	return true
end

-- one pattern per grade and form (pt-BR words of a grade change with the noun: i18n_strings.lua, itemdesc_i18n.lua)
function K.text(cfg, grade, owner, boss, kills)
	local g = cfg.grades[int(grade)]
	if not g then
		return nil
	end
	local lower = string.lower(g)
	if int(kills) == 1 then
		return {"A " .. lower .. " trophy of %s: %s, slain once.", owner, boss}
	end
	return {"A " .. lower .. " trophy of %s: %s, slain %d times.", owner, boss, int(kills)}
end
