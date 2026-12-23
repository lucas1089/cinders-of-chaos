-- The one way a Lua test leaves a part out: the rules of tools/ci/testskip.py (docs/CI.md "Skipped tests").
-- From server/: local SKIP = dofile("../tools/ci/testskip.lua"); from the repository root: dofile("tools/ci/testskip.lua")
--   SKIP.part("name_test.lua", key, what)   the part `what` is left out for want of `key`: on CI the test fails unless
--       tools/ci/allowed_skips.tsv has the row (test, key); else "SKIPPED test [key]: what", and the verdict of the
--       test (a print that ends in OK or passed) reads PARTIAL
--   SKIP.python("name_test.lua", what)      true when python3 runs, else SKIP.part(test, "python3", what)
local S = {}

local HERE = (debug.getinfo(1, "S").source:match("^@(.*[/\\])") or "./")
local CI = (os.getenv("CI") or "") ~= ""
local left = {}
local say = print

function S.allowed(test, key)
	for line in io.lines(HERE .. "allowed_skips.tsv") do
		local t, k, why = line:gsub("\r$", ""):match("^([^#\t][^\t]*)\t([^\t]+)\t(.+)$")
		if t and k == key and (t == test or t:sub(-#test - 1) == "/" .. test) then
			return why, t
		end
	end
	return nil
end

-- a verdict line: the last word is OK or passed (a bracket after it allowed), or it ends in "0 failures" / "0 failed"
function S.mark(text)
	if text:match("%f[%d]0 fail%a*%.?%s*$") then
		return text .. ", PARTIAL"
	end
	local head, word, tail = text:match("^(.*%f[%w])(%a+)([.!]?%s*%b())%s*$")
	if not head then
		head, word, tail = text:match("^(.*%f[%w])(%a+)([.!]?%s*)$")
	end
	if word == "OK" or word == "ok" or word == "passed" or word == "PASSED" then
		return head .. "PARTIAL" .. tail
	end
	return text
end

function S.part(test, key, what)
	if left[key] then
		return
	end
	left[key] = true
	if CI then
		local why, path = S.allowed(test, key)
		if not why then
			io.stdout:flush()
			io.stderr:write(string.format("SKIP REFUSED: %s needs %s for %s. Install it in the job of ci.yml, or give the "
				.. "part a row in tools/ci/allowed_skips.tsv (docs/CI.md \"Skipped tests\").\n", test, key, what))
			os.exit(1)
		end
		test, what = path, what .. ": " .. why
	end
	local line = string.format("SKIPPED %s [%s]: %s", test, key, what)
	say(line)
	local summary = CI and os.getenv("GITHUB_STEP_SUMMARY")
	local f = summary and summary ~= "" and io.open(summary, "a")
	if f then
		f:write("- " .. line .. "\n")
		f:close()
	end
	print = function(...)
		local n, out = select("#", ...), {}
		for i = 1, n do
			out[i] = tostring((select(i, ...)))
		end
		say(S.mark(table.concat(out, "\t")))
	end
end

function S.python(test, what)
	local p = io.popen and io.popen("python3 -V 2>&1")
	local out = p and p:read("*a") or ""
	if p then
		p:close()
	end
	if out:find("Python 3", 1, true) then
		return true
	end
	S.part(test, "python3", what)
	return false
end

return S
