-- Session recap on reconnect (O889, client game_recap; server/README.md "Session recap (O889)"). At logout the hunt
-- tracker's session (hunt.lua keeps it in memory only, by character) is stored in chaos_session_recap; at the next login
-- the client's hello is answered with it once, plus notes of what happened while away (market.lua calls
-- ChaosSessionRecap.note with the sales of its login delivery). The option Options > Interface "Session recap at login"
-- turns it off in the client (hello on = 0: nothing is sent, the row stays unshown). Pure part: session_recap_core.lua.
-- Assumed engine API (TFS 1.4): CreatureEvent login / logout / extendedopcode, db.query / db.asyncQuery, Player:getGuid,
-- Player:getLastLogout.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/session_recap_core.lua")

ChaosSessionRecap = ChaosSessionRecap or {}
local X = ChaosSessionRecap
local K = ChaosSessionRecapCore
X.config = dofile("data/scripts/chaos/session_recap_config.lua")
local cfg = X.config
local OPCODE = ChaosOpcodes.sessionRecap or cfg.opcode
local T = Chaos.tables.sessionRecap or cfg.table
X.notes = X.notes or {}      -- guid -> {at, list}
X.lastLogout = X.lastLogout or {} -- player id -> the previous logout, read at login

for _, p in ipairs(K.validate(cfg)) do
	print("[session_recap] " .. p)
end

local tableReady = false
local function ensureTable()
	if not tableReady and db and db.query then
		tableReady = db.query(K.createSql(T)) and true or false
	end
	return tableReady
end

-- something that happened while the character was away (said in its language already); shown with the next recap
function X.note(player, text)
	if not cfg.enabled or not player or type(text) ~= "string" or text == "" then
		return false
	end
	local guid = player:getGuid()
	local n = X.notes[guid]
	if not n or os.time() - n.at > (cfg.noteSeconds or 120) then
		n = {at = os.time(), list = {}}
		X.notes[guid] = n
	end
	n.list[#n.list + 1] = text
	return true
end

function X.store(player)
	local H = ChaosHunt
	local s = H and H.sessions and H.sessions[player:getGuid()]
	if not s or not H.elapsed then
		return false
	end
	local sum = K.summary(s, H.elapsed(s, os.time()), H.isSpecial)
	if not K.worth(cfg, sum) or not ensureTable() then
		return false
	end
	db.asyncQuery(K.saveSql(T, player:getGuid(), sum, os.time()))
	return true
end

function X.load(guid)
	if not ensureTable() then
		return nil
	end
	local rows = Chaos.select(K.loadSql(T, guid), {{"ended_at", "n"}, {"seconds", "n"}, {"xp", "n"}, {"loot", "n"},
		{"profit", "n"}, {"kills", "n"}, {"top_name", "s"}, {"top_count", "n"}, {"drop_name", "s"}})
	return K.fromRow(cfg, rows[1], os.time())
end

function X.hello(player, data)
	local guid = player:getGuid()
	if not K.helloOn(data) then
		X.notes[guid] = nil
		return nil
	end
	local now = os.time()
	local sum = X.load(guid)
	local n = X.notes[guid]
	local notes = (n and now - n.at <= (cfg.noteSeconds or 120)) and n.list or {}
	local msg = K.message(cfg, sum, notes, now, X.lastLogout[player:getId()])
	X.notes[guid] = nil
	if sum then
		db.asyncQuery(K.shownSql(T, guid))
	end
	if msg then
		Chaos.send(player, OPCODE, "recap", msg)
	end
	return msg
end

local ext = CreatureEvent("ChaosSessionRecapExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE or not cfg.enabled then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or msg.action ~= "hello" then
		return
	end
	-- one answer per login: a second hello finds the row shown
	if Chaos.limited and Chaos.limited(player, "recap.hello", 2000) then
		return
	end
	local ok, err = pcall(X.hello, player, msg.data)
	if not ok then
		print("[session_recap] " .. tostring(err))
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosSessionRecapLogin")
function login.onLogin(player)
	player:registerEvent("ChaosSessionRecapExtended")
	player:registerEvent("ChaosSessionRecapLogout")
	X.lastLogout[player:getId()] = tonumber(player.getLastLogout and player:getLastLogout() or 0) or 0
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosSessionRecapLogout")
function logout.onLogout(player)
	if cfg.enabled then
		local ok, err = pcall(X.store, player)
		if not ok then
			print("[session_recap] " .. tostring(err))
		end
	end
	X.lastLogout[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()

local startup = GlobalEvent("ChaosSessionRecapStartup")
function startup.onStartup()
	ensureTable()
	return true
end
startup:register()
