-- Pure helpers of the Leaderboards window's class dropdown, podium and pages (no client API), tested by
-- classpick_test.lua (owner 2026-12-08: "na leaderboard, deixe as classes em dropdown").
-- The class dropdown is a tree: "All" first, then each base class as a header row (its whole class line: the base class
-- and its ascended classes, request key "L<base>"), under it its ascended classes, indented with a tree connector. The
-- tree comes from the meta's groups ({key, name, base}: base is the class line's base class, server leaderboard.lua);
-- a group without base is a row of its own (an older server).
ClassPick = {}

ClassPick.ALL = 'all'

-- the request key of a whole class line
function ClassPick.lineKey(base)
  return 'L' .. tostring(math.floor(tonumber(base) or 0))
end

local function keyOk(k)
  return type(k) == 'string' or (type(k) == 'number' and k == k and k ~= math.huge and k ~= -math.huge)
end

-- groups: the meta's list. allText: the "All" row's text. Returns rows in order:
--   {kind = 'all' | 'line' | 'class', key, text, depth (0 header / 1 under a header), last (the last row of its line),
--    base (a line's base class)}
-- The lines keep the order of their first group; inside a line the base class is the header, its ascended classes
-- follow in the meta's order. A line whose base class is missing takes the first group's name.
function ClassPick.rows(groups, allText)
  local out = { { kind = 'all', key = ClassPick.ALL, text = tostring(allText or 'All'), depth = 0 } }
  local lines, order, flat = {}, {}, {}
  for _, g in ipairs(type(groups) == 'table' and groups or {}) do
    if type(g) == 'table' and keyOk(g.key) then
      local base = tonumber(g.base)
      if base and base == base then
        local line = lines[base]
        if not line then
          line = { base = base, kids = {} }
          lines[base] = line
          order[#order + 1] = line
        end
        if g.key == base then
          line.name = tostring(g.name or g.key)
        else
          line.kids[#line.kids + 1] = g
        end
        line.first = line.first or tostring(g.name or g.key)
      else
        order[#order + 1] = { flat = g }
        flat[#flat + 1] = g
      end
    end
  end
  for _, line in ipairs(order) do
    if line.flat then
      out[#out + 1] = { kind = 'class', key = line.flat.key, text = tostring(line.flat.name or line.flat.key), depth = 0 }
    else
      out[#out + 1] = { kind = 'line', key = ClassPick.lineKey(line.base), text = line.name or line.first, depth = 0,
        base = line.base }
      for i, g in ipairs(line.kids) do
        out[#out + 1] = { kind = 'class', key = g.key, text = tostring(g.name or g.key), depth = 1, last = i == #line.kids,
          base = line.base }
      end
    end
  end
  return out
end

-- the row of key (a number or its text are the same key), or nil
function ClassPick.find(rows, key)
  if key == nil then return nil end
  for _, r in ipairs(rows or {}) do
    if r.key == key or tostring(r.key) == tostring(key) then return r end
  end
  return nil
end

-- the text the dropdown shows for key: the row's text, "All" when the key is no row
function ClassPick.label(rows, key)
  local r = ClassPick.find(rows, key) or ClassPick.find(rows, ClassPick.ALL)
  return r and r.text or ''
end

-- the group to send for key: nil for "All" on a weekly board (no filter), "all" on the class ladder (every class), else
-- the key as it is
function ClassPick.request(key, ladder)
  if key == nil or key == ClassPick.ALL then
    return ladder and ClassPick.ALL or nil
  end
  return key
end

-- the height of the popup: every row, at most maxHeight (then it scrolls), plus the frame's padding
function ClassPick.popupHeight(count, rowHeight, maxHeight, pad)
  local h = math.max(1, count or 0) * (rowHeight or 22) + (pad or 0)
  if maxHeight and h > maxHeight then return maxHeight end
  return h
end

-- where the popup goes: under the anchor (x, y, w, h), else above it when it would leave the screen (rootH), kept on the
-- screen sideways (rootW). Returns x, y.
function ClassPick.popupPos(ax, ay, aw, ah, pw, ph, rootW, rootH)
  local x, y = ax, ay + ah + 2
  if rootH and y + ph > rootH then y = math.max(0, ay - ph - 2) end
  if rootW and x + pw > rootW then x = math.max(0, rootW - pw) end
  return x, y
end

-- ---------------------------------------------------------------- pages
ClassPick.MAX_PAGES = 9999   -- no board has more (a server answer past it is cut)
ClassPick.PICKER_PAGES = 60  -- the page picker lists at most this many pages round the one shown

-- the page and page count of a board (anything missing or wrong: 1 of 1)
function ClassPick.pages(page, pages)
  pages = tonumber(pages) or 1
  if pages ~= pages or pages < 1 then pages = 1 end
  pages = math.floor(math.min(pages, ClassPick.MAX_PAGES))
  page = tonumber(page) or 1
  if page ~= page or page < 1 then page = 1 end
  page = math.floor(math.min(page, pages))
  return page, pages
end

-- the pages the page picker lists: all of them, or a window of PICKER_PAGES round the page shown with the first and the
-- last page kept
function ClassPick.pickerPages(page, pages)
  page, pages = ClassPick.pages(page, pages)
  local out = {}
  local max = ClassPick.PICKER_PAGES
  if pages <= max then
    for p = 1, pages do out[#out + 1] = p end
    return out
  end
  local from = math.max(1, math.min(page - math.floor(max / 2), pages - max + 1))
  local to = from + max - 1
  if from > 1 then out[#out + 1] = 1 end
  for p = from, to do out[#out + 1] = p end
  if to < pages then out[#out + 1] = pages end
  return out
end

-- "2 / 4"
function ClassPick.pageText(page, pages)
  page, pages = ClassPick.pages(page, pages)
  return string.format('%d / %d', page, pages)
end

-- which pager buttons work: {first, prev, next, last}
function ClassPick.pager(page, pages)
  page, pages = ClassPick.pages(page, pages)
  return { first = page > 1, prev = page > 1, next = page < pages, last = page < pages }
end

-- the page a pager button goes to
function ClassPick.go(button, page, pages)
  page, pages = ClassPick.pages(page, pages)
  if button == 'first' then return 1 end
  if button == 'prev' then return math.max(1, page - 1) end
  if button == 'next' then return math.min(pages, page + 1) end
  if button == 'last' then return pages end
  return page
end

-- ---------------------------------------------------------------- podium
-- the three podium places: the board's podium (the server's first three, any page), else the first three rows when the
-- rows are of page 1. Returns {[1] = row | nil, [2] = ..., [3] = ...} by rank.
function ClassPick.podium(podium, rows, page)
  local src
  if type(podium) == 'table' and #podium > 0 then
    src = podium
  elseif (tonumber(page) or 1) <= 1 and type(rows) == 'table' then
    src = rows
  else
    src = {}
  end
  local out, n = {}, 0
  for _, r in ipairs(src) do
    if type(r) == 'table' then
      n = n + 1
      if n > 3 then break end
      out[n] = r
    end
  end
  return out
end

-- what a podium card shows: { name, guild } of its row, or { empty = true, text = ClassPick.OPEN_PLACE } when the place
-- has nobody yet (the UI tour showed a bare "1 -", "2 -", "3 -" on a new week). guild is nil when the row has none
-- (leaderboard.lua writes "No guild"). The texts go through tr() where they are shown.
ClassPick.OPEN_PLACE = 'No one yet'

function ClassPick.podiumCard(r)
  if type(r) ~= 'table' or r.name == nil or tostring(r.name) == '' then
    return { empty = true, text = ClassPick.OPEN_PLACE }
  end
  local guild = r.guild
  if guild ~= nil and tostring(guild) == '' then guild = nil end
  return { empty = false, name = r.name, guild = guild }
end

-- the row of a list whose name is name (any case, trimmed), else the first that starts with it; returns its index
function ClassPick.findName(rows, name)
  if type(name) ~= 'string' then return nil end
  name = name:gsub('^%s+', ''):gsub('%s+$', ''):lower()
  if name == '' then return nil end
  local prefix
  for i, r in ipairs(type(rows) == 'table' and rows or {}) do
    local n = type(r) == 'table' and type(r.name) == 'string' and r.name:lower() or ''
    if n == name then return i end
    if not prefix and n:sub(1, #name) == name then prefix = i end
  end
  return prefix
end
