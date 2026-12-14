-- Deliver replies out of order across a return to login and a new social login.
local dir = arg[0]:match('^(.*[/\\])') or './'
dofile(dir .. 'charselect_core.lua')
Services = { account = 'https://example.org/api' }
G = { account = 'first', password = 'test' }
local requests, response = {}, nil
json = { encode = function(body) return body end, decode = function() return response end }
HTTP = { post = function(_, body, cb)
  requests[body.action] = { body = body, cb = cb }
end }
local function reply(req, data)
  response = data
  req.cb('{}')
end
dofile(dir .. 'accountapi.lua')
local api = ChaosAccountApi
local function stale() error('callback from a previous session') end
api.ensureLogin(stale)
local first = requests.login
api.reset()
G.account = 'second'
local ready = false
api.ensureLogin(function(ok) ready = ok end)
reply(first, { ok = true, token = 'old', account = 'first' })
assert(not ready and not api.state(), 'old login completed the new login')
reply(requests.login, { ok = true, token = 'new', account = 'second' })
assert(ready and api.state().account == 'second')

api.refresh(stale)
local oldState = requests.state
api.create({ name = 'Tester' }, stale)
local social = string.rep('a', 64)
assert(api.adopt(social, 900))
reply(oldState, { ok = true, account = 'second' })
assert(not api.state())
reply(requests.create, { error = 'token' })
api.refresh(function(st) assert(st.account == 'third') end)
assert(requests.state.body.token == social)
reply(requests.state, { ok = true, account = 'third' })
assert(api.state().account == 'third')
print('accountapi_test: ok')
