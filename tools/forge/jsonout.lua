-- Cinders Forge: what its Lua readers share: a value as JSON, in one order in both interpreters. A table marked `_map` is an object even
-- when its keys are numbers. local J = dofile(FOLDER .. "jsonout.lua")
local M = {}

local function sorted(t)
	local keys = {}
	for k in pairs(t) do
		keys[#keys + 1] = k
	end
	table.sort(keys, function(a, b)
		if type(a) == type(b) then
			return a < b
		end
		return tostring(a) < tostring(b)
	end)
	return keys
end

local function json(v)
	local t = type(v)
	if t == "number" then
		return v == math.floor(v) and string.format("%d", v) or string.format("%.4f", v)
	elseif t == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c)
			return string.format("\\u%04x", c:byte())
		end) .. '"'
	elseif t ~= "table" then
		return tostring(v)
	end
	local out = {}
	if not v._map and (#v > 0 or next(v) == nil) then
		for i = 1, #v do
			out[i] = json(v[i])
		end
		return "[" .. table.concat(out, ",") .. "]"
	end
	for _, k in ipairs(sorted(v)) do
		if k ~= "_map" then
			out[#out + 1] = json(tostring(k)) .. ":" .. json(v[k])
		end
	end
	return "{" .. table.concat(out, ",") .. "}"
end

local function map(t)
	t = t or {}
	local out = {_map = true}
	for k, v in pairs(t) do
		out[k] = v
	end
	return out
end

M.sorted, M.json, M.map = sorted, json, map
return M
