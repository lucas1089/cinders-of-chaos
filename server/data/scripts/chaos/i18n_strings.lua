-- Server texts in other languages than English (i18n_core.lua, server/README.md "Server texts in pt-BR (Chaos.t)").
-- A key is the English text, a string.format pattern; its translation keeps the % conversions in the same order.
-- {spell} in a boss warning is the spell's name. UTF-8: the client turns it into cp1252 (client base patch 0028).
-- Game terms follow the wiki's pt-BR guides: proper names of classes, spells, items, orbs and the menus stay in
-- English. Boss names have a pt-BR name each (O1045, data/monster/boss_names_pt.csv): a key names a boss through an
-- argument (%s), and ChaosI18n.text swaps it for the pt-BR name; never write a boss name into a key or its translation.
-- tests/i18n_test.lua checks that every key used by the converted sites has a pt-BR entry.

return {
	["pt-BR"] = {
		-- Caravans (O1353: caravan_config.lua messages, the Material Broker, every fast way)
		["No caravan leaves from here now."] = "Nenhuma caravana sai daqui agora.",
		["Cargo for the road today, on foot only. Say its number to take one."] =
			"As cargas de hoje, só a pé. Diga o número para pegar uma.",
		["{%d}: a %s cargo to %s, %s gold, from level %d."] = "{%d}: uma carga %s para %s, %s de ouro, a partir do nível %d.",
		["small"] = "pequena",
		["medium"] = "média",
		["large"] = "grande",
		["I have no cargo with that number today."] = "Não tenho carga com esse número hoje.",
		["That road asks for level %d."] = "Essa estrada pede nível %d.",
		["The road to %s is still closed to you: %s stands in the way."] =
			"A estrada para %s ainda está fechada para você: %s está no caminho.",
		["You already carry a %s cargo to %s. Bring it there, or say {drop} to give it up."] =
			"Você já leva uma carga %s para %s. Leve até lá, ou diga {largar} para desistir dela.",
		["You made your %d deliveries of today. Come back tomorrow."] = "Você já fez as suas %d entregas de hoje. Volte amanhã.",
		["You took %d cargos today. Come back tomorrow."] = "Você já pegou %d cargas hoje. Volte amanhã.",
		["The cargo is yours: a %s one to %s, %s gold. Walk: waypoints, portals and every other fast way refuse you. If you die or stay away for more than %d minutes, it is lost."] =
			"A carga é sua: %s, para %s, %s de ouro. Vá a pé: pontos de passagem, portais e todo outro caminho rápido recusam você. Se você morrer ou ficar fora por mais de %d minutos, ela se perde.",
		["Well carried! %s gold is in your bank account."] = "Boa viagem! %s de ouro estão no seu banco.",
		["Nobody walks that road so fast. I send this cargo back, without pay."] =
			"Ninguém anda essa estrada tão rápido. Vou devolver esta carga, sem pagamento.",
		["You carry no cargo."] = "Você não leva nenhuma carga.",
		["You carry a %s cargo to %s. The quest guide shows the way when it is on."] =
			"Você leva uma carga %s para %s. O guia de quest mostra o caminho quando está ligado.",
		["You gave the cargo up."] = "Você desistiu da carga.",
		["The caravan cargo was lost with your death."] = "A carga da caravana se perdeu com a sua morte.",
		["You were away for too long: the caravan cargo is lost."] = "Você ficou fora por tempo demais: a carga da caravana se perdeu.",
		["You did not walk here, so the cargo went back to its caravan."] = "Você não veio a pé, então a carga voltou para a caravana.",
		["The caravans rest: your cargo went back."] = "As caravanas estão paradas: a sua carga foi devolvida.",
		["You carry a caravan cargo: it goes on foot only. Do this again in a few seconds to leave the cargo behind."] =
			"Você leva uma carga de caravana: ela só vai a pé. Faça isso de novo em alguns segundos para deixar a carga para trás.",
		["You carry a caravan cargo: it goes on foot only."] = "Você leva uma carga de caravana: ela só vai a pé.",
		["Ambush! They are after your cargo."] = "Emboscada! Eles querem a sua carga.",
		["Caravan: %s"] = "Caravana: %s",
		["carries a caravan cargo"] = "leva uma carga de caravana",
		["carry a caravan cargo"] = "leva uma carga de caravana",
		["they carry a caravan cargo"] = "leva uma carga de caravana",
		["%s carries a caravan cargo."] = "%s leva uma carga de caravana.",
		-- Marriage (O935: marriage.lua look and login lines, data/lib/chaos_marriage.lua hooks of the priest Melys)
		["Your spouse is %s."] = "Seu cônjuge é %s.",
		["He is married to %s."] = "Ele é casado com %s.",
		["She is married to %s."] = "Ela é casada com %s.",
		["Your spouse %s is online."] = "Seu cônjuge %s está online.",
		["Your spouse %s has just logged in."] = "Seu cônjuge %s acabou de entrar no jogo.",
		["You cannot marry a character of your own account."] = "Você não pode se casar com um personagem da sua própria conta.",
		["A divorce costs %d gold."] = "Um divórcio custa %d de ouro.",
		["You need %d gold for the divorce."] = "Você precisa de %d de ouro para o divórcio.",
		-- Ember Carnival (O923: carnaval.lua, carnaval_config.lua messages, the NPCs King Momo and Ember Reveler)
		["The Ember Carnival has begun! Masked revelers roam the hunts, and a parade leaves every temple at 20:00."] =
			"O Carnaval das Brasas começou! Foliões mascarados andam pelas hunts, e um desfile sai de cada templo às 20:00.",
		["The Ember Carnival is over. The masks come off until next year."] =
			"O Carnaval das Brasas acabou. As máscaras caem até o ano que vem.",
		["The Ember Carnival is not open now."] =
			"O Carnaval das Brasas não está aberto agora.",
		["The Ember Carnival is the players' event: the testers stay out of it."] =
			"O Carnaval das Brasas é o evento dos jogadores: os testers ficam de fora.",
		["The carnival parade leaves the temple in %d minutes! Follow it to the end for a gift."] =
			"O desfile de carnaval sai do templo em %d minutos! Siga até o fim para ganhar um presente.",
		["The carnival parade leaves the temple! Follow it to the end for a gift."] =
			"O desfile de carnaval saiu do templo! Siga até o fim para ganhar um presente.",
		["The parade is over. See you tomorrow at 20:00!"] =
			"O desfile acabou. Até amanhã às 20:00!",
		["You followed the parade to the end: %d confete and %d gold in the bank."] =
			"Você seguiu o desfile até o fim: %d confete e %d de ouro no banco.",
		["You took today's parade gift already."] =
			"Você já pegou o presente do desfile de hoje.",
		["You did not follow the parade long enough for a gift."] =
			"Você não seguiu o desfile tempo bastante para ganhar o presente.",
		["The reveler bursts in confetti: %d confete (%d held)."] =
			"O folião explode em confete: %d confete (%d no total).",
		["The carnival is over: your %d confete turned into %d gold in the bank."] =
			"O carnaval acabou: seus %d confete viraram %d de ouro no banco.",
		["You need %d confete; you hold %d."] =
			"Você precisa de %d confete; você tem %d.",
		["You trade %d confete for %s."] =
			"Você troca %d confete por %s.",
		["Come closer to King Momo to trade."] =
			"Chegue mais perto do Rei Momo para trocar.",
		["That did not work. Your confete is kept."] =
			"Não deu certo. Seu confete foi mantido.",
		["You have no fireworks. King Momo sells them for confete."] =
			"Você não tem fogos. O Rei Momo vende fogos por confete.",
		["Let the last rocket fade first."] =
			"Espere o último rojão apagar.",
		["Crow Skull Mask (head piece)"] =
			"Crow Skull Mask (peça de cabeça)",
		["Feather Crest (head piece)"] =
			"Feather Crest (peça de cabeça)",
		["Flower Crown (head piece)"] =
			"Flower Crown (peça de cabeça)",
		["Petal Cape"] =
			"Petal Cape (capa de pétalas)",
		["10 fireworks"] =
			"10 fogos de artifício",
		["Ember Carnival"] =
			"Carnaval das Brasas",
		["Masked revelers in the hunts, a parade at every temple at 20:00, King Momo trades confete."] =
			"Foliões mascarados nas hunts, um desfile em cada templo às 20:00, o Rei Momo troca confete.",
		["Confete, confete! Follow the parade!"] =
			"Confete, confete! Siga o desfile!",
		["Hail, |PLAYERNAME|! Bring me {confete} and I {trade} you masks, fireworks and orbs."] =
			"Salve, |PLAYERNAME|! Traga {confete} e eu {troco} máscaras, fogos e orbs.",
		["Confete, |PLAYERNAME|! Follow the {parade} to the end for a gift."] =
			"Confete, |PLAYERNAME|! Siga o {desfile} até o fim para ganhar um presente.",
		["Walk with us round the temple, close to the front, and stay to the last step: the gift waits at the end."] =
			"Ande com a gente em volta do templo, perto da frente, e fique até o último passo: o presente espera no fim.",
		["Look at my wares, reveler. Bring confete!"] =
			"Veja a minha mercadoria, folião. Traga confete!",
		-- Ember Easter (O924: easter_event.lua, easter_event_config.lua messages, shop names and calendar;
		-- data/npc/Ovidia the Egg Keeper.xml, data/npc/scripts/easter_keeper.lua)
		["Ember Easter has begun! Ember eggs in the hunts, hidden eggs beside the temples and Ovidia the Egg Keeper in Cinderhold."] =
			"A Páscoa das Brasas começou! Ovos de brasa nas hunts, ovos escondidos perto dos templos e Ovídia, a Guardiã dos Ovos, em Cinderhold.",
		["Ember Easter is over. See you next year!"] =
			"A Páscoa das Brasas acabou. Até o ano que vem!",
		["Ember Easter is not open now."] =
			"A Páscoa das Brasas não está aberta agora.",
		["Ember Easter is the players' event: the testers stay out of it."] =
			"A Páscoa das Brasas é o evento dos jogadores: os testers ficam de fora.",
		["An ember egg rolls out of the ashes!"] =
			"Um ovo de brasa rola para fora das cinzas!",
		["You found a hidden egg: %d ember eggs and %d gold in the bank."] =
			"Você achou um ovo escondido: %d ovos de brasa e %d de ouro no banco.",
		["Inside the egg: %d %s."] =
			"Dentro do ovo: %d %s.",
		["Someone found this egg first. More hide tomorrow."] =
			"Alguém achou este ovo primeiro. Amanhã tem mais escondidos.",
		["You found %d hidden eggs today. Leave the rest to the others."] =
			"Você achou %d ovos escondidos hoje. Deixe o resto para os outros.",
		["Come back at level %d."] =
			"Volte no nível %d.",
		["This egg went cold. Fresh eggs hide every day."] =
			"Este ovo esfriou. Ovos novos se escondem todo dia.",
		["The Ancestral Egg stirs! It hatches in %d minutes at %s (levels %d-%d)."] =
			"O Ovo Ancestral se mexe! Ele choca em %d minutos em %s (níveis %d-%d).",
		["The Ancestral Egg has hatched at %s (levels %d-%d)!"] =
			"O Ovo Ancestral chocou em %s (níveis %d-%d)!",
		["The Ancestral Egg crumbles back into ash."] =
			"O Ovo Ancestral se desfaz de volta em cinzas.",
		["The Ancestral Egg is broken! Its embers scatter."] =
			"O Ovo Ancestral foi quebrado! Suas brasas se espalham.",
		["First Ancestral Egg of the day: %d ember eggs."] =
			"Primeiro Ovo Ancestral do dia: %d ovos de brasa.",
		["You need %d ember eggs; you hold %d."] =
			"Você precisa de %d ovos de brasa; você tem %d.",
		["You trade %d ember eggs for %s."] =
			"Você troca %d ovos de brasa por %s.",
		["The Ember Basket holds: %s."] =
			"A Cesta de Brasas traz: %s.",
		["%d ember eggs"] =
			"%d ovos de brasa",
		["Trade with Ovidia the Egg Keeper beside Cinderhold's temple."] =
			"Troque com Ovídia, a Guardiã dos Ovos, perto do templo de Cinderhold.",
		["That did not work. Your eggs are kept."] =
			"Não deu certo. Seus ovos foram mantidos.",
		["Ember Easter is over: your %d ember eggs turned into %d gold in the bank."] =
			"A Páscoa das Brasas acabou: seus %d ovos de brasa viraram %d de ouro no banco.",
		["Swift Ears (head piece)"] =
			"Swift Ears (peça de cabeça)",
		["Dove Wing Capelet"] =
			"Dove Wing Capelet",
		["Petal Trail (footprints)"] =
			"Petal Trail (pegadas)",
		["Ember Basket"] =
			"Cesta de Brasas",
		["Ember Easter"] =
			"Páscoa das Brasas",
		["Ember eggs in the hunts, an egg hunt beside the temples, the Ancestral Egg at 18:00."] =
			"Ovos de brasa nas hunts, caça aos ovos perto dos templos, o Ovo Ancestral às 18:00.",
		["Happy Easter, |PLAYERNAME|! Bring me ember {eggs} and pick a gift."] =
			"Feliz Páscoa, |PLAYERNAME|! Traga {ovos} de brasa e escolha um presente.",
		["May the old fire keep you warm, |PLAYERNAME|."] =
			"Que o fogo antigo te aqueça, |PLAYERNAME|.",
		["Mind the eggs on the road!"] =
			"Cuidado com os ovos no caminho!",
		["Eggs from the hunts, eggs from the temples, all welcome. Look what the old fire gives back."] =
			"Ovos das hunts, ovos dos templos, todos são bem-vindos. Veja o que o fogo antigo devolve.",
		-- Tree jewels (O949: tree_jewels.lua, tree_jewels_config.lua messages, kinds and grades)
		["You found a %s."] = "Você encontrou uma %s.",
		["No room for the jewel: free a slot in your backpack."] = "Não há espaço para a joia: libere um espaço na mochila.",
		["Tree jewels are not open yet."] = "As joias da árvore ainda não estão abertas.",
		["That node is not a jewel socket."] = "Esse nó não é um encaixe de joia.",
		["Allocate the socket in your active preset first."] = "Aloque o encaixe no seu preset ativo antes.",
		["That socket already holds a jewel: take it out first."] = "Esse encaixe já tem uma joia: retire-a antes.",
		["That socket is empty."] = "Esse encaixe está vazio.",
		["%s set in the socket."] = "%s colocada no encaixe.",
		["%s taken out of the socket."] = "%s retirada do encaixe.",
		["Only %d jewels count at once: this one rests until a socket frees."] =
			"Só %d joias contam ao mesmo tempo: esta descansa até um encaixe liberar.",
		["Chipped"] = "Lascada",
		["Flawless"] = "Impecável",
		["Blood Jewel"] = "Joia de Sangue",
		["Wrath Jewel"] = "Joia da Ira",
		["Sage Jewel"] = "Joia do Sábio",
		["Swift Jewel"] = "Joia Ágil",
		["Ward Jewel"] = "Joia da Guarda",
		["Wellspring Jewel"] = "Joia da Nascente",
		-- Boss trophies (O932: trophies.lua, trophies_core.lua K.text, trophies_config.lua messages and grades)
		["Trophies are closed."] = "Os troféus estão fechados.",
		["You won a trophy: %s."] = "Você ganhou um troféu: %s.",
		["You need %d plain copies of %s."] = "Você precisa de %d cópias simples de %s.",
		["Not enough plain copies of %s (need %d). Worn, locked, upgraded and unique ones are not used."] =
			"Faltam cópias simples de %s (precisa de %d). As equipadas, travadas, melhoradas e únicas não são usadas.",
		["%s is already Gold."] = "%s já é de Ouro.",
		["You fused three trophies into %s (%d gold)."] = "Você fundiu três troféus em %s (%d de ouro).",
		["Unlock this trophy in your hideout first."] = "Desbloqueie este troféu no seu esconderijo antes.",
		["Your hideout already shows a %s trophy of %s."] = "Seu esconderijo já mostra um troféu de %s de %s.",
		["Your hideout's trophy of %s is now %s."] = "O troféu de %s do seu esconderijo agora é de %s.",
		["No room in your backpack for the trophy."] = "Não há espaço na mochila para o troféu.",
		["Bronze"] = "Bronze",
		["Silver"] = "Prata",
		["Gold"] = "Ouro",
		["A bronze trophy of %s: %s, slain once."] = "Um troféu de bronze de %s: %s, derrotado uma vez.",
		["A bronze trophy of %s: %s, slain %d times."] = "Um troféu de bronze de %s: %s, derrotado %d vezes.",
		["A silver trophy of %s: %s, slain once."] = "Um troféu de prata de %s: %s, derrotado uma vez.",
		["A silver trophy of %s: %s, slain %d times."] = "Um troféu de prata de %s: %s, derrotado %d vezes.",
		["A gold trophy of %s: %s, slain once."] = "Um troféu de ouro de %s: %s, derrotado uma vez.",
		["A gold trophy of %s: %s, slain %d times."] = "Um troféu de ouro de %s: %s, derrotado %d vezes.",
		-- Rarity Forge (O931: rarityforge.lua, rarityforge_core.lua reasons, rarityforge_config.lua messages)
		["The Rarity Forge is closed."] = "A Forja de Raridade está fechada.",
		["The Rarity Forge opens at level %d."] = "A Forja de Raridade abre no nível %d.",
		["Nothing to forge in that slot."] = "Nada para forjar nesse espaço.",
		["Not enough gold (%d needed)."] = "Ouro insuficiente (precisa de %d).",
		["Not enough %s essences (%d needed)."] = "Essências %s insuficientes (precisa de %d).",
		["%s is now %s (%d gold, %d %s essences)."] = "%s agora é %s (%d de ouro, %d essências %s).",
		["Divine! %s is now %s (%d gold, %d %s essences)."] = "Divina! %s agora é %s (%d de ouro, %d essências %s).",
		["The Divine step failed: %s stays %s. Next chance %d%%, certain in %d tries."] =
			"O passo Divino falhou: %s continua %s. Próxima chance %d%%, garantido em %d tentativas.",
		["Only gear with a rarity can be forged."] = "Só equipamento com raridade pode ser forjado.",
		["Uniques keep their stats: they cannot be forged."] = "Únicos mantêm seus atributos: não podem ser forjados.",
		["A ruined item cannot be forged."] = "Um item arruinado não pode ser forjado.",
		["A corrupted item cannot be forged."] = "Um item corrompido não pode ser forjado.",
		["This item is already Divine."] = "Este item já é Divino.",
		-- Soul Album (O930: soulalbum.lua, soulalbum_config.lua messages)
		["Soul Album: the soul of %s joins your album."] = "Álbum de Almas: a alma de %s entra no seu álbum.",
		["Soul Album: another soul of %s (%d held)."] = "Álbum de Almas: mais uma alma de %s (%d guardadas).",
		["Soul Album: the page %s is complete. +%d%% damage against %s."] =
			"Álbum de Almas: a página %s está completa. +%d%% de dano contra %s.",
		["Soul Album: you earned the title %s."] = "Álbum de Almas: você ganhou o título %s.",
		["Soul Album: the soul of %s for %d Soul Dust."] = "Álbum de Almas: a alma de %s por %d Pó de Alma.",
		["Soul Album: %d Soul Dust from duplicates."] = "Álbum de Almas: %d Pó de Alma das repetidas.",
		["The Soul Album is closed."] = "O Álbum de Almas está fechado.",
		["That monster has no album page."] = "Esse monstro não tem página no álbum.",
		["Study this monster in the Bestiary first (stage Studied)."] = "Estude este monstro no Bestiário antes (estágio Studied).",
		["You already hold this soul."] = "Você já tem esta alma.",
		["Not enough Soul Dust."] = "Pó de Alma insuficiente.",
		["There are no duplicates to recycle."] = "Não há repetidas para reciclar.",
		["One moment."] = "Um momento.",
		-- Ashen Rite (O922: ashrite.lua, ashrite_config.lua messages)
		["Ash glyphs burn into the ground round a cold brazier: an Ashen Rite. Use the brazier to begin."] =
			"Glifos de cinza queimam no chão em volta de um braseiro frio: um Rito das Cinzas. Use o braseiro para começar.",
		["This rite answers only to the one who woke it and their party."] =
			"Este rito só atende a quem o despertou e ao seu grupo.",
		["The Ashen Rite begins: Ring %d. Slay %d monsters in %d seconds."] =
			"O Rito das Cinzas começa: Anel %d. Abata %d monstros em %d segundos.",
		["Ring %d of the Ashen Rite: slay %d monsters in %d seconds."] =
			"Anel %d do Rito das Cinzas: abata %d monstros em %d segundos.",
		["Ring %d cleared: the rite bursts its spoils."] =
			"Anel %d vencido: o rito explode o seu espólio.",
		["The guardian's seal breaks: the Ashborn rises!"] =
			"O selo do guardião se rompe: o Nascido das Cinzas se ergue!",
		["The Ashen Rite is sealed. Vesk the Ash Tinker comes to the circle."] =
			"O Rito das Cinzas está selado. Vesk, o Funileiro das Cinzas, chega ao círculo.",
		["You seal the rite and take its spoils."] =
			"Você sela o rito e leva o espólio.",
		["The Ashen Rite collapses: the spoils of the ring under way are lost."] =
			"O Rito das Cinzas desaba: o espólio do anel em curso se perde.",
		["The ash glyphs fade."] =
			"Os glifos de cinza se apagam.",
		["Vesk the Ash Tinker packs up and leaves."] =
			"Vesk, o Funileiro das Cinzas, junta as coisas e vai embora.",
		["You do not have enough gold."] =
			"Você não tem ouro suficiente.",
		["You buy %s from Vesk."] =
			"Você compra %s de Vesk.",
		["The rite pays: %d rings, %d bursts of spoils, %d essences, %d orbs."] =
			"O rito paga: %d anéis, %d explosões de espólio, %d essências, %d orbs.",
		-- Vesk the Ash Tinker (O922: data/npc/Vesk the Ash Tinker.xml, data/npc/scripts/ashrite_pedlar.lua)
		["Ash and coin, |PLAYERNAME|. Look at my {wares} before the embers cool."] =
			"Cinza e moeda, |PLAYERNAME|. Veja a minha {mercadoria} antes que as brasas esfriem.",
		["The road takes me, |PLAYERNAME|."] =
			"A estrada me leva, |PLAYERNAME|.",
		["Ash settles. So do bargains."] =
			"A cinza assenta. As barganhas também.",
		["Quick now. The embers will not wait, and neither will I."] =
			"Rápido. As brasas não esperam, e eu também não.",
		-- Wandering Paths / Sendas Errantes (O964: wandering_paths.lua; the Pathwarden, data/npc/Pathwarden.xml,
		-- data/npc/scripts/wandering_paths_guide.lua)
		["No hunt of your level is open to the paths yet."] =
			"Ainda não há caçada do seu nível aberta às sendas.",
		-- "You need %s gold." is in the crafting block below
		["No more of that for this path."] =
			"Não há mais disso para esta senda.",
		["That is already part of the path."] =
			"Isso já faz parte da senda.",
		["A guarded coffer rises from the path."] =
			"Um cofre guardado surge na senda.",
		["The path closes. Well walked."] =
			"A senda se fecha. Bem andada.",
		["The path opens: %s for %d minutes."] =
			"A senda se abre: %s por %d minutos.",
		["The path ends with your fall."] =
			"A senda termina com a sua queda.",
		-- O978: the leave warning outside the hunt's area (wandering_paths.lua leaveWarn)
		["You are leaving the path: %d s to return"] =
			"Você está saindo da senda: %d s para voltar",
		["You left the path. Its modifiers fade."] =
			"Você deixou a senda. Os modificadores se apagam.",
		["Only a hunter of level %d or more may walk the paths."] =
			"Só um caçador de nível %d ou mais pode andar pelas sendas.",
		["Only the party leader may choose the path."] =
			"Só o líder do grupo pode escolher a senda.",
		["Speak to the Pathwarden first."] =
			"Fale com o Guia das Sendas primeiro.",
		["The paths are closed for now."] =
			"As sendas estão fechadas por enquanto.",
		["You are already walking a path."] =
			"Você já está andando por uma senda.",
		["Hello, |PLAYERNAME|. For gold I make a hunt of your level harder and richer for a while. Say {path} to see today's hunts."] =
			"Olá, |PLAYERNAME|. Por ouro eu deixo uma caçada do seu nível mais difícil e mais rica por um tempo. Diga {senda} para ver as caçadas de hoje.",
		["Walk it well, |PLAYERNAME|."] =
			"Ande bem, |PLAYERNAME|.",
		["The paths will wait. Not for long."] =
			"As sendas esperam. Não por muito tempo.",
		["Come back at level %d. The paths would eat you alive."] =
			"Volte no nível %d. As sendas te devorariam vivo.",
		["The paths are closed for now. Come back another day."] =
			"As sendas estão fechadas por enquanto. Volte outro dia.",
		["Here is where the hunts lead today. Pay, and I make the road harder and richer."] =
			"É para cá que as caçadas levam hoje. Pague, e eu deixo a estrada mais dura e mais rica.",
		-- Altar of Embers (O874: altar.lua, altar_config.lua messages)
		["An Altar of Embers flares up beside you. Step on it to make a deal."] =
			"Um Altar das Brasas se acende ao seu lado. Pise nele para fazer um pacto.",
		["The altar stays cold: it needs monsters near it."] =
			"O altar continua frio: ele precisa de monstros por perto.",
		["The embers take your deal: %d monsters burn brighter."] =
			"As brasas aceitam o seu pacto: %d monstros ardem mais forte.",
		["The Altar of Embers pays %d gold."] =
			"O Altar das Brasas paga %d de ouro.",
		["The Altar of Embers gives you a Rare item."] =
			"O Altar das Brasas lhe dá um item Raro.",
		["The Altar of Embers kindles your luck: an orb roll on your kills for %d minutes."] =
			"O Altar das Brasas acende a sua sorte: uma chance de orb nos seus abates por %d minutos.",
		["The embers leave an orb: %s."] =
			"As brasas deixam um orb: %s.",
		["The embers of your altar went out."] =
			"As brasas do seu altar se apagaram.",
		["The altar's pack is gone: the deal pays nothing."] =
			"O bando do altar sumiu: o pacto não paga nada.",
		-- Ember Pacts (O921: bargain_config.lua messages)
		["An ember pact is offered: choose one, or let it pass."] =
			"Um pacto de brasa é oferecido: escolha um ou deixe passar.",
		["%s took an ember pact. Every monster of the rift grows stronger."] =
			"%s aceitou um pacto de brasa. Todos os monstros da Rift ficam mais fortes.",
		["An ember pact is fulfilled: its reward is yours."] =
			"Um pacto de brasa foi cumprido: a recompensa é sua.",
		["An ember pact is fulfilled: its reward waits in the rift chest."] =
			"Um pacto de brasa foi cumprido: a recompensa espera no baú da Rift.",
		["The rift collapsed: %d unpaid pact(s) lost."] =
			"A Rift desabou: %d pacto(s) não pago(s) perdido(s).",
		["No more pacts can be taken in this rift."] =
			"Não cabem mais pactos nesta Rift.",
		["That pact is no longer offered."] =
			"Esse pacto não está mais em oferta.",
		-- Spell path milestones (O752: spell_milestones.lua)
		["New unlock"] =
			"Novo desbloqueio",
		["Awakening slot %d opens."] =
			"O espaço de despertar %d foi liberado.",
		["Form I opens for %s."] =
			"Forma I liberada para %s.",
		["Form II opens for %s."] =
			"Forma II liberada para %s.",
		["Awakening opens for %s."] =
			"Despertar liberado para %s.",
		["Next unlock: level %d."] =
			"Próximo desbloqueio: nível %d.",
		["and %d more"] =
			"e mais %d",
		-- Chase pity (O753: chase_pity.lua, chase_pity_config.lua)
		["Your persistence pays off: %s."] = "Sua persistência compensa: %s.",
		["Rift chest: set piece"] = "Baú da rift: peça de set",
		["Waystone boss: unique"] = "Chefe de waystone: único",
		["Rift guardian: unique"] = "Guardião da rift: único",
		["Pocket boss: unique"] = "Chefe de pocket: único",
		["Pinnacle fragment"] = "Fragmento do Pináculo",
		["Rarity Forge: Divine"] = "Forja de Raridade: Divina",
		-- Pinnacle bosses (O667: pinnacle.lua, pinnacle_core.lua, the Keeper of the Pinnacle)
		["The anchors break: %s can be hurt again!"] =
			"As âncoras se quebram: %s volta a sofrer dano!",
		["%s hangs on two Drowned Anchors! Break them!"] =
			"%s se prende a duas Drowned Anchors! Quebre-as!",
		["%s drags the room into an Undertow! Stand in the circle together!"] =
			"%s arrasta a sala para uma Undertow! Fiquem juntos no círculo!",
		["The idols fall silent."] =
			"Os ídolos se calam.",
		["Whispering Idols rise: they feed %s's hits!"] =
			"Whispering Idols surgem: eles alimentam os golpes de %s!",
		["%s channels a Hexbind! Destroy the Hex Idol!"] =
			"%s canaliza um Hexbind! Destrua o Hex Idol!",
		["The pillars shatter: %s can be hurt again!"] =
			"Os pilares se despedaçam: %s volta a sofrer dano!",
		["%s hides behind two Rime Pillars! Break them!"] =
			"%s se esconde atrás de dois Rime Pillars! Quebre-os!",
		["The idols crumble."] =
			"Os ídolos desmoronam.",
		["Ash Idols rise: they feed %s's hits!"] =
			"Ash Idols surgem: eles alimentam os golpes de %s!",
		["You found a %s of %s, but you hold %d of them already."] =
			"Você achou um(a) %s de %s, mas já tem %d deles.",
		["You found a %s of %s: %d of 4 kinds held."] =
			"Você achou um(a) %s de %s: %d de 4 tipos em mãos.",
		["You left the fight."] =
			"Você saiu da luta.",
		["Everyone left the fight."] =
			"Todos saíram da luta.",
		["The fight ends."] =
			"A luta termina.",
		["The server is restarting: the fight closes and your set is given back."] =
			"O servidor vai reiniciar: a luta fecha e seu conjunto é devolvido.",
		["%s falls in %s%s. The arena closes in %d seconds: leave through the forcefield by the arrival."] =
			"%s cai em %s%s. A arena fecha em %d segundos: saia pelo campo de força perto da chegada.",
		["The boss did not answer; your set is given back."] =
			"O chefe não respondeu; seu conjunto é devolvido.",
		["A gamemaster closed the fight."] =
			"Um gamemaster fechou a luta.",
		["%s falls and is carried out of the arena."] =
			"%s cai e é levado para fora da arena.",
		["%s comes in %d seconds. Deathless means nobody falls; the way out is in the room to the south."] =
			"%s chega em %d segundos. Sem mortes quer dizer que ninguém cai; a saída fica na sala ao sul.",
		["You stay behind from the fight with %s: %s."] =
			"Você fica de fora da luta com %s: %s.",
		["Every pinnacle arena is in use. Try again in a moment."] =
			"Todas as arenas do Pináculo estão em uso. Tente de novo em instantes.",
		["This arena is not yours: you were sent to your temple."] =
			"Esta arena não é sua: você foi mandado ao seu templo.",
		["Spoils of %s: %d Orbs of Upheaval, %d Orbs of Fate, %d Exalted Orbs, %d Conquest Tokens%s%s.%s"] =
			"Espólios de %s: %d Orbs of Upheaval, %d Orbs of Fate, %d Exalted Orbs, %d Conquest Tokens%s%s.%s",
		["New title: %s."] =
			"Novo título: %s.",
		["Your fragments now drop for %s."] =
			"Seus fragmentos agora caem para %s.",
		["%s opens from level %d."] =
			"%s abre a partir do nível %d.",
		["Your set of fragments is given back: the fight did not finish."] =
			"Seu conjunto de fragmentos foi devolvido: a luta não terminou.",
		-- O876: the Uber pinnacle fights
		["The Uber fights are closed for now."] =
			"As lutas Uber estão fechadas por enquanto.",
		["You hold no %s. A kill of %s may drop one."] =
			"Você não tem %s. Uma vitória sobre %s pode soltar um.",
		["The Uber %s leaves its mark on your account: a new chat colour."] =
			"O %s Uber deixa sua marca na sua conta: uma nova cor no chat.",
		["%s drops a %s: the Keeper of the Pinnacle opens its Uber fight with it."] =
			"%s solta um %s: o Guardião do Pináculo abre a luta Uber com ele.",
		["%s drops a %s, but you hold %d already."] =
			"%s solta um %s, mas você já tem %d.",
		["The Uber %s falls in %s. The arena closes in %d seconds: leave through the forcefield by the arrival."] =
			"O %s Uber cai em %s. A arena fecha em %d segundos: saia pelo campo de força perto da chegada.",
		["The Uber %s appears. You have %d minutes."] =
			"O %s Uber aparece. Vocês têm %d minutos.",
		["The Uber %s comes in %d seconds. Its reward is a title and a chat colour; the way out is in the room to the south."] =
			"O %s Uber chega em %d segundos. A recompensa é um título e uma cor no chat; a saída fica na sala ao sul.",
		["Your Uber Sigil is given back: the fight did not finish."] =
			"Seu Uber Sigil foi devolvido: a luta não terminou.",
		["; %s: %d"] =
			"; %s: %d",
		["\n\nUber spends one Uber Sigil of the chosen boss for its harder fight. A normal kill may drop one; the Uber reward is a title and a chat colour."] =
			"\n\nUber gasta um Uber Sigil do chefe escolhido na luta mais difícil dele. Uma vitória normal pode soltar um; a recompensa Uber é um título e uma cor no chat.",
		["Uber"] =
			"Uber",
		["%s: fragments of %s given."] =
			"%s: fragmentos de %s entregues.",
		["%s: the pinnacle rows are cleared."] =
			"%s: os registros do Pináculo foram limpos.",
		["The pinnacle bosses are closed for now."] =
			"Os chefes do Pináculo estão fechados por enquanto.",
		["There is no such pinnacle boss."] =
			"Não existe esse chefe do Pináculo.",
		["You are in %s already."] =
			"Você já está em %s.",
		["Open it from a protection zone."] =
			"Abra de uma zona de proteção.",
		["You cannot open it in a fight."] =
			"Você não pode abrir em combate.",
		["Wait %d seconds before you open another."] =
			"Espere %d segundos antes de abrir outro.",
		["The set is not whole. Missing: %s."] =
			"O conjunto não está completo. Faltam: %s.",
		["level %d is needed"] =
			"é preciso o nível %d",
		["in %s"] =
			"em %s",
		["in a fight"] =
			"em combate",
		["too far"] =
			"longe demais",
		["the arena is full"] =
			"a arena está cheia",
		["Hello, |PLAYERNAME|. I open the fights against the four strongest bosses. Each one takes a set of four {fragments}. Say {pinnacle} to see what you have and open one."] =
			"Olá, |PLAYERNAME|. Eu abro as lutas contra os quatro chefes mais fortes. Cada uma pede um conjunto de quatro {fragmentos}. Diga {pináculo} para ver o que você tem e abrir uma.",
		["The pinnacle will wait, |PLAYERNAME|."] =
			"O pináculo esperará, |PLAYERNAME|.",
		["The pinnacle waits without you."] =
			"O pináculo espera sem você.",
		["%s (from level %d)%s: %s"] =
			"%s (a partir do nível %d)%s: %s",
		[" [focus]"] =
			" [foco]",
		["Four Ascended bosses wait on the pinnacle. Each opens with a whole set of four fragments, one of each kind. A waystone map of tier %d or higher, a rift of tier %d and an Omen guardian each drop one kind; any of the three may drop the keystone.\n\n%s\n\nOpen spends a set and takes your party within reach along. Focus makes your fragments drop for the chosen boss."] =
			"Quatro chefes Ascended aguardam no pináculo. Cada um abre com um conjunto completo de quatro fragmentos, um de cada tipo. Um mapa de waystone de tier %d ou mais, uma rift de tier %d e um guardião de Omen soltam um tipo cada; qualquer um dos três pode soltar a pedra-chave.\n\n%s\n\nAbrir gasta um conjunto e leva seu grupo que estiver por perto. Foco faz seus fragmentos caírem para o chefe escolhido.",
		["The Pinnacle"] =
			"O Pináculo",
		["Open"] =
			"Abrir",
		["Focus"] =
			"Foco",
		["Close"] =
			"Fechar",
		["The pinnacle is closed for now. Come back later."] =
			"O pináculo está fechado por enquanto. Volte mais tarde.",
		["Choose a boss. A whole set of fragments opens its arena: alone, or with a party of up to %d."] =
			"Escolha um chefe. Um conjunto completo de fragmentos abre a arena: sozinho, ou com um grupo de até %d.",
		-- Line spell quests (spellquest.lua, spellquest_core.lua, spellquest_tracker_core.lua, Archivist Odrenna)
		["Your trial awaits."] =
			"Sua prova aguarda.",
		["That quest does not exist."] =
			"Essa quest não existe.",
		["You have passed this trial already."] =
			"Você já passou nesta prova.",
		["The trial is closed to you until the hunt is done."] =
			"A prova está fechada para você até a caçada terminar.",
		["The door stays shut for now. Return in %s."] =
			"A porta continua fechada por ora. Volte em %s.",
		["Hunt monsters of level %d or higher: %d of %d kills, %d of %d fragments."] =
			"Cace monstros de nível %d ou mais: %d de %d mortes, %d de %d fragmentos.",
		["Your trial: %d minutes, %d lives, alone. If you fall, nothing is lost; the door stays shut for %s."] =
			"Sua prova: %d minutos, %d vidas, sozinho. Se cair, nada é perdido; a porta fica fechada por %s.",
		["%s waits at the end of the trial.\n\n%s\n\nYou go alone. Enter?"] =
			"%s espera no fim da prova.\n\n%s\n\nVocê vai sozinho. Entrar?",
		["The Archivist's Trial"] =
			"A Prova da Arquivista",
		["Quest fragment found: %d of %d."] =
			"Fragmento de quest encontrado: %d de %d.",
		["The hunt is done. Return to %s and ask for the trial."] =
			"A caçada terminou. Volte a %s e peça a prova.",
		["The hunt is done: the trial awaits."] =
			"A caçada terminou: a prova aguarda.",
		["You have no trial to enter."] =
			"Você não tem prova para entrar.",
		["The trial is entered at %s."] =
			"A prova é iniciada com %s.",
		["Trial passed. You have learned %s."] =
			"Prova vencida. Você aprendeu %s.",
		["%d gold coins to your bank."] =
			"%d moedas de ouro para o seu banco.",
		["New spell: %s"] =
			"Nova magia: %s",
		["The trial is not yours to finish."] =
			"Esta prova não é sua para concluir.",
		["The archive is closed for now. Come back later."] =
			"O arquivo está fechado por ora. Volte mais tarde.",
		["Your path holds no spell for me to give, wanderer."] =
			"Seu caminho não tem magia que eu possa dar, viajante.",
		["You have earned every spell of your line. The archive has nothing more for you."] =
			"Você conquistou toda magia da sua linha. O arquivo não tem mais nada para você.",
		["%s is not for you yet. Return when you have reached level %d."] =
			"%s ainda não é para você. Volte quando chegar ao nível %d.",
		["The archive keeps %s, a spell of your line. It is earned, not bought."] =
			"O arquivo guarda %s, uma magia da sua linha. Ela se conquista, não se compra.",
		["First the hunt. %s"] =
			"Primeiro a caçada. %s",
		["Then the trial. Ask me about your {quest} at any time."] =
			"Depois a prova. Pergunte sobre sua {quest} quando quiser.",
		["The hunt is done. %s Step through when you are ready."] =
			"A caçada terminou. %s Entre quando estiver pronto.",
		["Hello, |PLAYERNAME|. I teach the three secret spells of your class, each for a hunt and a trial. Say {quest} to start one or to see how far you are."] =
			"Olá, |PLAYERNAME|. Eu ensino as três magias secretas da sua classe, cada uma por uma caçada e uma prova. Diga {quest} para começar uma ou ver quanto falta.",
		["May your pages never burn, |PLAYERNAME|."] =
			"Que suas páginas nunca queimem, |PLAYERNAME|.",
		["The archive is patient."] =
			"O arquivo é paciente.",
		["Learn %s: speak with %s"] =
			"Aprenda %s: fale com %s",
		["Slay monsters of level %d or higher"] =
			"Derrote monstros de nível %d ou mais",
		["Gather quest fragments from your kills"] =
			"Reúna fragmentos de quest com suas mortes",
		["Win the Archivist's trial"] =
			"Vença a prova da Arquivista",
		["Spell Trial I"] =
			"Prova de Magia I",
		["Spell Trial II"] =
			"Prova de Magia II",
		["Spell Trial III"] =
			"Prova de Magia III",
		-- Gold payments from carried coins and the bank (data/lib/chaos_pay.lua)
		["Paid %d gold: %d carried and %d from your bank. Bank balance: %d gold."] =
			"Pago %d de ouro: %d da mochila e %d do seu banco. Saldo no banco: %d de ouro.",
		["Paid %d gold from your bank. Bank balance: %d gold."] =
			"Pago %d de ouro do seu banco. Saldo no banco: %d de ouro.",
		["You do not have enough gold (carried and in the bank)."] =
			"Você não tem ouro suficiente (na mochila e no banco).",
		-- Idle Hall (idlehall.lua, idlehall_core.lua)
		["You are idle in town: you will be moved to the Idle Hall in 1 minute. Take a step to stay."] =
			"Você está parado na cidade: em 1 minuto será levado ao Idle Hall. Dê um passo para ficar.",
		["You are idle in town: you will be moved to the Idle Hall in %d seconds. Take a step to stay."] =
			"Você está parado na cidade: em %d segundos será levado ao Idle Hall. Dê um passo para ficar.",
		["You stood idle in town for %d minutes and were moved to the Idle Hall. Its portal leads back to your temple."] =
			"Você ficou parado na cidade por %d minutos e foi levado ao Idle Hall. O portal dele leva de volta ao seu templo.",
		-- Exercise (training) weapons (exercise_training.lua, exercise_core.lua)
		["Your vocation cannot use this item."] = "Sua vocação não pode usar este item.",
		["Your class cannot train with this item. It is for: %s."] =
			"Sua classe não pode treinar com este item. Ele é para: %s.",
		["Use it on a training dummy."] = "Use no boneco de treino.",
		["Your class is locked: nothing is trained."] = "Sua classe está bloqueada: nada é treinado.",
		["The dummy is on another floor."] = "O boneco está em outro andar.",
		["Get closer to the dummy."] = "Chegue mais perto do boneco.",
		["You can only train in a protection zone."] = "Você só pode treinar em uma zona de proteção.",
		["Your training weapon vanished."] = "Sua arma de treino sumiu.",
		["You are already training."] = "Você já está treinando.",
		["You started training."] = "Você começou a treinar.",
		["Your training has stopped."] = "Seu treino parou.",
		-- Star inlay stones and the Star Extractor on a worn piece (star_inlay_core.lua, O181)
		["Take it off first: its stars change what it gives."] = "Tire o item primeiro: as estrelas mudam o que ele dá.",
		-- Time-friendly progression (catchup.lua)
		["Rested Vial: +%d minutes of rested hunting (%d in all)."] =
			"Frasco de Descanso: +%d minutos de caça descansada (%d no total).",
		["Bounty rerolls: %d. Use one on an accepted contract in the Bounty Board."] =
			"Novos sorteios de bounty: %d. Use um em um contrato aceito no Bounty Board.",
		["You have no bounty reroll."] = "Você não tem novo sorteio de bounty.",
		["No other monster fits this contract."] = "Nenhum outro monstro serve para este contrato.",
		["%d contracts of today ask for monsters of zones you have not opened. Your board shows the ones you get instead, for free."] =
			"%d contratos de hoje pedem monstros de zonas que você ainda não abriu. Seu quadro mostra os que você recebe no lugar, de graça.",
		["%s lives in a zone you have not opened, and no other monster fits this contract."] =
			"%s vive em uma zona que você ainda não abriu, e nenhum outro monstro serve para este contrato.",
		["%s does not live in this world. Your bounty is now: %d x %s. Your kills still count."] =
			"%s não vive neste mundo. Seu contrato agora é: %d x %s. Os abates que você já fez continuam valendo.",
		["Bounty rerolled: now %d x %s."] = "Bounty sorteado de novo: agora %d x %s.",
		["Kill task rerolls: %d. Use one on the task board of the Bestiary."] =
			"Novos sorteios de tarefa de caça: %d. Use um no quadro do Bestiário.",
		["You have no kill task reroll."] = "Você não tem um novo sorteio de tarefa de caça.",
		["The task board was drawn again."] = "O quadro de tasks foi sorteado de novo.",
		["Not sure where to start? Open Next Goals in the top menu."] =
			"Não sabe por onde começar? Abra Next Goals no menu superior.",
		["You are rested: +%d%% experience from monsters for about %d minutes of hunting."] =
			"Você está descansado: +%d%% de experiência de monstros por cerca de %d minutos de caça.",
		["Welcome back! For %d days: +%d%% experience, +%d%% loot and +%d%% token drops."] =
			"Bem-vindo de volta! Por %d dias: +%d%% de experiência, +%d%% de loot e +%d%% de drops de tokens.",
		["Catch-up: +%d%% experience from monsters until you near level %d, your account's best."] =
			"Recuperação: +%d%% de experiência de monstros até chegar perto do nível %d, o melhor da sua conta.",
		["Newcomer bonus: +%d%% experience from monsters. It shrinks with every level and ends at level %d."] =
			"Bônus de novato: +%d%% de experiência de monstros. Diminui a cada nível e acaba no nível %d.",
		["Your stamina is below %d hours: monsters give %d%% experience and %d%% loot. Stamina comes back faster while you are offline."] =
			"Sua stamina está abaixo de %d horas: monstros dão %d%% de experiência e %d%% de loot. A stamina volta mais rápido enquanto você está offline.",
		-- Ember Cache, Daily Spark and the day book (embercache.lua)
		["%d gold to your bank and %s."] = "%d de ouro no seu banco e %s.",
		["%d gold to your bank."] = "%d de ouro no seu banco.",
		["Your backpack was full: see your inbox."] = "Sua mochila estava cheia: veja sua caixa de entrada.",
		["Daily Spark lit: %s"] = "Daily Spark aceso: %s",
		["Ember Cache milestone %d of %d: %s"] = "Marco %d de %d do Ember Cache: %s",
		-- O871 phase 2: the Ember Cache inside the season pass
		["Daily Spark lit: +%d pass XP, %s"] = "Daily Spark aceso: +%d de XP do passe, %s",
		["Ember Cache milestone %d of %d: +%d pass XP, %s"] = "Marco %d de %d do Ember Cache: +%d de XP do passe, %s",
		["Season pass"] = "Season Pass",
		["Your last day of play (%s): %s experience, %d kills, %s gold of loot, %d Ember points."] =
			"Seu último dia de jogo (%s): %s de experiência, %d abates, %s de ouro em loot, %d pontos Ember.",
		["You have offered all the junk orbs the Ember Cache takes today. More tomorrow."] =
			"Você já ofereceu todos os orbes comuns que o Ember Cache aceita hoje. Mais amanhã.",
		["You need at least %d junk orbs in your backpack (locked orbs do not count)."] =
			"Você precisa de pelo menos %d orbes comuns na mochila (orbes travados não contam).",
		["You offered %d junk orbs to the Ember Cache: %d Ember points (%d more points today)."] =
			"Você ofereceu %d orbes comuns ao Ember Cache: %d pontos Ember (mais %d pontos hoje).",
		["Daily Spark"] = "Daily Spark",
		["Ember Cache"] = "Ember Cache",
		["Day book"] = "Diário",
		-- Restock (restock.lua)
		["Restock: stand in a protection zone in town."] = "Reabastecer: fique em uma zona de proteção na cidade.",
		["Restock: not inside an instance."] = "Reabastecer: não dentro de uma instância.",
		["Restock: nothing used in this hunt session yet."] =
			"Reabastecer: nada foi usado nesta sessão de caçada ainda.",
		["Restock: you need %d gold (carried or in the bank)."] =
			"Reabastecer: você precisa de %d de ouro (com você ou no banco).",
		["Delivery incomplete. Refunded %d gold to your bank."] = "Entrega incompleta. Devolvemos %d de ouro ao seu banco.",
		["Restocked %s for %d gold."] = "Reabastecido: %s por %d de ouro.",
		[" Some went to your inbox (no room or capacity)."] =
			" Parte foi para sua caixa de entrada (sem espaço ou capacidade).",
		-- Gentle deaths (gentledeath.lua)
		["Gentle death: you lost no experience."] = "Morte suave: você não perdeu experiência.",
		["Gentle death: first death of the day, you lost %d%% of the usual experience."] =
			"Morte suave: primeira morte do dia, você perdeu %d%% da experiência normal.",
		["Gentle death: you lost %d%% of the usual experience."] = "Morte suave: você perdeu %d%% da experiência normal.",
		["Gentle death: you keep all your items (only a red or black skull drops them)."] =
			"Morte suave: você mantém todos os seus itens (só uma red ou black skull os derruba).",
		["Blessings: leave combat first (no battle sign or protection zone lock)."] =
			"Bênçãos: saia do combate primeiro (sem sinal de batalha nem bloqueio de zona de proteção).",
		["Blessings: you need %d gold (carried or in the bank) for %d blessing(s)."] =
			"Bênçãos: você precisa de %d de ouro (com você ou no banco) para %d bênção(ões).",
		["The gods bless you: %d blessing(s) for %d gold. You have all blessings."] =
			"Os deuses te abençoam: %d bênção(ões) por %d de ouro. Você tem todas as bênçãos.",
		["You already have the Eternal Blessing."] = "Você já tem a Eternal Blessing.",
		["The Eternal Blessing is yours: this character keeps all blessings for good."] =
			"A Eternal Blessing é sua: este personagem mantém todas as bênçãos para sempre.",
		["Eternal Blessing: your blessings are back."] = "Eternal Blessing: suas bênçãos voltaram.",
		-- Pack combat (pace.lua)
		["Multikill x%d: +%d%% experience on the chain."] = "Multikill x%d: +%d%% de experiência na sequência.",
		-- Auto Seller (autosell.lua, autosell_core.lua)
		["Auto loot: %d gold to your bank."] = "Auto Loot: %d de ouro no seu banco.",
		["Auto seller: sold %s for %s gold (to your bank)."] = "Auto Seller: vendeu %s por %s de ouro (no seu banco).",
		["Auto seller: kept an item of a rarity you keep, a unique or a named item (Hunt > Loot > Auto Seller)."] =
			"Auto Seller: guardou um item de uma raridade que você guarda, um único ou um item com nome (Caça > Saque > Auto Seller).",
		["Auto seller: kept a locked item."] = "Auto Seller: guardou um item travado.",
		["List cleared."] = "Lista limpa.",
		["Unknown list change."] = "Mudança de lista desconhecida.",
		["There is no item called %s."] = "Não existe item chamado %s.",
		["%s is already on your list."] = "%s já está na sua lista.",
		["%s is never auto-sold (orbs, gems and keys are kept)."] =
			"%s nunca é vendido automaticamente (orbes, gemas e chaves ficam).",
		["No NPC buys %s, so it cannot be auto-sold."] = "Nenhum NPC compra %s, então não pode ser vendido automaticamente.",
		["Your list is full (%d items)."] = "Sua lista está cheia (%d itens).",
		["%s will be sold for %s gold each."] = "%s será vendido por %s de ouro cada.",
		["%s is not on your list."] = "%s não está na sua lista.",
		["Removed %s."] = "%s removido.",
		["Rarities: %s."] = "Raridades: %s.",
		["Bad request."] = "Pedido inválido.",
		["%s no longer drops: bows and crossbows need no ammunition, so it cannot be on the auto loot list."] =
			"%s não cai mais: arcos e bestas não precisam de munição, então não pode estar na lista de auto loot.",
		-- Party shared experience (party_xp.lua)
		["Shared experience is off. The party leader can turn it on from the party shield menu."] =
			"A experiência compartilhada está desligada. O líder do grupo pode ligá-la no menu do escudo do grupo.",
		["Shared experience is not working: every member must pass these at once."] =
			"A experiência compartilhada não está funcionando: todos os membros precisam cumprir estas regras ao mesmo tempo.",
		["%s is below level %d (the party shares only within two thirds of its highest level)"] =
			"%s está abaixo do nível %d (o grupo só compartilha dentro de dois terços do maior nível)",
		["%s is too far from the leader (30 tiles, 1 floor)"] = "%s está longe demais do líder (30 sqm, 1 andar)",
		["%s has not attacked a monster or healed a member lately (buffs do not count)"] =
			"%s não atacou um monstro nem curou um membro há pouco (buffs não contam)",
		["Auto Seller: your Loot Bag is sold every %d minutes."] = "Auto Seller: sua Loot Bag é vendida a cada %d minutos.",
		["Auto Seller: timed selling is off."] = "Auto Seller: a venda automática por tempo está desligada.",
		["bad request"] = "pedido inválido",
		["unknown rarity"] = "raridade desconhecida",
		["on must be true or false"] = "on precisa ser true ou false",
		["You need the Auto Seller from the store (Convenience) or an active Chaos Pact."] =
			"Você precisa do Auto Seller da loja (Convenience) ou de um Chaos Pact ativo.",
		["Auto Seller: carry your Loot Bag to sell what is in it."] =
			"Auto Seller: carregue sua Loot Bag para vender o que tem nela.",
		["Needs the Auto Seller (Store > Convenience) or an active Chaos Pact."] =
			"Precisa do Auto Seller (Store > Convenience) ou de um Chaos Pact ativo.",
		["Auto Seller: sold %d item%s from your Loot Bag for %d gold (to your bank).%s"] =
			"Auto Seller: vendeu %d item%s da sua Loot Bag por %d de ouro (no seu banco).%s",
		[" Kept %d: %s."] = " Guardados %d: %s.",
		["%s %d"] = "%s %d",
		["locked"] = "travados",
		["unique"] = "únicos",
		["rarity"] = "raridade",
		["named"] = "com nome",
		["no NPC buys"] = "nenhum NPC compra",
		["orbs / gems / keys"] = "orbes / gemas / chaves",

		-- boss mechanics: the orange warning lines (boss_mechanics.lua, boss_mechanics_config.lua)
		["%s's {spell} is interrupted!"] = "{spell} de %s foi interrompido!",
		["%s: %d stacks (+%d%% damage taken from %s)."] = "%s: %d acúmulos (+%d%% de dano recebido de %s).",
		["%s anchors itself: kill the 2 Rift Anchors!"] = "%s se ancora: mate as 2 Rift Anchors!",
		["%s begins the Chorus! Stand in the circle together!"] = "%s começa o Chorus! Fiquem juntos no círculo!",
		["%s burns hotter with every minute!"] = "%s queima mais forte a cada minuto!",
		["%s calls down the sky! Hide behind a pillar!"] = "%s faz o céu desabar! Escondam-se atrás de um pilar!",
		["%s calls the Deep Freeze! Hide behind a pillar!"] = "%s invoca o Deep Freeze! Escondam-se atrás de um pilar!",
		["%s calls the drowned: break the 3 Drowned Acolytes!"] = "%s chama os afogados: quebrem os 3 Drowned Acolytes!",
		["%s channels Oblivion! Destroy the Void Anchor!"] = "%s canaliza Oblivion! Destruam a Void Anchor!",
		["%s channels the Eclipse! Destroy the Gloom Totem!"] = "%s canaliza o Eclipse! Destruam o Gloom Totem!",
		["%s chants the Bone Requiem! Destroy the Bone Totem!"] = "%s entoa o Bone Requiem! Destruam o Bone Totem!",
		["%s charges a Conduit! Stand in the circle!"] = "%s carrega um Conduit! Fiquem no círculo!",
		["%s demands a Shared Oath! Stand in the circle together!"] = "%s exige um Shared Oath! Fiquem juntos no círculo!",
		["%s draws 3 Cinder Wardstones about it!"] = "%s ergue 3 Cinder Wardstones à sua volta!",
		["%s draws the cold into her! Hide behind a pillar!"] = "%s puxa o frio para si! Escondam-se atrás de um pilar!",
		["%s hides behind 2 Bloodmoon Wardstones!"] = "%s se esconde atrás de 2 Bloodmoon Wardstones!",
		["%s is gathering flame! Destroy the Ember Totem!"] = "%s está juntando chamas! Destruam o Ember Totem!",
		["%s is sealed: break the 3 Infernal Seals!"] = "%s está selado: quebrem os 3 Infernal Seals!",
		["%s is shielded by 3 Infernal Wardstones! Break them!"] = "%s está protegido por 3 Infernal Wardstones! Quebrem!",
		["%s is warded by 2 Sanguine Wardstones!"] = "%s está protegido por 2 Sanguine Wardstones!",
		["%s opens an Event Horizon! Stand in the circle together!"] =
			"%s abre um Event Horizon! Fiquem juntos no círculo!",
		["%s raises the Crown of Night! Hide behind a pillar!"] = "%s ergue a Crown of Night! Escondam-se atrás de um pilar!",
		["%s seals the vault: break the 2 Vault Wardens!"] = "%s sela o cofre: quebrem os 2 Vault Wardens!",
		["%s sings the Dirge! Destroy the Hollow Totem!"] = "%s canta o Dirge! Destruam o Hollow Totem!",
		["%s starts to devour the standard! Destroy it!"] = "%s começa a devorar o estandarte! Destruam!",
		["Blood Idols rise: %s grows stronger while they stand!"] =
			"Os Blood Idols se erguem: %s fica mais forte enquanto eles estiverem de pé!",
		["Plague Hearts pulse: they feed %s while they beat!"] =
			"Os Plague Hearts pulsam: eles alimentam %s enquanto batem!",
		["The Blood Idols crumble."] = "Os Blood Idols desmoronam.",
		["The Cinder Wardstones shatter!"] = "As Cinder Wardstones se estilhaçam!",
		["The Plague Hearts are still."] = "Os Plague Hearts param.",
		["The drowned fall silent."] = "Os afogados se calam.",
		["The anchors break!"] = "As âncoras se partem!",
		["The seal breaks!"] = "O selo se quebra!",
		["The seals break!"] = "Os selos se quebram!",
		["The wards are broken: %s can be hurt again!"] = "As proteções caíram: %s pode ser ferido de novo!",
		["The wards fall!"] = "As proteções caem!",
		["The wardstones crack: %s bleeds again!"] = "As wardstones racham: %s sangra de novo!",
		-- the generated dungeons 6-9
		["%s hides in its ribs: break the 2 Marrow Reliquaries!"] =
			"%s se esconde nas costelas: quebrem os 2 Marrow Reliquaries!",
		["The reliquaries crack: %s can be hurt again!"] = "Os relicários racham: %s pode ser ferido de novo!",
		["%s stokes the Furnace Heart! Destroy the Bellows Totem!"] =
			"%s atiça o Furnace Heart! Destruam o Bellows Totem!",
		["%s raises 2 Gilded Wards!"] = "%s ergue 2 Gilded Wards!",
		["%s sings the Last Hymn! Stand in the circle!"] = "%s canta o Last Hymn! Fiquem no círculo!",
		["%s pulls on her chains: break the 3 Pyre Chains!"] = "%s puxa suas correntes: quebrem as 3 Pyre Chains!",
		["The chains snap: %s can be hurt again!"] = "As correntes se partem: %s pode ser ferida de novo!",
		["%s fills the hall with fire! Hide behind a pillar!"] =
			"%s enche o salão de fogo! Escondam-se atrás de um pilar!",
		-- the act bosses of the campaign (O966)
		["%s guards the tithe: break the 2 Tithe Coffers!"] = "%s guarda o dízimo: quebrem os 2 Tithe Coffers!",
		["The coffers burst!"] = "Os cofres estouram!",
		["%s reads the Last Rites! Stand in the circle!"] = "%s lê os Last Rites! Fiquem no círculo!",
		["%s lights the Seraph's Pyre! Destroy the Pyre Censer!"] = "%s acende a Seraph's Pyre! Destruam o Pyre Censer!",
		["%s plants 3 War Banners: tear them down!"] = "%s finca 3 War Banners: derrubem-nos!",
		["The banners fall!"] = "Os estandartes caem!",
		["%s calls the Legion: every minute he hits harder!"] = "%s chama a Legião: a cada minuto ele bate mais forte!",
		["%s fires the Hellforge! Destroy the Hellforge Anvil!"] = "%s acende a Hellforge! Destruam a Hellforge Anvil!",
		-- O1083: the chapter bosses of the Reaches
		["%s calls the Long Night! Destroy the Snuffed Lantern!"] = "%s chama a Longa Noite! Destruam a Lanterna Apagada!",
		["%s steps behind the glass: break the 2 Mirror Shards!"] = "%s entra atrás do vidro: quebrem os 2 Cacos de Espelho!",
		["%s rings the Last Watch! Destroy the Watch Bell!"] = "%s toca a Última Vigília! Destruam o Sino da Vigília!",
		["%s kneels between 2 Votive Pyres: put them out!"] = "%s se ajoelha entre 2 Piras Votivas: apaguem as duas!",
		["The pyres go out!"] = "As piras se apagam!",
		["%s draws on 3 Hollow Keystones: break them!"] = "%s puxa força de 3 Pedras-Chave Ocas: quebrem todas!",
		["The keystones crack!"] = "As pedras-chave racham!",
		["%s burns out: the ember turns to void!"] = "%s se consome: a brasa vira vazio!",
		["%s speaks his Decree! Destroy the Embered Decree!"] = "%s dita seu Decreto! Destruam o Decreto em Brasa!",
		["%s loses patience: every minute he hits harder!"] = "%s perde a paciência: a cada minuto bate mais forte!",
		["%s gathers 3 Halo Fragments: break them!"] = "%s reúne 3 Fragmentos da Auréola: quebrem todos!",
		["The halo is broken again!"] = "A auréola se parte outra vez!",
		["%s forgets mercy: every minute it hits harder!"] = "%s esquece a misericórdia: a cada minuto bate mais forte!",
		["%s calls the Throne Toll! Destroy the Toll Skull!"] = "%s cobra o Tributo do Trono! Destruam o Crânio do Tributo!",
		["%s wants his toll: every minute he hits harder!"] = "%s quer seu tributo: a cada minuto bate mais forte!",
		["%s turns its other face: Heaven falls to Hell!"] = "%s vira a outra face: o Céu cai no Inferno!",
		["%s drowns in chaos: every minute it hits harder!"] = "%s se afoga em caos: a cada minuto bate mais forte!",
		["The glass bursts!"] = "O vidro estoura!",
		["%s coughs up 3 Swallowed Idols: break them!"] = "%s cospe 3 Ídolos Engolidos: quebrem todos!",
		["The idols crumble!"] = "Os ídolos desmoronam!",
		["%s is still hungry: every minute it hits harder!"] = "%s ainda tem fome: a cada minuto bate mais forte!",
		["%s tears the sky open: the fire turns to storm!"] = "%s rasga o céu: o fogo vira tempestade!",
		["%s wipes the horizon away: the storm turns to void!"] = "%s apaga o horizonte: a tempestade vira vazio!",
		["%s draws the End of the Map! Destroy the Horizon Stone!"] = "%s desenha o Fim do Mapa! Destruam a Pedra do Horizonte!",
		["%s burns white: the flame turns holy!"] = "%s arde em branco: a chama se torna sagrada!",
		["%s loses its face: the flame turns to void!"] = "%s perde o rosto: a chama se torna vazio!",
		["%s begins the Faceless Rite! Destroy the Faceless Idol!"] = "%s começa o Faceless Rite! Destruam o Faceless Idol!",
		-- the queue dungeons (dungeons.lua unlockBoss)
		["Boss unlocked! %d%% of the monsters are dead: %s awaits you."] =
			"Chefe liberado! %d%% dos monstros estão mortos: %s espera por você.",
		-- the base boss step tile and levers inside a run (dungeons.lua bossGate, O183 seen in a client)
		["The boss comes when %d%% of the monsters are dead (now %d%%)."] =
			"O chefe vem quando %d%% dos monstros estiverem mortos (agora %d%%).",
		-- stuck safety (dungeons.lua, O180)
		["%d monsters are left. Nearest: %s"] = "Restam %d monstros. Mais perto: %s",
		["The last %d monsters could not be found. Boss unlocked: %s awaits you."] =
			"Os últimos %d monstros não foram encontrados. Chefe liberado: %s espera por você.",
		-- the boss chest of a generated dungeon (areagen.lua AG.giveChest)
		["Boss chest of %s: %d gold to your bank%s%s.%s"] = "Baú do chefe de %s: %d de ouro no seu banco%s%s.%s",
		[" Your backpack was full: the rest is in your inbox."] = " Sua mochila estava cheia: o resto está na sua caixa de entrada.",

		-- the Ashen Sepulchre raid (raid.lua, raid_core.lua K.ANNOUNCE)
		["TANK SWAP: %s is at %d stacks!"] = "TROCA DE TANK: %s está com %d acúmulos!",
		["CRUSHING VERDICT on %s!"] = "CRUSHING VERDICT em %s!",
		["Frontal Cleave: get out of the front!"] = "Frontal Cleave: saiam da frente!",
		["Rear Sweep: get out from behind!"] = "Rear Sweep: saiam de trás!",
		["Ember Brand: SOAK the circles (%d each)!"] = "Ember Brand: ABSORVAM os círculos (%d em cada)!",
		["%s arrive: kill them first!"] = "%s chegam: matem primeiro!",
		["The way out opens on the throne: step into the portal. Everyone returns in %d seconds."] = "A saída se abre no trono: entre no portal. Todos voltam em %d segundos.",
		["Bone Bloom: step out of your circle!"] = "Bone Bloom: saia do seu círculo!",
		["%s rises: KILL IT!"] = "%s se ergue: MATEM!",
		["Withering Hex on %s: cleanse it!"] = "Withering Hex em %s: purifiquem!",
		["The hex on %s bursts!"] = "O hex em %s explode!",
		["%s turns to %s."] = "%s se volta para %s.",
		["%s shrugs off the Sundered stacks."] = "%s se livra das cargas de Sundered.",
		["%s: phase %d of %d, %s."] = "%s: fase %d de %d, %s.",
		["%s awakens! The doors seal. Enrage in %s."] = "%s desperta! As portas se fecham. Enrage em %s.",
		["The raid falls before %s. The doors open again."] = "A raid cai diante de %s. As portas se abrem de novo.",
		["%s is slain! %d looted, %d helped.%s"] = "%s foi morto! %d com loot, %d ajudaram.%s",
		["%s is ENRAGED!"] = "%s está ENFURECIDO!",
		["A %s detonates!"] = "Um %s detona!",
		["The corridor is clear: the door to %s opens."] = "O corredor está limpo: a porta para %s se abre.",
		["%s has fallen."] = "%s caiu.",
		["%s, raid #%d: %d of %d bosses slain this week. %s"] = "%s, raid #%d: %d de %d chefes mortos nesta semana. %s",
		["Next: %s."] = "Próximo: %s.",
		["%s joins the raid."] = "%s entra na raid.",
		["A gamemaster closed the raid. Your progress is saved for the week."] =
			"Um gamemaster fechou a raid. Seu progresso fica salvo durante a semana.",
		["Time is up: %s closes. Your progress is saved for the week; continue it from the raid window."] =
			"O tempo acabou: %s fecha. Seu progresso fica salvo durante a semana; continue pela janela da raid.",
		["%s found %s in %s!"] = "%s achou %s em %s!",
		["a raid"] = "uma raid",
		["%s fell to %s in %s!"] = "%s caiu diante de %s em %s!",
		["%s fell to %s!"] = "%s caiu diante de %s!",

		-- rifts and omens (rift.lua)
		["You fell in the rift."] = "Você caiu no rift.",
		["You left the rift."] = "Você saiu do rift.",
		["Everyone left the rift."] = "Todos saíram do rift.",
		["You fell: %d life left. You return at the rift's entrance when you log in again."] =
			"Você caiu: resta %d vida. Você volta na entrada do rift quando entrar de novo.",
		["You fell: %d lives left. You return at the rift's entrance when you log in again."] =
			"Você caiu: restam %d vidas. Você volta na entrada do rift quando entrar de novo.",
		["%s The arena collapses and the key is lost."] = "%s A arena desaba e a chave se perde.",
		["%s The rift collapses and the key is lost."] = "%s O rift desaba e a chave se perde.",
		["The guardian did not answer."] = "O guardião não respondeu.",
		["Time is up!"] = "O tempo acabou!",
		["Nobody came back in time."] = "Ninguém voltou a tempo.",
		["A gamemaster closed the rift."] = "Um gamemaster fechou o rift.",
		["No lives are left!"] = "Não restam vidas!",
		["The guardian falls! Open its chest within %d seconds."] = "O guardião cai! Abra o baú dele em até %d segundos.",
		["The rift is sealed! Open the chest within %d seconds."] = "O rift foi selado! Abra o baú em até %d segundos.",
		["%s found a %s!"] = "%s achou uma %s!",
		["The %s guardian falls in %d:%02d. %s"] = "O guardião %s cai em %d:%02d. %s",
		["Rift tier %d sealed in %d:%02d. %s"] = "Rift tier %d selado em %d:%02d. %s",
		["%s answers the omen!"] = "%s responde ao omen!",
		["Twin guardians %s tear through the veil!"] = "Os guardiões gêmeos %s rasgam o véu!",
		["The rift guardian %s tears through the veil!"] = "O guardião do rift %s rasga o véu!",
		["The coffer's seal breaks: %d gold, %d Orb%s of Upheaval, %d Orb%s of Fate and %d more item%s inside."] =
			"O selo do cofre se quebra: %d de ouro, %d Orb%s of Upheaval, %d Orb%s of Fate e mais %d item%s dentro.",
		["%s breaks the coffer's seal: %d guards answer!"] = "%s quebra o selo do cofre: %d guardas respondem!",
		["Rift tier %d (%s, %s of %d x %d%s): %d monsters, the guardian waits in the %s after %d kills. %d minutes, %d shared lives. Modifiers: %s."] =
			"Rift tier %d (%s, %s de %d x %d%s): %d monstros, o guardião espera no %s depois de %d abates. %d minutos, %d vidas compartilhadas. Modificadores: %s.",
		["%d more packs gather ahead of you as you advance."] = "Mais %d packs se juntam à sua frente conforme você avança.",
		["The %s omen: %s comes in %d seconds. %d minutes, %d shared lives."] =
			"O omen %s: %s chega em %d segundos. %d minutos, %d vidas compartilhadas.",
		["The %s monster dropped a %s!"] = "O monstro %s dropou uma %s!",
		["%s has fallen: %d shared life left."] = "%s caiu: resta %d vida compartilhada.",
		["%s has fallen: %d shared lives left."] = "%s caiu: restam %d vidas compartilhadas.",
		["%s has fallen, and with them the rift's last life."] = "%s caiu, e com ele a última vida do rift.",
		["%s has fallen in the rift."] = "%s caiu no rift.",
		["%s returns to the rift (%d shared life left)."] = "%s volta ao rift (resta %d vida compartilhada).",
		["%s returns to the rift (%d shared lives left)."] = "%s volta ao rift (restam %d vidas compartilhadas).",
		["%s left the rift."] = "%s saiu do rift.",
		["A Treasure Goblin slips out of the rift with its hoard. Catch it before it escapes!"] =
			"Um Treasure Goblin escapa do rift com seu tesouro. Pegue-o antes que fuja!",
		["One guardian falls. Its twin still stands!"] = "Um guardião cai. O gêmeo dele continua de pé!",

		-- records and leaderboards (records.lua, records_core.lua, leaderboard_core.lua)
		["New record! %s: %s by %s%s."] = "Novo recorde! %s: %s por %s%s.",
		[" (was %s)"] = " (era %s)",
		["the season"] = "a temporada",
		["Realm first of %s! %s is the first to defeat %s."] = "Primeiro do reino em %s! %s é o primeiro a derrotar %s.",
		["Realm first of %s! %s are the first to defeat %s."] = "Primeiro do reino em %s! %s são os primeiros a derrotar %s.",
		["Records: %d weekly top 3 placings of last week hold their titles and the %s badge this week."] =
			"Recordes: %d colocações no top 3 semanal da semana passada mantêm os títulos e o selo %s nesta semana.",
		["A new leaderboard week begins! Nobody placed on last week's boards."] =
			"Começa uma nova semana nos leaderboards! Ninguém se classificou nos quadros da semana passada.",
		["A new leaderboard week begins! Last week's champions - %s."] =
			"Começa uma nova semana nos leaderboards! Campeões da semana passada - %s.",

		-- world boss (worldboss.lua)
		["%s received the unique %s from the world boss!"] = "%s recebeu o único %s do chefe de mundo!",
		["%s has appeared in the world boss arena! You have %d minutes to bring it down."] =
			"%s apareceu na arena do chefe de mundo! Vocês têm %d minutos para derrubá-lo.",
		["%s has been slain by %d champion(s) in %dm %02ds! %s Everyone inside returns home in %d seconds."] =
			"%s foi morto por %d campeão(ões) em %dm %02ds! %s Todos lá dentro voltam para casa em %d segundos.",
		["The world boss could not appear. The event is cancelled."] =
			"O chefe de mundo não pôde aparecer. O evento foi cancelado.",
		["The world boss event was stopped by the staff."] = "O evento do chefe de mundo foi interrompido pela equipe.",
		["%s was not defeated in time and withdraws. The world boss event is over."] =
			"%s não foi derrotado a tempo e se retira. O evento do chefe de mundo acabou.",
		["WORLD BOSS: %s Portals are open in the main city for %d minutes (level %d+). The boss appears in %d seconds."] =
			"CHEFE DE MUNDO: %s Os portais estão abertos na cidade principal por %d minutos (nível %d+). O chefe aparece em %d segundos.",
		["The world boss portals have closed."] = "Os portais do chefe de mundo se fecharam.",
		["A world boss awakens in %d minute(s)%s! Portals will open in the main city."] =
			"Um chefe de mundo desperta em %d minuto(s)%s! Portais vão abrir na cidade principal.",

		-- invasions and world events (invasion.lua, worldevents.lua)
		["Wave %d of %d: %s leads the last assault on %s!"] = "Onda %d de %d: %s lidera o último ataque a %s!",
		["Wave %d of %d: %d %s reach %s!"] = "Onda %d de %d: %d %s chegam a %s!",
		["The defences of %s are crumbling: the breach is at 50%%!"] = "As defesas de %s estão desmoronando: a brecha está em 50%%!",
		["%s is about to fall: the breach is at 80%%!"] = "%s está prestes a cair: a brecha está em 80%%!",
		["The horde of %s breaks: the last %d invaders flee in %d seconds."] =
			"A horda de %s se desfaz: os últimos %d invasores fogem em %d segundos.",
		["The last %d invaders flee from %s."] = "Os últimos %d invasores fogem de %s.",
		-- the clash of two hordes (O410)
		["Wave %d of %d: %s and %s lead the last assault on %s!"] = "Onda %d de %d: %s e %s lideram o último ataque a %s!",
		["CLASH! The %s and the %s both march on %s and fight each other on the way! Defend %s: %d waves in %d minutes, each horde led by its warlord."] =
			"CONFRONTO! %s e %s marcham sobre %s e lutam entre si no caminho! Defenda %s: %d ondas em %d minutos, cada horda liderada por seu senhor da guerra.",
		["VICTORY! %s held: the %s and the %s are broken in %s. Top defenders: %s."] =
			"VITÓRIA! %s resistiu: %s e %s foram derrotados em %s. Melhores defensores: %s.",
		["The two hordes slew %d of each other."] = "As duas hordas mataram %d dos seus entre si.",
		["The %s drives the %s off and holds %s."] = "%s expulsa %s e domina %s.",
		["The %s and the %s gather: both will fall on %s in %d minute%s!"] =
			"%s e %s se reúnem: ambos cairão sobre %s em %d minuto%s!",
		["INVASION! The %s attacks %s! Defend %s: %d waves in %d minutes, the last one led by their warlord."] =
			"INVASÃO! %s ataca %s! Defenda %s: %d ondas em %d minutos, a última liderada pelo senhor da guerra deles.",
		-- O393
		["Every defender is rewarded by their part: damage, healing, kills and time in the fight. Stand idle and you earn nothing."] =
			"Cada defensor é recompensado pela sua parte: dano, cura, abates e tempo na luta. Quem fica parado não ganha nada.",
		["The %s turns back from %s: too few defenders are awake to make a fight of it."] =
			"%s recua de %s: há poucos defensores acordados para uma batalha.",
		["VICTORY! %s held: the %s is broken in %s. Top defenders: %s."] =
			"VITÓRIA! %s resistiu: %s foi quebrado em %s. Melhores defensores: %s.",
		["DEFEAT! %s %s. The %s occupies it for %d minutes: slay the occupiers to free it."] =
			"DERROTA! %s %s. %s ocupa o lugar por %d minutos: mate os ocupantes para libertá-lo.",
		["%s is liberated! The last occupier is slain (%d defender%s rewarded)."] =
			"%s foi libertado! O último ocupante foi morto (%d recompensa%s para os defensores).",
		["The %s withdraws from %s."] = "%s se retira de %s.",
		["The invasion of %s was called off."] = "A invasão de %s foi cancelada.",
		["%s received the unique %s for defending %s!"] = "%s recebeu o único %s por defender %s!",
		["Victory buff: +%d%% experience %s for %d minutes!"] = "Bônus de vitória: +%d%% de experiência %s por %d minutos!",
		["%s is slain by %s!"] = "%s foi morto por %s!",
		["%s is slain!"] = "%s foi morto!",
		["The %s gathers: %s will be invaded in %d minute%s!"] = "%s se reúne: %s será invadido em %d minuto%s!",
		["A Chaos Storm rages over %s until %s: magic, rare and legendary monsters appear %s times as often there."] =
			"Uma Chaos Storm cai sobre %s até %s: monstros mágicos, raros e lendários aparecem %s vezes mais lá.",
		["Golden Hour in %s until %s: +%d%% loot from every monster there."] =
			"Golden Hour em %s até %s: +%d%% de loot de todo monstro lá.",
		["The Wandering Merchant has set up shop somewhere in %s until %s: orbs and rare goods, one of each per customer. Find him!"] =
			"O Wandering Merchant montou a loja em algum lugar de %s até %s: orbes e itens raros, um de cada por cliente. Ache-o!",
		["A world event (Chaos Storm or Golden Hour)"] = "Um evento do mundo (Chaos Storm ou Golden Hour)",
		["A Wandering Merchant has set up shop somewhere in %s until %s: orbs and rare goods at a good price. Find him!"] =
			"Um Wandering Merchant montou a loja em algum lugar de %s até %s: orbes e itens raros a bom preço. Ache-o!",
		["The %s in %s is over."] = "%s em %s acabou.",

		-- other broadcasts
		["PvP Season %d has ended. Season %d begins: ratings were softly reset; the season rewards are handed out."] =
			"A Temporada PvP %d acabou. A Temporada %d começa: os ratings foram levemente zerados; as recompensas da temporada foram entregues.",
		["%s has ascended to %s."] = "%s ascendeu a %s.",
		["%s has passed the Trial of Ascension and walks the path of the %s."] =
			"%s passou no Trial of Ascension e segue o caminho de %s.",
		["%s reached a login streak of %d days and earned the title %s!"] =
			"%s chegou a uma sequência de %d dias de login e ganhou o título %s!",
		["%s carried %s out of the Ember Descent!"] = "%s levou %s para fora da Ember Descent!",
		["%s and %s are now at war (%s)."] = "%s e %s agora estão em guerra (%s).",
		["%s found %s (%s)!"] = "%s achou %s (%s)!",
		["%s has extinguished the Cinderheart in %s!"] = "%s apagou o Cinderheart em %s!",
		["%s have extinguished the Cinderheart in %s!"] = "%s apagaram o Cinderheart em %s!",
		["%s %s has begun! New characters can join in Adventure > Season."] =
			"%s %s começou! Personagens novos podem entrar em Aventura > Temporada.",
		["%s has ended. Its characters are now Eternal characters."] =
			"%s acabou. Os personagens dela agora são personagens Eternos.",
		["%s has fallen in Hardcore at level %d (%s)."] = "%s caiu no Hardcore no nível %d (%s).",
		["%s has ended."] = "%s acabou.",
		-- Chaos Coins across seasons (season.lua S.coinWarning, O919)
		["Chaos Coins"] = "Chaos Coins",
		["%s ends in %s. Earned Chaos Coins carry %d%%, at most %d, into the next season: you keep %d of your %d earned. Bought coins (%d) never expire."] =
			"%s acaba em %s. Chaos Coins ganhas passam %d%%, até %d, para a próxima temporada: você fica com %d das suas %d ganhas. Coins compradas (%d) não expiram.",
		["Season pass coins (%d) are kept whole."] = "As coins do Season Pass (%d) ficam inteiras.",
		-- store-bound items kept through a death (death_keep.lua)
		["Kept through your death: your %s (%s)."] = "Guardado na sua morte: seu %s (%s).",
		["backpack"] = "mochila",
		["inbox"] = "caixa de entrada",
		["backpack and inbox"] = "mochila e caixa de entrada",
		-- Character Bazaar: a listed character's login is refused (bazaar.lua, bazaar_config.lua messages.locked)
		["This character is listed on the Character Bazaar until %s (server time). It cannot log in until the auction ends or the seller cancels it on the website."] =
			"Este personagem está anunciado no Character Bazaar até %s (horário do servidor). Ele não pode entrar até o leilão terminar ou o vendedor cancelar o anúncio no site.",
		-- The store: messages, refusals, gifts (shop.lua, shop_core.lua)
		["Error"] = "Erro",
		["Not possible"] = "Não é possível",
		["Not enough coins"] = "Coins insuficientes",
		["Gift sent"] = "Presente enviado",
		["Purchase complete"] = "Compra concluída",
		["This offer does not exist any more."] = "Esta oferta não existe mais.",
		["The store changed. Please choose the offer again."] = "A loja mudou. Escolha a oferta de novo.",
		["Please wait a moment before the next gift."] = "Espere um momento antes do próximo presente.",
		["You sent as many gifts as you may today."] = "Você já enviou todos os presentes permitidos hoje.",
		["Could not take the coins. Try again."] = "Não foi possível tirar as coins. Tente de novo.",
		["There is no character with that name."] = "Não existe personagem com esse nome.",
		["You cannot gift coins to your own account."] = "Você não pode presentear coins para a sua própria conta.",
		["Buy it for yourself with the Buy button."] = "Compre para você mesmo com o botão Buy.",
		["Gifts cannot go to staff characters."] = "Presentes não podem ir para personagens da staff.",
		["That account cannot receive gifts."] = "Essa conta não pode receber presentes.",
		["This offer cannot be gifted."] = "Esta oferta não pode ser presenteada.",
		["This offer is not available."] = "Esta oferta não está disponível.",
		["This offer cannot be bought."] = "Esta oferta não pode ser comprada.",
		["The outfit could not be added."] = "Não foi possível adicionar o outfit.",
		["The mount could not be added."] = "Não foi possível adicionar a montaria.",
		["It is no longer sold."] = "Não é mais vendido.",
		["Season characters cannot buy %s."] = "Personagens de temporada não podem comprar %s.",
		["%s already owns %s."] = "%s já tem %s.",
		["You already own %s."] = "Você já tem %s.",
		["%s needs a Premium account to wear. Get Premium Time first."] =
			"%s precisa de uma conta Premium para usar. Pegue Premium Time primeiro.",
		["%s is for characters up to level %s."] = "%s é para personagens até o nível %s.",
		["Your account already bought %s."] = "Sua conta já comprou %s.",
		["You bought %s %s times this week; the limit resets on Monday."] =
			"Você comprou %s %s vezes nesta semana; o limite reinicia na segunda.",
		-- store delivery to the purse (store_delivery.lua, store_delivery_core.lua)
		["Delivered to your purse (the button under your equipment)."] =
			"Entregue na sua bolsa (o botão abaixo do seu equipamento).",
		["Delivered to your %s (%s)."] = "Entregue na sua %s (%s).",
		["Delivered: %d to your purse, %d to your depot inbox, %d to your backpack (%s)."] =
			"Entregue: %d na sua bolsa, %d na sua caixa de entrada do depot, %d na sua mochila (%s).",
		["purse"] = "bolsa",
		["depot inbox"] = "caixa de entrada do depot",
		["you have no purse"] = "você não tem bolsa",
		["not enough capacity for the purse"] = "sem capacidade para a bolsa",
		["your purse could not take it"] = "sua bolsa não pôde receber",
		["%s has no room in the purse, the depot inbox or the backpack."] =
			"%s não tem espaço na bolsa, na caixa de entrada do depot nem na mochila.",
		["%s does not have enough room or capacity."] = "%s não tem espaço ou capacidade suficiente.",
		["%s gave you %s from the Chaos store."] = "%s te deu %s da loja Chaos.",
		["%s is no longer sold: %d Chaos Coins were refunded to your account."] =
			"%s não é mais vendido: %d Chaos Coins foram devolvidas para a sua conta.",
		["%s sent you %s, but %s; the coins went back to them."] =
			"%s te enviou %s, mas %s; as coins voltaram para quem enviou.",
		["You need %s Chaos Coins for %s."] = "Você precisa de %s Chaos Coins para %s.",
		["You gave %s to %s for %s Chaos Coins."] = "Você deu %s para %s por %s Chaos Coins.",
		["You gave %s to %s for %s Chaos Coins. It is delivered at their next login."] =
			"Você deu %s para %s por %s Chaos Coins. A entrega acontece no próximo login.",
		["You bought %s for %s Chaos Coins."] = "Você comprou %s por %s Chaos Coins.",
		["Bought on %s for %s Chaos Coins."] = "Comprado em %s por %s Chaos Coins.",
		["You can gift at least %s Chaos Coins."] = "Você pode presentear no mínimo %s Chaos Coins.",
		["You do not have %s Chaos Coins."] = "Você não tem %s Chaos Coins.",
		["You gifted %s Chaos Coins to %s."] = "Você presenteou %s Chaos Coins para %s.",
		["Chaos Coins can be gifted %d days after your last donation (in %d day)."] =
			"Chaos Coins podem ser presenteadas %d dias depois da sua última doação (em %d dia).",
		["Chaos Coins can be gifted %d days after your last donation (in %d days)."] =
			"Chaos Coins podem ser presenteadas %d dias depois da sua última doação (em %d dias).",
		["You can gift at most %d Chaos Coins a day (%d left today)."] =
			"Você pode presentear no máximo %d Chaos Coins por dia (restam %d hoje).",
		["Your name plate frames: %s."] = "Suas molduras de nome: %s.",
		["none (Store > Name Plates)"] = "nenhuma (Store > Name Plates)",
		["Name plate frame: %s."] = "Moldura de nome: %s.",
		["your title's own"] = "a do seu título",
		["Thank you for your voluntary donation! You received %d Chaos Coins as a thank-you (%s%s).%s"] =
			"Obrigado pela sua doação voluntária! Você recebeu %d Chaos Coins como agradecimento (%s%s).%s",
		[", first donation bonus included"] = ", bônus de primeira doação incluído",

		-- Store services: tokens, world buffs, the Temple Teleport Scroll, name and vocation change (shop_services.lua)
		["A name must have %d to %d characters."] = "Um nome precisa ter de %d a %d caracteres.",
		["A name may only contain letters and spaces."] = "Um nome só pode ter letras e espaços.",
		["Use single spaces between the words."] = "Use um único espaço entre as palavras.",
		["A name may have at most %d words."] = "Um nome pode ter no máximo %d palavras.",
		["Every word needs at least %d letters."] = "Cada palavra precisa de pelo menos %d letras.",
		["Names may not look like a staff member's."] = "Nomes não podem parecer o de um membro da staff.",
		["A name may not repeat a letter three times in a row."] =
			"Um nome não pode repetir uma letra três vezes seguidas.",
		["That name is not allowed."] = "Esse nome não é permitido.",
		["Choose one of: %s."] = "Escolha um destes: %s.",
		["You have ascended: name the ascended class you want (%s)."] =
			"Você ascendeu: diga a classe ascendida que você quer (%s).",
		[" or "] = " ou ",
		["You already are of that vocation."] = "Você já é dessa vocação.",
		["%s (%s): %s left"] = "%s (%s): faltam %s",
		["+25% experience from monsters for every Eternal character"] =
			"+25% experiência de monstros para todo personagem Eterno",
		["+25% Chaos loot (extra loot rolls and currency drops) for every Eternal character"] =
			"+25% Chaos loot (rolagens extras de loot e drops de moeda) para todo personagem Eterno",
		["+25% skill and magic level training for every Eternal character"] =
			"+25% sobre o treino de skills e nível mágico para todo personagem Eterno",
		["Magic and rare monsters appear 50% more often, everywhere"] =
			"Monstros mágicos e raros aparecem 50% mais vezes, no mundo todo",
		["You cannot use this while you are in combat."] = "Você não pode usar isto em combate.",
		["You cannot use this inside a dungeon."] = "Você não pode usar isto dentro de uma dungeon.",
		["You cannot use this inside the Infinity Tower."] = "Você não pode usar isto dentro da Infinity Tower.",
		["You cannot use this inside the world boss arena."] = "Você não pode usar isto dentro da arena do chefe de mundo.",
		["You cannot use this inside a rift."] = "Você não pode usar isto dentro de um rift.",
		["You cannot use this inside %s."] = "Você não pode usar isto dentro de %s.",
		["name change"] = "troca de nome",
		["vocation change"] = "troca de vocação",
		["You already have an unused %s. Use it first (%s)."] = "Você já tem uma %s sem usar. Use primeiro (%s).",
		["You received a %s. Use it in %s."] = "Você recebeu uma %s. Use em %s.",
		["Your stamina is already full."] = "Sua stamina já está cheia.",
		["Your stamina is full again."] = "Sua stamina está cheia de novo.",
		["You do not have enough room or capacity."] = "Você não tem espaço ou capacidade suficiente.",
		["%s is already active for %s; it can run at most %d minutes. Try again later."] =
			"%s já está ativo por %s; pode durar no máximo %d minutos. Tente de novo mais tarde.",
		["The world buff is at its limit."] = "O world buff está no limite.",
		["%s extended the %s by %d minutes! (%s) %s left. Thank you!"] =
			"%s estendeu o %s por %d minutos! (%s) Faltam %s. Obrigado!",
		["%s activated the %s for everyone: %s for %d minutes! Thank you!"] =
			"%s ativou o %s para todos: %s por %d minutos! Obrigado!",
		["You already have all blessings."] = "Você já tem todas as bênçãos.",
		["The gods bless you: you have all blessings."] = "Os deuses te abençoam: você tem todas as bênçãos.",
		["Leave combat first (no battle sign or protection zone lock)."] =
			"Saia do combate primeiro (sem o sinal de batalha nem o bloqueio de zona de proteção).",
		["You have no unjustified kills or red/black skull to remove."] =
			"Você não tem mortes injustificadas nem skull vermelha/preta para remover.",
		["Your unjustified kills are forgiven and your skull is gone."] =
			"Suas mortes injustificadas foram perdoadas e sua skull sumiu.",
		["Leave combat first."] = "Saia do combate primeiro.",
		["Your character is now female. Your outfits came with you."] =
			"Sua personagem agora é feminina. Seus outfits vieram com você.",
		["Your character is now male. Your outfits came with you."] =
			"Seu personagem agora é masculino. Seus outfits vieram com você.",
		["The passive tree is not available."] = "A árvore passiva não está disponível.",
		["Your passive tree and Paragon track have no allocated points."] =
			"Sua árvore passiva e sua trilha Paragon não têm pontos distribuídos.",
		["Your passive tree and Paragon points were reset. All points are free to spend again."] =
			"Sua árvore passiva e seus pontos Paragon foram zerados. Todos os pontos estão livres de novo.",
		["Something went wrong. Your coins were refunded."] = "Algo deu errado. Suas coins foram devolvidas.",
		["You unlocked %s. %s"] = "Você desbloqueou %s. %s",
		["Mark the items to sell in Hunt > Loot > Auto Seller."] = "Marque os itens para vender em Caça > Saque > Auto Seller.",
		["Set it in the Loot Filter (Hunt > Loot > Loot Filter)."] = "Configure no Loot Filter (Caça > Saque > Loot Filter).",
		["World buff active - %s"] = "World buff ativo - %s",
		["You have an unused name change: System > Services."] =
			"Você tem uma troca de nome sem usar: Sistema > Serviços.",
		["You have an unused vocation change: System > Services."] =
			"Você tem uma troca de vocação sem usar: Sistema > Serviços.",
		["No world buff is active. Anyone can start one in the store (World Buffs)."] =
			"Nenhum world buff está ativo. Qualquer um pode começar um na loja (World Buffs).",
		["Active world buffs:\n%s"] = "World buffs ativos:\n%s",
		["You are exhausted."] = "Você está exausto.",
		["The scroll crumbles to dust."] = "O pergaminho vira pó.",
		["Your scroll has %d use left."] = "Seu pergaminho tem %d uso restante.",
		["Your scroll has %d uses left."] = "Seu pergaminho tem %d usos restantes.",
		["You need a Name Change from the store first."] = "Você precisa de um Name Change da loja primeiro.",
		["Type the new name (3-20 letters, single spaces, in a protection zone, out of combat). You will be logged out and log in with the new name."] =
			"Digite o novo nome (3-20 letras, espaços simples, em zona de proteção, fora de combate). Você será desconectado e entra com o novo nome.",
		["That is already your name."] = "Esse já é o seu nome.",
		["That name is already taken."] = "Esse nome já está em uso.",
		["You cannot change your name in combat."] = "Você não pode trocar de nome em combate.",
		["Go to a protection zone (a temple or a depot) first."] =
			"Vá para uma zona de proteção (um templo ou um depot) primeiro.",
		["Your name is now %s. You will be logged out: log in as %s."] =
			"Seu nome agora é %s. Você será desconectado: entre como %s.",
		["Your name is now %s.\nYou will be logged out now. Log in again with the new name."] =
			"Seu nome agora é %s.\nVocê será desconectado agora. Entre de novo com o novo nome.",
		["You need a Vocation Change from the store first."] = "Você precisa de um Vocation Change da loja primeiro.",
		["Choose one of: %s. %s"] = "Escolha um destes: %s. %s",
		["That vocation does not exist on this server."] = "Essa vocação não existe neste servidor.",
		["That class is locked. Unlock it in the store."] = "Essa classe está bloqueada. Desbloqueie na loja.",
		["%s Your Vocation Change is kept."] = "%s Seu Vocation Change foi mantido.",
		["You cannot change your vocation in combat."] = "Você não pode trocar de vocação em combate.",
		["You are now %s. Health, mana and capacity follow the new vocation; skills and magic level are kept; your passive tree was reset for free. Relog if anything looks stale."] =
			"Agora você é %s. Vida, mana e capacidade seguem a nova vocação; skills e nível mágico ficam; sua árvore passiva foi zerada de graça. Relogue se algo parecer desatualizado.",
		["Your spellbook now lists the spells of your new class. Spells of the old class no longer work: replace them on your action bar, or press Auto setup in the Helper."] =
			"Seu Spellbook agora lista as magias da sua nova classe. As magias da classe antiga não funcionam mais: troque-as na sua barra de ação ou use o Auto setup no Helper.",

		-- New players: the welcome, the kit, the level gifts and the tutorial island (newplayer.lua, newplayer_core.lua, newplayer_tutorial.lua, newplayer_config.lua)
		["Welcome to Cinders of Chaos"] = "Bem-vindo a Cinders of Chaos",
		["Welcome, %s the %s.\n\nYour starter kit is in your backpack. Next steps:\n- Hero > Spellbook (Alt+S): every spell of your class and what it does.\n- The passive tree (top menu, Character): a point every 2 levels past level 8, slower later.\n- Adventure > Bounty Board: daily contracts that pay gold and Orbs of Upheaval.\n- The store (top menu, Economy): temple scrolls, stamina and services.\n- Cinderhold is the main city: the great purple teleport north of its temple leads to the teleport room, a portal to a hunt of every level.\n- The top menu holds every game window: dungeons, the tower, dailies, bank and stash.\n\n%s"] =
			"Bem-vindo, %s, o %s.\n\nSeu kit inicial está na sua mochila. Próximos passos:\n- Herói > Spellbook (Alt+S): todas as magias da sua classe e o que cada uma faz.\n- A árvore passiva (menu do topo, Character): um ponto a cada 2 níveis acima do nível 8, mais devagar depois.\n- Aventura > Bounty Board: contratos diários que pagam ouro e Orbs of Upheaval.\n- A loja (menu do topo, Economy): pergaminhos do templo, stamina e serviços.\n- Cinderhold é a cidade principal: o grande teleporte roxo ao norte do templo leva à sala de teleportes, um portal para uma caçada de cada nível.\n- O menu do topo tem todas as janelas do jogo: dungeons, a torre, as diárias, o banco e o stash.\n\n%s",
		-- the same for the campaign world, where a new character lives in Brenmoor (newplayer_config.lua welcome.campaign)
		["Welcome, %s the %s.\n\nYour starter kit is in your backpack. Next steps:\n- Hero > Spellbook (Alt+S): every spell of your class and what it does.\n- The passive tree (top menu, Character): a point every 2 levels past level 8, slower later.\n- Adventure > Bounty Board: daily contracts that pay gold and Orbs of Upheaval.\n- The store (top menu, Economy): temple scrolls, stamina and services.\n- Brenmoor is your first city: traders and services in its market, the campaign's quests with Warden Ysolde, the hunts a walk away.\n- The top menu holds every game window: dungeons, the tower, dailies, bank and stash.\n\n%s"] =
			"Bem-vindo, %s, o %s.\n\nSeu kit inicial está na sua mochila. Próximos passos:\n- Herói > Spellbook (Alt+S): todas as magias da sua classe e o que cada uma faz.\n- A árvore passiva (menu do topo, Character): um ponto a cada 2 níveis acima do nível 8, mais devagar depois.\n- Aventura > Bounty Board: contratos diários que pagam ouro e Orbs of Upheaval.\n- A loja (menu do topo, Economy): pergaminhos do templo, stamina e serviços.\n- Brenmoor é sua primeira cidade: comerciantes e serviços no mercado, quests da campanha com a Guardiã Ysolde e caçadas a uma caminhada.\n- O menu do topo tem todas as janelas do jogo: dungeons, a torre, as diárias, o banco e o stash.\n\n%s",
		["Welcome to Cinders of Chaos! Your kit is in your backpack. Everything else is in the menu at the top."] =
			"Bem-vindo a Cinders of Chaos! Seu kit está na sua mochila. Todo o resto está no menu do topo.",
		["A gift waits for you at level %s."] = "Um presente espera por você no nível %s.",
		["Gifts wait for you at levels %s and %s."] = "Presentes esperam por você nos níveis %s e %s.",
		["You received the %s starter kit.%s"] = "Você recebeu o kit inicial de %s.%s",
		["Your Thief now fights with a dagger in each hand. You received a second dagger."] =
			"Seu Gatuno agora luta com uma adaga em cada mão. Você recebeu uma segunda adaga.",
		[" Some of it did not fit: it is in your inbox."] = " Parte dele não coube: está na sua caixa de entrada.",
		["Level %d gift: %s.%s"] = "Presente do nível %d: %s.%s",
		["Ok"] = "Ok",
		["Skip tutorial"] = "Pular tutorial",
		["Skip"] = "Pular",
		["Stay"] = "Ficar",
		["Skip the tutorial?"] = "Pular o tutorial?",
		["You leave the island at once and get the rest of your starter kit at the temple of Cinderhold. You cannot come back."] =
			"Você sai da ilha na hora e recebe o resto do seu kit inicial no templo de Cinderhold. Não dá para voltar.",
		["Start tutorial"] = "Começar tutorial",
		["The tutorial island is closed: you start at the temple, at level 8, with your full kit."] =
			"A ilha do tutorial está fechada: você começa no templo, no nível 8, com seu kit completo.",
		["Welcome to Cinders of Chaos! You start in Cinderhold at level 8, wearing your kit. Set up your helper in one click."] =
			"Bem-vindo a Cinders of Chaos! Você começa em Cinderhold no nível 8, usando seu kit. Configure seu helper com um clique.",
		["Welcome to Cinders of Chaos! You start in Brenmoor at level 8, wearing your kit. Set up your helper in one click."] =
			"Bem-vindo a Cinders of Chaos! Você começa em Brenmoor no nível 8, usando seu kit. Configure seu helper com um clique.",
		["Set up your helper in one click: press Auto setup."] = "Configure seu helper com um clique: aperte Configuração automática.",
		["Skip to Cinderhold"] = "Pular para Cinderhold",
		["Welcome to the Isle of First Blood"] = "Bem-vindo à Isle of First Blood",
		["You are wearing your class's starter gear, with your Everfull health and mana potions in your backpack.\n\nFive short stations (5 to 10 minutes, at most %d) teach fighting, spells, the passive tree and orbs. At the end you arrive at the temple of Cinderhold, the main city, with the rest of your kit and gold.\n\nPlayed before? Skip to Cinderhold now: you get the same kit. You can also skip later with the goblin statue beside you or System > Services > Leave Tutorial."] =
			"Você está usando o equipamento inicial da sua classe, com suas poções Everfull de vida e de mana na mochila.\n\nCinco estações curtas (5 a 10 minutos, no máximo %d) ensinam a lutar, as magias, a árvore passiva e os orbs. No fim você chega ao templo de Cinderhold, a cidade principal, com o resto do seu kit e ouro.\n\nJá jogou antes? Pule para Cinderhold agora: você recebe o mesmo kit. Também dá para pular depois com a estátua do goblin ao seu lado ou em Sistema > Serviços > Sair do tutorial.",
		["Tutorial or not? Press Skip to Cinderhold in the window, or use the goblin statue beside you."] =
			"Tutorial ou não? Aperte Pular para Cinderhold na janela, ou use a estátua do goblin ao seu lado.",
		["You are wearing the %s starter gear. Your Everfull potions are in your backpack."] =
			"Você está usando o equipamento inicial de %s. Suas poções Everfull estão na mochila.",
		["Station 1: Moving and fighting"] = "Estação 1: Andar e lutar",
		["Welcome to the Isle of First Blood.\n\nWalk with W, A, S and D, with the arrow keys or by clicking the ground. Attack a creature by clicking it in the battle list or with ctrl + click / right click on it. Keep an eye on your health bar.\n\nTask: kill %d of the rats in this pen. The gate to the east opens when you are done.\n\nExperienced? Use the goblin statue (or System > Services) to take your kit and leave at once."] =
			"Bem-vindo à Isle of First Blood.\n\nAnde com W, A, S e D, com as setas ou clicando no chão. Ataque uma criatura clicando nela na battle list ou com ctrl + clique / clique direito nela. Fique de olho na sua barra de vida.\n\nTarefa: mate %d dos ratos deste cercado. O portão a leste abre quando você terminar.\n\nJá tem experiência? Use a estátua do goblin (ou Sistema > Serviços) para pegar seu kit e sair na hora.",
		["Station 1: kill %d rats in the first pen."] = "Estação 1: mate %d ratos no primeiro cercado.",
		["Station 2: Spells"] = "Estação 2: Magias",
		["Every class has its own spells. Hero > Spellbook in the top menu (Alt+S) lists them with their words, mana, level and what they do.\n\nTask: open your spellbook (Hero > Spellbook)%s"] =
			"Cada classe tem as próprias magias. Herói > Spellbook no menu do topo (Alt+S) lista todas com as palavras, a mana, o nível e o que fazem.\n\nTarefa: abra seu spellbook (Herói > Spellbook)%s",
		["Station 2: open your spellbook%s"] = "Estação 2: abra seu spellbook%s",
		[", then cast %s: say \"%s\" (it heals you)."] = ", depois use %s: diga \"%s\" (ela te cura).",
		[". Your class learns its first spell at level 20 (Shuriken Toss)."] =
			". Sua classe aprende a primeira magia no nível 20 (Shuriken Toss).",
		[" and say \"%s\""] = " e diga \"%s\"",
		["Station 3: The passive tree"] = "Estação 3: A árvore passiva",
		["Every 2 levels past level 8 you get a passive point (slower from level 100). Spend them in the passive tree (top menu, Hero > Passive Tree): start next to the centre and walk outwards. Big nodes are notables; the keystones at the far ends change how your class plays.\n\nTask: you get one free point now. Open the tree, click a node next to the centre and press Apply Plan."] =
			"A cada 2 níveis acima do nível 8 você ganha um ponto passivo (mais devagar a partir do nível 100). Gaste na árvore passiva (menu do topo, Herói > Árvore passiva): comece perto do centro e vá para fora. Nós grandes são notáveis; as keystones nas pontas mudam como sua classe joga.\n\nTarefa: você ganha um ponto grátis agora. Abra a árvore, clique num nó perto do centro e aperte Apply Plan.",
		["Station 3: spend your free passive point (Apply Plan)."] =
			"Estação 3: gaste seu ponto passivo grátis (Apply Plan).",
		["Station 4: Orbs and crafting"] = "Estação 4: Orbes e crafting",
		["Monsters drop orbs. An Orb of Upheaval rerolls the modifiers of an item with a rarity, an Orb of Fate rolls a new rarity, and the other orbs add or remove modifiers.%s\n\nTask: you got an Orb of Upheaval and a Common leather armor. Use the orb on the armor (right click the orb, Use with, then click the armor in your backpack)."] =
			"Monstros soltam orbes. Um Orb of Upheaval rerrola os modificadores de um item com raridade, um Orb of Fate rola uma raridade nova, e os outros orbes adicionam ou removem modificadores.%s\n\nTarefa: você ganhou um Orb of Upheaval e uma leather armor Comum. Use o orbe na armadura (clique direito no orbe, Use with, depois clique na armadura na sua mochila).",
		["Station 4: use the Orb of Upheaval on the leather armor."] =
			"Estação 4: use o Orb of Upheaval na leather armor.",
		[" The crafting bench (Trade > Crafting Bench) shows every orb and what it does."] =
			" A Crafting Bench (Comércio > Crafting Bench) mostra todos os orbes e o que cada um faz.",
		["Station 5: Keystones, bounties and the store"] = "Estação 5: Keystones, bounties e a loja",
		["Keystones are the big nodes at the edge of the passive tree: they change your class (Cleaving Arc, Ricochet, Arcane Echo...). Plan your path towards one.\n\nThe bounty board (Adventure > Bounty Board) gives daily contracts per level band that pay gold and orbs. The store (top menu, Economy) sells cosmetics, stamina and services. Dungeons, the Infinity Tower and the dailies are under Adventure in the top menu.\n\nStep into the forcefield to the east: you get your starter kit and arrive at the temple."] =
			"Keystones são os nós grandes na borda da árvore passiva: elas mudam sua classe (Cleaving Arc, Ricochet, Arcane Echo...). Planeje seu caminho até uma.\n\nO Bounty Board (Aventura > Bounty Board) dá contratos diários por faixa de nível que pagam ouro e orbes. A loja (menu do topo, Economy) vende cosméticos, stamina e serviços. Dungeons, a Infinity Tower e as diárias ficam em Adventure no menu do topo.\n\nEntre no campo de força a leste: você recebe seu kit inicial e chega ao templo.",
		["Station 5: step into the forcefield to leave the island."] =
			"Estação 5: entre no campo de força para sair da ilha.",
		["Station %d done! The gate to the east is open."] = "Estação %d concluída! O portão a leste está aberto.",
		["Step into the forcefield to leave the island."] = "Entre no campo de força para sair da ilha.",
		["Well cast! Now open your spellbook: Hero > Spellbook (Alt+S)."] =
			"Boa magia! Agora abra seu spellbook: Herói > Spellbook (Alt+S).",
		["You received a free passive point."] = "Você recebeu um ponto passivo grátis.",
		["Your time on the tutorial island is up: here is your kit. Everything the island shows is also in the menu at the top."] =
			"Seu tempo na ilha do tutorial acabou: aqui está seu kit. Tudo o que a ilha mostra também está no menu do topo.",
		["You skipped the tutorial."] = "Você pulou o tutorial.",
		["You finished the tutorial. Good hunting!"] = "Você terminou o tutorial. Boa caçada!",
		["Tutorial: %s Use the angel statue to read the lesson again."] =
			"Tutorial: %s Use a estátua do anjo para ler a lição de novo.",
		["Rats killed: %d / %d"] = "Ratos mortos: %d / %d",
		["The island will not let you die: you are healed. Use your potions and spells in the real world!"] =
			"A ilha não deixa você morrer: você foi curado. Use suas poções e magias no mundo real!",
		["Now cast %s: say \"%s\"."] = "Agora use %s: diga \"%s\".",
		["Finish this station first. Use the angel statue to read the lesson again."] =
			"Termine esta estação primeiro. Use a estátua do anjo para ler a lição de novo.",
		["Finish the stations first."] = "Termine as estações primeiro.",
		["You are not in the tutorial."] = "Você não está no tutorial.",

		-- Instance limits: time warnings, busy instances, the waiting line, boss rooms (instance_limits.lua, instance_limits_core.lua)
		["under a minute"] = "menos de um minuto",
		["%s minutes left"] = "faltam %s minutos",
		["1 minute left"] = "falta 1 minuto",
		["1 second left"] = "falta 1 segundo",
		["%s seconds left"] = "faltam %s segundos",
		-- the Infinity Tower has two clocks (O484): each warning says which one it is
		["%s: the whole run ends in %s (%d minute limit). Everyone inside leaves then."] =
			"%s: a corrida inteira termina em %s (limite de %d minutos). Todos lá dentro saem.",
		["Floor %d: %s to clear it."] = "Andar %d: %s para limpar.",
		["Floor %d"] = "Andar %d",
		["Whole run: %s"] = "Corrida inteira: %s",
		["This run lasts at most %d minutes."] = "Esta corrida dura no máximo %d minutos.",
		["All %s are busy."] = "Sem vaga livre em %s.",
		[" One frees up in under a minute."] = " Uma vaga fica livre em menos de um minuto.",
		[" Try again in %s."] = " Tente de novo em %s.",
		[" Try again in a moment."] = " Tente de novo daqui a pouco.",
		[" You are %s in line: you will be told when one is free."] =
			" Você é o %s da fila: vai ser avisado quando uma vaga ficar livre.",
		["instances"] = "instâncias",
		["rifts"] = "rifts",
		["trial chambers"] = "câmaras da provação",
		["halls of the Descent"] = "salões da Descent",
		["guild boss arenas"] = "arenas de guild chefe",
		["tower arenas"] = "arenas da torre",
		["wings of the Sepulchre"] = "alas do Sepulchre",
		["Ascended arenas"] = "arenas Ascended",
		["%s: %s. Everyone inside is sent out when the time runs out."] =
			"%s: %s. Todos lá dentro saem quando o tempo acabar.",
		["Instance"] = "Instância",
		["Arena"] = "Arena",
		["Battleground"] = "Battleground",
		["Infinity Tower"] = "Infinity Tower",
		["Guild siege"] = "Guild siege",
		["Tutorial"] = "Tutorial",
		["A place in %s is free now. Go ahead before someone else takes it."] =
			"Abriu uma vaga: %s. Vá antes que outra pessoa pegue.",
		["the instance"] = "a instância",
		["the ascension trial rooms"] = "as salas da provação de ascensão",
		["the Ember Descent"] = "a Ember Descent",
		["the guild boss arenas"] = "as arenas de guild chefe",
		["the Infinity Tower"] = "a Infinity Tower",
		["the rifts"] = "os rifts",
		["the trial chambers"] = "as câmaras da provação",
		["the Ascended arenas"] = "as arenas Ascended",
		["Your turn"] = "Sua vez",
		["Your run is still going: %s left."] = "Sua run continua: faltam %s.",
		["A group is fighting in there. The room frees up in %s at the latest."] =
			"Um grupo está lutando lá dentro. A sala fica livre em no máximo %s.",
		["%s: you have %s. Then everyone in the room is sent out."] =
			"%s: vocês têm %s. Depois todos na sala são mandados para fora.",
		["Time is up: you were sent out of the boss room."] =
			"O tempo acabou: você foi mandado para fora da sala do chefe.",
		["A gamemaster closed the boss room."] = "Um gamemaster fechou a sala do chefe.",
		["The boss room closes."] = "A sala do chefe se fecha.",
		["The boss room closes for a restart."] = "A sala do chefe se fecha para um reinício.",
		["The boss room you were in has closed: you are at its exit."] =
			"A sala do chefe em que você estava fechou: você está na saída dela.",
		["Stand on the tile in front of the lever to pull it (your group on the tiles behind you)."] =
			"Fique no piso em frente à alavanca para puxá-la (seu grupo nos pisos atrás de você).",
		["You are not in a boss room."] = "Você não está em uma sala de chefe.",
		["You cannot leave the boss room while you are in a fight."] =
			"Você não pode sair da sala do chefe enquanto está em combate.",
		["You can leave the boss room again in %d s."] = "Você pode sair da sala do chefe de novo em %d s.",
		["You left the boss room."] = "Você saiu da sala do chefe.",
		-- Waystone tiers (waystone_tiers.lua)
		["%s is shielded: fight it next to its pillar for full damage."] =
			"%s está protegido: lute ao lado do pilar dele para causar dano total.",

		-- The ascension quest and the Ascendant Oracle (ascension_quest.lua, ascension_quest_core.lua, ascension_quest_config.lua, npc/scripts/ascendant_oracle.lua)
		["Hello, |PLAYERNAME|. I turn your class into its stronger form at level 100. Say {ascension} to begin or to hear your next step."] =
			"Olá, |PLAYERNAME|. Eu levo a sua classe à forma mais forte no nível 100. Diga {ascensão} para começar ou ouvir o próximo passo.",
		["Walk carefully, |PLAYERNAME|. The road remembers."] = "Ande com cuidado, |PLAYERNAME|. A estrada se lembra.",
		["The veil closes."] = "O véu se fecha.",
		["The old rites of promotion are broken; no king or guild can grant what must be earned. At level %d, walk the road of {ascension} with me."] =
			"Os velhos ritos de promoção estão quebrados; nenhum rei ou guilda pode conceder o que precisa ser conquistado. No nível %d, percorra comigo a estrada da {ascension}.",
		["The veil is closed for now. Come back later."] = "O véu está fechado por enquanto. Volte mais tarde.",
		["You hear it too, then: the Calling. %s"] = "Então você também ouve: o Chamado. %s",
		["Before you choose, prove that you are worth a road at all. %s"] =
			"Antes de escolher, prove que você merece alguma estrada. %s",
		["When your strength is proven, I will open the {trial} for you. Ask me about your {ascension} at any time."] =
			"Quando sua força estiver provada, eu abro o {trial} para você. Pergunte sobre sua {ascension} quando quiser.",
		[" Only beasts of level %d and above are worthy of you."] = " Só feras de nível %d ou mais são dignas de você.",
		["You are still bleeding from your last attempt. Return in %s."] =
			"Você ainda sangra da última tentativa. Volte em %s.",
		["Your strength is proven. Beyond the veil waits the %s. %s Step through when you are ready."] =
			"Sua força está provada. Além do véu espera o %s. %s Atravesse quando estiver pronto.",
		["So you have chosen. Confirm it, and it is done."] = "Então você escolheu. Confirme, e está feito.",
		["The Trial is behind you. Now choose. %s"] = "O Trial ficou para trás. Agora escolha. %s",
		["Your path holds no ascension, wanderer."] = "Seu caminho não tem ascensão, andarilho.",
		["You have ascended already. Your path is chosen; only the store's Vocation Change can alter it."] =
			"Você já ascendeu. Seu caminho está escolhido; só o Vocation Change da loja pode mudá-lo.",
		["You are not ready. Return when you have reached level %d."] =
			"Você não está pronto. Volte quando chegar ao nível %d.",
		["You have not passed the Trial yet."] = "Você ainda não passou no Trial.",
		["Choose: %s."] = "Escolha: %s.",
		["the %s"] = "o %s",
		["%s ({%s})."] = "%s ({%s}).",
		["The other is %s ({%s})."] = "O outro é %s ({%s}).",
		["Two roads rise from the %s. One is %s"] = "Duas estradas partem do %s. Uma é %s",
		["Prove your strength: slay rare and legendary beasts that are worthy of your level. A rare one counts %d, a legendary one %d. You have %d of %d."] =
			"Prove sua força: mate feras raras e lendárias dignas do seu nível. Uma rara vale %d, uma lendária %d. Você tem %d de %d.",
		["The Trial is closed to you until your strength is proven."] =
			"O Trial está fechado para você até sua força ser provada.",
		["You have passed the Trial already."] = "Você já passou no Trial.",
		["You are in a trial already."] = "Você já está em uma provação.",
		["The Trial rejects you for now. Return in %s."] = "O Trial te rejeita por enquanto. Volte em %s.",
		["1 minute"] = "1 minuto",
		["%d minutes"] = "%d minutos",
		["1 second"] = "1 segundo",
		["%d seconds"] = "%d segundos",
		["Ascension is earned, not claimed. Speak with the %s in the teleport room's market."] =
			"A ascensão é conquistada, não reivindicada. Fale com o %s no mercado da sala de teleportes.",
		["The %s waits beyond the veil. You go alone; you have %d seconds to break it.\n\n%s\n\nIf you fall, the Oracle pulls you back unharmed: no experience, no items lost. You may try again after %s."] =
			"O %s espera além do véu. Você vai sozinho; tem %d segundos para derrotá-lo.\n\n%s\n\nSe você cair, o Oracle te puxa de volta ileso: sem perder experiência nem itens. Você pode tentar de novo depois de %s.",
		["The Trial of Ascension"] = "O Trial of Ascension",
		["Enter"] = "Entrar",
		["Not yet"] = "Ainda não",
		["Choose the path you will walk. The choice is final; only the store's Vocation Change can alter it.\n\n%s"] =
			"Escolha o caminho que você vai seguir. A escolha é definitiva; só o Vocation Change da loja pode mudá-la.\n\n%s",
		["The Choice"] = "A Escolha",
		["Choose"] = "Escolher",
		["You will walk the path of %s.\n\nThis is final. Ascend?"] =
			"Você vai seguir o caminho de %s.\n\nIsto é definitivo. Ascender?",
		["Ascend as %s?"] = "Ascender como %s?",
		["Ascend"] = "Ascender",
		["Cancel"] = "Cancelar",
		["the Juggernaut, an unbreakable wall: taunts, damage reduction, a shield that blocks and reflects"] =
			"o Juggernaut, uma muralha inquebrável: provocações, redução de dano, um escudo que bloqueia e reflete",
		["the Berserker, two-handed fury: cleaving blows and a rage that grows as your blood runs out"] =
			"o Berserker, fúria de duas mãos: golpes que cortam em área e uma raiva que cresce conforme seu sangue se esvai",
		["the Deadeye, the single perfect shot: crossbows, marks and critical strikes"] =
			"o Deadeye, o tiro único e perfeito: bestas, marcas e acertos críticos",
		["the Beastmaster, never alone: beasts that fight beside you and arrows that splash"] =
			"o Beastmaster, nunca sozinho: feras que lutam ao seu lado e flechas que atingem em área",
		["the Elementalist, master of ruin: fire, ice and energy woven into great storms"] =
			"o Elementalist, mestre da ruína: fogo, gelo e energia tecidos em grandes tempestades",
		["the Illusionist, the hidden hand: strength for your allies, weakness for your foes, some healing"] =
			"o Illusionist, a mão oculta: força para os aliados, fraqueza para os inimigos, um pouco de cura",
		["the Ninja, two blades in the dark: very fast strikes and the shadow step"] =
			"o Ninja, duas lâminas no escuro: golpes muito rápidos e o passo das sombras",
		["the Samurai, one blade, one breath: slow heavy strikes, parries and counters"] =
			"o Samurai, uma lâmina, um fôlego: golpes lentos e pesados, aparadas e contra-ataques",
		["the Shadowfist, the killing touch: pressure points, flurries and chi spent in one burst"] =
			"o Shadowfist, o toque mortal: pontos de pressão, rajadas e chi gasto de uma vez",
		["the Iron Sage, the mountain that guards: chi wards on allies, stuns, the Mantra of Stone"] =
			"o Iron Sage, a montanha que protege: proteções de chi nos aliados, atordoamentos, o Mantra of Stone",
		["the Lich, the slow death: curses, life drain and corpses that burst"] =
			"o Lich, a morte lenta: maldições, dreno de vida e cadáveres que explodem",
		["the Bone Lord, master of the army: more skeletons, the Bone Golem, sacrifices"] =
			"o Bone Lord, mestre do exército: mais esqueletos, o Bone Golem, sacrifícios",
		["the Inquisitor, the burning judgement: holy fire on every foe around you"] =
			"o Inquisitor, o julgamento em chamas: fogo sagrado em todo inimigo ao seu redor",
		["the Sentinel, the shield of the faithful: a stronger aura, taunts and Lay on Hands"] =
			"o Sentinel, o escudo dos fiéis: uma aura mais forte, provocações e Lay on Hands",
		["It crushes those who stand their ground too long. Keep moving."] =
			"Ele esmaga quem fica parado tempo demais. Continue se movendo.",
		["Its hounds come in packs; a hunter who stands still becomes prey."] =
			"Seus cães vêm em matilha; um caçador parado vira presa.",
		["The ground under you will burn with runes. Read the marks and step aside."] =
			"O chão sob você vai arder com runas. Leia as marcas e saia de lado.",
		["Shadows do not stay still, and neither may you."] =
			"Sombras não ficam paradas, e você também não pode ficar.",
		["Stillness is the lesson it teaches the hard way: keep your feet moving."] =
			"Ficar parado é a lição que ele ensina do jeito difícil: mantenha os pés em movimento.",
		["It raises the dead around it. Break them before they bury you."] =
			"Ele ergue os mortos ao redor. Quebre-os antes que eles te enterrem.",
		["Its light burns where it falls, and it grows fierce as it fades."] =
			"Sua luz queima onde cai, e ele fica mais feroz conforme enfraquece.",
		["Keep moving and break what it calls."] = "Continue se movendo e quebre o que ele invoca.",
		["That is no ascended class."] = "Essa não é uma classe ascendida.",
		["You cannot ascend in combat."] = "Você não pode ascender em combate.",
		["Ascend before the %s."] = "Ascenda diante do %s.",
		["You have ascended: you are now %s. The choice is final; only the store's Vocation Change can undo it."] =
			"Você ascendeu: agora você é %s. A escolha é definitiva; só o Vocation Change da loja pode desfazê-la.",
		["You have ascended: %s."] = "Você ascendeu: %s.",
		["Proof of Strength: complete. Return to the %s and ask for the trial."] =
			"Proof of Strength: completa. Volte ao %s e peça a provação.",
		["Proof of Strength complete: the Trial awaits."] = "Proof of Strength completa: o Trial espera.",
		-- Ascension tracker (ascension_tracker_core.lua)
		["Hear the Calling of the Ascendant Oracle"] = "Ouça o Chamado do Ascendant Oracle",
		["Slay rare and legendary beasts of level %d or higher"] = "Derrote feras raras e lendárias de nível %d ou mais",
		["Win the Ascension Trial"] = "Vença a Prova de Ascensão",
		["Choose your ascended class"] = "Escolha sua classe ascendida",
		["Proof of Strength: %d / %d."] = "Proof of Strength: %d / %d.",
		["The %s falls. You have passed the Trial. The Oracle calls you back in %d seconds: make your choice."] =
			"O %s cai. Você passou no Trial. O Oracle te chama de volta em %d segundos: faça sua escolha.",
		["Trial passed: return to the Oracle and make your choice."] =
			"Trial vencido: volte ao Oracle e faça sua escolha.",
		["%s Nothing is lost. You may try again in %s."] = "%s Nada foi perdido. Você pode tentar de novo em %s.",
		["You have failed the Trial."] = "Você falhou no Trial.",
		["Trial failed: try again in %s."] = "Trial perdido: tente de novo em %s.",
		["The Trial could not begin. Nothing is lost."] = "O Trial não pôde começar. Nada foi perdido.",
		["A gamemaster closed the Trial. Nothing is lost."] = "Um gamemaster fechou o Trial. Nada foi perdido.",
		["The guardian did not answer the call. Nothing is lost; please tell the staff."] =
			"O guardião não atendeu ao chamado. Nada foi perdido; avise a staff.",
		["You left the Trial."] = "Você saiu do Trial.",
		["Time is up: the %s still stands."] = "O tempo acabou: o %s continua de pé.",
		["You have fallen in the Trial. The Oracle pulls you back."] = "Você caiu no Trial. O Oracle te puxa de volta.",
		["The %s awakens. %s"] = "O %s desperta. %s",
		["The %s calls for aid!"] = "O %s chama reforços!",
		["Trial: %d seconds left."] = "Trial: faltam %d segundos.",
		["The ground trembles under you. Move!"] = "O chão treme sob você. Mexa-se!",
		["You cannot enter the Trial in combat."] = "Você não pode entrar no Trial em combate.",
		["The Trial is entered at the %s."] = "Entra-se no Trial pelo %s.",
		["Every trial chamber is in use. Try again in a moment."] =
			"Todas as câmaras da provação estão em uso. Tente de novo daqui a pouco.",
		["The trial chambers cannot be opened. Please tell the staff."] =
			"As câmaras da provação não podem ser abertas. Avise a staff.",
		["The Trial of Ascension: the %s comes in %d seconds. You have %d seconds to defeat it."] =
			"Trial of Ascension: o %s chega em %d segundos. Você tem %d segundos para derrotá-lo.",
		["The Oracle waits. Say 'choice' when you are ready."] =
			"O Oracle espera. Diga 'choice' quando estiver pronto.",
		["That path is not yours to walk."] = "Esse caminho não é seu.",
		["Ascension: %s"] = "Ascensão: %s",
		["not begun. Speak with the %s in the teleport room's market."] = "não começou. Fale com o %s no mercado da sala de teleportes.",
		["Proof of Strength, %d / %d (rare and legendary monsters of level %d+)."] =
			"Proof of Strength, %d / %d (monstros raros e lendários de nível %d+).",
		["the Trial. Ask the %s for the trial."] = "o Trial. Peça a provação ao %s.",
		["the Choice. Tell the %s your choice."] = "a Escolha. Diga sua escolha ao %s.",
		["complete."] = "completa.",
		[" You may try again in %s."] = " Você pode tentar de novo em %s.",

		-- NPCs: XML greet / farewell / walk away / trade lines and dialogue (data/npc/*.xml, data/npc/scripts/*.lua; {keywords} stay English)
		["Hello, |PLAYERNAME|. I buy almost everything you bring from a hunt. Say {trade} to sell, or {appraise} to hear what your bags are worth. I do not buy uniques."] =
			"Olá, |PLAYERNAME|. Eu compro quase tudo que você traz da caçada. Diga {troca} para vender, ou {avaliar} para saber quanto valem suas bolsas. Itens únicos eu não compro.",
		["Bring me more, |PLAYERNAME|."] = "Traga mais, |PLAYERNAME|.",
		["Your loss."] = "Azar o seu.",
		["Only what you carry is listed. A rare copy pays its own price, whatever the list says."] =
			"Só aparece o que você carrega. Uma cópia rara paga o próprio preço, diga a lista o que disser.",
		["You carry nothing I buy. Coins, orbs, keys, quest items and store items stay with you; ores, herbs, hides and fish go to the Material Broker."] =
			"Você não carrega nada que eu compre. Moedas, orbes, chaves, itens de quest e itens da loja ficam com você; minérios, ervas, couros e peixes vão para o Material Broker.",
		["Kept %d item with a rarity: the Loot Buyer pays more for it."] = "Guardei %d item com raridade: o Loot Buyer paga mais por ele.",
		["Kept %d items with a rarity: the Loot Buyer pays more for them."] = "Guardei %d itens com raridade: o Loot Buyer paga mais por eles.",
		["Kept %d unique item: salvage it or sell it on the market."] = "Guardei %d item único: faça salvage ou venda no market.",
		["Kept %d unique items: salvage them or sell them on the market."] = "Guardei %d itens únicos: faça salvage ou venda no market.",
		["Sold %dx %s for %s gold."] = "Vendeu %dx %s por %s de ouro.",
		["Kept %d copy: locked, a unique (salvage it or sell it on the market) or a container that is not empty."] =
			"Guardou %d cópia: travada, um único (faça salvage ou venda no market) ou um recipiente que não está vazio.",
		["Kept %d copies: locked, a unique (salvage it or sell it on the market) or a container that is not empty."] =
			"Guardou %d cópias: travadas, únicos (faça salvage ou venda no market) ou recipientes que não estão vazios.",
		["You do not have this item."] = "Você não tem este item.",
		["Nothing in your bags that I buy."] = "Nada nas suas bolsas que eu compre.",
		["Loot Buyer: %s. Everything I buy in your bags: %s gold (locked items and uniques left out)."] =
			"Loot Buyer: %s. Tudo o que eu compro nas suas bolsas: %s de ouro (itens travados e únicos ficam de fora).",
		["All of it together: %s gold. The list is in your server log."] =
			"Tudo junto: %s de ouro. A lista está no seu server log.",
		["A unique? Keep it, salvage it or sell it on the market. I will not put a price on a thing like that."] =
			"Um único? Guarde, faça salvage ou venda no market. Eu não ponho preço numa coisa dessas.",
		["Orbs, coins, keys, tokens and shards are worth more to you than to me: trade orbs at the Orb Exchange."] =
			"Orbes, moedas, chaves, tokens e fragmentos valem mais para você do que para mim: troque orbes no Orb Exchange.",
		["The Material Broker pays better for what you gather; I leave those to him."] =
			"O Material Broker paga melhor pelo que você coleta; deixo isso com ele.",
		["A plain piece pays the listed price. Uncommon pays half again, magic three times, rare six, legendary twelve, divine twenty-four; each item level adds half a percent."] =
			"Uma peça comum paga o preço da lista. Incomum paga uma vez e meia, mágica três vezes, rara seis, lendária doze, divina vinte e quatro; cada nível do item soma meio por cento.",
		["Hello, |PLAYERNAME|. I buy ore, herbs, hides and fish, and sell the tools to gather them. Say {sell} to sell, {demand} for this week's best prices, {trade} for the tools, or {cargo} to carry goods to another city."] =
			"Olá, |PLAYERNAME|. Eu compro minério, ervas, couros e peixes, e vendo as ferramentas para coletar. Diga {vender} para vender, {demanda} para os melhores preços da semana, {troca} para as ferramentas, ou {carga} para levar mercadoria a outra cidade.",
		["Come back with full bags, |PLAYERNAME|."] = "Volte com as bolsas cheias, |PLAYERNAME|.",
		["Hm. Another time."] = "Hm. Outra hora.",
		["Picks, sickles, knives and rods. Sell me what you gather with them: ask to {sell}."] =
			"Picaretas, foices, facas e varas. Venda para mim o que você coleta com elas: peça para {vender}.",
		["Show me what you have. My prices change every week, and I only take so much of one thing a day: see the ledger (Trade > Professions)."] =
			"Mostre o que você tem. Meus preços mudam toda semana, e eu só aceito certa quantidade de cada coisa por dia: veja o registro (Comércio > Profissões).",
		["A pick for the veins, a sickle for the herbs, an obsidian knife for hides and a rod for the water. Ask me to {trade}."] =
			"Uma picareta para os veios, uma foice para as ervas, uma faca de obsidiana para os couros e uma vara para a água. Peça uma {troca}.",
		["Hello, |PLAYERNAME|. I sell sealed gear for gold: you pick the kind, luck picks the rarity. Say {gamble} to buy, {odds} for the chances, or {crates} to hear when new ones come."] =
			"Olá, |PLAYERNAME|. Eu vendo equipamento lacrado por ouro: você escolhe o tipo, a sorte escolhe a raridade. Diga {apostar} para comprar, {chances} para ver as chances, ou {caixas} para saber quando chegam novas.",
		["Luck is a fickle ember, |PLAYERNAME|."] = "A sorte é uma brasa inconstante, |PLAYERNAME|.",
		["The crates will wait. They always do."] = "As caixas vão esperar. Sempre esperam.",
		["Pick a crate. You see the make and the craft, never the luck inside. That you pay to learn."] =
			"Escolha uma caixa. Você vê o modelo e o trabalho, nunca a sorte lá dentro. Isso você paga para descobrir.",
		["Every crate holds something touched by Chaos, never plain iron. Most are modest. One in twenty-five is Legendary or better, no more than the beasts give. The window lists the odds; I hide nothing but the crate."] =
			"Toda caixa guarda algo tocado pelo Chaos, nunca ferro comum. A maioria é modesta. Uma em vinte e cinco é Lendária ou melhor, não mais do que as feras dão. A janela mostra as chances; eu só escondo a caixa.",
		["New crates every %d hours, on the mark: midnight, four, eight and so on, by the temple bell. For a price I fetch fresh ones sooner."] =
			"Caixas novas a cada %d horas, na hora cheia: meia-noite, quatro, oito e assim por diante, pelo sino do templo. Por um preço eu trago novas antes.",
		["Mordecai Ashwager. I sell what the Chaos left sealed. Ask me to {gamble}."] =
			"Mordecai Ashwager. Eu vendo o que o Chaos deixou lacrado. Peça para {gamble}.",
		["Hello, |PLAYERNAME|. I speak for The Veiled Choir. Say {contracts} for paid hunts, {quartermaster} for the shop you open with our tokens, or {lore} to hear who we are."] =
			"Olá, |PLAYERNAME|. Eu falo por The Veiled Choir. Diga {contratos} para caçadas pagas, {loja} para comprar com as nossas fichas, ou {história} para saber quem somos.",
		["The song goes with you, |PLAYERNAME|."] = "A canção vai com você, |PLAYERNAME|.",
		["The veil falls."] = "O véu cai.",
		["Hello, |PLAYERNAME|. I speak for The Thornbound Circle. Say {contracts} for paid hunts, {quartermaster} for the shop you open with our tokens, or {lore} to hear who we are."] =
			"Olá, |PLAYERNAME|. Eu falo por The Thornbound Circle. Diga {contratos} para caçadas pagas, {loja} para comprar com as nossas fichas, ou {história} para saber quem somos.",
		["Walk lightly, |PLAYERNAME|."] = "Pise leve, |PLAYERNAME|.",
		["The leaves close."] = "As folhas se fecham.",
		["Hello, |PLAYERNAME|. I speak for The Cinderforge Compact. Say {contracts} for paid hunts, {quartermaster} for the shop you open with our tokens, or {lore} to hear who we are."] =
			"Olá, |PLAYERNAME|. Eu falo por The Cinderforge Compact. Diga {contratos} para caçadas pagas, {loja} para comprar com as nossas fichas, ou {história} para saber quem somos.",
		["Steel holds, |PLAYERNAME|."] = "O aço aguenta, |PLAYERNAME|.",
		["Back to the anvil, then."] = "De volta à bigorna, então.",
		["Hello, |PLAYERNAME|. I give the quests of the main story. Say {quest} to hear yours, {contracts} for paid hunts, {quartermaster} for the shop you open with our tokens, or {lore} to hear who we are."] =
			"Olá, |PLAYERNAME|. Eu dou as quests da história principal. Diga {quest} para ouvir a sua, {contratos} para caçadas pagas, {loja} para comprar com as nossas fichas, ou {história} para saber quem somos.",
		["Keep your torch lit, |PLAYERNAME|."] = "Mantenha sua tocha acesa, |PLAYERNAME|.",
		["The bell tolls on."] = "O sino continua a tocar.",
		["Here is what %s asks, and what it gives. Your contracts, your standing and my stores are in the ledger. Bring %s and deliveries to me."] =
			"Eis o que %s pede, e o que dá. Seus contratos, sua reputação e meu estoque estão no registro. Traga %s e as entregas para mim.",
		["Every favour you do %s is a favour we remember, and the same is true the other way. Choose, or work twice as hard."] =
			"Todo favor que você faz para %s é um favor que lembramos, e o contrário também vale. Escolha, ou trabalhe em dobro.",
		["Pyre-wardens who burn what will not stay dead. Since the Cinders fell, their bells ring at every grave that stirs, and they ring for the rifts too."] =
			"Guardiões das piras que queimam o que não fica morto. Desde que as Cinders caíram, seus sinos tocam a cada túmulo que se mexe, e tocam pelos rifts também.",
		["Smiths and sellswords sworn to the obsidian forges. They pay in steel for whatever others fear to dig up, and they fear nothing that burns."] =
			"Ferreiros e mercenários jurados às forjas de obsidiana. Pagam em aço por tudo o que os outros temem desenterrar, e não temem nada que queima.",
		["Seers who listen at the rifts and sing back. What answers, they bargain with. The Vigil calls it heresy; the Choir calls it knowledge."] =
			"Videntes que escutam os rifts e cantam de volta. Com o que responde, eles negociam. A Vigil chama isso de heresia; o Choir chama de conhecimento.",
		["Wardens of root and rot. They cut the blight out of the Forsaken Sanctum before it reaches the fields, and they hate the furnaces that eat their forests."] =
			"Guardiões da raiz e da podridão. Cortam a praga do Forsaken Sanctum antes que ela chegue aos campos, e odeiam as fornalhas que devoram suas florestas.",
		["Hello, |PLAYERNAME|. I keep the trials of your class: each one you win gives special points of the passive tree. Say {trials} to pick a difficulty."] =
			"Olá, |PLAYERNAME|. Eu guardo as provas da sua classe: cada uma que você vence dá pontos especiais da árvore passiva. Diga {provas} para escolher a dificuldade.",
		["May the trials find you ready, |PLAYERNAME|."] = "Que os trials te encontrem pronto, |PLAYERNAME|.",
		["The doors close."] = "As portas se fecham.",
		["The doors are closed to you for now."] = "As portas estão fechadas para você por enquanto.",
		["Choose your difficulty. Each cleared difficulty opens a pair of special nodes for your vocation."] =
			"Escolha sua dificuldade. Cada dificuldade vencida abre um par de nós especiais para a sua vocação.",
		[" (cleared)"] = " (vencido)",
		["%s: level %d, %d minutes, %d lives%s"] = "%s: nível %d, %d minutos, %d vidas%s",
		["%s\n\n%s\n\nYou go alone. A fall costs a life, not your experience or items; nothing is lost if you fail. The first clear of each difficulty opens a pair of special nodes for your vocation (choose them in the passive tree window, Trials).\n\n%s"] =
			"%s\n\n%s\n\nVocê vai sozinho. Uma queda custa uma vida, não sua experiência nem seus itens; nada é perdido se você falhar. A primeira vitória em cada dificuldade abre um par de nós especiais para a sua vocação (escolha na janela da árvore passiva, Trials).\n\n%s",
		["Trial of the %s"] = "Trial do %s",
		["Hello, |PLAYERNAME|. I sell rare goods, one of each per person, and leave in a few minutes. Say {trade} to see them."] =
			"Olá, |PLAYERNAME|. Eu vendo coisas raras, uma de cada por pessoa, e vou embora em poucos minutos. Diga {troca} para ver.",
		["May the shards spare you, |PLAYERNAME|."] = "Que os fragmentos te poupem, |PLAYERNAME|.",
		["Your loss, wanderer."] = "Azar o seu, andarilho.",
		["Orbs and oddities, found where the world bleeds. One of each per customer, and be quick."] =
			"Orbes e curiosidades, achados onde o mundo sangra. Um de cada por cliente, e seja rápido.",
		["Season characters gain nothing from a %s, so I will not sell you one."] =
			"Personagens de temporada não ganham nada com um %s, então não vou te vender um.",
		["Season characters cannot buy a %s."] = "Personagens de temporada não podem comprar um %s.",
		["One of each per customer, friend. I have only so much to go around."] =
			"Um de cada por cliente, amigo. Não tenho tanto assim pra todo mundo.",
		["You already bought that from me here. I move on in %d minutes; find me again then."] =
			"Você já comprou isso de mim aqui. Eu sigo viagem em %d minutos; me ache de novo depois.",
		["Ask me for a {trade}; one of each per customer."] = "Peça uma {troca}; um de cada por cliente.",
		["Write what you saw, |PLAYERNAME|. Ink outlasts us."] =
			"Escreva o que você viu, |PLAYERNAME|. A tinta dura mais que nós.",
		["Another page left blank."] = "Mais uma página deixada em branco.",

		-- The Vocation Trials (trials.lua, trials_core.lua, trials_config.lua stories)
		["That is not a choice of your trial nodes."] = "Essa não é uma escolha dos seus nós da provação.",
		["Locked: clear your trial on %s first."] = "Bloqueado: vença seu trial no %s primeiro.",
		["a higher difficulty"] = "uma dificuldade maior",
		["Nothing is chosen there."] = "Nada está escolhido aí.",
		["You already hold that node."] = "Você já tem esse nó.",
		["Changing a held node costs a Trial Token. Clear a trial you have already cleared to earn one."] =
			"Trocar um nó escolhido custa um Trial Token. Vença de novo uma provação que você já venceu para ganhar um.",
		["That difficulty does not exist."] = "Essa dificuldade não existe.",
		["Clear the trial on %s first."] = "Vença a provação no %s primeiro.",
		["%s needs level %d."] = "%s precisa do nível %d.",
		["The trial is still closed to you for %d seconds."] = "O trial ainda está fechado para você por %d segundos.",
		["Vocation Trials"] = "Vocation Trials",
		["The Vocation Trials are closed."] = "Os Vocation Trials estão fechados.",
		["Your vocation has no trial."] = "Sua vocação não tem trial.",
		["You cannot change your nodes during a trial."] = "Você não pode trocar seus nós durante uma provação.",
		["You cannot change a held node in combat."] = "Você não pode trocar um nó escolhido em combate.",
		["You need a Trial Token."] = "Você precisa de um Trial Token.",
		["Changing a node costs %d gold coins and a Trial Token."] =
			"Trocar um nó custa %d moedas de ouro e um Trial Token.",
		["The choice was given up."] = "A escolha foi desfeita.",
		["The choice was given up (1 Trial Token and %d gold coins)."] =
			"A escolha foi desfeita (1 Trial Token e %d moedas de ouro).",
		["%s is yours."] = "%s é seu.",
		["%s is yours (1 Trial Token and %d gold coins)."] = "%s é seu (1 Trial Token e %d moedas de ouro).",
		-- O871 phase 2: the Trial Tokens are Conquest Tokens (currency_merge_config.lua trial_tokens)
		["Changing a held node costs %d Conquest Tokens. Clear a trial you have already cleared to earn them."] =
			"Trocar um nó escolhido custa %d Conquest Tokens. Vença de novo uma provação que você já venceu para ganhá-los.",
		["Changing a node costs %d gold coins and %d Conquest Tokens."] =
			"Trocar um nó custa %d moedas de ouro e %d Conquest Tokens.",
		["The choice was given up (%d Conquest Tokens and %d gold coins)."] =
			"A escolha foi desfeita (%d Conquest Tokens e %d moedas de ouro).",
		["%s is yours (%d Conquest Tokens and %d gold coins)."] = "%s é seu (%d Conquest Tokens e %d moedas de ouro).",
		["Cleared again: +%d Conquest Tokens."] = "Vencido de novo: +%d Conquest Tokens.",
		["Cleared again: today's Conquest Token limit for trial repeats is reached."] =
			"Vencido de novo: o limite de hoje de Conquest Tokens por trial repetido foi atingido.",
		["The weekly repeat rewards are used up; the Conquest Tokens are yours."] =
			"As recompensas semanais de repetição acabaram; os Conquest Tokens são seus.",
		["The weekly repeat rewards are used up."] = "As recompensas semanais de repetição acabaram.",
		["Trial Tokens are Conquest Tokens now (/conquest)."] = "Trial Tokens agora são Conquest Tokens (/conquest).",
		["Wave %d of %d."] = "Onda %d de %d.",
		["The seals burn. Break them in the order the Keeper names, standing on each until it gives."] =
			"Os selos ardem. Quebre-os na ordem que o Keeper disser, ficando sobre cada um até ele ceder.",
		["Marked targets come one after another. Kill each before it slips away."] =
			"Alvos marcados vêm um depois do outro. Mate cada um antes que escape.",
		["%s awakens. %s"] = "%s desperta. %s",
		["%s calls for aid!"] = "%s chama reforços!",
		["The fire gathers! Stand next to a sanctuary light."] =
			"O fogo se junta! Fique ao lado de uma luz do santuário.",
		["The %s seal breaks."] = "O selo de %s se quebra.",
		["fire"] = "fogo",
		["ice"] = "gelo",
		["energy"] = "energia",
		["earth"] = "terra",
		["FIRE"] = "FOGO",
		["ICE"] = "GELO",
		["ENERGY"] = "ENERGIA",
		["EARTH"] = "TERRA",
		["The wrong seal rebukes you!"] = "O selo errado te castiga!",
		["The mark got away! %d seconds are lost."] = "A marca escapou! %d segundos foram perdidos.",
		["First clear on %s: the %s pair of nodes opens (%s or %s)."] =
			"Primeira vitória no %s: o %s par de nós se abre (%s ou %s).",
		["first"] = "primeiro",
		["second"] = "segundo",
		["third"] = "terceiro",
		["Cleared again: +%s Trial Token."] = "Vencido de novo: +%s Trial Token.",
		["Cleared again: +%s Trial Tokens."] = "Vencido de novo: +%s Trial Tokens.",
		["%d gold coins to your bank, %d Orb(s) of Upheaval, %d Orb(s) of Fate%s."] =
			"%d moedas de ouro no seu banco, %d Orb(s) of Upheaval, %d Orb(s) of Fate%s.",
		[" (some in your inbox)"] = " (parte na sua caixa de entrada)",
		["The weekly repeat rewards are used up; the token is yours."] =
			"As recompensas semanais de repetição acabaram; o token é seu.",
		["The trial could not begin. Nothing is lost."] = "O trial não pôde começar. Nada foi perdido.",
		["%s Nothing is lost."] = "%s Nada foi perdido.",
		["You have failed the trial."] = "Você falhou na provação.",
		["A gamemaster closed the trial."] = "Um gamemaster fechou a provação.",
		["You left the trial."] = "Você saiu da provação.",
		["Time is up: the trial is lost."] = "O tempo acabou: a provação está perdido.",
		["You have fallen with no lives left."] = "Você caiu sem vidas restantes.",
		["You fall! %d life left. The monsters cannot touch you for %d seconds."] =
			"Você caiu! Resta %d vida. Os monstros não podem te tocar por %d segundos.",
		["You fall! %d lives left. The monsters cannot touch you for %d seconds."] =
			"Você caiu! Restam %d vidas. Os monstros não podem te tocar por %d segundos.",
		["You are busy in %s."] = "Você está ocupado em %s.",
		["You cannot enter a trial in combat."] = "Você não pode entrar em uma provação em combate.",
		["Enter the trial from a protection zone."] = "Entre na provação a partir de uma zona de proteção.",
		["Characters that share a connection with another character cannot enter a trial."] =
			"Personagens que dividem a conexão com outro personagem não podem entrar em uma provação.",
		["The trial is entered at the %s."] = "Entra-se na provação pelo %s.",
		["%s (%s): %d minutes, %d life. %s"] = "%s (%s): %d minutos, %d vida. %s",
		["%s (%s): %d minutes, %d lives. %s"] = "%s (%s): %d minutos, %d vidas. %s",
		["Your last trial was cut short by a server restart. It does not count against you; no waiting is needed."] =
			"Seu último trial foi interrompido por um reinício do servidor. Ele não conta contra você; não é preciso esperar.",
		["Waves of iron-bound thralls, then the Champion. Do not stand still against it: it crushes whoever plants their feet."] =
			"Ondas de servos acorrentados em ferro, depois o Champion. Não fique parado contra ele: ele esmaga quem finca os pés.",
		["A fast pack, then the Stalker, whose volleys mark the ground before they land. Read the marks."] =
			"Uma matilha rápida, depois o Stalker, cujas rajadas marcam o chão antes de cair. Leia as marcas.",
		["Four seals burn in four colours. Break them in the order the Keeper speaks, or the wrong one will punish you."] =
			"Quatro selos ardem em quatro cores. Quebre-os na ordem que o Keeper disser, ou o errado vai te punir.",
		["Marked cutthroats come one after another, fast. Each that slips away costs you time. Then the Master."] =
			"Assassinos marcados vêm um depois do outro, rápido. Cada um que escapa te custa tempo. Depois, o Master.",
		["Two waves of acolytes, then the Warden. Stillness is the lesson: keep your feet moving against it."] =
			"Duas ondas de acólitos, depois o Warden. Ficar parado é a lição: mantenha os pés em movimento contra ele.",
		["The dead here stand up a second time. Break them again, and the Collector who calls for more."] =
			"Aqui os mortos se levantam uma segunda vez. Quebre-os de novo, e o Collector que chama mais.",
		["The fire sweeps the whole room. Stand beside a sanctuary light when it breaks, and keep fighting between the waves."] =
			"O fogo varre a sala inteira. Fique ao lado de uma luz do santuário quando ele explodir, e continue lutando entre as ondas.",

		-- Achievements: categories, descriptions (achievements_data.lua; names and titles stay English), window and toasts (achievements_core.lua)
		["Combat & Leveling"] = "Combate e Níveis",
		["Level Milestones"] = "Marcos de Nível",
		["Monsters"] = "Monstros",
		["World Bosses"] = "Chefes de mundo",
		["Rifts"] = "Rifts",
		["Raids"] = "Raids",
		["Bounties"] = "Bounties",
		["Items & Crafting"] = "Itens e Crafting",
		["PvP"] = "PvP",
		["Exploration & Social"] = "Exploração e Social",
		["Secrets"] = "Segredos",
		["A hidden achievement. Keep playing to find it."] = "Uma conquista oculta. Continue jogando para descobri-la.",
		["%s gold"] = "%s de ouro",
		["outfit %s"] = "outfit %s",
		["outfit %s with addons"] = "outfit %s com addons",
		["mount %s"] = "montaria %s",
		["portal style %s"] = "estilo de portal %s",
		["+%d point."] = "+%d ponto.",
		["+%d points."] = "+%d pontos.",
		["Title: %s."] = "Título: %s.",
		["Reward: %s."] = "Recompensa: %s.",
		["+%d points: %s%s."] = "+%d pontos: %s%s.",
		[" and %s more"] = " e mais %s",
		[" Rewards: %s%s."] = " Recompensas: %s%s.",
		["%s achievements unlocked"] = "%s conquistas desbloqueadas",
		["Achievement unlocked: %s (+%d points)."] = "Conquista desbloqueada: %s (+%d pontos).",
		["Title: %s (pick it in the Achievements window)."] = "Título: %s (escolha na janela de Achievements).",
		["The reward could not be given; tell the staff."] = "A recompensa não pôde ser entregue; avise a staff.",
		["Class unlocked for your account: %s."] = "Classe desbloqueada para a sua conta: %s.",
		["Class unlocked"] = "Classe desbloqueada",
		["%s is open to every character of your account."] = "%s está liberada para todos os personagens da sua conta.",
		[" (your backpack was full: see your inbox)"] = " (sua mochila estava cheia: veja sua caixa de entrada)",
		["Reach level 50."] = "Alcance o nível 50.",
		["Reach level 100."] = "Alcance o nível 100.",
		["Reach level 200."] = "Alcance o nível 200.",
		["Reach level 300."] = "Alcance o nível 300.",
		["Reach level 500."] = "Alcance o nível 500.",
		["Reach level 700."] = "Alcance o nível 700.",
		["Reach level 1000."] = "Alcance o nível 1000.",
		["Reach level 800."] = "Alcance o nível 800.",
		["Reach level 900."] = "Alcance o nível 900.",
		["Reach level 1100."] = "Alcance o nível 1100.",
		["Reach level 1200."] = "Alcance o nível 1200.",
		["Reach level 1300."] = "Alcance o nível 1300.",
		["Reach level 1400."] = "Alcance o nível 1400.",
		["Reach level 1500."] = "Alcance o nível 1500.",
		["Reach level 1600."] = "Alcance o nível 1600.",
		["Reach level 1700."] = "Alcance o nível 1700.",
		["Reach level 1800."] = "Alcance o nível 1800.",
		["Reach level 1900."] = "Alcance o nível 1900.",
		["Reach level 2000."] = "Alcance o nível 2000.",
		["Reach level 2100."] = "Alcance o nível 2100.",
		["Reach level 2200."] = "Alcance o nível 2200.",
		["Ascend into one of your class's two paths."] = "Ascenda para um dos dois caminhos da sua classe.",
		["Clear your vocation's trial on Normal."] = "Vença a provação da sua vocação no Normal.",
		["Clear your vocation's trial on Cruel."] = "Vença a provação da sua vocação no Cruel.",
		["Clear your vocation's trial on Merciless."] = "Vença a provação da sua vocação no Merciless.",
		["Hold a special node from every pair of your vocation."] = "Tenha um nó especial de cada par da sua vocação.",
		["Clear a trial 10 times."] = "Vença uma provação 10 vezes.",
		["Change a held trial node for another."] = "Troque um nó da provação escolhido por outro.",
		["Earn your first Paragon level."] = "Ganhe seu primeiro nível Paragon.",
		["Reach Paragon level 50."] = "Alcance o nível Paragon 50.",
		["Reach Paragon level 100."] = "Alcance o nível Paragon 100.",
		["Reach Paragon level 282: every Paragon stat maxed."] =
			"Alcance o nível Paragon 282: todos os atributos Paragon no máximo.",
		["Kill a magic monster."] = "Mate um monstro mágico.",
		["Kill 250 magic monsters."] = "Mate 250 monstros mágicos.",
		["Kill a rare monster."] = "Mate um monstro raro.",
		["Kill 100 rare monsters."] = "Mate 100 monstros raros.",
		["Kill a legendary monster."] = "Mate um monstro lendário.",
		["Kill 25 legendary monsters."] = "Mate 25 monstros lendários.",
		["Kill 250 legendary monsters."] = "Mate 250 monstros lendários.",
		["Kill 1,000 magic, rare or legendary monsters."] = "Mate 1.000 monstros mágicos, raros ou lendários.",
		["Kill 10,000 magic, rare or legendary monsters."] = "Mate 10.000 monstros mágicos, raros ou lendários.",
		["Survive an ambush: kill the monster that ambushed you."] =
			"Sobreviva a uma emboscada: mate o monstro que te emboscou.",
		["Kill 50 ambushing monsters."] = "Mate 50 monstros de emboscada.",
		["Kill 250 ambushing monsters."] = "Mate 250 monstros de emboscada.",
		["Slay a Treasure Goblin before it escapes."] = "Mate um Treasure Goblin antes que ele fuja.",
		["Slay 10 Treasure Goblins."] = "Mate 10 Treasure Goblins.",
		["Slay 50 Treasure Goblins."] = "Mate 50 Treasure Goblins.",
		["Hit a Treasure Goblin and watch it escape anyway."] =
			"Acerte um Treasure Goblin e veja ele fugir mesmo assim.",
		["Discover 25 bestiary entries."] = "Descubra 25 entradas do bestiário.",
		["Complete a bestiary entry."] = "Complete uma entrada do bestiário.",
		["Complete 50 bestiary entries."] = "Complete 50 entradas do bestiário.",
		["Complete 50 kill tasks."] = "Conclua 50 tarefas de caça.",
		["Help slay Kaelgor the Infernal Warlord."] = "Ajude a matar Kaelgor the Infernal Warlord.",
		["Help slay Skaldra the Rime Queen."] = "Ajude a matar Skaldra the Rime Queen.",
		["Help slay The Rotmother."] = "Ajude a matar The Rotmother.",
		["Help slay Nyxareth the Void Archon."] = "Ajude a matar Nyxareth the Void Archon.",
		["Help slay Vharok the Blood Colossus."] = "Ajude a matar Vharok the Blood Colossus.",
		["Help slay each of the five world bosses."] = "Ajude a matar cada um dos cinco chefes de mundo.",
		["Deal the most damage of everyone to a world boss."] = "Cause mais dano do que todos a um chefe de mundo.",
		["Deal the most damage to a world boss 5 times."] = "Cause o maior dano a um chefe de mundo 5 vezes.",
		["Be rewarded at 10 world boss kills."] = "Seja recompensado em 10 mortes de chefe de mundo.",
		["Be rewarded at 50 world boss kills."] = "Seja recompensado em 50 mortes de chefe de mundo.",
		["Heal the most of everyone at a world boss kill."] = "Cure mais do que todos na morte de um chefe de mundo.",
		["Take the most boss damage and live, at a world boss kill."] =
			"Receba o maior dano do chefe e sobreviva, na morte de um chefe de mundo.",
		["Place in the top 3 for healing or tanking at 5 world boss kills."] =
			"Fique no top 3 de cura ou tank em 5 mortes de chefe de mundo.",
		["Seal a rift."] = "Sele um rift.",
		["Seal a tier 5 rift."] = "Sele um rift tier 5.",
		["Seal a tier 10 rift."] = "Sele um rift tier 10.",
		["Seal a tier 15 rift."] = "Sele um rift tier 15.",
		["Seal 25 rifts."] = "Sele 25 rifts.",
		["Seal 100 rifts."] = "Sele 100 rifts.",
		["Seal a rift with everyone who entered still standing."] = "Sele um rift com todos que entraram ainda de pé.",
		["Seal 10 rifts without losing anyone."] = "Sele 10 rifts sem perder ninguém.",
		["Seal a rift with three modifiers."] = "Sele um rift com três modificadores.",
		["Seal a rift with the Reflection modifier."] = "Sele um rift com o modificador Reflection.",
		["Seal a rift with the Withering modifier."] = "Sele um rift com o modificador Withering.",
		["Seal a rift with the Brutality modifier."] = "Sele um rift com o modificador Brutality.",
		["Seal a rift with the Swarm modifier."] = "Sele um rift com o modificador Swarm.",
		["Slay an omen guardian."] = "Mate um guardião de omen.",
		["Slay Sangrith the Bloodmoon Herald."] = "Mate Sangrith the Bloodmoon Herald.",
		["Slay Morvane the Hollow Crown."] = "Mate Morvane the Hollow Crown.",
		["Slay Thalcyra the Stormbound Seer."] = "Mate Thalcyra the Stormbound Seer.",
		["Slay 10 omen guardians."] = "Mate 10 guardiões de omen.",
		["Slay an Ascended Omen."] = "Mate um Ascended Omen.",
		["Slay Ascended Sangrith."] = "Mate Ascended Sangrith.",
		["Slay Ascended Morvane."] = "Mate Ascended Morvane.",
		["Slay Ascended Thalcyra."] = "Mate Ascended Thalcyra.",
		["Slay all three Ascended Omens."] = "Mate os três Ascended Omens.",
		["Slay Ysgrath the Cinderheart."] = "Mate Ysgrath the Cinderheart.",
		["Slay the Cinderheart alone."] = "Mate o Cinderheart sozinho.",
		["Slay the Cinderheart without losing a life."] = "Mate o Cinderheart sem perder uma vida.",
		["Slay the Cinderheart 10 times."] = "Mate o Cinderheart 10 vezes.",
		["Slay a boss of the Ashen Sepulchre."] = "Mate um chefe do Ashen Sepulchre.",
		["Slay Gravewarden Ulthar."] = "Mate Gravewarden Ulthar.",
		["Slay Morwen the Ash-Sister."] = "Mate Morwen the Ash-Sister.",
		["Slay the Marrow Colossus."] = "Mate o Marrow Colossus.",
		["Slay Vhoss the Hexmaw."] = "Mate Vhoss the Hexmaw.",
		["Slay Varkhul the Ashen Sovereign."] = "Mate Varkhul the Ashen Sovereign.",
		["Slay Varkhul with nobody falling in the fight."] = "Mate Varkhul sem ninguém cair na luta.",
		["Clear the Sepulchre in one sitting in under 30 minutes."] =
			"Limpe o Sepulchre de uma vez em menos de 30 minutos.",
		["Slay Varkhul 10 times."] = "Mate Varkhul 10 vezes.",
		["Clear The Dim Cellars."] = "Limpe The Dim Cellars.",
		["Clear The Sporebound Cloister."] = "Limpe The Sporebound Cloister.",
		["Clear The Unlit Priory."] = "Limpe The Unlit Priory.",
		["The boss chest of %s stays closed for you in this run: it opens for heroes who enter up to level %d."] = "O baú do chefe de %s fica fechado para você nesta corrida: ele abre para heróis que entram até o nível %d.",
		["The boss chest of %s opens for heroes up to level %d."] = "O baú do chefe de %s abre para heróis até o nível %d.",
		["%s puts out the Last Hearth! Stand in the circle!"] = "%s apaga a última lareira! Fique no círculo!",
		["Clear The Crowfoot Gaol."] = "Limpe The Crowfoot Gaol.",
		["Clear The Silkbound Barrow."] = "Limpe The Silkbound Barrow.",
		["Clear The Waxen Masquerade."] = "Limpe The Waxen Masquerade.",
		["%s hides in her silk: break the 2 Silk Anchors!"] = "%s se esconde na seda: quebre as 2 Âncoras de Seda!",
		["The anchors snap: %s can be hurt again!"] = "As âncoras se rompem: %s pode ser ferida de novo!",
		["%s raises the Last Toast! Stand in the circle!"] = "%s ergue o último brinde! Fique no círculo!",
		["Clear The Marrow Crypts."] = "Limpe The Marrow Crypts.",
		["Clear The Iron Crucible."] = "Limpe The Iron Crucible.",
		["Clear The Fallen Sanctum."] = "Limpe The Fallen Sanctum.",
		["Clear The Pyre Throne."] = "Limpe The Pyre Throne.",
		["Clear the four deep dungeons (Marrow Crypts, Iron Crucible, Fallen Sanctum, Pyre Throne) on difficulty 6."] =
			"Limpe as quatro dungeons profundas (Marrow Crypts, Iron Crucible, Fallen Sanctum, Pyre Throne) na dificuldade 6.",
		["Complete a bounty contract."] = "Complete um contrato de bounty.",
		["Complete 25 bounty contracts."] = "Complete 25 contratos de bounty.",
		["Complete 100 bounty contracts."] = "Complete 100 contratos de bounty.",
		["Complete 500 bounty contracts."] = "Complete 500 contratos de bounty.",
		["Earn the weekly bounty chest."] = "Ganhe o baú semanal de bounty.",
		["Earn the weekly bounty chest 10 times."] = "Ganhe o baú semanal de bounty 10 vezes.",
		["Find a unique item."] = "Encontre um item único.",
		["Find 10 unique items."] = "Encontre 10 itens únicos.",
		["Find 50 unique items."] = "Encontre 50 itens únicos.",
		["Find a Legendary item."] = "Encontre um item Lendário.",
		["Find a Divine item."] = "Encontre um item Divino.",
		["Use an orb at the Crafting Bench."] = "Use um orbe na Crafting Bench.",
		["Use 100 orbs at the Crafting Bench."] = "Use 100 orbes na Crafting Bench.",
		["Use 1,000 orbs at the Crafting Bench."] = "Use 1.000 orbes na Crafting Bench.",
		["Use 25 Orbs of Grafting."] = "Use 25 Orbs of Grafting.",
		["Bind a modifier with an Orb of Binding."] = "Prenda um modificador com um Orb of Binding.",
		["Improve an item with an Orb of Ruin."] = "Melhore um item com um Orb of Ruin.",
		["Ruin an item with an Orb of Ruin."] = "Arruíne um item com um Orb of Ruin.",
		["Bring an item to 20% quality with Whetstones."] = "Leve a qualidade de um item a 20% queimando Whetstones.",
		["Own an item with a legendary power."] = "Tenha um item com um poder lendário.",
		["Own an item with 6 modifiers (three prefixes, three suffixes)."] =
			"Tenha um item com 6 modificadores (três prefixos, três sufixos).",
		["Win a ranked 1v1 arena match."] = "Vença uma partida ranqueada 1v1 na arena.",
		["Win 50 ranked 1v1 matches."] = "Vença 50 partidas ranqueadas 1v1.",
		["Reach a 1v1 rating of 1200."] = "Alcance rating 1200 no 1v1.",
		["Reach a 1v1 rating of 1500."] = "Alcance rating 1500 no 1v1.",
		["Reach a 1v1 rating of 1800."] = "Alcance rating 1800 no 1v1.",
		["Win a ranked 2v2 arena match."] = "Vença uma partida ranqueada 2v2 na arena.",
		["Win 50 ranked 2v2 matches."] = "Vença 50 partidas ranqueadas 2v2.",
		["Reach a 2v2 rating of 1200."] = "Alcance rating 1200 no 2v2.",
		["Reach a 2v2 rating of 1500."] = "Alcance rating 1500 no 2v2.",
		["Reach a 2v2 rating of 1800."] = "Alcance rating 1800 no 2v2.",
		["Win an Ember Wells battleground."] = "Vença um battleground Ember Wells.",
		["Win 50 Ember Wells battlegrounds."] = "Vença 50 battlegrounds Ember Wells.",
		["Fight 100 Ember Wells battlegrounds."] = "Lute 100 battlegrounds Ember Wells.",
		["Finish a PvP season Blazing or higher."] = "Termine uma temporada PvP em Blazing ou acima.",
		["Finish a PvP season as a Cinder Sovereign."] = "Termine uma temporada PvP como Cinder Sovereign.",
		["Bank embers at a safe exit of the Scorched Marches."] =
			"Guarde embers numa saída segura das Scorched Marches.",
		["Bank 10,000 embers from the Scorched Marches."] = "Guarde 10.000 embers das Scorched Marches.",
		["Bank 1,000 embers at one exit of the Scorched Marches."] =
			"Guarde 1.000 embers numa única saída das Scorched Marches.",
		["Defeat a player in the Scorched Marches (a defeat that counts)."] =
			"Derrote um jogador nas Scorched Marches (uma derrota que conta).",
		["Defeat 100 players in the Scorched Marches."] = "Derrote 100 jogadores nas Scorched Marches.",
		["Stand in the circle when your faction takes the Cinder Shrine."] =
			"Esteja no círculo quando sua facção tomar o Cinder Shrine.",
		["Score in a guild siege."] = "Pontue em um guild siege.",
		["Win a guild siege with your guild."] = "Vença um guild siege com sua guilda.",
		["Win 5 guild sieges."] = "Vença 5 guild sieges.",
		["Finish the tutorial island."] = "Termine a ilha do tutorial.",
		["Join a guild."] = "Entre em uma guilda.",
		["Kill 100 monsters in a party."] = "Mate 100 monstros em grupo.",
		["Kill 1,000 monsters in a party."] = "Mate 1.000 monstros em grupo.",
		["Earn 250 achievement points with this character."] = "Ganhe 250 pontos de conquista com este personagem.",
		["Earn 750 achievement points with this character."] = "Ganhe 750 pontos de conquista com este personagem.",
		["Become Exalted with the Ashen Vigil."] = "Fique Exalted com The Ashen Vigil.",
		["Become Exalted with the Cinderforge Compact."] = "Fique Exalted com The Cinderforge Compact.",
		["Become Exalted with the Veiled Choir."] = "Fique Exalted com The Veiled Choir.",
		["Become Exalted with the Thornbound Circle."] = "Fique Exalted com The Thornbound Circle.",
		["Become Exalted with all four factions."] = "Fique Exalted com as quatro facções.",
		["Reach Delving level 50."] = "Alcance o nível 50 em Delving.",
		["Reach Delving level 100."] = "Alcance o nível 100 em Delving.",
		["Reach Wortcunning level 50."] = "Alcance o nível 50 em Wortcunning.",
		["Reach Wortcunning level 100."] = "Alcance o nível 100 em Wortcunning.",
		["Reach Flaying level 50."] = "Alcance o nível 50 em Flaying.",
		["Reach Flaying level 100."] = "Alcance o nível 100 em Flaying.",
		["Reach Angling level 50."] = "Alcance o nível 50 em Angling.",
		["Reach Angling level 100."] = "Alcance o nível 100 em Angling.",
		["Reach 200 profession levels in total."] = "Alcance 200 níveis de profissão no total.",
		["Reach level 100 in all four professions."] = "Alcance o nível 100 nas quatro profissões.",
		["Finish the first chapter of the Tale of Cinderhold."] = "Conclua o primeiro capítulo da História de Cinderhold.",
		["Finish five chapters of the Tale of Cinderhold."] = "Conclua cinco capítulos da História de Cinderhold.",
		["Finish all ten chapters of the Tale of Cinderhold."] = "Conclua os dez capítulos da História de Cinderhold.",
		["Slay Vael Ashmourn, the Unsworn Warden, alone: the last page of the main quest."] = "Derrote Vael Ashmourn, o Guardião Sem Juramento, sozinho: a última página da quest principal.",
		["Mentor an apprentice to graduation."] = "Seja mentor de um aprendiz até a formatura.",
		["Mentor 5 apprentices to graduation."] = "Seja mentor de 5 aprendizes até a formatura.",
		["Mentor 15 apprentices to graduation."] = "Seja mentor de 15 aprendizes até a formatura.",
		["Graduate from your mentor."] = "Forme-se com o seu mentor.",
		["Reach level 50 in a Hardcore season."] = "Alcance o nível 50 numa temporada Hardcore.",
		["Reach level 100 in a Hardcore season."] = "Alcance o nível 100 numa temporada Hardcore.",
		["Reach level 250 in a Hardcore season."] = "Alcance o nível 250 numa temporada Hardcore.",
		["Be alive in Hardcore when your season ends."] = "Esteja vivo no Hardcore quando sua temporada acabar.",
		["Reach level 100 in a Self-Found season."] = "Alcance o nível 100 numa temporada Self-Found.",
		["Still be Self-Found when your season ends."] = "Continue Self-Found quando sua temporada acabar.",
		["Find 25 unique items. Adds 75 stash slots for your account."] =
			"Encontre 25 itens únicos. Dá 75 slots de stash para a sua conta.",
		["Complete 100 bestiary entries. Adds 75 stash slots for your account."] =
			"Complete 100 entradas do bestiário. Dá 75 slots de stash para a sua conta.",
		["Seal 50 rifts. Adds 75 stash slots for your account."] =
			"Sele 50 rifts. Dá 75 slots de stash para a sua conta.",
		["Kill a rat at level 500 or higher."] = "Mate um rato no nível 500 ou mais.",
		["Die 50 times."] = "Morra 50 vezes.",
		["Kill a legendary monster between midnight and 1 am."] =
			"Mate um monstro lendário entre meia-noite e 1 da manhã.",
		["Kill a legendary monster that ambushed you."] = "Mate um monstro lendário que te emboscou.",

		-- Daily reward (daily.lua, daily_core.lua)
		["Your account already collected today's daily reward."] = "Sua conta já pegou a recompensa diária de hoje.",
		["You do not have enough room or capacity for the reward."] =
			"Você não tem espaço ou capacidade para a recompensa.",
		["Daily reward (day %d, streak %d): %dx %s."] = "Recompensa diária (dia %d, sequência %d): %dx %s.",
		-- O409: the login streak cosmetics (daily.lua, daily_core.lua) and the weekly class podium (weekly_class_core.lua)
		["the cosmetic \"%s\""] = "o cosmético \"%s\"",
		["Login streak of %d days: the cosmetic %s is yours. Choose it in the Wardrobe."] = "Sequência de login de %d dias: o cosmético %s é seu. Escolha-o no Guarda-roupa.",
		["%s, the best of every class line last week - %s."] = "%s, os melhores de cada linha de classe na semana passada - %s.",
		["Weekly Experience"] = "Experiência Semanal",
		["Week completed! Bonus reward collected."] = "Semana completa! Recompensa bônus recebida.",
		["Reward wall: %d gold in your bank."] = "Mural de recompensas: %d de ouro no seu banco.",
		["Reward wall: %d Chaos Coins."] = "Mural de recompensas: %d Chaos Coins.",
		["A grace charge kept your streak alive (%d left)."] =
			"Uma carga de tolerância manteve sua sequência viva (restam %d).",
		["You earned a grace charge (%d of %d): a missed day will not break your streak."] =
			"Você ganhou uma carga de tolerância (%d de %d): um dia perdido não vai quebrar sua sequência.",
		["Login streak of %d days! Milestone reward: %s."] = "Sequência de login de %d dias! Recompensa de marco: %s.",
		[" and "] = " e ",
		["the title \"%s\""] = "o título \"%s\"",

		-- The bounty board (bounty.lua through ptbr2/bounty.patch while that file is held; bounty_core.lua refusals)
		["Weekly bounty bonus: a %s with %d Orbs of Upheaval and %d Orbs of Fate%s.%s"] =
			"Bônus semanal de bounty: um %s com %d Orbs of Upheaval e %d Orbs of Fate%s.%s",
		["chest"] = "baú",
		["Bounty completed: %s. Another character from your connection was online during the hunt: no reward."] =
			"Bounty concluída: %s. Outro personagem da sua conexão estava online durante a caçada: sem recompensa.",
		["%s gold (bank)"] = "%s de ouro (banco)",
		["%s experience"] = "%s de experiência",
		["Bounty completed: %s. Reward: %s.%s"] = "Bounty concluída: %s. Recompensa: %s.%s",
		[" Your backpack was full: the orbs are in your inbox."] =
			" Sua mochila estava cheia: os orbes estão na sua caixa de entrada.",
		["Bounty accepted: %s. It expires at the next roll."] = "Bounty aceita: %s. Ela expira na próxima rolagem.",
		["Another character from your connection is online: you may hunt, but this contract will pay no reward."] =
			"Outro personagem da sua conexão está online: você pode caçar, mas este contrato não vai pagar recompensa.",
		["Bounty abandoned: %s."] = "Bounty abandonada: %s.",
		["Bounty: %s %d/%d."] = "Bounty: %s %d/%d.",
		["Bounty %s: %d%% done (%d/%d)."] = "Bounty %s: %d%% feito (%d/%d).",
		["The bounty board has new contracts (Adventure > Bounty Board)."] =
			"O Bounty Board tem contratos novos (Aventura > Bounty Board).",
		["That contract is not on today's board."] = "Esse contrato não está no quadro de hoje.",
		["That contract is not for your level."] = "Esse contrato não é para o seu nível.",
		["You already completed that contract today."] = "Você já completou esse contrato hoje.",
		["You already accepted that contract."] = "Você já aceitou esse contrato.",

		-- Systems: stash, bank, town portal, pouches, Everfull Ration, Chaos Pact, hideout, autoloot, party invites, class unlocks, professions, charms, pets, guild hall, tower, arena, battleground, seasons
		["You cannot put that item into the stash."] = "Você não pode colocar esse item no stash.",
		["That item is on your never-stash list."] = "Esse item está na sua lista de nunca guardar.",
		["Your stash cannot hold that many of this item."] = "Seu stash não comporta tantos desse item.",
		["Your stash is full (%d entries). Withdraw something, or get a Stash Slot Expansion in the Store (Storage & Slots)."] =
			"Seu stash está cheio (%d entradas). Retire algo, ou compre uma Expansão de Slots do Stash na Loja (Storage & Slots).",
		["Your stash is full: the entries above your %d slots and the tabs you do not own are withdraw-only. Get a Stash Slot Expansion in the Store (Storage & Slots)."] =
			"Seu stash está cheio: as entradas acima dos seus %d slots e as abas que você não tem só permitem retirar. Compre uma Expansão de Slots do Stash na Loja (Storage & Slots).",
		["Could not take the item."] = "Não foi possível pegar o item.",
		["The stash is busy. Try again in a moment."] = "O stash está ocupado. Tente de novo daqui a pouco.",
		["That item moved before it reached the stash. Drag it again."] = "Esse item mudou de lugar antes de chegar ao stash. Arraste de novo.",
		["Empty the container first."] = "Esvazie o recipiente primeiro.",
		["Stashed %dx %s."] = "Guardou %dx %s no stash.",
		["Stashed %dx %s (%s tab)."] = "Guardou %dx %s no stash (aba %s).",
		["You do not have that item in the stash."] = "Você não tem esse item no stash.",
		["You do not have enough capacity."] = "Você não tem capacidade suficiente.",
		["You do not have enough room."] = "Você não tem espaço suficiente.",
		["Retrieved %dx %s from your stash."] = "Retirou %dx %s do seu stash.",
		["You can take items out of the stash only in a protection zone."] =
			"Você só pode retirar itens do stash numa zona de proteção.",
		["You can put items into the stash only in a protection zone. Remote deposit from anywhere: Store > Storage & Slots, or an active Chaos Pact."] =
			"Você só pode guardar itens no stash numa zona de proteção. Guardar de qualquer lugar: Store > Storage & Slots, ou um Chaos Pact ativo.",
		["That item could not be restored. It stays in the stash; tell the staff."] =
			"Não foi possível restaurar esse item. Ele fica no stash; avise a equipe.",
		["Nothing to stow."] = "Nada para guardar.",
		["Stowed %d item(s) into your stash."] = "Guardou %d item(ns) no seu stash.",
		["Kept %d item(s): %s."] = "Ficaram %d item(ns): %s.",
		["Your depot moved into your stash: %d item(s); %d did not fit and wait in the Old depot tab (withdraw-only). %d stay in the depot."] =
			"Seu depot foi para o seu stash: %d item(ns); %d não couberam e esperam na aba Old depot (só retirar). %d ficam no depot.",
		["More depot items move at your next login."] = "Mais itens do depot vão para o stash no seu próximo login.",
		["The depot boxes are withdraw-only now: everything goes into the stash (Trade > Supply Stash). You can still take items out."] =
			"As caixas do depot agora só permitem retirar: tudo vai para o stash (Comércio > Supply Stash). Você ainda pode retirar itens.",
		["Your stash moved into your depot: %d entr(ies). %d stay in the stash because the open depot tabs are full (take them out in a protection zone and put them into your depot)."] =
			"Seu stash foi para o seu depot: %d entrada(s). %d ficam no stash porque as abas abertas do depot estão cheias (retire-as numa zona de proteção e coloque-as no depot).",
		["More of your stash moves into your depot when you open a depot locker again."] =
			"Mais itens do seu stash vão para o depot quando você abrir um depot locker de novo.",
		["The stash is closed to new items: put them into your depot. It only gives items back."] =
			"O stash está fechado para novos itens: coloque-os no seu depot. Ele só devolve itens.",
		["The depot is retired: your things are in the stash. Open it from Trade > Supply Stash."] =
			"O depot foi aposentado: suas coisas estão no stash. Abra-o em Comércio > Supply Stash.",
		["The depot is retired: store items in the stash (Trade > Supply Stash). You can still take items out."] =
			"O depot foi aposentado: guarde os itens no stash (Comércio > Supply Stash). Você ainda pode retirar itens.",
		["Your inbox is empty."] = "Seu inbox está vazio.",
		["You can collect your inbox only in a protection zone."] = "Você só pode coletar o seu inbox numa zona de proteção.",
		["Inbox: %d item(s) into your stash, %d into your backpack, %d stay in the inbox (%s)."] =
			"Inbox: %d item(ns) para o seu stash, %d para a mochila, %d ficam no inbox (%s).",
		["Nothing from the inbox could be moved."] = "Nada do inbox pôde ser movido.",
		["You are not wearing a backpack: 1 item stays in the inbox. Put one on and press Inbox again."] =
			"Você está sem mochila: 1 item continua na caixa de entrada. Equipe uma mochila e aperte Inbox de novo.",
		["You are not wearing a backpack: %d items stay in the inbox. Put one on and press Inbox again."] =
			"Você está sem mochila: %d itens continuam na caixa de entrada. Equipe uma mochila e aperte Inbox de novo.",
		["More inbox items wait: collect again."] = "Mais itens esperam no inbox: colete de novo.",
		["in your stash"] = "no seu stash",
		["in your stash (%s tab)"] = "no seu stash (aba %s)",
		["in your inbox"] = "no seu inbox",
		["The stash changed: your old tabs are worth extra slots, and the affinity tabs you used are yours to keep."] =
			"O stash mudou: suas abas antigas valem slots extras, e as abas de afinidade que você usava continuam suas.",
		["containers"] = "recipientes",
		["cannot be moved"] = "não podem ser movidos",
		["store-bound"] = "presos à conta (loja)",
		["quest items"] = "itens de quest",
		["never-stash list"] = "lista de nunca guardar",
		["no room"] = "sem espaço",
		["too many"] = "demais",
		["busy"] = "ocupado",
		["You deposited %s gold. Bank balance: %s gold."] = "Você depositou %s de ouro. Saldo no banco: %s de ouro.",
		["You deposited %d stars."] = "Você depositou %d estrelas.",
		["You withdrew %s gold. Bank balance: %s gold."] = "Você sacou %s de ouro. Saldo no banco: %s de ouro.",
		["You withdrew %d stars."] = "Você sacou %d estrelas.",
		["%s transferred %s gold to your bank account."] = "%s transferiu %s de ouro para a sua conta do banco.",
		["You transferred %s gold to %s."] = "Você transferiu %s de ouro para %s.",
		["%s transferred %d stars to your bank account."] = "%s transferiu %d estrelas para a sua conta do banco.",
		["You transferred %d stars to %s."] = "Você transferiu %d estrelas para %s.",
		["You withdrew %s gold; %s gold did not fit (capacity or free slots) and stays in the bank. Bank balance: %s gold."] =
			"Você sacou %s de ouro; %s de ouro não coube (capacidade ou espaço livre) e fica no banco. Saldo no banco: %s de ouro.",
		["Your bank balance is too low."] = "Seu saldo no banco é baixo demais.",
		["Your bank balance is empty."] = "Seu saldo no banco está vazio.",
		["You do not have room or capacity for any coins."] = "Você não tem espaço nem capacidade para nenhuma moeda.",
		["You do not carry that much gold."] = "Você não carrega tanto ouro.",
		["You do not carry any gold."] = "Você não carrega ouro.",
		["Could not take the gold from you."] = "Não foi possível tirar o ouro de você.",
		["Only gold can be deposited all at once."] = "Só ouro pode ser depositado de uma vez.",
		["Only gold can be withdrawn all at once."] = "Só ouro pode ser sacado de uma vez.",
		["You need level %d to transfer."] = "Você precisa de nível %d para transferir.",
		["That is not a valid character name."] = "Esse não é um nome de personagem válido.",
		["A player with that name does not exist."] = "Não existe jogador com esse nome.",
		["You cannot transfer to yourself."] = "Você não pode transferir para si mesmo.",
		["Transfer unconfirmed. Contact support before trying again."] =
			"Transferência sem confirmação. Fale com o suporte antes de tentar de novo.",
		["The bank is busy. Try again in a moment."] = "O banco está ocupado. Tente de novo em um instante.",
		["Stars are not available."] = "Estrelas não estão disponíveis.",
		["You do not carry that many stars."] = "Você não carrega tantas estrelas.",
		["Could not take the stars from you."] = "Não foi possível tirar as estrelas de você.",
		["You can withdraw at most %d stars at once."] = "Você pode sacar no máximo %d estrelas de uma vez.",
		["You do not have that many stars in the bank."] = "Você não tem tantas estrelas no banco.",
		["You do not have room or capacity for the stars."] = "Você não tem espaço nem capacidade para as estrelas.",
		["A portal to your temple opened beside you. Its return portal waits beside the temple for %d minutes."] =
			"Um portal para o seu templo abriu ao seu lado. O portal de volta espera ao lado do templo por %d minutos.",
		["Opening a town portal... stand still."] = "Abrindo um town portal... fique parado.",
		["The return portal beside the temple takes you back."] =
			"O portal de volta ao lado do templo te leva de volta.",
		["You do not own that portal style."] = "Você não tem esse estilo de portal.",
		["Store items cannot be traded."] = "Itens da loja não podem ser negociados.",
		["The Loot Bag stays in your purse: it cannot be moved out, dropped, traded or mailed."] =
			"A Loot Bag fica na sua purse: ela não pode ser movida para fora, jogada fora, negociada ou enviada.",
		["The Loot Bag only gives items back: autoloot fills it."] =
			"A Loot Bag só devolve itens: o autoloot é que a enche.",
		["The Rune Bag holds only runes."] =
			"A Rune Bag guarda só runas.",
		["%s: your %s is in your %s. It collects %s while you carry it."] =
			"%s: seu %s está na sua %s. Ele coleta %s enquanto você o carrega.",
		["%s: your %s is in your %s. It collects %s from now on, there or in your backpack."] =
			"%s: seu %s está na sua %s. Ele coleta %s a partir de agora, ali ou na sua mochila.",
		["%s: your %s is in your %s. Move it to your backpack: it collects %s while you carry it."] =
			"%s: seu %s está na sua %s. Coloque-o na mochila: ele coleta %s enquanto você o carrega.",
		["Store"] = "Loja",
		["The Bottomless Loot Pouch is retired, a free Loot Bag replaces it"] =
			"O Bottomless Loot Pouch foi aposentado, uma Loot Bag grátis o substitui",
		["the basics of your kills' loot, as its rules pick (Loot Filter > Loot Bag)"] =
			"o básico do loot das suas mortes, como as regras dela escolhem (Loot Filter > Loot Bag)",
		["orbs, whetstones, rune shards and gems"] = "orbes, whetstones, fragmentos de runa e gemas",
		["Rift Keys, Omen Keys and omen fragments"] = "Rift Keys, Omen Keys e fragmentos de omen",
		["support runes and magic runes"] = "runas de suporte e runas mágicas",
		["gems"] = "gemas",
		["Loot Bag"] = "Loot Bag",
		["Back after your death, empty: your %s (%s)."] = "De volta depois da sua morte, vazios: %s (%s).",
		["The Everfull Ration is in your %s. Use it like food: it never runs out."] =
			"A Everfull Ration está na sua %s. Use como comida: ela nunca acaba.",
		["Back after your death: your Everfull Ration."] = "De volta depois da sua morte: sua Everfull Ration.",
		-- Everfull potions (potions.lua, data/lib/chaos_potions.lua)
		["You received an Everfull Health Potion and an Everfull Mana Potion. They never run out."] =
			"Você recebeu uma Everfull Health Potion e uma Everfull Mana Potion. Elas nunca acabam.",
		-- a flask that did not fit (potions_core.lua inboxNote, newplayer.lua, Veyra; O1314)
		[" Your Everfull potions could not go into your backpack: they are in your inbox. In a protection zone, open the Stash and press Inbox."] =
			" Suas poções Everfull não puderam ir para a mochila: estão na sua caixa de entrada. Numa zona de proteção, abra o Stash e aperte Inbox.",
		[" Your Everfull Health Potion could not go into your backpack: it is in your inbox. In a protection zone, open the Stash and press Inbox."] =
			" Sua Everfull Health Potion não pôde ir para a mochila: está na sua caixa de entrada. Numa zona de proteção, abra o Stash e aperte Inbox.",
		[" Your Everfull Mana Potion could not go into your backpack: it is in your inbox. In a protection zone, open the Stash and press Inbox."] =
			" Sua Everfull Mana Potion não pôde ir para a mochila: está na sua caixa de entrada. Numa zona de proteção, abra o Stash e aperte Inbox.",
		["Here is your %s again. It could not go into your backpack: it is in your inbox. In a protection zone, open the Stash and press Inbox."] =
			"Aqui está sua %s de novo. Ela não pôde ir para a mochila: está na sua caixa de entrada. Numa zona de proteção, abra o Stash e aperte Inbox.",
		["You are wearing the %s starter gear."] =
			"Você está usando o equipamento inicial de %s.",
		-- the upgrade hint (potions_core.lua hintMessage, data/lib/chaos_potions.lua hint; O465)
		["Potion upgrade"] = "Melhoria de poção",
		["Your Everfull potion can be upgraded: %s. Ask %s in the hub, or buy the swap in the store. How it works explains it: open Help Search (Alt+F) and type \"potion\"."] =
			"Sua poção Everfull pode ser melhorada: %s. Fale com %s no hub, ou compre a troca na loja. Como funciona explica: abra Buscar Ajuda (Alt+F) e digite \"poção\".",
		-- Everfull potion tiers (potions.lua, data/lib/chaos_potions.lua, Veyra the Apothecary; O245)
		["Only characters of level %d or above may drink this fluid."] =
			"Só personagens de nível %d ou mais podem beber este líquido.",
		["You already have this upgrade."] = "Você já tem este upgrade.",
		["Carry your Everfull potion in your backpack, your inbox or a depot: the upgrade replaces it."] =
			"Leve sua poção Everfull na mochila, na caixa de entrada ou no depot: o upgrade a substitui.",
		["You hold more than one Everfull potion of this kind. Keep only one."] =
			"Você tem mais de uma poção Everfull deste tipo. Fique com só uma.",
		["This upgrade needs a different flask than the one you hold."] =
			"Este upgrade precisa de outro frasco, diferente do que você tem.",
		["This flask is for level %d and up, and you are not there yet."] =
			"Este frasco é para nível %d ou mais, e você ainda não chegou lá.",
		["Bring me %d %s and your flask."] = "Traga-me %d %s e o seu frasco.",
		["Something went wrong. Nothing was taken."] = "Algo deu errado. Nada foi levado.",
		["I have nothing to give back."] = "Não tenho nada para devolver.",
		["%s Your coins were refunded."] = "%s Suas moedas foram devolvidas.",
		["Your Everfull potion is now an %s."] = "Sua poção Everfull agora é uma %s.",
		["Done. Your flask is now an %s."] = "Pronto. Seu frasco agora é uma %s.",
		["Here is your %s again. Keep it safe."] = "Aqui está sua %s de novo. Guarde bem.",
		["I have no upgrade for your flask now. Carry your Everfull potion, and come at level 80, 130 or 200 for the next one."] =
			"Não tenho upgrade para o seu frasco agora. Leve sua poção Everfull e volte no nível 80, 130 ou 200 para o próximo.",
		["I can turn your flask into an %s, level %d. Bring me %d %s and keep your flask in your backpack, inbox or depot. Say {yes}."] =
			"Posso transformar seu frasco em uma %s, nível %d. Traga-me %d %s e deixe o frasco na mochila, na caixa de entrada ou no depot. Diga {sim}.",
		["I can turn your flask into an %s. Bring me %d %s and keep your flask in your backpack, inbox or depot. Say {yes}."] =
			"Posso transformar seu frasco em uma %s. Traga-me %d %s e deixe o frasco na mochila, na caixa de entrada ou no depot. Diga {sim}.",
		["Your flask can go %d ways: %s. Each needs your flask and the potions named. Which one?"] =
			"Seu frasco pode seguir %d caminhos: %s. Cada um pede o seu frasco e as poções citadas. Qual?",
		["You have lost nothing I can give back."] = "Você não perdeu nada que eu possa devolver.",
		["I can give you back your %s for %d gold. Say {yes}."] = "Posso devolver sua %s por %d de ouro. Diga {sim}.",
		["I can give back your {health} or your {mana} flask. Which one?"] =
			"Posso devolver seu frasco de {vida} ou de {mana}. Qual?",
		["You do not have enough money."] = "Você não tem dinheiro suficiente.",
		["One purchase at a time. Try again in a moment."] = "Uma compra de cada vez. Tente de novo em um instante.",
		["You have no room for it."] = "Você não tem espaço para ela.",
		["%d days of the Chaos Pact added: it runs until %s."] = "%d dias de Chaos Pact adicionados: ele vale até %s.",
		["Your Chaos Pact runs until %s. Claim your %d Pact Marks every day in Hero > Chaos Pact."] =
			"Seu Chaos Pact vale até %s. Pegue seus %d Pact Marks todo dia em Herói > Chaos Pact.",
		["%s added to your account (%d of %d)."] = "%s adicionado à sua conta (%d de %d).",
		["Chaos Pact: a cosmetic for you, see Hero > Cosmetics."] =
			"Chaos Pact: um cosmético para você, veja Herói > Cosméticos.",
		["Welcome home. Hero > Hideout to decorate. The portal south of you, or Leave in that window, takes you back."] =
			"Bem-vindo de volta. Herói > Hideout para decorar. O portal ao sul de você, ou Leave nessa janela, leva você de volta.",
		["You visit the hideout of %s."] = "Você visita o hideout de %s.",
		["Your Town Portal takes you out of the hideout."] = "Seu Town Portal leva você para fora do hideout.",
		-- City portals: the look text (cityportals_config.lua, cityportals_fx.lua)
		["Hideout Portal"] = "Portal do Hideout",
		["Roulette Hall Portal"] = "Portal do Salão das Roletas",
		["Roulettes"] = "Roletas",
		["Step in to reach the hall of the five roulettes, each with prizes of its own on show. Its exit portal leads back here."] = "Entre para ir ao salão das cinco roletas, cada uma com prêmios dela em exposição. O portal de saída traz você de volta para cá.",
		["Roulette Hall Exit"] = "Saída do Salão das Roletas",
		["Back to the City"] = "Voltar à cidade",
		["Step in to go back to the square of the city, beside the portal you came through."] = "Entre para voltar à praça da cidade, ao lado do portal por onde você veio.",
		["Step in to enter your own hideout. Its exit portal brings you back to this spot."] =
			"Entre para ir ao seu hideout. O portal de saída dele traz você de volta a este lugar.",
		["Guild Hall Portal"] = "Portal do Guild Hall",
		["Members of a guild that owns a guild hall step in to enter it. Its exit portal leads to your temple."] =
			"Membros de uma guild que tem um guild hall entram por aqui. O portal de saída dele leva ao seu templo.",
		["Guild Siege Portal"] = "Portal do Guild Siege",
		["Memorial Portal"] = "Portal do Memorial",
		["World Boss Portal"] = "Portal do Chefe de mundo",
		["Chronicle Gate"] = "Portão da Chronicle",
		["Hunting Area Portal"] = "Portal da Área de Caça",
		["Idle Hall Exit"] = "Saída do Idle Hall",
		-- the orange labels over the city portals (cityportals_config.lua `label`, cityportals_fx.lua)
		["Your Hideout"] = "Seu Hideout",
		["Guild Hall"] = "Guild Hall",
		["Ember Memorial"] = "Ember Memorial",
		["World Boss Arena"] = "Arena do Chefe de mundo",
		["Ashen Chronicle"] = "Ashen Chronicle",
		["Ember Descent"] = "Ember Descent",
		["Raid: Ashen Sepulchre"] = "Raid: Ashen Sepulchre",
		["Guild Siege"] = "Guild Siege",
		-- a character who logs in inside a retired Hall of Services (npc_booths.lua)
		["The Hall of Services is closed: you were brought to the temple. Its NPCs stand in the market of the teleport room, its portals at the temple."] =
			"O Salão de Serviços fechou: você foi trazido ao templo. Os NPCs dele ficam no mercado da sala de teleportes, os portais no templo.",
		-- one loot line per kill (lootline_core.lua, pouches_core.lua summary)
		["Loot of %s: %s"] = "Loot de %s: %s",
		["nothing"] = "nada",
		["nothing (due to low stamina)"] = "nada (stamina baixa)",
		["a creature"] = "uma criatura",
		["Looted: %s"] = "Coletado: %s",
		["%s is full"] = "%s está cheio",
		["%d to your %s"] = "%d para seu %s",
		["%d to your backpack"] = "%d para sua mochila",
		["%s: %d"] = "%s: %d",
		["Backpack organized. %s."] = "Mochila organizada. %s.",
		["Nothing to organize: your backpack holds nothing for your pouches."] =
			"Nada para organizar: sua mochila não tem nada para suas bolsas.",
		["Organize needs an Orbs Pouch, a Gem Pouch, a Rift Key Pouch or a Rune Bag. The Store sells them."] =
			"Para organizar, você precisa de uma Orbs Pouch, Gem Pouch, Rift Key Pouch ou Rune Bag. Elas são vendidas na Loja.",
		["%d left in the corpse, no room"] = "%d ficou no corpo, sem espaço",
		[" and %d more"] = " e mais %d",
		["Step in to go back to your temple. Characters who stand idle in town are moved to this hall."] =
			"Entre para voltar ao seu templo. Personagens parados na cidade são levados a este salão.",
		["Step in to enter this hunting area; the portal refuses characters below its level. Its exit portal leads back here."] =
			"Entre para ir a esta área de caça; o portal recusa personagens abaixo do nível dela. O portal de saída dela traz você de volta aqui.",
		["Ember Descent Portal"] = "Portal da Ember Descent",
		["Step in to open the Ember Descent: a roguelike trial for level 100+, alone or with up to three party members."] =
			"Entre para abrir a Ember Descent: um desafio roguelike para nível 100+, sozinho ou com até três membros do grupo.",
		["Raid Portal"] = "Portal da Raid",
		["Step in to open the raid window: the Ashen Sepulchre alone or with a party of up to 15, level 800+."] =
			"Entre para abrir a janela da raid: o Ashen Sepulchre sozinho ou com um grupo de até 15, nível 800+.",
		["Step in to reach a chapter area of the Ashen Chronicle that the story has opened. Its exit portal leads to your temple."] =
			"Entre para chegar a uma área de capítulo da Ashen Chronicle que a história abriu. O portal de saída dela leva ao seu templo.",
		["Open while a world boss is awake: step in to join the fight in its arena. The arena's exit portal leads to your temple."] =
			"Aberto enquanto um chefe de mundo está desperto: entre para lutar na arena dele. O portal de saída da arena leva ao seu templo.",
		["Step in to visit the Ember Memorial: the season's realm firsts, its records and its fallen. Its exit portal leads to your temple."] =
			"Entre para visitar o Ember Memorial: as primeiras conquistas do reino na temporada, os recordes e os caídos. O portal de saída dele leva ao seu templo.",
		["Open while a guild siege runs: members of a signed-up guild step in to reach their base. The base's exit portal leads to your temple."] =
			"Aberto enquanto um guild siege acontece: membros de uma guild inscrita entram para chegar à base dela. O portal de saída da base leva ao seu templo.",
		["Only the owner of this hideout may open its depot."] = "Só o dono deste hideout pode abrir o depot dele.",
		["This depot cannot open here. Use a town depot."] = "Este depot não abre aqui. Use um depot da cidade.",
		["Nothing can be left on a hideout's floor."] = "Nada pode ser deixado no chão de um hideout.",
		["No such character."] = "Esse personagem não existe.",
		["Tester characters cannot trade on the market."] = "Personagens tester não podem negociar no market.",
		["Closed test mode is off: the testers do not play this."] = "O modo teste fechado está desligado: os testers não jogam isto.",
		["Testers and players are never mixed."] = "Testers e jogadores nunca se misturam.",
		["The testers play the siege through the staff helper, not through the sign-up."] = "Os testers jogam o siege pelo helper da equipe, não pela inscrição.",
		["Your guild owns a guild hall now (free for the test guilds)."] = "Sua guilda tem um guild hall agora (de graça para as guildas de teste).",
		["Closed test mode went off."] = "O modo teste fechado foi desligado.",
		["The testers' guild boss waits: the arenas are kept for the players."] = "O guild chefe dos testers espera: as arenas ficam reservadas para os jogadores.",
		["The testers wait: the halls are kept for the players."] = "Os testers esperam: os salões ficam reservados para os jogadores.",
		["The world boss is the players' event: the testers do not enter it."] = "O chefe de mundo é o evento dos jogadores: os testers não entram nele.",
		["Testers do not use this queue: it matches players."] = "Testers não usam esta fila: ela junta jogadores.",
		["Tester characters cannot send mail."] = "Personagens tester não podem enviar correio.",
		["Mail to tester characters is not delivered."] = "Correio para personagens tester não é entregue.",
		["Autoloot list cleaned."] = "Lista do autoloot limpa.",
		["The item %s does not exist!"] = "O item %s não existe!",
		["The item %s already exists!"] = "O item %s já está na lista!",
		["Your auto loot only allows you to add %d items."] = "Seu autoloot só permite adicionar %d itens.",
		["Perfect you have added to the list: %s"] = "Pronto, você adicionou à lista: %s",
		["Perfect, you have removed from the list: %s"] = "Pronto, você removeu da lista: %s",
		["The item %s does not exist in the list."] = "O item %s não está na lista.",
		["Unknown auto loot action."] = "Ação de autoloot desconhecida.",
		["Rarity autoloot: no room or capacity, left in the corpse."] =
			"Rarity Autoloot: sem espaço ou capacidade, ficou no corpo.",
		["Catacombs are not available on this server."] = "As Catacombs não estão disponíveis neste servidor.",
		["The inviting player is no longer online."] = "O jogador que convidou não está mais online.",
		["That party no longer exists."] = "Esse grupo não existe mais.",
		["You are already in a party."] = "Você já está em um grupo.",
		["You could not join the party."] = "Você não conseguiu entrar no grupo.",
		["The %s is unlocked: you can play this character fully now."] =
			"O %s está desbloqueado: agora você pode jogar com este personagem por completo.",
		["Every class is open to every account."] = "Todas as classes estão abertas para todas as contas.",
		["You switched for free: you are now %s. This was your only free switch; from now on only the store's Vocation Change changes it."] =
			"Você trocou de graça: agora você é %s. Essa foi sua única troca grátis; daqui em diante só o Vocation Change da loja muda isso.",
		["The vein is gone."] = "O veio sumiu.",
		["The corpse is gone."] = "O corpo sumiu.",
		["With %s %d you only get %s materials here (%s %d for more)."] =
			"Com %s %d você só consegue materiais %s aqui (%s %d para mais).",
		["You found a charm: %s%s."] = "Você achou um charm: %s%s.",
		[" (in your inbox)"] = " (na sua caixa de entrada)",
		["Last Ember: the Gravewarden's Seal kept you alive."] = "Last Ember: o Gravewarden's Seal te manteve vivo.",
		["Your unique ring or amulet was renewed and put in your backpack. Put it on again."] =
			"Seu anel ou amuleto único foi renovado e colocado na sua mochila. Equipe-o de novo.",
		["Your unique weapon was renewed and put in your backpack. Put it on again."] =
			"Sua arma única foi renovada e colocada na sua mochila. Equipe-a de novo.",
		["Another %s! Yours gains %d pet experience."] = "Outro %s! O seu ganha %d de experiência de pet.",
		["New pet: %s! Open Hero > Pets to call it."] = "Pet novo: %s! Abra Herói > Pets para chamá-lo.",
		["Your pet mends you (+%.0f)."] = "Seu pet te cura (+%.0f).",
		["Your minions rest until you leave the protection zone."] =
			"Seus lacaios descansam até você sair da zona de proteção.",
		["You are full."] = "Você está cheio.",
		["Your title is hidden."] = "Seu título está oculto.",
		["Your guild's aura is yours to wear while you are in the guild (outfit window)."] =
			"A aura da sua guilda é sua para usar enquanto você estiver na guilda (janela de outfit).",
		["The guild hall cannot be built right now. Tell a gamemaster."] =
			"O guild hall não pode ser construído agora. Avise um gamemaster.",
		["Welcome to the hall of %s.%s"] = "Bem-vindo ao hall de %s.%s",
		[" The rent is unpaid: the upgrades are locked."] = " O aluguel não foi pago: as melhorias estão bloqueadas.",
		[" The rent is due: pay it before the upgrades lock."] =
			" O aluguel venceu: pague antes que as melhorias sejam bloqueadas.",
		["You are not a member of this hall's guild."] = "Você não é membro da guilda deste hall.",
		["The crafting bench is locked."] = "A crafting bench está bloqueada.",
		["Journey objective done: %s (%s)."] = "Objetivo da jornada concluído: %s (%s).",
		["%s: chapter %d, %s, complete! Rewards: %s."] = "%s: capítulo %d, %s, completo! Recompensas: %s.",
		["none"] = "nada",
		["%s milestone: %s. Unlocked for your whole account: %s."] =
			"Marco de %s: %s. Desbloqueado para toda a sua conta: %s.",
		["%s has ended. This character is now an Eternal character: it keeps its level, skills, items and passive tree and can trade with other Eternal characters."] =
			"%s acabou. Este personagem agora é um personagem Eterno: ele mantém nível, skills, itens e árvore passiva e pode negociar com outros personagens Eternos.",
		["The season"] = "A temporada",
		["The season could not be joined right now: nothing was removed. Try again in a moment."] =
			"Não foi possível entrar na temporada agora: nada foi removido. Tente de novo em instantes.",
		["Joining the season could not be saved right now. Log in again in a moment: it is finished then, or undone with everything you had."] =
			"Não foi possível salvar a entrada na temporada agora. Entre de novo no jogo em instantes: ela é concluída, ou desfeita com tudo o que você tinha.",
		["Joining the season was interrupted and undone: this character keeps everything it had."] =
			"A entrada na temporada foi interrompida e desfeita: este personagem continua com tudo o que tinha.",
		["Welcome to %s! %s is now a season character %s. The season ends in %s. Adventure > Season shows your milestones."] =
			"Bem-vindo a %s! %s agora é um personagem de temporada %s. A temporada acaba em %s. Aventura > Temporada mostra seus marcos.",
		["%s %s: %s left. Adventure > Season shows your milestones."] =
			"%s %s: faltam %s. Aventura > Temporada mostra seus marcos.",
		["%s is running. This character can still join it: Adventure > Season in the menu."] =
			"%s está rolando. Este personagem ainda pode entrar: Aventura > Temporada no menu.",
		["Mode: %s. It holds until %s ends."] = "Modo: %s. Ele vale até %s acabar.",
		["You have fallen. %s is no longer a Hardcore character: it stays on the %s ladder as fallen and plays on as an Eternal character, with everything it has."] =
			"Você caiu. %s não é mais um personagem Hardcore: ele fica no ranking de %s como caído e continua como personagem Eterno, com tudo o que tem.",
		["Hardcore: you cannot be hurt for %d seconds after logging in."] =
			"Hardcore: você não pode ser ferido por %d segundos depois de entrar.",
		["You already claimed this reward."] = "Você já pegou essa recompensa.",
		["Something went wrong. Try again later."] = "Algo deu errado. Tente novamente mais tarde.",
		["You do not have enough Tower Points yet."] = "Você ainda não tem Tower Points suficientes.",
		["You claimed the %d point Infinity Tower reward."] = "Você pegou a recompensa de %d pontos da Infinity Tower.",
		["Tower Season %d ends %s. Last season paid out: %s."] =
			"A Tower Season %d acaba em %s. Última temporada paga: %s.",
		["Coming soon"] = "Em breve",
		["You are already inside the tower."] = "Você já está dentro da torre.",
		-- O1192: the content of the acts
		["%s opens when your story reaches %s, or at level %d."] = "%s: abre quando a sua história chega ao ponto certo (%s) ou no nível %d.",
		["Mission complete: %s. You received crafting orbs."] = "Quest completa: %s. Você recebeu orbes de criação.",
		["You need level %d to enter the Infinity Tower."] = "Você precisa do nível %d para entrar na Infinity Tower.",
		["Only the party leader can start the tower."] = "Só o líder do grupo pode começar a torre.",
		["All tower arenas are busy. Try again in a moment."] =
			"Todas as arenas da torre estão ocupadas. Tente de novo daqui a pouco.",
		["Welcome to the Infinity Tower. Floor 1 starts in %d seconds. The exit portal at the south wall or the Leave button of the floor panel takes you out."] =
			"Bem-vindo à Infinity Tower. O andar 1 começa em %d segundos. O portal de saída junto à parede sul ou o botão Sair do painel do andar te tira de lá.",
		["You left the Infinity Tower. You cleared %d floor(s)."] = "Você saiu da Infinity Tower. Você concluiu %d andar(es).",
		["You left the Infinity Tower."] = "Você saiu da Infinity Tower.",
		["You leave the tower in %d seconds."] = "Você sai da torre em %d segundos.",
		["Goal: kill every monster of a floor to open the next one; every %dth floor is a boss floor. Stay in the open middle to kite; the pillars and braziers along the walls are cover."] =
			"Objetivo: mate todos os monstros do andar para abrir o próximo; todo %dº andar é de chefe. Fique no meio aberto para fugir dos golpes; os pilares e braseiros junto às paredes são cobertura.",
		["The tower arena is not ready. Tell a game master."] = "A arena da torre não está pronta. Avise um game master.",
		["You are not inside the tower."] = "Você não está dentro da torre.",
		["Next floor now is not available."] = "Próximo andar agora não está disponível.",
		["The next floor can be called only when this one is cleared."] = "O próximo andar só pode ser chamado quando este estiver limpo.",
		["Only the run leader can call the next floor."] = "Só o líder da corrida pode chamar o próximo andar.",
		["A boss floor is next: get ready, it starts by itself."] = "O próximo andar é de chefe: prepare-se, ele começa sozinho.",
		["Wait a moment before calling the next floor again."] = "Espere um momento antes de chamar o próximo andar de novo.",
		["%s calls the next floor now."] = "%s chama o próximo andar agora.",
		["Floor %d cleared! Next floor in %d seconds."] = "Andar %d concluído! O próximo andar começa em %d segundos.",
		["Floor %d reward: %s."] = "Recompensa do andar %d: %s.",
		["First clear of floor %d this season: %s."] = "Primeira conclusão do andar %d nesta temporada: %s.",
		["Next reward: floor %d, %s (first clear this season: %s)."] =
			"Próxima recompensa: andar %d, %s (primeira conclusão nesta temporada: %s).",
		["Next reward: floor %d, first clear this season: %s."] =
			"Próxima recompensa: andar %d, primeira conclusão nesta temporada: %s.",
		["Next reward: floor %d, %s."] = "Próxima recompensa: andar %d, %s.",
		["You are not in the arena queue."] = "Você não está na fila da arena.",
		["Arena: FIGHT!"] = "Arena: LUTEM!",
		["The fight starts in %d seconds."] = "A luta começa em %d segundos.",
		["Choose 1v1, 2v2 or 3v3."] = "Escolha 1v1, 2v2 ou 3v3.",
		["PvP Season %d has ended: you finished %s (%s, rating %d).%s"] =
			"A Temporada PvP %d acabou: você terminou em %s (%s, rating %d).%s",
		[" Title: %s."] = " Título: %s.",
		["You are not in the battleground queue."] = "Você não está na fila do battleground.",
		["Battleground: you seem inactive. Move or fight, or you are removed as a deserter in %d seconds."] =
			"Battleground: você parece inativo. Mexa-se ou lute, ou você será removido como desertor em %d segundos.",
		["Battleground: turn secure mode off to fight back."] = "Battleground: desligue o secure mode para revidar.",
		["The wells open in %d seconds."] = "Os poços abrem em %d segundos.",
		["That player is protected for a moment."] = "Esse jogador está protegido por um momento.",
		["Only %d characters from the same connection can be online at once."] =
			"Só %d personagens da mesma conexão podem estar online ao mesmo tempo.",
		["Another character from your connection is online: dungeons, the Infinity Tower and PvP are blocked for both (max %d characters)."] =
			"Outro personagem da sua conexão está online: dungeons, a Infinity Tower e o PvP estão bloqueados para os dois (máximo %d personagens).",
		["Presence check failed. You were taken to the temple."] =
			"A verificação de presença falhou. Você foi levado ao templo.",
		["Presence check failed."] = "A verificação de presença falhou.",
		["No event is active today. Check the calendar on the login screen."] =
			"Nenhum evento está ativo hoje. Veja o calendário na tela de login.",
		["Your position: %d, %d, %d."] = "Sua posição: %d, %d, %d.",
		["The spellbook is already opening."] = "O spellbook já está abrindo.",
		["%s - %s. Fits %s spells. Socket it in the spell supports window (Hero > Spell Supports).%s"] =
			"%s - %s. Serve em magias de %s. Encaixe na janela de spell supports (Herói > Spell Supports).%s",
		[" To combine three into one of the next level: use the stack, then left-click the same stack."] =
			" Para juntar três em uma do nível seguinte: use a pilha e depois clique com o botão esquerdo na mesma pilha.",
		["You need three runes of the same support and level to combine them."] =
			"Você precisa de três runas do mesmo suporte e nível para juntá-las.",
		["Combine runes you own: in your backpack, your purse or your depot."] =
			"Junte runas que são suas: na mochila, na bolsa ou no depot.",
		["This rune is locked. Unlock it at the crafting bench to combine it."] =
			"Esta runa está trancada. Destranque na bancada de criação para juntá-la.",
		["Mythic runes are the best there are; they cannot be combined."] =
			"Runas Míticas são as melhores que existem; não podem ser juntadas.",
		["Switching loadout... stand still."] = "Trocando de loadout... fique parado.",
		["Your last loadout switch was interrupted by a server restart and was undone."] =
			"Sua última troca de loadout foi interrompida por um reinício do servidor e foi desfeita.",
		["You found %s, a piece of %s.%s"] = "Você achou %s, uma peça de %s.%s",
		[" Your backpack was full: it is in your inbox."] = " Sua mochila estava cheia: está na sua caixa de entrada.",
		["%sUse the %s on an item: choose \"Use with\" on the orb, then click an item or a Rift Key in your backpack. The crafting bench (Trade > Crafting Bench) shows a preview first."] =
			"%sUse o %s num item: escolha \"Use with\" no orbe, depois clique num item ou numa Rift Key na sua mochila. A Crafting Bench (Comércio > Crafting Bench) mostra uma prévia antes.",
		["That cannot carry modifiers. "] = "Isso não pode ter modificadores. ",
		["Crafting opens at level %d."] = "O crafting abre no nível %d.",
		["Rift Atlas: %s completed, +%d point%s."] = "Rift Atlas: %s completado, +%d ponto%s.",
		["Waystone Atlas: %s completed, +%d point%s."] = "Waystone Atlas: %s completado, +%d ponto%s.",
		["The way is sealed."] = "O caminho está selado.",
		["%s is for level %d and above."] = "%s é para o nível %d ou mais.",
		["%s. The portal beside you leads back to the temple."] = "%s. O portal ao seu lado leva de volta ao templo.",
		["%s. The portal beside you leads back to the hunt."] = "%s. O portal ao seu lado leva de volta à caçada.",
		["%s declared war on your guild (%s). Answer it in Adventure > Guild Wars before it expires in %s."] =
			"%s declarou guerra à sua guilda (%s). Responda em Aventura > Guerras de guild antes que expire em %s.",
		["Leaderboard: %s place on the %s board last week. You hold the title %s this week.%s"] =
			"Leaderboard: %s lugar no ranking de %s na semana passada. Você tem o título %s nesta semana.%s",
		[" Reward in your inbox: %s."] = " Recompensa na sua caixa de entrada: %s.",

		-- Rifts, Omens, Ascended arenas, the Descent, the raid, guild sieges, world and guild bosses (rift.lua, uber.lua, descent.lua, raid.lua, siege.lua, worldboss.lua, guildboss.lua)
		["Omen Keys are not installed on this server (tools/install_omens.py)."] =
			"As Omen Keys não estão instaladas neste servidor (tools/install_omens.py).",
		["You left your rift: its key is spent."] = "Você saiu do seu rift: a chave dele foi gasta.",
		["%s: %d gold to your bank, %d Orb%s of Upheaval, %d Orb%s of Fate%s%s.%s"] =
			"%s: %d de ouro no seu banco, %d Orb%s of Upheaval, %d Orb%s of Fate%s%s.%s",
		["Guardian's reward (the chest was not opened, it was sent to you)"] =
			"Recompensa do guardião (o baú não foi aberto, foi enviada para você)",
		["Rift reward (the chest was not opened, it was sent to you)"] =
			"Recompensa do rift (o baú não foi aberto, foi enviada para você)",
		["Guardian's chest"] = "Baú do guardião",
		["Rift chest"] = "Baú do rift",
		["The coffer does not answer you."] = "O cofre não te responde.",
		["The coffer's seal has gone cold."] = "O selo do cofre esfriou.",
		["The coffer is still sealed: %d guard%s left."] = "O cofre continua selado: resta(m) %d guarda%s.",
		["You are already inside a rift."] = "Você já está dentro de um rift.",
		["You cannot open a rift while you are in a fight."] = "Você não pode abrir um rift enquanto está em luta.",
		["You cannot open a rift from here."] = "Você não pode abrir um rift daqui.",
		["This rift key is broken."] = "Esta rift key está quebrada.",
		["No monsters answer this rift. Tell a gamemaster."] =
			"Nenhum monstro responde a este rift. Avise um gamemaster.",
		["The key could not be used."] = "A chave não pôde ser usada.",
		["This omen key is silent."] = "Esta omen key está em silêncio.",
		["The guardian does not answer. Tell a gamemaster."] = "O guardião não responde. Avise um gamemaster.",
		["You need %d omen fragments to bind an Omen Key (you carry %d)."] =
			"Você precisa de %d fragmentos de omen para formar uma Omen Key (você carrega %d).",
		["Omen Keys are not installed on this server."] = "As Omen Keys não estão instaladas neste servidor.",
		["The fragments could not be bound."] = "Os fragmentos não puderam ser unidos.",
		["The chest is empty."] = "O baú está vazio.",
		["This chest is not yours."] = "Este baú não é seu.",
		["You already took your share."] = "Você já pegou a sua parte.",
		["The rift's experience is spent for now: kills give less until more time passes."] =
			"A experiência do rift se esgotou por enquanto: as mortes dão menos até passar mais tempo.",
		["A %s drops from %s!"] = "Um %s cai de %s!",
		["%s: an %s.%s"] = "%s: um %s.%s",
		["You found"] = "Você achou",
		[" It is in your inbox."] = " Está na sua caixa de entrada.",
		["%s: %s.%s"] = "%s: %s.%s",
		["You received a sigil"] = "Você recebeu um sigilo",
		["The guardian's death leaves something behind"] = "A morte do guardião deixa algo para trás",
		["The sealed rift leaves something behind"] = "O rift selado deixa algo para trás",
		["Your last arena was interrupted by a server restart, so its sigil is returned"] =
			"Sua última arena foi interrompida por um reinício do servidor, então o sigilo foi devolvido",
		["The arena did not answer, so your sigil is returned"] =
			"A arena não respondeu, então seu sigilo foi devolvido",
		["%d shards bind together"] = "%d fragmentos se unem",
		["Three relics burn into one"] = "Três relíquias se fundem em uma",
		["Staff"] = "Staff",
		["Spoils of %s: %d gold to your bank, %d Orbs of Upheaval, %d Orbs of Fate%s%s%s.%s"] =
			"Espólios de %s: %d de ouro no seu banco, %d Orbs of Upheaval, %d Orbs of Fate%s%s%s.%s",
		["The Ascended arenas are closed."] = "As arenas Ascended estão fechadas.",
		["You are already inside an Ascended arena."] = "Você já está dentro de uma arena Ascended.",
		["You must stand in a protection zone to use a sigil."] =
			"Você precisa estar numa zona de proteção para usar um sigilo.",
		["You cannot use a sigil while you are in a fight."] = "Você não pode usar um sigilo enquanto está em luta.",
		["You cannot use a sigil from here."] = "Você não pode usar um sigilo daqui.",
		["You need level %d to face %s."] = "Você precisa do nível %d para enfrentar %s.",
		["Wait a moment."] = "Espere um momento.",
		["This sigil is silent."] = "Este sigilo está em silêncio.",
		["The sigil cannot be used now."] = "O sigilo não pode ser usado agora.",
		["The Ember Gate opens for you in %d seconds."] = "O Ember Gate abre para você em %d segundos.",
		["You need %d of these shards to bind an Ascended Sigil (you carry %d)."] =
			"Você precisa de %d destes fragmentos para formar um Ascended Sigil (você carrega %d).",
		["Ascended Sigils are not installed on this server."] =
			"Os Ascended Sigils não estão instalados neste servidor.",
		["The chest spills %d embers and %d gold (to your bank)."] =
			"O baú solta %d embers e %d de ouro (no seu banco).",
		["You do not have enough embers."] = "Você não tem embers suficientes.",
		["You carry no curse."] = "Você não carrega nenhuma maldição.",
		["Choose your boon first."] = "Escolha sua bênção primeiro.",
		["%s is lifted."] = "%s foi removida.",
		["The altar has taken its due from you."] = "O altar já cobrou o que era devido de você.",
		["You earned the title \"%s\"."] = "Você ganhou o título \"%s\".",
		["%s Depth %d of %d. Rewards: %s."] = "%s Profundidade %d de %d. Recompensas: %s.",
		["The Descent is conquered!"] = "A Descent foi conquistada!",
		["You fell in the Descent."] = "Você caiu na Descent.",
		["The embers burned out."] = "As brasas se apagaram.",
		["The embers would not rise."] = "As brasas não quiseram acender.",
		["You left the Descent."] = "Você saiu da Descent.",
		["The Descent closes for a restart."] = "A Descent se fecha para um reinício.",
		["The Phoenix Ember flares: you rise again."] = "A Phoenix Ember se acende: você se levanta de novo.",
		["The altar is cold."] = "O altar está frio.",
		["The chest is empty: its embers and gold are yours already."] =
			"O baú está vazio: as embers e o ouro dele já são seus.",
		["Your last descent was interrupted by a server restart."] =
			"Sua última descida foi interrompida por um reinício do servidor.",
		["You cannot leave the Descent while you are in a fight."] =
			"Você não pode sair da Descent enquanto está em luta.",
		["Spoils of %s: %s.%s"] = "Espólios de %s: %s.%s",
		["You helped slay %s. You looted it already this week: no spoils until the reset."] =
			"Você ajudou a matar %s. Você já saqueou nesta semana: sem espólios até o reset.",
		["You fell. The fight goes on without you; the doors open when it ends."] =
			"Você caiu. A luta continua sem você; as portas abrem quando ela acabar.",
		["Stand next to the Font of Ash."] = "Fique ao lado da Font of Ash.",
		["The Font of Ash washes the hex away."] = "A Font of Ash lava a maldição.",
		["You carry no hex."] = "Você não carrega nenhuma maldição.",
		["Your raid was interrupted. Its progress is saved: continue it from the raid window."] =
			"Sua raid foi interrompida. O progresso está salvo: continue pela janela da raid.",
		["You cannot leave in the middle of a boss fight."] = "Você não pode sair no meio de uma luta contra chefe.",
		["You wake up in your guild's base. The gate leads back into the fight."] =
			"Você acorda na base da sua guilda. O portão leva de volta para a luta.",
		["You struck down %s: +%d points for %s."] = "Você derrubou %s: +%d pontos para %s.",
		["%s struck you down. You wake up in your base in %d seconds."] =
			"%s te derrubou. Você acorda na sua base em %d segundos.",
		["%s (%s) struck down %s."] = "%s (%s) derrubou %s.",
		["You were struck down. You wake up in your base in %d seconds."] =
			"Você foi derrubado. Você acorda na sua base em %d segundos.",
		["Guild siege reward (%s): %d gold to your bank%s%s.%s"] =
			"Recompensa do guild siege (%s): %d de ouro no seu banco%s%s.%s",
		["winner"] = "vencedor",
		["participant"] = "participante",
		["No guild siege reward: you need %d seconds in the siege while the match runs (you had %d)."] =
			"Sem recompensa do guild siege: você precisa de %d segundos no siege durante a partida (você teve %d).",
		["You cannot join the guild siege while another character from your connection is online (multi-client). Log the other character out first."] =
			"Você não pode entrar no guild siege enquanto outro personagem da sua conexão está online (multi-client). Deslogue o outro personagem primeiro.",
		["Guild siege: this is the %s base of %s. %s Turn your secure mode off to attack. The forcefield at the back of the room leads home."] =
			"Guild siege: esta é a base %s de %s. %s Desligue o secure mode para atacar. O campo de força no fundo da sala leva para casa.",
		["north"] = "norte",
		["east"] = "leste",
		["south"] = "sul",
		["west"] = "oeste",
		["The gate opens in %d seconds."] = "O portão abre em %d segundos.",
		["The gate leads into the arena."] = "O portão leva para a arena.",
		["World boss reward (%.1f%% of the contribution: %s damage, %s healing, %s tanking%s): %d gold to your bank, %s.%s"] =
			"Recompensa do chefe de mundo (%.1f%% da contribuição: %s de dano, %s de cura, %s de tank%s): %d de ouro no seu banco, %s.%s",
		["You earned the title %s (%s %s) for %d days."] = "Você ganhou o título %s (%s %s) por %d dias.",
		["You did too little of the damage for a share of the spoils."] =
			"Você causou pouco dano para receber parte dos espólios.",

		-- Mentors and referrals (mentor.lua, mentor_core.lua, mentor_config.lua messages; referral.lua, referral_config.lua messages)
		["now"] = "agora",
		["%d day"] = "%d dia",
		["%d days"] = "%d dias",
		["%d hour"] = "%d hora",
		["%d hours"] = "%d horas",
		["%d minute"] = "%d minuto",
		["Only accounts up to %d days old can pick a mentor."] = "Só contas com até %d dias podem escolher um mentor.",
		["Only characters up to level %d can pick a mentor."] =
			"Só personagens até o nível %d podem escolher um mentor.",
		["Your referrer's character %s is now your mentor. You can dismiss them in Social > Mentors."] =
			"%s, personagem de quem te indicou, agora é seu mentor. Você pode dispensá-lo em Social > Mentores.",
		["This account cannot take part right now."] = "Esta conta não pode participar agora.",
		["Bought: %s."] = "Comprado: %s.",
		["You can pick another mentor in %s."] = "Você pode escolher outro mentor em %s.",
		["Cosmetics are not available right now."] = "Os cosméticos não estão disponíveis agora.",
		["The mentor system is off."] = "O sistema de mentores está desligado.",
		["You dismissed your mentor %s."] = "Você dispensou seu mentor %s.",
		["Your apprentice %s dismissed you."] = "Seu aprendiz %s te dispensou.",
		["This mentor has no free place."] = "Este mentor não tem vaga livre.",
		["This character has graduated already."] = "Este personagem já se formou.",
		["You graduated from your mentor %s: %s."] = "Você se formou com seu mentor %s: %s.",
		["Your apprentice %s graduated! +%d Mentor Marks."] = "Seu aprendiz %s se formou! +%d Mentor Marks.",
		["%s reached level %d and leaves the mentorship (not enough time hunting together for a reward)."] =
			"%s chegou ao nível %d e sai da mentoria (pouco tempo caçando juntos para uma recompensa).",
		["Release your apprentices first."] = "Libere seus aprendizes primeiro.",
		["You already have a mentor."] = "Você já tem um mentor.",
		["+1 Mentor Mark for hunting with your apprentice (%d / %d today)."] =
			"+1 Mentor Mark por caçar com seu aprendiz (%d / %d hoje).",
		["Invitation sent to %s."] = "Convite enviado para %s.",
		["%s invites you to be their apprentice: Social > Mentors."] =
			"%s te convida para ser aprendiz: Social > Mentores.",
		["A character with a mentor cannot mentor."] = "Um personagem com mentor não pode ser mentor.",
		["A mentor cannot pick a mentor."] = "Um mentor não pode escolher um mentor.",
		["%s is now your mentor. Hunt together for the bonus: +%d%% experience and %d%% less damage taken."] =
			"%s agora é seu mentor. Cacem juntos pelo bônus: +%d%% de experiência e %d%% menos dano recebido.",
		["%s is now your apprentice."] = "%s agora é seu aprendiz.",
		["This character has had %d mentors already."] = "Este personagem já teve %d mentores.",
		["To mentor, your account must be at least %d days old."] =
			"Para ser mentor, sua conta precisa ter pelo menos %d dias.",
		["This mentor cannot take apprentices right now."] = "Este mentor não pode aceitar aprendizes agora.",
		["This character must be level %d to mentor."] = "Este personagem precisa ter nível %d para ser mentor.",
		["To mentor, your account needs %d hours of play."] = "Para ser mentor, sua conta precisa de %d horas de jogo.",
		["To mentor, a character of your account must have reached level %d."] =
			"Para ser mentor, um personagem da sua conta precisa ter chegado ao nível %d.",
		["Staff characters cannot mentor."] = "Personagens da staff não podem ser mentores.",
		["Your apprentice %s: %s. +%d Mentor Marks."] = "Seu aprendiz %s: %s. +%d Mentor Marks.",
		["Your apprentice %s: %s. Monthly marks limit reached."] =
			"Seu aprendiz %s: %s. Limite mensal de marks atingido.",
		["Your apprentice %s: %s. No marks: hunt together first."] =
			"Seu aprendiz %s: %s. Sem marks: cacem juntos primeiro.",
		["This mentor has taken enough new apprentices this month."] =
			"Este mentor já aceitou aprendizes novos suficientes neste mês.",
		["That apprentice is not yours."] = "Esse aprendiz não é seu.",
		["That invitation is gone."] = "Esse convite não existe mais.",
		["That mentor is gone."] = "Esse mentor não existe mais.",
		["No room for it: free some space first."] = "Sem espaço para isso: libere espaço primeiro.",
		["This mentor takes no new apprentices right now."] = "Este mentor não aceita aprendizes novos agora.",
		["Not enough Mentor Marks."] = "Mentor Marks insuficientes.",
		["This character is not a mentor."] = "Este personagem não é mentor.",
		["That player is not online."] = "Esse jogador não está online.",
		["You own this already."] = "Você já tem isso.",
		["You were linked to this mentor before."] = "Você já foi ligado a este mentor antes.",
		["This character is already a mentor."] = "Este personagem já é mentor.",
		["You are a mentor now. New players can find you in Social > Mentors."] =
			"Agora você é mentor. Jogadores novos podem te achar em Social > Mentores.",
		["You released %s."] = "Você liberou %s.",
		["Your mentor %s released you."] = "Seu mentor %s te liberou.",
		["You are no longer a mentor."] = "Você não é mais mentor.",
		["You cannot mentor your own account."] = "Você não pode ser mentor da sua própria conta.",
		["A mentor and an apprentice cannot share an e-mail domain."] =
			"Um mentor e um aprendiz não podem dividir um domínio de e-mail.",
		["A mentor and an apprentice cannot share a connection."] =
			"Um mentor e um aprendiz não podem dividir uma conexão.",
		["Mentor card saved."] = "Cartão de mentor salvo.",
		["Staff accounts take no part in the mentor system."] =
			"Contas da staff não participam do sistema de mentores.",
		["Unknown offer."] = "Oferta desconhecida.",
		["Weekly limit reached for this offer."] = "Limite semanal atingido para esta oferta.",
		["This account already has a referrer."] = "Esta conta já tem quem a indicou.",
		["That is not a referral code."] = "Isso não é um código de indicação.",
		["You cannot use the code of an account you referred."] =
			"Você não pode usar o código de uma conta que você indicou.",
		["The referral program is off."] = "O programa de indicação está desligado.",
		["Welcome gift for joining with a referral code: %s and the title %s."] =
			"Presente de boas-vindas por entrar com um código de indicação: %s e o título %s.",
		["Part of your welcome gift did not fit: it waits in your depot inbox."] =
			"Parte do seu presente de boas-vindas não coube: ela espera na caixa de entrada do seu depot.",
		["Your welcome gift could not be given: log in again."] =
			"Seu presente de boas-vindas não pôde ser entregue: entre de novo.",
		["Referral code accepted: you were referred by %s."] = "Código de indicação aceito: você foi indicado por %s.",
		["This referral code has reached its limit of new friends for this month."] =
			"Este código de indicação atingiu o limite de novos amigos deste mês.",
		["Reach level %d with any character of this account to get your referral code."] =
			"Chegue ao nível %d com qualquer personagem desta conta para ganhar seu código de indicação.",
		["This account has no creation date, so it cannot enter a referral code."] =
			"Esta conta não tem data de criação, então não pode usar um código de indicação.",
		["You cannot use your own referral code."] = "Você não pode usar seu próprio código de indicação.",
		["Your friend %s reached level %d: you received %s."] = "Seu amigo %s chegou ao nível %d: você recebeu %s.",
		["This referral code cannot be used right now."] = "Este código de indicação não pode ser usado agora.",
		["Staff accounts cannot refer players."] = "Contas da staff não podem indicar jogadores.",
		["The referral code entered at account creation was not accepted: %s"] =
			"O código de indicação usado na criação da conta não foi aceito: %s",
		["This referral code cannot be used by an account with the same e-mail domain as its owner."] =
			"Este código de indicação não pode ser usado por uma conta com o mesmo domínio de e-mail do dono.",
		["This referral code cannot be used from the same connection as its owner."] =
			"Este código de indicação não pode ser usado da mesma conexão do dono.",
		["Staff accounts cannot take part in the referral program."] =
			"Contas da staff não podem participar do programa de indicação.",
		["%d of your friends reached level %d: you received %s."] =
			"%d dos seus amigos chegaram ao nível %d: você recebeu %s.",
		["Referral codes can only be entered in the first %d days of a new account."] =
			"Códigos de indicação só podem ser usados nos primeiros %d dias de uma conta nova.",
		["No account has this referral code."] = "Nenhuma conta tem este código de indicação.",
		["Your friend %s reached level %d, but the referral rules refused the reward (a banned account, a shared connection or a shared payer)."] =
			"Seu amigo %s chegou ao nível %d, mas as regras de indicação recusaram a recompensa (uma conta banida, uma conexão ou um pagador em comum).",
		["Your friend %s reached level %d. Monthly reward limit reached: the reward waits for next month."] =
			"Seu amigo %s chegou ao nível %d. Limite mensal de recompensas atingido: a recompensa espera o próximo mês.",

		-- More chat lines: professions, battleground and arena queues, builds and the Chaos Pact, world boss and siege gates, rifts, multi-client (professions.lua, battleground.lua, arena.lua, pact.lua, pact_config.lua, worldboss.lua, siege.lua, rift.lua, chaos_constants.lua multiClient)
		["Your backpack is full: %s went to your inbox."] =
			"Sua mochila está cheia: %s foi para a sua caixa de entrada.",
		["You gathered %d %s (+%d %s experience)."] = "Você coletou %d %s (+%d de experiência de %s).",
		["Nothing worth keeping (+%d %s experience)."] = "Nada que valha guardar (+%d de experiência de %s).",
		["You advanced to %s level %d. Profession experience bonus: +%s%%."] =
			"Você avançou para %s nível %d. Bônus de experiência da profissão: +%s%%.",
		-- O395: by-products, level up toasts and perks (professions.lua, professions_config.lua perks)
		["Also found: 1 %s (a crafting material)."] = "Também encontrou: 1 %s (um material de criação).",
		["%s level %d!"] = "%s nível %d!",
		["New %s perk: %s."] = "Nova vantagem de %s: %s.",
		["Steady Swing"] = "Golpe Firme",
		["Keen Eye"] = "Olho Atento",
		["Rich Seam"] = "Veio Rico",
		["Quick Blade"] = "Lâmina Ágil",
		["Deep Roots"] = "Raízes Fundas",
		["Clean Cuts"] = "Cortes Limpos",
		["Sure Hand"] = "Mão Segura",
		["Whole Hide"] = "Couro Inteiro",
		["Weedy Hook"] = "Anzol de Algas",
		["Heavy Catch"] = "Pesca Farta",
		["Old Nets"] = "Redes Velhas",
		["Battleground: you left the queue."] = "Battleground: você saiu da fila.",
		["Battleground: the wards of the enemy base throw you back."] =
			"Battleground: as proteções da base inimiga te jogam para trás.",
		["Battleground: you left the queue (time out, or a party member logged out)."] =
			"Battleground: você saiu da fila (tempo esgotado, ou alguém do grupo deslogou).",
		["Battleground: %s"] = "Battleground: %s",
		["Battleground: you joined the queue as %s (%s). Stay in a protection zone."] =
			"Battleground: você entrou na fila como %s (%s). Fique numa zona de proteção.",
		["Battleground: %s left the queue, so did your party."] = "Battleground: %s saiu da fila, e seu grupo também.",
		["Battleground: you left the match early (%s). Deserter: no queue for %d minute(s)."] =
			"Battleground: você saiu da partida antes da hora (%s). Desertor: sem fila por %d minuto(s).",
		["Battleground: a match was found but could not start, you were removed from the queue: %s"] =
			"Battleground: uma partida foi encontrada mas não pôde começar, você saiu da fila: %s",
		["Battleground: Ember Wells %dv%d. You fight for the %s. The wells open in %d seconds; secure mode must be off (the client turns it off for you)."] =
			"Battleground: Ember Wells %dv%d. Você luta pelos %s. Os poços abrem em %d segundos; o secure mode precisa estar desligado (o cliente desliga para você).",
		["Arena: you left the queue."] = "Arena: você saiu da fila.",
		["Arena: you left the match (a loss)."] = "Arena: você saiu da partida (uma derrota).",
		["Arena: %s"] = "Arena: %s",
		["Arena: you joined the %s queue (rating %d). Stay in a protection zone; the Arena window leaves the queue."] =
			"Arena: você entrou na fila %s (rating %d). Fique numa zona de proteção; a janela da Arena sai da fila.",
		["Arena: %s left the queue, so did your party."] = "Arena: %s saiu da fila, e seu grupo também.",
		["Arena: a match was found but could not start, you were removed from the queue: %s"] =
			"Arena: uma partida foi encontrada mas não pôde começar, você saiu da fila: %s",
		["Arena %s against %s. The fight starts in %d seconds; secure mode must be off (the client turns it off for you)."] =
			"Arena %s contra %s. A luta começa em %d segundos; o secure mode precisa estar desligado (o cliente desliga para você).",
		["Build sharing is not available."] = "O compartilhamento de builds não está disponível.",
		["Your passive tree has no allocated nodes to save."] =
			"Sua árvore passiva não tem nós distribuídos para salvar.",
		["That build slot is empty."] = "Esse slot de build está vazio.",
		["Build saved in slot %d: %s (%d nodes)."] = "Build salva no slot %d: %s (%d nós).",
		["Build slot %d is empty now."] = "O slot de build %d está vazio agora.",
		["You have no active Chaos Pact."] = "Você não tem um Chaos Pact ativo.",
		["Your Chaos Pact already runs for more than %d days. Buy more later."] =
			"Seu Chaos Pact já vale por mais de %d dias. Compre mais depois.",
		["Your account already has the most of %s it can have (%d)."] =
			"Sua conta já tem o máximo de %s permitido (%d).",
		["Your account has %d of at most %d %s; this offer adds %d. Buy fewer at once."] =
			"Sua conta tem %d de no máximo %d %s; esta oferta adiciona %d. Compre menos de uma vez.",
		["This account has %d character slots and this is character number %d. Buy a Character Slot in the store with another character, or ask the staff."] =
			"Esta conta tem %d slots de personagem e este é o personagem número %d. Compre um Character Slot na loja com outro personagem, ou fale com a staff.",
		["You claimed today's %d Pact Marks of your Chaos Pact."] =
			"Você pegou os %d Pact Marks de hoje do seu Chaos Pact.",
		["That build slot is read-only now (your account has %d build slots). Load or delete it."] =
			"Esse slot de build agora é só leitura (sua conta tem %d slots de build). Carregue ou apague.",
		["You already claimed today's Pact Marks. Come back tomorrow."] =
			"Você já pegou os Pact Marks de hoje. Volte amanhã.",
		["All your build slots are used (%d). Delete one, or get another slot."] =
			"Todos os seus slots de build estão usados (%d). Apague um, ou pegue outro slot.",
		["No world boss reward: another character from your connection was online during the fight."] =
			"Sem recompensa do chefe de mundo: outro personagem da sua conexão estava online durante a luta.",
		["No world boss reward: you need a contribution (damage, healing and tanking) of at least %.2f%% of the boss health."] =
			"Sem recompensa do chefe de mundo: você precisa de uma contribuição (dano, cura e tank) de pelo menos %.2f%% da vida do chefe.",
		["Another character from your connection is online: you may fight, but you will get no world boss reward."] =
			"Outro personagem da sua conexão está online: você pode lutar, mas não vai ganhar recompensa do chefe de mundo.",
		["World boss lobby: the forcefield to the north leads to the arena, the ones on the sides take you home. %s"] =
			"Lobby do chefe de mundo: o campo de força ao norte leva à arena, os dos lados te levam para casa. %s",
		["The world boss portal is closed."] = "O portal do chefe de mundo está fechado.",
		["You need level %d to face the world boss."] = "Você precisa do nível %d para enfrentar o chefe de mundo.",
		["The world boss arena is full."] = "A arena do chefe de mundo está cheia.",
		["There is no fight in the arena right now."] = "Não há luta na arena agora.",
		["The siege portal is closed."] = "O portal do siege está fechado.",
		["%s is not signed up for this siege."] = "%s não está inscrita neste siege.",
		["Only members of a signed-up guild can enter the siege."] =
			"Só membros de uma guilda inscrita podem entrar no siege.",
		["You need level %d to join the siege."] = "Você precisa do nível %d para entrar no siege.",
		["Multi-client: another character from your connection is online. Log it out to join the siege."] =
			"Multi-client: outro personagem da sua conexão está online. Deslogue-o para entrar no siege.",
		["%s already has %d members inside."] = "%s já tem %d membros lá dentro.",
		["You fought for another guild in this siege."] = "Você lutou por outra guilda neste siege.",
		["You must stand in a protection zone to open an omen arena."] =
			"Você precisa estar numa zona de proteção para abrir uma arena de omen.",
		["You must stand in a protection zone to open a rift."] =
			"Você precisa estar numa zona de proteção para abrir um rift.",
		["You need level %d to open an omen arena."] = "Você precisa do nível %d para abrir uma arena de omen.",
		["You need level %d to open a tier %d rift."] = "Você precisa do nível %d para abrir um rift tier %d.",
		["Warning: this rift is above your level (recommended %d alone). Its guardian hits very hard: two hits can kill. Bring a party or use a lower tier key."] =
			"Aviso: este rift está acima do seu nível (recomendado: %d sozinho). O guardião bate muito forte: dois golpes podem matar. Leve um grupo ou use uma chave de tier menor.",
		["Warning: this rift is above your level (recommended %d alone). Its guardian hits very hard: two hits can kill. Its modifiers make monsters hit harder. Bring a party or use a lower tier key."] =
			"Aviso: este rift está acima do seu nível (recomendado: %d sozinho). O guardião bate muito forte: dois golpes podem matar. Os modificadores fazem os monstros baterem mais forte. Leve um grupo ou use uma chave de tier menor.",
		["Tip: a guardian hits very hard below the recommended level (%d alone): two hits can kill. Bring a party or use a lower tier key next time."] =
			"Dica: um guardião bate muito forte abaixo do nível recomendado (%d sozinho): dois golpes podem matar. Da próxima vez, leve um grupo ou use uma chave de tier menor.",
		["The rifts are still forming. Try again in a few seconds."] =
			"Os rifts ainda estão se formando. Tente de novo em alguns segundos.",
		["Every rift is open right now. Try again in a moment."] =
			"Todos os rifts estão abertos agora. Tente de novo daqui a pouco.",
		["You cannot enter while another character from your connection is online."] =
			"Você não pode entrar enquanto outro personagem da sua conexão está online.",
		["You cannot attack players while another character from your connection is online."] =
			"Você não pode atacar jogadores enquanto outro personagem da sua conexão está online.",
		["You cannot attack a character from your own connection."] =
			"Você não pode atacar um personagem da sua própria conexão.",
		["Not with a second character online."] = "Não com um segundo personagem online.",
		["You cannot attack players now."] = "Você não pode atacar jogadores agora.",

		-- Titles, cosmetics, appearances, pets, the Gambler, hideout likes (nameplate.lua, cosmetics.lua, transmog.lua, pets.lua, gamble.lua, hideout.lua, trials_effects.lua)
		["%s likes your hideout."] = "%s curtiu seu hideout.",
		["Your pet wards you: %s%% less damage from monsters."] = "Seu pet te protege: %s%% menos dano de monstros.",
		["Your pet fetched %d gold to your bank."] = "Seu pet buscou %d de ouro para o seu banco.",
		["%s opened a [%s] %s at the Gambler!"] = "%s abriu um [%s] %s no Gambler!",
		["You hold no titles yet. Titles come from the weekly leaderboards, the guild siege, seasons and more; they show above your name."] =
			"Você ainda não tem títulos. Títulos vêm dos rankings semanais, do guild siege, das temporadas e mais; eles aparecem acima do seu nome.",
		["Your titles: %s%s. Pick one in the Achievements window."] =
			"Seus títulos: %s%s. Escolha um na janela de Achievements.",
		[" (hidden)"] = " (oculto)",
		["Your title follows the newest you earn: %s."] = "Seu título acompanha o mais recente que você ganhar: %s.",
		["Your title follows the newest you earn."] = "Seu título acompanha o mais recente que você ganhar.",
		["You do not hold the title \"%s\"."] = "Você não tem o título \"%s\".",
		["Your title is now %s."] = "Seu título agora é %s.",
		["Your last stand holds: the lethal blow leaves you standing."] =
			"Sua última resistência aguenta: o golpe letal te deixa de pé.",
		["Cosmetic unlocked: %s. Choose it in Hero > Cosmetics."] =
			"Cosmético desbloqueado: %s. Escolha em Herói > Cosméticos.",
		["Collection reward unlocked: %s."] = "Prêmio de coleção desbloqueado: %s.",
		["New appearance unlocked: %s."] = "Nova aparência desbloqueada: %s.",
		["New appearances unlocked: %s."] = "Novas aparências desbloqueadas: %s.",
		["Appearance set unlocked: %s."] = "Conjunto de aparência desbloqueado: %s.",

		-- Progression: Paragon, the passive tree, boss points, gems, salvage, archery, Ember Blessings (paragon.lua, passivetree.lua, bosspoints.lua, gems.lua, salvage.lua, archery.lua, blessings.lua)
		["Your Paragon allocation holds %d more points than the %d you own (you lost levels). Nothing was removed; you get new points when your level is back."] =
			"Sua distribuição Paragon tem %d pontos a mais do que os %d que você possui (você perdeu níveis). Nada foi removido; você ganha novos pontos quando seu nível voltar.",
		["%d Paragon points came back: the points the track change of 2026-10-23 took. Open the passive tree and press Paragon."] =
			"%d pontos Paragon voltaram: os pontos que a mudança do Paragon de 23/10/2026 tirou. Abra a árvore passiva e aperte Paragon.",
		["You have %d unspent Paragon point%s. Open the passive tree and press Paragon."] =
			"Você tem %d ponto%s Paragon sem gastar. Abra a árvore passiva e aperte Paragon.",
		["Your passive tree holds %d more nodes than your %d passive points (you lost levels). Nothing was removed; you get new points when your level is back."] =
			"Sua árvore passiva tem %d nós a mais do que seus %d pontos passivos (você perdeu níveis). Nada foi removido; você ganha novos pontos quando seu nível voltar.",
		["Your passive tree: %d node your class cannot hold (or that left the tree) was refunded for free."] =
			"Sua árvore passiva: %d nó que sua classe não pode ter (ou que saiu da árvore) foi devolvido de graça.",
		["Your passive tree: %d nodes your class cannot hold (or that left the tree) were refunded for free."] =
			"Sua árvore passiva: %d nós que sua classe não pode ter (ou que saíram da árvore) foram devolvidos de graça.",
		["Your passive tree: %d node whose effect changed or that left the tree was refunded for free%s."] =
			"Sua árvore passiva: %d nó cujo efeito mudou (ou que saiu da árvore) foi devolvido de graça%s.",
		["Your passive tree: %d nodes whose effect changed or that left the tree were refunded for free%s."] =
			"Sua árvore passiva: %d nós cujo efeito mudou (ou que saíram da árvore) foram devolvidos de graça%s.",
		["; your saved loadouts lost %d"] = "; seus loadouts salvos perderam %d",
		["Your passive tree keeps the %s lane: every node you hold gives what it gave. A reset of the tree (or Auto build, Reset and apply) moves it to the %s lane."] =
			"Sua árvore passiva mantém a linha de %s: cada nó que você tem dá o que dava. Um reset da árvore (ou Auto build, Resetar e aplicar) a muda para a linha de %s.",
		["First kill of %s: +1 passive point! %s."] = "Primeira morte de %s: +1 ponto passivo! %s.",
		["First kill of %s: +1 Paragon point (the passive tree is full at %d points)! %s."] =
			"Primeira morte de %s: +1 ponto Paragon (a árvore passiva está cheia com %d pontos)! %s.",
		["The passive tree now holds at most %d points. Your tree has %d; %d nodes were refunded for free and %d points became Paragon points."] =
			"A árvore passiva agora tem no máximo %d pontos. A sua tem %d; %d nós foram devolvidos de graça e %d pontos viraram pontos Paragon.",
		["Boss passive points: +%d for bosses you had already slain (%s). %s."] =
			"Pontos passivos de chefe: +%d por chefes que você já tinha matado (%s). %s.",
		["%s%s - %s. Use it with a piece of gear that has a free socket to socket it. %s"] =
			"%s%s - %s. Use num equipamento com um encaixe livre para encaixar. %s",
		["To combine three into one of the next quality: use the stack, then left-click the same stack."] =
			"Para juntar três em uma da qualidade seguinte: use a pilha e depois clique com o botão esquerdo na mesma pilha.",
		["Perfect is the best quality; it does not combine."] = "Perfect é a melhor qualidade; não se junta.",
		-- the gem description (O479, tools/install_gems.py, chaos_gems.lua G.describe): one sentence per place
		["A gem for a socket."] = "Uma gema para encaixe.",
		["Weapon: Fire Damage +%d%%."] = "Arma: Dano de Fogo +%d%%.",
		["Armour: Max Health +%d."] = "Armadura: Vida Máxima +%d.",
		["Jewellery: Fire Resistance +%d%%."] = "Joia: Resistência a fogo +%d%%.",
		["Weapon: Ice Damage +%d%%."] = "Arma: Dano de Gelo +%d%%.",
		["Armour: Max Mana +%d."] = "Armadura: Mana Máxima +%d.",
		["Jewellery: Ice Resistance +%d%%."] = "Joia: Resistência a gelo +%d%%.",
		["Weapon: Earth Damage +%d%%."] = "Arma: Dano de Terra +%d%%.",
		["Armour: Movement Speed +%d%%."] = "Armadura: Velocidade de Movimento +%d%%.",
		["Jewellery: Earth Resistance +%d%%."] = "Joia: Resistência a terra +%d%%.",
		["Weapon: Critical Chance +%d%%, Critical Hit +%d%%."] = "Arma: Chance de Crítico +%d%%, Dano Crítico +%d%%.",
		["Armour: Death Resistance +%d%%."] = "Armadura: Resistência a morte +%d%%.",
		["Jewellery: Death Damage +%d%%."] = "Joia: Dano de Morte +%d%%.",
		["Weapon: Attack Speed +%d%%."] = "Arma: Velocidade de Ataque +%d%%.",
		["Armour: Energy Resistance +%d%%."] = "Armadura: Resistência a energia +%d%%.",
		["Jewellery: Energy Damage +%d%%."] = "Joia: Dano de Energia +%d%%.",
		["Weapon: Holy Damage +%d%%."] = "Arma: Dano Sagrado +%d%%.",
		["Armour: Elemental Resistances +%d%%."] = "Armadura: Resistências Elementais +%d%%.",
		["Jewellery: Holy Resistance +%d%%."] = "Joia: Resistência Sagrada +%d%%.",
		["Weapon: Life Leech Chance +%d%%, Life Leech Amount +%d%%."] = "Arma: Chance de Roubo de Vida +%d%%, Quantidade de Roubo de Vida +%d%%.",
		["Armour: Physical Resistance +%d%%."] = "Armadura: Resistência Física +%d%%.",
		["Jewellery: Physical Damage +%d%%."] = "Joia: Dano Físico +%d%%.",
		["Use it on gear with a free socket."] = "Use em um equipamento com um encaixe livre.",
		["Three of the same make one of the next quality: use the stack, then left-click it."] =
			"Três iguais formam uma da qualidade seguinte: use a pilha e depois clique nela com o botão esquerdo.",
		-- the support rune texts in the use message (O479: the frame was pt-BR and the effect and the spell kinds English)
		["%s%% of the spell's damage is added as extra fire damage"] =
			"%s%% do dano da magia é adicionado como dano extra de fogo",
		["%s%% of the spell's damage is added as extra ice damage"] =
			"%s%% do dano da magia é adicionado como dano extra de gelo",
		["%s%% of the spell's damage is added as extra holy damage"] =
			"%s%% do dano da magia é adicionado como dano extra sagrado",
		["%s%% of the spell's damage is added as extra death damage"] =
			"%s%% do dano da magia é adicionado como dano extra de morte",
		["%s%% of the spell's damage is added as extra energy damage"] =
			"%s%% do dano da magia é adicionado como dano extra de energia",
		["Cooldown -%s%%"] =
			"Recarga -%s%%",
		["Mana cost -%s%%, given back right after the cast"] =
			"Custo de mana -%s%%, devolvido logo depois da conjuração",
		["+%s%% chance per hit to strike critically for +%s%% damage"] =
			"+%s%% de chance por golpe de acertar crítico com +%s%% de dano",
		["%s%% chance per cast that the spell's hits strike again 0.5 s later for %s%% damage"] =
			"%s%% de chance por conjuração de os golpes da magia atingirem de novo 0,5 s depois com %s%% de dano",
		["The hit forks to %s more enemies within 3 sqm for %s%% of it"] =
			"O golpe se divide em mais %s inimigos a até 3 sqm com %s%% dele",
		["Enemies within %s sqm of the hit ones that the spell missed take %s%% of the average hit (max 6)"] =
			"Inimigos a até %s sqm dos atingidos que a magia errou sofrem %s%% do golpe médio (máx. 6)",
		["Enemies next to the target take %s%% of the hit (max 4)"] =
			"Inimigos ao lado do alvo sofrem %s%% do golpe (máx. 4)",
		["A kill by the spell bursts the corpse: enemies within 2 sqm take %s%% of the killing hit (once per cast)"] =
			"Um abate pela magia estoura o cadáver: inimigos a até 2 sqm sofrem %s%% do golpe final (uma vez por conjuração)",
		["A critical hit of the spell blasts the enemies next to the target for %s%% of it (once per cast)"] =
			"Um golpe crítico da magia explode os inimigos ao lado do alvo com %s%% dele (uma vez por conjuração)",
		["For 8 s after the cast, a monster's hit on you has a 25%% chance to strike it back for %s%% of the hit"] =
			"Por 8 s depois da conjuração, um golpe de monstro em você tem 25%% de chance de ser devolvido com %s%% do golpe",
		["Heals you for %s%% of the spell's damage (at most 8%% of your max health per cast)"] =
			"Cura você em %s%% do dano da magia (no máximo 8%% da sua vida máxima por conjuração)",
		["Restores %s mana per 1000 damage of the spell (at most 5%% of your max mana per cast)"] =
			"Devolve %s de mana a cada 1000 de dano da magia (no máximo 5%% da sua mana máxima por conjuração)",
		["Ignores %s points of a monster's resistance to the spell's element (never below 0)"] =
			"Ignora %s pontos da resistência do monstro ao elemento da magia (nunca abaixo de 0)",
		["Monsters hit take +%s%% damage from everyone for 4 s (the strongest hex counts)"] =
			"Monstros atingidos sofrem +%s%% de dano de todos por 4 s (vale a maldição mais forte)",
		["The spell heals %s%% more"] =
			"A magia cura %s%% a mais",
		["Cooldown -6%%"] = "Recarga -6%%",
		["Cooldown -9%%"] = "Recarga -9%%",
		["Cooldown -12%%"] = "Recarga -12%%",
		["Cooldown -15%%"] = "Recarga -15%%",
		["Cooldown -18%%"] = "Recarga -18%%",
		["single target"] = "alvo único",
		["area"] = "área",
		["healing"] = "cura",
		["buff / utility"] = "buff / utilidade",
		-- the sources of an item tooltip (itemfinder_sources.lua S.globalText; O479)
		["Any monster"] = "Qualquer monstro",
		["global drop"] = "drop global",
		["global drop, level %d+"] = "drop global, nível %d+",
		["global drop, about 1 in %s kills"] = "drop global, cerca de 1 em %s abates",
		["global drop, about 1 in %s kills, level %d+"] = "drop global, cerca de 1 em %s abates, nível %d+",
		["global drop, about 1 in %s magic monster kills"] = "drop global, cerca de 1 em %s abates de monstros mágicos",
		["global drop, about 1 in %s magic monster kills, level %d+"] = "drop global, cerca de 1 em %s abates de monstros mágicos, nível %d+",
		["global drop, about 1 in %s rare monster kills"] = "drop global, cerca de 1 em %s abates de monstros raros",
		["global drop, about 1 in %s rare monster kills, level %d+"] = "drop global, cerca de 1 em %s abates de monstros raros, nível %d+",
		["global drop, about 1 in %s legendary monster kills"] = "drop global, cerca de 1 em %s abates de monstros lendários",
		["global drop, about 1 in %s legendary monster kills, level %d+"] = "drop global, cerca de 1 em %s abates de monstros lendários, nível %d+",
		["global drop, about 1 in %s boss monster kills"] = "drop global, cerca de 1 em %s abates de monstros chefes",
		["global drop, about 1 in %s boss monster kills, level %d+"] = "drop global, cerca de 1 em %s abates de monstros chefes, nível %d+",
		["That cannot hold gems. "] = "Isso não pode ter gemas. ",
		["You need three gems of the same kind and quality to combine them."] =
			"Você precisa de três gemas do mesmo tipo e qualidade para juntá-las.",
		["Combine gems you own: in your backpack, your purse or your depot."] =
			"Junte gemas que são suas: na mochila, na bolsa ou no depot.",
		["This gem is locked. Unlock it at the crafting bench to combine it."] =
			"Esta gema está trancada. Destranque na bancada de criação para juntá-la.",
		["Only gems of the same kind and quality combine."] = "Só gemas do mesmo tipo e qualidade se juntam.",
		["Perfect gems are the best there are; they cannot be combined."] =
			"Gemas Perfect são as melhores que existem; não podem ser juntadas.",
		["Salvaged %s: %s.%s"] = "Salvage de %s: %s.%s",
		[" Your backpack is full: some went to your inbox."] =
			" Sua mochila está cheia: parte foi para a sua caixa de entrada.",
		["Salvaged %d items: %d %s%s.%s"] = "Salvage de %d itens: %d %s%s.%s",
		[" Your backpack is full: it went to your inbox."] =
			" Sua mochila está cheia: foi para a sua caixa de entrada.",
		["The ammunition slot holds nothing now and quivers are worn in the off-hand next to a bow or crossbow. Moved: %s."] =
			"O slot de munição não guarda mais nada e as aljavas vão na mão secundária junto de um arco ou besta. Movidos: %s.",
		["The second ring slot is gone: the badge slot took its place. Moved: %s."] =
			"O segundo slot de anel saiu: o slot de badge ficou no lugar dele. Movidos: %s.",
		["Your Ember Blessings fade: no blessings in the %s."] = "Suas Ember Blessings somem: sem bênçãos em %s.",
		-- Ground pickups, globes and the Ember Blessings' ember (pickups.lua, globes.lua, blessings.lua)
		["This is not meant for you."] = "Isto não é para você.",
		["A health globe restores %d health."] = "Um globo de vida restaura %d de vida.",
		["A mana globe restores %d mana."] = "Um globo de mana restaura %d de mana.",
		["A dying ember drops: %s. Step on it within %d seconds."] =
			"Uma brasa moribunda cai: %s. Pise nela em até %d segundos.",
		["%s burns again: %ds."] = "%s arde de novo: %ds.",
		["A dying ember blesses you: %s, %s"] = "Uma brasa moribunda abençoa você: %s, %s",
		[" (%s fades)"] = " (%s se apaga)",
		-- Factions: reputation, contracts, the quartermasters (factions.lua, factions_core.lua contracts and offer states)
		["+%d reputation with %s%s."] = "+%d de reputação com %s%s.",
		["You have reached this week's reputation cap with %s."] = "Você atingiu o limite semanal de reputação com %s.",
		["%s now counts you as %s."] = "%s agora te considera %s.",
		["%s contract done: %s."] = "Contrato de %s concluído: %s.",
		["You received %d %s."] = "Você recebeu %d %s.",
		["Speak with %s (%s) for that."] = "Fale com %s (%s) para isso.",
		["%s cannot reward you more this week. Keep your tokens."] =
			"%s não pode te recompensar mais nesta semana. Guarde seus tokens.",
		["You keep the other %d: %s has no more reputation to give for them now."] =
			"Você fica com os outros %d: %s não tem mais reputação para dar por eles agora.",
		["You carry no %s."] = "Você não carrega %s.",
		["The tokens could not be taken."] = "Não foi possível tirar os tokens.",
		["%s takes %d %s: +%d reputation%s."] = "%s recebe %d %s: +%d de reputação%s.",
		[" (weekly cap reached)"] = " (limite semanal atingido)",
		["That delivery is not open."] = "Essa entrega não está aberta.",
		["You need %d %s."] = "Você precisa de %d %s.",
		["You need %s gold (carried or in the bank)."] = "Você precisa de %s de ouro (carregado ou no banco).",
		["The materials could not be taken."] = "Não foi possível tirar os materiais.",
		["The gold could not be taken."] = "Não foi possível tirar o ouro.",
		["Delivered: %s."] = "Entregue: %s.",
		["Not available."] = "Indisponível.",
		["Bought: %s.%s"] = "Comprado: %s.%s",
		["You do not know that recipe."] = "Você não conhece essa receita.",
		["You need %s gold."] = "Você precisa de %s de ouro.",
		["%s: made %dx."] = "%s: feito %dx.",
		["The quartermaster's forge is cold (crafting is not loaded)."] =
			"A forja do intendente está fria (o crafting não está carregado).",
		["That item does not exist on this server."] = "Esse item não existe neste servidor.",
		["That offer is broken. Tell a gamemaster."] = "Essa oferta está quebrada. Avise um gamemaster.",
		["You have it."] = "Você já tem.",
		["Needs %s with %s."] = "Precisa de %s com %s.",
		["Bought %d of %d this week."] = "Comprado %d de %d nesta semana.",
		["Slay %d %s of level %d+"] = "Mate %d %s de nível %d+",
		["Seal a tier %d+ rift of the %s"] = "Sele uma rift de tier %d+ de %s",
		["Seal %d tier %d+ rifts of the %s"] = "Sele %d rifts de tier %d+ de %s",
		["Deliver %s"] = "Entregue %s",
		["Take part in the fall of a world boss"] = "Participe da queda de um chefe de mundo",
		["Stand against an invasion"] = "Enfrente uma invasão",
		-- Bestiary: kill tasks, stages, refusals (bestiary.lua, bestiary_core.lua, bestiary_config.lua stage names)
		["%d %s of level %d-%d"] = "%d %s de nível %d-%d",
		["Kill task accepted: %s."] = "Tarefa de caça aceita: %s.",
		["Another character from your connection is online: you may hunt, but this task will pay no reward."] =
			"Outro personagem da sua conexão está online: você pode caçar, mas esta tarefa de caça não dará recompensa.",
		["Kill task abandoned: %s."] = "Tarefa de caça abandonada: %s.",
		["Kill task completed: %s. Another character from your connection was online during the hunt: no reward."] =
			"Tarefa de caça concluída: %s. Outro personagem da sua conexão estava online durante a caçada: sem recompensa.",
		["%s bestiary points"] = "%s pontos de bestiário",
		["Kill task completed: %s. Reward: %s.%s"] = "Tarefa de caça concluída: %s. Recompensa: %s.%s",
		["Kill task completed: %d %s."] = "Tarefa de caça concluída: %d %s.",
		["Bestiary: %s discovered (+%d points)."] = "Bestiário: %s descoberto (+%d pontos).",
		["Bestiary: %s completed (+%d points). You deal %d%% more damage to it and gain %d%% more experience from it."] =
			"Bestiário: %s completo (+%d pontos). Você causa %d%% a mais de dano a ele e ganha %d%% a mais de experiência com ele.",
		["Bestiary: %s %s (+%d points)."] = "Bestiário: %s %s (+%d pontos).",
		["studied"] = "estudado",
		["mastered"] = "dominado",
		["Kill task %s: %d%% done (%d/%d)."] = "Tarefa de caça %s: %d%% feita (%d/%d).",
		["That monster is not in the bestiary."] = "Esse monstro não está no bestiário.",
		["Bosses cannot be taken as kill tasks."] = "Chefes não podem ser alvos de tarefas de caça.",
		["That monster does not live anywhere you can hunt it."] =
			"Esse monstro não vive em nenhum lugar onde você possa caçá-lo.",
		["Kill one first: its bestiary entry must be discovered."] =
			"Mate um primeiro: a entrada dele no bestiário precisa estar descoberta.",
		["That monster is not for your level (hunting level %d, yours: %d-%d)."] =
			"Esse monstro não é para o seu nível (nível de caça %d, o seu: %d-%d).",
		["That task is not on your board."] = "Essa tarefa de caça não está no seu quadro.",
		["You already hold that task."] = "Você já tem essa tarefa de caça.",
		["You already completed that task today."] = "Você já concluiu essa tarefa de caça hoje.",
		["You can hold at most %d kill tasks at once."] = "Você pode ter no máximo %d tarefas de caça ao mesmo tempo.",
		["You can complete at most %d kill tasks a day."] = "Você pode concluir no máximo %d tarefas de caça por dia.",
		["You can complete at most %d kill tasks a week."] = "Você pode concluir no máximo %d tarefas de caça por semana.",
		-- Season pass: tiers, claims, challenges, premium and packs (seasonpass.lua, seasonpass_core.lua, seasonpass_config.lua challenges)
		["a shader"] = "um shader",
		["Season pass cosmetics of your account: %s."] = "Cosméticos do Season Pass da sua conta: %s.",
		["Season pass tier %d (%s): %s."] = "Season Pass tier %d (%s): %s.",
		["premium"] = "premium",
		["free"] = "grátis",
		["Season pass: claimed %d reward%s: %s."] = "Season Pass: resgatou %d recompensa%s: %s.",
		["%s The other items wait for you."] = "%s Os outros itens esperam por você.",
		["%s: %d reward%s to claim in Adventure > Season Pass."] =
			"%s: %d recompensa%s para resgatar em Aventura > Season Pass.",
		["No season pass is running."] = "Nenhum Season Pass está ativo.",
		["%s: tier %d reached! Claim your rewards in Adventure > Season Pass."] =
			"%s: tier %d alcançado! Resgate suas recompensas em Aventura > Season Pass.",
		["%s: tiers %d to %d reached! Claim your rewards in Adventure > Season Pass."] =
			"%s: tiers %d a %d alcançados! Resgate suas recompensas em Aventura > Season Pass.",
		["Tier %d reached! New rewards to claim."] = "Tier %d alcançado! Novas recompensas para resgatar.",
		["Daily challenge done: %s (+%d pass XP)."] = "Desafio diário concluído: %s (+%d de XP do pass).",
		["Weekly challenge done: %s (+%d pass XP)."] = "Desafio semanal concluído: %s (+%d de XP do pass).",
		["Battleground: the Frontier Field is for characters of level %d with a Realm War side."] =
			"Battleground: o Campo da Fronteira é para personagens de nível %d com um lado na Guerra dos Reinos.",
		["Battleground: the Realm War is not open."] = "Battleground: a Guerra dos Reinos não está aberta.",
		["Battleground: a party of the Frontier Field fights for one side."] =
			"Battleground: um grupo do Campo da Fronteira luta por um só lado.",
		["Battleground: you joined the Frontier Field queue for %s."] = "Battleground: você entrou na fila do Campo da Fronteira pelo %s.",
		["Realm War challenge done: %s (+%d pass XP)."] = "Desafio da Guerra dos Reinos concluído: %s (+%d de XP do pass).",
		["Challenge done: +%d pass XP."] = "Desafio concluído: +%d de XP do pass.",
		["Premium %s: the %d reward of the tiers you already reached is yours: %s."] =
			"Premium %s: a %d recompensa dos tiers que você já alcançou é sua: %s.",
		["Premium %s: the %d rewards of the tiers you already reached are yours: %s."] =
			"Premium %s: as %d recompensas dos tiers que você já alcançou são suas: %s.",
		["%d premium reward%s unlocked"] = "%d recompensa%s premium para você",
		["That account already has the premium %s."] = "Essa conta já tem o %s premium.",
		["The premium %s is unlocked for your whole account. Its rewards wait in Adventure > Season Pass."] =
			"O %s premium está liberado para toda a sua conta. As recompensas esperam em Aventura > Season Pass.",
		["Premium track unlocked!"] = "Trilha premium liberada!",
		["That account already owns %s."] = "Essa conta já possui %s.",
		["%s is yours: its cosmetics are on every character of your account."] =
			"%s é seu: os cosméticos estão em todos os personagens da sua conta.",
		["%s unlocked!"] = "%s liberado!",
		["%s already has it."] = "%s já tem.",
		["The price is %d Chaos Coins for %s. Please confirm again."] =
			"O preço é %d Chaos Coins para %s. Confirme de novo.",
		["The price is %d Chaos Coins. Please confirm again."] = "O preço é %d Chaos Coins. Confirme de novo.",
		["You need %d Chaos Coins (you have %d)."] = "Você precisa de %d Chaos Coins (você tem %d).",
		["%s gave your account %s."] = "%s deu à sua conta %s.",
		["Your account gets this for %d Chaos Coins (the difference to what it already owns): buy it in Adventure > Season Pass, Packs."] =
			"Sua conta recebe isto por %d Chaos Coins (a diferença para o que ela já possui): compre em Aventura > Season Pass, Packs.",
		["Title: %s"] = "Título: %s",
		["%s Chaos Coins"] = "%s Chaos Coins",
		["%s tier skips"] = "%s tier skips",
		["Premium pass"] = "Pass premium",
		["Nothing to claim."] = "Nada para resgatar.",
		["Season pass coins back: %d paid now, %d wait for the next weeks (at most %d a week)."] =
			"Coins de volta do Season Pass: %d pagos agora, %d aguardam as próximas semanas (no máximo %d por semana).",
		["Season pass coins back: %d Chaos Coins paid."] = "Coins de volta do Season Pass: %d Chaos Coins pagos.",
		["Gift sent."] = "Presente enviado.",
		["Purchase complete."] = "Compra concluída.",
		["Already claimed."] = "Já resgatado.",
		["This pack does not exist."] = "Este pack não existe.",
		["That tier does not exist."] = "Esse tier não existe.",
		["Unknown track."] = "Trilha desconhecida.",
		["The season pass is closed: its season is over."] = "O Season Pass está fechado: a season acabou.",
		["This reward is on the premium track."] = "Esta recompensa está na trilha premium.",
		["The store is not available: try again later."] = "A loja não está disponível: tente mais tarde.",
		["Cosmetics are not available: try again later."] = "Os cosméticos não estão disponíveis: tente mais tarde.",
		["The season pass can only be bought while its season runs."] =
			"O Season Pass só pode ser comprado enquanto a season está ativa.",
		["That account already has the premium pass."] = "Essa conta já tem o pass premium.",
		["Season packs can only be bought while their season runs."] =
			"Os packs de season só podem ser comprados enquanto a season está ativa.",
		["Only while the season runs."] = "Só enquanto a season está ativa.",
		["Owned."] = "Já possui.",
		["That is a character of your own account: use Buy."] = "Esse é um personagem da sua própria conta: use Buy.",
		["This season's pass and packs can only be bought while the season runs."] =
			"O pass e os packs desta season só podem ser comprados enquanto a season está ativa.",
		["Slay 3000 monsters"] = "Mate 3000 monstros",
		["Season characters gain 10% more experience from monsters."] = "Personagens da temporada ganham 10% a mais de experiência dos monstros.",
		["Gain two levels' worth of experience"] = "Ganhe o equivalente a dois níveis de experiência",
		["Realm War: earn 1500 war points"] = "Guerra dos Reinos: ganhe 1500 pontos de guerra",
		["Realm War: earn 2500 war points"] = "Guerra dos Reinos: ganhe 2500 pontos de guerra",
		["Realm War: complete 2 war contracts"] = "Guerra dos Reinos: conclua 2 contratos de guerra",
		["Realm War: win a Frontier Field match"] = "Guerra dos Reinos: vença uma partida do Campo da Fronteira",
		["Realm War: defeat a realm boss"] = "Guerra dos Reinos: derrote um chefe do reino",
		["Complete 10 bounty contracts"] = "Conclua 10 contratos de bounty",
		["Clear 5 rifts"] = "Limpe 5 rifts",
		["Clear 2 rifts of tier 8 or higher"] = "Limpe 2 rifts de tier 8 ou maior",
		["Defeat 3 bosses"] = "Derrote 3 chefes",
		["Defend against an invasion"] = "Defenda contra uma invasão",
		["Slay a treasure goblin"] = "Mate um treasure goblin",
		["Slay 300 monsters"] = "Mate 300 monstros",
		["Slay 500 monsters"] = "Mate 500 monstros",
		["Gain 30% of a level"] = "Ganhe 30% ou mais de um nível",
		["Complete 2 bounty contracts"] = "Conclua 2 contratos de bounty",
		["Clear a rift"] = "Limpe uma rift",
		["Complete 3 bounty contracts"] = "Conclua 3 contratos de bounty",
		["Slay 200 monsters"] = "Mate 200 monstros",
		["Gain 20% of a level"] = "Ganhe 20% ou mais de um nível",
		["Clear 2 rifts"] = "Limpe 2 rifts",
		-- Community goal: the Great Brazier, stages, the week's modifiers (community.lua, community_core.lua, community_config.lua texts)
		["Forgefire: the orb was not used up."] = "Forgefire: o orbe não foi gasto.",
		["the title %s for %d days (place %d)"] = "o título %s por %d dias (lugar %d)",
		["Community goal reward (%d points): %s."] = "Recompensa da meta comunitária (%d pontos): %s.",
		["The Brazier is cold."] = "O Brazier está frio.",
		["Staff donations do not count."] = "Doações da staff não contam.",
		["Stand next to the Great Brazier in the temple to give gold."] =
			"Fique ao lado do Great Brazier no templo para dar ouro.",
		["You do not have that much gold (backpack and bank)."] = "Você não tem todo esse ouro (mochila e banco).",
		["The Brazier flares: %d gold given, +%d points."] = "O Brazier se inflama: %d de ouro dado, +%d pontos.",
		["Eternal realm"] = "Reino Eterno",
		["Season %d"] = "Season %d",
		["The community goal ended at %d%%.%s"] = "A meta comunitária terminou em %d%%.%s",
		[" Top contributors: %s."] = " Maiores contribuidores: %s.",
		["%s A new community goal begins: %s."] = "%s Uma nova meta comunitária começa: %s.",
		["Community goal %d%% reached%s! %s: %s for %d hours."] =
			"Meta comunitária de %d%% alcançada%s! %s: %s por %d horas.",
		["The Great Brazier burns at %d%%: keep feeding it!"] = "O Great Brazier queima a %d%%: continue alimentando!",
		["A new week: the world changes. %s (Social > Community)."] =
			"Uma nova semana: o mundo muda. %s (Social > Comunidade).",
		["Give at least %d gold."] = "Dê pelo menos %d de ouro.",
		["The Brazier has taken all it will from you today."] =
			"O Brazier já aceitou tudo o que aceitaria de você hoje.",
		["%s (%s left)"] = "%s (faltam %s)",
		["Community goal \"%s\": %d%% (%s left this period)%s."] =
			"Meta comunitária \"%s\": %d%% (faltam %s neste período)%s.",
		["; active: %s"] = "; ativos: %s",
		["World modifiers this week - %s"] = "Modificadores do mundo nesta semana - %s",
		["2 Orbs of Upheaval and an Orb of Fate"] = "2 Orbs of Upheaval e um Orb of Fate",
		["+10% experience from monsters"] = "+10% experiência dos monstros",
		["+10% Chaos loot quantity (extra loot rolls and currency)"] =
			"+10% Chaos loot em quantidade (rolagens extras de loot e moedas)",
		["+5% chance of a new Rift Key when a rift is sealed"] =
			"+5% chance de uma nova Rift Key quando uma rift é selada",
		["+20% faction reputation and +5% experience"] = "+20% fama com as facções e +5% experiência",
		["Rifts open with one more modifier, and their rewards are 15% richer."] =
			"Rifts abrem com um modificador a mais, e as recompensas ficam 15% mais ricas.",
		["Magic, rare and legendary monsters appear 50% more often."] =
			"Monstros magic, rare e legendary aparecem 50% mais vezes.",
		["Undead give 30% more experience and 30% more Chaos loot."] =
			"Undead dão 30% mais experiência e 30% mais Chaos loot.",
		["Treasure goblins appear twice as often."] = "Treasure goblins aparecem duas vezes mais.",
		["Crafting orbs cost 20% less: each orb used has a 20% chance to be kept."] =
			"Orbes de crafting custam 20% menos: cada orbe usado tem 20% chance de ser mantido.",
		["Dragons give 25% more experience and 25% more Chaos loot."] =
			"Dragons dão 25% mais experiência e 25% mais Chaos loot.",
		["Ambushes after a kill are 50% more likely."] = "Emboscadas após uma morte ficam 50% mais prováveis.",
		["Faction reputation gains are 20% higher."] = "Ganhos de reputação com facções ficam 20% maiores.",
		["The Infinity Tower gives 50% more points."] = "A Infinity Tower dá 50% mais pontos.",
		-- Dungeons, treasure goblins and Chaos loot (dungeons.lua, treasure_goblin.lua and its config, loot.lua and loot_config.lua)
		["You are already inside a dungeon."] = "Você já está dentro de uma dungeon.",
		["You cannot queue from inside the dungeon."] = "Você não pode entrar na fila de dentro da dungeon.",
		["You cannot enter a dungeon while you are inside another instance."] =
			"Você não pode entrar em uma dungeon enquanto está dentro de outra instância.",
		["You cannot enter a dungeon while you are in a fight."] =
			"Você não pode entrar em uma dungeon enquanto está em luta.",
		["You need level %s."] = "Você precisa de nível %s.",
		["You are in cooldown for dungeons. Wait %d minute(s)."] =
			"Você está em recarga de dungeons. Espere %d minuto(s).",
		["That difficulty is still locked."] = "Essa dificuldade ainda está bloqueada.",
		["You were unable to complete the dungeon in time."] = "Você não conseguiu completar a dungeon a tempo.",
		["You were unable to complete the dungeon in the respective time.\n\nNext time you will do it better!"] =
			"Você não conseguiu completar a dungeon no tempo previsto.\n\nDa próxima vez você vai se sair melhor!",
		["A gamemaster closed the dungeon."] = "Um gamemaster fechou a dungeon.",
		["Your dungeon run was cut short by a server restart."] =
			"Sua run de dungeon foi interrompida por um restart do servidor.",
		["You logged out inside the dungeon: your run is over."] =
			"Você saiu do jogo dentro da dungeon: sua run acabou.",
		["%s hoard: %s"] = "Tesouro de %s: %s",
		["A %s appears!"] = "Um %s aparece!",
		["The %s escaped through a portal with its loot!"] = "O %s escapou por um portal com o loot!",
		["%s slew a %s!"] = "%s matou um %s!",
		["Chaos bonus loot of %s: %s"] = "Chaos loot bônus de %s: %s",
		["A unique item drops from %s: %s!"] = "Um item único cai de %s: %s!",
		["%s found %s!"] = "%s encontrou %s!",
		-- Who stays behind (rift.lua, uber.lua, descent.lua, raid.lua: the reasons in the third person and, through ChaosI18n.you, the second), the rift HUD notes, the Descent and raid entry
		["%s stays behind: %s."] = "%s fica para trás: %s.",
		["You stay behind from %s's rift: you %s."] = "Você fica fora da rift de %s: você %s.",
		["You stay behind from %s's arena: you %s."] = "Você fica fora da arena de %s: você %s.",
		["You stay behind from %s's descent: you %s."] = "Você fica fora da descent de %s: você %s.",
		["You %s."] = "Você %s.",
		["is already inside a rift"] = "já está dentro de uma rift",
		["are already inside a rift"] = "já está dentro de uma rift",
		["needs level %d for an omen arena"] = "precisa de nível %d para uma omen arena",
		["need level %d for an omen arena"] = "precisa de nível %d para uma omen arena",
		["needs level %d for a tier %d rift"] = "precisa de nível %d para uma rift de tier %d",
		["need level %d for a tier %d rift"] = "precisa de nível %d para uma rift de tier %d",
		["has another character from the same connection online"] = "tem outro personagem da mesma conexão online",
		["have another character from the same connection online"] = "tem outro personagem da mesma conexão online",
		["is in a fight"] = "está em luta",
		["are in a fight"] = "está em luta",
		["is inside a dungeon, the tower or the world boss arena"] =
			"está dentro de uma dungeon, da tower ou da arena do chefe de mundo",
		["are inside a dungeon, the tower or the world boss arena"] =
			"está dentro de uma dungeon, da tower ou da arena do chefe de mundo",
		["is already in the Descent"] = "já está na Descent",
		["are already in the Descent"] = "já está na Descent",
		["needs level %d"] = "precisa de nível %d",
		["need level %d"] = "precisa de nível %d",
		["is inside another instance"] = "está dentro de outra instância",
		["are inside another instance"] = "está dentro de outra instância",
		["has used the free weekly descent and carries no Ember Sigil"] =
			"já usou a descent semanal grátis e não carrega Ember Sigil",
		["have used the free weekly descent and carry no Ember Sigil"] =
			"já usou a descent semanal grátis e não carrega Ember Sigil",
		["has used today's free descent and carries no Ember Sigil"] =
			"já usou a descent grátis de hoje e não carrega Ember Sigil",
		["have used today's free descent and carry no Ember Sigil"] =
			"já usou a descent grátis de hoje e não carrega Ember Sigil",
		["is already in the raid"] = "já está no raid",
		["are already in the raid"] = "já está no raid",
		["is already inside an Ascended arena"] = "já está dentro de uma Ascended arena",
		["are already inside an Ascended arena"] = "já está dentro de uma Ascended arena",
		["is inside a rift, a dungeon, the tower or the world boss arena"] =
			"está dentro de uma rift, uma dungeon, da tower ou da arena do chefe de mundo",
		["are inside a rift, a dungeon, the tower or the world boss arena"] =
			"está dentro de uma rift, uma dungeon, da tower ou da arena do chefe de mundo",
		["%s is in a fight."] = "%s está em luta.",
		["A sealed coffer waits to the %s."] = "Um cofre selado espera (direção: %s).",
		["far side"] = "lado oposto",
		["north-east"] = "nordeste",
		["north-west"] = "noroeste",
		["south-east"] = "sudeste",
		["south-west"] = "sudoeste",
		["centre"] = "centro",
		["Coffer guards: %d left."] = "Guardas do cofre: faltam %d.",
		["The coffer is open."] = "O cofre está aberto.",
		["A Treasure Goblin is loose!"] = "Um Treasure Goblin está à solta!",
		["Guardians left: %d."] = "Guardiões restantes: %d.",
		["%d fallen player may still return."] = "%d jogador caído ainda pode voltar.",
		["%d fallen players may still return."] = "%d jogadores caídos ainda podem voltar.",
		["%d more pack gather."] = "Mais %d pack se reúne.",
		["%d more packs gather."] = "Mais %d packs se reúnem.",
		["+%s%% packs"] = "+%s%% packs",
		["+%s%% time"] = "+%s%% tempo",
		["+%s life"] = "+%s vida",
		["+%s lives"] = "+%s vidas",
		["Atlas: %s"] = "Atlas: %s",
		["You cannot enter now."] = "Você não pode entrar agora.",
		["The Ember Descent is closed."] = "A Ember Descent está fechada.",
		["You are already in the Descent."] = "Você já está na Descent.",
		["You must stand in a protection zone to enter the Descent."] =
			"Você precisa estar em uma zona de proteção para entrar na Descent.",
		["Every hall of the Descent is taken right now. Try again in a moment."] =
			"Todos os salões da Descent estão ocupados agora. Tente de novo em instantes.",
		["%s's sigil could not be used."] = "O sigil de %s não pôde ser usado.",
		["Your free weekly descent is used and you carry no Ember Sigil."] =
			"Sua descent semanal grátis já foi usada e você não carrega Ember Sigil.",
		["Your free descent of today is used and you carry no Ember Sigil."] =
			"Sua descent grátis de hoje já foi usada e você não carrega Ember Sigil.",
		["The Sepulchre is sealed."] = "O Sepulchre está selado.",
		["You are already in the raid."] = "Você já está no raid.",
		["You must stand in a protection zone to open the raid."] =
			"Você precisa estar em uma zona de proteção para abrir o raid.",
		["That raid does not exist."] = "Esse raid não existe.",
		["That raid belongs to an earlier week."] = "Esse raid é de uma semana anterior.",
		["That raid is cleared."] = "Esse raid já foi concluído.",
		["You were not in that raid."] = "Você não estava nesse raid.",
		["You cannot continue that raid."] = "Você não pode continuar esse raid.",
		["That raid is open right now: join it from the window."] =
			"Esse raid está aberto agora: entre nele pela janela.",
		["Every wing of the Sepulchre is taken right now. Try again in a moment."] =
			"Todas as alas do Sepulchre estão ocupadas agora. Tente de novo em instantes.",
		["The raid could not be saved (database)."] = "Não foi possível salvar o raid (banco de dados).",
		["That raid is not open."] = "Esse raid não está aberto.",
		["Only its members (or the party of one inside) may join this raid."] =
			"Só os membros (ou o grupo de alguém lá dentro) podem entrar neste raid.",
		["The raid is full."] = "O raid está cheio.",
		["You must stand in a protection zone to join the raid."] =
			"Você precisa estar em uma zona de proteção para entrar no raid.",
		-- Pocket bosses (pocketboss.lua, pocketboss_core.lua)
		["Pocket reward of %s: %s.%s"] = "Recompensa do pocket de %s: %s.%s",
		["Every pocket arena is in use. Try again in a moment."] = "Todas as arenas de pocket estão em uso. Tente de novo em instantes.",
		["Personal loot of %s (%.1f%% of its health in damage and healing): %s.%s"] =
			"Loot pessoal de %s (%.1f%% da vida dele em dano e cura): %s.%s",
		["nothing this time"] = "nada desta vez",
		["%s falls in %s. The pocket closes in %d seconds: loot the corpse, or leave now through the forcefield by the arrival."] =
			"%s cai em %s. O pocket fecha em %d segundos: pegue o loot do corpo, ou saia agora pelo campo de força junto à chegada.",
		["Pocket loot of %s: %s.%s"] = "Loot do pocket de %s: %s.%s",
		["%s appears. You have %d minutes."] = "%s aparece. Você tem %d minutos.",
		["Pocket of %s: it comes in %d seconds. %d%% experience and loot; the way out is in the room to the south."] =
			"Pocket de %s: ele chega em %d segundos. %d%% de experiência e loot; a saída fica na sala ao sul.",
		["%s falls and is carried out of the pocket."] = "%s cai e é levado para fora do pocket.",
		["The boss did not answer; your charge is given back."] = "O chefe não respondeu; sua carga foi devolvida.",
		["Time is up: %s still stands."] = "O tempo acabou: %s continua de pé.",
		["A gamemaster closed the pocket."] = "Um gamemaster fechou o pocket.",
		["Ended by the staff."] = "Encerrado pela equipe.",
		["the pocket is full"] = "o pocket está cheio",
		["the opener hunts alone (Lone Hunt)"] = "quem abriu caça sozinho (Lone Hunt)",
		["You stay behind from the pocket of %s: %s."] = "Você fica de fora do pocket de %s: %s.",
		["The server is restarting: the pocket closes and your charge is given back."] =
			"O servidor está reiniciando: o pocket fecha e sua carga é devolvida.",
		["No pocket charges left for this boss today. They come back in %s."] =
			"Sem cargas de pocket para este chefe hoje. Elas voltam em %s.",
		["You hold the most bonus charges for this boss (%d)."] = "Você já tem o máximo de cargas bônus para este chefe (%d).",
		["No more bonus charges for this boss today (%d a day)."] = "Sem mais cargas bônus para este chefe hoje (%d por dia).",
		["Pocket bosses are switched off."] = "Os pocket chefes estão desligados.",
		["There is no pocket of that boss."] = "Não existe pocket desse chefe.",
		["You need level %d for the pocket of %s."] = "Você precisa de nível %d para o pocket de %s.",
		["Leave %s first."] = "Saia de %s primeiro.",
		["Open a pocket from a protection zone."] = "Abra um pocket a partir de uma zona de proteção.",
		["You are in combat."] = "Você está em combate.",
		["Wait %d seconds before opening another pocket."] = "Espere %d segundos antes de abrir outro pocket.",
		["You were rewarded by the %s fight less than an hour ago: its pocket opens for you in %s."] =
			"Você foi recompensado pela luta de %s há menos de uma hora: o pocket dele abre para você em %s.",
		["level %d needed"] = "nível %d necessário",
		["inside %s"] = "dentro de %s",
		["too far away"] = "longe demais",
		["in combat"] = "em combate",
		["rewarded by this boss's event within the hour"] = "recompensado pelo evento deste chefe nesta hora",
		["no charges left"] = "sem cargas",
		-- Conquest Tokens, the Conquest vendor and bad-luck protection (conquest.lua, conquest_core.lua K.reasons, the vendor NPC)
		["The Conquest vendor is closed."] = "O vendedor de Conquest está fechado.",
		["There is no such offer."] = "Essa oferta não existe.",
		["You do not have enough Conquest Tokens."] = "Você não tem Conquest Tokens suficientes.",
		["You have not seen this item yet: find it once, slay a monster that drops it, or reach its level band."] =
			"Você ainda não viu este item: encontre-o uma vez, mate um monstro que o derruba ou chegue à faixa de nível dele.",
		["This season item is not for sale to your character."] = "Este item de temporada não está à venda para o seu personagem.",
		["Visit the Conquest vendor from a protection zone."] = "Visite o vendedor de Conquest em uma zona de proteção.",
		["Wear an item with a rarity in that slot first."] = "Primeiro equipe um item com raridade nesse slot.",
		["Uniques keep their stats: they cannot be refined."] = "Únicos mantêm seus atributos: não podem ser refinados.",
		["A ruined item cannot be refined."] = "Um item arruinado não pode ser refinado.",
		["A corrupted item cannot be refined."] = "Um item corrompido não pode ser refinado.",
		["This item is already at the highest rarity a refinement reaches."] =
			"Este item já está na maior raridade que um refinamento alcança.",
		["Choose two different kinds."] = "Escolha dois tipos diferentes.",
		["There is no such kind."] = "Esse tipo não existe.",
		["You do not carry enough of that kind to convert."] = "Você não carrega o suficiente desse tipo para converter.",
		["Carry an Omen Key to attune it."] = "Carregue uma Omen Key para sintonizá-la.",
		["Your level is too low for that."] = "Seu nível é baixo demais para isso.",
		["%s is now %s (%d Conquest Tokens)."] = "%s agora é %s (%d Conquest Tokens).",
		["+%d Conquest Tokens (%s). Balance: %d."] = "+%d Conquest Tokens (%s). Saldo: %d.",
		["Ascended Shards are not installed on this server. Your tokens are back."] =
			"Ascended Shards não estão instalados neste servidor. Seus tokens voltaram.",
		["Bought with Conquest Tokens"] = "Comprado com Conquest Tokens",
		["Conquest Tokens: today's limit for %s is reached (%d)."] = "Conquest Tokens: o limite de hoje para %s foi atingido (%d).",
		["Converted"] = "Convertido",
		["Converted %d %s into one of %s."] = "Convertidos %d %s em um de %s.",
		["New modifier: %s."] = "Novo modificador: %s.",
		["The key could not be made. Your tokens are back."] = "A chave não pôde ser feita. Seus tokens voltaram.",
		["The relics could not be taken."] = "As relíquias não puderam ser retiradas.",
		["The converted item could not be delivered."] = "O item convertido não pôde ser entregue.",
		["The shards could not be taken."] = "Os fragmentos não puderam ser retirados.",
		["The vendor shakes her head. Try again."] = "A vendedora balança a cabeça. Tente de novo.",
		["The vendor's stock is empty for that item. Your tokens are untouched."] =
			"O estoque da vendedora está vazio para esse item. Seus tokens não foram tocados.",
		["You bought %s for %d Conquest Tokens.%s"] = "Você comprou %s por %d Conquest Tokens.%s",
		["You bought an Ascended Shard (%s) for %d Conquest Tokens."] = "Você comprou um Ascended Shard (%s) por %d Conquest Tokens.",
		["You bought an Omen Key (%s) for %d Conquest Tokens."] = "Você comprou uma Omen Key (%s) por %d Conquest Tokens.",
		["Your Omen Key now opens the %s guardian's arena (%d Conquest Tokens)."] =
			"Sua Omen Key agora abre a arena do guardião %s (%d Conquest Tokens).",
		["Hello, |PLAYERNAME|. I trade the Conquest Tokens you win from bosses, rifts and dungeons for gear. Say {wares} to see it, {tokens} to learn how to win them, or {luck} to see how close your next rare drop is."] =
			"Olá, |PLAYERNAME|. Eu troco por equipamento as Conquest Tokens que você ganha de chefes, Rifts e dungeons. Diga {loja} para ver, {fichas} para saber como ganhar, ou {sorte} para ver quão perto está o próximo item raro.",
		["Come back with more conquests, |PLAYERNAME|."] = "Volte com mais conquistas, |PLAYERNAME|.",
		["The ledger stays open for you."] = "O livro de registros fica aberto para você.",
		["Pick what you need. Anything you have seen fall, or anything of your level, is on my ledger."] =
			"Escolha o que precisa. Tudo o que você viu cair, ou tudo do seu nível, está no meu registro.",
		["Conquest Tokens come from every boss you help slay, every sealed rift, dungeon, Descent run and defended town. The harder the fight, the more you earn."] =
			"Conquest Tokens vêm de cada chefe que você ajuda a matar, cada rift selado, dungeon, corrida da Descent e cidade defendida. Quanto mais difícil a luta, mais você ganha.",
		["Every time a boss, a raid or a chest keeps its treasure from you, the next try gets kinder. Once it drops, the count starts over. The window shows how far along you are."] =
			"Cada vez que um chefe, uma raid ou um baú guarda o tesouro de você, a próxima tentativa fica mais generosa. Quando ele cai, a contagem recomeça. A janela mostra quanto falta.",
		["Iselde Varrow. I keep the ledger of conquests. Ask about my {wares}."] =
			"Iselde Varrow. Eu guardo o registro das conquistas. Pergunte sobre minhas {wares}.",
		-- Candlemarks (candlemarks.lua, candlemarks_config.lua messages and offers, NPC Osric the Chandler)
		["Candlemarks are switched off."] = "As Candlemarks estão desligadas.",
		["That offer is not in the shop."] = "Essa oferta não está na loja.",
		["You need level %d for that."] = "Você precisa do nível %d para isso.",
		["You need %d Candlemarks for that."] = "Você precisa de %d Candlemarks para isso.",
		["Weekly limit reached for that offer."] = "Limite semanal dessa oferta atingido.",
		["Your account already has that."] = "Sua conta já tem isso.",
		["That offer is not available right now."] = "Essa oferta não está disponível agora.",
		["One purchase at a time."] = "Uma compra de cada vez.",
		["Visit Osric the Chandler to buy (in the teleport room's market)."] = "Visite Osric the Chandler para comprar (no mercado da sala de teleportes).",
		["The purchase could not be written down. Nothing was taken; try again."] =
			"Não foi possível registrar a compra. Nada foi cobrado; tente de novo.",
		["Bought %s for %d Candlemarks."] = "Comprou %s por %d Candlemarks.",
		["Your backpack is full: the rest went to your inbox."] = "Sua mochila está cheia: o resto foi para o seu inbox.",
		["You earned a Candlemark. Your account has %d."] = "Você ganhou uma Candlemark. Sua conta tem %d.",
		["Your account reached today's Candlemark limit."] = "Sua conta atingiu o limite de Candlemarks de hoje.",
		-- O871 phase 2: the Candlemarks merged into Conquest Tokens (candlemarks.lua, conquest_config.lua source candlemarks)
		["You need %d Conquest Tokens for that."] = "Você precisa de %d Conquest Tokens para isso.",
		["Bought %s for %d Conquest Tokens."] = "Comprou %s por %d Conquest Tokens.",
		["Candlemarks are Conquest Tokens now: give tokens with /conquest."] =
			"As Candlemarks agora são Conquest Tokens: dê tokens com /conquest.",
		["time online"] = "tempo online",
		["Candlemarks refund"] = "reembolso das Candlemarks",
		-- O871 phase 4: Honor and the Marches vendor in Conquest Tokens (battleground.lua, pvpzone.lua, factions.lua)
		["You need %d Conquest Tokens (you have %d)."] = "Você precisa de %d Conquest Tokens (você tem %d).",
		["Bought: %s for %d Conquest Tokens."] = "Comprado: %s por %d Conquest Tokens.",
		["Battleground%s: %s (%d - %d). Conquest Tokens +%d%s.%s"] =
			"Battleground%s: %s (%d - %d). Conquest Tokens +%d%s.%s",
		["You need %d more Conquest Tokens."] = "Você precisa de mais %d Conquest Tokens.",
		["Bought %s for %d Conquest Tokens.%s"] = "Comprou %s por %d Conquest Tokens.%s",
		["You leave %s. %d embers banked: +%d Conquest Tokens.%s Spend them at the vendor: Adventure > Scorched Marches."] =
			"Você sai de %s. %d embers guardadas: +%d Conquest Tokens.%s Gaste-os no vendedor: Aventura > Scorched Marches.",
		[" %d embers wait in the bank for tomorrow's token limit."] =
			" %d embers esperam no banco pelo limite de tokens de amanhã.",
		["battleground"] = "battleground",
		["Scorched Marches"] = "Scorched Marches",
		["PvP season"] = "temporada de PvP",
		["PvP vendor refund"] = "reembolso do vendedor de PvP",
		["Marches vendor refund"] = "reembolso do vendedor das Marches",
		["Pocket Boss Charge"] = "Carga de Pocket Boss",
		["One extra charge for the pocket boss you choose."] = "Uma carga extra para o pocket chefe que você escolher.",
		["Common crafting orbs."] = "Orbes de criação comuns.",
		["Raises a modifier you choose by one tier."] = "Sobe em um tier um modificador que você escolher.",
		["Lifts an item one rarity, up to Legendary."] = "Sobe um item em uma raridade, até Lendário.",
		["Rolls the values of an item's modifiers again."] = "Rola de novo os valores dos modificadores de um item.",
		["A crafting orb for the patient."] = "Um orbe de criação para os pacientes.",
		["A rare crafting orb, once a week."] = "Um orbe de criação raro, uma vez por semana.",
		["Raise the quality of an item."] = "Aumentam a qualidade de um item.",
		["Chipped Gem"] = "Gema Chipped",
		["A random gem of the lowest quality."] = "Uma gema aleatória da menor qualidade.",
		["Flawed Gem"] = "Gema Flawed",
		["A random gem of the second quality."] = "Uma gema aleatória da segunda qualidade.",
		["Salvage material."] = "Material de salvage.",
		["Hunting Supplies I"] = "Suprimentos de Caça I",
		["Hunting Supplies II"] = "Suprimentos de Caça II",
		["Hunting Supplies III"] = "Suprimentos de Caça III",
		["50 health and 50 mana potions."] = "50 poções de vida e 50 de mana.",
		["25 great health and 25 great mana potions."] = "25 grandes poções de vida e 25 grandes de mana.",
		["25 ultimate health and 25 great spirit potions."] = "25 poções de vida definitivas e 25 grandes poções de espírito.",
		["Hunting Supplies IV"] = "Suprimentos de Caça IV",
		["25 supreme health and 25 ultimate mana potions."] = "25 poções de vida supremas e 25 poções de mana definitivas.",
		["Supply Crate I"] = "Caixa de Suprimentos I",
		["Supply Crate II"] = "Caixa de Suprimentos II",
		["Supply Crate III"] = "Caixa de Suprimentos III",
		["Supply Crate IV"] = "Caixa de Suprimentos IV",
		["200 health and 200 mana potions."] = "200 poções de vida e 200 de mana.",
		["100 great health and 100 great mana potions."] = "100 grandes poções de vida e 100 grandes de mana.",
		["100 ultimate health and 100 great spirit potions."] = "100 poções de vida definitivas e 100 grandes poções de espírito.",
		["100 supreme health and 100 ultimate mana potions."] = "100 poções de vida supremas e 100 poções de mana definitivas.",
		["Rested Vial"] = "Frasco de Descanso",
		["Stored rested experience for your next hunt."] = "Experiência de descanso guardada para a sua próxima caçada.",
		["Bounty Reroll"] = "Novo sorteio de Bounty",
		["Draw one bounty contract again."] = "Sorteia de novo um contrato de bounty.",
		["Kill Task Reroll"] = "Novo sorteio de Kill Task",
		["Draw one kill task again."] = "Sorteia de novo uma tarefa de caça.",
		["Candlelight Name"] = "Nome à Luz de Vela",
		["Your name in chat in candlelight. For the account."] = "Seu nome no chat à luz de vela. Para a conta.",
		["Tallow Labels"] = "Rótulos de Sebo",
		["Loot labels on warm tallow. For the account."] = "Rótulos de loot sobre sebo morno. Para a conta.",
		["Hello, |PLAYERNAME|. Every half hour you are online gives you a Candlemark. Say {wares} to see what they buy."] =
			"Olá, |PLAYERNAME|. Cada meia hora online dá a você uma Candlemark. Diga {loja} para ver o que elas compram.",
		["Keep your wick dry, |PLAYERNAME|."] = "Mantenha seu pavio seco, |PLAYERNAME|.",
		["The candles burn on without you."] = "As velas continuam queimando sem você.",
		["Here is what your marks can buy. Some of it only once a week, mind you."] =
			"Eis o que suas marcas compram. Algumas coisas só uma vez por semana, veja bem.",
		["Every %d minutes a soul spends in this world, a mark is burnt in for its account. Two souls per hearth at most."] =
			"A cada %d minutos que uma alma passa neste mundo, uma marca é queimada para a conta dela. No máximo duas almas por lar.",
		["Osric, chandler. I count the hours you keep the dark at bay. Ask about my {wares}."] =
			"Osric, fabricante de velas. Conto as horas em que você mantém a escuridão longe. Pergunte sobre minhas {wares}.",
		-- Beta starter coins (beta.lua)
		["Beta: your account received %d Chaos Coins to try the store. They are beta test coins: they and everything bought with them are wiped at launch."] =
			"Beta: sua conta recebeu %d Chaos Coins para testar a loja. São moedas de teste do beta: elas e tudo o que for comprado com elas serão apagados no lançamento.",
		-- Character Info: the character sheet (charsheet_core.lua, O423)
		["Offense"] = "Ataque",
		["Resistances"] = "Resistências",
		["Character"] = "Personagem",
		["Weapon attack: %s"] = "Ataque da arma: %s",
		["Average hit: %s"] = "Golpe médio: %s",
		["Hit range: %s - %s"] = "Faixa de golpe: %s - %s",
		["Biggest hit dealt: %s"] = "Maior golpe causado: %s",
		["Attack speed: +%s%%"] = "Velocidade de ataque: +%s%%",
		["Critical chance: %s%%"] = "Chance de crítico: %s%%",
		["Critical damage: +%s%%"] = "Dano crítico: +%s%%",
		["Critical chance: %s%% (cap; your sources give %s%%)"] = "Chance de crítico: %s%% (limite; suas fontes dão %s%%)",
		["Critical damage: +%s%% (cap; your sources give +%s%%)"] = "Dano crítico: +%s%% (limite; suas fontes dão +%s%%)",
		["Life leech: %s%% chance, %s%% of the hit"] = "Roubo de vida: %s%% de chance, %s%% do golpe",
		["Mana leech: %s%% chance, %s%% of the hit"] = "Roubo de mana: %s%% de chance, %s%% do golpe",
		["%s damage: +%s%%"] = "Dano %s: +%s%%",
		["Defense: %s"] = "Defesa: %s",
		["Armor: %s"] = "Armadura: %s",
		["Physical damage taken from monsters: -%s%%"] = "Dano físico recebido de monstros: -%s%%",
		["Maximum health: %s"] = "Vida máxima: %s",
		["Maximum mana: %s"] = "Mana máxima: %s",
		["Movement speed: %s"] = "Velocidade de movimento: %s",
		["%s: %s%%"] = "%s: %s%%",
		["Level: %s"] = "Nível: %s",
		["Class: %s"] = "Classe: %s",
		["Health: %s / %s"] = "Vida: %s / %s",
		["Mana: %s / %s"] = "Mana: %s / %s",
		["Capacity: %s"] = "Capacidade: %s",
		["Speed: %s"] = "Velocidade: %s",
		["Experience to next level: %s (%s%% done)"] = "Experiência para o próximo nível: %s (%s%% feito)",
		["Magic level: %s (%s%%)"] = "Nível mágico: %s (%s%%)",
		["%s: %s (%s%%)"] = "%s: %s (%s%%)",
		["Soul: %s"] = "Alma: %s",
		["Stamina: %dh %02dmin"] = "Stamina: %dh %02dmin",
		["Water"] = "Água",
		["Arcane"] = "Arcano",
		["Drowning"] = "Afogamento",
		["Life drain"] = "Dreno de vida",
		["Mana drain"] = "Dreno de mana",
		-- the four resistances and the defence rows of the character sheet (O464, player_defence.lua)
		["Cold"] = "Frio",
		["Lightning"] = "Raio",
		["Chaos"] = "Caos",
		["Armor share against a typical hit: %s%%"] = "Armadura contra um golpe típico: %s%%",
		["Physical reduction: %s%%"] = "Redução física: %s%%",
		["Dodge: %s%%"] = "Esquiva: %s%%",
		["Block: %s%%"] = "Bloqueio: %s%%",
		["Spell suppression: %s%%"] = "Supressão de magia: %s%%",
		["%s: %s%% (sources %s%%, level penalty -%s%%)"] = "%s: %s%% (fontes %s%%, penalidade de nível -%s%%)",
		["Maximum resistance: %s%%"] = "Resistência máxima: %s%%",
		["Fist Fighting"] = "Combate desarmado",
		["Club Fighting"] = "Clavas",
		["Sword Fighting"] = "Espadas",
		["Axe Fighting"] = "Machados",
		["Distance Fighting"] = "Combate à distância",
		["Fishing"] = "Pesca",
		-- Info & Services: Ancestral Store, Character Info (commands_ui.lua, class_unlocks.lua, ascension_quest.lua)
		["Wait a moment between purchases."] = "Espere um momento entre as compras.",
		["The purchase failed. Try again."] = "A compra falhou. Tente de novo.",
		["You need %d Ancestral Points; you have %d."] = "Você precisa de %d Ancestral Points; você tem %d.",
		["No room in your backpack: your %d Ancestral Points were returned."] =
			"Sem espaço na mochila: seus %d Ancestral Points foram devolvidos.",
		["Bought %dx %s; no room for the rest: %d Ancestral Points returned."] =
			"Comprou %dx %s; sem espaço para o resto: %d Ancestral Points devolvidos.",
		["Bought %dx %s for %d Ancestral Points."] = "Comprou %dx %s por %d Ancestral Points.",
		["Choose between 1 and %d."] = "Escolha entre 1 e %d.",
		["That item is not in the store."] = "Esse item não está na loja.",
		["No Double EXP active."] = "Nenhum Double EXP ativo.",
		["Unlocked classes: %s."] = "Classes desbloqueadas: %s.",
		["Locked classes: %s. Reach level %d with any character to unlock."] =
			"Classes bloqueadas: %s. Chegue ao nível %d com qualquer personagem para desbloquear.",
		["Locked classes: %s. To unlock: %s."] = "Classes bloqueadas: %s. Para desbloquear: %s.",
		["Ascension unlocks at level %d (you are level %d)."] = "A ascensão abre no nível %d (você está no nível %d).",
		-- Passive tree stat help (passivetree_stats_config.lua)
		["Elemental damage"] =
			"Dano elemental",
		["Resists"] =
			"Resistências",
		["Melee skills"] =
			"Skills corpo a corpo",
		["Life leech"] =
			"Roubo de vida",
		["Mana leech"] =
			"Roubo de mana",
		["Critical hits"] =
			"Golpes críticos",
		["Shielding"] =
			"Escudo",
		["Crafting skills"] =
			"Skills de criação",
		["Strength"] =
			"Força",
		["Intelligence"] =
			"Inteligência",
		["Dexterity"] =
			"Destreza",
		["Vitality"] =
			"Vitalidade",
		["Spirit"] =
			"Espírito",
		["Wisdom"] =
			"Sabedoria",
		["Speed"] =
			"Velocidade",
		["Attack speed"] =
			"Velocidade de ataque",
		["Shortens the time between your attacks by this percent (the weapon's own Attack Speed and dexterity count with it). The tree gives at most +15, the tree and the worn pieces together +45; the game never lets you attack more than three times per second, whatever you stack."] =
			"Encurta o tempo entre os seus ataques nesta porcentagem (o Attack Speed da própria arma e a destreza contam junto). A árvore dá no máximo +15, a árvore e as peças usadas juntas +45; o jogo nunca deixa você atacar mais de três vezes por segundo, não importa o quanto acumule.",
		["Experience"] =
			"Experiência",
		["Item find"] =
			"Item find",
		["Item rarity"] =
			"Raridade de item",
		["Sword skill"] =
			"Skill de espada",
		["Axe skill"] =
			"Skill de machado",
		["Club skill"] =
			"Skill de clava",
		["Distance skill"] =
			"Skill de distância",
		["Magic level"] =
			"Nível mágico",
		["Crit chance"] =
			"Chance de crítico",
		["Crit amount"] =
			"Dano crítico",
		["Life leech chance"] =
			"Chance de roubo de vida",
		["Life leech amount"] =
			"Quantidade de roubo de vida",
		["Mana leech chance"] =
			"Chance de roubo de mana",
		["Mana leech amount"] =
			"Quantidade de roubo de mana",
		["All elements"] =
			"Todos os elementos",
		["Passive tree and Spell Damage"] =
			"Árvore passiva e Spell Damage",
		["Unique passives"] =
			"Poderes únicos",
		["Gems"] =
			"Gemas",
		["Spell masteries"] =
			"Maestrias de magia",
		["Card set"] =
			"Conjunto de cartas",
		["Charms"] =
			"Charms",
		["Weapon family"] =
			"Família da arma",
		["Paragon"] =
			"Paragon",
		["Charms and weapon family"] =
			"Charms e família da arma",
		["Physical damage"] =
			"Dano físico",
		["Fire damage"] =
			"Dano de fogo",
		["Ice damage"] =
			"Dano de gelo",
		["Energy damage"] =
			"Dano de energia",
		["Earth damage"] =
			"Dano de terra",
		["Death damage"] =
			"Dano de morte",
		["Holy damage"] =
			"Dano sagrado",
		["Arcane damage"] =
			"Dano arcano",
		["Water damage"] =
			"Dano de água",
		["Healing"] =
			"Cura",
		["Life drain damage"] =
			"Dano de dreno de vida",
		["Mana drain damage"] =
			"Dano de dreno de mana",
		["Physical resist"] =
			"Resistência física",
		["Fire resist"] =
			"Resistência a fogo",
		["Ice resist"] =
			"Resistência a gelo",
		["Energy resist"] =
			"Resistência a energia",
		["Earth resist"] =
			"Resistência a terra",
		["Death resist"] =
			"Resistência a morte",
		["Holy resist"] =
			"Resistência sagrada",
		["Arcane resist"] =
			"Resistência arcana",
		["Water resist"] =
			"Resistência a água",
		["Life drain resist"] =
			"Resistência a dreno de vida",
		["Mana drain resist"] =
			"Resistência a dreno de mana",
		["All resists"] =
			"Todas as resistências",
		["Crafting skill"] =
			"Skill de criação",
		["Armorsmith skill"] =
			"Skill de armorsmith",
		["Weaponsmith skill"] =
			"Skill de weaponsmith",
		["Jewelsmith skill"] =
			"Skill de jewelsmith",
		["Mining skill"] =
			"Skill de mineração",
		["Woodcutting skill"] =
			"Skill de lenhador",
		["Herbalist skill"] =
			"Skill de herbalista",
		["Physical damage x (1 + value / 230). Value: 0.8 per point up to 60 points (+21%), then 0.2 per point up to 120 points (+26%). Past the cap the gain shrinks but never stops (soft cap)."] =
			"Dano físico x (1 + valor / 230). Valor: 0,8 por ponto até 60 pontos (+21%), depois 0,2 por ponto até 120 pontos (+26%). Acima do limite o ganho diminui, mas nunca para (limite suave).",
		["Damage of every type but physical, and healing, x (1 + value / 230). Value: 0.8 per point up to 60 points (+21%), then 0.2 per point up to 120 points (+26%). Past the cap the gain shrinks but never stops (soft cap)."] =
			"Dano de todo tipo menos físico, e cura, x (1 + valor / 230). Valor: 0,8 por ponto até 60 pontos (+21%), depois 0,2 por ponto até 120 pontos (+26%). Acima do limite o ganho diminui, mas nunca para (limite suave).",
		["Weapon hits (melee, distance, wand) deal 1 / (1 - value%) times the damage, like attacking faster. Value: 0.8 per point up to 20 points (+19%), then 1 per 15 points up to 80 points (+25%). Past the cap the gain shrinks but never stops (soft cap)."] =
			"Golpes de arma (corpo a corpo, distância, varinha) causam 1 / (1 - valor%) vezes o dano, como atacar mais rápido. Valor: 0,8 por ponto até 20 pontos (+19%), depois 1 a cada 15 pontos até 80 pontos (+25%). Acima do limite o ganho diminui, mas nunca para (limite suave).",
		["+0.8 percent maximum health per point up to 50 points (+40%), then +0.2 per point up to 100 points (+50%). Past the cap the gain shrinks but never stops (soft cap)."] =
			"+0,8 percent de vida máxima por ponto até 50 pontos (+40%), depois +0,2 por ponto até 100 pontos (+50%). Acima do limite o ganho diminui, mas nunca para (limite suave).",
		["+0.8 percent maximum mana per point up to 50 points (+40%), then +0.2 per point up to 100 points (+50%). Past the cap the gain shrinks but never stops (soft cap)."] =
			"+0,8 percent de mana máxima por ponto até 50 pontos (+40%), depois +0,2 por ponto até 100 pontos (+50%). Acima do limite o ganho diminui, mas nunca para (limite suave).",
		["No effect yet: the game gives wisdom no use."] =
			"Sem efeito por enquanto: o jogo ainda não dá uso à sabedoria.",
		["Walking speed. The tooltip shows the speed you gain; at most +80."] =
			"Velocidade de caminhada. A dica mostra a velocidade que você ganha; no máximo +80.",
		["Experience from monsters, in the percent shown."] =
			"Experiência de monstros, na porcentagem mostrada.",
		["Item find +0.2 per point (shown as the percent): scales the chance of better item rarities, +300 percent at most with everything else."] =
			"Item find +0,2 por ponto (mostrado como a porcentagem): aumenta a chance de raridades melhores de item, no máximo +300 percent com todo o resto.",
		["Item find +1 per point (shown as the percent): scales the chance of better item rarities, +300 percent at most with everything else."] =
			"Item find +1 por ponto (mostrado como a porcentagem): aumenta a chance de raridades melhores de item, no máximo +300 percent com todo o resto.",
		["+1 sword skill level per point: sword hit damage and accuracy."] =
			"+1 nível de skill de espada por ponto: dano e precisão dos golpes de espada.",
		["+1 axe skill level per point: axe hit damage and accuracy."] =
			"+1 nível de skill de machado por ponto: dano e precisão dos golpes de machado.",
		["+1 club skill level per point: club hit damage and accuracy."] =
			"+1 nível de skill de clava por ponto: dano e precisão dos golpes de clava.",
		["+1 distance skill level per point: bow, crossbow and throwing damage and accuracy."] =
			"+1 nível de skill de distância por ponto: dano e precisão de arco, besta e arremesso.",
		["+1 magic level per point: stronger spells, healing and runes."] =
			"+1 nível mágico por ponto: magias, curas e runas mais fortes.",
		["Spell modifier"] = "Modificador de magia",
		["Combo modifier"] = "Modificador de combo",
		["A mastery effect that changes one number of the spell combos for you: a longer window between the two casts, a shorter wait before the same combo fires on the same target again, or a shorter wait between two combos. Never more than one at a time."] =
			"Um efeito de maestria que muda um número dos combos de magia para você: uma janela maior entre os dois lançamentos, uma espera menor antes de o mesmo combo disparar de novo no mesmo alvo, ou uma espera menor entre dois combos. Nunca mais de um ao mesmo tempo.",
		["A mastery effect: one named spell gets a free support effect, the effect of a Common support rune at reduced strength. It takes no rune slot and never adds to a real rune of the same support."] =
			"Um efeito de maestria: uma magia nomeada ganha um efeito de suporte de graça, o efeito de uma runa de suporte Comum com força reduzida. Não ocupa slot de runa e nunca soma a uma runa de verdade do mesmo suporte.",
		["+1 shielding skill level per point: you block more of the hits you take with a shield."] =
			"+1 nível de escudo por ponto: você bloqueia mais dos golpes que recebe com um escudo.",
		["Percent chance that a hit is critical, rolled once against the sum of tree, gear and gems."] =
			"Chance em porcentagem de um golpe ser crítico, sorteada uma vez contra a soma da árvore, equipamento e gemas.",
		["A critical hit deals this many percent more damage."] =
			"Um golpe crítico causa essa porcentagem a mais de dano.",
		["Percent chance on each hit that it also heals you."] =
			"Chance em porcentagem de cada golpe também curar você.",
		["A leeching hit heals you for this percent of the damage it dealt."] =
			"Um golpe com roubo de vida cura você nessa porcentagem do dano causado.",
		["Percent chance on each hit that it also refills your mana."] =
			"Chance em porcentagem de cada golpe também recuperar sua mana.",
		["A leeching hit gives you this percent of the damage it dealt as mana."] =
			"Um golpe com roubo de mana dá a você essa porcentagem do dano causado como mana.",
		["+percent damage to every element at once (fire, ice, energy, earth, death, holy, water, arcane; not physical)."] =
			"+porcentagem de dano em todos os elementos de uma vez (fogo, gelo, energia, terra, morte, sagrado, água, arcano; não físico).",
		["+percent physical damage, full value up to +150 percent together with every other source of the type, then smaller gains without limit."] =
			"+porcentagem de dano físico, valor cheio até +150 percent junto com toda outra fonte do tipo, depois ganhos menores sem limite.",
		["+percent fire damage, full value up to +150 percent together with all elements, then smaller gains without limit."] =
			"+porcentagem de dano de fogo, valor cheio até +150 percent junto com todos os elementos, depois ganhos menores sem limite.",
		["+percent ice damage, full value up to +150 percent together with all elements, then smaller gains without limit."] =
			"+porcentagem de dano de gelo, valor cheio até +150 percent junto com todos os elementos, depois ganhos menores sem limite.",
		["+percent energy damage, full value up to +150 percent together with all elements, then smaller gains without limit."] =
			"+porcentagem de dano de energia, valor cheio até +150 percent junto com todos os elementos, depois ganhos menores sem limite.",
		["+percent earth damage, full value up to +150 percent together with all elements, then smaller gains without limit."] =
			"+porcentagem de dano de terra, valor cheio até +150 percent junto com todos os elementos, depois ganhos menores sem limite.",
		["+percent death damage, full value up to +150 percent together with all elements, then smaller gains without limit."] =
			"+porcentagem de dano de morte, valor cheio até +150 percent junto com todos os elementos, depois ganhos menores sem limite.",
		["+percent holy damage, full value up to +150 percent together with all elements, then smaller gains without limit."] =
			"+porcentagem de dano sagrado, valor cheio até +150 percent junto com todos os elementos, depois ganhos menores sem limite.",
		["+percent arcane damage, full value up to +150 percent together with all elements, then smaller gains without limit."] =
			"+porcentagem de dano arcano, valor cheio até +150 percent junto com todos os elementos, depois ganhos menores sem limite.",
		["+percent water damage, full value up to +150 percent together with all elements, then smaller gains without limit."] =
			"+porcentagem de dano de água, valor cheio até +150 percent junto com todos os elementos, depois ganhos menores sem limite.",
		["+percent healing done by your heal spells and potions (mana potions too)."] =
			"+porcentagem de cura feita pelas suas magias de cura e poções (as de mana também).",
		["+percent life drain damage."] =
			"+porcentagem de dano de dreno de vida.",
		["+percent mana drain damage."] =
			"+porcentagem de dano de dreno de mana.",
		["Takes this percent less physical damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano físico, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less fire damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano de fogo, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less ice damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano de gelo, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less energy damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano de energia, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less earth damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano de terra, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less death damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano de morte, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less holy damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano sagrado, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less arcane damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano arcano, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less water damage, at most 75 percent (gear adds on top)."] =
			"Recebe essa porcentagem a menos de dano de água, no máximo 75 por cento (o equipamento soma por cima).",
		["Takes this percent less life drain damage, at most 75%."] =
			"Recebe essa porcentagem a menos de dano de dreno de vida, no máximo 75%.",
		["Takes this percent less mana drain damage, at most 75%."] =
			"Recebe essa porcentagem a menos de dano de dreno de mana, no máximo 75%.",
		["Adds this percent to the resist of every element (fire, ice, energy, earth, death, holy, water, arcane), at most 75 percent each."] =
			"Soma essa porcentagem à resistência de todos os elementos (fogo, gelo, energia, terra, morte, sagrado, água, arcano), no máximo 75 por cento cada.",
		-- O464: the tree counts half of a resistance point, at most 30 (passivetree_stats_config.lua TREE_NOTE)
		["Takes this percent less fire damage, at most 75 percent (gear adds on top). In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano de fogo, no máximo 75 por cento (o equipamento soma por cima). Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less ice damage, at most 75 percent (gear adds on top). In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano de gelo, no máximo 75 por cento (o equipamento soma por cima). Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less energy damage, at most 75 percent (gear adds on top). In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano de energia, no máximo 75 por cento (o equipamento soma por cima). Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less earth damage, at most 75 percent (gear adds on top). In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano de terra, no máximo 75 por cento (o equipamento soma por cima). Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less death damage, at most 75 percent (gear adds on top). In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano de morte, no máximo 75 por cento (o equipamento soma por cima). Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less holy damage, at most 75 percent (gear adds on top). In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano sagrado, no máximo 75 por cento (o equipamento soma por cima). Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less arcane damage, at most 75 percent (gear adds on top). In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano arcano, no máximo 75 por cento (o equipamento soma por cima). Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less water damage, at most 75 percent (gear adds on top). In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano de água, no máximo 75 por cento (o equipamento soma por cima). Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less life drain damage, at most 75%. In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano de dreno de vida, no máximo 75%. Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Takes this percent less mana drain damage, at most 75%. In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Recebe essa porcentagem a menos de dano de dreno de mana, no máximo 75%. Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Adds this percent to the resist of every element (fire, ice, energy, earth, death, holy, water, arcane), at most 75 percent each. In the resistance of its group a point counts as half a point, and the tree gives at most 30."] =
			"Soma essa porcentagem à resistência de todos os elementos (fogo, gelo, energia, terra, morte, sagrado, água, arcano), no máximo 75 por cento cada. Na resistência do seu grupo, um ponto vale meio ponto, e a árvore dá no máximo 30.",
		["Raises your crafting skill; no combat effect."] =
			"Aumenta seu skill de criação; sem efeito em combate.",
		["Raises your armorsmith skill; no combat effect."] =
			"Aumenta seu skill de armorsmith; sem efeito em combate.",
		["Raises your weaponsmith skill; no combat effect."] =
			"Aumenta seu skill de weaponsmith; sem efeito em combate.",
		["Raises your jewelsmith skill; no combat effect."] =
			"Aumenta seu skill de jewelsmith; sem efeito em combate.",
		["Raises your mining skill; no combat effect."] =
			"Aumenta seu skill de mineração; sem efeito em combate.",
		["Raises your woodcutting skill; no combat effect."] =
			"Aumenta seu skill de lenhador; sem efeito em combate.",
		["Raises your herbalist skill; no combat effect."] =
			"Aumenta seu skill de herbalista; sem efeito em combate.",
		-- Auto build (passive_builds_config.lua, passive_builds.lua)
		["Damage"] =
			"Dano",
		["Raw damage: the damage nodes, your weapon or spell skill and the damage multipliers."] =
			"Dano bruto: os nós de dano, o skill da sua arma ou magia e os multiplicadores de dano.",
		["Critical strikes"] =
			"Golpes críticos",
		["Critical hit chance and amount, with the skill and attributes that feed your hits."] =
			"Chance e dano de crítico, com o skill e os atributos que alimentam seus golpes.",
		["Life and mana leech"] =
			"Roubo de vida e mana",
		["Life and mana leech chance and amount, and healing spells, to sustain yourself from your own hits."] =
			"Chance e quantidade de roubo de vida e mana, e magias de cura, para se manter com os próprios golpes.",
		["Mana"] =
			"Mana",
		["A deeper mana pool and leech for it, mana drain damage and absorb, and magic level."] =
			"Uma mana maior e roubo de mana, dano e resistência a dreno de mana, e nível mágico.",
		["Defense"] =
			"Defesa",
		["Health, resistances to every damage type and the shielding skill."] =
			"Vida, resistência a todo tipo de dano e o skill de escudo.",
		["Movement speed first; attack speed nodes and dexterity on the way."] =
			"Velocidade de movimento primeiro; nós de velocidade de ataque e destreza pelo caminho.",
		["Loot"] =
			"Loot",
		["Item find and item rarity: more drops, better drops."] =
			"Item find e raridade de item: mais drops, drops melhores.",
		["Experience gained from monsters."] =
			"Experiência ganha de monstros.",
		["Physical"] =
			"Físico",
		["Physical damage, physical absorb and the melee or distance skills."] =
			"Dano físico, resistência física e os skills corpo a corpo ou de distância.",
		["Fire"] =
			"Fogo",
		["Fire damage and fire resistance."] =
			"Dano e resistência a fogo.",
		["Ice"] =
			"Gelo",
		["Ice damage and ice resistance."] =
			"Dano e resistência a gelo.",
		["Energy"] =
			"Energia",
		["Energy damage and energy resistance."] =
			"Dano e resistência a energia.",
		["Earth"] =
			"Terra",
		["Earth damage and earth resistance."] =
			"Dano e resistência a terra.",
		["Holy"] =
			"Sagrado",
		["Holy damage and holy resistance."] =
			"Dano e resistência sagrada.",
		["Death"] =
			"Morte",
		["Death damage and death resistance."] =
			"Dano e resistência a morte.",
		["Summons"] =
			"Invocações",
		["The army and companion nodes of the class, with health and mana for the owner."] =
			"Os nós de exército e companheiro da classe, com vida e mana para o dono.",
		["Hybrid"] =
			"Híbrido",
		["A balance of damage, health and resistances."] =
			"Um equilíbrio de dano, vida e resistências.",
		["Damage first: the damage nodes of your class, then crit and skill."] =
			"Dano primeiro: os nós de dano da sua classe, depois crítico e skill.",
		["Survivability first: health, resistances and the shielding skill."] =
			"Sobrevivência primeiro: vida, resistências e o skill de escudo.",
		["Staying power: leech and health on the way to the class keystones."] =
			"Resistência: roubo de vida e vida no caminho dos keystones da classe.",
		["Support: mana and the support keystones of the class."] =
			"Suporte: mana e os keystones de suporte da classe.",
		["Summons: the army or companion nodes, with health for the owner."] =
			"Invocações: os nós de exército ou companheiro, com vida para o dono.",
		["Speed and evasion with enough damage to hunt."] =
			"Velocidade e esquiva com dano suficiente para caçar.",
		["Critical strikes: chance and amount on the class path."] =
			"Golpes críticos: chance e dano no caminho da classe.",
		["One element: its damage nodes and resistance."] =
			"Um elemento: seus nós de dano e de resistência.",
		["All damage"] =
			"Todo dano",
		["Attack speed %"] =
			"Velocidade de ataque %",
		["Experience %"] =
			"Experiência %",
		["Item find %"] =
			"Item find %",
		["Item rarity %"] =
			"Raridade de item %",
		["Healing spells"] =
			"Magias de cura",
		["Slayer"] =
			"Carniceiro",
		["Bulwark"] =
			"Baluarte",
		["Bloodied"] =
			"Sanguinário",
		["Unbreakable"] =
			"Inquebrável",
		["Retaliator"] =
			"Retaliador",
		["Heavy Hitter"] =
			"Golpe Pesado",
		["Rage Engine"] =
			"Motor da Fúria",
		["Bloodrunner"] =
			"Corredor de Sangue",
		["Crusher"] =
			"Esmagador",
		["Sharpshooter"] =
			"Atirador",
		["Skirmisher"] =
			"Escaramuçador",
		["Steady Aim"] =
			"Mira Firme",
		["Marked Target"] =
			"Alvo Marcado",
		["Hunter's Focus"] =
			"Foco do Caçador",
		["Evasive Hunter"] =
			"Caçador Evasivo",
		["Pack Leader"] =
			"Líder da Matilha",
		["Wild Volley"] =
			"Saraivada Selvagem",
		["Hardy Warden"] =
			"Guardião Robusto",
		["Arcanist"] =
			"Arcanista",
		["Mana Weaver"] =
			"Tecelão de Mana",
		["Warded Mage"] =
			"Mago Protegido",
		["Overloaded"] =
			"Sobrecarregado",
		["Pyromancer"] =
			"Piromante",
		["Channeler"] =
			"Canalizador",
		["Support Weaver"] =
			"Tecelão de Apoio",
		["Lifeline"] =
			"Linha de Vida",
		["Illusory Striker"] =
			"Golpeador Ilusório",
		["Venomblade"] =
			"Lâmina Venenosa",
		["Shadow Dancer"] =
			"Dançarino das Sombras",
		["Cutthroat"] =
			"Degolador",
		["Twin Fangs"] =
			"Presas Gêmeas",
		["Phantom"] =
			"Fantasma",
		["Plaguebearer"] =
			"Portador da Praga",
		["Duelist"] =
			"Duelista",
		["Iaido Striker"] =
			"Golpeador Iaido",
		["Bloodblade"] =
			"Lâmina de Sangue",
		["Grave Caller"] =
			"Invocador de Tumbas",
		["Soul Siphon"] =
			"Sifão de Almas",
		["Death Mage"] =
			"Mago da Morte",
		["Rot Curser"] =
			"Amaldiçoador da Podridão",
		["Soul Hoarder"] =
			"Acumulador de Almas",
		["Lifedrinker"] =
			"Bebedor de Vida",
		["Bone Army"] =
			"Exército de Ossos",
		["Bone Warden"] =
			"Guardião de Ossos",
		["Ossuary Fury"] =
			"Fúria do Ossuário",
		["Iron Body"] =
			"Corpo de Ferro",
		["Fist Flurry"] =
			"Rajada de Punhos",
		["Chi Surge"] =
			"Surto de Chi",
		["Hundred Fists"] =
			"Cem Punhos",
		["Pressure Points"] =
			"Pontos de Pressão",
		["Shadow Step"] =
			"Passo Sombrio",
		["Chi Healer"] =
			"Curandeiro de Chi",
		["Stone Sage"] =
			"Sábio de Pedra",
		["Healing Fist"] =
			"Punho Curador",
		["Zealot"] =
			"Zeloso",
		["Shield Wall"] =
			"Muralha de Escudos",
		["Penitent"] =
			"Penitente",
		["Judge"] =
			"Juiz",
		["Burning Zeal"] =
			"Zelo Ardente",
		["Purifier"] =
			"Purificador",
		["Bastion"] =
			"Bastião",
		["Beacon"] =
			"Farol",
		["Retributor"] =
			"Retribuidor",
		["Traps and mines"] =
			"Armadilhas e minas",
		["Snare damage follows your weapon skill and damage nodes, with the keystone that arms more traps and mines."] =
			"O dano das armadilhas segue seu skill de arma e os nós de dano, com o keystone que arma mais armadilhas e minas.",
		["Party support"] =
			"Suporte ao grupo",
		["Mana, healing spells and magic level, with the keystones that buff and heal your party."] =
			"Mana, magias de cura e nível mágico, com os keystones que fortalecem e curam o seu grupo.",
		["Retaliation"] =
			"Retaliação",
		["Hold the line and hit back: health and resistances, with the keystones that reflect, counter and survive."] =
			"Segure a linha e revide: vida e resistências, com os keystones que refletem, contra-atacam e sobrevivem.",
		["Area clearing"] =
			"Limpeza de área",
		["Damage and attack speed, with the keystones that hit more than one enemy."] =
			"Dano e velocidade de ataque, com os keystones que atingem mais de um inimigo.",
		["Single target"] =
			"Alvo único",
		["Critical hits and damage multipliers, with the keystones that make one target die faster."] =
			"Críticos e multiplicadores de dano, com os keystones que fazem um alvo morrer mais rápido.",
		["Area: keystones that hit the whole pack, with the damage nodes of your class."] =
			"Área: keystones que atingem o bando todo, com os nós de dano da sua classe.",
		["Damage over time: poison, bleed and curses that keep working."] =
			"Dano ao longo do tempo: veneno, sangramento e maldições que continuam agindo.",
		["Retaliation: attackers pay for every hit."] =
			"Retaliação: quem ataca paga por cada golpe.",
		["Single target: keystones that kill one enemy fast, with crit and skill."] =
			"Alvo único: keystones que matam um inimigo rápido, com crítico e skill.",
		["Traps and mines: set them, then set them off."] =
			"Armadilhas e minas: arme e depois detone.",
		["Pack Alpha wolves and Stormstring arcs. Price: the main bow hit is 10% weaker."] =
			"Os lobos do Pack Alpha e os arcos do Stormstring. Preço: o golpe principal do arco é 10% mais fraco.",
		["Ricochet and Longshot: the bow bounces through a pack. Price: the wolves are filler, close hits are 15% weaker."] =
			"Ricochet e Longshot: o arco ricocheteia pelo bando. Preço: os lobos viram reforço, golpes de perto são 15% mais fracos.",
		["Pack Alpha with health and resistances for safe solo hunts. Price: low damage."] =
			"Pack Alpha com vida e resistências para caçadas solo seguras. Preço: pouco dano.",
		["Cleaving Arc hits the pack, Undying Rage heals on every blow. Price: Cleaving Arc needs a two-hander."] =
			"O Cleaving Arc atinge o bando, o Undying Rage cura a cada golpe. Preço: o Cleaving Arc exige uma arma de duas mãos.",
		["Sanguine and Undying Rage: leech and heal on every hit. Price: healing from others is 30% lower."] =
			"Sanguine e Undying Rage: roubo de vida e cura a cada golpe. Preço: a cura vinda de outros é 30% menor.",
		["Earthbreaker slams and Cascade Edge bursts on crits. Price: other hits 10% weaker, non-crits 5% weaker."] =
			"O Earthbreaker esmaga o chão e o Cascade Edge explode nos críticos. Preço: outros golpes 10% mais fracos, não críticos 5% mais fracos.",
		["Bone Colossus and Covenant of the Grave: a big army. Price: your own spells are 25% weaker."] =
			"Bone Colossus e Covenant of the Grave: um grande exército. Preço: suas próprias magias são 25% mais fracas.",
		["Bone Colossus with health and resistances. Price: low damage."] =
			"Bone Colossus com vida e resistências. Preço: pouco dano.",
		["Reaper's Toll doubles hits on weak monsters, Corpse Detonation blasts every kill of your minions. Price: your hits are weaker on healthy monsters."] =
			"O Reaper's Toll dobra os golpes em monstros fracos, a Corpse Detonation explode cada morte dos seus lacaios. Preço: seus golpes são mais fracos em monstros saudáveis.",
		["Deadeye shots, Hunter's Focus stacks and Longshot: one target dies fast. Price: slow on packs."] =
			"Tiros de Deadeye, acúmulos do Hunter's Focus e Longshot: um alvo morre rápido. Preço: lento contra bandos.",
		["Stormquiver"] =
			"Stormquiver",
		["Stormstring arcs lightning through the pack. Price: the main bow hit is 10% weaker."] =
			"O Stormstring faz arcos de raio pelo bando. Preço: o golpe principal do arco é 10% mais fraco.",
		["Cascade Hunter"] =
			"Caçador de Cascata",
		["Cascade Edge bursts on the neighbours of every crit. Price: non-critical hits are 5% weaker."] =
			"O Cascade Edge explode nos vizinhos de cada crítico. Preço: golpes não críticos são 5% mais fracos.",
		["Arcane Echo repeats area spells, Elemental Overload primes the next element. Price: Overload pays only if you change element."] =
			"O Arcane Echo repete magias de área, o Elemental Overload prepara o próximo elemento. Preço: o Overload só compensa se você trocar de elemento.",
		["Effigy Caller"] =
			"Invocador de Efígies",
		["Cinder Effigies repeat your area spell every 2 seconds. Price: your spells are 25% weaker, one target gains nothing."] =
			"Efígies de Cinzas repetem sua magia de área a cada 2 segundos. Preço: suas magias são 25% mais fracas, um alvo só não ganha nada.",
		["Vigil Keeper"] =
			"Guardião das Vigílias",
		["Covenant of Vigils: vigils for the party on a deep mana pool. Price: your own damage is 10% weaker."] =
			"Covenant of Vigils: vigílias para o grupo sobre uma mana profunda. Preço: seu próprio dano é 10% menor.",
		["Shared Phantasm and Inspiring Illusion: your party hits harder and heals. Price: needs a party, little own damage."] =
			"Shared Phantasm e Inspiring Illusion: seu grupo bate mais forte e se cura. Preço: exige um grupo, pouco dano próprio.",
		["An area caster: Cinder Effigies repeat each cast. Price: your spells are 25% weaker, one target gains nothing."] =
			"Um mago de área: Efígies de Cinzas repetem cada conjuração. Preço: suas magias são 25% mais fracas, um alvo só não ganha nada.",
		["Divine Verdict lets Radiant Strikes judge, Dawnchain chains holy light. Price: your spells are 10% weaker."] =
			"O Divine Verdict faz os Radiant Strikes julgarem, a Dawnchain encadeia luz sagrada. Preço: suas magias são 10% mais fracas.",
		["Ember Brand"] =
			"Marca de Brasa",
		["Sigil of Cinders brands one target and burns its neighbours. Price: damage that is not fire or holy is 15% weaker."] =
			"O Sigil of Cinders marca um alvo e queima os vizinhos. Preço: dano que não é de fogo nem sagrado é 15% mais fraco.",
		["Rebuker"] =
			"Repreensor",
		["Radiant Rebuke: a shield blocks one hit in five and answers with a holy nova. Price: weapon hits are 10% weaker."] =
			"Radiant Rebuke: um escudo bloqueia um golpe em cada cinco e responde com uma holy nova. Preço: golpes de arma são 10% mais fracos.",
		["Flowing Mercy and Overgrowth: your heals reach a second ally and keep healing. Price: little damage."] =
			"Flowing Mercy e Overgrowth: suas curas alcançam um segundo aliado e continuam curando. Preço: pouco dano.",
		["Scarred Discipline: every hit you take builds chi and cuts damage. Price: no evasion."] =
			"Scarred Discipline: cada golpe que você leva gera chi e reduz o dano. Preço: sem esquiva.",
		["Flowing Mercy with Sanguine leech: a healer that fights. Price: healing you receive is 30% lower."] =
			"Flowing Mercy com roubo de vida do Sanguine: um curandeiro que luta. Preço: a cura que você recebe é 30% menor.",
		["Immovable and Bulwark: the toughest way to stand. Price: kills come slowly."] =
			"Immovable e Bulwark: o jeito mais firme de resistir. Preço: as mortes demoram.",
		["Elemental Overload: a spell of a new element hits harder. Price: it pays only if you change element every cast."] =
			"Elemental Overload: uma magia de um elemento novo bate mais forte. Preço: só compensa se você trocar de elemento a cada conjuração.",
		["Pyre Walker"] =
			"Caminhante da Pira",
		["Pyre Oath burns the pack around you while you stand tough. Price: your other damage is 25% weaker and you burn too."] =
			"O Pyre Oath queima o bando ao seu redor enquanto você resiste firme. Preço: seu outro dano é 25% mais fraco e você também queima.",
		["Earthbreaker slams and Executioner finishes. Price: most hits are 10% weaker and no tank keystone."] =
			"O Earthbreaker esmaga o chão e o Executioner dá o golpe final. Preço: a maioria dos golpes é 10% mais fraca e nenhum keystone de tanque.",
		["Hoarded Souls with the rot and curse nodes: damage over time. Price: a slow start."] =
			"Hoarded Souls com os nós de podridão e maldição: dano ao longo do tempo. Preço: um começo lento.",
		["Soul Reaper"] =
			"Ceifador de Almas",
		["Reaper's Toll doubles hits on weak monsters, Corpse Detonation blasts every kill. Price: your hits are weaker on healthy monsters."] =
			"O Reaper's Toll dobra os golpes em monstros fracos, a Corpse Detonation explode cada morte. Preço: seus golpes são mais fracos em monstros saudáveis.",
		["Sanguine leech with Life Siphon. Price: healing from others is 30% lower."] =
			"Roubo de vida do Sanguine com o Life Siphon. Preço: a cura vinda de outros é 30% menor.",
		["Seventh Palm: every 5th hit lands double and shocks its neighbours. Price: the other hits are 10% weaker."] =
			"Seventh Palm: todo 5º golpe cai em dobro e abala os vizinhos. Preço: os outros golpes são 10% mais fracos.",
		["Palm Piercer"] =
			"Perfurador de Palma",
		["Piercing Palm hits pass through to the next two enemies, Scarred Discipline cuts damage taken. Price: no evasion, each hit is 5% weaker."] =
			"Os golpes do Piercing Palm atravessam até os dois próximos inimigos, o Scarred Discipline reduz o dano recebido. Preço: sem esquiva, cada golpe é 5% mais fraco.",
		["Elemental Overload with health and resistances. Price: low damage."] =
			"Elemental Overload com vida e resistências. Preço: pouco dano.",
		["Covenant of the Grave: minions hit harder and last longer. Price: your own spells are 25% weaker."] =
			"Covenant of the Grave: lacaios batem mais forte e duram mais. Preço: suas próprias magias são 25% mais fracas.",
		["Grave Effigies"] =
			"Efígies da Tumba",
		["Living Shadow opens a damage window after a dodge, Cascade Edge bursts on crits. Price: non-crits are 5% weaker."] =
			"Living Shadow abre uma janela de dano depois de uma esquiva, o Cascade Edge explode nos críticos. Preço: golpes não críticos são 5% mais fracos.",
		["Shadow Twin sometimes strikes twice, Fleet Shadow adds dodge. Price: you take 6% more damage."] =
			"A Shadow Twin às vezes golpeia duas vezes, a Fleet Shadow soma esquiva. Preço: você leva 6% mais dano.",
		["Poison on every attack that spreads when the pack dies. Price: evasion halved, weapon hits weaker."] =
			"Veneno em todo ataque que se espalha quando o bando morre. Preço: esquiva pela metade, golpes de arma mais fracos.",
		["Deadeye crossbow shots and the Longshot range bonus for one target. Price: hits within 2 sqm are 15% weaker."] =
			"Tiros de besta do Deadeye e o bônus de alcance do Longshot para um alvo. Preço: golpes a até 2 sqm são 15% mais fracos.",
		["Stormstring arcs and Ricochet bounces clear packs from range. Price: the main bow hit is 10% weaker."] =
			"Stormstring e Ricochet limpam bandos à distância. Preço: o golpe principal do arco é 10% mais fraco.",
		["Barbed Hunter"] =
			"Caçador Farpado",
		["Barbed Quiver makes every shot bleed: strong in long fights. Price: the hit itself is 10% weaker."] =
			"O Barbed Quiver faz cada tiro sangrar: forte em lutas longas. Preço: o golpe em si é 10% mais fraco.",
		["Way of the Blade: Counter Stance parries every melee hit. Price: low damage."] =
			"Way of the Blade: o Counter Stance apara todo golpe corpo a corpo. Preço: pouco dano.",
		["Shadow Twin and Cascade Edge for crit duels. Price: you take 6% more damage, non-crits 5% weaker."] =
			"Shadow Twin e Cascade Edge para duelos de crítico. Preço: você leva 6% mais dano, não críticos 5% mais fracos.",
		["Way of the Blade parries, Sanguine leeches on every hit. Price: healing from others is 30% lower."] =
			"O Way of the Blade apara, o Sanguine rouba vida a cada golpe. Preço: a cura vinda de outros é 30% menor.",
		["Bastion widens your aura and covers the party. Price: little damage."] =
			"O Bastion alarga a sua aura e cobre o grupo. Preço: pouco dano.",
		["Reliquary Keeper"] =
			"Guardião do Relicário",
		["A Reliquary Warden follows you: it heals and buffs the party and burns enemies. Price: your own damage is 10% weaker."] =
			"Um Reliquary Warden segue você: cura e fortalece o grupo e queima inimigos. Preço: seu próprio dano é 10% menor.",
		["Thorns, Thornbound Oath and Penitent's Wrath: attackers pay for every hit. Price: your damage is 10% weaker, your aura is halved."] =
			"Thorns, Thornbound Oath e Penitent's Wrath: quem ataca paga por cada golpe. Preço: seu dano é 10% menor, sua aura é pela metade.",
		["Hundred Hands feeds chi from crits, Cascade Edge bursts on them. Price: non-crits are 5% weaker."] =
			"O Hundred Hands gera chi nos críticos, o Cascade Edge explode neles. Preço: golpes não críticos são 5% mais fracos.",
		["Seventh Palm: every 5th hit lands double. Price: the other hits are 10% weaker."] =
			"Seventh Palm: todo 5º golpe cai em dobro. Preço: os outros golpes são 10% mais fracos.",
		["Hundred Hands and Iron Tithe: vigils paid in health give speed. Price: part of your health is reserved."] =
			"Hundred Hands e Iron Tithe: vigílias pagas com vida dão velocidade. Preço: parte da sua vida fica reservada.",
		["Dawnchain chains holy light, Penitent's Wrath answers every hit. Price: your spells are 10% weaker, your aura is halved."] =
			"A Dawnchain encadeia luz sagrada, o Penitent's Wrath responde a cada golpe. Preço: suas magias são 10% mais fracas, sua aura é pela metade.",
		["Shield, resistances and the Templar aura. Price: little damage."] =
			"Escudo, resistências e a aura do Templário. Preço: pouco dano.",
		["Pyre Oath burns the pack around you. Price: your other damage is 25% weaker and you burn too."] =
			"O Pyre Oath queima o bando ao seu redor. Preço: seu outro dano é 25% mais fraco e você também queima.",
		["Shadow Twin sometimes strikes twice, Cascade Edge bursts on crits. Price: you take 6% more damage, non-crits 5% weaker."] =
			"A Shadow Twin às vezes golpeia duas vezes, o Cascade Edge explode nos críticos. Preço: você leva 6% mais dano, não críticos 5% mais fracos.",
		["Mine-layer"] =
			"Minador",
		["Traps and mines for the pack, set off by hand. Price: your other hits are 15% weaker and it needs set-up."] =
			"Armadilhas e minas para o bando, detonadas à mão. Preço: seus outros golpes são 15% mais fracos e exige preparo.",
		["Two-hander cleaves and Earthbreaker slams for packs. Price: other melee hits are 10% weaker."] =
			"A arma de duas mãos corta em arco e o Earthbreaker esmaga bandos. Preço: os outros golpes corpo a corpo são 10% mais fracos.",
		["Shield, health and resistances: Bulwark blocks and reflects. Price: needs a shield, kills come slowly."] =
			"Escudo, vida e resistências: o Bulwark bloqueia e reflete. Preço: exige um escudo, as mortes demoram.",
		["Sanguine leech and Rampage kill stacks. Price: you receive 30% less healing and take more damage per stack."] =
			"Roubo de vida do Sanguine e acúmulos do Rampage a cada morte. Preço: você recebe 30% menos cura e leva mais dano a cada acúmulo.",
		-- Auto build messages (passive_builds.lua)
		["Unknown build."] =
			"Build desconhecida.",
		["That build is not for your class."] =
			"Essa build não é para a sua classe.",
		["Malformed request."] =
			"Pedido inválido.",
		["Nothing would change: you already have this build, or you have no free points."] =
			"Nada mudaria: você já tem essa build, ou não tem pontos livres.",
		["The price changed since the preview. Open the build again."] =
			"O preço mudou desde a prévia. Abra a build de novo.",
		["You need %s gold coins (carried or in the bank) to reset your tree first."] =
			"Você precisa de %s moedas de ouro (na bolsa ou no banco) para resetar sua árvore primeiro.",
		["Auto build: %d nodes now allocated, %d taken back%s."] =
			"Auto build: %d nós alocados agora, %d devolvidos%s.",
		["for %s gold coins"] =
			"por %s moedas de ouro",
		["(free)"] =
			"(grátis)",
		["Auto build: %d nodes added, %d in all."] =
			"Auto build: %d nós adicionados, %d no total.",
		["%d more nodes of the build need more points."] =
			"Mais %d nós da build precisam de mais pontos.",
		["Too fast: wait a moment and apply again."] =
			"Rápido demais: espere um momento e aplique de novo.",
		["Too fast: wait a moment and try again."] =
			"Rápido demais: espere um momento e tente de novo.",
		["Too fast: wait a moment and pick the build again."] =
			"Rápido demais: espere um momento e escolha a build de novo.",
		["The preview could not be made. Try another build or try again later."] =
			"Não foi possível montar a prévia. Tente outra build ou tente mais tarde.",
		-- Service NPCs (service_npcs*.lua, data/npc/scripts/chaos_service_npc.lua and the five NPC XMLs)
		["%s has %d free houses, the cheapest: %s. Say {buy} and a name."] =
			"%s tem %d casas livres, as mais baratas: %s. Diga {comprar} e um nome.",
		["%s in %s costs %s gold coins, paid from your backpack and then the bank. Do you want it? Say {yes}."] =
			"%s em %s custa %s moedas de ouro, pagos da sua mochila e depois do banco. Quer? Diga {sim}.",
		["%s is yours. Keep the rent in your bank, or the house returns to me."] =
			"%s é sua. Deixe o aluguel no banco, ou a casa volta para mim.",
		["A class change takes a token from the store, and you have %d. The window shows the free switch of an old character as well."] =
			"Uma troca de classe usa um token da loja, e você tem %d. A janela mostra também a troca grátis de um personagem antigo.",
		["A house needs a premium account."] =
			"Uma casa exige conta premium.",
		["A name change takes a token from the store, and you have %d. Choose the new name in the window."] =
			"Uma troca de nome usa um token da loja, e você tem %d. Escolha o novo nome na janela.",
		["A roof keeps the rain off, |PLAYERNAME|."] =
			"Um teto afasta a chuva, |PLAYERNAME|.",
		["As you wish."] =
			"Como quiser.",
		["Cassian Auric. I keep the gold that you cannot carry. Ask to {open} your account."] =
			"Cassian Auric. Guardo o ouro que você não consegue carregar. Peça para {abrir} sua conta.",
		["Come again, |PLAYERNAME|."] =
			"Volte sempre, |PLAYERNAME|.",
		["Come back for it any time, |PLAYERNAME|."] =
			"Volte para buscar quando quiser, |PLAYERNAME|.",
		["Every boss gives you %d free pocket charges a day, renewed at midnight. A charge buys a private fight. The ledger shows what you hold."] =
			"Cada chefe dá %d cargas de bolso grátis por dia, renovadas à meia-noite. Uma carga compra uma luta privada. O registro mostra quantas você tem.",
		["Familiars are not on this server."] =
			"Não há familiares neste servidor.",
		["Free houses by town: %s. Ask for the {list} of a town."] =
			"Casas livres por cidade: %s. Peça a {lista} de uma cidade.",
		["Hello, |PLAYERNAME|. I sell houses. Say {list} to see the free ones, or {buy} and the name of a house."] =
			"Olá, |PLAYERNAME|. Eu vendo casas. Diga {lista} para ver as livres, ou {comprar} e o nome de uma casa.",
		["Good hunting, |PLAYERNAME|."] =
			"Boa caçada, |PLAYERNAME|.",
		["Halvard Deedkeeper. I sell the free houses of the land and take back the ones you leave. Ask for the {list}, or say {buy} and a house name."] =
			"Halvard Deedkeeper. Vendo as casas livres da terra e recebo de volta as que você deixa. Peça a {lista}, ou diga {comprar} e o nome da casa.",
		["Here is the ledger. A boss that is out of reach can be fought in a pocket of its own: the Pocket button spends a charge."] =
			"Aqui está o registro. Um chefe fora de alcance pode ser enfrentado num bolso só dele: o botão Pocket gasta uma carga.",
		["Houses are not for sale on this server."] =
			"Casas não estão à venda neste servidor.",
		["Hello, |PLAYERNAME|. I know where every boss is and when it comes back. Say {bosses} for the list, or {charges} for the private boss fights you have each day."] =
			"Olá, |PLAYERNAME|. Eu sei onde está cada chefe e quando ele volta. Diga {chefes} para a lista, ou {cargas} para as lutas particulares que você tem por dia.",
		["I know no house of that name."] =
			"Não conheço casa com esse nome.",
		["More than one house fits that name. Say it fully."] =
			"Mais de uma casa combina com esse nome. Diga o nome completo.",
		["No house is free at the moment."] =
			"Nenhuma casa está livre no momento.",
		-- O394: Dorrin Alewright, the rumourmonger (chaos_service_npc.lua ANSWERS.rumours, his XML)
		["Hello, |PLAYERNAME|. For a few coins I tell you when and where the next invasion, world boss or rare monster shows up. Say {rumours} to hear one."] =
			"Olá, |PLAYERNAME|. Por algumas moedas eu conto quando e onde aparece a próxima invasão, chefe do mundo ou monstro raro. Diga {boatos} para ouvir um.",
		["Mind the hour, |PLAYERNAME|."] =
			"Fique de olho na hora, |PLAYERNAME|.",
		["Some folk never finish their drink."] =
			"Tem gente que nunca termina a bebida.",
		["Dorrin Alewright. I pour, I listen, and for a few coins I tell what I hear. Ask for the {rumours}, or the {price}."] =
			"Dorrin Alewright. Eu sirvo, eu escuto e, por umas moedas, conto o que ouço. Peça os {boatos}, ou o {preço}.",
		["A rumour costs you %s gold. One per tale: I never sell the same story twice."] =
			"Um boato custa %s de ouro. Um por história: nunca vendo a mesma história duas vezes.",
		["The taps are dry and so am I. No rumours today."] =
			"As torneiras secaram, e eu também. Nada de boatos hoje.",
		["Nothing new has reached my ears for you. Come back within the hour."] =
			"Nada de novo chegou aos meus ouvidos para você. Volte dentro de uma hora.",
		["A rumour costs %s gold, and your purse and bank cannot spare it."] =
			"Um boato custa %s de ouro, e sua bolsa e seu banco não têm isso sobrando.",
		["%s gold, thank you. Lean closer."] =
			"%s de ouro, obrigado. Chegue mais perto.",
		["Scouts swear the %s is massing near %s. Trouble between %s and %s, server time, if they are right."] =
			"Batedores juram que %s está se juntando perto de %s. Encrenca entre %s e %s, horário do servidor, se estiverem certos.",
		["The old priests whisper that %s stirs. The portals in the main city should open between %s and %s, server time."] =
			"Os velhos sacerdotes sussurram que %s desperta. Os portais na cidade principal devem abrir entre %s e %s, horário do servidor.",
		["A trapper swore he saw a %s near %s. If he is right, it shows itself between %s and %s, server time."] =
			"Um caçador jurou ter visto um %s perto de %s. Se ele estiver certo, aparece entre %s e %s, horário do servidor.",
		["a great beast"] =
			"uma grande fera",
		["Pell Ashmere. I see to your name, your class, your familiar, your plate frame and your web shop orders. Ask what you need."] =
			"Pell Ashmere. Cuido do seu nome, da sua classe, do seu familiar, da moldura da placa e dos pedidos da loja web. Diga o que precisa.",
		["Say {sell} and the name of the one who buys it. Both of you must be here."] =
			"Diga {vender} e o nome de quem compra. Vocês dois precisam estar aqui.",
		["Tavish Coldhand. I keep the supply stash of every adventurer. Ask me to open your {stash}."] =
			"Tavish Coldhand. Guardo o estoque de suprimentos de todo aventureiro. Peça para abrir seu {stash}.",
		["That cannot be done now."] =
			"Isso não pode ser feito agora.",
		["That house already has an owner."] =
			"Essa casa já tem dono.",
		["The deeds wait."] =
			"As escrituras esperam.",
		["The ink dries."] =
			"A tinta seca.",
		["The ledger stays open."] =
			"O registro continua aberto.",
		["The services are open. Name, class and frame changes are done in that window."] =
			"Os serviços estão abertos. Trocas de nome, classe e moldura são feitas nessa janela.",
		["The shelves wait."] =
			"As prateleiras esperam.",
		["The vault door closes."] =
			"A porta do cofre se fecha.",
		["The web shop is not on this server."] =
			"A loja web não existe neste servidor.",
		["Vessa Hollowmark. I keep the ledger of every boss: where it lives and when it returns. Ask for the {bosses}."] =
			"Vessa Hollowmark. Guardo o registro de cada chefe: onde vive e quando volta. Peça os {bosses}.",
		["Hello, |PLAYERNAME|. I change your name, your class, your familiar or your plate frame. Say {services} to see them."] =
			"Olá, |PLAYERNAME|. Eu mudo o seu nome, a sua classe, o seu familiar ou a moldura da placa. Diga {serviços} para ver tudo.",
		["Hello, |PLAYERNAME|. I keep your stash, a chest that holds a lot more than your backpack. Say {stash} to open it."] =
			"Olá, |PLAYERNAME|. Eu guardo o seu baú, que leva muito mais do que a sua mochila. Diga {baú} para abrir.",
		["Hello, |PLAYERNAME|. I am the banker. Say {open} to deposit, withdraw or send gold."] =
			"Olá, |PLAYERNAME|. Eu sou o banqueiro. Diga {abrir} para depositar, sacar ou enviar ouro.",
		-- Veyra the Apothecary (hub supplies; apothecary_config.lua, data/npc/Veyra the Apothecary.xml)
		["Hello, |PLAYERNAME|. I sell potions, runes, a rope and a shovel. Say {trade} to buy, or {upgrade} to make your Everfull flask stronger."] =
			"Olá, |PLAYERNAME|. Eu vendo poções, runas, corda e pá. Diga {troca} para comprar, ou {melhorar} para deixar o seu frasco Everfull mais forte.",
		["Drink before the dark does, |PLAYERNAME|."] = "Beba antes que a escuridão o faça, |PLAYERNAME|.",
		["The shelves keep until you return."] = "As prateleiras esperam até você voltar.",
		["Every potion is sold one at a time. The bulk packs are in the store."] =
			"Cada poção é vendida uma de cada vez. Os pacotes grandes ficam na loja.",
		["Veyra, apothecary. I sell potions of every tier one at a time, the runes hunters ask for most, and rope, shovel, torch and backpack. Ask for a {trade}, or an {upgrade} for your Everfull flask."] =
			"Veyra, boticária. Vendo poções de todos os níveis, uma de cada vez, as runas que os caçadores mais pedem, e corda, pá, tocha e mochila. Peça uma {troca}, ou para {melhorar} o seu frasco Everfull.",
		["Health, mana and spirit draughts from the small to the supreme, each for a level. In bulk the store sells packs of one hundred for less. Ask for a {trade}, or an {upgrade} for your Everfull flask."] =
			"Poções de vida, mana e espírito, da pequena à suprema, cada uma para um nível. Em grande quantidade, a loja vende pacotes de cem por menos. Peça uma {troca}, ou para {melhorar} o seu frasco Everfull.",
		["No potion leaves a flask now. Old empty ones I still buy, five gold each. An Everfull flask I can {upgrade}."] =
			"Nenhuma poção deixa frasco agora. Os velhos frascos vazios eu ainda compro, cinco de ouro cada. Um frasco Everfull eu posso {melhorar}.",
		["A %s is for level %d and up, and you are not there yet."] =
			"Uma %s é para o nível %d ou mais, e você ainda não chegou lá.",
		["Which house? Say {buy} and its name; ask for the {list} to hear the free ones."] =
			"Qual casa? Diga {comprar} e o nome dela; peça a {lista} para ouvir as livres.",
		["You already own a house. Leave it first."] =
			"Você já tem uma casa. Deixe-a primeiro.",
		["You need %d gold coins (carried or in the bank) for that house."] =
			"Você precisa de %d moedas de ouro (na bolsa ou no banco) para essa casa.",
		["Your account holds %s gold coins."] =
			"Sua conta guarda %s moedas de ouro.",
		["Your account is open. You can deposit, withdraw or transfer gold. Your balance is %s gold coins."] =
			"Sua conta está aberta. Você pode depositar, sacar ou transferir ouro. Seu saldo é %s moedas de ouro.",
		["Your gold sleeps safe, |PLAYERNAME|."] =
			"Seu ouro dorme seguro, |PLAYERNAME|.",
		["Your plate frames are in the window. Pick one, or switch it off."] =
			"Suas molduras de placa estão na janela. Escolha uma, ou desligue.",
		["Your stash is open. Drag items onto it, or take them out. Taking out works in town only, mind you."] =
			"Seu estoque está aberto. Arraste itens para ele, ou retire-os. Retirar só funciona na cidade, atenção.",
		-- the Haunted Harvest (harvest_event.lua, harvest_event_config.lua messages, Widow Hessa, the Harvest Portal)
		["Harvest Portal"] = "Portal da Colheita",
		["Open while the Haunted Harvest lasts: step in to reach the cursed village (levels 450-650). Its exit portal leads to your temple."] =
			"Aberto enquanto durar a Haunted Harvest: entre para chegar à vila amaldiçoada (níveis 450-650). O portal de saída leva ao seu templo.",
		["Haunted Harvest"] = "Haunted Harvest",
		["A cursed harvest village opens its gates: Harvest Portals in the main city."] =
			"Uma vila de colheita amaldiçoada abre seus portões: Portais da Colheita na cidade principal.",
		["The Haunted Harvest has begun! Harvest Portals stand in the main city."] =
			"A Haunted Harvest começou! Os Portais da Colheita estão na cidade principal.",
		["The Haunted Harvest is over. The village sleeps until next year."] =
			"A Haunted Harvest acabou. A vila dorme até o ano que vem.",
		["The Haunted Harvest is not open now."] = "A Haunted Harvest não está aberta agora.",
		["The Haunted Harvest is the players' event: the testers stay out of it."] = "A Haunted Harvest é o evento dos jogadores: os testadores ficam de fora.",
		["The pumpkin is not ripe yet."] = "A abóbora ainda não está madura.",
		["You harvest the pumpkin: %d hollow candy."] = "Você colhe a abóbora: %d hollow candy.",
		["You harvested enough pumpkins today; the field gives you nothing more."] =
			"Você já colheu abóboras demais hoje; o campo não lhe dá mais nada.",
		["The pumpkin wakes up!"] = "A abóbora acorda!",
		["You dig into the fresh grave..."] = "Você cava a cova recente...",
		["The coffin is empty but for some candy (%d)."] = "O caixão está vazio, exceto por alguns doces (%d).",
		["Among the bones lies a sexton's key."] = "Entre os ossos está uma sexton's key.",
		["The dead climb out!"] = "Os mortos saem da terra!",
		["Treat! The cauldron gives you %d hollow candy."] = "Gostosura! O caldeirão lhe dá %d hollow candy.",
		["Trick!"] = "Travessura!",
		["The cauldron is empty. It fills again soon."] = "O caldeirão está vazio. Logo ele se enche de novo.",
		["The cursed bell tolls... wings beat in the dark."] = "O sino amaldiçoado dobra... asas batem no escuro.",
		["The bell is still ringing in the dark."] = "O sino ainda ressoa no escuro.",
		["The crypt seal is shut. A sexton's key would break it."] =
			"O selo da cripta está fechado. Uma sexton's key o quebraria.",
		["The seal cracks open. The crypt stair lies below."] = "O selo se parte. A escada da cripta está abaixo.",
		["You set a ritual candle on the circle (%d of %d)."] = "Você põe uma ritual candle no círculo (%d de %d).",
		["The circle flares: the ritual portal is open!"] = "O círculo se acende: o portal do ritual está aberto!",
		["The circle is already burning."] = "O círculo já está queimando.",
		["The ritual portal is not open."] = "O portal do ritual não está aberto.",
		["The hollow charm crumbles: %s is yours (for the account)."] =
			"O hollow charm se desfaz: %s é seu (para a conta).",
		["Your account owns every haunted cosmetic: the charm turns into %d hollow candy."] =
			"Sua conta já tem todos os cosméticos assombrados: o charm vira %d hollow candy.",
		["%s calls his court from the graves!"] = "%s chama sua corte das covas!",
		["%s has fallen! The harvest is safe... for now."] = "%s caiu! A colheita está a salvo... por enquanto.",
		["First Hollow King of the day: %d hollow candy."] = "Primeiro Hollow King do dia: %d hollow candy.",
		["Shh, |PLAYERNAME|. The dead are listening. Bring me hollow candy and I will {trade}; ask me about the {harvest} if you dare."] =
			"Psiu, |PLAYERNAME|. Os mortos estão ouvindo. Traga hollow candy e eu faço uma {troca}; pergunte sobre a {harvest} se tiver coragem.",
		["Keep a lantern lit, |PLAYERNAME|."] = "Mantenha uma lanterna acesa, |PLAYERNAME|.",
		["The corn whispers your name..."] = "O milharal sussurra seu nome...",
		["Hollow candy buys: %s. Say {buy} and the number."] = "Hollow candy compra: %s. Diga {comprar} e o número.",
		["That costs %d hollow candy; you carry %d."] = "Isso custa %d hollow candy; você carrega %d.",
		["I have no such thing. Ask me to {trade}."] = "Não tenho isso. Peça para eu fazer uma {troca}.",
		["A fair trade: %s for %d hollow candy."] = "Uma troca justa: %s por %d hollow candy.",
		["The harvest moon woke the dead of this village. Pick the pumpkins, dig the graves, and find the sexton's key: the crypt under the chapel leads to the Hollow King."] =
			"A lua da colheita acordou os mortos desta vila. Colha as abóboras, cave as covas e encontre a sexton's key: a cripta sob a capela leva ao Hollow King.",
		["Hessa. I buried my husband in that graveyard. Twice. Bring me hollow candy and I will {trade}."] =
			"Hessa. Enterrei meu marido naquele cemitério. Duas vezes. Traga hollow candy e eu faço uma {troca}.",
		-- the Christmas event (O795: xmas_event.lua, xmas_event_config.lua messages, offers and calendar)
		["Christmas Tree"] = "Árvore de Natal",
		["Christmas"] = "Natal",
		["A daily gift at the great Christmas tree, Christmas monsters in the hunts."] =
			"Um presente por dia na grande árvore de Natal, monstros de Natal nas hunts.",
		["Merry Christmas! You hold %d christmas tokens. Take today's gift once a day, or trade tokens for a prize."] =
			"Feliz Natal! Você tem %d christmas tokens. Pegue o presente do dia uma vez por dia, ou troque tokens por um prêmio.",
		["Take today's gift"] = "Pegar o presente do dia",
		["Today's gift: taken"] = "Presente do dia: já pego",
		["The Christmas event is not open now."] = "O evento de Natal não está aberto agora.",
		["The Christmas event is the players' event: the testers stay out of it."] =
			"O evento de Natal é o evento dos jogadores: os testadores ficam de fora.",
		["Come back at level %d for a gift."] = "Volte no nível %d para ganhar um presente.",
		["You took today's gift already. A new one waits tomorrow."] = "Você já pegou o presente de hoje. Amanhã tem outro.",
		["Your account took its %d gifts today. A new one waits tomorrow."] =
			"Sua conta já pegou os %d presentes de hoje. Amanhã tem outro.",
		["Your Christmas gift: %d christmas tokens and %d gold in the bank."] =
			"Seu presente de Natal: %d christmas tokens e %d de ouro no banco.",
		["The gift holds %d %s too."] = "O presente também traz %d %s.",
		["A house decoration in the gift: %s!"] = "Uma decoração de casa no presente: %s!",
		["You need %d christmas tokens; you hold %d."] = "Você precisa de %d christmas tokens; você tem %d.",
		["Your account owns %s already."] = "Sua conta já tem %s.",
		["You trade %d christmas tokens for %s."] = "Você troca %d christmas tokens por %s.",
		["You cannot carry that now. Make room and try again."] = "Você não consegue carregar isso agora. Abra espaço e tente de novo.",
		["That did not work. Your tokens are kept."] = "Não deu certo. Seus tokens foram mantidos.",
		["The Christmas event has begun! Use the great Christmas tree near the temple of %s for a daily gift."] =
			"O evento de Natal começou! Use a grande árvore de Natal perto do templo de %s para ganhar um presente por dia.",
		["The Christmas event is over. Merry Christmas, and see you next year!"] =
			"O evento de Natal acabou. Feliz Natal, e até o ano que vem!",
		["Frost Antlers (head piece)"] = "Frost Antlers (peça de cabeça)",
		["Snowflake Lace Cape"] = "Snowflake Lace Cape",
		["christmas wreath"] = "christmas wreath",
		["christmas garland"] = "christmas garland",
		["red christmas garland"] = "red christmas garland",
		["blue christmas garland"] = "blue christmas garland",
		["santa doll"] = "santa doll",
		["3 Orbs of Awakening"] = "3 Orbs of Awakening",
		["Orb of Upheaval"] = "Orb of Upheaval",
		["2 Whetstones"] = "2 Whetstones",
		-- Badge slot, retired slots (badges_core.lua)
		["This slot is retired: nothing can be worn there."] = "Este slot foi aposentado: nada pode ser equipado nele.",
		["This item can't be worn. The Loot Buyer buys it."] = "Este item não pode ser equipado. O Loot Buyer compra ele.",
		["These slots are retired: decks, ships, belts and gloves can't be worn. Moved: %s."] =
			"Estes slots foram aposentados: decks, navios, cintos e luvas não podem ser equipados. Movidos: %s.",
		-- the Badge slot opens with a main quest step (badges_core.lua, O570)
		["The Badge slot opens with the main quest step \"%s\" (Adventure > Main Quest)."] =
			"O slot de Badge abre com a etapa \"%s\" da quest principal (Aventura > Quest Principal).",
		-- Cards and decks (cards_core.lua, cards.lua)
		["You turned on %s: %s"] =
			"Você ativou %s: %s",
		["You turned off %s."] =
			"Você desativou %s.",
		["You already have %d cards on, the most there can be. Turn one off first."] =
			"Você já tem %d cartas ativas, o máximo possível. Desative uma primeiro.",
		["Cards on (%d of %d):"] =
			"Cartas ativas (%d de %d):",
		["No card is on."] =
			"Nenhuma carta está ativa.",
		["... and %d more."] =
			"... e mais %d.",
		["Cards"] =
			"Cartas",
		["Drown"] =
			"Afogamento",
		["Minor"] =
			"menor",
		["Major"] =
			"maior",
		["Intense"] =
			"intenso",
		["Powerful"] =
			"poderoso",
		["While on, %s deals %s damage instead. With several cards of this spell on, the highest one counts."] =
			"Ativa, %s causa dano de %s no lugar. Com várias cartas desta magia ativas, vale a mais alta.",
		["While on, %s deal %s damage instead. With several cards of these spells on, the highest one counts."] =
			"Ativa, %s causam dano de %s no lugar. Com várias cartas destas magias ativas, vale a mais alta.",
		["While on, %s heals %d%% more. With several cards of this spell on, the highest one counts."] =
			"Ativa, %s cura %d%% a mais. Com várias cartas desta magia ativas, vale a mais alta.",
		["While on, %s lasts %d seconds longer and gives %d more percentage points of melee skill."] =
			"Ativa, %s dura %d segundos a mais e dá %d pontos percentuais a mais de skill corpo a corpo.",
		["While on, %s reaches a wider area (step %d of 4)."] =
			"Ativa, %s alcança uma área maior (degrau %d de 4).",
		["While on, %s lasts %d seconds longer and gives %d more percentage points of distance skill."] =
			"Ativa, %s dura %d segundos a mais e dá %d pontos percentuais a mais de skill de distância.",
		["Needs %s. While on, a hit of %d damage or more has a %d%% chance to summon a monster that fights with you and gives you %d more %s for %d seconds. Only one summon at a time."] =
			"Precisa de %s. Ativa, um golpe de %d de dano ou mais tem %d%% de chance de invocar um monstro que luta com você e dá %d a mais de %s por %d segundos. Só uma invocação por vez.",
		["You have no copy of %s in your Deck of Cards."] =
			"Você não tem nenhuma cópia de %s no seu Deck of Cards.",
		["The card %s is no longer in your Deck of Cards: turned off."] =
			"A carta %s não está mais no seu Deck of Cards: desativada.",
		["%s went into your Deck of Cards."] =
			"%s foi para o seu Deck of Cards.",
		["%d new cards went into your Deck of Cards."] =
			"%d cartas novas foram para o seu Deck of Cards.",
		["Your decks are gone. %d cards went into your Deck of Cards."] =
			"Seus decks acabaram. %d cartas foram para o seu Deck of Cards.",
		["Your decks are gone. %d cards went into your Deck of Cards, which is open for you: open it from the menu."] =
			"Seus decks acabaram. %d cartas foram para o seu Deck of Cards, que já está aberto para você: abra pelo menu.",
		["Deck of Cards: %d of %d cards, %d copies."] =
			"Deck of Cards: %d de %d cartas, %d cópias.",
		["Open the Deck of Cards from the menu (Hero, Build) to turn cards on and off. At most %d cards are on at once."] =
			"Abra o Deck of Cards pelo menu (Herói, Build) para ativar e desativar cartas. No máximo %d cartas ficam ativas ao mesmo tempo.",
		["New card"] =
			"Nova carta",
		["Your Deck of Cards is locked. It opens with the main quest step \"%s\" (Adventure > Main Quest): your cards are kept, they work once it is open."] =
			"Seu Deck of Cards está trancado. Ele abre com a etapa \"%s\" da quest principal (Aventura > Quest Principal): suas cartas ficam guardadas e funcionam quando ele abrir.",
		["Your Deck of Cards is locked, so your cards are off. It opens with the main quest step \"%s\"."] =
			"Seu Deck of Cards está trancado, então suas cartas estão desativadas. Ele abre com a etapa \"%s\" da quest principal.",
		["%s went into your Deck of Cards. It is kept, but the Deck is locked: it opens with the main quest step \"%s\"."] =
			"%s foi para o seu Deck of Cards. Ela fica guardada, mas o Deck está trancado: ele abre com a etapa \"%s\" da quest principal.",
		["Your Deck of Cards is locked. It opens with the main quest step \"%s\" (Adventure > Main Quest). Your cards are kept in the Deck meanwhile (%d of %d)."] =
			"Seu Deck of Cards está trancado. Ele abre com a etapa \"%s\" da quest principal (Aventura > Quest Principal). Suas cartas ficam guardadas no Deck enquanto isso (%d de %d).",
		["It goes into your Deck of Cards by itself. Open the Deck from the menu to turn it on."] =
			"Ela vai para o seu Deck of Cards sozinha. Abra o Deck pelo menu para ativá-la.",
		["Cards keep themselves now. The Deck of Cards is part of the Oath: it opens in the main quest, and every card you loot goes in by itself. Open it from the menu."] =
			"As cartas se guardam sozinhas agora. O Deck of Cards faz parte do Juramento: ele abre na quest principal, e toda carta que você pegar entra nele sozinha. Abra pelo menu.",
		-- Card sets (O453; cards_core.lua)
		["Card set %s is on with %s cards: %s"] =
			"Conjunto de cartas %s ativo com %s cartas: %s",
		["Card set %s: %s of %s cards. The bonus: %s"] =
			"Conjunto de cartas %s: %s de %s cartas. O bônus: %s",
		["No card set yet. %s cards of one element, one for each spell you cast, give a set bonus."] =
			"Nenhum conjunto de cartas ainda. %s cartas de um elemento, uma para cada magia que você lança, dão um bônus de conjunto.",
		["Card set %s is off."] =
			"Conjunto de cartas %s desativado.",
		["It counts for the %s card set. With %s cards of one element, one for each spell you cast, you get a bonus."] =
			"Conta para o conjunto de cartas %s. Com %s cartas de um elemento, uma para cada magia que você lança, você ganha um bônus.",
		["Your %s damage: +%s%% increased damage (a card set adds at most 4 to the one damage pool)."] =
			"Seu dano de %s: +%s%% de dano aumentado (um conjunto de cartas soma no máximo 4 ao conjunto de dano).",
		["Your %s hits slow the target by %s%% for %s seconds."] =
			"Seus golpes de %s reduzem a velocidade do alvo em %s%% por %s segundos.",
		["Your %s hits poison the target for %s%% of the hit over %s seconds."] =
			"Seus golpes de %s envenenam o alvo por %s%% do golpe em %s segundos.",
		["Your %s hits heal you for %s%% of the damage, at most %s%% of your maximum health a hit."] =
			"Seus golpes de %s curam você em %s%% do dano, no máximo %s%% da sua vida máxima por golpe.",
		["Your %s hits heal you for %s%% of your maximum health, at most once every %s seconds."] =
			"Seus golpes de %s curam você em %s%% da sua vida máxima, no máximo uma vez a cada %s segundos.",
		["magic level"] =
			"nível mágico",
		["distance skill"] =
			"skill de distância",
		["melee skill"] =
			"skill corpo a corpo",
		["a wand or a rod in your left hand"] =
			"uma varinha ou um cajado na mão esquerda",
		["a bow or a crossbow in your left hand"] =
			"um arco ou uma besta na mão esquerda",
		["a melee weapon in your left hand (the Monk line: a fist weapon or bare fists)"] =
			"uma arma corpo a corpo na mão esquerda (a linha do Monge: uma arma de punho ou as mãos nuas)",
		-- Prizes into the backpack (prizes_core.lua)
		["Your prize %s is in your Purse (the store inbox): your backpack had no room."] =
			"Seu prêmio %s está na sua Purse (a caixa da loja): sua mochila não tinha espaço.",
		["Your prize %s is on the ground under you: your backpack and your Purse had no room."] =
			"Seu prêmio %s está no chão embaixo de você: sua mochila e sua Purse não tinham espaço.",
		["The roulette could not find your prize. Your next spin is free."] =
			"A roleta não encontrou seu prêmio. Seu próximo giro é grátis.",
		["%s is currently in progress. Please wait."] = "%s está girando agora. Espere um pouco.",
		["%s requires %d %s to use."] = "%s precisa de %d %s para girar.",
		["Boss Roulette"] = "Roleta dos chefes",
		["Exercise Roulette"] = "Roleta de exercício",
		["Premium Roulette"] = "Roleta premium",
		["Crystal Roulette"] = "Roleta de cristal",
		-- The trade window (trade_guard.lua)
		["The offered item changed. Trade again."] = "O item oferecido mudou. Faça a troca de novo.",
		-- Retired spells (retired_spells_config.lua, O145)
		["Galeborne Stride was retired. Fleetfoot and Vigil of Haste give the same haste and every class has them. Take it off your hotbar and helper."] =
			"Galeborne Stride foi aposentada. Fleetfoot e Vigil of Haste dão a mesma velocidade e toda classe as tem. Tire-a da sua hotbar e do helper.",
		["Your roulette prize is %s gold, scaled to your level."] =
			"Seu prêmio da roleta é de %s de ouro, ajustado ao seu nível.",
		["The chest held a unique: %s!"] = "O baú guardava um item único: %s!",
		["Your class cannot train with that weapon: the chest became %s."] =
			"Sua classe não treina com essa arma: o baú virou %s.",
		-- Store, gifts and services (batch 2)
		["%d gifted Chaos Coins were taken back: the donation that paid for them was refunded or charged back."] =
			"%d Chaos Coins presenteados foram devolvidos: a doação que os pagou foi estornada ou contestada.",
		["This ration belongs to someone else."] =
			"Esta ração pertence a outra pessoa.",
		-- Infinity Tower runs and party chat
		["You cleared %d floor(s)."] =
			"Você limpou %d andar(es).",
		["Time is up: your tower run ends here."] =
			"O tempo acabou: sua subida na torre termina aqui.",
		["A gamemaster closed the tower run."] =
			"Um gamemaster encerrou a subida na torre.",
		["Everyone left."] =
			"Todos saíram.",
		["Your group has fallen."] =
			"Seu grupo caiu.",
		["%s is already inside the tower."] =
			"%s já está dentro da torre.",
		["%s does not have the required level."] =
			"%s não tem o nível necessário.",
		["%s is inside another instance."] =
			"%s está dentro de outra instância.",
		["%s has to wait before trying the tower again."] =
			"%s precisa esperar antes de tentar a torre de novo.",
		["Others can inspect you again."] =
			"Outros jogadores podem inspecionar você de novo.",
		["Others can no longer inspect you."] =
			"Outros jogadores não podem mais inspecionar você.",
		["%s cannot be stunned again yet."] =
			"%s ainda não pode ser atordoado de novo.",
		["You are stunned for %s s by %s."] =
			"Você está atordoado por %s s por %s.",
		["%s is stunned for %s s."] =
			"%s está atordoado por %s s.",
		["A legendary %s appears!"] =
			"Um %s lendário aparece!",
		["%s (same connection) is in a dungeon or the Infinity Tower. Log in again when they are out."] =
			"%s (mesma conexão) está em uma dungeon ou na Infinity Tower. Entre de novo quando sair.",
		["You have no pending invitation from %s."] =
			"Você não tem convite pendente de %s.",
		["%s has declined your party invitation."] =
			"%s recusou o seu convite para o grupo.",
		["You were removed from the party by %s."] =
			"Você foi removido do grupo por %s.",
		["That player is not in your party."] =
			"Esse jogador não está no seu grupo.",
		["%s was removed from the party."] =
			"%s foi removido do grupo.",
		["Discovered on your map: %s"] =
			"Descoberto no seu mapa: %s",
		["Thank you. Your bug report #%d was sent to the staff%s."] =
			"Obrigado. Seu relatório de bug #%d foi enviado à equipe%s.",
		[" (shortened to %d characters)"] =
			" (reduzido a %d caracteres)",
		["Your report about %s was sent to the staff."] =
			"Sua denúncia sobre %s foi enviada à equipe.",
		["You cannot transfer gold to that character."] =
			"Você não pode transferir ouro para esse personagem.",
		["That character is still joining the season. Nothing was sent: try again after its next login."] =
			"Esse personagem ainda está entrando na temporada. Nada foi enviado: tente de novo depois do próximo login dele.",
		["That character could not be checked right now. Nothing was sent: try again in a moment."] =
			"Não foi possível verificar esse personagem agora. Nada foi enviado: tente de novo em instantes.",
		["Season characters can only transfer gold to characters of the same season."] =
			"Personagens de temporada só podem transferir ouro para personagens da mesma temporada.",
		["Self-Found characters cannot send or receive gold."] =
			"Personagens Self-Found não podem enviar nem receber ouro.",
		["Season rewards of your account: %s."] =
			"Recompensas de temporada da sua conta: %s.",
		["%s took the Chaos Obelisk!"] =
			"%s tomou o Chaos Obelisk!",
		["The Cinderheart needs one relic of each Ascended Omen. Missing: %s."] =
			"O Cinderheart precisa de uma relíquia de cada Ascended Omen. Faltam: %s.",
		["Rarity autoloot: %s."] =
			"Autoloot de raridade: %s.",
		["The guild portal takes you to %s."] =
			"O portal da guild leva você a %s.",
		["Spoils of the guild boss: %s."] =
			"Espólios do guild chefe: %s.",
		["Your backpack was full: the rest is in your inbox."] =
			"Sua mochila estava cheia: o resto está na sua caixa de entrada.",
		["%s: monsters of level %d-%d. The portal beside you leads back."] =
			"%s: monstros de nível %d-%d. O portal ao seu lado leva de volta.",
		["New outfits: %s."] =
			"Novos outfits: %s.",
		["Your Chaos Pact runs for %d more day."] =
			"Seu Chaos Pact dura mais %d dia.",
		["Your Chaos Pact runs for %d more days."] =
			"Seu Chaos Pact dura mais %d dias.",
		["Today's %d Pact Marks wait in Hero > Chaos Pact."] =
			"Os %d Pact Marks de hoje esperam em Herói > Chaos Pact.",
		["Your Chaos Pact has ended. Nothing is lost: stash slots beyond your own expansions are withdraw-only, extra market offers run until they end, extra saved builds can be loaded or deleted."] =
			"Seu Chaos Pact acabou. Nada se perde: os slots de stash além das suas expansões só permitem retirar, as ofertas extras do mercado correm até terminar e as builds extras salvas podem ser carregadas ou apagadas.",
		["Event active - %s"] =
			"Evento ativo - %s",
		["Active events:\n%s"] =
			"Eventos ativos:\n%s",
		-- Weekend Ritual (weekend.lua, weekend_config.lua; O321)
		["Weekend Ritual"] = "Ritual do Fim de Semana",
		["Ritual of Growth"] = "Ritual do Crescimento",
		["Monsters give 25% more experience."] = "Os monstros dão 25% mais experiência.",
		["Ritual of Plenty"] = "Ritual da Fartura",
		["Monsters drop 25% more Chaos loot."] = "Os monstros largam 25% mais loot Chaos.",
		["Ritual of Training"] = "Ritual do Treino",
		["Skill and magic level training gives 25% more tries."] =
			"O treino de skill e de nível mágico dá 25% mais tries.",
		["Ritual of Rifts"] = "Ritual das Rifts",
		["Rift chests are 25% richer."] = "Os baús das rifts ficam 25% mais ricos.",
		["a world boss"] = "um chefe de mundo",
		["an invasion"] = "uma invasão",
		["Weekend Ritual - %s: %s Until %s at %s."] =
			"Ritual do Fim de Semana - %s: %s Até %s às %s.",
		["Weekend Ritual starts %s at %s (in %s): %s"] =
			"O Ritual do Fim de Semana começa %s às %s (em %s): %s",
		["WEEKEND RITUAL: the weekend begins! %s: %s It lasts until %s at %s."] =
			"RITUAL DO FIM DE SEMANA: o fim de semana começou! %s: %s Dura até %s às %s.",
		["WEEKEND RITUAL: it ends in %d minutes (%s at %s). Make the most of it!"] =
			"RITUAL DO FIM DE SEMANA: termina em %d minutos (%s às %s). Aproveite!",
		["WEEKEND RITUAL: the weekend highlight, %s, begins in %d minutes."] =
			"RITUAL DO FIM DE SEMANA: o destaque do fim de semana, %s, começa em %d minutos.",
		["Item sets: %s"] =
			"Conjuntos de itens: %s",
		["You do not belong to the group in there: you were sent to your temple."] =
			"Você não pertence ao grupo lá dentro: foi enviado ao seu templo.",
		-- Achievement names, Seasonal Journey texts and the journey window (O148 pt-BR)
		["Blooded"] = "Batizado em Sangue",
		["Ascendant's Threshold"] = "Limiar do Ascendente",
		["Hardened"] = "Calejado",
		["Veteran of the Wastes"] = "Veterano dos Ermos",
		["Shatterborn"] = "Nascido do Estilhaço",
		["Into the Abyss"] = "Rumo ao Abismo",
		["The Thousandth Step"] = "O Milésimo Passo",
		["Tempered in the Dark"] = "Temperado no Escuro",
		["Nine Hundred Embers"] = "Novecentas Brasas",
		["Will Unbending"] = "Vontade Inflexível",
		["Forged in the Grave"] = "Forjado na Cova",
		["The Thirteenth Bell"] = "O Décimo Terceiro Sino",
		["Sworn to the Cinders"] = "Jurado às Cinzas",
		["The Long Dusk"] = "O Longo Crepúsculo",
		["Crown of Hollows"] = "Coroa dos Vazios",
		["Still Smoldering"] = "Ainda em Brasa",
		["Bound to the Pyre"] = "Preso à Pira",
		["Past the Last Light"] = "Além da Última Luz",
		["Two Thousand Fires"] = "Dois Mil Fogos",
		["Where Stars Die"] = "Onde as Estrelas Morrem",
		["The Summit of Ruin"] = "O Cume da Ruína",
		["Ascended"] = "Ascendido",
		["Trial by Fire"] = "Prova de Fogo",
		["No Mercy Asked"] = "Sem Pedir Clemência",
		["Merciless"] = "Impiedoso",
		["Three Choices"] = "Três Escolhas",
		["Pilgrim of Trials"] = "Peregrino das Provas",
		["Changed Mind"] = "Mudança de Ideia",
		["Beyond the Wall"] = "Além do Muro",
		["Paragon of Ash"] = "Paragão das Cinzas",
		["Paragon of Ruin"] = "Paragão da Ruína",
		["Absolute"] = "Absoluto",
		["Touched by Chaos"] = "Tocado pelo Caos",
		["Spellbreaker"] = "Quebra-Feitiços",
		["Rare Prey"] = "Presa Rara",
		["Rare Breaker"] = "Quebra-Raros",
		["Legend Slayer"] = "Matador de Lendas",
		["Mythbreaker"] = "Quebra-Mitos",
		["Legend's Bane"] = "Ruína das Lendas",
		["Chaos Culler"] = "Ceifador do Caos",
		["Harbinger of Silence"] = "Arauto do Silêncio",
		["It Was a Trap"] = "Era uma Armadilha",
		["Ambush Predator"] = "Predador de Emboscada",
		["Nothing Surprises Me"] = "Nada Me Surpreende",
		["Grab the Sack"] = "Pegue o Saco",
		["Greed Is Good"] = "A Ganância É Boa",
		["Hoardbreaker"] = "Saqueador de Tesouros",
		["Ha Ha!"] = "Há Há!",
		["Field Notes"] = "Notas de Campo",
		["Know Thy Enemy"] = "Conheça Seu Inimigo",
		["Monster Scholar"] = "Erudito dos Monstros",
		["Exterminator"] = "Exterminador",
		["Warlord Unmade"] = "Senhor da Guerra Desfeito",
		["The Rime Melts"] = "O Gelo Derrete",
		["Cleansing Fire"] = "Fogo Purificador",
		["Light in the Void"] = "Luz no Vazio",
		["Bloodletter"] = "Sangrador",
		["Colossus Hunter"] = "Caçador de Colossos",
		["Lion's Share"] = "A Parte do Leão",
		["Unrivalled"] = "Sem Rival",
		["Raid Regular"] = "Frequentador de Raids",
		["Eternal Raider"] = "Invasor Eterno",
		["Immovable"] = "Inabalável",
		["Pillar of the Raid"] = "Pilar da Raid",
		["Through the Breach"] = "Pela Brecha",
		["Deeper Wounds"] = "Feridas Mais Fundas",
		["Edge of Ruin"] = "Beira da Ruína",
		["Rift Sealer"] = "Selador de Rifts",
		["Keybearer"] = "Portador da Chave",
		["Lord of Thresholds"] = "Senhor dos Limiares",
		["Flawless Seal"] = "Selo Impecável",
		["Untouchable"] = "Intocável",
		["Triple Threat"] = "Ameaça Tripla",
		["Mirror, Mirror"] = "Espelho, Espelho",
		["Withered, Not Broken"] = "Murcho, Não Quebrado",
		["Brute Force"] = "Força Bruta",
		["Swarm Breaker"] = "Quebra-Enxames",
		["Omen Breaker"] = "Quebra-Omens",
		["Red Night Ends"] = "A Noite Rubra Acaba",
		["Uncrowned"] = "Sem Coroa",
		["Eye of the Storm"] = "Olho da Tempestade",
		["Herald of Omens"] = "Arauto dos Omens",
		["Beyond the Omen"] = "Além do Omen",
		["The Moon Sets Red"] = "A Lua Se Põe Rubra",
		["Nothing Left to Crown"] = "Nada Resta para Coroar",
		["The Sky Falls Silent"] = "O Céu Cai em Silêncio",
		["Three Relics"] = "Três Relíquias",
		["Cinderbreaker"] = "Quebra-Brasas",
		["Alone Against the Ember"] = "Sozinho Contra a Brasa",
		["Not One Spark Lost"] = "Nenhuma Faísca Perdida",
		["Keeper of the Ashes"] = "Guardião das Cinzas",
		["Into the Sepulchre"] = "Rumo ao Sepulcro",
		["The First Gate Falls"] = "O Primeiro Portão Cai",
		["Lullaby's End"] = "Fim da Canção de Ninar",
		["Bone to Dust"] = "Osso em Pó",
		["No Curse Spoken"] = "Nenhuma Maldição Dita",
		["The Last Door"] = "A Última Porta",
		["Nobody Kneels"] = "Ninguém Se Ajoelha",
		["Through Every Door"] = "Por Todas as Portas",
		["Keeper of the Sepulchre"] = "Guardião do Sepulcro",
		["Lights On"] = "Luzes Acesas",
		["Out of Habit"] = "Largou o Hábito",
		["Out of the Cold"] = "Fora do Frio",
		["Released Early"] = "Solto Antes da Hora",
		["Loose Ends"] = "Pontas Soltas",
		["Last to Leave"] = "O Último a Sair",
		["Bones in the Dark"] = "Ossos no Escuro",
		["Out of the Crucible"] = "Fora do Crisol",
		["The Light Fell Twice"] = "A Luz Caiu Duas Vezes",
		["Breaker of Chains"] = "Quebrador de Correntes",
		["Into the Last Fire"] = "Rumo ao Último Fogo",
		["Contract Signed"] = "Contrato Assinado",
		["Hired Blade"] = "Lâmina de Aluguel",
		["Professional"] = "Profissional",
		["Death Warrant"] = "Mandado de Morte",
		["A Full Week"] = "Uma Semana Inteira",
		["Never Off Duty"] = "Nunca de Folga",
		["One of a Kind"] = "Único no Mundo",
		["Collector of Relics"] = "Colecionador de Relíquias",
		["Reliquary"] = "Relicário",
		["Legendary Find"] = "Achado Lendário",
		["Divine Find"] = "Achado Divino",
		["Tinkerer"] = "Fuçador",
		["Orbweaver"] = "Tecelão de Orbes",
		["Master Artificer"] = "Mestre Artífice",
		["Grafting Hands"] = "Mãos de Enxerto",
		["Bound by Oath"] = "Preso por Juramento",
		["Fortune's Favourite"] = "Favorito da Fortuna",
		["Beyond Saving"] = "Além de Salvação",
		["Honed to an Edge"] = "Afiado ao Limite",
		["Legend Reborn"] = "Lenda Renascida",
		["Perfection"] = "Perfeição",
		["Sand and Blood"] = "Areia e Sangue",
		["Sandstorm"] = "Tempestade de Areia",
		["Duelist's Edge"] = "Gume do Duelista",
		["Master Duelist"] = "Mestre Duelista",
		["Arena Legend"] = "Lenda da Arena",
		["Back to Back"] = "Costas com Costas",
		["Shield Brothers"] = "Irmãos de Escudo",
		["Tag Team"] = "Dupla de Combate",
		["Twin Blades"] = "Lâminas Gêmeas",
		["Unbreakable Pair"] = "Dupla Inquebrável",
		["Kindle the Wells"] = "Acenda os Poços",
		["Keeper of the Wells"] = "Guardião dos Poços",
		["Ashes and Honor"] = "Cinzas e Honra",
		["Blazing Season"] = "Temporada em Chamas",
		["Cinder Sovereign"] = "Soberano das Brasas",
		["Ash in Hand"] = "Cinza na Mão",
		["Ember Hoarder"] = "Acumulador de Brasas",
		["Heavy Pockets"] = "Bolsos Pesados",
		["Blood on the Ash"] = "Sangue na Cinza",
		["Scourge of the Marches"] = "Flagelo das Marcas",
		["Shrinebearer"] = "Portador do Santuário",
		["Under the Banner"] = "Sob o Estandarte",
		["Siege Champion"] = "Campeão do Cerco",
		["Warlord of the Obelisk"] = "Senhor da Guerra do Obelisco",
		["First Steps"] = "Primeiros Passos",
		["Sworn"] = "Juramentado",
		["Strength in Numbers"] = "A União Faz a Força",
		["Warband"] = "Bando de Guerra",
		["Chronicler"] = "Cronista",
		["Living Legend"] = "Lenda Viva",
		["Keeper of the Pyres"] = "Guardião das Piras",
		["Hammer of the Compact"] = "Martelo do Pacto",
		["Chorister of the Rift"] = "Corista da Rift",
		["Bound by Thorn"] = "Preso por Espinhos",
		["Oath of Four Banners"] = "Juramento dos Quatro Estandartes",
		["Deep Delver"] = "Explorador das Profundezas",
		["Heart of the Mountain"] = "Coração da Montanha",
		["Bitter Harvest"] = "Colheita Amarga",
		["Keeper of the Wort"] = "Guardião da Erva",
		["Hidecutter"] = "Cortador de Couro",
		["The Skinner"] = "O Esfolador",
		["Patient Line"] = "Linha Paciente",
		["Lord of the Dark Waters"] = "Senhor das Águas Escuras",
		["Jack of the Wilds"] = "Aprendiz dos Ermos",
		["Master of the Wilds"] = "Mestre dos Ermos",
		["The Torn Ledger"] = "O Registro Rasgado",
		["Half the Ledger"] = "Metade do Registro",
		["Keeper of the Founding"] = "Guardião da Fundação",
		["Ember-Sworn"] = "Jurado da Brasa",
		["Guiding Hand"] = "Mão Guia",
		["Lamplighter"] = "Acendedor de Lampiões",
		["Keeper of the Flame"] = "Guardião da Chama",
		["Fledged"] = "Emplumado",
		["One Life"] = "Uma Só Vida",
		["Walking the Knife's Edge"] = "No Fio da Navalha",
		["Death Waits Elsewhere"] = "A Morte Espera em Outro Lugar",
		["Survivor of the Season"] = "Sobrevivente da Temporada",
		["By My Own Hand"] = "Por Minhas Próprias Mãos",
		["Needed No One"] = "Não Precisei de Ninguém",
		["Cabinet of Curiosities"] = "Gabinete de Curiosidades",
		["Hall of Trophies"] = "Salão de Troféus",
		["Keeper of the Vault"] = "Guardião do Cofre",
		["Overqualified"] = "Qualificado Demais",
		["Death Is a Teacher"] = "A Morte É uma Mestra",
		["Witching Hour"] = "Hora das Bruxas",
		["Out of the Frying Pan"] = "Da Frigideira ao Fogo",
		["The Ashen Pilgrimage"] = "A Peregrinação das Cinzas",
		["First Embers"] = "Primeiras Brasas",
		["Learn the ways of the season: rifts, bounties, the hunt."] = "Aprenda os caminhos da temporada: Rifts, recompensas, a caçada.",
		["Reach level 100"] = "Chegue ao nível 100",
		["Seal a tier 1 rift"] = "Sele uma Rift de tier 1",
		["Defeat a world boss"] = "Derrote um chefe de mundo",
		["Complete 5 bounty contracts"] = "Complete 5 contratos de recompensa",
		["Finish a bestiary kill task"] = "Termine uma tarefa de caça do Bestiário",
		["Slay 50 magic, rare or legendary monsters"] = "Mate 50 monstros mágicos, raros ou lendários",
		["Use 5 crafting orbs"] = "Use 5 orbes de criação",
		["Magma Monocle appearance"] = "Aparência Magma Monocle",
		["Ash and Iron"] = "Cinza e Ferro",
		["Dungeons, factions and the hunt in numbers."] = "Dungeons, facções e a caçada em números.",
		["Reach level 200"] = "Chegue ao nível 200",
		["Seal a tier 4 rift"] = "Sele uma Rift de tier 4",
		["Clear a dungeon"] = "Conclua uma dungeon",
		["Become Trusted by a faction"] = "Torne-se Confiável para uma facção",
		["Fight in an invasion"] = "Lute em uma invasão",
		["Slay 500 monsters in a party"] = "Mate 500 monstros em grupo",
		["Earn 10 Rift Atlas points"] = "Ganhe 10 pontos do Atlas de Rifts",
		["Hardcore: seal a rift without a death"] = "Hardcore: sele uma Rift sem morrer",
		["Magma Coat appearance"] = "Aparência Magma Coat",
		["The Burning Road"] = "A Estrada em Chamas",
		["The Ember Descent, the Infinity Tower and the world's bosses."] = "A Descida das Brasas, a Torre Infinita e os chefes do mundo.",
		["Reach level 300"] = "Chegue ao nível 300",
		["Seal a tier 6 rift"] = "Sele uma Rift de tier 6",
		["Reach room 6 of the Ember Descent"] = "Chegue à sala 6 da Descida das Brasas",
		["Defeat 3 world bosses"] = "Derrote 3 chefes de mundo",
		["Clear 10 floors of the Infinity Tower in one run"] = "Conclua 10 andares da Torre Infinita em uma só tentativa",
		["Defend a city from an invasion"] = "Defenda uma cidade de uma invasão",
		["Find a unique item"] = "Encontre um item único",
		["Add 500 points to the community goal"] = "Adicione 500 pontos à meta da comunidade",
		["Self-Found: use 50 crafting orbs"] = "Self-Found: use 50 orbes de criação",
		["Magma Legs appearance"] = "Aparência Magma Legs",
		["Omens in the Ash"] = "Omens na Cinza",
		["The Omen guardians wake. Bind your craft to the market of orbs."] = "Os guardiões dos Omens despertam. Una seu ofício ao mercado de orbes.",
		["Reach level 400"] = "Chegue ao nível 400",
		["Slay an Omen guardian"] = "Mate um guardião do Omen",
		["Seal a tier 8 rift"] = "Sele uma Rift de tier 8",
		["Complete 25 bounty contracts"] = "Complete 25 contratos de recompensa",
		["Become Honored by a faction"] = "Torne-se Honrado por uma facção",
		["Clear the Ember Descent"] = "Conclua a Descida das Brasas",
		["Place an order on the Orb Exchange"] = "Faça uma ordem na Bolsa de Orbes",
		["Self-Found: use 150 crafting orbs"] = "Self-Found: use 150 orbes de criação",
		["Earn 30 Rift Atlas points"] = "Ganhe 30 pontos do Atlas de Rifts",
		["Magma Boots appearance"] = "Aparência Magma Boots",
		["The Ashen Sepulchre"] = "O Sepulcro das Cinzas",
		["Gather a raid. Hunt every Omen."] = "Reúna uma raid. Cace todos os Omens.",
		["Reach level 500"] = "Chegue ao nível 500",
		["Defeat a boss of the Ashen Sepulchre"] = "Derrote um chefe do Sepulcro das Cinzas",
		["Slay 3 Omen guardians"] = "Mate 3 guardiões do Omen",
		["Seal a tier 10 rift"] = "Sele uma Rift de tier 10",
		["Complete 10 bestiary entries"] = "Complete 10 entradas do bestiário",
		["Use an Orb of Grafting"] = "Use um Orb of Grafting",
		["Clear 25 floors of the Infinity Tower in one run"] = "Conclua 25 andares da Torre Infinita em uma só tentativa",
		["Hardcore: reach level 550"] = "Hardcore: chegue ao nível 550",
		["Fiery Spike Sword appearance"] = "Aparência Fiery Spike Sword",
		["Ascended Omens"] = "Ascended Omens",
		["The Omens ascend. Clear the Sepulchre to its last door."] = "Os Omens ascendem. Percorra o Sepulcro até a última porta.",
		["Reach level 650"] = "Chegue ao nível 650",
		["Slay an Ascended Omen"] = "Mate um Ascended Omen",
		["Clear the Ashen Sepulchre"] = "Conclua o Sepulcro das Cinzas",
		["Earn 50 Rift Atlas points"] = "Ganhe 50 pontos do Atlas de Rifts",
		["Defeat 10 world bosses"] = "Derrote 10 chefes de mundo",
		["Reach room 10 of the Ember Descent"] = "Chegue à sala 10 da Descida das Brasas",
		["Self-Found: own an item with 5 modifiers"] = "Self-Found: tenha um item com 5 modificadores",
		["Fiery Rainbow Shield appearance"] = "Aparência Fiery Rainbow Shield",
		["The Cinderheart"] = "O Coração de Cinzas",
		["Face the heart of the fire."] = "Encare o coração do fogo.",
		["Reach level 750"] = "Chegue ao nível 750",
		["Slay 3 Ascended Omens"] = "Mate 3 Ascended Omens",
		["Slay the Cinderheart"] = "Mate o Cinderheart",
		["Clear the Ashen Sepulchre 3 times"] = "Conclua o Sepulcro das Cinzas 3 vezes",
		["Seal a tier 12 rift"] = "Sele uma Rift de tier 12",
		["Become Revered by a faction"] = "Torne-se Reverenciado por uma facção",
		["Clear 40 floors of the Infinity Tower in one run"] = "Conclua 40 andares da Torre Infinita em uma só tentativa",
		["Hardcore: seal 5 rifts without a death"] = "Hardcore: sele 5 Rifts sem morrer",
		["Retro Knight outfit"] = "Outfit Retro Knight",
		["Ash Eternal"] = "Cinza Eterna",
		["The end of the pilgrimage. Few walk this far."] = "O fim da peregrinação. Poucos chegam até aqui.",
		["Reach level 900"] = "Chegue ao nível 900",
		["Clear the Ashen Sepulchre without a death"] = "Conclua o Sepulcro das Cinzas sem morrer",
		["Earn 75 Rift Atlas points"] = "Ganhe 75 pontos do Atlas de Rifts",
		["Seal a tier 15 rift"] = "Sele uma Rift de tier 15",
		["Become Exalted by a faction"] = "Torne-se Exaltado por uma facção",
		["Complete 100 bounty contracts"] = "Complete 100 contratos de recompensa",
		["Defeat 25 world bosses"] = "Derrote 25 chefes de mundo",
		["Hardcore: reach level 1000"] = "Hardcore: chegue ao nível 1000",
		["Self-Found: own an item with a legendary power"] = "Self-Found: tenha um item com um poder lendário",
		["Fire Panther mount"] = "Montaria Fire Panther",
		["Unknown chapter."] = "Capítulo desconhecido.",
		["Finish %s first."] = "Termine %s primeiro.",
		["Reach level %d."] = "Chegue ao nível %d.",
		["%d pass XP"] = "%d de XP do passe",
		[" (inbox)"] = " (caixa de entrada)",
		["Hardcore Self-Found"] = "Hardcore Self-Found",
		["Hardcore"] = "Hardcore",
		["Self-Found"] = "Self-Found",
		["Preview: only %s characters walk this journey. Join with a fresh character."] = "Prévia: só personagens de %s percorrem esta jornada. Entre com um personagem novo.",
		["Preview."] = "Prévia.",
		["Objective done: %s"] = "Objetivo cumprido: %s",
		["Chapter complete: %s"] = "Capítulo completo: %s",
		-- Conquest Tokens source and group labels (conquest_config.lua)
		["Ascended Omen"] = "Ascended Omen",
		["Ascended unique"] = "Único Ascendido",
		["Boss unique"] = "Único de chefe",
		["Boss uniques"] = "Únicos de chefe",
		["Descent boss"] = "chefe da Descida",
		["Monster unique"] = "Único de monstro",
		["Monster uniques"] = "Únicos de monstro",
		["Omen guardian"] = "guardião do Omen",
		["Raid unique"] = "Único de raid",
		["Raid uniques"] = "Únicos de raid",
		["Sepulchre boss"] = "chefe do Sepulcro",
		["Pinnacle boss"] = "chefe do Ápice",
		["Sepulchre spoils"] = "espólios do Sepulcro",
		["trial repeat"] = "trial repetido",
		["Set piece"] = "Peça de set",
		["Normal"] = "Normal",
		["Set pieces"] = "Peças de set",
		["boss"] = "chefe",
		["dungeon boss"] = "chefe de dungeon",
		["dungeon clear"] = "dungeon concluída",
		["goal"] = "meta",
		["guild boss"] = "chefe de guilda",
		["invasion"] = "invasão",
		["invasion boss"] = "chefe de invasão",
		["island boss"] = "chefe de ilha",
		["lair boss"] = "chefe de covil",
		["pocket boss"] = "chefe de bolso",
		["raid boss"] = "chefe de raid",
		["salvage"] = "desmanche",
		["sealed rift"] = "Rift selada",
		["tower boss"] = "chefe da torre",
		["trial boss"] = "chefe de prova",
		["world boss"] = "chefe de mundo",

		-- Staff command replies and a few small player lines (O147)
		["You are opening a town portal."] = "Você está abrindo um portal da cidade.",
		["Achievements and counters of this character cleared (relog for the retroactive check)."] = "Conquistas e contadores deste personagem apagados (entre de novo para a checagem retroativa).",
		["Usage: /achievements grant <id> | stat <key> <value> | add <key> <n> | reset"] = "Uso: /achievements grant <id> | stat <key> <value> | add <key> <n> | reset",
		["Pair 30 gallery: cleared after 30 minutes."] = "Galeria do par 30: limpa após 30 minutos.",
		["Test kit (%s): %d items equipped, %d in the backpack, skills raised. Relog to apply item bonuses."] = "Kit de teste (%s): %d itens equipados, %d na mochila, skills aumentadas. Entre de novo para aplicar os bônus dos itens.",
		["%s is %s; %s belongs to another line (use the store's Vocation Change)."] = "%s é %s; %s pertence a outra linha (use a Vocation Change da loja).",
		["%s is now %s."] = "%s agora é %s.",
		["Atlas: %d cell(s), +%d point(s)."] = "Atlas: %d célula(s), +%d ponto(s).",
		["Atlas cleared."] = "Atlas apagado.",
		["Atlas: %d / %d points earned, %d spent, %d nodes."] = "Atlas: %d / %d pontos ganhos, %d gastos, %d nós.",
		["No such purchase of that account (or already refunded)."] = "Essa conta não tem essa compra (ou ela já foi reembolsada).",
		["Charm given."] = "Charm entregue.",
		["%s: %d Conquest Tokens; misses %s."] = "%s: %d Conquest Tokens; falhas %s.",
		["Usage: /cosmetic <character>, <key | all | sync>[, revoke]"] = "Uso: /cosmetic <character>, <key | all | sync>[, revoke]",
		["Creator codes: %d matched, %d paid."] = "Creator codes: %d casados, %d pagos.",
		["Usage: /exclusive <character>, <key | all>[, revoke]  or  /exclusive <character>, roll, <kill key>"] = "Uso: /exclusive <character>, <key | all>[, revoke]  ou  /exclusive <character>, roll, <kill key>",
		["%s: %d embers."] = "%s: %d brasas.",
		["Usage: /towerrun <floors>,<seconds>"] = "Uso: /towerrun <floors>,<seconds>",
		["Usage: /instances close <type> <id>   (ids from /instances)"] = "Uso: /instances close <type> <id>   (ids de /instances)",
		["%s line: %s"] = "Fila de %s: %s",
		["Nobody is waiting."] = "Ninguém está esperando.",
		["%d instance(s) running%s. /instances close <type> <id> ends one (everyone out, no reward, the system's failure rule); /instances line shows who waits."] = "%d instância(s) em andamento%s. /instances close <type> <id> encerra uma (todos saem, sem recompensa, pela regra de falha do sistema); /instances line mostra quem espera.",
		["Leaderboard reset: week %s scored, %d title(s)."] = "Leaderboard zerado: semana %s pontuada, %d título(s).",
		["Leaderboard clock shifted %s day(s): week %d%s."] = "Relógio do leaderboard deslocado em %s dia(s): semana %d%s.",
		["Usage: /mentor <player>[, unlink]"] = "Uso: /mentor <player>[, unlink]",
		["Usage: /newplayerkit <player>[, welcome | milestone <n> | reset | tutorial]"] = "Uso: /newplayerkit <player>[, welcome | milestone <n> | reset | tutorial]",
		["Usage: /gmnotify <message>"] = "Uso: /gmnotify <message>",
		["Orb Exchange sweep: %d orders expired, %d orders of ended seasons merged."] = "Varredura da Orb Exchange: %d ordens expiradas, %d ordens de temporadas encerradas unidas.",
		["%s: %s in %d orders"] = "%s: %s em %d ordens",
		["Usage: /pact <player>, info | days <n> | end | extra <key> <amount> | claimreset"] = "Uso: /pact <player>, info | days <n> | end | extra <key> <amount> | claimreset",
		["Patch notes reloaded: %d file(s), newest %s; changelog %d entries."] = "Patch notes recarregadas: %d arquivo(s), a mais nova %s; changelog com %d entradas.",
		["Patch notes: this account has seen nothing now."] = "Patch notes: esta conta agora não viu nada.",
		["%s: +%d bonus charge(s) of %s. %s"] = "%s: +%d carga(s) bônus de %s. %s",
		["Records: week %s awarded, %d placings."] = "Records: semana %s premiada, %d colocações.",
		["Records clock shifted %s day(s); runs do not count while shifted."] = "Relógio dos records deslocado em %s dia(s); as runs não contam enquanto estiver deslocado.",
		["Usage: /referral <player>[, unlink]"] = "Uso: /referral <player>[, unlink]",
		["%s: score reset%s."] = "%s: pontuação zerada%s.",
		["No upcoming season in season_config.lua (add one, or give its id)."] = "Nenhuma temporada futura em season_config.lua (adicione uma ou informe o id dela).",
		["Usage: /coins <player>, <amount>"] = "Uso: /coins <player>, <amount>",
		["%s now has %d Chaos Coins."] = "%s agora tem %d Chaos Coins.",
		["Usage: /storecosmetics <character> (the character must be online)"] = "Uso: /storecosmetics <personagem> (o personagem precisa estar online)",
		["%s: %d store cosmetics given, %d owned already, %d failed."] = "%s: %d cosméticos da loja entregues, %d já tinha, %d falharam.",
		["You received every cosmetic of the store."] = "Você recebeu todos os cosméticos da loja.",
		["Usage: /transmog <character>, <set key | all | look id>[, revoke]"] = "Uso: /transmog <character>, <set key | all | look id>[, revoke]",
		["Wait a moment: /treestats reads every saved tree."] = "Espere um momento: /treestats lê todas as árvores salvas.",
		["Kinds: bloodmoon, hollow, storm, cinder."] = "Tipos: bloodmoon, hollow, storm, cinder.",
		["%s %s (%s): %d of %d."] = "%s %s (%s): %d de %d.",
		["%s wards you with chi (%d)."] = "%s protege você com chi (%d).",
		["You need a shield for Aegis of Faith."] = "Você precisa de um escudo para Aegis of Faith.",
		["Hunter's Instinct: nothing stirs nearby."] = "Hunter's Instinct: nada se mexe por perto.",
		["Hunter's Instinct: %d creature%s nearby. Nearest: %s, %d sqm %s."] = "Hunter's Instinct: %d criatura%s por perto. Mais próxima: %s, %d sqm %s.",

		-- Staff command replies built from a name or a number (O147)
		["You received %s."] = "Você recebeu %s.",
		["... %s more (use the panel for the full list)"] = "... mais %s (use o painel para ver a lista completa)",
		["You have been muted for %s minute(s)."] = "Você foi silenciado por %s minuto(s).",
		["Player %s is not online."] = "O jogador %s não está online.",
		["Test kit (%s) given to %s."] = "Kit de teste (%s) entregue a %s.",
		["Arena modes: %s."] = "Modos da arena: %s.",
		["Not changed: %s"] = "Não alterado: %s",
		["Battleground: smallest team now %s (TEST ONLY, memory)."] = "Battleground: menor time agora %s (SÓ PARA TESTE, na memória).",
		["Unknown charm %s"] = "Charm desconhecido: %s",
		["Usage: /classunlock <character>, <%s>[, revoke]"] = "Uso: /classunlock <character>, <%s>[, revoke]",
		["No character named %s."] = "Não existe personagem chamado %s.",
		["%s is not online."] = "%s não está online.",
		["Unknown faction %s."] = "Facção desconhecida: %s.",
		["Gamble odds: %s"] = "Chances do gamble: %s",
		["%s: this week's guild boss row reset."] = "%s: a linha do guild chefe desta semana foi zerada.",
		["%s: today's pocket charges are back."] = "%s: as cargas de pocket de hoje voltaram.",
		["%s gathering nodes on the map."] = "%s nós de coleta no mapa.",
		["Unknown profession %s."] = "Profissão desconhecida: %s.",
		["Referral link of account %s removed."] = "Vínculo de indicação da conta %s removido.",
		["No character %s."] = "Não existe personagem %s.",
		["%s omen fragments."] = "%s fragmentos de omen.",
		["%s is already running."] = "%s já está em andamento.",
		["%s's end date has passed: change it in season_config.lua."] = "A data final de %s já passou: mude em season_config.lua.",
		["No season is running. Migration check: %s character(s) migrated."] = "Nenhuma temporada em andamento. Checagem de migração: %s personagem(ns) migrado(s).",
		["Unknown journey stat %s."] = "Stat de jornada desconhecido: %s.",
		["Journey reset (rewards already given stay): %s"] = "Jornada zerada (as recompensas já entregues ficam): %s",
		["Portal style: %s."] = "Estilo do portal: %s.",
		["No monster type %s."] = "Não existe monstro %s.",
		["Arena not built: %s"] = "Arena não construída: %s",
		["%s\nUsage: /worldboss start [name|number|random], /worldboss stop, /worldboss arena"] = "%s\nUso: /worldboss start [name|number|random], /worldboss stop, /worldboss arena",

		-- Messages with a choice inside, and roulette broadcasts (O147)
		["Hardcore: your connection stalled, you were pulled to the temple."] = "Hardcore: sua conexão travou e você foi puxado para o templo.",
		["Hardcore: your connection was lost, you were pulled to the temple."] = "Hardcore: sua conexão caiu e você foi puxado para o templo.",
		["Your bug report could not be stored. Please report the bug on our Discord."] = "Não foi possível guardar seu relato de bug. Por favor, relate o bug no nosso Discord.",
		["Passive node refunded for %s gold coins. The point is free to spend again."] = "Nó passivo devolvido por %s moedas de ouro. O ponto está livre para gastar de novo.",
		["Passive node refunded for free. The point is free to spend again."] = "Nó passivo devolvido de graça. O ponto está livre para gastar de novo.",
		["%s ends: your vigils would reserve more than all of your %s"] = "%s termina: suas vigílias reservariam mais do que toda a sua %s",
		["health."] = "vida.",
		["mana."] = "mana.",
		["The player %s has won the unique %s from the %s roulette!"] = "O jogador %s ganhou o unique %s da roleta de %s!",
		["The player %s has won %s from the %s roulette!"] = "O jogador %s ganhou %s da roleta de %s!",
		["Mentor link removed."] = "Vínculo de mentor removido.",
		["No active mentor link."] = "Nenhum vínculo de mentor ativo.",
		["%d ended season(s) paid out."] = "%d temporada(s) encerrada(s) paga(s).",
		["No ended season to pay out."] = "Nenhuma temporada encerrada para pagar.",
		["Rolled %s."] = "Sorteado: %s.",
		["No drop (missed, owned or no group)."] = "Sem drop (falhou, já tem ou sem grupo).",
		["Removed %d exclusive(s) for the account of %s."] = "Removido(s) %d exclusivo(s) da conta de %s.",
		["Granted %d exclusive(s) for the account of %s."] = "Concedido(s) %d exclusivo(s) à conta de %s.",
		["Nothing changed."] = "Nada mudou.",
		["Removed %d cosmetic(s) for the account of %s."] = "Removido(s) %d cosmético(s) da conta de %s.",
		["Granted %d cosmetic(s) for the account of %s."] = "Concedido(s) %d cosmético(s) à conta de %s.",
		["Synced the account of %s: %s."] = "Conta de %s sincronizada: %s.",
		["The account of %s has every cosmetic it earned."] = "A conta de %s já tem todos os cosméticos que ganhou.",
		["Removed %s for the account of %s."] = "%s removido da conta de %s.",
		["Unlocked %s for the account of %s."] = "%s liberado para a conta de %s.",
		["Granted %s."] = "Concedido: %s.",
		["Already unlocked."] = "Já desbloqueado.",
		["No invasion reward: another character from your connection was online during the fight."] = "Sem recompensa da invasão: outro personagem da sua conexão estava online durante a luta.",
		["No invasion reward: your part in the defence was too small."] = "Sem recompensa da invasão: sua participação na defesa foi pequena demais.",
		["Invasion reward (rank %d, %d%% of the defence): %d gold to your bank%s%s.%s"] = "Recompensa da invasão (posição %d, %d%% da defesa): %d de ouro no seu banco%s%s.%s",
		["Liberation reward (rank %d, %d%% of the defence): %d gold to your bank%s%s.%s"] = "Recompensa da libertação (posição %d, %d%% da defesa): %d de ouro no seu banco%s%s.%s",
		["the unique %s"] = "o único %s",

		-- Party Finder: refusals of party_finder_core.lua (K.reasons, translated on display) and notices (O147)
		["The Party Finder is closed right now."] = "O Party Finder está fechado agora.",
		["Pick an activity."] = "Escolha uma atividade.",
		["That level band is not possible."] = "Essa faixa de nível não é possível.",
		["Your level is above the listing's level band."] = "Seu nível está acima da faixa de nível do anúncio.",
		["Pick one of the listed notes."] = "Escolha uma das notas da lista.",
		["That range is not possible for this activity."] = "Essa faixa não é possível para esta atividade.",
		["Pick one of the listed targets."] = "Escolha um dos alvos listados.",
		["Give your group a short title."] = "Dê um título curto ao seu grupo.",
		["Your class cannot fill that role."] = "Sua classe não pode ocupar esse papel.",
		["Ask for at least one tank, healer, support or DPS."] = "Peça pelo menos um tank, healer, suporte ou DPS.",
		["Too many of one role."] = "Papéis demais do mesmo tipo.",
		["That is more than a full party."] = "Isso é mais que um grupo cheio.",
		["You already took more of that role."] = "Você já ocupou mais vagas desse papel.",
		["Your level is below the listing's minimum."] = "Seu nível está abaixo do mínimo do anúncio.",
		["That minimum level is not possible."] = "Esse nível mínimo não é possível.",
		["Only the party leader can post a listing."] = "Só o líder do grupo pode publicar um anúncio.",
		["Wait a moment before posting again."] = "Espere um momento antes de publicar de novo.",
		["Too many listings right now. Try again later."] = "Anúncios demais agora. Tente de novo mais tarde.",
		["That listing is gone."] = "Esse anúncio não existe mais.",
		["That is your own listing."] = "Esse é o seu próprio anúncio.",
		["That group plays in another realm."] = "Esse grupo joga em outro reino.",
		["Leave your party first."] = "Saia do seu grupo primeiro.",
		["You are already in that group."] = "Você já está nesse grupo.",
		["That role is already filled."] = "Esse papel já está preenchido.",
		["The leader declined you a moment ago."] = "O líder recusou você há pouco.",
		["You have too many applications open. Withdraw one first."] = "Você tem candidaturas demais abertas. Retire uma primeiro.",
		["That listing has too many applications."] = "Esse anúncio tem candidaturas demais.",
		["That is not your listing."] = "Esse anúncio não é seu.",
		["That application is gone."] = "Essa candidatura não existe mais.",
		["Your party is full."] = "Seu grupo está cheio.",
		["You are already queued."] = "Você já está na fila.",
		["You are not queued."] = "Você não está na fila.",
		["closed by the leader"] = "fechado pelo líder",
		["full"] = "cheio",
		["expired"] = "expirado",
		["the leader logged out"] = "o líder saiu do jogo",
		["the leader left the party"] = "o líder saiu do grupo",
		["the party broke up"] = "o grupo se desfez",
		["closed by staff"] = "fechado pela staff",
		["Your Party Finder listing (%s) closed: %s."] = "Seu anúncio do Party Finder (%s) foi fechado: %s.",
		["The group of %s (%s) closed: %s."] = "O grupo de %s (%s) foi fechado: %s.",
		["%s joined another party."] = "%s entrou em outro grupo.",
		["%s cannot be invited now."] = "%s não pode ser convidado agora.",
		["You are no longer the party leader."] = "Você não é mais o líder do grupo.",
		["You cannot start a party now."] = "Você não pode iniciar um grupo agora.",
		["%s was invited to your party as %s."] = "%s foi convidado para o seu grupo como %s.",
		["%s accepted you as %s for %s: accept the party invitation."] = "%s aceitou você como %s para %s: aceite o convite de grupo.",
		["%s joined your group as %s."] = "%s entrou no seu grupo como %s.",
		["%s did not join in time; the %s slot is open again."] = "%s não entrou a tempo; a vaga de %s está aberta de novo.",
		["The party invitation from %s ran out."] = "O convite de grupo de %s expirou.",
		["You left the Party Finder queue: no group was found in time."] = "Você saiu da fila do Party Finder: nenhum grupo foi encontrado a tempo.",
		["Quick join: you applied to %s's group (%s) as %s."] = "Entrada rápida: você se candidatou ao grupo de %s (%s) como %s.",
		["Quick join: %s (level %d %s) wants to join as %s."] = "Entrada rápida: %s (nível %d %s) quer entrar como %s.",
		["Your group is listed in the Party Finder."] = "Seu grupo está anunciado no Party Finder.",
		["Your listing was updated."] = "Seu anúncio foi atualizado.",
		["You applied to %s's group as %s."] = "Você se candidatou ao grupo de %s como %s.",
		["%s (level %d %s) applied to your group as %s."] = "%s (nível %d %s) se candidatou ao seu grupo como %s.",
		["%s declined your application."] = "%s recusou a sua candidatura.",
		["Queued as %s. You will be matched with the first group that needs one."] = "Na fila como %s. Você entrará no primeiro grupo que precisar de um.",

		-- Hideout: refusals of hideout_core.lua, translated by hideout.lua when it sends them (O147)
		["Wall decorations hang on the north or the west wall."] = "Decorações de parede ficam na parede norte ou oeste.",
		["Something already hangs there."] = "Já há algo pendurado ali.",
		["Place it on the floor of the room."] = "Coloque no chão da sala.",
		["There is a rug there already."] = "Já há um tapete ali.",
		["Something already stands there."] = "Já há algo ali.",
		["Unknown decoration."] = "Decoração desconhecida.",
		["Season and Eternal characters cannot visit each other while the season runs."] = "Personagens de temporada e Eternos não podem se visitar enquanto a temporada durar.",
		["That hideout is private."] = "Esse hideout é privado.",
		["Only the owner's friends and party may enter."] = "Só os amigos e o grupo do dono podem entrar.",
		["Only the owner's friends, party and guild may enter."] = "Só os amigos, o grupo e a guild do dono podem entrar.",
		["Finish or skip the tutorial first."] = "Termine ou pule o tutorial primeiro.",
		["You cannot enter a hideout right after a fight."] = "Você não pode entrar num hideout logo após uma luta.",
		["You cannot enter a hideout with a skull."] = "Você não pode entrar num hideout com skull.",
		["Leave this place through its own exit first."] = "Saia deste lugar pela própria saída primeiro.",
		["Every hideout room is in use. Try again in a minute."] = "Todas as salas de hideout estão em uso. Tente de novo em um minuto.",
		["You cannot like your own account's hideouts."] = "Você não pode curtir os hideouts da sua própria conta.",
		["Visit the hideout to like it."] = "Visite o hideout para curtir.",
		["You already like this hideout."] = "Você já curtiu este hideout.",
		["You have given every like you may give today."] = "Você já deu todas as curtidas que pode dar hoje.",
		["You are not in a hideout."] = "Você não está num hideout.",

		-- Town Portal: refusals of townportal_core.lua (K.blockReason takes the translator) (O147)
		["You are already opening a portal."] = "Você já está abrindo um portal.",
		["Your Town Portal is ready again in 1 second."] = "Seu Town Portal estará pronto de novo em 1 segundo.",
		["Your Town Portal is ready again in %d seconds."] = "Seu Town Portal estará pronto de novo em %d segundos.",
		["There is no town portal on the island yet: finish or skip the tutorial first."] = "Ainda não há town portal na ilha: termine ou pule o tutorial primeiro.",
		["You have no home town to open a portal to."] = "Você não tem cidade natal para abrir um portal.",
		["You cannot open a town portal in an arena match."] = "Você não pode abrir um town portal numa partida de arena.",
		["You cannot open a town portal in the world boss arena."] = "Você não pode abrir um town portal na arena do chefe de mundo.",
		["You cannot open a town portal during a guild siege."] = "Você não pode abrir um town portal durante um cerco de guild.",
		["A rift holds you: leave it through its own exit or finish it."] = "Uma Rift prende você: saia pela saída dela ou termine-a.",
		["A dungeon holds you: leave it through its own exit or finish it."] = "Uma dungeon prende você: saia pela saída dela ou termine-a.",
		["The Infinity Tower holds you: leave it through its own exit."] = "A Infinity Tower prende você: saia pela saída dela.",
		["Leave your hideout through its exit portal or Leave in the Hideout window."] = "Saia do seu hideout pelo portal de saída ou por Sair na janela do Hideout.",
		["The Marches hold you: leave through a safe exit (your embers are banked there)."] = "As Marches prendem você: saia por uma saída segura (suas brasas ficam guardadas lá).",
		["You cannot open a town portal in %s: leave it through its own exit."] = "Você não pode abrir um town portal em %s: saia pela saída própria.",
		["You cannot open a town portal right after fighting other players."] = "Você não pode abrir um town portal logo após lutar com outros jogadores.",
		["You cannot open a town portal while you carry a skull."] = "Você não pode abrir um town portal com skull.",
		["You are already in a protection zone."] = "Você já está numa zona de proteção.",
		-- NPCs that trade for something other than gold: the azure NPC's reply (data/lib/chaos_npc_currency.lua)
		["Stuff for every class: %s and %s for Warriors, %s for Mystics and %s for Rangers."] =
			"Equipamento para todas as classes: %s e %s para Warriors, %s para Mystics e %s para Rangers.",
		["Azure Coins drop from the boss of the Azure portals and the Forbidden Chevalier, and some hunting tasks pay them."] =
			"Azure Coins caem do chefe dos portais Azure e do Forbidden Chevalier, e algumas tarefas de caça pagam com elas.",
		-- Cursed Chest (cursedchest.lua, O244)
		["A cursed chest rises where the %s fell! Use it within %d seconds if you dare: five hordes guard its loot."] =
			"Um baú amaldiçoado surge onde o %s caiu! Use-o em %d segundos, se tiver coragem: cinco hordas guardam o tesouro.",
		["CURSED CHEST"] = "BAÚ AMALDIÇOADO",
		["%s opens the cursed chest! Five hordes will come, one after another. Kill them all within %d minutes."] =
			"%s abre o baú amaldiçoado! Cinco hordas virão, uma após a outra. Mate todas em até %d minutos.",
		["The curse grows stronger: %d seconds left to kill the hordes."] =
			"A maldição se fortalece: restam %d segundos para matar as hordas.",
		["Horde %d/%d!"] = "Horda %d/%d!",
		["Horde %d/%d: a rare leader leads it!"] = "Horda %d/%d: um líder raro a comanda!",
		["Horde %d/%d: a legendary leader leads it!"] = "Horda %d/%d: um líder lendário a comanda!",
		["HORDE %d/%d"] = "HORDA %d/%d",
		["All five hordes are dead! The cursed chest unseals: use it within %d seconds to take your loot."] =
			"As cinco hordas morreram! O baú amaldiçoado se abre: use-o em %d segundos para pegar seu tesouro.",
		["The curse wins: time is up. The cursed chest crumbles and its hordes fade."] =
			"A maldição vence: o tempo acabou. O baú amaldiçoado se desfaz e as hordas somem.",
		["The hordes find no room to rise here. The cursed chest crumbles."] =
			"As hordas não acham espaço para surgir aqui. O baú amaldiçoado se desfaz.",
		["Nobody is left to fight. The cursed chest crumbles and its hordes fade."] =
			"Não sobrou ninguém para lutar. O baú amaldiçoado se desfaz e as hordas somem.",
		["You are leaving the cursed chest! Go back or the curse wins in %d seconds."] =
			"Você está se afastando do baú amaldiçoado! Volte ou a maldição vence em %d segundos.",
		["This cursed chest is not yours."] = "Este baú amaldiçoado não é seu.",
		["The cursed chest crumbles to dust."] = "O baú amaldiçoado vira pó.",
		["The cursed chest is awake: horde %d/%d is upon you."] = "O baú amaldiçoado despertou: a horda %d/%d está sobre você.",
		-- brews and vault keys (O1104)
		["(Requires level %d.)"] = "(Requer nível %d.)",
		["+%d%% maximum health"] = "+%d%% de vida máxima",
		["Drink it: +%d%% maximum health for %d minutes."] = "Beba: +%d%% de vida máxima por %d minutos.",
		["+%d%% maximum mana"] = "+%d%% de mana máxima",
		["Drink it: +%d%% maximum mana for %d minutes."] = "Beba: +%d%% de mana máxima por %d minutos.",
		["+%d shielding"] = "+%d de escudo",
		["Drink it: +%d shielding for %d minutes."] = "Beba: +%d de escudo por %d minutos.",
		["+%d magic level"] = "+%d de nível mágico",
		["Drink it: +%d magic level for %d minutes."] = "Beba: +%d de nível mágico por %d minutos.",
		["+%d mana every 3 seconds"] = "+%d de mana a cada 3 segundos",
		["Drink it: +%d mana every 3 seconds for %d minutes."] = "Beba: +%d de mana a cada 3 segundos por %d minutos.",
		["+%d speed"] = "+%d de velocidade",
		["Drink it: +%d speed for %d minutes."] = "Beba: +%d de velocidade por %d minutos.",
		["+%d sword, axe, club and fist fighting"] = "+%d de espada, machado, clava e punho",
		["Drink it: +%d sword, axe, club and fist fighting for %d minutes."] = "Beba: +%d de espada, machado, clava e punho por %d minutos.",
		["+%d distance fighting"] = "+%d de distância",
		["Drink it: +%d distance fighting for %d minutes."] = "Beba: +%d de distância por %d minutos.",
		["+%d health every 3 seconds"] = "+%d de vida a cada 3 segundos",
		["Drink it: +%d health every 3 seconds for %d minutes."] = "Beba: +%d de vida a cada 3 segundos por %d minutos.",
		["the gold of %d more minutes of hunting"] = "o ouro de mais %d minutos de caçada",
		["It adds the gold of %d more minutes of hunting."] = "Ela dá o ouro de mais %d minutos de caçada.",
		["a piece of fire gear"] = "uma peça de equipamento de fogo",
		["It adds a piece of fire gear."] = "Ela dá uma peça de equipamento de fogo.",
		["a piece of ice gear"] = "uma peça de equipamento de gelo",
		["It adds a piece of ice gear."] = "Ela dá uma peça de equipamento de gelo.",
		["a piece of energy gear"] = "uma peça de equipamento de energia",
		["It adds a piece of energy gear."] = "Ela dá uma peça de equipamento de energia.",
		["a piece of earth gear"] = "uma peça de equipamento de terra",
		["It adds a piece of earth gear."] = "Ela dá uma peça de equipamento de terra.",
		["a piece of holy gear"] = "uma peça de equipamento de sagrado",
		["It adds a piece of holy gear."] = "Ela dá uma peça de equipamento de sagrado.",
		["a piece of death gear"] = "uma peça de equipamento de morte",
		["It adds a piece of death gear."] = "Ela dá uma peça de equipamento de morte.",
		["two more crafting orbs"] = "mais dois orbes de criação",
		["It adds two more crafting orbs."] = "Ela dá mais dois orbes de criação.",
		["one more Orb of Upheaval"] = "mais um Orb of Upheaval",
		["It adds one more Orb of Upheaval."] = "Ela dá mais um Orb of Upheaval.",
		["twice the chance of a unique item"] = "o dobro da chance de um item único",
		["It adds twice the chance of a unique item."] = "Ela dá o dobro da chance de um item único.",
		["a piece of gear of the best kind"] = "uma peça de equipamento da melhor qualidade",
		["It adds a piece of gear of the best kind."] = "Ela dá uma peça de equipamento da melhor qualidade.",
		["One brew works at a time."] = "Só uma bebida funciona por vez.",
		["Use it to fill it with a random brew for %d gold."] = "Use para encher com uma bebida sorteada por %d de ouro.",
		["Use it beside an unsealed cursed chest."] = "Use ao lado de um baú amaldiçoado já aberto.",
		["Use this key beside an unsealed cursed chest that still holds your share. It adds %s."] = "Use esta chave ao lado de um baú amaldiçoado já aberto que ainda guarda a sua parte. Ela dá %s.",
		["You need level %d to drink this brew."] = "Você precisa do nível %d para beber isto.",
		["You cannot drink a brew here."] = "Você não pode beber isto aqui.",
		["The brew works for %d minutes: %s."] = "A bebida funciona por %d minutos: %s.",
		["Filling this flask costs %d gold."] = "Encher este frasco custa %d de ouro.",
		["You fill the flask for %d gold: %s."] = "Você enche o frasco por %d de ouro: %s.",
		["Brew"] = "Bebida",
		["The brew you drank is working."] = "A bebida que você tomou está funcionando.",
		["You cannot open a cursed chest in %s."] = "Você não pode abrir um baú amaldiçoado em %s.",
		["You already took your share of the cursed chest."] = "Você já pegou a sua parte do baú amaldiçoado.",
		["You were not there when the curse was lifted."] = "Você não estava lá quando a maldição foi quebrada.",
		["You are too far from the cursed chest."] = "Você está longe demais do baú amaldiçoado.",
		["Cursed Chest loot: %s.%s"] = "Tesouro do Baú Amaldiçoado: %s.%s",
		["The cursed chest held nothing for you this time."] = "O baú amaldiçoado não tinha nada para você desta vez.",
		[" Your backpack and inbox were full: the rest lies on the ground at your feet."] =
			" Sua mochila e sua caixa de entrada estavam cheias: o resto está no chão, aos seus pés.",
		["The cursed chest could not give its loot. Use it again."] =
			"O baú amaldiçoado não conseguiu entregar o tesouro. Use-o de novo.",
		["The cursed chest could not be used. Try again."] = "Não foi possível usar o baú amaldiçoado. Tente de novo.",
		["The cursed chest still holds your share: use it within %d seconds or it crumbles."] =
			"O baú amaldiçoado ainda guarda a sua parte: use-o em %d segundos ou ele se desfaz.",
		["The cursed chest crumbled before you took your share."] =
			"O baú amaldiçoado se desfez antes de você pegar a sua parte.",
		["The cursed chest vanished. Its hordes fade."] = "O baú amaldiçoado sumiu. As hordas desaparecem.",
		-- Guild, guild hall and Guild Stash reasons (guild_core.lua, guild.lua, guild_hall.lua)
		["Your Guild Stash has tab %d now."] =
			"O Stash da Guild tem a aba %d agora.",
		["You took %d items today, the most your stash rule allows."] =
			"Você retirou %d itens hoje, o máximo que a sua regra do Stash permite.",
		["Use the Guild Stash at the large trunk in your guild hall."] =
			"Use o Stash da Guild no baú grande do seu guild hall.",
		["Drag the item from your backpack onto the Guild Stash."] =
			"Arraste o item da sua mochila para o Stash da Guild.",
		["That item moved. Drag it again."] =
			"Esse item mudou de lugar. Arraste de novo.",
		["That tab does not exist."] =
			"Essa aba não existe.",
		["Your stash rule does not let you take that item."] =
			"A sua regra do Stash não deixa você retirar esse item.",
		["Your stash rule does not let you move that item to a tab with a different limit."] =
			"A sua regra do Stash não deixa você mover esse item para uma aba com limite diferente.",
		["Only the guild leader (or a vice-leader the leader allows) names the stash tabs."] =
			"Só o líder da guild (ou um vice-líder que o líder permita) dá nome às abas do Stash.",
		["The tab name is saved."] =
			"O nome da aba foi salvo.",
		["The stash permissions could not be saved. Try again."] =
			"As permissões do Stash não puderam ser salvas. Tente de novo.",
		["The stash permissions are saved."] =
			"As permissões do Stash foram salvas.",
		["Permanent, for your guild: one more Guild Stash tab (+50 slots)."] =
			"Permanente, para a sua guild: mais uma aba do Stash da Guild (+50 espaços).",
		["Up to 8 tabs."] =
			"Até 8 abas.",
		["Guild Stash Tab"] =
			"Aba do Stash da Guild",
		["That rule is not valid."] =
			"Essa regra não é válida.",
		["The guild leader always has full access."] =
			"O líder da guild sempre tem acesso total.",
		["That player is not a member of the guild."] =
			"Esse jogador não é membro da guild.",
		["That category does not exist."] =
			"Essa categoria não existe.",
		["That item does not exist."] =
			"Esse item não existe.",
		["Only the guild leader can change the stash permissions."] =
			"Só o líder da guild pode mudar as permissões do Stash.",
		["Two rules name the same who, items and tab."] =
			"Duas regras têm o mesmo quem, itens e aba.",
		["At most %d stash rules."] =
			"No máximo %d regras do Stash.",
		["Vice-leaders may change only the rules of members."] =
			"Vice-líderes só podem mudar as regras de membros.",
		["New members can take items from the Guild Stash after %d more day(s)."] =
			"Membros novos podem retirar itens do Stash da Guild depois de mais %d dia(s).",
		["Your stash rule does not let you put that item into this tab."] =
			"A sua regra do Stash não deixa você colocar esse item nesta aba.",
		["Only the guild leader and vice-leaders pin stash items."] =
			"Só o líder e os vice-líderes da guild fixam itens do Stash.",
		["At most %d pinned items."] =
			"No máximo %d itens fixados.",
		["Only the guild leader (or a vice-leader the leader allows) buys Guild Stash tabs."] =
			"Só o líder da guild (ou um vice-líder que o líder permita) compra abas do Stash da Guild.",
		["Your guild hall has no Guild Stash yet (a hall upgrade)."] =
			"Seu guild hall ainda não tem o Stash da Guild (uma melhoria do hall).",
		["Your Guild Stash has all %d tabs."] =
			"O Stash da Guild já tem todas as %d abas.",
		["%s is pinned."] =
			"%s foi fixado.",
		["%s is no longer pinned."] =
			"%s não está mais fixado.",
		["%s moved to tab %d."] =
			"%s foi para a aba %d.",
		["%s bought tab %d of the Guild Stash."] =
			"%s comprou a aba %d do Stash da Guild.",
		["You are not in a guild."] =
			"Você não está em uma guild.",
		["Only the guild leader can buy the guild hall."] =
			"Só o líder da guild pode comprar o guild hall.",
		["Your guild already owns a guild hall."] =
			"Sua guild já tem um guild hall.",
		["Your guild needs guild level %d for a guild hall."] =
			"Sua guild precisa do nível da guild %d para um guild hall.",
		["The guild bank holds %s gold; the hall costs %s."] =
			"O banco da guild tem %s de ouro; o hall custa %s.",
		["You have %s gold; the hall costs %s."] =
			"Você tem %s de ouro; o hall custa %s.",
		["Pay from the guild bank or with your own gold."] =
			"Pague com o banco da guild ou com o seu próprio ouro.",
		["Unknown upgrade."] =
			"Melhoria desconhecida.",
		["Your guild has no guild hall."] =
			"Sua guild não tem um guild hall.",
		["Only the guild leader or a vice-leader can buy upgrades."] =
			"Só o líder ou um vice-líder da guild pode comprar melhorias.",
		["Pay the hall's rent first."] =
			"Pague primeiro o aluguel do hall.",
		["%s needs guild level %d."] =
			"%s precisa do nível da guild %d.",
		["%s needs the %s first."] =
			"%s precisa de %s antes.",
		["The guild bank holds %s gold; %s costs %s."] =
			"O banco da guild tem %s de ouro; %s custa %s.",
		["Only members of this guild can use its stash."] =
			"Só membros desta guild podem usar o Stash dela.",
		["The Guild Stash is locked (no stash upgrade, or the rent is unpaid)."] =
			"O Stash da Guild está trancado (sem a melhoria do Stash, ou o aluguel não foi pago).",
		["Containers cannot go into the Guild Stash; put the items in one by one."] =
			"Containers não podem ir para o Stash da Guild; coloque os itens um por um.",
		["That cannot go into the Guild Stash."] =
			"Isso não pode ir para o Stash da Guild.",
		["That stack is too large."] =
			"Essa pilha é grande demais.",
		["The Guild Stash is full (%d / %d)."] =
			"O Stash da Guild está cheio (%d / %d).",
		["Your rank may not take items from the Guild Stash."] =
			"Seu cargo não pode retirar itens do Stash da Guild.",
		["That item is no longer in the Guild Stash."] =
			"Esse item não está mais no Stash da Guild.",
		["You took %d items from the Guild Stash today, the most a member may."] =
			"Você retirou %d itens do Stash da Guild hoje, o máximo que um membro pode.",
		["Season characters cannot use the guild bank or stash while the season runs."] =
			"Personagens da season não podem usar o banco ou o Stash da Guild enquanto a season durar.",
		["Your guild %s reached guild level %d!%s"] =
			"Sua guild %s chegou ao nível da guild %d!%s",
		["Slow down."] =
			"Mais devagar.",
		["Deposit at least %s gold."] =
			"Deposite pelo menos %s de ouro.",
		["Your rank may not deposit."] =
			"Seu cargo não pode depositar.",
		["You do not have that much gold (carried and in the bank)."] =
			"Você não tem tanto ouro (na mochila e no banco).",
		["The guild bank is busy; your gold went back to your bank balance."] =
			"O banco da guild está ocupado; seu ouro voltou para o saldo do seu banco.",
		["The deposit failed; your gold went back to your bank balance."] =
			"O depósito falhou; seu ouro voltou para o saldo do seu banco.",
		["You deposited %s gold into the guild bank (now %s)."] =
			"Você depositou %s de ouro no banco da guild (agora %s).",
		["Only the guild leader can withdraw from the guild bank."] =
			"Só o líder da guild pode sacar do banco da guild.",
		["Withdraw how much?"] =
			"Sacar quanto?",
		["The guild bank holds %s gold."] =
			"O banco da guild tem %s de ouro.",
		["You withdrew %s gold to your bank balance (guild bank now %s)."] =
			"Você sacou %s de ouro para o saldo do seu banco (banco da guild agora %s).",
		["Your guild needs guild level %d for the guild hall scroll."] =
			"Sua guild precisa do nível da guild %d para o pergaminho do guild hall.",
		["You already took today's guild hall scroll."] =
			"Você já pegou o pergaminho do guild hall de hoje.",
		["The scroll could not be created."] =
			"O pergaminho não pôde ser criado.",
		["You have no room for the scroll."] =
			"Você não tem espaço para o pergaminho.",
		["You received today's guild hall scroll."] =
			"Você recebeu o pergaminho do guild hall de hoje.",
		["You cannot use this inside the siege."] =
			"Você não pode usar isto dentro do siege.",
		["You cannot use this inside the arena."] =
			"Você não pode usar isto dentro da arena.",
		["You are not in a guild. Guilds are founded and joined on the website."] =
			"Você não está em uma guild. As guilds são fundadas e acessadas pelo site.",
		["The way back to your temple."] =
			"O caminho de volta ao seu templo.",
		["Only guild members may enter a guild hall."] =
			"Só membros da guild podem entrar em um guild hall.",
		["Your guild owns no guild hall."] =
			"Sua guild não tem um guild hall.",
		["Your guild hall cannot be entered right now."] =
			"Seu guild hall não pode ser acessado agora.",
		["The teleport hub is locked."] =
			"O hub de teleporte está trancado.",
		["This portal leads nowhere right now."] =
			"Este portal não leva a lugar nenhum agora.",
		["No guild hall slot is free. Tell a gamemaster."] =
			"Nenhum espaço de guild hall está livre. Avise um gamemaster.",
		["Not enough gold."] =
			"Ouro insuficiente.",
		["The purchase failed; the gold was returned."] =
			"A compra falhou; o ouro foi devolvido.",
		["%s bought a guild hall for %s! Enter it through the portal in the main city."] =
			"%s comprou um guild hall para %s! Entre pelo portal da cidade principal.",
		["Your guild owns a guild hall now. The first week's rent is paid; next rent: %s gold."] =
			"Sua guild agora tem um guild hall. O aluguel da primeira semana está pago; próximo aluguel: %s de ouro.",
		["The guild bank does not hold enough gold."] =
			"O banco da guild não tem ouro suficiente.",
		["The upgrade failed; the gold went back to the guild bank."] =
			"A melhoria falhou; o ouro voltou para o banco da guild.",
		["%s added %s%s to the guild hall."] =
			"%s adicionou %s%s ao guild hall.",
		["%s bought for %s gold. Weekly rent is now %s gold."] =
			"%s comprado por %s de ouro. O aluguel semanal agora é de %s de ouro.",
		["The guild bank holds %s gold; the rent is %s."] =
			"O banco da guild tem %s de ouro; o aluguel é %s.",
		["The payment failed; the gold went back to the guild bank."] =
			"O pagamento falhou; o ouro voltou para o banco da guild.",
		["Rent of %s gold paid; the hall is paid until %s."] =
			"Aluguel de %s de ouro pago; o hall está pago até %s.",
		["Only the guild leader or a vice-leader can pay the rent."] =
			"Só o líder ou um vice-líder da guild pode pagar o aluguel.",
		["The rent is already paid for more than a week ahead."] =
			"O aluguel já está pago por mais de uma semana adiante.",
		["The guild hall's rent was paid from the guild bank."] =
			"O aluguel do guild hall foi pago pelo banco da guild.",
		["The guild hall's rent (%s gold) is unpaid: its upgrades are locked until it is paid (Social > Guild)."] =
			"O aluguel do guild hall (%s de ouro) não foi pago: as melhorias ficam trancadas até o pagamento (Social > Guild).",
		["The guild hall's rent is due and the guild bank is short. The upgrades lock in %s."] =
			"O aluguel do guild hall venceu e o banco da guild está sem fundos. As melhorias trancam em %s.",
		["The item could not be moved into the Guild Stash."] =
			"O item não pôde ser movido para o Stash da Guild.",
		["The Guild Stash is busy. Try again in a moment."] =
			"O Stash da Guild está ocupado. Tente de novo em instantes.",
		["The Guild Stash could not take it."] =
			"O Stash da Guild não pôde receber isto.",
		["You put %d x %s into the Guild Stash."] =
			"Você colocou %d x %s no Stash da Guild.",
		["Take what?"] =
			"Pegar o quê?",
		["Take items at the Guild Stash in your guild hall."] =
			"Retire itens no Stash da Guild, no seu guild hall.",
		["The item could not be created. Tell a gamemaster."] =
			"O item não pôde ser criado. Avise um gamemaster.",
		["You took %d x %s from the Guild Stash (%s)."] =
			"Você retirou %d x %s do Stash da Guild (%s).",
		["Back to the guild hall (or your temple)."] =
			"De volta ao guild hall (ou ao seu templo).",
		-- Market: refusals, results and sale lines (market_core.lua, market_config.lua, market_orders_core.lua, market_notify_core.lua, market.lua)
		["Prices cannot be negative."] =
			"Os preços não podem ser negativos.",
		["Set a price in gold, in Chaos Coins or in both."] =
			"Defina um preço em ouro, em Chaos Coins ou em ambos.",
		-- O868: the market trades in gold only
		["The market trades in gold only."] =
			"O mercado negocia só em ouro.",
		["Set a price in gold."] =
			"Defina um preço em ouro.",
		["Choose gold."] =
			"Escolha ouro.",
		["Choose one of the offer durations."] =
			"Escolha uma das durações de oferta.",
		["That item is no longer where it was."] =
			"Esse item não está mais onde estava.",
		["Take the item off before you list it."] =
			"Tire o item antes de anunciá-lo.",
		["The item is locked. Unlock it first."] =
			"O item está trancado. Destranque-o primeiro.",
		["Store items cannot be sold."] =
			"Itens da loja não podem ser vendidos.",
		["Empty the container before you list it."] =
			"Esvazie o container antes de anunciá-lo.",
		["That item cannot be sold."] =
			"Esse item não pode ser vendido.",
		["That item cannot be sold on the market."] =
			"Esse item não pode ser vendido no mercado.",
		["Quest items cannot be sold."] =
			"Itens de quest não podem ser vendidos.",
		["Items that are wearing off cannot be sold."] =
			"Itens que estão acabando não podem ser vendidos.",
		["You do not have that many."] =
			"Você não tem tantos.",
		["That modifier filter is not valid."] =
			"Esse filtro de modificador não é válido.",
		["At most %d modifiers per search."] =
			"No máximo %d modificadores por busca.",
		["Unknown modifier."] =
			"Modificador desconhecido.",
		["Each modifier only once per search."] =
			"Cada modificador só uma vez por busca.",
		["You need level %d to use the market."] =
			"Você precisa do nível %d para usar o mercado.",
		["This character is not saved by the server, so it cannot use the market."] =
			"Este personagem não é salvo pelo servidor, então não pode usar o mercado.",
		["That offer is no longer on the market."] =
			"Essa oferta não está mais no mercado.",
		["That is your own offer."] =
			"Essa é a sua própria oferta.",
		["You cannot buy from a character of your own account."] =
			"Você não pode comprar de um personagem da sua própria conta.",
		["That offer is not on your market."] =
			"Essa oferta não está no seu mercado.",
		["You do not have enough gold in your bank account."] =
			"Você não tem ouro suficiente na sua conta bancária.",
		["You do not have enough Chaos Coins."] =
			"Você não tem Chaos Coins suficientes.",
		["That offer is not sold for that currency."] =
			"Essa oferta não é vendida nessa moeda.",
		["The market is busy, please try again."] =
			"O mercado está ocupado, tente de novo.",
		["You already have %d active offers and buy orders."] =
			"Você já tem %d ofertas e ordens de compra ativas.",
		["Your account already has %d active offers and buy orders."] =
			"Sua conta já tem %d ofertas e ordens de compra ativas.",
		["The listing fee is %s gold; you do not have it in your bank account."] =
			"A taxa de anúncio é de %s de ouro; você não tem isso na sua conta bancária.",
		["That buy order is no longer open."] =
			"Essa ordem de compra não está mais aberta.",
		["That is your own buy order."] =
			"Essa é a sua própria ordem de compra.",
		["You cannot fill a buy order of your own account."] =
			"Você não pode atender uma ordem de compra da sua própria conta.",
		["That buy order is not on your market."] =
			"Essa ordem de compra não está no seu mercado.",
		["That is not the item the order asks for."] =
			"Esse não é o item que a ordem pede.",
		["That item cannot be ordered on the market."] =
			"Esse item não pode ser pedido no mercado.",
		["The order needs %s gold in your bank (%s for the items, %s listing fee)."] =
			"A ordem precisa de %s de ouro no seu banco (%s pelos itens, %s de taxa de anúncio).",
		["The order needs %s Chaos Coins on your account and the %s gold listing fee in your bank."] =
			"A ordem precisa de %s Chaos Coins na sua conta e da taxa de anúncio de %s de ouro no seu banco.",
		["Choose gold or Chaos Coins."] =
			"Escolha ouro ou Chaos Coins.",
		["Order at least one."] =
			"Peça pelo menos um.",
		["At most %s per order."] =
			"No máximo %s por ordem.",
		["An order may hold at most %s gold."] =
			"Uma ordem pode guardar no máximo %s de ouro.",
		["An order may hold at most %s Chaos Coins."] =
			"Uma ordem pode guardar no máximo %s Chaos Coins.",
		["Choose one of the order durations."] =
			"Escolha uma das durações de ordem.",
		["Its rarity is too low."] =
			"A raridade dele é baixa demais.",
		["Its item level is too low."] =
			"O nível do item dele é baixo demais.",
		["Its modifiers do not match."] =
			"Os modificadores dele não combinam.",
		["Not enough sockets."] =
			"Sockets insuficientes.",
		["Its quality is too low."] =
			"A qualidade dele é baixa demais.",
		["It has no free prefix."] =
			"Ele não tem prefixo livre.",
		["It has no free suffix."] =
			"Ele não tem sufixo livre.",
		["It has no legendary power."] =
			"Ele não tem poder lendário.",
		["It has no bound modifier."] =
			"Ele não tem modificador vinculado.",
		["That item does not fit the order: %s"] =
			"Esse item não serve para a ordem: %s",
		["The order closed before your fill went through: the item is back in your inbox."] =
			"A ordem fechou antes de o seu pedido ser atendido: o item voltou para a sua inbox.",
		["%s Chaos Coin"] =
			"%s Chaos Coin",
		["%s and %s"] =
			"%s e %s",
		["%s and %d more"] =
			"%s e mais %d",
		["Market: %s"] =
			"Mercado: %s",
		["%s bought your %s for %s (fee %s): +%s to your bank."] =
			"%s comprou seu %s por %s (taxa %s): +%s no seu banco.",
		["%s bought your %s for %s (fee %s): +%s to your account."] =
			"%s comprou seu %s por %s (taxa %s): +%s na sua conta.",
		["%s's buy order took your %s for %s (fee %s): +%s to your bank."] =
			"A ordem de compra de %s levou seu %s por %s (taxa %s): +%s no seu banco.",
		["%s's buy order took your %s for %s (fee %s): +%s to your account."] =
			"A ordem de compra de %s levou seu %s por %s (taxa %s): +%s na sua conta.",
		["... and %d more sale (see My Offers)."] =
			"... e mais %d venda (veja Minhas ofertas).",
		["... and %d more sales (see My Offers)."] =
			"... e mais %d vendas (veja Minhas ofertas).",
		["%d items sold for %s: %s."] =
			"%d itens vendidos por %s: %s.",
		["%s%s %s (%s)"] =
			"%s%s %s (%s)",
		["bought"] =
			"comprado",
		["offer cancelled"] =
			"oferta cancelada",
		["offer expired"] =
			"oferta expirada",
		["sold"] =
			"vendido",
		["from your buy order"] =
			"da sua ordem de compra",
		["the buy order closed before your fill"] =
			"a ordem de compra fechou antes do seu pedido",
		["+%s back from your buy order %d"] =
			"+%s de volta da sua ordem de compra %d",
		["+%s (sold %s%s to %s)"] =
			"+%s (vendeu %s%s para %s)",
		["%s. Items are in your stash or inbox as each line says, gold in your bank."] =
			"%s. Os itens estão no seu stash ou inbox como cada linha diz, o ouro no seu banco.",
		["%d market deliveries: see the Server Log."] =
			"%d entregas do mercado: veja o Server Log.",
		["Listed %s%s for %s. Listing fee: %s gold."] =
			"%s%s anunciado por %s. Taxa de anúncio: %s de ouro.",
		["Bought %s%s for %s. It is in your inbox."] =
			"%s%s comprado por %s. Está na sua inbox.",
		["Offer cancelled: %s goes back to your inbox."] =
			"Oferta cancelada: %s volta para a sua inbox.",
		["Buy order posted: %dx %s at %s each. %s are held for it; listing fee: %s gold."] =
			"Ordem de compra publicada: %dx %s a %s cada. %s ficam retidos nela; taxa de anúncio: %s de ouro.",
		["Buy order cancelled: %s come back to you; the listing fee is not refunded."] =
			"Ordem de compra cancelada: %s voltam para você; a taxa de anúncio não é devolvida.",
		["Sold %s%s to %s's buy order for %s (tax %s): %s added to your account."] =
			"%s%s vendido para a ordem de compra de %s por %s (imposto %s): %s adicionados à sua conta.",
		["Sold %s%s to %s's buy order for %s (tax %s): %s to your bank."] =
			"%s%s vendido para a ordem de compra de %s por %s (imposto %s): %s no seu banco.",
		["%s filled your buy order: %s%s for %s."] =
			"%s atendeu sua ordem de compra: %s%s por %s.",
		-- Build codes (buildshare_core.lua, buildshare.lua)
		["That is not a build code."] =
			"Isso não é um código de build.",
		["That build code is too long."] =
			"Esse código de build é longo demais.",
		["That is not a build code (codes start with %s%s-)."] =
			"Isso não é um código de build (os códigos começam com %s%s-).",
		["That build code is from an old format (version %d) that is no longer read."] =
			"Esse código de build é de um formato antigo (versão %d) que não é mais lido.",
		["That build code is from a newer format (version %d) than this server reads (%d)."] =
			"Esse código de build é de um formato mais novo (versão %d) do que este servidor lê (%d).",
		["That build code is damaged (check for a typo or a missing part)."] =
			"Esse código de build está danificado (confira se há erro de digitação ou parte faltando).",
		["That build code is damaged: the checksum does not match (check for a typo)."] =
			"Esse código de build está danificado: o checksum não confere (confira se há erro de digitação).",
		["That build code is damaged."] =
			"Esse código de build está danificado.",
		["That build code has a Paragon stat this server does not know."] =
			"Esse código de build tem um atributo de Paragon que este servidor não conhece.",
		["This build is for a %s; you are a %s. Builds can only be imported by the same class line."] =
			"Esta build é de %s; você é %s. Builds só podem ser importadas pela mesma linha de classe.",
		["This build uses node %d, which is not in the passive tree (the tree changed)."] =
			"Esta build usa o nó %d, que não está na árvore passiva (a árvore mudou).",
		["This build takes keystone node %d, which your class has no version of."] =
			"Esta build usa o nó-chave %d, que a sua classe não tem.",
		["This build takes node %d of another class's path."] =
			"Esta build usa o nó %d do caminho de outra classe.",
		["This build code has no allocated nodes."] =
			"Esse código de build não tem nós alocados.",
		["This build code has a mastery effect for node %d, which is not a mastery node."] =
			"Esse código de build tem um efeito de maestria para o nó %d, que não é um nó de maestria.",
		["This build code picks effect %d of mastery node %d, which has %d."] =
			"Esse código de build escolhe o efeito %d do nó de maestria %d, que tem %d.",
		["This build is broken: node %d is not connected to the start."] =
			"Esta build está quebrada: o nó %d não está ligado ao início.",
		["You have no passive points yet."] =
			"Você ainda não tem pontos passivos.",
		["The build sets %d jewel: an import moves no jewel, set it from the socket's menu."] =
			"A build coloca %d joia: importar não move joias, coloque-a pelo menu do encaixe.",
		["The build sets %d jewels: an import moves no jewel, set them from the sockets' menu."] =
			"A build coloca %d joias: importar não move joias, coloque-as pelo menu dos encaixes.",
		["%d mastery node you hold changes its effect (a respec)."] =
			"%d nó de maestria que você tem muda de efeito (um respec).",
		["%d mastery nodes you hold change their effect (a respec)."] =
			"%d nós de maestria que você tem mudam de efeito (um respec).",
		["The code names no effect for %d mastery node: the first effect is taken (change it in the tree)."] =
			"O código não indica efeito para %d nó de maestria: o primeiro efeito é usado (mude-o na árvore).",
		["The code names no effect for %d mastery nodes: the first effect is taken (change it in the tree)."] =
			"O código não indica efeito para %d nós de maestria: o primeiro efeito é usado (mude-o na árvore).",
		["You own %d passive points; the build needs %d. The first %d nodes along the path are applied, %d are left out."] =
			"Você tem %d pontos passivos; a build precisa de %d. Os primeiros %d nós do caminho são aplicados, %d ficam de fora.",
		["The code is older than a tree change: %d node whose effect changed is left out."] =
			"O código é anterior a uma mudança da árvore: %d nó cujo efeito mudou ficou de fora.",
		["The code is older than a tree change: %d nodes whose effect changed are left out."] =
			"O código é anterior a uma mudança da árvore: %d nós cujo efeito mudou ficaram de fora.",
		["The Paragon part of the build is skipped: the Paragon track is not unlocked yet."] =
			"A parte de Paragon da build foi ignorada: a trilha de Paragon ainda não foi desbloqueada.",
		["The Paragon part needs %d points, you own %d: %d are left out (in stat order)."] =
			"A parte de Paragon precisa de %d pontos, você tem %d: %d ficam de fora (na ordem dos atributos).",
		["Build for a %s: %d nodes, %d applied (%d new, %d taken back)."] =
			"Build de %s: %d nós, %d aplicados (%d novos, %d devolvidos).",
		["The Paragon allocation changes too."] =
			"A alocação de Paragon também muda.",
		["You already have this build: nothing would change."] =
			"Você já tem esta build: nada mudaria.",
		["It takes points back, so it costs the full reset price: %s gold coins."] =
			"Ela devolve pontos, então custa o preço cheio do reset: %s moedas de ouro.",
		["It takes points back; the reset is free (%s)."] =
			"Ela devolve pontos; o reset é grátis (%s).",
		["It only adds nodes: free."] =
			"Ela só adiciona nós: grátis.",
		["You already have this build: nothing changed."] =
			"Você já tem esta build: nada mudou.",
		["The price changed since the preview. Preview the build again."] =
			"O preço mudou desde a prévia. Veja a prévia da build de novo.",
		["You need %s gold coins (carried or in the bank) to take points back for this build."] =
			"Você precisa de %s moedas de ouro (na mochila ou no banco) para devolver pontos nesta build.",
		["Build imported: %d nodes allocated%s."] =
			"Build importada: %d nós alocados%s.",
		[" for %s gold coins"] =
			" por %s moedas de ouro",
		[" %d nodes were left out (not enough points)."] =
			" %d nós ficaram de fora (pontos insuficientes).",
		["free below level %d"] =
			"grátis abaixo do nível %d",
		["free once after your class changed"] =
			"grátis uma vez depois que sua classe mudou",
		-- Player and bug reports (reports_core.lua, reports.lua)
		["Player reports are switched off."] =
			"As denúncias de jogadores estão desligadas.",
		["Type the name of the character you want to report."] =
			"Digite o nome do personagem que você quer denunciar.",
		["You cannot report yourself."] =
			"Você não pode denunciar a si mesmo.",
		["Staff members cannot be reported here; write to another staff member."] =
			"Membros da equipe não podem ser denunciados aqui; escreva para outro membro da equipe.",
		["Choose a reason."] =
			"Escolha um motivo.",
		["Describe the problem in the note (reason Other)."] =
			"Descreva o problema na nota (motivo Outro).",
		["You need a higher level to send reports."] =
			"Você precisa de um nível maior para enviar denúncias.",
		["Please wait a moment before sending another report."] =
			"Espere um momento antes de enviar outra denúncia.",
		["You sent the most reports allowed today. Thank you; staff will look at them."] =
			"Você enviou o máximo de denúncias permitido hoje. Obrigado; a equipe vai analisá-las.",
		["You already reported this character recently. Staff will look at it."] =
			"Você já denunciou este personagem há pouco. A equipe vai analisar.",
		["Bug reports are switched off. Please report the bug on our Discord."] =
			"Os relatos de bug estão desligados. Relate o bug no nosso Discord.",
		["Describe the bug in a few words (at least 6 characters)."] =
			"Descreva o bug em poucas palavras (pelo menos 6 caracteres).",
		["Please wait a moment before sending another bug report."] =
			"Espere um momento antes de enviar outro relato de bug.",
		["You sent the most bug reports allowed today. Thank you; staff will read them."] =
			"Você enviou o máximo de relatos de bug permitido hoje. Obrigado; a equipe vai lê-los.",
		["Thank you. Your report about %s was sent to the staff (#%d)."] =
			"Obrigado. Sua denúncia sobre %s foi enviada à equipe (#%d).",
		-- Crafting bench and Salvage (crafting.lua, salvage_core.lua, salvage.lua)
		-- the forge window (O481): what one action does, chaos_crafting.lua C.explain
		["Guaranteed: tier %d to tier %d. The value rolls %d to %d."] =
			"Garantido: tier %d para tier %d. O valor sai entre %d e %d.",
		["Guaranteed: this modifier is bound. The orbs that change modifiers leave it alone."] =
			"Garantido: este modificador fica preso. As orbes que mudam modificadores não o tocam.",
		["Guaranteed: this modifier is removed. The others stay."] =
			"Garantido: este modificador é removido. Os outros ficam.",
		-- the reason texts of the orbs (ChaosCrafting.reasons) that had no entry; "info" sends them translated
		["The veiled modifier of this item is revealed already."] =
			"O modificador velado deste item já foi revelado.",
		["Choose one of the three veiled modifiers."] =
			"Escolha um dos três modificadores velados.",
		["This item has no attack, defence or armour for the quality to act on."] =
			"Este item não tem ataque, defesa nem armadura para a qualidade agir.",
		["Use the Orb of Unveiling on the item to see the three choices first."] =
			"Use o Orb of Unveiling no item para ver primeiro as três escolhas.",
		["This item has no veiled modifier."] =
			"Este item não tem modificador velado.",
		["Unknown orb."] =
			"Orbe desconhecido.",
		["One of %d tiers (%s). The tier and the value roll again."] =
			"Um entre %d tiers (%s). O tier e o valor são sorteados de novo.",
		["Put the item in your backpack first (equipped items cannot be crafted)."] =
			"Coloque o item na sua mochila primeiro (itens equipados não podem ser criados).",
		["You have no %s."] =
			"Você não tem %s.",
		["Take the item off first: the bench works on items in your backpack."] =
			"Tire o item primeiro: a bancada trabalha com itens da sua mochila.",
		["Put an item from your backpack on the bench."] =
			"Coloque um item da sua mochila na bancada.",
		["The item moved or changed. Put it on the bench again."] =
			"O item mudou de lugar ou foi alterado. Coloque-o na bancada de novo.",
		["Unique items cannot be salvaged."] =
			"Itens únicos não podem ser desmontados.",
		["Rift Keys cannot be salvaged."] =
			"Rift Keys não podem ser desmontadas.",
		["Only gear can be salvaged."] =
			"Só equipamentos podem ser desmontados.",
		["Only items with a rarity can be salvaged."] =
			"Só itens com raridade podem ser desmontados.",
		["Take the gems out first (bench: Remove or Shatter)."] =
			"Tire as gemas primeiro (bancada: Remover ou Quebrar).",
		["Put the item in your backpack first (equipped items cannot be salvaged)."] =
			"Coloque o item na sua mochila primeiro (itens equipados não podem ser desmontados).",
		["Stacks cannot be salvaged."] =
			"Pilhas não podem ser desmontadas.",
		["There is no such recipe."] =
			"Essa receita não existe.",
		["You do not have enough rune shards."] =
			"Você não tem rune shards suficientes.",
		["You do not have enough %s."] =
			"Você não tem %s suficientes.",
		["Choose how many orbs to make."] =
			"Escolha quantos orbs fazer.",
		["You do not have that many orbs."] =
			"Você não tem tantos orbs.",
		["Combine %s at the Crafting Bench (Salvage tab) into %s %s."] =
			"Combine %s na Crafting Bench (aba Salvage) em %s %s.",
		["Salvage is not installed on this server (no rune shard item)."] =
			"O Salvage não está instalado neste servidor (sem o item rune shard).",
		["The item could not be salvaged."] =
			"O item não pôde ser desmontado.",
		["Wait a moment before the next batch."] =
			"Espere um momento antes do próximo lote.",
		["Choose a rarity."] =
			"Escolha uma raridade.",
		["That bag is not in your backpack any more."] =
			"Essa bolsa não está mais na sua mochila.",
		["Nothing to salvage there."] =
			"Não há nada para desmontar ali.",
		["The items changed since the preview. Check the list and confirm again."] =
			"Os itens mudaram desde a prévia. Confira a lista e confirme de novo.",
		["Put the item from your backpack on the bench first."] =
			"Coloque primeiro o item da sua mochila na bancada.",
		["The item moved. Try again."] =
			"O item mudou de lugar. Tente de novo.",
		["Only gear and Rift Keys can be locked."] =
			"Só equipamentos e Rift Keys podem ser trancados.",
		["This item is bound to you. It stays locked."] =
			"Este item está vinculado a você. Ele continua trancado.",
		["That cannot be made."] =
			"Isso não pode ser feito.",
		["That cannot be recycled."] =
			"Isso não pode ser reciclado.",
		["%s is locked: it cannot be sold, salvaged or thrown away."] =
			"%s está trancado: não pode ser vendido, desmontado nem jogado fora.",
		["%s is unlocked."] =
			"%s está destrancado.",
		["%s (level %d): %d %s"] =
			"%s (nível %d): %d %s",
		[" + %d Conquest Tokens"] =
			" + %d Conquest Tokens",
		["Unique"] =
			"Única",
		-- Guild wars (guildwar_core.lua, guildwar.lua)
		["Pick one of the frag limits."] =
			"Escolha um dos limites de frags.",
		["Pick one of the durations."] =
			"Escolha uma das durações.",
		["The stake cannot be negative."] =
			"A aposta não pode ser negativa.",
		["Guild wars are closed."] =
			"As guerras de guild estão fechadas.",
		["Guild wars are closed on a non-PvP world."] =
			"As guerras de guild estão fechadas em um mundo sem PvP.",
		["Only the guild leader or a vice-leader can declare war."] =
			"Só o líder ou um vice-líder da guild pode declarar guerra.",
		["There is no guild of that name."] =
			"Não existe guild com esse nome.",
		["Your guild cannot declare war on itself."] =
			"Sua guild não pode declarar guerra a si mesma.",
		["Wars are fought only within a realm: that guild belongs to another realm."] =
			"Guerras só acontecem dentro de um realm: essa guild pertence a outro realm.",
		["These two guilds are led from the same account or connection; they cannot fight each other."] =
			"Essas duas guilds são lideradas pela mesma conta ou conexão; elas não podem lutar entre si.",
		["Your guild needs at least %d members to declare war."] =
			"Sua guild precisa de pelo menos %d membros para declarar guerra.",
		["That guild has fewer than %d members."] =
			"Essa guild tem menos de %d membros.",
		["There is already an offer or a war between these guilds."] =
			"Já existe uma oferta ou uma guerra entre essas guilds.",
		["These guilds fought recently: a new war in %s."] =
			"Essas guilds lutaram há pouco: uma nova guerra em %s.",
		["Your guild already has %d wars and offers."] =
			"Sua guild já tem %d guerras e ofertas.",
		["That guild has as many wars and offers as it may."] =
			"Essa guild já tem o máximo de guerras e ofertas permitido.",
		["Your guild just declared a war. Wait a moment."] =
			"Sua guild acabou de declarar uma guerra. Espere um momento.",
		["Only the guild leader can put gold at stake."] =
			"Só o líder da guild pode apostar ouro.",
		["Season characters cannot use the guild bank while the season runs."] =
			"Personagens da season não podem usar o banco da guild enquanto a season durar.",
		["The guild bank holds %s gold; the stake is %s."] =
			"O banco da guild tem %s de ouro; a aposta é de %s.",
		["That war is not there any more."] =
			"Essa guerra não existe mais.",
		["Your guild is not part of that war."] =
			"Sua guild não faz parte dessa guerra.",
		["Only the guild leader or a vice-leader can do that."] =
			"Só o líder ou um vice-líder da guild pode fazer isso.",
		["That offer is no longer open."] =
			"Essa oferta não está mais aberta.",
		["Your guild made that offer; the other guild answers it."] =
			"Sua guild fez essa oferta; a outra guild é quem responde.",
		["That offer expired."] =
			"Essa oferta expirou.",
		["Your guild already has %d wars."] =
			"Sua guild já tem %d guerras.",
		["Only the guild leader can accept a war with gold at stake."] =
			"Só o líder da guild pode aceitar uma guerra com ouro em jogo.",
		["Your guild bank holds %s gold; the stake is %s."] =
			"O banco da sua guild tem %s de ouro; a aposta é de %s.",
		["Only the guild that made the offer can take it back."] =
			"Só a guild que fez a oferta pode retirá-la.",
		["That war is not running."] =
			"Essa guerra não está em andamento.",
		["Unknown action."] =
			"Ação desconhecida.",
		["first to %d kills"] =
			"primeiro a %d kills",
		["%s gold at stake per side"] =
			"%s de ouro em jogo por lado",
		["no stake"] =
			"sem aposta",
		["frag limit reached"] =
			"limite de frags atingido",
		["time is up"] =
			"o tempo acabou",
		["surrender"] =
			"rendição",
		["a guild disbanded"] =
			"uma guild foi dissolvida",
		["ended by the staff"] =
			"encerrada pela equipe",
		["ended outside the game"] =
			"encerrada fora do jogo",
		["no war"] =
			"sem guerra",
		["war over"] =
			"guerra encerrada",
		["same account"] =
			"mesma conta",
		["same IP"] =
			"mesmo IP",
		["realm"] =
			"realm",
		["low level"] =
			"nível baixo",
		["repeat"] =
			"repetida",
		["The declaration could not be saved."] =
			"A declaração não pôde ser salva.",
		["%s declared war on %s: %s. The offer is open for %d hours."] =
			"%s declarou guerra a %s: %s. A oferta fica aberta por %d horas.",
		["%s declares WAR on your guild: %s. Your leader or a vice-leader can accept or decline it (Adventure > Guild Wars) within %d hours."] =
			"%s declara GUERRA à sua guild: %s. Seu líder ou um vice-líder pode aceitar ou recusar em até %d horas (Aventura > Guerras de guild).",
		["War declared on %s. They have %d hours to answer."] =
			"Guerra declarada a %s. Eles têm %d horas para responder.",
		["%s declined the war offered by %s%s."] =
			"%s recusou a guerra oferecida por %s%s.",
		["%s took back its war offer to %s."] =
			"%s retirou sua oferta de guerra a %s.",
		["The war offer of %s to %s expired."] =
			"A oferta de guerra de %s a %s expirou.",
		[" The stake went back to the guild bank."] =
			" A aposta voltou para o banco da guild.",
		["The war could not be started."] =
			"A guerra não pôde ser iniciada.",
		["You declined the war."] =
			"Você recusou a guerra.",
		["You took back the war offer."] =
			"Você retirou a oferta de guerra.",
		["Your guild surrendered."] =
			"Sua guild se rendeu.",
		["WAR! %s and %s are at war: %s. Ends in %s."] =
			"GUERRA! %s e %s estão em guerra: %s. Termina em %s.",
		[" The war emblems show after your next login."] =
			" Os emblemas de guerra aparecem depois do seu próximo login.",
		["Your guild is at war with %s."] =
			"Sua guild está em guerra com %s.",
		["The war between %s and %s ended in a draw (%s, %s)."] =
			"A guerra entre %s e %s terminou em empate (%s, %s).",
		["%s surrendered%s: %s wins the war (%s)."] =
			"%s se rendeu%s: %s vence a guerra (%s).",
		["%s won the war against %s (%s, %s)."] =
			"%s venceu a guerra contra %s (%s, %s).",
		[" %s gold goes to the winner's guild bank."] =
			" %s de ouro vão para o banco da guild vencedora.",
		["War %s - %s: %s killed %s%s. Score %s : %s."] =
			"Guerra %s - %s: %s matou %s%s. Placar %s : %s.",
		[" (not counted: %s)"] =
			" (não contou: %s)",
		["That guild does not exist any more."] =
			"Essa guild não existe mais.",
		["Wars are fought only within a realm."] =
			"Guerras só acontecem dentro de um realm.",
		["Your guild bank holds %s gold."] =
			"O banco da sua guild tem %s de ouro.",
		["That war changed in the meantime."] =
			"Essa guerra mudou nesse meio tempo.",
		["A stake is at least %s gold (or none)."] =
			"Uma aposta é de no mínimo %s de ouro (ou nenhuma).",
		["A stake is at most %s gold."] =
			"Uma aposta é de no máximo %s de ouro.",
		-- Scorched Marches (pvpzone_core.lua, pvpzone.lua)
		["%s are closed."] =
			"%s estão fechadas.",
		["You are already in %s."] =
			"Você já está em %s.",
		["You need level %d to enter %s."] =
			"Você precisa do nível %d para entrar em %s.",
		["Hardcore characters cannot enter the Marches: a Hardcore life is not staked in open PvP."] =
			"Personagens Hardcore não podem entrar nas Marches: uma vida Hardcore não é arriscada em PvP aberto.",
		["Hardcore: confirm that a defeat in the Marches may end your Hardcore run."] =
			"Hardcore: confirme que uma derrota nas Marches pode encerrar a sua run Hardcore.",
		["Characters of your realm cannot enter %s."] =
			"Personagens do seu realm não podem entrar em %s.",
		["You were defeated in the Marches. You can enter again in %d seconds."] =
			"Você foi derrotado nas Marches. Você poderá entrar de novo em %d segundos.",
		["You cannot enter the Marches while another character from your connection is online."] =
			"Você não pode entrar nas Marches enquanto outro personagem da sua conexão estiver online.",
		["You cannot enter the Marches while in %s."] =
			"Você não pode entrar nas Marches enquanto estiver em %s.",
		["You cannot enter the Marches while in combat."] =
			"Você não pode entrar nas Marches em combate.",
		["You can only enter the Marches from a protection zone."] =
			"Você só pode entrar nas Marches a partir de uma zona de proteção.",
		["Read and accept the rules of the Marches first."] =
			"Leia e aceite primeiro as regras das Marches.",
		["Unknown faction."] =
			"Facção desconhecida.",
		["You already fight for %s."] =
			"Você já luta por %s.",
		["%s does not trust you enough: you need the rank %s."] =
			"%s não confia em você o bastante: você precisa do posto %s.",
		["You can change your pledge in %d hour(s)."] =
			"Você poderá mudar seu juramento em %d hora(s).",
		["You already own it."] =
			"Você já possui isso.",
		["Weekly limit reached (%d)."] =
			"Limite semanal atingido (%d).",
		["You need %d more banked embers."] =
			"Você precisa de mais %d embers no banco.",
		["level gap"] =
			"diferença de nível",
		["just arrived"] =
			"acabou de chegar",
		["The Marches cannot be reached right now."] =
			"As Marches não podem ser alcançadas agora.",
		["You enter %s. Protected for %d seconds."] =
			"Você entra em %s. Protegido por %d segundos.",
		["Goal: earn embers from monsters and rival players, then bank them at a safe exit before you are defeated."] =
			"Objetivo: ganhe embers de monstros e de jogadores rivais e depois guarde-as em uma saída segura antes de ser derrotado.",
		["Embers carried: %d. Bank them at a safe exit (the white circles by the banners, marked on your map) before you die."] =
			"Embers carregadas: %d. Guarde-as em uma saída segura (os círculos brancos junto às bandeiras, marcados no seu mapa) antes de morrer.",
		["+%d embers (carrying %d). Bank them at a safe exit before you are defeated."] =
			"+%d embers (carregando %d). Guarde-as em uma saída segura antes de ser derrotado.",
		["Leave the Marches to use the vendor."] =
			"Saia das Marches para usar o vendedor.",
		["Safe exit: bank your embers"] =
			"Saída segura: guarde suas embers",
		["Cinder Shrine: slay the Warden, hold the circle"] =
			"Cinder Shrine: derrote o Warden, segure o círculo",
		["Cinder Shrine"] =
			"Cinder Shrine",
		["Slay the Warden!"] =
			"Derrote o Warden!",
		["Take the Shrine!"] =
			"Tome o Shrine!",
		["You wake in %s. You are protected while you are brought to a safe exit."] =
			"Você acorda em %s. Você está protegido enquanto é levado a uma saída segura.",
		["%s are a PvP zone: enter through Adventure > Scorched Marches and accept the rules first."] =
			"%s são uma zona de PvP: entre por Aventura > Scorched Marches e aceite as regras primeiro.",
		["You left the Marches without a safe exit: your %d carried embers burned."] =
			"Você saiu das Marches sem uma saída segura: suas %d embers carregadas queimaram.",
		["You leave %s. %d embers banked (%d in total)%s. Spend them at the vendor: Adventure > Scorched Marches."] =
			"Você sai de %s. %d embers guardadas (%d no total)%s. Gaste-as no vendedor: Aventura > Scorched Marches.",
		[", %d lost over the bank limit"] =
			", %d perdidas acima do limite do banco",
		["You leave %s."] =
			"Você sai de %s.",
		["You take %d embers (carrying %d)."] =
			"Você pega %d embers (carregando %d).",
		["These embers belong to the victor for a few more seconds."] =
			"Essas embers pertencem ao vencedor por mais alguns segundos.",
		["Self-Found characters do not take the embers of others."] =
			"Personagens Self-Found não pegam as embers de outros.",
		["You took all you may from this pile."] =
			"Você já pegou tudo o que podia desta pilha.",
		["You took all the embers you may from other players today."] =
			"Você já pegou hoje todas as embers que pode de outros jogadores.",
		["You cannot carry more embers. Bank them at a safe exit."] =
			"Você não pode carregar mais embers. Guarde-as em uma saída segura.",
		["You have earned all the reputation the Marches give today."] =
			"Você já ganhou hoje toda a reputação que as Marches dão.",
		["You defeated %s.%s"] =
			"Você derrotou %s.%s",
		[" %d embers fell: yours alone for %d seconds."] =
			" %d embers caíram: só suas por %d segundos.",
		["You defeated %s, but it does not count (%s): the embers burn."] =
			"Você derrotou %s, mas não conta (%s): as embers queimam.",
		["You were defeated by %s in %s.%s You can enter again in %d seconds."] =
			"Você foi derrotado por %s em %s.%s Você poderá entrar de novo em %d segundos.",
		[" Your %d carried embers fell where you stood: your killer may take them, the rest burns out in %d seconds."] =
			" Suas %d embers carregadas caíram onde você estava: quem te derrotou pode pegá-las, o resto queima em %d segundos.",
		[" Your %d carried embers burned."] =
			" Suas %d embers carregadas queimaram.",
		["The Cinder Shrine stirs in %s: its Warden has risen. Slay it and hold the circle for your faction."] =
			"O Cinder Shrine desperta em %s: seu Warden se levantou. Derrote-o e segure o círculo pela sua facção.",
		["The Shrine Warden has fallen: the Cinder Shrine can be taken. Stand in its circle with your faction."] =
			"O Shrine Warden caiu: o Cinder Shrine pode ser tomado. Fique no círculo dele com a sua facção.",
		["%s took the Cinder Shrine in %s: everyone sworn to it gains +%d%% experience and +%d%% loot for %d minutes."] =
			"%s tomou o Cinder Shrine em %s: todos que juraram a ele ganham +%d%% de experiência e +%d%% de loot por %d minutos.",
		["The Cinder Shrine falls silent: nobody took it in time."] =
			"O Cinder Shrine silencia: ninguém o tomou a tempo.",
		["The factions are not available."] =
			"As facções não estão disponíveis.",
		["Pledge before you enter the Marches."] =
			"Faça o juramento antes de entrar nas Marches.",
		["You fight for %s in the Marches."] =
			"Você luta por %s nas Marches.",
		["Cosmetics are not available."] =
			"Os cosméticos não estão disponíveis.",
		["That cosmetic could not be granted."] =
			"Esse cosmético não pôde ser concedido.",
		["Bought %s for %d embers.%s"] =
			"%s comprado por %d embers.%s",
		[" Part of it went to your inbox."] =
			" Parte foi para a sua inbox.",
		["You are at a safe exit, protected for %d seconds. Stand in the circle to leave and bank your embers."] =
			"Você está em uma saída segura, protegido por %d segundos. Fique no círculo para sair e guardar suas embers.",
		["Leaving in %d seconds: do not fight."] =
			"Saindo em %d segundos: não lute.",
		["Your protection ends: you attacked."] =
			"Sua proteção acabou: você atacou.",
		["You cannot carry more than %d embers. Bank them at a safe exit."] =
			"Você não pode carregar mais de %d embers. Guarde-as em uma saída segura.",
		-- Passive tree (passivetree.lua, passivetree_core.lua)
		["Unknown node in request."] =
			"Nó desconhecido no pedido.",
		["That node belongs to another class."] =
			"Esse nó pertence a outra classe.",
		["You do not own enough passive points for that allocation."] =
			"Você não tem pontos passivos suficientes para essa alocação.",
		["Every allocated node must be connected to the starting node."] =
			"Todo nó alocado precisa estar ligado ao nó inicial.",
		["Saved nodes cannot be removed by saving. Use a refund (right-click a node) or a reset."] =
			"Nós salvos não podem ser removidos ao salvar. Use um reembolso (clique direito no nó) ou um reset.",
		["Choose an effect for every new mastery node."] =
			"Escolha um efeito para cada novo nó de maestria.",
		["You already have those nodes. Your tree was refreshed."] =
			"Você já tem esses nós. Sua árvore foi atualizada.",
		["%d node allocated."] =
			"%d nó alocado.",
		["%d nodes allocated."] =
			"%d nós alocados.",
		["You need %s gold coins (carried or in the bank) to change the effect."] =
			"Você precisa de %s moedas de ouro (na mochila ou no banco) para mudar o efeito.",
		["Mastery effect changed for %s gold coins."] =
			"Efeito de maestria mudado por %s moedas de ouro.",
		["Mastery effect changed (free)."] =
			"Efeito de maestria mudado (grátis).",
		["There is nothing to reset."] =
			"Não há nada para resetar.",
		["You need %d gold coins (carried or in the bank) to reset your passive tree."] =
			"Você precisa de %d moedas de ouro (na mochila ou no banco) para resetar sua árvore passiva.",
		["Your passive tree was reset for %d gold coins."] =
			"Sua árvore passiva foi resetada por %d moedas de ouro.",
		["Mastery node %d is in the request twice."] =
			"O nó de maestria %d aparece duas vezes no pedido.",
		["Nothing is planned."] =
			"Nada foi planejado.",
		["The plan is too large (at most %d nodes)."] =
			"O plano é grande demais (no máximo %d nós).",
		["Unknown node in the plan."] =
			"Nó desconhecido no plano.",
		["Node %d is in the plan twice."] =
			"O nó %d aparece duas vezes no plano.",
		["Node %d is already allocated."] =
			"O nó %d já está alocado.",
		["Node %d belongs to another class."] =
			"O nó %d pertence a outra classe.",
		["The plan needs %d points; you have %d free."] =
			"O plano precisa de %d pontos; você tem %d livres.",
		["Node %d is not connected to your allocated nodes."] =
			"O nó %d não está ligado aos seus nós alocados.",
		["Node %d is not a mastery node."] =
			"O nó %d não é um nó de maestria.",
		["Mastery node %d is not in the plan."] =
			"O nó de maestria %d não está no plano.",
		["Mastery node %d has no effect %d."] =
			"O nó de maestria %d não tem o efeito %d.",
		["Choose an effect for the mastery node %d."] =
			"Escolha um efeito para o nó de maestria %d.",
		["That is not a mastery node."] =
			"Esse não é um nó de maestria.",
		["That mastery is not allocated: plan it and choose its effect there."] =
			"Essa maestria não está alocada: planeje-a e escolha o efeito dela ali.",
		["That mastery has no such effect."] =
			"Essa maestria não tem esse efeito.",
		["That effect is already chosen."] =
			"Esse efeito já está escolhido.",
		-- the keystone cap (O447; passivetree_core.lua checkKeystones, passivetree.lua refundOverCap)
		["You can hold at most %d keystones. Refund one to take another."] =
			"Você pode ter no máximo %d keystones. Devolva um para pegar outro.",
		["Your passive tree held %d keystones; a character may hold at most %d. All %d points were refunded for free. Open the tree to spend them again, or use Auto build."] =
			"Sua árvore passiva tinha %d keystones; um personagem pode ter no máximo %d. Todos os %d pontos foram devolvidos de graça. Abra a árvore para gastá-los de novo, ou use o Auto build.",
		-- Transmog (transmog_core.lua, transmog.lua)
		["There is no item in that slot."] =
			"Não há item nesse slot.",
		["This item cannot change its look."] =
			"Este item não pode mudar de visual.",
		["Unknown appearance."] =
			"Aparência desconhecida.",
		["That appearance is not of the same kind (%s)."] =
			"Essa aparência não é do mesmo tipo (%s).",
		["That is the item's own look: use Remove to restore it."] =
			"Esse é o visual original do item: use Remover para restaurá-lo.",
		["The item already has that look."] =
			"O item já tem esse visual.",
		["You have not unlocked that appearance yet."] =
			"Você ainda não desbloqueou essa aparência.",
		["You need %d gold (backpack and bank) to change the look."] =
			"Você precisa de %d de ouro (mochila e banco) para mudar o visual.",
		["The item already shows its own look."] =
			"O item já mostra o visual original.",
		["You need %d gold to restore the look."] =
			"Você precisa de %d de ouro para restaurar o visual.",
		["You need %d gold to change the look."] =
			"Você precisa de %d de ouro para mudar o visual.",
		["Your %s now looks like %s%s."] =
			"Seu %s agora tem o visual de %s%s.",
		[" (%d gold)"] =
			" (%d de ouro)",
		[" This server's engine lacks patch 0019: the look is saved but not shown yet."] =
			" O motor deste servidor não tem o patch 0019: o visual foi salvo, mas ainda não aparece.",
		["Your %s shows its own look again."] =
			"Seu %s mostra o visual original de novo.",
		["Choose them in Hero > Transmog (account-wide, appearance only)."] =
			"Escolha-as em Herói > Transmog (vale para a conta toda, só aparência).",
		-- Season join, refusals and messages
		["%s has not started yet: it starts in %s."] =
			"%s ainda não começou: começa em %s.",
		["No season is running."] =
			"Nenhuma temporada está em andamento.",
		["This character is already a %s character."] =
			"Este personagem já é um personagem de %s.",
		["This character already played a season. Make a new character to join."] =
			"Este personagem já jogou uma temporada. Crie um novo personagem para participar.",
		["Only a fresh character can join: level %d or lower (this character is level %d). Make a new character to join."] =
			"Só um personagem novo pode participar: nível %d ou menor (este personagem é nível %d). Crie um novo personagem para participar.",
		["Empty your depot, stash items, inbox and store inbox first: season characters start with nothing."] =
			"Esvazie antes o seu depósito, o estoque, a caixa de entrada e a caixa de entrada da loja: personagens de temporada começam sem nada.",
		["Cancel your market offers and orders first: season characters start with nothing."] =
			"Cancele antes as suas ofertas e ordens no mercado: personagens de temporada começam sem nada.",
		["The market still has a delivery for this character. Log in again to receive it. If it does not come, tell the staff."] =
			"O mercado ainda tem uma entrega para este personagem. Entre de novo no jogo para recebê-la. Se ela não chegar, avise a equipe.",
		["Your items and market offers could not be checked right now. Try again in a moment."] =
			"Não foi possível conferir seus itens e o mercado agora. Tente de novo em instantes.",
		["The season chosen when this character was created could not be joined right now. Log in again to retry. Joining destroys every item this character carries and empties its bank balance and supply stash."] =
			"Não foi possível entrar agora na temporada escolhida na criação deste personagem. Entre de novo no jogo para tentar outra vez. A entrada destrói todos os itens que o personagem carrega e zera o saldo do banco e o estoque de suprimentos.",
		["This character has a store purchase that season characters cannot have (%s). Make a new character to join."] =
			"Este personagem tem uma compra da loja que personagens de temporada não podem ter (%s). Crie um personagem novo para participar.",
		["This character trained too much for a season: skill %d, the limit is %d. Make a new character to join."] =
			"Este personagem treinou demais para a temporada: perícia %d, o limite é %d. Crie um personagem novo para participar.",
		["This character trained too much for a season: magic level %d, the limit is %d. Make a new character to join."] =
			"Este personagem treinou demais para a temporada: nível mágico %d, o limite é %d. Crie um personagem novo para participar.",
		["Characters that own a house cannot join a season."] =
			"Personagens que possuem uma casa não podem participar de uma temporada.",
		["The season chosen when this character was created is over. %s is running now: Adventure > Season to join it."] =
			"A temporada escolhida na criação deste personagem acabou. %s está em andamento agora: Aventura > Temporada para participar.",
		["The season chosen when this character was created could not be joined: %s"] =
			"Não foi possível entrar na temporada escolhida na criação deste personagem: %s",
		["%s is not for season characters: they get only cosmetics and account services from the store. Buy it with an Eternal character."] =
			"%s não é para personagens de temporada: eles recebem da loja apenas cosméticos e serviços da conta. Compre com um personagem Eterno.",
		["%s is a season character: only cosmetics and account services can be given to it."] =
			"%s é um personagem de temporada: só é possível dar a ele cosméticos e serviços da conta.",
		["Season characters cannot claim the pass's items while the season runs: claim them with an Eternal character, or after the season."] =
			"Personagens de temporada não podem resgatar os itens do passe enquanto a temporada durar: resgate com um personagem Eterno ou depois da temporada.",
		["Season markets trade for gold only: Chaos Coins belong to the whole account."] =
			"Os mercados de temporada negociam apenas em ouro: os Chaos Coins pertencem a toda a conta.",
		["Season characters cannot claim this now."] =
			"Personagens de temporada não podem resgatar isto agora.",
		["Season markets trade for gold only."] =
			"Os mercados de temporada negociam apenas em ouro.",
		["Season characters can only trade with characters of the same season."] =
			"Personagens de temporada só podem negociar com personagens da mesma temporada.",
		["You cannot take or hand over items between season and Eternal characters."] =
			"Você não pode pegar nem entregar itens entre personagens de temporada e Eternos.",
		["Season characters can only send mail to characters of the same season."] =
			"Personagens de temporada só podem enviar correio a personagens da mesma temporada.",
		["This house belongs to a character of another realm (season / Eternal)."] =
			"Esta casa pertence a um personagem de outro reino (temporada / Eterno).",
		["Season characters can only be in a party with characters of the same season."] =
			"Personagens de temporada só podem estar em grupo com personagens da mesma temporada.",
		["Self-Found characters cannot trade."] =
			"Personagens Self-Found não podem negociar.",
		["Self-Found characters can only be in a party with other Self-Found characters."] =
			"Personagens Self-Found só podem estar em grupo com outros personagens Self-Found.",
		["Self-Found characters cannot buy or sell on the market."] =
			"Personagens Self-Found não podem comprar nem vender no mercado.",
		["Self-Found characters cannot use the Orb Exchange."] =
			"Personagens Self-Found não podem usar a Troca de Orbes.",
		["Self-Found characters cannot send mail."] =
			"Personagens Self-Found não podem enviar correio.",
		["That character is Self-Found: it cannot receive mail."] =
			"Esse personagem é Self-Found: não pode receber correio.",
		["Self-Found: you can only take your own items and your own loot."] =
			"Self-Found: você só pode pegar os seus próprios itens e o seu próprio saque.",
		["Self-Found: you cannot hand items to other players."] =
			"Self-Found: você não pode entregar itens a outros jogadores.",
		["That item belongs to a Self-Found character."] =
			"Esse item pertence a um personagem Self-Found.",
		["Self-Found characters keep their items to themselves (house)."] =
			"Personagens Self-Found guardam os itens só para si (casa).",
		["Trade, party and loot with every character of the season."] =
			"Negocie, forme grupo e divida o saque com todos os personagens da temporada.",
		["Self-Found: no trading of any kind (trade window, market, Orb Exchange, mail, bank transfers, items of other players on the ground), parties only with Self-Found characters, loot stays your own. Reward: +25% Item Find and +25% Rarity Find, and the Self-Found ladder."] =
			"Self-Found: nenhum tipo de negociação (janela de troca, mercado, Troca de Orbes, correio, transferências bancárias, itens de outros jogadores no chão), grupos só com personagens Self-Found, o saque fica só seu. Recompensa: Item Find e Rarity Find aumentados em 25%, e o ranking Self-Found.",
		["Hardcore: one life. If this character dies it falls: it leaves the Hardcore ladder for good, becomes an Eternal character at once and its grave stays on the ladder."] =
			"Hardcore: uma só vida. Se este personagem morrer, ele cai: sai do ranking Hardcore para sempre, vira um personagem Eterno na hora e a sua lápide fica no ranking.",
		["Hardcore Self-Found: one life AND no trading. Both sets of rules at once."] =
			"Hardcore Self-Found: uma só vida E nenhuma negociação. Os dois conjuntos de regras ao mesmo tempo.",
		["%s is a season character."] =
			"%s é um personagem de temporada.",
		["%s is not for season characters."] =
			"%s não é para personagens de temporada.",
		["%s %s a %s character %s."] =
			"%s %s um personagem de %s %s.",
		["%s %s a veteran of %s."] =
			"%s %s um veterano de %s.",
		["Join %s %s? This cannot be undone: %s. Until the season ends this character can only trade, mail and party with %s characters. At the end it becomes an Eternal character and keeps everything."] =
			"Entrar em %s %s? Isto não pode ser desfeito: %s. Até o fim da temporada este personagem só pode negociar, enviar correio e formar grupo com personagens de %s. No fim ele vira um personagem Eterno e mantém tudo.",
		["every item you carry is destroyed"] =
			"todo item que você carrega é destruído",
		["your bank balance and supply stash are emptied"] =
			"o seu saldo bancário e o estoque de suprimentos são esvaziados",
		[" Confirm in the Season window within %d seconds."] =
			" Confirme na janela de Temporada em até %d segundos.",
		-- The weekly guild boss (guildboss.lua, guildboss_core.lua)
		["Donate how much?"] = "Doar quanto?",
		["Donate at least %s gold."] = "Doe pelo menos %s de ouro.",
		["That is not enough for one ember."] = "Isso não é o bastante para uma brasa.",
		["The guild boss sleeps (disabled)."] = "O chefe da guild dorme (desativado).",
		["Only the guild leader or a vice-leader can summon the guild boss."] =
			"Só o líder ou um vice-líder da guild pode invocar o chefe da guild.",
		["The Summoning Stone stands in a guild hall: your guild has none."] =
			"A Summoning Stone fica em um guild hall: a sua guild não tem nenhum.",
		["The hall's rent is unpaid: the Summoning Stone is cold."] =
			"O aluguel do hall não foi pago: a Summoning Stone está fria.",
		["Stand in your guild hall to summon the guild boss."] =
			"Fique no seu guild hall para invocar o chefe da guild.",
		["Your guild already slew the guild boss this week."] = "A sua guild já derrotou o chefe da guild nesta semana.",
		["Your guild is fighting the guild boss right now."] = "A sua guild está lutando contra o chefe da guild agora.",
		["Your guild used its %d summons this week."] = "A sua guild usou as suas %d invocações desta semana.",
		["The stone holds %s of %s embers."] = "A pedra guarda %s de %s brasas.",
		["At least %d members (level %d+) must stand in the hall."] =
			"Pelo menos %d membros (nível %d+) precisam estar no hall.",
		["Your guild already slew the guild boss this week; the stone rests until the reset."] =
			"A sua guild já derrotou o chefe da guild nesta semana; a pedra descansa até o reset.",
		["The stone is busy; your gold went back to your bank balance."] =
			"A pedra está ocupada; o seu ouro voltou para o saldo do banco.",
		["You fed the Summoning Stone %s gold: %d embers."] = "Você alimentou a Summoning Stone com %s de ouro: %d brasas.",
		["The stone does not take that."] = "A pedra não aceita isso.",
		["The items could not be taken."] = "Não foi possível pegar os itens.",
		["The stone is busy. Try again in a moment."] = "A pedra está ocupada. Tente de novo em instantes.",
		["You fed the Summoning Stone %d x %s: %d embers."] = "Você alimentou a Summoning Stone com %d x %s: %d brasas.",
		["You need level %d to face the guild boss."] = "Você precisa do nível %d para enfrentar o chefe da guild.",
		["Every guild boss arena is in use. Try again in a moment."] =
			"Todas as arenas do chefe da guild estão em uso. Tente de novo em instantes.",
		["The Summoning Stone is not ready."] = "A Summoning Stone não está pronta.",
		["%s is coming."] = "%s está chegando.",
		["Phase %d of %d: %s"] = "Fase %d de %d: %s",
		["Health: %d%%"] = "Vida: %d%%",
		["Enrage in %s"] = "Enrage em %s",
		["ENRAGED: every hit is far stronger."] = "ENFURECIDO: todo golpe é bem mais forte.",
		["%d at the Ember Gate."] = "%d no Ember Gate.",
		["Guild Boss: %s"] = "Chefe da Guild: %s",
		["You left the arena."] = "Você saiu da arena.",
		["Everyone left the arena."] = "Todos saíram da arena.",
		["The guild boss attempt failed. The Summoning Stone keeps %d embers."] =
			"A tentativa contra o chefe da guild falhou. A Summoning Stone guarda %d brasas.",
		["%s The arena collapses."] = "%s A arena desaba.",
		["The server is restarting: the arena closes."] = "O servidor está reiniciando: a arena se fecha.",
		["%s falls in %s! The guild earns %d guild XP and %s gold, shared by contribution. You return to the hall in %d seconds."] =
			"%s cai em %s! A guild ganha %d de XP de guild e %s de ouro, dividido pela contribuição. Você volta ao hall em %d segundos.",
		["Your guild slew %s in %s with %d members!%s"] = "A sua guild derrotou %s em %s com %d membros!%s",
		[" The hall flies the %s."] = " O hall ergue o %s.",
		["%s raises %d %s!"] = "%s ergue %d %s!",
		["%s raises %d %ss!"] = "%s ergue %d %s!",
		["%s enters phase %d of %d: %s."] = "%s entra na fase %d de %d: %s.",
		["The stone did not answer; its embers are returned."] = "A pedra não respondeu; as brasas foram devolvidas.",
		["%s answers the stone! Enrage in %s, the arena closes in %s."] =
			"%s responde à pedra! Enrage em %s, a arena se fecha em %s.",
		["%s left the arena."] = "%s saiu da arena.",
		["%s is ENRAGED: every hit is far stronger and the telegraphs come twice as fast."] =
			"%s está ENFURECIDO: todo golpe é bem mais forte e os avisos vêm duas vezes mais rápidos.",
		["You are not part of this guild boss fight: you were sent to your temple."] =
			"Você não faz parte desta luta contra o chefe da guild: foi enviado ao seu templo.",
		["%s: %s comes in %d seconds. %s, %d shared life. Lethal hits send you to the Ember Gate."] =
			"%s: %s chega em %d segundos. %s, %d vida compartilhada. Golpes letais enviam você ao Ember Gate.",
		["%s: %s comes in %d seconds. %s, %d shared lives. Lethal hits send you to the Ember Gate."] =
			"%s: %s chega em %d segundos. %s, %d vidas compartilhadas. Golpes letais enviam você ao Ember Gate.",
		["%s woke the guild boss with %d members."] = "%s despertou o chefe da guild com %d membros.",
		["%s falls, and with them the arena's last life."] = "%s cai, e com isso a última vida da arena.",
		["%s falls: %d shared life left. The Ember Gate lets them back in %d seconds."] =
			"%s cai: resta %d vida compartilhada. O Ember Gate o deixa voltar em %d segundos.",
		["%s falls: %d shared lives left. The Ember Gate lets them back in %d seconds."] =
			"%s cai: restam %d vidas compartilhadas. O Ember Gate o deixa voltar em %d segundos.",
		["A gamemaster closed the arena."] = "Um gamemaster fechou a arena.",
		-- Mentors (mentor_core.lua, mentor_config.lua)
		["Your mentor is offline."] = "O seu mentor está offline.",
		["Join a party with your mentor for the bonus."] = "Entre em um grupo com o seu mentor para ganhar o bônus.",
		["Stay close to your mentor for the bonus."] = "Fique perto do seu mentor para ganhar o bônus.",
		["No bonus while you share a connection."] = "Sem bônus enquanto vocês dividem a mesma conexão.",
		["Your mentor is too high for these monsters: no bonus (no power-levelling)."] =
			"O seu mentor está alto demais para estes monstros: sem bônus (sem power-levelling).",
		["Bonus active: +%d%% experience, %d%% less damage taken."] = "Bônus ativo: +%d%% de experiência, %d%% menos dano recebido.",
		["Level %d: graduation"] = "Nível %d: formatura",
		["Level 25"] = "Nível 25",
		["Level 50"] = "Nível 50",
		["Level 100"] = "Nível 100",
		["First rift sealed"] = "Primeiro rift selado",
		["First dungeon"] = "Primeira dungeon",
		["First bounty contract"] = "Primeiro contrato de bounty",
		["First world boss"] = "Primeiro chefe de mundo",
		["A name plate title for those who light the way."] = "Um título de placa de nome para quem ilumina o caminho.",
		["A name plate title for a mentor who knows every road."] = "Um título de placa de nome para o mentor que conhece todas as estradas.",
		["A name plate title for the patient guides of the realm."] = "Um título de placa de nome para os guias pacientes do reino.",
		["Loot label accent (account-wide), the same as the store's."] = "Destaque da etiqueta de saque (da conta toda), o mesmo da loja.",
		["Chat name colour (account-wide), the same as the store's."] = "Cor do nome no chat (da conta toda), a mesma da loja.",
		["Kill effect (account-wide), the same as the store's."] = "Efeito de abate (da conta toda), o mesmo da loja.",
		["Supplies for a hunt with your apprentice."] = "Suprimentos para uma caçada com o seu aprendiz.",
		-- Ascended arenas and the Cinderheart (uber.lua, uber_core.lua)
		["%s The arena collapses and the sigil is spent."] = "%s A arena desaba e o sigilo é gasto.",
		["%s falls in %s. You leave the arena in %d seconds."] = "%s cai em %s. Você sai da arena em %d segundos.",
		["%s calls %d %s!"] = "%s convoca %d %s!",
		["%s calls %d %ss!"] = "%s convoca %d %s!",
		["%s answers the sigil! Enrage in %s, the arena closes in %s."] =
			"%s responde ao sigilo! Enrage em %s, a arena se fecha em %s.",
		["Ascended Omen of the %s"] = "Ascended Omen: %s",
		["%s steps back through the Ember Gate."] = "%s volta pelo Ember Gate.",
		["Party of %d: boss health x%s, damage +%d%%; spoils +%d%%."] =
			"Grupo de %d: vida do chefe x%s, dano +%d%%; espólios +%d%%.",
		["Ascended Omen - %s"] = "Ascended Omen - %s",
		["Adds: %d"] = "Adds: %d",
		["Every Ascended arena is in use. Try again in a moment."] =
			"Todas as arenas Ascended estão em uso. Tente de novo em instantes.",
		["The server is restarting: your arena closes and its sigil is returned"] =
			"O servidor está reiniciando: a sua arena se fecha e o sigilo é devolvido",
		["The dark creeps closer."] = "A escuridão se aproxima.",
		["The arena did not answer."] = "A arena não respondeu.",
		["You are not part of this Ascended Omen: you were sent to your temple."] =
			"Você não faz parte deste Ascended Omen: foi enviado ao seu templo.",
		-- Guild siege (siege.lua, siege_core.lua)
		["Only the guild leader can sign the guild up."] = "Só o líder da guild pode inscrever a guild.",
		["Only the guild leader or a vice-leader can sign the guild up."] = "Só o líder ou um vice-líder da guild pode inscrever a guild.",
		["%s is already signed up for the next siege."] = "%s já está inscrita no próximo cerco.",
		["Your guild is already signed up for the next siege."] = "A sua guild já está inscrita no próximo cerco.",
		["Sign-ups for this siege are closed."] = "As inscrições para este cerco estão encerradas.",
		["Your guild needs at least %d members to sign up (it has %d)."] =
			"A sua guild precisa de pelo menos %d membros para se inscrever (tem %d).",
		["The siege is full (%d guilds)."] = "O cerco está cheio (%d guilds).",
		["Only the guild leader or a vice-leader can withdraw the guild."] =
			"Só o líder ou um vice-líder da guild pode retirar a guild.",
		["Your guild is not signed up."] = "A sua guild não está inscrita.",
		["Sign-ups for this siege are closed: the guild can no longer withdraw."] =
			"As inscrições para este cerco estão encerradas: a guild não pode mais se retirar.",
		["Sunday"] = "Domingo",
		["Monday"] = "Segunda",
		["Tuesday"] = "Terça",
		["Wednesday"] = "Quarta",
		["Thursday"] = "Quinta",
		["Friday"] = "Sexta",
		["Saturday"] = "Sábado",
		["%s is signed up for the guild siege on %s (%d guild(s) so far). Members enter through the portals in the main city when it starts."] =
			"%s está inscrita no cerco de guilds de %s (%d guild(s) até agora). Os membros entram pelos portais da cidade principal quando ele começar.",
		["%s is no longer signed up for the guild siege."] = "%s não está mais inscrita no cerco de guilds.",
		["GUILD SIEGE: %s march on the Chaos Obelisk! Members (level %d+): enter through the portals in the main city. The gates open in %d seconds."] =
			"CERCO DE GUILDS: %s marcham sobre o Chaos Obelisk! Membros (nível %d+): entrem pelos portais da cidade principal. Os portões abrem em %d segundos.",
		["No room in this siege for: %s."] = "Não há vaga neste cerco para: %s.",
		["GUILD SIEGE: the gates are open! %d minutes to hold the Chaos Obelisk and strike down your enemies.%s"] =
			"CERCO DE GUILDS: os portões estão abertos! %d minutos para segurar o Chaos Obelisk e abater os seus inimigos.%s",
		[" The portals in the main city stay open."] = " Os portais na cidade principal continuam abertos.",
		["%d. %s %d (%d kills)"] = "%d. %s %d (%d abates)",
		["Arena %d: "] = "Arena %d: ",
		["%s wins! "] = "%s vence! ",
		["No winner. "] = "Sem vencedor. ",
		["GUILD SIEGE OVER (ended by the staff): %s Everyone inside returns home in %d seconds."] =
			"FIM DO CERCO DE GUILDS (encerrado pela equipe): %s Todos lá dentro voltam para casa em %d segundos.",
		["GUILD SIEGE OVER: %s Everyone inside returns home in %d seconds."] =
			"FIM DO CERCO DE GUILDS: %s Todos lá dentro voltam para casa em %d segundos.",
		["The guild siege begins in %d minute(s)! Signed up: %s.%s"] =
			"O cerco de guilds começa em %d minuto(s)! Inscritas: %s.%s",
		["nobody"] = "ninguém",
		["nobody yet"] = "ninguém ainda",
		[" At least %d guilds are needed: leaders, sign up in Adventure > Guild Siege."] =
			" São necessárias pelo menos %d guilds: líderes, inscrevam-se em Aventura > Cerco de Guilds.",
		["The guild siege of %s is cancelled: %s."] = "O cerco de guilds de %s foi cancelado: %s.",
		["not enough guilds signed up (%d, at least %d needed)"] = "guilds inscritas insuficientes (%d, são necessárias pelo menos %d)",
		["a siege is already running"] = "já há um cerco em andamento",
		["The guild siege was cancelled by the staff."] = "O cerco de guilds foi cancelado pela equipe.",
		["Another character from your connection is online: you were sent out of the siege."] =
			"Outro personagem da sua conexão está online: você foi retirado do cerco.",
		["Next guild siege: %s (in %s). Signed up (%d/%d): %s.%s"] =
			"Próximo cerco de guilds: %s (em %s). Inscritas (%d/%d): %s.%s",
		[" Sign-ups are closed."] = " As inscrições estão encerradas.",
		["The guild siege is gathering: the gates open in %d seconds. Portals are in the main city."] =
			"O cerco de guilds está reunindo: os portões abrem em %d segundos. Os portais ficam na cidade principal.",
		["The guild siege is on (%s left): %s."] = "O cerco de guilds está em andamento (restam %s): %s.",
		["The guild siege is ending."] = "O cerco de guilds está acabando.",
		["Every %s at %02d:%02d server time: %s of gathering, then a %d-minute war for the Chaos Obelisk."] =
			"Toda semana, %s às %02d:%02d, horário do servidor: %s de reunião, depois uma guerra de %d minutos pelo Chaos Obelisk.",
		["The guild leader or a vice-leader signs up in the Guild Siege window; the guild needs %d members. Up to %d guilds per arena, %d arenas."] =
			"O líder ou um vice-líder da guild inscreve a guild na janela de Cerco de Guilds; a guild precisa de %d membros. Até %d guilds por arena, %d arenas.",
		["Members (level %d+) enter through the portals in the main city. Multi-clienting characters cannot take part."] =
			"Os membros (nível %d+) entram pelos portais da cidade principal. Personagens em multi-client não podem participar.",
		["%d points per enemy struck down, %d per second for the guild with the most members on the obelisk (a tie contests it)."] =
			"%d pontos por inimigo abatido, %d por segundo para a guild com mais membros no obelisco (um empate o deixa em disputa).",
		["No real deaths: no skulls, frags, experience or item loss. A downed player wakes up in the guild's base."] =
			"Sem mortes reais: sem skulls, frags, perda de experiência ou de itens. Quem cai acorda na base da guild.",
		["Winners: %s for %d days (look text, +%d%% experience from monsters) and %d gold + orbs each; everyone else who fought gets %d gold + orbs."] =
			"Vencedores: %s por %d dias (texto de look, +%d%% de experiência dos monstros) e %d de ouro + orbs cada; quem mais lutou recebe %d de ouro + orbs.",
		["This gate is not yours."] = "Este portão não é seu.",
		["You are still recovering."] = "Você ainda está se recuperando.",
		["The siege is over."] = "O cerco acabou.",
		["You left the siege. A portal in the main city takes you back while it is open."] =
			"Você saiu do cerco. Um portal na cidade principal leva você de volta enquanto estiver aberto.",
		-- Charms (charms.lua, charms_core.lua, charms_config.lua)
		["That is not a charm."] = "Isso não é um charm.",
		["The charm does not fit inside the grid there."] = "O charm não cabe na grade ali.",
		["That cell is locked."] = "Essa célula está bloqueada.",
		["Another charm is in the way."] = "Outro charm está no caminho.",
		["Your charm grid is full."] = "Sua grade de charms está cheia.",
		["Charms need level %d."] = "Charms exigem o nível %d.",
		["Not while you are in combat."] = "Não enquanto você estiver em combate.",
		["This character is not saved, so it cannot use the charm grid."] =
			"Este personagem não está salvo, então não pode usar a grade de charms.",
		["That charm is not in your backpack any more."] = "Esse charm não está mais na sua mochila.",
		["That charm could not be moved."] = "Não foi possível mover esse charm.",
		["The charm grid is busy; try again."] = "A grade de charms está ocupada; tente de novo.",
		["That charm is not in your grid."] = "Esse charm não está na sua grade.",
		["There is no room for the charm (backpack and inbox)."] = "Não há espaço para o charm (mochila e caixa de entrada).",
		["That charm is locked."] = "Esse charm está trancado.",
		["That charm could not be salvaged."] = "Não foi possível reciclar esse charm.",
		["A unique charm cannot be reforged."] = "Um charm único não pode ser reforjado.",
		["Reforging this charm needs %d charm shards."] = "Reforjar este charm exige %d charm shards.",
		["Something went wrong."] = "Algo deu errado.",
		["%s placed."] = "%s colocado.",
		["%s taken out."] = "%s retirado.",
		["%s salvaged: %d charm shards."] = "%s reciclado: %d charm shards.",
		["%s reforged: %s."] = "%s reforjado: %s.",
		["Open from the start"] = "Aberto desde o início",
		["Reach level 600"] = "Chegue ao nível 600",
		["Reach level 800"] = "Chegue ao nível 800",
		["Achievement \"Edge of Ruin\" (seal a tier 10 rift)"] = "Conquista \"Edge of Ruin\" (sele um rift de tier 10)",
		["Increased damage to Dragons"] = "Dano aumentado a Dragões",
		["Increased damage to Demons"] = "Dano aumentado a Demônios",
		["Increased damage to Undead"] = "Dano aumentado a Mortos-vivos",
		["Increased damage to Humans"] = "Dano aumentado a Humanos",
		["Increased damage to Humanoids"] = "Dano aumentado a Humanoides",
		["Increased damage to Beasts"] = "Dano aumentado a Feras",
		["Increased damage to Elementals"] = "Dano aumentado a Elementais",
		["Increased damage to Insects and Arachnids"] = "Dano aumentado a Insetos e Aracnídeos",
		["Fire Resistance"] = "Resistência a fogo",
		["Ice Resistance"] = "Resistência a gelo",
		["Energy Resistance"] = "Resistência a energia",
		["Earth Resistance"] = "Resistência a terra",
		["Death Resistance"] = "Resistência a morte",
		["Holy Resistance"] = "Resistência sagrada",
		["Life on Kill"] = "Vida ao Abater",
		["Mana on Kill"] = "Mana ao Abater",
		["Gold Find"] = "Gold Find",
		["Orb Find"] = "Orb Find",
		["Movement Speed out of Combat"] = "Velocidade de Movimento fora de Combate",
		["Reputation"] = "Reputação",
		["Rift Time +%d s"] = "Tempo do Rift +%d s",
		["Treasure Goblin Chance"] = "Chance de Treasure Goblin",
		["Last Ember: once every 10 minutes a hit that would kill you leaves you at 1 health."] =
			"Last Ember: a cada 10 minutos, um golpe que mataria você o deixa com 1 de vida.",
		["Wayfarer's Rest: out of combat you recover 1% health and mana every 2 seconds."] =
			"Wayfarer's Rest: fora de combate você recupera vida e mana: 1% a cada 2 segundos.",
		["Hoard Sense: +15% Treasure Goblin Chance."] = "Hoard Sense: Treasure Goblin Chance +15%.",
		["Harvester: the Life on Kill of your charms also restores half as much mana."] =
			"Harvester: a Vida ao Abater dos seus charms também restaura metade disso em mana.",
		-- Pets, loot filter, loadouts, bounty
		["Your pet waits for you outside the protection zone."] = "Seu pet espera por você fora da zona de proteção.",
		["Pets are not allowed here; yours waits until you leave."] = "Pets não são permitidos aqui; o seu espera até você sair.",
		["Your pet stays back while you have other summons."] = "Seu pet fica para trás enquanto você tem outras invocações.",
		["Give a name."] = "Dê um nome.",
		["That name belongs to a creature of this world. Pick another one."] = "Esse nome pertence a uma criatura deste mundo. Escolha outro.",
		["You do not own that pet."] = "Você não possui esse pet.",
		["Pets are not allowed here (%s)."] = "Pets não são permitidos aqui (%s).",
		["Pets are not allowed here."] = "Pets não são permitidos aqui.",
		["Your pet is still recovering from your death: %d s."] = "Seu pet ainda está se recuperando da sua morte: %d s.",
		["Wait %d s before calling a pet again."] = "Espere %d s antes de chamar um pet de novo.",
		["Unknown pet."] = "Pet desconhecido.",
		["Could not save the pet. Try again."] = "Não foi possível salvar o pet. Tente de novo.",
		["Call it in Hero > Pets."] = "Chame-o em Personagem > Pets.",
		["Wait %d s before renaming again."] = "Espere %d s antes de renomear de novo.",
		["Pets are not allowed in %s; yours waits until you leave."] = "Pets não são permitidos em %s; o seu espera até você sair.",
		["Your pet is now called %s."] = "Seu pet agora se chama %s.",
		["Pets open at level %d."] = "Os pets abrem no nível %d.",
		["this place"] = "este lugar",
		["the arena"] = "a arena",
		["the siege"] = "o cerco",
		["a PvP zone"] = "uma zona PvP",
		["a rift"] = "uma Rift",
		["the world boss arena"] = "a arena do chefe de mundo",
		["a dungeon"] = "uma dungeon",
		["Show all"] = "Mostrar tudo",
		-- Lean loot chain (O869: lootfilter_core.lua presets, lootfilter.lua autoloot and the filter code)
		["Leveling"] = "Evolução",
		["Endgame"] = "Fim de jogo",
		["Basics and gear up to Magic are looted, junk and Common gear sold, Rare and better fly."] =
			"Básicos e equipamento até Mágico vão para a mochila, sucata e equipamento Comum são vendidos, Raro e melhor voam.",
		["Rare+ glows; basics looted, junk and gear up to Magic sold for gold, Rare and better fly."] =
			"Raro+ brilha; básicos vão para a mochila, sucata e equipamento até Mágico são vendidos por ouro, Raro e melhor voam.",
		["Legendary+ glows; basics looted, junk and gear up to Magic hidden, Rare and better fly."] =
			"Lendário+ brilha; básicos vão para a mochila, sucata e equipamento até Mágico ficam ocultos, Raro e melhor voam.",
		["Only gold is taken: everything else is shown in the bag, Rare and better fly."] =
			"Só o ouro é recolhido: todo o resto aparece na sacola, Raro e melhor voam.",
		["Autoloot: %s."] = "Autoloot: %s.",
		["Some loot stayed on the corpse. Open it to take it, or choose what to pick up in Hunt > Loot > Loot Filter."] =
			"Sobrou saque no corpo. Abra-o para pegar, ou escolha o que recolher em Caça > Saque > Loot Filter.",
		["Autoloot: no room or capacity, left in the loot bag."] = "Autoloot: sem espaço ou capacidade, ficou na sacola de loot.",
		["That is not a loot filter code."] = "Isso não é um código de Loot Filter.",
		["That loot filter code is damaged."] = "Esse código de Loot Filter está danificado.",
		["Loot filter code imported."] = "Código de Loot Filter importado.",
		["Crafting materials, gems, keys"] = "Materiais de criação, gemas, chaves",
		["Other loot"] = "Outro loot",
		["Common gear"] = "Equipamento Comum",
		["Uncommon gear"] = "Equipamento incomum",
		["Magic gear"] = "Equipamento Mágico",
		["Rare gear"] = "Equipamento Raro",
		["Magic+ glows, nothing is dimmed, autoloot as on your list."] = "Mágico+ brilha, nada é escurecido, autoloot como na sua lista.",
		["Rare+ glows, Common and plain gear dimmed; Rarity Autoloot picks up Rare."] = "Raro+ brilha, Comum e equipamento simples escurecidos; o Autoloot de Raridade pega Raro.",
		["Legendary+ glows, gear below Rare dimmed, supplies and other dimmed; Rarity Autoloot: nothing below Rare, picks up Rare."] = "Lendário+ brilha, equipamento abaixo de Raro, suprimentos e o resto escurecidos; Autoloot de Raridade: nada abaixo de Raro, pega Raro.",
		["Unique drop: %s"] = "Drop único: %s",
		["Rare drop: %s"] = "Drop raro: %s",
		["Unique drop: "] = "Drop único: ",
		["Rare drop: "] = "Drop raro: ",
		["Legendary powers"] = "Poderes lendários",
		["Rarity glow"] = "Brilho de raridade",
		["Modifier tier"] = "Nível de modificador",
		["Uniques"] = "Únicos",
		["Orbs"] = "Orbes",
		["That loot is gone."] = "Esse loot sumiu.",
		["Pick the loot up before you trade it."] = "Pegue o loot do chão antes de trocar.",
		["The item in that slot changed. Look at its price and try again."] =
			"O item desse espaço mudou. Confira o preço dele e tente de novo.",
		["That item is not in this corpse."] = "Esse item não está neste corpo.",
		["You are not the owner."] = "Você não é o dono.",
		["The corpse is too far away."] = "O corpo está longe demais.",
		["Already looted."] = "Já saqueado.",
		["Sorry, not possible."] = "Desculpe, não é possível.",
		["That loot belongs to someone else."] = "Esse loot é de outra pessoa.",
		["That loot belongs to someone else for %d more seconds."] = "Esse loot é de outra pessoa por mais %d segundos.",
		["Nothing of yours to pick up here."] = "Nada seu para pegar por aqui.",
		["Picked up %d, %d did not fit."] = "Pegou %d, %d não couberam.",
		["You picked up 1 item."] = "Você pegou 1 item.",
		["You picked up %d items."] = "Você pegou %d itens.",
		["You do not have enough capacity or room."] = "Você não tem capacidade ou espaço suficiente.",
		["Refunded for free: %s."] = "Devolvido de graça: %s.",
		["%d node that left the tree"] = "%d nó que saiu da árvore",
		["%d nodes that left the tree"] = "%d nós que saíram da árvore",
		["%d node that no longer connects (the tree changed)"] = "%d nó que não se conecta mais (a árvore mudou)",
		["%d nodes that no longer connect (the tree changed)"] = "%d nós que não se conectam mais (a árvore mudou)",
		["%d node your class cannot hold"] = "%d nó que a sua classe não pode ter",
		["%d nodes your class cannot hold"] = "%d nós que a sua classe não pode ter",
		["%d node over your passive points"] = "%d nó acima dos seus pontos passivos",
		["%d nodes over your passive points"] = "%d nós acima dos seus pontos passivos",
		["%d Paragon point over what you own"] = "%d ponto de Paragon acima do que você tem",
		["%d Paragon points over what you own"] = "%d pontos de Paragon acima do que você tem",
		["No room in your backpack for %s: it stays equipped."] = "Sem espaço na mochila para %s: continua equipado.",
		["When loaded: %s"] = "Ao carregar: %s",
		["Saved as %s."] = "Salvo como %s.",
		["Loadout %s is active: %d passive nodes, %d support runes, %d item equipped."] = "O loadout %s está ativo: %d nós passivos, %d runas de suporte, %d item equipado.",
		["Loadout %s is active: %d passive nodes, %d support runes, %d items equipped."] = "O loadout %s está ativo: %d nós passivos, %d runas de suporte, %d itens equipados.",
		["Switching loadout"] = "Trocando de loadout",
		["Saved %s: %d passive nodes, %d Paragon points, %d item in the set."] = "%s salvo: %d nós passivos, %d pontos de Paragon, %d item no conjunto.",
		["Saved %s: %d passive nodes, %d Paragon points, %d items in the set."] = "%s salvo: %d nós passivos, %d pontos de Paragon, %d itens no conjunto.",
		["Support runes stay with the loadout they are socketed in: this copy keeps its own."] = "Runas de suporte ficam com o loadout em que estão encaixadas: esta cópia mantém as suas.",
		["This loadout is now active: your current build is saved in it."] = "Este loadout agora está ativo: sua build atual foi salva nele.",
		["Renamed to %s."] = "Renomeado para %s.",
		["Loadout %s deleted.%s"] = "Loadout %s apagado.%s",
		-- a build of the Auto build list into a loadout slot (loadouts.lua saveBuild, O448)
		["That loadout is active: it holds your live build. Pick another slot."] = "Esse loadout está ativo: ele guarda a sua build atual. Escolha outro slot.",
		["Slot %d already holds %s. Confirm to replace its passive tree."] = "O slot %d já guarda %s. Confirme para trocar a árvore passiva dele.",
		["Saved %s in loadout slot %d: %d passive nodes. The gear, runes and Paragon of the slot stay as they were. Your live tree did not change."] = "%s salvo no slot de loadout %d: %d nós passivos. O equipamento, as runas e o Paragon do slot continuam como estavam. Sua árvore atual não mudou.",
		["You have no passive points to spend yet."] = "Você ainda não tem pontos passivos para gastar.",
		["Loadouts are not available right now."] = "Os loadouts não estão disponíveis agora.",
		["The build could not be saved. Try again later."] = "Não foi possível salvar a build. Tente de novo mais tarde.",
		["That loadout slot does not exist."] = "Esse slot de loadout não existe.",
		["That slot is locked: you have %d loadout slots (one more at level %d)."] = "Esse slot está bloqueado: você tem %d slots de loadout (mais um no nível %d).",
		["That slot is locked."] = "Esse slot está bloqueado.",
		["Loadouts open at level %d."] = "Os loadouts abrem no nível %d.",
		[" Your current build stays as it is."] = " Sua build atual continua como está.",
		["You can hold at most %d contracts at once."] = "Você pode ter no máximo %d contratos ao mesmo tempo.",
		["Bounty completed: %s (%d/%d).%s"] = "Bounty concluída: %s (%d/%d).%s",
		["Bounty halfway: %s %d/%d."] = "Bounty na metade: %s %d/%d.",
		["%s reached level %d."] = "%s chegou ao nível %d.",
		[" New ability: %s."] = " Nova habilidade: %s.",
		["%d support rune of spells that left the game returns to you when loaded."] = "%d runa de suporte de magias que saíram do jogo volta para você ao carregar.",
		["%d support rune of spells that left the game is back to you."] = "%d runa de suporte de magias que saíram do jogo voltou para você.",
		["%d support runes of spells that left the game are back to you."] = "%d runas de suporte de magias que saíram do jogo voltaram para você.",
		["%d support runes of spells that left the game return to you when loaded."] = "%d runas de suporte de magias que saíram do jogo voltam para você ao carregar.",
		["Hunter"] = "Caçador",
		["Strict"] = "Rigoroso",
		-- Raid (raid.lua, raid_core.lua, raid_config.lua)
		["Sundering Blows: every hit stacks Sundered on the tank (+%d%% damage taken each, %d s). At %d stacks the boss turns to the next tank in melee range; with nobody there it brings down Crushing Verdict (%s of max health and more with the stacks)."] = "Golpes Cindidores: cada golpe acumula Rachado no tank (+%d%% de dano recebido cada, %d s). Com %d acúmulos o chefe se vira para o próximo tank no corpo a corpo; sem ninguém lá, ele desfere o Veredito Esmagador (%s da vida máxima, e mais com os acúmulos).",
		["Frontal Cleave: a cone %d sqm long in front of the boss, every %d s. Everyone in it but the tank takes %s of max health. Stand beside or behind."] = "Golpe Frontal: um cone de %d sqm à frente do chefe, a cada %d s. Todos nele, menos o tank, recebem %s da vida máxima. Fique ao lado ou atrás.",
		["Rear Sweep: a cone %d sqm long behind the boss, every %d s, %s of max health. Never stand behind it."] = "Varredura Traseira: um cone de %d sqm atrás do chefe, a cada %d s, %s da vida máxima. Nunca fique atrás dele.",
		["Ember Brand: circles fall near players (one more per %d raiders). Each circle's %s of max health is split among those inside; fewer than %d inside (+1 per %d raiders over %d) and everyone else takes %s."] = "Marca de Brasa: círculos caem perto dos jogadores (um a mais a cada %d raiders). Os %s da vida máxima de cada círculo são divididos entre quem está dentro; com menos de %d dentro (+1 a cada %d raiders acima de %d), todos os outros recebem %s.",
		["%s: adds every %d s; each one alive makes the boss take %d%% less damage (up to %d%%) and heals it %d%% every 5 s. Kill them first."] = "%s: reforços a cada %d s; cada um vivo faz o chefe receber %d%% menos dano (até %d%%) e o cura em %d%% a cada 5 s. Mate-os primeiro.",
		["Bone Bloom: a circle opens under every player; %s of max health to anyone still on one. Step out, and not onto someone else's."] = "Flor de Ossos: um círculo se abre sob cada jogador; %s da vida máxima para quem ainda estiver em um. Saia dele, e não vá para o de outro.",
		["%s: effigies rise every %d s; each puts a Hexed stack on everyone every %d s (%s of max health per stack). Not killed within %d s they detonate for %s on everyone."] = "%s: efígies surgem a cada %d s; cada uma põe um acúmulo de Hexado em todos a cada %d s (%s da vida máxima por acúmulo). Se não forem mortas em %d s, detonam causando %s em todos.",
		["Withering Hex: a curse on random players. Lift it within %d s (a cure curse spell, or use the Font of Ash in a corner) or it bursts for %s on everyone within %d sqm of them."] = "Maldição Murchadora: uma maldição em jogadores aleatórios. Remova-a em %d s (uma magia de curar maldição, ou use a Fonte de Cinzas em um canto) ou ela explode causando %s em todos a até %d sqm.",
		["Adds"] = "Reforços",
		["Hexed"] = "Hexado",
		["Withering Hex"] = "Maldição Murchadora",
		["Each living effigy adds a stack; %d%% of your health per stack every %d s."] = "Cada efígie viva soma um acúmulo; %d%% da sua vida por acúmulo a cada %d s.",
		["Lift it (cure curse or the Font of Ash) before it bursts on everyone near you."] = "Remova-a (curar maldição ou a Fonte de Cinzas) antes que exploda em todos perto de você.",
		["Ember Brand overflows: only %d of %d soaked!"] = "A Marca de Brasa transborda: só %d de %d absorveram!",
		["You left %s."] = "Você saiu de %s.",
		["The Sepulchre opens for a party of %d to %d (within %d sqm). You have %d."] = "O Sepulcro abre para um grupo de %d a %d (a até %d sqm). Você tem %d.",
		["The vendor's forge is cold (crafting is not loaded)."] = "A forja do vendedor está fria (o artesanato não está carregado).",
		["That is not for sale this week."] = "Isso não está à venda esta semana.",
		["Visit the vendor from a protection zone (or inside the raid)."] = "Visite o vendedor numa zona de proteção (ou dentro da raid).",
		["You bought that as often as you may this week."] = "Você já comprou isso o máximo permitido nesta semana.",
		["You need %d Sepulchre Marks."] = "Você precisa de %d Marcas do Sepulcro.",
		["Your marks could not be spent."] = "Suas marcas não puderam ser gastas.",
		["You bought %s for %d marks."] = "Você comprou %s por %d marcas.",
		["Bought at the Sepulchre vendor"] = "Comprado no vendedor do Sepulcro",
		["You need %d Conquest Tokens."] = "Você precisa de %d Conquest Tokens.",
		["Your Conquest Tokens could not be spent."] = "Seus Conquest Tokens não puderam ser gastos.",
		["You bought %s for %d Conquest Tokens."] = "Você comprou %s por %d Conquest Tokens.",
		["%d Conquest Tokens"] = "%d Conquest Tokens",
		["Not in the middle of a boss fight."] = "Não no meio de uma luta de chefe.",
		["The warden of the first gate still keeps his watch. His flail has broken every shield brought here."] = "O guardião do primeiro portão ainda mantém sua vigília. Seu mangual quebrou todo escudo trazido até aqui.",
		["2 tanks (swap at 4 stacks), healers 1 per 5, the rest damage behind him."] = "2 tanks (troque com 4 acúmulos), 1 curandeiro a cada 5, o resto de dano atrás dele.",
		["She sang the dead to sleep, until the sleep turned to ash. Her acolytes still answer her."] = "Ela cantou os mortos para dormir, até que o sono virou cinza. Suas acólitas ainda lhe respondem.",
		["1 tank, 2 soak groups of 3 or more, ranged on the acolytes first."] = "1 tank, 2 grupos de absorção com 3 ou mais, à distância nas acólitas primeiro.",
		["A thousand graves were emptied to build it. It does not know which way it faces."] = "Mil túmulos foram esvaziados para construí-lo. Ele não sabe para que lado está virado.",
		["1 tank in front, nobody behind it, everyone spread for the bone blooms."] = "1 tank na frente, ninguém atrás, todos espalhados por causa das flores de ossos.",
		["Its effigies watch from every wall. Each one it raises is a curse waiting to be spoken."] = "Suas efígies vigiam de todas as paredes. Cada uma que ele ergue é uma maldição esperando para ser dita.",
		["1 tank, a kill team for the effigies, healers or a Templar ready to lift the hex (or the Font of Ash)."] = "1 tank, um time para matar as efígies, curandeiros ou um Templário pronto para remover a maldição (ou a Fonte de Cinzas).",
		["The Sepulchre was built to keep him in. He has been waiting for someone to open the last door."] = "O Sepulcro foi construído para mantê-lo preso. Ele esperava que alguém abrisse a última porta.",
		["2 tanks, 2 soak groups, an effigy team, a dispeller; everything you learned on the way down."] = "2 tanks, 2 grupos de absorção, um time das efígies, alguém para dissipar; tudo o que você aprendeu na descida.",
		["The Watch"] = "A Vigília",
		["Last Watch"] = "Última Vigília",
		["The Ash Choir"] = "O Coro de Cinzas",
		["Requiem"] = "Réquiem",
		["Grinding Bones"] = "Ossos Rangentes",
		["Shattering"] = "Estilhaço",
		["The Effigies"] = "As Efígies",
		["Hexfall"] = "Queda da Maldição",
		["The Throne"] = "O Trono",
		["Court of Ash"] = "Corte de Cinzas",
		["The Last Sovereign"] = "O Último Soberano",
		["You are not part of this raid: you were sent to your temple."] = "Você não faz parte desta raid: foi enviado ao seu templo.",
		-- The Weekly Chest and the group nudge (weeklychest.lua, groupnudge.lua; O261)
		["Weekly Chest"] = "Baú Semanal",
		["Weekly Chest: %d of %d activities done this week."] = "Baú Semanal: %d de %d atividades feitas nesta semana.",
		["The Weekly Chest opens: %s"] = "O Baú Semanal se abre: %s",
		["Bonus roll for every activity of the week: %s"] = "Sorteio bônus por todas as atividades da semana: %s",
		["1 player looks for a group for %s."] = "1 jogador procura um grupo para %s.",
		["%d players look for a group for %s."] = "%d jogadores procuram um grupo para %s.",
		-- O260: the first unique, the drop feed, the personal records
		["Something heavy and old lies in the corpse: %s. It is yours."] = "Algo pesado e antigo jaz no corpo: %s. É seu.",
		["%s (Lv %d) found %s!"] = "%s (Nv %d) encontrou %s!",
		-- O467: a unique explains itself (unique_passives_core.lua C.fitText: the line under the passive of a unique's
		-- tooltip; unique_intro_config.lua: the one-time line at the first unique)
		["Works for your class."] = "Funciona para a sua classe.",
		["Works for every class."] = "Funciona para todas as classes.",
		["Cannot use: not for your class."] = "Não pode usar: não é para a sua classe.",
		["Active."] = "Ativo.",
		["Asleep: %s is stronger."] = "Inativo: %s é mais forte.",
		["Asleep: only %d unique powers work at once."] = "Inativo: só %d poderes únicos funcionam ao mesmo tempo.",
		["A unique is a named item with fixed stats and one power of its own. Right-click it and choose Open in Codex to see what it does."] =
			"Um único é um item com nome, atributos fixos e um poder próprio. Clique com o botão direito e escolha Abrir no Codex para ver o que ele faz.",
		["Nobody can speak in the Drops channel."] = "Ninguém pode falar no canal Drops.",
		["New record: %s: %s (was %s)"] = "Novo recorde: %s: %s (era %s)",
		["Best Drop Rarity"] = "Melhor raridade de drop",
		["Best Drop Value"] = "Melhor valor de drop",
		["Best drop: rarity"] = "Melhor drop: raridade",
		["Best drop: value"] = "Melhor drop: valor",
		["Highest Tower floor"] = "Maior andar da Torre",
		["Highest rift tier"] = "Maior nível de Rift",
		["Fastest: %s"] = "Mais rápido: %s",
		-- O262: guild log rows and bench history lines (guild_core.lua C.logLine / C.logText, salvage_core.lua K.historyRow):
		-- stored in English, told in the reader's language when shown
		["%s %s put in %d x %s"] = "%s %s colocou %d x %s",
		["%s %s took out %d x %s"] = "%s %s retirou %d x %s",
		["%s %s deposited %s gold"] = "%s %s depositou %s de ouro",
		["%s %s withdrew %s gold"] = "%s %s sacou %s de ouro",
		["Guild"] = "Guild",
		["Guild bank"] = "Banco da guild",
		["guild bank"] = "banco da guild",
		["own gold"] = "ouro próprio",
		["declined"] = "recusada",
		["cancelled"] = "cancelada",
		["level %d -> %d"] = "nível %d -> %d",
		["deposit failed, gold returned to the bank balance"] = "o depósito falhou, o ouro voltou ao saldo do banco",
		["hall purchase failed"] = "a compra do hall falhou",
		["rent payment failed"] = "o pagamento do aluguel falhou",
		["%s purchase failed"] = "a compra de %s falhou",
		["bought the guild hall (slot %d, %s)"] = "comprou o hall da guild (vaga %d, %s)",
		["%s tier %d"] = "%s nível %d",
		["rent paid until %s"] = "aluguel pago até %s",
		["staff set the rent to %s"] = "a staff ajustou o aluguel para %s",
		["fed the Summoning Stone %d embers"] = "alimentou a Summoning Stone com %d embers",
		["fed the Summoning Stone %d x %s (%d embers)"] = "alimentou a Summoning Stone com %d x %s (%d embers)",
		["stake of the war offer to %s (held)"] = "aposta da oferta de guerra a %s (retida)",
		["war stake returned (offer %s)"] = "aposta da guerra devolvida (oferta %s)",
		["stake of the war with %s (held)"] = "aposta da guerra com %s (retida)",
		["war with %s: stake returned (draw)"] = "guerra com %s: aposta devolvida (empate)",
		["war with %s: both stakes won, minus the fee"] = "guerra com %s: as duas apostas ganhas, menos a taxa",
		["Salvage"] = "Desmontar",
		["Lock"] = "Trava",
		["Shards"] = "Fragmentos",
		["Recycle"] = "Reciclar",
		["Item locked"] = "Item trancado",
		["Item unlocked"] = "Item destrancado",
		-- More player texts (O147): exchange, arena, battleground, descent
		[" %s stays on the book."] =
			" %s fica no livro de ordens.",
		[" (fee %s gold)"] =
			" (taxa de %s de ouro)",
		[" (first win of the day)"] =
			" (primeira vitória do dia)",
		[" (first win of the week)"] =
			" (primeira vitória da semana)",
		[" (stopped by the staff, not rated)"] =
			" (encerrada pela equipe, sem pontuação)",
		[" (time ran out: remaining health decided)"] =
			" (o tempo acabou: a vida restante decidiu)",
		[" (time)"] =
			" (tempo)",
		[" Fee: %s gold."] =
			" Taxa: %s de ouro.",
		[" Rating %d -> %d (%s%d)."] =
			" Rating %d -> %d (%s%d).",
		[" Reward: %s%s."] =
			" Recompensa: %s%s.",
		[" The order is filled."] =
			" A ordem foi preenchida.",
		[" The order is filled; %s left over come back to you."] =
			" A ordem foi preenchida; %s que sobraram voltam para você.",
		[" Traded at once: %s for %s%s."] =
			" Negociado na hora: %s por %s%s.",
		["%s is out of the Descent."] =
			"%s saiu da Descent.",
		["%s rises from the embers!"] =
			"%s ressurge das brasas!",
		["+%s gold in your bank"] =
			"+%s de ouro no seu banco",
		["+%s in your inbox"] =
			"+%s na sua caixa de entrada",
		["Arena %s: %s%s. Rating %d -> %d (%s%d).%s"] =
			"Arena %s: %s%s. Rating %d -> %d (%s%d).%s",
		["Battleground%s: %s (%d - %d). Honor +%d%s.%s"] =
			"Battleground%s: %s (%d - %d). Honra +%d%s.%s",
		["Bought: %s for %d honor."] =
			"Comprado: %s por %d de honra.",
		["Cosmetics are not available on this server."] =
			"Cosméticos não estão disponíveis neste servidor.",
		["Market sales"] =
			"Vendas no mercado",
		["Order cancelled: %s come back to you."] =
			"Ordem cancelada: %s voltam para você.",
		["Order cancelled: %s comes back to you."] =
			"Ordem cancelada: %s volta para você.",
		["Order placed: %s for at least %s."] =
			"Ordem criada: %s por no mínimo %s.",
		["Room %d of %d cleared. Choose a boon."] =
			"Sala %d de %d concluída. Escolha uma bênção.",
		["Room %d of %d: a Shrine. Use the altar: %d%% of your health for a boon. Step into the gate (or press Continue) to go on."] =
			"Sala %d de %d: um Santuário. Use o altar: %d%% da sua vida por uma bênção. Entre no portão (ou clique em Continuar) para seguir.",
		["Room %d of %d: the Merchant. Use the stand to spend your embers. Step into the gate (or press Continue) to go on."] =
			"Sala %d de %d: o Mercador. Use a banca para gastar suas brasas. Entre no portão (ou clique em Continuar) para seguir.",
		["Room %d of %d: the last hall."] =
			"Sala %d de %d: o último salão.",
		["While you were away"] =
			"Enquanto você esteve fora",
		["your Orb Exchange orders traded: %s"] =
			"suas ordens da Orb Exchange foram negociadas: %s",
		["your order %d expired (%s of %s traded)."] =
			"sua ordem %d expirou (%s de %s negociados).",
		["your order %d traded %s for %s."] =
			"sua ordem %d negociou %s por %s.",
		["your orders traded: %s"] =
			"suas ordens foram negociadas: %s",
		["your partner"] =
			"seu parceiro",
		["%s left the battleground (%s)."] =
			"%s saiu do battleground (%s).",
		["logged out"] =
			"saiu do jogo",
		["left the field"] =
			"deixou o campo",
		["lost connection"] =
			"perdeu a conexão",
		["inactive"] =
			"inativo",
		["left"] =
			"saiu",
		-- Classes: ascension, migration, class locks, bow refund (O147 round 5)
		["Your vocation has no ascension."] =
			"Sua vocação não tem ascensão.",
		["You already are of that class. Your free switch (to %s) stays."] =
			"Você já é dessa classe. Sua troca grátis (para %s) continua valendo.",
		["You may switch once, for free, to %s (System > Services)."] =
			"Você pode trocar uma vez, de graça, para %s (Sistema > Serviços).",
		["You have already ascended. Only the store's Vocation Change can change that."] =
			"Você já ascendeu. Só o Vocation Change da loja pode mudar isso.",
		["Choose your ascension: %s. The choice is final."] =
			"Escolha sua ascensão: %s. A escolha é definitiva.",
		["You need level %d to ascend."] =
			"Você precisa do nível %d para ascender.",
		["Ascend in a protection zone (a temple or a depot)."] =
			"Ascenda em uma zona de proteção (um templo ou um depot).",
		["The classes were reworked: your %s is now %s."] =
			"As classes foram refeitas: seu %s agora é %s.",
		[" Your passive tree was reset for free; allocate your points again."] =
			" Sua árvore passiva foi reiniciada de graça; distribua seus pontos de novo.",
		[" You may switch to the other ascended class once, for free (%s): System > Services, in a protection zone."] =
			" Você pode trocar para a outra classe ascendida uma vez, de graça (%s): Sistema > Serviços, em uma zona de proteção.",
		[" From level %d choose your ascended class at the Ascendant Oracle: %s."] =
			" A partir do nível %d escolha sua classe ascendida no Ascendant Oracle: %s.",
		["Bows and crossbows need no ammunition any more: %d arrow and bolt left your belongings and %d gold went to your bank account."] =
			"Arcos e bestas não precisam mais de munição: %d flecha e virote saíram dos seus pertences e %d de ouro foram para a sua conta bancária.",
		["Bows and crossbows need no ammunition any more: %d arrows and bolts left your belongings and %d gold went to your bank account."] =
			"Arcos e bestas não precisam mais de munição: %d flechas e virotes saíram dos seus pertences e %d de ouro foram para a sua conta bancária.",
		["buy the %s unlock in the store (Classes, %d Chaos Coins)"] =
			"compre o desbloqueio de %s na loja (Classes, %d Chaos Coins)",
		["reach level %d with any character of your account"] =
			"chegue ao nível %d com qualquer personagem da sua conta",
		["finish its quest"] =
			"conclua a quest dela",
		["earn the achievement %s"] =
			"ganhe a conquista %s",
		["earn %d achievement points on your account"] =
			"ganhe %d pontos de conquista na sua conta",
		["earn achievements"] =
			"ganhe conquistas",
		[", or "] =
			", ou ",
		["This class is locked on this account."] =
			"Esta classe está bloqueada nesta conta.",
		[" To play it, %s."] =
			" Para jogar com ela, %s.",
		["The %s is locked on this account.%s"] =
			"A classe %s está bloqueada nesta conta.%s",
		[" Until then this character stays in its temple: it cannot attack and gains no experience or skills. Every other character of your account plays as usual."] =
			" Até lá este personagem fica no templo: não pode atacar e não ganha experiência nem skills. Os outros personagens da sua conta jogam normalmente.",
		[" You will be logged out."] =
			" Você será desconectado.",
		["Could not save the unlock. Try again."] =
			"Não foi possível salvar o desbloqueio. Tente de novo.",
		["Could not remove the unlock."] =
			"Não foi possível remover o desbloqueio.",
		["Every character of your account can now become %s (and its ascended classes)."] =
			"Todos os personagens da sua conta já podem se tornar %s (e as classes ascendidas dela).",
		-- Refusals and lines of party frames, inspect, respec, paragon, atlas, arena, battleground, descent, gamble, hideout, pets, pocket boss, town portal, professions (O147 round 5)
		["Only the party leader can remove a member."] =
			"Só o líder do grupo pode remover um membro.",
		["You cannot remove yourself: leave the party instead."] =
			"Você não pode se remover: saia do grupo.",
		["Only the party leader can pass the leadership."] =
			"Só o líder do grupo pode passar a liderança.",
		["You are the leader already."] =
			"Você já é o líder.",
		["Type the name of the player to invite."] =
			"Digite o nome do jogador a convidar.",
		["Only the party leader can invite."] =
			"Só o líder do grupo pode convidar.",
		["You cannot invite yourself."] =
			"Você não pode se convidar.",
		["There is no player called %s online."] =
			"Não há nenhum jogador chamado %s online.",
		["%s is already in a party."] =
			"%s já está em um grupo.",
		["%s is already invited."] =
			"%s já foi convidado.",
		["%s was invited to your party."] =
			"%s foi convidado para o seu grupo.",
		["No player of that name is online."] =
			"Nenhum jogador com esse nome está online.",
		["%s does not allow others to inspect them."] =
			"%s não permite que outros o inspecionem.",
		["%s is too far away to inspect."] =
			"%s está longe demais para ser inspecionado.",
		["You are inspecting too fast. Wait a moment."] =
			"Você está inspecionando rápido demais. Espere um momento.",
		["You cannot inspect that player."] =
			"Você não pode inspecionar esse jogador.",
		["Enter the name of a player."] =
			"Digite o nome de um jogador.",
		["You need %s gold coins (carried or in the bank) to reset your passive tree."] =
			"Você precisa de %s moedas de ouro (na mochila ou no banco) para resetar sua árvore passiva.",
		["Your passive tree was reset for %s gold coins."] =
			"Sua árvore passiva foi resetada por %s moedas de ouro.",
		["Your passive tree was reset for free (%s)."] =
			"Sua árvore passiva foi resetada de graça (%s).",
		["You need %s gold coins (carried or in the bank) to reset your Paragon points."] =
			"Você precisa de %s moedas de ouro (na mochila ou no banco) para resetar seus pontos de Paragon.",
		["You need %d gold coins (carried or in the bank) to reset your Paragon points."] =
			"Você precisa de %d moedas de ouro (na mochila ou no banco) para resetar seus pontos de Paragon.",
		["Your Paragon points were reset for %s gold coins."] =
			"Seus pontos de Paragon foram resetados por %s moedas de ouro.",
		["Your Paragon points were reset for %d gold coins."] =
			"Seus pontos de Paragon foram resetados por %d moedas de ouro.",
		["Your Paragon points were reset for free (%s)."] =
			"Seus pontos de Paragon foram resetados de graça (%s).",
		["You need %s gold coins (carried or in the bank) to refund a node."] =
			"Você precisa de %s moedas de ouro (na mochila ou no banco) para devolver um nó.",
		["That node is not allocated."] =
			"Esse nó não está alocado.",
		["Other allocated nodes depend on that node: refund the nodes further out first."] =
			"Outros nós alocados dependem desse nó: devolva primeiro os nós mais distantes.",
		["The Paragon track unlocks at level %d."] =
			"A trilha Paragon é liberada no nível %d.",
		["Unknown Paragon mastery in request."] =
			"Maestria Paragon desconhecida no pedido.",
		["That mastery cannot take that many ranks."] =
			"Essa maestria não aceita tantos ranks.",
		["You do not own enough Paragon points for that."] =
			"Você não tem pontos de Paragon suficientes para isso.",
		["Unknown Paragon stat in request."] =
			"Atributo Paragon desconhecido no pedido.",
		["Paragon points can only be taken back with a reset."] =
			"Pontos de Paragon só podem ser devolvidos com um reset.",
		["You do not own enough Paragon points for that allocation."] =
			"Você não tem pontos de Paragon suficientes para essa distribuição.",
		["You do not have that many free passive points."] =
			"Você não tem tantos pontos passivos livres.",
		["A saved mastery changes its effect with Change effect (a priced respec), not with a plan."] =
			"Uma maestria salva muda de efeito com Change effect (um respec pago), não com um plano.",
		["The orbs could not be taken."] =
			"Não foi possível pegar os orbes.",
		["You need %d gold (carried or in the bank)."] =
			"Você precisa de %d de ouro (na mochila ou no banco).",
		["That node does not exist."] =
			"Esse nó não existe.",
		["You hold that node already."] =
			"Você já tem esse nó.",
		["Not enough atlas points: seal new rifts to earn more."] =
			"Pontos de atlas insuficientes: sele novos rifts para ganhar mais.",
		["Not enough atlas points: complete new maps to earn more."] =
			"Pontos de atlas insuficientes: complete novos mapas para ganhar mais.",
		["You can hold only one keystone. Refund the other first."] =
			"Você só pode ter uma keystone. Devolva a outra primeiro.",
		["That node is not connected to your atlas."] =
			"Esse nó não está ligado ao seu atlas.",
		["You do not hold that node."] =
			"Você não tem esse nó.",
		["Other nodes depend on that one: refund them first."] =
			"Outros nós dependem desse: devolva-os primeiro.",
		["Your atlas is empty."] =
			"Seu atlas está vazio.",
		["You need level %d to fight in the arena."] =
			"Você precisa do nível %d para lutar na arena.",
		["You are already in an arena match."] =
			"Você já está em uma partida da arena.",
		["You are already in the arena queue (leave it in the Arena window)."] =
			"Você já está na fila da arena (saia dela na janela Arena).",
		["You cannot fight in the arena while another character from your connection is online."] =
			"Você não pode lutar na arena enquanto outro personagem da sua conexão estiver online.",
		["You cannot queue for the arena while in combat."] =
			"Você não pode entrar na fila da arena em combate.",
		["You can only queue for the arena in a protection zone."] =
			"Você só pode entrar na fila da arena em uma zona de proteção.",
		["Arena: the match was stopped by the staff and is not rated."] =
			"Arena: a partida foi encerrada pela equipe e não vale pontos.",
		["The battleground is closed."] =
			"O campo de batalha está fechado.",
		["You need level %d for the battleground."] =
			"Você precisa do nível %d para o campo de batalha.",
		["You are already in a battleground match."] =
			"Você já está em uma partida do campo de batalha.",
		["You are already in the battleground queue."] =
			"Você já está na fila do campo de batalha.",
		["Deserter: you left a battleground early and cannot queue for %d more minute(s)."] =
			"Desertor: você saiu cedo de um campo de batalha e não pode entrar na fila por mais %d minuto(s).",
		["You cannot join the battleground while another character from your connection is online."] =
			"Você não pode entrar no campo de batalha enquanto outro personagem da sua conexão estiver online.",
		["You cannot queue for the battleground while in combat."] =
			"Você não pode entrar na fila do campo de batalha em combate.",
		["You can only queue for the battleground in a protection zone."] =
			"Você só pode entrar na fila do campo de batalha em uma zona de proteção.",
		["Only the party leader can queue the party for the battleground."] =
			"Só o líder do grupo pode colocar o grupo na fila do campo de batalha.",
		["A party of at most %d players can queue together."] =
			"Um grupo de no máximo %d jogadores pode entrar na fila junto.",
		["Battleground: the match was stopped by the staff and is not rated."] =
			"Campo de batalha: a partida foi encerrada pela equipe e não vale pontos.",
		["The %s took the %s!"] =
			"O time %s tomou o %s!",
		["The %s lost the %s."] =
			"O time %s perdeu o %s.",
		["You are not playing on this battlefield: you were sent to your temple."] =
			"Você não está jogando neste campo: foi levado ao seu templo.",
		["The wells are open: take the braziers!"] =
			"Os poços estão abertos: tomem os braseiros!",
		["Your account owns it already."] =
			"Sua conta já tem isso.",
		["You need %d honor (you have %d)."] =
			"Você precisa de %d de honra (você tem %d).",
		["The sigil could not be made."] =
			"Não foi possível criar o sigilo.",
		["You forged an %s.%s"] =
			"Você forjou um %s.%s",
		["The next door opens..."] =
			"A próxima porta se abre...",
		["The embers will not rise here: your descent ends."] =
			"As brasas não sobem aqui: sua descida termina.",
		["Room %d of %d: %s (%s), %d wave."] =
			"Sala %d de %d: %s (%s), %d onda.",
		["Room %d of %d: %s (%s), %d waves."] =
			"Sala %d de %d: %s (%s), %d ondas.",
		["You enter %s (weekly descent): %d rooms, %d minutes."] =
			"Você entra em %s (descida semanal): %d salas, %d minutos.",
		["You enter %s: %d rooms, %d minutes."] =
			"Você entra em %s: %d salas, %d minutos.",
		["The embers burn out: your descent ends here."] =
			"As brasas se apagam: sua descida termina aqui.",
		["You are not part of this descent: you were sent to your temple."] =
			"Você não faz parte desta descida: foi levado ao seu templo.",
		["A gamemaster closed the Descent."] =
			"Um gamemaster fechou a Descent.",
		["You need %s gold for that crate."] =
			"Você precisa de %s de ouro para essa caixa.",
		["The deal could not be written down. Your gold is in your bank account; try again."] =
			"O trato não pôde ser registrado. Seu ouro está na sua conta bancária; tente de novo.",
		["That crate was empty. Your gold is in your bank account."] =
			"Essa caixa estava vazia. Seu ouro está na sua conta bancária.",
		["The crate could not reach your backpack or your inbox. Your gold is in your bank account."] =
			"A caixa não coube na sua mochila nem na sua caixa de entrada. Seu ouro está na sua conta bancária.",
		["The seal breaks: a [%s] %s (item level %d) for %s gold.%s"] =
			"O selo se rompe: um [%s] %s (nível do item %d) por %s de ouro.%s",
		["One crate at a time."] =
			"Uma caixa de cada vez.",
		["The Gambler shakes his head. Try again."] =
			"O Gambler balança a cabeça. Tente de novo.",
		["Ask the Gambler in person for fresh crates."] =
			"Peça caixas novas ao Gambler pessoalmente.",
		["The stock has changed. Look again."] =
			"O estoque mudou. Olhe de novo.",
		["No more fresh crates before %s."] =
			"Não há mais caixas novas antes de %s.",
		["Fresh crates cost %s gold."] =
			"Caixas novas custam %s de ouro.",
		["Fresh crates for %s gold."] =
			"Caixas novas por %s de ouro.",
		["The Gambler has packed up his crates for now."] =
			"O Gambler guardou as caixas por enquanto.",
		["Buy from the Gambler in person: he waits in the teleport room's market."] =
			"Compre do Gambler pessoalmente: ele espera no mercado da sala de teleportes.",
		["That crate is not on offer."] =
			"Essa caixa não está à venda.",
		["That crate is already sold."] =
			"Essa caixa já foi vendida.",
		["The decoration could not be saved. Your coins were refunded."] =
			"A decoração não pôde ser salva. Suas moedas foram devolvidas.",
		["There is no such character."] =
			"Não existe esse personagem.",
		["This hideout cannot be built right now. Tell a gamemaster."] =
			"Este hideout não pode ser construído agora. Avise um gamemaster.",
		["The owner closed this hideout to you."] =
			"O dono fechou este hideout para você.",
		["Decorate inside your own hideout."] =
			"Decore dentro do seu próprio hideout.",
		["That decoration is gone."] =
			"Essa decoração sumiu.",
		["Every decoration was put away."] =
			"Todas as decorações foram guardadas.",
		["The owner asked visitors to leave."] =
			"O dono pediu que os visitantes saíssem.",
		["No visitors are inside."] =
			"Não há visitantes lá dentro.",
		["You like this hideout."] =
			"Você curtiu este hideout.",
		["At most %d x %s per hideout."] =
			"No máximo %d x %s por hideout.",
		["Ember Descent: reach depth %d"] =
			"Ember Descent: chegue à profundidade %d",
		["Season journey: chapter %d"] =
			"Jornada da temporada: capítulo %d",
		["Store: %d Chaos Coins (cosmetic, giftable)"] =
			"Loja: %d Chaos Coins (cosmético, presenteável)",
		["A pet name has %d to %d letters."] =
			"O nome de um pet tem de %d a %d letras.",
		["A pet name has only letters and single spaces."] =
			"O nome de um pet tem só letras e espaços simples.",
		["Pocket: %d%% experience, %d%% loot"] =
			"Pocket: %d%% de experiência, %d%% de loot",
		["You left the pocket."] =
			"Você saiu do pocket.",
		["Everyone left the pocket."] =
			"Todos saíram do pocket.",
		["This pocket is not yours: you were sent to your temple."] =
			"Este pocket não é seu: você foi levado ao seu templo.",
		["Choose it in Hero > Portal Style."] =
			"Escolha em Herói > Estilo do portal.",
		["There is no room for a portal here."] =
			"Não há espaço para um portal aqui.",
		["The temple is crowded with portals; try again in a moment."] =
			"O templo está lotado de portais; tente de novo em instantes.",
		["The portal could not open here."] =
			"O portal não pôde abrir aqui.",
		["You moved: the portal fizzles."] =
			"Você se moveu: o portal se desfaz.",
		["You were hit: the portal fizzles."] =
			"Você foi atingido: o portal se desfaz.",
		["The portal will not carry you right after fighting other players."] =
			"O portal não leva você logo depois de lutar contra outros jogadores.",
		["The way back is blocked."] =
			"O caminho de volta está bloqueado.",
		["Your town portal closed behind you."] =
			"Seu town portal se fechou atrás de você.",
		["Your town portal faded."] =
			"Seu town portal se dissipou.",
		["Store: %d Chaos Coins (Portal Styles)"] =
			"Loja: %d Chaos Coins (Portal Styles)",
		["Every character has it."] =
			"Todos os personagens têm.",
		["You moved: gathering is interrupted."] =
			"Você se moveu: a coleta foi interrompida.",
		["You are already gathering."] =
			"Você já está coletando.",
		["You are casting a spell."] =
			"Você está lançando uma magia.",
		["Stand next to it."] =
			"Fique ao lado.",
		["You took what you could from this %s. It is ready for you again in %d:%02d."] =
			"Você pegou o que podia deste(a) %s. Estará pronto de novo em %d:%02d.",
		["This corpse was flayed already."] =
			"Este corpo já foi esfolado.",
		["The broker takes no more %s today (%d a day)."] =
			"O corretor não aceita mais %s hoje (%d por dia).",
		["Sell to a Material Broker: one stands next to every temple (in Cinderhold in the teleport room's market)."] =
			"Venda a um Material Broker: há um ao lado de cada templo (em Cinderhold, no mercado da sala de teleportes).",
		["Sold %d %s for %d gold (to your bank account)."] =
			"Vendeu %d %s por %d de ouro (para a sua conta bancária).",
		["Nothing the broker takes today."] =
			"O corretor não aceita nada hoje.",
		["Sold %d materials for %d gold (to your bank account)."] =
			"Vendeu %d materiais por %d de ouro (para a sua conta bancária).",
		["You need %s for %s (Material Brokers sell them)."] =
			"Você precisa de %s para %s (os Material Brokers vendem).",
		-- Spell casting: interrupt and target messages (chaos_casting.lua, O147 round 5)
		["You moved: the spell is interrupted."] =
			"Você se moveu: a magia foi interrompida.",
		["You were paralysed: the spell is interrupted."] =
			"Você foi paralisado: a magia foi interrompida.",
		["You cast another spell: the first one is interrupted."] =
			"Você lançou outra magia: a primeira foi interrompida.",
		["You opened a town portal: the spell is interrupted."] =
			"Você abriu um town portal: a magia foi interrompida.",
		["Spell cancelled."] =
			"Magia cancelada.",
		["The spell fails."] =
			"A magia falha.",
		["Your target is gone."] =
			"Seu alvo sumiu.",
		["Your target is out of range."] =
			"Seu alvo está fora de alcance.",
		["Your target is out of sight."] =
			"Seu alvo está fora de vista.",
		["You may not attack this creature."] =
			"Você não pode atacar esta criatura.",
		["You were stunned: the spell is interrupted."] =
			"Você foi atordoado: a magia foi interrompida.",
		-- Crafting orbs, sockets, gems and support runes: refusals and results (O147 round 5)
		["This item cannot carry modifiers."] =
			"Este item não pode ter modificadores.",
		["Unique items cannot be changed by orbs."] =
			"Itens únicos não podem ser alterados por orbes.",
		["Items with fixed values cannot be changed by orbs."] =
			"Itens com valores fixos não podem ser alterados por orbes.",
		["Orbs work on a single item."] =
			"Orbes funcionam em um único item.",
		["This orb works only on a normal item (no rarity, no modifiers)."] =
			"Este orbe só funciona em um item normal (sem raridade, sem modificadores).",
		["This orb works only on an item with a rarity."] =
			"Este orbe só funciona em um item com raridade.",
		["This item has no free modifier slot."] =
			"Este item não tem espaço livre para modificador.",
		["Every open prefix and suffix of this item is taken."] =
			"Todos os prefixos e sufixos livres deste item estão ocupados.",
		["This item has no modifier to remove."] =
			"Este item não tem modificador para remover.",
		["There is no modifier left that this item could get."] =
			"Não sobrou nenhum modificador que este item possa receber.",
		["This item is ruined: no orb can change it any more."] =
			"Este item está arruinado: nenhum orbe pode mais alterá-lo.",
		["This item is corrupted: no orb can change it any more."] =
			"Este item está corrompido: nenhum orbe pode mais alterá-lo.",
		["Store items cannot be corrupted."] =
			"Itens da loja não podem ser corrompidos.",
		["A Void Orb works only on Rare or better gear."] =
			"Um Void Orb só funciona em equipamento Raro ou melhor.",
		["Every modifier of this item is bound."] =
			"Todos os modificadores deste item estão presos.",
		["This item has no bound modifier."] =
			"Este item não tem modificador preso.",
		["This item has all the bound modifiers its rarity allows."] =
			"Este item já tem todos os modificadores presos que a raridade permite.",
		["Choose a modifier of the item first."] =
			"Escolha primeiro um modificador do item.",
		["That modifier cannot be chosen for this orb."] =
			"Esse modificador não pode ser escolhido para este orbe.",
		["Bound modifiers stop this orb: use an Orb of Erasure first."] =
			"Modificadores presos barram este orbe: use primeiro um Orb of Erasure.",
		["This item has the highest rarity already."] =
			"Este item já tem a maior raridade.",
		["This item has all the quality it can get."] =
			"Este item já tem toda a qualidade que pode ter.",
		["This item has no modifier for the quality to act on."] =
			"Este item não tem modificador para a qualidade agir.",
		["Nothing left to risk: the item has no modifier an Orb of Ruin could improve."] =
			"Nada a arriscar: o item não tem modificador que um Orb of Ruin possa melhorar.",
		["This orb works only on a Rift Key without modifiers."] =
			"Este orbe só funciona em uma Rift Key sem modificadores.",
		["This Rift Key has no modifiers."] =
			"Esta Rift Key não tem modificadores.",
		["This Rift Key has the most modifiers a key can have."] =
			"Esta Rift Key já tem o máximo de modificadores que uma chave pode ter.",
		["There is no modifier left that this Rift Key could get."] =
			"Não sobrou nenhum modificador que esta Rift Key possa receber.",
		["Rift Keys have no sockets."] =
			"Rift Keys não têm encaixes.",
		["This orb does not work on Rift Keys."] =
			"Este orbe não funciona em Rift Keys.",
		["This orb works only on a Normal waystone (no modifiers)."] =
			"Este orbe só funciona em um waystone Normal (sem modificadores).",
		["This waystone has no modifiers."] =
			"Este waystone não tem modificadores.",
		["This waystone has every modifier a Rare waystone can carry."] =
			"Este waystone já tem todos os modificadores que um waystone Raro pode ter.",
		["A Magic waystone carries one prefix and one suffix: an Orb of Fate makes it Rare."] =
			"Um waystone Mágico tem um prefixo e um sufixo: um Orb of Fate o torna Raro.",
		["Waystones have no sockets."] =
			"Waystones não têm encaixes.",
		["This orb does not work on waystones."] =
			"Este orbe não funciona em waystones.",
		["No modifier of this item can rise: bound ones stay and the top tier is the limit."] =
			"Nenhum modificador deste item pode subir: os presos ficam e o tier máximo é o limite.",
		["This item is at the highest rarity a Crown Orb can lift it to."] =
			"Este item já está na maior raridade a que um Crown Orb pode elevá-lo.",
		["The orb fizzles: the new item could not be made."] =
			"O orbe falha: o novo item não pôde ser criado.",
		["Put the item in your backpack first."] =
			"Coloque o item na sua mochila primeiro.",
		["There is no room for the item."] =
			"Não há espaço para o item.",
		["This item cannot have sockets."] =
			"Este item não pode ter encaixes.",
		["A unique item has a fixed socket; orbs cannot change it."] =
			"Um item único tem encaixe fixo; orbes não podem alterá-lo.",
		["This item already has the most sockets it can have."] =
			"Este item já tem o máximo de encaixes possível.",
		["This item has no sockets."] =
			"Este item não tem encaixes.",
		["There is no gem in that socket."] =
			"Não há gema nesse encaixe.",
		["This item has no free socket. Take a gem out at the crafting bench (Trade > Crafting Bench) first."] =
			"Este item não tem encaixe livre. Retire uma gema na crafting bench (Comércio > Crafting Bench) primeiro.",
		["That is not a gem."] =
			"Isso não é uma gema.",
		["%s socketed into %s (socket %d): %s."] =
			"%s encaixado em %s (encaixe %d): %s.",
		["Three %s became a %s.%s"] =
			"Três %s viraram um(a) %s.%s",
		["Taking the %s out unharmed costs %d gold (bank or backpack)."] =
			"Retirar %s sem danificar custa %d de ouro (banco ou mochila).",
		["%s taken out of %s for %d gold.%s"] =
			"%s retirado de %s por %d de ouro.%s",
		["%s shattered (taken out of %s)."] =
			"%s se estilhaçou (retirado de %s).",
		["Socket gems into gear you carry (backpack or equipment)."] =
			"Encaixe gemas em equipamentos que você carrega (mochila ou equipado).",
		["That is not a support rune."] =
			"Isso não é uma runa de suporte.",
		["That spell cannot carry supports."] =
			"Essa magia não pode receber suportes.",
		["That support does not fit this spell (%s; the spell is %s)."] =
			"Esse suporte não serve para esta magia (%s; a magia é %s).",
		["This spell already has a %s rune."] =
			"Esta magia já tem uma runa %s.",
		["This spell already has a brand; one brand per spell."] =
			"Esta magia já tem uma brand; uma brand por magia.",
		["This spell has no free socket. Take a rune out first."] =
			"Esta magia não tem encaixe livre. Retire uma runa primeiro.",
		["That socket is not open yet."] =
			"Esse encaixe ainda não está aberto.",
		["There is no rune in that socket."] =
			"Não há runa nesse encaixe.",
		["The third socket of this spell is open already."] =
			"O terceiro encaixe desta magia já está aberto.",
		["The third socket needs level %d for this spell."] =
			"O terceiro encaixe precisa do nível %d para esta magia.",
		["You do not carry that rune."] =
			"Você não carrega essa runa.",
		["You need level %d to cast %s."] =
			"Você precisa do nível %d para lançar %s.",
		["Opening the third socket takes %d %s."] =
			"Abrir o terceiro encaixe custa %d %s.",
		["The third support socket of %s is open (%d %s used)."] =
			"O terceiro encaixe de suporte de %s está aberto (%d %s usados).",
		["Three %ss became one %s.%s"] =
			"Três %ss viraram uma %s.%s",
		-- Buff bar descriptions (lib/chaos_buffs.lua, translated in buffbar.lua; O147 round 5)
		["Experience from monsters is increased for everyone."] =
			"A experiência dos monstros está maior para todos.",
		["More Chaos loot from monsters for everyone."] =
			"Mais loot Chaos dos monstros para todos.",
		["Skill and magic level training is faster for everyone."] =
			"O treino de skills e de nível mágico está mais rápido para todos.",
		["Magic and rare monsters appear more often everywhere."] =
			"Monstros mágicos e raros aparecem com mais frequência em todo lugar.",
		["A held invasion rewards extra experience."] =
			"Uma invasão defendida dá experiência extra.",
		["More Chaos loot from every monster in this area."] =
			"Mais loot Chaos de todos os monstros nesta área.",
		["Magic, rare and legendary monsters appear far more often in this area."] =
			"Monstros mágicos, raros e lendários aparecem muito mais nesta área.",
		["A scheduled event is running."] =
			"Um evento programado está em andamento.",
		["A double experience potion doubles the experience you get."] =
			"Uma poção de experiência em dobro dobra a experiência que você ganha.",
		["A community goal stage blesses everyone online."] =
			"Uma etapa da meta da comunidade abençoa todos os jogadores online.",
		["This week's world modifier."] =
			"O modificador mundial desta semana.",
		["More melee skill, less shielding."] =
			"Mais skill corpo a corpo, menos shielding.",
		["Melee, distance and magic are stronger, and you are faster."] =
			"Corpo a corpo, distância e magia ficam mais fortes, e você fica mais rápido.",
		["More maximum health and steady regeneration."] =
			"Mais vida máxima e regeneração constante.",
		["Strong health and mana regeneration."] =
			"Forte regeneração de vida e mana.",
		["Damage is taken from mana first, and mana regenerates."] =
			"O dano é tirado primeiro da mana, e a mana se regenera.",
		["You are invisible and faster."] =
			"Você está invisível e mais rápido.",
		["A short burst of speed."] =
			"Uma breve explosão de velocidade.",
		["Your distance skill is higher."] =
			"Seu skill de distância está maior.",
		["Your shielding is higher."] =
			"Seu shielding está maior.",
		["A vow in iron: melee skill and shielding are higher."] =
			"Um juramento em ferro: skill corpo a corpo e shielding ficam maiores.",
		["Your distance skill and critical chance are higher."] =
			"Seu skill de distância e sua chance de crítico estão maiores.",
		["Your magic level is higher and mana comes back faster."] =
			"Seu nível mágico está maior e a mana volta mais rápido.",
		["Your blade and shuriken skill and your evasion are higher."] =
			"Seu skill de lâmina e shuriken e sua esquiva estão maiores.",
		["Your minions hit harder and your death spells deal more."] =
			"Seus lacaios batem mais forte e suas magias de morte causam mais dano.",
		["Weapon hits give one more chi and your evasion is higher."] =
			"Golpes de arma dão mais um chi e sua esquiva está maior.",
		["You take less damage and your holy strikes are stronger."] =
			"Você recebe menos dano e seus golpes sagrados estão mais fortes.",
		["Less damage taken and more shielding."] =
			"Menos dano recebido e mais shielding.",
		["Monsters lose you. Your first weapon hit out of it is a critical hit."] =
			"Os monstros perdem você de vista. Seu primeiro golpe de arma depois disso é um golpe crítico.",
		["Your weapon hits poison the target."] =
			"Os golpes da sua arma envenenam o alvo.",
		["The next melee hit you take is parried and answered."] =
			"O próximo golpe corpo a corpo que você receber é aparado e respondido.",
		["Critical chance grows every second you take no damage. A hit taken starts the stacks again."] =
			"A chance de crítico cresce a cada segundo sem receber dano. Um golpe recebido zera os acúmulos.",
		["More Rage, and every melee hit also strikes enemies next to you."] =
			"Mais Rage, e cada golpe corpo a corpo também atinge os inimigos ao seu lado.",
		["Your bone minions are empowered."] =
			"Seus lacaios de osso estão fortalecidos.",
		["A shield of bone guards you."] =
			"Um escudo de osso protege você.",
		["Critical chance from the chi your last finisher spent."] =
			"Chance de crítico pelo chi que seu último finalizador gastou.",
		["A ward absorbs damage."] =
			"Uma proteção absorve dano.",
		["Damage taken is reduced while you stay near the Sage (refreshed every pulse of the 12 second chant)."] =
			"O dano recebido é reduzido enquanto você fica perto do Sage (renovado a cada pulso do canto de 12 segundos).",
		["Heals you over time."] =
			"Cura você ao longo do tempo.",
		["Your summoned wolves fight for you. They vanish after 40 seconds."] =
			"Seus lobos invocados lutam por você. Somem depois de 40 segundos.",
		["Mirror images of you distract monsters. They vanish after 10 seconds."] =
			"Imagens espelhadas de você distraem os monstros. Somem depois de 10 segundos.",
		["Each kill adds damage for a short time."] =
			"Cada morte soma dano por pouco tempo.",
		["Your strikes build chi, finishers spend it."] =
			"Seus golpes geram chi, os finalizadores gastam.",
		["You hit harder the lower your health."] =
			"Você bate mais forte quanto menos vida tem.",
		["Monsters that hit you may be struck back."] =
			"Monstros que atingem você podem receber o golpe de volta.",
		["A Templar's aura shields you."] =
			"A aura de um Templário protege você.",
		["A vigil covers you: more damage dealt."] =
			"Uma vigília cobre você: mais dano causado.",
		["A vigil covers you: less damage taken."] =
			"Uma vigília cobre você: menos dano recebido.",
		["A vigil covers you: you move faster."] =
			"Uma vigília cobre você: você se move mais rápido.",
		["A vigil covers you: mana comes back every second."] =
			"Uma vigília cobre você: a mana volta a cada segundo.",
		["Your vigils reserve maximum health instead of mana."] =
			"Suas vigílias reservam vida máxima em vez de mana.",
		["You cannot move, attack or cast attack spells. Healing still works."] =
			"Você não pode se mover, atacar nem lançar magias de ataque. Curas ainda funcionam.",
		["You were stunned: no stun can hold you until this ends, and the next one is shorter."] =
			"Você foi atordoado: nenhum atordoamento prende você até isto acabar, e o próximo é mais curto.",
		["A boon of the Ember Descent, for this run only."] =
			"Uma bênção da Ember Descent, só para esta corrida.",
		["A curse of the Ember Descent: more rewards, a harder run."] =
			"Uma maldição da Ember Descent: mais recompensas, uma corrida mais difícil.",
		["No trading; more and better loot."] =
			"Sem trocas; mais loot e melhor.",
		["You cannot be hurt for now."] =
			"Você não pode ser ferido por enquanto.",
		["More experience from monsters."] =
			"Mais experiência dos monstros.",
		["More gold coins in your kills' corpses."] =
			"Mais moedas de ouro nos corpos das suas mortes.",
		["More damage dealt to monsters."] =
			"Mais dano causado aos monstros.",
		["Less damage taken from monsters."] =
			"Menos dano recebido dos monstros.",
		["Health and mana come back every 2 seconds."] =
			"Vida e mana voltam a cada 2 segundos.",
		["More critical hits, and harder ones."] =
			"Mais golpes críticos, e mais fortes.",
		["More Chaos loot from your kills."] =
			"Mais loot Chaos das suas mortes.",
		["Gear drops roll a higher rarity more often."] =
			"Os drops de equipamento saem com raridade maior com mais frequência.",
		["Orbs drop more often from your kills."] =
			"Orbes caem com mais frequência das suas mortes.",
		["Your profession levels add experience from monsters."] =
			"Seus níveis de profissão somam experiência dos monstros.",
		["More experience from monsters until your rest is spent."] =
			"Mais experiência dos monstros até o seu descanso acabar.",
		["More experience, loot and token drops for returning players."] =
			"Mais experiência, loot e drops de tokens para jogadores que voltam.",
		["More experience from monsters below your account's best level."] =
			"Mais experiência dos monstros abaixo do melhor nível da sua conta.",
		["More experience from monsters for new adventurers; it fades with the level."] =
			"Mais experiência dos monstros para novos aventureiros; diminui com o nível.",
		["+%d%% experience from monsters for new adventurers. It shrinks with every level and ends at level %d."] =
			"+%d%% de experiência dos monstros para novos aventureiros. Diminui a cada nível e acaba no nível %d.",
		["Less experience and loot until your stamina comes back."] =
			"Menos experiência e loot até a sua stamina voltar.",
		["Health and mana come back faster."] =
			"Vida e mana voltam mais rápido.",
		["Food makes health and mana regenerate."] =
			"A comida faz vida e mana se regenerarem.",
		["Damage is taken from mana first."] =
			"O dano é tirado primeiro da mana.",
		["Monsters cannot see you."] =
			"Os monstros não conseguem ver você.",
		["You carry a light."] =
			"Você carrega uma luz.",
		["A support spell or potion boosts your skills for a short time."] =
			"Uma magia de suporte ou poção aumenta seus skills por pouco tempo.",
		["A raid boss's mark on you."] =
			"A marca de um chefe de raid em você.",
		["Poison hurts you every few seconds."] =
			"Veneno fere você a cada poucos segundos.",
		["Fire burns you every few seconds."] =
			"Fogo queima você a cada poucos segundos.",
		["Energy hurts you every few seconds."] =
			"Energia fere você a cada poucos segundos.",
		["You bleed, taking damage over time."] =
			"Você sangra, recebendo dano ao longo do tempo.",
		["You are drowning and take damage."] =
			"Você está se afogando e recebe dano.",
		["Cold hurts you every few seconds."] =
			"Frio fere você a cada poucos segundos.",
		["Holy light hurts you every few seconds."] =
			"Luz sagrada fere você a cada poucos segundos.",
		["A curse drains your health."] =
			"Uma maldição drena a sua vida.",
		["Your movement is slowed."] =
			"Seu movimento está lento.",
		["You stumble when you walk."] =
			"Você tropeça quando anda.",
		["You cannot cast spells."] =
			"Você não pode lançar magias.",
		["You cannot log out or enter a protection zone until the timer ends."] =
			"Você não pode sair do jogo nem entrar em uma zona de proteção até o tempo acabar.",
		["You attacked a player. Others may attack you freely."] =
			"Você atacou um jogador. Outros podem atacar você livremente.",
		["You killed too many players. Your skull fades when the timer ends."] =
			"Você matou jogadores demais. Sua caveira some quando o tempo acabar.",
		["You killed far too many players. Your skull fades when the timer ends."] =
			"Você matou jogadores demais mesmo. Sua caveira some quando o tempo acabar.",
		["Each stack: +%d%% damage (up to %d stacks). A stack fades %d s after the kill."] =
			"Cada acúmulo: +%d%% de dano (até %d acúmulos). Um acúmulo some %d s depois da morte.",
		["Strikes build chi, finishers spend it. Chi fades %d s after the last change."] =
			"Golpes geram chi, finalizadores gastam. O chi some %d s depois da última mudança.",
		-- Store, cosmetics, exclusives, rested/stamina, community goal, auto seller (O147 round 5)
		["Your backpack and inbox are full. Your coins were refunded."] =
			"Sua mochila e sua caixa de entrada estão cheias. Suas moedas foram devolvidas.",
		["The Everfull Ration is not installed on this server yet."] =
			"A Everfull Ration ainda não está instalada neste servidor.",
		["You already have an Everfull Ration (backpack, purse, inbox or depot). One per character."] =
			"Você já tem uma Everfull Ration (mochila, bolsa, caixa de entrada ou depot). Uma por personagem.",
		["Your Everfull Ration comes back at your next login."] =
			"Sua Everfull Ration volta no seu próximo login.",
		["Could not start the donation. Please try again."] =
			"Não foi possível iniciar a doação. Tente de novo.",
		["Donation #%d was refunded or charged back: %d Chaos Coins were taken back."] =
			"A doação #%d foi reembolsada ou estornada: %d Chaos Coins foram retiradas.",
		["Auto Seller: ready again in %d s."] =
			"Auto Seller: pronto de novo em %d s.",
		["The account owns %s already."] =
			"A conta já tem %s.",
		["Could not save the cosmetic."] =
			"Não foi possível salvar o cosmético.",
		["Back to the default look."] =
			"De volta ao visual padrão.",
		["Choose it in the Outfit window (account-wide, cosmetic only)."] =
			"Escolha na janela de Outfit (vale para a conta toda, só cosmético).",
		["Choose it in Hero > Cosmetics (account-wide, cosmetic only)."] =
			"Escolha em Herói > Cosméticos (vale para a conta toda, só cosmético).",
		["Wait a moment before the next preview."] =
			"Espere um momento antes da próxima prévia.",
		["Unlocked for your account: %s. See Hero > Cosmetics > Collection."] =
			"Desbloqueado para a sua conta: %s. Veja Herói > Cosméticos > Coleção.",
		["Rare drop from %s: %s (%s), unlocked for your whole account. %s"] =
			"Drop raro de %s: %s (%s), desbloqueado para a sua conta toda. %s",
		["Exclusive unlocked"] =
			"Exclusivo desbloqueado",
		["Rare drop!"] =
			"Drop raro!",
		["Choose it in the Outfit window."] =
			"Escolha na janela de Outfit.",
		["Choose them in the Outfit window."] =
			"Escolha na janela de Outfit.",
		["Switch it in Info & Services > Services > Plate frame."] =
			"Troque em Info & Services > Services > Plate frame.",
		["Use its looks in Hero > Transmog."] =
			"Use os visuais dele em Herói > Transmog.",
		["Choose it in its tab of this window."] =
			"Escolha na aba correspondente desta janela.",
		["Mount"] =
			"Montaria",
		["Wings"] =
			"Asas",
		["Name Plate Frame"] =
			"Moldura da placa de nome",
		["Transmog Set"] =
			"Conjunto de Transmog",
		["Cosmetic"] =
			"Cosmético",
		["Outfit Addons"] =
			"Addons de Outfit",
		["Season characters do not rest."] =
			"Personagens de temporada não descansam.",
		["Your rest is already full."] =
			"Seu descanso já está cheio.",
		["Below %d hours of stamina: %d%% experience and %d%% loot. Stamina comes back faster while you are offline."] =
			"Com menos de %d horas de stamina: %d%% de experiência e %d%% de loot. A stamina volta mais rápido enquanto você está offline.",
		["+%d%% experience from monsters until your rest is spent: about %d minutes of hunting left."] =
			"+%d%% de experiência dos monstros até o seu descanso acabar: restam cerca de %d minutos de caça.",
		["Welcome back: +%d%% experience, +%d%% loot and +%d%% token drops."] =
			"Bem-vindo de volta: +%d%% de experiência, +%d%% de loot e +%d%% de drops de tokens.",
		["Community goal %d%% (for everyone online)"] =
			"Meta da comunidade %d%% (para todos online)",
		-- World boss status, season info, necromancer and monk refusals, siege, item links, market limits, tutorial, veiled (O147 round 5)
		["No world boss is active. Next one at %s%s."] =
			"Nenhum chefe de mundo ativo. O próximo é às %s%s.",
		["No world boss is active."] =
			"Nenhum chefe de mundo ativo.",
		["%s appears in %d seconds. Portals are in the main city."] =
			"%s aparece em %d segundos. Os portais ficam na cidade principal.",
		["%s is fighting (%d%% health, %d minutes left).%s"] =
			"%s está lutando (%d%% de vida, faltam %d minutos).%s",
		[" Portals are open."] =
			" Os portais estão abertos.",
		["The world boss event is ending."] =
			"O evento de chefe de mundo está terminando.",
		["No season is configured."] =
			"Nenhuma temporada configurada.",
		["%s %s is running: %s left."] =
			"%s %s em andamento: faltam %s.",
		["%s %s starts in %s."] =
			"%s %s começa em %s.",
		["%s %s: coming soon."] =
			"%s %s: em breve.",
		["Modifier %s: %s"] =
			"Modificador %s: %s",
		["This character is a season character."] =
			"Este personagem é um personagem de temporada.",
		["This character can join: Adventure > Season."] =
			"Este personagem pode entrar: Aventura > Temporada.",
		["Join: %s"] =
			"Entrar: %s",
		["Your account already has the premium pass."] =
			"Sua conta já tem o passe premium.",
		["Reach tier %d first."] =
			"Chegue ao tier %d primeiro.",
		["A siege is running. Sign-ups for the next one open when it is over."] =
			"Um cerco está em andamento. As inscrições para o próximo abrem quando este terminar.",
		["%02d:%02d server time: signed-up guilds fight for the Chaos Obelisk. Guild leaders sign up in Adventure > Guild Siege (at least %d members)."] =
			"%02d:%02d no horário do servidor: as guilds inscritas lutam pelo Chaos Obelisk. Os líderes de guild se inscrevem em Aventura > Guild Siege (pelo menos %d membros).",
		["Only a necromancer can raise minions."] =
			"Só um necromante pode erguer lacaios.",
		["Only a necromancer can raise the dead."] =
			"Só um necromante pode erguer os mortos.",
		["Your army is complete."] =
			"Seu exército está completo.",
		["The Necromancer is not unlocked for your account."] =
			"O Necromante não está desbloqueado na sua conta.",
		["The Monk is locked. Unlock it in the store."] =
			"O Monge está bloqueado. Desbloqueie na loja.",
		["You have no chi. Build it with your strikes first."] =
			"Você não tem chi. Gere-o com seus golpes primeiro.",
		["Item links are not allowed in the Help channel."] =
			"Links de item não são permitidos no canal Help.",
		["Items cannot be linked here."] =
			"Itens não podem ser linkados aqui.",
		["You can link up to %d items in one message."] =
			"Você pode linkar até %d itens em uma mensagem.",
		["You are linking items too fast."] =
			"Você está linkando itens rápido demais.",
		["You can only link items you carry."] =
			"Você só pode linkar itens que carrega.",
		["That item cannot be linked."] =
			"Esse item não pode ser linkado.",
		["A gold price must be between %s and %s."] =
			"Um preço em ouro deve ficar entre %s e %s.",
		["A coin price must be between %s and %s."] =
			"Um preço em moedas deve ficar entre %s e %s.",
		["A %s price per item must be between %s and %s."] =
			"Um preço de %s por item deve ficar entre %s e %s.",
		["The tutorial island is not available."] =
			"A ilha do tutorial não está disponível.",
		["Use it to skip the tutorial: you go to Cinderhold with your full kit."] =
			"Use para pular o tutorial: você vai para Cinderhold com o kit completo.",
		["Choose one of the three veiled modifiers in the Unveil window."] =
			"Escolha um dos três modificadores velados na janela Unveil.",
		["The crafting bench is not available."] =
			"A crafting bench não está disponível.",
		["The item moved or changed. Use the orb on it again."] =
			"O item mudou de lugar ou foi alterado. Use o orbe nele de novo.",
		["No guild siege is running."] =
			"Nenhum cerco de guild em andamento.",
		["No Ascended arena is open."] =
			"Nenhuma arena Ascended aberta.",
		["No guild boss arena is open."] =
			"Nenhuma arena de guild chefe aberta.",
		["No world boss event is running."] =
			"Nenhum evento de chefe de mundo em andamento.",
		["That guild has no hall."] =
			"Essa guild não tem hall.",
		["No item set pieces worn."] =
			"Nenhuma peça de conjunto equipada.",
		["Highest level per class, all time."] =
			"Maior nível por classe, de todos os tempos.",
		-- Invasion result lines (O147 round 5)
		["%s held!"] =
			"%s foi defendida!",
		["%s has fallen!"] =
			"%s caiu!",
		["Time is up: %s is overrun!"] =
			"O tempo acabou: %s foi tomada!",
		["%s is free again!"] =
			"%s está livre de novo!",
		["The occupiers leave %s."] =
			"Os ocupantes deixam %s.",
		-- Rift key list and run status (O147 round 5)
		["... and %d more key(s)."] =
			"... e mais %d chave(s).",
		["You carry no Rift Key. Tier 1 keys drop from monsters of your level and from bounties; a sealed rift may leave a key of its tier or the next."] =
			"Você não carrega nenhuma Rift Key. Chaves de tier 1 caem de monstros do seu nível e de bounties; um rift selado pode deixar uma chave do mesmo tier ou do próximo.",
		["Omen fragments: %d / %d (rifts of tier %d+ give them; use %d to bind an Omen Key that opens a guardian's arena)."] =
			"Omen fragments: %d / %d (rifts de tier %d+ dão fragmentos; use %d para forjar uma Omen Key que abre a arena de um guardião).",
		["Omen arena (%s): %s, %d:%02d left, guardian %s, %d / %d lives."] =
			"Arena Omen (%s): %s, faltam %d:%02d, guardião %s, %d / %d vidas.",
		["Rift tier %d (%s): %s, %d:%02d left, %d / %d monsters, guardian %s, %d / %d lives."] =
			"Rift tier %d (%s): %s, faltam %d:%02d, %d / %d monstros, guardião %s, %d / %d vidas.",
		["after %d kills"] =
			"após %d mortes",
		-- Vocation Trials HUD notes (O147 round 5)
		["%s awakens."] =
			"%s desperta.",
		["Mark %d of %d: %d s."] =
			"Marca %d de %d: %d s.",
		["Seal %d of %d: break the %s seal."] =
			"Selo %d de %d: quebre o selo de %s.",
		["The seals are broken."] =
			"Os selos foram quebrados.",
		["Mark %d of %d."] =
			"Marca %d de %d.",
		["Mark %d of %d down."] =
			"Marca %d de %d derrubada.",
		["The trial ended in an odd way. Nothing is lost."] =
			"O trial terminou de um jeito estranho. Nada se perde.",
		-- Hardcore and Self-Found buff descriptions (O147 round 5)
		["Login protection: you cannot be hurt for a few seconds."] =
			"Proteção de login: você não pode ser ferido por alguns segundos.",
		["Your connection is lost: you cannot be hurt and are pulled to the temple."] =
			"Sua conexão caiu: você não pode ser ferido e é levado ao templo.",
		["Your connection stalls: you cannot be hurt and are pulled to the temple if it does not come back."] =
			"Sua conexão travou: você não pode ser ferido e será levado ao templo se ela não voltar.",
		["The server is restarting: you cannot die now."] =
			"O servidor está reiniciando: você não pode morrer agora.",
		["No trading; +%d%% Item Find and +%d%% Rarity Find."] =
			"Sem trocas; +%d%% de Item Find e +%d%% de Rarity Find.",
		-- Respec refusal (O147 round 5)
		["Unknown node."] =
			"Nó desconhecido.",
		-- Donations (shop_payments.lua, shop_payments_core.lua; O147 round 7)
		["Chaos Coins are our thank-you for your donation."] =
			"As Chaos Coins são o nosso agradecimento pela sua doação.",
		["Thank you for your voluntary donation! You received %d Chaos Coins as a thank-you."] =
			"Obrigado pela sua doação voluntária! Você recebeu %d Chaos Coins como agradecimento.",
		["Donation received. Your Chaos Coins arrive in a few seconds."] =
			"Doação recebida. Suas Chaos Coins chegam em alguns segundos.",
		["This donation expired before it was paid. Nothing was charged."] =
			"Esta doação expirou antes de ser paga. Nada foi cobrado.",
		["This donation was cancelled. Nothing was charged."] =
			"Esta doação foi cancelada. Nada foi cobrado.",
		["The payment service is not available right now. Nothing was charged; try again later."] =
			"O serviço de pagamento não está disponível agora. Nada foi cobrado; tente de novo mais tarde.",
		["This donation was refunded."] = "Esta doação foi reembolsada.",
		["This order could not be credited. Staff can see why in the Store log."] =
			"Este pedido não pôde ser creditado. A equipe vê o motivo no registro da Loja.",
		["Unknown pack."] = "Pacote desconhecido.",
		["This donation method is not available."] = "Este método de doação não está disponível.",
		["%s is once per account and was already received."] =
			"%s vale uma vez por conta e já foi recebido.",
		["You already have an open donation. Finish or cancel it first."] =
			"Você já tem uma doação aberta. Conclua ou cancele essa primeiro.",
		["Too many donations started in the last hour. Please wait a little."] =
			"Doações demais iniciadas na última hora. Aguarde um pouco.",
		["The payment service is slow to answer. Please wait or cancel."] =
			"O serviço de pagamento está demorando a responder. Aguarde ou cancele.",
		["Preparing your donation..."] = "Preparando a sua doação...",
		["That is not an active creator code."] = "Esse não é um código de criador ativo.",
		["You cannot support your own creator code."] = "Você não pode apoiar o seu próprio código de criador.",
		["Creator codes are not available right now."] = "Os códigos de criador não estão disponíveis agora.",
		-- Vigils (vigils_core.lua, spells _vigils.lua) and trial lines (trials_core.lua)
		["health"] = "vida",
		["+%s%% damage dealt"] = "+%s%% de dano causado",
		["-%s%% damage taken"] = "-%s%% de dano sofrido",
		["+%s%% speed"] = "+%s%% de velocidade",
		["%s%% of your maximum mana back every second"] = "%s%% da sua mana máxima de volta a cada segundo",
		["(none under Parched Veins)"] = "(nenhuma sob Parched Veins)",
		["Your vigils reserve %d%% of your maximum health instead of mana. They cover you alone, %d%% stronger."] =
			"Suas vigílias reservam %d%% da sua vida máxima em vez de mana. Elas cobrem só você, %d%% mais fortes.",
		["Your own: it reserves %d%% of your maximum %s."] = "A sua: reserva %d%% da sua %s máxima.",
		["From a party member's vigil."] = "Da vigília de um membro do grupo.",
		["%s ends. Reserved: %d%% of your %s."] = "%s termina. Reservado: %d%% da sua %s.",
		["%s: on. It reserves %d%% of your maximum %s; %d%% in all."] =
			"%s: ligada. Reserva %d%% da sua %s máxima; %d%% no total.",
		["%s would reserve more than all of your %s (%d%% reserved now)."] =
			"%s reservaria mais do que toda a sua %s (%d%% reservado agora).",
		["Survive a lethal hit (once per %d s)"] = "Sobreviva a um golpe letal (uma vez a cada %d s)",
		["Each kill: +%s%% damage for %s s, up to %d times"] = "A cada morte: +%s%% de dano por %s s, até %d vezes",
		-- Vocation Trials: node lines (templates, the numbers are %s), node lore (trials_nodes.lua, trials.lua T.state)
		["+%s%% chance to avoid a melee or ranged hit"] = "+%s%% de chance de evitar um golpe corpo a corpo ou à distância",
		["+%s%% critical hit chance"] = "+%s%% de chance de golpe crítico",
		["+%s%% critical hit damage"] = "+%s%% de dano de golpe crítico",
		["+%s%% damage above 90%% health"] = "+%s%% de dano acima de 90%% de vida",
		["+%s%% damage below 35%% health"] = "+%s%% de dano abaixo de 35%% de vida",
		["+%s%% damage over time"] = "+%s%% de dano ao longo do tempo",
		["+%s%% damage vs enemies over 90%% health"] = "+%s%% de dano contra inimigos com mais de 90%% de vida",
		["+%s%% damage vs enemies under 30%% health"] = "+%s%% de dano contra inimigos com menos de 30%% de vida",
		["+%s%% death damage"] = "+%s%% de dano de morte",
		["+%s%% elemental damage absorbed"] = "+%s%% de dano elemental absorvido",
		["+%s%% energy damage"] = "+%s%% de dano de energia",
		["+%s%% energy damage absorbed"] = "+%s%% de dano de energia absorvido",
		["+%s%% fire damage"] = "+%s%% de dano de fogo",
		["+%s%% fire damage absorbed"] = "+%s%% de dano de fogo absorvido",
		["+%s%% healing you cast"] = "+%s%% de cura lançada por você",
		["+%s%% holy damage"] = "+%s%% de dano sagrado",
		["+%s%% holy damage absorbed"] = "+%s%% de dano sagrado absorvido",
		["+%s%% ice damage"] = "+%s%% de dano de gelo",
		["+%s%% ice damage absorbed"] = "+%s%% de dano de gelo absorvido",
		["+%s%% maximum health"] = "+%s%% de vida máxima",
		["+%s%% melee damage"] = "+%s%% de dano corpo a corpo",
		["+%s%% minion damage"] = "+%s%% de dano dos lacaios",
		["+%s%% physical damage absorbed"] = "+%s%% de dano físico absorvido",
		["+%s%% ranged damage"] = "+%s%% de dano à distância",
		["+%s%% spell damage"] = "+%s%% de dano de magia",
		["-%s%% damage taken below 35%% health"] = "-%s%% de dano sofrido abaixo de 35%% de vida",
		["-%s%% mana cost of spells"] = "-%s%% de custo de mana das magias",
		["-%s%% melee and ranged damage taken"] = "-%s%% de dano corpo a corpo e à distância sofrido",
		["-%s%% spell cooldowns"] = "-%s%% de recarga das magias",
		["%s%% chance: a hit bursts within %s sqm for %s%%"] = "%s%% de chance: um golpe explode em %s sqm por %s%%",
		["%s%% chance: a hit strikes again for %s%%"] = "%s%% de chance: um golpe acerta de novo por %s%%",
		["%s%% of all damage returned as health"] = "%s%% de todo o dano devolvido como vida",
		["%s%% of damage taken is paid from mana"] = "%s%% do dano sofrido é pago com mana",
		["%s%% of max health restored per kill"] = "%s%% da vida máxima restaurada por morte",
		["%s%% of max mana restored per kill"] = "%s%% da mana máxima restaurada por morte",
		["%s%% of melee damage is reflected back"] = "%s%% do dano corpo a corpo é refletido de volta",
		["%s%% of melee damage returned as health"] = "%s%% do dano corpo a corpo devolvido como vida",
		["%s%% of spell damage returned as health"] = "%s%% do dano de magia devolvido como vida",
		["A calm mind cuts clean."] = "Mente calma corta limpo.",
		["A deep well takes the fall."] = "Um poço fundo amortece a queda.",
		["A light that turns aside harm."] = "Uma luz que desvia o mal.",
		["A promise that heals."] = "Uma promessa que cura.",
		["A servant dies in your place."] = "Um servo morre no seu lugar.",
		["A shadow cannot be held."] = "Uma sombra não se prende.",
		["A shock that rolls outward."] = "Um choque que rola para fora.",
		["A storm paid for in full."] = "Uma tempestade paga por inteiro.",
		["A wall does not hurry."] = "Uma muralha não tem pressa.",
		["A wounded beast is a finished beast."] = "Fera ferida é fera acabada.",
		["Aim small, miss small."] = "Mire pequeno, erre pequeno.",
		["Alone, you are enough."] = "Sozinho, você basta.",
		["Arrows that scatter like a pack."] = "Flechas que se espalham como uma matilha.",
		["At the edge, you are still."] = "Na beira do abismo, você fica imóvel.",
		["At the last, the light falls."] = "No fim, a luz cai.",
		["Be where the strike is not."] = "Esteja onde o golpe não está.",
		["Bodies burst into more bodies."] = "Corpos explodem em mais corpos.",
		["Bone armour, stitched on."] = "Armadura de osso, costurada ao corpo.",
		["Breath from the fallen."] = "Fôlego dos caídos.",
		["Breathe out, loose."] = "Expire e solte.",
		["Burn it all."] = "Queime tudo.",
		["Cast again before the echo fades."] = "Lance de novo antes que o eco se apague.",
		["Cleanse by burning."] = "Purifique pelo fogo.",
		["Clear thought is cheap."] = "Pensamento claro sai barato.",
		["Dead, and not yet told."] = "Morto, e ainda não avisado.",
		["Death has already been bargained for."] = "A morte já foi barganhada.",
		["Death is only a door."] = "A morte é só uma porta.",
		["Decay answers to you."] = "A decomposição lhe obedece.",
		["Each ending feeds the next scene."] = "Cada fim alimenta a próxima cena.",
		["Each kill feeds the hunt."] = "Cada morte alimenta a caçada.",
		["Even a mirror can cut."] = "Até um espelho corta.",
		["Every blast has a child."] = "Toda explosão tem uma cria.",
		["Every blow against you is paid back."] = "Todo golpe contra você é pago de volta.",
		["Every blow carries a prayer."] = "Todo golpe leva uma prece.",
		["Every blow comes home."] = "Todo golpe volta para casa.",
		["Every death makes room."] = "Toda morte abre espaço.",
		["Every felled foe is a breath of air."] = "Cada inimigo abatido é um sopro de ar.",
		["Everything near you rots."] = "Tudo perto de você apodrece.",
		["Faith as a shield wall."] = "A fé como muralha de escudos.",
		["Faith grows with every victory."] = "A fé cresce a cada vitória.",
		["Fervour is a stacking sin."] = "O fervor é um pecado que se acumula.",
		["Find the knot, press."] = "Ache o nó e aperte.",
		["Gone before the answer."] = "Sumiu antes da resposta.",
		["Hands before thought."] = "Mãos antes do pensamento.",
		["Hands that would rather mend."] = "Mãos que prefeririam curar.",
		["It only needs to touch."] = "Basta encostar.",
		["It spreads while you wait."] = "Espalha-se enquanto você espera.",
		["Let the sky choose."] = "Deixe o céu escolher.",
		["Let them break themselves on you."] = "Deixe que se quebrem em você.",
		["Name the spot before the arrow leaves."] = "Nomeie o ponto antes de a flecha partir.",
		["Never where the claws land."] = "Nunca onde as garras caem.",
		["Nothing is wasted."] = "Nada se perde.",
		["Nothing to hit but smoke."] = "Nada para acertar além de fumaça.",
		["Nothing wasted, nothing wild."] = "Nada de desperdício, nada de descontrole.",
		["One more breath, one more step."] = "Mais um fôlego, mais um passo.",
		["One strike, no second."] = "Um golpe, sem segundo.",
		["One stroke, all in."] = "Um traço, tudo dentro.",
		["Pain is only a louder drum."] = "A dor é só um tambor mais alto.",
		["Patience on a blade."] = "Paciência sobre uma lâmina.",
		["Planted, unmoved."] = "Plantado, inabalável.",
		["Poison keeps the rhythm."] = "O veneno marca o ritmo.",
		["Pour in more than the vessel holds."] = "Despeje mais do que o vaso aguenta.",
		["Quick, close, cruel."] = "Rápido, perto, cruel.",
		["Repeat until the mountain answers."] = "Repita até a montanha responder.",
		["Scars that turn the next blade."] = "Cicatrizes que desviam a próxima lâmina.",
		["Settle, and endure."] = "Firme-se e aguente.",
		["Spent chi, spent foe."] = "Chi gasto, inimigo gasto.",
		["Splinters find the next one."] = "As lascas acham o próximo.",
		["Stillness is a weapon."] = "A quietude é uma arma.",
		["Stillness that cracks mountains."] = "Uma quietude que racha montanhas.",
		["Strike at the centre."] = "Golpeie o centro.",
		["Strike me, and be struck."] = "Me golpeie e seja golpeado.",
		["Strikes that cannot be counted."] = "Golpes que não se contam.",
		["Suffer, and be spared."] = "Sofra e seja poupado.",
		["Swing first, bleed later."] = "Golpeie primeiro, sangre depois.",
		["Take the spark from them."] = "Tome a centelha deles.",
		["Take the whole purse."] = "Leve a bolsa inteira.",
		["Take up the spear yourself."] = "Empunhe você mesmo a lança.",
		["The army marches under your name."] = "O exército marcha sob o seu nome.",
		["The axe drinks and shares."] = "O machado bebe e reparte.",
		["The blade finds only steel."] = "A lâmina só encontra aço.",
		["The blow that arrives twice."] = "O golpe que chega duas vezes.",
		["The dead pay for the next shot."] = "Os mortos pagam o próximo disparo.",
		["The dead work for their keep."] = "Os mortos trabalham pelo próprio sustento.",
		["The draw is the duel."] = "Sacar é o duelo.",
		["The faithful stand behind you."] = "Os fiéis estão atrás de você.",
		["The fallen pay what they owe."] = "Os caídos pagam o que devem.",
		["The first cut is the deepest."] = "O primeiro corte é o mais fundo.",
		["The first shot is the true shot."] = "O primeiro tiro é o verdadeiro.",
		["The golem does not ask."] = "O golem não pergunta.",
		["The kindest thing is to mend."] = "O mais gentil é curar.",
		["The more that fall, the louder you roar."] = "Quanto mais caem, mais alto você ruge.",
		["The scent of it drives you on."] = "O cheiro disso o empurra adiante.",
		["The second arrow is already nocked."] = "A segunda flecha já está encaixada.",
		["The sentence is read at the end."] = "A sentença é lida no fim.",
		["The spell answers itself."] = "A magia responde por si.",
		["The strike is answered twice."] = "O golpe é respondido duas vezes.",
		["The verdict is already written."] = "O veredito já está escrito.",
		["Their life, your cup."] = "A vida deles, o seu cálice.",
		["Their strength, returned."] = "A força deles, devolvida.",
		["Too dense to be patched."] = "Denso demais para remendar.",
		["Too fast to guard."] = "Rápido demais para defender.",
		["Two blades, one thought."] = "Duas lâminas, um só pensamento.",
		["Two bolts in one breath."] = "Dois virotes num só fôlego.",
		["Unhurt, you are unmatched."] = "Ileso, você não tem igual.",
		["Wear the weather."] = "Vista o clima.",
		["What they hit is not quite there."] = "O que eles acertam não está bem ali.",
		["Where did he go?"] = "Para onde ele foi?",
		["Where one stands, three strike."] = "Onde um fica, três golpeiam.",
		["Where you stood is holy."] = "Onde você esteve é sagrado.",
		["Wounded, you become the wall."] = "Ferido, você vira a muralha.",
		["Wounded, you only grow harder to break."] = "Ferido, você só fica mais difícil de quebrar.",
		["Wounds that keep opening."] = "Feridas que continuam abrindo.",
		["You do not fall while others stand."] = "Você não cai enquanto outros ficam de pé.",
		["You do not fall while the line holds."] = "Você não cai enquanto a linha aguenta.",
		["You eat what you slay."] = "Você come o que mata.",
		["You watch, and the watch holds."] = "Você vigia, e a vigia resiste.",
		["You wear the herd's hide."] = "Você veste o couro do rebanho.",
		["You were never where they struck."] = "Você nunca esteve onde eles golpearam.",
		["Your beasts fight as you would."] = "Suas feras lutam como você lutaria.",
		["Your beasts hunt without leash."] = "Suas feras caçam sem coleira.",
		["Your calm becomes theirs."] = "Sua calma passa a ser a deles.",
		["Your death is borrowed."] = "Sua morte é emprestada.",
		["Your shout mends what is torn."] = "Seu grito remenda o que se rasgou.",
		["Your spirit takes the blow first."] = "Seu espírito toma o golpe primeiro.",
		["Your volley finds the herd."] = "Sua saraivada acha o rebanho.",
		-- Boss shouts and intros of the world boss, the raid, the Ascended arenas and the guild boss (Chaos.yell)
		["Kaelgor the Infernal Warlord marches out of the burning rift!"] =
			"Kaelgor the Infernal Warlord marcha para fora do rift em chamas!",
		["LEGION, TO ME!"] = "LEGIÃO, A MIM!",
		["I WILL BURN THIS WORLD TO THE GROUND!"] = "VOU QUEIMAR ESTE MUNDO ATÉ OS ALICERCES!",
		["My guard dies before I do!"] = "Minha guarda morre antes de mim!",
		["The sky freezes over: Skaldra the Rime Queen descends!"] =
			"O céu congela: Skaldra the Rime Queen desce!",
		["My brood, wake!"] = "Minha ninhada, despertem!",
		["THE LONG WINTER BEGINS!"] = "O LONGO INVERNO COMEÇA!",
		["Shards, protect your queen!"] = "Estilhaços, protejam a sua rainha!",
		["The ground splits and the Rotmother crawls out of the plague pits!"] =
			"O chão se parte e a Rotmother rasteja para fora das covas da peste!",
		["Children, feed!"] = "Filhos, alimentem-se!",
		["More! I need MORE!"] = "Mais! Preciso de MAIS!",
		["BREATHE ME IN!"] = "RESPIREM-ME!",
		["Reality tears: Nyxareth the Void Archon steps out of the void!"] =
			"A realidade se rasga: Nyxareth the Void Archon sai do vazio!",
		["Echoes, consume them."] = "Ecos, consumam-nos.",
		["THE VOID OPENS!"] = "O VAZIO SE ABRE!",
		["Your dead serve me now."] = "Seus mortos me servem agora.",
		["The earth trembles: Vharok the Blood Colossus awakens!"] =
			"A terra treme: Vharok the Blood Colossus desperta!",
		["FEED ME!"] = "ALIMENTEM-ME!",
		["BLOOD FOR THE COLOSSUS!"] = "SANGUE PARA O COLOSSO!",
		["CRUSH THEM!"] = "ESMAGUEM-NOS!",
		["NONE PASS THE FIRST GATE!"] = "NINGUÉM PASSA DO PRIMEIRO PORTÃO!",
		["I HAVE BURIED BETTER THAN YOU!"] = "JÁ ENTERREI GENTE MELHOR QUE VOCÊS!",
		["SING WITH ME, AND BURN!"] = "CANTEM COMIGO, E ARDAM!",
		["THE LAST VERSE IS YOURS!"] = "O ÚLTIMO VERSO É DE VOCÊS!",
		["BONE... TO... BONE..."] = "OSSO... COM... OSSO...",
		["BREAK! BREAK! BREAK!"] = "QUEBREM! QUEBREM! QUEBREM!",
		["EVERY WALL HAS EYES!"] = "TODA PAREDE TEM OLHOS!",
		["SPEAK THE CURSE WITH ME!"] = "PRONUNCIEM A MALDIÇÃO COMIGO!",
		["KNEEL. ALL OF YOU."] = "AJOELHEM-SE. TODOS VOCÊS.",
		["MY COURT WILL SING YOU DOWN!"] = "MINHA CORTE VAI CANTAR A SUA QUEDA!",
		["THE SEPULCHRE IS MINE, AND SO ARE YOU!"] = "O SEPULCRO É MEU, E VOCÊS TAMBÉM!",
		["THE MOON RISES AGAIN, AND IT IS MINE!"] = "A LUA NASCE DE NOVO, E ELA É MINHA!",
		["DRINK, MY CHILDREN!"] = "BEBAM, MEUS FILHOS!",
		["EVERY DROP RETURNS TO ME!"] = "TODA GOTA VOLTA PARA MIM!",
		["KNEEL BEFORE A CROWN WITH NO KING!"] = "AJOELHEM-SE DIANTE DE UMA COROA SEM REI!",
		["MY COURT RETURNS FROM THE GRAVE!"] = "MINHA CORTE VOLTA DA COVA!",
		["THE DARK CLOSES IN. THERE IS NOWHERE LEFT."] = "A ESCURIDÃO SE FECHA. NÃO HÁ MAIS PARA ONDE IR.",
		["I HAVE SEEN HOW YOU DIE. HOLD STILL."] = "EU VI COMO VOCÊS MORREM. FIQUEM QUIETOS.",
		["THE SKY ANSWERS ONLY ME!"] = "O CÉU RESPONDE SÓ A MIM!",
		["BREAK, AND BE SCATTERED!"] = "QUEBREM-SE E SEJAM ESPALHADOS!",
		["THREE OMENS FELL. I AM WHAT THEY WERE HIDING."] = "TRÊS PRESSÁGIOS CAÍRAM. EU SOU O QUE ELES ESCONDIAM.",
		["A THRONE OF ASH NEEDS A COURT!"] = "UM TRONO DE CINZAS PRECISA DE UMA CORTE!",
		["BURN, AND LET THE SKY CARRY YOUR ASHES!"] = "ARDAM, E QUE O CÉU LEVE AS SUAS CINZAS!",
		["IF I GO OUT, I TAKE THE WORLD'S LAST LIGHT WITH ME!"] = "SE EU ME APAGAR, LEVO COMIGO A ÚLTIMA LUZ DO MUNDO!",
		["ENOUGH! BURN!"] = "CHEGA! ARDAM!",
		["You are not worthy of my death."] = "Vocês não são dignos da minha morte.",
		["YOUR BANNER WILL HANG IN MY GULLET!"] = "SEU ESTANDARTE VAI PENDER DA MINHA GOELA!",
		["RISE, FALLEN STANDARD-BEARERS!"] = "LEVANTEM-SE, PORTA-ESTANDARTES CAÍDOS!",
		["EVERY OATH YOU SWORE IS ASH IN MY MOUTH!"] = "TODO JURAMENTO QUE FIZERAM É CINZA NA MINHA BOCA!",
		-- World boss podium (worldboss.lua)
		["Top damage: %s."] = "Mais dano: %s.",
		["Top healing: %s."] = "Mais cura: %s.",
		["Top tanking: %s."] = "Mais tanque: %s.",
		["World boss slain! %s"] = "Chefe mundial derrotado! %s",
		-- Spellbook: the Chaos spells' own descriptions (the first comment of each spell script; spellbook.lua)
		["Your companions leap at the target (range 7) and maul it, each for 1.5 bites at once."] =
			"Seus companheiros saltam sobre o alvo (alcance 7) e o dilaceram, cada um com 1,5 mordida de uma vez.",
		["Your companions leap at the target (range 7) and maul it in a frenzy, each for 3.3 bites at once (Feral Command: 1.5). 8 s cooldown."] =
			"Seus companheiros saltam sobre o alvo (alcance 7) e o dilaceram em frenesi, cada um com 3,3 mordidas de uma vez (Feral Command: 1,5). Recarga de 8 s.",
		["A howl calls the pack down on the quarry. Your companions leap at the target (range 7) and each bites every monster within 2 sqm of it, 3 bites apiece."] =
			"Um uivo chama a matilha sobre a presa. Seus companheiros saltam sobre o alvo (alcance 7) e cada um morde todos os monstros a até 2 sqm dele, 3 mordidas cada.",
		["The pack pounces. Your companions leap at the target (range 7) and each rends every monster within 1 sqm of it, 2 bites apiece."] =
			"A matilha ataca de salto. Seus companheiros saltam sobre o alvo (alcance 7) e cada um dilacera todos os monstros a até 1 sqm dele, 2 mordidas cada.",
		["A venom dart at the quarry the pack is circling."] =
			"Um dardo de veneno na presa que a matilha está cercando.",
		["Call your companion (a war wolf; 2 from level 400). Companions already out are called back to your side and healed for half their health."] =
			"Chame seu companheiro (um lobo de guerra; 2 a partir do nível 400). Os companheiros que já estão fora voltam para o seu lado e são curados em metade da vida.",
		["Pay 10%% of your current health; for 12 s Rage gets +10%% on top and every melee weapon hit also strikes up to 4 other enemies next to you for 40%% of the hit."] =
			"Pague 10%% da sua vida atual; por 12 s a Rage ganha +10%% a mais e todo golpe de arma corpo a corpo também atinge até 4 outros inimigos ao seu lado com 40%% do golpe.",
		["Leap next to the target (range 6) and bring the two-handed weapon down: heavy physical damage to everything in a 5x5 square around the target (about 1.6 times Skyfall Cleave per hit), from weapon attack and skill; every hit gets Rage; the slam staggers (50%% slow, 2.5 s). 10 s cooldown."] =
			"Salte para junto do alvo (alcance 6) e desça a arma de duas mãos: dano físico pesado em tudo num quadrado 5x5 ao redor do alvo (cerca de 1,6 vez o Skyfall Cleave por golpe), pela força da arma e pela habilidade; cada golpe dá Rage; o impacto atordoa (50%% de lentidão, 2,5 s). Recarga de 10 s.",
		["Leap next to the target (range 5) and bring the two-handed weapon down on it: physical damage to everything in a 3x3 square around the target, from weapon attack and skill."] =
			"Salte para junto do alvo (alcance 5) e desça a arma de duas mãos sobre ele: dano físico em tudo num quadrado 3x3 ao redor do alvo, pela força da arma e pela habilidade.",
		["For 20 s your minions deal 30%% more damage, take 25%% less and regenerate 3%% of their health every second."] =
			"Por 20 s seus lacaios causam 30%% mais dano, sofrem 25%% menos e regeneram 3%% da vida a cada segundo.",
		["Raise the Bone Golem, a hulking construct of bone (one at a time, on top of your skeletons). It slams every enemy next to it and taunts the monsters around it. With the golem out, the cast calls it back to your side and heals half of its health."] =
			"Ergue o Bone Golem, uma construção colossal de ossos (um por vez, além dos seus esqueletos). Ele golpeia todo inimigo ao seu lado e provoca os monstros ao redor. Com o golem fora, a conjuração o chama de volta para o seu lado e cura metade da vida dele.",
		["The skeleton nearest to the target (range 7) bursts apart: physical damage to every enemy within 2 sqm of it, plus 15%% of the skeleton's remaining health; you take 20%% less damage for 6 s. The skeleton is gone (raise another one). Needs a skeleton; the Bone Golem is never offered."] =
			"O esqueleto mais próximo do alvo (alcance 7) estoura: dano físico a todo inimigo a até 2 sqm dele, mais 15%% da vida restante do esqueleto; você sofre 20%% menos dano por 6 s. O esqueleto se vai (erga outro). Precisa de um esqueleto; o Bone Golem nunca é oferecido.",
		["Bones rise from the floor around you; every enemy within 2 sqm is struck."] =
			"Ossos se erguem do chão ao seu redor; todo inimigo a até 2 sqm é atingido.",
		["Three waves (earth, ice, earth) around the caster, the ice wave chills."] =
			"Três ondas (terra, gelo, terra) ao redor do conjurador; a onda de gelo congela.",
		["+20%% max health and steady regeneration for 20s."] =
			"+20%% de vida máxima e regeneração constante por 20 s.",
		["Heals the caster, party members and own summons within 3 sqm and removes harmful conditions."] =
			"Cura o conjurador, os membros do grupo e os próprios invocados a até 3 sqm e remove condições nocivas.",
		["A healing zone on the caster's tile; 8 pulses (1/s) heal allies standing within 3 sqm."] =
			"Uma zona de cura no quadrado do conjurador; 8 pulsos (1/s) curam os aliados a até 3 sqm.",
		["Summons 2 wolves (3 from level 200) for 40s."] =
			"Invoca 2 lobos (3 a partir do nível 200) por 40 s.",
		["Thorns erupt around the target for 3 pulses, rooting enemies in a 3x3 for 5s."] =
			"Espinhos brotam ao redor do alvo por 3 pulsos, prendendo os inimigos num 3x3 por 5 s.",
		["Toxic cloud around the caster, poisons everything it hits for 1.8 s; the poison moves to a nearby enemy if its target dies."] =
			"Nuvem tóxica ao redor do conjurador, envenena tudo que atinge por 1,8 s; o veneno passa a um inimigo próximo se o seu alvo morrer.",
		["A rotting dream settles on the target and eats at it for 2.4 s; it ignores armour and moves to a nearby enemy if the target dies."] =
			"Um sonho podre se assenta no alvo e o corrói por 2,4 s; ignora a armadura e passa a um inimigo próximo se o alvo morrer.",
		["A shared waking dream. The Illusionist and every party member within 7 sqm are healed 5 times, every 2 seconds (a heal over time that follows them: a member farther than 10 sqm or on another floor misses the pulse)."] =
			"Um sonho desperto compartilhado. O Illusionist e todo membro do grupo a até 7 sqm são curados 5 vezes, a cada 2 segundos (uma cura ao longo do tempo que os acompanha: quem estiver a mais de 10 sqm ou em outro andar perde o pulso).",
		["Death damage bolt, then a cursing damage-over-time (30%% of the bolt's damage over 1.8 s) and a short slow."] =
			"Raio de dano de morte, depois um dano de maldição ao longo do tempo (30%% do dano do raio em 1,8 s) e uma lentidão curta.",
		["Up to 3 decoys wearing the caster's outfit, they vanish after 10s."] =
			"Até 3 chamarizes com o visual do conjurador; somem depois de 10 s.",
		["The Illusionist heals the most hurt party member within 7 sqm (or the one named: saen spek \"Name\"), and a mirror image of the heal mends the next most hurt (the Illusionist included) for 25%% of it. Without a hurt party member it heals the Illusionist."] =
			"O Illusionist cura o membro do grupo mais ferido a até 7 sqm (ou o nomeado: saen spek \"Nome\"), e uma imagem de espelho da cura trata o próximo mais ferido (o Illusionist incluído) com 25%% dela. Sem um membro ferido no grupo, cura o próprio Illusionist.",
		["The glass of a mirror bursts; every enemy next to you is cut."] =
			"O vidro de um espelho estoura; todo inimigo ao seu lado é cortado.",
		["Needles of a dream, one violet hit on one target."] =
			"Agulhas de um sonho, um golpe violeta em um alvo.",
		["8s of invisibility plus a speed boost."] =
			"8 s de invisibilidade mais um ganho de velocidade.",
		["Drags monsters within 5 sqm next to the caster (monsters over 20000 max health are not moved), then two arcane-death implosions at 0.6s and 1.2s."] =
			"Arrasta os monstros a até 5 sqm para junto do conjurador (monstros com mais de 20000 de vida máxima não se movem), depois duas implosões arcanas de morte a 0,6 s e 1,2 s.",
		["Teleport to the far side of the target (range 5) and stab it with death damage."] =
			"Teletransporta-se para o outro lado do alvo (alcance 5) e o apunhala com dano de morte.",
		["Shadows gather for 0.9s, then erupt in a 7x7 circle around the cast position."] =
			"As sombras se reúnem por 0,9 s e depois irrompem num círculo 7x7 ao redor do ponto da conjuração.",
		["A holy sweep 3 sqm ahead."] =
			"Uma varredura sagrada 3 sqm à frente.",
		["A brand burned into a heretic: one heavy holy hit on one target."] =
			"Uma marca queimada num herege: um golpe sagrado pesado em um alvo.",
		["The Inquisitor brands one target (range 5) with a holy strike. For 8 seconds the target takes 20%% more holy damage from every source, the party's included."] =
			"O Inquisitor marca um alvo (alcance 5) com um golpe sagrado. Por 8 segundos o alvo sofre 20%% mais dano sagrado de todas as fontes, as do grupo incluídas.",
		["Holy fire bursts from the Inquisitor (circle of 3 sqm). It heals the Inquisitor for 10%% of the damage dealt, at most 5%% of its maximum health per cast."] =
			"Fogo sagrado irrompe do Inquisitor (círculo de 3 sqm). Cura o Inquisitor em 10%% do dano causado, no máximo 5%% da vida máxima por conjuração.",
		["A burst of zeal; every enemy within 2 sqm of you takes holy damage."] =
			"Uma explosão de zelo; todo inimigo a até 2 sqm de você sofre dano sagrado.",
		["Spend all chi on a shield of chi around a party member (or yourself) that absorbs damage for 8 s."] =
			"Gaste todo o chi num escudo de chi ao redor de um membro do grupo (ou de você) que absorve dano por 8 s.",
		["Hurl a chain of iron at your target; it links on to up to 4 more monsters close by."] =
			"Arremesse uma corrente de ferro no alvo; ela se prende a até 4 outros monstros por perto.",
		["Spend all chi on an iron-hard palm at the target next to you; it stuns a monster for 1-2.6 s and a player for 0.6-1 s."] =
			"Gaste todo o chi numa palma de ferro no alvo ao seu lado; atordoa um monstro por 1-2,6 s e um jogador por 0,6-1 s.",
		["Chant for 12 s; you and party members within 6 sqm take 8%% less damage while they stay near, and every pulse (2 s) heals them for level x 1 + fist x 26 (the Iron Sage's party heal)."] =
			"Entoe por 12 s; você e os membros do grupo a até 6 sqm sofrem 8%% menos dano enquanto ficarem perto, e a cada pulso (2 s) são curados em nível x 1 + fist x 26 (a cura de grupo do Iron Sage).",
		["The Juggernaut brings its weapon down on the target (range 3): one crushing blow to everything in a 5x5 square around it, from weapon attack and skill; every enemy hit is stunned (90%% slow) for 2.5 s."] =
			"O Juggernaut desce a arma sobre o alvo (alcance 3): um golpe esmagador em tudo num quadrado 5x5 ao redor dele, pela força da arma e pela habilidade; todo inimigo atingido fica atordoado (lentidão de 90%%) por 2,5 s.",
		["A shout that hurls a shockwave 3 sqm ahead."] =
			"Um grito que lança uma onda de choque 3 sqm à frente.",
		["+30%% melee skill, -30%% shield skill for 12s."] =
			"+30%% de habilidade corpo a corpo, -30%% de habilidade de escudo por 12 s.",
		["A hooked blow at the target next to you that opens it; it bleeds for 2 s, ignores armour and moves to a nearby enemy if the target dies."] =
			"Um golpe com gancho no alvo ao seu lado que o abre; ele sangra por 2 s, ignora a armadura e passa a um inimigo próximo se o alvo morrer.",
		["Shockwave (5x5) that deals physical damage and staggers enemies (heavy slow for 3s)."] =
			"Onda de choque (5x5) que causa dano físico e faz os inimigos cambalearem (lentidão forte por 3 s).",
		["+40%% shielding for 12 s. No pacify and no lock on other spells: the weapon keeps swinging."] =
			"+40%% de escudo por 12 s. Sem pacificar e sem travar outras magias: a arma continua golpeando.",
		["Jump next to the target (range 5) and strike it with weapon attack and skill."] =
			"Salte para junto do alvo (alcance 5) e golpeie-o com a força da arma e a habilidade.",
		["A cleave that tears a line 4 sqm long towards the target."] =
			"Um golpe amplo que rasga uma linha de 4 sqm em direção ao alvo.",
		["Two crushing blows (0 / 0.6s) in a 7x7 circle; enemies are slowed 70%% for 4s."] =
			"Dois golpes esmagadores (0 / 0,6 s) num círculo 7x7; os inimigos ficam 70%% mais lentos por 4 s.",
		["Taunts every monster within 4 sqm and slows them 25%% for 6s. The knight gains Iron Will for 8s: 25%% less damage taken and +15%% shielding."] =
			"Provoca todo monstro a até 4 sqm e os deixa 25%% mais lentos por 6 s. O knight ganha Iron Will por 8 s: 25%% menos dano sofrido e +15%% de escudo.",
		["Three spinning strikes (0 / 0.4 / 0.8s) against everything adjacent. Uses weapon attack and skill."] =
			"Três golpes giratórios (0 / 0,4 / 0,8 s) contra tudo que estiver adjacente. Usa a força da arma e a habilidade.",
		["Up to 3 corpses within 3 sqm of the target (range 7) burst; each burst hits every enemy within 1 sqm of it with death damage. Needs a usable corpse (no loot inside, yours, your party's or nobody's); without one the spell fails and costs nothing. The corpses are consumed."] =
			"Até 3 cadáveres a até 3 sqm do alvo (alcance 7) estouram; cada explosão atinge todo inimigo a até 1 sqm dela com dano de morte. Precisa de um cadáver utilizável (sem saque dentro, seu, do seu grupo ou de ninguém); sem um, a magia falha e não custa nada. Os cadáveres são consumidos.",
		["Drain the target's life (range 5): three death strikes half a second apart; you heal for half of the damage they deal."] =
			"Drene a vida do alvo (alcance 5): três golpes de morte com meio segundo de intervalo; você se cura em metade do dano que eles causam.",
		["Rot the target's soul (range 6): heavy death damage every second for 6 s. If the target dies before the rot ends, the rest jumps to the nearest enemy within 3 sqm. A recast on the same target restarts it."] =
			"Apodreça a alma do alvo (alcance 6): dano de morte pesado a cada segundo por 6 s. Se o alvo morrer antes de a podridão acabar, o resto salta para o inimigo mais próximo a até 3 sqm. Conjurar de novo no mesmo alvo a reinicia.",
		["A quick strike at the target next to you that builds 2 chi. The Monk's builder."] =
			"Um golpe rápido no alvo ao seu lado que gera 2 de chi. O gerador do Monge.",
		["A finisher: all your chi leaves in a line 4 sqm long; the damage grows with the chi spent."] =
			"Um finalizador: todo o seu chi sai numa linha de 4 sqm; o dano cresce com o chi gasto.",
		["A heel that cleaves the target next to you and builds 1 chi."] =
			"Um calcanhar que racha o alvo ao seu lado e gera 1 de chi.",
		["A knuckle strike at the target next to you that builds 1 chi."] =
			"Um golpe de nó dos dedos no alvo ao seu lado que gera 1 de chi.",
		["Breathe the chi in and heal; the heal grows with the chi spent (the Iron Sage's heal keeps healing for 6 s)."] =
			"Inspire o chi e cure-se; a cura cresce com o chi gasto (a cura do Iron Sage continua curando por 6 s).",
		["A finisher wave of mist 3 sqm ahead."] =
			"Um finalizador: uma onda de névoa 3 sqm à frente.",
		["An open palm on the target next to you sends a shockwave through every monster within 2 sqm of it."] =
			"Uma palma aberta no alvo ao seu lado envia uma onda de choque por todo monstro a até 2 sqm dele.",
		["A stomp that shakes every enemy next to you and builds 1 chi."] =
			"Uma pisada que sacode todo inimigo ao seu lado e gera 1 de chi.",
		["A finisher that spends all your chi in one blow at the target next to you."] =
			"Um finalizador que gasta todo o seu chi num só golpe no alvo ao seu lado.",
		["A heavy palm strike that spends all chi; the damage grows with the chi spent."] =
			"Um golpe de palma pesado que gasta todo o chi; o dano cresce com o chi gasto.",
		["An open palm that sends a wave over the 3 x 2 sqm in front of you and builds 1 chi."] =
			"Uma palma aberta que envia uma onda sobre os 3 x 2 sqm à sua frente e gera 1 de chi.",
		["A spinning kick that spends all chi and hits everything next to you."] =
			"Um chute giratório que gasta todo o chi e atinge tudo ao seu lado.",
		["A brand of blight that burns in the target for 2.4 s; it ignores armour and moves to a nearby enemy if the target dies."] =
			"Uma marca de praga que queima dentro do alvo por 2,4 s; ignora a armadura e passa a um inimigo próximo se o alvo morrer.",
		["Rot the target's soul (range 6): heavy death damage every 0.4 s for 2.4 s, the first tick at once. If the target dies before the rot ends, the rest moves to a nearby enemy within 3 sqm. A recast on the same target restarts it."] =
			"Apodreça a alma do alvo (alcance 6): dano de morte pesado a cada 0,4 s por 2,4 s, o primeiro pulso na hora. Se o alvo morrer antes do fim, o resto passa a um inimigo próximo a até 3 sqm. Um novo uso no mesmo alvo reinicia o efeito.",
		["The bones of your target burst outward; it and every monster next to it are cut by the shards."] =
			"Os ossos do alvo estouram para fora; ele e todo monstro ao lado dele são cortados pelos estilhaços.",
		["Hurl a spear of bone at the target (range 5). Physical damage; the creature right behind the target (seen from you) takes half of it. The Necromancer line's filler."] =
			"Arremesse uma lança de osso no alvo (alcance 5). Dano físico; a criatura logo atrás do alvo (vista de você) sofre metade dele. O tapa-buraco da linha Necromante.",
		["The ceiling of a crypt falls on the target and every enemy within 2 sqm of it."] =
			"O teto de uma cripta desaba sobre o alvo e todo inimigo a até 2 sqm dele.",
		["The grave breathes out around you; every enemy within 3 sqm takes death damage."] =
			"A cova exala ao seu redor; todo inimigo a até 3 sqm sofre dano de morte.",
		["The grave wails at the target; every enemy within 2 sqm of it takes death damage."] =
			"A cova geme para o alvo; todo inimigo a até 2 sqm dele sofre dano de morte.",
		["A bolt of bone marrow, one death hit on one target."] =
			"Um raio de tutano de osso, um golpe de morte em um alvo.",
		["Raise minions from the corpses around you (up to 4 sqm), or one from nothing for twice the mana."] =
			"Erga lacaios dos cadáveres ao seu redor (até 4 sqm), ou um do nada pelo dobro da mana.",
		["A risen archer joins you: a fragile ranged minion (range 5, physical arrows) that hits harder than a skeleton. One minion per cast. You can have only a few minions of all kinds at once (3 for the Necromancer); at the limit the oldest one crumbles first (no corpse, no loot). Health and hits scale with your level and magic level; the minion hits the creature you target."] =
			"Um arqueiro erguido se junta a você: um lacaio de longo alcance frágil (alcance 5, flechas físicas) que bate mais forte que um esqueleto. Um lacaio por conjuração. Você só pode ter alguns lacaios de todos os tipos ao mesmo tempo (3 para o Necromante); no limite, o mais antigo se desfaz primeiro (sem cadáver, sem saque). A vida e os golpes crescem com seu nível e nível mágico; o lacaio ataca a criatura que você mira.",
		["A risen mage joins you: a fragile caster minion (range 4, energy bolts) that hits harder than a skeleton. One minion per cast. You can have only a few minions of all kinds at once (3 for the Necromancer); at the limit the oldest one crumbles first (no corpse, no loot). Health and hits scale with your level and magic level; the minion hits the creature you target."] =
			"Um mago erguido se junta a você: um lacaio conjurador frágil (alcance 4, raios de energia) que bate mais forte que um esqueleto. Um lacaio por conjuração. Você só pode ter alguns lacaios de todos os tipos ao mesmo tempo (3 para o Necromante); no limite, o mais antigo se desfaz primeiro (sem cadáver, sem saque). A vida e os golpes crescem com seu nível e nível mágico; o lacaio ataca a criatura que você mira.",
		["A sturdy bone warrior rises next to you: a melee minion (range 1, physical) with the most health of the three. One minion per cast. You can have only a few minions of all kinds at once (3 for the Necromancer); at the limit the oldest one crumbles first (no corpse, no loot). Health and hits scale with your level and magic level; the minion hits the creature you target."] =
			"Um guerreiro de osso robusto se ergue ao seu lado: um lacaio corpo a corpo (alcance 1, físico) com mais vida dos três. Um lacaio por conjuração. Você só pode ter alguns lacaios de todos os tipos ao mesmo tempo (3 para o Necromante); no limite, o mais antigo se desfaz primeiro (sem cadáver, sem saque). A vida e os golpes crescem com seu nível e nível mágico; o lacaio ataca a criatura que você mira.",
		["A beam that rends everything in a line 6 sqm long towards the target."] =
			"Um raio que dilacera tudo numa linha de 6 sqm em direção ao alvo.",
		["Bone shards that burst in a circle at the target."] =
			"Estilhaços de osso que estouram num círculo no alvo.",
		["Curse the target (range 6) for 12 s: it takes 15%% more damage from everyone and rots (death damage every 0.25 s, 10 ticks, the first at once; the rot moves to a nearby enemy if the target dies). The Lich's curse amplifies by 25%%, rots harder and also curses up to 2 more enemies within 2 sqm of the target."] =
			"Amaldiçoe o alvo (alcance 6) por 12 s: ele sofre 15%% mais dano de todos e apodrece (dano de morte a cada 0,25 s, 10 pulsos, o primeiro na hora; a podridão passa a um inimigo próximo se o alvo morrer). A maldição do Lich amplifica em 25%%, apodrece mais forte e também amaldiçoa até 2 inimigos a mais a até 2 sqm do alvo.",
		["A cold wind of the dead over the 3 x 3 sqm in front of you."] =
			"Um vento frio dos mortos sobre os 3 x 3 sqm à sua frente.",
		["Step through the shadows behind your target and stab it."] =
			"Atravesse as sombras até as costas do alvo e o apunhale.",
		["A fan of shurikens at your target and up to 4 more monsters near it."] =
			"Um leque de shurikens no alvo e em até 4 monstros por perto.",
		["A storm of shurikens at your target and up to 8 more monsters within 4 sqm of it, two ranged weapon strikes each, 0.5 s apart (1.1 times a Barrage strike)."] =
			"Uma tempestade de shurikens no alvo e em até 8 monstros a até 4 sqm dele, dois golpes de arma à distância cada, com 0,5 s de intervalo (1,1 vez um golpe do Barrage).",
		["A bomb that bursts in a cloud around the caster."] =
			"Uma bomba que estoura numa nuvem ao redor do conjurador.",
		["A volley that lands in a circle of 2 sqm around the target."] =
			"Uma saraivada que cai num círculo de 2 sqm ao redor do alvo.",
		["Consecrates the ground around the caster for 6s, and the zone follows the caster. Each second holy damage hits enemies within 2 sqm of the caster, and allies (party, own summons, caster) within 2 sqm of the caster are healed a little."] =
			"Consagra o chão ao redor do conjurador por 6 s, e a zona acompanha o conjurador. A cada segundo dano sagrado atinge os inimigos a até 2 sqm do conjurador, e os aliados (grupo, invocados próprios, conjurador) a até 2 sqm do conjurador são curados um pouco.",
		["Cleanses harmful conditions and grants 8s of strong regeneration."] =
			"Purifica condições nocivas e dá 8 s de regeneração forte.",
		["A volley of arrows in a line 6 sqm long."] =
			"Uma saraivada de flechas numa linha de 6 sqm.",
		["Single target holy bolt, the paladin's filler. Scales with distance skill x weapon attack (the bow's own)."] =
			"Raio sagrado em alvo único, o tapa-buraco do paladin. Escala com habilidade à distância x força da arma (a do próprio arco).",
		["Heavy holy strike, +50%% damage against targets below 25%% health."] =
			"Golpe sagrado pesado, +50%% de dano contra alvos abaixo de 25%% de vida.",
		["A 7 sqm line of spears hitting everything in it. Every target takes a full Dawnpiercer hit. Scales with distance skill x weapon attack."] =
			"Uma linha de lanças de 7 sqm que atinge tudo nela. Todo alvo sofre um golpe cheio de Dawnpiercer. Escala com habilidade à distância x força da arma.",
		["3 volleys of 4 holy arrows, every arrow strikes the target. Scales with distance skill x weapon attack."] =
			"3 saraivadas de 4 flechas sagradas, toda flecha atinge o alvo. Escala com habilidade à distância x força da arma.",
		["A spear of sunlight, a heavy holy hit on one target."] =
			"Uma lança de luz do sol, um golpe sagrado pesado em um alvo.",
		["+25%% distance skill for 12 s. No slow and no lock on other spells: the bow keeps firing."] =
			"+25%% de habilidade à distância por 12 s. Sem lentidão e sem travar outras magias: o arco continua disparando.",
		["Two heavy holy strikes at the target 0.6 s apart, each 1.3 times Final Verdict's; +50%% against a target below 25%% health, checked for each strike. 12 s cooldown."] =
			"Dois golpes sagrados pesados no alvo com 0,6 s de intervalo, cada um 1,3 vez o de Final Verdict; +50%% contra alvo abaixo de 25%% de vida, conferido a cada golpe. Recarga de 12 s.",
		["For 30 seconds your critical chance grows while you take no damage."] =
			"Por 30 segundos sua chance de crítico cresce enquanto você não sofre dano.",
		["For 3 seconds the next melee hit you take is parried and answered with a strike, every other hit you take is 30%% smaller, and the monsters within 3 sqm turn on you (the Samurai is the line's duelist off-tank)."] =
			"Por 3 segundos o próximo golpe corpo a corpo que você sofrer é aparado e respondido com um golpe, todo outro golpe que você sofrer é 30%% menor, e os monstros a até 3 sqm se voltam contra você (o Samurai é o off-tank duelista da linha).",
		["Draw and cut wide; the target and every monster in front of you are struck."] =
			"Saque e corte amplo; o alvo e todo monstro à sua frente são atingidos.",
		["Gather for a moment, then cut your target with one heavy draw strike."] =
			"Concentre-se por um instante e corte o alvo com um único saque pesado.",
		["The Sentinel raises its shield and its faith: for 5 seconds it takes 40%% less damage. Needs a shield in hand."] =
			"O Sentinel ergue o escudo e a fé: por 5 segundos sofre 40%% menos dano. Precisa de um escudo na mão.",
		["A slam of your shield arm at the target next to you, holy damage from your weapon."] =
			"Uma pancada do braço do escudo no alvo ao seu lado, dano sagrado pela sua arma.",
		["A great heal on one party member within 5 sqm: 35%% of its maximum health + magic level x 10. Say a name to choose (saen gal manh \"Name\"); without one it goes to the party member (or the Sentinel) with the lowest health share. Long cooldown."] =
			"Uma grande cura em um membro do grupo a até 5 sqm: 35%% da vida máxima dele + nível mágico x 10. Diga um nome para escolher (saen gal manh \"Nome\"); sem um, vai para o membro do grupo (ou o Sentinel) com a menor fatia de vida. Recarga longa.",
		["The rampart shakes; every enemy within 2 sqm of you takes holy damage."] =
			"A muralha treme; todo inimigo a até 2 sqm de você sofre dano sagrado.",
		["The Sentinel calls every monster within 4 sqm to face it (taunt) and slows them 25%% for 6 seconds. Only monsters that are not player summons; players are never touched."] =
			"O Sentinel chama todo monstro a até 4 sqm para encará-lo (provocar) e os deixa 25%% mais lentos por 6 segundos. Só monstros que não são invocados de jogadores; jogadores nunca são tocados.",
		["Drive your shield forward; a wave of holy force hits your target and everything in front of you."] =
			"Empurre o escudo para a frente; uma onda de força sagrada atinge o alvo e tudo à sua frente.",
		["Strike a nerve of the target next to you: 1 chi, and a stack of Pressure Points on it (+5%% damage from Monks, up to 5 stacks, 8 s)."] =
			"Atinja um nervo do alvo ao seu lado: 1 de chi, e um acúmulo de Pressure Points nele (+5%% de dano dos Monks, até 5 acúmulos, 8 s).",
		["A shadow-wrapped strike that leaps from your target to up to 4 more monsters nearby."] =
			"Um golpe envolto em sombra que salta do alvo para até 4 monstros por perto.",
		["Spend all chi on a flurry of blows at the target next to you: 2 + 1 per chi spent."] =
			"Gaste todo o chi numa saraivada de golpes no alvo ao seu lado: 2 + 1 por chi gasto.",
		["Dash up to 4 sqm in the facing direction (stops at the first blocked tile) plus 2.5s of speed."] =
			"Avance até 4 sqm na direção em que olha (para no primeiro quadrado bloqueado) mais 2,5 s de velocidade.",
		["Every armed mine you threw goes off, 0.1 s apart, oldest first."] =
			"Toda mina armada que você lançou explode, com 0,1 s de intervalo, a mais antiga primeiro.",
		["Caster and party members within 5 sqm get +10%% melee/distance/magic and speed for 12s."] =
			"O conjurador e os membros do grupo a até 5 sqm ganham +10%% de corpo a corpo/distância/magia e velocidade por 12 s.",
		["Throws a mine up to 4 sqm (onto your attack target, else straight ahead). It arms after 0.8 s and waits for Detonate Mines or its 8 s fuse; then a burst hits up to 8 enemies within 2 sqm for 1.15 times a trap's hit. At most 5 mines (the oldest goes). The element works as for Snare Trap (kah snar \"ice\")."] =
			"Lança uma mina até 4 sqm (no seu alvo de ataque, senão direto à frente). Ela arma depois de 0,8 s e espera por Detonate Mines ou pelo pavio de 8 s; então uma explosão atinge até 8 inimigos a até 2 sqm com 1,15 vez o golpe de uma armadilha. No máximo 5 minas (a mais antiga se vai). O elemento funciona como no Snare Trap (kah snar \"ice\").",
		["Pings every monster within 12 sqm on the caster's floor (max 15 marked) and reports the nearest."] =
			"Marca todo monstro a até 12 sqm no andar do conjurador (no máximo 15 marcados) e avisa qual é o mais próximo.",
		["Throws a trap up to 4 sqm (onto your attack target, else straight ahead). It arms after 0.6 s; the first monster within 1 sqm sets it off: a burst hits up to 8 enemies within 2 sqm. At most 3 traps (the oldest goes); a trap lasts 20 s."] =
			"Lança uma armadilha até 4 sqm (no seu alvo de ataque, senão direto à frente). Ela arma depois de 0,6 s; o primeiro monstro a até 1 sqm a dispara: uma explosão atinge até 8 inimigos a até 2 sqm. No máximo 3 armadilhas (a mais antiga se vai); uma armadilha dura 20 s.",
		["Mana shield for 15s plus mana regeneration while it lasts."] =
			"Escudo de mana por 15 s mais regeneração de mana enquanto durar.",
		["Every class, from level 1, no mana. A 3 s channel, then a portal home and a return portal beside the temple. 60 s cooldown."] =
			"Toda classe, desde o nível 1, sem mana. Uma canalização de 3 s, depois um portal para casa e um portal de volta ao lado do templo. Recarga de 60 s.",
		["Switches the vigil on or off. While on it reserves 20%% of your maximum mana, and you and your party members within 5 sqm regain 1%% of their maximum mana every second (not in a rift with Parched Veins)."] =
			"Liga ou desliga a vigília. Enquanto ligada, reserva 20%% da sua mana máxima, e você e os membros do grupo a até 5 sqm recuperam 1%% da mana máxima a cada segundo (não num rift com Parched Veins).",
		["Switches the vigil on or off. While on it reserves 20%% of your maximum mana, and you and your party members within 5 sqm move 15%% faster."] =
			"Liga ou desliga a vigília. Enquanto ligada, reserva 20%% da sua mana máxima, e você e os membros do grupo a até 5 sqm andam 15%% mais rápido.",
		["Switches the vigil on or off. While on it reserves 35%% of your maximum mana, and you and your party members within 5 sqm take 6%% less damage (not on top of the Templar line's defence aura: the stronger counts)."] =
			"Liga ou desliga a vigília. Enquanto ligada, reserva 35%% da sua mana máxima, e você e os membros do grupo a até 5 sqm sofrem 6%% menos dano (não somado à aura de defesa da linha Templário: vale a mais forte).",
		["Switches the vigil on or off. While on it reserves 35%% of your maximum mana, and you and your party members within 5 sqm deal 5%% more damage (not on top of Inspiring Illusion: the stronger counts)."] =
			"Liga ou desliga a vigília. Enquanto ligada, reserva 35%% da sua mana máxima, e você e os membros do grupo a até 5 sqm causam 5%% mais dano (não somado ao Inspiring Illusion: vale o mais forte).",
		["Three waves (fire, energy, fire) rolling out from the caster over 6x6 area."] =
			"Três ondas (fogo, energia, fogo) saindo do conjurador numa área de 6x6.",
		["Hits the target, then jumps to up to 3 more monsters within 3 sqm (full damage on every jump)."] =
			"Atinge o alvo e salta para até 3 monstros a mais a até 3 sqm (dano total em cada salto).",
		["A blood curse that burns the target for 2.4 s; it ignores armour and moves to a nearby enemy if the target dies."] =
			"Uma maldição de sangue que queima o alvo por 2,4 s; ignora a armadura e passa a um inimigo próximo se o alvo morrer.",
		["Ice burst around the caster, chills everything it hits."] =
			"Explosão de gelo ao redor do conjurador, congela tudo que atinge.",
		["Doomtide in ice. Three waves (ice, energy, ice) rolling out from the caster over a 6x6 area; the energy wave in the middle. 13 s cooldown."] =
			"Doomtide em gelo. Três ondas (gelo, energia, gelo) saindo do conjurador numa área de 6x6; a onda de energia no meio. Recarga de 13 s.",
		["Freezing zone on the target's position, 6 pulses over 5s, enemies inside are heavily slowed."] =
			"Zona gélida na posição do alvo, 6 pulsos em 5 s; os inimigos dentro ficam muito lentos.",
		["Single target fire bolt that leaves the target burning for 1.8 s (30%% of the bolt's damage); the burn moves to a nearby enemy if the target dies."] =
			"Raio de fogo em um alvo que o deixa queimando por 1,8 s (30%% do dano do raio); a queimadura passa a um inimigo próximo se o alvo morrer.",
		["Marks the target's position, the meteor lands 1.2s later (fire, 5x5) and sets enemies ablaze for 1.8 s (30%% of the meteor's damage)."] =
			"Marca a posição do alvo, o meteoro cai 1,2 s depois (fogo, 5x5) e incendeia os inimigos por 1,8 s (30%% do dano do meteoro).",
		["A bell tolls over the target; every enemy within 2 sqm of it takes holy damage."] =
			"Um sino dobra sobre o alvo; todo inimigo a até 2 sqm dele sofre dano sagrado.",
		["A swung censer; every enemy next to you takes holy damage."] =
			"Um incensário balançado; todo inimigo ao seu lado sofre dano sagrado.",
		["Hallows the ground under the Templar for 6 seconds. Each second holy damage hits enemies within 2 sqm of the cast tile, and allies standing in it (party, own summons, the Templar) are healed a little."] =
			"Santifica o chão sob o Templário por 6 segundos. A cada segundo dano sagrado atinge os inimigos a até 2 sqm do quadrado da conjuração, e os aliados que estiverem nele (grupo, invocados próprios, o Templário) são curados um pouco.",
		["A blessed cut at the target next to you, holy damage from your weapon."] =
			"Um corte abençoado no alvo ao seu lado, dano sagrado pela sua arma.",
		["A lance of light through a line 5 sqm long towards the target."] =
			"Uma lança de luz por uma linha de 5 sqm em direção ao alvo.",
		["Holy fire that burns on the target for 2 s; it ignores armour and moves to a nearby enemy if the target dies."] =
			"Fogo sagrado que queima no alvo por 2 s; ignora a armadura e passa a um inimigo próximo se o alvo morrer.",
		["A lash of penance over the 3 x 2 sqm in front of you."] =
			"Um açoite de penitência sobre os 3 x 2 sqm à sua frente.",
		["A hammer-blow of light on one target within 3 sqm. The Templar line's holy filler (cooldown 2 s)."] =
			"Uma martelada de luz em um alvo a até 3 sqm. O tapa-buraco sagrado da linha Templário (recarga de 2 s).",
		["The ground under you flares with holy light three times; everything within 2 sqm is burned."] =
			"O chão sob você faísca com luz sagrada três vezes; tudo a até 2 sqm é queimado.",
		["The sanctum passes sentence: one very heavy holy hit on one target."] =
			"O santuário profere a sentença: um golpe sagrado muito pesado em um alvo.",
		["The Templar's self heal. Restores 8%% of the maximum health + level / 5 + magic level x 4."] =
			"A autocura do Templário. Restaura 8%% da vida máxima + nível / 5 + nível mágico x 4.",
		["Spin with your blades and cut every monster next to you."] =
			"Gire com suas lâminas e corte todo monstro ao seu lado.",
		["A wide arc in front of you, towards the target, a melee weapon strike on each."] =
			"Um arco amplo à sua frente, em direção ao alvo, um golpe de arma corpo a corpo em cada um.",
		["Throw a fan of knives at your target and up to 5 more monsters around you."] =
			"Arremesse um leque de facas no alvo e em até 5 monstros a mais ao seu redor.",
		["A quick cut at the target next to you, a melee weapon strike."] =
			"Um corte rápido no alvo ao seu lado, um golpe de arma corpo a corpo.",
		["A heavy finishing thrust at the target next to you, a melee weapon strike."] =
			"Uma estocada final pesada no alvo ao seu lado, um golpe de arma corpo a corpo.",
		["For 20 seconds your weapon hits poison the target."] =
			"Por 20 segundos os golpes da sua arma envenenam o alvo.",
		["Blades fall in a circle of 2 sqm around the target, a ranged weapon strike on each."] =
			"Lâminas caem num círculo de 2 sqm ao redor do alvo, um golpe de arma à distância em cada um.",
		["Heals you for your level / 2 + magic level x 20 + 5%% of your maximum health, 30%% more while Shadow Veil is up. Healing does not end the veil."] =
			"Cura você em nível / 2 + nível mágico x 20 + 5%% da sua vida máxima, 30%% a mais enquanto o Shadow Veil está ativo. Curar não encerra o véu.",
		["Vanish for 4 seconds; monsters lose you and your first weapon hit out of it is a critical hit."] =
			"Desapareça por 4 segundos; os monstros perdem você de vista e o primeiro golpe de arma que você der saindo dele é crítico.",
		["Steel you do not see. For 15 s your melee and distance skill are 20%% higher and you dodge 10 points more weapon hits."] =
			"Aço que você não vê. Por 15 s sua habilidade corpo a corpo e à distância fica 20%% maior e você esquiva 10 pontos a mais de golpes de arma.",
		["Throw a shuriken at one target; physical damage from your sword or distance skill."] =
			"Arremesse um shuriken em um alvo; dano físico pela sua habilidade de espada ou de distância.",
		["A coiled blade of venom; the target is poisoned for 2 s, and the poison ignores armour and moves to a nearby enemy if the target dies."] =
			"Uma lâmina enrolada de veneno; o alvo fica envenenado por 2 s, e o veneno ignora a armadura e passa a um inimigo próximo se o alvo morrer.",
		-- Spellbook: generated descriptions of the stock spells and the scaling text (spellbook.lua)
		["Spells for Level %d"] = "Magias do Nível %d",
		["Increases your speed."] = "Aumenta a sua velocidade.",
		["Makes you invisible."] = "Deixa você invisível.",
		["Damage drains your mana before your health."] = "O dano drena a sua mana antes da sua vida.",
		["Creates light around you."] = "Cria luz ao seu redor.",
		["Slows the target down."] = "Deixa o alvo mais lento.",
		["Regenerates health and mana over time."] = "Regenera vida e mana com o tempo.",
		["Temporarily raises your skills."] = "Aumenta suas habilidades por um tempo.",
		["Prevents the target from attacking."] = "Impede o alvo de atacar.",
		["Lets you move up or down one floor in the direction you face."] = "Deixa você subir ou descer um andar na direção para a qual olha.",
		["Shows the direction and distance of a player you name."] = "Mostra a direção e a distância de um jogador que você nomear.",
		["Takes you up to the floor above from a rope spot."] = "Leva você ao andar de cima a partir de um ponto de corda.",
		["Makes the monsters around you target you."] = "Faz os monstros ao seu redor mirarem em você.",
		["Makes the monster you target attack you."] = "Faz o monstro que você mira atacar você.",
		["Reveals invisible creatures around you."] = "Revela as criaturas invisíveis ao seu redor.",
		["Gives you the look of a creature."] = "Dá a você a aparência de uma criatura.",
		["Conjures %d x '%s'."] = "Conjura %d x '%s'.",
		["Conjures '%s'."] = "Conjura '%s'.",
		["Conjures an item."] = "Conjura um item.",
		["Summons a creature to fight for you."] = "Invoca uma criatura para lutar por você.",
		["Creates %s fields around the target."] = "Cria campos %s ao redor do alvo.",
		["Creates a wall of %s fields."] = "Cria uma parede de campos %s.",
		["Creates a %s field on the target tile."] = "Cria um campo %s no quadrado do alvo.",
		["Creates magic barriers around the target."] = "Cria barreiras mágicas ao redor do alvo.",
		["Creates a wall of magic barriers."] = "Cria uma parede de barreiras mágicas.",
		["Creates a magic barrier on the target tile."] = "Cria uma barreira mágica no quadrado do alvo.",
		["Single-target %s damage."] = "Dano %s em alvo único.",
		["%s damage in front of you (%s)."] = "Dano %s à sua frente (%s).",
		["%s damage around you."] = "Dano %s ao seu redor.",
		["Area %s damage at the target."] = "Dano %s em área no alvo.",
		["%s damage."] = "Dano %s.",
		["Heals the target."] = "Cura o alvo.",
		["Heals the target and cures %s."] = "Cura o alvo e remove %s.",
		["Heals you and allies around you."] = "Cura você e os aliados ao seu redor.",
		["Heals you and allies around you and cures %s."] = "Cura você e os aliados ao seu redor e remove %s.",
		["Heals you."] = "Cura você.",
		["Heals you and cures %s."] = "Cura você e remove %s.",
		["Raises %s of %s."] = "Aumenta %s para %s.",
		["Increases the speed of you and your party members."] = "Aumenta a velocidade de você e dos membros do seu grupo.",
		["%s for %s."] = "%s por %s.",
		["Cures %s."] = "Remove %s.",
		["Support spell."] = "Magia de apoio.",
		["Utility spell."] = "Magia utilitária.",
		["[element] physical"] = "físico",
		["[element] fire"] = "de fogo",
		["[element] ice"] = "de gelo",
		["[element] energy"] = "de energia",
		["[element] earth"] = "de terra",
		["[element] death"] = "de morte",
		["[element] holy"] = "sagrado",
		["[element] drown"] = "de afogamento",
		["[element] life drain"] = "de dreno de vida",
		["[element] mana drain"] = "de dreno de mana",
		["[shape] beam"] = "raio",
		["[shape] wave"] = "onda",
		["[join] and"] = "e",
		["[cure] poison"] = "o veneno",
		["[cure] burning"] = "a queimadura",
		["[cure] electrification"] = "a eletrificação",
		["[cure] paralysis"] = "a paralisia",
		["[cure] curse"] = "a maldição",
		["[cure] bleeding"] = "o sangramento",
		["[cure] drowning"] = "o afogamento",
		["[cure] freezing"] = "o congelamento",
		["[cure] dazzle"] = "o ofuscamento",
		["[cure] invisibility"] = "a invisibilidade",
		["[stat] magic level"] = "o nível mágico",
		["[stat] melee skills"] = "as habilidades de combate corpo a corpo",
		["[stat] distance skill"] = "a habilidade à distância",
		["[stat] shielding"] = "o escudo",
		["[stat] maximum health"] = "a vida máxima",
		["[stat] maximum mana"] = "a mana máxima",
		["[target] you and your party members"] = "você e os membros do seu grupo",
		["[target] you"] = "você",
		["fist skill x fist attack (or a staff)"] = "habilidade de punho x ataque de punho (ou um cajado)",
		["skill x weapon attack, magic level"] = "habilidade x ataque da arma, nível mágico",
		["distance skill x weapon attack"] = "habilidade à distância x ataque da arma",
		["skill x weapon attack"] = "habilidade x ataque da arma",
		-- Templar aura buff (chaos_buffs.lua)
		["Your %s Aura"] = "Sua Aura de %s",
		["%s's Aura"] = "Aura de %s",
		["Under your %s aura: %d%% less damage taken"] = "Sob a sua aura de %s: %d%% menos dano sofrido",
		["Under %s's %s aura: %d%% less damage taken"] = "Sob a aura de %s (%s): %d%% menos dano sofrido",
		["Under a Templar's %s aura: %d%% less damage taken"] = "Sob a aura de um Templário (%s): %d%% menos dano sofrido",
		[", %.1f%% of your maximum health back every second"] = ", %.1f%% da sua vida máxima de volta a cada segundo",
		[" (Bastion)"] = " (Bastião)",
		-- Hideout: window texts, results, store unlock (hideout.lua, hideout_core.lua, hideout_config.lua)
		["Private"] = "Privado",
		["Friends"] = "Amigos",
		["Public"] = "Público",
		["Only you."] = "Só você.",
		["You, your VIP list and your party."] = "Você, a sua lista VIP e o seu grupo.",
		["Friends and your guild."] = "Amigos e a sua guild.",
		["Everyone; listed in the showcase."] = "Todos; listado na vitrine.",
		["Cracked flagstones and soot-black walls."] = "Lajes rachadas e paredes negras de fuligem.",
		["Obsidian floors still warm from the Descent."] = "Pisos de obsidiana ainda quentes da Descent.",
		["Pale marble where the Choir keeps its silences."] = "Mármore pálido onde o Choir guarda os seus silêncios.",
		["Moss and roots behind a living wall."] = "Musgo e raízes atrás de uma parede viva.",
		["Every character"] = "Todo personagem",
		["Achievement: %s"] = "Conquista: %s",
		["Event: %s"] = "Evento: %s",
		["Unknown"] = "Desconhecido",
		["Ember Descent: slay its boss"] = "Ember Descent: derrote o seu chefe",
		["Trophy: slay %s"] = "Troféu: derrote %s",
		["A trophy of your own kills"] = "Um troféu das suas próprias mortes",
		["Defend a town from an invasion"] = "Defenda uma cidade de uma invasão",
		["Slay 10 Treasure Goblins"] = "Derrote 10 Treasure Goblins",
		["Defend 5 invasions"] = "Defenda 5 invasões",
		["%s is locked: %s."] = "%s está bloqueado: %s.",
		["%s moved."] = "%s movido.",
		["%s removed."] = "%s removido.",
		["The decoration was removed."] = "A decoração foi removida.",
		["%s holds %d decorations; put %d away first."] = "%s comporta %d decorações; guarde %d primeiro.",
		["%s holds at most %d decorations."] = "%s comporta no máximo %d decorações.",
		["Your hideout is now the %s."] = "Seu hideout agora é o %s.",
		["Visitors: %s."] = "Visitantes: %s.",
		["Unknown theme."] = "Tema desconhecido.",
		["Unknown permission."] = "Permissão desconhecida.",
		["That would wall off the training dummies."] = "Isso isolaria os bonecos de treino.",
		["That would wall off the %s."] = "Isso isolaria o item %s.",
		["That tile is kept free (a light)."] = "Esse quadrado fica livre (uma luz).",
		["That tile is kept free (a dummy)."] = "Esse quadrado fica livre (um boneco).",
		["That tile is kept free (the waystone)."] = "Esse quadrado fica livre (a waystone).",
		["That tile is kept free (%s)."] = "Esse quadrado fica livre (%s).",
		["Place it in your hideout: Hero > Hideout (every character of your account, cosmetic only)."] =
			"Coloque no seu hideout: Personagem > Hideout (todos os personagens da sua conta, só cosmético).",
		["Hideout decoration (%s), for every character of your account. Cosmetic only: it changes how your hideout looks and nothing else. Hero > Hideout."] =
			"Decoração de hideout (%s), para todos os personagens da sua conta. Só cosmética: muda o visual do seu hideout e nada mais. Personagem > Hideout.",
		-- Item modifier texts of the look (itemdesc_i18n_core.lua)
		["Arc Lightning: %d%% chance on hit to arc to %d monsters nearby"] =
			"Arc Lightning: %d%% de chance ao acertar de saltar para %d monstros próximos",
		["Adds %d%% of Bow Damage as Earth"] =
			"Adiciona %d%% do dano do arco como terra",
		["Adds %d%% of Bow Damage as Energy"] =
			"Adiciona %d%% do dano do arco como energia",
		["Adds %d%% of Bow Damage as Fire"] =
			"Adiciona %d%% do dano do arco como fogo",
		["Adds %d%% of Bow Damage as Ice"] =
			"Adiciona %d%% do dano do arco como gelo",
		["Attack Speed +%d%%"] =
			"Velocidade de ataque +%d%%",
		["Chance to Bleed +%d%%"] =
			"Chance de sangrar +%d%%",
		["Block Chance +%d%%"] =
			"Chance de bloqueio +%d%%",
		["Bloodrush: each kill adds %d%% damage (%d stacks, %d s)"] =
			"Bloodrush: cada morte soma %d%% de dano (%d acúmulos, %d s)",
		["Damage to Elites and Bosses +%d%%"] =
			"Dano contra elites e chefes +%d%%",
		["Critical Strike Chance with Bows +%d%%"] =
			"Chance de acerto crítico com arcos +%d%%",
		["Distance Fighting +%d"] =
			"Combate à distância +%d",
		["Attack Speed with Bows +%d%%"] =
			"Velocidade de ataque com arcos +%d%%",
		["Cooldown Reduction +%d%%"] =
			"Redução de recarga +%d%%",
		["Chance to Chill +%d%%"] =
			"Chance de congelar +%d%%",
		["Crimson Burst: %d%% chance on hit to heal %d%% of your health"] =
			"Crimson Burst: %d%% de chance ao acertar de curar %d%% da sua vida",
		["Critical Echo: %d%% chance on a critical hit to strike again"] =
			"Critical Echo: %d%% de chance em um acerto crítico de atacar de novo",
		["Death Blast: %d%% chance on kill to explode"] =
			"Death Blast: %d%% de chance ao matar de explodir",
		["Dodge +%d%%"] =
			"Esquiva +%d%%",
		-- O464: the defence modifiers
		["Armour +%d"] =
			"Armadura +%d",
		["Spell Suppression +%d%%"] =
			"Supressão de magia +%d%%",
		["Cold Resistance +%d%%"] =
			"Resistência a frio +%d%%",
		["Lightning Resistance +%d%%"] =
			"Resistência a raio +%d%%",
		["Chaos Resistance +%d%%"] =
			"Resistência ao caos +%d%%",
		["All Elemental Resistances +%d%%"] =
			"Todas as resistências elementais +%d%%",
		["Damage over Time +%d%%"] =
			"Dano ao longo do tempo +%d%%",
		["Echo Shot: %d%% chance on a ranged hit to shoot again"] =
			"Echo Shot: %d%% de chance em um acerto à distância de atirar de novo",
		["Elemental Penetration +%d%%"] =
			"Penetração elemental +%d%%",
		["Ember Step: %d%% chance when hit hard to blink away in flames"] =
			"Ember Step: %d%% de chance, ao levar um golpe forte, de se teleportar em chamas",
		["Maximum Energy Shield +%d"] =
			"Escudo de energia máximo +%d",
		["Maximum Energy Shield +%d%%"] =
			"Escudo de energia máximo +%d%%",
		["Faster Energy Shield Recharge +%d%%"] =
			"Recarga mais rápida do escudo de energia +%d%%",
		["Executes Monsters below %d%% Health"] =
			"Executa monstros com menos de %d%% de vida",
		["Experience +%d%%"] =
			"Experiência +%d%%",
		["Glacial Ward: %d%% chance when you dodge or block for a frost nova"] =
			"Glacial Ward: %d%% de chance, ao esquivar ou bloquear, de soltar uma nova de gelo",
		["Treasure Goblin Chance +%d%%"] =
			"Chance de Treasure Goblin +%d%%",
		["Gold Find +%d%%"] =
			"Achado de ouro +%d%%",
		["Healing Done +%d%%"] =
			"Cura realizada +%d%%",
		["Hunter's Rush: %d%% chance on kill for haste (%d s)"] =
			"Hunter's Rush: %d%% de chance ao matar de ganhar pressa (%d s)",
		["Chance to Ignite +%d%%"] =
			"Chance de incendiar +%d%%",
		["Item Find +%d%%"] =
			"Achado de itens +%d%%",
		["Last Breath: a lethal hit leaves you at %d%% health (once per %d minutes)"] =
			"Last Breath: um golpe letal deixa você com %d%% de vida (uma vez a cada %d minutos)",
		["Health on Hit +%d"] =
			"Vida ao acertar +%d",
		["Life on Kill +%d"] =
			"Vida ao matar +%d",
		["Mana Cost Reduction +%d%%"] =
			"Redução de custo de mana +%d%%",
		["Mana on Hit +%d"] =
			"Mana ao acertar +%d",
		["Mana on Kill +%d"] =
			"Mana ao matar +%d",
		["Damage Taken from Monsters -%d%%"] =
			"Dano sofrido de monstros -%d%%",
		["Movement Speed +%d%%"] =
			"Velocidade de movimento +%d%%",
		["Extra Projectile Chance +%d%%"] =
			"Chance de projétil extra +%d%%",
		["Physical Penetration +%d%%"] =
			"Penetração física +%d%%",
		["Chance to Poison +%d%%"] =
			"Chance de envenenar +%d%%",
		["Rarity Find +%d%%"] =
			"Achado de raridade +%d%%",
		["Reflect Damage +%d%%"] =
			"Dano refletido +%d%%",
		["Health Regeneration +%d per Second"] =
			"Regeneração de vida +%d por segundo",
		["Shatter Splash: killing blows burst for %d%%, shared by the monsters nearby"] =
			"Shatter Splash: golpes fatais explodem em %d%%, dividido entre os monstros próximos",
		["Chance to Shock +%d%%"] =
			"Chance de eletrizar +%d%%",
		["Smoldering Aura: while you fight, monsters within %d sqm take %d fire damage per second"] =
			"Smoldering Aura: enquanto você luta, monstros a até %d sqm sofrem %d de dano de fogo por segundo",
		["Thorns +%d"] =
			"Espinhos +%d",
		["Physical +%d%%"] =
			"Físico +%d%%",
		["Physical +%d%% dmg"] =
			"Físico +%d%% de dano",
		["Energy +%d%%"] =
			"Energia +%d%%",
		["Energy +%d%% dmg"] =
			"Energia +%d%% de dano",
		["Earth +%d%%"] =
			"Terra +%d%%",
		["Earth +%d%% dmg"] =
			"Terra +%d%% de dano",
		["Fire +%d%%"] =
			"Fogo +%d%%",
		["Fire +%d%% dmg"] =
			"Fogo +%d%% de dano",
		["Drown +%d%%"] =
			"Afogamento +%d%%",
		["Drown +%d%% dmg"] =
			"Afogamento +%d%% de dano",
		["Ice +%d%%"] =
			"Gelo +%d%%",
		["Ice +%d%% dmg"] =
			"Gelo +%d%% de dano",
		["Holy +%d%%"] =
			"Sagrado +%d%%",
		["Holy +%d%% dmg"] =
			"Sagrado +%d%% de dano",
		["Death +%d%%"] =
			"Morte +%d%%",
		["Death +%d%% dmg"] =
			"Morte +%d%% de dano",
		["Water +%d%%"] =
			"Água +%d%%",
		["Water +%d%% dmg"] =
			"Água +%d%% de dano",
		["Arcane +%d%%"] =
			"Arcano +%d%%",
		["Arcane +%d%% dmg"] =
			"Arcano +%d%% de dano",
		["Fist +%d"] =
			"Punho +%d",
		["Melee +%d"] =
			"Corpo a corpo +%d",
		["Ranged +%d"] =
			"À distância +%d",
		["Shielding +%d"] =
			"Escudo +%d",
		["Fishing +%d"] =
			"Pesca +%d",
		["Crafting +%d"] =
			"Criação +%d",
		["Woodcutting +%d"] =
			"Lenhador +%d",
		["Mining +%d"] =
			"Mineração +%d",
		["Herbalism +%d"] =
			"Herbalismo +%d",
		["Armorsmithing +%d"] =
			"Forja de armaduras +%d",
		["Weaponsmithing +%d"] =
			"Forja de armas +%d",
		["Jewelsmithing +%d"] =
			"Joalheria +%d",
		["Magic +%d"] =
			"Magia +%d",
		["Critical Chance +%d%%, Critical Hit +%d%%"] =
			"Chance crítica +%d%%, acerto crítico +%d%%",
		["Mana Chance +%d%%, Mana Amount +%d%%"] =
			"Chance de mana +%d%%, quantidade de mana +%d%%",
		["Life Chance +%d%%, Life Amount +%d%%"] =
			"Chance de vida +%d%%, quantidade de vida +%d%%",
		-- Item descriptions set by scripts (itemdesc_i18n.lua), crafted item lines, hideout, uber, guild, tower
		["Item Level: %d"] =
			"Nível do item: %d",
		["Quality: +%d%%"] =
			"Qualidade: +%d%%",
		["Ruined"] =
			"Arruinado",
		-- unidentified items (O1176)
		["Unidentified: use a Scroll of Identify."] =
			"Não identificado: use um Pergaminho de Identificação.",
		["Unidentified: use a Scroll of Identify"] =
			"Não identificado: use um Pergaminho de Identificação",
		["Unidentified: use a Scroll of Identify on it."] = -- the text on items that dropped before O1204
			"Não identificado: use um Pergaminho de Identificação.",
		["This item is unidentified. Use a Scroll of Identify on it first."] =
			"Este item não foi identificado. Use um Pergaminho de Identificação nele primeiro.",
		["This scroll belongs to another character."] =
			"Este pergaminho é de outro personagem.",
		["You carry nothing to identify."] =
			"Você não carrega nada para identificar.",
		["Identified: %s."] =
			"Identificado: %s.",
		["Unidentified item"] = "Item não identificado",
		["This item came unidentified: its modifiers are rolled when you identify it. Right-click a Scroll of Identify in your backpack and choose Use: it identifies the items you carry, the best first, one scroll each."] =
			"Este item veio não identificado: os modificadores são sorteados quando você o identifica. Clique com o botão direito em um Pergaminho de Identificação da mochila e escolha Usar: ele identifica os itens que você carrega, o melhor primeiro, um pergaminho por item.",
		["You got %d scrolls."] = "Você ganhou %d pergaminhos.",
		["Veyra the Apothecary sells it in the city for %d gold."] =
			"Veyra the Apothecary vende na cidade por %d de ouro.",
		["Auto Identify"] = "Identificação Automática",
		["Auto Identify is on: unidentified items are identified as soon as you pick them up."] =
			"A Identificação Automática está ativa: itens não identificados são identificados assim que você os pega.",
		["Your Infinite Scroll of Identify is now Auto Identify: unidentified items are identified as soon as you pick them up."] =
			"O seu Pergaminho Infinito de Identificação virou a Identificação Automática: itens não identificados são identificados assim que você os pega.",
		["One per character."] = "Um por personagem.",
		["Permanent: identifies every unidentified item as soon as you pick it up."] =
			"Permanente: identifica todo item não identificado assim que você o pega.",
		["Use it to identify the items in your backpack, the best first: one scroll an item."] =
			"Use para identificar os itens da sua mochila, o melhor primeiro: um pergaminho por item.",
		["Replaced by Auto Identify: it goes away at your next login."] =
			"Trocado pela Identificação Automática: some no seu próximo login.",
		["Corrupted"] =
			"Corrompido",
		["Prefixes:"] =
			"Prefixos:",
		["Suffixes:"] =
			"Sufixos:",
		["Corrupted implicit:"] =
			"Implícito corrompido:",
		[", bound"] =
			", vinculado",
		["The depot of your home town."] =
			"O depot da sua cidade natal.",
		["This depot cannot open here (the server lacks engine patch 0017). Use a town depot."] =
			"Este depot não abre aqui (o servidor não tem o engine patch 0017). Use o depot de uma cidade.",
		["The way back to where you came from."] =
			"O caminho de volta para de onde você veio.",
		["Your supply stash. Use it to open the stash window."] =
			"Seu supply stash. Use para abrir a janela do stash.",
		["The waystone device of your hideout. Use it to open the waystone window."] =
			"O dispositivo de waystone do seu hideout. Use para abrir a janela das waystones.",
		["A trophy of %s: %s, slain once."] =
			"Um troféu de %s: %s, derrotado uma vez.",
		["A trophy of %s: %s, slain %d times."] =
			"Um troféu de %s: %s, derrotado %d vezes.",
		["Use it to return to your temple. Not usable in combat, dungeons, the tower or the world boss arena. 1 use left."] =
			"Use para voltar ao seu templo. Não pode ser usado em combate, em dungeons, na torre nem na arena do chefe de mundo. Resta 1 uso.",
		["Use it to return to your temple. Not usable in combat, dungeons, the tower or the world boss arena. %d uses left."] =
			"Use para voltar ao seu templo. Não pode ser usado em combate, em dungeons, na torre nem na arena do chefe de mundo. Restam %d usos.",
		["Use it to read the lesson again."] =
			"Use para ler a lição de novo.",
		["It opens the arena of %s. Use it in a protection zone; your party within %d sqm comes along (up to %d). Level %d, %d minutes, shared lives."] =
			"Abre a arena de %s. Use em uma zona de proteção; o seu grupo a até %d sqm vai junto (até %d). Nível %d, %d minutos, vidas compartilhadas.",
		["Torn from %s. One relic of each Ascended Omen binds a Cinderheart Sigil: use one while you carry all three."] =
			"Arrancado de %s. Uma relíquia de cada Ascended Omen forma um Cinderheart Sigil: use uma enquanto carrega as três.",
		["A clot of the red night that would not die. Four of them bind an Ascended Sigil of the Bloodmoon."] =
			"Um coágulo da noite vermelha que não quis morrer. Quatro deles formam um Ascended Sigil of the Bloodmoon.",
		["A splinter of an empty crown, still cold. Four of them bind an Ascended Sigil of the Hollow Crown."] =
			"Uma lasca de uma coroa vazia, ainda fria. Quatro deles formam um Ascended Sigil of the Hollow Crown.",
		["A shard that hums with trapped thunder. Four of them bind an Ascended Sigil of the Storm."] =
			"Um fragmento que zumbe com trovão preso. Quatro deles formam um Ascended Sigil of the Storm.",
		["It burns with a name that should have stayed dead. Use it in a protection zone."] =
			"Queima com um nome que deveria ter ficado morto. Use em uma zona de proteção.",
		["Torn from an Ascended Omen. Three different relics wake the Cinderheart."] =
			"Arrancado de um Ascended Omen. Três relíquias diferentes despertam o Cinderheart.",
		["Infinity Tower Season %d, place %d."] =
			"Temporada %d da Infinity Tower, %dº lugar.",
		["1st"] =
			"1º",
		["2nd"] =
			"2º",
		["3rd"] =
			"3º",
		["%s %s (floor %d)"] =
			"%s %s (andar %d)",
		["%s, %s"] =
			"%s, %s",
		["Infinity Tower Season %d has ended: %s place with floor %d. Your %s is in your inbox."] =
			"A Temporada %d da Infinity Tower terminou: %s lugar com o andar %d. Seu %s está na sua caixa de entrada.",
		["Infinity Tower Season %d has ended. Top Rank Rewards: %s. Season %d begins."] =
			"A Temporada %d da Infinity Tower terminou. Recompensas dos melhores: %s. A Temporada %d começa.",
		["Infinity Tower Season %d has ended. Season %d begins."] =
			"A Temporada %d da Infinity Tower terminou. A Temporada %d começa.",
		["Guild level %d"] =
			"Nível de guild %d",
		["The pocket closes."] =
			"O pocket se fecha.",
		["Use it to travel to your guild's hall (a guild without one: your temple). One use."] =
			"Use para viajar ao hall da sua guild (sem hall: o seu templo). Um uso.",
		["The banner of %s."] =
			"O estandarte de %s.",
		["Teleport to %s (level %d+)."] =
			"Teleporte para %s (nível %d+).",
		["The guild's crafting bench. Use it to craft."] =
			"A crafting bench da guild. Use para criar itens.",
		["The Guild Stash. Drop an item on it to store it for the guild; use it to see what is inside."] =
			"O Stash da Guild. Solte um item nele para guardar para a guild; use para ver o que há dentro.",
		["Guild Siege wins: %d of %d."] =
			"Vitórias em Guild Siege: %d de %d.",
		["World bosses: %d victories shared by the members."] =
			"Chefes de mundo: %d vitórias compartilhadas pelos membros.",
		["The Ashen Sepulchre: %d raid trophies."] =
			"The Ashen Sepulchre: %d troféus de raid.",
		["Records: highest rift tier %d, %d rifts sealed, %d bounties, %d invasions defended."] =
			"Recordes: maior tier de rift %d, %d rifts selados, %d bounties, %d invasões defendidas.",
		["Guild level %d (%s GXP)."] =
			"Nível de guild %d (%s GXP).",
		["Top contributors: %s."] =
			"Maiores contribuintes: %s.",
		["The %s of %s: Gorvath the Banner-Eater slain once."] =
			"%s de %s: Gorvath the Banner-Eater derrotado uma vez.",
		["The %s of %s: Gorvath the Banner-Eater slain once (next tier at %d)."] =
			"%s de %s: Gorvath the Banner-Eater derrotado uma vez (próximo nível em %d).",
		["The %s of %s: Gorvath the Banner-Eater slain %d times."] =
			"%s de %s: Gorvath the Banner-Eater derrotado %d vezes.",
		["The %s of %s: Gorvath the Banner-Eater slain %d times (next tier at %d)."] =
			"%s de %s: Gorvath the Banner-Eater derrotado %d vezes (próximo nível em %d).",
		["Gorvath the Banner-Eater: slain once."] =
			"Gorvath the Banner-Eater: derrotado uma vez.",
		["Gorvath the Banner-Eater: slain %d times."] =
			"Gorvath the Banner-Eater: derrotado %d vezes.",
		["The Summoning Stone. Feed it embers (gold and materials) during the week; when it is full, the guild leader or a vice-leader wakes the guild boss here. Use it to see the fuel."] =
			"A Summoning Stone. Alimente-a com brasas (ouro e materiais) durante a semana; quando estiver cheia, o líder ou um vice-líder da guild desperta aqui o guild chefe. Use para ver o combustível.",
		["The Great Brazier. Gold given to it feeds the community goal."] =
			"O Great Brazier. O ouro dado a ele alimenta a meta da comunidade.",
		["Bought with Sepulchre Marks."] =
			"Comprado com Sepulchre Marks.",
		["Issued by the quartermaster of %s."] =
			"Emitido pelo intendente de %s.",
		-- Mentor info (mentor.lua /mentor)
		["Mentor: %d marks (%d earned, %d this month), %d graduates, %d apprentices, accepting apprentices."] =
			"Mentor: %d marcas (%d ganhas, %d neste mês), %d formados, %d aprendizes, aceitando aprendizes.",
		["Mentor: %d marks (%d earned, %d this month), %d graduates, %d apprentices, not accepting apprentices."] =
			"Mentor: %d marcas (%d ganhas, %d neste mês), %d formados, %d aprendizes, sem aceitar aprendizes.",
		["Apprentice of %s since %s (%s), %d minutes together."] =
			"Aprendiz de %s desde %s (%s), %d minutos juntos.",
		["No mentor data."] = "Sem dados de mentor.",
		-- Community goal window and buff texts (community.lua, community_core.lua)
		["World modifier of the week"] =
			"Modificador mundial da semana",
		["Everything the world does this week feeds the Great Brazier. Each stage lights a blessing for everyone."] =
			"Tudo o que o mundo faz nesta semana alimenta o Great Brazier. Cada etapa acende uma bênção para todos.",
		["Monsters slain"] =
			"Monstros mortos",
		["Rifts sealed"] =
			"Rifts selados",
		["Invasion waves repelled"] =
			"Ondas de invasão repelidas",
		["World bosses slain"] =
			"Chefes de mundo mortos",
		["Crafting orbs used"] =
			"Orbs de crafting usados",
		["Gold given to the Brazier"] =
			"Ouro dado ao Brazier",
		["+10%% loot"] =
			"+10%% de loot",
		["+5%% key chance"] =
			"+5%% chance de chave",
		["+20%% reputation"] =
			"+20%% de reputação",
		["+10%% experience"] =
			"+10%% de experiência",
		-- Round 8: descriptions that scripts write (rift keys and coffers, charms, cursed chest, store offers)
		["Monsters have +%d%% health"] =
			"Monstros têm +%d%% de vida",
		["Monsters deal +%d%% damage"] =
			"Monstros causam +%d%% de dano",
		["Monsters move +%d faster"] =
			"Monstros se movem +%d mais rápido",
		["+%d%% magic, rare and legendary monsters"] =
			"+%d%% de monstros mágicos, raros e lendários",
		["Monsters reflect %d%% of the damage they take"] =
			"Monstros refletem %d%% do dano que recebem",
		["Monsters resist %d%% elemental damage"] =
			"Monstros resistem a %d%% do dano elemental",
		["Players do not regenerate health"] =
			"Jogadores não regeneram vida",
		["+%d monsters in every pack"] =
			"+%d monstros em cada grupo",
		["+%d%% monster packs"] =
			"+%d%% de grupos de monstros",
		["%d%% chance of a fleeing Treasure Goblin"] =
			"%d%% de chance de um Treasure Goblin em fuga",
		["%d%% of packs are rare warbands"] =
			"%d%% dos grupos são warbands raras",
		["%d%% chance of a guarded coffer"] =
			"%d%% de chance de um cofre guardado",
		["Twin guardians, %d%% health each"] =
			"Guardiões gêmeos, %d%% de vida cada",
		["%d%% chance of double loot"] =
			"%d%% de chance de loot em dobro",
		["Slain monsters burst for %d%% health"] =
			"Monstros mortos explodem com %d%% da vida",
		["Players receive %d%% less healing"] =
			"Jogadores recebem %d%% menos cura",
		["The rift closes %d%% sooner"] =
			"O rift se fecha %d%% mais cedo",
		["Guardian +%d%% health and damage"] =
			"Guardião com +%d%% de vida e dano",
		["%d fewer shared lives"] =
			"%d vidas compartilhadas a menos",
		["Monsters deal +%d%% of their damage as extra fire"] =
			"Monstros causam +%d%% do próprio dano como fogo extra",
		["Monsters deal +%d%% of their damage as extra ice"] =
			"Monstros causam +%d%% do próprio dano como gelo extra",
		["Monsters deal +%d%% of their damage as extra energy"] =
			"Monstros causam +%d%% do próprio dano como energia extra",
		["Monster hits have a %d%% chance to deal %d%% more"] =
			"Golpes de monstros têm %d%% de chance de causar %d%% a mais",
		["Monsters take %d%% less physical damage"] =
			"Monstros recebem %d%% menos dano físico",
		["Monster hits have a %d%% chance to fester for %d%% more as earth over %d s"] =
			"Golpes de monstros têm %d%% de chance de supurar e causar %d%% a mais como terra em %d s",
		["Monsters reflect %d%% of the elemental damage they take"] =
			"Monstros refletem %d%% do dano elemental que recebem",
		["Every pack is of the rift's strongest kind"] =
			"Todo grupo é do tipo mais forte do rift",
		["The guardian's nova hits for %d%% of max health every %d s"] =
			"A nova do guardião causa %d%% da vida máxima a cada %d s",
		["it calls thralls"] =
			"ele convoca thralls",
		["%d%% of slain monsters tear open a breach of two more"] =
			"%d%% dos monstros mortos abrem uma brecha com mais dois",
		["Players take %d%% more elemental damage"] =
			"Jogadores recebem %d%% mais dano elemental",
		["Players take %d%% more physical damage"] =
			"Jogadores recebem %d%% mais dano físico",
		["Players deal %d%% less damage"] =
			"Jogadores causam %d%% menos dano",
		["Players do not regenerate mana"] =
			"Jogadores não regeneram mana",
		["Burning ground under the players: %d%% of max health a second"] =
			"Chão em chamas sob os jogadores: %d%% da vida máxima por segundo",
		["Freezing ground under the players: %d%% of max health a second and slowed"] =
			"Chão gelado sob os jogadores: %d%% da vida máxima por segundo e lentidão",
		["Marked storm strikes near the players: %d%% of max health"] =
			"Tempestades marcadas caem perto dos jogadores: %d%% da vida máxima",
		["Players' maximum resistances are lowered by %d"] =
			"As resistências máximas dos jogadores são reduzidas em %d",
		["Modifiers:"] =
			"Modificadores:",
		["Rewards:"] =
			"Recompensas:",
		["Modifiers: none"] =
			"Modificadores: nenhum",
		["Rewards: normal"] =
			"Recompensas: normais",
		["+%d%% item quantity"] =
			"+%d%% de quantidade de itens",
		["+%d%% item rarity"] =
			"+%d%% de raridade de itens",
		["+%d%% experience"] =
			"+%d%% de experiência",
		["Opens a rift of tier %d (level %d+)"] =
			"Abre um rift de tier %d (nível %d+)",
		["Recommended: level %d alone, or a party of %d or more"] =
			"Recomendado: nível %d sozinho, ou em grupo de %d ou mais",
		["Use it in a protection zone; your party within %d sqm comes along"] =
			"Use numa zona de proteção; o seu grupo num raio de %d sqm vai junto",
		["It hums with the name %s"] =
			"Ele zumbe com o nome %s",
		["Opens the %s guardian's arena (level %d+, %d minutes)"] =
			"Abre a arena do guardião %s (nível %d+, %d minutos)",
		["The guardian's hoard"] =
			"O tesouro do guardião",
		["The spoils of the rift"] =
			"Os espólios do rift",
		["Every finisher may open it once"] =
			"Cada um que deu o golpe final pode abri-lo uma vez",
		["A coffer sealed by the rift"] =
			"Um cofre lacrado pelo rift",
		["Breaking the seal wakes its guards"] =
			"Quebrar o selo acorda os guardas",
		["The seal is broken"] =
			"O selo está quebrado",
		["Its spoils are free for the taking"] =
			"Os espólios estão livres para quem quiser",
		["A chest wrapped in dark chains"] =
			"Um baú envolto em correntes escuras",
		["Something stirs inside"] =
			"Algo se agita lá dentro",
		["Whoever opened it first must face five hordes"] =
			"Quem o abriu primeiro deve enfrentar cinco hordas",
		["The curse is lifted"] =
			"A maldição foi quebrada",
		["Use it to take your share"] =
			"Use-o para pegar a sua parte",
		["%s, item level %d, %dx%d cells"] =
			"%s, nível de item %d, %dx%d células",
		["Place it in your charm grid (Hero > Charms)"] =
			"Coloque na sua grade de charms (Personagem > Charms)",
		["%d days: +%d%% XP, stamina x%d.%d, remote stash, +%d slots, Auto Seller, cosmetic"] =
			"%d dias: +%d%% de XP, stamina x%d.%d, stash remoto, +%d slots, Auto Seller, cosmético",
		["%d hour of double experience per potion (Hero > Character Info)"] =
			"%d hora de experiência em dobro por poção (Personagem > Info do personagem)",
		["%d per week"] =
			"%d por semana",
		["%d slots, store-bound"] =
			"%d espaços, preso à loja",
		["%d%% off the %d pack"] =
			"%d%% de desconto no pacote de %d",
		["+%d%% Chaos loot and an extra loot roll for every Eternal (non-season) character, %d hour"] =
			"+%d%% de loot Chaos e um sorteio de loot extra para todo personagem Eterno (não de temporada), %d hora",
		["+%d%% experience for every Eternal (non-season) character for %d hour"] =
			"+%d%% de experiência para todo personagem Eterno (não de temporada) por %d hora",
		["+%d%% skill and magic level training for every Eternal (non-season) character for %d hour"] =
			"+%d%% de treino de skill e nível mágico para todo personagem Eterno (não de temporada) por %d hora",
		["A backpack with more room than any other"] =
			"Uma mochila com mais espaço que qualquer outra",
		["A black obsidian frame with violet light round your name plate, for good"] =
			"Uma moldura de obsidiana negra com luz violeta em volta da sua placa de nome, para sempre",
		["A blood-red line traces your outline"] =
			"Uma linha rubra como sangue contorna a sua silhueta",
		["A blood-red war beast"] =
			"Uma fera de guerra rubra como sangue",
		["A breathing cloak of shadow"] =
			"Um manto de sombra que respira",
		["A burnished copper frame round your name plate, for good"] =
			"Uma moldura de cobre polido em volta da sua placa de nome, para sempre",
		["A calm white glow with rising sparks and a halo on the ground"] =
			"Um brilho branco e calmo com faíscas que sobem e um halo no chão",
		["A cold blue haze"] =
			"Uma névoa azul e fria",
		["A cold blue line traces your outline"] =
			"Uma linha azul e fria contorna a sua silhueta",
		["A cold white haze"] =
			"Uma névoa branca e fria",
		["A crackling storm mantle"] =
			"Um manto de tempestade crepitante",
		["A crown of embers burns round you"] =
			"Uma coroa de brasas arde à sua volta",
		["A deep sapphire frame round your name plate, for good"] =
			"Uma moldura de safira profunda em volta da sua placa de nome, para sempre",
		["A deep violet line traces your outline"] =
			"Uma linha violeta profunda contorna a sua silhueta",
		["A frost-blue frame round your name plate, for good"] =
			"Uma moldura azul-gelo em volta da sua placa de nome, para sempre",
		["A golden dome of dawn light"] =
			"Uma cúpula dourada de luz da alvorada",
		["A golden flame of ki that burns round you"] =
			"Uma chama dourada de ki que arde à sua volta",
		["A golden light breathes through your outfit, rays crossing it slowly"] =
			"Uma luz dourada respira pelo seu outfit, com raios que o cruzam devagar",
		["A golden outline that breathes in and out"] =
			"Um contorno dourado que respira",
		["A green mist rises round you"] =
			"Uma névoa verde sobe à sua volta",
		["A grey ash frame round your name plate, for good"] =
			"Uma moldura de cinza acinzentada em volta da sua placa de nome, para sempre",
		["A heartbeat floods your outfit red and lights the veins beneath"] =
			"Um batimento cardíaco inunda o seu outfit de vermelho e acende as veias por baixo",
		["A jade-green frame round your name plate, for good"] =
			"Uma moldura verde-jade em volta da sua placa de nome, para sempre",
		["A leaf-green frame round your name plate, for good"] =
			"Uma moldura verde-folha em volta da sua placa de nome, para sempre",
		["A living green line traces your outline"] =
			"Uma linha de um verde vivo contorna a sua silhueta",
		["A pale bone frame round your name plate, for good"] =
			"Uma moldura de osso pálido em volta da sua placa de nome, para sempre",
		["A pale, ghostly pulse"] =
			"Um pulso pálido e fantasmagórico",
		["A pet that finds more gold in your kills and later more items"] =
			"Um pet que acha mais ouro nas suas mortes e, depois, mais itens",
		["A pet that mends you below half health and later wards you"] =
			"Um pet que cura você abaixo de metade da vida e, depois, o protege",
		["A pulsing circle of blood and fangs at your feet"] =
			"Um círculo pulsante de sangue e presas aos seus pés",
		["A pulsing crimson glow"] =
			"Um brilho carmesim pulsante",
		["A pulsing golden glow"] =
			"Um brilho dourado pulsante",
		["A pulsing icy glow"] =
			"Um brilho gelado pulsante",
		["A pulsing violet glow"] =
			"Um brilho violeta pulsante",
		["A radiant spirit steed"] =
			"Uma montaria espiritual radiante",
		["A ring of fire flares where your killing blow lands"] =
			"Um anel de fogo se acende onde cai o seu golpe final",
		["A ring of ice crystals guards you"] =
			"Um anel de cristais de gelo protege você",
		["A rose-pink frame round your name plate, for good"] =
			"Uma moldura rosa em volta da sua placa de nome, para sempre",
		["A sickly green haze"] =
			"Uma névoa verde e doentia",
		["A skeletal horse wreathed in grave-light"] =
			"Um cavalo esquelético envolto em luz de túmulo",
		["A smouldering orange frame round your name plate, for good"] =
			"Uma moldura laranja em brasa em volta da sua placa de nome, para sempre",
		["A smouldering red haze"] =
			"Uma névoa vermelha em brasa",
		["A spiky burst of blood marks every kill"] =
			"Um jorro de sangue em espinhos marca cada morte",
		["A spiky crimson flame, the look of a powered-up fighter"] =
			"Uma chama carmesim em espinhos, o visual de um lutador no auge do poder",
		["A storm-blue frame edged in white round your name plate, for good"] =
			"Uma moldura azul-tempestade com borda branca em volta da sua placa de nome, para sempre",
		["A tyrant of the swamps"] =
			"Um tirano dos pântanos",
		["A violet frame round your name plate, for good"] =
			"Uma moldura violeta em volta da sua placa de nome, para sempre",
		["A violet outline of darkness that swells and fades"] =
			"Um contorno violeta de escuridão que cresce e se apaga",
		["A violet rift of the void opens under you"] =
			"Um rift violeta do vazio se abre sob você",
		["A violet skull rises from the monster you finish"] =
			"Uma caveira violeta sobe do monstro que você acaba",
		["A column of dawn light rises round you when you gain a level"] =
			"Uma coluna de luz da aurora sobe em volta de você quando você sobe de nível",
		["A crown of embers burns over you when you gain a level"] =
			"Uma coroa de brasas queima sobre você quando você sobe de nível",
		["A ring of ice crystals rises round you when you gain a level"] =
			"Um anel de cristais de gelo sobe em volta de você quando você sobe de nível",
		["Leaves bloom round you when you gain a level"] =
			"Folhas desabrocham em volta de você quando você sobe de nível",
		["A violet rift opens and closes round you when you gain a level"] =
			"Uma Rift violeta abre e fecha em volta de você quando você sobe de nível",
		["A golden burst flares over the corpse when it drops a Legendary item or better"] =
			"Uma explosão dourada acende sobre o corpo quando ele solta um item Lendário ou melhor",
		["A red burst flares over the corpse when it drops a Legendary item or better"] =
			"Uma explosão vermelha acende sobre o corpo quando ele solta um item Lendário ou melhor",
		["Stars fall over the corpse when it drops a Legendary item or better"] =
			"Estrelas caem sobre o corpo quando ele solta um item Lendário ou melhor",
		["A seal of light glows on the corpse when it drops a Legendary item or better"] =
			"Um selo de luz brilha no corpo quando ele solta um item Lendário ou melhor",
		["A dome of violet fire rises over the corpse when it drops a Legendary item or better"] =
			"Uma cúpula de fogo violeta sobe sobre o corpo quando ele solta um item Lendário ou melhor",
		["A red burst and a victory shout after you fell a boss"] =
			"Uma explosão vermelha e um grito de vitória depois que você derruba um chefe",
		["A golden burst and a salute for the fallen after you fell a boss"] =
			"Uma explosão dourada e uma continência aos caídos depois que você derruba um chefe",
		["A crown of embers and a flourish after you fell a boss"] =
			"Uma coroa de brasas e um floreio depois que você derruba um chefe",
		["A dome of golden light and a cry of glory after you fell a boss"] =
			"Uma cúpula de luz dourada e um grito de glória depois que você derruba um chefe",
		["You fade in a puff of shadow with a farewell after you fell a boss"] =
			"Você some numa nuvem de sombra com uma despedida depois que você derruba um chefe",
		["Seen by players nearby"] =
			"Visto pelos jogadores por perto",
		["A walking box of fries"] =
			"Uma caixa de batatas fritas ambulante",
		["Hop about as a fizzing blue energy drink can with a yellow lightning bolt"] =
			"Saltite por aí como uma lata azul de energético com um raio amarelo",
		["Hop about as a plain red and white pack of smokes with its lid open"] =
			"Saltite por aí como um maço liso vermelho e branco com a tampa aberta",
		["Waddle about as a chrome toaster with two slices of toast popping up"] =
			"Gingue por aí como uma torradeira cromada com duas fatias de torrada pulando",
		["Waddle about as a squeaky yellow rubber duck"] =
			"Gingue por aí como um patinho de borracha amarelo que apita",
		["Scuttle about as a cardboard box with two eyes peeking out"] =
			"Escorra por aí como uma caixa de papelão com dois olhos espiando",
		["Bounce about as a slice of pepperoni pizza with dripping cheese"] =
			"Quique por aí como uma fatia de pizza de calabresa com queijo escorrendo",
		["Hop about as an orange road cone with two white stripes"] =
			"Saltite por aí como um cone de trânsito laranja com duas faixas brancas",
		["Stroll about as a garden gnome with a tall red hat and a long white beard"] =
			"Passeie por aí como um gnomo de jardim com um chapéu vermelho alto e uma longa barba branca",
		["Stroll about as a snowman that came to life, top hat, carrot nose and scarf"] =
			"Passeie por aí como um boneco de neve que ganhou vida, com cartola, nariz de cenoura e cachecol",
		["Stroll about as a little mushroom folk under a big spotted red cap"] =
			"Passeie por aí como um pequeno cogumelo sob um grande chapéu vermelho pintado",
		["Stroll about as a skeleton jester with a belled two-pointed hat"] =
			"Passeie por aí como um bobo da corte esqueleto com um chapéu de duas pontas e guizos",
		["Strut about in a white chicken suit with a red comb and a feathered tail"] =
			"Desfile por aí numa fantasia branca de galinha com crista vermelha e cauda de penas",
		["A warm amber frame round your name plate, for good"] =
			"Uma moldura âmbar quente em volta da sua placa de nome, para sempre",
		["A warm golden line traces your outline"] =
			"Uma linha dourada e quente contorna a sua silhueta",
		-- the orbiting auras (O927)
		["Four embers circle you, sparks trailing behind"] =
			"Quatro brasas giram ao seu redor, com faíscas atrás",
		["Three small skulls circle you, their eyes flaring green"] =
			"Três pequenos crânios giram ao seu redor, com os olhos ardendo em verde",
		["Pale wisps circle you, their tails waving"] =
			"Fogos-fátuos pálidos giram ao seu redor, balançando as caudas",
		["Three small blades spin as they circle you"] =
			"Três pequenas lâminas rodopiam enquanto giram ao seu redor",
		["Violet runes circle you, changing as they glow"] =
			"Runas violetas giram ao seu redor, mudando enquanto brilham",
		["Ice shards circle you, shedding flakes"] =
			"Lascas de gelo giram ao seu redor, soltando flocos",
		["Green drops circle you and drip as they go"] =
			"Gotas verdes giram ao seu redor e pingam pelo caminho",
		["Five golden motes circle you, twinkling"] =
			"Cinco partículas douradas giram ao seu redor, cintilando",
		-- the particle auras (O927 second set): store descriptions and names
		["Two rainbow rings of prism shards turn against each other, shedding glitter"] =
			"Dois anéis de cristais prismáticos giram em sentidos opostos, soltando purpurina",
		["Neon bolts race round a tilted ring, arcing and throwing sparks"] =
			"Raios neon correm num anel inclinado, formando arcos e soltando faíscas",
		["A golden halo over your head sheds feathers and glitter"] =
			"Uma auréola dourada sobre a sua cabeça solta penas e purpurina",
		["Green and pink lights wind up and down round you"] =
			"Luzes verdes e rosas sobem e descem em espiral ao seu redor",
		["Five crescents breathe in and out in a shell of stars"] =
			"Cinco luas crescentes pulsam numa casca de estrelas",
		["A comet circles you, its fire burning down to blue flame"] =
			"Um cometa gira ao seu redor, com o fogo virando chama azul",
		["A swarm of sweets and bright motes buzzes round you"] =
			"Um enxame de doces e partículas coloridas zune ao seu redor",
		["A crimson and an azure spirit chase each other round you"] =
			"Um espírito carmesim e um azul perseguem um ao outro ao seu redor",
		["Runes of the Rite flip as they circle you, shedding embers"] =
			"Runas do Rito viram enquanto giram ao seu redor, soltando brasas",
		["A spiral of stars turns round you and streams to its core"] =
			"Uma espiral de estrelas gira ao seu redor e escorre para o centro",
		["Bright bubbles rise round you and pop in a splash"] =
			"Bolhas coloridas sobem ao seu redor e estouram num respingo",
		["Coins and gems leap round you in a fountain of glints"] =
			"Moedas e gemas saltam ao seu redor numa fonte de brilhos",
		["Prism Rings"] =
			"Anéis Prismáticos",
		["Neon Storm"] =
			"Tempestade Neon",
		["Seraph Halo"] =
			"Auréola Seráfica",
		["Aurora Helix"] =
			"Hélice da Aurora",
		["Breathing Moons"] =
			"Luas Pulsantes",
		["Bluefire Comet"] =
			"Cometa de Fogo Azul",
		["Candy Swarm"] =
			"Enxame Doce",
		["Twin Spirits"] =
			"Espíritos Gêmeos",
		["Ashen Rite Runes"] =
			"Runas do Rito das Cinzas",
		["Galaxy Spiral"] =
			"Espiral Galáctica",
		["Toxic Bubbles"] =
			"Bolhas Tóxicas",
		["Gold Fountain"] =
			"Fonte de Ouro",
		-- O1119: the prize of the Tale of Cinderhold
		["The Ten Pages"] =
			"As Dez Páginas",
		["The ten pages of Cinderhold circle you, still burning"] =
			"As dez páginas de Cinderhold giram ao seu redor, ainda em chamas",
		["A white sun ring shines over your kills"] =
			"Um anel de sol branco brilha sobre as suas mortes",
		["A white-robed seer with a violet crescent"] =
			"Um vidente de túnica branca com um crescente violeta",
		["A wyrm of living ice"] =
			"Um wyrm de gelo vivo",
		["Account-wide"] =
			"Vale para toda a conta",
		["Addons: a crescent charm and a moonlit blade"] =
			"Addons: um amuleto crescente e uma lâmina ao luar",
		["Addons: a crescent charm and a pair of glowing moons"] =
			"Addons: um amuleto crescente e um par de luas brilhantes",
		["Addons: a crescent charm and a trailing star chart"] =
			"Addons: um amuleto crescente e um mapa estelar que se arrasta",
		["Addons: a crescent charm and violet moonflames"] =
			"Addons: um amuleto crescente e chamas lunares violetas",
		["All five blessings at once: less experience loss when you die (items are never lost without a red or black skull)"] =
			"As cinco bênçãos de uma vez: menos perda de experiência ao morrer (itens nunca se perdem sem caveira vermelha ou preta)",
		["An orange, fiery pulse"] =
			"Um pulso alaranjado e flamejante",
		["Appearance set (%d looks), account-wide"] =
			"Conjunto de aparência (%d visuais), para toda a conta",
		["Ashen Fist, Sundering Palm and Pressure Points strike in red"] =
			"Ashen Fist, Sundering Palm e Pressure Points atingem em vermelho",
		["Ashen Fist, Sundering Palm and Pressure Points strike in violet"] =
			"Ashen Fist, Sundering Palm e Pressure Points atingem em violeta",
		["Become a small violet plush bear"] =
			"Vire um pequeno urso de pelúcia violeta",
		["Become a small white plush bear"] =
			"Vire um pequeno urso de pelúcia branco",
		["Binds one modifier: the orbs that change modifiers leave it alone"] =
			"Prende um modificador: os orbs que mudam modificadores o deixam em paz",
		["Blaze Pack, Chaos Acolyte outfit, Wrathfire Pegasus, title Inferno-Crowned, %d tier skips"] =
			"Blaze Pack, outfit Chaos Acolyte, Wrathfire Pegasus, título Inferno-Crowned, %d saltos de tier",
		["Blue glacier crystal that never melts"] =
			"Cristal azul de geleira que nunca derrete",
		["Blue lightning crawls up your sides"] =
			"Relâmpagos azuis sobem pelo seu corpo",
		["Blue sparks dancing on your outfit"] =
			"Faíscas azuis dançam no seu outfit",
		["Blue waves rolling over your outfit"] =
			"Ondas azuis rolam sobre o seu outfit",
		["Bone and grave iron lit by green soul fire"] =
			"Osso e ferro de túmulo iluminados por fogo de alma verde",
		["Both addons of the Barbarian outfit, male and female look"] =
			"Os dois addons do outfit Barbarian, visual masculino e feminino",
		["Both addons of the Citizen outfit, male and female look"] =
			"Os dois addons do outfit Citizen, visual masculino e feminino",
		["Both addons of the Druid outfit, male and female look"] =
			"Os dois addons do outfit Druid, visual masculino e feminino",
		["Both addons of the Hunter outfit, male and female look"] =
			"Os dois addons do outfit Hunter, visual masculino e feminino",
		["Both addons of the Noble outfit, male and female look"] =
			"Os dois addons do outfit Noble, visual masculino e feminino",
		["Both addons of the Oriental outfit, male and female look"] =
			"Os dois addons do outfit Oriental, visual masculino e feminino",
		["Both addons of the Summoner outfit, male and female look"] =
			"Os dois addons do outfit Summoner, visual masculino e feminino",
		["Both addons of the Warrior outfit, male and female look"] =
			"Os dois addons do outfit Warrior, visual masculino e feminino",
		["Both addons of the Wizard outfit, male and female look"] =
			"Os dois addons do outfit Wizard, visual masculino e feminino",
		["Both addons, male and female look"] =
			"Os dois addons, visual masculino e feminino",
		["Store-bound, no weight: holds the loot when your backpack is full, %d slots"] =
			"Preso à loja, sem peso: guarda o loot quando a sua mochila está cheia, %d espaços",
		["Legendary and better, set pieces and uniques fly to the ground unless you tick them in its settings"] =
			"Lendário ou melhor, peças de set e únicos voam para o chão, a não ser que você os marque nas configurações dela",
		["In an instance it takes them too"] =
			"Numa instância ela também os guarda",
		["Brotherhood outfit and addons, Cinderhoof mount, title Emberkin, Arboreal transmog"] =
			"Outfit Brotherhood com addons, mount Cinderhoof, título Emberkin, transmog Arboreal",
		["Call it in Hero > Pets from level %d"] =
			"Chame-o em Personagem > Pets a partir do nível %d",
		["Hero > Cosmetics"] =
			"Personagem > Cosméticos",
		["Hero > Hideout"] =
			"Personagem > Hideout",
		["Hero > Transmog"] =
			"Personagem > Transmog",
		["Clears your unjustified kills and removes a red or black skull"] =
			"Apaga as suas mortes injustificadas e remove uma caveira vermelha ou preta",
		["Collects Rift Keys, Omen Keys and omen fragments while carried"] =
			"Coleta Rift Keys, Omen Keys e fragmentos de omen enquanto estiver com você",
		["Collects only gems while carried, so they stay apart from your orbs"] =
			"Coleta só gemas enquanto estiver com você, para ficarem separadas dos seus orbs",
		["Collects orbs, whetstones, rune shards and gems while carried (no gems with a Gem Pouch)"] =
			"Coleta orbs, whetstones, rune shards e gemas enquanto estiver com você (sem gemas se tiver uma Gem Pouch)",
		["Collects support runes and magic runes while carried, and takes runes by hand"] =
			"Coleta runas de suporte e runas mágicas enquanto estiver com você, e aceita runas colocadas à mão",
		["Its magic runes work by hotkey from your purse or backpack"] =
			"As runas mágicas dela funcionam por atalho na sua bolsa ou mochila",
		["Cosmetic only: it changes how your hideout looks and nothing else"] =
			"Só cosmético: muda a aparência do seu hideout e mais nada",
		["Crackling sparks jump from every step"] =
			"Faíscas crepitantes saltam a cada passo",
		["Dark cape, animated"] =
			"Capa sombria, animada",
		["Dark head accessory, animated"] =
			"Acessório de cabeça sombrio, animado",
		["Dark wings, animated"] =
			"Asas sombrias, animadas",
		["Death damage to a single target"] =
			"Dano de morte em um único alvo",
		["Doomtide and Falling Pyre burn blood red"] =
			"Doomtide e Falling Pyre queimam em vermelho-sangue",
		["Doomtide, Forked Storm and Falling Pyre burn and crackle in violet"] =
			"Doomtide, Forked Storm e Falling Pyre queimam e crepitam em violeta",
		["Dreadbone Spectra, the Umbral Smoke aura, the Spectral Pulse shader and the Bone Steed mount"] =
			"Dreadbone Spectra, a aura Umbral Smoke, o shader Spectral Pulse e o mount Bone Steed",
		["Drops of blood mark your way"] =
			"Gotas de sangue marcam o seu caminho",
		["Each Whetstone adds %d%% quality to an item with modifiers (up to %d%%, %d%% from Divine rarity)"] =
			"Cada Whetstone soma %d%% de qualidade a um item com modificadores (até %d%%, %d%% a partir da raridade Divina)",
		["Each step leaves a print of rime"] =
			"Cada passo deixa uma marca de geada",
		["Earth cape, animated"] =
			"Capa de terra, animada",
		["Earth damage in an area"] =
			"Dano de terra em área",
		["Earth head accessory, animated"] =
			"Acessório de cabeça de terra, animado",
		["Earth wings, animated"] =
			"Asas de terra, animadas",
		["Ember Pack, premium Ashen Pass, Doom Knight outfit and addons, Flamesteed, Pyre Gate portal"] =
			"Ember Pack, Ashen Pass premium, outfit Doom Knight com addons, Flamesteed, portal Pyre Gate",
		["Energy damage in an area"] =
			"Dano de energia em área",
		["Energy damage to a single target"] =
			"Dano de energia em um único alvo",
		["Every class"] =
			"Todas as classes",
		["Every outfit and addon you own comes along"] =
			"Todos os outfits e addons que você tem vão junto",
		["Fire cape, animated"] =
			"Capa de fogo, animada",
		["Fire damage in an area"] =
			"Dano de fogo em área",
		["Fire head accessory, animated"] =
			"Acessório de cabeça de fogo, animado",
		["Fire wings, animated"] =
			"Asas de fogo, animadas",
		["Five hours of double experience, one potion at a time"] =
			"Cinco horas de experiência em dobro, uma poção por vez",
		["Food that never runs out: %d minutes of regeneration a bite, like the best food, until you are full"] =
			"Comida que nunca acaba: %d minutos de regeneração por mordida, como a melhor comida, até você ficar satisfeito",
		["Full %s outfit with both addons, male and female look"] =
			"Outfit %s completo com os dois addons, visual masculino e feminino",
		["Glowing ember prints smoulder where you walk"] =
			"Marcas de brasa incandescente ardem por onde você anda",
		["Gold sparks dancing on your outfit"] =
			"Faíscas douradas dançam no seu outfit",
		["Golden prints that sparkle a moment"] =
			"Marcas douradas que cintilam por um instante",
		["Green leaf armour on orange heartwood"] =
			"Armadura de folhas verdes sobre cerne alaranjado",
		["Green venom drips from your steps"] =
			"Veneno verde pinga dos seus passos",
		["Green waves rolling over your outfit"] =
			"Ondas verdes rolam sobre o seu outfit",
		["Grey ash settles in your footprints"] =
			"Cinza acinzentada se assenta nas suas pegadas",
		["Gusts and leaves circle you"] =
			"Rajadas de vento e folhas giram à sua volta",
		["Heals a large amount of health"] =
			"Cura uma grande quantidade de vida",
		["Heals health"] =
			"Cura vida",
		["Heavy smoke with dark veins wraps round you"] =
			"Fumaça densa com veios escuros envolve você",
		["Hideout decoration (%s), for every character of your account"] =
			"Decoração de hideout (%s), para todos os personagens da sua conta",
		["Ice damage in an area"] =
			"Dano de gelo em área",
		["Iron Bellow, Red Frenzy and Bloodrage burst in storm blue"] =
			"Iron Bellow, Red Frenzy e Bloodrage explodem em azul-tempestade",
		["Iron Bellow, Red Frenzy and Bloodrage burst in violet; the bellow's rune turns arcane"] =
			"Iron Bellow, Red Frenzy e Bloodrage explodem em violeta; a runa do bellow se torna arcana",
		["It does not animate: it glides"] =
			"Não é animada: desliza",
		["It takes the aura slot: one aura, head accessory or cape at a time"] =
			"Ocupa o espaço da aura: uma aura, acessório de cabeça ou capa por vez",
		["Leaves and blossoms bloom at your feet"] =
			"Folhas e flores desabrocham aos seus pés",
		["Level %d"] =
			"Nível %d",
		["Light cape, animated"] =
			"Capa de luz, animada",
		["Light head accessory, animated"] =
			"Acessório de cabeça de luz, animado",
		["Light wings, animated"] =
			"Asas de luz, animadas",
		["Living wood, bark and leaf of the old groves, bound in bronze"] =
			"Madeira viva, casca e folha dos antigos bosques, presas em bronze",
		["Magic and rare monsters appear %d%% more often everywhere, for everyone, for %d hour"] =
			"Monstros mágicos e raros aparecem %d%% mais vezes em todo lugar, para todos, por %d hora",
		["Monk line"] =
			"Linha Monge",
		["Mystic, Necromancer and Templar lines"] =
			"Linhas Místico, Necromante e Templário",
		["Nimbus Wings, the Frost Bastion aura, the Frost Pulse shader and the Glacier Wyrm mount"] =
			"Nimbus Wings, a aura Frost Bastion, o shader Frost Pulse e o mount Glacier Wyrm",
		["No colours, no addons"] =
			"Sem cores, sem addons",
		["Not for season characters"] =
			"Não vale para personagens de temporada",
		["Not usable in combat"] =
			"Não pode ser usado em combate",
		["Once per account: %d days of Premium, the Loot Bag and the Auto Seller"] =
			"Uma vez por conta: %d dias de Premium, a Loot Bag e o Auto Seller",
		["Once per account: %d days of the Chaos Pact and Premium, the Loot Bag and the four pouches for orbs, keys, gems and runes"] =
			"Uma vez por conta: %d dias do Pacto e do Premium, a Loot Bag e as quatro bolsas de orbes, chaves, gemas e runas",
		["Once per account: the four pouches that sort your orbs, Rift Keys, gems and runes while you hunt"] =
			"Uma vez por conta: as quatro bolsas que separam seus orbes, Rift Keys, gemas e runas enquanto você caça",
		["Once per account: the Armoured War Horse mount, Vorondor Flames wings and the Ember orbiting aura"] =
			"Uma vez por conta: a montaria Armoured War Horse, as asas Vorondor Flames e a aura orbital Ember",
		["Once per account, up to level %d: Gale Ring aura, %d Great Spirit Potions, %d Supreme Health Potions"] =
			"Uma vez por conta, até o nível %d: aura Gale Ring, %d Great Spirit Potions, %d Supreme Health Potions",
		["Once per character"] =
			"Uma vez por personagem",
		["One look for both sexes"] =
			"Um visual para os dois sexos",
		["Outfit window"] =
			"Janela de outfits",
		["Pact: included"] =
			"Pact: incluído",
		["Pale silver and night-blue cloth under a crescent moon"] =
			"Tecido prateado pálido e azul-noite sob uma lua crescente",
		["Permanent, account-wide: an affinity stash tab for Rift Keys, omens, keys, maps"] =
			"Permanente, para toda a conta: uma aba de afinidade no stash para Rift Keys, omens, chaves e mapas",
		["Permanent, account-wide: an affinity stash tab for armour pieces and shields"] =
			"Permanente, para toda a conta: uma aba de afinidade no stash para peças de armadura e escudos",
		["Permanent, account-wide: an affinity stash tab for every gem you deposit"] =
			"Permanente, para toda a conta: uma aba de afinidade no stash para todas as gemas que você depositar",
		["Permanent, account-wide: an affinity stash tab for orbs, whetstones, rune shards"] =
			"Permanente, para toda a conta: uma aba de afinidade no stash para orbs, whetstones e rune shards",
		["Permanent, account-wide: an affinity stash tab for ores, herbs and shards"] =
			"Permanente, para toda a conta: uma aba de afinidade no stash para minérios, ervas e fragmentos",
		["Permanent, account-wide: an affinity stash tab for rings and amulets"] =
			"Permanente, para toda a conta: uma aba de afinidade no stash para anéis e amuletos",
		["Permanent, account-wide: an affinity stash tab for weapons and quivers"] =
			"Permanente, para toda a conta: uma aba de afinidade no stash para armas e aljavas",
		["Permanent, account-wide: deposit into the stash from anywhere"] =
			"Permanente, para toda a conta: deposite no stash de qualquer lugar",
		["Permanent, account-wide: +%d slots on your stash tab"] =
			"Permanente, para toda a conta: +%d slots na sua aba do stash",
		["Permanent, account-wide: +%d slots on your stash tab, %d%% off"] =
			"Permanente, para toda a conta: +%d slots na sua aba do stash, %d%% de desconto",
		["Up to %d (%d more slots)"] = "Até %d (%d slots a mais)",
		["Permanent, account-wide: a stash tab for potions, runes, ammo and food"] =
			"Permanente, para toda a conta: uma aba do stash para poções, runas, munição e comida",
		["Permanent, account-wide: a stash tab for creature products"] =
			"Permanente, para toda a conta: uma aba do stash para produtos de criaturas",
		["Permanent, account-wide: a stash tab for collectibles"] =
			"Permanente, para toda a conta: uma aba do stash para colecionáveis",
		["Permanent, account-wide: one more saved passive tree build"] =
			"Permanente, para toda a conta: mais uma build salva da árvore passiva",
		["Permanent: sells the Loot Bag on a timer, by the rarity tiers you pick, at NPC prices, gold to your bank"] =
			"Permanente: vende a Loot Bag de tempos em tempos, pelas faixas de raridade que você escolher, pelo preço dos NPCs, com o ouro indo para o seu banco",
		["Permanent: one more character on your account, created on the website"] =
			"Permanente: mais um personagem na sua conta, criado no site",
		["Pink petals fall where you step"] =
			"Pétalas rosa caem por onde você pisa",
		["Plain cape, animated"] =
			"Capa simples, animada",
		["Plain head accessory, animated"] =
			"Acessório de cabeça simples, animado",
		["Plain wings, animated"] =
			"Asas simples, animadas",
		["Premium account for %d days"] =
			"Conta premium por %d dias",
		["Premium account needed to wear it"] =
			"É preciso conta premium para usar",
		["Premium track of the Ashen Pass for your whole account: cosmetics only (titles, shaders, a frame, Everblight), %d coins back over the season (up to %d a week)"] =
			"Trilha premium do Ashen Pass para toda a sua conta: só cosméticos (títulos, shaders, uma moldura, Everblight), com %d coins de volta ao longo da season (até %d por semana)",
		["Ranger and Thief lines"] =
			"Linhas Ranger e Gatuno",
		["Rarity colours stay"] =
			"As cores de raridade continuam",
		["Red waves rolling over your outfit"] =
			"Ondas vermelhas rolam sobre o seu outfit",
		["Refunds every passive tree and Paragon point at once, without the gold cost of the normal resets"] =
			"Devolve de uma vez todos os pontos da árvore passiva e do Paragon, sem o custo em ouro dos resets normais",
		["Removes a magic field"] =
			"Remove um campo mágico",
		["Removes the modifier you choose at the crafting bench"] =
			"Remove o modificador que você escolher na bancada de crafting",
		["Restores a huge amount of health"] =
			"Restaura uma quantidade enorme de vida",
		["Restores a huge amount of mana"] =
			"Restaura uma quantidade enorme de mana",
		["Restores a large amount of health"] =
			"Restaura uma grande quantidade de vida",
		["Restores a large amount of mana"] =
			"Restaura uma grande quantidade de mana",
		["Restores a lot of health and mana"] =
			"Restaura muita vida e mana",
		["Restores health and mana"] =
			"Restaura vida e mana",
		["Royal gold set with cut emeralds"] =
			"Ouro real cravejado de esmeraldas lapidadas",
		["Runes orbit you in a violet ring"] =
			"Runas orbitam você num anel violeta",
		["Scuttle about as a green grave hand with an eye in its palm"] =
			"Escorra por aí como uma mão de túmulo verde com um olho na palma",
		["Scuttle about as a pink severed hand with an eye in its palm"] =
			"Escorra por aí como uma mão decepada rosa com um olho na palma",
		["Scuttle about as an icy blue severed hand with an eye in its palm"] =
			"Escorra por aí como uma mão decepada azul-gelo com um olho na palma",
		["Seen by all"] =
			"Visto por todos",
		["Shadow Veil, Shadow Step and Shadow Mend vanish in a pillar of light"] =
			"Shadow Veil, Shadow Step e Shadow Mend somem num pilar de luz",
		["Skewering Line flies golden arrows, Feral Command fiery bolts, Wild Bond a storm vortex"] =
			"Skewering Line dispara flechas douradas, Feral Command virotes flamejantes e Wild Bond um vórtice de tempestade",
		["Skills are kept, the passive tree is reset for free"] =
			"As skills são mantidas e a árvore passiva é reiniciada de graça",
		["Slows a target down a lot"] =
			"Deixa um alvo muito mais lento",
		["Smoke Bomb and Shadow Mend leave a green, venomous smoke"] =
			"Smoke Bomb e Shadow Mend deixam uma fumaça verde e venenosa",
		["Stacks up to %d hours"] =
			"Acumula até %d horas",
		["Stars fall round you in a slow crown"] =
			"Estrelas caem à sua volta numa coroa lenta",
		["Stones orbit you"] =
			"Pedras orbitam você",
		["Store-bound"] =
			"Preso à loja",
		["Storm cape, animated"] =
			"Capa de tempestade, animada",
		["Storm head accessory, animated"] =
			"Acessório de cabeça de tempestade, animado",
		["Storm wings, animated"] =
			"Asas de tempestade, animadas",
		["Sundering Palm, Pressure Points and Shadowfist Flurry strike in gold"] =
			"Sundering Palm, Pressure Points e Shadowfist Flurry atingem em dourado",
		["The %s mount, yours for good"] =
			"O mount %s, seu para sempre",
		["The Astral Electric outfit with both addons, the Stormkeep mount and the storm mantle aura"] =
			"O outfit Astral Electric com os dois addons, o mount Stormkeep e a aura do manto de tempestade",
		["The Astral Fire outfit with both addons, the Crimson Fang mount, Vorondor Flames and the Ember Crown aura"] =
			"O outfit Astral Fire com os dois addons, o mount Crimson Fang, Vorondor Flames e a aura Ember Crown",
		["The Astral Ice outfit with both addons, the Glacier Wyrm mount, Nimbus Wings and the Frost Bastion aura"] =
			"O outfit Astral Ice com os dois addons, o mount Glacier Wyrm, Nimbus Wings e a aura Frost Bastion",
		["The Auto Seller sells it"] =
			"O Auto Seller vende tudo",
		["The charges stay"] =
			"As cargas continuam",
		["Then pick the vocation in System > Services"] =
			"Depois escolha a vocação em Personagem > Serviços",
		["Then use it in System > Services, in a protection zone"] =
			"Depois use em Personagem > Serviços, numa zona de proteção",
		["This character keeps all five blessings for good: they come back after every death"] =
			"Este personagem mantém as cinco bênçãos para sempre: elas voltam depois de toda morte",
		["Town Portal style: a frame of blue ice that hums with cold"] =
			"Estilo de Town Portal: uma moldura de gelo azul que zumbe de frio",
		["Town Portal style: a gate of molten rock that spills embers"] =
			"Estilo de Town Portal: um portal de rocha derretida que espalha brasas",
		["Town Portal style: a gate overgrown with living green"] =
			"Estilo de Town Portal: um portal tomado por verde vivo",
		["Town Portal style: a golden arch full of sunlight"] =
			"Estilo de Town Portal: um arco dourado cheio de luz do sol",
		["Town Portal style: a red gate under a blood moon"] =
			"Estilo de Town Portal: um portal vermelho sob uma lua de sangue",
		["Town Portal style: a white palace door with a red veil"] =
			"Estilo de Town Portal: uma porta de palácio branca com um véu vermelho",
		["Trains distance"] =
			"Treina distance",
		["Trains fist fighting"] =
			"Treina fist fighting",
		["Trains magic level"] =
			"Treina nível mágico",
		["Trains melee"] =
			"Treina melee",
		["Trains shielding"] =
			"Treina shielding",
		["Transmog looks: a crested circlet, plate and greaves of the old falconers"] =
			"Visuais de transmog: um diadema com crista, a armadura e as grevas dos antigos falcoeiros",
		["Transmog looks: a green mothwing helmet, plate, legs and boots"] =
			"Visuais de transmog: um elmo verde de asa de mariposa, armadura, calças e botas",
		["Transmog looks: grand sanguine blade, cudgel, hatchet, bow and coil"] =
			"Visuais de transmog: lâmina sanguínea imponente, clava, machadinha, arco e espiral",
		["Transmog looks: hooded skull, bone-ribbed plate, legs and boots"] =
			"Visuais de transmog: caveira encapuzada, armadura de costelas de osso, calças e botas",
		["Transmog looks: soulshell plate, soulshanks, soulwalkers, soulbastion"] =
			"Visuais de transmog: armadura soulshell, soulshanks, soulwalkers e soulbastion",
		["Transmog looks: the cobra hood, sword, wand and rod"] =
			"Visuais de transmog: o capuz de cobra, espada, wand e rod",
		["Transmog looks: the gilded lion helmet, plate, shield and spellbook"] =
			"Visuais de transmog: o elmo de leão dourado, armadura, escudo e livro de magias",
		["Transmog looks: the lion longsword, axe, hammer, longbow, rod and wand"] =
			"Visuais de transmog: a espada longa de leão, machado, martelo, arco longo, rod e wand",
		["Transmog looks: the soulshroud, soulstrider legs, soulstalker boots"] =
			"Visuais de transmog: o soulshroud, as calças soulstrider e as botas soulstalker",
		["Up to %d"] =
			"Até %d",
		["Up to %d hours"] =
			"Até %d horas",
		["Upgrade of your Everfull Great Health Potion (level %d): %d-%d health a drink"] =
			"Melhoria da sua Everfull Great Health Potion (nível %d): %d-%d de vida por gole",
		["Upgrade of your Everfull Great Mana Potion (level %d): %d-%d mana a drink"] =
			"Melhoria da sua Everfull Great Mana Potion (nível %d): %d-%d de mana por gole",
		["Upgrade of your Everfull Great Spirit Potion (level %d): health and mana a drink"] =
			"Melhoria da sua Everfull Great Spirit Potion (nível %d): vida e mana por gole",
		["Upgrade of your Everfull Health Potion (level %d): %d-%d health a drink"] =
			"Melhoria da sua Everfull Health Potion (nível %d): %d-%d de vida por gole",
		["Upgrade of your Everfull Health Potion: health and mana a drink, one health and one mana charge"] =
			"Melhoria da sua Everfull Health Potion: vida e mana por gole, uma carga de vida e uma de mana",
		["Upgrade of your Everfull Mana Potion (level %d): %d-%d mana a drink"] =
			"Melhoria da sua Everfull Mana Potion (nível %d): %d-%d de mana por gole",
		["Upgrade of your Everfull Spirit Potion (level %d): health and mana a drink"] =
			"Melhoria da sua Everfull Spirit Potion (nível %d): vida e mana por gole",
		["Upgrade of your Everfull Ultimate Health Potion (level %d): %d-%d health a drink"] =
			"Melhoria da sua Everfull Ultimate Health Potion (nível %d): %d-%d de vida por gole",
		["Upgrade of your Everfull Ultimate Mana Potion (level %d): %d-%d mana a drink"] =
			"Melhoria da sua Everfull Ultimate Mana Potion (nível %d): %d-%d de mana por gole",
		["Upgrade of your Everfull Ultimate Spirit Potion (level %d): health and mana a drink"] =
			"Melhoria da sua Everfull Ultimate Spirit Potion (nível %d): vida e mana por gole",
		["Use the chest to get a bow with %d charges"] =
			"Use o baú para receber um bow com %d cargas",
		["Use the chest to get a fist training weapon with %d charges"] =
			"Use o baú para receber uma arma de treino de punho com %d cargas",
		["Use the chest to get a melee training weapon with %d charges"] =
			"Use o baú para receber uma arma de treino corpo a corpo com %d cargas",
		["Use the chest to get a rod with %d charges"] =
			"Use o baú para receber um rod com %d cargas",
		["Use the chest to get a shield with %d charges"] =
			"Use o baú para receber um shield com %d cargas",
		["Use the chest to get a wand with %d charges"] =
			"Use o baú para receber um wand com %d cargas",
		["Violet streaks race round your body"] =
			"Faixas violeta correm pelo seu corpo",
		["Violet wisps of shadow curl behind you"] =
			"Fiapos violeta de sombra se enroscam atrás de você",
		["Vorondor Flames, the Ember Crown aura, the Infernal Pulse shader and the Crimson Fang mount"] =
			"Vorondor Flames, a aura Ember Crown, o shader Infernal Pulse e o mount Crimson Fang",
		["Warrior, Thief and Templar lines"] =
			"Linhas Guerreiro, Gatuno e Templário",
		["Water cape, animated"] =
			"Capa de água, animada",
		["Water head accessory, animated"] =
			"Acessório de cabeça de água, animado",
		["Water wings, animated"] =
			"Asas de água, animadas",
		["It has its own layer: wear it with any aura, wings and cape"] =
			"Tem a sua própria camada: use com qualquer aura, asas e capa",
		["It has its own layer: wear it with any aura, wings and head accessory"] =
			"Tem a sua própria camada: use com qualquer aura, asas e acessório de cabeça",
		["They lift you off the ground"] =
			"Elas te erguem do chão",
		["Wear them with any aura, head accessory or cape"] =
			"Use com qualquer aura, acessório de cabeça ou capa",
		["White waves rolling over your outfit"] =
			"Ondas brancas rolam sobre o seu outfit",
		["Wind cape, animated"] =
			"Capa de vento, animada",
		["Wind head accessory, animated"] =
			"Acessório de cabeça de vento, animado",
		["Wind wings, animated"] =
			"Asas de vento, animadas",
		["You are logged out and return renamed"] =
			"Você é desconectado e volta com o novo nome",
		["Your character changes sex at once"] =
			"Seu personagem muda de sexo na hora",
		["Your highlighted loot labels sit on deep green"] =
			"Seus rótulos de loot em destaque ficam sobre verde profundo",
		["Your highlighted loot labels sit on night blue"] =
			"Seus rótulos de loot em destaque ficam sobre azul-noite",
		["Your highlighted loot labels sit on royal violet"] =
			"Seus rótulos de loot em destaque ficam sobre violeta real",
		["Your highlighted loot labels sit on smouldering ember"] =
			"Seus rótulos de loot em destaque ficam sobre brasa incandescente",
		["Your kills shatter into shards of ice"] =
			"Suas mortes se estilhaçam em cacos de gelo",
		["Your name in chat glows cinder orange for everyone"] =
			"Seu nome no chat brilha em laranja-cinza para todos",
		["Your name in chat shows amethyst for everyone"] =
			"Seu nome no chat aparece em ametista para todos",
		["Your name in chat shows frost blue for everyone"] =
			"Seu nome no chat aparece em azul-gelo para todos",
		["Your name in chat shows leaf green for everyone"] =
			"Seu nome no chat aparece em verde-folha para todos",
		["Your name in chat shows rose for everyone"] =
			"Seu nome no chat aparece em rosa para todos",
		["Your outfit fades to a pale, see-through ghost with a cold glow"] =
			"Seu outfit esmaece num fantasma pálido e translúcido com um brilho frio",
		["Your outfit sinks into violet dark; its edge flickers and slips away"] =
			"Seu outfit mergulha numa escuridão violeta; a borda tremula e escorrega",
		["Your outfit smoulders: a flickering ember edge and sparks drifting up"] =
			"Seu outfit arde em brasa: uma borda de brasas tremulantes e faíscas que sobem",
		["Your outfit turns to ice, rimed at the edges, with crystals that glint"] =
			"Seu outfit vira gelo, coberto de geada nas bordas, com cristais que reluzem",
		["Your outline runs deep blue below, white lightning above"] =
			"Seu contorno vai de azul profundo embaixo a relâmpagos brancos em cima",
		["Your outline runs red at your feet, burning gold at your crown"] =
			"Seu contorno vai de vermelho nos pés a ouro ardente na coroa",
		["Zealotry and Purging Nova burn in red and fire"] =
			"Zealotry e Purging Nova queimam em vermelho e fogo",
		["Zealotry, Purging Nova and Vow of Mending glow in violet"] =
			"Zealotry, Purging Nova e Vow of Mending brilham em violeta",
		["Switch frames in Info & Services > Services"] =
			"Troque de moldura em Info & Serviços > Serviços",
		["Wings for every outfit, yours for good"] =
			"Asas para todo outfit, suas para sempre",
		["An aura around your character, yours for good"] =
			"Uma aura em volta do seu personagem, sua para sempre",
		["You own %d of its parts: they are left out of the price"] =
			"Você já tem %d das peças: elas ficam fora do preço",
		["+%d days of Chaos Pact"] =
			"+%d dias de Chaos Pact",
		["Increased damage to Dragons +%d%%"] =
			"Dano aumentado a Dragões +%d%%",
		["Increased damage to Demons +%d%%"] =
			"Dano aumentado a Demônios +%d%%",
		["Increased damage to Undead +%d%%"] =
			"Dano aumentado a Mortos-vivos +%d%%",
		["Increased damage to Humans +%d%%"] =
			"Dano aumentado a Humanos +%d%%",
		["Increased damage to Humanoids +%d%%"] =
			"Dano aumentado a Humanoides +%d%%",
		["Increased damage to Beasts +%d%%"] =
			"Dano aumentado a Feras +%d%%",
		["Increased damage to Elementals +%d%%"] =
			"Dano aumentado a Elementais +%d%%",
		["Increased damage to Insects and Arachnids +%d%%"] =
			"Dano aumentado a Insetos e Aracnídeos +%d%%",
		["Fire Resistance +%d%%"] =
			"Resistência a fogo +%d%%",
		["Ice Resistance +%d%%"] =
			"Resistência a gelo +%d%%",
		["Energy Resistance +%d%%"] =
			"Resistência a energia +%d%%",
		["Earth Resistance +%d%%"] =
			"Resistência a terra +%d%%",
		["Death Resistance +%d%%"] =
			"Resistência a morte +%d%%",
		["Holy Resistance +%d%%"] =
			"Resistência sagrada +%d%%",
		["Orb Find +%d%%"] =
			"Orb Find +%d%%",
		["Movement Speed out of Combat +%d%%"] =
			"Velocidade de Movimento fora de Combate +%d%%",
		["Reputation +%d%%"] =
			"Reputação +%d%%",
		-- Round 8: the Memorial statues, Treasure Goblin taunts and the Monk stun shout
		["1 other"] =
			"1 outro",
		["%d others"] =
			"%d outros",
		["heroes who keep their names"] =
			"heróis que mantêm os nomes em segredo",
		["A guardian statue. Realm first of %s: %s, slain by %s on %s."] =
			"Uma estátua guardiã. Primeiro do reino em %s: %s, derrotado por %s em %s.",
		["a hero who keeps their name"] =
			"um herói que mantém o nome em segredo",
		["A statue. %s record of %s: %s, %s. Set on %s."] =
			"Uma estátua. Recorde de %s em %s: %s, %s. Estabelecido em %s.",
		["adventurer"] =
			"aventureiro",
		["fallen"] =
			"caído",
		["A memorial stone. Here lies %s, a level %d %s, %s on %s. Fallen in Hardcore, %s."] =
			"Uma pedra memorial. Aqui jaz %s, nível %d de %s, %s em %s. Caiu no Hardcore, %s.",
		["The Ember Memorial, %s. %s, %s and %d of the fallen are remembered here."] =
			"O Ember Memorial, %s. %s, %s e %d dos caídos são lembrados aqui.",
		["%d realm first"] =
			"%d primeiro do reino",
		["%d realm firsts"] =
			"%d primeiros do reino",
		["%d record"] =
			"%d recorde",
		["%d records"] =
			"%d recordes",
		["The statues turn every %d minutes (page %d of %d)."] =
			"As estátuas giram a cada %d minutos (página %d de %d).",
		["Past seasons: the website's Memorial page."] =
			"Temporadas passadas: a página do Memorial no site.",
		["Ha! Too slow!"] =
			"Ha! Lento demais!",
		["Mine! All mine!"] =
			"Meu! Tudo meu!",
		["You'll never catch me!"] =
			"Você nunca vai me pegar!",
		["Shiny, shiny!"] =
			"Brilhante, brilhante!",
		["Nyah nyah!"] =
			"Nyah nyah!",
		["Hands off my sack!"] =
			"Mãos fora da minha sacola!",
		["Hee hee hee!"] =
			"Hi hi hi!",
		["Catch me if you can!"] =
			"Me pegue se for capaz!",
		["Ooh, shiny..."] =
			"Ooh, brilhante...",
		["Ha ha!"] =
			"Ha ha!",
		["Stunned!"] =
			"Atordoado!",
		-- Round 8: faction offer texts
		["The faction tabard: an aura around your character."] =
			"O tabard da facção: uma aura em volta do seu personagem.",
		["A faction mount, yours for good."] =
			"Um mount da facção, seu para sempre.",
		-- Round 9 (O317): Pacto Completo, Pact Marks, expiry warnings, store prices by level and for a second character
		["That cosmetic is not on the Marks shelf."] =
			"Esse cosmético não está na prateleira de Marks.",
		["Your account owns that cosmetic already."] =
			"Sua conta já tem esse cosmético.",
		["You need %d Pact Marks for that and have %d."] =
			"Você precisa de %d Pact Marks para isso e tem %d.",
		["You bought %s with %d Pact Marks. See Hero > Cosmetics."] =
			"Você comprou %s com %d Pact Marks. Veja em Herói > Cosméticos.",
		["Something went wrong. Your Marks were refunded."] =
			"Algo deu errado. Seus Marks foram devolvidos.",
		["Your Chaos Pact ends in %d days. Renew it in Store > Premium & Services."] =
			"Seu Chaos Pact termina em %d dias. Renove em Store > Premium & Services.",
		["Your Chaos Pact ends within 24 hours. Renew it in Store > Premium & Services."] =
			"Seu Chaos Pact termina em menos de 24 horas. Renove em Store > Premium & Services.",
		["Your Chaos Pact and your Premium end in %d days. The Pacto Completo renews both: Store > Premium & Services."] =
			"Seu Chaos Pact e seu Premium terminam em %d dias. O Pacto Completo renova os dois: Store > Premium & Services.",
		["Your Chaos Pact and your Premium end within 24 hours. The Pacto Completo renews both: Store > Premium & Services."] =
			"Seu Chaos Pact e seu Premium terminam em menos de 24 horas. O Pacto Completo renova os dois: Store > Premium & Services.",
		-- store descriptions, sentence by sentence (shop.lua localDescription)
		["Chaos Pact: stamina x1.5, remote stash, +25 slots, Auto Seller, 5 Marks a day"] =
			"Chaos Pact: stamina x1,5, guardar de qualquer lugar, +25 vagas, Auto Seller, 5 Marks por dia",
		["Premium: premium outfits, mounts, houses, offline training"] =
			"Premium: outfits e mounts premium, casas, treino offline",
		["30 days: stamina x1.5, remote stash, +25 slots, Auto Seller, cosmetics"] =
			"30 dias: stamina x1,5, guardar de qualquer lugar, +25 vagas, Auto Seller, cosméticos",
		["60 coins up to level 200, 100 up to level 500, 150 above"] =
			"60 coins até o nível 200, 100 até o nível 500, 150 acima",
		["300 coins up to level 200, 500 up to level 500, 750 above"] =
			"300 coins até o nível 200, 500 até o nível 500, 750 acima",
		["%s was taken back: the donation that paid for it was refunded or charged back."] =
			"%s foi retirado: a doação que o pagou foi reembolsada ou contestada.",
		["2 a week in all Lasting weapons"] =
			"2 por semana em todas as armas Lasting",
		["Another character of your account has it: %d%% off"] =
			"Outro personagem da sua conta já tem: %d%% de desconto",
		-- Founder Pack (O322, founder_config.lua, shop.lua)
		["Once per account, never sold again"] =
			"Uma vez por conta, nunca mais vendido",
		["Gold Peacock Wings, the Royal Coronet and the Founder title, yours for good"] =
			"Gold Peacock Wings, a Royal Coronet e o título Founder, seus para sempre",
		["Pyre Seraph Wings, the Phoenix Plume Cape, the Double Halo, the Founder plate frame and the Grand Founder title, yours for good"] =
			"Pyre Seraph Wings, a Phoenix Plume Cape, o Double Halo, a moldura de placa Founder e o título Grand Founder, seus para sempre",
		["%s is not on sale yet."] =
			"%s ainda não está à venda.",
		["Founder Pack, a limited sale, coming soon"] =
			"Founder Pack, uma venda limitada, em breve",
		["%s is no longer on sale."] =
			"%s não está mais à venda.",
		-- Old stash tabs worth 4 expansions (O316 follow-up, stash_config.lua messages.tabsRaised)
		["Your old stash tabs are now worth %d slots each (%d Stash Slot Expansions). Your stash has %d slots."] =
			"Suas abas antigas do stash agora valem %d espaços cada (%d Stash Slot Expansions). Seu stash tem %d espaços.",
		-- Salvage of a full bag in a chain of batches (O319, salvage.lua)
		[" The rest of the bag follows."] = " O resto da bolsa vem a seguir.",
		["The bag changed: the salvage stopped. Check the list and confirm again."] =
			"A bolsa mudou: a reciclagem parou. Confira a lista e confirme de novo.",
		-- Hunt warnings (O323, hunt_warnings.lua)
		["Danger: much stronger monsters ahead (level %d+)."] = "Perigo: monstros muito mais fortes adiante (nível %d+).",
		["Caution: you are in an area of level %d+. Its monsters are much stronger."] =
			"Cuidado: você está numa área de nível %d+. Os monstros daqui são muito mais fortes.",
		-- Travel to an NPC (O330, npc_travel.lua, npc_travel_core.lua, npc_travel_config.lua)
		["Travel to an NPC is switched off."] = "A viagem até um NPC está desligada.",
		["Finish opening your portal first."] = "Termine de abrir o seu portal primeiro.",
		["You can travel to an NPC again in 1 second."] = "Você poderá viajar até um NPC de novo em 1 segundo.",
		["You can travel to an NPC again in %d seconds."] = "Você poderá viajar até um NPC de novo em %d segundos.",
		["Finish or skip the tutorial first: the NPCs of the city wait for you after the island."] =
			"Termine ou pule o tutorial primeiro: os NPCs da cidade esperam por você depois da ilha.",
		["You cannot travel to an NPC from %s: leave through its own exit."] =
			"Você não pode viajar até um NPC a partir de %s: saia pela saída própria.",
		["an arena match"] = "uma partida de arena",
		["a guild siege"] = "um cerco de guilda",
		["your hideout"] = "o seu esconderijo",
		["the Scorched Marches"] = "as Scorched Marches",
		["You cannot travel to an NPC while you are in combat."] = "Você não pode viajar até um NPC em combate.",
		["You cannot travel to an NPC while you carry a skull."] = "Você não pode viajar até um NPC com uma caveira.",
		["That place is not on the map."] = "Esse lugar não está no mapa.",
		["%s is not at their post right now."] = "%s não está no seu posto agora.",
		["You are already next to %s."] = "Você já está ao lado de %s.",
		["There is no free spot in front of %s right now. Try again in a moment."] =
			"Não há lugar livre diante de %s agora. Tente de novo em instantes.",
		["%s was not found: you stand at the temple of the town."] =
			"%s não foi encontrado: você está no templo da cidade.",
		["You stand before %s."] = "Você está diante de %s.",
		["Tavish Coldhand, the stash keeper, in the market of the teleport room in Cinderhold"] =
			"Tavish Coldhand, o guardião do stash, no mercado da sala de teleportes de Cinderhold",
		["Vessa Hollowmark, the pocket boss NPC, in the market of the teleport room in Cinderhold"] =
			"Vessa Hollowmark, a NPC dos pocket chefes, no mercado da sala de teleportes de Cinderhold",
		["Cassian Auric, the banker, in the market of the teleport room in Cinderhold"] =
			"Cassian Auric, o banqueiro, no mercado da sala de teleportes de Cinderhold",
		["Halvard Deedkeeper, the house broker, in the market of the teleport room in Cinderhold"] =
			"Halvard Deedkeeper, o corretor de casas, no mercado da sala de teleportes de Cinderhold",
		["Pell Ashmere, the services clerk, in the market of the teleport room in Cinderhold"] =
			"Pell Ashmere, o atendente de serviços, no mercado da sala de teleportes de Cinderhold",
		["Mordecai Ashwager, the Gambler, in the market of the teleport room in Cinderhold"] =
			"Mordecai Ashwager, o Gambler, no mercado da sala de teleportes de Cinderhold",
		["Iselde Varrow, the Conquest vendor, in the market of the teleport room in Cinderhold"] =
			"Iselde Varrow, a vendedora de Conquest, no mercado da sala de teleportes de Cinderhold",
		["Osric the Chandler, in the market of the teleport room in Cinderhold"] =
			"Osric the Chandler, no mercado da sala de teleportes de Cinderhold",
		["the Material Broker, in the market of the teleport room in Cinderhold"] =
			"o Material Broker, no mercado da sala de teleportes de Cinderhold",
		["the Loot Buyer, in the market of the teleport room in Cinderhold"] =
			"o Loot Buyer, no mercado da sala de teleportes de Cinderhold",
		["the Keeper of Trials, in the market of the teleport room in Cinderhold"] =
			"o Keeper of Trials, no mercado da sala de teleportes de Cinderhold",
		["the Ascendant Oracle, in the market of the teleport room in Cinderhold"] =
			"o Ascendant Oracle, no mercado da sala de teleportes de Cinderhold",
		["Archivist Maelis, in the market of the teleport room in Cinderhold"] =
			"Archivist Maelis, no mercado da sala de teleportes de Cinderhold",
		["Archivist Odrenna, in the market of the teleport room in Cinderhold"] =
			"Archivist Odrenna, no mercado da sala de teleportes de Cinderhold",
		["Veyra the Apothecary, in the market of the teleport room in Cinderhold"] =
			"Veyra the Apothecary, no mercado da sala de teleportes de Cinderhold",
		["Warden Ysolde, in the market of the teleport room in Cinderhold"] =
			"Warden Ysolde, no mercado da sala de teleportes de Cinderhold",
		["Forgemaster Brannoc, next to the temple of Mirewake"] = "Forgemaster Brannoc, ao lado do templo de Mirewake",
		["Cantor Velith, next to the temple of Bellwatch"] = "Cantor Velith, ao lado do templo de Bellwatch",
		["Elder Bramwyn, next to the temple of Thornmere"] = "Elder Bramwyn, ao lado do templo de Thornmere",
		-- O368: new player level gates (the systems refuse below their level; their NPCs say it too)
		["The Gambler opens at level %d."] = "The Gambler abre no nível %d.",
		["Professions open at level %d."] = "As profissões abrem no nível %d.",
		["Transmog opens at level %d."] = "O Transmog abre no nível %d.",
		["The hideout opens at level %d."] = "O esconderijo abre no nível %d.",
		["Factions open at level %d."] = "As facções abrem no nível %d.",
		["Guild wars open at level %d."] = "As guerras de guilda abrem no nível %d.",
		["The Conquest vendor opens at level %d."] = "O vendedor de Conquest abre no nível %d.",
		["The Rift Atlas opens at level %d."] = "O Rift Atlas abre no nível %d.",
		["The Waystone Atlas opens at level %d."] = "O Waystone Atlas abre no nível %d.",
		["The Season Pass opens at level %d."] = "O Season Pass abre no nível %d.",
		["Come back at level %d. Your gold buys potions for now."] =
			"Volte no nível %d. Por enquanto, o seu ouro compra poções.",
		["Come back at level %d. %s takes no oaths from the untried."] =
			"Volte no nível %d. %s não aceita juramentos de quem não foi testado.",
		["Come back at level %d. Keep the tokens you earn until then."] =
			"Volte no nível %d. Guarde os tokens que ganhar até lá.",
		-- Level milestones (O378, milestones.lua, milestones_config.lua texts; "Level %d" and the full backpack line are
		-- above)
		["Milestone reached. Title: %s. Milestone Cache: %s."] =
			"Marco alcançado. Título: %s. Milestone Cache: %s.",
		["Next milestone: level %d."] =
			"Próximo marco: nível %d.",
		["%s reached level %d and earned the title %s."] =
			"%s alcançou o nível %d e ganhou o título %s.",
		-- The Weekly Challenge (O390, weekly_challenge.lua, weekly_challenge_core.lua W.entryProblem)
		["The Weekly Challenge is closed: its dungeon was not built at this start."] =
			"O Desafio Semanal está fechado: a dungeon dele não foi construído nesta inicialização.",
		["This week's Weekly Challenge opens at the next server save (the dungeon still has last week's layout)."] =
			"O Desafio Semanal desta semana abre no próximo server save (a dungeon ainda tem o mapa da semana passada).",
		["Weekly Challenge %s cleared in %s (%s). Your best this week: %s. See Leaderboards."] =
			"Desafio Semanal %s concluído em %s (%s). Seu melhor tempo nesta semana: %s. Veja os Leaderboards.",
		["Weekly Challenge %s cleared in %s: not ranked, no real run is that fast (at least %s)."] =
			"Desafio Semanal %s concluído em %s: fora do ranking, nenhuma corrida real é tão rápida (no mínimo %s).",
		-- The Group Queue (O407, groupqueue.lua, groupqueue_core.lua; dungeons.lua ChaosDungeons.queueJoin)
		["Dungeon: %s"] =
			"Dungeon: %s",
		["Arena %s"] =
			"Arena %s",
		["Dungeon %s (difficulty %d)"] =
			"Dungeon %s (dificuldade %d)",
		["the raid"] =
			"a raid",
		["Group Queue: %s found. Ready check: accept within %d seconds."] =
			"Fila em Grupo: %s encontrada. Confirmação de prontidão: aceite em até %d segundos.",
		["Group Queue: %s found. You left your other queues."] =
			"Fila em Grupo: %s encontrada. Você saiu das outras filas.",
		["The Group Queue is closed."] =
			"A Fila em Grupo está fechada.",
		["You are in the Group Queue already: leave it first."] =
			"Você já está na Fila em Grupo: saia dela primeiro.",
		["A party member is in the Group Queue already."] =
			"Um membro do grupo já está na Fila em Grupo.",
		["No queue took your group (the reasons are in the messages above)."] =
			"Nenhuma fila aceitou o seu grupo (os motivos estão nas mensagens acima).",
		["Group Queue: you joined %s."] =
			"Fila em Grupo: você entrou em %s.",
		["Group Queue: not joined: %s."] =
			"Fila em Grupo: não entrou em: %s.",
		["You are not in the Group Queue."] =
			"Você não está na Fila em Grupo.",
		["Group Queue: you left every queue."] =
			"Fila em Grupo: você saiu de todas as filas.",
		["Group Queue: %s left the queues, so did your party."] =
			"Fila em Grupo: %s saiu das filas, e o seu grupo também.",
		["Group Queue: the party leader is gone, the raid stays closed."] =
			"Fila em Grupo: o líder do grupo saiu, a raid continua fechada.",
		["Group Queue: the raid did not open: %s"] =
			"Fila em Grupo: a raid não abriu: %s",
		["Group Queue: everyone is ready for %s."] =
			"Fila em Grupo: todos estão prontos para %s.",
		["Group Queue: %s declined the ready check. Your group left every queue."] =
			"Fila em Grupo: %s recusou a confirmação de prontidão. O seu grupo saiu de todas as filas.",
		["The raid ready check is not available."] =
			"A confirmação de prontidão da raid não está disponível.",
		["A ready check needs a party. Alone, open the raid from the Raid window."] =
			"A confirmação de prontidão precisa de um grupo. Sozinho, abra a raid pela janela Raid.",
		["Group Queue: %s asks for a raid ready check. Accept within %d seconds."] =
			"Fila em Grupo: %s pede uma confirmação de prontidão para a raid. Aceite em até %d segundos.",
		["Group Queue: no answer from %s. Your group left every queue."] =
			"Fila em Grupo: sem resposta de %s. O seu grupo saiu de todas as filas.",
		["Group Queue: you are in no queue any more."] =
			"Fila em Grupo: você não está mais em nenhuma fila.",
		["Group Queue: %s logged out during the ready check. Your group left every queue."] =
			"Fila em Grupo: %s saiu do jogo durante a confirmação de prontidão. O seu grupo saiu de todas as filas.",
		["Only the party leader can queue the party."] =
			"Só o líder do grupo pode colocar o grupo na fila.",
		["Pick at least one queue."] =
			"Escolha pelo menos uma fila.",
		["That arena mode does not exist."] =
			"Esse modo de arena não existe.",
		["Arena: 1v1 is played alone, 2v2 as a party of two, 3v3 as a party of three."] =
			"Arena: o 1v1 se joga sozinho, o 2v2 em um grupo de dois, o 3v3 em um grupo de três.",
		["Your party is too large for the battleground."] =
			"O seu grupo é grande demais para o battleground.",
		["That dungeon does not exist."] =
			"Essa dungeon não existe.",
		["You are in a dungeon queue already."] =
			"Você já está em uma fila de dungeon.",
		["solo"] = "sozinho",
		["party"] = "em grupo",
		-- Weapon families (weapon_families_core.lua F.note, the weapon tooltip line, O454); the percent signs are %% as in a fixed text
		["Sword: tempo. Each hit on the same target speeds up your swing, up to 20%% faster, and adds up to +2%% increased damage. Best on one target. A new target starts over."] =
			"Espada: tempo. Cada golpe no mesmo alvo acelera o seu ataque, até 20%% mais rápido, e soma até +2%% de dano aumentado. Melhor contra um alvo. Um novo alvo recomeça.",
		["Axe: cleave. 14%% of each hit is split among the monsters next to the target. Costs 2.5%% damage on one target. Best in packs."] =
			"Machado: golpe em arco. 14%% de cada golpe se divide entre os monstros ao lado do alvo. Custa 2,5%% de dano contra um alvo. Melhor contra grupos.",
		["Club: impact. A hit has a 25%% chance to daze a monster: it cannot attack for 0.7 s, then rests for 3 s. A boss is only slowed. Costs 2.5%% damage on one target."] =
			"Clava: impacto. Um golpe tem 25%% de chance de atordoar um monstro: ele não ataca por 0,7 s e depois descansa por 3 s. Um chefe só fica lento. Custa 2,5%% de dano contra um alvo.",
		-- Player defence (player_defence.lua, the resistance penalty by level, O464)
		["Warning: at level %d all your resistances drop by %d points. Raise them before you get there."] =
			"Atenção: no nível %d todas as suas resistências caem %d pontos. Aumente-as antes de chegar lá.",
		["Your resistances now carry a penalty of %d points (level %d). Raise them with gear and the passive tree."] =
			"Suas resistências agora têm uma penalidade de %d pontos (nível %d). Aumente-as com equipamentos e a árvore passiva.",
		["The monster you finish blows away as sand in the wind, top first"] =
			"O monstro que você abate se desfaz em areia levada pelo vento, de cima para baixo",
		["The monster you finish comes apart into its own pixels that drift and fade"] =
			"O monstro que você abate se desfaz nos próprios pixels, que vão à deriva e somem",
		["The monster you finish crumbles to grey ash and falls"] =
			"O monstro que você abate se esfarela em cinza e cai",
		["The monster you finish freezes, shatters into shards and melts away"] =
			"O monstro que você abate congela, se estilhaça em cacos e derrete",
		["Witchfire Bolt, Falling Pyre and Doomtide burn in a ring of banked embers"] =
			"Witchfire Bolt, Falling Pyre e Doomtide queimam em um anel de brasas",
		["Rime Bloom and Frozen Crypt burst in tall spikes of ice"] =
			"Rime Bloom e Frozen Crypt explodem em longas lanças de gelo",
		["Crimson Covenant spreads a ring of shadow instead of blood"] =
			"Crimson Covenant espalha um anel de sombra em vez de sangue",
		["Forked Storm throws arcane orbs and violet lightning"] =
			"Forked Storm lança orbes arcanos e raios violeta",
		["Blightswarm, Briar Prison and Primordial Squall burst in a cloud of shadow instead of spores"] =
			"Blightswarm, Briar Prison e Primordial Squall explodem em uma nuvem de sombra em vez de esporos",
		["Martyr's Pyre and Pyre of Absolution burn in a flaring ring of fire"] =
			"Martyr's Pyre e Pyre of Absolution queimam em um anel de fogo rugindo",
		["Bell of Reckoning, Rampart Quake and Pyre of Absolution strike in a violet dome"] =
			"Bell of Reckoning, Rampart Quake e Pyre of Absolution atingem em uma cúpula violeta",
		["Sanctum Verdict, Zealot's Wrath and Hammer of Ember Dawn flare in red"] =
			"Sanctum Verdict, Zealot's Wrath e Hammer of Ember Dawn brilham em vermelho",
		["Judgment of Iron and Red Frenzy burst in gold instead of red"] =
			"Judgment of Iron e Red Frenzy explodem em dourado em vez de vermelho",
		["Thousand-Echo Palm and Tidal Palm strike in cold blue"] =
			"Thousand-Echo Palm e Tidal Palm atingem em azul frio",
		["Chi Lance and Mistborne Strike strike in gold"] =
			"Chi Lance e Mistborne Strike atingem em dourado",
		["Hollow Knuckle strikes in red, Chi Lance and Thousand-Echo Palm send a wave of blood"] =
			"Hollow Knuckle atinge em vermelho; Chi Lance e Thousand-Echo Palm enviam uma onda de sangue",
		["Blightbrand burns with grave-light, not venom"] =
			"Blightbrand queima com luz de sepulcro, não com veneno",
		["Soulrend Beam opens a rift of arcane light"] =
			"Soulrend Beam abre uma Rift de luz arcana",
		-- Waystone endgame (O666, waystone_endgame.lua)
		["Waystone endgame: first clear of tier %d, +1 atlas point (%d to spend)."] =
			"Fim de jogo das waystones: primeira conclusão do tier %d, +1 ponto do atlas (%d para gastar).",
		["The map boss leaves a chest: %s."] =
			"O chefe do mapa deixa um baú: %s.",
		["%s answers the fall of the map's boss."] =
			"%s responde à queda do chefe do mapa.",
		["Rank bought."] =
			"Nível comprado.",
		["You have no atlas point to spend."] =
			"Você não tem ponto do atlas para gastar.",
		["That stat is at its top rank."] =
			"Esse atributo está no nível máximo.",
		["No such stat."] =
			"Esse atributo não existe.",
		["Your endgame atlas is empty."] =
			"Seu atlas do fim de jogo está vazio.",
		["Every rank refunded."] =
			"Todos os níveis foram devolvidos.",
		-- Greater Rift (rift.lua, greater_ladder.lua, O668)
		["%s The Greater Rift collapses and the key drops a tier."] =
			"%s O Greater Rift desaba e a chave cai um tier.",
		["Greater Rift tier %d sealed in %d:%02d. The key climbs to tier %d."] =
			"Greater Rift tier %d selado em %d:%02d. A chave sobe para o tier %d.",
		["The Greater Rift is closed."] =
			"O Greater Rift está fechado.",
		["Omen fragments are not installed on this server."] =
			"Os fragmentos de omen não estão instalados neste servidor.",
		["You bound %d Greater Rift Keys today; try again tomorrow."] =
			"Você já forjou %d Greater Rift Keys hoje; tente de novo amanhã.",
		["You need %d omen fragments to bind a Greater Rift Key (you carry %d)."] =
			"Você precisa de %d fragmentos de omen para forjar uma Greater Rift Key (você tem %d).",
		["The Ember Atlas gives your pocket charge back."] =
			"O Atlas das Brasas devolve a sua carga de bolsão.",
		["You need %d omen fragments, or Omen Keys worth %d each, to bind a Greater Rift Key (you carry %d fragments and %d keys)."] =
			"Você precisa de %d fragmentos de omen, ou Omen Keys que valem %d cada, para forjar uma Greater Rift Key (você tem %d fragmentos e %d chaves).",
		["A Greater Rift Key needs level %d."] =
			"Uma Greater Rift Key exige nível %d.",
		["Greater Rift: a tier %d guardian may leave a Greater Rift Key, or %d omen fragments bind one. The ladder and the key are on the Rift Keys page of the Info window."] =
			"Greater Rift: um guardião de tier %d pode deixar uma Greater Rift Key, ou %d fragmentos de omen forjam uma. O ranking e a chave estão na página Rift Keys da janela Info.",
		["Greater Rift tier %d, a new personal best: %s."] =
			"Greater Rift tier %d, novo recorde pessoal: %s.",
		["Greater Rift season %d has ended: %s, place %d, tier %d. %s."] =
			"A temporada %d do Greater Rift acabou: %s, posição %d, tier %d. %s.",
		["Greater Rift, season %d."] =
			"Greater Rift, temporada %d.",
		["Your best, solo: tier %d in %s."] =
			"Seu melhor, solo: tier %d em %s.",
		["Your best, party: tier %d in %s."] =
			"Seu melhor, grupo: tier %d em %s.",
		["You have not sealed a Greater Rift this season. A tier 15 guardian may leave a Greater Rift Key, or %d omen fragments bind one (Bind Greater Key)."] =
			"Você ainda não selou um Greater Rift nesta temporada. Um guardião de tier 15 pode deixar uma Greater Rift Key, ou %d fragmentos de omen forjam uma (Bind Greater Key).",
		["Top, solo, your class line:"] =
			"Melhores, solo, sua linha de classe:",
		["Top, party, your class line:"] =
			"Melhores, grupo, sua linha de classe:",
		["The season ends in %d days."] =
			"A temporada termina em %d dias.",
		["Greater Rift season %d has ended. Season %d begins."] =
			"A temporada %d do Greater Rift acabou. A temporada %d começa.",
		-- Spell awakening (O686 phase 7, spell_awakening.lua)
		-- O871 phase 2: one Seal counter, the message names the source
		["Seals +%d from the %s (%d held)."] =
			"Selos +%d de %s (%d em mãos).",
		["waystone map"] = "mapa de waystone",
		["Ascended boss"] = "chefe Ascended",
		["Greater Rift"] = "Greater Rift",
		["%s awakens: %s."] =
			"%s desperta: %s.",
		-- Scheduled mini-events (O829, minievents.lua, minievents_config.lua)
		["Ember Rush"] = "Ember Rush",
		["Champion Hunt"] = "Champion Hunt",
		["Gathering Race"] = "Gathering Race",
		["Arena Free-for-all"] = "Arena Free-for-all",
		["Profession Surge"] = "Profession Surge",
		["A swarm of treasure goblins pours into %s. Hit them, slay them: the hoard is shared by your part."] =
			"Um enxame de treasure goblins invade %s. Acerte, mate: o tesouro é dividido pela sua parte.",
		["A marked champion stalks the hunt of every level band. The first party to slay one wins the top reward."] =
			"Um campeão marcado ronda a hunt de cada faixa de nível. O primeiro grupo a matar um leva a maior recompensa.",
		["Gathering race: the most %s gathered in 15 minutes wins. Any node, any hunt."] =
			"Gathering Race: vence quem mais coletar %s em 15 minutos. Qualquer ponto, qualquer hunt.",
		["Free-for-all in %s: press Join in the event window, then every kill counts. No loss on death between the joined."] =
			"Arena Free-for-all em %s: aperte Entrar na janela do evento, e cada abate conta. Sem perda na morte entre os inscritos.",
		["Profession Surge: every gather gives double profession experience for 20 minutes."] =
			"Profession Surge: cada coleta dá o dobro de experiência de profissão por 20 minutos.",
		["%s has begun! %s"] = "%s começou! %s",
		["%s in %d minute%s! %s Join from its window or walk in."] = "%s em %d minuto%s! %s Entre pela janela dele ou vá até lá.",
		["%s reward (rank %d, %d%% of the score): %d gold to your bank%s%s."] =
			"Recompensa de %s (posição %d, %d%% dos pontos): %d de ouro no seu banco%s%s.",
		["Champion Hunt: %s slew the first champion (%s)! The top reward is theirs."] =
			"Champion Hunt: %s matou o primeiro campeão (%s)! A maior recompensa é deles.",
		["Champion Hunt: the %s champion of %s is slain."] = "Champion Hunt: o campeão %s de %s foi morto.",
		["Champion Hunt: the champions are out: %s."] = "Champion Hunt: os campeões saíram: %s.",
		["Ember Rush: %d treasure goblins pour into %s!"] = "Ember Rush: %d treasure goblins invadem %s!",
		["Knocked out by %s: no loss in the free-for-all. You are safe for a few seconds."] =
			"Nocauteado por %s: sem perda no Arena Free-for-all. Você está protegido por alguns segundos.",
		["Mini-event: no reward, you were idle for most of it."] = "Mini-evento: sem recompensa, você ficou parado quase o tempo todo.",
		["Mini-event: you already had %d rewards today."] = "Mini-evento: você já recebeu %d recompensas hoje.",
		["Mini-event: this reward was already given."] = "Mini-evento: esta recompensa já foi entregue.",
		["No mini-event is open right now."] = "Nenhum mini-evento está aberto agora.",
		["The %s is over."] = "%s acabou.",
		["The %s is over. Top: %s. Players rewarded: %d."] = "%s acabou. Melhores: %s. Jogadores recompensados: %d.",
		["The %s is skipped: %s is running. The next one comes as planned."] =
			"%s foi pulado: %s está em andamento. O próximo vem como planejado.",
		["The %s was stopped."] = "%s foi interrompido.",
		["The Profession Surge needs no joining: every gather counts."] = "O Profession Surge não precisa de inscrição: toda coleta conta.",
		["The mini-events are the players': the testers stay out of them."] = "Os mini-eventos são dos jogadores: os testers ficam de fora.",
		["You joined the %s. Act at least every %d seconds to keep counting."] =
			"Você entrou em %s. Aja pelo menos a cada %d segundos para continuar contando.",
		["You knocked out %s (+1 kill)."] = "Você nocauteou %s (+1 abate).",
		["You need level %d for this mini-event."] = "Você precisa do nível %d para este mini-evento.",
		["a mini-event is already running"] = "um mini-evento já está em andamento",
		["the world boss"] = "o chefe de mundo",
		["Mini-events"] = "Mini-eventos",
		-- the arena games (O1349, miniarena.lua, data/npc/Soot Rat.xml)
		["Soot Swarm"] = "Soot Swarm",
		["Safe Ground"] = "Safe Ground",
		["Fire Rain"] = "Fire Rain",
		["Press Join for the arena: soot rats hunt you, more of them every round. One touch and you are out. Level and gear do not matter."] =
			"Aperte Entrar para ir à arena: ratos de fuligem caçam você, mais a cada rodada. Um toque e você está fora. Nível e equipamento não importam.",
		["Press Join for the arena: stand on a green tile before the time ends. Fewer tiles every round. Level and gear do not matter."] =
			"Aperte Entrar para ir à arena: esteja num piso verde antes de o tempo acabar. Menos pisos a cada rodada. Nível e equipamento não importam.",
		["Press Join for the arena: leave the red tiles before they burn. More fire every round, and one hit is out. Level and gear do not matter."] =
			"Aperte Entrar para ir à arena: saia dos pisos vermelhos antes que queimem. Mais fogo a cada rodada, e um acerto tira você. Nível e equipamento não importam.",
		["%s in %d minute%s! %s Wait in a protection zone: the door is open for one minute."] =
			"%s em %d minuto%s! %s Espere numa zona de proteção: a porta fica aberta por um minuto.",
		["You joined the %s. It starts when the time is up. Logging out takes you back."] =
			"Você entrou em %s. Começa quando o tempo acabar. Sair do jogo leva você de volta.",
		["This mini-event has started: its arena is closed."] = "Este mini-evento já começou: a arena está fechada.",
		["The arena of this mini-event is full."] = "A arena deste mini-evento está cheia.",
		["You cannot join while another character from your connection is online."] =
			"Você não pode entrar enquanto outro personagem da sua conexão estiver online.",
		["Leave the place you are in first, then join."] = "Saia primeiro do lugar em que você está e depois entre.",
		["You can only join from a protection zone, out of combat."] = "Você só pode entrar a partir de uma zona de proteção, fora de combate.",
		["The arena cannot open right now."] = "A arena não pode abrir agora.",
		["You are out. Rounds survived: %d. The rewards come when the event ends."] =
			"Você está fora. Rodadas vencidas: %d. As recompensas chegam no fim do evento.",
		["You are the last one standing!"] = "Você é o último de pé!",
		["No spells in this mini-event."] = "Sem magias neste mini-evento.",
		["Round %d."] = "Rodada %d.",
		["a mini-event"] = "um mini-evento",
		["Squeak! This is a {game}, |PLAYERNAME|. Run!"] = "Squick! Isto é um {jogo}, |PLAYERNAME|. Corra!",
		["One touch and you are out. Squeak!"] = "Um toque e você está fora. Squick!",
		["its arena cannot open (see the server console)"] = "a arena não pode abrir (veja o console do servidor)",
		["Squeak!"] = "Squick!",
		-- Recipe Cube, essences and socket runes (O870, craftcube_core.lua, craftcube.lua, chaos_gems.lua)
		["Unique items cannot be changed by essences."] = "Itens únicos não podem ser mudados por essências.",
		["Put a single item in the cube."] = "Coloque um único item no cubo.",
		["This item is ruined: nothing can change it any more."] = "Este item está arruinado: nada pode mudá-lo mais.",
		["This item is corrupted: nothing can change it any more."] = "Este item está corrompido: nada pode mudá-lo mais.",
		["Bound modifiers stop this: use an Orb of Erasure first."] = "Modificadores presos impedem isto: use antes uma Orb of Erasure.",
		["This item has a higher rarity than the essence gives."] = "Este item tem raridade maior do que a essência dá.",
		["This essence has no modifier for this kind of item."] = "Esta essência não tem modificador para este tipo de item.",
		["That is not an essence."] = "Isso não é uma essência.",
		["These items fit no recipe."] = "Estes itens não servem para nenhuma receita.",
		["Unknown recipe."] = "Receita desconhecida.",
		["This recipe needs three items."] = "Esta receita precisa de três itens.",
		["The best essences do not combine."] = "As melhores essências não se combinam.",
		["This recipe takes three Rare items of one kind."] = "Esta receita leva três itens Raros do mesmo tipo.",
		["The three items must be of the same kind."] = "Os três itens precisam ser do mesmo tipo.",
		["Choose an element first."] = "Escolha um elemento primeiro.",
		["This recipe takes three copies of the same unique."] = "Esta receita leva três cópias do mesmo único.",
		["This unique has its sockets already."] = "Este único já tem seus encaixes.",
		["Pack items are not in the game yet."] = "Os itens de pacote ainda não estão no jogo.",
		["This recipe takes three pack items of one kind and one loot tier."] =
			"Esta receita leva três itens de pacote do mesmo tipo e da mesma faixa de loot.",
		["Boss pieces do not combine further."] = "Peças de chefe não se combinam mais.",
		["There is no piece of the next tier for these items."] = "Não há peça da próxima faixa para estes itens.",
		["This recipe takes three pieces of one pack set."] = "Esta receita leva três peças do mesmo conjunto de pacote.",
		["A locked item cannot go into the cube."] = "Um item travado não pode ir para o cubo.",
		["Take the gems and runes out of the items the cube uses up first."] =
			"Tire primeiro as gemas e runas dos itens que o cubo vai consumir.",
		["This item cannot be changed."] = "Este item não pode ser mudado.",
		["%s is now %s with %s: %s."] = "%s agora é %s com %s: %s.",
		["%s now has %d sockets."] = "%s agora tem %d encaixes.",
		["Three essences became a %s."] = "Três essências viraram uma %s.",
		["The cube made %s."] = "O cubo fez %s.",
		["a set piece"] = "uma peça de conjunto",
		["The cube asks %d gold for this recipe."] = "O cubo pede %d de ouro por esta receita.",
		["The Recipe Cube opens at level %d."] = "O Recipe Cube abre no nível %d.",
		-- the result line of an imbue or element recipe, piece by piece (ChaosCraftCube.resultText): the parts around the
		-- modifier lines and every modifier line an essence or a recipe can roll whose key had no entry yet (the rest
		-- are above with the item mods; i18n_test.lua holds the whole list, ChaosCraftCube.modLineKeys)
		["%s (T%d)"] = "%s (T%d)",
		["%s (T%d, bound)"] = "%s (T%d, vinculado)",
		["Magic"] = "Mágico",
		["Rare"] = "Raro",
		["Critical Strike Chance +%d%%"] = "Chance de acerto crítico +%d%%",
		["Critical Strike Damage +%d%%"] = "Dano de acerto crítico +%d%%",
		["Life Leech +%.1f%%"] = "Roubo de vida +%.1f%%",
		["Life Leech with Weapon +%.1f%%"] = "Roubo de vida com arma +%.1f%%",
		["Mana Leech +%.1f%%"] = "Roubo de mana +%.1f%%",
		["Mana Leech with Weapon +%.1f%%"] = "Roubo de mana com arma +%.1f%%",
		["Maximum Life +%d"] = "Vida máxima +%d",
		["Maximum Mana +%d"] = "Mana máxima +%d",
		["Mana Regeneration +%d%%"] = "Regeneração de mana +%d%%",
		["Strength +%d"] = "Força +%d",
		["Dexterity +%d"] = "Destreza +%d",
		["Intelligence +%d"] = "Inteligência +%d",
		["Spell Damage +%d%%"] = "Dano de magia +%d%%",
		["Weapon Damage +%d%%"] = "Dano de arma +%d%%",
		["Arc Lightning: %d%% chance on hit to arc to 3 monsters nearby"] =
			"Arc Lightning: %d%% de chance ao acertar de saltar para 3 monstros próximos",
		["Bloodrush: each kill adds %d%% damage (5 stacks, 6 s)"] =
			"Bloodrush: cada morte soma %d%% de dano (5 acúmulos, 6 s)",
		["Crimson Burst: %d%% chance on hit to heal 4%% of your health"] =
			"Crimson Burst: %d%% de chance ao acertar de curar 4%% da sua vida",
		["Last Breath: a lethal hit leaves you at %d%% health (once per 5 minutes)"] =
			"Last Breath: um golpe letal deixa você com %d%% de vida (uma vez a cada 5 minutos)",
		["Hunter's Rush: %d%% chance on kill for haste (4 s)"] =
			"Hunter's Rush: %d%% de chance ao matar de ganhar pressa (4 s)",
		["Smoldering Aura: while you fight, monsters within 2 sqm take %d fire damage per second"] =
			"Smoldering Aura: enquanto você luta, monstros a até 2 sqm sofrem %d de dano de fogo por segundo",
		["Socket runes do not combine: each keeps its one effect."] = "Runas de encaixe não se combinam: cada uma mantém seu único efeito.",
		-- Self-Found race (O876, ssf_race_config.lua texts)
		["Self-Found race"] = "Corrida Self-Found",
		["Race Self-Found? You find everything yourself: no trade, no market, no bazaar, no gold transfer, no mail. Party only with other racers, and you loot only your own kills. Your levels go on the Self-Found race board. The choice is final."] =
			"Correr Self-Found? Você encontra tudo sozinho: sem troca, sem mercado, sem bazar, sem transferência de ouro, sem correio. " ..
			"Grupo só com outros corredores, e você só pega o loot das suas próprias mortes. Seus níveis vão para o quadro da corrida Self-Found. " ..
			"A escolha é definitiva.",
		["Race"] = "Correr",
		["No"] = "Não",
		["You race Self-Found now. Good luck."] = "Agora você corre Self-Found. Boa sorte.",
		["You play the standard game."] = "Você joga o modo padrão.",
		["You left the Self-Found race. You play the standard game now, for good."] =
			"Você saiu da corrida Self-Found. Agora joga o modo padrão, para sempre.",
		["You race Self-Found. Best level %d."] = "Você corre Self-Found. Melhor nível %d.",
		["Self-Found Race"] = "Corrida Self-Found",
		["Highest level reached this week by a Self-Found racer."] = "Maior nível alcançado nesta semana por um corredor Self-Found.",
		["Self-Found Racer"] = "Corredor Self-Found",
		-- Cinders Anniversary (O925: aniversario.lua, aniversario_config.lua messages and calendar, Celebrant Ilwen)
		["Cinders Anniversary"] = "Aniversário de Cinders",
		["A week of experience +25%, loot +15%, a daily gift at the Celebrant and the anniversary boss."] =
			"Uma semana de experiência +25%, loot +15%, um presente por dia com a Celebrante e o chefe de aniversário.",
		["Cinders turns %d! The Anniversary week has begun: +25%% experience, +15%% loot and a daily gift at the Celebrant beside Cinderhold's temple."] =
			"Cinders faz %d anos! A semana de Aniversário começou: +25%% de experiência, +15%% de loot e um presente por dia com a Celebrante ao lado do templo de Cinderhold.",
		["The Cinders Anniversary is over. Thank you for another year!"] = "O Aniversário de Cinders acabou. Obrigado por mais um ano!",
		["The Cinders Anniversary is not open now."] = "O Aniversário de Cinders não está aberto agora.",
		["The Cinders Anniversary is the players' event: the testers stay out of it."] =
			"O Aniversário de Cinders é o evento dos jogadores: os testadores ficam de fora.",
		["Talk to the Celebrant beside Cinderhold's temple."] = "Fale com a Celebrante ao lado do templo de Cinderhold.",
		["Your anniversary gift: %d candle tokens."] = "Seu presente de aniversário: %d fichas de vela.",
		["The anniversary day gift: %d candle tokens!"] = "O presente do dia do aniversário: %d fichas de vela!",
		["You need %d candle tokens; you hold %d."] = "Você precisa de %d fichas de vela; você tem %d.",
		["There is no candle to buy this year."] = "Não há vela para comprar neste ano.",
		["You trade %d candle tokens for %s."] = "Você troca %d fichas de vela por %s.",
		["The anniversary is over: your %d candle tokens became %d gold in the bank."] =
			"O aniversário acabou: suas %d fichas de vela viraram %d de ouro no banco.",
		["The anniversary boss comes in %d minutes!"] = "O chefe de aniversário chega em %d minutos!",
		["The anniversary boss is here: stronger than ever, and richer."] = "O chefe de aniversário chegou: mais forte do que nunca, e mais rico.",
		["Anniversary boss: %d candle tokens."] = "Chefe de aniversário: %d fichas de vela.",
		["You earned the title %s for %d days."] = "Você ganhou o título %s por %d dias.",
		["The Cinders Anniversary runs: experience +25%, loot +15%. The Celebrant waits beside Cinderhold's temple."] =
			"O Aniversário de Cinders está rolando: experiência +25%, loot +15%. A Celebrante espera ao lado do templo de Cinderhold.",
		["Anniversary Slayer"] = "Matador do Aniversário",
		["Happy anniversary, |PLAYERNAME|! Ask for your {gift} or the {candles}."] =
			"Feliz aniversário, |PLAYERNAME|! Peça o seu {presente} ou as {velas}.",
		["Keep a candle lit for Cinders, |PLAYERNAME|."] = "Mantenha uma vela acesa por Cinders, |PLAYERNAME|.",
		["The candles burn on."] = "As velas seguem acesas.",
		["Here, see what the candles hold for you today."] = "Veja o que as velas guardam para você hoje.",
		["1st Year Candle"] = "Vela do 1º Ano",
		["2nd Year Candle"] = "Vela do 2º Ano",
		["3rd Year Candle"] = "Vela do 3º Ano",
		["4th Year Candle"] = "Vela do 4º Ano",
		["5th Year Candle"] = "Vela do 5º Ano",
		-- Ember Atlas (O871 phase 3: emberatlas.lua)
		["The Ember Atlas opens at level %d."] = "O Atlas das Brasas abre no nível %d.",
		["Not enough atlas points: complete new sites to earn more."] =
			"Pontos de atlas insuficientes: conclua sítios novos para ganhar mais.",
		["Node refunded."] = "Nó devolvido.",
		["Every node refunded."] = "Todos os nós devolvidos.",
		-- campaign gates, copies and waypoints (O965: campaign.lua, campaign_config.lua)
		["The way is sealed: defeat %s to open it."] = "A passagem está selada: derrote %s para abri-la.",
		["Chapter %d: %s. %s"] = "Capítulo %d: %s. %s",
		["Quest: speak with %s in %s (say \"quest\")."] = "Quest: fale com %s em %s (diga \"quest\").",
		["Quest: slay monsters in %s (%d of %d)."] = "Quest: derrote monstros em %s (%d de %d).",
		["Quest: reach %s."] = "Quest: chegue a %s.",
		["Quest: defeat %s."] = "Quest: derrote %s.",
		["Stairs to %s"] = "Escada para %s",
		["%s: recommended level %d to %d"] = "%s: nível recomendado %d a %d",
		["%s is defeated. Finish the act's quest to open the way."] = "%s foi derrotado. Termine a quest do ato para abrir o caminho.",
		-- O1038: the level hold, the act rewards, the tracker and Warden Ysolde's campaign lines (campaign_config.lua)
		["Quest: reach level %d before %s. Hunt in %s meanwhile."] = "Quest: chegue ao nível %d antes de %s. Enquanto isso, cace em %s.",
		["Quest: reach level %d before %s."] = "Quest: chegue ao nível %d antes de %s.",
		["Act reward: %s gold to your bank."] = "Recompensa do ato: %s de ouro no seu banco.",
		["Act reward: %d x %s."] = "Recompensa do ato: %d x %s.",
		["Campaign"] = "Campanha",
		["Brenmoor burns and the Oath needs hands. Clear the road and the well, and meet the Ember's first warden at the end of it."] =
			"Brenmoor arde e o Juramento precisa de mãos. Limpe a estrada e o poço, e enfrente o primeiro guardião da Brasa no fim deles.",
		["Varn's fields feed the Tithe Fortress. Thin their patrols, grow strong in the villages, then break the fortress gate."] =
			"Os campos de Varn alimentam a Fortaleza do Dízimo. Rareie as patrulhas, fique forte nas vilas e então quebre o portão da fortaleza.",
		["Ostenvale's dead do not rest. Walk its suburbs, go down into the Blackember catacombs and end what waits in the cathedral."] =
			"Os mortos de Ostenvale não descansam. Ande pelos subúrbios, desça às catacumbas da Brasa Negra e acabe com o que espera na catedral.",
		["The stair to the Firmament is broken, not closed. Climb it, keep to the gardens until you are ready, then find the servants' halls."] =
			"A escadaria do Firmamento está partida, não fechada. Suba, fique nos jardins até estar pronto e então encontre as casas dos servos.",
		["The Citadel's choir still sings for something that should not hear it. Silence the walls, then the hall of the choir."] =
			"O coro da Cidadela ainda canta para algo que não devia ouvir. Cale as muralhas e depois o salão do coro.",
		["The Wound opens on rivers of fire. Every step down is hotter than the last: go as deep as the furnaces and come back."] =
			"A Ferida se abre sobre rios de fogo. Cada passo para baixo é mais quente que o anterior: desça até as fornalhas e volte.",
		["The Lake of Fire, the inverted cathedral and the Faceless Throne. This is the last of the Oath. Go, and come back sworn."] =
			"O Lago de Fogo, a catedral invertida e o Trono sem Rosto. Este é o fim do Juramento. Vá, e volte jurado.",
		["You carried the Oath through every act. What waits beyond it is in your quest log: the Oath goes on past level 500."] =
			"Você levou o Juramento por todos os atos. O que vem depois está no seu registro de quests: o Juramento segue além do nível 500.",
		["The quest tracker on your screen shows this step. Turn on \"Quest guide\" in the options and a light leads you there."] =
			"O acompanhamento de quests na tela mostra este passo. Ligue \"Guia de quest\" nas opções e uma luz leva você até lá.",
		-- O1193: what Warden Ysolde says about the act quest: where, what, the pay
		["%s: go to %s (level %d to %d) and slay %d monsters there. You have %d."] = "%s: vá até %s (nível %d a %d) e derrote %d monstros lá. Você já tem %d.",
		["%s: go to %s (level %d to %d) and find its last room."] = "%s: vá até %s (nível %d a %d) e encontre a última sala.",
		["%s: defeat %s, the boss at the end of the act."] = "%s: derrote %s, o chefe do fim do ato.",
		["%s: reach level %d first. Hunt in %s."] = "%s: chegue primeiro ao nível %d. Cace em %s.",
		["%s: reach level %d first."] = "%s: chegue primeiro ao nível %d.",
		["When the act is done you win %s gold and %s."] = "Ao terminar o ato você ganha %s de ouro e %s.",
		["Hello, |PLAYERNAME|. "] = "Olá, |PLAYERNAME|. ",
		["Say {quest} for this again, {contracts} for paid hunts, {quartermaster} for the shop, or {lore} to hear who we are."] =
			"Diga {quest} para ouvir de novo, {contratos} para caçadas pagas, {loja} para a loja, ou {história} para saber quem somos.",
		["You move to instance %d of %s."] = "Você passa para a instância %d de %s.",
		["You are already in that instance."] = "Você já está nessa instância.",
		["That instance is full. Pick another."] = "Essa instância está cheia. Escolha outra.",
		["That instance has closed. Pick another."] = "Essa instância fechou. Escolha outra.",
		["Stand at a zone's entrance or a city waypoint to change instance."] = "Fique na entrada de uma zona ou num ponto de passagem da cidade para trocar de instância.",
		["Instance %d of %s opened."] = "A instância %d de %s abriu.",
		["Every copy of %s is full (%d players each). Try again in a moment."] =
			"Todas as cópias de %s estão cheias (%d jogadores cada). Tente de novo em instantes.",
		["You enter %s (copy %d of %d)."] = "Você entra em %s (cópia %d de %d).",
		["Waypoint unlocked: %s."] = "Ponto de passagem liberado: %s.",
		["%s is defeated: the next act is open to you."] = "%s foi derrotado: o próximo ato está aberto para você.",
		["You finished the campaign. Your other characters may start at any act from a city waypoint."] =
			"Você terminou a campanha. Seus outros personagens podem começar em qualquer ato pelo ponto de passagem de uma cidade.",
		["City"] = "Cidade",
		["You are back in %s."] = "Você voltou para %s.",
		["Stand on a city waypoint to travel."] = "Fique sobre o ponto de passagem de uma cidade para viajar.",
		["You cannot travel during a fight."] = "Você não pode viajar durante uma luta.",
		["That waypoint is not open to you."] = "Esse ponto de passagem não está aberto para você.",
		-- Monk line (O982): the buff bar texts of the new auras and buffs (new_spells_monk_config.lua buffDesc)
		["Your party within 4 tiles dodges 3 points more."] = "Seu grupo a até 4 sqm esquiva 3 pontos a mais.",
		["Attack speed +12%; every 4th hit gives a chi."] = "Velocidade de ataque +12%; a cada 4 golpes, um chi.",
		["Your party within 4 tiles has 2 points more critical chance."] =
			"Seu grupo a até 4 sqm tem 2 pontos a mais de chance crítica.",
		["Every finisher gives a chi back."] = "Cada finalizador devolve um chi.",
		["Every 2 seconds your party within 4 tiles heals 1% max health."] =
			"A cada 2 segundos, seu grupo a até 4 sqm cura 1% (vida máxima).",
		["You take 15% less damage."] = "Você recebe 15% menos dano.",
		-- PvP by choice (O986, pvp_optin_config.lua messages)
		["PvP is open for every player from level %d."] = "O PvP está aberto para todos os jogadores a partir do nível %d.",
		["Your PvP is already on."] = "Seu PvP já está ligado.",
		["Your PvP is already off."] = "Seu PvP já está desligado.",
		["Your PvP turns on in %d seconds. A fight cancels it."] = "Seu PvP liga em %d segundos. Uma luta cancela.",
		["Your PvP turns off in %d seconds. A fight cancels it."] = "Seu PvP desliga em %d segundos. Uma luta cancela.",
		["PvP opens at level %d."] = "O PvP abre no nível %d.",
		["You cannot change your PvP during a fight."] = "Você não pode mudar seu PvP durante uma luta.",
		["You cannot turn PvP off while you carry a PvP skull."] = "Você não pode desligar o PvP enquanto tiver uma caveira de PvP.",
		["Wait %d seconds before you change your PvP again."] = "Espere %d segundos antes de mudar seu PvP de novo.",
		["Your PvP is ON: players with PvP on can attack you, and you them."] =
			"Seu PvP está LIGADO: jogadores com PvP ligado podem te atacar, e você a eles.",
		["Your PvP is OFF: no player can attack you outside the PvP places."] =
			"Seu PvP está DESLIGADO: nenhum jogador pode te atacar fora dos lugares de PvP.",
		["The PvP change was cancelled by a fight."] = "A mudança de PvP foi cancelada por uma luta.",
		["The PvP change was cancelled."] = "A mudança de PvP foi cancelada.",
		["Your PvP is on. The PvP button turns it off."] = "Seu PvP está ligado. O botão PvP o desliga.",
		["Your PvP is off. The PvP button turns it on."] = "Seu PvP está desligado. O botão PvP o liga.",
		["Your PvP is off. Turn it on with the PvP button to attack players."] =
			"Seu PvP está desligado. Ligue-o no botão PvP para atacar jogadores.",
		["That player has PvP off."] = "Esse jogador está com o PvP desligado.",
		-- O1037: live texts that had no pt-BR (spell_ranks.lua, bounty.lua)
		["%s reached rank %d."] = "%s chegou ao rank %d.",
		[" No reward (multi-client)."] = " Sem recompensa (multicliente).",
		["%s (%s gold)"] = "%s (%s de ouro)",
		["Not while you are in a fight."] = "Não enquanto você está em luta.",
		-- O1147: mechanisms of a sent map (map_mechs_config.lua)
		["Something moved not far away."] = "Algo se moveu não muito longe.",
		["The mechanism gives. Something still holds the way."] = "O mecanismo cede. Algo ainda prende a passagem.",
		["The mechanism slips back. The order was wrong."] = "O mecanismo volta. A ordem estava errada.",
		["The way is open already."] = "A passagem já está aberta.",
		["It is locked."] = "Está trancada.",
		["It is locked. You need %dx %s."] = "Está trancada. Você precisa de %dx %s.",
		["It is locked. What opens it is hidden in this place."] = "Está trancada. O que a abre está escondido neste lugar.",
		["It is locked. It opens at level %d."] = "Está trancada. Ela abre no nível %d.",
		["You used %dx %s."] = "Você usou %dx %s.",
		["Something stands behind the door."] = "Há algo atrás da porta.",
		["The chest opens at level %d."] = "O baú abre no nível %d.",
		["You found: %s."] = "Você encontrou: %s.",
		["%d gold"] = "%d de ouro",
		["What did not fit is in your inbox."] = "O que não coube está na sua caixa de entrada.",
		["You stepped on a trap."] = "Você pisou em uma armadilha.",
		["It is an ambush."] = "É uma emboscada.",
		["You cannot do that during a fight."] = "Você não pode fazer isso durante uma luta.",
		-- O1173, O1174: mechanisms on the way to a dungeon's boss (dungeon_mechs_config.lua)
		["red"] = "vermelha",
		["yellow"] = "amarela",
		["green"] = "verde",
		["Pull the levers in the right order"] = "Puxe as alavancas na ordem certa",
		["The vault answers to one order only: %s."] = "O cofre só responde a uma ordem: %s.",
		["Break the bone seals"] = "Quebre os selos de osso",
		["Three bone seals keep the crypt shut. Stand by each one until it breaks."] = "Três selos de osso mantêm a cripta fechada. Fique perto de cada um até ele quebrar.",
		["Shut the furnace valves"] = "Feche as válvulas da fornalha",
		["The floor burns where the furnace breathes. Shut the three valves."] = "O chão queima onde a fornalha respira. Feche as três válvulas.",
		["Take the halves of the key"] = "Pegue as metades da chave",
		["Two Keybearers carry the halves of the sanctum key. Find them."] = "Dois Keybearers (Portadores da Chave) levam as metades da chave do santuário. Encontre-os.",
		["Break the altars that feed the wyrm"] = "Quebre os altares que alimentam a Serpe Acorrentada",
		["Three altars feed the chained wyrm. Each one you break takes a tenth of its life."] = "Três altares alimentam a Serpe Acorrentada. Cada um que você quebra tira um décimo da vida dela.",
		["Wrong lever. The order is %s."] = "Alavanca errada. A ordem é %s.",
		["The %s lever is in place. %d of %d."] = "A alavanca %s está no lugar. %d de %d.",
		["The brazier burns. %d of %d."] = "O braseiro está aceso. %d de %d.",
		["A seal breaks. %d of %d."] = "Um selo se quebra. %d de %d.",
		["The fire dies here. %d of %d."] = "O fogo se apaga aqui. %d de %d.",
		["A piece of the key is yours. %d of %d."] = "Uma parte da chave é sua. %d de %d.",
		["A totem falls. %d of %d."] = "Um totem cai. %d de %d.",
		["The altar breaks. The boss loses %d%% of its life."] = "O altar se quebra. O chefe perde %d%% da vida.",
		["Something guards the altar. Kill it, then break the altar."] = "Algo guarda o altar. Mate a guarda e depois quebre o altar.",
		["The boss is already awake. The altar is cold."] = "O chefe já acordou. O altar está frio.",
		["You carry the flame. It lasts %d seconds."] = "Você carrega a chama. Ela dura %d segundos.",
		["The flame went out. Take it again at its source."] = "A chama se apagou. Pegue outra na fonte.",
		["Bring the flame here."] = "Traga a chama até aqui.",
		["The hearth burns. %d of %d."] = "A lareira está acesa. %d de %d.",
		["What held the gate is broken."] = "O que prendia o portão se quebrou.",
		["Mechanism complete. The gate opens when %d%% of the monsters are dead."] = "Mecanismo concluído. O portão abre quando %d%% dos monstros morrerem.",
		["Enough of them are dead, but the gate still holds: %s."] = "Já morreram inimigos o bastante, mas o portão ainda resiste: %s.",
		["The gate gives way by itself."] = "O portão cede sozinho.",
		["Light the cold braziers"] = "Acenda os braseiros frios",
		["The cellar wakes in the dark. Use the three braziers to light them. Each one calls enemies."] = "O porão acorda no escuro. Use os três braseiros para acendê-los. Cada um atrai inimigos.",
		["Answer the song of the skulls"] = "Responda ao canto das caveiras",
		["Four skulls in one room sing a short tune. Listen, then use them in the same order. Three tunes, each one longer."] = "Quatro caveiras numa sala cantam uma melodia curta. Escute e depois use as caveiras na mesma ordem. São três melodias, cada uma mais longa.",
		["The skulls accept the tune. %d of %d."] = "As caveiras aceitam a melodia. %d de %d.",
		["Wrong skull. Listen to the tune again."] = "Caveira errada. Escute a melodia de novo.",
		["Break the nests before they close"] = "Quebre os ninhos antes que se fechem",
		["Three nests feed the brood. Break all of them within 90 seconds, or they close again."] = "Três ninhos alimentam a ninhada. Quebre todos em 90 segundos, ou eles se fecham de novo.",
		["A nest breaks. %d of %d."] = "Um ninho se quebra. %d de %d.",
		["The nests close again in %d seconds."] = "Os ninhos se fecham de novo em %d segundos.",
		["The nests closed again. %d of %d."] = "Os ninhos se fecharam de novo. %d de %d.",
		["Fill the blood basins"] = "Encha as bacias de sangue",
		["Three basins drink whatever dies beside them. Fight next to each one. Use a basin to call guests to it."] = "Três bacias bebem o que morre perto delas. Lute ao lado de cada uma. Use uma bacia para chamar convidados até ela.",
		["The basin is full and burns. %d of %d."] = "A bacia está cheia e arde. %d de %d.",
		["The basin wants %d more deaths beside it."] = "A bacia ainda quer %d mortes ao lado dela.",
		["Break the plague totems"] = "Quebre os totens da praga",
		["Three totems heal whatever stands near them. Break them."] = "Três totens curam quem está perto deles. Quebre-os.",
		["Carry the flame to the frozen hearths"] = "Leve a chama às lareiras congeladas",
		["One flame still burns here. Carry it to the three frozen hearths before it goes out."] = "Uma chama ainda arde aqui. Leve-a às três lareiras congeladas antes que ela se apague.",
		-- the Slaughtering Grounds (slaughter.lua, O1177)
		["%s joins your locked loot."] = "%s entra no seu saque travado.",
		["Slaughtering Grounds, wave %d: %s gold in your bank and %d item(s)."] = "Campos do Massacre, onda %d: %s de ouro no seu banco e %d item(ns).",
		["You need level %d to enter the Slaughtering Grounds."] = "Você precisa do nível %d para entrar nos Campos do Massacre.",
		["The Slaughtering Grounds are closed."] = "Os Campos do Massacre estão fechados.",
		["Only the party leader can start the slaughter."] = "Só o líder do grupo pode começar o massacre.",
		["All slaughter arenas are busy. Try again in a moment."] = "Todas as arenas do massacre estão ocupadas. Tente de novo daqui a pouco.",
		["The arena is not ready. Tell a game master."] = "A arena não está pronta. Avise um game master.",
		["The gates open in %d seconds. The loot stays locked until you stop or fall: a fall keeps %d%% of it."] = "Os portões abrem em %d segundos. O saque fica travado até você parar ou cair: quem cai fica com %d%% dele.",
		["The leader of the run chooses the curse."] = "Quem escolhe a maldição é o líder da corrida.",
		["Wave %d cleared. Stop with all the loot, or go on under a curse."] = "Onda %d vencida. Pare com todo o saque ou continue com uma maldição.",
		["Wave %d: a boss walks in!"] = "Onda %d: um chefe entrou!",
		["Time is up: the wave was not cleared."] = "O tempo acabou: a onda não foi vencida.",
		["The grounds close for you: you keep all the loot."] = "O seu tempo nos campos acabou: você fica com todo o saque.",
		-- what a plain item is for (data/lib/chaos_item_uses.lua, O1242)
		["It grows with your level and magic level."] = "Aumenta com o seu nível e o seu nível mágico.",
		["Only some classes can use it."] = "Só algumas classes podem usar.",
		["Deals ice damage in a large area."] = "Causa dano de gelo em uma área grande.",
		["Deals fire damage in a large area."] = "Causa dano de fogo em uma área grande.",
		["Deals earth damage in a large area."] = "Causa dano de terra em uma área grande.",
		["Deals energy damage in a large area."] = "Causa dano de energia em uma área grande.",
		["Deals earth damage in a small area."] = "Causa dano de terra em uma área pequena.",
		["Deals physical damage in a small area."] = "Causa dano físico em uma área pequena.",
		["Deals fire damage to one target."] = "Causa dano de fogo em um alvo.",
		["Deals energy damage to one target."] = "Causa dano de energia em um alvo.",
		["Deals ice damage to one target."] = "Causa dano de gelo em um alvo.",
		["Deals earth damage to one target."] = "Causa dano de terra em um alvo.",
		["Deals death damage to one target."] = "Causa dano de morte em um alvo.",
		["Deals holy damage to one target."] = "Causa dano sagrado em um alvo.",
		["Leaves a field of energy on one square."] = "Deixa um campo de energia em um quadrado.",
		["Covers nine squares with fields of energy."] = "Cobre nove quadrados com campos de energia.",
		["Raises a line of energy fields."] = "Levanta uma linha de campos de energia.",
		["Leaves a field of fire on one square."] = "Deixa um campo de fogo em um quadrado.",
		["Covers nine squares with fields of fire."] = "Cobre nove quadrados com campos de fogo.",
		["Raises a line of fire fields."] = "Levanta uma linha de campos de fogo.",
		["Leaves a field of poison on one square."] = "Deixa um campo de veneno em um quadrado.",
		["Covers nine squares with fields of poison."] = "Cobre nove quadrados com campos de veneno.",
		["Raises a line of poison fields."] = "Levanta uma linha de campos de veneno.",
		["It hurts whoever steps on it."] = "Fere quem pisar nele.",
		["They hurt whoever steps on them."] = "Eles ferem quem pisar neles.",
		["Sets one target on fire: it burns over time."] = "Põe fogo em um alvo: ele queima aos poucos.",
		["Raises a magic wall on one square."] = "Levanta uma parede mágica em um quadrado.",
		["Nobody can pass until it fades."] = "Ninguém passa até ela sumir.",
		["Grows thick plants on one square."] = "Faz crescer plantas fechadas em um quadrado.",
		["Nobody can pass until they wither."] = "Ninguém passa até elas murcharem.",
		["Slows one target for a while."] = "Deixa um alvo lento por um tempo.",
		["Removes a magic field from the ground."] = "Remove um campo mágico do chão.",
		["Cures poison."] = "Cura o veneno.",
		["Heals you or another player and removes paralysis."] = "Cura você ou outro jogador e tira a paralisia.",
		["Heals you or another player for a large amount and removes paralysis."] = "Cura muita vida sua ou de outro jogador e tira a paralisia.",
		["Raises a corpse as a skeleton that fights for you."] = "Levanta um cadáver como um esqueleto que luta por você.",
		["Makes a monster fight on your side."] = "Faz um monstro lutar do seu lado.",
		["It costs mana."] = "Gasta mana.",
		["Makes you look like the item you use it on for a while."] = "Deixa você com a aparência do item em que usar, por um tempo.",
		["Destroys the loose items on a square next to you."] = "Destrói os itens soltos em um quadrado ao seu lado.",
		["A rune with no spell in it."] = "Uma runa sem magia.",
		["Crafting tables turn it into other runes."] = "As mesas de criação a transformam em outras runas.",
		["Restores a little health."] = "Recupera um pouco de vida.",
		["Restores health."] = "Recupera vida.",
		["Restores mana."] = "Recupera mana.",
		["Restores a large amount of health."] = "Recupera muita vida.",
		["Restores a large amount of mana."] = "Recupera muita mana.",
		["Restores a large amount of health and mana."] = "Recupera muita vida e muita mana.",
		["Food: you recover health and mana over time for %d seconds."] = "Comida: você recupera vida e mana aos poucos por %d segundos.",
		["Climbs out of a hole at a rope spot, and pulls up what lies in a hole below."] = "Sobe onde há um ponto de corda e puxa o que está em um buraco abaixo.",
		["Opens loose stone piles and holes in the ground."] = "Abre montes de pedra solta e buracos no chão.",
		["Breaks thin ground and opens the way down."] = "Quebra o chão fino e abre o caminho para baixo.",
		["Catches fish in the water."] = "Pesca na água.",
		["It needs worms."] = "Precisa de minhocas.",
		["Bait for the fishing rod."] = "Isca para a vara de pescar.",
		["Set it on the ground: it hurts whoever steps on it."] = "Arme no chão: fere quem pisar.",
		["Tells the time."] = "Mostra as horas.",
		["Turns fruit into juice."] = "Transforma frutas em suco.",
		["It needs an empty vial."] = "Precisa de um frasco vazio.",
		["Its time runs only while you wear it."] = "O tempo só passa enquanto você o usa.",
		["Makes you invisible while you wear it."] = "Deixa você invisível enquanto o usa.",
		["Raises your fist fighting while you wear it."] = "Aumenta sua luta com punhos enquanto você o usa.",
		["Damage takes your mana before your health while you wear it."] = "O dano gasta sua mana antes da vida enquanto você o usa.",
		["You recover health and mana faster while you wear it."] = "Você recupera vida e mana mais rápido enquanto o usa.",
		["You recover health and mana much faster while you wear it."] = "Você recupera vida e mana muito mais rápido enquanto o usa.",
		["You walk faster while you wear it."] = "Você anda mais rápido enquanto o usa.",
		["Raises your sword fighting while you wear it."] = "Aumenta sua luta com espada enquanto você o usa.",
		["Raises your axe fighting while you wear it."] = "Aumenta sua luta com machado enquanto você o usa.",
		["Raises your club fighting while you wear it."] = "Aumenta sua luta com clava enquanto você o usa.",
		["Drink does not make you drunk while you wear it."] = "A bebida não embriaga você enquanto o usa.",
		["If you die wearing it, your items stay with you and the amulet is used up."] = "Se você morrer com ele, seus itens ficam com você e o amuleto é gasto.",
		["It does not work with a red or black skull."] = "Não funciona com caveira vermelha ou preta.",
		["Gives light."] = "Dá luz.",
		["It burns down with time."] = "Gasta com o tempo.",
		["An instrument: use it to play a few notes."] = "Um instrumento: use para tocar algumas notas.",
		["Holds a liquid, such as water."] = "Guarda um líquido, como água.",
		["You can write on it."] = "Dá para escrever nele.",
		["Write the name and the town of the player on it, then your message, and put it in a mailbox."] = "Escreva o nome e a cidade do jogador, depois a mensagem, e ponha em uma caixa de correio.",
		["Write the name and the town of the player on it and put it in a parcel."] = "Escreva o nome e a cidade do jogador e ponha em um pacote.",
		["Put items and a label with a name and a town in it, then put it in a mailbox."] = "Ponha itens e uma etiqueta com nome e cidade, depois deixe em uma caixa de correio.",
		["Decoration for your house."] = "Decoração para a sua casa.",
		["Holds up to %d items."] = "Guarda até %d itens.",
	},
}
