-- Login with Google or Discord, the pure part (O903; client/MANIFEST.md "client_chaos_sociallogin", website
-- plugins/chaos/oauth_lib.php, server src-patch 0099). No engine calls: sociallogin.lua does the HTTP, the browser,
-- the timers and the widgets; sociallogin_core_test.lua runs this file in luajit and lua5.3.
--
-- The flow: POST {action = "begin", provider} to the site's chaos_oauth.php -> rid, a poll secret, a short code and the
-- code page's address (checked here: the same site, the page of the rid, nothing else); the SYSTEM browser opens that
-- address (never a view inside the client); the client polls {action = "poll", rid, poll} until the answer is done:
-- the account name, "chaos-sso1:" + a one-time token as the password of the game login, and a website token for the
-- character select. Nothing of it is written to the settings.

SocialLoginCore = {}
local C = SocialLoginCore

C.MARKER = 'chaos-sso1:'
C.PROVIDERS = { google = 'Google', discord = 'Discord' }
C.ORDER = { 'google', 'discord' }
C.ENV = 'CINDERS_SOCIAL'          -- the launcher's "Entrar com ..." buttons start the client with this set
C.MAX_WAIT = 600                  -- a request lives 10 minutes on the site

-- the address of chaos_oauth.php next to the account API (Services.account, chaos_client_api.php); nil unless https
-- (or http to 127.0.0.1 / localhost: a local test site)
function C.oauthUrl(accountUrl)
  if type(accountUrl) ~= 'string' then return nil end
  local base = accountUrl:match('^(https://[%w%.%-]+[:%d]*/.-)chaos_client_api%.php$')
    or accountUrl:match('^(http://127%.0%.0%.1[:%d]*/.-)chaos_client_api%.php$')
    or accountUrl:match('^(http://localhost[:%d]*/.-)chaos_client_api%.php$')
  if not base or base:find('[%?#]') then return nil end
  return base .. 'chaos_oauth.php'
end

-- scheme://host[:port] of an address
function C.origin(url)
  return type(url) == 'string' and url:match('^(https?://[%w%.%-]+[:%d]*)/') or nil
end

-- the providers of an answer, known ones only, in our order: { { key, name } }
function C.parseProviders(body)
  local out = {}
  if type(body) ~= 'table' or body.ok ~= true or type(body.providers) ~= 'table' then return out end
  local on = {}
  for _, p in ipairs(body.providers) do
    if type(p) == 'table' and type(p.key) == 'string' and C.PROVIDERS[p.key] then on[p.key] = true end
  end
  for _, key in ipairs(C.ORDER) do
    if on[key] then out[#out + 1] = { key = key, name = C.PROVIDERS[key] } end
  end
  return out
end

function C.has(list, key)
  for _, p in ipairs(list or {}) do
    if p.key == key then return true end
  end
  return false
end

function C.beginRequest(provider)
  return { action = 'begin', provider = provider }
end

function C.pollRequest(req)
  return { action = 'poll', rid = req.rid, poll = req.poll }
end

-- a begin answer checked: { rid, poll, code, url, interval, expiresIn } or nil, error key. The address must be the code
-- page of this rid on the same site as chaos_oauth.php: the client never opens another address in the browser.
function C.checkBegin(body, oauthUrl)
  if type(body) ~= 'table' or body.ok ~= true then return nil, (type(body) == 'table' and body.error) or 'answer' end
  local rid, poll, code, url = body.rid, body.poll, body.code, body.url
  if type(rid) ~= 'string' or #rid ~= 32 or not rid:match('^[0-9a-f]+$') then return nil, 'answer' end
  if type(poll) ~= 'string' or #poll ~= 64 or not poll:match('^[0-9a-f]+$') then return nil, 'answer' end
  if type(code) ~= 'string' or not code:match('^[A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9]%-[A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9]$') then
    return nil, 'answer'
  end
  local origin = C.origin(oauthUrl)
  if not origin or url ~= origin .. '/page?plugin=chaos&p=sociallogin&rid=' .. rid then return nil, 'answer' end
  local interval = math.max(2, math.min(10, math.floor(tonumber(body.interval) or 2)))
  local expiresIn = math.max(30, math.min(C.MAX_WAIT, math.floor(tonumber(body.expiresIn) or C.MAX_WAIT)))
  return { rid = rid, poll = poll, code = code, url = url, interval = interval, expiresIn = expiresIn }
end

-- a poll answer: 'pending' | 'done', login | 'error', error key
function C.pollResult(body)
  if type(body) ~= 'table' then return 'pending' end   -- no answer (network): try again until the deadline
  if body.ok == true then
    local acc, pw = body.account, body.password
    if type(acc) ~= 'string' or acc == '' or #acc > 32 or type(pw) ~= 'string' or not C.isMarked(pw)
        or #pw ~= #C.MARKER + 64 or not pw:sub(#C.MARKER + 1):match('^[0-9a-f]+$') then
      return 'error', 'answer'
    end
    local api = type(body.apiToken) == 'string' and body.apiToken or nil
    return 'done', { account = acc, password = pw, apiToken = api, apiExpiresIn = tonumber(body.apiExpiresIn) }
  end
  if body.error == 'pending' then return 'pending' end
  if body.error == 'busy' then return 'pending' end
  return 'error', type(body.error) == 'string' and body.error or 'answer'
end

function C.isMarked(pw)
  return type(pw) == 'string' and pw:sub(1, #C.MARKER) == C.MARKER
end

-- true while the request may still be waited for
function C.waiting(startedAt, now, expiresIn)
  return now - startedAt < math.min(expiresIn or C.MAX_WAIT, C.MAX_WAIT)
end

-- the provider the launcher asked for (environment value) when that provider is on, else nil
function C.envProvider(value, list)
  if type(value) ~= 'string' then return nil end
  value = value:lower():gsub('%s', '')
  if C.PROVIDERS[value] and C.has(list, value) then return value end
  return nil
end

-- the English text of an error key (tr() in sociallogin.lua turns it into pt-BR)
local TEXTS = {
  off = 'This login is not available.',
  busy = 'Too many logins started. Wait a few minutes.',
  unknown = 'This login was not found. Start again.',
  expired = 'The login took too long. Start again.',
  denied = 'The login was cancelled or refused in the browser.',
  banned = 'Your account is banned.',
  answer = 'The website gave an answer the game does not understand. Try again later.',
  network = 'The website could not be reached. Try again later.',
  timeout = 'The login took too long. Start again.',
}
function C.errorText(key)
  return TEXTS[key] or TEXTS.answer
end

return C
