-- pvp_optin_core.lua: pure logic of PvP by choice (O986; engine file pvp_optin.lua, numbers pvp_optin_config.lua,
-- tests tests/pvp_optin_test.lua). No engine call here.
--
--   K.isOn(value)                       the stored flag (storage +0) -> boolean; only 1 is on (the default is off)
--   K.blocks(cfg, ctx)                  nil when the opt-in has no objection to a player hitting a player, else the
--                                       refusal key ("self_off" / "target_off"). ctx {attackerOn, targetOn, place, atWar}:
--                                       place = both sides stand in a PvP place (arena, battleground, siege, pvp zone,
--                                       ChaosBlessings.pvpPlace) and atWar = the two guilds are at war: those keep their
--                                       own rules, the opt-in has no say. enabled = false: never an objection.
--   K.request(cfg, st, want, now, ctx)  the player asks for on (true) or off (false). st {on, changedAt, pending}
--                                       (pending {want, at}); ctx {level, protectionLevel, inFight, pzLocked, pvpSkull}.
--                                       -> ok, key, arg: ok true with key "pending_on" / "pending_off" (arg the seconds) or
--                                       "withdrawn" (a pending change taken back); false with the refusal key (arg its
--                                       number). st is changed in place only when ok.
--   K.tick(cfg, st, now, ctx)           a pending change: "cancelled" (a fight, or a PvP skull for off), "applied_on" /
--                                       "applied_off" when its time came, nil while it waits or without one
--   K.payload(cfg, st, now)             the client state {e, on, p, left, cd}
--   K.parseCommand(param)               "on" / "off" / "status" from the command's param (English and pt-BR words)
--   K.mirror(place, war)                the value of storage +2 the spell scripts read (they run in another Lua state
--                                       and see neither the PvP places nor the wars): bit 1 in a PvP place, bit 2 the
--                                       player's guild is in a war of ours
--   K.rivals(ids, slots)                the guilds the player's guild is at war with, for storages +3.. (`slots` of
--                                       them): the positive ids once each, ascending, 0 in the empty slots
--   K.fromMirror(a, b, ga, gb, ra, rb)  the two mirror values, the two guild ids (0 without one) and the two rival lists
--                                       (K.rivals) -> place, atWar for K.blocks: place only when BOTH stand in a PvP
--                                       place (a hit across the edge of one is the open world's), atWar only when each
--                                       guild is on the other's rival list (two wars of other guilds are no war)
-- Lua 5.1 / LuaJIT and Lua 5.3.

ChaosPvpOptInCore = ChaosPvpOptInCore or {}
local K = ChaosPvpOptInCore

function K.isOn(value)
	return tonumber(value) == 1
end

function K.blocks(cfg, ctx)
	if not cfg or cfg.enabled == false or type(ctx) ~= "table" then
		return nil
	end
	if ctx.place or ctx.atWar then
		return nil
	end
	if not ctx.attackerOn then
		return "self_off"
	end
	if not ctx.targetOn then
		return "target_off"
	end
	return nil
end

local function whole(n)
	n = tonumber(n) or 0
	if n ~= n or n < 0 then
		return 0
	end
	return math.ceil(n)
end

function K.request(cfg, st, want, now, ctx)
	ctx = type(ctx) == "table" and ctx or {}
	if not cfg or cfg.enabled == false then
		return false, "disabled", ctx.protectionLevel or 0
	end
	want = want and true or false
	local on = st.on and true or false
	if st.pending then
		if st.pending.want == want then
			return false, want and "pending_on" or "pending_off", whole(st.pending.at - now)
		end
		-- the other way round: the request is taken back, the state stays as it is
		st.pending = nil
		return true, "withdrawn"
	end
	if want == on then
		return false, on and "already_on" or "already_off"
	end
	if want and (tonumber(ctx.level) or 0) < (tonumber(ctx.protectionLevel) or 0) then
		return false, "level", ctx.protectionLevel
	end
	if ctx.inFight then
		return false, "fight"
	end
	if not want and (ctx.pvpSkull or ctx.pzLocked) then
		return false, ctx.pvpSkull and "skull" or "fight"
	end
	local wait = (tonumber(st.changedAt) or 0) + (cfg.cooldown or 0) - now
	if (tonumber(st.changedAt) or 0) > 0 and wait > 0 then
		return false, "cooldown", whole(wait)
	end
	local delay = math.max(0, cfg.delay or 0)
	st.pending = {want = want, at = now + delay}
	return true, want and "pending_on" or "pending_off", delay
end

function K.tick(cfg, st, now, ctx)
	local p = st.pending
	if not p then
		return nil
	end
	ctx = type(ctx) == "table" and ctx or {}
	if cfg.enabled == false or ctx.inFight or (not p.want and (ctx.pvpSkull or ctx.pzLocked)) then
		st.pending = nil
		return "cancelled"
	end
	if now >= p.at then
		st.on = p.want
		st.changedAt = now
		st.pending = nil
		return p.want and "applied_on" or "applied_off"
	end
	return nil
end

function K.payload(cfg, st, now)
	local out = {e = (cfg and cfg.enabled ~= false) and 1 or 0, on = st.on and 1 or 0}
	if st.pending then
		out.p = st.pending.want and 1 or 0
		out.left = whole(st.pending.at - now)
	end
	local cd = (tonumber(st.changedAt) or 0) > 0 and whole(st.changedAt + (cfg.cooldown or 0) - now) or 0
	if cd > 0 then
		out.cd = cd
	end
	return out
end

local WORDS = {on = "on", ligar = "on", ligado = "on", sim = "on", ["1"] = "on", off = "off", desligar = "off",
	desligado = "off", ["não"] = "off", nao = "off", ["0"] = "off"}

function K.parseCommand(param)
	local w = tostring(param or ""):lower():match("^%s*(%S*)")
	return WORDS[w] or "status"
end

function K.mirror(place, war)
	return (place and 1 or 0) + (war and 2 or 0)
end

local function id(v)
	v = tonumber(v)
	if not v or v ~= v or v < 1 then
		return 0
	end
	return math.floor(v)
end

function K.rivals(ids, slots)
	local seen, list = {}, {}
	for _, v in ipairs(type(ids) == "table" and ids or {}) do
		v = id(v)
		if v > 0 and not seen[v] then
			seen[v] = true
			list[#list + 1] = v
		end
	end
	table.sort(list)
	local out = {}
	for i = 1, slots or 0 do
		out[i] = list[i] or 0
	end
	return out
end

local function listed(list, v)
	for _, x in ipairs(type(list) == "table" and list or {}) do
		if id(x) == v then
			return true
		end
	end
	return false
end

function K.fromMirror(a, b, ga, gb, ra, rb)
	a, b = math.floor(tonumber(a) or 0), math.floor(tonumber(b) or 0)
	local function bit(v, n)
		return v > 0 and math.floor(v / n) % 2 == 1
	end
	ga, gb = id(ga), id(gb)
	local war = ga > 0 and gb > 0 and ga ~= gb and listed(ra, gb) and listed(rb, ga)
	return bit(a, 1) and bit(b, 1), war
end

return K
