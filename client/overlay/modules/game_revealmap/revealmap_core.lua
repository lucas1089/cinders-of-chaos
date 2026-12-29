-- Pure rules of the whole map explored in the beta (O1254; the module: revealmap.lua, tests: revealmap_core_test.lua).
RevealMapCore = {}
local M = RevealMapCore

M.OWN = '/minimap.otmm'              -- the player's own explored map (base game_minimap)
M.FILE = '/minimap.otmm.beta'        -- the revealed one; client_chaos_updater/cleanup_core.lua keeps every minimap.otmm*
M.RETRY_MS = { 5000, 30000 }         -- waits before the second and the third try of a download
M.MAX_BYTES = 64 * 1024 * 1024

-- the server's `state` -> { on = false } | { on = true, name, sha256, size } | nil when it is not one
function M.parse(msg)
  if type(msg) ~= 'table' or msg.action ~= 'state' or type(msg.data) ~= 'table' then return nil end
  local d = msg.data
  if d.on == false then return { on = false } end
  if d.on ~= true then return nil end
  local name, sha, size = d.name, d.sha256, d.size
  if type(name) ~= 'string' or type(sha) ~= 'string' or type(size) ~= 'number' then return nil end
  if #sha ~= 64 or sha:find('[^0-9a-f]') or name ~= sha:sub(1, 32) .. '.otmm' then return nil end
  if size < 1 or size > M.MAX_BYTES or size ~= math.floor(size) then return nil end
  return { on = true, name = name, sha256 = sha, size = size }
end

-- where the file is: the https host of the client update manifest. nil without one (a client run from source)
function M.url(manifest, name)
  if type(manifest) ~= 'string' then return nil end
  local origin = manifest:match('^https://[%w%.%-]+:?%d*')
  if not origin or manifest:sub(#origin + 1, #origin + 1) ~= '/' then return nil end
  return origin .. '/revealmap/' .. name
end

-- is the answer the file? (its hash is checked on the disk)
function M.complete(res, size)
  if type(res) ~= 'table' or (res.error and res.error ~= '') then return false end -- the engine writes '' for no error
  return res.status == 200 and type(res.body) == 'string' and #res.body == size
end

-- the wait before try number `try` + 1, nil when there is none
function M.retryIn(try)
  return M.RETRY_MS[try]
end
