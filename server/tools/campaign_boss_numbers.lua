-- campaign_boss_numbers.lua: the act bosses of the campaign (campaign_bosses_config.lua, with its hitCap), their mechanics profiles
-- (boss_mechanics_config.lua) and the balance config campaign_boss_balance_config.lua, as JSON, for tools/campaign_boss_model.py (O989;
-- server/README.md "Act bosses of the campaign (O966)"). Run from server/: luajit tools/campaign_boss_numbers.lua
-- Prints {"cfg": campaign_bosses_config.lua, "bal": campaign_boss_balance_config.lua, "profiles": {lower boss name: profile}}.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible. No engine calls.
local cfg = dofile("data/scripts/chaos/campaign_bosses_config.lua")
local bal = dofile("data/scripts/chaos/campaign_boss_balance_config.lua")
local mech = dofile("data/scripts/chaos/boss_mechanics_config.lua")

local function json(v)
	local t = type(v)
	if t == "number" then
		return string.format("%.10g", v)
	elseif t == "boolean" then
		return tostring(v)
	elseif t == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c)
			return string.format("\\u%04x", c:byte())
		end) .. '"'
	elseif t == "table" then
		local n = 0
		for _ in pairs(v) do
			n = n + 1
		end
		if n == #v then
			local parts = {}
			for i = 1, n do
				parts[i] = json(v[i])
			end
			return "[" .. table.concat(parts, ",") .. "]"
		end
		local keys = {}
		for k in pairs(v) do
			keys[#keys + 1] = tostring(k)
		end
		table.sort(keys)
		local parts = {}
		for _, k in ipairs(keys) do
			local x = v[k]
			if x == nil then
				x = v[tonumber(k)]
			end
			parts[#parts + 1] = json(k) .. ":" .. json(x)
		end
		return "{" .. table.concat(parts, ",") .. "}"
	end
	return "null"
end

local profiles = {}
for _, b in ipairs(cfg.bosses) do
	local p = mech.profiles[b.name:lower()]
	if p then
		profiles[b.name:lower()] = p
	end
end
print(json({cfg = cfg, bal = bal, profiles = profiles}))
