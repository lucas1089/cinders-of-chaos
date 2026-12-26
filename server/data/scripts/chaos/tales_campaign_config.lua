-- The tales on the campaign world (O1119): tales_config.lua was written for the base map; its stories, monsters and towns
-- are not on the generated world (server/README.md "Tales on the campaign map (O1119)"). Plain data, no engine calls; read
-- at the end of tales_config.lua, only on a map that holds the campaign's hunts. Lua 5.1 / LuaJIT and 5.3.
--
--   npcs    where the faction NPCs of the talk steps stand there (the words after "in" / "em")
--   story   the texts of the story quest that name a place of the base map
--   tales   by tale key: zone (the hunt, as the world data names it), name, story, outro and steps ([step number] =
--           {monsters, text, reply}): only what differs from tales_config.lua. Key, slot, chain, count and rewards never change, so
--           a character's progress stays. A row whose monsters are not all on the map is left out: the old story
--           stays, with the substitute of tales_config.lua (a zone changed in the Forge never leaves a tale without a target);
--           tools/world_campaign.py tale_faults names such a row in the campaign audit
--   high    tales of the Reaches (level 600 to 2460), only on this map. In level order; slots from 90 on
--           (tales_config.lua storage.reaches and storage.beyond), never reused: a new tale takes the next free slot, wherever it stands
local FATE, GRAFTING, SHARD = 29857, 29855, 32051
local YSOLDE, BRANNOC, VELITH, BRAMWYN = "Warden Ysolde", "Forgemaster Brannoc", "Cantor Velith", "Elder Bramwyn"

local function report(en, pt)
	return {kind = "report", text = {en = en, pt = pt}}
end
local function kill(count, monsters, en, pt)
	return {kind = "kill", count = count, monsters = monsters, text = {en = en, pt = pt}}
end
local function shards(count)
	return {kind = "deliver", items = {{id = SHARD, count = count, name = "rune shards"}},
		text = {en = "Bring " .. count .. " rune shards to the Archivist", pt = "Leve " .. count .. " fragmentos rúnicos à Arquivista"}}
end
local function graft(count)
	return {{id = GRAFTING, count = count, name = "Orb of Grafting"}}
end

return {
	npcs = {
		[YSOLDE] = {en = "any city", pt = "qualquer cidade"},
		[BRANNOC] = {en = "Brenmoor Camp", pt = "Acampamento de Brenmoor"},
		[VELITH] = {en = "Brenmoor Camp", pt = "Acampamento de Brenmoor"},
		[BRAMWYN] = {en = "Brenmoor Camp", pt = "Acampamento de Brenmoor"}
	},

	story = {
		text = {
			en = "The Tale of Cinderhold: the old city burned the night the Cinders fell, and its founding ledger was torn apart. "
				.. "Archivist Maelis wants its ten pages back. Chapter I, %s, is yours to take. Find her in the Archive of Tales in "
				.. "Brenmoor Camp (marked on your map) and ask her for \"tales\".",
			pt = "A História de Cinderhold: a cidade antiga queimou na noite em que as Brasas caíram, e o registro da sua fundação "
				.. "foi rasgado. A Arquivista Maelis quer as dez páginas de volta. O capítulo I, %s, é seu para aceitar. Encontre-a "
				.. "no Arquivo dos Contos, no Acampamento de Brenmoor (marcado no seu mapa), e peça \"histórias\"."
		}
	},

	tales = {
		cellar_teeth = {zone = "Estrada das Cinzas",
			story = {
				en = "When Cinderhold burned, I loaded my cellars onto one wagon: forty years of ledgers. It broke an axle on the Ash "
					.. "Road. Now the swamplings chew my paper and the boars sleep on it. Find the wagon's trail, then thin them "
					.. "out before they eat the year I was born.",
				pt = "Quando Cinderhold queimou, pus meus porões numa carroça só: quarenta anos de registros. Ela quebrou o eixo na "
					.. "Estrada das Cinzas. Agora os Swamplings mastigam meu papel e os javalis dormem em cima dele. Ache o rastro "
					.. "da carroça e reduza o bando antes que comam o ano em que eu nasci."},
			steps = {
				[1] = {text = {en = "Find the wagon's trail on the Ash Road (marked on your map)",
					pt = "Encontre o rastro da carroça na Estrada das Cinzas (marcado no seu mapa)"}},
				[2] = {monsters = {"Swampling", "Boar"},
					text = {en = "Kill 25 of the paper eaters (Swampling, Boar)", pt = "Mate 25 comedores de papel (Swampling, Boar)"}}
			}},

		lantern_road = {zone = "Poço de Brenmoor",
			story = {
				en = "You found my wagon; now find the road. The Ashen Vigil once lit a lantern on every grave between the towns, so "
					.. "the dead would know the way to rest. At Brenmoor's well the orcs broke the lanterns for the oil, and the war "
					.. "wolves dig where the light is gone. Ask Warden Ysolde where the road begins, then clear it.",
				pt = "Você achou minha carroça; agora ache a estrada. A Vigília Cinzenta acendia uma lanterna em cada túmulo entre as "
					.. "cidades, para que os mortos soubessem o caminho do descanso. No poço de Brenmoor, os orcs quebraram as lanternas "
					.. "pelo óleo, e os lobos de guerra cavam onde a luz se apagou. Pergunte à Warden Ysolde onde a estrada começa e "
					.. "limpe o caminho."},
			steps = {
				[1] = {reply = {en = "The Archivist sent you? Then hear it: the road starts at the well, at every grave that lost its "
						.. "lantern. Drive off what digs there.",
					pt = "A Arquivista mandou você? Então ouça: a estrada começa no poço, em cada túmulo que perdeu sua lanterna. "
						.. "Afaste o que cava ali."}},
				[2] = {monsters = {"War Wolf", "Orc Spearman"},
					text = {en = "Clear the graves at Brenmoor Well: 30 diggers and thieves (War Wolf, Orc Spearman)",
						pt = "Limpe os túmulos do Poço de Brenmoor: 30 cavadores e ladrões (War Wolf, Orc Spearman)"}}
			}},

		troll_toll = {zone = "Campos de Varn",
			story = {
				en = "Trolls have learned to charge a toll on the roads the Compact's wagons use, from the Ash Road to Varn's Fields, "
					.. "and they collect it in teeth. Forgemaster Brannoc wants the roads open and a count he can trust. Break the "
					.. "toll gangs, then tell him yourself; he believes no one's ink but his own.",
				pt = "Os trolls aprenderam a cobrar pedágio nas estradas que as carroças do Pacto usam, da Estrada das Cinzas aos "
					.. "Campos de Varn, e cobram em dentes. O Forgemaster Brannoc quer as estradas livres e uma contagem em que possa "
					.. "confiar. Quebre os bandos do pedágio e conte a ele você mesmo; ele não acredita em tinta que não seja a dele."},
			steps = {
				[1] = {monsters = {"Troll Champion", "Troll Legionnaire"},
					text = {en = "Break the toll gangs: 35 trolls (Troll Champion on the Ash Road, Troll Legionnaire in Varn's Fields)",
						pt = "Quebre os bandos do pedágio: 35 trolls (Troll Champion na Estrada das Cinzas, Troll Legionnaire nos Campos "
							.. "de Varn)"}}
			}},

		anvildeep_deserters = {zone = "Minas Rachadas",
			name = {en = "The Deserters of the Mines", pt = "Os Desertores das Minas"},
			story = {
				en = "A company of dwarves broke their oath to the obsidian forges and took a mine with them. The Compact calls it "
					.. "theft; the dwarves call it a strike. I call it a page I want written. Their trail crosses Varn's Fields and ends in "
					.. "the Cracked Mines. End the strike the way the Compact ends everything.",
				pt = "Uma companhia de anões quebrou o juramento às forjas de obsidiana e levou uma mina junto. O Pacto chama isso de "
					.. "roubo; os anões chamam de greve. Eu chamo de página que quero escrita. O rastro deles cruza os Campos de Varn e "
					.. "termina nas Minas Rachadas. Termine a greve do jeito que o Pacto termina tudo."},
			steps = {
				[1] = {text = {en = "Find the deserters' trail in Varn's Fields (marked on your map)",
					pt = "Encontre o rastro dos desertores nos Campos de Varn (marcado no seu mapa)"}},
				[2] = {monsters = {"Dwarf Geomancer", "Clay Guardian"},
					text = {en = "Defeat 40 deserters and the guards they shaped, in the Cracked Mines (Dwarf Geomancer, Clay Guardian)",
						pt = "Derrote 40 desertores e os guardas que eles moldaram, nas Minas Rachadas (Dwarf Geomancer, Clay Guardian)"}}
			}},

		rime_giants = {zone = "Campos de Varn",
			name = {en = "The Eaten Harvest", pt = "A Colheita Devorada"},
			story = {
				en = "Varn's Fields fed three towns. Then the Tithe took the farmers, and the chitterkin took the grain. The Thornbound "
					.. "Circle hid its last seed under those furrows, and the swarm is digging. Elder Bramwyn asked me for someone who does "
					.. "not mind the legs. Walk the fields, break the swarm, then let Bramwyn hear it from you.",
				pt = "Os Campos de Varn alimentavam três cidades. Depois o Dízimo levou os lavradores, e os Chitterkin levaram o grão. O "
					.. "Círculo Espinhoso escondeu suas últimas sementes debaixo daqueles sulcos, e o enxame está cavando. O Elder "
					.. "Bramwyn me pediu alguém que não se importe com as patas. Percorra os campos, quebre o enxame e deixe que Bramwyn "
					.. "ouça isso de você."},
			steps = {
				[1] = {text = {en = "Walk the eaten furrows of Varn's Fields (marked on your map)",
					pt = "Percorra os sulcos devorados dos Campos de Varn (marcado no seu mapa)"}},
				[2] = {monsters = {"Chitterkin"},
					text = {en = "Break the swarm: 40 Chitterkin", pt = "Quebre o enxame: 40 Chitterkin"}},
				[3] = {reply = {en = "The seed is dry and whole. It will wait for hands better than ours. Thank the Archivist for me.",
					pt = "A semente está seca e inteira. Vai esperar por mãos melhores que as nossas. Agradeça à Arquivista por mim."}}
			}},

		stone_watchers = {zone = "Campos de Varn",
			name = {en = "The Watchers of Varn", pt = "Os Vigias de Varn"},
			story = {
				en = "The Lantern Road runs on into Varn's Fields. The Vigil paid men there to watch the graves; when the pay stopped, they "
					.. "kept the spades and sold what they watched. Someone buys the dead by the cartload. Find the watchers' post and "
					.. "break them.",
				pt = "A Estrada das Lanternas segue até os Campos de Varn. A Vigília pagava homens ali para vigiar os túmulos; quando o "
					.. "pagamento parou, eles ficaram com as pás e passaram a vender o que vigiavam. Alguém compra os mortos às carroças. "
					.. "Encontre o posto dos vigias e acabe com eles."},
			steps = {
				[1] = {text = {en = "Find the watchers' post in Varn's Fields (marked on your map)",
					pt = "Encontre o posto dos vigias nos Campos de Varn (marcado no seu mapa)"}},
				[2] = {monsters = {"Bandit"},
					text = {en = "Break 40 of the grave sellers (Bandit)", pt = "Acabe com 40 vendedores de túmulos (Bandit)"}},
				[3] = {text = {en = "Tell the Archivist who buys the dead", pt = "Conte à Arquivista quem compra os mortos"}}
			},
			outro = {en = "Carts, all of them bound for the Cracked Mines. Someone is gathering the dead, then. The road goes on.",
				pt = "Carroças, todas a caminho das Minas Rachadas. Alguém está reunindo os mortos, então. A estrada continua."}},

		grave_circle = {zone = "Minas Rachadas",
			story = {
				en = "The carts end in the Cracked Mines, in a circle that thinks the Cinders were a gift. The necromancers who drew "
					.. "it are gone; the geomancers they taught mix the Vigil's dead into clay and give the clay a name, and stone woken by "
					.. "that work keeps the books. Go to the circle, end its servants, then its keepers. Bring me whatever they were writing.",
				pt = "As carroças terminam nas Minas Rachadas, num círculo que acha que as Brasas foram um presente. Os necromantes que o "
					.. "traçaram se foram; os geomantes que eles ensinaram misturam os mortos da Vigília ao barro e dão um nome ao barro, e a "
					.. "pedra que esse trabalho despertou guarda os livros. Vá ao círculo, acabe com seus servos, depois com seus guardiões. Traga-me o que estavam escrevendo."},
			steps = {
				[1] = {text = {en = "Find the grave circle in the Cracked Mines (marked on your map)",
					pt = "Encontre o círculo das covas nas Minas Rachadas (marcado no seu mapa)"}},
				[2] = {monsters = {"Dwarf Geomancer", "Clay Guardian"},
					text = {en = "End 40 of the circle's servants (Dwarf Geomancer, Clay Guardian)",
						pt = "Acabe com 40 servos do círculo (Dwarf Geomancer, Clay Guardian)"}},
				[3] = {monsters = {"Massive Earth Elemental", "Enraged Crystal Golem"},
					text = {en = "End 15 keepers of its books (Massive Earth Elemental, Enraged Crystal Golem)",
						pt = "Acabe com 15 guardiões de seus livros (Massive Earth Elemental, Enraged Crystal Golem)"}}
			}},

		dragon_census = {zone = "Vilas Dizimadas",
			story = {
				en = "The Veiled Choir counts dragons the way farmers count clouds: to know what the year will bring. No one sees the "
					.. "brood that burned the Tithed Villages, but brimstone bugs only hatch in fresh dragon ash, and the spiders grow fat on "
					.. "them. Count the ash. Thin what lives in it, then tell Cantor Velith what you saw.",
				pt = "O Coro Velado conta dragões como fazendeiros contam nuvens: para saber o que o ano trará. Ninguém vê a ninhada que "
					.. "queimou as Vilas Dizimadas, mas os Brimstone Bugs só nascem em cinza fresca de dragão, e as aranhas engordam com "
					.. "eles. Conte a cinza. Reduza o que vive nela e conte ao Cantor Velith o que você viu."},
			steps = {
				[1] = {text = {en = "Find the burned square of the Tithed Villages (marked on your map)",
					pt = "Encontre a praça queimada das Vilas Dizimadas (marcado no seu mapa)"}},
				[2] = {monsters = {"Brimstone Bug", "Giant Spider"},
					text = {en = "Thin the ash brood: 40 kills (Brimstone Bug, Giant Spider)",
						pt = "Reduza a ninhada da cinza: 40 mortes (Brimstone Bug, Giant Spider)"}},
				[3] = {reply = {en = "Forty, and the ash still warm. The count is worse than we sang. Someone pays that brood. The Archivist will "
						.. "want to know who.",
					pt = "Quarenta, e a cinza ainda quente. A contagem é pior do que cantamos. Alguém paga essa ninhada. A Arquivista "
						.. "vai querer saber quem."}}
			},
			outro = {en = "The census is open again. Come back when you can face the ones who feed the brood.",
				pt = "O censo está aberto de novo. Volte quando puder enfrentar quem alimenta a ninhada."}},

		dragon_lords = {zone = "Fortaleza do Dízimo",
			name = {en = "The Brood's Tithe", pt = "O Dízimo da Ninhada"},
			story = {
				en = "The dragons do not burn the villages for sport. They burn the ones that do not pay. The Tithe Fortress collects gold "
					.. "and cattle for the lords of the brood, and its sludgebrass men carry the carts. Break the carriers and bring me rune "
					.. "shards to bind the pages, since dragon fire eats ordinary glue.",
				pt = "Os dragões não queimam as vilas por esporte. Queimam as que não pagam. A Fortaleza do Dízimo recolhe ouro e gado para "
					.. "os senhores da ninhada, e os homens de latão levam as carroças. Quebre os carregadores e traga-me fragmentos "
					.. "rúnicos para unir as páginas, já que o fogo de dragão come cola comum."},
			steps = {
				[1] = {monsters = {"Sludgebrass Bandit"},
					text = {en = "Break 30 carriers of the tithe in the Tithe Fortress (Sludgebrass Bandit)",
						pt = "Quebre 30 carregadores do dízimo na Fortaleza do Dízimo (Sludgebrass Bandit)"}}
			}},

		moon_sick = {zone = "Fortaleza do Dízimo",
			steps = {
				[1] = {monsters = {"Werewolf", "Werebear"},
					text = {en = "End 40 of the moon-sick round the Tithe Fortress (Werewolf, Werebear)",
						pt = "Acabe com 40 enfermos da lua em volta da Fortaleza do Dízimo (Werewolf, Werebear)"}},
				[2] = {reply = {en = "Then they rest. Something drives them toward Ostenvale's canals, though. Ask the Archivist about the hundred "
						.. "heads.",
					pt = "Então eles descansam. Mas algo os empurra para os canais de Ostenvale. Pergunte à Arquivista sobre as cem "
						.. "cabeças."}}
			}},

		hundred_heads = {zone = "Subúrbios de Ostenvale",
			story = {
				en = "Something in the canals under Ostenvale's suburbs has a hundred children. By night they walk up the steps with a "
					.. "crocodile's head or a lioness's, and in the morning a street is empty. The moon-sick were running from her. Find "
					.. "the steps and cut until the count runs the other way.",
				pt = "Algo nos canais sob os Subúrbios de Ostenvale tem cem filhos. À noite eles sobem os degraus com cabeça de crocodilo ou "
					.. "de leoa, e de manhã uma rua está vazia. Os enfermos da lua fugiam dela. Encontre os degraus e corte até a conta "
					.. "andar para o outro lado."},
			steps = {
				[1] = {text = {en = "Find the canal steps in Ostenvale's suburbs (marked on your map)",
					pt = "Encontre os degraus do canal nos Subúrbios de Ostenvale (marcado no seu mapa)"}},
				[2] = {monsters = {"Werecrocodile", "Werelioness"},
					text = {en = "Cut down 40 of the hundred children (Werecrocodile, Werelioness)",
						pt = "Derrube 40 dos cem filhos (Werecrocodile, Werelioness)"}}
			},
			outro = {en = "Fewer heads than yesterday. By that canal, this is what victory looks like.",
				pt = "Menos cabeças que ontem. Perto daquele canal, é assim que a vitória se parece."}},

		lost_souls = {zone = "Subúrbios de Ostenvale",
			story = {
				en = "The Vigil's bells ring by themselves now over Ostenvale's suburbs. The betrayed wraiths came up through the graveyard "
					.. "and scratch the names off the headstones, and a soul whose name is gone walks all night looking for it. Warden Ysolde "
					.. "wants the bells quiet. Lay the wraiths to rest, then tell her the names are safe.",
				pt = "Os sinos da Vigília tocam sozinhos agora sobre os Subúrbios de Ostenvale. Os Betrayed Wraiths subiram pelo cemitério e "
					.. "raspam os nomes das lápides, e uma alma sem nome anda a noite inteira à procura dele. A Warden Ysolde quer os "
					.. "sinos em silêncio. Dê descanso a esses espectros e diga a ela que os nomes estão a salvo."},
			steps = {
				[1] = {monsters = {"Betrayed Wraith"},
					text = {en = "Lay 50 Betrayed Wraiths to rest among the graves of Ostenvale's suburbs",
						pt = "Dê descanso a 50 Betrayed Wraiths entre os túmulos dos Subúrbios de Ostenvale"}},
				[2] = {reply = {en = "The bells stopped an hour ago. The last soul to leave wore a court's colours. Tell the Archivist: bones, and a "
						.. "crown.",
					pt = "Os sinos pararam há uma hora. A última alma a partir usava as cores de uma corte. Diga à Arquivista: ossos, e uma "
						.. "coroa."}}
			}},

		bone_court = {zone = "Catacumbas da Brasa Negra",
			story = {
				en = "Under Ostenvale, long before the cathedral, the Bone Court had a crown of its own: warriors who never tire and never "
					.. "forget an insult. They have risen in the Blackember Catacombs. Break the court and bring me rune shards; I will seal "
					.. "its records so it cannot rise a third time.",
				pt = "Sob Ostenvale, muito antes da catedral, a Corte de Ossos tinha a própria coroa: guerreiros que nunca cansam e nunca "
					.. "esquecem uma ofensa. Eles se ergueram nas Catacumbas da Brasa Negra. Quebre a corte e traga-me fragmentos rúnicos; "
					.. "vou selar seus registros para que não se erga uma terceira vez."},
			steps = {
				[1] = {monsters = {"Bone Warrior"},
					text = {en = "Break 50 of the Bone Court in the Blackember Catacombs (Bone Warrior)",
						pt = "Quebre 50 da Corte de Ossos nas Catacumbas da Brasa Negra (Bone Warrior)"}}
			}},

		pit_outcasts = {zone = "Catacumbas da Brasa Negra",
			story = {
				en = "Even demons have exiles. The outcasts of the pit keep a market in the Blackember Catacombs and sell what they know to "
					.. "anyone with steel. The Grim Reapers followed the trade: they collect from whoever bought and could not pay. The "
					.. "Compact would like silence. End them both, then tell Forgemaster Brannoc the market is closed.",
				pt = "Até demônios têm exilados. Os proscritos do abismo mantêm um mercado nas Catacumbas da Brasa Negra e vendem o que "
					.. "sabem a quem tiver aço. Os Grim Reapers vieram atrás do negócio: cobram de quem comprou e não pôde pagar. O Pacto "
					.. "gostaria de silêncio. Acabe com os dois e diga ao Forgemaster Brannoc que o mercado fechou."},
			steps = {
				[1] = {monsters = {"Demon Outcast", "Grim Reaper"},
					text = {en = "Close the market: 50 sellers and collectors (Demon Outcast, Grim Reaper)",
						pt = "Feche o mercado: 50 vendedores e cobradores (Demon Outcast, Grim Reaper)"}},
				[2] = {reply = {en = "Closed. Good. What they sold was always half a lie, and the other half was worse.",
					pt = "Fechado. Ótimo. O que vendiam era sempre meia mentira, e a outra metade era pior."}}
			}},

		unburied_wings = {zone = "Catedral de Ostenvale",
			story = {
				en = "The tithe carts you broke were not the end of the road. The gold went to the brood, and the dead went to Ostenvale "
					.. "Cathedral, where black dragons roost in the nave and grimeleeches drink what they leave. Find the nave, end the "
					.. "leeches, then the black ones. The census must count the dead too.",
				pt = "As carroças do dízimo que você quebrou não eram o fim da estrada. O ouro ia para a ninhada, e os mortos iam para a "
					.. "Catedral de Ostenvale, onde dragões negros pousam na nave e os Grimeleeches bebem o que eles deixam. Encontre a nave, "
					.. "acabe com as sanguessugas e depois com os negros. O censo precisa contar os mortos também."},
			steps = {
				[1] = {text = {en = "Find the dragons' roost in Ostenvale Cathedral (marked on your map)",
					pt = "Encontre o poleiro dos dragões na Catedral de Ostenvale (marcado no seu mapa)"}},
				[2] = {monsters = {"Grimeleech"},
					text = {en = "End 40 Grimeleeches that drink from the unburied", pt = "Acabe com 40 Grimeleeches que bebem dos insepultos"}},
				[3] = {monsters = {"Black Dragon"}}
			}},

		bone_choir = {zone = "Jardins do Firmamento",
			story = {
				en = "A choir of monks sang the dead asleep for a hundred years, up where the Firmament keeps its gardens. The night the "
					.. "Cinders fell they lost the tune; now the dead sing back, and the song walks from the gardens to the choir halls. The "
					.. "Ashen Vigil wants it silenced, and I want to know the words. Break the choir: forty of its singers.",
				pt = "Um coro de monges cantou por cem anos para os mortos dormirem, lá no alto, onde o Firmamento guarda seus jardins. Na "
					.. "noite em que as Brasas caíram eles perderam a melodia; agora os mortos cantam de volta, e a canção caminha dos "
					.. "jardins até os salões do coro. A Vigília Cinzenta quer silenciá-la, e eu quero saber a letra. Quebre o coro: "
					.. "quarenta de seus cantores."},
			steps = {
				[1] = {monsters = {"Shadowreaper", "Bonecleaver"},
					text = {en = "Silence 40 of the choir's dead (Shadowreaper in the Gardens of the Firmament, Bonecleaver in the Choir Halls)",
						pt = "Silencie 40 mortos do coro (Shadowreaper nos Jardins do Firmamento, Bonecleaver nos Salões do Coro)"}}
			}},

		mould_gardens = {zone = "Rios de Lava",
			name = {en = "The Bone Gardens", pt = "Os Jardins de Osso"},
			story = {
				en = "On the banks of the Rivers of Fire, something planted bones in warm ash and watered them with cinders. They "
					.. "sprouted. The Thornbound Circle has pruned many gardens, but never one that swings back. Walk into the rows and cut "
					.. "them down to the stone before the wind carries the seed.",
				pt = "Nas margens dos Rios de Lava, algo plantou ossos em cinza morna e os regou com brasas. Eles brotaram. O Círculo "
					.. "Espinhoso já podou muitos jardins, mas nunca um que revidasse. Entre nos canteiros e corte tudo até a pedra antes que "
					.. "o vento leve a semente."},
			steps = {
				[1] = {text = {en = "Enter the bone gardens by the Rivers of Fire (marked on your map)",
					pt = "Entre nos jardins de osso junto aos Rios de Lava (marcado no seu mapa)"}},
				[2] = {monsters = {"Doombone", "Bonecleaver"},
					text = {en = "Cut back 60 of the garden (Doombone, Bonecleaver)", pt = "Pode 60 do jardim (Doombone, Bonecleaver)"}}
			}},

		ash_widows = {zone = "Viúvamar",
			story = {
				en = "On the broken coast, from the Mossgrave Tangle to Widowmere, the widows spin silk out of ash and the hexers sell it as "
					.. "burial cloth. Whatever is wrapped in it does not stay buried. End the widows and the hands that trade their silk, "
					.. "then tell Elder Bramwyn the trade is cut.",
				pt = "Na costa partida, do Emaranhado de Musgo até Viúvamar, as viúvas tecem seda com cinza, e os bruxos a vendem como "
					.. "mortalha. O que é envolvido nela não fica enterrado. Acabe com as viúvas e com as mãos que vendem sua seda e diga ao "
					.. "Elder Bramwyn que o comércio foi cortado."},
			steps = {
				[1] = {monsters = {"Nightfang Widow", "Mirethorn Hexer", "Gloomstinger", "Shadowcrystal Widow"},
					text = {en = "End 60 widows and traders (Mirethorn Hexer, Nightfang Widow, Gloomstinger, Shadowcrystal Widow)",
						pt = "Acabe com 60 viúvas e comerciantes (Mirethorn Hexer, Nightfang Widow, Gloomstinger, Shadowcrystal Widow)"}},
				[2] = {reply = {en = "Cut, and the cloth burned? Then the dead of the coast may finally sleep.",
					pt = "Cortado, e a seda queimada? Então os mortos da costa talvez finalmente durmam."}}
			}},

		furnace_phantoms = {zone = "Fundo das Fornalhas", steps = {[1] = {monsters = {"Infernal Demon", "Infernal Phantom"}}}},

		wyrm_tithe = {zone = "Galerias da Serpe",
			steps = {
				[1] = {monsters = {"Ashfang Wrym", "Shadowvein Wrym", "Stormvein Wrym", "Viridscale Wrym"},
					text = {en = "Slay 50 wrym in the Wyrmspine Hollows (Ashfang, Shadowvein, Stormvein, Viridscale)",
						pt = "Abata 50 wrym nas Galerias da Serpe (Ashfang, Shadowvein, Stormvein, Viridscale)"}}
			}},

		ash_requiem = {zone = "Cripta do Pranto",
			steps = {
				[1] = {monsters = {"Frost Maiden", "Loricate Orger", "Tundra Troll"},
					text = {en = "Thin the lost court in Dreadmourn Crypt: 60 kills (Frost Maiden, Loricate Orger, Tundra Troll)",
						pt = "Reduza a corte perdida na Cripta do Pranto: 60 mortes (Frost Maiden, Loricate Orger, Tundra Troll)"}}
			}},

		kharzun_anvil = {zone = "Lodo da Forca",
			steps = {
				[1] = {monsters = {"Facetis", "Gloamfang Ravager"},
					text = {en = "Break 80 of the Crucible's servants (Facetis, Gloamfang Ravager)",
						pt = "Quebre 80 servos do Crisol (Facetis, Gloamfang Ravager)"}}
			},
			outro = {en = "His anvil rang once when he fell. Brannoc heard it in his forge, and put his own hammer down for the day.",
				pt = "A bigorna dele soou uma vez quando ele caiu. Brannoc ouviu da própria forja e largou o martelo pelo resto do dia."}},

		fallen_seraph = {zone = "Ermo da Bigorna",
			steps = {[1] = {monsters = {"Bloodantler Fiend", "Cinderskull Reaver", "Rimeshroud Revenant"}}}},

		-- the Tale of Cinderhold: the elites and their places come from the world; the stories name where they stand now
		cinderhold_1 = {zone = "Estrada das Cinzas",
			story = {
				en = "I keep the Chronicle of what the realm does. Older than the Chronicle is my first ledger: the founding of "
					.. "Cinderhold, written by the city's first archivist. The night the Cinders fell the city burned, someone tore the ten "
					.. "chapters out, and the pages went where the ash went. One went down a troll's throat on the Ash Road, and the troll "
					.. "grew clever on it. Bring the page back. The city's tale begins again.",
				pt = "Eu guardo a Crônica do que o reino faz. Mais antigo que a Crônica é o meu primeiro registro: a fundação de Cinderhold, "
					.. "escrita pela primeira arquivista da cidade. Na noite em que as Brasas caíram, a cidade queimou, alguém arrancou os dez "
					.. "capítulos, e as páginas foram para onde a cinza foi. Uma desceu pela garganta de um troll na Estrada das Cinzas, e o "
					.. "troll ficou esperto com ela. Traga a página de volta. A história da cidade começa de novo."}},
		cinderhold_2 = {zone = "Campos de Varn",
			story = {
				en = "The second page speaks of a bell cast from the founders' first fire. The Ashen Vigil rang it for every death in the "
					.. "young city. Warden Ysolde will know where it hung. A gargoyle carried the page off to Varn's Fields and guards it "
					.. "there as if it were its own heart.",
				pt = "A segunda página fala de um sino fundido no primeiro fogo dos fundadores. A Vigília Cinzenta o tocava a cada morte na "
					.. "cidade jovem. A Warden Ysolde vai saber onde ele ficava. Uma gárgula levou a página para os Campos de Varn e a guarda "
					.. "lá como se fosse o próprio coração."}},
		cinderhold_3 = {zone = "Minas Rachadas",
			story = {
				en = "The walls of Cinderhold were mortared with dragon ash, the third page says; the Cinderforge Compact still swears by the "
					.. "recipe. Ashmaw, the old dragon who swallowed the page with the mortar-masters, sleeps in the Cracked Mines, and his "
					.. "heat wakes the stone. Take the page back, and enough of that burnt stone for the Compact's kilns.",
				pt = "As muralhas de Cinderhold foram assentadas com cinza de dragão, diz a terceira página; o Pacto da Forja de Brasa ainda "
					.. "jura pela receita. Ashmaw, o dragão velho que engoliu a página junto com os mestres de argamassa, dorme nas Minas "
					.. "Rachadas, e o calor dele acorda a pedra. Recupere a página, e pedra queimada suficiente para os fornos do Pacto."},
			steps = {
				[2] = {monsters = {"Massive Earth Elemental", "Earth Elemental", "Enraged Crystal Golem"},
					text = {en = "Gather burnt stone for the kilns: break 20 that his heat woke (Earth Elemental, Massive Earth Elemental, "
							.. "Enraged Crystal Golem)",
						pt = "Junte pedra queimada para os fornos: quebre 20 que o calor dele acordou (Earth Elemental, Massive Earth Elemental, "
							.. "Enraged Crystal Golem)"}}
			}},
		cinderhold_4 = {zone = "Fortaleza do Dízimo",
			story = {
				en = "Lizard legions marched with the founders once, sworn to the city for a share of its fire. The fourth page holds their "
					.. "oath. Their warlord broke it the night the Cinders fell, and now his heir sells his spears to the Tithe Fortress and "
					.. "keeps the page as a trophy. Forgemaster Brannoc kept the Compact's copy of that oath; ask him what it was worth.",
				pt = "Legiões de lagartos marcharam com os fundadores um dia, juradas à cidade por uma parte do seu fogo. A quarta página "
					.. "guarda o juramento delas. O senhor da guerra delas o quebrou na noite em que as Brasas caíram, e agora seu herdeiro "
					.. "vende suas lanças à Fortaleza do Dízimo e guarda a página como troféu. O Forgemaster Brannoc guardou a cópia do Pacto "
					.. "desse juramento; pergunte a ele quanto valia."}},
		cinderhold_5 = {zone = "Subúrbios de Ostenvale",
			story = {
				en = "The fifth page is a hymn, the first song sung in Cinderhold. The Veiled Choir lost it, and something else learned it: "
					.. "in Ostenvale's suburbs a horror sings it backwards, and those who hear it choke. Ask Cantor Velith what the hymn was; "
					.. "then silence the thing that stole it.",
				pt = "A quinta página é um hino, a primeira canção cantada em Cinderhold. O Coro Velado a perdeu, e outra coisa a aprendeu: "
					.. "nos Subúrbios de Ostenvale, um horror a canta de trás para a frente, e quem a ouve sufoca. Pergunte ao Cantor Velith "
					.. "que hino era; depois silencie a coisa que o roubou."}},
		cinderhold_6 = {zone = "Catedral de Ostenvale",
			story = {
				en = "The sixth page was never written. The first archivist died with her quill in hand, and the quill went on writing "
					.. "without her, in the library of Ostenvale Cathedral. It writes the city's tale wrong, and the books there believe it. "
					.. "Break the quill and bring me what it wrote.",
				pt = "A sexta página nunca foi escrita. A primeira arquivista morreu com a pena na mão, e a pena continuou escrevendo sem ela, "
					.. "na biblioteca da Catedral de Ostenvale. Ela escreve a história da cidade errado, e os livros de lá acreditam. Quebre a "
					.. "pena e me traga o que ela escreveu."}},
		cinderhold_7 = {zone = "Casas dos Servos",
			story = {
				en = "The seventh page tells of the founders' first winter, when the Thornbound Circle kept the city alive with seed and "
					.. "root. A hydra ate that winter's stores and the page with them, and climbed out of reach: it nests in the Servants' "
					.. "Halls of the Firmament, and frost follows it. Elder Bramwyn remembers the seed; ask him, then end the hydra.",
				pt = "A sétima página conta o primeiro inverno dos fundadores, quando o Círculo Espinhoso manteve a cidade viva com sementes e "
					.. "raízes. Uma hidra comeu as provisões daquele inverno e a página junto, e subiu para longe do alcance: faz ninho nas "
					.. "Casas dos Servos, no Firmamento, e a geada a segue. O Elder Bramwyn se lembra da semente; pergunte a ele, depois acabe "
					.. "com a hidra."}},
		cinderhold_8 = {zone = "Salão do Coro",
			story = {
				en = "The eighth page tells of the night the Cinders fell: the founders lit a last light in the high tower so the people "
					.. "could find their way out of the ash. In the Hall of the Choir an archon took the light up and now believes it is the "
					.. "light. Put it out, gently if you can, and tell Warden Ysolde; the Vigil swore to keep that light.",
				pt = "A oitava página conta a noite em que as Brasas caíram: os fundadores acenderam uma última luz na torre alta para que o "
					.. "povo achasse a saída da cinza. No Salão do Coro, um arconte tomou essa luz e agora acredita que é a luz. Apague-a, com "
					.. "cuidado se puder, e conte à Warden Ysolde; a Vigília jurou guardar aquela luz."}},
		cinderhold_9 = {zone = "Costa do Sal",
			story = {
				en = "The ninth page went to sea with the founders' ships, which carried the city's fire away. The pyrarchs of the brine "
					.. "burned the ships on the Brinescar Strand and kept the fire, and the page, in the crown of their eldest. Take the "
					.. "crown. The Compact will want the fire back too, but the page is mine.",
				pt = "A nona página foi para o mar com os navios dos fundadores, que levavam o fogo da cidade para longe. Os pirarcas da "
					.. "salmoura queimaram os navios na Costa do Sal e ficaram com o fogo, e com a página, na coroa do mais velho deles. Tome a "
					.. "coroa. O Pacto também vai querer o fogo de volta, mas a página é minha."}},
		cinderhold_10 = {zone = "Viúvamar",
			story = {
				en = "The last page names the Founding Stone, the first hearth of Cinderhold, which the survivors carried to the broken "
					.. "coast when the city burned. At Widowmere something from the pit sat down on it and never got up, and it drinks the "
					.. "city's first fire. End it, and come back to me. We will write the last chapter together.",
				pt = "A última página nomeia a Pedra Fundamental, a primeira lareira de Cinderhold, que os sobreviventes levaram para a costa "
					.. "partida quando a cidade queimou. Em Viúvamar, algo do abismo sentou nela e nunca mais levantou, e bebe o primeiro fogo "
					.. "da cidade. Acabe com isso e volte para mim. Escreveremos o último capítulo juntos."}}
	},

	-- ======================================================== the Reaches: level 600 to 2460
	high = {
		{key = "ashmaw_tally", slot = 90, minLevel = 600, band = {600, 720}, faction = "vigil", zone = "Ossuário Cinzento",
			name = {en = "The Ashmaw Tally", pt = "A Contagem dos Ashmaw"},
			story = {
				en = "The Ashmaw clans count their dead by the skull and stack them in the Sablemourn Ossuary. This year the stack grew "
					.. "faster than the clan can die. They are stacking ours. The Vigil wants the raiders and the bonecallers stopped, and "
					.. "I want to know whose names are on the lower shelves.",
				pt = "Os clãs Ashmaw contam seus mortos por crânio e os empilham no Ossuário Cinzento. Este ano a pilha cresceu mais rápido "
					.. "do que o clã consegue morrer. Eles estão empilhando os nossos. A Vigília quer parar os saqueadores e os "
					.. "invocadores, e eu quero saber de quem são os nomes nas prateleiras de baixo."},
			steps = {
				kill(60, {"Ashmaw Raider", "Ashmaw Bonecaller"},
					"Stop 60 of the clan in the Sablemourn Ossuary (Ashmaw Raider, Ashmaw Bonecaller)",
					"Pare 60 do clã no Ossuário Cinzento (Ashmaw Raider, Ashmaw Bonecaller)"),
				{kind = "talk", npc = YSOLDE, text = {en = "Tell Warden Ysolde in any city about the tale",
					pt = "Conte à Warden Ysolde, em qualquer cidade, sobre a história"},
					reply = {en = "Ours, on their shelves. I will send a cart and a priest. And someone who can climb.",
						pt = "Os nossos, nas prateleiras deles. Vou mandar uma carroça e um padre. E alguém que saiba escalar."}},
				report("Read the names to the Archivist", "Leia os nomes para a Arquivista")
			},
			rewards = {xpLevels = 0.4, gold = 550000, items = {{id = FATE, count = 2, name = "Orb of Fate"}}, rep = 850},
			outro = {en = "Forty names I knew, and one I taught to read. Thank you for bringing them down.",
				pt = "Quarenta nomes que eu conhecia, e um que ensinei a ler. Obrigada por tirá-los de lá."}},

		{key = "verdant_eye", slot = 91, minLevel = 660, band = {660, 800}, faction = "circle", zone = "Fenda das Brasas",
			requires = "ashmaw_tally",
			name = {en = "The Verdant Eye", pt = "O Olho Verdejante"},
			story = {
				en = "The bonecallers did not learn to call by themselves. In the Embergut Rift the slagborer queens feed an eye that "
					.. "never closes, and whatever it looks at grows, even the dead. The Thornbound Circle has a word for growth without "
					.. "end, and it is not a kind one. Starve the eye, then shut it.",
				pt = "Os invocadores não aprenderam a chamar sozinhos. Na Fenda das Brasas, as rainhas Slagborer alimentam um olho que nunca "
					.. "se fecha, e tudo o que ele olha cresce, até os mortos. O Círculo Espinhoso tem uma palavra para crescimento sem fim, "
					.. "e não é gentil. Deixe o olho faminto e depois feche-o."},
			steps = {
				kill(60, {"Slagborer Queen", "Shaper Matriarch"},
					"Starve the eye: 60 of those who feed it in the Embergut Rift (Slagborer Queen, Shaper Matriarch)",
					"Deixe o olho faminto: 60 dos que o alimentam na Fenda das Brasas (Slagborer Queen, Shaper Matriarch)"),
				kill(1, {"Vharzul the Verdant Eye"}, "Defeat Vharzul the Verdant Eye in the Embergut Rift",
					"Derrote Vharzul, o Olho Verdejante, na Fenda das Brasas"),
				report("Tell the Archivist the eye is shut", "Conte à Arquivista que o olho se fechou")
			},
			rewards = {xpLevels = 0.4, gold = 680000, items = {{id = FATE, count = 2, name = "Orb of Fate"}}, rep = 950},
			outro = {en = "Bramwyn asked me what colour it was. I told him green. He did not sleep either.",
				pt = "Bramwyn me perguntou de que cor era. Eu disse verde. Ele também não dormiu."}},

		{key = "marble_debt", slot = 92, minLevel = 730, band = {730, 870}, faction = "compact", zone = "Mármore Negro",
			name = {en = "The Marble Debt", pt = "A Dívida de Mármore"},
			story = {
				en = "The Compact paid giants to raise the Blackmarble Halls and never paid the last tenth. The asuras kept the halls as "
					.. "security, hired trolls in iron to hold the doors, and have charged interest ever since. Forgemaster Brannoc says the "
					.. "debt is void. Go and explain it to them.",
				pt = "O Pacto pagou gigantes para erguer o Mármore Negro e nunca pagou o último décimo. Os asuras ficaram com os salões como "
					.. "garantia, contrataram trolls de ferro para guardar as portas e cobram juros desde então. O Forgemaster Brannoc diz que "
					.. "a dívida está anulada. Vá explicar isso a eles."},
			steps = {
				kill(70, {"Giant Asura", "Ironbound Troll"},
					"Settle the debt with 70 creditors in the Blackmarble Halls (Giant Asura, Ironbound Troll)",
					"Acerte a dívida com 70 credores no Mármore Negro (Giant Asura, Ironbound Troll)"),
				{kind = "talk", npc = BRANNOC, text = {en = "Tell Forgemaster Brannoc in Brenmoor Camp about the tale",
					pt = "Conte ao Forgemaster Brannoc, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "Void. I like that word. Tell the Archivist to write it large and leave out the tenth.",
						pt = "Anulada. Gosto dessa palavra. Diga à Arquivista para escrever bem grande e não citar o décimo."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.4, gold = 830000, items = {{id = FATE, count = 2, name = "Orb of Fate"}}, rep = 1050},
			outro = {en = "I wrote the tenth in the margin. Someone should remember who was owed.",
				pt = "Escrevi o décimo na margem. Alguém deve lembrar a quem se devia."}},

		{key = "salt_ledger", slot = 93, minLevel = 850, band = {850, 1000}, faction = "compact", zone = "Enseada dos Corsários",
			name = {en = "The Salt Ledger", pt = "O Registro de Sal"},
			story = {
				en = "The corsairs of the Reach keep a ledger too: every ship they burned, in good handwriting. Their gashrunners would drown "
					.. "it before they let it be read. I have wanted that book for eleven years. Break the crews and bring me rune shards; "
					.. "salt eats paper, and I mean to bind this one in stone.",
				pt = "Os corsários da Enseada também têm um registro: cada navio que queimaram, em boa letra. Os Gashrunners o afogariam antes "
					.. "de deixar que alguém o lesse. Eu quero esse livro há onze anos. Quebre as tripulações e traga-me fragmentos rúnicos; o "
					.. "sal come papel, e pretendo encadernar este em pedra."},
			steps = {
				kill(70, {"Ironhook Corsair", "Gashrunner"}, "Break 70 of the crews in Corsairs' Reach (Ironhook Corsair, Gashrunner)",
					"Quebre 70 das tripulações na Enseada dos Corsários (Ironhook Corsair, Gashrunner)"),
				shards(30)
			},
			rewards = {xpLevels = 0.35, gold = 1200000, items = graft(1), rep = 1150},
			outro = {en = "Four hundred ships. They drew a small wave beside each one. I wish they had been worse at it.",
				pt = "Quatrocentos navios. Eles desenharam uma ondinha ao lado de cada um. Queria que desenhassem pior."}},

		{key = "moonless_king", slot = 94, minLevel = 960, band = {960, 1100}, faction = "circle", zone = "Ilha do Vento Branco",
			name = {en = "The Moonless King", pt = "O Rei sem Lua"},
			story = {
				en = "On Rimewind Isle the moon has not risen in a hundred years. Orvhast took it, the ice witches say, because it "
					.. "watched him kill his brothers. The Thornbound Circle's seeds need a moon to wake. End the court of ice, end Orvhast, "
					.. "and look up when it is over.",
				pt = "Na Ilha do Vento Branco, a lua não nasce há cem anos. Orvhast a tomou, dizem as bruxas do gelo, porque ela o viu matar os "
					.. "irmãos. As sementes do Círculo Espinhoso precisam de lua para acordar. Acabe com a corte de gelo, acabe com Orvhast e "
					.. "olhe para cima quando terminar."},
			steps = {
				kill(70, {"Elite Ice Witch", "Ice Lich"}, "End 70 of the court of ice on Rimewind Isle (Elite Ice Witch, Ice Lich)",
					"Acabe com 70 da corte de gelo na Ilha do Vento Branco (Elite Ice Witch, Ice Lich)"),
				kill(1, {"Orvhast the Moonless"}, "Defeat Orvhast the Moonless on Rimewind Isle",
					"Derrote Orvhast, o Sem Lua, na Ilha do Vento Branco"),
				{kind = "talk", npc = BRAMWYN, text = {en = "Tell Elder Bramwyn in Brenmoor Camp about the tale",
					pt = "Conte ao Elder Bramwyn, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "It rose last night. Thin as a fingernail, but it rose. I stood outside until I was cold.",
						pt = "Ela nasceu ontem à noite. Fina como uma unha, mas nasceu. Fiquei lá fora até sentir frio."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.3, gold = 1900000, items = graft(1), rep = 1300},
			outro = {en = "A hundred years without a moon, and they still wrote \"moonlit\" in their letters. People are stubborn.",
				pt = "Cem anos sem lua, e eles ainda escreviam \"ao luar\" nas cartas. As pessoas são teimosas."}},

		{key = "last_masque", slot = 95, minLevel = 1090, band = {1090, 1250}, faction = "choir", zone = "Charneca Escaldada",
			name = {en = "The Last Masque", pt = "O Último Baile"},
			story = {
				en = "The masque on the Scaldmoor began the night the sky split, and nobody has been allowed to leave it. The zealots "
					.. "ring the bells, the dancers dance, and when a mask falls there is nothing behind it to put it back on. The Veiled "
					.. "Choir will not sing for them. Stop the music.",
				pt = "O baile da Charneca Escaldada começou na noite em que o céu se partiu, e ninguém teve permissão de ir embora. Os zelotes "
					.. "tocam os sinos, as dançarinas dançam, e quando uma máscara cai não há nada atrás dela para colocá-la de volta. O Coro "
					.. "Velado não canta para eles. Pare a música."},
			steps = {
				kill(80, {"Masque Dancer", "Bellhelm Zealot"},
					"Stop the music on the Scaldmoor Expanse: 80 guests (Masque Dancer, Bellhelm Zealot)",
					"Pare a música na Charneca Escaldada: 80 convidados (Masque Dancer, Bellhelm Zealot)"),
				{kind = "talk", npc = VELITH, text = {en = "Tell Cantor Velith in Brenmoor Camp about the tale",
					pt = "Conte ao Cantor Velith, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "Silence, then. I will hold one note for them, and let it end. No one let theirs end.",
						pt = "Silêncio, então. Vou segurar uma nota por eles e deixá-la acabar. Ninguém deixou a deles acabar."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.3, gold = 2400000, items = graft(2), rep = 1450},
			outro = {en = "You kept a mask? Put it face down. I will not write why.",
				pt = "Você guardou uma máscara? Deixe-a virada para baixo. Não vou escrever o motivo."}},

		{key = "hanged_names", slot = 103, minLevel = 1345, band = {1345, 1500}, faction = "choir", zone = "Lodo da Forca",
			name = {en = "The Unsaid Names", pt = "Os Nomes Calados"},
			story = {
				en = "The gallows of the Gallowfen stood on dry ground once. The mire rose to meet them. The condemned were buried "
					.. "under their boots with no name on the post, and now the ravagers wear the ropes and the revenants search every "
					.. "traveller for a name that fits. The Choir wants to sing for them. It cannot sing a blank line.",
				pt = "A forca do lodo ficava em terra seca. O pântano subiu até ela. Os condenados foram enterrados debaixo das "
					.. "próprias botas, sem nome no poste, e agora os Ravagers usam as cordas e os Revenants revistam cada viajante "
					.. "atrás de um nome que sirva. O Coro quer cantar por eles. Não dá para cantar uma linha em branco."},
			steps = {
				kill(80, {"Gloamfang Ravager", "Rimeshroud Revenant"},
					"Cut 80 of them loose in the Gallowfen Mire (Gloamfang Ravager, Rimeshroud Revenant)",
					"Solte 80 deles da corda no Lodo da Forca (Gloamfang Ravager, Rimeshroud Revenant)"),
				{kind = "talk", npc = VELITH, text = {en = "Tell Cantor Velith in Brenmoor Camp about the tale",
					pt = "Conte ao Cantor Velith, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "No names? Then we sing the crimes, softly, and forgive them one by one.",
						pt = "Sem nomes? Então cantamos os crimes, baixinho, e perdoamos um por um."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.3, gold = 3000000, items = {{id = FATE, count = 2, name = "Orb of Fate"}}, rep = 1600},
			outro = {en = "Most of the crimes were bread. I left the page long on purpose.",
				pt = "A maioria dos crimes era pão. Deixei a página comprida de propósito."}},

		{key = "shattered_pane", slot = 96, minLevel = 1440, band = {1440, 1600}, faction = "vigil", zone = "Serra dos Calafrios",
			name = {en = "The Shattered Pane", pt = "A Vidraça Partida"},
			story = {
				en = "On Shiverspine Ridge the seraphs are made of glass, and the glass remembers. Look into one and you see the last thing "
					.. "it killed. Serravine was the window of a chapel the Vigil built; it saw the Cinders fall and broke, and every piece "
					.. "went looking for someone to blame. Break the pieces, then the pane.",
				pt = "Na Serra dos Calafrios os serafins são feitos de vidro, e o vidro se lembra. Olhe para dentro de um e você vê a última "
					.. "coisa que ele matou. Serravine era a janela de uma capela que a Vigília construiu; viu as Brasas caírem e se partiu, e "
					.. "cada pedaço saiu à procura de um culpado. Quebre os pedaços e depois a vidraça."},
			steps = {
				kill(80, {"Frostglass Seraph", "Bonepicker"},
					"Break the pieces on Shiverspine Ridge: 80 kills (Frostglass Seraph, Bonepicker)",
					"Quebre os pedaços na Serra dos Calafrios: 80 mortes (Frostglass Seraph, Bonepicker)"),
				kill(1, {"Serravine the Shattered Pane"}, "Defeat Serravine the Shattered Pane on Shiverspine Ridge",
					"Derrote Serravine, a Vidraça Partida, na Serra dos Calafrios"),
				{kind = "talk", npc = YSOLDE, text = {en = "Tell Warden Ysolde in any city about the tale",
					pt = "Conte à Warden Ysolde, em qualquer cidade, sobre a história"},
					reply = {en = "I was married under that window. No. Leave the pieces where they fell.",
						pt = "Eu me casei debaixo daquela janela. Não. Deixe os pedaços onde caíram."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.3, gold = 3400000, items = graft(2), rep = 1650},
			outro = {en = "She told you that? In thirty years she never told me. I will leave the line blank.",
				pt = "Ela contou isso a você? Em trinta anos, nunca me contou. Vou deixar a linha em branco."}},

		{key = "hundredth_anvil", slot = 104, minLevel = 1535, band = {1535, 1700}, faction = "compact", zone = "Ermo da Bigorna",
			name = {en = "The Hundredth Anvil", pt = "A Centésima Bigorna"},
			story = {
				en = "A hundred smiths worked the Anvilmourn Wastes, and ninety-nine anvils still ring at dusk. The hierarchs of ash "
					.. "strike them to keep the reavers marching in step. The hundredth is silent, because its smith carried it off so "
					.. "that they could not. Break the march. Then bring me shards enough to write where he went.",
				pt = "Cem ferreiros trabalhavam no Ermo da Bigorna, e noventa e nove bigornas ainda soam ao anoitecer. Os Hierarchs de "
					.. "cinza batem nelas para os Reavers marcharem no passo. A centésima está muda, porque o ferreiro a levou embora "
					.. "para que não pudessem usá-la. Quebre a marcha. Depois traga fragmentos que bastem para eu escrever aonde ele "
					.. "foi."},
			steps = {
				kill(80, {"Cinderskull Reaver", "Ashveil Hierarch"},
					"Break the march in the Anvilmourn Wastes: 80 kills (Cinderskull Reaver, Ashveil Hierarch)",
					"Quebre a marcha no Ermo da Bigorna: 80 mortes (Cinderskull Reaver, Ashveil Hierarch)"),
				{kind = "talk", npc = BRANNOC, text = {en = "Tell Forgemaster Brannoc in Brenmoor Camp about the tale",
					pt = "Conte ao Forgemaster Brannoc, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "He carried it eleven days on his back. I know, because I was the boy who opened the door.",
						pt = "Ele a carregou onze dias nas costas. Eu sei, porque eu era o menino que abriu a porta."}},
				shards(40)
			},
			rewards = {xpLevels = 0.3, gold = 3700000, items = graft(2), rep = 1750},
			outro = {en = "Brannoc still works on it. He never told anyone why he will not buy a better one.",
				pt = "Brannoc ainda trabalha nela. Ele nunca contou a ninguém por que não compra uma melhor."}},

		{key = "broken_oaths", slot = 97, minLevel = 1700, band = {1700, 1880}, faction = "compact", zone = "Cofres do Pavor",
			name = {en = "The Weight of an Oath", pt = "O Peso de um Juramento"},
			story = {
				en = "The Compact buried its broken contracts in the Dreadcoffer Vaults, and it buried them well: each one was poured into "
					.. "iron and given legs, so it could guard the next. The colossi still say the words they broke. Silence them and bring me "
					.. "rune shards. An oath should end on paper.",
				pt = "O Pacto enterrou seus contratos quebrados nos Cofres do Pavor, e enterrou bem: cada um foi vertido em ferro e ganhou "
					.. "pernas, para guardar o próximo. Os colossos ainda repetem as palavras que quebraram. Silencie-os e traga-me fragmentos "
					.. "rúnicos. Um juramento deve terminar no papel."},
			steps = {
				kill(80, {"Oathbroken Colossus", "Cinderhorn Juggernaut"},
					"Silence 80 of the iron oaths in the Dreadcoffer Vaults (Oathbroken Colossus, Cinderhorn Juggernaut)",
					"Silencie 80 juramentos de ferro nos Cofres do Pavor (Oathbroken Colossus, Cinderhorn Juggernaut)"),
				shards(40)
			},
			rewards = {xpLevels = 0.3, gold = 4200000, items = graft(3), rep = 1850},
			outro = {en = "One of them was a wedding vow. The Compact files everything under debts.",
				pt = "Um deles era um voto de casamento. O Pacto arquiva tudo em dívidas."}},

		{key = "scar_stitcher", slot = 105, minLevel = 1860, band = {1860, 2000}, faction = "circle", zone = "Cicatriz do Mundo",
			name = {en = "Stitches", pt = "Pontos"},
			story = {
				en = "The Worldscar is a wound, and wounds close if you let them. The Circle planted along its lips for sixty years. "
					.. "Every spring the edges came a finger closer, and every spring something pulled them apart again. Elder Bramwyn "
					.. "went to look and saw only eyes. Clear the edge. Leave the closing to us.",
				pt = "A Cicatriz do Mundo é uma ferida, e ferida fecha quando deixam. O Círculo plantou ao longo das bordas durante "
					.. "sessenta anos. A cada primavera elas ficavam um dedo mais perto, e a cada primavera algo as abria de novo. O "
					.. "Elder Bramwyn foi olhar e só viu olhos. Limpe a borda. O resto é conosco."},
			steps = {
				kill(50, {"Hollowgaze Horror"},
					"Close 50 of the eyes in the Worldscar Abyss (Hollowgaze Horror)",
					"Feche 50 dos olhos na Cicatriz do Mundo (Hollowgaze Horror)"),
				kill(40, {"Wraithbone Stalker"},
					"Drive 40 Wraithbone Stalkers off the edge of the Worldscar Abyss",
					"Tire 40 Wraithbone Stalkers da borda da Cicatriz do Mundo"),
				{kind = "talk", npc = BRAMWYN, text = {en = "Tell Elder Bramwyn in Brenmoor Camp about the tale",
					pt = "Conte ao Elder Bramwyn, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "Sixty years, and you did it in an afternoon. No, I am not angry. Hand me the spade.",
						pt = "Sessenta anos, e você resolveu numa tarde. Não, não estou bravo. Me passe a pá."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 4600000, items = {{id = FATE, count = 3, name = "Orb of Fate"}}, rep = 1900},
			outro = {en = "He wrote to me. One finger closer already, he says, and two flowers I have no word for.",
				pt = "Ele me escreveu. Já está um dedo mais perto, diz, e há duas flores para as quais não tenho palavra."}},

		{key = "endless_maw", slot = 98, minLevel = 1920, band = {1920, 2050}, faction = "circle", zone = "Cratera da Meia-Noite",
			name = {en = "The Endless", pt = "O Sem Fim"},
			story = {
				en = "The largest Cinder fell in the Duskmarrow Crater and never cooled. Threnmaw ate it, and it has been growing round "
					.. "that heat since, one ring a year, like a tree. The Circle counted the rings: it will reach the sea in nine winters. "
					.. "Cut the brood that feeds it, then prove it has an end.",
				pt = "A maior das Brasas caiu na Cratera da Meia-Noite e nunca esfriou. Threnmaw a comeu e cresce em volta daquele calor "
					.. "desde então, um anel por ano, como uma árvore. O Círculo contou os anéis: ele chega ao mar em nove invernos. Corte a "
					.. "ninhada que o alimenta e depois prove que ele tem fim."},
			steps = {
				kill(80, {"Mirecoil Wyrm", "Gnarlback"}, "Cut the brood of the Duskmarrow Crater: 80 kills (Mirecoil Wyrm, Gnarlback)",
					"Corte a ninhada da Cratera da Meia-Noite: 80 mortes (Mirecoil Wyrm, Gnarlback)"),
				kill(1, {"Threnmaw the Endless"}, "Defeat Threnmaw the Endless in the Duskmarrow Crater",
					"Derrote Threnmaw, o Sem Fim, na Cratera da Meia-Noite"),
				report("Tell the Archivist where it ends", "Conte à Arquivista onde ele termina")
			},
			rewards = {xpLevels = 0.25, gold = 4800000, items = graft(3), rep = 1950},
			outro = {en = "So it did have an end. Put your hand on the page: it is still warm where you wrote it.",
				pt = "Então ele tinha fim. Ponha a mão na página: ainda está morna onde você escreveu."}},

		{key = "firebirds_due", slot = 106, minLevel = 1960, band = {1960, 2110}, faction = "vigil", zone = "Cratera da Meia-Noite",
			requires = "endless_maw",
			name = {en = "What the Storks Carry", pt = "O que as Cegonhas Trazem"},
			story = {
				en = "With Threnmaw gone, the Duskmarrow Crater should have cooled. It has not. The storks carry coals from it at "
					.. "night, one in each beak, and drop them on roofs. The Vigil has put out four fires this month and found the same "
					.. "bird over each. A nest that size wants feeding. Empty it before the wind turns.",
				pt = "Sem Threnmaw, a Cratera da Meia-Noite devia ter esfriado. Não esfriou. As cegonhas levam brasas de lá à noite, "
					.. "uma em cada bico, e as soltam nos telhados. A Vigília apagou quatro incêndios neste mês e achou a mesma ave em "
					.. "cima de cada um. Um ninho desse tamanho pede comida. Esvazie-o antes que o vento vire."},
			steps = {
				kill(60, {"Pyre Stork"},
					"Bring down 60 Pyre Storks in the Duskmarrow Crater",
					"Derrube 60 Pyre Storks na Cratera da Meia-Noite"),
				kill(30, {"Gnarlback"},
					"Clear 30 Gnarlbacks from under the nests in the Duskmarrow Crater",
					"Tire 30 Gnarlbacks de baixo dos ninhos na Cratera da Meia-Noite"),
				{kind = "talk", npc = YSOLDE, text = {en = "Tell Warden Ysolde in any city about the tale",
					pt = "Conte à Warden Ysolde, em qualquer cidade, sobre a história"},
					reply = {en = "No fire last night. The watch did not know what to do with itself. We played cards.",
						pt = "Nenhum incêndio ontem à noite. A guarda não sabia o que fazer. Jogamos cartas."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 4850000, items = graft(2), rep = 1950},
			outro = {en = "One of the coals fell through my own roof, years ago. I kept it. It makes a fair paperweight now.",
				pt = "Uma das brasas caiu no meu telhado, anos atrás. Guardei. Hoje é um bom peso de papel."}},

		{key = "tyrants_toll", slot = 107, minLevel = 2040, band = {2040, 2180}, faction = "compact", zone = "Atoleiro Sombrio",
			name = {en = "The Tyrant's Toll", pt = "O Pedágio do Tirano"},
			story = {
				en = "There was one dry road through the Gloomsilt Mire, and the Compact paid dearly for it. The pyrewings nest on it "
					.. "now, because it is dry. They let a cart through if it leaves the horses. The Compact has done the sums and would "
					.. "rather pay you. So would the horses.",
				pt = "Havia uma única estrada seca pelo Atoleiro Sombrio, e o Pacto pagou caro por ela. Agora os Pyrewings fazem ninho "
					.. "ali, porque é seco. Eles deixam a carroça passar se ela deixar os cavalos. O Pacto fez as contas e prefere pagar "
					.. "a você. Os cavalos também."},
			steps = {
				kill(70, {"Pyrewing Tyrant"},
					"Take the road back from 70 Pyrewing Tyrants in the Gloomsilt Mire",
					"Retome a estrada de 70 Pyrewing Tyrants no Atoleiro Sombrio"),
				{kind = "talk", npc = BRANNOC, text = {en = "Tell Forgemaster Brannoc in Brenmoor Camp about the tale",
					pt = "Conte ao Forgemaster Brannoc, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "The first cart came in with all four horses. I counted them twice. I am not ashamed.",
						pt = "A primeira carroça chegou com os quatro cavalos. Contei duas vezes. Não tenho vergonha."}},
				shards(45)
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = {{id = FATE, count = 3, name = "Orb of Fate"}}, rep = 2000},
			outro = {en = "They named the road after you. Then they misspelled it. I have the only correct copy.",
				pt = "Deram seu nome à estrada. Depois escreveram errado. A única cópia certa é a minha."}},

		{key = "those_who_weep", slot = 99, minLevel = 2080, band = {2080, 2220}, faction = "choir", zone = "Atoleiro Sombrio",
			name = {en = "Those Who Weep", pt = "As que Choram"},
			story = {
				en = "Past the last maps lies the Gloomsilt Mire, and it is not rain that fills it. The weepers cry for everyone who crossed "
					.. "and did not come back; the shades rise out of the water to hear their own names. The Choir asks you to do what a "
					.. "song cannot: let them stop.",
				pt = "Depois dos últimos mapas fica o Atoleiro Sombrio, e não é chuva o que o enche. As carpideiras choram por todos os que "
					.. "atravessaram e não voltaram; as sombras sobem da água para ouvir o próprio nome. O Coro pede que você faça o que uma "
					.. "canção não consegue: deixe que elas parem."},
			steps = {
				kill(90, {"Sorrowmere Weeper", "Drowned Shade"}, "Let 90 of them rest in the Gloomsilt Mire (Sorrowmere Weeper, Drowned Shade)",
					"Deixe 90 delas descansarem no Atoleiro Sombrio (Sorrowmere Weeper, Drowned Shade)"),
				{kind = "talk", npc = VELITH, text = {en = "Tell Cantor Velith in Brenmoor Camp about the tale",
					pt = "Conte ao Cantor Velith, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "They stopped? Then someone must know the names. Say them to the Archivist. All of them, please.",
						pt = "Elas pararam? Então alguém precisa saber os nomes. Diga-os à Arquivista. Todos, por favor."}},
				report("Say the names to the Archivist", "Diga os nomes à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = graft(3), rep = 2000},
			outro = {en = "That took us until morning. I have filled worse nights with less.",
				pt = "Levamos até de manhã. Já enchi noites piores com menos."}},

		{key = "winter_debt", slot = 108, minLevel = 2125, band = {2125, 2250}, faction = "circle", zone = "Estepe da Ira",
			name = {en = "A Coat for the Steppe", pt = "Um Casaco para a Estepe"},
			story = {
				en = "The herders of the Rimewrath Steppe sheared the maulers every spring and wore the wool all winter. Then a bad "
					.. "year came, and they skinned one instead. The herd remembers. It has not let a person cross since, and the last "
					.. "herders are cold. Thin the herd, no more than I ask. They have to live beside each other after.",
				pt = "Os pastores da Estepe da Ira tosquiavam os Maulers toda primavera e vestiam a lã o inverno inteiro. Veio um ano "
					.. "ruim, e em vez disso esfolaram um. O rebanho se lembra. Desde então não deixa ninguém atravessar, e os últimos "
					.. "pastores passam frio. Reduza o rebanho, só até o que eu peço. Depois eles vão ter de morar lado a lado."},
			steps = {
				kill(60, {"Rimehide Mauler"},
					"Thin the herd by 60 Rimehide Maulers on the Rimewrath Steppe",
					"Reduza o rebanho em 60 Rimehide Maulers na Estepe da Ira"),
				{kind = "talk", npc = BRAMWYN, text = {en = "Tell Elder Bramwyn in Brenmoor Camp about the tale",
					pt = "Conte ao Elder Bramwyn, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "Sixty and not one more? Good. A herd can count, whatever the Compact tells you.",
						pt = "Sessenta e nem um a mais? Ótimo. Rebanho sabe contar, diga o Pacto o que disser."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 4500000, items = {{id = FATE, count = 3, name = "Orb of Fate"}}, rep = 2000},
			outro = {en = "A herder left this on my step. It itches terribly. I have not taken it off.",
				pt = "Um pastor deixou isto na minha porta. Coça horrivelmente. Ainda não tirei."}},

		{key = "charge_without_end", slot = 109, minLevel = 2155, band = {2155, 2290}, faction = "vigil", zone = "Estepe da Ira",
			name = {en = "The Charge", pt = "A Carga"},
			story = {
				en = "A thousand lancers rode out onto the Rimewrath Steppe to hold it until relieved. Nobody was sent. They froze in "
					.. "the saddle, and they are still charging, every dawn, at whatever stands there. The Vigil found the order in a "
					.. "drawer, unsigned. Warden Ysolde has signed it now. It has to be delivered by hand, to each of them.",
				pt = "Mil lanceiros saíram para a Estepe da Ira com ordem de resistir até serem rendidos. Ninguém foi mandado. "
					.. "Congelaram na sela e ainda atacam, toda madrugada, o que estiver na frente. A Vigília achou a ordem de rendição "
					.. "numa gaveta, sem assinatura. A Warden Ysolde já assinou. Ela precisa ser entregue em mãos, a cada um deles."},
			steps = {
				kill(80, {"Rimewrath Lancer"},
					"Relieve 80 Rimewrath Lancers on the Rimewrath Steppe",
					"Renda 80 Rimewrath Lancers na Estepe da Ira"),
				{kind = "talk", npc = YSOLDE, text = {en = "Tell Warden Ysolde in any city about the tale",
					pt = "Conte à Warden Ysolde, em qualquer cidade, sobre a história"},
					reply = {en = "Did they stop? Did they salute? Then I will put it on the wall, late as it is.",
						pt = "Eles pararam? Prestaram continência? Então vou pôr a ordem na parede, mesmo atrasada."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = graft(3), rep = 2000},
			outro = {en = "I looked for who forgot to sign it. It was a clerk. It is always a clerk. I am one.",
				pt = "Procurei quem esqueceu de assinar. Foi um escrivão. É sempre um escrivão. Eu sou um deles."}},

		{key = "ferry_of_sorrow", slot = 110, minLevel = 2225, band = {2225, 2350}, faction = "choir", zone = "Travessia da Mágoa",
			name = {en = "The Ferryman's Song", pt = "A Canção do Barqueiro"},
			story = {
				en = "The ferryman of Sorrowmere Crossing sang so that people on the far bank knew where to wait. He drowned in a fog. "
					.. "The mourners of the bog learned the song from him, a little wrong, and travellers still walk toward it. They "
					.. "walk well past where the water starts. The Choir would like its song back.",
				pt = "O barqueiro da Travessia da Mágoa cantava para quem estava na outra margem saber onde esperar. Ele se afogou num "
					.. "nevoeiro. As Mourners do brejo aprenderam a canção com ele, um pouco errada, e os viajantes ainda caminham na "
					.. "direção dela. Caminham bem além de onde a água começa. O Coro quer a canção de volta."},
			steps = {
				kill(80, {"Bogwake Mourner"},
					"Silence 80 Bogwake Mourners at Sorrowmere Crossing",
					"Cale 80 Bogwake Mourners na Travessia da Mágoa"),
				{kind = "talk", npc = VELITH, text = {en = "Tell Cantor Velith in Brenmoor Camp about the tale",
					pt = "Conte ao Cantor Velith, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "Hum it for me. No, lower. There. That is where they had it wrong: he never sang the last note. He waited for an answer.",
						pt = "Cante de boca fechada para mim. Não, mais grave. Aí. Era aí que elas erravam: ele nunca cantava a última nota. Esperava uma resposta."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = {{id = FATE, count = 3, name = "Orb of Fate"}}, rep = 2000},
			outro = {en = "Velith sings it at the bank now, on foggy nights. Last week somebody answered.",
				pt = "Velith a canta na margem agora, nas noites de nevoeiro. Na semana passada alguém respondeu."}},

		{key = "tarrasque_shell", slot = 111, minLevel = 2254, band = {2254, 2380}, faction = "compact", zone = "Travessia da Mágoa",
			name = {en = "A Bridge of Backs", pt = "Uma Ponte de Costas"},
			story = {
				en = "The Compact bid on a bridge for Sorrowmere Crossing, and the cheapest offer was twelve stones, already in the "
					.. "water, wide as houses. They signed. The stones got up on the third day with half a wagon train on them. The "
					.. "builder is gone, the stones are not, and the Compact would like to lose no more wagons.",
				pt = "O Pacto abriu concorrência para uma ponte na Travessia da Mágoa, e a oferta mais barata eram doze pedras, já "
					.. "dentro da água, largas como casas. Assinaram. No terceiro dia as pedras se levantaram com meia caravana em cima. "
					.. "O construtor sumiu, as pedras não, e o Pacto não quer perder mais carroças."},
			steps = {
				kill(60, {"Tarrasque"},
					"Bring down 60 of the stones at Sorrowmere Crossing (Tarrasque)",
					"Derrube 60 das pedras na Travessia da Mágoa (Tarrasque)"),
				{kind = "talk", npc = BRANNOC, text = {en = "Tell Forgemaster Brannoc in Brenmoor Camp about the tale",
					pt = "Conte ao Forgemaster Brannoc, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "I did say twelve stones for that price was too good. I said it after we signed, but I said it.",
						pt = "Eu disse que doze pedras por aquele preço era bom demais. Disse depois de assinar, mas disse."}},
				shards(50)
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = graft(3), rep = 2000},
			outro = {en = "They are building it in timber now. It is ugly and it stays where it is put.",
				pt = "Agora estão fazendo de madeira. É feia e fica onde a colocam."}},

		{key = "soot_hangman", slot = 100, minLevel = 2300, band = {2300, 2430}, faction = "vigil", zone = "Vilarejo das Cinzas",
			requires = "those_who_weep",
			name = {en = "The Hangmen of Soot", pt = "Os Carrascos de Fuligem"},
			story = {
				en = "Ashfall Hamlet judged itself for the fall of the Cinders. It found everyone guilty. The penitents still climb the "
					.. "scaffold every evening, and the hangmen of soot still do their work, and in the morning they begin again. The Vigil "
					.. "has read the verdict and overturns it. Carry it out.",
				pt = "O Vilarejo das Cinzas julgou a si mesmo pela queda das Brasas. Considerou todos culpados. Os penitentes ainda sobem ao "
					.. "cadafalso toda tarde, os carrascos de fuligem ainda fazem seu trabalho, e de manhã tudo recomeça. A Vigília leu a "
					.. "sentença e a anula. Faça cumprir."},
			steps = {
				kill(90, {"Soot Hangman", "Ashfall Penitent"}, "Overturn the verdict in Ashfall Hamlet: 90 kills (Soot Hangman, Ashfall Penitent)",
					"Anule a sentença no Vilarejo das Cinzas: 90 mortes (Soot Hangman, Ashfall Penitent)"),
				{kind = "talk", npc = YSOLDE, text = {en = "Tell Warden Ysolde in any city about the tale",
					pt = "Conte à Warden Ysolde, em qualquer cidade, sobre a história"},
					reply = {en = "Not guilty. I said it aloud when I signed it. It should be said aloud.",
						pt = "Inocentes. Eu disse em voz alta quando assinei. Isso deve ser dito em voz alta."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = graft(3), rep = 2000},
			outro = {en = "I have struck the verdict out. The old ink shows through. Let it. They should see that someone came.",
				pt = "Risquei a sentença. A tinta velha aparece por baixo. Que apareça. Eles devem ver que alguém veio."}},

		{key = "ember_oxen", slot = 112, minLevel = 2325, band = {2325, 2450}, faction = "compact", zone = "Vilarejo das Cinzas",
			requires = "soot_hangman",
			name = {en = "The Last Harvest", pt = "A Última Colheita"},
			story = {
				en = "Ashfall Hamlet had good oxen. When the Cinders fell, the oxen kept ploughing, because nobody told them to stop, "
					.. "and they turned the embers under with the barley. They have eaten from that field ever since. Now each is as big "
					.. "as a barn and burns inside. The verdict is lifted and people want to go home. The field has to be empty first.",
				pt = "O Vilarejo das Cinzas tinha bons bois. Quando as Brasas caíram, os bois continuaram arando, porque ninguém "
					.. "mandou parar, e enterraram as brasas junto com a cevada. Comem daquele campo desde então. Hoje cada um é do "
					.. "tamanho de um celeiro e queima por dentro. A sentença caiu e as pessoas querem voltar. Antes, o campo precisa "
					.. "estar vazio."},
			steps = {
				kill(70, {"Emberlode Behemoth"},
					"Clear the field of 70 Emberlode Behemoths in Ashfall Hamlet",
					"Tire 70 Emberlode Behemoths do campo no Vilarejo das Cinzas"),
				{kind = "talk", npc = BRANNOC, text = {en = "Tell Forgemaster Brannoc in Brenmoor Camp about the tale",
					pt = "Conte ao Forgemaster Brannoc, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "Tell them I am sending ploughs. And two oxen. Small ones. I looked inside to be sure.",
						pt = "Diga que estou mandando arados. E dois bois. Pequenos. Olhei por dentro para ter certeza."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = {{id = FATE, count = 3, name = "Orb of Fate"}}, rep = 2000},
			outro = {en = "First smoke from a chimney there in a lifetime. I had to ask what I was looking at.",
				pt = "A primeira fumaça de chaminé ali em uma vida inteira. Tive de perguntar o que eu estava vendo."}},

		{key = "vein_penance", slot = 113, minLevel = 2370, band = {2370, 2490}, faction = "circle", zone = "Veios de Brasa",
			requires = "ember_oxen",
			name = {en = "Those Who Dug Down", pt = "Os que Cavaram"},
			story = {
				en = "Not every penitent of Ashfall climbed the scaffold. Some dug. They meant to bury the fire where it could hurt no "
					.. "one, and they reached the Cindervein Hollows, where the fire comes from. They have been carrying it back down by "
					.. "the handful ever since, and wardens from the necropolis stand over them to see it done. Send both home.",
				pt = "Nem todo penitente de Ashfall subiu ao cadafalso. Alguns cavaram. Queriam enterrar o fogo onde ele não ferisse "
					.. "ninguém e chegaram aos Veios de Brasa, de onde o fogo vem. Desde então o levam de volta para baixo, um punhado "
					.. "de cada vez, e Wardens da necrópole vigiam o trabalho. Mande os dois para casa."},
			steps = {
				kill(90, {"Ashfall Penitent", "Gravelight Warden"},
					"End the digging in the Cindervein Hollows: 90 kills (Ashfall Penitent, Gravelight Warden)",
					"Acabe com a escavação nos Veios de Brasa: 90 mortes (Ashfall Penitent, Gravelight Warden)"),
				{kind = "talk", npc = BRAMWYN, text = {en = "Tell Elder Bramwyn in Brenmoor Camp about the tale",
					pt = "Conte ao Elder Bramwyn, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "By the handful. All that way. If they had only planted something, I could have told them it was enough.",
						pt = "Um punhado de cada vez. Aquele caminho todo. Se tivessem plantado alguma coisa, eu diria a eles que bastava."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = graft(3), rep = 2000},
			outro = {en = "You have ash under your nails. Leave it a while. It is the only gravestone they get.",
				pt = "Você tem cinza debaixo das unhas. Deixe um pouco. É a única lápide que eles vão ter."}},

		{key = "gravelight", slot = 101, minLevel = 2400, band = {2400, 2500}, faction = "vigil", zone = "Necrópole da Lanterna",
			requires = "soot_hangman",
			name = {en = "The Other End of the Road", pt = "A Outra Ponta da Estrada"},
			story = {
				en = "You remember the Lantern Road. It has another end. In the Gravelight Necropolis one lantern never went out, and its "
					.. "wardens have let no soul pass since, for fear of losing it. The matriarchs of the ossuary feed the flame with those "
					.. "who wait. Open the gate. Let the dead finish the walk.",
				pt = "Você se lembra da Estrada das Lanternas. Ela tem outra ponta. Na Necrópole da Lanterna, uma única lanterna nunca se "
					.. "apagou, e seus guardiões não deixam nenhuma alma passar desde então, por medo de perdê-la. As matriarcas do ossuário "
					.. "alimentam a chama com quem espera. Abra o portão. Deixe os mortos terminarem a caminhada."},
			steps = {
				kill(90, {"Gravelight Warden", "Ossuary Matriarch"},
					"Open the gate of the Gravelight Necropolis: 90 keepers (Gravelight Warden, Ossuary Matriarch)",
					"Abra o portão da Necrópole da Lanterna: 90 guardiões (Gravelight Warden, Ossuary Matriarch)"),
				shards(50)
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = graft(3), rep = 2000},
			outro = {en = "They are walking again, and this time toward something. I marked the last grave. The road is whole.",
				pt = "Eles caminham de novo, e desta vez rumo a algo. Marquei o último túmulo. A estrada está inteira."}},

		{key = "mothers_of_bone", slot = 114, minLevel = 2425, band = {2425, 2500}, faction = "choir", zone = "Necrópole da Lanterna",
			requires = "gravelight",
			name = {en = "Lullaby", pt = "Cantiga de Ninar"},
			story = {
				en = "The gate is open and the dead walk on, except the smallest. The matriarchs of the Gravelight Necropolis kept "
					.. "those back. They have rocked them for so long that they no longer know the children are asleep and the cradles "
					.. "are ribs. The Choir has a song for putting someone down gently. It was never written for the mothers. It will "
					.. "have to do.",
				pt = "O portão está aberto e os mortos seguem, menos os menores. As matriarcas da Necrópole da Lanterna ficaram com "
					.. "eles. Embalam há tanto tempo que já não sabem que as crianças dormem e que os berços são costelas. O Coro tem "
					.. "uma canção para pôr alguém no berço com cuidado. Não foi escrita para as mães. Vai ter de servir."},
			steps = {
				kill(70, {"Ossuary Matriarch"},
					"Lay 70 Ossuary Matriarchs to rest in the Gravelight Necropolis",
					"Ponha 70 Ossuary Matriarchs para descansar na Necrópole da Lanterna"),
				{kind = "talk", npc = VELITH, text = {en = "Tell Cantor Velith in Brenmoor Camp about the tale",
					pt = "Conte ao Cantor Velith, no Acampamento de Brenmoor, sobre a história"},
					reply = {en = "Do not tell me how it went. Tell me it was quiet afterwards.",
						pt = "Não me conte como foi. Me diga que depois ficou quieto."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = {{id = FATE, count = 4, name = "Orb of Fate"}}, rep = 2000},
			outro = {en = "It was. I listened from the road myself. Then small feet, a great many, running.",
				pt = "Ficou. Eu mesma escutei da estrada. Depois, pés pequenos, muitos, correndo."}},

		{key = "last_horizon", slot = 102, minLevel = 2460, band = {2460, 2500}, faction = "choir", zone = "Goela Umbral",
			requires = "gravelight",
			name = {en = "The Last Horizon", pt = "O Último Horizonte"},
			story = {
				en = "Every map I own ends in the same place: a line, and nothing drawn past it. Noctivar is that line. It has eaten each "
					.. "road that reached it, and the devourers of the Umbral Maw carry it what is left. I am out of paper, and I am not "
					.. "sorry. Go and see what is on the other side.",
				pt = "Todos os meus mapas terminam no mesmo lugar: uma linha, e nada desenhado depois dela. Noctivar é essa linha. Ele comeu "
					.. "cada estrada que o alcançou, e os devoradores da Goela Umbral levam a ele o que sobra. Meu papel acabou, e não lamento. "
					.. "Vá ver o que há do outro lado."},
			steps = {
				kill(90, {"Umbral Devourer"}, "End 90 Umbral Devourers in the Umbral Maw", "Acabe com 90 Umbral Devourers na Goela Umbral"),
				kill(1, {"Noctivar the Last Horizon"}, "Defeat Noctivar the Last Horizon in the Umbral Maw",
					"Derrote Noctivar, o Último Horizonte, na Goela Umbral"),
				report("Tell the Archivist what you saw", "Conte à Arquivista o que você viu")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = graft(4), rep = 2000},
			outro = {en = "More road. Of course. Hand me the pen, and this time you draw it.",
				pt = "Mais estrada. É claro. Me passe a pena, e desta vez quem desenha é você."}},

		{key = "page_beyond", slot = 115, minLevel = 2480, band = {2480, 2500}, faction = "vigil", zone = "Goela Umbral",
			requires = "last_horizon",
			name = {en = "The Page After", pt = "A Página Seguinte"},
			story = {
				en = "You drew the road past the line, and I followed it with my finger until the paper ended. The Umbral Maw is still "
					.. "a mouth. Without Noctivar it will starve, or it will learn to hunt. The Vigil wants a lantern standing on the "
					.. "far side, so that whoever walks there next knows someone did. Clear the ground for one.",
				pt = "Você desenhou a estrada para além da linha, e eu a segui com o dedo até o papel acabar. A Goela Umbral ainda é "
					.. "uma boca. Sem Noctivar, ela vai morrer de fome ou aprender a caçar. A Vigília quer uma lanterna acesa do outro "
					.. "lado, para que o próximo a andar ali saiba que alguém passou. Abra espaço para ela."},
			steps = {
				kill(70, {"Umbral Devourer"},
					"Clear the ground of 70 Umbral Devourers in the Umbral Maw",
					"Limpe o terreno de 70 Umbral Devourers na Goela Umbral"),
				kill(30, {"Ossuary Matriarch"},
					"Send 30 Ossuary Matriarchs away from the lantern in the Umbral Maw",
					"Afaste 30 Ossuary Matriarchs da lanterna na Goela Umbral"),
				{kind = "talk", npc = YSOLDE, text = {en = "Tell Warden Ysolde in any city about the tale",
					pt = "Conte à Warden Ysolde, em qualquer cidade, sobre a história"},
					reply = {en = "It is lit. You can see it from here if you stand where the first one stood.",
						pt = "Está acesa. Dá para ver daqui, se você ficar onde ficava a primeira."}},
				report("Return to the Archivist", "Volte à Arquivista")
			},
			rewards = {xpLevels = 0.25, gold = 5000000, items = graft(4), rep = 2000},
			outro = {en = "That makes two lanterns, one at each end, and a road between. I have started a new book. You are on the first page.",
				pt = "São duas lanternas, uma em cada ponta, e uma estrada no meio. Comecei um livro novo. Você está na primeira página."}}
	}
}
