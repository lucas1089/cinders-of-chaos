-- Weapon coverage audit: for every class and every level band, the weapons the class can wield and obtain, with their
-- power (server/README.md "Weapon coverage"; docs/CLASSES.md). Run from the server/ folder (the libraries dofile() their
-- neighbours relative to it):
--   luajit tools/weapon_coverage.lua                 the table (plain text) and the flags
--   luajit tools/weapon_coverage.lua --access        the weapons whose class list leaves out a class that uses their family (O329)
--   luajit tools/weapon_coverage.lua --md            the markdown table of server/README.md
--   luajit tools/weapon_coverage.lua --list [Class]  every weapon option, per class (or one class)
--   luajit tools/weapon_coverage.lua --families      weapons per family (sword/axe/club) per band per class (O454)
--   luajit tools/weapon_coverage.lua --check         exit 1 when a class has a band with too few weapons or only weak
--                                                     ones (tools/weapon_coverage_config.lua), or when the README table
--                                                     is out of date (CI, both interpreters)
--   luajit tools/weapon_coverage.lua --write         rewrite the README table between its two marker lines
-- lua5.3 gives the same output.
--
-- The data (all in the repo; the base server is read only by tools/survey_base_weapons.py):
--   data/items/base_weapons.csv       the stock weapons: kind, hands, level, attack, wand damage, classes (after install_all)
--   data/items/base_item_values.csv   how the stock items are got: NPC shops (buyers), monster loot, rewards
--   data/items/base_recipes.csv       the base crafting recipes (a weapon that is a product is crafted)
--   data/lib/chaos_gear_sets.lua      the equipment sets of pair 28 (+ chaos_gear_sets_items.lua): weapons, loot rows
--   data/lib/chaos_unique_items.lua   the uniques: slot, level, drop tier, monsters; chaos_unique_specs.lua: attack, equip rule
--   data/lib/chaos_fist_weapons.lua   the Monk line's fist weapons
--   data/lib/chaos_weapons800.lua     the 34 weapons above level 800 (their own monster loot rows are the source counted; the
--                                     class loot families carry them too, which this audit does not read)
--   data/monster/monsters/chaos/**    the Chaos monsters' loot (stock weapons some of them drop)
--   data/lib/chaos_archery_config.lua which launchers are bows and which crossbows
-- A weapon counts for a class when its class list holds the class and its family suits the class (config `lines`), and
-- when the player can get it: sold by an NPC, dropped (above the config's minDropChance), crafted, a reward, or a unique /
-- set piece that drops. Power = its attack (a wand: its mean damage) against the tier of its own level.

local C = {}
local floor = math.floor

function C.readFile(path)
	local f = io.open(path, "rb")
	if not f then
		error("cannot read " .. path)
	end
	local s = f:read("*a")
	f:close()
	return s
end

-- CSV with a header row and no quoted commas (the snapshot files)
function C.csv(path)
	local rows, header = {}, nil
	for line in C.readFile(path):gmatch("[^\r\n]+") do
		if not line:match("^#") then
			local cells = {}
			for cell in (line .. ","):gmatch("([^,]*),") do
				cells[#cells + 1] = cell
			end
			if not header then
				header = cells
			else
				local row = {}
				for i, name in ipairs(header) do
					row[name] = cells[i]
				end
				rows[#rows + 1] = row
			end
		end
	end
	return rows
end

-- O472: the stock weapons grow with the level like ours (tools/patch_stock_weapon_growth.py, an install step that sets their attack
-- and element damage to grown(before) with the weapon growth a(level) of data/scripts/chaos/spell_scaling_config.lua). The CSV holds
-- the numbers BEFORE the growth (the survey reads them back from the step's marker block), so the audit applies the same rule to a row:
-- a sword, axe, club, bow or crossbow of required level above `stockGrowth.fromLevel` without charges, attack and element damage
-- times a(level), rounded half up. `python3 -I tools/patch_stock_weapon_growth_test.py` holds this rule equal to the step's.
function C.stockGrowth(row, cfg)
	local g = cfg and cfg.stockGrowth
	if not g or not g.kinds[row.kind] or tonumber(row.charges) ~= 0 or tonumber(row.level) <= g.fromLevel then
		return tonumber(row.attack), tonumber(row.element)
	end
	if not ChaosSpellScaling then
		dofile("data/scripts/chaos/spell_scaling_config.lua")
		dofile("data/scripts/chaos/spell_scaling_core.lua")
	end
	local a = ChaosSpellScaling.weaponA(tonumber(row.level))
	local function grown(v)
		v = tonumber(v)
		return v > 0 and math.floor(v * a + 0.5) or v
	end
	local attack, element = grown(row.attack), grown(row.element)
	-- O673: a sword, axe or club keeps its total and its element damage is at most `share` of it, the rest is physical attack (a weapon
	-- spell reads that); tools/stock_weapon_physical.py is the same rule, tools/stock_weapon_physical_test.py holds them equal
	local ph = cfg and cfg.stockPhysical
	if ph and ph.kinds[row.kind] and element > 0 then
		local cap = math.floor((attack + element) * ph.share + 0.5)
		if element > cap then
			attack, element = attack + element - cap, cap
		end
	end
	return attack, element
end

-- the stock weapons of base_weapons.csv with the growth applied to attack and element, and to the damage of a wand or rod of a level
-- above `stockGrowth.fromLevel` (wmin, wmax) (strings, like the other cells)
function C.stockWeapons(cfg)
	cfg = cfg or dofile("tools/weapon_coverage_config.lua")
	local rows = C.csv("data/items/base_weapons.csv")
	local g = cfg.stockGrowth
	for _, r in ipairs(rows) do
		local attack, element = C.stockGrowth(r, cfg)
		r.attack, r.element = tostring(attack), tostring(element)
		if g and g.wands and r.kind == "wand" and tonumber(r.level) > g.fromLevel then
			if not ChaosSpellScaling then
				dofile("data/scripts/chaos/spell_scaling_config.lua")
				dofile("data/scripts/chaos/spell_scaling_core.lua")
			end
			local a = ChaosSpellScaling.weaponA(tonumber(r.level))
			r.wmin = tostring(math.floor(tonumber(r.wmin) * a + 0.5))
			r.wmax = tostring(math.floor(tonumber(r.wmax) * a + 0.5))
		end
	end
	return rows
end

local function stubEngine()
	local attrs = {ATTACK = "Attack", DEFENSE = "Defense", EXTRADEFENSE = "Extra Defense", ARMOR = "Armor",
		HITCHANCE = "Hit Chance", SHOOTRANGE = "Range", ATTACK_SPEED = "Attack Speed", NAME = "Name",
		ARTICLE = "Article", DESCRIPTION = "Description"}
	for k, v in pairs(attrs) do
		_G["ITEM_ATTRIBUTE_" .. k] = _G["ITEM_ATTRIBUTE_" .. k] or v
	end
end

-- ---------------------------------------------------------------------------------------------------------------
-- the tier
-- ---------------------------------------------------------------------------------------------------------------
function C.curve(cfg, name, level)
	local xs, ys = cfg.anchors, cfg.curves[name]
	if level <= xs[1] then
		return ys[1]
	end
	for i = 2, #xs do
		if level <= xs[i] then
			return ys[i - 1] + (ys[i] - ys[i - 1]) * (level - xs[i - 1]) / (xs[i] - xs[i - 1])
		end
	end
	return ys[#ys]
end

-- the attack (a wand: the mean damage) the equipment sets give at a level, for a kind of weapon
function C.tier(cfg, kind, hands, level)
	if kind == "wand" then
		return C.curve(cfg, "wand", level)
	elseif kind == "bow" then
		return C.curve(cfg, "bow", level)
	elseif kind == "crossbow" then
		return C.curve(cfg, "bow", level) + 3
	end
	return C.curve(cfg, "attack", level) + (hands == 2 and 3 or 0)
end

local FAMILY = {sword = "melee", axe = "melee", club = "melee", bow = "launcher", crossbow = "launcher",
	wand = "wand", throw = "throw", fist = "fist"}

-- ---------------------------------------------------------------------------------------------------------------
-- loading
-- ---------------------------------------------------------------------------------------------------------------
local function set(list)
	local s = {}
	for _, v in ipairs(list) do
		s[v] = true
	end
	return s
end

local function splitBar(s)
	local out = {}
	for part in tostring(s or ""):gmatch("[^|]+") do
		out[#out + 1] = part
	end
	return out
end

-- the class names of a line's base name ("Thief" -> Thief, Ninja, Samurai)
function C.lineClasses(cfg)
	local by = {}
	for _, l in ipairs(cfg.lines) do
		local names = {}
		for _, c in ipairs(l.classes) do
			names[#names + 1] = c.name
		end
		by[l.line] = names
	end
	return by
end

local function newWeapon(w)
	w.sources = w.sources or {}
	return w
end

-- the Chaos monsters' loot of stock ids: id -> {chance, level} (the best chance; the lowest level)
function C.chaosMonsterLoot()
	local out = {}
	local list = io.popen("cd data/monster/monsters/chaos && find . -name '*.xml' | LC_ALL=C sort")
	local paths = {}
	for path in list:lines() do
		paths[#paths + 1] = path
	end
	list:close()
	for _, path in ipairs(paths) do
		local text = C.readFile("data/monster/monsters/chaos/" .. path:gsub("^%./", ""))
		local lo, hi = text:match('<level%s+min="(%d+)"%s+max="(%d+)"')
		local level
		if lo then
			level = floor((tonumber(lo) + tonumber(hi)) / 2)
		else
			local hp = tonumber(text:match('<health%s+now="(%d+)"')) or 0
			local exp = tonumber(text:match('<monster%s[^>]*experience="(%d+)"')) or 0
			local byExp = 1.6 * math.sqrt(math.max(exp, 1))
			level = math.max(1, floor(math.max(byExp, math.min(hp / 60, byExp * 1.5)) + 0.5))
		end
		local block = text:match("<loot>(.-)</loot>") or ""
		for tag in block:gmatch("<item%s[^>]*>") do
			local id, chance = tonumber(tag:match('%f[%w]id="(%d+)"')), tonumber(tag:match('chance="(%d+)"'))
			if id and chance then
				local e = out[id] or {chance = 0, level = level}
				e.chance = math.max(e.chance, chance)
				e.level = math.min(e.level, level)
				out[id] = e
			end
		end
	end
	return out
end

function C.load(cfg)
	stubEngine()
	local D = {weapons = {}, byId = {}, notes = {}}
	local lineOf = C.lineClasses(cfg)
	local allClasses = {}
	for _, l in ipairs(cfg.lines) do
		for _, c in ipairs(l.classes) do
			allClasses[#allClasses + 1] = c.name
		end
	end
	D.allClasses = allClasses

	-- stock weapons
	local names = {}
	for _, r in ipairs(C.csv("data/items/base_item_names.csv")) do
		names[tonumber(r.id)] = ((r.article ~= "" and r.article .. " ") or "") .. r.name
	end
	local values = {}
	for _, r in ipairs(C.csv("data/items/base_item_values.csv")) do
		values[tonumber(r.id)] = r
	end
	local crafted = {}
	for _, r in ipairs(C.csv("data/items/base_recipes.csv")) do
		crafted[tonumber(r.id)] = true
	end
	local chaosLoot = C.chaosMonsterLoot()
	local base = {}
	for _, r in ipairs(C.stockWeapons(cfg)) do
		local id = tonumber(r.id)
		local classes
		if r.classes ~= "*" then
			classes = set(splitBar(r.classes))
		end
		local kind = r.kind
		local power, phys
		if kind == "wand" then
			power = (tonumber(r.wmin) + tonumber(r.wmax)) / 2
		else
			power = tonumber(r.attack) + tonumber(r.element)
			phys = tonumber(r.attack)
		end
		local w = newWeapon({id = id, name = names[id] or ("#" .. id), kind = kind, family = FAMILY[kind],
			hands = tonumber(r.hands), level = tonumber(r.level), power = power, phys = phys, classes = classes, origin = "stock",
			mana = tonumber(r.mana), charges = tonumber(r.charges)})
		local v = values[id]
		if v then
			if tonumber(v.buyers) > 0 then
				w.sources.shop = tonumber(v.buy_min)
			end
			if tonumber(v.loot_n) > 0 and tonumber(v.chance_max) >= cfg.minDropChance then
				w.sources.drop = {level = tonumber(v.loot_lv_min), chance = tonumber(v.chance_max)}
			end
			if v.reward == "1" then
				w.sources.reward = true
			end
		end
		if crafted[id] then
			-- a recipe that lists the weapon as a material only is not a way to get it: the file has products only
			w.sources.craft = true
		end
		local cm = chaosLoot[id]
		if cm and cm.chance >= cfg.minDropChance then
			local d = w.sources.drop
			if not d then
				w.sources.drop = {level = cm.level, chance = cm.chance}
			else
				d.level = math.min(d.level, cm.level)
				d.chance = math.max(d.chance, cm.chance)
			end
		end
		if w.charges > 0 then
			-- training weapons and one-shot elemental swords are used up: not a weapon to level with
			w.sources = {}
		end
		D.weapons[#D.weapons + 1] = w
		base[id] = w
	end
	D.base = base

	-- the equipment sets of pair 28
	local G = dofile("data/lib/chaos_gear_sets.lua")
	D.gearOn = G.PAIR28 == true
	local sourceLevel = {}
	for _, src in pairs(G.sources) do
		for _, group in ipairs({src.monsters or {}, src.bosses or {}}) do
			for _, m in ipairs(group) do
				sourceLevel[m[1]] = m[2]
			end
		end
	end
	local dropOf = {}
	if D.gearOn then
		for _, row in ipairs(G.lootRows()) do
			local d = dropOf[row[2]]
			local lv = sourceLevel[row[1]] or 0
			if not d then
				dropOf[row[2]] = {level = lv, chance = row[3]}
			else
				d.level = math.min(d.level, lv)
				d.chance = math.max(d.chance, row[3])
			end
		end
	end
	for _, p in ipairs(G.items.pieces) do
		local kind = p.kind
		if kind == "sword" or kind == "axe" or kind == "club" or kind == "bow" or kind == "crossbow" or kind == "wand"
			or kind == "rod" then
			local hands = (p.fit == "2" or kind == "bow" or kind == "crossbow") and 2 or 1
			local fam = kind == "rod" and "wand" or kind
			local power
			if fam == "wand" then
				power = C.curve(cfg, "wand", p.level) -- the set's mean wand damage is the curve at the piece's level
			else
				power = (p.stats.attack or 0) + (p.stats.elementFire or 0) + (p.stats.elementIce or 0)
					+ (p.stats.elementEarth or 0) + (p.stats.elementEnergy or 0) + (p.stats.elementDeath or 0)
					+ (p.stats.elementHoly or 0)
			end
			local w = newWeapon({id = p.id, name = p.name, kind = fam, rodOrWand = kind, family = FAMILY[fam], hands = hands,
				level = p.level, power = power, phys = fam ~= "wand" and (p.stats.attack or 0) or nil, classes = set(p.classes),
				origin = "set:" .. p.set})
			local drop = dropOf[p.id]
			-- level gear (chaos_gear_sets.lua M.levelDrop): any monster hunted near the piece's level may drop it
			local ld = D.gearOn and G.levelDrop and G.levelDrop(p)
			if ld then
				if not drop then
					drop = {level = ld.level, chance = ld.chance}
				else
					drop = {level = math.min(drop.level, ld.level), chance = math.max(drop.chance, ld.chance)}
				end
			end
			if drop then
				w.sources.drop = drop
			end
			D.weapons[#D.weapons + 1] = w
		end
	end

	-- the uniques
	dofile("data/lib/chaos_item_mods.lua")
	dofile("data/lib/chaos_crafting.lua")
	dofile("data/lib/chaos_unique_items.lua")
	local archery = dofile("data/lib/chaos_archery_config.lua")
	local FAM_OF_SLOT = {sword = true, axe = true, club = true, distance = true, wand = true, weapon = true}
	for _, u in ipairs(ChaosUniqueItems) do
		-- a pair-gated unique (the pack uniques of pair 100, O867) is not counted: the table holds what every pair has
		if FAM_OF_SLOT[u.slot] and not u.pair then
			local b = base[u.id]
			local spec = ChaosUniqueSpecs[u.id] or {}
			if not b then
				D.notes[#D.notes + 1] = "unique " .. u.name .. " (" .. u.id .. ") has no stock weapon row"
			else
				local equip = spec.equip
				local classes = b.classes
				if equip and equip.lines and #equip.lines > 0 then
					local lineSet = {}
					for _, base in ipairs(equip.lines) do
						for _, c in ipairs(lineOf[base] or {}) do
							lineSet[c] = true
						end
					end
					local merged = {}
					for c in pairs(lineSet) do
						if not classes or classes[c] then
							merged[c] = true
						end
					end
					classes = merged
				end
				local atk = spec.attributes and spec.attributes.Attack
				local power
				if b.kind == "wand" then
					power = b.power
				else
					power = atk or b.power
				end
				local phys = b.kind ~= "wand" and (atk or b.phys) or nil
				local lvl = (equip and equip.level) or u.level or b.level
				local w = newWeapon({id = u.id, name = u.name, kind = b.kind, family = b.family, hands = b.hands, level = lvl,
					power = power, phys = phys, classes = classes, origin = "unique", unique = true})
				if archery.launchers[u.id] then
					w.kind = archery.launchers[u.id][1]
					w.family = "launcher"
				end
				w.sources.drop = {level = u.minMonsterLevel or lvl, chance = u.chance or 0, unique = true}
				D.weapons[#D.weapons + 1] = w
			end
		end
	end

	-- the Monk line's fist weapons (handled elsewhere; counted so the Monk rows are honest)
	dofile("data/lib/chaos_fist_weapons.lua")
	local fistDrop = {}
	for _, row in ipairs(ChaosFistWeapons.loot) do
		fistDrop[row[2]] = {level = 0, chance = row[3]}
	end
	for _, id in ipairs(ChaosFistWeapons.ids) do
		local it = ChaosFistWeapons.items[id]
		local w = newWeapon({id = id, name = it.name, kind = "fist", family = "fist", hands = 1, level = it.level,
			power = it.attack, classes = nil, origin = "fist"})
		w.sources.drop = fistDrop[id] or (it.unique and {level = it.level, chance = 1, unique = true}) or nil
		D.weapons[#D.weapons + 1] = w
	end

	-- the weapons above level 800: own monster loot rows (data/scripts/chaos/weapons800.lua) are the source counted here
	local W8 = dofile("data/lib/chaos_weapons800.lua")
	local w8Drop = {}
	for _, row in ipairs(W8.loot) do
		local d = w8Drop[row[2]]
		if not d then
			w8Drop[row[2]] = {level = 0, chance = row[3]}
		else
			d.chance = math.max(d.chance, row[3])
		end
	end
	local W8KIND = {sword2 = "sword", axe2 = "axe", club2 = "club"}
	for _, id in ipairs(W8.ids) do
		local it = W8.items[id]
		local kind = W8KIND[it.type] or (it.type == "rod" and "wand" or it.type)
		local st = it.stats
		local power
		if kind == "wand" then
			power = (st.wandMin + st.wandMax) / 2
		else
			power = (st.attack or 0) + (st.elementFire or 0) + (st.elementIce or 0) + (st.elementEarth or 0)
				+ (st.elementEnergy or 0) + (st.elementDeath or 0) + (st.elementHoly or 0)
		end
		local hands = (W8KIND[it.type] or kind == "bow" or kind == "crossbow") and 2 or 1
		local w = newWeapon({id = id, name = it.name, kind = kind, rodOrWand = it.type, family = FAMILY[kind], hands = hands,
			level = it.level, power = power, phys = kind ~= "wand" and (st.attack or 0) or nil, classes = set(it.classes),
			origin = "weapons800"})
		local d = w8Drop[id]
		if d and d.chance >= cfg.minDropChance then
			w.sources.drop = d
		end
		D.weapons[#D.weapons + 1] = w
	end

	for _, w in ipairs(D.weapons) do
		w.ratio = w.power / C.tier(cfg, w.kind, w.hands, math.max(w.level, 1))
		w.physRatio = w.phys and w.phys / C.tier(cfg, w.kind, w.hands, math.max(w.level, 1)) or nil
		w.obtainable = next(w.sources) ~= nil
	end
	return D
end

-- ---------------------------------------------------------------------------------------------------------------
-- the audit
-- ---------------------------------------------------------------------------------------------------------------
function C.bandOf(cfg, level)
	for i, b in ipairs(cfg.bands) do
		if level >= b[1] and level < b[2] then
			return i
		end
	end
	return level < cfg.bands[1][1] and 1 or #cfg.bands
end

function C.suits(class, w)
	local famOk = false
	for _, f in ipairs(class.families) do
		if f == w.family then
			famOk = true
		end
	end
	if not famOk then
		return false
	end
	if class.hands2 and w.hands ~= 2 then
		return false
	end
	if class.bowOnly and w.kind ~= "bow" then
		return false
	end
	if w.classes and not w.classes[class.name] then
		return false
	end
	return true
end

-- Equip access (O329): a weapon whose class list leaves out a class that is documented to use its family cannot be equipped
-- by that class ("not for your class"). Checked for every stock, equipment set and 800+ weapon with an explicit class list
-- (no list = everyone; uniques have their own equip lines, a narrower list by design). Rules: C.suits (config `lines`:
-- the families of a class, hands2 = the Berserker, bowOnly = the Beastmaster); a wand-family weapon is a wand (Elementalist)
-- or a rod (Illusionist), so one of the two suffices. Also fails when a restricted class (hands2 / bowOnly) is listed on
-- a weapon its rule excludes, which would contradict docs/CLASSES.md. Returns an array of strings.
function C.accessProblems(cfg, D)
	local out = {}
	local exceptions = cfg.accessExceptions or {}
	for _, w in ipairs(D.weapons) do
		if w.classes and w.origin ~= "unique" and not exceptions[w.id] then
			local copy = {}
			for k, v in pairs(w) do
				copy[k] = v
			end
			copy.classes = nil
			local wandOk = false -- a wand is for the Elementalist, a rod for the Illusionist: one of them is listed
			for _, l in ipairs(cfg.lines) do
				for _, class in ipairs(l.classes) do
					if C.suits(class, copy) then
						wandOk = wandOk or (w.family == "wand" and (class.name == "Elementalist" or class.name == "Illusionist")
							and w.classes[class.name] == true)
					end
				end
			end
			for _, l in ipairs(cfg.lines) do
				for _, class in ipairs(l.classes) do
					local suits, listed = C.suits(class, copy), w.classes[class.name] == true
					local split = w.family == "wand" and (class.name == "Elementalist" or class.name == "Illusionist")
					if suits and not listed and not (split and wandOk) then
						out[#out + 1] = string.format("%s %s %d (level %d, %s): the %s class list leaves out %s",
							w.kind, w.name, w.id, w.level, w.origin, class.families[1], class.name)
					elseif listed and not suits and (class.hands2 or class.bowOnly) then
						out[#out + 1] = string.format("%s %s %d (level %d, %s): lists %s, which does not use it", w.kind, w.name, w.id,
							w.level, w.origin, class.name)
					end
				end
			end
		end
	end
	return out
end

-- audit.rows[i] = {line, class, cells = {{n, best, bestRatio, list}}}; weapons that are not obtainable are counted apart
function C.audit(cfg, D)
	local A = {rows = {}, unobtainable = {}, bands = cfg.bands}
	for _, w in ipairs(D.weapons) do
		if not w.obtainable and w.origin ~= "fist" then
			A.unobtainable[#A.unobtainable + 1] = w
		end
	end
	for _, l in ipairs(cfg.lines) do
		for _, class in ipairs(l.classes) do
			local row = {line = l.line, class = class.name, cells = {}}
			for i = 1, #cfg.bands do
				row.cells[i] = {n = 0, list = {}}
			end
			for _, w in ipairs(D.weapons) do
				if w.obtainable and C.suits(class, w) then
					local cell = row.cells[C.bandOf(cfg, w.level)]
					cell.n = cell.n + 1
					cell.list[#cell.list + 1] = w
					if not cell.best or w.ratio > cell.best.ratio then
						cell.best = w
					end
				end
			end
			for i, cell in ipairs(row.cells) do
				table.sort(cell.list, function(a, b)
					if a.level ~= b.level then
						return a.level < b.level
					end
					return a.id < b.id
				end)
			end
			A.rows[#A.rows + 1] = row
		end
	end
	return A
end

-- "ZERO", "ONE", "WEAK" or nil
function C.flag(cfg, cell)
	if cell.n == 0 then
		return "ZERO"
	end
	if cell.n < cfg.minOptions then
		return "ONE"
	end
	if cell.best.ratio < cfg.minPower then
		return "WEAK"
	end
	return nil
end

function C.cellText(cfg, cell)
	if cell.n == 0 then
		return "0"
	end
	return string.format("%d/%d", cell.n, floor(cell.best.ratio * 100 + 0.5))
end

local function allowed(cfg, row, bandLabel)
	if cfg.handledElsewhere[row.line] then
		return "handled elsewhere: " .. cfg.handledElsewhere[row.line]
	end
	for _, g in ipairs(cfg.knownGaps) do
		if g[1] == row.class and g[2] == bandLabel then
			return g[3]
		end
	end
	return nil
end

-- the failures --check reports: {class, band, flag, n, best}
function C.failures(cfg, A)
	local out = {}
	for _, row in ipairs(A.rows) do
		for i, cell in ipairs(row.cells) do
			local f = C.flag(cfg, cell)
			if f and not allowed(cfg, row, cfg.bands[i][3]) then
				out[#out + 1] = {class = row.class, band = cfg.bands[i][3], flag = f, n = cell.n,
					best = cell.best and cell.best.ratio}
			end
		end
	end
	return out
end

-- ---------------------------------------------------------------------------------------------------------------
-- the physical attack the weapon spells read (O673)
-- A weapon spell of a melee class reads skill x max(20, physical attack) (data/spells/chaos/_common.lua meleeAttack): the element
-- damage of a weapon is not in it. The audit above counts attack + element ("power"), so a band whose weapons are mostly element
-- looks fine there and leaves a spell class at a fraction of the damage. This audit counts, per melee class and band, the
-- obtainable melee weapons whose physical attack alone is at least `physMin` of the tier, and the best physical share.
-- physical[i] = {n, best, bestRatio, total} (`total` = the weapons of the band the class could use, any physical share). With an
-- `origin` ("stock") only the weapons of that origin count: the stock weapons are what the Gambler's pool, the shops and the recipes offer
-- ---------------------------------------------------------------------------------------------------------------
function C.isMelee(class)
	for _, f in ipairs(class.families) do
		if f == "melee" then
			return true
		end
	end
	return false
end

function C.physAudit(cfg, D, origin)
	local rows = {}
	for _, l in ipairs(cfg.lines) do
		for _, class in ipairs(l.classes) do
			if C.isMelee(class) then
				local row = {line = l.line, class = class.name, cells = {}}
				for i = 1, #cfg.bands do
					row.cells[i] = {n = 0, total = 0}
				end
				for _, w in ipairs(D.weapons) do
					if w.obtainable and w.family == "melee" and w.physRatio and C.suits(class, w) and (not origin or w.origin == origin) then
						local cell = row.cells[C.bandOf(cfg, w.level)]
						cell.total = cell.total + 1
						if w.physRatio >= cfg.physMin then
							cell.n = cell.n + 1
						end
						if not cell.best or w.physRatio > cell.bestRatio then
							cell.best, cell.bestRatio = w, w.physRatio
						end
					end
				end
				rows[#rows + 1] = row
			end
		end
	end
	return rows
end

-- "ZERO", "ONE" or "WEAK" (the best physical share under physMin, which is only possible with no option at all): nil = fine
function C.physFlag(cfg, cell)
	if cell.n == 0 then
		return "ZERO"
	end
	if cell.n < cfg.minOptions then
		return "ONE"
	end
	return nil
end

function C.physFailures(cfg, rows)
	local out = {}
	for _, row in ipairs(rows) do
		for i, cell in ipairs(row.cells) do
			local f = C.physFlag(cfg, cell)
			if f then
				out[#out + 1] = {class = row.class, band = cfg.bands[i][3], flag = f, n = cell.n, total = cell.total,
					best = cell.bestRatio}
			end
		end
	end
	return out
end

function C.physText(cfg, rows)
	local out = {}
	local head = string.format("%-12s", "class")
	for _, b in ipairs(cfg.bands) do
		head = head .. string.format(" %11s", b[3])
	end
	out[#out + 1] = head
	for _, row in ipairs(rows) do
		local s = string.format("%-12s", row.class)
		for i, cell in ipairs(row.cells) do
			local t = string.format("%d/%d", cell.n, cell.bestRatio and floor(cell.bestRatio * 100 + 0.5) or 0)
			local f = C.physFlag(cfg, cell)
			s = s .. string.format(" %11s", t .. (f and ("!" .. f:sub(1, 1)) or ""))
		end
		out[#out + 1] = s
	end
	out[#out + 1] = ""
	out[#out + 1] = "cell = melee weapons with a physical attack of at least " .. floor(cfg.physMin * 100) .. "% of the tier / best physical attack"
	out[#out + 1] = "in % of the tier (the part a weapon spell reads); !Z zero, !O fewer than " .. cfg.minOptions .. " options"
	return table.concat(out, "\n") .. "\n"
end

function C.physMarkdown(cfg, rows)
	local head, sep = {"Class"}, {"---"}
	for _, b in ipairs(cfg.bands) do
		head[#head + 1] = b[3]
		sep[#sep + 1] = "---:"
	end
	local lines = {"| " .. table.concat(head, " | ") .. " |", "|" .. table.concat(sep, "|") .. "|"}
	for _, row in ipairs(rows) do
		local cells = {row.class}
		for i, cell in ipairs(row.cells) do
			local t = string.format("%d/%d", cell.n, cell.bestRatio and floor(cell.bestRatio * 100 + 0.5) or 0)
			if C.physFlag(cfg, cell) then
				t = "**" .. t .. "!**"
			end
			cells[#cells + 1] = t
		end
		lines[#lines + 1] = "| " .. table.concat(cells, " | ") .. " |"
	end
	return table.concat(lines, "\n") .. "\n"
end

-- ---------------------------------------------------------------------------------------------------------------
-- output
-- ---------------------------------------------------------------------------------------------------------------
function C.markdown(cfg, A)
	local head, sep = {"Class"}, {"---"}
	for _, b in ipairs(cfg.bands) do
		head[#head + 1] = b[3]
		sep[#sep + 1] = "---:"
	end
	local lines = {"| " .. table.concat(head, " | ") .. " |", "|" .. table.concat(sep, "|") .. "|"}
	for _, row in ipairs(A.rows) do
		local cells = {row.class .. (cfg.handledElsewhere[row.line] and " *" or "")}
		for i, cell in ipairs(row.cells) do
			local t = C.cellText(cfg, cell)
			local f = C.flag(cfg, cell)
			if f and not allowed(cfg, row, cfg.bands[i][3]) then
				t = "**" .. t .. "!**"
			elseif f then
				t = t .. "!"
			end
			cells[#cells + 1] = t
		end
		lines[#lines + 1] = "| " .. table.concat(cells, " | ") .. " |"
	end
	return table.concat(lines, "\n") .. "\n"
end

function C.text(cfg, A)
	local out = {}
	local w = 12
	local head = string.format("%-" .. w .. "s", "class")
	for _, b in ipairs(cfg.bands) do
		head = head .. string.format(" %11s", b[3])
	end
	out[#out + 1] = head
	for _, row in ipairs(A.rows) do
		local s = string.format("%-" .. w .. "s", row.class)
		for i, cell in ipairs(row.cells) do
			local f = C.flag(cfg, cell)
			local t = C.cellText(cfg, cell) .. (f and ("!" .. f:sub(1, 1)) or "")
			s = s .. string.format(" %11s", t)
		end
		out[#out + 1] = s
	end
	out[#out + 1] = ""
	out[#out + 1] = "cell = obtainable weapons with a required level in the band / best power in % of the tier at the band's"
	out[#out + 1] = "own level; !Z zero, !O one option, !W best option under " .. floor(cfg.minPower * 100) .. "% of the tier"
	out[#out + 1] = "(fewer than " .. cfg.minOptions .. " options is flagged)"
	return table.concat(out, "\n") .. "\n"
end

function C.list(cfg, A, only)
	local out = {}
	for _, row in ipairs(A.rows) do
		if not only or row.class == only then
			out[#out + 1] = "== " .. row.class
			for i, cell in ipairs(row.cells) do
				out[#out + 1] = string.format("  [%s] n=%d", cfg.bands[i][3], cell.n)
				for _, w in ipairs(cell.list) do
					local src = {}
					for k in pairs(w.sources) do
						src[#src + 1] = k
					end
					table.sort(src)
					out[#out + 1] = string.format("      lv %-4d %-9s %dH %-34s power %5.1f (%3d%%) %s [%s]", w.level, w.kind, w.hands,
						w.name:sub(1, 34), w.power, floor(w.ratio * 100 + 0.5), w.origin, table.concat(src, ","))
				end
			end
		end
	end
	return table.concat(out, "\n") .. "\n"
end

-- ---------------------------------------------------------------------------------------------------------------
-- weapon families (O454): sword, axe and club per class and band
-- ---------------------------------------------------------------------------------------------------------------
C.FAMILY_KINDS = {"sword", "axe", "club"}

-- rows = {class, cells = {{sword = n, axe = n, club = n, families = number with at least familyMinOptions}}} for the classes
-- of the lines that get the traits (config familyLines)
function C.familyRows(cfg, A)
	local lines = {}
	for _, l in ipairs(cfg.familyLines or {}) do
		lines[l] = true
	end
	local rows = {}
	for _, row in ipairs(A.rows) do
		if lines[row.line] then
			local out = {class = row.class, line = row.line, cells = {}}
			for i, cell in ipairs(row.cells) do
				local c = {sword = 0, axe = 0, club = 0, families = 0}
				for _, w in ipairs(cell.list) do
					if c[w.kind] ~= nil and w.family == "melee" then
						c[w.kind] = c[w.kind] + 1
					end
				end
				for _, k in ipairs(C.FAMILY_KINDS) do
					if c[k] >= cfg.familyMinOptions then
						c.families = c.families + 1
					end
				end
				out.cells[i] = c
			end
			rows[#rows + 1] = out
		end
	end
	return rows
end

local function familyGap(cfg, class, bandLabel)
	for _, g in ipairs(cfg.familyKnownGaps or {}) do
		if g[1] == class and g[2] == bandLabel then
			return g[3]
		end
	end
	return nil
end

-- the cells under familyMinFamilies that are no known gap, and the known gaps that are none: {class, band, text}
function C.familyFailures(cfg, rows)
	local out, seen = {}, {}
	for _, row in ipairs(rows) do
		for i, c in ipairs(row.cells) do
			local band = cfg.bands[i][3]
			local gap = c.families < cfg.familyMinFamilies
			local known = familyGap(cfg, row.class, band)
			if gap and not known then
				out[#out + 1] = {class = row.class, band = band, text = string.format("only %d family(ies) with %d or more weapons (%d/%d/%d sword/axe/club)",
					c.families, cfg.familyMinOptions, c.sword, c.axe, c.club)}
			elseif known and not gap then
				out[#out + 1] = {class = row.class, band = band, text = "listed in familyKnownGaps but no gap any more: remove it"}
			end
			if known then
				seen[row.class .. "|" .. band] = true
			end
		end
	end
	for _, g in ipairs(cfg.familyKnownGaps or {}) do
		if not seen[g[1] .. "|" .. g[2]] then
			out[#out + 1] = {class = g[1], band = g[2], text = "listed in familyKnownGaps but there is no such class or band"}
		end
	end
	return out
end

-- "27/12/16", with ! on a cell under the threshold and * on a known gap
function C.familyCellText(cfg, row, i)
	local c = row.cells[i]
	local t = string.format("%d/%d/%d", c.sword, c.axe, c.club)
	if c.families < cfg.familyMinFamilies then
		t = t .. (familyGap(cfg, row.class, cfg.bands[i][3]) and "*" or "!")
	end
	return t
end

function C.familyMarkdown(cfg, rows)
	local head, sep = {"Class"}, {"---"}
	for _, b in ipairs(cfg.bands) do
		head[#head + 1] = b[3]
		sep[#sep + 1] = "---:"
	end
	local lines = {"| " .. table.concat(head, " | ") .. " |", "|" .. table.concat(sep, "|") .. "|"}
	for _, row in ipairs(rows) do
		local cells = {row.class}
		for i = 1, #row.cells do
			cells[#cells + 1] = C.familyCellText(cfg, row, i)
		end
		lines[#lines + 1] = "| " .. table.concat(cells, " | ") .. " |"
	end
	return table.concat(lines, "\n") .. "\n"
end

function C.familyText(cfg, rows)
	local out = {}
	local head = string.format("%-11s", "class")
	for _, b in ipairs(cfg.bands) do
		head = head .. string.format(" %11s", b[3])
	end
	out[#out + 1] = head
	for _, row in ipairs(rows) do
		local s = string.format("%-11s", row.class)
		for i = 1, #row.cells do
			s = s .. string.format(" %11s", C.familyCellText(cfg, row, i))
		end
		out[#out + 1] = s
	end
	out[#out + 1] = ""
	out[#out + 1] = "cell = obtainable weapons in the band the class may wield: swords / axes / clubs. ! = fewer than " .. cfg.familyMinFamilies
	out[#out + 1] = "families with " .. cfg.familyMinOptions .. " or more weapons, * = the same, a known gap (familyKnownGaps)"
	return table.concat(out, "\n") .. "\n"
end

-- ---------------------------------------------------------------------------------------------------------------
-- the README block
-- ---------------------------------------------------------------------------------------------------------------
C.README = "README.md"
C.BEGIN = "<!-- weapon-coverage:begin (luajit tools/weapon_coverage.lua --write) -->"
C.END = "<!-- weapon-coverage:end -->"
C.FAM_BEGIN = "<!-- weapon-families:begin (luajit tools/weapon_coverage.lua --write) -->"
C.FAM_END = "<!-- weapon-families:end -->"
C.PHYS_BEGIN = "<!-- weapon-physical:begin (luajit tools/weapon_coverage.lua --write) -->"
C.PHYS_END = "<!-- weapon-physical:end -->"

function C.readmeBlock(cfg, A)
	return C.BEGIN .. "\n\n" .. C.markdown(cfg, A) .. "\n" .. C.END
end

local function plainFind(s, needle, init)
	return s:find(needle, init or 1, true)
end

function C.readmeReplace(text, block)
	local a = plainFind(text, C.BEGIN)
	local _, bEnd = plainFind(text, C.END, a or 1)
	if not a or not bEnd then
		return nil
	end
	return text:sub(1, a - 1) .. block .. text:sub(bEnd + 1)
end

function C.familyBlock(cfg, rows)
	return C.FAM_BEGIN .. "\n\n" .. C.familyMarkdown(cfg, rows) .. "\n" .. C.FAM_END
end

function C.familyReplace(text, block)
	local a = plainFind(text, C.FAM_BEGIN)
	local _, bEnd = plainFind(text, C.FAM_END, a or 1)
	if not a or not bEnd then
		return nil
	end
	return text:sub(1, a - 1) .. block .. text:sub(bEnd + 1)
end

function C.physBlock(cfg, rows)
	return C.PHYS_BEGIN .. "\n\n" .. C.physMarkdown(cfg, rows) .. "\n" .. C.PHYS_END
end

function C.physReplace(text, block)
	local a = plainFind(text, C.PHYS_BEGIN)
	local _, bEnd = plainFind(text, C.PHYS_END, a or 1)
	if not a or not bEnd then
		return nil
	end
	return text:sub(1, a - 1) .. block .. text:sub(bEnd + 1)
end

function C.main(args)
	local cfg = dofile("tools/weapon_coverage_config.lua")
	local D = C.load(cfg)
	local A = C.audit(cfg, D)
	local mode = args[1]
	if mode == "--md" then
		io.write(C.markdown(cfg, A))
	elseif mode == "--stock" then
		-- id, attack, element, wand min, wand max of every stock weapon of base_weapons.csv after the growth (tools/patch_stock_weapon_growth_test.py)
		for _, r in ipairs(C.stockWeapons(cfg)) do
			io.write(string.format("%s %s %s %s %s\n", r.id, r.attack, r.element, r.wmin, r.wmax))
		end
	elseif mode == "--phys" then
		io.write(C.physText(cfg, C.physAudit(cfg, D, args[2] == "stock" and "stock" or nil)))
	elseif mode == "--access" then
		local list = C.accessProblems(cfg, D)
		io.write(table.concat(list, "\n") .. (#list > 0 and "\n" or ""))
		io.write(string.format("%d weapons checked, %d access problems\n", #D.weapons, #list))
	elseif mode == "--families" then
		io.write(C.familyText(cfg, C.familyRows(cfg, A)))
	elseif mode == "--list" then
		io.write(C.list(cfg, A, args[2]))
	elseif mode == "--write" or mode == "--check" then
		local text = C.readFile(C.README)
		local new = C.readmeReplace(text, C.readmeBlock(cfg, A))
		if not new then
			io.stderr:write("server/README.md has no weapon-coverage block (markers " .. C.BEGIN .. ")\n")
			os.exit(1)
		end
		local famRows = C.familyRows(cfg, A)
		new = C.familyReplace(new, C.familyBlock(cfg, famRows))
		if not new then
			io.stderr:write("server/README.md has no weapon-families block (markers " .. C.FAM_BEGIN .. ")\n")
			os.exit(1)
		end
		local physRows = C.physAudit(cfg, D)
		new = C.physReplace(new, C.physBlock(cfg, physRows))
		if not new then
			io.stderr:write("server/README.md has no weapon-physical block (markers " .. C.PHYS_BEGIN .. ")\n")
			os.exit(1)
		end
		if mode == "--write" then
			local f = assert(io.open(C.README, "wb"))
			f:write(new)
			f:close()
			io.write("server/README.md weapon coverage, weapon families and weapon physical attack tables written\n")
			return
		end
		local bad = false
		for _, f in ipairs(C.failures(cfg, A)) do
			bad = true
			io.stderr:write(string.format("weapon coverage: %s, levels %s: %s (%d option(s)%s)\n", f.class, f.band, f.flag, f.n,
				f.best and string.format(", best %d%% of the tier", floor(f.best * 100 + 0.5)) or ""))
		end
		for _, f in ipairs(C.physFailures(cfg, physRows)) do
			bad = true
			io.stderr:write(string.format("weapon physical attack: %s, levels %s: %s (%d weapon(s) with a physical attack of %d%% of the tier or more, best %d%%)\n",
				f.class, f.band, f.flag, f.n, floor(cfg.physMin * 100), floor((f.best or 0) * 100 + 0.5)))
		end
		for _, f in ipairs(C.familyFailures(cfg, famRows)) do
			bad = true
			io.stderr:write(string.format("weapon families: %s, levels %s: %s\n", f.class, f.band, f.text))
		end
		if new ~= text then
			bad = true
			io.stderr:write("server/README.md weapon coverage, weapon families or weapon physical attack table is out of date: luajit tools/weapon_coverage.lua --write\n")
		end
		for _, n in ipairs(D.notes) do
			bad = true
			io.stderr:write("weapon coverage: " .. n .. "\n")
		end
		for _, p in ipairs(C.accessProblems(cfg, D)) do
			bad = true
			io.stderr:write("weapon access: " .. p .. "\n")
		end
		if bad then
			os.exit(1)
		end
		io.write("weapon coverage ok\n")
	else
		io.write(C.text(cfg, A))
		io.write(string.format("\n%d weapons, %d not obtainable\n", #D.weapons, #A.unobtainable))
		for _, n in ipairs(D.notes) do
			io.write("note: " .. n .. "\n")
		end
	end
end

if not WEAPON_COVERAGE_NO_MAIN then
	C.main(arg or {})
end

return C
