-- wrapchain.lua: a script reload defines the functions of a system again on the same table, without the hooks other scripts
-- put on them (wrapchain_core.lua). This file comes after them in the load order, so a /reload scripts ends with every hook
-- back; the timer does the same after a reload of one file or of data/lib. Tests: server/tests/wrapchain_test.lua.
if not (ChaosWrapChain and ChaosWrapChain.refresh) then
	dofile("data/scripts/chaos/wrapchain_core.lua")
end
ChaosWrapChain.refresh()

local think = GlobalEvent("ChaosWrapChainRefresh")
function think.onThink(interval)
	ChaosWrapChain.refresh()
	return true
end
think:interval(60000)
think:register()
