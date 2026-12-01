-- game_chaosguard: sends the client guard's module hello once per login (guardhello.lua; server clientguard.lua), and the bot
-- detection's two signals (O722; integrity.lua, server botdet.lua): the digests of the client's modules and mods, and the codes of
-- known external tools the Windows scan finds (base patch 0207). Both only report; nothing is closed, removed or stopped.
-- O828: the hello also carries the platform, the release flag and the runtime guard signal (base patch 0225), and an
-- Android release build answers the server's Play Integrity nonce with a Google Play token (playcheck.lua, base patch
-- 0229, server playintegrity.lua).
local OPCODE = 190 -- ChaosOpcodes.clientGuardHello
local BOTDET = 169 -- ChaosOpcodes.botdet

local function loadedModules()
  local list = {}
  for _, m in ipairs(g_modules.getModules()) do
    list[#list + 1] = { name = m:getName(), loaded = m:isLoaded() }
  end
  return list
end

local function sendHello()
  local protocol = g_game.getProtocolGame()
  if not protocol then
    return
  end
  local build = g_game.getChaosClientBuild and g_game.getChaosClientBuild() or 0
  local payload = GuardHello.payload(build, loadedModules())
  local okOs, os_ = pcall(function() return g_app.getOs() end)
  local okGuard, guard = pcall(function() return g_game.getChaosRuntimeGuard and g_game.getChaosRuntimeGuard() or '' end)
  for k, v in pairs(PlayCheck.helloFields(okOs and os_ or '', okGuard and guard or '')) do
    payload.data[k] = v
  end
  protocol:sendExtendedOpcode(OPCODE, json.encode(payload))
end

-- Play Integrity (O828): ask Google Play for a token for the server's nonce and send it back unread
local integrityRun = 0
local function onIntegrityNonce(nonce)
  if not (g_resources.playIntegrity and PlayCheck.validNonce(nonce)) then
    return
  end
  integrityRun = integrityRun + 1
  local mine = integrityRun
  local function send(msg)
    local protocol = g_game.getProtocolGame()
    if msg and protocol then
      protocol:sendExtendedOpcode(OPCODE, json.encode(msg))
    end
  end
  local okStart, started = pcall(g_resources.playIntegrity, 'start', nonce)
  if not okStart or started ~= '1' then
    send(PlayCheck.answer('unavailable', ''))
    return
  end
  local polls = 0
  local function poll()
    if mine ~= integrityRun or not g_game.isOnline() then return end
    polls = polls + 1
    local ok, line = pcall(g_resources.playIntegrity, 'status', '')
    local state, value = PlayCheck.parseStatus(ok and line or '')
    if state == 'pending' and polls < PlayCheck.MAX_POLLS then
      scheduleEvent(poll, PlayCheck.POLL_MS)
      return
    end
    send(PlayCheck.answer(state == 'pending' and 'error' or state, state == 'pending' and 'timeout' or value))
  end
  scheduleEvent(poll, PlayCheck.POLL_MS)
end

local function onGuard(protocol, opcode, data)
  if type(data) ~= 'table' then return end
  if data.action == 'integrity' and type(data.data) == 'table' then
    onIntegrityNonce(data.data.nonce)
  elseif data.action == 'integrityResult' and PlayCheck.refused(data.data) then
    if displayErrorBox then
      displayErrorBox(tr('Play Integrity'), tr('This device did not pass the Google Play integrity check. Install the game from the Play Store on a device that is not rooted or modified.'))
    end
  end
end

-- the digests of the modules: a slice of files every 30 ms, so the login screen of the game never stalls on it
local run = 0
local function sendIntegrity()
  run = run + 1
  local mine = run
  local files = {}
  for _, root in ipairs(Integrity.ROOTS) do
    local ok, list = pcall(g_resources.listDirectoryFiles, root, true, false, true)
    if ok and type(list) == 'table' then
      for _, f in ipairs(list) do
        if Integrity.split(f) then files[#files + 1] = f end
      end
    end
  end
  local hashes, i = {}, 1
  local function slice()
    if mine ~= run or not g_game.isOnline() then return end
    local stop = math.min(#files, i + 39)
    while i <= stop do
      local ok, h = pcall(g_resources.fileSha256, files[i])
      if ok and type(h) == 'string' then hashes[files[i]] = h end
      i = i + 1
    end
    if i <= #files then
      scheduleEvent(slice, 30)
      return
    end
    local sha = g_crypt and g_crypt.sha256Encode
    local protocol = g_game.getProtocolGame()
    if not sha or not protocol then return end
    local build = g_game.getChaosClientBuild and g_game.getChaosClientBuild() or 0
    local digests = Integrity.digests(files, function(p) return hashes[p] end, sha)
    for n, chunk in ipairs(Integrity.chunks(digests, build)) do
      scheduleEvent(function()
        local p = g_game.getProtocolGame()
        if mine == run and p then
          p:sendExtendedOpcode(BOTDET, json.encode(Integrity.integrityMessage(chunk)))
        end
      end, n * 400)
    end
  end
  scheduleEvent(slice, 6000) -- after the login settles
end

-- the server's list of known tools (hashed names and short codes, kept by staff): the scan answers with the codes it found only
local function onTools(protocol, opcode, data)
  if type(data) ~= 'table' or data.action ~= 'tools' or type(data.data) ~= 'table' then return end
  if not (g_game.chaosScanTools and protocol) then return end
  local spec = Integrity.toolSpec(data.data.t)
  if spec == '' then return end
  local ok, answer = pcall(g_game.chaosScanTools, spec)
  local codes = ok and Integrity.toolCodes(answer) or {}
  if #codes > 0 then
    protocol:sendExtendedOpcode(BOTDET, json.encode(Integrity.toolMessage(codes)))
  end
end

function onGameStart()
  sendHello()
  sendIntegrity()
end

function onGameEnd()
  run = run + 1
  integrityRun = integrityRun + 1
end

function init()
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  ProtocolGame.registerExtendedJSONOpcode(BOTDET, onTools)
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, onGuard)
  if g_game.isOnline() then
    sendHello()
  end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, BOTDET)
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
end
