-- Shell commands for the tests that list or search files (ls, find, grep, cat, sort, mkdir, rm).
-- Run from the server/ folder: local POSIX = dofile("tests/lib/posix.lua")
--   POSIX.need("name_test", "ls", "grep")  a shell without these commands (the Windows cmd shell) skips the whole
--       test out loud, "SKIP name_test: ...", instead of letting each scan read nothing
--   POSIX.files(cmd, what)  the lines a listing prints; a listing of nothing fails the test
--   POSIX.found(n, what)    fails when a scan went through n == 0 files
local P = {}

P.windows = package.config:sub(1, 1) == "\\"

local function present(cmd)
	if P.windows then
		return false
	end
	local r = os.execute("command -v " .. cmd .. " >/dev/null 2>&1")
	return r == true or r == 0
end

function P.need(test, ...)
	local missing = {}
	for _, cmd in ipairs({...}) do
		if not present(cmd) then
			missing[#missing + 1] = cmd
		end
	end
	if #missing > 0 then
		print(string.format("SKIP %s: needs the POSIX %s %s, not on this shell", test,
			#missing > 1 and "commands" or "command", table.concat(missing, ", ")))
		io.stdout:flush()
		os.exit(0)
	end
end

function P.files(cmd, what)
	local p = assert(io.popen(cmd))
	local out = {}
	for line in p:lines() do
		if line:match("%S") then
			out[#out + 1] = line
		end
	end
	p:close()
	if #out == 0 then
		error("the scan found nothing: " .. what .. " (" .. cmd .. ")", 2)
	end
	return out
end

function P.found(n, what)
	if not n or n == 0 then
		error("the scan went through no file: " .. what, 2)
	end
	return n
end

return P
