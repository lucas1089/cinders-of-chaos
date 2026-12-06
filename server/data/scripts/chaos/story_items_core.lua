-- story_items_core.lua: the pure rules of O875 "Items with story" (server/README.md "Items with story (O875)").
-- Numbers: story_items_config.lua and the rule families of unique_passives_config.lua; engine: story_items.lua;
-- tests: tests/story_items_test.lua (LuaJIT and Lua 5.3). No engine calls here.
--
-- Vocabulary: `e` = a merged unique passive entry (ChaosUniquePassivesCore.entry), `act` = the active entries of a
-- character, `R` = the state of one character's rule uniques (S.newState), `now` in ms. Every plan returns plain numbers
-- or nil; the engine file deals the damage, always as a proc on wild monsters.
--   S.find(act, family)                     the active entry of a family
--   S.allowProc(R, now, cfg)                the strike bucket (rules.procPerSec)
--   S.healBurn(e, R, restored, level, now)  {damage, radius, targets} | nil
--   S.frostStep(e, R, pos, now, fighting)   remember the tile left; S.frostPulse(e, R, now, level, cfg) -> plan | nil
--   S.minionBurst(e, R, minionMax, level, now, cfg)   {damage, radius, targets} | nil
--   S.leechSwap(e, life, mana)              life, mana of the scripted leech after the swap
--   S.overkill(e, total, health, level)     the damage that jumps | nil
--   S.echo(e, R, origin, damage, cfg)       {damage, delayMs} on every `every`th hit | nil
--   S.corpseBlast(e, R, monsterMax, level, now)   {damage, radius, targets, elem} | nil
--   S.deathWard(e, R, dmg, health, fromMonster, now)  the damage to take (health - 1) and true | dmg, false
--   S.overhealGain / S.overhealAbsorb / S.overhealFade   the barrier
--   S.delaySplit(e, R, dmg, maxHealth, cfg) now part, per tick, ticks, tickMs
--   S.partyShare(e, dmg, guardianHealth, guardianMax)  victim's part, guardian's part
--   S.selfLess(e, dmg)                      a guardian's own monster damage
--   S.chill(e, R, targetId, elem, now)      {slow, ms} | nil
--   S.seed(text) / S.rareName(seed, lang, cfg) / S.wantsRareName(rarityKey, cfg)
--   S.marketView(stats, cfg, days)          {p, n, d} for the tooltip | nil (days: the stats window)
--   S.namePt(id, cfg)                       the pt-BR name of a rule unique | nil

ChaosStoryItemsCore = ChaosStoryItemsCore or {}
local S = ChaosStoryItemsCore

local floor, min, max = math.floor, math.min, math.max

local function cfgOf(cfg)
	return cfg or ChaosStoryItemsConfig
end

function S.newState()
	return {icd = {}, bucket = {at = -1e9, n = 0}, trail = {}, lastPos = nil, frostAt = -1e9, echoN = 0, echoWait = 0,
		barrier = 0, barrierAt = -1e9, chilled = {}, bursts = {at = -1e9, n = 0}, pending = 0}
end

function S.find(act, family)
	for _, e in ipairs(act or {}) do
		if e.family == family then
			return e
		end
	end
	return nil
end

-- true when the cooldown of `key` is over; starts it
function S.ready(R, key, now, ms)
	local last = R.icd[key]
	if last and now - last < ms then
		return false
	end
	R.icd[key] = now
	return true
end

-- the strike bucket: at most procPerSec rule strikes of one character a second
function S.allowProc(R, now, cfg)
	local b = R.bucket
	if now - b.at >= 1000 then
		b.at, b.n = now, 0
	end
	if b.n >= cfgOf(cfg).rules.procPerSec then
		return false
	end
	b.n = b.n + 1
	return true
end

local function capOf(e, level)
	return (e.capBase or 0) + (e.capPerLevel or 0) * (level or 0)
end

-- ------------------------------------------------------------------------------------------------ healburn
-- a heal that restored `restored` health: share% of it burns monsters around the character
function S.healBurn(e, R, restored, level, now)
	if not e or (restored or 0) <= 0 then
		return nil
	end
	local dmg = floor(min(restored * e.share / 100, capOf(e, level)))
	if dmg <= 0 or not S.ready(R, "healburn", now, e.icdMs) then
		return nil
	end
	return {damage = dmg, radius = e.radius, targets = e.targets}
end

-- ------------------------------------------------------------------------------------------------ frosttrail
-- the character is at pos now: when it moved while fighting, the tile it left holds frost for e.ms (the last maxTiles)
function S.frostStep(e, R, pos, now, fighting)
	if not e or not pos then
		return false
	end
	local last = R.lastPos
	R.lastPos = {x = pos.x, y = pos.y, z = pos.z}
	if not last or not fighting or (last.x == pos.x and last.y == pos.y and last.z == pos.z) then
		return false
	end
	local trail = R.trail
	for i = #trail, 1, -1 do
		local t = trail[i]
		if t.x == last.x and t.y == last.y and t.z == last.z then
			table.remove(trail, i)
		end
	end
	trail[#trail + 1] = {x = last.x, y = last.y, z = last.z, untilAt = now + e.ms}
	while #trail > e.maxTiles do
		table.remove(trail, 1)
	end
	return true
end

-- every tickMs: the tiles that still hold frost and what a monster on them takes; nil when it is not time or none is left
function S.frostPulse(e, R, now, level, cfg)
	if not e then
		return nil
	end
	local trail = R.trail
	for i = #trail, 1, -1 do
		if trail[i].untilAt <= now then
			table.remove(trail, i)
		end
	end
	if #trail == 0 or now - R.frostAt < e.tickMs then
		return nil
	end
	R.frostAt = now
	local tiles = {}
	for i, t in ipairs(trail) do
		tiles[i] = {x = t.x, y = t.y, z = t.z}
	end
	return {tiles = tiles, damage = floor(e.base + e.perLevel * (level or 0)), slow = e.slow, slowMs = e.slowMs,
		targets = cfgOf(cfg).rules.frostTargets}
end

-- ------------------------------------------------------------------------------------------------ minionburst
function S.minionBurst(e, R, minionMax, level, now, cfg)
	if not e or (minionMax or 0) <= 0 then
		return nil
	end
	local b = R.bursts
	if now - b.at >= 1000 then
		b.at, b.n = now, 0
	end
	if b.n >= cfgOf(cfg).rules.minionBurstMax or not S.ready(R, "minionburst", now, e.icdMs) then
		return nil
	end
	b.n = b.n + 1
	local dmg = floor(min(minionMax * e.pct / 100, capOf(e, level)))
	if dmg <= 0 then
		return nil
	end
	return {damage = dmg, radius = e.radius, targets = e.targets}
end

-- ------------------------------------------------------------------------------------------------ leechswap
-- the scripted leech of one hit (item_mods.lua, tenths of a percent): the life part restores ratio% of itself as mana
function S.leechSwap(e, life, mana)
	life, mana = life or 0, mana or 0
	if not e or life <= 0 then
		return life, mana
	end
	return 0, mana + life * e.ratio / 100
end

-- ------------------------------------------------------------------------------------------------ overkill
-- a hit of `total` on a monster with `health` left: the part beyond it that jumps
function S.overkill(e, total, health, level)
	if not e or not total or not health or total <= health or health < 0 then
		return nil
	end
	local over = floor(min((total - health) * e.share / 100, capOf(e, level)))
	return over > 0 and over or nil
end

-- ------------------------------------------------------------------------------------------------ echo
function S.echo(e, R, origin, damage, cfg)
	if not e or (damage or 0) <= 0 or (e.origin ~= "any" and e.origin ~= origin) then
		return nil
	end
	R.echoN = R.echoN + 1
	if R.echoN < e.every then
		return nil
	end
	R.echoN = 0
	if R.echoWait >= cfgOf(cfg).rules.echoKeep then
		return nil
	end
	local dmg = floor(damage * e.pct / 100)
	if dmg <= 0 then
		return nil
	end
	return {damage = dmg, delayMs = e.delayMs}
end

-- ------------------------------------------------------------------------------------------------ corpseblast
function S.corpseBlast(e, R, monsterMax, level, now)
	if not e or (monsterMax or 0) <= 0 then
		return nil
	end
	local dmg = floor(min(monsterMax * e.pct / 100, capOf(e, level)))
	if dmg <= 0 or not S.ready(R, "corpseblast", now, e.icdMs) then
		return nil
	end
	return {damage = dmg, radius = e.radius, targets = e.targets, elem = e.elem}
end

-- ------------------------------------------------------------------------------------------------ deathward
-- a hit of dmg on a character with `health`: a lethal monster hit leaves it at 1 health (true: drain the mana)
function S.deathWard(e, R, dmg, health, fromMonster, now)
	if not e or not fromMonster or (health or 0) <= 1 or dmg < health then
		return dmg, false
	end
	if not S.ready(R, "deathward", now, e.icdMs) then
		return dmg, false
	end
	return health - 1, true
end

-- ------------------------------------------------------------------------------------------------ overheal
local function barrierCap(e, maxHealth, cfg)
	return maxHealth * min(e.cap, cfgOf(cfg).rules.barrierHardCap) / 100
end

-- a heal of `heal` on a character at `health` of `maxHealth`: share% of the part beyond the maximum joins the barrier
function S.overhealGain(e, R, heal, health, maxHealth, now, cfg)
	if not e or (heal or 0) <= 0 or (maxHealth or 0) <= 0 then
		return 0
	end
	local over = heal - max(0, maxHealth - health)
	if over <= 0 then
		return 0
	end
	local before = R.barrier
	R.barrier = min(barrierCap(e, maxHealth, cfg), R.barrier + over * e.share / 100)
	if R.barrier > before then
		R.barrierAt = now
	end
	return R.barrier - before
end

-- a monster hit of dmg: what the barrier takes; returns the damage left and the absorbed part
function S.overhealAbsorb(e, R, dmg)
	if not e or R.barrier <= 0 or dmg <= 0 then
		return dmg, 0
	end
	local a = min(R.barrier, dmg)
	R.barrier = R.barrier - a
	return dmg - floor(a), floor(a)
end

-- the barrier fades decayPct% of its cap a second once decayAfterMs have passed since it grew; dtMs since the last call
function S.overhealFade(e, R, maxHealth, now, dtMs, cfg)
	if R.barrier <= 0 then
		return
	end
	if not e then
		R.barrier = 0
		return
	end
	R.barrier = min(R.barrier, barrierCap(e, maxHealth, cfg))
	if now - R.barrierAt >= e.decayAfterMs then
		R.barrier = max(0, R.barrier - barrierCap(e, maxHealth, cfg) * e.decayPct / 100 * dtMs / 1000)
	end
end

-- ------------------------------------------------------------------------------------------------ delay
-- a monster hit of dmg: the part taken now, the part of each tick, the ticks and their spacing. R.pending is the delayed
-- damage still waiting (the engine lowers it as ticks land); over delayMaxPct of the maximum health the hit lands whole.
function S.delaySplit(e, R, dmg, maxHealth, cfg)
	if not e or dmg <= 0 then
		return dmg, 0, 0, 0
	end
	local later = floor(dmg * e.share / 100)
	local room = max(0, maxHealth * cfgOf(cfg).rules.delayMaxPct / 100 - R.pending)
	later = min(later, floor(room))
	local per = e.ticks > 0 and floor(later / e.ticks) or 0
	if per <= 0 then
		return dmg, 0, 0, 0
	end
	later = per * e.ticks
	R.pending = R.pending + later
	return dmg - later, per, e.ticks, e.tickMs
end

-- ------------------------------------------------------------------------------------------------ sharepain
-- a monster hit of dmg on a party member: what the member keeps and what the guardian takes (only health above its
-- minHealth% counts)
function S.partyShare(e, dmg, guardianHealth, guardianMax)
	if not e or dmg <= 0 or (guardianMax or 0) <= 0 then
		return dmg, 0
	end
	local room = max(0, guardianHealth - guardianMax * e.minHealth / 100)
	local part = min(floor(dmg * e.share / 100), floor(room))
	if part <= 0 then
		return dmg, 0
	end
	return dmg - part, part
end

function S.selfLess(e, dmg)
	if not e or dmg <= 0 then
		return dmg
	end
	return floor(dmg * (1 - e.selfLess / 100) + 0.5)
end

-- ------------------------------------------------------------------------------------------------ chillfire
function S.chill(e, R, targetId, elem, now)
	if not e or elem ~= "fire" or not targetId then
		return nil
	end
	local last = R.chilled[targetId]
	if last and now - last < e.icdMs then
		return nil
	end
	local n = 0
	for id, at in pairs(R.chilled) do
		if now - at >= e.icdMs then
			R.chilled[id] = nil
		else
			n = n + 1
		end
	end
	if n >= 64 then
		return nil
	end
	R.chilled[targetId] = now
	return {slow = e.slow, ms = e.ms}
end

-- ------------------------------------------------------------------------------------------------ rare names
-- a stable number of a text (the same in Lua 5.1, LuaJIT and Lua 5.3: every step stays under 2^53)
function S.seed(text)
	local h = 5381
	text = tostring(text or "")
	for i = 1, #text do
		h = (h * 33 + text:byte(i)) % 2147483647
	end
	return h
end

function S.wantsRareName(rarityKey, cfg)
	return rarityKey ~= nil and cfgOf(cfg).rareNames.rarities[rarityKey] == true
end

-- the two-word name of a seed: English "Prefix Suffix", pt-BR "Suffix prefix-agreeing" (lang "pt-BR" / "pt")
function S.rareName(seed, lang, cfg)
	local rn = cfgOf(cfg).rareNames
	seed = floor(tonumber(seed) or 0)
	local np, ns = #rn.prefixes, #rn.suffixes
	local p = rn.prefixes[seed % np + 1]
	local s = rn.suffixes[floor(seed / np) % ns + 1]
	if lang == "pt-BR" or lang == "pt" then
		return s.pt .. " " .. (s.g == "f" and p.f or p.m)
	end
	return p.en .. " " .. s.en
end

-- ------------------------------------------------------------------------------------------------ market median
-- the market history stats of a key (market_history_core.lua H.stats) -> what the tooltip shows, or nil
function S.marketView(stats, cfg, days)
	local m = cfgOf(cfg).market
	if type(stats) ~= "table" then
		return nil
	end
	local p, n = tonumber(stats.median7), tonumber(stats.n7) or 0
	if not p or p <= 0 or p > m.maxPrice or n < m.minSales then
		return nil
	end
	return {p = floor(p), n = floor(n), d = floor(tonumber(days) or 7)}
end

function S.namePt(id, cfg)
	return cfgOf(cfg).names[id]
end

return S
