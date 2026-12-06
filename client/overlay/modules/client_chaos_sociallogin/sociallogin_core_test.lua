-- luajit sociallogin_core_test.lua && lua5.3 sociallogin_core_test.lua (from the repository root or this folder)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'sociallogin_core.lua')
local C = SocialLoginCore
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- the endpoint next to the account API, https only
eq(C.oauthUrl('https://www.example.org/chaos_client_api.php'), 'https://www.example.org/chaos_oauth.php', 'next to the account API')
eq(C.oauthUrl('https://www.example.org:8443/site/chaos_client_api.php'), 'https://www.example.org:8443/site/chaos_oauth.php', 'a port and a folder')
eq(C.oauthUrl('http://127.0.0.1:8080/chaos_client_api.php'), 'http://127.0.0.1:8080/chaos_oauth.php', 'a local test site')
eq(C.oauthUrl('http://www.example.org/chaos_client_api.php'), nil, 'never plain http to a real host')
eq(C.oauthUrl('https://www.example.org/other.php'), nil, 'only next to the account API')
eq(C.oauthUrl('https://www.example.org/x?y=/chaos_client_api.php'), nil, 'no query trick')
eq(C.oauthUrl(nil), nil, 'no account API, no button')

-- providers: known ones in our order
local list = C.parseProviders({ ok = true, providers = { { key = 'discord', name = 'X' }, { key = 'evil' }, { key = 'google' } } })
eq(#list, 2, 'two known providers')
eq(list[1].key .. list[2].key, 'googlediscord', 'Google first')
eq(list[2].name, 'Discord', 'our own names, not the answer\'s')
eq(#C.parseProviders({ ok = true, providers = {} }), 0, 'none on: no button')
eq(#C.parseProviders(nil), 0, 'no answer: no button')
eq(#C.parseProviders({ ok = false, providers = { { key = 'google' } } }), 0, 'a refused answer: no button')

-- begin answer: the browser opens only the code page of this rid on this site
local site = 'https://www.example.org/chaos_oauth.php'
local rid, poll = string.rep('a', 32), string.rep('b', 64)
local good = { ok = true, rid = rid, poll = poll, code = 'ABCD-2345', interval = 2, expiresIn = 600,
  url = 'https://www.example.org/page?plugin=chaos&p=sociallogin&rid=' .. rid }
local req = C.checkBegin(good, site)
eq(req and req.url, good.url, 'a good begin answer')
eq(req and req.interval, 2, 'the interval')
local function bad(field, value, what)
  local b = {}
  for k, v in pairs(good) do b[k] = v end
  b[field] = value
  local r, err = C.checkBegin(b, site)
  eq(r, nil, what)
  eq(err, 'answer', what .. ' (error key)')
end
bad('url', 'https://evil.example/page?plugin=chaos&p=sociallogin&rid=' .. rid, 'another host is never opened')
bad('url', 'https://www.example.org.evil.example/page?plugin=chaos&p=sociallogin&rid=' .. rid, 'a look-alike host')
bad('url', 'https://www.example.org/page?plugin=chaos&p=sociallogin&rid=' .. string.rep('c', 32), 'another rid')
bad('url', 'file:///etc/passwd', 'a file address')
bad('rid', 'xyz', 'a malformed rid')
bad('poll', 'short', 'a malformed poll secret')
bad('code', 'abcd-efgh', 'a malformed code')
local r, err = C.checkBegin({ ok = false, error = 'busy' }, site)
eq(r == nil and err, 'busy', 'the site\'s refusal key')
eq(C.checkBegin(good, 'https://www.example.org/chaos_oauth.php').interval, 2, 'same origin')
local slow = {}
for k, v in pairs(good) do slow[k] = v end
slow.interval, slow.expiresIn = 0, 99999
eq(C.checkBegin(slow, site).interval, 2, 'no faster than every 2 s')
eq(C.checkBegin(slow, site).expiresIn, 600, 'never longer than 10 minutes')

-- poll answers
eq((C.pollResult({ ok = false, error = 'pending' })), 'pending', 'pending')
eq((C.pollResult({ ok = false, error = 'busy' })), 'pending', 'rate limited: wait')
eq((C.pollResult(nil)), 'pending', 'no answer: try again')
local w, e = C.pollResult({ ok = false, error = 'expired' })
eq(w .. e, 'errorexpired', 'expired')
w, e = C.pollResult({ ok = false, error = 'denied' })
eq(w .. e, 'errordenied', 'cancelled in the browser')
local token = string.rep('0f', 32)
local what, login = C.pollResult({ ok = true, account = 'ccabc', password = 'chaos-sso1:' .. token, apiToken = string.rep('e', 64), apiExpiresIn = 1800 })
eq(what, 'done', 'done')
eq(login.account .. login.password, 'ccabc' .. 'chaos-sso1:' .. token, 'the account and the marked token')
eq(login.apiExpiresIn, 1800, 'the website token\'s life')
w, e = C.pollResult({ ok = true, account = 'ccabc', password = 'hunter2' })
eq(w .. e, 'erroranswer', 'a done answer without the marker is refused (never a plain password)')
w, e = C.pollResult({ ok = true, account = 'ccabc', password = 'chaos-sso1:xyz' })
eq(w .. e, 'erroranswer', 'a malformed token is refused')
eq(C.isMarked('chaos-sso1:' .. token), true, 'marker')
eq(C.isMarked('secret'), false, 'a password')

-- the deadline
eq(C.waiting(1000, 1599, 600), true, 'still waiting')
eq(C.waiting(1000, 1600, 600), false, '10 minutes: stop')
eq(C.waiting(1000, 1700, 99999), false, 'never longer than 10 minutes')

-- the launcher's choice
eq(C.envProvider('google', list), 'google', 'the launcher asked for Google')
eq(C.envProvider(' Discord ', list), 'discord', 'case and spaces')
eq(C.envProvider('google', { { key = 'discord' } }), nil, 'a provider that is off')
eq(C.envProvider('evil', list), nil, 'an unknown provider')
eq(C.envProvider(nil, list), nil, 'not set')

-- texts
eq(C.errorText('expired'), 'The login took too long. Start again.', 'a known key')
eq(C.errorText('???'), C.errorText('answer'), 'an unknown key')

-- the marker is the server's and the website's
local function read(path)
  local f = io.open(path, 'r')
  if not f then return nil end
  local s = f:read('*a')
  f:close()
  return s
end
local root = dir .. '../../../../'
local lib = read(root .. 'website/overlay/plugins/chaos/oauth_lib.php') or read('website/overlay/plugins/chaos/oauth_lib.php')
local patch = read(root .. 'server/src-patches/0099-oauth-login-token.patch') or read('server/src-patches/0099-oauth-login-token.patch')
if lib and patch then
  eq(lib:find("'" .. C.MARKER .. "'", 1, true) ~= nil, true, 'the website hands out the same marker')
  eq(patch:find('"' .. C.MARKER .. '"', 1, true) ~= nil, true, 'the engine reads the same marker')
end

if fails > 0 then
  print(fails .. ' failure(s)')
  os.exit(1)
end
print('sociallogin_core_test: all checks passed')
