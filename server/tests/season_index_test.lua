-- Run from the server/ folder: luajit tests/season_index_test.lua (and lua5.3; CI runs both)
-- O1185: the season join reads chaos_shop_purchases by character, so a new install and an existing one need the index.
local function read(path)
	local f = assert(io.open(path, "rb"))
	local s = f:read("*a")
	f:close()
	return s
end
local KEY = "KEY `chaos_shop_purchases_player` (`player_id`)"
local ADD = "ADD INDEX IF NOT EXISTS `chaos_shop_purchases_player` (`player_id`)"
for _, path in ipairs({"sql/chaos.sql", "data/scripts/chaos/shop.lua"}) do
	local s = read(path)
	assert(s:find(KEY, 1, true), path .. ": a new table has the index")
	assert(s:find(ADD, 1, true), path .. ": an existing table gets it")
end
print("season_index_test: OK")
