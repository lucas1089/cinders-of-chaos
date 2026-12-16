-- look_i18n_core.lua: the engine's own phrases of a look text in pt-BR (ROADMAP 147; server/README.md "Look text in
-- pt-BR (ROADMAP 147)").
-- The look text is "You see " plus the engine's description (Item::getDescription, Player::getDescription and the
-- creature name), then the lines the Chaos look callbacks add (already in the player's language). The look callback
-- (look_i18n.lua, registered after every other look callback) gives a pt-BR player this text with the fixed engine
-- phrases rewritten: the "You see" prefix, the weight line, the wield and rune lines, charges and duration, the
-- element and skill words in the attribute brackets, the player lines (level, vocation, party, guild), the house
-- door and the reading lines. Names (items, monsters, players, classes, guilds, houses) stay as they are, but a boss
-- of ours reads its pt-BR name (O1045, data/lib/chaos_boss_names.lua: "You see The Well Ghoul." -> "Você vê O Carniçal
-- do Poço."); a phrase no rule knows stays English. What a player wrote on an item (after "You read: ") is never touched.
-- Pure logic, Lua 5.1 / LuaJIT / 5.3; tests/look_i18n_test.lua.
ChaosLookI18n = ChaosLookI18n or {}
local K = ChaosLookI18n

local function plural(n, one, many)
	return tonumber(n) == 1 and one or many
end

-- element and damage words of the attribute brackets ("physical + 10 fire", "protection fire +5%")
K.ELEMENTS = {
	physical = "físico", fire = "fogo", energy = "energia", earth = "terra", ice = "gelo", death = "morte",
	holy = "sagrado", drown = "afogamento", lifedrain = "dreno de vida", manadrain = "dreno de mana",
	healing = "cura", all = "tudo", undefined = "indefinido",
}
-- skill words of the attribute brackets (", sword fighting +3"); longest first so "distance fighting" wins
K.SKILLS = {
	{"magic level", "nível mágico"}, {"sword fighting", "espada"}, {"axe fighting", "machado"},
	{"club fighting", "clava"}, {"distance fighting", "distância"}, {"fist fighting", "punhos"},
	{"shielding", "defesa"}, {"fishing", "pesca"}, {"speed", "velocidade"},
	{"critical hit chance", "chance de golpe crítico"}, {"critical extra damage", "dano crítico extra"},
	{"life leech chance", "chance de roubo de vida"}, {"life leech amount", "roubo de vida"},
	{"mana leech chance", "chance de roubo de mana"}, {"mana leech amount", "roubo de mana"},
}

local DURATION_UNITS = {
	{"days?", "dia", "dias"}, {"hours?", "hora", "horas"}, {"minutes?", "minuto", "minutos"},
	{"seconds?", "segundo", "segundos"},
}

-- "84.50" -> "84,50" (pt-BR decimal comma)
local function decimal(s)
	return (s:gsub("%.", ","))
end

-- the inside of an attribute bracket: element, protection and skill words
function K.bracket(inner)
	local out = inner:gsub("physical %+ (%-?%d+) (%a+)", function(n, el)
		return "físico + " .. n .. " " .. (K.ELEMENTS[el] or el)
	end)
	out = out:gsub("protection (%a+) ([%+%-]%d+%%)", function(el, v)
		return "proteção " .. (K.ELEMENTS[el] or el) .. " " .. v
	end)
	out = out:gsub("protection ", "proteção ")
	out = out:gsub("Charges:", "Cargas:")
	out = out:gsub("Range:", "Alcance:")
	for _, s in ipairs(K.SKILLS) do
		out = out:gsub("(, )" .. s[1] .. "( [%+%-])", "%1" .. s[2] .. "%2")
		out = out:gsub("^" .. s[1] .. "( [%+%-])", s[2] .. "%1")
	end
	return out
end

-- " of level 50 or higher and magic level 10 or higher" style tails, for the wield and rune lines
local function levelTail(s)
	s = s:gsub("magic level (%d+)", "nível mágico %1")
	s = s:gsub("level (%d+)", "nível %1")
	s = s:gsub(" or higher", " ou mais")
	s = s:gsub(" and ", " e ")
	s = s:gsub(" of ", " de ")
	return s
end

-- "knights and paladins" -> "knights e paladins"; "players" -> "jogadores" (class names stay English)
local function vocations(s)
	if s == "players" then
		return "jogadores"
	end
	return (s:gsub(" and ", " e "))
end

local function wieldLine(who, tail)
	local premium = ""
	if who:sub(1, 8) == "premium " then
		premium, who = " premium", who:sub(9)
	end
	local voc = vocations(who)
	if premium ~= "" then
		voc = voc .. premium
	end
	return "Só pode ser usado corretamente por " .. voc .. levelTail(tail) .. "."
end

local function durationText(s)
	for _, u in ipairs(DURATION_UNITS) do
		s = s:gsub("(%d+) " .. u[1], function(n)
			return n .. " " .. plural(n, u[2], u[3])
		end)
	end
	return (s:gsub(" and ", " e "))
end

local function memberWord(n)
	return plural(n, "membro", "membros")
end

-- "He is" / "She is" / "You are" of the player lines and their pt-BR
K.PRONOUNS = {{"He is", "Ele é"}, {"She is", "Ela é"}, {"You are", "Você é"}}

-- O1045: the pt-BR boss names (lower-case English name -> pt-BR), the table ChaosI18n loaded, else the generated file
local function bossNames()
	if ChaosI18n and type(ChaosI18n.bossNames) == "table" then
		return ChaosI18n.bossNames
	end
	if K.bossNames == nil then
		K.bossNames = {}
		for _, f in ipairs({"data/lib/chaos_boss_names.lua", "server/data/lib/chaos_boss_names.lua"}) do
			local ok, t = pcall(dofile, f)
			if ok and type(t) == "table" then
				K.bossNames = t
				break
			end
		end
	end
	return K.bossNames
end

-- the pt-BR name of a looked-at boss: the creature name the engine wrote ("The Well Ghoul", "the Ashen Count", or the
-- file's nameDescription), whole, with or without a leading article
function K.bossName(name)
	if type(name) ~= "string" or name == "" then
		return nil
	end
	local t = bossNames()
	local low = name:lower()
	return t[low] or t[(low:gsub("^the ", ""))] or t["the " .. low]
end

-- the rules, in order; each is a function of the text (before any player-written part)
K.RULES = {
	-- a boss of ours: "You see The Well Ghoul." (O1045)
	function(t)
		local name, rest = t:match("^You see ([^%.\n]+)%.(.*)$")
		local pt = name and K.bossName(name)
		if pt then
			return "You see " .. pt .. "." .. rest
		end
		return t
	end,
	-- "You see yourself. You are a Templar." / "You see " ...
	function(t)
		return (t:gsub("^You see yourself%.", "Você vê a si mesmo."))
	end,
	function(t)
		return (t:gsub("^You see ", "Você vê "))
	end,
	-- player: "(Level 120)"
	function(t)
		return (t:gsub("%(Level (%d+)%)", "(Nível %1)"))
	end,
	-- guild: " He is Leader of the Ashen Wolves (Nick), which has 12 members, 3 of them online."
	function(t)
		for _, p in ipairs(K.PRONOUNS) do
			t = t:gsub(" " .. p[1] .. " ([^%.\n]-) of the ([^\n]-), which has (%d+) members?, (%d+) of them online%.",
				function(rank, guild, n, on)
					return " " .. p[2] .. " " .. rank .. " de " .. guild .. ", que tem " .. n .. " " .. memberWord(n) ..
						", " .. on .. " online."
				end)
		end
		return t
	end,
	-- party
	function(t)
		t = t:gsub(" Your party has (%d+) members?%.", function(n)
			return " Seu grupo tem " .. n .. " " .. memberWord(n) .. "."
		end)
		for _, p in ipairs({{"He", "Ele"}, {"She", "Ela"}}) do
			t = t:gsub(" " .. p[1] .. " is in a party with (%d+) members?%.", function(n)
				return " " .. p[2] .. " está num grupo com " .. n .. " " .. memberWord(n) .. "."
			end)
		end
		return t
	end,
	-- vocation: " You are a Templar." " He is a Warden." " She has no vocation."
	function(t)
		t = t:gsub(" You have no vocation%.", " Você não tem vocação.")
		t = t:gsub(" He has no vocation%.", " Ele não tem vocação.")
		t = t:gsub(" She has no vocation%.", " Ela não tem vocação.")
		for _, p in ipairs(K.PRONOUNS) do
			t = t:gsub(" " .. p[1] .. " an? ([^%.\n]+)%.", " " .. p[2] .. " %1.")
		end
		return t
	end,
	-- attribute brackets of the first line: "(Atk:30 physical + 10 fire, Def:20 +1, magic level +2)"
	function(t)
		local nl = t:find("\n", 1, true) or (#t + 1)
		local first = t:sub(1, nl - 1):gsub("%(([^%(%)]*)%)", function(inner)
			return "(" .. K.bracket(inner) .. ")"
		end)
		first = first:gsub("%(Key:(%d+)%)", "(Chave:%1)")
		return first .. t:sub(nl)
	end,
	-- charges and duration
	function(t)
		t = t:gsub(" that has (%d+) charges? left", function(n)
			return " com " .. n .. " " .. plural(n, "carga restante", "cargas restantes")
		end)
		t = t:gsub(" that will expire in ([^%.\n]+)", function(d)
			return " que expira em " .. durationText(d)
		end)
		return (t:gsub(" that is brand%-new", " novo em folha"))
	end,
	-- rune: "It can only be used by sorcerers and druids with level 20 and magic level 5 or higher."
	function(t)
		return (t:gsub("(%u%a*) can only be used by ([^\n]-) with([^\n]-) or higher", function(p, who, tail)
			local verb = ({It = "Só pode ser usada", They = "Só podem ser usadas"})[p]
			if not verb then
				return nil
			end
			return verb .. " por " .. vocations(who) .. " com" .. levelTail(tail) .. " ou mais"
		end))
	end,
	-- wield: "It can only be wielded properly by knights and paladins of level 50 or higher."
	function(t)
		return (t:gsub("It can only be wielded properly by ([^\n]-)( of [^\n]-)%.", wieldLine)
			:gsub("It can only be wielded properly by ([%a%s,]-)%.", function(who)
				return wieldLine(who, "")
			end))
	end,
	-- weight
	function(t)
		t = t:gsub("It weighs ([%d%.]+) oz%.", function(w)
			return "Pesa " .. decimal(w) .. " oz."
		end)
		return (t:gsub("They weigh ([%d%.]+) oz%.", function(w)
			return "Pesam " .. decimal(w) .. " oz."
		end))
	end,
	-- house door, reading, containers
	function(t)
		t = t:gsub("It belongs to house '([^\n]-)'%. Nobody owns this house%.", "Pertence à casa '%1'. Ninguém é dono desta casa.")
		t = t:gsub("It belongs to house '([^\n]-)'%. ([^\n]-) owns this house%.", "Pertence à casa '%1'. %2 é dono desta casa.")
		t = t:gsub("Nothing is written on it%.", "Não há nada escrito.")
		t = t:gsub("You are too far away to read it%.", "Você está longe demais para ler.")
		t = t:gsub("It is empty%.", "Está vazio.")
		return t
	end,
}

-- the look text in pt-BR (engine phrases only); what follows "You read: " is the player's own text and is kept
function K.translate(text)
	if type(text) ~= "string" or text == "" then
		return text
	end
	local head, tail = text, ""
	local a = text:find("You read: ", 1, true)
	if a then
		head, tail = text:sub(1, a - 1), "Você lê: " .. text:sub(a + #"You read: ")
	end
	for _, rule in ipairs(K.RULES) do
		local ok, out = pcall(rule, head)
		if ok and type(out) == "string" then
			head = out
		end
	end
	return head .. tail
end

return K
