# Atlas do endgame, moedas e trilhas de recompensa (O871)

Decisão do dono, 2026-12-05: o endgame tem laços paralelos demais, moedas demais e trilhas de recompensa demais.
Objetivo:

1. Um atlas só, em árvore, que junta Fendas, Pedras-Guia e a Descida das Brasas.
2. Menos moedas: duas ou três, no lugar de Fichas de Conquista, Velas, Selos, Orbe do Vazio, Fragmentos Rúnicos,
   fragmentos de Presságio, Marcas do Pacto e as outras.
3. A trilha grátis do passe de temporada ganha de 3 a 4 cosméticos.

Este documento tem quatro partes: o que existe hoje (seção 1), o desenho alvo (seções 2 a 5), riscos (seção 6) e
fases (seção 7). A seção 8 diz o que a fase 1 já fez no código; a seção 9, a fase 2.

A inspiração é o atlas de um ARPG de topo: um mapa de regiões ligado a uma árvore de pontos, onde cada primeira
conquista vale um ponto. Os nomes, as regras e os números abaixo são nossos.

---

## 1. O que existe hoje

### 1.1 Laços do endgame

| Laço | Arquivos | Nível | O que paga |
|---|---|---|---|
| Fendas (Rifts), tiers 1-15 | `server/data/scripts/chaos/rift.lua`, `rift_core.lua`, `rift_config.lua` | 100+ | baú com orbes, ouro, chave do tier seguinte, fragmentos de Presságio, Fichas de Conquista (`rift_clear`) |
| Guardiões de Presságio e Presságios Ascendidos | `rift_config.lua` `omen`, `conquest.lua` (chaves e fragmentos Ascendidos) | 600+ | chaves de Presságio, fragmentos e relíquias Ascendidas, Fichas |
| Fenda Maior (Greater Rift) | `rift_config.lua` `greater`, `greater_ladder.lua` | 1500+ | escada por tier, Selos de Fenda (despertar de magias) |
| Atlas das Fendas | `atlas.lua`, `atlas_core.lua`, `atlas_config.lua` | 100+ | 96 pontos de primeiras conquistas (tema x tier, sem morte, rápido, Presságio); árvore com 4 ramos |
| Pedras-Guia, tiers I-XV | `waystone_tiers.lua`, `waystone_tiers_config.lua`, `waystone_mods*.lua` | 1100+ | mapas de três faixas, chefe de mapa, pontos do Atlas das Pedras-Guia |
| Pedras-Guia do endgame, tiers XVI-XXV | `waystone_endgame.lua`, `waystone_endgame_config.lua` | 2500 | chefes de faixa, Orbe do Vazio (pedra corrompida), Selos de Pedra-Guia |
| Atlas das Pedras-Guia | `waystone_atlas.lua`, `waystone_atlas_core.lua`, `waystone_atlas_config.lua` | 1100+ | 75 pontos de primeiras conquistas; árvore própria de 108 de custo |
| Descida das Brasas | `descent.lua`, `descent_core.lua`, `descent_config.lua` | 100+ | brasas da corrida (moeda que só vale dentro da corrida), Fichas (`descent_clear`, `boss_descent`) |
| Torre Infinita | `infinitytower*.lua`, `infinitytower_balance_config.lua` | 100+ | recompensas por andar, Fichas (`boss_tower`) |
| Chefes de bolso | `pocketboss.lua`, `pocketboss_config.lua` | 150+ | cargas diárias, Fichas (`pocket_boss`), pontos de chefe |
| Chefes do Pináculo | `pinnacle.lua`, `pinnacle_config.lua` | 1800+ | conjunto de 4 fragmentos por chefe; único exclusivo, Fichas, Selos do Pináculo |
| Provações (Trials) | `trials.lua`, `trials_config.lua` | árvore | nós da árvore; Fichas de Provação para trocar um nó |
| Sepulcro de Cinzas (raide) | `raid.lua`, `raid_config.lua` | 120+ | ouro, orbes, únicos da raide, Marcas do Sepulcro |

São quatro laços de mapa (Fendas, Pedras-Guia baixas, Pedras-Guia altas, Descida), dois laços de andar (Torre,
Fenda Maior), dois de chefe (bolso, Pináculo) e dois atlas que não se falam.

### 1.2 Moedas

| Moeda | Escopo | Onde fica | Como se ganha | O que compra |
|---|---|---|---|---|
| Ouro | personagem e banco | motor | tudo | quase tudo |
| Fichas de Conquista | personagem, tabela `chaos_conquest` | `conquest.lua`, `conquest_config.lua` | todo chefe, toda conquista de conteúdo, metas, salvamento de únicos | qualquer único ou peça de conjunto já vista (Iselde Varrow), chaves de Presságio, fragmentos Ascendidos, refino de raridade |
| Velas (Candlemarks) | conta, tabela `chaos_candlemarks` | `candlemarks.lua`, `candlemarks_config.lua` | 1 a cada 30 minutos online, até 2 personagens por IP | loja de Osric: cargas de chefe de bolso, orbes comuns, gemas, suprimentos, cosméticos |
| Marcas do Pacto | conta, tabela `chaos_pact_marks` | `pact.lua`, `pact_config.lua` | 5 por dia com o Pacto ativo (pago) | só cosméticos da prateleira do Pacto |
| Marcas do Sepulcro | personagem, `chaos_raid_players.marks` | `raid.lua`, `raid_config.lua` | 20 por chefe da raide, 45 pelo chefe final | vendedor da raide: equipamento fixo de nível 130, pacotes de orbes semanais |
| Fichas de Provação | personagem, storage 7101760 | `trials.lua`, `trials_config.lua` | 1 por provação repetida, no máximo 10 | trocar um nó da árvore de Provações |
| Selos (Pedra-Guia, Fenda, Pináculo) | personagem, 3 storages | `spell_awakening.lua`, `spell_awakening_config.lua` | tiers XVI+, Fenda Maior 16+, Pináculo | despertar de magias, 3 slots |
| Honra | personagem | `battleground.lua`, `battleground_config.lua` | partidas de campo de batalha | vendedor PvP: cosméticos |
| Brasas das Marchas | personagem, carregadas e guardadas | `pvpzone.lua`, `pvpzone_config.lua` | zona PvP aberta | vendedor das Marchas: cosméticos |
| Fichas de Natal e moedas de NPC | item | eventos, NPCs da base | eventos | lojas do evento |

Itens que funcionam como moeda:

| Item | Onde | Uso |
|---|---|---|
| Orbe do Vazio (32260) | `waystone_endgame_config.lua`, `waystone_mods*.lua` | corromper uma Pedra-Guia |
| Fragmento Rúnico (32051) | `salvage_config.lua`, `factions_config.lua` | sai do salvamento; vira orbe; moeda das facções |
| Fragmentos de Presságio | `rift_core.lua`, `rift_config.lua` `omen` | juntar uma chave de Presságio |
| Fragmentos do Pináculo, 4 tipos por chefe | `pinnacle_config.lua` | conjunto abre a arena |
| Fragmentos, relíquias e sigilos Ascendidos | `conquest_config.lua` `cinder`, `uber.lua` | a corrente do Coração de Cinzas |
| Fichas de roleta | `boss_roulette_config.lua`, `roulette_*_config.lua` | um giro |

### 1.3 Trilhas de recompensa

| Trilha | Arquivos | Escopo | Ritmo |
|---|---|---|---|
| Passe de temporada | `seasonpass.lua`, `seasonpass_core.lua`, `seasonpass_config.lua` | conta | 50 tiers por temporada, trilha grátis e premium, desafios diários e semanais |
| Jornada da temporada | `season_journey.lua`, `season_journey_config.lua` | personagem de temporada | capítulos, uma vez |
| Trilha da temporada | `season_config.lua` `track` | conta | marcos para sempre |
| Quadro de recompensas (bounty) | `bounty.lua`, `bounty_config.lua` | personagem | contratos diários |
| Recompensa diária | `daily.lua`, `daily_config.lua` | conta | sequência de logins e marcos |
| Ember Cache e Centelha Diária | `embercache.lua`, `embercache_config.lua` | personagem | 3 marcos por semana, uma centelha por dia |
| Desafio Semanal | `weekly_challenge.lua`, `weekly_challenge_config.lua` | ranking | top 3 por classe |
| Marcos de nível | `milestones.lua`, `milestones_config.lua` | personagem | um a cada 100 níveis de 800 a 2200 |

O jogador hoje olha sete barras de progresso diferentes por semana. Três delas, o passe, o Ember Cache e o quadro
de recompensas, pagam pela mesma coisa: jogar uma hora.

---

## 2. Desenho alvo: o Atlas das Brasas

### 2.1 Forma

Um mapa só, com um centro e cinco regiões em anel. Cada região tem uma mecânica fixa:

| Região | Mecânica | O que era |
|---|---|---|
| Fendas | mapa gerado com tempo, guardião no fim | Fendas tiers 1-15 e Guardiões de Presságio |
| Escada das Pedras-Guia | escada de tiers I a XXV, uma pedra por degrau | Pedras-Guia baixas e altas |
| Descida | corrida de salas com bênçãos e maldições | Descida das Brasas |
| Torre | um andar por vez, cada um mais forte | Torre Infinita |
| Bolsões | chefe particular com carga | Chefes de bolso |

Cada região é uma fileira de sítios, do raso ao fundo. Um sítio é uma combinação de região e degrau: "Fenda tier 7",
"Pedra-Guia XII", "Descida, profundidade 8", "Torre, andar 60", "Bolsão de um chefe de mundo". Os sítios da mesma
profundidade de regiões vizinhas se ligam por pontes. Uma ponte pede a primeira conquista de um dos dois lados.

### 2.2 Pontos do atlas

- Toda primeira conquista de um sítio dá 1 ponto. Sem morte e dentro do tempo rápido dão mais 1 cada, como hoje nas
  Fendas.
- As grades de hoje viram sítios: os 96 pontos do Atlas das Fendas e os 75 do Atlas das Pedras-Guia ficam onde estão.
  A Descida, a Torre e os Bolsões ganham as próprias grades, com cerca de 40 pontos cada.
- O total fica perto de 290 pontos. A árvore custa cerca de 360, então ninguém completa tudo e escolher importa.

### 2.3 A árvore passiva

Uma árvore só, no lugar das duas de hoje.

- O centro tem nós gerais: mais monstros, mais elites, mais tempo, mais chance de chave.
- Cada região tem um ramo com nós que só valem nela: densidade da Fenda, modificadores da Pedra-Guia, bênçãos da
  Descida, ritmo da Torre, cargas do Bolsão.
- Entre dois ramos vizinhos há um nó de junção que vale nas duas regiões.
- Cada ramo tem dois nós-chave de troca. Um nó-chave ativo por vez, como hoje.
- Os tetos dos efeitos somados continuam no config, um por efeito, para o atlas não sair da economia.
- Alocar é grátis. Devolver um nó custa ouro ou um orbe, como hoje.

### 2.4 Fenda Maior e chaves do Pináculo

- A Fenda Maior sai do fundo da região das Fendas: abre com o tier 15 selado e um Guardião de Presságio morto.
  A escada dela continua a mesma.
- Cada chefe do Pináculo fica numa junção entre duas regiões. Os quatro fragmentos dele caem só nos sítios fundos
  dessas duas regiões. Quem foca uma junção na árvore escolhe qual chefe persegue.
- As chaves de Presságio caem dos sítios fundos das Fendas no lugar dos fragmentos de Presságio.

### 2.5 Migração dos atlas

As conquistas já ganhas ficam guardadas por sítio. Na primeira vez que a árvore nova abre, os pontos são contados
das conquistas e todos os nós voltam de graça. O jogador aloca de novo sem custo.

---

## 3. Moedas: tabela de fusão

### 3.1 Alvo: três moedas

| Moeda alvo | Escopo | Papel |
|---|---|---|
| Ouro | personagem e banco | o dia a dia: suprimentos, reparos, taxas, mercado |
| Fichas de Conquista | personagem | a moeda ganha jogando: tudo o que hoje tem vendedor próprio |
| Marcas do Pacto | conta | moeda paga, só cosméticos (fica com o trabalho da loja, O868) |

Os Selos deixam de ser moeda e viram progresso do despertar (seção 3.3). Os itens da seção 1.2 deixam de ser moeda
e viram material ou chave (seção 3.4).

### 3.2 Fusões e taxas

| Moeda antiga | Vira | Taxa | Por quê | Fase |
|---|---|---|---|---|
| Marcas do Sepulcro | Fichas de Conquista | 1 Marca = 1 Ficha | um chefe da raide paga 20 Marcas e 15 Fichas: o esforço é igual; os preços do vendedor ficam os mesmos números | 1 (feito) |
| Fichas de Provação | Fichas de Conquista | 1 Ficha de Provação = 10 Fichas | uma repetição paga 6 Fichas (`boss_trial`) e 1 Ficha de Provação; 10 é cerca de uma repetição e meia | 2 (feito) |
| Velas | Fichas de Conquista | 1 Vela = 2 Fichas | uma Vela é meia hora online, até parado; 2 Fichas fica bem abaixo de meia hora jogando (uma Fenda paga de 4 a 12 em 10 minutos); os preços de Osric vezes 2 | 2 (feito, dono 2026-12-09) |
| Honra | Fichas de Conquista | 20 Honra = 1 Ficha | o vendedor PvP vende cosméticos de 3000 Honra: 150 Fichas | 4 (feito, dono 2026-12-09, seção 11.1) |
| Brasas das Marchas | ficam como moeda da corrida | nenhuma | elas caem quando o jogador morre: são o risco da zona, não uma moeda de loja; o vendedor passa a cobrar em Fichas | 4 (feito, dono 2026-12-09, seção 11.2) |
| Selos x 3 | um contador de Selo | soma | ver 3.3 e 9.3: custos 92 / 156 / 229, as horas de hoje | 2 (feito, dono 2026-12-09) |
| Marcas do Pacto | ficam | nenhuma | pagas; fora deste trabalho | nenhuma |

O que cada moeda alvo compra no fim:

- Fichas de Conquista: únicos e peças de conjunto já vistas, chaves de Presságio, fragmentos Ascendidos, refino de
  raridade, o estoque semanal do vendedor da raide (fase 1), as trocas de nó da Provação (fase 2), a loja de Osric
  (fase 2), os cosméticos PvP e o vendedor das Marchas (fase 4), as receitas das facções (fase 4).
- Ouro: o que já compra hoje, mais a devolução de nós do atlas.
- Marcas do Pacto: a prateleira do Pacto.

### 3.3 Selos

Hoje são três contadores (Pedra-Guia, Fenda, Pináculo) e cada slot de despertar pede uma mistura dos três. Na fase 2
viram um contador de Selo só:

- Cada slot custa a soma do que custa hoje.
- As fontes ficam as mesmas: tiers XVI+, Fenda Maior 16+, Pináculo.
- A migração soma os três storages no novo, uma vez, no login.
- `spell_upgrade_model.py --awakening` passa a ler uma taxa só: a soma das três taxas por hora.

### 3.4 Itens que eram moeda

| Item | Destino | Fase |
|---|---|---|
| Fragmentos de Presságio | a chave de Presságio cai inteira nos sítios fundos das Fendas | 3 |
| Fragmentos do Pináculo | caem nas junções da árvore (2.4); continuam 4 por chefe | 3 |
| Orbe do Vazio | fica como orbe de criação: corrompe uma pedra; não é moeda | nenhuma |
| Fragmento Rúnico | fica como material do salvamento; as facções passam a vender por Fichas | 4 (feito, seção 11.3) |
| Fragmentos, relíquias e sigilos Ascendidos | ficam: são a corrente do Coração de Cinzas; já se compram por Fichas | nenhuma |
| Fichas de roleta | ficam: um giro por ficha, fora da economia de endgame | nenhuma |

### 3.5 Migração dos saldos

Toda migração é uma vez só, idempotente e registrada:

- Uma tabela `chaos_currency_migration` guarda por personagem e por tipo o saldo antigo, o valor novo e um estado
  (0 anotado, 1 creditado, 2 antigo zerado).
- Cada passo é uma única instrução SQL que só toca linhas no estado anterior. Uma queda no meio para num estado
  conhecido e o próximo início do servidor continua dali, sem pagar duas vezes.
- A chave da tabela (personagem, tipo) impede uma segunda migração do mesmo tipo.
- Saldos por conta (Velas) vão para o personagem de nível mais alto da conta.

---

## 4. Trilhas de recompensa: fusão

| Trilha | Destino | Fase |
|---|---|---|
| Passe de temporada | fica: é a trilha da temporada, para todos | nenhuma |
| Trilha grátis do passe | ganha 4 cosméticos (seção 5) | 1 (feito) |
| Ember Cache e Centelha | entra no passe: a Centelha e os marcos dão XP do passe, o passe paga o mesmo ouro e os mesmos orbes | 2 (feito, dono 2026-12-09, seção 9.4) |
| Quadro de recompensas | fica como atividade; já dá XP do passe e Fichas | nenhuma |
| Recompensa diária | fica: é login, não endgame; os marcos cosméticos continuam | nenhuma |
| Jornada da temporada | fica como aba de capítulos dentro da janela do passe; só para personagens de temporada | 2 (já existia: seção 9) |
| Trilha da temporada (`season_config.lua` `track`) | entra na trilha grátis do passe como marcos | 4 (feito, seção 11.4) |
| Desafio Semanal | fica: é ranking | nenhuma |
| Marcos de nível | ficam: são nivelamento | nenhuma |

Resultado: no endgame o jogador acompanha o atlas, o passe e o saldo de Fichas. O resto é atividade que alimenta
esses três.

---

## 5. Cosméticos da trilha grátis

Quatro cosméticos novos, todos da temporada 1 (Temporada das Cinzas), ganhos só por jogar. Nenhum é vendido na loja
nem dado por outro sistema. Cada um fica na conta para sempre.

| Tier grátis | Cosmético | Tipo | Antes no tier |
|---|---|---|---|
| 10 | Rótulos da Trilha de Cinzas | rótulo de saque (cor de fundo nova) | 1 moeda de cristal |
| 25 | Brasa do Andarilho | cor do nome no chat | 2 moedas de cristal |
| 35 | Título: Juramentado das Brasas | título | 3 moedas de cristal |
| 45 | Título: Peregrino das Cinzas | título | 3 moedas de cristal |

Com os títulos do tier 15 (Ashwalker) e 50 (Ashbound), a trilha grátis tem seis cosméticos. A trilha perde 9 moedas
de cristal na temporada, muito pouco perto do resto do ouro dela.

O rótulo e a cor do chat são entradas novas de `cosmetics_config.lua` com a fonte `season`. O passe dá a recompensa
nova `cosmetic`, que chama `ChaosCosmetics.grant` como a coleção já faz.

---

## 6. Riscos

| Risco | Cuidado |
|---|---|
| Fichas de outras fontes compram o estoque da raide | o vendedor tem limite semanal por oferta; o máximo é cerca de 480 Fichas de orbes por semana |
| Pagar duas vezes numa migração | estados por linha e uma instrução por passo (3.5); testado com queda depois de cada passo |
| Teto diário das Fichas segura as Marcas da raide | fonte nova `raid_marks` com teto de 125 por dia, o que uma raide inteira paga |
| Jogadores com Marcas guardadas | migradas 1 para 1 no início do servidor; o log da Conquista mostra a linha `migrate_raid` |
| Saldo por conta (Velas) não tem personagem | vai para o de nível mais alto; o dono confirma antes da fase 2 |
| A árvore nova muda o poder dos mapas | tetos somados no config, um por efeito; os modelos de Fenda, Pedra-Guia e Descida leem os tetos |
| Dois sistemas mexendo na mesma loja | a loja de moedas (O868), o saque (O869) e as tabelas de queda (O867) ficam fora deste trabalho |
| Textos novos sem pt-BR | `check_locales.py` no CI |

---

## 7. Fases

| Fase | Conteúdo | Estado |
|---|---|---|
| 1 | Este documento. Trilha grátis com 4 cosméticos. Marcas do Sepulcro viram Fichas de Conquista, com migração. | feito |
| 2 | Fichas de Provação e Velas viram Fichas. Selos viram um contador. Ember Cache entra no passe. Jornada vira aba do passe. | feito (seção 9; dono 2026-12-09) |
| 3 | Atlas das Brasas: modelo de dados único, migração das duas árvores, regiões da Descida, Torre e Bolsões, janela nova no cliente, Fenda Maior e Pináculo nas junções, chaves de Presságio inteiras. | em parte (seção 10): árvore, pontos, janela e nós-chave de junção no código, desligado |
| 4 | Decisão do dono sobre Honra e Brasas das Marchas. Facções vendem por Fichas. Trilha da temporada dentro do passe. | feito (seção 11; dono 2026-12-09, "faça o recomendado") |

---

## 8. O que a fase 1 fez no código

- `server/data/scripts/chaos/currency_merge_config.lua` e `currency_merge_core.lua`: a tabela de fusão, as taxas e
  os passos da migração. Hoje só a linha das Marcas do Sepulcro está ligada.
- `server/data/scripts/chaos/currency_merge.lua`: roda a migração no início do servidor.
- `raid.lua`: a raide paga Fichas de Conquista (fonte `raid_marks`) no lugar de Marcas; o vendedor cobra em Fichas.
- `conquest.lua`: `ChaosConquest.spend` e a fonte `raid_marks`.
- `seasonpass_config.lua`, `seasonpass_core.lua`, `seasonpass.lua`: a recompensa `cosmetic` e os 4 cosméticos grátis.
- `cosmetics_config.lua`, `cosmetics_core.lua`: a fonte `season`.
- Testes: `server/tests/currency_merge_test.lua`, `seasonpass_test.lua`, `raid_test.lua`, `cosmetics_test.lua`.
- `server/README.md` "Endgame atlas and currencies (O871)".

No jogo a moeda continua com o nome "Conquest Tokens" também em pt-BR, como os textos que já existem; este
documento chama de Fichas de Conquista.

---

## 9. Fase 2: o que foi feito e o que espera

### 9.1 Feito: Fichas de Provação viram Fichas de Conquista

- `currency_merge_config.lua`: a linha `trial_tokens` está ligada, fase 2, taxa 10. O saldo antigo é o storage
  7101760 de cada personagem.
- `currency_merge_core.lua`: `M.source` lê três formas de saldo antigo. Coluna por personagem (as Marcas), storage de
  personagem (as Fichas de Provação) e coluna por conta (as Velas, ainda desligadas). Os passos da migração são os
  mesmos da fase 1: uma instrução por passo, estados por linha, seguro contra queda. O log da Conquista mostra a linha
  `migrate_trial`.
- `trials.lua`: com a fusão ligada, trocar um nó ou abrir mão de um par custa 10 Fichas e o ouro de antes. Se o gasto
  falha depois do ouro, o ouro volta ao banco. Uma repetição paga 10 Fichas pela fonte nova `trial_tokens` da
  Conquista: no máximo 50 por dia, as 5 repetições pagas da semana; sem bônus de retorno. O limite de 10 guardadas
  some, e o teto diário fica no lugar dele.
- Cliente `game_passivetree/trialsmath.lua`: com `currency = "conquest"` no estado, a janela fala em Conquest Tokens,
  com os textos em pt-BR.
- `/trial tokens` e a ação do painel `trials_tokens` respondem que as fichas agora são Fichas de Conquista.
- Testes: `currency_merge_test.lua` (as três formas, queda depois de cada passo nas duas fusões ligadas),
  `trials_test.lua`, `trials_flow_test.lua`, cliente `trialsmath_test.lua`.

### 9.2 Feito: Velas viram Fichas de Conquista (dono 2026-12-09, "Aprovo Candlemarks")

- `currency_merge_config.lua`: a linha `candlemarks` está ligada, fase 2, taxa 2. A migração de início leva o saldo de
  cada conta (`chaos_candlemarks_accounts`) para o personagem de nível mais alto dela que não está sendo apagado, com
  os mesmos passos seguros contra queda; o log da Conquista mostra `migrate_candle`.
- O ganho a cada 30 minutos online paga 2 Fichas pela fonte nova `candlemarks` da Conquista (slot 25, até 96 por dia,
  sem bônus de retorno), com o mesmo limite de 2 personagens por IP.
- A loja de Osric cobra em Fichas: os preços de `candlemarks_config.lua` vezes 2. O gasto (`ChaosConquest.spend`) fica
  dentro da transação da compra: uma queda não leva Fichas sem a linha da compra. A linha ganhou a coluna `currency`
  (0 Velas, 1 Fichas) e o reembolso devolve o que foi pago (uma compra antiga em Velas devolvida depois da fusão paga
  Fichas vezes 2).
- `/candle give` e `take` e a ação do painel respondem que as Velas agora são Fichas de Conquista.
- Cliente `game_candlemarks`: com `merged` no estado, os textos falam em Conquest Tokens, com pt-BR.

### 9.3 Feito: Selos num contador só, com as horas de hoje (dono 2026-12-09, "mantém as horas dos Seals")

Um contador (storage 7107513). Os três contadores antigos entram nele no próximo login de cada personagem
(`AW.mergeSeals`): a soma e os três zeros ficam na memória e o mesmo save do personagem grava tudo junto, então uma
queda antes do save deixa os antigos como estavam e o próximo login repete; depois do save nada se move de novo.

Custos: 92 / 156 / 229 Selos (antes 40 / 36 / 16, 70 / 60 / 28 e 100 / 90 / 40). As horas de 22 / 37,5 / 55 ficam: a
taxa é a da mistura que os custos antigos supunham, 45% das horas em Pedras-Guia (4 por hora), 55% na Fenda Maior (3 por
hora) e os Selos dos chefes Ascended junto (0,72 por hora), 4,17 por hora; cada custo é horas vezes 4,17, arredondado.
Só Pedras-Guia dá 4,72 por hora (19,5 horas no primeiro slot) e só Fenda Maior 3,72 (24,7 horas): os dois dentro da
regra de 20%. `spell_upgrade_model.py --check` e `--check --today` seguram isso.

A conta da seção anterior (cerca de 170 / 290 / 425) somava as três taxas como se elas corressem ao mesmo tempo. Uma
hora numa Pedra-Guia não é também uma hora na Fenda: o jogador faz uma ou outra, e os Selos de chefe vêm junto. Com
esses custos o despertar levaria quase o dobro das horas. Com 92 / 156 / 229 as horas ficam as de hoje.

### 9.4 Feito: Ember Cache no passe (dono 2026-12-09, "ouro no passe")

Com uma temporada do passe no ar, a Centelha Diária dá 60 de XP do passe e os marcos 200 / 300 / 400, pela fonte nova
`ember` do passe (`seasonpass_config.lua`, teto de 600 por dia da conta, com os dias guardados). O passe paga o mesmo
ouro e os mesmos orbes de antes (o aviso diz "Passe de temporada"), então o ouro da semana não muda e o modelo de
fontes de ouro passa igual. Uma semana de um personagem soma 1320 de XP do passe, cerca de um desafio semanal a mais:
as 9 semanas até o tier 50 do modelo do passe viram cerca de 8. Sem temporada do passe, ou com
`embercache_config.lua` `pass = false`, o Ember Cache paga sozinho como antes. A janela mostra o XP do passe ao lado de
cada recompensa.

### 9.5 Já existia: Jornada como aba

A janela da temporada (cliente `game_season`) já tem as abas Temporada, Jornada e Passe de Temporada lado a lado,
desde o lote 11 da revisão da interface. Nada a fazer nesta fase.

## 10. Fase 3: a árvore no código, desligada

O Atlas das Brasas existe no servidor e no cliente, mas vem desligado (`emberatlas_config.lua` `enabled = false`).
Desligado, o servidor não manda nada e o cliente não mostra o cartão. As árvores das Fendas e das Pedras-Guia
continuam valendo como hoje.

### 10.1 Feito

- **Árvore.** Um centro (o Coração das Brasas, cinco raios e cinco notáveis), um ramo por região com portão, notável
  de sintonia, dois braços, tronco e dois nós-chave, e cinco nós de junção, um entre cada par de ramos vizinhos. A
  junção vale nas duas regiões. Quatro junções levam o nome de um chefe do Pináculo (Malgrath, Vhoss, Talath,
  Varkhul); a quinta ainda não tem chefe. Um nó-chave ativo por vez na árvore inteira. Custos: pequeno 2, notável 4,
  junção 5, nó-chave 6. A árvore toda custa 275.
- **Pontos.** Fendas e Pedras-Guia trazem as grades de hoje (96 e 75). A Descida, a Torre e os Bolsões ganham grades
  lidas dos registros que esses sistemas já guardam, sem gancho novo nas corridas: Descida pela maior profundidade
  (1 ponto por profundidade, 2 da 9 em diante, mais 4 pela vitória completa: 20), Torre pelo melhor andar (1 a cada 5
  andares até o 100: 20), Bolsões pelos chefes mortos (1 por chefe até 10, mais 5 marcas de mortes: 15). Total 226
  pontos para 275 de árvore. A seção 2.2 previa 290 para 360: a mesma proporção, com grades menores.
- **Efeitos.** `E.effects(região)` soma o centro, o ramo da região e as junções que tocam nela, com o teto de cada
  efeito, e põe por cima o nó-chave da região. Os dez nós-chave estão no config com os campos que cada corrida vai ler.
- **Migração.** Na primeira abertura a janela diz que os pontos vêm junto e que todo nó está livre. O primeiro reset
  completo é grátis; depois custa ouro ou orbes, como no Atlas das Fendas.
- **Janela.** Cliente `game_emberatlas`, cartão "Atlas das Brasas" em Aventura > Fendas, só depois do `hello` do
  servidor. Mapa com arrastar e zoom, pontos por região, nó escolhido, totais por região, devolver e zerar.
- Opcode 184, armazenamento 7103380-7103389, tabela `chaos_ember_atlas`.

- **As corridas leem o atlas.** Ligado, cada região faz uma chamada só, guardada pelo interruptor, e as árvores
  velhas das Fendas e das Pedras-Guia param de valer. Desligado, tudo segue igual a hoje.
  - Fendas: densidade, elite, tempo, chance de chave e ouro; Brasa Solitária (uma vida, mais recompensa) e Atração do
    Presságio (guardião mais forte, mais chaves de Presságio). O guardião do Presságio não recebe nada.
  - Pedras-Guia: quantidade (ouro e recompensa), experiência, chance de outra pedra, recompensa dos modificadores,
    mais monstros mágicos e raros, mais tempo no mapa e modificadores extras (Escada Corrompida).
  - Descida das Brasas: brasas por personagem, mais cartas de bênção, Barganha Cinzenta (maldição em toda escolha),
    ouro; de quem abre, o prazo, a densidade, os elites e o Caminho Aceso (a sala do mercador vira santuário).
  - Torre Infinita: a pausa entre andares de quem lidera (Escada Sem Fim: nenhuma) e o relógio do andar; por
    personagem, o ouro e os itens repetíveis do andar.
  - Bolsões: mais cargas por dia, o saque e o relógio de quem abre, Caçada Solitária (o grupo fica fora) e Caçada da
    Matilha (só quem abre gasta carga).
- **Fragmentos do Pináculo nas junções.** Ligado, o fragmento de um chefe cai só nos sítios fundos das duas regiões
  da sua junção: Fenda tier 15, Presságio, Pedra-Guia tier 12, Descida profundidade 9, Torre andar 50, bolsão de chefe
  do mundo. O próprio tipo a 25%, qualquer tipo (3 ou 4) a 20%. O foco vale se o chefe estiver na junção.
- **Chaves de Presságio inteiras.** Ligado, a entrega e o elite rolam uma chave inteira no lugar dos fragmentos, com a
  mesma média (fragmentos / custo da chave), mais o efeito omenKey e a Atração do Presságio.

### 10.2 Os pontos abertos, feitos

Tudo vale só com o atlas ligado. Desligado, nada muda, e os testes provam isso.

- **Toda estatística tem alavanca.**
  - Pedras-Guia, densidade: um monstro do mapa morto pode trazer mais um do mesmo tipo pela fenda do Rasgo
    (`E.extraCount`). Quem veio da fenda não traz outro.
  - Torre, densidade e elite: `E.towerPlan` copia monstros comuns do andar e dá a eles chance de mágico, raro e
    lendário. O chefe nunca é copiado. A chance de chave multiplica as rolagens de item do andar (`dropMult`).
  - Bolsões, chance de chave: ao vencer, a carga diária ou bônus pode voltar (`E.keepCharge`).
- **`pinnacle_model.py` modela as junções.** Os sítios fundos das duas regiões, a chance própria e a de qualquer
  tipo, e a piedade de caça ("fragment": 0,25, 10 rolagens). Um conjunto leva de 3,3 a 4,3 horas com o atlas.
  Com 8% de qualquer tipo levava 7 a 10 horas, por isso subiu para 20%. `--atlas` mostra a tabela; `--check` segura.
- **Chave da Fenda Maior com chaves inteiras.** Com as chaves inteiras ligadas, faltando fragmentos, chaves de
  Presságio inteiras pagam o resto (60 cada). Os fragmentos saem primeiro; o troco volta em fragmentos
  (`E.greaterPay`).
- **Mais cartas de bênção no cliente.** `DescentMath.cardRow` estreita as cartas acima de 3. Com 3 ou menos o visual
  é o de hoje.
- Honra e Brasas das Marchas, facções e trilha da temporada: feitos na fase 4 (seção 11).
- Ainda aberto: os minutos de uma limpeza funda da Descida, da Torre e dos Bolsões são suposições
  (`pinnacle_balance_config.lua` `atlas.minutes`). A carga devolvida dos Bolsões só tem teste no núcleo.

---

## 11. Fase 4: feito (dono 2026-12-09, "faça o recomendado nessas decisões")

O dono escolheu a recomendação deste documento. Tudo usa os mesmos passos seguros das fases 1 e 2
(`currency_merge_*.lua`, `chaos_currency_migration`), e cada devolução volta na moeda paga.

### 11.1 Honra vira Fichas de Conquista

- Linha `honor` de `currency_merge_config.lua`: 20 Honra = 1 Ficha, arredondado para cima (`round = "up"`). O saldo
  de `chaos_pvp_players.honor` migra uma vez, registro `migrate_honor`.
- A partida ainda calcula a Honra (`K.honorFor`, o teto semanal de 6000 Honra fica) e paga Honra / 20 em Fichas pela
  fonte de Conquista `honor` (slot 26, teto 75 por dia). Quem não está online no fim recebe por `grantGuid`.
- O fim da temporada PvP paga a Honra do tier / 20 em Fichas.
- O vendedor PvP cobra o preço / 20: o cosmético de 3000 Honra custa 150 Fichas. As Fichas saem antes da entrega;
  se a entrega falha, voltam. A linha de compra tem a coluna `currency` (0 Honra, 1 Fichas).
- Cliente `game_battleground`: saldo, vendedor, resumo da partida e recompensas da temporada em Fichas (pt-BR também).

### 11.2 Brasas das Marchas ficam; o vendedor cobra Fichas

- As brasas carregadas continuam a moeda da corrida: caem na derrota, o risco da zona.
- Na saída segura, as brasas guardadas viram Fichas, 20 = 1, pela fonte `marches` (slot 27, teto 150 por dia).
  O que o teto ou o arredondamento deixa espera em `banked` para a próxima saída ou a próxima abertura da janela.
- O saldo guardado de antes migra uma vez, registro `migrate_marches`. A primeira conversão de cada personagem fecha
  a sua linha de migração (`ChaosCurrencyMerge.close`), então um reinício não move de novo o que espera no banco.
- O vendedor cobra o preço / 20 em Fichas; o limite semanal de cada oferta fica. Coluna `currency` na compra.
- Cliente `game_pvpzone`: vendedor em Fichas, as brasas que esperam no banco, passo 4 da janela em Fichas.

### 11.3 Facções vendem por Fichas

- As quatro receitas do intendente pedem Fichas de Conquista no lugar dos Fragmentos Rúnicos, 1 por 1 (Osric vendia
  10 Fragmentos por 5 Velas = 10 Fichas): `vigil` 40, `compact` 15, `choir` 50, `circle` 35. As fichas da facção e o ouro
  ficam.
- O Fragmento Rúnico continua material do salvamento e das entregas de contrato.

### 11.4 Trilha da temporada dentro do passe

- O estado do passe leva `milestones` (`ChaosSeason.milestonesOf`): os marcos da trilha da temporada com progresso e
  recompensa.
- A página de recompensas do passe mostra os marcos depois dos tiers, na coluna grátis, sem botão: a temporada já
  entrega a recompensa à conta quando o marco é alcançado. A aba Temporada continua igual.

### 11.5 Números

- Uma partida de 434 Honra paga 22 Fichas; a semana cheia de 6000 Honra, 300 Fichas (o teto diário de 75 deixa até
  525 por semana, então quem joga todo dia não perde nada).
- Uma carga cheia de 2500 brasas vira 125 Fichas; o teto diário de 150 é cerca de 3000 brasas.
- `gold_faucets_model.lua`, `store_model.lua` e `pvp_model.py` seguem passando: nenhum ouro novo, as Fichas só
  compram o que já se comprava.

