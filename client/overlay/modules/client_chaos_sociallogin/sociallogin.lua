-- Login with Google or Discord (O903; client/MANIFEST.md "client_chaos_sociallogin"). The engine side of
-- sociallogin_core.lua:
--   * asks the website which providers are on (chaos_oauth.php next to Services.account) and hands them to the login
--     panel (ChaosLogin.setSocial): no provider on the site, no button;
--   * a click starts a request, opens the code page in the SYSTEM browser (g_platform.openUrl, never a view inside the
--     client) and shows the short code with Cancel while it polls;
--   * done: the website token goes to the character select (ChaosAccountApi.adopt), the account name and the one-time
--     token fill the stock fields and EnterGame.doLogin() logs in as the SIGN IN button does. "Remember password" and
--     "Auto login" are off for that login (the token is useless later and must never land in the settings), then back;
--     the password field is emptied right after.
--   * the launcher's "Entrar com Google / Discord" starts the client with CINDERS_SOCIAL=<provider>: once the providers
--     are known, that login starts by itself (once per client start).

ChaosSocialLogin = {}
local Core = SocialLoginCore

local providers = {}
local current            -- { req, box, startedAt, event }
local envUsed = false
local fetchEvent

-- the login panel and the account API live in other (sandboxed) modules
local function other(module, name)
  local m = modules and modules[module]
  return (m and m[name]) or nil
end

local function alive(w)
  return w ~= nil and not w:isDestroyed()
end

local function post(url, body, cb)
  if not (HTTP and HTTP.post and json) then cb(nil) return end
  local ok = pcall(HTTP.post, url, json.encode(body), function(data)
    local decoded
    if type(data) == 'string' and data ~= '' then
      local okj, res = pcall(json.decode, data)
      if okj and type(res) == 'table' then decoded = res end
    end
    cb(decoded)
  end)
  if not ok then cb(nil) end
end

local function oauthUrl()
  return Core.oauthUrl(Services and Services.account)
end

local function showError(key)
  displayErrorBox(tr('Login with Google or Discord'), tr(Core.errorText(key)))
end

local function stop()
  if current then
    removeEvent(current.event)
    local box = current.box
    current = nil
    if alive(box) then box:destroy() end
  end
end

local function finish(login)
  stop()
  local eg = g_ui.getRootWidget():recursiveGetChildById('enterGame')
  if not (EnterGame and alive(eg)) then return end
  local api = other('client_chaos_charselect', 'ChaosAccountApi')
  if api and api.adopt and login.apiToken then
    api.adopt(login.apiToken, login.apiExpiresIn)
  end
  local acc = eg:getChildById('accountNameTextEdit')
  local pass = eg:getChildById('accountPasswordTextEdit')
  local token = eg:getChildById('accountTokenTextEdit')
  if not (alive(acc) and alive(pass)) then return end
  local boxes = {}
  for _, id in ipairs({ 'rememberPasswordBox', 'autoLoginBox' }) do
    local b = eg:getChildById(id)
    if alive(b) then
      boxes[#boxes + 1] = { b, b:isChecked() }
      b:setChecked(false)
    end
  end
  acc:setText(login.account)
  pass:setText(login.password)
  if alive(token) then token:setText('') end
  EnterGame.doLogin()
  pass:setText('')
  for _, pair in ipairs(boxes) do
    if alive(pair[1]) then pair[1]:setChecked(pair[2]) end
  end
end

local function poll()
  if not current then return end
  if not alive(current.box) then   -- Cancel (or the box closed): stop asking
    stop()
    return
  end
  if not Core.waiting(current.startedAt, os.time(), current.req.expiresIn) then
    stop()
    showError('timeout')
    return
  end
  local req = current.req
  post(oauthUrl(), Core.pollRequest(req), function(body)
    if not current or current.req ~= req then return end
    local what, value = Core.pollResult(body)
    if what == 'done' then
      finish(value)
    elseif what == 'error' then
      stop()
      showError(value)
    else
      current.event = scheduleEvent(poll, req.interval * 1000)
    end
  end)
end

function ChaosSocialLogin.start(provider)
  if current then return end
  local url = oauthUrl()
  if not url or not Core.has(providers, provider) then
    showError('off')
    return
  end
  current = { pendingBegin = true }
  post(url, Core.beginRequest(provider), function(body)
    if not body then current = nil showError('network') return end
    local req, err = Core.checkBegin(body, url)
    if not req then current = nil showError(err) return end
    g_platform.openUrl(req.url)
    local box = displayCancelBox(tr('Login with Google or Discord'),
      tr('Your browser opened the website. Check that it shows this code, then sign in there:') .. '\n\n' .. req.code
      .. '\n\n' .. tr('The game logs in by itself when you are done.'))
    current = { req = req, box = box, startedAt = os.time() }
    current.event = scheduleEvent(poll, req.interval * 1000)
  end)
end

local function applyProviders(list)
  providers = list
  local panel = other('client_chaos_login', 'ChaosLogin')
  if panel and panel.setSocial then
    panel.setSocial(list, ChaosSocialLogin.start)
  end
  if not envUsed and os and os.getenv then
    local okEnv, value = pcall(os.getenv, Core.ENV)
    local key = okEnv and Core.envProvider(value, list) or nil
    if key then
      envUsed = true
      scheduleEvent(function() ChaosSocialLogin.start(key) end, 500)
    end
  end
end

function ChaosSocialLogin.refresh()
  local url = oauthUrl()
  if not url then return end
  post(url, { action = 'providers' }, function(body)
    applyProviders(Core.parseProviders(body))
  end)
end

function init()
  -- after the login module has built its panel
  fetchEvent = scheduleEvent(ChaosSocialLogin.refresh, 300)
end

function terminate()
  removeEvent(fetchEvent)
  stop()
  local panel = other('client_chaos_login', 'ChaosLogin')
  if panel and panel.setSocial then pcall(panel.setSocial, {}, nil) end
  ChaosSocialLogin = nil
end
