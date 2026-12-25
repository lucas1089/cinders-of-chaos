-- A server restart for the tests of the values that must survive one (Chaos.keepValue): the global storages of this base are
-- memory only, the table server_config is on disk.
--   local restart = dofile("tests/lib/restart.lua")
--   restart.disk()          server_config lives here from now on (db.query, db.escapeString and Chaos.select are wrapped, every
--                           other query goes where it went); returns the rows {config -> text}
--   restart.forget(table)   the restart: every global storage of the mocked Game is gone
local R = {rows = {}}

function R.disk()
	db = db or {}
	local query, select_ = db.query, Chaos.select
	db.escapeString = db.escapeString or function(s) return "'" .. tostring(s):gsub("'", "''") .. "'" end
	db.query = function(sql)
		local key, value = sql:match("INSERT INTO `server_config` %(`config`, `value`%) VALUES %('([^']*)', '([^']*)'%)")
		if key then
			assert(sql:find("ON DUPLICATE KEY UPDATE", 1, true), "a second write replaces the row")
			R.rows[key] = value
			return true
		end
		return not query or query(sql)
	end
	Chaos.select = function(sql, columns)
		local key = sql:match("SELECT `value` FROM `server_config` WHERE `config` = '([^']*)'")
		if key then
			return R.rows[key] and {{value = R.rows[key]}} or {}
		end
		return select_ and select_(sql, columns) or {}
	end
	return R.rows
end

function R.forget(storages)
	for k in pairs(storages) do
		storages[k] = nil
	end
end

return R
