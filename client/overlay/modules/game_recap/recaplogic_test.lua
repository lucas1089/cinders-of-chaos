-- luajit recaplogic_test.lua && lua5.3 recaplogic_test.lua (from anywhere; CI runs it from the repo root)
-- Session recap (O889): the server's recap read (bad fields dropped, notes capped), the rows in order with the number
-- writer of the language, a loss marked, time texts, the hello, notes only, nothing to show; the opcode held to the
-- server constant and the message fields held to session_recap_core.lua.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'recaplogic.lua')
local L = RecapLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(c and true or false, true, what) end

eq(L.OPCODE, 177, 'opcode')
local f = io.open(dir .. '../../../../server/data/scripts/chaos/chaos_constants.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  ok(text:find('ChaosOpcodes.sessionRecap = 177', 1, true), 'server constant matches')
end
f = io.open(dir .. '../../../../server/data/scripts/chaos/session_recap_core.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  for _, k in ipairs({ 'xp', 'loot', 'profit', 'kills', 'top', 'drop', 'away', 'notes' }) do
    ok(text:find(k .. ' =', 1, true), 'server field ' .. k)
  end
end
f = io.open(dir .. '../../../base-patches/0234-place-marks-recap-options.patch', 'r')
if f then
  local text = f:read('*a'); f:close()
  ok(text:find('+\tsessionRecap = {', 1, true), 'patch 0234: dataset entry')
  ok(text:find('id: sessionRecap', 1, true), 'patch 0234: checkbox')
  ok(text:find('modules.game_recap', 1, true), 'patch 0234: apply calls this module')
end

eq(L.duration(45), '45s', 'seconds'); eq(L.duration(720), '12m', 'minutes'); eq(L.duration(7500), '2h 05m', 'hours')
eq(L.duration(90000), '1d 01h', 'days'); eq(L.duration(nil), '0s', 'nil')
eq(L.hello(true).data.on, 1, 'hello on'); eq(L.hello(false).data.on, 0, 'hello off')
eq(L.isOn(nil), true, 'default on'); eq(L.isOn(false), false, 'off')

local r = L.parse({ s = 3600, xp = 125000, loot = 48000, profit = -2500, kills = 212, top = { 'Bat', 150 }, drop = 'Crown of Ash',
  at = 1, away = 7200, notes = { 'Ember Blade sold for 12,000 gold', 5, '', 'b', 'c', 'd', 'e' } })
ok(r.session, 'a session'); eq(r.top.name, 'Bat', 'top'); eq(#r.notes, L.MAX_NOTES, 'notes capped, junk dropped')
local fmt = { int = function(n) return '<' .. n .. '>' end }
local rows = L.rows(r, fmt)
local ids = {}
for _, row in ipairs(rows) do ids[#ids + 1] = row.id end
eq(table.concat(ids, ','), 'time,xp,loot,profit,kills,top,drop', 'rows in order')
eq(rows[1].value, '1h 00m', 'time'); eq(rows[2].value, '<125000>', 'the language writer is used')
ok(rows[4].loss, 'a loss is marked'); eq(rows[6].value, 'Bat x<150>', 'top with count')

local notesOnly = L.parse({ notes = { 'sold' }, away = 100 })
ok(notesOnly and not notesOnly.session, 'notes only'); eq(#L.rows(notesOnly), 0, 'no session rows')
eq(L.parse({ away = 100 }), nil, 'nothing to show'); eq(L.parse(nil), nil, 'nil')
eq(L.parse({ s = 'x', notes = {} }), nil, 'bad seconds and no notes')
eq(L.perHour(1000, 1800), 2000, 'per hour'); eq(L.perHour(5, 30), nil, 'too short')

print(string.format('recaplogic_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
