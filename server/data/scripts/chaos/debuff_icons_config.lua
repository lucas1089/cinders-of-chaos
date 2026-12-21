-- Debuff icons under the monsters' health bars (O944, owner 2026-12-09 "adicione também ícones de debuffs embaixo das
-- barras dos monstros"). Every number lives here. Plain table, no engine call (read by tests/debuff_icons_test.lua).
-- Rules: debuff_icons_core.lua; engine glue: debuff_icons.lua; client: game_debufficons. server/README.md "Debuff icons
-- (O944)". Lua 5.1 / LuaJIT and 5.3.
return {
	opcode = 185,         -- ChaosOpcodes.debuffIcons
	scanMs = 500,         -- the glue's scan of the watchers' views
	viewX = 9,            -- tiles round a watcher whose monsters are told (the game view and a tile)
	viewY = 7,
	perCreature = 8,      -- debuffs of one monster in a message (the client shows 6 at most)
	perMessage = 40,      -- monsters in one message (a bigger change goes out in more messages)
	endSlackMs = 1500,    -- a debuff whose end moved less than this is not sent again (scan timing, a refresh close to it)
	sourceMs = 12000,     -- the owner of a damage tick names the debuff of its kind for this long after the tick
	maxBook = 4000,       -- monsters with a mark or a tick owner kept at once (the oldest scan drops ended ones)
	-- the kinds, in the order the client knows them (game_debufficons debufficons_logic.lua L.KINDS: the same list)
	kinds = {"burn", "freeze", "shock", "poison", "bleed", "curse", "slow", "soak", "daze", "stun", "confuse",
		"weaken", "sunder", "expose", "taunt"},
	-- engine conditions on a monster -> kind (type name, kind); read with getCondition so the time left is known
	conditions = {
		{"CONDITION_FIRE", "burn"},
		{"CONDITION_FREEZING", "freeze"},
		{"CONDITION_ENERGY", "shock"},
		{"CONDITION_POISON", "poison"},
		{"CONDITION_BLEEDING", "bleed"},
		{"CONDITION_CURSED", "curse"},
		{"CONDITION_PARALYZE", "slow"},
		{"CONDITION_DROWN", "soak"},
		{"CONDITION_DAZZLED", "daze"},
	},
	-- the damage type of a tick -> the kind it owns (the owner of a burn is the player whose fire ticks)
	combat = {
		COMBAT_FIREDAMAGE = "burn",
		COMBAT_ICEDAMAGE = "freeze",
		COMBAT_ENERGYDAMAGE = "shock",
		COMBAT_EARTHDAMAGE = "poison",
		COMBAT_PHYSICALDAMAGE = "bleed",
		COMBAT_DEATHDAMAGE = "curse",
		COMBAT_DROWNDAMAGE = "soak",
		COMBAT_HOLYDAMAGE = "daze",
	},
	-- the statuses of the status layer's marks (chaos_status_vfx.lua S.marks: stuns, chills, slows of the Chaos spells)
	-- -> kind; the layer's other statuses are no debuff (haste, bless, regen, shield, rage)
	statusMarks = {
		burn = "burn", freeze = "freeze", shock = "shock", poison = "poison", curse = "curse", root = "slow", soak = "soak",
		stun = "stun", confuse = "confuse",
	},
	-- the debuffs of the new spells (O982, new_spells_config.lua ofKind("debuff")): the monster holds CONDITION_ATTRIBUTES with sub
	-- id ChaosNewSpells.subOf(spell id); its kind is the spec's own `icon` when it names one, else the kind of its `axis` here, and a
	-- spec with `taunt` also shows the taunt kind (run 50880851331: Sunder Cry, Challenging Roar, Terrifying Howl, Blinding
	-- Powder, Sealing Palm showed nothing)
	newSpellAxes = {damageDealt = "weaken", armour = "sunder", resistance = "expose", slow = "slow"},
}
