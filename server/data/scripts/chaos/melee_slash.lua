-- melee_slash.lua: the engine half of the melee slashes (O878; rules: melee_slash_core.lua, sets: melee_slash_config.lua,
-- effects: data/lib/chaos_slash_fx.lua, client pair 101; tests: tests/melee_slash_test.lua; server/README.md "Melee slashes
-- (O878)"). weapon_styles.lua calls ChaosMeleeSlash.hit for a basic melee hit of a player (origin melee, not a spell's weapon
-- strike, not an extra hit of a keystone) after the weapon family has had its say, so a club's daze is known. The slash goes
-- on the target's tile at its send offset, turned from the attacker to the target. combat_fx.lua asks ChaosMeleeSlash.covers
-- before it sends the small element sprite of a melee hit. Below client pair 101 (ChaosSlashFx.ON false) nothing here runs.

if not ChaosMeleeSlashCore then
	dofile("data/scripts/chaos/melee_slash_core.lua")
end
if not ChaosSlashFx then
	pcall(dofile, "data/lib/chaos_slash_fx.lua")
end

ChaosMeleeSlash = ChaosMeleeSlash or {}
local M = ChaosMeleeSlash
local Core = ChaosMeleeSlashCore
M.state = M.state or Core.newState()

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end
M.now = M.now or nowMs

-- combat type -> element name of melee_slash_core.lua (only the types this engine defines)
M.elementOf = {}
local function map(ctype, name)
	if ctype then
		M.elementOf[ctype] = name
	end
end
map(COMBAT_PHYSICALDAMAGE, "physical")
map(COMBAT_FIREDAMAGE, "fire")
map(COMBAT_ICEDAMAGE, "ice")
map(COMBAT_ENERGYDAMAGE, "energy")
map(COMBAT_EARTHDAMAGE, "earth")
map(COMBAT_DEATHDAMAGE, "death")
map(COMBAT_HOLYDAMAGE, "holy")

function M.on()
	return ChaosSlashFx ~= nil and ChaosSlashFx.ON == true and Core.config.enabled == true
end

-- does a melee hit of this combat type get a slash, so combat_fx.lua leaves out its element sprite
function M.covers(ctype)
	return M.on() and Core.covers(Core.config, M.elementOf[ctype])
end

local function vocationId(player)
	local ok, id = pcall(function() return player:getVocation():getId() end)
	return ok and id or nil
end

-- the element of the hit: its element part, a rarity element (combat_fx.lua reads the storages), a non-physical primary
local function elementOfHit(attacker, primaryType, secondaryType, secondaryDamage)
	local secondary
	if secondaryDamage and secondaryDamage ~= 0 and secondaryType and secondaryType ~= COMBAT_NONE then
		secondary = M.elementOf[secondaryType]
	end
	if not secondary and primaryType == COMBAT_PHYSICALDAMAGE and ChaosCombatFx and ChaosCombatFx.rarityElement then
		local ok, etype = pcall(ChaosCombatFx.rarityElement, attacker)
		if ok and etype then
			secondary = M.elementOf[etype]
		end
	end
	return Core.element(M.elementOf[primaryType], secondary)
end

-- player, the creature hit, the family ("sword", "axe", "club"; nil: fists), the hit's damage and types, critical (the 8th
-- argument of onHealthChange, server src-patch 0001; nil without it). Returns true when a slash went out.
function M.hit(attacker, creature, family, primaryDamage, primaryType, secondaryDamage, secondaryType, critical)
	if not M.on() or not attacker or not creature then
		return false
	end
	if (primaryDamage or 0) == 0 and (secondaryDamage or 0) == 0 then
		return false
	end
	local cfg = Core.config
	local now = M.now()
	Core.sweep(M.state, cfg, now)
	local aid = attacker:getId()
	local FG = ChaosWeaponFamiliesGlue
	local dazed = FG ~= nil and FG.lastDaze == creature:getId()
	local ctx = {
		family = family or "fist", vocId = vocationId(attacker), crit = critical == true, daze = dazed,
		element = elementOfHit(attacker, primaryType, secondaryType, secondaryDamage),
		turn = M.state.turn[aid] or 0
	}
	local base = Core.pick(cfg, ctx)
	if not base or not Core.allow(M.state, cfg, aid, now) then
		return false
	end
	Core.nextTurn(M.state, aid)
	local from, to = attacker:getPosition(), creature:getPosition()
	local dir = Core.heading(from.x, from.y, to.x, to.y)
	local ok, sent = pcall(ChaosSlashFx.headed, to, base, dir)
	if not ok then
		print("[ChaosMeleeSlash] " .. tostring(sent))
		return false
	end
	return sent == true
end

return M
