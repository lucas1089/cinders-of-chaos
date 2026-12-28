-- The search of the Settings window (client_chaos_options, O1256), pure parts: the entries one page gives (from the rows
-- of OptionsMirror.plan) and the match of a query against them. A query matches without case or accents when each of its
-- words is in the entry; the name counts first, then the page and section, then the tooltip and a combo box's choices.
-- Tested by optionssearch_test.lua.

OptionsSearch = OptionsSearch or {}
local S = OptionsSearch

S.MIN_CHARS = 2
S.MAX_RESULTS = 40

local function trim(s)
  return (tostring(s or ''):gsub('^%s+', ''):gsub('%s+$', ''))
end

-- the name a result shows: one line, no colon at the end
function S.name(text)
  return trim((trim(text):gsub('%s+', ' '):gsub('%s*:$', '')))
end

-- "Graphics > Effects"; a section named as its page is said once
function S.path(page, section)
  if not section or section == '' or section == page then return page end
  return page .. ' > ' .. section
end

-- the entries of a page's rows. place = {key, page, section, source}: the rail key, the shown names of the page and the
-- section, the id of the base page (mirrored pages only). An entry's `widget` is the control the row was read from.
function S.entries(rows, place)
  local out = {}
  local function add(text, widget, more, weak)
    local name = S.name(text)
    if not name:find('%a') then return end -- a value on its own ("100%")
    out[#out + 1] = {
      name = name, path = S.path(place.page, place.section), key = place.key, source = place.source,
      widget = widget, more = more or '', weak = weak,
    }
  end
  for _, r in ipairs(rows or {}) do
    if r.kind == 'field' then
      local more = r.tip or ''
      if r.control.options then more = more .. ' ' .. table.concat(r.control.options, ' ') end
      add(r.label and r.label.text, r.control.widget, more)
    elseif r.kind == 'check' or r.kind == 'button' then
      add(r.item.text, r.item.widget, r.tip)
    elseif r.kind == 'text' then
      add(r.item.text, r.item.widget, r.tip, true) -- a caption: after the options
    end
  end
  return out
end

function S.active(query)
  return #trim(query) >= S.MIN_CHARS
end

-- how well an entry matches: 1 (the name starts with the query) to 5 (only the tooltip or a choice), nil = no match
local function rank(e, query, words)
  local at = e.fName:find(query, 1, true)
  if at == 1 then return 1 end
  if at and not e.fName:sub(at - 1, at - 1):find('%w') then return 2 end
  local inName, inPath = true, true
  for _, w in ipairs(words) do
    if not e.fName:find(w, 1, true) then
      inName = false
      if not e.fPath:find(w, 1, true) then
        inPath = false
        if not e.fMore:find(w, 1, true) then return nil end
      end
    end
  end
  return inName and 3 or inPath and 4 or 5
end

-- the matching entries, best first (at most MAX_RESULTS), and how many matched. fold: text -> lower case, no accents
function S.find(entries, query, fold)
  fold = fold or string.lower
  local q = trim(fold(trim(query))):gsub('%s+', ' ')
  local words = {}
  for w in q:gmatch('%S+') do words[#words + 1] = w end
  if #words == 0 then return {}, 0 end
  local hits, seen = {}, {}
  for i, e in ipairs(entries) do
    if not e.fName then e.fName, e.fPath, e.fMore = fold(e.name), fold(e.path), fold(e.more) end
    local r = rank(e, q, words)
    local id = e.key .. '\n' .. e.path .. '\n' .. e.name
    if r and not seen[id] then
      seen[id] = true
      hits[#hits + 1] = { entry = e, rank = r + (e.weak and 0.5 or 0), at = i }
    end
  end
  table.sort(hits, function(a, b)
    if a.rank ~= b.rank then return a.rank < b.rank end
    return a.at < b.at
  end)
  local out = {}
  for i = 1, math.min(#hits, S.MAX_RESULTS) do out[i] = hits[i].entry end
  return out, #hits
end

return S
