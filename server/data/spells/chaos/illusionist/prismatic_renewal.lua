-- Prismatic Renewal (saen vas spek, O982 lot 3): heal: the 3 most hurt of you and your party within 6 sqm (Weaver's Grace on the others).
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.prismaticRenewal(creature)
end
