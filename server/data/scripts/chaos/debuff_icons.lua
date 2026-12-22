-- Debuff icons under the monsters' health bars (O944): the engine glue. Rules: debuff_icons_core.lua; numbers:
-- debuff_icons_config.lua; client: game_debufficons. server/README.md "Debuff icons (O944)".
-- Extended opcode ChaosOpcodes.debuffIcons (185), JSON {action, data}:
--   client -> server  hello {on = 1 | 0}   "tell me the debuffs of the monsters near me" / "stop" (the client's option)
--   server -> client  cfg {on, k}          the answer to hello: k = the kind names in index order
--                     d {l = {monster id, {kind, ms left, stacks, own, ...}, ...}}   what changed ({} = nothing any more)
-- Only a player whose client said hello gets messages (an older client and the Unity client get none). Every cfg.scanMs
-- the monsters within cfg.viewX x cfg.viewY of each watcher are read once (shared by the watchers of one scan) and each
-- watcher gets only its changes, cfg.perMessage monsters a message (Chaos.send cuts a message over 8192 bytes). No watcher:
-- the scan does nothing. Hooks: monster_defence.lua (the owner of a damage tick, K.noteTick), item_mods.lua (the gear
-- ailment stacks, K.mark). Lua 5.1 / LuaJIT.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/debuff_icons_core.lua")

local K = ChaosDebuffIcons
local cfg = dofile("data/scripts/chaos/debuff_icons_config.lua")
local OPCODE = ChaosOpcodes.debuffIcons or cfg.opcode
local st = K.state or K.new(cfg)
K.state = st

local watchers = {}   -- player id -> known {monster id -> {sig, ends}}
local watching = 0
local condRows        -- {{type, kind}} resolved once
local newRows         -- K.newSpellRows of the new spells' debuffs, kept once a line config is loaded (an empty list is asked again)
local newBySpell      -- spell id -> its row
local scans = 0
local beforeCast = {} -- player id -> remaining ticks by monster before the synchronous cast

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end
K.nowMs = nowMs

local function rows()
	if not condRows then
		condRows = {}
		for _, c in ipairs(cfg.conditions) do
			local ctype = rawget(_G, c[1])
			if ctype then
				condRows[#condRows + 1] = {ctype, c[2]}
			end
		end
	end
	return condRows
end

local function unwatch(id)
	if watchers[id] then
		watchers[id] = nil
		watching = math.max(0, watching - 1)
	end
end

-- the hooks: a Chaos system that knows a debuff's owner and stacks, and the owner of a damage over time tick
function K.markCreature(id, kind, ms, src, stacks)
	return K.mark(st, id, kind, ms, src, stacks, nowMs())
end

local combatKind = {}
function K.noteTick(creature, attacker, primaryType, origin)
	if watching == 0 or not attacker or not creature then
		return
	end
	local tick = origin == ORIGIN_CONDITION
	if not tick and origin == ORIGIN_SPELL and ChaosDot and ChaosDot.flagged then
		tick = ChaosDot.flagged(attacker, creature)
	end
	if not tick or not creature:isMonster() then
		return
	end
	local kind = combatKind[primaryType]
	if kind == nil then
		kind = K.kindOfCombat(cfg, _G, primaryType) or false
		combatKind[primaryType] = kind
	end
	if not kind then
		return
	end
	local owner = attacker
	if not owner:isPlayer() then
		local master = owner:getMaster()
		owner = master and master:isPlayer() and master or nil
	end
	if owner then
		K.noteOwner(st, creature:getId(), kind, owner:getId(), nowMs())
	end
end

local function newSpellRows()
	if not newRows then
		local N = rawget(_G, "ChaosNewSpells")
		local list = (N and N.ofKind and N.subOf and rawget(_G, "CONDITION_ATTRIBUTES"))
			and K.newSpellRows(cfg, N.ofKind("debuff"), N.subOf) or {}
		if #list == 0 then
			return list -- no line loaded yet: asked again next scan, never kept empty
		end
		newRows, newBySpell = list, {}
		for _, r in ipairs(list) do
			newBySpell[r[3]] = r
		end
	end
	return newRows
end

local function conditionsOf(creature)
	local out = {}
	for _, r in ipairs(newSpellRows()) do
		local c = creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, r[1])
		if c then
			local ticks = c:getTicks() or 0
			for _, kind in ipairs(r[2]) do
				out[#out + 1] = {kind, ticks}
			end
		end
	end
	for _, r in ipairs(rows()) do
		local c = creature:getCondition(r[1])
		if not c and creature:hasCondition(r[1]) then
			out[#out + 1] = {r[2], 0}
		elseif c then
			out[#out + 1] = {r[2], c:getTicks() or 0}
		end
	end
	return out
end

-- A successful application can renew a timer before its first tick. Only the spell knows
-- which monster it actually hit in that case, since getTicks() is unchanged.
function K.applied(player, target, spellId, ms)
	if watching == 0 or not target:isMonster() then return end
	newSpellRows()
	local row = newBySpell and newBySpell[spellId]
	if row then
		local now = nowMs()
		for _, kind in ipairs(row[2]) do
			K.mark(st, target:getId(), kind, ms, player:getId(), 0, now)
		end
	end
end

-- Fallback for casts without a direct application hook: after the cast (the cast event of engine patch 0008, ChaosSpellEvents, one Lua state for
-- every interface) the monsters round the caster that now hold a fresh timer of that spell are marked as the caster's, so its
-- icon is bright for it even on a monster nobody hit yet (the condition itself names no caster)
local function visitTimers(player, spellId, before, snapshot)
	if watching == 0 or not player or not spellId then
		return 0
	end
	newSpellRows()
	local r = newBySpell and newBySpell[spellId]
	if not r then
		return 0
	end
	local now, n = nowMs(), 0
	local list = Game.getSpectators(player:getPosition(), false, false, cfg.viewX, cfg.viewX, cfg.viewY, cfg.viewY)
	for _, c in ipairs(list) do
		if c:isMonster() then
			local cond = c:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, r[1])
			local ticks = cond and cond:getTicks() or 0
			if snapshot then
				if ticks > 0 then snapshot[c:getId()] = ticks end
			elseif ticks > (before and before[c:getId()] or 0) and K.freshTimer(ticks, r[4]) then
				for _, kind in ipairs(r[2]) do
					K.mark(st, c:getId(), kind, ticks, player:getId(), 0, now)
				end
				n = n + 1
			end
		end
	end
	return n
end
function K.noteNewSpellCast(player, spellId)
	local pid = player and player:getId()
	local before = pid and beforeCast[pid]
	if pid then beforeCast[pid] = nil end
	return visitTimers(player, spellId, before and before.id == spellId and before.ticks or nil)
end
if not (rawget(_G, "ChaosSpellEvents") and ChaosSpellEvents.set) then
	pcall(dofile, "data/lib/chaos_spell_events.lua")
end
local SE = rawget(_G, "ChaosSpellEvents")
if SE and SE.set then
	SE.set("precast", "debuff_icons_owner", function(player, _, id)
		local pid = player:getId()
		beforeCast[pid] = nil -- a cancelled cast has no post-cast event
		if watching == 0 then return end
		newSpellRows()
		if newBySpell and newBySpell[id] then
			local snapshot = {}
			visitTimers(player, id, nil, snapshot)
			beforeCast[pid] = {id = id, ticks = snapshot}
		end
	end)
	SE.set("cast", "debuff_icons_owner", function(player, _, id)
		K.noteNewSpellCast(player, id)
	end)
end

local function statusMarksOf(id)
	local S = rawget(_G, "ChaosStatusVfx")
	return S and S.marks and S.marks[id] or nil
end

-- the monster's most recent attacker (its damage map), the owner of a debuff no hook named
local function lastAttacker(creature)
	local okMap, map = pcall(creature.getDamageMap, creature)
	if not okMap or type(map) ~= "table" then
		return 0
	end
	local best, bestAt = 0, -1
	for cid, v in pairs(map) do
		local at = type(v) == "table" and tonumber(v.ticks) or 0
		if at > bestAt then
			best, bestAt = cid, at
		end
	end
	local c = best ~= 0 and Creature(best) or nil
	if c and not c:isPlayer() then
		local master = c:getMaster()
		return master and master:isPlayer() and master:getId() or 0
	end
	return best
end

local function scanOnce()
	local now = nowMs()
	local cache = {}  -- monster id -> {entries, fallback}
	for pid, known in pairs(watchers) do
		local player = Player(pid)
		if not player then
			unwatch(pid)
		else
			local visible = {}
			local list = Game.getSpectators(player:getPosition(), false, false, cfg.viewX, cfg.viewX, cfg.viewY, cfg.viewY)
			for _, c in ipairs(list) do
				if c:isMonster() then
					local id = c:getId()
					local e = cache[id]
					if e == nil then
						local ok, entries = pcall(function()
							return K.collect(st, id, now, conditionsOf(c), statusMarksOf(id))
						end)
						e = {entries = ok and entries or {}, fallback = 0}
						if #e.entries > 0 and K.needsFallback(e.entries) then
							e.fallback = lastAttacker(c)
						end
						cache[id] = e
					end
					if #e.entries > 0 then
						visible[id] = K.view(st, e.entries, pid, e.fallback)
					end
				end
			end
			local changed = K.changes(st, known, visible, now)
			if #changed > 0 then
				for _, part in ipairs(K.batches(changed, cfg.perMessage)) do
					Chaos.send(player, OPCODE, "d", {l = part})
				end
			end
		end
	end
	scans = scans + 1
	if scans % 20 == 0 then
		K.prune(st, now)
	end
end

local think = GlobalEvent("ChaosDebuffIconsScan")
function think.onThink(interval)
	if watching > 0 then
		local ok, err = pcall(scanOnce)
		if not ok then
			print("[ChaosDebuffIcons] scan: " .. tostring(err))
		end
	elseif st.count > 0 then
		K.prune(st, nowMs())
	end
	return true
end
think:interval(cfg.scanMs)
think:register()

local login = CreatureEvent("ChaosDebuffIconsLogin")
function login.onLogin(player)
	player:registerEvent("ChaosDebuffIconsExtended")
	player:registerEvent("ChaosDebuffIconsLogout")
	unwatch(player:getId())
	return true
end
login:register()

local logout = CreatureEvent("ChaosDebuffIconsLogout")
function logout.onLogout(player)
	beforeCast[player:getId()] = nil
	unwatch(player:getId())
	return true
end
logout:register()

local ext = CreatureEvent("ChaosDebuffIconsExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or msg.action ~= "hello" then
		return
	end
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "debufficons.hello", 100) then
		return
	end
	local id = player:getId()
	local want = type(msg.data) == "table" and msg.data.on == 1
	unwatch(id)
	if want then
		watchers[id] = {}
		watching = watching + 1
	end
	Chaos.send(player, OPCODE, "cfg", K.hello(cfg, want))
end
ext:type("extendedopcode")
ext:register()

-- tests read these
K.watchersOf = function() return watchers, watching end
K.scanOnce = scanOnce
