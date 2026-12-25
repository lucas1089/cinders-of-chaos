-- hit_sign_test.lua: a health handler never reads the sign of a hit.
-- Run from server/: luajit tests/hit_sign_test.lua (also lua5.3)
--
-- The engine makes a hit positive once (Game::combatChangeHealth), hands it to the first onHealthChange handler of the
-- creature and negates what a handler returns unless it is a heal (CreatureEvent::executeHealthChange). So the first handler
-- reads 50, every later one reads -50, and which one is first depends on the order the login scripts run in. A handler
-- that asks `primaryDamage > 0` works in a test that calls it alone and never fires in the game. Ask `~= 0`, or take math.abs.

local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("hit_sign_test", "grep", "sort")
local checks, failures = 0, 0
local function check(cond, msg)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. msg)
	end
end

-- lines that may ask for the sign: file -> a part of the line -> why
local ALLOWED = {
	["data/scripts/chaos/itemsets.lua"] = {['has(healer, "mirrorgrace") and primaryDamage > 0'] = "inside the heal branch: a heal is always positive"},
}

-- the lines of `text` that compare a damage argument of an onHealthChange handler with a number and lose one sign
local function signLines(text)
	local out, n, indent, names = {}, 0, nil, nil
	for line in (text .. "\n"):gmatch("(.-)\r?\n") do
		n = n + 1
		local ind, args = line:match("^(%s*)function%s+[%w_.:]+%.onHealthChange%s*%((.-)%)")
		if not args then
			ind, args = line:match("^(%s*)[%w_.]+%.onHealthChange%s*=%s*function%s*%((.-)%)")
		end
		if args then
			local list = {}
			for name in args:gmatch("[%w_.]+") do
				list[#list + 1] = name
			end
			indent, names = ind, {list[3], list[5]}
		elseif indent and line:match("^" .. indent .. "end%f[^%w_]") then
			indent = nil
		elseif indent then
			-- `(damage or 0) > 0` reads as `damage > 0`; the values under math.abs carry no sign
			local code = line:gsub("%-%-.*$", ""):gsub("math%.abs%s*%b()", "ABS"):gsub("%f[%w_]abs%s*%b()", "ABS")
			code = code:gsub("%s+or%s+0%f[^%w_]", ""):gsub("[()]", " ")
			for _, name in ipairs(names) do
				local op = code:match("%f[%w_]" .. name .. "%f[^%w_]%s*([<>]=?)%s*%-?%d")
				-- `damage < 0 and -x or x` hands the sign on; a line about heals knows its sign
				if op and not code:find(name .. "%s*<%s*0%s+and%s+%-") and not code:find("== COMBAT_HEALING", 1, true) then
					out[#out + 1] = {n = n, code = (line:gsub("^%s+", ""))}
					break
				end
			end
		end
	end
	return out
end

-- the rule itself
local function count(body)
	return #signLines("function ev.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)\n\t" ..
		body .. "\nend\n")
end
check(count("if primaryDamage > 0 then") == 1, "the first handler's sign is found")
check(count("elseif (primaryDamage or 0) > 0 or (secondaryDamage or 0) > 0 then") == 1, "with a default too")
check(count("if secondaryDamage >= 1 then") == 1, "in the second part")
check(count("if primaryDamage < 0 then") == 1, "a negative hit only is the same mistake")
check(count("if (primaryDamage or 0) ~= 0 then") == 0, "any non-zero damage is right")
check(count("if math.abs(primaryDamage) + math.abs(secondaryDamage) > 0 then") == 0, "the absolute damage is right")
check(count("local sign = primaryDamage < 0 and -1 or 1") == 0, "handing the sign on is right")
check(count("if primaryType == COMBAT_HEALING and primaryDamage > 0 then") == 0, "a heal is positive")
check(#signLines("if primaryDamage > 0 then\nend\n") == 0, "only inside a health handler")

-- every handler of server/data
local handlers, used = 0, {}
for _, path in ipairs(POSIX.files("grep -rl 'onHealthChange' data --include='*.lua' | sort", "the health handlers of server/data")) do
	local f = io.open(path, "r")
	local text = f and f:read("*a") or ""
	if f then
		f:close()
	end
	handlers = handlers + (text:find("%.onHealthChange%s*%(") and 1 or 0)
	for _, hit in ipairs(signLines(text)) do
		local why
		for part, reason in pairs(ALLOWED[path] or {}) do
			if hit.code:find(part, 1, true) then
				why, used[path .. part] = reason, true
			end
		end
		check(why, path .. ":" .. hit.n .. " reads the sign of a hit: " .. hit.code)
	end
end
check(handlers >= 40, "the health handlers are found (" .. handlers .. ")")
for path, parts in pairs(ALLOWED) do
	for part in pairs(parts) do
		check(used[path .. part], "the allowed line is still there: " .. path .. " " .. part)
	end
end

print(string.format("hit_sign_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
