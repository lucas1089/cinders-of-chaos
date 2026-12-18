-- The Soul Album (O930): engine glue. Rules: soulalbum_core.lua; numbers: soulalbum_config.lua; client: the Album tab of
-- game_bestiary (extended opcode ChaosOpcodes.soulAlbum = 179). server/README.md "Soul Album (O930)".
--
-- It rides on the Bestiary (bestiary.lua): the pages are built from its catalogue, a soul is rolled for every character
-- the Bestiary credits a kill to (ChaosBestiary.killHooks.soulalbum), the damage of a filled page is added to the
-- Bestiary's own completed-entry damage in its healthchange event (ChaosBestiary.damageExtras.soulalbum), the stage of an
-- entry is the Bestiary's. Souls live in chaos_soul_album (one row per character and monster), Soul Dust and the pages
-- filled in the player storages of the config.
--
-- Protocol (JSON {action, data}):
--   client -> server  open | page {k} | buy {m} | recycle {cards}
--   server -> client  album {pages = [{k, c, cat, d, h, t, f}], filled, bonus = [{cat, c, p}], dust, prices, gain = {souls,
--                     cards}, titles = [{pages, text, held}], maxFamily}
--                     page {k, c, d, slots = [{k, n, l, s, st, b, p}]}   (n name, l look type, s souls held, st Bestiary
--                     stage, b 1 when it can be bought now, p price)
--                     msg {text, ok}
-- Lua 5.1 / LuaJIT and 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/soulalbum_core.lua")

local K = ChaosSoulAlbumCore
local cfg = dofile("data/scripts/chaos/soulalbum_config.lua")
local OPCODE = ChaosOpcodes.soulAlbum or cfg.opcode
local ST = cfg.storage
local M = cfg.messages

ChaosSoulAlbum = ChaosSoulAlbum or {}
local X = ChaosSoulAlbum
X.config = cfg
X.players = X.players or {} -- guid -> {souls = {[key] = n}}
X.busy = X.busy or {}
X.random = X.random or function()
	return math.random()
end

-- ---------------------------------------------------------------- tables
local tablesReady = false
local function ensureTables()
	if tablesReady then
		return true
	end
	tablesReady = db.query("CREATE TABLE IF NOT EXISTS `" .. cfg.table .. "` (" ..
		"`player_id` int(11) NOT NULL, `monster` varchar(64) NOT NULL, `souls` smallint(5) unsigned NOT NULL DEFAULT 0, " ..
		"PRIMARY KEY (`player_id`, `monster`), " ..
		"CONSTRAINT `" .. cfg.table .. "_players_fk` FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE" ..
		") ENGINE=InnoDB DEFAULT CHARSET=utf8") and true or false
	return tablesReady
end

-- ---------------------------------------------------------------- the Bestiary's side
local function B()
	return ChaosBestiary
end
local function BC()
	return ChaosBestiaryCore
end

-- the pages, rebuilt when the Bestiary's catalogue is rebuilt
local pagesOf, pagesFor = nil, nil
local function pages()
	local b = B()
	if not (b and b.cat) then
		return {list = {}, byKey = {}, byMonster = {}}
	end
	local cat = b.cat()
	if pagesFor ~= cat then
		pagesOf, pagesFor = K.pages(cat.list, cfg, Chaos.bestiaryConfig), cat
	end
	return pagesOf
end
X.pages = pages

local function catNames()
	local out = {}
	for _, c in ipairs((Chaos.bestiaryConfig or {}).categories or {}) do
		out[c.key] = c.name
	end
	return out
end

local function diffName(key)
	for _, d in ipairs((Chaos.bestiaryConfig or {}).difficulties or {}) do
		if d.key == key then
			return d.name
		end
	end
	return key
end

local function stageOf(player, e)
	local b = B()
	if not (b and b.stateOf and BC()) then
		return 0
	end
	local st = b.stateOf(player)
	return BC().stageOf((st.kills or {})[e.key] or 0, e.th)
end

-- ---------------------------------------------------------------- player state
local function storage(player, key)
	return math.max(0, tonumber(player:getStorageValue(ST.base + ST[key])) or 0)
end
local function setStorage(player, key, value)
	player:setStorageValue(ST.base + ST[key], value)
end

local function stateOf(player)
	local guid = player:getGuid()
	local st = X.players[guid]
	if st then
		return st
	end
	ensureTables()
	st = {souls = {}}
	for _, r in ipairs(Chaos.select(string.format("SELECT `monster`, `souls` FROM `%s` WHERE `player_id` = %d", cfg.table, guid),
		{{"monster", "s"}, {"souls", "n"}})) do
		st.souls[r.monster] = r.souls
	end
	X.players[guid] = st
	return st
end
X.stateOf = stateOf

local function save(player, key, n)
	db.asyncQuery(string.format("INSERT INTO `%s` (`player_id`, `monster`, `souls`) VALUES (%d, %s, %d) " ..
		"ON DUPLICATE KEY UPDATE `souls` = VALUES(`souls`)", cfg.table, player:getGuid(), db.escapeString(key), n))
end

local function say(player, text, ...)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, text, ...))
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end

local function msg(player, ok, text, ...)
	send(player, "msg", {ok = ok and true or false, text = Chaos.t(player, text, ...)})
end

-- the bonus of a family and the titles follow the pages filled
local function recount(player, st)
	local byCat, total = K.filledByCat(pages(), st.souls)
	st.byCat = byCat
	setStorage(player, "pages", total)
	local held, tier = K.titlesOf(cfg, total)
	if tier > storage(player, "titleSeen") then
		setStorage(player, "titleSeen", tier)
		say(player, M.title, held[#held].text)
		if ChaosNameplate and ChaosNameplate.refresh then
			pcall(ChaosNameplate.refresh, player)
		end
	end
	return total
end

-- percent damage of a filled page against this entry's family (the Bestiary adds it to its own)
function X.bonusPct(player, e)
	if not cfg.enabled or not e or not e.cat then
		return 0
	end
	local st = X.players[player:getGuid()]
	if not st then
		return 0
	end
	if not st.byCat then
		recount(player, st)
	end
	return K.familyBonus(cfg, st.byCat[e.cat] or 0)
end

-- ---------------------------------------------------------------- souls from kills
function X.onCredited(credited, e)
	if not cfg.enabled or not e or e.boss then
		return
	end
	local p = pages()
	local page = p.byMonster[e.key]
	if not page then
		return
	end
	for _, player in ipairs(credited) do
		if K.rollSoul(cfg, e, X.random) then
			local st = stateOf(player)
			local before = K.pageState(page, st.souls).full
			local _, first = K.addSoul(cfg, st.souls, e.key)
			save(player, e.key, st.souls[e.key])
			if first then
				say(player, M.soul, e.name)
			else
				say(player, M.dupe, e.name, st.souls[e.key])
			end
			if not before and K.pageState(page, st.souls).full then
				recount(player, st)
				local names = catNames()
				say(player, M.filled, Chaos.t(player, names[page.cat] or page.cat) .. " (" .. Chaos.t(player, diffName(page.diff)) .. ")",
					K.familyBonus(cfg, st.byCat[page.cat] or 0), Chaos.t(player, names[page.cat] or page.cat))
			end
		end
	end
end

-- ---------------------------------------------------------------- the window
local function cardRows(player)
	local D, CK = ChaosCardDeck, ChaosCardsCore
	local rows = {}
	if not (D and CK and CK.cardIds) then
		return rows
	end
	for _, id in ipairs(CK.cardIds()) do
		local owned = D.owned(player, id)
		if owned > 1 then
			rows[#rows + 1] = {id = id, owned = owned, rarity = CK.rarityOf(id)}
		end
	end
	return rows
end

function X.sendAlbum(player)
	local st = stateOf(player)
	recount(player, st)
	local data = K.summary(cfg, pages(), st.souls, catNames())
	data.dust = storage(player, "dust")
	data.prices = cfg.dust.soulPrice
	data.gain = {souls = (K.recycleSouls(cfg, st.souls)), cards = (K.recycleCards(cfg, cardRows(player)))}
	data.maxFamily = cfg.bonus.maxPerFamily
	data.perPage = cfg.bonus.perPage
	data.titles = {}
	for _, t in ipairs(cfg.titles) do
		data.titles[#data.titles + 1] = {pages = t.pages, text = t.text, held = data.filled >= t.pages and 1 or nil}
	end
	send(player, "album", data)
end

function X.sendPage(player, key)
	local p = pages()
	local page = type(key) == "string" and p.byKey[key:sub(1, 48)] or nil
	if not page then
		return msg(player, false, M.noPage)
	end
	local st = stateOf(player)
	local b = B()
	local cat = b and b.cat()
	local dust = storage(player, "dust")
	local slots = {}
	for _, mk in ipairs(page.slots) do
		local e = cat and cat.byKey[mk]
		local stage = e and stageOf(player, e) or 0
		local ok, price = K.buyCheck(cfg, e, page, stage, st.souls, dust)
		local look = (stage > 0 and e and e.outfit) and tonumber(e.outfit.lookType) or 0
		slots[#slots + 1] = {k = mk, n = (stage > 0 and e) and e.name or nil, l = look, s = st.souls[mk] or 0, st = stage,
			b = ok and 1 or nil, p = K.price(cfg, page)}
	end
	send(player, "page", {k = page.key, c = catNames()[page.cat] or page.cat, d = page.diff, slots = slots})
end

local function buy(player, key)
	local p = pages()
	local b = B()
	local e = b and type(key) == "string" and b.cat().byKey[key:sub(1, 64):lower()] or nil
	local page = e and p.byMonster[e.key] or nil
	local st = stateOf(player)
	local dust = storage(player, "dust")
	local ok, res = K.buyCheck(cfg, e, page, e and stageOf(player, e) or 0, st.souls, dust)
	if not ok then
		return msg(player, false, M[res] or M.noPage)
	end
	setStorage(player, "dust", dust - res)
	K.addSoul(cfg, st.souls, e.key)
	save(player, e.key, st.souls[e.key])
	recount(player, st)
	msg(player, true, M.bought, e.name, res)
	X.sendPage(player, page.key)
	X.sendAlbum(player)
end

local function recycle(player, withCards)
	local st = stateOf(player)
	local gained, taken = K.recycleSouls(cfg, st.souls)
	for key in pairs(taken) do
		st.souls[key] = 1
		save(player, key, 1)
	end
	if withCards then
		local cg, ctaken = K.recycleCards(cfg, cardRows(player))
		local D = ChaosCardDeck
		for id, n in pairs(ctaken) do
			D.setOwned(player, id, D.owned(player, id) - n)
		end
		gained = gained + cg
		if cg > 0 and ChaosCards and ChaosCards.push then
			pcall(function()
				ChaosCards.push(player, ChaosCards.plan(player), true)
			end)
		end
	end
	if gained <= 0 then
		return msg(player, false, M.nothing)
	end
	setStorage(player, "dust", math.min(cfg.dust.max, storage(player, "dust") + gained))
	msg(player, true, M.recycled, gained)
	X.sendAlbum(player)
end

-- ---------------------------------------------------------------- titles
if ChaosTitles and ChaosTitles.register then
	ChaosTitles.register("soulalbum", function(player)
		local held = K.titlesOf(cfg, storage(player, "pages"))
		return #held > 0 and held or nil
	end)
end

-- ---------------------------------------------------------------- hooks into the Bestiary
local function hook()
	local b = B()
	if not b then
		return false
	end
	b.killHooks = b.killHooks or {}
	b.damageExtras = b.damageExtras or {}
	b.killHooks.soulalbum = function(credited, e)
		X.onCredited(credited, e)
	end
	b.damageExtras.soulalbum = function(player, e)
		return X.bonusPct(player, e)
	end
	return true
end
X.hook = hook
hook()

-- ---------------------------------------------------------------- protocol, login, logout
local ext = CreatureEvent("ChaosSoulAlbumExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m then
		return
	end
	if Chaos.limited and Chaos.limited(player, "soulalbum." .. tostring(m.action), 300) then
		return
	end
	if not cfg.enabled then
		return msg(player, false, M.disabled)
	end
	hook()
	local d = type(m.data) == "table" and m.data or {}
	local guid = player:getGuid()
	if X.busy[guid] then
		return msg(player, false, M.busy)
	end
	X.busy[guid] = true
	local ok, err = pcall(function()
		if m.action == "open" then
			X.sendAlbum(player)
		elseif m.action == "page" then
			X.sendPage(player, d.k)
		elseif m.action == "buy" then
			buy(player, d.m)
		elseif m.action == "recycle" then
			recycle(player, d.cards == true)
		end
	end)
	X.busy[guid] = nil
	if not ok then
		print("[ChaosSoulAlbum] " .. tostring(err))
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosSoulAlbumLogin")
function login.onLogin(player)
	player:registerEvent("ChaosSoulAlbumExtended")
	player:registerEvent("ChaosSoulAlbumLogout")
	hook()
	if cfg.enabled then
		local ok, err = pcall(function()
			recount(player, stateOf(player))
		end)
		if not ok then
			print("[ChaosSoulAlbum] login: " .. tostring(err))
		end
		if Chaos.send then
			Chaos.send(player, OPCODE, "hello", {})
		end
	end
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosSoulAlbumLogout")
function logout.onLogout(player)
	X.players[player:getGuid()] = nil
	X.busy[player:getGuid()] = nil
	return true
end
logout:type("logout")
logout:register()
