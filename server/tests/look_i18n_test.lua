-- Run from the server/ folder: luajit tests/look_i18n_test.lua (and lua5.3; CI runs both)
-- The engine's own look phrases in pt-BR (look_i18n_core.lua, ROADMAP 147): the "You see" prefix, weight, wield and
-- rune lines, charges and duration, attribute brackets, the player lines (level, vocation, party, guild), house door
-- and reading lines; names kept, a player's written text kept, unknown phrases English; then look_i18n.lua on a mocked
-- engine: pt-BR players only, registered after every Chaos look callback, battle list and trade too.
local checks, failures = 0, 0
local function eq(a, b, label)
	checks = checks + 1
	if a ~= b then
		failures = failures + 1
		print("FAIL " .. label .. "\n  got:  " .. tostring(a) .. "\n  want: " .. tostring(b))
	end
end

dofile("data/scripts/chaos/look_i18n_core.lua")
local K = ChaosLookI18n
local T = K.translate

-- boss names of ours (O1045): the name, the file's nameDescription, the article; other monsters keep theirs
eq(T("You see The Well Ghoul."), "Você vê O Carniçal do Poço.", "boss name in pt-BR")
eq(T("You see the Well Ghoul."), "Você vê O Carniçal do Poço.", "nameDescription with its article")
eq(T("You see Malgrath, the Drowned Crown."), "Você vê Malgrath, a Coroa Afogada.", "epithet translated")
eq(T("You see the Ashen Count.\nHe looks hungry."), "Você vê o Conde das Cinzas.\nHe looks hungry.", "the rest kept")
eq(T("You see a rat."), "Você vê a rat.", "not a boss: kept")

-- items
eq(T("You see a sword (Atk:20, Def:12).\nIt weighs 35.00 oz."),
	"Você vê a sword (Atk:20, Def:12).\nPesa 35,00 oz.", "weapon and weight")
eq(T("You see 5 arrows (Atk:+12, Hit%+5).\nThey weigh 3.50 oz."),
	"Você vê 5 arrows (Atk:+12, Hit%+5).\nPesam 3,50 oz.", "a stack weighs in the plural")
eq(T("You see a fire sword (Atk:24 physical + 11 fire, Def:20 +1, sword fighting +3, magic level +1).\n" ..
	"It can only be wielded properly by knights of level 30 or higher.\nIt weighs 23.00 oz."),
	"Você vê a fire sword (Atk:24 físico + 11 fogo, Def:20 +1, espada +3, nível mágico +1).\n" ..
	"Só pode ser usado corretamente por knights de nível 30 ou mais.\nPesa 23,00 oz.", "element, skills, wield line")
eq(T("You see a dragon scale mail (Arm:15, protection fire +10%, ice -5%).\nIt weighs 114.00 oz."),
	"Você vê a dragon scale mail (Arm:15, proteção fogo +10%, ice -5%).\nPesa 114,00 oz.", "protection")
eq(T("You see a wand of inferno (Range:4).\n" ..
	"It can only be wielded properly by premium sorcerers and druids of level 33 and magic level 12 or higher."),
	"Você vê a wand of inferno (Alcance:4).\n" ..
	"Só pode ser usado corretamente por sorcerers e druids premium de nível 33 e nível mágico 12 ou mais.",
	"premium, two classes, level and magic level")
eq(T("You see a staff.\nIt can only be wielded properly by players of magic level 10 or higher."),
	"Você vê a staff.\nSó pode ser usado corretamente por jogadores de nível mágico 10 ou mais.", "players, magic level")
eq(T("You see a shield.\nIt can only be wielded properly by templars."),
	"Você vê a shield.\nSó pode ser usado corretamente por templars.", "wield without a level")
eq(T("You see 3 sudden death runes (\"adori gran mort\", Charges:3). They can only be used by sorcerers with level 45 and magic level 15 or higher.\nThey weigh 2.10 oz."),
	"Você vê 3 sudden death runes (\"adori gran mort\", Cargas:3). Só podem ser usadas por sorcerers com nível 45 e nível mágico 15 ou mais.\nPesam 2,10 oz.",
	"rune line")
eq(T("You see a backpack (Vol:20).\nIt weighs 18.00 oz."), "Você vê a backpack (Vol:20).\nPesa 18,00 oz.", "container")
eq(T("You see a ring of healing that has 1 charge left."), "Você vê a ring of healing com 1 carga restante.", "one charge")
eq(T("You see a wand that has 12 charges left."), "Você vê a wand com 12 cargas restantes.", "charges")
eq(T("You see a time ring that will expire in 1 minute and 30 seconds."),
	"Você vê a time ring que expira em 1 minuto e 30 segundos.", "duration")
eq(T("You see a life ring that will expire in 2 hours and 1 second."),
	"Você vê a life ring que expira em 2 horas e 1 segundo.", "duration hours")
eq(T("You see a stealth ring that is brand-new."), "Você vê a stealth ring novo em folha.", "brand-new")
eq(T("You see a key (Key:0042)."), "Você vê a key (Chave:0042).", "key number")
eq(T("You see a vial.\nIt is empty."), "Você vê a vial.\nEstá vazio.", "empty")
eq(T("You see a wooden door.\nIt belongs to house 'Ember Row 4'. Ann owns this house."),
	"Você vê a wooden door.\nPertence à casa 'Ember Row 4'. Ann é dono desta casa.", "house door with an owner")
eq(T("You see a wooden door.\nIt belongs to house 'Ember Row 4'. Nobody owns this house."),
	"Você vê a wooden door.\nPertence à casa 'Ember Row 4'. Ninguém é dono desta casa.", "house door without an owner")
eq(T("You see a book.\nNothing is written on it."), "Você vê a book.\nNão há nada escrito.", "empty book")
eq(T("You see a sign.\nYou are too far away to read it."), "Você vê a sign.\nVocê está longe demais para ler.", "too far")
eq(T("You see a letter.\nYou read: It weighs 5.00 oz. He is a liar."),
	"Você vê a letter.\nVocê lê: It weighs 5.00 oz. He is a liar.", "what a player wrote is kept")

-- creatures and players
eq(T("You see a rat."), "Você vê a rat.", "monster name kept")
eq(T("You see yourself. You are a Templar."), "Você vê a si mesmo. Você é Templar.", "self look")
eq(T("You see yourself. You have no vocation."), "Você vê a si mesmo. Você não tem vocação.", "self, no vocation")
eq(T("You see Ann (Level 120). She is an Elementalist."), "Você vê Ann (Nível 120). Ela é Elementalist.", "a player she")
eq(T("You see Bob (Level 8). He has no vocation."), "Você vê Bob (Nível 8). Ele não tem vocação.", "no vocation")
eq(T("You see Bob (Level 300). He is a Warden. He is in a party with 4 members."),
	"Você vê Bob (Nível 300). Ele é Warden. Ele está num grupo com 4 membros.", "party")
eq(T("You see yourself. You are a Monk. Your party has 1 member."),
	"Você vê a si mesmo. Você é Monk. Seu grupo tem 1 membro.", "own party")
eq(T("You see Ann (Level 500). She is a Ranger. She is Leader of the Ashen Wolves (Wolfie), which has 12 members, 3 of them online."),
	"Você vê Ann (Nível 500). Ela é Ranger. Ela é Leader de Ashen Wolves (Wolfie), que tem 12 membros, 3 online.", "guild")
eq(T("You see yourself. You are a Monk. You are Member of the Few, which has 1 member, 1 of them online."),
	"Você vê a si mesmo. Você é Monk. Você é Member de Few, que tem 1 membro, 1 online.", "own guild, one member")

-- unknown, Chaos lines, edge cases
eq(T("You see a strange thing (sparkles)."), "Você vê a strange thing (sparkles).", "unknown bracket kept")
eq(T("Something else entirely."), "Something else entirely.", "no rule: kept")
eq(T("You see a sword.\nItem ID: 3264\nPosition: 100, 100, 7"), "Você vê a sword.\nItem ID: 3264\nPosition: 100, 100, 7",
	"staff lines stay English")
eq(T("You see a sword.\nUma espada antiga."), "Você vê a sword.\nUma espada antiga.", "a Chaos pt-BR line kept")
eq(T(""), "", "empty")
eq(T(nil), nil, "nil")

-- ---------------------------------------------------------------- the callback on a mocked engine
local registered = {}
-- each read of `EventCallback` is a fresh object in the engine; register records the callbacks set on it
setmetatable(_G, {__index = function(_, k)
	if k == "EventCallback" then
		local o = {}
		function o:register(prio)
			for name, fn in pairs(self) do
				if type(fn) == "function" and name ~= "register" then
					registered[name] = {fn = fn, prio = prio}
				end
			end
		end
		return o
	end
end})
local langs = {}
Chaos = {lang = function(p) return langs[p] or "en" end}
dofile("data/scripts/chaos/look_i18n.lua")
setmetatable(_G, nil)
eq(registered.onLook and registered.onLook.prio, 200, "onLook registered at 200, after every Chaos look line")
eq(registered.onLookInBattleList and registered.onLookInBattleList.prio, 200, "battle list too")
eq(registered.onLookInTrade and registered.onLookInTrade.prio, 200, "trade too")
local pt, en = {}, {}
langs[pt] = "pt-BR"
local text = "You see a sword.\nIt weighs 35.00 oz."
eq(registered.onLook.fn(pt, {}, {}, 1, text), "Você vê a sword.\nPesa 35,00 oz.", "pt-BR player")
eq(registered.onLook.fn(en, {}, {}, 1, text), text, "English player untouched")
eq(registered.onLookInBattleList.fn(pt, {}, 3, "You see a rat."), "Você vê a rat.", "battle list in pt-BR")
eq(registered.onLookInTrade.fn(pt, {}, {}, 1, text), "Você vê a sword.\nPesa 35,00 oz.", "trade in pt-BR")
eq(registered.onLook.fn(pt, {}, {}, 1, nil), nil, "no description")
Chaos = nil
eq(registered.onLook.fn(pt, {}, {}, 1, text), text, "without the i18n helpers: untouched")

print(string.format("look_i18n_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
