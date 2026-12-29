-- luajit revealmap_core_test.lua && lua5.3 revealmap_core_test.lua (CI runs every client/overlay/modules/*/*_test.lua)
-- The rules (revealmap_core.lua), then the module on a fake engine: download, a file already there, the own map saved
-- first and never written over, a new world, off again, a bad download, the end of the game and of the module.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local Sandbox = dofile(dir .. '../../../tools/sandbox_load.lua')
local fails, count = 0, 0
local function eq(a, b, what)
  count = count + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local A, B = ('a'):rep(64), ('b'):rep(64)
local function state(sha, size)
  return { action = 'state', data = { on = true, name = sha:sub(1, 32) .. '.otmm', sha256 = sha, size = size } }
end

-- ---------------------------------------------------------------- fake engine
local files, mem, log, http, sent, events, handler, online = {}, nil, {}, {}, {}, {}, nil, false
local hooks = {}
g_logger = { info = function(t) log[#log + 1] = t end }
g_resources = {
  fileExists = function(p) return files[p] ~= nil end,
  fileSha256 = function(p) return files[p] and files[p].sha end,
  writeFileContents = function(p, body) files[p] = { sha = body:sub(1, 1):rep(64), map = body }; return true end,
  deleteFile = function(p) files[p] = nil; return true end,
}
g_minimap = {
  clean = function() mem = '' end,
  loadOtmm = function(p) if not files[p] or files[p].broken then return false end mem = files[p].map; return true end,
  saveOtmm = function(p) files[p] = { map = mem, sha = 'own' } end,
}
local engineSave, engineLoad = g_minimap.saveOtmm, g_minimap.loadOtmm
g_http = { get = function(url) http[#http + 1] = { url = url }; return #http end, cancel = function(id) http[id].cancelled = true end }
g_game = {
  getProtocolGame = function() return { sendExtendedOpcode = function(_, op, buf) sent[#sent + 1] = op .. ' ' .. buf end } end,
  getLocalPlayer = function() return { getPosition = function() return { x = 1, y = 2, z = 7 } end } end,
  isOnline = function() return online end,
}
ProtocolGame = { registerExtendedOpcode = function(op, fn) handler = { op = op, fn = fn } end, unregisterExtendedOpcode = function() handler = nil end }
json = { encode = function(t) return t.action end, decode = function(t) return t end }
connect = function(obj, h) hooks[obj] = hooks[obj] or {}; for k, f in pairs(h) do hooks[obj][k] = f end end
disconnect = function(obj, h) for k in pairs(h) do hooks[obj][k] = nil end end
scheduleEvent = function(fn, ms) events[#events + 1] = { fn = fn, ms = ms }; return #events end
removeEvent = function(id) events[id].removed = true end
Services = { update = { manifest = 'https://site.example/updates/live/manifest.json' } }
local widget = { loads = 0, isDestroyed = function() return false end, setCameraPosition = function(s, p) s.cam = p end, setCrossPosition = function() end }
widget.load = function(s) s.loads = s.loads + 1 end
modules = { game_minimap = { MinimapLoader = { loaded = true, otmmLoaded = true }, minimapWidget = widget } }

local env = Sandbox.load(dir, 'game_revealmap')
local C = env.RevealMapCore

-- ---------------------------------------------------------------- the rules
eq(C.parse(state(A, 5)).sha256, A, 'a file')
eq(C.parse({ action = 'state', data = { on = false } }).on, false, 'off')
eq(C.parse({ action = 'state', data = {} }), nil, 'no on')
eq(C.parse({ action = 'other', data = { on = false } }), nil, 'another action')
eq(C.parse(nil), nil, 'nil')
eq(C.parse(state(A, 0)), nil, 'an empty file')
eq(C.parse(state(A, 1.5)), nil, 'half a byte')
eq(C.parse(state(A, C.MAX_BYTES + 1)), nil, 'too big')
eq(C.parse(state(('A'):rep(64), 5)), nil, 'not a lower case hash')
local bad = state(A, 5); bad.data.name = '../../x.otmm'
eq(C.parse(bad), nil, 'a name that is not the hash')
eq(C.url('https://site.example/updates/live/manifest.json', 'n.otmm'), 'https://site.example/revealmap/n.otmm', 'the url')
eq(C.url('https://site.example:8443/m.json', 'n'), 'https://site.example:8443/revealmap/n', 'with a port')
eq(C.url('http://site.example/m.json', 'n'), nil, 'https only')
eq(C.url('https://site.example', 'n'), nil, 'no path')
eq(C.url('https://user@evil/m', 'n'), nil, 'no user part')
eq(C.url(nil, 'n'), nil, 'no manifest')

-- ---------------------------------------------------------------- the module
-- as the engine answers: the error is always text, '' when there is none
local function get(id, body, status, err) hooks[g_http].onGet(id, http[id].url, err or '', { status = status or 200, body = body, error = err or '' }) end
local function receive(msg) handler.fn(nil, handler.op, msg) end
env.init()
eq(handler.op, 142, 'opcode 142')
hooks[g_game].onGameStart()
eq(sent[1], '142 hello', 'hello at the game start')

mem = 'walked'
receive(state(A, 5))
eq(http[1].url, 'https://site.example/revealmap/' .. ('a'):rep(32) .. '.otmm', 'asks the site')
eq(mem, 'walked', 'the own map stays until the file is here')
get(1, 'aaaaa')
eq(mem, 'aaaaa', 'the whole map is in')
eq(files['/minimap.otmm'].map, 'walked', 'the own map was saved first')
eq(widget.loads, 1, 'the widget reads its marks again')
eq(widget.cam and widget.cam.z, 7, 'the camera is on the character')
g_minimap.saveOtmm('/minimap.otmm')
eq(files['/minimap.otmm'].map, 'walked', 'the logout writes nothing over the own map')
g_minimap.saveOtmm('/other')
eq(files['/other'].map, 'aaaaa', 'another path is written as ever')
g_minimap.clean(); g_minimap.loadOtmm('/minimap.otmm')
eq(mem, 'aaaaa', 'a load of the own map gives the whole one')

receive(state(A, 5))
eq(#http, 1, 'the same file again: nothing')
receive(state(B, 5)); get(2, 'bbbbb')
eq(mem, 'bbbbb', 'a new world, a new file')
eq(files['/minimap.otmm'].map, 'walked', 'the own map is not saved from the revealed one')

receive({ action = 'state', data = { on = false } })
eq(mem, 'walked', 'off: the own map is back')
eq(files['/minimap.otmm.beta'], nil, 'the revealed file is gone')
g_minimap.saveOtmm('/minimap.otmm')
eq(files['/minimap.otmm'].map, 'walked', 'and is saved again as ever')
receive({ action = 'state', data = { on = false } })
eq(mem, 'walked', 'off twice: nothing')

files['/minimap.otmm.beta'] = { sha = A, map = 'disk' }
receive(state(A, 5))
eq(#http, 2, 'a file already here is not asked for')
eq(mem, 'disk', 'it is shown at once')
receive({ action = 'state', data = { on = false } })

-- a download that fails: twice again, then the own map stays
receive(state(A, 5)); get(3, 'aaaa')
eq(events[1].ms, 5000, 'short: again after 5 s')
events[1].fn(); get(4, 'xxxxx')
eq(files['/minimap.otmm.beta'], nil, 'a wrong hash is deleted')
eq(events[2].ms, 30000, 'again after 30 s')
events[2].fn(); get(5, '', 404)
eq(#events, 2, 'then no more')
eq(mem, 'walked', 'the own map stays')
receive(state(A, 5)); get(6, 'aaaaa', 200, 'timeout')
eq(#events, 3, 'an error is no answer')
hooks[g_game].onGameEnd()
eq(events[3].removed, true, 'the game ends: no retry')
receive(state(A, 5)); hooks[g_game].onGameEnd()
eq(http[7].cancelled, true, 'the game ends: the download stops')
get(7, 'aaaaa')
eq(mem, 'walked', 'a late answer does nothing')

-- a file the engine cannot read
files['/minimap.otmm.beta'] = { sha = A, map = 'x', broken = true }
receive(state(A, 5))
eq(mem, 'walked', 'the own map comes back')
eq(files['/minimap.otmm.beta'], nil, 'the unreadable file is deleted')

-- no https manifest: a client run from source
Services.update.manifest = ''
receive(state(A, 5))
eq(#http, 7, 'nothing is asked')
Services.update.manifest = 'https://site.example/updates/live/manifest.json'
receive('nonsense')

-- the client closes with the whole map up: the base saves once more
receive(state(A, 5)); get(8, 'aaaaa')
eq(mem, 'aaaaa', 'shown again')
env.terminate()
local l = modules.game_minimap.MinimapLoader
eq(l.loaded or l.otmmLoaded, false, 'the base has no map to save, and reads its own next time')
eq(g_minimap.saveOtmm, engineSave, 'the engine function is back')
eq(g_minimap.loadOtmm, engineLoad, 'the other one too')
eq(files['/minimap.otmm'].map, 'walked', 'the own map is as it was')

print(('revealmap_core: %d checks, %d failures'):format(count, fails))
if fails > 0 then os.exit(1) end
