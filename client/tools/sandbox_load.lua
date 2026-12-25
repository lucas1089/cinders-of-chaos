-- Loads the scripts of a client module for a test the way the engine does (Module::load): a module with `sandboxed: true`
-- runs in an environment of its own over _G, so a plain global of its scripts is not in _G and another module reaches it as
-- modules.NAME.X only. A plain dofile puts everything into _G and hides a read that is nil in the game
-- (tools/ci/check_sandbox_globals.py finds those reads).
--
--   local Sandbox = dofile(dir .. '../../../tools/sandbox_load.lua')
--   local env = Sandbox.load(dir, 'game_helper')                    -- every script of game_helper.otmod, in its order
--   local env = Sandbox.load(dir, 'game_helper', { 'helper_ally' }) -- only these
-- dir: any module folder with its last slash (the folder of the test). env: the module's globals, also in modules.NAME.
local Sandbox = {}

local function chunk(path, env)
  if setfenv then return setfenv(assert(loadfile(path)), env) end
  return assert(loadfile(path, 't', env))
end

-- sandboxed or not, and the script names, from the .otmod: NAME.otmod, or without the prefix (game_passivetree/passivetree.otmod)
function Sandbox.read(folder, name)
  local path = folder .. name .. '.otmod'
  local f = io.open(path, 'r')
  if not f then
    path = folder .. name:gsub('^%l+_', '') .. '.otmod'
    f = assert(io.open(path, 'r'))
  end
  local text = f:read('*a')
  f:close()
  local scripts = {}
  for name in assert(text:match('\n%s*scripts:%s*%[(.-)%]'), 'no scripts: [ ... ] in ' .. path):gmatch('[^%s,]+') do
    scripts[#scripts + 1] = name
  end
  return text:match('\n%s*sandboxed:%s*true') ~= nil, scripts
end

function Sandbox.load(dir, name, only)
  local base = dir .. '../'
  local folder = base .. name .. '/'
  local sandboxed, scripts = Sandbox.read(folder, name)
  local env = setmetatable({}, { __index = _G })
  local where = sandboxed and env or _G
  modules = rawget(_G, 'modules') or {}
  modules[name] = env
  -- a script a module runs with dofile sets its globals in the same place
  local plain = dofile
  dofile = function(path)
    path = path:match('%.lua$') and path or path .. '.lua'
    return chunk(path:sub(1, 9) == '/modules/' and base .. path:sub(10) or folder .. path, where)()
  end
  local ok, err = pcall(function()
    for _, script in ipairs(only or scripts) do chunk(folder .. script .. '.lua', where)() end
  end)
  dofile = plain
  if not ok then error(err, 2) end
  return env
end

return Sandbox
