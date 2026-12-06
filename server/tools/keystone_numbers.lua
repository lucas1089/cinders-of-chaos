-- keystone_numbers.lua: the facts of the passive tree keystones that server/tools/keystone_model.py reads (O873 item 3).
-- Run from server/:  luajit tools/keystone_numbers.lua   (lua5.3 gives the same lines)
--
-- Prints tab separated lines, sorted:
--   hold <class key> <flag>          a class may hold the keystone flag (passivetree_data.lua: the node's class list `c`
--                                    and the variant of the class's keystone key, ChaosClasses.keystoneKey)
--   src <flag> <file>               the config file that holds the keystone's numbers (the lever of a balance change)
--   num <flag> <key> <value>         a number of the keystone's config (a named number one level down: key.sub) (archetypes_config.lua with round 4,
--                                    section_keystones_config.lua, class_keystones_config.lua, class_tree.lua fx, the cfg block
--                                    of passivetree_keystones.lua, snares_config.lua keystone, vigils_config.lua keystone / tithe)
-- Nothing here is a balance number of its own: the model holds its assumptions in keystone_balance_config.lua.

local function readFile(path)
	local f = assert(io.open(path, "r"))
	local s = f:read("*a")
	f:close()
	return s
end

dofile("data/scripts/chaos/passivetree_data.lua")
dofile("data/scripts/chaos/archetypes_config.lua")
dofile("data/scripts/chaos/section_keystones_config.lua")
dofile("data/scripts/chaos/class_keystones_config.lua")
dofile("data/scripts/chaos/class_tree.lua")
dofile("data/scripts/chaos/snares_config.lua")
dofile("data/scripts/chaos/vigils_config.lua")

-- the 21 class keys and the variant key each reads on the keystone nodes (classes.lua KEYSTONE_KEY, else the class key)
local CLASSES = {"warrior", "juggernaut", "berserker", "ranger", "deadeye", "beastmaster", "mystic", "elementalist",
	"illusionist", "thief", "ninja", "samurai", "necromancer", "lich", "bonelord", "monk", "shadowfist", "ironsage",
	"templar", "inquisitor", "sentinel"}
local VARIANT = {warrior = "knight", ranger = "paladin", mystic = "sorcerer", elementalist = "sorcerer"}

local function isKeystone(key)
	return type(key) == "string" and (key:match("^ks%u") or key:match("^ar%u")) ~= nil
end

local out = {}
local function emit(line)
	out[#out + 1] = line
end

local seen = {}
for _, cls in ipairs(CLASSES) do
	local vkey = VARIANT[cls] or cls
	for _, node in pairs(ChaosPassiveTreeData.nodes) do
		if not node.c or node.c[cls] then
			local stats = (node.v and node.v[vkey]) or node.s
			for key in pairs(stats or {}) do
				if isKeystone(key) and not seen[cls .. "\t" .. key] then
					seen[cls .. "\t" .. key] = true
					emit("hold\t" .. cls .. "\t" .. key)
				end
			end
		end
	end
end

local srcSeen = {}
local function numbers(flag, t, file)
	if file and not srcSeen[flag] then
		srcSeen[flag] = true
		emit("src\t" .. flag .. "\t" .. file)
	end
	for key, value in pairs(t or {}) do
		if type(value) == "number" then
			emit(string.format("num\t%s\t%s\t%.10g", flag, key, value))
		elseif type(value) == "table" then
			-- one level of named numbers (ksGraveCovenant classMinionHit.bonelord)
			for sub, x in pairs(value) do
				if type(sub) == "string" and type(x) == "number" then
					emit(string.format("num\t%s\t%s.%s\t%.10g", flag, key, sub, x))
				end
			end
		end
	end
end

-- round 4 lives in its own file and is merged into ChaosArchetypesConfig (archetypes_config.lua dofiles it)
local ROUND4 = {arMomentum = true, arAttunement = true, arOpenWounds = true}
for flag, t in pairs(ChaosArchetypesConfig) do
	if isKeystone(flag) and type(t) == "table" then
		numbers(flag, t, ROUND4[flag] and "data/scripts/chaos/round4_keystones_config.lua" or "data/scripts/chaos/archetypes_config.lua")
	end
end
for flag, t in pairs(ChaosSectionKeystonesConfig) do
	numbers(flag, t, "data/scripts/chaos/section_keystones_config.lua")
end
for flag, t in pairs(ChaosClassKeystonesConfig) do
	if isKeystone(flag) then
		numbers(flag, t, "data/scripts/chaos/class_keystones_config.lua")
	end
end
for flag, t in pairs(ChaosClassTree.fx) do
	if isKeystone(flag) then
		numbers(flag, t, "data/scripts/chaos/class_tree.lua")
	end
end
numbers("arSnarewright", ChaosSnaresConfig.keystone, "data/scripts/chaos/snares_config.lua")
numbers("arVigils", ChaosVigilsConfig.keystone, "data/scripts/chaos/vigils_config.lua")
numbers("arIronTithe", ChaosVigilsConfig.tithe, "data/scripts/chaos/vigils_config.lua")

-- passivetree_keystones.lua keeps its numbers in a local table; it needs the engine to load, so the block is read as text
local CFG_FLAG = {cleave = "ksCleavingArc", bulwark = "ksBulwark", ricochet = "ksRicochet", deadeye = "ksDeadeye",
	echo = "ksArcaneEcho", overload = "ksOverload", overgrowth = "ksOvergrowth", thorns = "ksThorns",
	phantasm = "ksSharedPhantasm", inspire = "ksInspiringIllusion"}
local text = readFile("data/scripts/chaos/passivetree_keystones.lua")
local block = assert(text:match("\nlocal cfg = (%b{})"), "passivetree_keystones.lua: no cfg block")
local cfg = assert((loadstring or load)("return " .. block))()
for name, t in pairs(cfg) do
	numbers(assert(CFG_FLAG[name], "passivetree_keystones.lua cfg: unknown entry " .. name), t,
		"data/scripts/chaos/passivetree_keystones.lua")
end

table.sort(out)
for _, line in ipairs(out) do
	print(line)
end
