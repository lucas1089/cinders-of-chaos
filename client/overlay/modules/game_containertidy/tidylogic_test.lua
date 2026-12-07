-- luajit tidylogic_test.lua && lua5.3 tidylogic_test.lua (from anywhere; CI runs it from the repo root)
-- Container tidy (O889): stacks merged onto the first stack with room, never above 100; empty bags nested into the bag
-- of empty bags, a stale peek guarded; pages; the windows closed at the end; a whole tidy simulated on a fake container
-- where every move is a plain move: the items before and after are the same items (nothing lost, nothing made).
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'tidylogic.lua')
local L = ContainerTidyLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(c and true or false, true, what) end

eq(L.OPCODE, 162, 'opcode')
local f = io.open(dir .. '../../../../server/data/scripts/chaos/chaos_constants.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  ok(text:find('ChaosOpcodes.containerTidy = 162', 1, true), 'server constant matches')
end

-- stacks
local m = L.stackStep({ { slot = 0, id = 3031, count = 40, stackable = true }, { slot = 2, id = 3031, count = 90, stackable = true } })
eq(m.from, 2, 'from the later stack'); eq(m.to, 0, 'onto the first'); eq(m.count, 60, 'only the room')
eq(L.stackStep({ { slot = 0, id = 3031, count = 100, stackable = true }, { slot = 1, id = 3031, count = 5, stackable = true } }), nil, 'a full stack first, a lone stack after: nothing')
eq(L.stackStep({ { slot = 0, id = 1, count = 1 }, { slot = 1, id = 1, count = 1 } }), nil, 'not stackable')
eq(L.stackStep({ { slot = 3, id = 7, count = 2, stackable = true }, { slot = 1, id = 7, count = 2, stackable = true } }).to, 1, 'by slot, not list order')
eq(L.stackStep(nil), nil, 'nothing')

-- the peek
local b = L.parseBags({ cid = 1, e = { 7, 3, 1 }, k = { { 5, 4 }, { 2, 0 } } }, 0)
eq(table.concat(b.empty, ','), '1,3,7', 'empties sorted'); eq(b.keepers[1].slot, 2, 'keepers sorted')
local p = L.parseBags({ e = { 20, 25 }, k = {} }, 20)
eq(p.empty[1], 0, 'page offset'); eq(p.empty[2], 5, 'page offset 2')
eq(#L.parseBags(nil).empty, 0, 'nil peek')

eq(L.bagStep(b).to, 5, 'a keeper with room'); eq(L.bagStep(b).from, 1, 'the first empty bag goes in')
eq(L.bagStep({ empty = { 1, 3 }, keepers = {} }).to, 1, 'no keeper: the first empty bag keeps')
eq(L.bagStep({ empty = { 1, 3 }, keepers = {} }).from, 3, 'the second goes in')
eq(L.bagStep({ empty = { 4 }, keepers = {} }), nil, 'one empty bag: nothing')
eq(L.bagStep({ empty = { 1, 3 }, keepers = {} }, function(s) return s ~= 3 end), nil, 'a stale slot is not moved')
eq(L.bagStep({ empty = { 1 }, keepers = { { slot = 2, free = 0 } } }), nil, 'a full keeper and one bag: nothing')

eq(table.concat(L.toClose({ { id = 3, count = 0, hasParent = true }, { id = 0, count = 0, hasParent = false },
  { id = 1, count = 2, hasParent = true } }), ','), '3', 'only empty inner bags close')
eq(L.peek(4).data.cid, 4, 'peek'); ok(L.buttonSize(true) > L.buttonSize(false), 'a bigger button on a phone')
ok(L.buttonSize(false) >= 20 and L.buttonSize(true) >= 32, 'kit hit sizes: 20 on desktop, 32 on a phone')
ok(L.glyphSize(false) < L.buttonSize(false) and L.glyphSize(true) < L.buttonSize(true), 'the glyph sits inside the hit area')
eq(L.contentsTop(false), nil, 'desktop keeps the base contents top')
ok(L.contentsTop(true) >= 2 + L.buttonSize(true), 'a phone: the contents start under the button')

-- a whole tidy on a fake container (the server rules of a move: onto a bag goes inside, onto the same stack merges)
local slots = {
  { id = 3031, count = 60, stackable = true }, { id = 2854, bag = {} }, { id = 3031, count = 70, stackable = true },
  { id = 268, count = 3, stackable = true }, { id = 2854, bag = {} }, { id = 3031, count = 50, stackable = true },
  { id = 2853, bag = { { id = 1 } } }, { id = 2854, bag = {} }, { id = 268, count = 5, stackable = true },
}
local function total()
  local t = {}
  local function walk(list)
    for _, it in ipairs(list) do
      local key = it.id
      t[key] = (t[key] or 0) + (it.count or 1)
      if it.bag then walk(it.bag) end
    end
  end
  walk(slots)
  return t
end
local before = total()
local function items()
  local out = {}
  for i, it in ipairs(slots) do out[#out + 1] = { slot = i - 1, id = it.id, count = it.count or 1, stackable = it.stackable } end
  return out
end
local function doMove(from, to, count)
  local src, dst = slots[from + 1], slots[to + 1]
  if dst.bag then
    table.insert(dst.bag, table.remove(slots, from + 1))
  elseif dst.stackable and dst.id == src.id then
    dst.count = dst.count + count
    src.count = src.count - count
    if src.count == 0 then table.remove(slots, from + 1) end
  end
end
local function peek()
  local e, k = {}, {}
  for i, it in ipairs(slots) do
    if it.bag then
      local only = #it.bag > 0
      for _, s in ipairs(it.bag) do if not (s.bag and #s.bag == 0) then only = false end end
      if #it.bag == 0 then e[#e + 1] = i - 1 elseif only then k[#k + 1] = { i - 1, 8 - #it.bag } end
    end
  end
  return { e = e, k = k }
end
local steps = 0
while steps < L.MAX_STEPS do
  local s = L.stackStep(items())
  if not s then break end
  doMove(s.from, s.to, s.count); steps = steps + 1
end
while steps < L.MAX_STEPS do
  local bm = L.bagStep(L.parseBags(peek(), 0), function(sl) return slots[sl + 1] and slots[sl + 1].bag ~= nil end)
  if not bm then break end
  doMove(bm.from, bm.to, 1); steps = steps + 1
end
local after = total()
for id, n in pairs(before) do eq(after[id], n, 'item ' .. id .. ' kept') end
for id, n in pairs(after) do eq(before[id], n, 'no item ' .. id .. ' made') end
local stacks, bagsTop = 0, 0
for _, it in ipairs(slots) do
  if it.id == 3031 then stacks = stacks + 1 end
  if it.id == 2854 then bagsTop = bagsTop + 1 end
end
eq(stacks, 2, 'gold in two stacks (100 + 80)'); eq(bagsTop, 1, 'the three empty bags in one')
ok(steps < 10, 'a few moves (' .. steps .. ')')

print(string.format('tidylogic_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
