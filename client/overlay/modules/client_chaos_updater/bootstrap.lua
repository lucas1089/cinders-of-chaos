-- Cinders of Chaos signed updater: start-up step, run by init.lua before any module is discovered
-- (client/base-patches/0031-signed-updater.patch). Only client API: g_resources, g_crypt, g_app, g_logger.
--
-- Mounts chaos_update/files (verified update files in the write dir, still encrypted) in front of the client's own
-- files when the last apply finished ("status=ok"), was made for this client package and holds encrypted files: the
-- engine decrypts them into memory (g_resources.mountUpdateOverlay, base patch 0103); nothing plain is ever mounted.
-- A tree older than the package's baseline (Services.update.baseline) is not mounted either, and cleanup_boot.lua removes it.
-- Otherwise the client starts with its own install files and the updater module checks again on the login screen.
-- CHAOS_UPDATE_OFF=1 (CI start tests): never mounted.

local core = dofile('/modules/client_chaos_updater/updater_core.lua')

local function packageId()
  local init = ''
  pcall(function() init = g_resources.readFileContents('/init.lua') end)
  return g_crypt.sha256Encode(table.concat({
    g_app.getBuildDate(), g_app.getBuildCommit(), g_app.getBuildArch(), init
  }, '\n'), false)
end

local text = ''
if g_resources.fileExists('/' .. core.STATE) then
  text = g_resources.readFileContents('/' .. core.STATE)
end
local st = core.parseState(text)
local id = packageId()
if core.onAndroid(g_app) then
  -- a phone has no pack and no encrypted overlay: its game data is a plain folder that the first-start screen
  -- downloaded (client_chaos_firststart, client/MANIFEST.md "Phone data"); mounted file-backed in front of data.zip
  CHAOS_UPDATE_BOOT = { packageId = id, mounted = false, state = core.parseState('') }
  local ok, err = pcall(function() dofile('/modules/client_chaos_firststart/boot.lua')(id) end)
  if not ok then g_logger.warning('phone data boot: ' .. tostring(err)) end
  return
end
-- an update tree older than this package's own files (a pack built after that update) would hide the newer pack files
local baseline = type(Services) == 'table' and type(Services.update) == 'table' and Services.update.baseline or 0
CHAOS_UPDATE_BOOT = { packageId = id, mounted = false, state = st }

if core.offByEnv(os.getenv) then
  -- test runs (CI start tests): the package's own files only (updater.lua makes no request either)
  g_logger.info('updater: off (' .. core.OFF_ENV .. ' is set): update folder not mounted')
elseif core.shouldMount(st, id) and not core.olderThanPackage({ version = st.version }, baseline) then
  if not g_resources.mountUpdateOverlay then
    g_logger.warning('updater: this client cannot decrypt updates (base patch 0103); update folder not mounted')
  elseif g_resources.mountUpdateOverlay(core.TREE) then
    CHAOS_UPDATE_BOOT.mounted = true
    g_logger.info(('updater: update %d mounted'):format(st.version))
  else
    -- a file that does not decrypt (changed on disk): the updater fetches the update again
    CHAOS_UPDATE_BOOT.mountFailed = true
    g_logger.warning('updater: the update folder could not be mounted')
  end
elseif st.status and st.status ~= '' then
  g_logger.info(('updater: update folder not used (%s)'):format(st.package ~= id and 'other client package'
    or (st.enc ~= core.ENCRYPTION and 'unencrypted files of an older client')
    or (st.tree == 'none' and 'the client package is up to date') or st.status))
end
