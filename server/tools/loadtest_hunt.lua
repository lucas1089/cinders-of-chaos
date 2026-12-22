-- TEST ONLY: never ship this file. It is not under server/data, so install_all.py never copies it.
-- Hunting for the load-test bots of server/tools/loadtest.py (run --hunt): the bots cannot pick a monster themselves
-- (they do not parse the map description), so this script does it on the server side:
--   * every bot (a character named "Loadbot ...") without a target gets the nearest monster within 5 tiles on its
--     floor as its attack target (Creature:setTarget, as the client's attack does); with chase on (--hunt) the bot
--     walks to it, and its random steps keep the hunt moving over the area;
--   * the bots never die: a bot below half health is set back to full at its check, and onPrepareDeath refuses a
--     death and sets the bot to full health. A lethal hit runs every prepare-death event of the Chaos systems (about
--     19, the death recap's among them): a cost a real player pays once per death. A bot left at 1 health would pay
--     it at every hit (measured: about 150 a second at 300 bots, game loop tasks up to 300 ms), so keep the bots
--     healed and in areas of their level (loadtest.py setup --spread, --area-level). Note: the base server's
--     creature:addHealth takes (type, value), so the script uses creature:setHealth;
--   * the casting bots of run --classes (docs/BETA_READINESS.md B5): at login a bot with an empty weapon hand gets the
--     hand weapons of its class's starter kit (newplayer_config.lua, ChaosNewPlayer.kitFor: wieldable by the class from
--     level 1, the weapon type its weapon lines need; setup writes lastlogin, so the kit itself never comes). At its
--     check a bot gets its mana back to full and faces its target (the wave spells go where the caster looks). Without
--     the three the bots' spells fail on the server and the test makes less load than players do;
--   * the bots are checked in 4 groups, one group every 500 ms (every bot once in 2 s), so the script itself is a few
--     small tasks and no stall; one console line a minute:
--     [loadtest-hunt] t=<unix time> bots=<n> fighting=<n> armed=<n> faced=<n> mana_used=<n>
--     armed: online bots with a weapon in a hand; faced: turns to the target in that minute; mana_used: the mana given
--     back in that minute: what the bots' spells cost, less their regeneration (a refused spell costs none).
--     Before it, the last two of each online bot: [loadtest-hunt-bots] t=<unix time> <Aaa>=<faced>/<mana_used> ...
-- Use: copy to <server>/data/scripts/zz_loadtest_hunt.lua with the probe (loadtest_probe.lua), restart, run the load
-- test with --hunt, then DELETE both copies and restart again.
local PREFIX = "Loadbot "
local GROUPS = 4
local STEP_MS = 500
local RANGE = 5
local HANDS = {left = CONST_SLOT_LEFT, right = CONST_SLOT_RIGHT}

local bots = {} -- player id -> true

local function isBot(player)
	return player:getName():sub(1, #PREFIX) == PREFIX
end

-- the hand weapons of the class's starter kit into the empty hands; returns how many were put on
local function arm(player)
	if not (ChaosNewPlayer and ChaosNewPlayer.kitFor) then
		if not Chaos then
			dofile("data/scripts/chaos/chaos_constants.lua")
		end
		dofile("data/scripts/chaos/newplayer_core.lua")
	end
	local NP = ChaosNewPlayer
	local kit = NP.kitFor(player:getVocation():getId())
	if not kit then
		return 0
	end
	-- the engine takes a sword in the shield hand only while the dual-wield storage is set (newplayer.lua giveWearable)
	if ChaosClasses and ChaosClasses.syncDualWield then
		ChaosClasses.syncDualWield(player)
	end
	local put = 0
	for _, e in ipairs(kit.equip) do
		local slot = HANDS[e.slot]
		if slot and e.id and not player:getSlotItem(slot) then
			local id = NP.equipFor(e, player:getLevel())
			if player:addItem(id, 1, false, 1, slot) then
				put = put + 1
			end
		end
	end
	return put
end

local function armed(player)
	return player:getSlotItem(CONST_SLOT_LEFT) ~= nil or player:getSlotItem(CONST_SLOT_RIGHT) ~= nil
end

-- the direction from a to b along the longer axis (the four directions a wave spell uses)
local function directionTo(a, b)
	local dx, dy = b.x - a.x, b.y - a.y
	if dx == 0 and dy == 0 then
		return nil
	end
	if math.abs(dx) >= math.abs(dy) then
		return dx > 0 and DIRECTION_EAST or DIRECTION_WEST
	end
	return dy > 0 and DIRECTION_SOUTH or DIRECTION_NORTH
end

local noDeath = CreatureEvent("LoadTestHuntNoDeath")
function noDeath.onPrepareDeath(creature, killer)
	creature:setHealth(creature:getMaxHealth())
	return false
end
noDeath:register()

local login = CreatureEvent("LoadTestHuntLogin")
function login.onLogin(player)
	if isBot(player) then
		player:registerEvent("LoadTestHuntNoDeath")
		bots[player:getId()] = true
		arm(player)
	end
	return true
end
login:register()

local function nearestMonster(player)
	local pos = player:getPosition()
	local best, bestDist
	for _, c in ipairs(Game.getSpectators(pos, false, false, RANGE, RANGE, RANGE, RANGE)) do
		if c:isMonster() and not c:getMaster() and c:getHealth() > 0 then
			local p = c:getPosition()
			local d = math.max(math.abs(p.x - pos.x), math.abs(p.y - pos.y))
			if not bestDist or d < bestDist then
				best, bestDist = c, d
			end
		end
	end
	return best
end

local stats = {group = 0, since = 0, faced = 0, manaUsed = 0, faces = {}, mana = {}}

local function step()
	local g = stats.group
	stats.group = (g + 1) % GROUPS
	for id in pairs(bots) do
		if id % GROUPS == g then
			local player = Player(id)
			if not player then
				bots[id] = nil
			else
				if player:getHealth() * 2 < player:getMaxHealth() then
					player:setHealth(player:getMaxHealth())
				end
				local missing = player:getMaxMana() - player:getMana()
				if missing > 0 then
					player:addMana(missing)
					stats.manaUsed = stats.manaUsed + missing
					stats.mana[id] = (stats.mana[id] or 0) + missing
				end
				local target = player:getTarget()
				if not target then
					target = nearestMonster(player)
					if target then
						player:setTarget(target)
					end
				end
				if target then
					local dir = directionTo(player:getPosition(), target:getPosition())
					if dir and dir ~= player:getDirection() then
						player:setDirection(dir)
						stats.faced = stats.faced + 1
						stats.faces[id] = (stats.faces[id] or 0) + 1
					end
				end
			end
		end
	end
	if os.time() - stats.since >= 60 then
		local n, fighting, withWeapon, each = 0, 0, 0, {}
		for id in pairs(bots) do
			local player = Player(id)
			if player then
				n = n + 1
				if player:getTarget() then
					fighting = fighting + 1
				end
				if armed(player) then
					withWeapon = withWeapon + 1
				end
				each[n] = string.format("%s=%d/%d", player:getName():sub(#PREFIX + 1), stats.faces[id] or 0, stats.mana[id] or 0)
			end
		end
		if n > 0 then
			print(string.format("[loadtest-hunt-bots] t=%d %s", os.time(), table.concat(each, " ")))
		end
		print(string.format("[loadtest-hunt] t=%d bots=%d fighting=%d armed=%d faced=%d mana_used=%d", os.time(), n,
			fighting, withWeapon, stats.faced, stats.manaUsed))
		io.stdout:flush() -- a console that goes to a file: tools/ci/loadtest_live.py waits for this line
		stats.since, stats.faced, stats.manaUsed, stats.faces, stats.mana = os.time(), 0, 0, {}, {}
	end
	addEvent(step, STEP_MS)
end

local start = GlobalEvent("ChaosLoadTestHunt")
function start.onStartup()
	stats.since = os.time()
	addEvent(step, STEP_MS)
	print("[loadtest-hunt] running (TEST ONLY, remove data/scripts/zz_loadtest_hunt.lua before going live)")
	return true
end
start:register()
