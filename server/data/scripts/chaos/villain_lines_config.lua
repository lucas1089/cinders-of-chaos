-- Villain voice lines (O876; villain_lines.lua, villain_lines_core.lua; server/README.md "Villain voice lines (O876)"). What the four
-- pinnacle bosses say, in English and pt-BR, when they appear, at 75 / 50 / 25% of their health, when they fall and when the time runs out;
-- the Uber fight has its own arrival line. Vael Ashmourn, the solo boss of the main quest, keeps his phase lines in mainquest_config.lua
-- `vael` (the same pairs, said on each phase change by mainquest_boss.lua); tests/villain_lines_test.lua holds both.
-- Plain data, no engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
local function T(en, pt)
	return {en, pt}
end

return {
	enabled = true,
	-- the health shares a phase line is said at (once each, highest first)
	phases = {75, 50, 25},
	-- the speech of the boss: TALKTYPE_MONSTER_SAY over its head in the language most of the fight speaks, and an orange line for every
	-- player in the arena in their own language
	talk = "monster_say",
	-- the most a boss speaks: a gap between two lines (ms), so two phases crossed by one big hit come one after the other
	gapMs = 2500,
	bosses = {
		malgrath = {
			spawn = T("The tide kneels to its crown. Kneel with it.", "A maré se ajoelha diante da coroa. Ajoelhe-se com ela."),
			uber = T("You came back for the deep. The deep came back for you.", "Você voltou pelo abismo. O abismo voltou por você."),
			p75 = T("Salt in your wounds, little diver.", "Sal nas suas feridas, pequeno mergulhador."),
			p50 = T("Half drowned already. Breathe while you can.", "Já está meio afogado. Respire enquanto pode."),
			p25 = T("The flood rises. My crown stays dry.", "A enchente sobe. Minha coroa continua seca."),
			death = T("The water remembers me...", "A água se lembra de mim..."),
			timeout = T("The tide always wins. It only waits.", "A maré sempre vence. Ela só espera."),
		},
		vhoss = {
			spawn = T("Seven hexes were written. You are the eighth.", "Sete maldições foram escritas. Você é a oitava."),
			uber = T("You read my name twice. Now it reads you.", "Você leu meu nome duas vezes. Agora ele lê você."),
			p75 = T("Your skin is good parchment.", "Sua pele é um bom pergaminho."),
			p50 = T("Do you hear the whispers yet? They hear you.", "Já ouve os sussurros? Eles ouvem você."),
			p25 = T("Every wound you give me is a word I keep.", "Cada ferida que me dá é uma palavra que eu guardo."),
			death = T("The hex... is not finished...", "A maldição... não terminou..."),
			timeout = T("The last line is yours. Written in silence.", "A última linha é sua. Escrita em silêncio."),
		},
		talath = {
			spawn = T("Nothing thaws here. Not even hope.", "Nada degela aqui. Nem a esperança."),
			uber = T("Winter forgives once. This is not once.", "O inverno perdoa uma vez. Esta não é essa vez."),
			p75 = T("Your breath freezes before your blade.", "Seu fôlego congela antes da sua lâmina."),
			p50 = T("The cold is patient. I am the cold.", "O frio é paciente. Eu sou o frio."),
			p25 = T("Crack me, and the ice only spreads.", "Me quebre, e o gelo só se espalha."),
			death = T("At last... a warm silence...", "Enfim... um silêncio quente..."),
			timeout = T("Stay. Everyone stays, in the end.", "Fique. Todos ficam, no fim."),
		},
		varkhul = {
			spawn = T("I judged kings in ash. Kneel for your verdict.", "Julguei reis nas cinzas. Ajoelhe-se para o seu veredito."),
			uber = T("The court reconvenes. The sentence is fire.", "O tribunal se reúne de novo. A sentença é fogo."),
			p75 = T("Guilty. The flames agree.", "Culpado. As chamas concordam."),
			p50 = T("Half of you is ash. The other half will follow.", "Metade de você é cinza. A outra metade vai junto."),
			p25 = T("My throne burns. So does the world.", "Meu trono queima. O mundo também."),
			death = T("The last verdict... is yours...", "O último veredito... é seu..."),
			timeout = T("Court adjourned. Your ashes stay.", "Sessão encerrada. Suas cinzas ficam."),
		},
	},
}
