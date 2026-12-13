-- Walk rules of the server (O1005): pure helpers of walkrules.lua (walkrules_core_test.lua).
-- The server (server/data/scripts/chaos/freestep.lua) sends on extended opcode 112 {action = "state", data = {d = 1 | 0}}:
-- d = 1 while its config.lua playerDiagonalSameStep is on (src-patch 0101: a player's diagonal step costs a straight one).
--   W.parse(msg)          the decoded message -> true / false, nil for anything else
--   W.apply(game, on)     g_game.setChaosDiagonalSameStep(on) when the engine has it (base patch 0251); true when set

WalkRulesCore = WalkRulesCore or {}
local W = WalkRulesCore

function W.parse(msg)
  if type(msg) ~= 'table' or msg.action ~= 'state' or type(msg.data) ~= 'table' then
    return nil
  end
  local d = msg.data.d
  if d == 1 or d == true then
    return true
  elseif d == 0 or d == false then
    return false
  end
  return nil
end

function W.apply(game, on)
  if type(game) ~= 'table' or type(game.setChaosDiagonalSameStep) ~= 'function' then
    return false
  end
  game.setChaosDiagonalSameStep(on == true)
  return true
end

return W
