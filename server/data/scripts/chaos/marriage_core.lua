-- Marriage (O935): the pure rules behind the base priest's wedding script (Lynda.lua, NPC Melys) and our look and login
-- lines. No engine calls: the book reads and writes through a store {load, save, delete, exists, now} that
-- data/lib/chaos_marriage.lua backs with the table chaos_marriage and tests/marriage_test.lua with a table.
--
-- A character's row: {status, spouse, proposedAt, marriedAt}. status is the value the base script compares with its
-- constants: 0 none, 1 PROPOSED_STATUS (a proposal made to `spouse`), 2 PROPACCEPT_STATUS (the proposal was accepted,
-- the celebration waits), 3 MARRIED_STATUS. spouse is a character id, -1 for none (the script writes -1 to clear it).
-- A row with status 0 and no spouse is deleted. One row per character, so one marriage per character.
-- A row whose spouse no longer exists (a deleted character) is cleared when it is read: the partner is free again.
-- Lua 5.1 / LuaJIT / 5.3.

ChaosMarriageCore = ChaosMarriageCore or {}
local M = ChaosMarriageCore

M.NONE = 0
M.PROPOSED = 1
M.PROPACCEPT = 2
M.MARRIED = 3
M.NO_SPOUSE = -1

local function id(v)
	v = tonumber(v)
	if not v or v <= 0 or v ~= math.floor(v) then
		return nil
	end
	return v
end

function M.newBook(store)
	return {store = store, rows = {}}
end

local function now(book)
	return book.store.now and book.store.now() or os.time()
end

local function copy(r)
	local c = {}
	for k, v in pairs(r or {}) do
		c[k] = v
	end
	return c
end

-- the row of a character (a copy is never needed by callers: they only read it), nil for none
function M.row(book, guid)
	guid = id(guid)
	if not guid then
		return nil
	end
	local r = book.rows[guid]
	if r == nil then
		r = book.store.load(guid) or false
		if r and id(r.spouse) and not book.store.exists(r.spouse) then
			book.store.delete(guid)
			r = false
		end
		book.rows[guid] = r
	end
	return r or nil
end

-- forget the cached row (a login, a spouse that could not be named): the next read asks the store again
function M.forget(book, guid)
	guid = id(guid)
	if guid then
		book.rows[guid] = nil
	end
end

-- the spouse named nowhere any more: the row goes (a deleted character frees its partner)
function M.drop(book, guid)
	guid = id(guid)
	if guid then
		book.store.delete(guid)
		book.rows[guid] = false
	end
end

function M.status(book, guid)
	local r = M.row(book, guid)
	return r and tonumber(r.status) or M.NONE
end

function M.spouse(book, guid)
	local r = M.row(book, guid)
	return r and id(r.spouse) or M.NO_SPOUSE
end

local function write(book, guid, r)
	if (r.status or M.NONE) == M.NONE and not id(r.spouse) then
		book.store.delete(guid)
		book.rows[guid] = false
	else
		book.store.save(guid, r)
		book.rows[guid] = r
	end
	return true
end

-- setPlayerMarriageStatus: false for a bad character id or a status outside 0..3
function M.setStatus(book, guid, status)
	guid, status = id(guid), tonumber(status)
	if not guid or not status or status < M.NONE or status > M.MARRIED or status ~= math.floor(status) then
		return false
	end
	local r = copy(M.row(book, guid))
	local was = r.status or M.NONE
	if status == M.PROPOSED and was ~= M.PROPOSED then
		r.proposedAt = now(book)
	elseif status == M.MARRIED and was ~= M.MARRIED then
		r.marriedAt = now(book)
	elseif status == M.NONE then
		r.proposedAt, r.marriedAt = nil, nil
	end
	r.status = status
	return write(book, guid, r)
end

-- setPlayerSpouse: -1 (or anything that is no character id) clears it; a character is never its own spouse
function M.setSpouse(book, guid, spouse)
	guid = id(guid)
	if not guid then
		return false
	end
	spouse = id(spouse)
	if spouse == guid then
		return false
	end
	local r = copy(M.row(book, guid))
	r.status = r.status or M.NONE
	r.spouse = spouse
	return write(book, guid, r)
end

-- a proposal the base script would let through but our rules refuse: the English key (Chaos.t) or nil.
-- a, b = {guid = , account = }; an unknown or own name is left to the script's own answers.
function M.refusal(a, b)
	if not (a and b and id(a.guid) and id(b.guid)) or a.guid == b.guid then
		return nil
	end
	if id(a.account) and a.account == b.account then
		return "You cannot marry a character of your own account."
	end
	return nil
end

-- the Look line of a married character: the key (Chaos.t), its one argument is the spouse's name
function M.lookKey(isSelf, female)
	if isSelf then
		return "Your spouse is %s."
	end
	return female and "She is married to %s." or "He is married to %s."
end

-- the spouse a Look or a login names: only a celebrated marriage, not a proposal, and only when the spouse's row
-- names this character back (a half-written pair shows nothing)
function M.marriedTo(book, guid)
	if M.status(book, guid) ~= M.MARRIED then
		return nil
	end
	local s = M.spouse(book, guid)
	if s <= 0 or M.status(book, s) ~= M.MARRIED or M.spouse(book, s) ~= tonumber(guid) then
		return nil
	end
	return s
end

return M
