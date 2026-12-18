-- Magic effect names some base scripts use but this engine (protocol 10.98) does not register: nil made a
-- "sendMagicEffect" Lua error per cast (single_cloud_chain.lua:16, tester run 2026-10-23) or an effect parameter of 0.
-- Each one falls back to the nearest effect the client has. Loaded first by chaos_unique_items.lua (lib.lua), so before
-- every script, spell and monster file. Never overrides a name the engine registers. Lua 5.1 / LuaJIT and 5.3.
local FALLBACK = {
	CONST_ME_STORM = "CONST_ME_ENERGYAREA",
	CONST_ME_GREENSPARK = "CONST_ME_GREEN_RINGS",
	CONST_ME_ROOTS = "CONST_ME_SMALLPLANTS",
	CONST_ME_PIXIE_EXPLOSION = "CONST_ME_GIFT_WRAPS",
	CONST_ME_BLUE_GHOST = "CONST_ME_YALAHARIGHOST",
	CONST_ME_BLUE_ENERGY_SPARK = "CONST_ME_ENERGYHIT",
	CONST_ME_GREEN_ENERGY_SPARK = "CONST_ME_GREEN_RINGS",
	CONST_ME_WHITE_ENERGY_SPARK = "CONST_ME_HOLYDAMAGE",
	CONST_ME_YELLOW_ENERGY_SPARK = "CONST_ME_YELLOWENERGY",
	-- O1033: names our own scripts used that the engine has no effect for (necro_lib.lua Whirling Bones, raid.lua bone burst)
	CONST_ME_BLACKSPARK = "CONST_ME_HITAREA",
	CONST_ME_BONE_CAPSULE = "CONST_ME_RAGIAZ_BONECAPSULE",
}
-- O1033: names of the engine's own enums (src/const.h) that luascript.cpp does not register, so a script read nil and sent
-- nothing (stock monster files throw CONST_ANI_SPECTRALBOLT). The ids are the engine's: tools/ci/engine_consts.lua
-- ME_UNREGISTERED / ANI_UNREGISTERED, held equal by tools/ci/engine_consts_test.py.
local UNREGISTERED = {
	CONST_ME_BEWITCHED = 187,
	CONST_ANI_SPECTRALBOLT = 89,
	CONST_ANI_WATER_ARROW = 92,
	CONST_ANI_ARCANE_ARROW = 93,
	CONST_ANI_WATER_BOLT = 94,
	CONST_ANI_ARCANE_BOLT = 95,
}
for name, id in pairs(UNREGISTERED) do
	if _G[name] == nil then
		_G[name] = id
	end
end
for name, to in pairs(FALLBACK) do
	if _G[name] == nil then
		_G[name] = _G[to] or 0
	end
end
