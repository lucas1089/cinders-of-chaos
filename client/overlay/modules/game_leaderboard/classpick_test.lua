-- luajit classpick_test.lua && lua5.3 classpick_test.lua
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'classpick.lua')
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- the meta's groups as the server sends them (leaderboard.lua sendMeta: one per class, base = the line's base class)
local groups = {
  { key = 1, name = 'Warrior', base = 1 }, { key = 5, name = 'Juggernaut', base = 1 }, { key = 9, name = 'Berserker', base = 1 },
  { key = 2, name = 'Ranger', base = 2 }, { key = 6, name = 'Deadeye', base = 2 }, { key = 10, name = 'Beastmaster', base = 2 },
  { key = 3, name = 'Mystic', base = 3 },
}
local rows = ClassPick.rows(groups, 'All')
eq(#rows, 1 + 3 + 4, 'All, three headers, four ascended classes')
eq(rows[1].kind, 'all', 'All first') eq(rows[1].key, 'all', 'its key') eq(rows[1].text, 'All', 'its text')
eq(rows[2].kind, 'line', 'a base class is a header') eq(rows[2].key, 'L1', 'it asks for the whole line')
eq(rows[2].text, 'Warrior', 'named after the base class') eq(rows[2].depth, 0, 'not indented')
eq(rows[3].key, 5, 'the ascended classes under it') eq(rows[3].depth, 1, 'indented') eq(rows[3].last, false, 'not the last')
eq(rows[4].key, 9, 'second ascended class') eq(rows[4].last, true, 'the last of its line: the connector ends')
eq(rows[5].key, 'L2', 'the next line') eq(rows[7].text, 'Beastmaster', 'the Beastmaster under the Ranger')
eq(rows[8].key, 'L3', 'a line without ascended classes is a header too')
-- a line whose base class comes later, a group without base (an older server), garbage
local odd = ClassPick.rows({ { key = 7, name = 'Lich', base = 4 }, { key = 4, name = 'Necromancer', base = 4 },
  { key = 30, name = 'Other' }, 5, { name = 'no key' }, { key = 0 / 0, name = 'NaN' } }, 'Todas')
eq(#odd, 4, 'All, a header, its class, the flat group')
eq(odd[1].text, 'Todas', 'the All text as given')
eq(odd[2].text, 'Necromancer', 'the header takes the base class name, wherever it is')
eq(odd[3].key, 7, 'the Lich under it')
eq(odd[4].kind, 'class', 'a group without base: a row of its own') eq(odd[4].depth, 0, 'not indented')
eq(#ClassPick.rows(nil, 'All'), 1, 'no groups: only All')
eq(#ClassPick.rows(5, 'All'), 1, 'groups no table: only All')

eq(ClassPick.find(rows, '5').text, 'Juggernaut', 'a key as text finds the class')
eq(ClassPick.find(rows, 'L2').text, 'Ranger', 'a line key')
eq(ClassPick.find(rows, 99), nil, 'no such row')
eq(ClassPick.label(rows, 6), 'Deadeye', 'the label of a class')
eq(ClassPick.label(rows, 'L1'), 'Warrior', 'the label of a line')
eq(ClassPick.label(rows, 'x'), 'All', 'an unknown key shows All')
eq(ClassPick.lineKey(3), 'L3', 'line key') eq(ClassPick.lineKey(3.0), 'L3', 'a float base')

eq(ClassPick.request('all', false), nil, 'All on a weekly board: no filter')
eq(ClassPick.request(nil, false), nil, 'nothing on a weekly board: no filter')
eq(ClassPick.request('all', true), 'all', 'All on the ladder: every class')
eq(ClassPick.request('L2', false), 'L2', 'a line as it is')
eq(ClassPick.request(5, true), 5, 'a class as it is')

eq(ClassPick.popupHeight(8, 22, 300, 4), 180, 'every row fits')
eq(ClassPick.popupHeight(30, 22, 300, 4), 300, 'too many rows: the popup scrolls')
local x, y = ClassPick.popupPos(100, 50, 170, 24, 200, 180, 1280, 720)
eq(x, 100, 'under the dropdown') eq(y, 76, 'two px below it')
x, y = ClassPick.popupPos(1200, 600, 170, 24, 200, 180, 1280, 720)
eq(y, 418, 'above it when the screen ends') eq(x, 1080, 'kept on the screen sideways')

-- pages
local p, n = ClassPick.pages(3, 2)
eq(p, 2, 'a page past the end is the last') eq(n, 2, 'two pages')
p, n = ClassPick.pages(nil, 'x')
eq(p, 1, 'no page: 1') eq(n, 1, 'no count: 1')
p, n = ClassPick.pages(0 / 0, 0 / 0)
eq(p, 1, 'NaN page') eq(n, 1, 'NaN count')
eq(ClassPick.pageText(2, 4), '2 / 4', 'the page picker text')
p, n = ClassPick.pages(1e308, 1 / 0)
eq(n, ClassPick.MAX_PAGES, 'an endless count is cut') eq(p, ClassPick.MAX_PAGES, 'and the page with it')
eq(#ClassPick.pickerPages(2, 4), 4, 'a few pages: all of them')
local pp = ClassPick.pickerPages(500, 1000)
eq(pp[1], 1, 'the first page kept') eq(pp[#pp], 1000, 'the last page kept') eq(#pp, ClassPick.PICKER_PAGES + 2, 'a window round the page')
local seen500 = false
for _, x in ipairs(pp) do seen500 = seen500 or x == 500 end
eq(seen500, true, 'the page shown is listed')
eq(#ClassPick.pickerPages(1, 1000), ClassPick.PICKER_PAGES + 1, 'at the start: the window and the last page')
local s = ClassPick.pager(1, 4)
eq(s.first, false, 'page 1: no first') eq(s.prev, false, 'no previous') eq(s.next, true, 'next') eq(s.last, true, 'last')
s = ClassPick.pager(4, 4)
eq(s.next, false, 'last page: no next') eq(s.prev, true, 'previous')
s = ClassPick.pager(1, 1)
eq(s.first or s.prev or s.next or s.last, false, 'one page: no pager button works')
eq(ClassPick.go('next', 2, 4), 3, 'next') eq(ClassPick.go('prev', 2, 4), 1, 'previous')
eq(ClassPick.go('first', 3, 4), 1, 'first') eq(ClassPick.go('last', 1, 4), 4, 'last')
eq(ClassPick.go('next', 4, 4), 4, 'no page after the last')

-- podium
local top = { { rank = 1, name = 'A' }, { rank = 2, name = 'B' }, { rank = 3, name = 'C' }, { rank = 4, name = 'D' } }
local pod = ClassPick.podium(nil, top, 1)
eq(pod[1].name, 'A', 'page 1: its first three') eq(pod[3].name, 'C', 'third') eq(pod[4], nil, 'three places')
pod = ClassPick.podium({ { rank = 1, name = 'X' } }, top, 2)
eq(pod[1].name, 'X', 'the server podium on any page') eq(pod[2], nil, 'one place only')
eq(ClassPick.podium(nil, top, 2)[1], nil, 'page 2 without a podium: none')
eq(ClassPick.podium({ 5, { name = 'Y' } }, nil, 1)[1].name, 'Y', 'a podium entry that is no table is left out')

-- a podium card: an open place says so, a row shows its name and guild
eq(ClassPick.podiumCard(nil).empty, true, 'no row: an open place')
eq(ClassPick.podiumCard(nil).text, 'No one yet', 'the open place text')
eq(ClassPick.podiumCard({ name = '' }).empty, true, 'a row without a name: open')
local card = ClassPick.podiumCard({ name = 'A', guild = 'Ash' })
eq(card.empty, false, 'a row') eq(card.name, 'A', 'its name') eq(card.guild, 'Ash', 'its guild')
eq(ClassPick.podiumCard({ name = 'A', guild = '' }).guild, nil, 'no guild')

eq(ClassPick.findName(top, ' c '), 3, 'a name in any case, trimmed')
eq(ClassPick.findName({ { name = 'Abel' }, { name = 'Ab' } }, 'ab'), 2, 'the exact name before a longer one')
eq(ClassPick.findName(top, 'z'), nil, 'not in the rows')
eq(ClassPick.findName(top, ''), nil, 'an empty search')

if fails > 0 then error(fails .. ' failure(s)') end
print('classpick_test: OK')
