-- PvP by choice (O986, owner 2026-12-11: "no beta, PvP só por escolha do jogador"): settings of pvp_optin.lua.
-- Pure logic: pvp_optin_core.lua. Overview: server/README.md "PvP by choice (O986)".
-- enabled = true is the beta rule: a player attacks or is attacked by a player only when BOTH turned their PvP on.
-- enabled = false gives the old open world back (everyone from protectionLevel, config.lua), nothing else changes.
return {
	enabled = true,
	opcode = 105, -- ChaosOpcodes.pvpOptIn (client game_pvpswitch)
	-- player storages 7103330 - 7103339 (server/README.md "Storage keys"): +0 the flag (1 on, anything else off: the
	-- default is off), +1 os.time of the last change, +2 the mirror the spell scripts read (bit 1 in a PvP place, bit 2
	-- the guild is at war; pvp_optin_core.lua K.mirror), +3..+5 the guilds it is at war with (one id a slot, 0 empty; as many
	-- as guildwar_config.lua maxWars, tests/pvp_optin_test.lua checks it; K.rivals); +6..+9 free
	storage = {base = 7103330, flag = 7103330, changedAt = 7103331, mirror = 7103332, rivals = {7103333, 7103334, 7103335},
		last = 7103339},
	delay = 10, -- seconds between the request and the switch; a fight in that time cancels it
	cooldown = 60, -- seconds after a change before the next one may be asked
	tickMs = 1000, -- the pending switches are checked this often
	noticeSeconds = 2, -- a refused attack explains itself at most this often per player
	-- no chat command (owner rule: players get none but !bless, tests/no_player_talkactions_test.lua): the fallback of the
	-- button is the command id "pvp" of the Info & Services window (ChaosCommands; param on / off / empty for the state)
	command = "pvp",
	-- texts (English keys; pt-BR in i18n_strings.lua)
	messages = {
		disabled = "PvP is open for every player from level %d.",
		already_on = "Your PvP is already on.",
		already_off = "Your PvP is already off.",
		pending_on = "Your PvP turns on in %d seconds. A fight cancels it.",
		pending_off = "Your PvP turns off in %d seconds. A fight cancels it.",
		level = "PvP opens at level %d.",
		fight = "You cannot change your PvP during a fight.",
		skull = "You cannot turn PvP off while you carry a PvP skull.",
		cooldown = "Wait %d seconds before you change your PvP again.",
		applied_on = "Your PvP is ON: players with PvP on can attack you, and you them.",
		applied_off = "Your PvP is OFF: no player can attack you outside the PvP places.",
		cancelled = "The PvP change was cancelled by a fight.",
		withdrawn = "The PvP change was cancelled.",
		status_on = "Your PvP is on. The PvP button turns it off.",
		status_off = "Your PvP is off. The PvP button turns it on.",
		self_off = "Your PvP is off. Turn it on with the PvP button to attack players.",
		target_off = "That player has PvP off.",
	},
}
