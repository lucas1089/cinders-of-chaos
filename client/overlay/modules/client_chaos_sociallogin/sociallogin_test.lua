-- luajit sociallogin_test.lua && lua5.3 sociallogin_test.lua (from the repository root or this folder)
-- The glue of sociallogin.lua on a fake engine: a done login reaches the stock login with the account and the one-time
-- token (O1112: the field was emptied before the scheduled login read it), and the token is never saved.
-- The stock login below keeps the three rules of the base's entergame.lua that matter here: doLogin only schedules
-- performLogin, an argument wins over its field, and a password goes to the settings only without a gtoken.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local TOKEN = 'chaos-sso1:' .. string.rep('0f', 32)
local RID = string.rep('a', 32)
local SITE = 'https://www.example.org/'

local function run(remember, autologin, saved, twice)
  local queue, settings, logins, opened, adopted, boxes = {}, { password = saved }, {}, {}, nil, {}
  local function widget(text, checked)
    return { text = text or '', checked = checked,
      isDestroyed = function(w) return w.dead == true end, destroy = function(w) w.dead = true end,
      getText = function(w) return w.text end, setText = function(w, v) w.text = v end,
      isChecked = function(w) return w.checked end, setChecked = function(w, v) w.checked = v end }
  end
  local fields = { accountNameTextEdit = widget('old'), accountPasswordTextEdit = widget('typed'),
    accountTokenTextEdit = widget('123'), rememberPasswordBox = widget('', remember), autoLoginBox = widget('', autologin) }
  local form = widget()
  function form:getChildById(id) return fields[id] end
  local G = {}
  local start
  local answers = {
    providers = { ok = true, providers = { { key = 'google' } } },
    begin = { ok = true, rid = RID, poll = string.rep('b', 64), code = 'ABCD-2345', interval = 2, expiresIn = 600,
      url = SITE .. 'page?plugin=chaos&p=sociallogin&rid=' .. RID },
    poll = { ok = true, account = 'ccabcdefghij', password = TOKEN, apiToken = string.rep('e', 64), apiExpiresIn = 1800 },
  }
  local env = setmetatable({
    tr = function(s) return s end,
    json = { encode = function(v) return v end, decode = function(v) return answers[v] end },
    HTTP = { post = function(_, body, cb) cb(body.action) end },
    Services = { account = SITE .. 'chaos_client_api.php' },
    scheduleEvent = function(f) queue[#queue + 1] = f return f end,
    removeEvent = function() end,
    displayCancelBox = function(_, text) boxes[#boxes + 1] = text return widget() end,
    displayErrorBox = function(_, text) error('error box: ' .. text) end,
    g_platform = { openUrl = function(url) opened[#opened + 1] = url end },
    g_ui = { getRootWidget = function() return { recursiveGetChildById = function() return form end } end },
    modules = {
      client_chaos_login = { ChaosLogin = { setSocial = function(_, f) start = f or start end } },
      client_chaos_charselect = { ChaosAccountApi = { adopt = function(token) adopted = token end } },
    },
  }, { __index = _G })
  env.EnterGame = {
    doLogin = function(account, password, token, host, gtoken)
      env.scheduleEvent(function()
        G.account = account or fields.accountNameTextEdit:getText()
        G.password = password or fields.accountPasswordTextEdit:getText()
        G.token = token or fields.accountTokenTextEdit:getText()
        G.host, G.gtoken = host, gtoken or ''
        if G.password == '' then return end
        logins[#logins + 1] = G
        -- performLogin saves here, and finishCharacterList again when the list has come
        if fields.rememberPasswordBox:isChecked() and G.gtoken == '' then settings.password = G.password end
      end)
    end,
  }
  for _, name in ipairs({ 'sociallogin_core.lua', 'sociallogin.lua' }) do
    local chunk
    if setfenv then
      chunk = setfenv(assert(loadfile(dir .. name)), env)
    else
      chunk = assert(loadfile(dir .. name, 't', env))
    end
    chunk()
  end
  local function drain()
    for _ = 1, 50 do
      local f = table.remove(queue, 1)
      if not f then return end
      f()
    end
    error('the queue never empties')
  end
  env.init()
  drain()
  local early = env.ChaosSocialLogin.again('note')
  start('google')
  drain()
  local again
  if twice then
    again = env.ChaosSocialLogin.again('Newbie was created.')
    drain()
  end
  return { early = early, again = again, boxes = boxes, logins = logins, settings = settings, fields = fields, opened = opened, adopted = adopted }
end

for _, case in ipairs({ { false, false }, { true, false }, { true, true } }) do
  local r = run(case[1], case[2], 'kept')
  local what = 'remember ' .. tostring(case[1]) .. ', auto ' .. tostring(case[2]) .. ': '
  eq(#r.opened, 1, what .. 'the code page once')
  eq(#r.logins, 1, what .. 'one login')
  local login = r.logins[1] or {}
  eq(login.account, 'ccabcdefghij', what .. 'the account')
  eq(login.password, TOKEN, what .. 'the one-time token')
  eq(login.token, '', what .. 'no authenticator token of an earlier try')
  eq(login.host, nil, what .. 'the chosen server')
  eq(r.adopted, string.rep('e', 64), what .. 'the website token')
  eq(r.settings.password, 'kept', what .. 'the one-time token is not saved')
  eq(r.fields.accountNameTextEdit:getText(), 'ccabcdefghij', what .. 'the account is shown')
  eq(r.fields.accountPasswordTextEdit:getText(), '', what .. 'the token is not in the password field')
  eq(r.fields.rememberPasswordBox:isChecked(), case[1], what .. 'the remember box as it was')
  eq(r.fields.autoLoginBox:isChecked(), case[2], what .. 'the auto login box as it was')
end

-- the token is used up: the same provider once more
local r = run(false, false, 'kept', true)
eq(r.early, false, 'again: nothing before a first login')
eq(r.again, true, 'again: the last provider')
eq(#r.opened, 2, 'again: a new code page')
eq(#r.logins, 2, 'again: a new login')
eq((r.boxes[2] or ''):find('Newbie was created.', 1, true), 1, 'again: the reason stands above the code')

if fails > 0 then print('sociallogin: ' .. fails .. ' failure(s)') os.exit(1) end
print('sociallogin: all tests passed')
