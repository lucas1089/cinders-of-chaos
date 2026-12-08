-- Ember Pacts (O921; pt-BR "Pactos de Brasa"): the engine glue. Rules: bargain_core.lua; numbers: bargain_config.lua;
-- tests: tests/bargain_test.lua; client: game_bargain; overview: server/README.md "Ember Pacts (O921)".
--
-- rift.lua calls (each guarded, so a server without this file plays the rift as before):
--   ChaosBargain.start(run)                 a key run opened: its state (run.bargain) and the first offer
--   ChaosBargain.kill(run, mid, tierName)   a counted kill: conditions, checkpoints, the next offer
--   ChaosBargain.guardian(run)              the (last) guardian died
--   ChaosBargain.finish(run, ok)            the run sealed (ok) or ended without it: open bargains lost
--   ChaosBargain.chest(run, r)              a finisher's chest r, before the party bonus: the won chest bargains
-- monster_tiers.lua asks ChaosBargain.barNames(creature) for the monster bar lines.
--
-- Who picks: any player of the run; the first pick wins and everyone sees it. A pick applies the buff to the run's effects
-- (rift fx: the hits read them live) and at once to the living monsters (health keeps its share, speed, rares).
-- Protocol (JSON {action, data}) on ChaosOpcodes.bargain (139):
--   server -> client  offer {c = [{k, g, b, bk, el, r, rk, fam, ck, n}], s, t, cap}   close {}
--                     panel {p = [card + h, st], cp, cps, cap, left, limit, rares}   end {}
--   client -> server  pick {k}   skip {}   query {}
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
ChaosBargainConfig = dofile("data/scripts/chaos/bargain_config.lua")
dofile("data/scripts/chaos/bargain_core.lua")
if not ChaosCraftLayerConfig then
	local ok, c = pcall(dofile, "data/lib/chaos_craftlayer_config.lua")
	ChaosCraftLayerConfig = ok and c or nil
end

ChaosBargain = ChaosBargain or {}
local X = ChaosBargain
local B = ChaosBargainCore
local OPCODE = ChaosOpcodes.bargain or 139

local function cfg()
	return ChaosBargainConfig
end

local function now()
	return os.time()
end

local function rand(a, b)
	return math.random(a, b)
end

local function send(player, action, data)
	if player then
		Chaos.send(player, OPCODE, action, data or {})
	end
end

local function members(run)
	local out = {}
	for id in pairs(run.players or {}) do
		local p = Player(id)
		if p then
			out[#out + 1] = p
		end
	end
	return out
end

local function tell(run, text, ...)
	for _, p in ipairs(members(run)) do
		p:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(p, text, ...))
	end
end

-- the run's key tier for the bargains (a Greater Rift counts as its key tier, 15)
local function tierOf(run)
	return run.key and run.key.tier or 1
end

-- the level the per-member rewards are sized at: the key tier's entry level
local function levelOf(run)
	local R = ChaosRiftCore
	if R and R.tierInfo and ChaosRiftConfig and run.key then
		local ok, t = pcall(R.tierInfo, ChaosRiftConfig, run.key.tier)
		if ok and t then
			return t.minLevel or 1
		end
	end
	return 1
end

-- rare and legendary monsters still alive in the run (the panel's "rares left")
local function raresLeft(run)
	local n = 0
	for id in pairs(run.aliveIds or {}) do
		local m = Monster(id)
		local tier = m and ChaosTierOf and ChaosTierOf(m)
		if tier == "rare" or tier == "legendary" then
			n = n + 1
		end
	end
	return n
end

function X.runOf(player)
	local RF = ChaosRift
	local run = RF and RF.runOf and RF.runOf[player:getId()]
	if run and run.bargain and run.players and run.players[player:getId()] then
		return run
	end
	return nil
end

local function panel(run, player)
	local st = run.bargain
	if not st then
		return
	end
	local R = ChaosRiftCore
	local data = B.panelPayload(cfg(), st, {left = R and R.timeLeft and R.timeLeft(run, now()) or 0, limit = run.limit,
		rares = raresLeft(run), killed = run.killed, bossAt = run.bossAt})
	if player then
		send(player, "panel", data)
		return
	end
	for _, p in ipairs(members(run)) do
		send(p, "panel", data)
	end
end
X.panel = panel

local function offer(run)
	local st = run.bargain
	local list = B.offer(cfg(), st, now(), rand)
	if not list then
		return false
	end
	local data = B.offerPayload(cfg(), st, now())
	for _, p in ipairs(members(run)) do
		send(p, "offer", data)
	end
	tell(run, cfg().messages.offered)
	return true
end

-- ------------------------------------------------------------------ the buffs on the living monsters
local function retro(run, now_, rec)
	local ids = {}
	for id in pairs(run.aliveIds or {}) do
		ids[#ids + 1] = id
	end
	for id in pairs(run.bossIds or {}) do
		ids[#ids + 1] = id
	end
	if now_.health ~= 1 or now_.speed ~= 0 then
		for _, id in ipairs(ids) do
			local m = Monster(id)
			if m then
				if now_.health ~= 1 then
					-- a share of the monster's current maximum, which already carries the spell ranks' H
					local maxH = m:getMaxHealth()
					local newMax = math.floor(maxH * now_.health)
					local share = maxH > 0 and m:getHealth() / maxH or 1
					m:setMaxHealth(newMax)
					-- O682: this engine's addHealth takes (damage type, amount); a lone number moves nothing
					local delta = math.max(1, math.floor(newMax * share)) - m:getHealth()
					if delta > 0 then
						Chaos.heal(m, delta)
					elseif delta < 0 then
						m:addHealth("physical", delta)
					end
				end
				if now_.speed ~= 0 then
					m:changeSpeed(now_.speed)
				end
			end
		end
	end
	if now_.rares > 0 then
		local turned = {}
		for id in pairs(run.aliveIds or {}) do
			if #turned >= now_.rares then
				break
			end
			local m = Monster(id)
			local husk = ChaosRift and ChaosRift.husk and ChaosRift.husk[id]
			local extra = run.extra and run.extra[id]
			if m and not husk and not extra and ChaosTierOf and ChaosTierOf(m) == "normal" and ChaosApplyTier then
				local ok = pcall(ChaosApplyTier, m, "rare")
				if ok then
					turned[#turned + 1] = id
				end
			end
		end
		B.setRares(rec, turned)
	end
end

-- ------------------------------------------------------------------ the rewards
local function pay(run, rec)
	if rec.where ~= "per" then
		tell(run, cfg().messages.chest)
		return
	end
	local partyMult = 1
	local R = ChaosRiftCore
	if R and R.party and ChaosRiftConfig then
		partyMult = R.party(ChaosRiftConfig, run.size or 1).reward
	end
	for _, p in ipairs(members(run)) do
		local n = B.memberCount(rec.reward, partyMult, rand)
		if rec.rewardKind == "essence" then
			local def = B.def(cfg(), rec.key)
			local id = B.essenceId(ChaosCraftLayerConfig, def.reward.family, levelOf(run))
			local okId = id and pcall(function() return ItemType(id):getId() end)
			if id and okId and ItemType(id):getId() ~= 0 and n > 0 then
				local left = n - (Chaos.giveItem and Chaos.giveItem(p, id, n) or 0)
				local inbox = left > 0 and p:getInbox()
				if inbox then
					inbox:addItem(id, left, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
				end
			end
		elseif rec.rewardKind == "xp" and R and R.expRatePerMinute and ChaosRiftConfig then
			local xp = math.floor(R.expRatePerMinute(ChaosRiftConfig, p:getLevel()) * rec.reward * partyMult)
			if xp > 0 then
				p:addExperience(xp, true)
			end
		end
		p:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(p, cfg().messages.paid))
	end
end

local function settle(run, list)
	for _, rec in ipairs(list or {}) do
		pay(run, rec)
	end
	return #(list or {}) > 0
end

-- ------------------------------------------------------------------ rift.lua hooks
function X.start(run)
	local c = cfg()
	if not c.enabled or not run or run.omen or not run.key then
		return
	end
	run.bargain = B.newState(c, tierOf(run), {brand = run.fx and run.fx.brand and run.fx.brand.element or nil})
	offer(run)
	panel(run)
end

function X.kill(run, mid, tierName)
	local st = run and run.bargain
	if not st or st.ended then
		return
	end
	local changed = settle(run, B.onKill(st, {tier = tierName, id = mid}))
	local res = B.onProgress(cfg(), st, run.killed or 0, run.bossAt or 1)
	changed = settle(run, res.done) or changed or #res.reached > 0
	if res.offer then
		offer(run)
	end
	-- only a change of a bargain, a checkpoint, or a kill that a counter shows goes out
	if changed or (tierName and tierName ~= "normal" and #st.taken > 0) then
		panel(run)
	end
end

function X.guardian(run)
	local st = run and run.bargain
	if not st or st.ended then
		return
	end
	settle(run, B.onGuardian(st))
	panel(run)
end

function X.finish(run, ok)
	local st = run and run.bargain
	if not st or st.ended then
		return
	end
	local lost = B.onEnd(st, ok)
	if #lost > 0 then
		tell(run, cfg().messages.lost, #lost)
	end
	for _, p in ipairs(members(run)) do
		send(p, "close")
	end
	panel(run)
	for _, p in ipairs(members(run)) do
		send(p, "end")
	end
end

-- a player left the run: its window and panel go
function X.left(player)
	send(player, "close")
	send(player, "end")
end

function X.chest(run, r)
	local st = run and run.bargain
	if not st then
		return r
	end
	return B.chest(cfg(), st, r, run.bonus and run.bonus.rarity or 0)
end

function X.barNames(creature)
	local RF = ChaosRift
	local run = RF and RF.monsterRun and RF.monsterRun[creature:getId()]
	if not run or not run.bargain or run.bargain.ended then
		return {}
	end
	return B.barNames(cfg(), run.bargain)
end

-- ------------------------------------------------------------------ the pick
function X.pick(player, key)
	local run = X.runOf(player)
	if not run or run.state ~= "running" then
		return false
	end
	local st = run.bargain
	local rec, why = B.take(cfg(), st, key, now())
	if not rec then
		if why == "full" then
			player:sendCancelMessage(Chaos.t(player, cfg().messages.full))
		elseif why == "gone" or why == "expired" then
			player:sendCancelMessage(Chaos.t(player, cfg().messages.gone))
		end
		send(player, "close")
		return false
	end
	local now_ = B.apply(cfg(), run.fx, rec)
	retro(run, now_, rec)
	for _, p in ipairs(members(run)) do
		send(p, "close")
	end
	tell(run, cfg().messages.taken, player:getName())
	panel(run)
	return true
end

-- ------------------------------------------------------------------ offers that ran out
local think = GlobalEvent("ChaosBargainThink")
function think.onThink(interval)
	local RF = ChaosRift
	local t = now()
	for _, run in pairs(RF and RF.runs or {}) do
		local st = run.bargain
		if st and st.offer and t > st.offer.expires then
			B.skip(st)
			for _, p in ipairs(members(run)) do
				send(p, "close")
			end
		end
	end
	return true
end
think:interval(5000)
think:register()

-- ------------------------------------------------------------------ protocol and login
local ext = CreatureEvent("ChaosBargainExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m then
		return
	end
	local data = type(m.data) == "table" and m.data or {}
	if m.action == "pick" and type(data.k) == "string" then
		X.pick(player, data.k)
	elseif m.action == "skip" then
		-- one member letting the cards pass closes only its own window; the offer runs out for everyone with its time
		send(player, "close")
	elseif m.action == "query" then
		local run = X.runOf(player)
		if run then
			local st = run.bargain
			if st.offer and not st.ended then
				send(player, "offer", B.offerPayload(cfg(), st, now()))
			end
			panel(run, player)
		else
			send(player, "end")
		end
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosBargainLogin")
function login.onLogin(player)
	player:registerEvent("ChaosBargainExtended")
	return true
end
login:type("login")
login:register()

return X
