-- cosmetics.lua: cosmetic kinds of the store and the achievements (cosmetic only, never power):
--   spell effect skins  a class line's spells show a recoloured variant of their effects; every viewer sees it
--                       (data/spells/scripts/chaos/_common.lua asks ChaosCosmetics.swapFor during a cast)
--   kill effects        an effect on the monster's tile when the character lands the killing blow; a dissolve kill effect
--                       (cfg.dissolve, O563) instead tells the clients near the kill to draw the monster's own sprite
--                       coming apart (action "kdis" below), the plain effect when over the rate or the viewer cap
--   loot label accents  the background of the character's own highlighted ground loot labels (client game_groundlabels);
--                       the rarity colours stay
--   chat name colours   the character's name in chat, for every viewer (client game_cosmetics colours the name only)
--   footprints          prints behind the walking character, for every viewer; outlines: a coloured line around the
--                       character's silhouette, for every viewer. Both are drawn by each client (game_cosmeticfx)
--                       from the "looks" this script sends (who wears which art); the server does nothing per step
--   level-up effects    an effect on the character when it gains a level; rare-loot effects: an effect on the corpse when
--                       the kill drops a Legendary item or better (O318). Both go to everyone near, are throttled per
--                       character (cfg.combat) and are visual only. (The victory emotes were removed, O564.)
-- Data: cosmetics_config.lua. Rules: cosmetics_core.lua (server/tests/cosmetics_test.lua). Unlocks are account-wide
-- (table chaos_cosmetics, server/sql/chaos_cosmetics.sql, also created here at startup); the choice is per character
-- (storages 7100940 - 7100949). Store offers: {kind = "unlock", unlock = "cosmetic_<key>"} (shop_services.lua asks
-- ChaosCosmetics.storeUnlock). Achievement cosmetics are granted at login and when the window opens.
--
-- ============================================================== API (other scripts)
--   ChaosCosmetics.swapFor(playerId, spellId, type, name) -> variant name or nil (type fx | missile | vfx | vmissile)
--   ChaosCosmetics.storeUnlock(unlockName) -> {name, done, owned = fn(player), grant = fn(player)} | nil
--   ChaosCosmetics.storePreview(player, unlockName) -> true when it showed something (shop.lua "preview")
--   ChaosCosmetics.offerPreview(unlockName) -> the store offer's preview table for the client, or nil
--   ChaosCosmetics.offerLook(unlockName) -> the cosmetic's own appearance for the store's icon and preview (K.offerLook)
--   ChaosCosmetics.grant(accountId, key, source) / revoke(accountId, key) / owns(accountId, key)
-- ==============================================================
--
-- Protocol (JSON {action, data}) on ChaosOpcodes.cosmetics (225):
--   client -> server  open | state (the state, window not opened) | select {kind, id, line} (id 0 = the default; line for spell skins) | preview {id} | hello (in the game: the full lists again) | close
--                     wardrobe (answered by wardrobe.lua: the full appearance catalogue with owned flags, action "wardrobe")
--   server -> client  state {open, line, lineName, rows = [K.rows + item (client id of the icon) + play (spell skins and
--                     kill effects: [{a = stock effect, b = the skin's}], each {id, dx, dy, ms, m, n}, K.playRows)]}      style {accent}  (the character's own label accent)
--                     colors {names = {[name] = "#rrggbb"}, full}  (chat name colours of online characters)
--                     looks {names = {[name] = {f = print art, o = glow art, p = 1 pulse, e = {id, dx, dy, ms}, r = orbit art} | false}, full}  (footprints
--                     and outlines of online characters; game_cosmetics hands them to game_cosmeticfx; e: an effect footprint
--                     of client pair 75 (O649), f is then its effect name and the client plays effect e[1] on the tile left;
--                     h / c: the client look of the head piece / cape of client pair 83 (O747), game_cosmetics hands them to
--                     the engine, setCreatureWear of client base patch 0210)
--                     tryfx {kind, art, pulse, e, look}  (a preview the asking player's client draws on its own character; look:
--                     a head piece / cape, O747)
--                     state also carries collection = the exclusives of every visual kind (exclusives.lua), when loaded,
--                     and score = the collection score (collection.lua K.view: score, groups, next, milestones), when loaded
--                     kdis {i = creature id, x, y, z, m = dissolve mode, t = tint (absent 0), o = {l = look type, h, b, g, f = colours,
--                     a = addons}, d = direction, v = {id, dx, dy} the plain effect, p = {id, dx, dy} the mode's ground
--                     overlay of client pair 73 (O597, absent below it)}  (a dissolve kill near the player, O563;
--                     client game_killdissolve; an old client ignores it). O872 adds w = the killer's creature id (its client
--                     plays the hit stop), e = the killing element, k = 1 overkill with b = {id, dx, dy} its burst, and for the
--                     free element death of every monster f = 1, s = the speed share (no v, p or t: those are the paid look's)
--                     result {ok, text}
-- Staff: /cosmetic <character>, <key | all>[, revoke]   /cosmetic <character>, sync   (achievement cosmetics and the
-- reward track of achievements.lua: granted at login, when the window opens and after new achievement unlocks)
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosCosmeticsCore then
	dofile("data/scripts/chaos/cosmetics_core.lua")
end
if not ChaosVfx then
	pcall(dofile, "data/lib/chaos_vfx.lua")
end
if ChaosVfx and not ChaosVfx.bone_burst then
	pcall(dofile, "data/lib/chaos_vfx_art.lua")
end
if not ChaosFx then
	pcall(dofile, "data/lib/chaos_fx.lua")
end
-- O872: the killing element and the overkill of the free element death (combat_feel.lua, no event of its own)
if not ChaosCombatFeel then
	pcall(dofile, "data/scripts/chaos/combat_feel.lua")
end

ChaosCosmeticsConfig = dofile("data/scripts/chaos/cosmetics_config.lua")
ChaosCosmetics = ChaosCosmetics or {}
local M = ChaosCosmetics
local K = ChaosCosmeticsCore
local cfg = ChaosCosmeticsConfig
local OPCODE = (ChaosOpcodes and ChaosOpcodes.cosmetics) or cfg.opcode
M.core, M.config = K, cfg

M.owned = M.owned or {} -- account id -> {[key] = true}
M.active = M.active or {} -- player id -> {killfx = vfx name, lines = {[line] = id}}
M.colors = M.colors or {} -- character name -> "#rrggbb" (online characters with a chat colour)
M.looks = M.looks or {} -- character name -> {f = print art, o = glow art, p = 1} (online characters with a footprint / outline)
M.lookOwner = M.lookOwner or {} -- character name -> creature id of the session that set M.looks (a reconnect's old session
-- may log out after the new one logged in: it must not clear the new session's look)
local lastPreview = {} -- player id -> ms
local lastFx = {} -- player id .. kind -> ms (the combat cosmetics' throttle, K.allowFx)

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

-- ---------------------------------------------------------------- unlocks (account-wide)
local function ensureTable()
	db.query(K.sqlCreate(cfg))
end

local function ownedOf(accountId)
	accountId = tonumber(accountId) or 0
	local o = M.owned[accountId]
	if o then
		return o
	end
	o = {}
	local id = db.storeQuery(K.sqlSelect(cfg, accountId))
	if id then
		repeat
			o[result.getString(id, "cosmetic")] = true
		until not result.next(id)
		result.free(id)
	end
	M.owned[accountId] = o
	return o
end
M.ownedOf = ownedOf

function M.owns(accountId, key)
	return ownedOf(accountId)[key or ""] == true
end

function M.grant(accountId, key, source)
	-- a Chaos outfit shader (cfg.outfitShaders, only while its switch is on) is unlocked the same way
	local c = K.byKey(cfg, key) or K.outfitShaderByKey(cfg, key)
	if not c then
		return false, "Unknown cosmetic " .. tostring(key) .. "."
	end
	local o = ownedOf(accountId)
	if o[c.key] then
		return false, "The account owns " .. c.name .. " already."
	end
	if not db.query(K.sqlInsert(cfg, accountId, c.key, source or c.source, os.time())) then
		return false, "Could not save the cosmetic."
	end
	o[c.key] = true
	return true
end

function M.revoke(accountId, key)
	local c = K.byKey(cfg, key)
	if not c then
		return false, "Unknown cosmetic " .. tostring(key) .. "."
	end
	db.query(K.sqlDelete(cfg, accountId, c.key))
	ownedOf(accountId)[c.key] = nil
	return true
end

-- the Chaos outfit shaders the account owns, on this character (Player:addShader; the engine keeps them per character
-- in storages, adding one twice changes nothing). Nothing while cfg.outfitShaders.enabled is false.
local function addOwnedShaders(player)
	if not player.addShader then
		return 0
	end
	local n = 0
	for _, id in ipairs(K.outfitShaderIds(cfg, ownedOf(player:getAccountId()))) do
		player:addShader(id)
		n = n + 1
	end
	return n
end
M.addOwnedShaders = addOwnedShaders

-- ---------------------------------------------------------------- what a character shows
local function chosenOf(player)
	local st = cfg.storage
	local chosen = {lines = {}}
	for _, kind in ipairs({"killfx", "lootbeam", "chatcolor", "footprint", "outline", "levelfx", "rarefx", "head", "cape", "orbit"}) do
		chosen[kind] = st[kind] and math.max(0, player:getStorageValue(st[kind])) or 0
	end
	for _, l in ipairs(cfg.lines) do
		chosen.lines[l.key] = math.max(0, player:getStorageValue(st.skinBase + l.slot))
	end
	return chosen
end

local function owned(player, id)
	local c = K.byId(cfg, id)
	return c and M.owns(player:getAccountId(), c.key) and c or nil
end

local function send(player, action, data)
	return Chaos.sendChunked(player, OPCODE, json.encode({action = action, data = data}))
end

local function broadcastColor(name, color)
	local msg = json.encode({action = "colors", data = {names = {[name] = color or false}}})
	for _, p in ipairs(Game.getPlayers()) do
		p:sendExtendedOpcode(OPCODE, msg)
	end
end

-- footprints and outlines: one character's look to everyone online (false = none any more)
local function broadcastLook(name, look)
	local msg = json.encode({action = "looks", data = {names = {[name] = look or false}}})
	for _, p in ipairs(Game.getPlayers()) do
		p:sendExtendedOpcode(OPCODE, msg)
	end
end

-- the effect of an effect footprint (O649): {id, dx, dy, ms} from the same table the preview plays from, nil for a picture print
local function footEffect(c)
	return K.footEffect(c, function(kind, name)
		return kind == "vfx" and ChaosVfx and ChaosVfx[name] or nil
	end)
end

-- {f, o, p, e, h, c, r} of the chosen footprint / outline / head piece / cape / orbiting aura (nil when the character shows none)
local function lookOf(chosen, player)
	local foot = chosen.footprint > 0 and owned(player, chosen.footprint)
	local glow = chosen.outline > 0 and owned(player, chosen.outline)
	foot = foot and foot.kind == "footprint" and foot or nil
	glow = glow and glow.kind == "outline" and glow or nil
	-- O747: the head piece and the cape of client pair 83 (only while the gate keeps them in the config)
	local head = chosen.head > 0 and owned(player, chosen.head)
	local cape = chosen.cape > 0 and owned(player, chosen.cape)
	head = head and head.kind == "head" and head.look or nil
	cape = cape and cape.kind == "cape" and cape.look or nil
	-- O927: the orbiting aura (an art key of cfg.orbits; the client draws it)
	local orbit = (chosen.orbit or 0) > 0 and owned(player, chosen.orbit)
	orbit = orbit and orbit.kind == "orbit" and orbit.art or nil
	local e = foot and footEffect(foot) or nil
	if foot and foot.fx and not e then
		foot = nil -- the effect is not known (the pair gate is off): no print rather than an empty name
	end
	if not foot and not glow and not head and not cape and not orbit then
		return nil
	end
	return {f = foot and (foot.fx or foot.art) or nil, o = glow and glow.art or nil, p = glow and glow.pulse and 1 or nil,
		e = foot and e or nil, h = head, c = cape, r = orbit}
end

local function sameLook(a, b)
	if a == nil or b == nil then
		return a == b
	end
	local ea, eb = a.e or {}, b.e or {}
	return a.f == b.f and a.o == b.o and a.p == b.p and ea[1] == eb[1] and ea[2] == eb[2] and ea[3] == eb[3] and a.h == b.h
		and a.c == b.c and a.r == b.r
end

-- rebuild the cache of a character from its storages (a choice that is not owned any more is dropped)
local function refresh(player, announce)
	local chosen = chosenOf(player)
	local a = {lines = {}}
	local kill = chosen.killfx > 0 and owned(player, chosen.killfx)
	a.killfx = kill and kill.kind == "killfx" and kill.vfx or nil
	-- a dissolve kill effect (O563): the client draws the monster's sprite coming apart; `killfx` stays its plain effect
	local dmode, dtint = nil, 0
	if kill and kill.kind == "killfx" then
		dmode, dtint = K.dissolveOf(kill)
	end
	a.killdis = dmode and {mode = dmode, tint = dtint} or nil
	-- combat cosmetics others see (O318): the effect of the chosen one
	for _, kind in ipairs({"levelfx", "rarefx"}) do
		local cc = chosen[kind] > 0 and owned(player, chosen[kind])
		a[kind] = cc and cc.kind == kind and {vfx = cc.vfx} or nil
	end
	for line, id in pairs(chosen.lines) do
		local c = id > 0 and owned(player, id)
		if c and c.kind == "spellskin" and c.line == line then
			a.lines[line] = id
		end
	end
	M.active[player:getId()] = a
	local beam = chosen.lootbeam > 0 and owned(player, chosen.lootbeam)
	send(player, "style", {accent = beam and beam.kind == "lootbeam" and beam.accent or false})
	local chat = chosen.chatcolor > 0 and owned(player, chosen.chatcolor)
	local color = chat and chat.kind == "chatcolor" and chat.color or nil
	local name = player:getName()
	if M.colors[name] ~= color then
		M.colors[name] = color
		if announce then
			broadcastColor(name, color)
		end
	end
	local look = lookOf(chosen, player)
	M.lookOwner[name] = player:getId()
	if not sameLook(M.looks[name], look) then
		M.looks[name] = look
		if announce then
			broadcastLook(name, look)
		end
	end
end
M.refresh = refresh

-- the variant of an effect for a cast of `spellId` by player `pid` (_common.lua); nil = the default effect
function M.swapFor(pid, spellId, kind, name)
	local a = M.active[pid]
	if not a then
		return nil
	end
	local skin = K.skinForSpell(cfg, spellId, function(line) return a.lines[line] end)
	return skin and K.swap(skin, spellId, kind, name) or nil
end

-- ---------------------------------------------------------------- achievement cosmetics
local achievementNames
local function achievementName(id)
	if not achievementNames then
		achievementNames = {}
		local data = ChaosAchievements and ChaosAchievements.data
		if not data then
			local ok, d = pcall(dofile, "data/scripts/chaos/achievements_data.lua")
			data = ok and d or nil
		end
		for _, a in ipairs(data and data.list or {}) do
			achievementNames[a.id] = a.name
		end
	end
	return achievementNames[id or ""]
end

-- the reward track facts of an account: {points, categories} (achievements.lua ChaosAchievements.accountOf)
local function trackFacts(accountId)
	local A, AK = ChaosAchievements, ChaosAchievementsCore
	if not (A and A.accountOf and A.index and AK and AK.completedCategories) then
		return nil
	end
	local ok, acc = pcall(A.accountOf, accountId)
	if not ok or type(acc) ~= "table" then
		return nil
	end
	return {points = acc.points or 0, categories = AK.completedCategories(A.index, acc.ids or {})}
end
M.trackFacts = trackFacts

-- grant every achievement cosmetic the account has earned (idempotent, only adds). player = the character to tell
-- (nil: nobody, e.g. a staff re-sync of an offline account). Returns the names granted now.
local function syncAccount(accountId, player)
	local A = ChaosAchievements
	if not A or not A.has then
		return {}
	end
	accountId = tonumber(accountId) or 0
	local names = {}
	local facts = trackFacts(accountId)
	for _, key in ipairs(K.syncs(cfg, function(id) return A.has(player or accountId, id) end, ownedOf(accountId), facts)) do
		if M.grant(accountId, key, "achievement") then
			names[#names + 1] = K.byKey(cfg, key).name
		end
	end
	if #names > 0 and player then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Cosmetic unlocked: %s. Choose it in Character > Cosmetics.",
			table.concat(names, ", ")))
		-- the achievement reward track: a toast too (only names granted now: M.grant is false for an owned one)
		if ChaosNotify and ChaosNotify.send then
			pcall(ChaosNotify.send, player, "Reward track", table.concat(names, ", ") .. " unlocked. Choose it in Character > Cosmetics.",
				"achievement")
		end
	end
	return names
end
M.syncAccount = syncAccount

-- O747: the head pieces and capes of client pair 83 that are the same piece as a pair 33 aura the character owns: the
-- account gets them free (data/lib/chaos_wst_wear.lua twinGrants; nothing while its gate is off or the engine has no hasAura)
local wear
local function grantTwins(player)
	if wear == nil then
		local okWear, v = pcall(dofile, "data/lib/chaos_wst_wear.lua")
		wear = okWear and type(v) == "table" and v or false
	end
	if not wear or not wear.on or not player.hasAura then
		return {}
	end
	local accountId, names = player:getAccountId(), {}
	for _, key in ipairs(wear.twinGrants(function(id) return player:hasAura(id) == true end)) do
		local c = K.byKey(cfg, key)
		if c and M.grant(accountId, key, "store") then
			names[#names + 1] = c.name
		end
	end
	if #names > 0 then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Cosmetic unlocked: %s. Choose it in Character > Cosmetics.",
			table.concat(names, ", ")))
	end
	return names
end
M.grantTwins = grantTwins

local function sync(player)
	local names = syncAccount(player:getAccountId(), player)
	local okTwins, err = pcall(grantTwins, player)
	if not okTwins then
		print("[Chaos cosmetics] twin grants failed: " .. tostring(err))
	end
	return names
end
M.sync = sync -- achievements.lua calls it after new unlocks (the reward track)

-- ---------------------------------------------------------------- the window
local function lineOf(player)
	local voc = player:getVocation()
	return K.lineOfVocation(cfg, voc and voc:getName() or "")
end

local clientIds = {}
local function clientId(serverId)
	if not serverId or not ItemType then
		return nil
	end
	if clientIds[serverId] == nil then
		local it = ItemType(serverId)
		clientIds[serverId] = it and it:getClientId() or 0
	end
	return clientIds[serverId] > 0 and clientIds[serverId] or nil
end

-- a play step's effect by type and name (cosmetics_core.lua C.playSpec): the same tables showTo sends from
local function playLookup(kind, name)
	if kind == "fx" then
		return ChaosFx and ChaosFx[name]
	elseif kind == "vfx" then
		return ChaosVfx and ChaosVfx[name]
	elseif kind == "missile" then
		return ChaosFxMissile and ChaosFxMissile[name]
	elseif kind == "vmissile" then
		return ChaosVfxMissile and ChaosVfxMissile[name]
	end
	return nil
end

-- the store category of each cosmetic unlock (O762: the Store button of a card not owned in the Customise Character window),
-- read once from the store's categories; nil until shop.lua has loaded its config
local shopIndex
local function shopCategory(c)
	if not shopIndex then
		if not ChaosWardrobeCore then
			pcall(dofile, "data/scripts/chaos/wardrobe_core.lua")
		end
		if not (ChaosWardrobeCore and ChaosWardrobeCore.storeIndex and type(ChaosShopConfig) == "table") then
			return nil
		end
		shopIndex = ChaosWardrobeCore.storeIndex(ChaosShopConfig)
	end
	return shopIndex.unlock[K.UNLOCK_PREFIX .. tostring(c.key)]
end

function M.sendState(player, open)
	-- the collection score first: a milestone reached now grants a cosmetic that the rows below must show (collection.lua)
	local score = ChaosCollection and ChaosCollection.view and ChaosCollection.view(player) or nil
	local line = lineOf(player)
	local rows = K.rows(cfg, ownedOf(player:getAccountId()), chosenOf(player), {line = line, achievementName = achievementName,
		categoryName = function(key)
			local ix = ChaosAchievements and ChaosAchievements.index
			local cat = ix and ix.catByKey and ix.catByKey[key]
			return cat and cat.name or nil
		end})
	for _, r in ipairs(rows) do
		local c = K.byId(cfg, r.id)
		r.item = clientId(c.icon)
		-- the effects the window's preview stage plays (client game_lookpreview): stock and skin ids per swap
		local play = K.playRows(c, playLookup)
		r.play = #play > 0 and play or nil
		r.e = K.footEffect(c, playLookup) -- an effect footprint: the effect the Preview button plays on the walker (O649)
		if not r.owned then
			r.shop = shopCategory(c) -- O762: the store category that sells it (the window's Store button), nil if not sold
		end
	end
	local l = K.index(cfg).lines[line or ""]
	-- the Collection tab: the exclusives of every visual kind and how each is earned (exclusives.lua)
	local collection
	if ChaosExclusives and ChaosExclusives.rows then
		local ok, res = pcall(ChaosExclusives.rows, player)
		collection = ok and res or nil
	end
	-- the Chaos outfit shaders (while their switch is on) join the Collection tab
	for _, r in ipairs(K.outfitShaderRows(cfg, ownedOf(player:getAccountId()))) do
		collection = collection or {}
		r.item, r.icon = clientId(r.icon), nil
		collection[#collection + 1] = r
	end
	send(player, "state", {open = open or nil, line = line, lineName = l and l.name, rows = rows, collection = collection,
		score = score})
end

local function reply(player, ok, text)
	send(player, "result", {ok = ok, text = text and Chaos.tx(player, text) or text})
end

-- id 0 = back to the default (spell skins: of `line`)
local function choose(player, kind, id, line)
	local c, reason = K.choose(cfg, ownedOf(player:getAccountId()), kind, id)
	if c == nil then
		return reply(player, false, reason)
	end
	if kind == "spellskin" then
		line = c and c.line or line
		if not K.index(cfg).lines[line or ""] then
			return reply(player, false, "Unknown class line.")
		end
	end
	player:setStorageValue(K.storageOf(cfg, kind, line), c and c.id or 0)
	refresh(player, true)
	M.sendState(player, false)
	reply(player, true, c and (c.name .. " is in use.") or "Back to the default look.")
end

-- an effect only `player` sees, at the tile in front of it (a Vfx name or a chaos_fx.lua name)
local function showTo(player, kind, name)
	local pos = player:getPosition()
	if kind == "vfx" then
		local e = ChaosVfx and ChaosVfx[name]
		if e then
			Position(pos.x + e.dx, pos.y + e.dy, pos.z):sendMagicEffect(e.id, player)
			return true
		end
	elseif kind == "fx" then
		local id = ChaosFx and ChaosFx[name]
		if id then
			pos:sendMagicEffect(id, player)
			return true
		end
	elseif kind == "missile" or kind == "vmissile" then
		local from = Position(pos.x - 3, pos.y - 2, pos.z)
		if kind == "missile" and ChaosFxMissile and ChaosFxMissile[name] then
			from:sendDistanceEffect(pos, ChaosFxMissile[name], player)
			return true
		end
		local m = ChaosVfxMissile and ChaosVfxMissile[name]
		if m then
			Position(from.x + m.dx, from.y + m.dy, from.z):sendDistanceEffect(Position(pos.x + m.dx, pos.y + m.dy, pos.z), m.id, player)
			return true
		end
	end
	return false
end

-- the preview of a cosmetic: its effects one after another, seen by the asking player only
function M.preview(player, c)
	if not c or (c.kind ~= "spellskin" and not K.VFX_KINDS[c.kind] and not K.DRAWN[c.kind] and not K.WEAR[c.kind]) then
		return false
	end
	local pid, t = player:getId(), nowMs()
	if lastPreview[pid] and t - lastPreview[pid] < (cfg.previewCooldownMs or 1500) then
		return false
	end
	lastPreview[pid] = t
	if K.WEAR[c.kind] then
		-- a head piece / cape (O747): the asking client puts it on its own character for a few seconds
		send(player, "tryfx", {kind = c.kind, look = c.look})
		return true
	end
	if K.DRAWN[c.kind] then
		-- footprints and outlines: the asking client draws it on its own character for a few seconds (game_cosmeticfx)
		local e = footEffect(c)
		if c.fx and not e then
			return false
		end
		send(player, "tryfx", {kind = c.kind, art = c.fx or c.art, pulse = c.pulse and 1 or nil, e = e})
		return true
	end
	for i, e in ipairs(K.previewOf(c)) do
		addEvent(function(id, kind, name)
			local p = Player(id)
			if p then
				showTo(p, kind, name)
			end
		end, (i - 1) * 700, pid, e.type, e.name)
	end
	return true
end

-- ---------------------------------------------------------------- the store (shop_services.lua, shop.lua)
function M.storeUnlock(unlockName)
	local c = K.ofUnlock(cfg, unlockName)
	local shader = not c and K.outfitShaderOfUnlock(cfg, unlockName)
	if shader then
		-- a priced Chaos outfit shader while the switch is on: unlocked for the account, added to the buyer now and to
		-- the account's other characters at their next login
		return {
			name = shader.name,
			done = "Choose it in the Outfit window (account-wide, cosmetic only).",
			owned = function(player)
				return M.owns(player:getAccountId(), shader.key)
			end,
			grant = function(player)
				local ok, err = M.grant(player:getAccountId(), shader.key, "store")
				if ok then
					addOwnedShaders(player)
					M.sendState(player, false)
				end
				return ok, err
			end
		}
	end
	if not c then
		return nil
	end
	return {
		name = c.name,
		done = "Choose it in Character > Cosmetics (account-wide, cosmetic only).",
		owned = function(player)
			return M.owns(player:getAccountId(), c.key)
		end,
		grant = function(player)
			local ok, err = M.grant(player:getAccountId(), c.key, "store")
			if ok then
				M.sendState(player, false)
			end
			return ok, err
		end
	}
end

function M.offerPreview(unlockName)
	return K.offerPreview(K.ofUnlock(cfg, unlockName))
end

function M.offerLook(unlockName)
	return K.offerLook(cfg, unlockName, playLookup)
end

function M.storePreview(player, unlockName)
	return M.preview(player, K.ofUnlock(cfg, unlockName))
end

-- ---------------------------------------------------------------- events
local ext = CreatureEvent("ChaosCosmeticsExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if type(msg) ~= "table" or type(msg.action) ~= "string" or msg.action == "close" then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	if ChaosRateLimit and not ChaosRateLimit.allow(player, "cosmetics." .. msg.action, 300) then
		return
	end
	local ok, err = pcall(function()
		if msg.action == "open" then
			sync(player)
			M.sendState(player, true)
		elseif msg.action == "state" then
			-- the rows and the choices without opening the Cosmetics window (the Customise Character window's dropdowns)
			sync(player)
			M.sendState(player, false)
		elseif msg.action == "hello" then
			-- the client is in the game: the full lists again (what onLogin sends can reach the client before it is in
			-- the game and is dropped there, and a reconnect into a character still online runs no login event)
			refresh(player, false)
			send(player, "colors", {names = M.colors, full = true})
			send(player, "looks", {names = M.looks, full = true})
		elseif msg.action == "wardrobe" then
			-- the full appearance catalogue of the Customise Character window (wardrobe.lua)
			if ChaosWardrobe and ChaosWardrobe.send then
				ChaosWardrobe.send(player)
			end
		elseif msg.action == "select" then
			choose(player, tostring(data.kind or ""), data.id, type(data.line) == "string" and data.line or nil)
		elseif msg.action == "preview" then
			local c = K.byId(cfg, data.id)
			if not M.preview(player, c) and c then
				reply(player, false, "Wait a moment before the next preview.")
			end
		end
	end)
	if not ok then
		print("[Chaos cosmetics] " .. msg.action .. " failed: " .. tostring(err))
	end
end
ext:register()

local login = CreatureEvent("ChaosCosmeticsLogin")
function login.onLogin(player)
	player:registerEvent("ChaosCosmeticsExtended")
	player:registerEvent("ChaosCosmeticsLogout")
	player:registerEvent("ChaosCosmeticsAdvance")
	local ok, err = pcall(function()
		sync(player)
		addOwnedShaders(player)
		refresh(player, false)
		send(player, "colors", {names = M.colors, full = true})
		local color = M.colors[player:getName()]
		if color then
			broadcastColor(player:getName(), color)
		end
		send(player, "looks", {names = M.looks, full = true})
		local look = M.looks[player:getName()]
		if look then
			broadcastLook(player:getName(), look)
		end
	end)
	if not ok then
		print("[Chaos cosmetics] login failed: " .. tostring(err))
	end
	return true
end
login:register()

local logout = CreatureEvent("ChaosCosmeticsLogout")
function logout.onLogout(player)
	M.active[player:getId()] = nil
	lastPreview[player:getId()] = nil
	for _, kind in ipairs({"levelfx", "rarefx"}) do
		lastFx[player:getId() .. kind] = nil
	end
	M.colors[player:getName()] = nil
	if M.lookOwner[player:getName()] == player:getId() then
		M.looks[player:getName()] = nil
		M.lookOwner[player:getName()] = nil
	end
	return true
end
logout:register()

-- ---------------------------------------------------------------- combat cosmetics others see (O318)
-- a chosen effect of `kind` for player `p` at `pos` unless it played for this character a moment ago; sent to every
-- spectator of the tile (Vfx has no target player), so everyone near sees it
local function playFx(p, kind, pos, ms)
	local a = M.active[p:getId()]
	local fx = a and a[kind]
	if not fx or not Vfx or not pos then
		return false
	end
	if not K.allowFx(lastFx, p:getId() .. kind, nowMs(), ms) then
		return false
	end
	return Vfx(pos, fx.vfx) == true
end

-- the character gained a level (CreatureEvent onAdvance below)
function M.levelUp(player)
	return playFx(player, "levelfx", player:getPosition(), cfg.combat.levelMs)
end

-- a kill that dropped a rare item (EventCallback onDropLoot below): the effect on the corpse, for the corpse's owner
function M.rareDrop(owner, corpse)
	local R = ChaosRarity
	if not (R and corpse and corpse.getItems) then
		return false
	end
	local a = M.active[owner:getId()]
	if not (a and a.rarefx) then
		return false
	end
	local rarities = {}
	local function scan(item)
		local okR, r = pcall(function() return item:getCustomAttribute("rarity") end)
		rarities[#rarities + 1] = okR and tonumber(r) or 0
	end
	for _, item in ipairs(corpse:getItems() or {}) do
		scan(item)
		if item:isContainer() then
			for _, inner in ipairs(item:getItems() or {}) do
				scan(inner)
			end
		end
	end
	local min = R.rank(R.idOf(cfg.combat.rarity))
	if not K.hasRare(rarities, min, R.rank) then
		return false
	end
	return playFx(owner, "rarefx", corpse:getPosition(), cfg.combat.rareMs)
end

local advance = CreatureEvent("ChaosCosmeticsAdvance")
function advance.onAdvance(player, skill, oldLevel, newLevel)
	if skill == SKILL_LEVEL and (tonumber(newLevel) or 0) > (tonumber(oldLevel) or 0) then
		local ok, err = pcall(M.levelUp, player)
		if not ok then
			print("[Chaos cosmetics] level up failed: " .. tostring(err))
		end
	end
	return true
end
advance:register()

if EventCallback then
	local rare = EventCallback
	rare.onDropLoot = function(self, corpse)
		local ok, err = pcall(function()
			local owner = corpse and Player(corpse:getCorpseOwner())
			if owner then
				M.rareDrop(owner, corpse)
			end
		end)
		if not ok then
			print("[Chaos cosmetics] rare drop failed: " .. tostring(err))
		end
	end
	rare:register(2.5) -- after the loot layer (1) and the achievements scan (2.4), before the autoloot takes items out
end

-- the dissolve of a kill (O563): the killer's own client and the players near it draw the monster's sprite coming apart
-- (client game_killdissolve, {action = "kdis"} on the cosmetics opcode). At most cfg.dissolve.perSec per killer and second,
-- cfg.dissolve.maxViewers viewers; false (the caller plays the plain effect) when over those, when the monster has no
-- creature look or when nobody can be told.
local dissolveRate = {} -- killer id -> {sec, n}
-- dis = {mode, tint}; free = the free element death of O872 (no paid dissolve worn: no plain effect, no ground overlay, no
-- tint, a shorter play); note = the killing hit of combat_feel.lua (element, overkill) or nil
function M.dissolve(creature, killer, a, note, free)
	local dis
	if free then
		dis = {mode = ChaosCombatFeel and ChaosCombatFeel.modeOf(note) or nil, tint = 0}
	else
		dis = a and a.killdis
	end
	local d = cfg.dissolve
	if not dis or not dis.mode or not d or not creature or not killer then
		return false
	end
	local pos = creature:getPosition()
	local okOutfit, outfit = pcall(function() return creature:getOutfit() end)
	local entry = not free and ChaosVfx and a.killfx and ChaosVfx[a.killfx] or nil
	local over = not free and ChaosStatusVfxIds and ChaosStatusVfxIds.on and ChaosStatusVfxIds.kill[dis.mode] or nil
	local msg = okOutfit and K.dissolvePayload(cfg, creature:getId(), pos, dis.mode, dis.tint, outfit,
		creature.getDirection and creature:getDirection() or 2, entry, over)
	if not msg then
		return false
	end
	if not K.dissolveAllowed(cfg, dissolveRate, killer:getId(), os.time()) then
		return false
	end
	-- O872: the element, the overkill burst and the killer (its client plays the hit stop) ride on the same message
	if ChaosCombatFeel and ChaosCombatFeel.decorate then
		ChaosCombatFeel.decorate(msg, note, killer:getId(), free)
	end
	local near = {}
	local list = Game.getSpectators and Game.getSpectators(pos, false, true, d.range.x, d.range.x, d.range.y, d.range.y) or {killer}
	for _, p in ipairs(list) do
		if p.isPlayer and p:isPlayer() then
			near[#near + 1] = {id = p:getId(), player = p}
		end
	end
	local sent = 0
	local payload = json.encode(msg)
	for _, v in ipairs(K.dissolveViewers(cfg, near, killer:getId())) do
		v.player:sendExtendedOpcode(OPCODE, payload)
		sent = sent + 1
	end
	return sent > 0
end

-- kill effects: the killing blow (the engine's last hit) of a character on a monster that is nobody's summon
local death = CreatureEvent("ChaosCosmeticsDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller, lastHitUnjustified, mostDamageUnjustified)
	-- the race effect of the death (deathfx.lua, O456): this event is the one death hook of monsters, so it rides here
	if ChaosDeathFx and ChaosDeathFx.onDeath then
		pcall(ChaosDeathFx.onDeath, creature)
	end
	if not killer or not killer.isPlayer or not killer:isPlayer() then
		return true
	end
	local a = M.active[killer:getId()]
	-- O872: the killing hit (element, overkill) of the free element death; nil when it is not known
	local note = ChaosCombatFeel and ChaosCombatFeel.take and ChaosCombatFeel.take(creature, killer) or nil
	local paid = false
	if a and a.killfx and Vfx then
		local okD, sentD = pcall(M.dissolve, creature, killer, a, note, false)
		if not okD then
			print("[Chaos cosmetics] dissolve failed: " .. tostring(sentD))
		end
		paid = okD and sentD
		if not paid then
			Vfx(creature:getPosition(), a.killfx)
		end
	end
	-- the free element death of every monster (O872): the paid dissolve above is the premium look on top of it
	if not paid and ChaosCombatFeel and ChaosCombatFeel.config and ChaosCombatFeel.config.enabled then
		local okF, errF = pcall(M.dissolve, creature, killer, a, note, true)
		if not okF then
			print("[Chaos cosmetics] element death failed: " .. tostring(errF))
		end
	end
	return true
end
death:register()

if EventCallback then
	local spawn = EventCallback
	spawn.onSpawn = function(self, position, startup, artificial)
		if not self:getMaster() then
			self:registerEvent("ChaosCosmeticsDeath")
		end
		-- the respawn puff by race (deathfx.lua, O456); a map respawn only, the rules are in deathfx_core.lua
		if ChaosDeathFx and ChaosDeathFx.onSpawn then
			pcall(ChaosDeathFx.onSpawn, self, position, startup, artificial)
		end
		return true
	end
	spawn:register()
end

-- ---------------------------------------------------------------- staff
local gm = TalkAction("/cosmetic")
function gm.onSay(player, words, param)
	if player:getGroup():getId() < cfg.staffGroup then
		return true
	end
	local name, what, mode = param:match("^%s*([^,]+)%s*,%s*([%w_]+)%s*,?%s*(%w*)%s*$")
	if not name then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Usage: /cosmetic <character>, <key | all | sync>[, revoke]"))
		return false
	end
	local accountId
	local id = db.storeQuery("SELECT `account_id` FROM `players` WHERE `name` = " .. db.escapeString(name))
	if id then
		accountId = result.getNumber(id, "account_id")
		result.free(id)
	end
	if not accountId then
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "No character named %s.", name))
		return false
	end
	-- staff never give value (docs/GM_HANDBOOK.md section 2): a grant needs an administrator; sync and revoke do not
	if not Chaos.staffCommand(player, words, param, what ~= "sync" and mode ~= "revoke") then
		return false
	end
	if what == "sync" then
		-- re-sync the achievement cosmetics (reward track too) of the account; only adds, never takes back
		local target = Player(name)
		local granted = syncAccount(accountId, target)
		if target then
			refresh(target, true)
			M.sendState(target, false)
		end
		player:sendTextMessage(MESSAGE_INFO_DESCR, #granted > 0 and Chaos.t(player, "Synced the account of %s: %s.", name,
			table.concat(granted, ", ")) or Chaos.t(player, "The account of %s has every cosmetic it earned.", name))
		return false
	end
	local keys = {}
	if what == "all" then
		for _, c in ipairs(cfg.cosmetics) do
			keys[#keys + 1] = c.key
		end
	else
		keys[1] = what
	end
	local n, last = 0, nil
	for _, key in ipairs(keys) do
		local ok, err
		if mode == "revoke" then
			ok, err = M.revoke(accountId, key)
		else
			ok, err = M.grant(accountId, key, "gm")
		end
		n = n + (ok and 1 or 0)
		last = err or last
	end
	local target = Player(name)
	if target then
		refresh(target, true)
		M.sendState(target, false)
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, n > 0 and (mode == "revoke" and Chaos.t(player, "Removed %d cosmetic(s) for the account of %s.", n, name)
		or Chaos.t(player, "Granted %d cosmetic(s) for the account of %s.", n, name)) or Chaos.t(player, last or "Nothing changed."))
	return false
end
gm:separator(" ")
gm:register()

-- ---------------------------------------------------------------- startup checks
local function catalog()
	local out = {}
	local function names(t)
		if not t then
			return nil
		end
		local s = {}
		for k in pairs(t) do
			s[k] = true
		end
		return s
	end
	out.fx, out.missile, out.vfx, out.vmissile = names(ChaosFx), names(ChaosFxMissile), names(ChaosVfx), names(ChaosVfxMissile)
	return out
end

local startup = GlobalEvent("ChaosCosmeticsStartup")
function startup.onStartup()
	ensureTable()
	local achievements
	if achievementName("level_50") then
		achievements = {}
		for id, n in pairs(achievementNames) do
			achievements[id] = n
		end
	end
	local categories, maxPoints -- the reward track (achievements.lua loaded)
	local AI, AK = ChaosAchievements and ChaosAchievements.index, ChaosAchievementsCore
	if AI and AK and AK.maxPoints then
		categories, maxPoints = {}, AK.maxPoints(AI)
		for _, c in ipairs(AI.categories or {}) do
			categories[c.key] = true
		end
	end
	local problems, warnings = K.validate(cfg, {catalog = catalog(), achievements = achievements, shop = ChaosShopConfig,
		categories = categories, maxPoints = maxPoints})
	for _, p in ipairs(problems) do
		print("[Warning - Chaos cosmetics] " .. p)
	end
	for _, w in ipairs(warnings) do
		print("[Chaos cosmetics] " .. w)
	end
	return true
end
startup:register()
