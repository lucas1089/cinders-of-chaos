-- Combat feel (O872, server/README.md "Combat feel (O872)"): the killing hit of a player on a monster, for the free element
-- death every monster gets (client game_killdissolve). No event of its own: combat_fx.lua (its read-only health change event
-- on whatever a player attacks) calls ChaosCombatFeel.noteHit, cosmetics.lua (the one death hook of monsters) calls
-- ChaosCombatFeel.take and ChaosCombatFeel.decorate when it sends the kill message ("kdis" on the cosmetics opcode 225; no
-- new opcode). Rules: combat_feel_core.lua, numbers: combat_feel_config.lua. Visual only: nothing here changes the game.
-- Lua 5.1 / LuaJIT and 5.3.

if not ChaosCombatFeelCore then
	dofile("data/scripts/chaos/combat_feel_core.lua")
end

ChaosCombatFeel = ChaosCombatFeel or {}
local M = ChaosCombatFeel
local K = ChaosCombatFeelCore
M.config = M.config or dofile("data/scripts/chaos/combat_feel_config.lua")
M.state = M.state or K.newState()

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

-- a hit of a player on a monster (combat_fx.lua M.onHit, before the engine takes the health off)
function M.noteHit(creature, attacker, pd, pt, sd, st)
	local cfg = M.config
	if not cfg.enabled or not creature or not attacker then
		return false
	end
	if not creature.isMonster or not creature:isMonster() then
		return false
	end
	local element, damage = K.hitOf(pd, pt, sd, st)
	if not element then
		return false
	end
	return K.note(cfg, M.state, creature:getId(), attacker:getId(), element, damage, creature:getHealth(),
		creature:getMaxHealth(), nowMs())
end

-- the note of the killing blow (cosmetics.lua at the death), nil when the killer's hit is not known
function M.take(creature, killer)
	if not M.config.enabled or not creature or not killer then
		return nil
	end
	return K.take(M.config, M.state, creature:getId(), killer:getId(), nowMs())
end

function M.decorate(msg, note, killerId, free)
	return K.decorate(M.config, msg, note, killerId, free, ChaosVfx)
end

function M.modeOf(note)
	local cos = ChaosCosmeticsConfig
	return K.modeOf(M.config, note and note.e, cos and cos.dissolve and cos.dissolve.modes or nil)
end
