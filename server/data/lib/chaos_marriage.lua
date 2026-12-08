-- Marriage (O935): the global functions the base priest's script (data/npc/scripts/Lynda.lua, NPC Melys) calls and that
-- nothing else defines, backed by the table chaos_marriage (server/sql/chaos_marriage.sql). Rules: marriage_core.lua,
-- numbers: marriage_config.lua, the look and login lines: scripts/chaos/marriage.lua. server/README.md "Marriage (O935)".
--
--   PROPOSED_STATUS = 1, PROPACCEPT_STATUS = 2, MARRIED_STATUS = 3 (0 none)
--   getPlayerMarriageStatus(guid)      a number, 0 when the character has no row
--   getPlayerSpouse(guid)              a character id, -1 for none
--   setPlayerMarriageStatus(guid, s)   true / false (a bad id or status)
--   setPlayerSpouse(guid, spouse)      true / false; -1 clears
--   getPlayerNameById(guid)            the character's name, "" when there is none (the script concatenates it)
--   ITEM_WEDDING_RING, ITEM_ENGRAVED_WEDDING_RING (2121, 10502)
-- Each global is defined only when nothing defines it yet. Loaded by marriage.lua (revscripts) and by data/npc/lib/npc.lua
-- (tools/patch_base_npcs.py step 8); loading it again keeps the cache. ChaosMarriage.refusal / divorceFeeNote /
-- payDivorce / divorceFeeMissing are the hooks step 8 puts into Lynda.lua. Lua 5.1 / LuaJIT / 5.3.

if not ChaosMarriageCore then
	dofile("data/scripts/chaos/marriage_core.lua")
end
ChaosMarriage = ChaosMarriage or {}
local X = ChaosMarriage
local M = ChaosMarriageCore

X.config = X.config or dofile("data/scripts/chaos/marriage_config.lua")
local cfg = X.config

local function log(text)
	print("[Chaos marriage] " .. text)
end

local function try(what, fn, ...)
	local ok, a = pcall(fn, ...)
	if not ok then
		log(what .. ": " .. tostring(a))
		return nil
	end
	return a
end

local function num(res, col)
	if result.getNumber then
		return result.getNumber(res, col)
	end
	return result.getDataInt(res, col)
end

local function str(res, col)
	if result.getString then
		return result.getString(res, col)
	end
	return result.getDataString(res, col)
end

-- one value of the first row of a query, nil when none
local function one(query, col, text)
	local res = db.storeQuery(query)
	if not res then
		return nil
	end
	local v = text and str(res, col) or num(res, col)
	result.free(res)
	return v
end

X.store = X.store or {
	load = function(guid)
		return try("load", function()
			local res = db.storeQuery(string.format("SELECT `status`, `spouse_id`, `proposed_at`, `married_at` FROM `%s` " ..
				"WHERE `player_id` = %d", cfg.table, guid))
			if not res then
				return nil
			end
			local r = {status = num(res, "status"), spouse = num(res, "spouse_id"), proposedAt = num(res, "proposed_at"),
				marriedAt = num(res, "married_at")}
			result.free(res)
			if (r.spouse or 0) <= 0 then
				r.spouse = nil
			end
			return r
		end)
	end,
	save = function(guid, r)
		local spouse = (tonumber(r.spouse) or 0) > 0 and tostring(math.floor(r.spouse)) or "NULL"
		try("save", db.query, string.format("INSERT INTO `%s` (`player_id`, `spouse_id`, `status`, `proposed_at`, " ..
			"`married_at`) VALUES (%d, %s, %d, %d, %d) ON DUPLICATE KEY UPDATE `spouse_id` = VALUES(`spouse_id`), " ..
			"`status` = VALUES(`status`), `proposed_at` = VALUES(`proposed_at`), `married_at` = VALUES(`married_at`)",
			cfg.table, guid, spouse, tonumber(r.status) or 0, tonumber(r.proposedAt) or 0, tonumber(r.marriedAt) or 0))
	end,
	delete = function(guid)
		try("delete", db.query, string.format("DELETE FROM `%s` WHERE `player_id` = %d", cfg.table, guid))
	end,
	exists = function(guid)
		-- a failed query counts as there: a database hiccup never divorces anyone
		local found = try("exists", function()
			return one(string.format("SELECT `id` FROM `players` WHERE `id` = %d", guid), "id") ~= nil
		end)
		return found ~= false
	end,
	now = function()
		return os.time()
	end,
}
X.book = X.book or M.newBook(X.store)

function X.ensureTable()
	try("table", db.query, string.format("CREATE TABLE IF NOT EXISTS `%s` (`player_id` int(11) NOT NULL, " ..
		"`spouse_id` int(11) DEFAULT NULL, `status` tinyint(3) unsigned NOT NULL DEFAULT 0, " ..
		"`proposed_at` int(10) unsigned NOT NULL DEFAULT 0, `married_at` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"PRIMARY KEY (`player_id`), KEY `spouse` (`spouse_id`), " ..
		"FOREIGN KEY (`player_id`) REFERENCES `players` (`id`) ON DELETE CASCADE, " ..
		"FOREIGN KEY (`spouse_id`) REFERENCES `players` (`id`) ON DELETE CASCADE) ENGINE=InnoDB DEFAULT CHARSET=utf8",
		cfg.table))
end

-- a character's name by id, nil when there is none
function X.nameOf(guid)
	guid = tonumber(guid)
	if not guid or guid <= 0 then
		return nil
	end
	local name = try("name", one, string.format("SELECT `name` FROM `players` WHERE `id` = %d", guid), "name", true)
	if type(name) == "string" and name ~= "" then
		return name
	end
	return nil
end

local function accountOf(guid)
	return try("account", one, string.format("SELECT `account_id` FROM `players` WHERE `id` = %d", guid), "account_id")
end

function X.text(player, key, ...)
	if Chaos and Chaos.t then
		return Chaos.t(player, key, ...)
	end
	return string.format(key, ...)
end

-- the spouse's name of a married character, nil for none; a spouse that cannot be named any more frees the row
function X.spouseName(guid)
	local s = M.marriedTo(X.book, guid)
	if not s then
		return nil
	end
	local name = X.nameOf(s)
	if not name and not X.store.exists(s) then
		M.drop(X.book, guid)
	end
	return name
end

-- ------------------------------------------------------------------ hooks of Lynda.lua (patch_base_npcs.py step 8)
-- a proposal our rules refuse (same account): the text for the player, nil to let the script go on
function X.refusal(player, candidate)
	candidate = tonumber(candidate) or 0
	if not player or candidate <= 0 then
		return nil
	end
	local key = M.refusal({guid = player:getGuid(), account = player:getAccountId()},
		{guid = candidate, account = accountOf(candidate)})
	return key and X.text(player, key) or nil
end

function X.divorceFee()
	return math.max(0, math.floor(tonumber(cfg.divorceFee) or 0))
end

-- " A divorce costs N gold." after the priest's question, "" when it is free
function X.divorceFeeNote(player)
	local fee = X.divorceFee()
	if fee <= 0 then
		return ""
	end
	return " " .. X.text(player, "A divorce costs %d gold.", fee)
end

function X.divorceFeeMissing(player)
	return X.text(player, "You need %d gold for the divorce.", X.divorceFee())
end

-- takes the fee (carried coins, then the bank); true when paid or free
function X.payDivorce(player)
	local fee = X.divorceFee()
	if fee <= 0 then
		return true
	end
	if ChaosPay and ChaosPay.pay then
		return ChaosPay.pay(player, fee) and true or false
	end
	if player.removeTotalMoney then
		return player:removeTotalMoney(fee) and true or false
	end
	return player:removeMoney(fee) and true or false
end

-- ------------------------------------------------------------------ the globals of the base script
PROPOSED_STATUS = PROPOSED_STATUS or M.PROPOSED
PROPACCEPT_STATUS = PROPACCEPT_STATUS or M.PROPACCEPT
MARRIED_STATUS = MARRIED_STATUS or M.MARRIED
ITEM_WEDDING_RING = ITEM_WEDDING_RING or cfg.weddingRing
ITEM_ENGRAVED_WEDDING_RING = ITEM_ENGRAVED_WEDDING_RING or cfg.engravedRing

if type(getPlayerMarriageStatus) ~= "function" then
	function getPlayerMarriageStatus(guid)
		return M.status(ChaosMarriage.book, guid)
	end
end
if type(getPlayerSpouse) ~= "function" then
	function getPlayerSpouse(guid)
		return M.spouse(ChaosMarriage.book, guid)
	end
end
if type(setPlayerMarriageStatus) ~= "function" then
	function setPlayerMarriageStatus(guid, status)
		return M.setStatus(ChaosMarriage.book, guid, status)
	end
end
if type(setPlayerSpouse) ~= "function" then
	function setPlayerSpouse(guid, spouse)
		return M.setSpouse(ChaosMarriage.book, guid, spouse)
	end
end
if type(getPlayerNameById) ~= "function" then
	function getPlayerNameById(guid)
		return ChaosMarriage.nameOf(guid) or ""
	end
end
