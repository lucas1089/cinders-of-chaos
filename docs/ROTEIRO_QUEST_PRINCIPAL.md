# Roteiro da Quest Principal: O Juramento da Brasa

Gerado de `server/data/scripts/chaos/mainquest_config.lua` por `server/tools/gen_mainquest_script.lua`. Não edite aqui: o texto do jogo é o deste arquivo.
Trechos entre chaves, como {m1} ou {p1}, são preenchidos em tempo de execução com os números das configurações do servidor.

## Premissa

As Brasas levaram os Guardiões da Vigília Cinzenta um a um. Quem sai vivo do templo de Cinderhold é chamado de nascido das brasas, e a Guardiã Ysolde, no mercado da sala de teleportes, oferece a esses sobreviventes o Juramento: uma caminhada pelo reino, um voto de cada vez. A última página do Juramento é uma porta, e atrás dela espera Vael Ashmourn, o primeiro Guardião, que se recusou a jurar.

São 105 etapas em 7 capítulos, do nível 8 ao 500. Metade ou mais delas é caçar, coletar, explorar ou entregar.

Depois de Vael, o Capítulo 8 (Além do Juramento) tem 17 etapas do nível 501 ao 2000: cada uma aponta um sistema do fim de jogo que já existe (Infinity Tower, Greater Rift, mapas de waystone, Ember Descent, chefes de bolso, dificuldades de masmorra, magias com rank e Formas, fragmentos e chefes de pináculo), uma a cada 75 a 150 níveis. Termina com o epílogo.

## Itens de quest e grupo

Os itens das etapas de coleta são de verdade, não um contador. Cada um é um item do jogo (um stock item, como uma presa ou uma engrenagem) com nome, descrição e marca próprios, feito para o personagem que o recebeu. Ele cai no saco de saque do monstro morto quando o personagem é o dono do saque, senão vai direto para a mochila (e, com a mochila cheia, para a caixa de correio). Não pode ser vendido, jogado fora, colocado no mercado nem empilhado com uma cópia comum do mesmo item, e o item de outro personagem não conta. A etapa de coleta conta os itens que o personagem carrega. Quem perdeu algum é avisado pela Guardiã Ysolde na etapa de entrega, e o item volta a cair dos mesmos monstros (a regra da garantia ainda vale: depois de muitas mortes sem queda, a próxima derruba).

Quem estava no meio de uma etapa de coleta antes dessa mudança recebe, uma vez, os itens que o contador já tinha contado. Uma etapa de entrega aberta na regra antiga é aceita sem itens.

Uma morte conta para quem deu o golpe final, para quem causou mais dano e para os membros do grupo deles que estão no mesmo andar, a até 30 casas: quem causou dano conta sempre, quem não causou conta quando a experiência compartilhada do grupo está funcionando. Cada membro na etapa certa (nível da etapa atingido) conta a morte, ou rola a queda do item para si, e o item vai para quem rolou.

## Capítulo 1: Nascido das Brasas (níveis 8 a 14)

*Abertura:* As Brasas levaram os Guardiões um a um, e quem sai vivo do templo é chamado de nascido das brasas. A Guardiã Ysolde oferece o Juramento: uma caminhada pelo reino, um voto de cada vez.

### 1.1 Configure o seu Helper (nível 8)

- Objetivo: Configure o seu Helper
- Dica: Clique nesta etapa: o Helper abre. Clique em Auto setup. Ele coloca suas magias e poções nos atalhos e lança por você.
- Conclusão (Ysolde): Seu Helper está pronto. Ele luta ao seu lado. Agora vá conhecer quem guarda o Juramento.

### 1.2 Conheça a Guardiã Ysolde (nível 8)

- Objetivo: Fale com a Guardiã Ysolde e diga "juramento".
- Dica: Ysolde espera no mercado da sala de teleportes (marcada no mapa). Fale com ela e diga "juramento".
- Conclusão (Ysolde): Mais uma que o templo devolveu. Ótimo. O Juramento não é grande coisa, mas é o que nos resta. Comece.

### 1.3 Ande até o território dos Trolls (nível 8)

- Objetivo: Ande até o território dos Trolls (a marca está no mapa).
- Dica: Siga a marca no mapa até o território dos Trolls. O minimapa mostra o caminho.
- Conclusão (Ysolde): Você chegou inteiro. A maioria perde a trilha na primeira curva.

### 1.4 Mate 12 Trolls (nível 8)

- Objetivo: Mate 12 Trolls (monstros: Troll).
- Dica: Mire num Troll e ataque. Magias e golpes saem sozinhos com o Auto setup ligado.
- Conclusão (Ysolde): Doze a menos. Eles voltam, sempre voltam, mas hoje a trilha está mais segura.

### 1.5 Beba uma poção (nível 8)

- Objetivo: Beba uma poção
- Dica: Seus frascos Everfull nunca acabam. Use um com o atalho ou o clique direito quando a vida cair.
- Conclusão (Ysolde): Beber na hora certa vale mais que qualquer espada. Lembre disso.

### 1.6 Colete 6 Presas de Troll (nível 8)

- Objetivo: Colete 6 Presas de Troll (monstros: Troll). Item de quest: Presa de Troll, o stock item 8614 com nome, descrição e marca próprios. A Guardiã Ysolde recolhe os itens no passo seguinte.
- Dica: Trolls carregam presas que a Vigília paga bem. Elas só caem enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Presas inteiras. Leve-as à Ysolde.

### 1.7 Mostre as presas à Ysolde (nível 8)

- Objetivo: Leve os itens de quest à Guardiã Ysolde e diga "juramento": ela recolhe a quantia exata. Se faltar algum (perdido, ou o saco de saque sumiu antes de você pegar o item), ela avisa e eles caem de novo dos mesmos monstros enquanto a etapa estiver aberta.
- Dica: Volte à Guardiã Ysolde e diga "juramento" para entregar as presas.
- Conclusão (Ysolde): Servem. A Vigília paga o que deve: aqui está.

### 1.8 Derrote um monstro mágico (azul) (nível 8)

- Objetivo: Derrote um monstro mágico (azul)
- Dica: Nomes azuis são monstros mágicos, amarelos raros, laranja lendários. Quanto mais raro, melhor o saque.
- Conclusão (Ysolde): Azul ou dourado, todo mundo sangra do mesmo jeito. Mas o saque muda.

### 1.9 Equipe uma peça nova (nível 8)

- Objetivo: Equipe uma peça nova
- Dica: Equipe algo que não seja do kit inicial: monstros soltam, as lojas vendem. Economy > Item Finder mostra onde.
- Conclusão (Ysolde): Isso sim é uma armadura. O kit inicial era só para sair do templo.

### 1.10 Venda saque ao Comprador de Saque (nível 9)

- Objetivo: Venda saque ao Comprador de Saque
- Dica: Diga "trade" ao Comprador de Saque e venda o que não usa. O ouro vem para a sua bolsa.
- Conclusão (Ysolde): Ouro limpo. Não pergunte de onde vem o saque, ninguém pergunta.

### 1.11 Configure o Autoloot (nível 9)

- Objetivo: Configure o Autoloot
- Dica: Economy > Auto Loot: escolha os itens que você sempre quer. O Filtro de Saque cuida do resto.
- Conclusão (Ysolde): Mãos livres. Cadeira confortável para quem caça muito.

### 1.12 Mate 15 Minotauros (nível 10)

- Objetivo: Mate 15 Minotauros (monstros: Minotaur).
- Dica: A caçada de Minotauros é o próximo degrau. Observe a vida e beba a tempo.
- Conclusão (Ysolde): Minotauros não perdoam descuido. Você não descuidou.

### 1.13 Conclua um contrato do Bounty Board (nível 10)

- Objetivo: Conclua um contrato do Bounty Board
- Dica: Adventure > Bounty Board: aceite um contrato do seu nível, cumpra e receba o pagamento.
- Conclusão (Ysolde): Contrato cumprido. Nome limpo no quadro.

### 1.14 Pegue a Recompensa Diária e use o Market (nível 11)

- Objetivo: Pegue a Recompensa Diária e use o Market
- Dica: Adventure > Recompensa Diária uma vez por dia; Economy > Market: faça uma venda ou uma oferta de compra.
- Conclusão (Ysolde): Constância e comércio: duas coisas que mantêm um guardião vivo.

### 1.15 Gaste seu primeiro ponto passivo (nível 12)

- Objetivo: Gaste seu primeiro ponto passivo
- Dica: O nível 10 dá o primeiro ponto. Personagem > Árvore Passiva: escolha um nó perto do centro e clique em Aplicar Plano.
- Conclusão (Ysolde): Primeira raiz plantada. A árvore cresce com você.

### 1.16 Abra o slot de Badge (nível 13)

- Objetivo: Abra o slot de Badge
- Dica: Seu inventário tem um slot de Badge. Um badge dá um bônus enquanto você o usa, e só um por vez. Clique em Abrir para abrir o slot.
- Conclusão (Ysolde): Um brasão no peito. Escolha o que ele diz sobre você.

### 1.17 Abra o Passe da Temporada (nível 13)

- Objetivo: Abra o Passe da Temporada
- Dica: O passe paga desafios diários e semanais. As temporadas têm modos próprios (Hardcore, Self-Found).
- Conclusão (Ysolde): Capítulo fechado. O primeiro voto foi o mais fácil.

## Capítulo 2: O Juramento da Forja (níveis 15 a 29)

*Abertura:* O primeiro voto é o aço: equipamento, orbes, ouro em mãos seguras. Quem não mantém a lâmina afiada não mantém mais nada.

### 2.1 Salve um loadout e abra os Amuletos (nível 15)

- Objetivo: Salve um loadout e abra os Amuletos
- Dica: Loadouts guardam equipamento, árvore e runas; Amuletos dão bônus permanentes.
- Conclusão (Ysolde): Trocar de armadura sem pensar. Assim se vence com pressa.

### 2.2 Ande até a cripta dos Ghouls (nível 15)

- Objetivo: Ande até a cripta dos Ghouls (a marca está no mapa).
- Dica: A cripta fica a leste. Veja a marca no mapa.
- Conclusão (Ysolde): Ar de tumba. Respire pela boca, é mais fácil.

### 2.3 Mate 20 Ghouls (nível 15)

- Objetivo: Mate 20 Ghouls (monstros: Ghoul).
- Dica: Ghouls vêm em bando. Lute num canto para que poucos alcancem você de uma vez.
- Conclusão (Ysolde): A cripta ficou quieta. Por enquanto.

### 2.4 Colete 5 Cinzas de Túmulo (nível 15)

- Objetivo: Colete 5 Cinzas de Túmulo (monstros: Ghoul). Item de quest: Cinza de Túmulo, o stock item 5905 com nome, descrição e marca próprios. A Guardiã Ysolde recolhe os itens no passo seguinte.
- Dica: A Cinza de Túmulo cai dos Ghouls enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Cinza fresca de túmulo. É disso que o Juramento é feito.

### 2.5 Leve a Cinza de Túmulo à Ysolde (nível 15)

- Objetivo: Leve os itens de quest à Guardiã Ysolde e diga "juramento": ela recolhe a quantia exata. Se faltar algum (perdido, ou o saco de saque sumiu antes de você pegar o item), ela avisa e eles caem de novo dos mesmos monstros enquanto a etapa estiver aberta.
- Dica: Diga "juramento" à Guardiã Ysolde.
- Conclusão (Ysolde): Cinzas e juramentos: a Vigília nunca desperdiça nenhum dos dois.

### 2.6 Use o banco e o Supply Stash (nível 17)

- Objetivo: Use o banco e o Supply Stash
- Dica: Economy > Bank: deposite ouro. Tavish Coldhand cuida do seu Stash.
- Conclusão (Ysolde): Ouro guardado e suprimento à mão. Metade da guerra é logística.

### 2.7 Mate 25 Gárgulas (nível 20)

- Objetivo: Mate 25 Gárgulas (monstros: Gargoyle).
- Dica: Gárgulas batem forte mas param entre os golpes. Saia da frente e revide.
- Conclusão (Ysolde): Pedra também quebra. Anote isso.

### 2.8 Use um orbe na Crafting Bench (nível 20)

- Objetivo: Use um orbe na Crafting Bench
- Dica: A partir do nível 20, abra a Crafting Bench (Alt+C) e use um Orb of Awakening numa peça comum.
- Conclusão (Ysolde): A peça ganhou modificadores. Fazer é melhor que esperar cair.

### 2.9 Recicle uma peça e abra o Orb Exchange (nível 20)

- Objetivo: Recicle uma peça e abra o Orb Exchange
- Dica: Salvage transforma peças que sobram em fragmentos; o Orb Exchange troca os orbes que você não precisa.
- Conclusão (Ysolde): Nada se perde nas Brasas. Tudo se transforma.

### 2.10 Colete com uma profissão (nível 20)

- Objetivo: Colete com uma profissão
- Dica: As profissões abrem no nível 20. Pegue uma ferramenta com o Material Broker e colete um ponto.
- Conclusão (Ysolde): Calos nas mãos. Bom sinal.

### 2.11 Conclua uma tarefa do Bestiary (nível 20)

- Objetivo: Conclua uma tarefa do Bestiary
- Dica: Bestiary: tarefas de abate dão experiência extra e revelam o que cada monstro solta.
- Conclusão (Ysolde): Conhecer o inimigo é metade da vitória. A outra metade é matá-lo.

### 2.12 Colete 4 Corações de Pedra (nível 22)

- Objetivo: Colete 4 Corações de Pedra (monstros: Gargoyle). Item de quest: Coração de Pedra, o stock item 2178 com nome, descrição e marca próprios. A Vigília recolhe os itens quando a etapa termina.
- Dica: Gárgulas guardam um coração de pedra. Eles só caem enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Pesados. Ainda batem, dizem. Levo à Ysolde.

### 2.13 Conclua um capítulo da História de Cinderhold (nível 22)

- Objetivo: Conclua um capítulo da História de Cinderhold
- Dica: A Arquivista Maelis conta a história da cidade. Cada capítulo paga e revela um lugar.
- Conclusão (Ysolde): Maelis guarda o passado. A Vigília cuida do presente. Ambos precisam de você.

### 2.14 Abra Mascotes e o Spellbook (nível 25)

- Objetivo: Abra Mascotes e o Spellbook
- Dica: Mascotes ajudam na caçada e crescem com você. Personagem > Spellbook (Alt+S) lista suas magias novas.
- Conclusão (Ysolde): Um companheiro e uma magia nova. Os dois fazem diferença.

### 2.15 Mate 25 Gigantes de Gelo (nível 25)

- Objetivo: Mate 25 Gigantes de Gelo (monstros: Frost Giant).
- Dica: Os Gigantes de Gelo são lentos e duros. Continue se movendo e use suas melhores magias.
- Conclusão (Ysolde): Gelo quebrado, caminho livre.

### 2.16 Entenda a morte (nível 28)

- Objetivo: Entenda a morte
- Dica: Você nunca perde itens. Perda de experiência: {death_rule}. A primeira morte do dia custa metade.
- Conclusão (Ysolde): Morrer não é o fim, mas dói no bolso do nível. Evite.

## Capítulo 3: O Juramento dos Muitos (níveis 30 a 99)

*Abertura:* O segundo voto é a companhia. As Brasas ferem menos quando muitos ficam juntos: grupos, guildas, a arena, as facções e o mercado.

### 3.1 Cace em grupo (nível 30)

- Objetivo: Cace em grupo
- Dica: Convide alguém ou use o Party Finder (Hunt > Party Finder): o grupo divide experiência e saque.
- Conclusão (Ysolde): Um guardião sozinho é uma vela ao vento.

### 3.2 Lute numa invasão (nível 30)

- Objetivo: Lute numa invasão
- Dica: Eventos: invasões atacam as cidades. Defenda e ganhe a recompensa (menu Eventos).
- Conclusão (Ysolde): A cidade ainda está de pé por sua causa.

### 3.3 Abra o Transmog e visite seu Esconderijo (nível 30)

- Objetivo: Abra o Transmog e visite seu Esconderijo
- Dica: Transmog muda a aparência do equipamento sem mexer nos atributos. O Esconderijo é o seu lugar.
- Conclusão (Ysolde): Todo guardião precisa de um canto para chamar de seu.

### 3.4 Acenda a Faísca e alimente o Grande Braseiro (nível 33)

- Objetivo: Acenda a Faísca e alimente o Grande Braseiro
- Dica: O Ember Cache dá pontos pelo que você faz: 30 acendem a Faísca do dia. A comunidade enche o Braseiro junta.
- Conclusão (Ysolde): Uma faísca e uma brasa. Assim se acende um reino.

### 3.5 Ande até o acampamento dos Ogros (nível 35)

- Objetivo: Ande até o acampamento dos Ogros (a marca está no mapa).
- Dica: O acampamento dos Ogros fica a leste. Veja a marca no mapa.
- Conclusão (Ysolde): Cheiro forte, mas você chegou.

### 3.6 Mate 30 Ogre Brutes (nível 35)

- Objetivo: Mate 30 Ogre Brutes (monstros: Ogre Brute).
- Dica: Ogre Brutes avançam em linha. Desvie para o lado e acerte quando virarem.
- Conclusão (Ysolde): Trinta a menos. O acampamento vai sentir.

### 3.7 Colete 6 Retalhos de Estandarte (nível 35)

- Objetivo: Colete 6 Retalhos de Estandarte (monstros: Ogre Brute, Ogre Shaman). Item de quest: Retalho de Estandarte, o stock item 11330 com nome, descrição e marca próprios. A Guardiã Ysolde recolhe os itens no passo seguinte.
- Dica: Os Ogros rasgam retalhos de seus estandartes. Eles só caem enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Retalhos sujos de sangue. Servem de prova.

### 3.8 Leve os retalhos à Ysolde (nível 35)

- Objetivo: Leve os itens de quest à Guardiã Ysolde e diga "juramento": ela recolhe a quantia exata. Se faltar algum (perdido, ou o saco de saque sumiu antes de você pegar o item), ela avisa e eles caem de novo dos mesmos monstros enquanto a etapa estiver aberta.
- Dica: Diga "juramento" à Guardiã Ysolde.
- Conclusão (Ysolde): O acampamento nunca mais levanta estandarte. Bom trabalho.

### 3.9 Abra Conquistas e Mentores (nível 35)

- Objetivo: Abra Conquistas e Mentores
- Dica: Conquistas contam o que você faz e dão títulos. Mentores ajudam novatos: um dia você pode ser um.
- Conclusão (Ysolde): Registre o que fez. Os mortos não guardam livros.

### 3.10 Compre uma peça lacrada do Apostador (nível 40)

- Objetivo: Compre uma peça lacrada do Apostador
- Dica: O Apostador vende peças lacradas do seu nível. É aposta: ouro por uma chance.
- Conclusão (Ysolde): Sorte é um recurso, não um plano. Mas às vezes paga.

### 3.11 Ganhe reputação de facção (nível 40)

- Objetivo: Ganhe reputação de facção
- Dica: As facções abrem no nível 40. Entregue fichas ao NPC da facção: quatro facções, quatro NPCs.
- Conclusão (Ysolde): A Vigília agradece. As outras três também aceitam amigos.

### 3.12 Ande até o covil dos Dragões (nível 42)

- Objetivo: Ande até o covil dos Dragões (a marca está no mapa).
- Dica: O covil fica a nordeste. Dragões cospem fogo: guarde uma poção.
- Conclusão (Ysolde): Não se ouve nada. Isso é pior.

### 3.13 Mate 14 Dragões (nível 45)

- Objetivo: Mate 14 Dragões (monstros: Dragon).
- Dica: Dragões cospem fogo em cone. A marca no chão mostra onde: saia dela.
- Conclusão (Ysolde): Catorze dragões. Há bardos que morrem sem ver um.

### 3.14 Vença um duelo na Arena (nível 50)

- Objetivo: Vença um duelo na Arena
- Dica: Arena (nível 50): PvP justo, sem perda de itens. Adventure > Arena.
- Conclusão (Ysolde): Sangue de gente é diferente do de monstro. Agora você sabe.

### 3.15 Ganhe Conquest Tokens (nível 50)

- Objetivo: Ganhe Conquest Tokens
- Dica: Chefes e conclusões dão tokens. Iselde Varrow vende qualquer único que você já viu.
- Conclusão (Ysolde): Fichas valem mais que promessas.

### 3.16 Entre numa guilda e conheça seu Nemesis (nível 50)

- Objetivo: Entre numa guilda e conheça seu Nemesis
- Dica: Uma guilda dá chat, chefes de guilda e Guild Wars (nível 50). Quem mata você pode virar seu Nemesis.
- Conclusão (Ysolde): Aliados e inimigos: as duas coisas que ninguém dispensa.

### 3.17 Derrote 10 monstros raros (amarelos) (nível 55)

- Objetivo: Derrote 10 monstros raros (amarelos)
- Dica: Monstros raros soltam atributos melhores: cace onde aparecem.
- Conclusão (Ysolde): Raros caem como os demais. Só o saque é melhor.

### 3.18 Mate 25 Wyrms (nível 60)

- Objetivo: Mate 25 Wyrms (monstros: Wyrm).
- Dica: Wyrms engolem fragmentos de Brasa. O sopro é largo: fique pelas bordas.
- Conclusão (Ysolde): Vinte e cinco wyrms. A Vigília nem esperava tanto.

### 3.19 Colete 5 Brasas de Wyrm (nível 60)

- Objetivo: Colete 5 Brasas de Wyrm (monstros: Wyrm). Item de quest: Brasa de Wyrm, o stock item 5906 com nome, descrição e marca próprios. A Guardiã Ysolde recolhe os itens no passo seguinte.
- Dica: As Brasas de Wyrm só caem enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Ainda quentes. Mantenha longe das mãos.

### 3.20 Leve as Brasas à Ysolde (nível 60)

- Objetivo: Leve os itens de quest à Guardiã Ysolde e diga "juramento": ela recolhe a quantia exata. Se faltar algum (perdido, ou o saco de saque sumiu antes de você pegar o item), ela avisa e eles caem de novo dos mesmos monstros enquanto a etapa estiver aberta.
- Dica: Diga "juramento" à Guardiã Ysolde.
- Conclusão (Ysolde): Brasas devolvidas ao fogo. A conta está certa.

### 3.21 Use um Portal da Cidade (nível 60)

- Objetivo: Use um Portal da Cidade
- Dica: O Portal da Cidade abre um par de portais: de volta à cidade, de volta à caçada.
- Conclusão (Ysolde): Ir e voltar sem perder o ritmo. Aprendeu rápido.

### 3.22 Mate 20 Wyrmblood Warmasters (nível 70)

- Objetivo: Mate 20 Wyrmblood Warmasters (monstros: Wyrmblood Warmaster).
- Dica: Warmasters chamam aliados. Mate o conjurador primeiro quando puder.
- Conclusão (Ysolde): Mestres de guerra caídos. Os próximos vão pensar duas vezes.

## Capítulo 4: O Juramento da Ascensão (níveis 100 a 199)

*Abertura:* O terceiro voto é subir. No nível 100 o Oráculo oferece uma segunda forma, e os lugares profundos se abrem: fendas, torre, descida, masmorras.

### 4.1 Ascenda com o Oráculo Ascendente (nível 100)

- Objetivo: Ascenda com o Oráculo Ascendente
- Dica: No nível 100 você pode ascender: passe na prova do Oráculo e escolha sua nova classe.
- Conclusão (Ysolde): Uma forma nova. A Vigília não via isso há muito tempo.

### 4.2 Conclua uma Fenda (nível 100)

- Objetivo: Conclua uma Fenda
- Dica: Fendas (nível {rift_min}): vá em grupo de {rift_group} ou mais, ou sozinho a partir do nível {rift_solo}. Abra uma chave de fenda no Rift Atlas e derrote o guardião.
- Conclusão (Ysolde): Uma ferida do mundo, costurada.

### 4.3 Ganhe um ponto no Rift Atlas (nível 100)

- Objetivo: Ganhe um ponto no Rift Atlas
- Dica: O Atlas guarda seu progresso nas fendas e dá bônus.
- Conclusão (Ysolde): O Atlas lembra de tudo. Seja digno.

### 4.4 Suba a Infinity Tower (nível 100)

- Objetivo: Suba a Infinity Tower
- Dica: A Torre (nível 100): andares cada vez mais fortes, sozinho ou em grupo.
- Conclusão (Ysolde): Um andar. Há quem chame isso de começo.

### 4.5 Termine uma Ember Descent (nível 100)

- Objetivo: Termine uma Ember Descent
- Dica: A Descent desce sala por sala; cada profundidade paga mais.
- Conclusão (Ysolde): Você desceu e voltou. Não é pouca coisa.

### 4.6 Vença a Prova de Vocação (Normal) (nível 100)

- Objetivo: Vença a Prova de Vocação (Normal)
- Dica: O Keeper of Trials guarda nós especiais para a sua classe.
- Conclusão (Ysolde): Prova vencida. Os nós ficaram esperando por você.

### 4.7 Jogue uma partida de Battleground (nível 100)

- Objetivo: Jogue uma partida de Battleground
- Dica: O Battleground é PvP em times, com recompensa.
- Conclusão (Ysolde): Estandarte erguido, estandarte caído. Faz parte.

### 4.8 Mate 25 Choking Fears (nível 105)

- Objetivo: Mate 25 Choking Fears (monstros: Choking Fear).
- Dica: Choking Fears drenam mana e vida. Mantenha as poções prontas.
- Conclusão (Ysolde): O hino parou de sufocar. Por ora.

### 4.9 Colete 5 Fragmentos de Hino (nível 105)

- Objetivo: Colete 5 Fragmentos de Hino (monstros: Choking Fear). Item de quest: Fragmento de Hino, o stock item 10531 com nome, descrição e marca próprios. A Guardiã Ysolde recolhe os itens no passo seguinte.
- Dica: Os Fragmentos de Hino caem dos Choking Fears enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Letras de um canto antigo. Maelis vai querer ver.

### 4.10 Leve os Fragmentos à Ysolde (nível 105)

- Objetivo: Leve os itens de quest à Guardiã Ysolde e diga "juramento": ela recolhe a quantia exata. Se faltar algum (perdido, ou o saco de saque sumiu antes de você pegar o item), ela avisa e eles caem de novo dos mesmos monstros enquanto a etapa estiver aberta.
- Dica: Diga "juramento" à Guardiã Ysolde.
- Conclusão (Ysolde): Guardo comigo. Maelis recebe cópias.

### 4.11 Leia a Crônica Cinzenta (nível 105)

- Objetivo: Leia a Crônica Cinzenta
- Dica: A Crônica registra o que o reino faz agora.
- Conclusão (Ysolde): Leia sempre. Muita coisa muda entre uma caçada e outra.

### 4.12 Derrote um monstro lendário (laranja) (nível 110)

- Objetivo: Derrote um monstro lendário (laranja)
- Dica: Monstros lendários podem soltar itens únicos.
- Conclusão (Ysolde): Laranja. O saque de quem cai assim é outro.

### 4.13 Chegue a Confiável numa facção (nível 120)

- Objetivo: Chegue a Confiável numa facção
- Dica: Postos altos abrem o intendente da facção.
- Conclusão (Ysolde): Confiança se constrói devagar e se perde rápido.

### 4.14 Mate 30 Bone Warriors (nível 125)

- Objetivo: Mate 30 Bone Warriors (monstros: Bone Warrior).
- Dica: Bone Warriors atacam em duplas. Lute com as costas numa parede.
- Conclusão (Ysolde): Ossos no chão. Sem mais.

### 4.15 Faça uma atividade do Baú Semanal (nível 130)

- Objetivo: Faça uma atividade do Baú Semanal
- Dica: Quatro atividades por semana abrem o baú: masmorra, fenda, chefe, recompensa.
- Conclusão (Ysolde): O baú conta o que você fez. Faça mais.

### 4.16 Conclua uma Masmorra (nível 150)

- Objetivo: Conclua uma Masmorra
- Dica: Masmorras (nível 150): sozinho ou em grupo, com baú de chefe (Alt+J). Observe as marcas no chão.
- Conclusão (Ysolde): Masmorra limpa. A Vigília ainda precisa de você.

### 4.17 Enfrente um Chefe de Bolso (nível 150)

- Objetivo: Enfrente um Chefe de Bolso
- Dica: Chefes de Bolso são chefes mundiais numa cópia privada, com cargas diárias (Vessa Hollowmark).
- Conclusão (Ysolde): Um chefe de bolso. Treino para o de verdade.

### 4.18 Conheça o Cerco de Guilda e as Scorched Marches (nível 150)

- Objetivo: Conheça o Cerco de Guilda e as Scorched Marches
- Dica: Guildas disputam fortalezas (nível 100). As Marches são PvP com saque arriscado (nível 150): só entre se quiser.
- Conclusão (Ysolde): Saber onde não entrar também é saber.

### 4.19 Abra o Deck of Cards (nível 150)

- Objetivo: Abra o Deck of Cards
- Dica: As cartas caem das hunts a partir do nível 150. Herói > Build > Deck of Cards: toda carta que você pega vai para ele sozinha.
- Conclusão (Ysolde): Agora as cartas têm casa. Guarde bem cada uma.

### 4.20 Mate 30 Ironhorn Brutes (nível 155)

- Objetivo: Mate 30 Ironhorn Brutes (monstros: Ironhorn Brute).
- Dica: A forja Ironhorn é guardada por brutos que ignoram flechas. Use magias.
- Conclusão (Ysolde): A forja ficou desprotegida. Interessante.

### 4.21 Colete 6 Engrenagens Ironhorn (nível 155)

- Objetivo: Colete 6 Engrenagens Ironhorn (monstros: Ironhorn Brute, Ironhorn Alchemist). Item de quest: Engrenagem Ironhorn, o stock item 9690 com nome, descrição e marca próprios. A Guardiã Ysolde recolhe os itens no passo seguinte.
- Dica: As Engrenagens caem dos monstros Ironhorn enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Engrenagens de uma máquina que não devia existir.

### 4.22 Leve as Engrenagens à Ysolde (nível 155)

- Objetivo: Leve os itens de quest à Guardiã Ysolde e diga "juramento": ela recolhe a quantia exata. Se faltar algum (perdido, ou o saco de saque sumiu antes de você pegar o item), ela avisa e eles caem de novo dos mesmos monstros enquanto a etapa estiver aberta.
- Dica: Diga "juramento" à Guardiã Ysolde.
- Conclusão (Ysolde): Isso explica muita coisa. Obrigada.

## Capítulo 5: O Juramento das Profundezas (níveis 200 a 299)

*Abertura:* O quarto voto é resistir. No nível 250 as Brasas arrancam suas defesas: toda resistência cai. Ysolde não deixa você entrar nisso às cegas.

### 5.1 Use um teleporte de caça de Cinderhold (nível 200)

- Objetivo: Use um teleporte de caça de Cinderhold
- Dica: A sala de teleportes leva às caçadas de conteúdo.
- Conclusão (Ysolde): Atalhos para o perigo. Use com juízo.

### 5.2 Encontre um item único (nível 200)

- Objetivo: Encontre um item único
- Dica: Únicos caem de monstros lendários e chefes; nenhum NPC compra.
- Conclusão (Ysolde): Um único. Guarde. Vale mais do que parece.

### 5.3 Chegue ao andar 10 da Torre (nível 200)

- Objetivo: Chegue ao andar 10 da Torre
- Dica: Cada andar cura o chefe antes do próximo. Mantenha seus suprimentos.
- Conclusão (Ysolde): Dez andares. A Torre agora sabe seu nome.

### 5.4 Mate 30 Frost Hydras (nível 220)

- Objetivo: Mate 30 Frost Hydras (monstros: Frost Hydra).
- Dica: Frost Hydras congelam. A resistência a gelo importa aqui: veja o Character Info.
- Conclusão (Ysolde): Hidras de gelo. A água do degelo nunca foi tão limpa.

### 5.5 Conheça suas resistências (nível 225)

- Objetivo: Conheça suas resistências
- Dica: No nível {m1} toda resistência perde {p1} pontos (você é avisado a partir do {w1}). Abra Info & Services > Character Info: cada resistência mostra fontes, penalidade e resultado.
- Conclusão (Ysolde): Ninguém me avisou, na minha época. Eu avisei você.

### 5.6 Prepare: suba todas as resistências (nível 240)

- Objetivo: Suba as quatro resistências até a meta.
- Dica: Equipamento, gemas, amuletos e conjuntos contam por inteiro; a árvore passiva conta {share}% dos pontos, no máximo {tcap} por resistência. Chegue a {p1} em Fire, Cold, Lightning e Chaos.
- Conclusão (Ysolde): Quatro muros de pé. Agora a Brasa pode cobrar.

### 5.7 Segure a linha: nenhuma resistência negativa (nível 250)

- Objetivo: Mantenha as quatro resistências sem valor negativo.
- Dica: Você cruzou o nível {m1}. As quatro resistências precisam estar em {safe} ou mais depois da penalidade.
- Conclusão (Ysolde): A Brasa cobrou e você pagou. Assim se sobrevive.

### 5.8 Vença a Prova Cruel (nível 250)

- Objetivo: Vença a Prova Cruel
- Dica: A segunda prova abre outro par de nós.
- Conclusão (Ysolde): Cruel, dizem. Você respondeu à altura.

### 5.9 Mate 30 Archons (nível 260)

- Objetivo: Mate 30 Archons (monstros: Archon).
- Dica: Archons brilham e golpeiam com luz. Use sua resistência a Lightning.
- Conclusão (Ysolde): Luz apagada. Um alívio, para ser sincera.

### 5.10 Colete 5 Últimas Luzes (nível 260)

- Objetivo: Colete 5 Últimas Luzes (monstros: Archon). Item de quest: Última Luz, o stock item 12508 com nome, descrição e marca próprios. A Guardiã Ysolde recolhe os itens no passo seguinte.
- Dica: As Últimas Luzes caem dos Archons enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Luzes que não se apagam sozinhas. Cuidado ao carregar.

### 5.11 Leve as Últimas Luzes à Ysolde (nível 260)

- Objetivo: Leve os itens de quest à Guardiã Ysolde e diga "juramento": ela recolhe a quantia exata. Se faltar algum (perdido, ou o saco de saque sumiu antes de você pegar o item), ela avisa e eles caem de novo dos mesmos monstros enquanto a etapa estiver aberta.
- Dica: Diga "juramento" à Guardiã Ysolde.
- Conclusão (Ysolde): Elas vão iluminar o Braseiro por mais uma noite.

## Capítulo 6: O Juramento da Ruína (níveis 300 a 500)

*Abertura:* O quinto voto é ficar de pé onde outros caem: chefes mundiais, as três provas, a descida completa. No nível 500 o fogo cobra o dobro.

### 6.1 Enfrente um Chefe Mundial (nível 300)

- Objetivo: Enfrente um Chefe Mundial
- Dica: A cada 6 horas: o mapa mostra onde. Todo ajudante ganha saque.
- Conclusão (Ysolde): Um chefe do mundo, e você estava lá. Contarão disso.

### 6.2 Chegue a Honrado numa facção (nível 300)

- Objetivo: Chegue a Honrado numa facção
- Dica: Honrado abre equipamento fixo no intendente.
- Conclusão (Ysolde): Honra se ganha. Nunca se pede.

### 6.3 Mate 20 Slinkhides (nível 310)

- Objetivo: Mate 20 Slinkhides (monstros: Slinkhide).
- Dica: Slinkhides atacam do escuro. Mantenha as costas cobertas.
- Conclusão (Ysolde): Escuridão ficou mais limpa. Por enquanto.

### 6.4 Abra uma Fenda de nível 6 (nível 350)

- Objetivo: Abra uma Fenda de nível 6
- Dica: Fendas altas soltam saque lendário.
- Conclusão (Ysolde): Fenda alta, risco alto. Saque também.

### 6.5 Mate 20 Mould Phantoms (nível 365)

- Objetivo: Mate 20 Mould Phantoms (monstros: Mould Phantom).
- Dica: Mould Phantoms envenenam. Mantenha uma cura à mão.
- Conclusão (Ysolde): Mofo seco. O jardim agora é outro.

### 6.6 Colete 6 Esporos de Mofo (nível 365)

- Objetivo: Colete 6 Esporos de Mofo (monstros: Mould Phantom). Item de quest: Esporo de Mofo, o stock item 7251 com nome, descrição e marca próprios. A Guardiã Ysolde recolhe os itens no passo seguinte.
- Dica: Os Esporos caem dos Mould Phantoms enquanto esta etapa estiver aberta.
- Conclusão (Ysolde): Esporos fechados. Segure sem respirar.

### 6.7 Leve os Esporos à Ysolde (nível 365)

- Objetivo: Leve os itens de quest à Guardiã Ysolde e diga "juramento": ela recolhe a quantia exata. Se faltar algum (perdido, ou o saco de saque sumiu antes de você pegar o item), ela avisa e eles caem de novo dos mesmos monstros enquanto a etapa estiver aberta.
- Dica: Diga "juramento" à Guardiã Ysolde.
- Conclusão (Ysolde): Para a Maelis estudar. Ela adora essas coisas.

### 6.8 Vença a Prova Impiedosa (nível 400)

- Objetivo: Vença a Prova Impiedosa
- Dica: A terceira prova abre o último par de nós.
- Conclusão (Ysolde): Impiedosa, e você não pediu clemência.

### 6.9 Enxerte um modificador (nível 400)

- Objetivo: Enxerte um modificador
- Dica: Orbs of Grafting adicionam um modificador a uma peça.
- Conclusão (Ysolde): Uma peça sua, de verdade. Só sua.

### 6.10 Mate 20 Druid's Apparitions (nível 405)

- Objetivo: Mate 20 Druid's Apparitions (monstros: Druid's Apparition).
- Dica: Aparições piscam e golpeiam. Magias de área ajudam.
- Conclusão (Ysolde): Os druidas descansam, finalmente.

### 6.11 Complete a Ember Descent (nível 420)

- Objetivo: Complete a Ember Descent
- Dica: Leve a Descent até o fim.
- Conclusão (Ysolde): O fim da Descent. Poucos vêem.

### 6.12 Ande até a costa dos Pyrarchs (nível 440)

- Objetivo: Ande até a costa dos Pyrarchs (a marca está no mapa).
- Dica: Os Pyrarchs dominam a costa noroeste. Veja o mapa.
- Conclusão (Ysolde): Sal e cinza no ar. Respire fundo.

### 6.13 Mate 20 Brinebrute Pyrarchs (nível 450)

- Objetivo: Mate 20 Brinebrute Pyrarchs (monstros: Brinebrute Pyrarch).
- Dica: Pyrarchs queimam e afogam. As duas resistências importam agora.
- Conclusão (Ysolde): Vinte Pyrarchs. A maré virou.

### 6.14 Conheça suas resistências (segunda marca) (nível 475)

- Objetivo: Conheça suas resistências (segunda marca)
- Dica: No nível {m2} toda resistência perde {p2} pontos (você é avisado a partir do {w2}). A árvore conta {share}% dos pontos, no máximo {tcap}: o resto vem de equipamento, gemas, amuletos e conjuntos.
- Conclusão (Ysolde): A segunda marca é o dobro da primeira. Prepare-se.

### 6.15 Prepare: suba todas as resistências (segunda marca) (nível 490)

- Objetivo: Suba as quatro resistências até a meta.
- Dica: Chegue a {p2} em Fire, Cold, Lightning e Chaos antes do nível {m2}. O Item Finder lista peças com resistência.
- Conclusão (Ysolde): Quatro muros altos. Que a Brasa tente.

### 6.16 Segure a linha: nenhuma resistência negativa (segunda marca) (nível 500)

- Objetivo: Mantenha as quatro resistências sem valor negativo.
- Dica: Você cruzou o nível {m2}. As quatro resistências precisam estar em {safe} ou mais para enfrentar o Guardião.
- Conclusão (Ysolde): Você pagou a Brasa de novo. Agora a porta está aberta.

## Capítulo 7: O Guardião Sem Juramento (níveis 500 a 500)

*Abertura:* A última página do Juramento é uma porta. Atrás dela espera Vael Ashmourn, o primeiro Guardião, que se recusou a jurar.

### 7.1 Derrote Vael Ashmourn, o Guardião Sem Juramento (solo) (nível 500)

- Objetivo: Vença Vael Ashmourn sozinho, na Câmara do Juramento.
- Dica: Entre sozinho na Câmara do Juramento com a Guardiã Ysolde na porta. Poções, resistências e o chão marcado decidem.
- Conclusão (Ysolde): Acabou. Vael descansa e o Juramento está completo. Guardião.

## Capítulo 8: Além do Juramento (níveis 501 a 2000)

*Abertura:* O Juramento acaba, o reino não. Vael pediu a Ysolde que dissesse aos outros que ele cumpriu a promessa, e a cinza da Câmara do Juramento disse quem são: os Ascendidos, que aceitaram o fogo que Vael recusou. Quem é Ember-Sworn mantém a vigia: a Torre, as fendas, os mapas de waystone e, no topo, os próprios Ascendidos.

### 8.1 Leve uma magia ao rank 7 (nível 525)

- Objetivo: Leve uma magia ao rank 7
- Dica: Vael lutava com magias afiadas por cem anos. As suas crescem enquanto você caça com elas: Spellbook > Upgrades mostra o rank de cada uma.
- Conclusão (Ysolde): Sete. Vael riria, mas Vael está morto. Continue afiando.

### 8.2 Chegue à sala 10 da Ember Descent (nível 625)

- Objetivo: Chegue à sala 10 da Ember Descent
- Dica: A Descent desce mais fundo do que os primeiros Guardiões ousaram. Pegue as bênçãos, recuse o que não puder carregar e chegue à décima sala.
- Conclusão (Ysolde): Décima sala. O calor lá embaixo não é das Brasas. É mais antigo.

### 8.3 Dê a primeira Forma a uma magia (nível 700)

- Objetivo: Dê a primeira Forma a uma magia
- Dica: No rank 10 uma magia aceita uma Forma I: a mesma magia, dobrada ao seu jeito. Spellbook > Upgrades, escolha uma das duas.
- Conclusão (Ysolde): Agora a magia tem a sua cara. Era assim que os Guardiões lutavam.

### 8.4 Vença 30 andares da Infinity Tower numa só corrida (nível 800)

- Objetivo: Vença 30 andares da Infinity Tower numa só corrida
- Dica: A Vigília Cinzenta mantinha uma vigia no topo da Torre. Ninguém viu o topo. Suba 30 andares sem sair.
- Conclusão (Ysolde): Trinta andares. A Torre lembra de quem sobe. Ela vai cobrar mais na próxima.

### 8.5 Derrote 25 Chefes de Bolso (nível 900)

- Objetivo: Derrote 25 Chefes de Bolso
- Dica: Vessa Hollowmark guarda as cópias dos chefes mundiais. Toda morte conta, inclusive as de antes desta etapa.
- Conclusão (Ysolde): Vinte e cinco. Vessa diz que você está gastando os chefes dela. É elogio.

### 8.6 Vença uma masmorra na dificuldade 4 (nível 1000)

- Objetivo: Vença uma masmorra na dificuldade 4
- Dica: As masmorras profundas guardam túmulos de Guardiões. Escolha a dificuldade 4 ou mais na entrada e vença a corrida.
- Conclusão (Ysolde): Dificuldade quatro. Os túmulos estão em paz. Por enquanto.

### 8.7 Limpe um mapa de waystone (nível 1100)

- Objetivo: Limpe um mapa de waystone
- Dica: O Waystone Atlas abre no nível 1100. Waystones caem dos monstros fortes: abra uma no Atlas e mate o chefe do mapa.
- Conclusão (Ysolde): Um mapa que não está em nenhum mapa. Maelis quer ver as anotações.

### 8.8 Sele uma Greater Rift (nível 1200)

- Objetivo: Sele uma Greater Rift
- Dica: Fendas de nível 15 soltam Greater Rift Keys. Uma Greater Rift sobe além do nível 15 contra o relógio: sele uma.
- Conclusão (Ysolde): Selada. As fendas maiores sangram Brasa pura. Alguém está alimentando isso.

### 8.9 Leve uma magia ao rank 16 (nível 1300)

- Objetivo: Leve uma magia ao rank 16
- Dica: O rank 20 abre a segunda Forma. Mantenha sua magia principal em toda luta.
- Conclusão (Ysolde): Dezesseis. Vael não chegou tão longe com a dele.

### 8.10 Limpe um mapa de waystone de nível 4 (nível 1400)

- Objetivo: Limpe um mapa de waystone de nível 4
- Dica: Mapas mais altos soltam waystones mais altas. Os pontos do Atlas que você gasta deixam os próximos mapas mais ricos.
- Conclusão (Ysolde): Nível quatro. As waystones estão mais quentes. Isso não é bom sinal.

### 8.11 Vença 70 andares da Infinity Tower numa só corrida (nível 1500)

- Objetivo: Vença 70 andares da Infinity Tower numa só corrida
- Dica: Depois do andar 60 os guardiões da Torre batem como chefes mundiais. Leve o equipamento, as Formas e a paciência.
- Conclusão (Ysolde): Setenta. Lá de cima dá para ver a coroa afogada no mar. Ela está acordando.

### 8.12 Sele uma Greater Rift de nível 35 (nível 1600)

- Objetivo: Sele uma Greater Rift de nível 35
- Dica: Cada nível soma vida, dano e recompensa. Uma corrida selada paga o seu melhor pessoal da temporada.
- Conclusão (Ysolde): Trinta e cinco. Quem alimenta as fendas sabe seu nome agora.

### 8.13 Limpe um mapa de waystone de nível 6 (nível 1700)

- Objetivo: Limpe um mapa de waystone de nível 6
- Dica: A partir do nível 12 os mapas de waystone soltam fragmentos de pináculo. O nível 6 é o caminho até lá.
- Conclusão (Ysolde): Nível seis. O mar ao norte está mais alto do que ontem.

### 8.14 Dê a segunda Forma a uma magia (nível 1775)

- Objetivo: Dê a segunda Forma a uma magia
- Dica: O rank 20 é o topo. A Forma II completa a magia: Spellbook > Upgrades.
- Conclusão (Ysolde): Uma magia inteira. A última vez que vi uma assim foi na mão de Vael.

### 8.15 Encontre um fragmento de pináculo (nível 1850)

- Objetivo: Encontre um fragmento de pináculo
- Dica: Malgrath, a Coroa Afogada, voltou como Ascendido. Os fragmentos dele caem de mapas de waystone de nível 12, fendas de nível 15, guardiões Omen e Greater Rifts. Escolha seu foco no Guardião do Pináculo.
- Conclusão (Ysolde): Um caco da coroa. Ainda está molhado. Não deveria estar.

### 8.16 Tenha um conjunto inteiro de fragmentos de pináculo (nível 1925)

- Objetivo: Tenha um conjunto inteiro de fragmentos de pináculo
- Dica: Um fragmento de cada um dos quatro tipos do mesmo chefe abre a arena dele. O Guardião mostra o que você tem.
- Conclusão (Ysolde): Quatro peças, uma coroa. Leve uma equipe ou vá sozinho, mas não vá desatento.

### 8.17 Derrote um chefe de pináculo (nível 2000)

- Objetivo: Derrote um chefe de pináculo
- Dica: Entregue o conjunto ao Guardião do Pináculo e enfrente o Ascendido, sozinho ou com até mais quatro. Vael recusou o fogo; eles aceitaram.
- Conclusão (Ysolde): A coroa caiu. Vael pediu que eu dissesse aos outros que ele cumpriu a promessa. Agora digo de você também. Guardião, além do Juramento.

### Epílogo

#### Quests de magia da linha (a partir do nível 500)

Nos níveis 500, 800 e 1200 a Arquivista Odrenna dá uma magia a cada linha de classe: uma caçada e depois uma prova.

#### A raide Ashen Sepulchre (a partir do nível 800)

No nível 800 o Sepulchre abre: cinco chefes para um time, com únicos de raide.

#### Omens e o Hollow Vault (a partir do nível 800)

Os guardiões Omen e a masmorra Hollow Vault esperam no nível 800.

#### Os Ascended Omens (a partir do nível 900)

Únicos ascendidos só caem dos Ascended Omens e do Cinderheart.

#### O Cinderheart, Marrow Crypts e Paragon (a partir do nível 1000)

No nível 1000: o Cinderheart, as Marrow Crypts, níveis Paragon e poderes lendários.

#### O Waystone Atlas (a partir do nível 1100)

No nível 1100 as waystones abrem mapas com modificadores próprios.

#### Despertar de magia (a partir do nível 2000)

Uma magia no rank 20 com as duas Formas pode despertar: Selos de mapas de waystone profundos, Greater Rifts e chefes de pináculo compram o espaço.

#### O Iron Crucible, o Fallen Sanctum, o Trono (a partir do nível 1300)

As últimas masmorras esperam em 1300, 1600 e 2000. Adventure > Next Goals lista cada faixa.

## Falas da Guardiã Ysolde

- **done**: O Juramento está completo. Não tenho mais nada a ensinar, só coisas sobre as quais avisar.
- **door_closed**: A porta só responde a um guardião cujas quatro resistências aguentam. Termine a última página do Juramento primeiro.
- **door_cooldown**: A porta precisa esfriar um instante. Tente de novo em um minuto.
- **door_open**: A Câmara do Juramento está aberta. Vael espera. Volte por esta porta ou não volte.
- **greet**: De volta do templo, nascido das brasas? Sou a Guardiã Ysolde da Vigília Cinzenta. Diga {juramento} e eu digo o que o reino precisa em seguida.
- **nothing**: Você não tem assunto comigo agora. Termine o que o rastreador pede e eu estarei aqui.
- **offer**: As Brasas levaram meus Guardiões um a um. Os que elas recusaram, os nascidos das brasas, são o que sobrou. O Juramento é uma caminhada: um voto de cada vez, uma lição de cada vez. Não vou pedir que você jure nada que não possa cumprir.
- **short**: Contei {held} de {target} {item}. O resto se perdeu ou ainda está por aí: eles caem de novo dos mesmos monstros, então vá caçar mais.
- **skipped**: Você pulou o Juramento. A oferta continua: diga {juramento} e eu abro de novo.
- **take**: Deixe-me ver.
- **took**: Bom. {n} {item}, tudo aí.
- **veteran**: Você já passou do Juramento, veterano. Resta uma porta: Vael Ashmourn, o Guardião Sem Juramento. Diga {porta} quando estiver pronto.
- **wait**: Sua etapa ainda está aberta: {step}. Volte quando terminar.

## Falas de Vael Ashmourn

- **defeat**: O Juramento é para quem o cumpre. Você não cumpriu. Volte.
- **enrage**: Chega de lição. Agora eu queimo de verdade.
- **enter**: Mais um nascido das brasas. Eu fui o primeiro. Recusei o juramento, e o fogo me fez uma oferta melhor.
- **phase1**: Fogo primeiro. Levou minhas mãos. Olhe o chão, pequeno guardião.
- **phase2**: Gelo depois. Levou minha voz, e eu peguei outra emprestada. Não fique parado.
- **phase3**: Raio. Levou meu sono. Faz cem anos que não pisco.
- **phase4**: Caos, no fim. Levou meu nome. Diga o meu em voz alta, se conseguir.
- **victory**: Ysolde... eu ouço. O juramento. Nunca foi uma corrente. Diga aos outros que cumpri a promessa. Enfim.

## Fim do Juramento

Juramento completo: você é Ember-Sworn. A Vigília se lembra.

## Além do Juramento

Quem terminou o Juramento antes do Capítulo 8 existir recebe as páginas novas no próximo login: A Guardiã Ysolde tem páginas novas para você: Capítulo 8, Além do Juramento. Aparece no rastreador. As etapas bem abaixo do nível do personagem passam em silêncio, sem recompensa.

No fim do Capítulo 8: Além do Juramento: todas as páginas estão feitas. A Vigília guarda o seu nome junto ao de Vael.
