# Novas magias de todas as classes (O982)

Estado: desenho e plano. Nada de código de jogo ainda. Este documento é a fase 1.

## 1. O pedido

Dono, 2026-12-11:

- "Faça novas magias para todas as classes, que lembrem a lore e o papel de cada classe. Pode fazer tudo novo: nome, forma de dano, efeitos, partículas, mísseis. Veja a qualidade da arte que precisamos e me mande um vídeo quando terminar."
- "Faça 5 magias para cada classe inicial, mais 5 para cada classe avançada."
- "Claro, dentre essas, não esqueça de magias de aura, buff e debuff. Todas as classes devem ter pelo menos 5 magias de ataque."
- "E de cura, é claro."
- "Pode ser como ele sugeriu. Não esqueça das runas, que mudam o comportamento das magias."

Toda tarefa termina testada: as figuras olhadas uma a uma e um teste de bot no servidor.

## 2. Escopo decidido

**9 magias novas por classe**: 5 de ataque, 1 aura, 1 buff, 1 debuff e 1 cura. O dono aprovou esta leitura.

Classes iniciais, 7: Guerreiro, Patrulheiro, Místico, Ladrão, Necromante, Monge e Templário.
Classes avançadas, 14, as ascensões de docs/CLASSES.md: Colosso e Berserker; Olho Mortal e Mestre das Feras; Elementalista e Ilusionista; Ninja e Samurai; Lich e Senhor dos Ossos; Punho Sombrio e Sábio de Ferro; Inquisidor e Sentinela.

| | Classes | Magias novas próprias | Total |
|---|---|---|---|
| Iniciais | 7 | 9 cada | 63 |
| Avançadas | 14 | 9 cada | 126 |
| Todas | 21 | | **189** |

Uma classe avançada guarda as 9 da sua classe inicial, como guarda hoje o kit da base. Então ganha 18 magias: 9 herdadas e 9 suas.
Ataques por classe: inicial 13 + 5 = **18**; avançada 13 + 5 + 5 = **23**; o Mestre das Feras 24, a exceção nomeada de hoje.

A outra leitura, descartada pelo dono: 5 magias novas por classe, das quais 1 ataque, aura, buff, debuff e cura. Daria 105 magias, ataques 14 na inicial e 15 na avançada, teto de magias 34, 189 linhas de Formas e cerca de 150 efeitos. Toda classe já tem 13 ataques, então "pelo menos 5 de ataque" valia nas duas leituras.

### Os cinco ataques de cada classe

| Ataque | Nível inicial / avançada | Papel | Recarga |
|---|---|---|---|
| A1 | 12 / 110 | golpe de assinatura de forma nova | 4 s |
| A2 | 35 / 170 | segunda forma, a da lore | 7 s |
| A3 | 75 / 260 | forma de área ou de zona | 9 s |
| A4 | 150 / 380 | a forma mais cara da linha | 11 s |
| A5 | 450 / 700 | suprema em fases, fora da escada | 45 s |

Outras quatro: aura 90 / 130, buff 45 / 220, debuff 60 / 320, cura 20 / 150.
Formas de dano novas: corrente que salta, zona no chão que pulsa, aviso e explosão atrasada, cruz ou X, chuva em quadrados ao acaso, investida ou salto, feixe que se dobra, suprema em fases.

## 3. Regras do CI que mudam

Motivo de cada mudança: o pedido do dono de 2026-12-11, seção 1.

| Regra | Hoje | Depois |
|---|---|---|
| `tools/ci/check_attack_counts.py` `ATTACK_SPELLS` | 13 em toda classe; a linha tem a mesma contagem | inicial 18, avançada 23; a regra de linha vira "avançada = inicial + 5"; Mestre das Feras 24 com o motivo de O455 |
| `server/tools/patch_spell_cap.py` `MAX_SPELLS` | 24; Senhor dos Ossos 23 | 42; Senhor dos Ossos 41. `PINNED` +9 nas iniciais, +18 nas avançadas |
| Ids de magia | 1 a 255, sobram 8 no `spare` | 256 a 444; precisa de `chaosWideSpellIds = true`, seção 4 |
| `forms.csv` | 729 linhas | +609: 105 ataques x 5 e 21 curas x 4 |
| `awakened.csv` e `awakened_names.csv` | uma por magia com Formas | +126: 105 ataques e 21 curas |
| `spell_viability.csv` | todo ataque 0,60 da melhor da classe por papel ou utilidade | o mesmo para os 105 novos; a suprema conta como extra, como as supremas das missões |
| `rotation_sim.py --ladder --check` | a escada ordena todos os ataques | as novas têm degrau fixo em config: 4, 7, 9, 11 s; as antigas não mudam de recarga; a suprema fica fora, como `QUEST_COOLDOWN` |
| `rotation_named.csv` | 3 rotações nomeadas por classe | refeito com `--write` duas vezes depois do ajuste de fatores |
| `class_dps_model.py --check` | toda classe a +-25% da mediana | o mesmo, e cada classe a +-3% de hoje: neutro, seção 6 |
| Todos os modelos de equilíbrio | `--check` e `--today` | os mesmos, sem mudar limite |
| `check_spell_fx.py` | efeitos do elemento da magia | o mesmo; 4 magias de vários elementos com linha em `spell_fx_allow.csv` |
| `spell_inputs_test.lua` | dano e cura leem nível e nível mágico; linha de arma lê a perícia | o mesmo para as 126 com dano ou cura |
| `check_spell_icons.py`, `check_rotation_kit.py`, `check_class_access.py`, `check_locales.py` | | os mesmos, com as 189 |
| `chaos_supports_config.lua` `kindOverride` | tipo pelo leitor do livro | uma linha por magia nova que o leitor ler errado |

## 4. Ids de magia acima de 255

Só 8 ids livres abaixo de 256. As 189 precisam do id de 16 bits do patch 0079 do motor.
O servidor já tem o patch e a chave `chaosWideSpellIds`, desligada. O cliente já lê o id de 16 bits: client/BASE.md "Wide spell ids".
Falta só o teste ao vivo que o README pede: entrar, lançar uma magia de id acima de 255, ver o ícone de recarga.

Os outros guardam até 499: posições das runas (`storageBase + id x 4 + slot`, `maxSpellId` 499), níveis de magia (7107000 + id), SP (7107600 + id), contexto do lançamento (série x 1000 + id). O cliente guarda até 999. Os 189 ids ficam em 256 a 444.

| Linha | Inicial | Avançada A | Avançada B |
|---|---|---|---|
| Guerreiro | 256-264 | 265-273 | 274-282 |
| Patrulheiro | 283-291 | 292-300 | 301-309 |
| Místico | 310-318 | 319-327 | 328-336 |
| Ladrão | 337-345 | 346-354 | 355-363 |
| Necromante | 364-372 | 373-381 | 382-390 |
| Monge | 391-399 | 400-408 | 409-417 |
| Templário | 418-426 | 427-435 | 436-444 |

Ordem em cada bloco: A1 a A5, aura, buff, debuff, cura.

## 5. Sistemas que já existem e voltam a ser usados

Nada de sistema paralelo. Cada tipo usa o que o jogo já tem.

- **Ataques**: o kit de ataque `data/spells/chaos/_attackkit.lua` e `_common.lua`; os ajudantes de forma vão para lá, um por forma nova: corrente, zona, atraso, cruz, chuva, investida e suprema em fases. Fallback de efeito por elemento: `_fx_fallback.lua`, então a magia joga antes da arte chegar.
- **Auras**: a regra da aura do Templário, `templar_aura_core.lua`: quem o círculo cobre, qual aura vence, o que tira do golpe. Ela vira `class_auras_core.lua` com tipos: dano recebido, dano causado, elemental, regeneração, crítico, esquiva, velocidade, cura recebida, mana. Dentro de um tipo vale a maior no grupo, nunca a soma. A aura passiva de defesa do Templário entra no tipo dano recebido. O cliente desenha o círculo como hoje desenha o do Templário, O315.
- **Buffs**: uma `CONDITION_ATTRIBUTES` com sub id, como `_questbuffs.lua`; a barra de buffs pelo registro `data/lib/chaos_buffs.lua`. Ícone de 26 px de `game_buffbar`.
- **Debuffs**: `debuff_icons_core.lua` `K.mark` e as marcas da camada de estado `chaos_status_vfx.lua`. Ícone de 12 px na tira de `game_debufficons`. Os debuffs novos usam outros eixos que não "dano recebido": dano causado, lentidão, preso, resistência, armadura, acerto. Teto novo, um só para tudo: dano causado de um monstro no máximo -25% somando todos os debuffs, resistência no máximo -15 pontos. Assim nada empilha com Withering Curse, Judgement e Pressure Points.
- **Curas**: `healing_rules_core.lua`. A redução de cura em PvP vale para todas. Weaver's Grace vale na cura da Ilusionista. As curas de curandeira são fortes; as das outras classes são próprias e pequenas.

## 6. Números e equilíbrio

**Neutro em poder.** O dono pediu magias novas, não mais força. Cada classe fica a +-3% do dano de hoje em 1 e 5 alvos nos níveis 100, 500 e 1000.
Como: cada ataque novo nasce de uma magia de referência da própria classe vezes `k`, com a recarga do degrau. Depois `rotation_sim.py` escolhe as melhores 5 e um fator por classe em `class_tree.lua` `classDamage` devolve a classe ao valor de hoje. A mesma alavanca da identidade de classe.
O buff entra no modelo pelo tempo ativo: 15 s a cada 45 s é um terço. A aura conta como sempre ativa no grupo.
Decisão do dono, opcional: um ganho de até +3% por classe. Mudaria as torres, chefes e masmorras: exige rodar os `--derive` de vida.

**Mana**: ataque k x a mana da referência; suprema 3 x, como as supremas das missões.

**Curas**: `survival_model.py` mede a cura própria nova contra o bando; `pvp_model.py` mede a cura em PvP pela regra da metade; `boss_model.py` e `boss_length_model.py` não mudam pelo neutro.

**Debuffs e auras em PvP**: metade, como `pvp.forms`. Prender e atordoar não valem em jogador nem em chefe: em chefe viram lentidão.

**Números de partida**: as tabelas da seção 8 dão a referência e o `k`. O lote ajusta e o modelo decide.

## 7. Runas e Formas: o que muda o comportamento

Toda magia nova tem as três camadas de hoje.

**Runas de suporte**, `SUPPORTS.md`, 20 suportes: Fork, Echo, Breadth, Shatter, as marcas de elemento, Quickening e as outras. Os encaixes são por id de magia, então a magia nova ganha 1 a 3 encaixes sem código: 1º no nível da magia, 2º no nível + 60, 3º no nível + 150. O tipo vem do leitor do livro; as formas novas pedem linha em `kindOverride`:

| Forma nova | Tipo da runa |
|---|---|
| alvo único, corrente | single: Fork, Shatter |
| zona, atraso, cruz, chuva, investida, suprema | area: Breadth |
| cura | heal: Mercy |
| aura, buff, debuff | buff: Quickening, Thrift, Reprisal |

`supports_test.lua` ganha um caso por forma nova: a runa age nos golpes da magia, uma vez, com a trava de repetição.

**Formas**, `spell_forms_core.lua`: rank 10 dá Forma I, rank 20 dá Forma II. Ataque: 2 Formas I, mais a terceira SHIFT do segundo elemento da linha (O873), e 2 Formas II. Cura: 2 e 2. Preset por forma:

| Forma de dano | Forma I | Forma II | Assinatura desperta |
|---|---|---|---|
| alvo único | CHAIN, REND | OVERCHARGE, SEEK | ECHO+MARK |
| corrente | SPLIT, REND | SEEK, CASCADE | ECHO+LEECH |
| círculo | GROUND, PULL | CASCADE, AFTERMATH | RINGS |
| zona | PULL, ECHO | SPREAD, AFTERMATH | PULSE+SHIELD |
| atraso | ECHO, PULL | OVERCHARGE, CASCADE | RINGS+MARK |
| linha | PIERCE, SPLIT | TWIN, SIPHON | LINE+ECHO |
| onda | ECHO, GROUND | TWIN, SPREAD | LINE+SHIELD |
| investida | PIERCE, REND | AFTERMATH, SIPHON | LEECH+SHIELD |
| cruz | GROUND, DELAY | CASCADE, TWIN | RINGS+ECHO |
| chuva | ECHO, PULL | SPREAD, OVERCHARGE | PULSE+MARK |
| suprema | GROUND, DELAY | OVERCHARGE, ASCEND:weakest | CDCUT+RINGS |
| cura do grupo | RIPPLE, PULSE | SECONDWIND, LINK | PULSE+SHIELD |
| cura própria | WARD, BLOOM | SECONDWIND, CLEANSE | REFLECT+SHIELD |

SHIFT: Guerreiro fogo, Patrulheiro energia, Místico gelo, Ladrão morte, Necromante gelo, Monge fogo, Templário fogo; quando a magia já é desse elemento, o próximo da lista fogo, energia, gelo, morte, sagrado, terra.
Os nomes das Formas são os do tipo em `forms.csv`, em inglês e pt-BR. Os números vêm do tipo; `over` só onde a banda pede.
Guardas: `check_spell_forms.py`; `spell_upgrade_model.py --check` segura a banda de cada Forma: um inimigo -5 a +8%, cinco -5 a +12%, nenhuma melhor que a gêmea nas duas contas. `tests/spell_forms_test.lua` e `forms_gen_test.lua`. `gen_forms_data.lua` gera o arquivo do cliente.

**Despertar**: nome "MAGIA do epíteto da linha", EN e pt-BR, e a assinatura do preset. `gen_awakened.py --check` segura cerca de +5% de cada assinatura. Epítetos: Guerreiro "of the Iron Oath / do Juramento de Ferro", Patrulheiro "of the First Light / da Primeira Luz", Místico "of the Torn Weave / da Trama Rasgada", Ladrão "of the Last Shadow / da Última Sombra", Necromante "of the Open Grave / da Cova Aberta", Monge "of the Ninth Breath / do Nono Sopro", Templário "of the Ember Dawn / da Aurora de Brasa". O lote pode trocar um nome que soe mal.

**Maestrias**, opcional: uma linha por linha de classe em `chaos_spell_masteries_config.lua` com o A1 inicial, segura por `spell_mastery_model.py` em +15%. Não faz parte do mínimo.

## 8. As magias, classe por classe

Colunas: número é o id da magia. "Referência x k" é a magia da própria classe que dá o dano de partida. Os nomes não repetem nenhuma magia de hoje: conferido contra `spells_chaos.xml` e `stock_spells.csv`.

#### Warrior / Guerreiro

Classe inicial; papel: misto, corpo a corpo.

Lore: Soldado dos bandos de ferro de Cinderhold, quebra muralhas no cerco. Ids de magia 256 a 264.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 256 | Chain Haul / Arrasto de Corrente | 12 | alvo único | físico | Bonebreaker x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Chain Haul of the Iron Oath / Arrasto de Corrente do Juramento de Ferro: ECHO+MARK | puxa o alvo 2 sqm até o guerreiro; faíscas de ferro sobem do golpe; míssil: elo de corrente que gira |
| 257 | Shieldwall Charge / Investida de Muralha | 35 | investida ou salto | físico | Reaping Gyre x 1.00, 7 s, k x a da referência | PIERCE, REND, SHIFT:fire / AFTERMATH, SIPHON | Shieldwall Charge of the Iron Oath / Investida de Muralha do Juramento de Ferro: LEECH+SHIELD | investida de 3 sqm, fere cada monstro no caminho; poeira baixa e rastro de escudo |
| 258 | Siege Ram / Aríete de Cerco | 75 | onda ou cone | físico | Earthbreaker x 1.00, 9 s, k x a da referência | ECHO, GROUND, SHIFT:fire / TWIN, SPREAD | Siege Ram of the Iron Oath / Aríete de Cerco do Juramento de Ferro: LINE+SHIELD | cone de 3 de fundo que empurra 1 sqm; lascas de pedra voam para fora |
| 259 | Warbrand Cleave / Talho Marcado | 150 | cruz ou X | físico | Butcher's Gyre x 0.95, 11 s, k x a da referência | GROUND, DELAY, SHIFT:fire / CASCADE, TWIN | Warbrand Cleave of the Iron Oath / Talho Marcado do Juramento de Ferro: RINGS+ECHO | X de raio 2 no alvo, deixa sangramento; marca de ferro em brasa no chão |
| 260 | Fall of the Iron Keep / Queda da Fortaleza de Ferro | 450 | suprema em fases | físico | Colossus Fall x 2.50, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Fall of the Iron Keep of the Iron Oath / Queda da Fortaleza de Ferro do Juramento de Ferro: CDCUT+RINGS | três anéis de escombros caem em raio 1, 2 e 3 a cada 0,5 s; pó e brasas sobem |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 261 | aura | Banner of the Iron Band / Estandarte do Bando de Ferro | 90 | grupo em raio 4: dano recebido -3% | 60 s, recarga 60 s | estandarte no chão em laço, brasas sobem devagar |
| 262 | buff | Forge Rhythm / Ritmo da Forja | 45 | cada golpe de arma dá +1% de dano até 10 acúmulos | 15 s, recarga 45 s | martelada e faíscas no corpo |
| 263 | debuff | Sunder Cry / Brado Rachador | 60 | raio 3: armadura plana dos monstros -20% | 8 s, recarga 20 s | onda de grito, lascas de armadura caem |
| 264 | cura | Field Dressing / Curativo de Campo | 20 | cura própria: 6% da vida + regeneração por 6 s | recarga 12 s; lê nível e nível mágico | faixa de pano que se enrola, brilho verde curto |

#### Juggernaut / Colosso

Classe avançada, ascensão de guerreiro; papel: tanque.

Lore: Máquina de cerco viva: aguenta o golpe e devolve o peso. Ids de magia 265 a 273.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 265 | Anvil Toss / Arremesso de Bigorna | 110 | alvo único | físico | Headsman's Hurl x 0.60, 4 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Anvil Toss of the Iron Oath / Arremesso de Bigorna do Juramento de Ferro: ECHO+MARK | alcance 3, atordoa 0,5 s; anel de poeira no impacto; míssil: bigorna que gira |
| 266 | Rampart Shove / Empurrão de Baluarte | 170 | onda ou cone | físico | Scything Arc x 1.00, 7 s, k x a da referência | ECHO, GROUND, SHIFT:fire / TWIN, SPREAD | Rampart Shove of the Iron Oath / Empurrão de Baluarte do Juramento de Ferro: LINE+SHIELD | onda 3 x 2 que empurra 1 sqm e provoca os atingidos; parede de escudos translúcida |
| 267 | Quake Stride / Passo Sísmico | 260 | zona no chão que pulsa | terra | Earthbreaker x 1.10, 9 s, k x a da referência | PULL, ECHO, SHIFT:fire / SPREAD, AFTERMATH | Quake Stride of the Iron Oath / Passo Sísmico do Juramento de Ferro: PULSE+SHIELD | zona 3 x 3 em volta do colosso que pulsa 3 vezes em 3 s; rachaduras e pó |
| 268 | Colossus Rebound / Ricochete do Colosso | 380 | corrente que salta | físico | Anvil Fall x 0.90, 11 s, k x a da referência | SPLIT, REND, SHIFT:fire / SEEK, CASCADE | Colossus Rebound of the Iron Oath / Ricochete do Colosso do Juramento de Ferro: ECHO+LEECH | o escudo salta por 4 alvos e volta; brilho de aço em cada salto; míssil: escudo que gira |
| 269 | Unbreakable Siege / Cerco Inquebrável | 700 | suprema em fases | físico | Colossus Fall x 2.50, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Unbreakable Siege of the Iron Oath / Cerco Inquebrável do Juramento de Ferro: CDCUT+RINGS | raio 3; soma até +40% pelo dano absorvido nos últimos 10 s; muralha de luz que racha |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 270 | aura | Aura of the Wall / Aura da Muralha | 130 | grupo em raio 4: dano recebido -6% (mesmo tipo da aura do Templário: vale a maior) | 60 s, recarga 60 s | quadrado de pedra no chão em laço |
| 271 | buff | Anvilheart / Coração de Bigorna | 220 | escudo +25%, imune a empurrão | 12 s, recarga 40 s | pulso de aço no peito |
| 272 | debuff | Challenging Roar / Rugido Desafiador | 320 | raio 3: provoca e os monstros causam -10% de dano | 6 s, recarga 20 s | anel de rugido vermelho |
| 273 | cura | Steel Recovery / Recuperação de Aço | 150 | cura própria 8% + 2% por monstro adjacente (até 5) | recarga 15 s | placas de aço se fecham, brilho curto |

#### Berserker

Classe avançada, ascensão de guerreiro; papel: dano em área.

Lore: Bebe a própria dor: quanto menos vida, mais larga a lâmina. Ids de magia 274 a 282.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 274 | Frenzied Whirl / Giro Frenético | 110 | círculo | físico | Reaping Gyre x 1.00, 4 s, k x a da referência | GROUND, PULL, SHIFT:fire / CASCADE, AFTERMATH | Frenzied Whirl of the Iron Oath / Giro Frenético do Juramento de Ferro: RINGS | raio 1, dois giros; gotas de sangue em arco |
| 275 | Blood Arc / Arco de Sangue | 170 | onda ou cone | físico | Scything Arc x 1.05, 7 s, k x a da referência | ECHO, GROUND, SHIFT:fire / TWIN, SPREAD | Blood Arc of the Iron Oath / Arco de Sangue do Juramento de Ferro: LINE+SHIELD | onda 3 de largura; até +30% com pouca vida; arco rubro que se desfaz |
| 276 | Ravager Leap / Salto Devastador | 260 | investida ou salto | físico | Rampage Leap x 1.00, 9 s, k x a da referência | PIERCE, REND, SHIFT:fire / AFTERMATH, SIPHON | Ravager Leap of the Iron Oath / Salto Devastador do Juramento de Ferro: LEECH+SHIELD | salta até 4 sqm e bate em raio 2; cratera e brasas |
| 277 | Red Maelstrom / Redemoinho Rubro | 380 | zona no chão que pulsa | físico | Butcher's Gyre x 1.00, 11 s, k x a da referência | PULL, ECHO, SHIFT:fire / SPREAD, AFTERMATH | Red Maelstrom of the Iron Oath / Redemoinho Rubro do Juramento de Ferro: PULSE+SHIELD | zona que segue o berserker por 4 s, pulsa a cada 0,5 s em raio 1; espiral vermelha |
| 278 | Last Rampage / Última Fúria | 700 | suprema em fases | físico | Colossus Fall x 2.40, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Last Rampage of the Iron Oath / Última Fúria do Juramento de Ferro: CDCUT+RINGS | cinco talhos em 2,5 s que giram e crescem; rastro rubro e brasas |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 279 | aura | War Drums / Tambores de Guerra | 130 | grupo em raio 4: dano causado +3% | 60 s, recarga 60 s | ondas de som em anel, batida a cada 1 s |
| 280 | buff | Blood Oath / Juramento de Sangue | 220 | paga 10% da vida: dano +12% | 15 s, recarga 45 s | gotas sobem do corpo |
| 281 | debuff | Terrifying Howl / Uivo Aterrador | 320 | raio 3: lentidão 30% e dano causado -8% | 6 s, recarga 20 s | anel de uivo, sombras recuam |
| 282 | cura | Bloodfeast / Banquete de Sangue | 150 | cura 4% e cada golpe cura 3% do dano por 4 s | recarga 15 s | gotas voltam ao corpo |

#### Ranger / Patrulheiro

Classe inicial; papel: misto à distância.

Lore: Arqueiro da aurora: cada flecha traz a primeira luz do dia. Ids de magia 283 a 291.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 283 | Split Arrow / Flecha Partida | 12 | alvo único | físico | Phantom Javelin x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:energy / OVERCHARGE, SEEK | Split Arrow of the First Light / Flecha Partida da Primeira Luz: ECHO+MARK | se parte em 2 atrás do alvo (cone curto); lascas de luz; míssil: flecha dourada que se parte |
| 284 | Dawn Ricochet / Ricochete da Aurora | 35 | corrente que salta | sagrado | Dawnpiercer x 0.90, 7 s, k x a da referência | SPLIT, REND, SHIFT:energy / SEEK, CASCADE | Dawn Ricochet of the First Light / Ricochete da Aurora da Primeira Luz: ECHO+LEECH | salta por 3 alvos; brilho dourado em cada salto; míssil: raio de sol |
| 285 | Sunflare Trap / Armadilha Solar | 75 | aviso e explosão atrasada | sagrado | Sanctum Burst x 1.00, 9 s, k x a da referência | ECHO, PULL, SHIFT:energy / OVERCHARGE, CASCADE | Sunflare Trap of the First Light / Armadilha Solar da Primeira Luz: RINGS+MARK | armadilha que explode em raio 2 ao ser pisada ou após 3 s; sol que se abre |
| 286 | Lance of Morning / Lança da Manhã | 150 | linha ou feixe | sagrado | Sunspear x 0.95, 11 s, k x a da referência | PIERCE, SPLIT, SHIFT:energy / TWIN, SIPHON | Lance of Morning of the First Light / Lança da Manhã da Primeira Luz: LINE+ECHO | feixe de 7 sqm que perfura; luz sobe em fiapos |
| 287 | Dawnfall Barrage / Barragem do Amanhecer | 450 | chuva em quadrados ao acaso | sagrado | Hail of Dawn x 2.00, 45 s, k x a da referência | ECHO, PULL, SHIFT:energy / SPREAD, OVERCHARGE | Dawnfall Barrage of the First Light / Barragem do Amanhecer da Primeira Luz: PULSE+MARK | suprema: 12 flechas caem em raio 3 em 2 s; rastro de luz de cima |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 288 | aura | Hunter's Vigil / Vigília do Caçador | 90 | grupo em raio 4: habilidade de distância +4% | 60 s, recarga 60 s | círculo de penas de luz em laço |
| 289 | buff | Quiver of Dawn / Aljava da Aurora | 45 | cada ataque básico soma uma faísca sagrada de 12% do golpe | 15 s, recarga 45 s | aljava brilha, faíscas sobem |
| 290 | debuff | Pinning Shot / Disparo Imobilizador | 60 | alvo único: preso 2 s (chefe: lentidão 30%), depois lentidão 20% por 6 s | recarga 20 s | flecha no chão com laço de luz |
| 291 | cura | Sunlit Salve / Bálsamo Solar | 20 | cura própria e de aliados em raio 1, pequena | recarga 12 s | raio de sol de cima, brilho curto |

#### Deadeye / Olho Mortal

Classe avançada, ascensão de patrulheiro; papel: alvo único.

Lore: Atirador da besta pesada: um virote, uma sentença. Ids de magia 292 a 300.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 292 | Bolt Through / Virote Transpassante | 110 | linha ou feixe | físico | Dawnpiercer x 1.00, 4 s, k x a da referência | PIERCE, SPLIT, SHIFT:energy / TWIN, SIPHON | Bolt Through of the First Light / Virote Transpassante da Primeira Luz: LINE+ECHO | linha de 4 que perfura; risco de ar atrás do virote; míssil: virote pesado |
| 293 | Mark Detonation / Detonar Marca | 170 | alvo único | físico | Final Verdict x 0.70, 7 s, k x a da referência | CHAIN, REND, SHIFT:energy / OVERCHARGE, SEEK | Mark Detonation of the First Light / Detonar Marca da Primeira Luz: ECHO+MARK | consome as marcas do olho mortal no alvo, +15% por marca; mira que se fecha e estoura |
| 294 | Heartseeker / Busca-Coração | 260 | aviso e explosão atrasada | físico | Final Verdict x 1.10, 9 s, k x a da referência | ECHO, PULL, SHIFT:energy / OVERCHARGE, CASCADE | Heartseeker of the First Light / Busca-Coração da Primeira Luz: RINGS+MARK | mira 1 s e dispara; +25% em alvo com vida cheia; mira vermelha que encolhe; míssil: virote longo |
| 295 | Crossfire / Fogo Cruzado | 380 | cruz ou X | energia | Twin Verdict x 0.90, 11 s, k x a da referência | GROUND, DELAY, SHIFT:fire / CASCADE, TWIN | Crossfire of the First Light / Fogo Cruzado da Primeira Luz: RINGS+ECHO | dois virotes dos flancos, cruz de raio 1 no alvo; faíscas azuis; míssil: virote elétrico |
| 296 | Execution Bolt / Virote da Execução | 700 | suprema em fases | físico | Twin Verdict x 2.60, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:energy / OVERCHARGE, ASCEND:weakest | Execution Bolt of the First Light / Virote da Execução da Primeira Luz: CDCUT+RINGS | suprema: +100% em alvo abaixo de 30% da vida; mira, silêncio, estouro; míssil: virote negro |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 297 | aura | Sight of the Hunt / Visão da Caçada | 130 | grupo em raio 4: chance crítica +2 pontos | 60 s, recarga 60 s | olho de luz no chão em laço |
| 298 | buff | Dead Calm / Calma Mortal | 220 | chance crítica +10 pontos | 10 s, recarga 45 s | respiração visível, mira no corpo |
| 299 | debuff | Expose Weakness / Expor Fraqueza | 320 | alvo único: resistências -10 pontos a todos os elementos | 10 s, recarga 20 s | rachaduras de luz no alvo |
| 300 | cura | Field Tourniquet / Torniquete | 150 | cura própria em 6 s e tira sangramento | recarga 15 s | faixa que aperta, brilho curto |

#### Beastmaster / Mestre das Feras

Classe avançada, ascensão de patrulheiro; papel: dano em área, mascotes.

Lore: Chefe da matilha: os lobos são as suas flechas. Ids de magia 301 a 309.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 301 | Wolf Lunge / Bote do Lobo | 110 | círculo | físico | Rending Pounce x 1.00, 4 s, k x a da referência | GROUND, PULL, SHIFT:energy / CASCADE, AFTERMATH | Wolf Lunge of the First Light / Bote do Lobo da Primeira Luz: RINGS | os lobos saltam no alvo e mordem em raio 1 (fator do lobo); marcas de garras |
| 302 | Thorned Net / Rede de Espinhos | 170 | zona no chão que pulsa | terra | Blessed Earth x 0.90, 7 s, k x a da referência | PULL, ECHO, SHIFT:energy / SPREAD, AFTERMATH | Thorned Net of the First Light / Rede de Espinhos da Primeira Luz: PULSE+SHIELD | zona 3 x 3 por 4 s que fere e deixa lento; espinhos brotam do chão |
| 303 | Alpha's Call / Chamado do Alfa | 260 | onda ou cone | físico | Pack Howl x 1.00, 9 s, k x a da referência | ECHO, GROUND, SHIFT:energy / TWIN, SPREAD | Alpha's Call of the First Light / Chamado do Alfa da Primeira Luz: LINE+SHIELD | cada lobo uiva um cone à frente; ondas de som cinzentas |
| 304 | Hawk Dive / Mergulho do Falcão | 380 | corrente que salta | terra | Sunspear x 0.90, 11 s, k x a da referência | SPLIT, REND, SHIFT:energy / SEEK, CASCADE | Hawk Dive of the First Light / Mergulho do Falcão da Primeira Luz: ECHO+LEECH | o falcão mergulha no alvo e salta mais 3 vezes; penas verdes caem; míssil: falcão espiritual |
| 305 | Wild Hunt / Caçada Selvagem | 700 | suprema em fases | físico | Moonshard Rain x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:energy / OVERCHARGE, ASCEND:weakest | Wild Hunt of the First Light / Caçada Selvagem da Primeira Luz: CDCUT+RINGS | suprema: seis lobos espectrais correm uma linha de 8; rastro de névoa |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 306 | aura | Pack Bond / Laço da Matilha | 130 | grupo em raio 4: dano +2%, lobos +6% | 60 s, recarga 60 s | pegadas de luz em laço |
| 307 | buff | Feral Fury / Fúria Feral | 220 | lobos +20% de dano e velocidade | 12 s, recarga 45 s | olhos dos lobos acendem |
| 308 | debuff | Hunter's Scent / Faro do Caçador | 320 | alvo marcado: os lobos o atacam primeiro; lentidão 15% | 10 s, recarga 20 s | trilha de cheiro verde sobe do alvo |
| 309 | cura | Den Rest / Repouso da Toca | 150 | cura própria 8% e dos lobos 15% | recarga 15 s | folhas giram, brilho curto |

#### Mystic / Místico

Classe inicial; papel: área (base).

Lore: Lê a trama dos elementos e puxa os fios. Ids de magia 310 a 318.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 310 | Ember Darts / Dardos de Brasa | 12 | corrente que salta | fogo | Kindling Spark x 1.00, 4 s, k x a da referência | SPLIT, REND, SHIFT:ice / SEEK, CASCADE | Ember Darts of the Torn Weave / Dardos de Brasa da Trama Rasgada: ECHO+LEECH | três dardos para até 3 alvos; brasas sobem; míssil: dardo de brasa |
| 311 | Frost Lattice / Treliça de Geada | 35 | cruz ou X | gelo | Rime Bloom x 1.00, 7 s, k x a da referência | GROUND, DELAY, SHIFT:fire / CASCADE, TWIN | Frost Lattice of the Torn Weave / Treliça de Geada da Trama Rasgada: RINGS+ECHO | cruz de raio 2 no alvo; cristais caem devagar |
| 312 | Static Orb / Orbe Estático | 75 | linha ou feixe | energia | Arcane Ripple x 1.00, 9 s, k x a da referência | PIERCE, SPLIT, SHIFT:ice / TWIN, SIPHON | Static Orb of the Torn Weave / Orbe Estático da Trama Rasgada: LINE+ECHO | orbe anda 5 sqm e fere os vizinhos a cada passo; arcos azuis; míssil: orbe lento |
| 313 | Weave Rupture / Ruptura da Trama | 150 | aviso e explosão atrasada | fogo | Falling Pyre x 0.90, 11 s, k x a da referência | ECHO, PULL, SHIFT:ice / OVERCHARGE, CASCADE | Weave Rupture of the Torn Weave / Ruptura da Trama da Trama Rasgada: RINGS+MARK | runa no chão, 1,2 s depois explode em raio 2 no elemento da última magia: fogo, gelo ou energia (linha em spell_fx_allow.csv) |
| 314 | Four Winds of the Weave / Quatro Ventos da Trama | 450 | suprema em fases | energia | Falling Pyre x 2.40, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:ice / OVERCHARGE, ASCEND:weakest | Four Winds of the Weave of the Torn Weave / Quatro Ventos da Trama da Trama Rasgada: CDCUT+RINGS | suprema: quatro ondas, fogo, gelo, energia e terra, uma após a outra nas 4 direções (linha em spell_fx_allow.csv) |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 315 | aura | Arcane Resonance / Ressonância Arcana | 90 | grupo em raio 4: +0,5% da mana máxima a cada 2 s | 60 s, recarga 60 s | glifos que giram em laço |
| 316 | buff | Arcane Surge / Surto Arcano | 45 | magias -20% de mana e +5% de dano | 12 s, recarga 45 s | fios de luz em volta do corpo |
| 317 | debuff | Elemental Unravel / Desfiar Elemental | 60 | raio 2: resistência a fogo, gelo e energia -8 pontos | 8 s, recarga 20 s | fios coloridos se soltam do alvo |
| 318 | cura | Weave Mend / Remendo da Trama | 20 | cura própria e 3% da mana | recarga 12 s | fios se fecham, brilho curto |

#### Elementalist / Elementalista

Classe avançada, ascensão de místico; papel: dano em área.

Lore: Não lê a trama: rasga. O melhor em área. Ids de magia 319 a 327.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 319 | Magma Spout / Jorro de Magma | 110 | zona no chão que pulsa | fogo | Pyre Torrent x 1.00, 4 s, k x a da referência | PULL, ECHO, SHIFT:ice / SPREAD, AFTERMATH | Magma Spout of the Torn Weave / Jorro de Magma da Trama Rasgada: PULSE+SHIELD | zona de raio 1 por 3 s; magma borbulha, brasas sobem |
| 320 | Hailstorm Spiral / Espiral de Granizo | 170 | chuva em quadrados ao acaso | gelo | Rime Bloom x 1.10, 7 s, k x a da referência | ECHO, PULL, SHIFT:fire / SPREAD, OVERCHARGE | Hailstorm Spiral of the Torn Weave / Espiral de Granizo da Trama Rasgada: PULSE+MARK | impactos de gelo em espiral até raio 3 em 1 s; granizo cai |
| 321 | Thunder Cage / Gaiola de Trovões | 260 | círculo | energia | Forked Storm x 1.00, 9 s, k x a da referência | GROUND, PULL, SHIFT:ice / CASCADE, AFTERMATH | Thunder Cage of the Torn Weave / Gaiola de Trovões da Trama Rasgada: RINGS | anel de pilares de raio 3 no alvo; quem está dentro leva pulsos; arcos entre pilares |
| 322 | Elemental Convergence / Convergência Elemental | 380 | círculo | fogo | Tempest Fan x 1.00, 11 s, k x a da referência | GROUND, PULL, SHIFT:ice / CASCADE, AFTERMATH | Elemental Convergence of the Torn Weave / Convergência Elemental da Trama Rasgada: RINGS | três projéteis se encontram no alvo e estouram em raio 2 (linha em spell_fx_allow.csv); míssil: três: fogo, gelo, energia |
| 323 | Cataclysm Rain / Chuva do Cataclismo | 700 | suprema em fases | fogo | Glacial Doom x 2.00, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:ice / OVERCHARGE, ASCEND:weakest | Cataclysm Rain of the Torn Weave / Chuva do Cataclismo da Trama Rasgada: CDCUT+RINGS | suprema: meteoros em 10 quadrados de raio 4 em 3 s; aviso, queda, cratera |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 324 | aura | Elemental Attunement / Sintonia Elemental | 130 | grupo em raio 4: dano de fogo, gelo, energia e terra +3% | 60 s, recarga 60 s | quatro pontos de cor giram em laço |
| 325 | buff | Overflow / Transbordar | 220 | magias de área +12% nos alvos além do primeiro | 10 s, recarga 45 s | corpo transborda faíscas |
| 326 | debuff | Brittle Frost / Geada Quebradiça | 320 | raio 2: lentidão 40% | 6 s, recarga 20 s | gelo cobre os pés, flocos caem |
| 327 | cura | Cinder Cocoon / Casulo de Cinzas | 150 | cura em 4 s e absorve 5% da vida | recarga 15 s | casulo de cinzas que se abre |

#### Illusionist / Ilusionista

Classe avançada, ascensão de místico; papel: cura.

Lore: Quem cura com espelhos: a melhor curandeira, e engana o inimigo. Ids de magia 328 a 336.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 328 | Mirror Needle / Agulha Espelhada | 110 | alvo único | energia | Phantom Needles x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:ice / OVERCHARGE, SEEK | Mirror Needle of the Torn Weave / Agulha Espelhada da Trama Rasgada: ECHO+MARK | uma cópia repete 50% no monstro mais perto; reflexo que brilha; míssil: agulha de vidro |
| 329 | Phantasm Swirl / Turbilhão de Fantasmas | 170 | círculo | energia | Nightburst x 1.00, 7 s, k x a da referência | GROUND, PULL, SHIFT:ice / CASCADE, AFTERMATH | Phantasm Swirl of the Torn Weave / Turbilhão de Fantasmas da Trama Rasgada: RINGS | raio 2 em volta da ilusionista; rostos de névoa giram |
| 330 | False Floor / Chão Falso | 260 | zona no chão que pulsa | morte | Tear in the Weave x 0.80, 9 s, k x a da referência | PULL, ECHO, SHIFT:ice / SPREAD, AFTERMATH | False Floor of the Torn Weave / Chão Falso da Trama Rasgada: PULSE+SHIELD | zona 3 x 3 por 3 s, fere e deixa lento; o chão vira um poço que oscila para cima |
| 331 | Kaleidoscope Ray / Raio Caleidoscópico | 380 | linha ou feixe | energia | Mirror Shards x 1.00, 11 s, k x a da referência | PIERCE, SPLIT, SHIFT:ice / TWIN, SIPHON | Kaleidoscope Ray of the Torn Weave / Raio Caleidoscópico da Trama Rasgada: LINE+ECHO | feixe de 6 que se dobra uma vez; cacos de cor |
| 332 | Hall of Endless Reflections / Salão dos Reflexos Sem Fim | 700 | suprema em fases | energia | Tear in the Weave x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:ice / OVERCHARGE, ASCEND:weakest | Hall of Endless Reflections of the Torn Weave / Salão dos Reflexos Sem Fim da Trama Rasgada: CDCUT+RINGS | suprema: seis imagens em volta do alvo golpeiam em raio 1 |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 333 | aura | Lucid Haven / Refúgio Lúcido | 130 | grupo em raio 4: cura recebida +6% | 60 s, recarga 60 s | moldura de espelho no chão em laço |
| 334 | buff | Muse's Grace / Graça da Musa | 220 | grupo em raio 4: dano +4% (mesmo tipo da Inspiring Illusion: vale a maior) | 12 s, recarga 45 s | notas de luz sobem do grupo |
| 335 | debuff | Mind Fog / Névoa Mental | 320 | raio 2: dano causado -12%; monstro comum confuso 2 s | 6 s, recarga 20 s | névoa roxa oscila para cima |
| 336 | cura | Prismatic Renewal / Renovação Prismática | 150 | cura forte: os 3 membros mais feridos em raio 6, em reflexo | recarga 8 s; Weaver's Grace vale | prisma acima de cada alvo, luz cai |

#### Thief / Ladrão

Classe inicial; papel: alvo único (base).

Lore: Das sombras dos becos: veneno e lâmina curta. Ids de magia 337 a 345.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 337 | Venom Dart / Dardo Venenoso | 12 | alvo único | terra | Shuriken Toss x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:death / OVERCHARGE, SEEK | Venom Dart of the Last Shadow / Dardo Venenoso da Última Sombra: ECHO+MARK | alcance 4, envenena; gota verde pinga; míssil: dardo verde |
| 338 | Backstab Rush / Investida Traiçoeira | 35 | corte de 3 tiles até o alvo (O1123: o personagem não sai do lugar) | físico | Gutting Slash x 1.00, 7 s, k x a da referência | PIERCE, REND, SHIFT:death / AFTERMATH, SIPHON | Backstab Rush of the Last Shadow / Investida Traiçoeira da Última Sombra: LEECH+SHIELD | golpeia o alvo e o que estiver no caminho, chance crítica maior; fumaça curta |
| 339 | Caltrop Scatter / Estrepes Espalhados | 75 | zona no chão que pulsa | físico | Razor Rain x 0.90, 9 s, k x a da referência | PULL, ECHO, SHIFT:death / SPREAD, AFTERMATH | Caltrop Scatter of the Last Shadow / Estrepes Espalhados da Última Sombra: PULSE+SHIELD | zona 3 x 3 por 4 s que fere e deixa lento; pontas de ferro brilham |
| 340 | Shadow Cut Cross / Corte Cruzado Sombrio | 150 | cruz ou X | morte | Blade Flurry x 1.00, 11 s, k x a da referência | GROUND, DELAY, SHIFT:fire / CASCADE, TWIN | Shadow Cut Cross of the Last Shadow / Corte Cruzado Sombrio da Última Sombra: RINGS+ECHO | X de raio 2 em volta do ladrão; risco de sombra que sobe |
| 341 | Thousand Cuts / Mil Cortes | 450 | suprema em fases | físico | Last Breath x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:death / OVERCHARGE, ASCEND:weakest | Thousand Cuts of the Last Shadow / Mil Cortes da Última Sombra: CDCUT+RINGS | suprema: salta entre até 6 alvos em raio 4 golpeando cada um |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 342 | aura | Cloak of the Guild / Manto da Guilda | 90 | grupo em raio 4: esquiva +3 pontos | 60 s, recarga 60 s | sombra baixa no chão em laço |
| 343 | buff | Quickhand / Mão Ligeira | 45 | velocidade de ataque +15% | 12 s, recarga 45 s | lâminas brilham rápido |
| 344 | debuff | Blinding Powder / Pó Cegante | 60 | cone 3: dano causado -12% | 6 s, recarga 20 s | nuvem de pó claro |
| 345 | cura | Bandit's Tonic / Tônico do Bandido | 20 | cura própria e tira veneno | recarga 12 s | frasco e bolhas |

#### Ninja

Classe avançada, ascensão de ladrão; papel: alvo único.

Lore: Sombra que golpeia duas vezes antes de ser vista. Ids de magia 346 a 354.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 346 | Kunai Fan / Leque de Kunai | 110 | onda ou cone | físico | Shuriken Barrage x 1.00, 4 s, k x a da referência | ECHO, GROUND, SHIFT:death / TWIN, SPREAD | Kunai Fan of the Last Shadow / Leque de Kunai da Última Sombra: LINE+SHIELD | cone de 3 de kunais; brilho de aço; míssil: kunai |
| 347 | Shadow Clone Strike / Golpe do Clone Sombrio | 170 | alvo único | morte | Shadow Step x 0.90, 7 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Shadow Clone Strike of the Last Shadow / Golpe do Clone Sombrio da Última Sombra: ECHO+MARK | um clone surge atrás do alvo e golpeia junto: 2 golpes; o clone some em fumaça |
| 348 | Smoke Serpent / Serpente de Fumaça | 260 | linha ou feixe | terra | Venom Spiral x 1.00, 9 s, k x a da referência | PIERCE, SPLIT, SHIFT:death / TWIN, SIPHON | Smoke Serpent of the Last Shadow / Serpente de Fumaça da Última Sombra: LINE+ECHO | linha de 5 em zigue-zague que envenena; fumaça verde |
| 349 | Moonless Drop / Queda Sem Lua | 380 | aviso e explosão atrasada | morte | Shuriken Tempest x 0.90, 11 s, k x a da referência | ECHO, PULL, SHIFT:fire / OVERCHARGE, CASCADE | Moonless Drop of the Last Shadow / Queda Sem Lua da Última Sombra: RINGS+MARK | salta alto, 0,6 s depois cai em raio 1; sombra cresce no chão |
| 350 | Hundred Shadows / Cem Sombras | 700 | suprema em fases | morte | Eclipse Edge x 2.60, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Hundred Shadows of the Last Shadow / Cem Sombras da Última Sombra: CDCUT+RINGS | suprema: sombras golpeiam o alvo 10 vezes em 2 s, cada golpe pode ser crítico |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 351 | aura | Silent Step / Passo Silencioso | 130 | grupo em raio 4: velocidade +5% e esquiva +2 pontos | 60 s, recarga 60 s | pegadas de sombra em laço |
| 352 | buff | Killing Intent / Intenção Assassina | 220 | dano crítico +25% | 10 s, recarga 45 s | aura escura fina |
| 353 | debuff | Shadow Bind / Amarra Sombria | 320 | alvo único: preso 1,5 s (chefe: lentidão 30%) | recarga 20 s | fitas de sombra no alvo |
| 354 | cura | Shadow Recovery / Recuperação Sombria | 150 | cura 6% + 2% por segundo por 3 s; o dobro escondido | recarga 15 s | fumaça que volta ao corpo |

#### Samurai

Classe avançada, ascensão de ladrão; papel: tanque duelista.

Lore: Duelista de uma lâmina: honra, contragolpe e guarda. Ids de magia 355 a 363.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 355 | Rising Draw / Saque Ascendente | 110 | alvo único | físico | Iaijutsu x 0.50, 4 s, k x a da referência | CHAIN, REND, SHIFT:death / OVERCHARGE, SEEK | Rising Draw of the Last Shadow / Saque Ascendente da Última Sombra: ECHO+MARK | golpe que levanta o alvo (atordoa 0,3 s); risco branco para cima |
| 356 | Crescent Moon Wave / Onda da Lua Crescente | 170 | onda ou cone | físico | Iaido Sweep x 1.00, 7 s, k x a da referência | ECHO, GROUND, SHIFT:death / TWIN, SPREAD | Crescent Moon Wave of the Last Shadow / Onda da Lua Crescente da Última Sombra: LINE+SHIELD | arco de 3 de largura e 2 de fundo; lua de luz |
| 357 | Wind Path Blade / Lâmina do Caminho do Vento | 260 | investida ou salto | energia | Crescent Cut x 1.00, 9 s, k x a da referência | PIERCE, REND, SHIFT:death / AFTERMATH, SIPHON | Wind Path Blade of the Last Shadow / Lâmina do Caminho do Vento da Última Sombra: LEECH+SHIELD | atravessa 4 sqm ferindo todos no caminho; vento e folhas |
| 358 | Falling Petal Counter / Contragolpe da Pétala | 380 | aviso e explosão atrasada | físico | Iaijutsu x 0.90, 11 s, k x a da referência | ECHO, PULL, SHIFT:death / OVERCHARGE, CASCADE | Falling Petal Counter of the Last Shadow / Contragolpe da Pétala da Última Sombra: RINGS+MARK | guarda 1,5 s: golpeado, corta em raio 1 duas vezes; sem golpe, um corte no fim; pétalas caem |
| 359 | Final Bow / Reverência Final | 700 | suprema em fases | físico | Iaijutsu x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:death / OVERCHARGE, ASCEND:weakest | Final Bow of the Last Shadow / Reverência Final da Última Sombra: CDCUT+RINGS | suprema: embainha 1 s, depois um corte enorme no alvo e numa linha de 3 atrás |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 360 | aura | Code of the Blade / Código da Lâmina | 130 | grupo em raio 4: dano recebido -4% (mesmo tipo das auras de tanque) | 60 s, recarga 60 s | círculo de traços de pincel em laço |
| 361 | buff | Unwavering Focus / Foco Inabalável | 220 | chance de aparar +15% | 12 s, recarga 45 s | lâmina brilha parada |
| 362 | debuff | Challenge of Honor / Desafio de Honra | 320 | alvo único: provocado e dano causado -10% | 8 s, recarga 20 s | selo vermelho no alvo |
| 363 | cura | Breath of Steel / Fôlego de Aço | 150 | cura 10% + 1% por segundo por 5 s | recarga 15 s | respiro branco, brilho curto |

#### Necromancer / Necromante

Classe inicial; papel: misto, servos.

Lore: Chama os mortos da cova e os põe para lutar. Ids de magia 364 a 372.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 364 | Grave Hand / Mão da Cova | 12 | aviso e explosão atrasada | morte | Bone Spear x 1.00, 4 s, k x a da referência | ECHO, PULL, SHIFT:ice / OVERCHARGE, CASCADE | Grave Hand of the Open Grave / Mão da Cova da Cova Aberta: RINGS+MARK | uma mão sobe do chão 0,4 s depois e prende 1 s; terra e névoa |
| 365 | Bone Chain / Corrente de Ossos | 35 | corrente que salta | físico | Bone Shrapnel x 1.00, 7 s, k x a da referência | SPLIT, REND, SHIFT:ice / SEEK, CASCADE | Bone Chain of the Open Grave / Corrente de Ossos da Cova Aberta: ECHO+LEECH | salta por 3 alvos; lascas de osso; míssil: osso que gira |
| 366 | Plague Pit / Poço da Peste | 75 | zona no chão que pulsa | morte | Grave Nova x 1.00, 9 s, k x a da referência | PULL, ECHO, SHIFT:ice / SPREAD, AFTERMATH | Plague Pit of the Open Grave / Poço da Peste da Cova Aberta: PULSE+SHIELD | zona de raio 1 por 4 s; a peste pinga e borbulha |
| 367 | Soul Lance / Lança de Almas | 150 | linha ou feixe | morte | Soulrend Beam x 1.00, 11 s, k x a da referência | PIERCE, SPLIT, SHIFT:ice / TWIN, SIPHON | Soul Lance of the Open Grave / Lança de Almas da Cova Aberta: LINE+ECHO | feixe de 6; rostos de almas no feixe |
| 368 | Requiem of the Hollow / Réquiem dos Vazios | 450 | suprema em fases | morte | Crypt Collapse x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:ice / OVERCHARGE, ASCEND:weakest | Requiem of the Hollow of the Open Grave / Réquiem dos Vazios da Cova Aberta: CDCUT+RINGS | suprema: raio 4, +8% por cadáver no raio (até 5); cadáveres explodem em névoa |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 369 | aura | Graveyard Chill / Frio do Cemitério | 90 | servos +6% de dano, grupo em raio 4 dano de morte +3% | 60 s, recarga 60 s | névoa baixa em laço |
| 370 | buff | Dark Pact / Pacto Sombrio | 45 | paga 10% da vida: dano de magia +10% | 15 s, recarga 45 s | sombra sobe do corpo |
| 371 | debuff | Enfeeble / Debilitar | 60 | alvo único: dano causado -15% | 10 s, recarga 20 s | correntes fracas em volta do alvo |
| 372 | cura | Corpse Feast / Banquete do Cadáver | 20 | consome um cadáver em raio 3: cura 12%, sem cadáver 6% | recarga 15 s | névoa vai do cadáver ao corpo |

#### Lich

Classe avançada, ascensão de necromante; papel: alvo único.

Lore: Morto que não morre: maldição, podridão e gelo da cova. Ids de magia 373 a 381.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 373 | Frost Wraith Bolt / Seta do Espectro Gélido | 110 | alvo único | gelo | Marrow Bolt x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Frost Wraith Bolt of the Open Grave / Seta do Espectro Gélido da Cova Aberta: ECHO+MARK | deixa lento; espectro de gelo grita e some; míssil: espectro de gelo |
| 374 | Soul Tether / Elo de Almas | 170 | corrente que salta | morte | Soul Rot x 0.80, 7 s, k x a da referência | SPLIT, REND, SHIFT:ice / SEEK, CASCADE | Soul Tether of the Open Grave / Elo de Almas da Cova Aberta: ECHO+LEECH | liga o alvo e 2 vizinhos, dano em 3 s dividido; fio de alma |
| 375 | Withering Field / Campo Definhante | 260 | zona no chão que pulsa | morte | Wraithwind x 1.00, 9 s, k x a da referência | PULL, ECHO, SHIFT:ice / SPREAD, AFTERMATH | Withering Field of the Open Grave / Campo Definhante da Cova Aberta: PULSE+SHIELD | zona 3 x 3 por 4 s; os danos contínuos passam ao vizinho quando o alvo morre; grama seca |
| 376 | Phylactery Burst / Explosão do Filactério | 380 | aviso e explosão atrasada | morte | Blightbrand x 1.00, 11 s, k x a da referência | ECHO, PULL, SHIFT:ice / OVERCHARGE, CASCADE | Phylactery Burst of the Open Grave / Explosão do Filactério da Cova Aberta: RINGS+MARK | marca 1,5 s no alvo, depois explode em raio 2; frasco que racha |
| 377 | Eternal Winter of the Grave / Inverno Eterno da Cova | 700 | suprema em fases | gelo | Soulflay Wave x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Eternal Winter of the Grave of the Open Grave / Inverno Eterno da Cova da Cova Aberta: CDCUT+RINGS | suprema: tempestade de gelo e morte em raio 4 por 3 s, 6 pulsos; neve cai, névoa sobe |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 378 | aura | Necrotic Presence / Presença Necrótica | 130 | grupo em raio 4: dano contínuo +5% | 60 s, recarga 60 s | runas negras em laço |
| 379 | buff | Soul Harvest / Colheita de Almas | 220 | cada morte dá +2% de dano de magia até 10 acúmulos | 15 s, recarga 45 s | almas pequenas entram no corpo |
| 380 | debuff | Curse of Frailty / Maldição da Fragilidade | 320 | raio 2: dano causado -10% e lentidão 20% | 8 s, recarga 20 s | caveira fraca sobre cada alvo |
| 381 | cura | Grave Restoration / Restauração Sepulcral | 150 | cura própria 12% e da sombra 20% | recarga 15 s | névoa azul fria |

#### Bone Lord / Senhor dos Ossos

Classe avançada, ascensão de necromante; papel: dano em área, servos.

Lore: Rei da legião de ossos: o exército é a arma. Ids de magia 382 a 390.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 382 | Skeletal Volley / Rajada Esquelética | 110 | alvo único | físico | Bone Spear x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:ice / OVERCHARGE, SEEK | Skeletal Volley of the Open Grave / Rajada Esquelética da Cova Aberta: ECHO+MARK | cada esqueleto lança um osso no alvo (golpe de servo); lascas; míssil: osso |
| 383 | Ossuary Wall / Muralha do Ossário | 170 | linha ou feixe | físico | Ossuary Surge x 0.90, 7 s, k x a da referência | PIERCE, SPLIT, SHIFT:ice / TWIN, SIPHON | Ossuary Wall of the Open Grave / Muralha do Ossário da Cova Aberta: LINE+ECHO | linha de espinhos de osso de 5 de largura sobe na frente; poeira de osso |
| 384 | Marrow Quake / Tremor de Medula | 260 | círculo | físico | Bone Offering x 1.00, 9 s, k x a da referência | GROUND, PULL, SHIFT:ice / CASCADE, AFTERMATH | Marrow Quake of the Open Grave / Tremor de Medula da Cova Aberta: RINGS | raio 2 em volta do golem, ou do senhor sem golem; ossos saltam |
| 385 | Legion March / Marcha da Legião | 380 | investida ou salto | morte | Crypt Collapse x 0.90, 11 s, k x a da referência | PIERCE, REND, SHIFT:ice / AFTERMATH, SIPHON | Legion March of the Open Grave / Marcha da Legião da Cova Aberta: LEECH+SHIELD | os esqueletos marcham uma linha de 6 até o alvo; pegadas de névoa |
| 386 | Throne of Bones / Trono de Ossos | 700 | suprema em fases | físico | Soulflay Wave x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:ice / OVERCHARGE, ASCEND:weakest | Throne of Bones of the Open Grave / Trono de Ossos da Cova Aberta: CDCUT+RINGS | suprema: um trono sobe; anel de espinhos de raio 3 rompe 3 vezes |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 387 | aura | Marrow Ward / Proteção de Medula | 130 | grupo em raio 4: dano físico recebido -4% | 60 s, recarga 60 s | ossos em círculo no chão em laço |
| 388 | buff | Calcify / Calcificar | 220 | servos +25% de vida e -15% de dano recebido | 15 s, recarga 45 s | ossos ficam brancos e brilham |
| 389 | debuff | Bone Cage / Jaula de Ossos | 320 | alvo único: preso 2 s (chefe: lentidão 20%) | recarga 20 s | jaula de costelas sobe |
| 390 | cura | Bone Mending / Reparo de Ossos | 150 | cura própria 8% e de cada servo 20% | recarga 15 s | lascas voltam ao lugar |

#### Monk / Monge

Classe inicial; papel: misto, corpo a corpo.

Lore: Punho de cinza: o chi queima como brasa. Ids de magia 391 a 399.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 391 | Ember Palm Strike / Golpe da Palma em Brasa | 12 | alvo único | fogo | Ashen Fist x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:energy / OVERCHARGE, SEEK | Ember Palm Strike of the Ninth Breath / Golpe da Palma em Brasa do Nono Sopro: ECHO+MARK | dá chi; palma de brasa, cinzas sobem |
| 392 | Rising Dragon Kick / Chute do Dragão Ascendente | 35 | linha ou feixe | físico | Palm Shockwave x 1.00, 7 s, k x a da referência | PIERCE, SPLIT, SHIFT:fire / TWIN, SIPHON | Rising Dragon Kick of the Ninth Breath / Chute do Dragão Ascendente do Nono Sopro: LINE+ECHO | atinge o alvo e o de trás numa linha de 2; risco que sobe |
| 393 | Mist Ring / Anel de Névoa | 75 | círculo | físico | Whirling Heel x 1.00, 9 s, k x a da referência | GROUND, PULL, SHIFT:fire / CASCADE, AFTERMATH | Mist Ring of the Ninth Breath / Anel de Névoa do Nono Sopro: RINGS | anel que cresce de raio 1 a 3 em 0,6 s; névoa branca |
| 394 | Seven Point Strike / Golpe dos Sete Pontos | 150 | alvo único | físico | Sundering Palm x 1.00, 11 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Seven Point Strike of the Ninth Breath / Golpe dos Sete Pontos do Nono Sopro: ECHO+MARK | finalizador: até 7 golpes pelo chi; sete pontos de luz no alvo |
| 395 | Ascending Ash Lotus / Lótus de Cinzas Ascendente | 450 | suprema em fases | fogo | Skysplitter Fist x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:energy / OVERCHARGE, ASCEND:weakest | Ascending Ash Lotus of the Ninth Breath / Lótus de Cinzas Ascendente do Nono Sopro: CDCUT+RINGS | suprema: lótus de cinzas de raio 3, 3 pulsos; pétalas de brasa sobem |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 396 | aura | Still Mind / Mente Serena | 90 | grupo em raio 4: esquiva +3 pontos | 60 s, recarga 60 s | círculo de tinta em laço |
| 397 | buff | Inner Fire / Fogo Interior | 45 | velocidade de ataque +12% e +1 chi a cada 4 golpes | 12 s, recarga 45 s | brasa no peito |
| 398 | debuff | Nerve Strike / Golpe Nervoso | 60 | alvo único: atordoa 1 s (chefe: dano causado -10%) | recarga 20 s | pontos de luz que piscam |
| 399 | cura | Breath of the Mountain / Sopro da Montanha | 20 | cura própria 5% + 2% por chi gasto | recarga 12 s | sopro de névoa |

#### Shadowfist / Punho Sombrio

Classe avançada, ascensão de monge; papel: alvo único.

Lore: O monge que bate no escuro: pontos de pressão e golpes que não se veem. Ids de magia 400 a 408.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 400 | Shadow Jab / Jab Sombrio | 110 | alvo único | morte | Ashen Fist x 1.10, 4 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Shadow Jab of the Ninth Breath / Jab Sombrio do Nono Sopro: ECHO+MARK | golpe rápido; punho de sombra que sobe |
| 401 | Vanishing Kick / Chute Evanescente | 170 | investida ou salto | físico | Shadow Ricochet x 1.00, 7 s, k x a da referência | PIERCE, REND, SHIFT:fire / AFTERMATH, SIPHON | Vanishing Kick of the Ninth Breath / Chute Evanescente do Nono Sopro: LEECH+SHIELD | some e chuta das costas, numa linha de 2 atrás do alvo; fumaça curta |
| 402 | Dark Meridian / Meridiano Sombrio | 260 | aviso e explosão atrasada | morte | Pressure Points x 0.90, 9 s, k x a da referência | ECHO, PULL, SHIFT:fire / OVERCHARGE, CASCADE | Dark Meridian of the Ninth Breath / Meridiano Sombrio do Nono Sopro: RINGS+MARK | marca o alvo: os 3 próximos golpes do monge detonam a marca; linhas escuras no corpo |
| 403 | Eclipse Fists / Punhos do Eclipse | 380 | onda ou cone | físico | Shadowfist Flurry x 0.90, 11 s, k x a da referência | ECHO, GROUND, SHIFT:fire / TWIN, SPREAD | Eclipse Fists of the Ninth Breath / Punhos do Eclipse do Nono Sopro: LINE+SHIELD | cone de 2, seis golpes; punhos de sombra em leque |
| 404 | Void Palm / Palma do Vazio | 700 | suprema em fases | morte | Skysplitter Fist x 2.60, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Void Palm of the Ninth Breath / Palma do Vazio do Nono Sopro: CDCUT+RINGS | suprema: o alvo implode e puxa os vizinhos em raio 1; vazio oscila para cima |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 405 | aura | Shade Discipline / Disciplina da Sombra | 130 | grupo em raio 4: chance crítica +2 pontos | 60 s, recarga 60 s | círculo escuro em laço |
| 406 | buff | Hollow Momentum / Ímpeto Oco | 220 | cada finalizador devolve 1 chi | 10 s, recarga 45 s | pontos de chi giram escuros |
| 407 | debuff | Pressure Lock / Trava de Pressão | 320 | alvo único: dano causado -12% | 8 s, recarga 20 s | pontos roxos no alvo |
| 408 | cura | Shadow Breath / Sopro Sombrio | 150 | cura 6% + 3% por chi gasto | recarga 12 s | sopro escuro |

#### Iron Sage / Sábio de Ferro

Classe avançada, ascensão de monge; papel: cura.

Lore: Segunda curandeira: o chi que bate também fecha feridas. Ids de magia 409 a 417.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 409 | Tempered Palm / Palma Temperada | 110 | alvo único | físico | Ashen Fist x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Tempered Palm of the Ninth Breath / Palma Temperada do Nono Sopro: ECHO+MARK | cura o aliado mais perto em 30% do dano; palma de aço |
| 410 | Chi Wave / Onda de Chi | 170 | onda ou cone | terra | Tidal Palm x 1.00, 7 s, k x a da referência | ECHO, GROUND, SHIFT:fire / TWIN, SPREAD | Chi Wave of the Ninth Breath / Onda de Chi do Nono Sopro: LINE+SHIELD | onda 3 x 3 que fere inimigos e cura aliados nela; onda verde |
| 411 | Mountain Stomp / Pisão da Montanha | 260 | círculo | terra | Quaking Stomp x 1.00, 9 s, k x a da referência | GROUND, PULL, SHIFT:fire / CASCADE, AFTERMATH | Mountain Stomp of the Ninth Breath / Pisão da Montanha do Nono Sopro: RINGS | raio 2, atordoa 0,3 s; pedras saltam |
| 412 | Five Element Chain / Corrente dos Cinco Elementos | 380 | corrente que salta | físico | Iron Chain x 1.00, 11 s, k x a da referência | SPLIT, REND, SHIFT:fire / SEEK, CASCADE | Five Element Chain of the Ninth Breath / Corrente dos Cinco Elementos do Nono Sopro: ECHO+LEECH | salta por 5 alvos, cada salto num elemento; elos coloridos (linha em spell_fx_allow.csv) |
| 413 | Gate of the Iron Heaven / Portão do Céu de Ferro | 700 | suprema em fases | terra | Thousand-Echo Palm x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Gate of the Iron Heaven of the Ninth Breath / Portão do Céu de Ferro do Nono Sopro: CDCUT+RINGS | suprema: raio 3 de dano e o grupo cura 10%; portão de luz se abre |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 414 | aura | Mantra of Flowing Chi / Mantra do Chi Fluente | 130 | grupo em raio 4: cura 1% da vida máxima a cada 2 s | 60 s, recarga 60 s | mantra escrito no chão em laço |
| 415 | buff | Iron Body / Corpo de Ferro | 220 | dano recebido -15% | 12 s, recarga 45 s | pele de ferro brilha |
| 416 | debuff | Sealing Palm / Palma Selante | 320 | alvo único: dano causado -15% | 8 s, recarga 20 s | selo de ferro no alvo |
| 417 | cura | Harmony of Breath / Harmonia do Sopro | 150 | cura forte do grupo em raio 5 | recarga 8 s | respiros verdes sobem de cada aliado |

#### Templar / Templário

Classe inicial; papel: tanque (base).

Lore: Guarda da Aurora de Brasa: espada, escudo e fé. Ids de magia 418 a 426.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 418 | Gleaming Strike / Golpe Reluzente | 12 | alvo único | sagrado | Radiant Smite x 1.00, 4 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Gleaming Strike of the Ember Dawn / Golpe Reluzente da Aurora de Brasa: ECHO+MARK | cura pequena própria; luz dourada sobe |
| 419 | Censer Flare / Chama do Incensário | 35 | círculo | fogo | Censer Swing x 1.00, 7 s, k x a da referência | GROUND, PULL, SHIFT:energy / CASCADE, AFTERMATH | Censer Flare of the Ember Dawn / Chama do Incensário da Aurora de Brasa: RINGS | raio 1, queima; brasas e fumaça de incenso |
| 420 | Hallowed Spear / Lança Consagrada | 75 | linha ou feixe | sagrado | Lance of Vigil x 0.90, 9 s, k x a da referência | PIERCE, SPLIT, SHIFT:fire / TWIN, SIPHON | Hallowed Spear of the Ember Dawn / Lança Consagrada da Aurora de Brasa: LINE+ECHO | linha de 4; rastro dourado; míssil: lança de luz |
| 421 | Dawn Seal / Selo da Aurora | 150 | aviso e explosão atrasada | sagrado | Consecration x 1.00, 11 s, k x a da referência | ECHO, PULL, SHIFT:fire / OVERCHARGE, CASCADE | Dawn Seal of the Ember Dawn / Selo da Aurora da Aurora de Brasa: RINGS+MARK | selo de raio 2 no chão, explode 1 s depois; sol que se abre |
| 422 | Ember Dawn Judgment / Juízo da Aurora de Brasa | 450 | suprema em fases | sagrado | Sanctum Verdict x 2.30, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Ember Dawn Judgment of the Ember Dawn / Juízo da Aurora de Brasa da Aurora de Brasa: CDCUT+RINGS | suprema: coluna de fogo sagrado no alvo e anel de raio 3 |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 423 | aura | Aura of Kindled Faith / Aura da Fé Acesa | 90 | grupo em raio 4: dano sagrado +3% e +0,5% de mana a cada 2 s (outro tipo da aura de defesa) | 60 s, recarga 60 s | chamas pequenas em anel |
| 424 | buff | Oath of the Pyre / Juramento da Pira | 45 | golpe sagrado de cada golpe de arma +25% | 15 s, recarga 45 s | arma acende |
| 425 | debuff | Brand of Penance / Marca da Penitência | 60 | raio 2: dano causado -12% | 8 s, recarga 20 s | marca dourada no chão de cada alvo |
| 426 | cura | Prayer of Dawn / Prece da Aurora | 20 | cura própria e do grupo em raio 3, média | recarga 12 s | luz cai de cima |

#### Inquisitor / Inquisidor

Classe avançada, ascensão de templário; papel: misto, área sagrada.

Lore: O que caça a heresia com fogo e sentença. Ids de magia 427 a 435.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 427 | Purging Brand / Marca Purificadora | 110 | alvo único | sagrado | Radiant Smite x 1.10, 4 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Purging Brand of the Ember Dawn / Marca Purificadora da Aurora de Brasa: ECHO+MARK | dano contínuo sagrado; marca que arde |
| 428 | Wheel of Judgement / Roda do Julgamento | 170 | linha ou feixe | sagrado | Penitent Lash x 1.00, 7 s, k x a da referência | PIERCE, SPLIT, SHIFT:fire / TWIN, SIPHON | Wheel of Judgement of the Ember Dawn / Roda do Julgamento da Aurora de Brasa: LINE+ECHO | uma roda corre 5 sqm; faíscas; míssil: roda de luz |
| 429 | Pillars of Wrath / Pilares da Ira | 260 | cruz ou X | sagrado | Zealot's Wrath x 1.00, 9 s, k x a da referência | GROUND, DELAY, SHIFT:fire / CASCADE, TWIN | Pillars of Wrath of the Ember Dawn / Pilares da Ira da Aurora de Brasa: RINGS+ECHO | cinco pilares em cruz de raio 2; luz sobe |
| 430 | Inquest Fire / Fogo da Inquisição | 380 | onda ou cone | fogo | Crusader's Sweep x 1.00, 11 s, k x a da referência | ECHO, GROUND, SHIFT:energy / TWIN, SPREAD | Inquest Fire of the Ember Dawn / Fogo da Inquisição da Aurora de Brasa: LINE+SHIELD | cone de 3 de fundo e 5 de largura; chamas douradas |
| 431 | Last Rite / Último Rito | 700 | suprema em fases | sagrado | Pyre of Absolution x 2.20, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Last Rite of the Ember Dawn / Último Rito da Aurora de Brasa: CDCUT+RINGS | suprema: raio 4, três anéis; +50% em alvo abaixo de 25% da vida |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 432 | aura | Aura of Fervor / Aura do Fervor | 130 | grupo em raio 4: dano causado +3% (mesmo tipo dos Tambores de Guerra) | 60 s, recarga 60 s | chamas brancas em laço |
| 433 | buff | Righteous Fury / Fúria Justa | 220 | dano de magia sagrada +10% | 12 s, recarga 45 s | olhos de luz |
| 434 | debuff | Heretic's Doubt / Dúvida do Herege | 320 | raio 3: dano causado -10% e lentidão 15% | 8 s, recarga 20 s | correntes douradas finas |
| 435 | cura | Purifying Light / Luz Purificadora | 150 | cura própria 8% e tira um mal do grupo em raio 3 | recarga 15 s | luz branca |

#### Sentinel / Sentinela

Classe avançada, ascensão de templário; papel: tanque e apoio.

Lore: Escudo da aurora: protege o grupo antes de si. Ids de magia 436 a 444.

| # | Magia (EN / pt-BR) | Nível | Forma | Elemento | Números: referência x k, recarga, mana | Formas I (1, 2, 3) / II (1, 2) | Desperta: nome e assinatura | Efeito e míssil |
|---|---|---|---|---|---|---|---|---|
| 436 | Aegis Slam / Golpe da Égide | 110 | alvo único | sagrado | Bulwark Slam x 0.60, 4 s, k x a da referência | CHAIN, REND, SHIFT:fire / OVERCHARGE, SEEK | Aegis Slam of the Ember Dawn / Golpe da Égide da Aurora de Brasa: ECHO+MARK | atordoa 0,5 s; escudo de luz bate |
| 437 | Bastion Ring / Anel do Bastião | 170 | círculo | sagrado | Shield Wave x 1.00, 7 s, k x a da referência | GROUND, PULL, SHIFT:fire / CASCADE, AFTERMATH | Bastion Ring of the Ember Dawn / Anel do Bastião da Aurora de Brasa: RINGS | raio 2, provoca; anel de escudos |
| 438 | Guardian's Lance / Lança do Guardião | 260 | linha ou feixe | sagrado | Rampart Quake x 1.00, 9 s, k x a da referência | PIERCE, SPLIT, SHIFT:fire / TWIN, SIPHON | Guardian's Lance of the Ember Dawn / Lança do Guardião da Aurora de Brasa: LINE+ECHO | linha de 3 que empurra; lança de luz |
| 439 | Sanctuary Quake / Tremor do Santuário | 380 | aviso e explosão atrasada | sagrado | Rampart Quake x 1.00, 11 s, k x a da referência | ECHO, PULL, SHIFT:fire / OVERCHARGE, CASCADE | Sanctuary Quake of the Ember Dawn / Tremor do Santuário da Aurora de Brasa: RINGS+MARK | raio 3, dois pulsos com 0,8 s; chão dourado racha |
| 440 | Wall of Dawn / Muralha da Aurora | 700 | suprema em fases | sagrado | Sanctum Verdict x 2.00, 45 s, 3 x a da referência | GROUND, DELAY, SHIFT:fire / OVERCHARGE, ASCEND:weakest | Wall of Dawn of the Ember Dawn / Muralha da Aurora da Aurora de Brasa: CDCUT+RINGS | suprema: muralha de luz de 7 na frente pulsa 3 vezes |

| # | Tipo | Magia (EN / pt-BR) | Nível | O que faz | Números | Arte |
|---|---|---|---|---|---|---|
| 441 | aura | Aura of the Unbroken / Aura dos Inquebrantáveis | 130 | grupo em raio 4: dano recebido -5% (mesmo tipo das auras de tanque) | 60 s, recarga 60 s | escudo dourado no chão em laço |
| 442 | buff | Sentinel's Oath / Juramento da Sentinela | 220 | devolve 15% do dano corpo a corpo recebido | 12 s, recarga 45 s | escudo com espinhos de luz |
| 443 | debuff | Judgment Chains / Correntes do Juízo | 320 | raio 2: presos 1,5 s (chefe não), depois dano causado -10% | 8 s, recarga 20 s | correntes de luz |
| 444 | cura | Guardian's Embrace / Abraço do Guardião | 150 | cura grande num aliado | recarga 15 s | asas de luz fecham no aliado |


## 9. Arte

### Volume

| Peça | Quantos | Onde |
|---|---|---|
| Efeitos de magia | cerca de 355; reserva de 448 | efeitos 9309-9756, um bloco de 64 por linha |
| Mísseis | 23 | 364-419, um bloco de 8 por linha |
| Ícones de magia | 189 x 3 folhas | `gen_all_spell_icons.py`, `spell-icons-{32x32,22x24,20x20}.png` |
| Ícones da barra de buffs | 42: aura e buff | 26 px, `game_buffbar` |
| Glifos de debuff | 21 | tira de 12 px, `gen_debuff_icons.py` |

A conta por forma: alvo único 1 efeito, corrente 2, círculo 1, zona 2 (nasce e pulsa), atraso 2 (aviso e explosão), linha, onda e investida 4 (as quatro direções, todas ou nenhuma), cruz 1, chuva 2, suprema 3, aura 2 (círculo em laço e lançamento), buff, debuff e cura 1. Cada míssil tem 3 x 3 padrões de direção.

| Linha | Ids de magia | Efeitos estimados | Bloco de efeitos | Mísseis | Bloco de mísseis |
|---|---|---|---|---|---|
| Warrior | 256-282 | 54 | 9309-9372 | 3 | 364-371 |
| Ranger | 283-309 | 49 | 9373-9436 | 7 | 372-379 |
| Mystic | 310-336 | 47 | 9437-9500 | 6 | 380-387 |
| Thief | 337-363 | 54 | 9501-9564 | 2 | 388-395 |
| Necromancer | 364-390 | 51 | 9565-9628 | 3 | 396-403 |
| Monk | 391-417 | 50 | 9629-9692 | 0 | 404-411 |
| Templar | 418-444 | 50 | 9693-9756 | 2 | 412-419 |

### Como a arte é feita

- **Desenhada por código**, como `gen_lightning_fx.py` e `gen_awakened_fx.py`: nenhum arquivo de arte lido, só a tabela e as somas no git. Um núcleo comum `client/tools/sprites/gen_new_spell_fx.py` com as formas, as partículas e as regras; uma especificação por linha em `client/tools/sprites/new_spell_fx/<linha>.py`; tabela e somas em `art_import/new_spell_fx/<linha>.csv` e `.sums`. Assim cada lote mexe só nos seus arquivos.
- **Partículas por tema**: brasa sobe; geada cai; peste e veneno pingam; morte e vazio sobem oscilando; luz sagrada cai de cima e sobe em fiapos; energia em arcos curtos; físico em pó e lascas.
- **Regras da casa**: alfa só 0, 144 ou 255; contorno seletivo; paleta curta com sombra fria e luz quente; laço fecha; efeito de uma vez termina vazio; quadros iguais juntados; quatro direções ou nenhuma; nada cortado na borda; efeito de chão no pé do corpo pela regra de O917 e O585; 100 ms por fase, 83 ms nos mísseis.
- **PixelLab** `vfx_workbench`, opcional, só para partes com figura: a mão da cova, o clone sombrio, o falcão, os lobos espectrais, o trono de ossos. Só com nossas palavras. Arte comprada ou de terceiros nunca vai a um serviço. Ver o saldo antes de gastar.
- **Barra de qualidade**, mudada pelo dono em 2026-12-22: `craft_check.py` na arte que o jogo envia, lendo todos os quadros, mais a aprovação visual do dono. `sprite_quality.py` e `style_check.py` não valem para os efeitos e mísseis das magias novas. O motivo e a lista de exceções estão em [FIGURAS_MAGIAS_F2.md](FIGURAS_MAGIAS_F2.md). O lote olha cada figura e grava um MP4 por linha numa cena de chão do par, nunca no git.

### Par novo

Um par só: o próximo depois do 120. Hoje é o 121; se outro par entrar antes, o próximo livre. O construtor `build_pair_new_spells.py` recusa um par cujo total de efeitos não seja 9308 e de mísseis não seja 363; então os blocos são reajustados.
O construtor junta os blocos em ordem de linha e enche de vazio um bloco que ainda não chegou. Um par seguinte preenche esse bloco no lugar, como já se fez em O583 e O906.
Estimativa: cerca de 20 mil registros de sprite, de 40 a 60 MB a mais no spr. O cliente entregue leva o par cifrado, O827 e O904.
Mísseis acima de 255: a regra u16 de O737; o cliente antigo recebe o míssil de um byte do elemento em `data/lib/chaos_wide_missiles.lua`.
O servidor envia a arte nova só com `chaosClientPair` no par novo: `data/lib/chaos_new_spell_fx.lua`, `client_pair.py` `PAIR_NEW_SPELLS`. Antes disso, o fallback por elemento. As magias jogam sem a arte.
**windows-assets**: subir o par precisa do OK do dono.

## 10. Plano de implementação em lotes

| Lote | O que faz | Depende de | Agentes |
|---|---|---|---|
| 0. Fundação | seção 10.1 | nada | 1 |
| 1. Guerreiro, Colosso, Berserker | 27 magias, arte do bloco | 0 | 1 ou 2 |
| 2. Patrulheiro, Olho Mortal, Mestre das Feras | 27 | 0 | 1 ou 2 |
| 3. Místico, Elementalista, Ilusionista | 27 | 0 | 1 ou 2 |
| 4. Ladrão, Ninja, Samurai | 27 | 0 | 1 ou 2 |
| 5. Necromante, Lich, Senhor dos Ossos | 27 | 0 | 1 ou 2 |
| 6. Monge, Punho Sombrio, Sábio de Ferro | 27 | 0 | 1 ou 2 |
| 7. Templário, Inquisidor, Sentinela | 27 | 0 | 1 ou 2 |
| 8. Integração e equilíbrio | seção 10.3 | 1 a 7 | 1 |
| 9. Teste ao vivo e vídeo | seção 11 | 8 | 1 |

Os lotes 1 a 7 rodam em paralelo. Com 2 agentes por lote: um faz a inicial e a avançada A, outro a avançada B e a arte. São 14.

### 10.1 Lote 0, fundação

- `chaos-ctl.sh widespellids-status` e `widespellids-on`, botão no app de admin em Comandos > Ações rápidas > Sistema (VPS) > cartão Ids largos de magia, linha em docs/ADMIN_APP.md "Onde fica cada comando (O765)", teste em `chaos_ctl_test.py`. O APK instalado precisa de release nova: Config > Atualização do app.
- O teste do cliente com id acima de 255: o ícone de recarga certo.
- `spell_ids_test.lua` aceita 256-444 só com a chave ligada na instalação.
- `MAX_SPELLS` 42, a regra nova de `check_attack_counts.py`, degraus fixos em `rotation_sim.py`.
- Os ajudantes de forma em `_attackkit.lua`, com teste num motor falso.
- `class_auras_core.lua` saído de `templar_aura_core.lua`, os tipos de aura, o teto de debuff, as linhas de registro em `chaos_buffs.lua`.
- O núcleo de arte `gen_new_spell_fx.py`, o arquivo de ids, a porta `chaos_new_spell_fx.lua`, os blocos reservados.
- Marcadores por linha em `spells_chaos.xml`, comentário vazio, para os lotes não se pisarem.
- O formato da lista de `test_spelltour` para 21 classes e o esqueleto do teste de bot `new_spells`.

**Estado do lote 0 (2026-12-11): feito em código e testes, sem nenhuma magia nova.** O que existe e onde:

- Blocos, níveis e degraus: `server/data/scripts/chaos/new_spells_config.lua` (`ChaosNewSpells`) e `server/tools/new_spells.py` (`--check`). Cada lote grava as suas linhas em `new_spells_<linha>_config.lua` com `ChaosNewSpells.register{...}`, uma linha por magia começando com `["chave"] = {id = N,`.
- Ids largos: `chaos-ctl.sh widespellids-status`, `widespellids-on [restart]`, `widespellids-off [restart]`; app de admin em Comandos > Ações rápidas > Sistema (VPS) > Ids largos de magia; app do PC em VPS e manutenção > Ids largos de magia. A chave segue desligada. Precisa de APK novo: Config > Atualização do app.
- `spell_ids_test.lua` aceita acima de 255 só dentro dos blocos. Na instalação, `register_spells.py` deixa a linha do bloco comentada enquanto `chaosWideSpellIds` estiver desligada.
- O ícone de recarga com id acima de 255 está coberto pela lógica do cliente (`spellfix_test.lua`, magia sintética 300). Num cliente de verdade ainda não foi visto.
- Regras do CI: `check_attack_counts.py` (18 / 23 / Mestre das Feras 24 por bloco presente, `--complete`), `MAX_SPELLS` 42, `rotation_sim.py --ladder` com os degraus fixos.
- Formas de dano: `spell_shapes_core.lua` (chain, zone, delayed, cross, rain, dash, bend, phased), ligadas em `_attackkit.lua`; `tests/spell_shapes_test.lua`.
- Auras e teto de debuff: `class_auras_core.lua` e `new_spells_effects.lua`; linhas `ns_<chave>` em `chaos_buffs.lua`; `tests/class_auras_test.lua`, `tests/new_spells_test.lua`.
- Arte: `client/tools/sprites/gen_new_spell_fx.py`, especificações vazias em `new_spell_fx/<linha>.py`, `build_pair_new_spells.py`, a porta `data/lib/chaos_new_spell_fx.lua` (campos `nsfx`, `nsshot`, `nswarn` da magia); par 121 em `client_pair.PAIR_NEW_SPELLS`.
- Marcadores por linha no fim de `spells_chaos.xml`; `test_spelltour` com `CHAOS_SPELLTOUR_MODE=new`; teste de bot `new_spells` (SKIP até as magias entrarem).

### 10.2 Cada lote de linha

1. As 27 linhas em `spells_chaos.xml` no seu marcador; scripts em `data/spells/chaos/<classe>/`; números em `new_spells_<linha>_config.lua`.
2. Palavras novas sem repetir, no padrão de `spell_words.csv`.
3. Formas: 5 linhas por ataque, 4 por cura em `forms.csv`; despertar em `awakened.csv` e `awakened_names.csv`; `kindOverride`.
4. Cliente: `gen_spell_data.py`, textos pt-BR em `pt_br.lua`, áreas do livro em `spellbook_areas_config.lua`, ícones.
5. Arte do seu bloco: especificação, tabela, somas, ids, tags em `spell_fx_elements.csv`, MP4 de prévia.
6. Testes, seção 11.

Arquivos gerados que todos tocam, como `spelldata.lua`, `forms_data.lua`, `awakened_data.lua` e `rotation_named.csv`: o lote gera o seu; na junção o lote 8 gera de novo.

### 10.3 Lote 8, integração

Junta os 7 lotes; gera de novo os arquivos gerados; ajusta os fatores por classe até o neutro; roda todos os modelos com `--check` e `--today`; escada; `rotation_sim.py --write` duas vezes; Codex, wiki, guia e "Como funciona"; docs: docs/CLASSES.md, server/README.md, server/data/spells/README.md, client/MANIFEST.md, ROADMAP.md. Constrói o par e pede ao dono o OK do windows-assets.

## 11. Testes

**Por lote, unidade**: cada núcleo novo nos dois interpretadores, `luajit` e `lua5.3`, num motor falso; `spell_inputs_test.lua` lança as 27; `supports_test.lua` um caso por forma nova; `spell_forms_test.lua`; `healing_rules_test.lua` para a cura; `buffs_test.lua` e `debuff_icons_test.lua` para aura, buff e debuff; os testes do cliente no laço do cliente.
**Por lote, checagens**: `check_attack_counts.py`, `check_spell_icons.py`, `check_rotation_kit.py`, `check_spell_forms.py`, `check_spell_fx.py`, `check_class_access.py`, `check_locales.py`, `gen_awakened.py --check`, `check_names.py`, a checagem da arte do bloco.
**Sonda de efeitos**: `check_spell_fx.py` lança cada magia nova em `tools/ci/spell_fx_probe.lua`, com e sem cada Forma, no par antigo e no novo: só efeitos do elemento da magia.
**Modelos, lote 8**: `class_dps_model.py`, `rotation_sim.py --spells --variants --rites`, `survival_model.py`, `pvp_model.py`, `spell_upgrade_model.py`, `spell_mastery_model.py`, `card_set_model.py`, `keystone_model.py`, `pack_model.py`, `boss_model.py`, `boss_length_model.py`, `tower_model.py`, `guardian_model.py`, `descent_model.py`, `progression_model.lua`: `--check` e `--today`.
**Figuras**: o agente olha cada efeito, quadro a quadro, nas quatro direções e no chão do par, antes de mostrar.
**Bot ao vivo, lote 9**: servidor `--serve-only`, modo de teste fechado. Novo teste `new_spells` em `tester_checks.py`: um testador de cada classe no nível certo lança cada magia nova pelas palavras em monstros e no boneco de treino. Confere: a magia aceita, o pacote de recarga com o id de 16 bits, o golpe com o contexto do id, a cura, a linha da barra de buffs, o ícone de debuff do opcode 185, a aura no grupo. Linha no guia de `tester_guided.py`. O `spell_support` de hoje já cobre aura, buff, debuff e cura pelas palavras.
**Vídeo**: `spells-video.yml` com `tools/ci/spells_video.sh` e o módulo `test_spelltour`. Um personagem de vitrine por classe, 21; cada um mostra as 9 magias, as Formas A e B e a desperta, com legenda pt-BR. Um MP4 por classe e um corte geral para o dono.

## 12. Decisões do dono

1. **Ligar os ids largos** no servidor, `chaosWideSpellIds`, depois do teste do cliente do lote 0. Sem isso, só cabem 8 magias.
2. **Neutro em poder**, recomendado, ou um ganho de até +3% por classe.
3. **Subir o par novo** ao windows-assets no fim do lote 8.
4. **Teto de 42 magias**: o Senhor dos Ossos fica com 41. O livro de magias e a barra de ações aguentam; confirmar.
5. **PixelLab** para as partes com figura: gastar créditos, opcional.
6. **Nomes**: revisar a lista da seção 8.

## 13. Riscos

- Muitas magias por classe: o livro, a barra e o ajudante. A rotação continua de 5 mais os extras; o ajudante usa os presets refeitos.
- Os ataques de nível 12 e 35 mudam o começo do jogo. O fator neutro vale também no nível 100, e `progression_model.lua` segura o ritmo.
- O volume de arte: 448 efeitos. O par aceita blocos vazios, então a arte pode chegar em partes.
- Duas tarefas em paralelo, O980 e O981, podem tomar o par 121: o construtor recusa e os blocos se ajustam.
