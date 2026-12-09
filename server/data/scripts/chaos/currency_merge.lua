-- Currency merge, the engine side (O871; docs/ENDGAME_ATLAS.md section 3, server/README.md "Endgame atlas and currencies
-- (O871)"). Rules: currency_merge_core.lua, numbers: currency_merge_config.lua, tests: server/tests/currency_merge_test.lua.
--
-- * ChaosCurrencyMerge.on(key), .price(key, old), .rate(key): asked by the systems whose old currency is merged (raid.lua for
--   the Sepulchre Marks, trials.lua for the Trial Tokens, candlemarks.lua, battleground.lua for the Honor, pvpzone.lua for the
--   banked Marches embers): while a merge is live they pay and charge Conquest Tokens. .convert(key, n) turns an amount earned
--   after the merge into tokens; .close(key, guid) marks a character's migration of a column still in use as done.
-- * At startup every live merge moves the old balances once (currency_merge_core.lua M.steps: one statement a step, each only
--   touching rows of the step before, so a crash goes on at the next startup without paying twice). A merge whose old table
--   does not exist has nothing to move. The Conquest balance cache is dropped after a move.
-- Assumed engine API (TFS 1.4.2): GlobalEvent startup, db.query. Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosCurrencyMergeCore or not ChaosCurrencyMergeCore.steps then
	dofile("data/scripts/chaos/currency_merge_core.lua")
end
ChaosCurrencyMergeConfig = dofile("data/scripts/chaos/currency_merge_config.lua")

ChaosCurrencyMerge = ChaosCurrencyMerge or {}
local X = ChaosCurrencyMerge
local K = ChaosCurrencyMergeCore
local cfg = ChaosCurrencyMergeConfig

local function log(text)
	print("[Chaos currency] " .. text)
end

function X.on(key)
	return K.row(cfg, key) ~= nil
end

function X.rate(key)
	local r = K.row(cfg, key)
	return r and r.rate or nil
end

function X.price(key, old)
	return K.price(cfg, key, old)
end

-- an amount of the old currency earned after the merge, as whole tokens (rounded down, or up with `up`)
function X.convert(key, amount, up)
	local r = K.row(cfg, key)
	return r and K.convert(amount, r.rate, up) or 0
end

-- O871 phase 4: a system that keeps using the old column after the merge (the Marches keep embers waiting in `banked` for
-- the next exit) closes the character's migration row first (state 2, nothing moved), so a later startup never moves that
-- rest again. INSERT IGNORE: a row the migration wrote stays as it is. Once per character and key while the server runs.
X.closed = X.closed or {}
function X.close(key, guid)
	guid = math.floor(tonumber(guid) or 0)
	if guid <= 0 or not K.row(cfg, key) then
		return false
	end
	local note = key .. ":" .. guid
	if X.closed[note] then
		return true
	end
	if db.query(string.format("INSERT IGNORE INTO `%s` (`player_id`, `kind`, `old_amount`, `new_amount`, `state`, `at`) " ..
			"VALUES (%d, %s, 0, 0, 2, %d)", cfg.table, guid, db.escapeString(key), os.time())) == false then
		return false
	end
	X.closed[note] = true
	return true
end

local function tableExists(name)
	local rows = Chaos.select(string.format("SELECT COUNT(*) AS `n` FROM information_schema.tables WHERE " ..
		"table_schema = DATABASE() AND table_name = %s", db.escapeString(name)), {{"n", "n"}})
	return rows[1] ~= nil and (rows[1].n or 0) > 0
end

-- runs every live merge's steps; returns the number of merges that ran to the end
function X.migrate()
	local problems = K.validate(cfg)
	if #problems > 0 then
		log("config problems, nothing moved: " .. table.concat(problems, "; "))
		return 0
	end
	local cq = ChaosConquestConfig or dofile("data/scripts/chaos/conquest_config.lua")
	if ChaosConquest and ChaosConquest.createTables then
		pcall(ChaosConquest.createTables)
	end
	local done = 0
	for _, row in ipairs(cfg.merges) do
		if K.row(cfg, row.key) then
			local src = K.source(row)
			if not tableExists(src.table) then
				log(row.key .. ": no table " .. src.table .. ", nothing to move")
			else
				local ok = true
				for _, step in ipairs(K.steps(cfg, row, cq.tables, os.time())) do
					if db.query(step.sql) == false then
						log(row.key .. ": step " .. step.stage .. " failed; the next startup goes on from here")
						ok = false
						break
					end
				end
				if ok then
					done = done + 1
					local r = Chaos.select(string.format("SELECT COUNT(*) AS `n`, COALESCE(SUM(`new_amount`), 0) AS `t` FROM `%s` " ..
						"WHERE `kind` = %s AND `state` = 2", cfg.table, db.escapeString(row.key)), {{"n", "n"}, {"t", "n"}})[1]
					if r and (r.n or 0) > 0 then
						log(string.format("%s: %d characters moved, %d Conquest Tokens in all", row.key, r.n, r.t or 0))
					end
				end
			end
		end
	end
	-- balances read before the move are stale
	if ChaosConquest and type(ChaosConquest.bal) == "table" then
		for guid in pairs(ChaosConquest.bal) do
			ChaosConquest.bal[guid] = nil
		end
	end
	return done
end

local startup = GlobalEvent("ChaosCurrencyMerge")
function startup.onStartup()
	local ok, err = pcall(X.migrate)
	if not ok then
		log("migrate: " .. tostring(err))
	end
	return true
end
startup:register()
