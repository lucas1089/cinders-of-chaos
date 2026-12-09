# Expansão da árvore passiva (O945)

Aprovado pelo dono em 2026-12-09. A árvore cresce. O teto de 250 pontos fica (`Chaos.passive.cap`, O899).
Nunca baixar o teto.

## O problema em números

Antes da fase 1:

| Medida | Valor |
|---|---:|
| Nós | 679 (ids até 710) |
| Keystones | 49 |
| Maestrias | 7 |
| Nós de classe | 103 |
| Teto de pontos | 250 |
| Parte da árvore que uma build completa pega | 37% |

Com 37% da árvore numa build, as builds de uma classe passam pelos mesmos nós.
Os estilos de jogo tinham poucos nós próprios. Contagem de nós com o atributo (todas as classes):

| Atributo | Nós antes | Nós depois da fase 1 |
|---|---:|---:|
| Velocidade de ataque | 0 (só nas faixas de classe) | 9 |
| Chance de crítico | 27 | 36 |
| Dano crítico | 24 | 36 |
| Escudo | 15 | 22 |
| Roubo de mana | 19 | 30 |
| Dano de morte | 15 | 27 |
| Dano de terra | 15 | 22 |
| Cura | 17 | 28 |
| Espírito | 34 | 56 |

Velocidade de ataque era a maior lacuna. Crítico, bloqueio e mana vinham logo atrás.

## Alvo

- 950 a 1.050 nós, teto de 250 mantido.
- Uma build completa pega cerca de 25% da árvore.
- Ids novos vêm depois de 710. Árvores salvas e códigos de build (formato 6) continuam válidos.

## Fases

### Fase 1: grupos de estilo e maestrias (feita)

Sete grupos nas bordas, 181 nós (ids 711-891), sete maestrias novas (14 no total).
Cada grupo tem um anel de 20 nós, 3 notáveis, 3 nós internos e uma maestria no centro.
Cada grupo liga a um nó de borda que já existia. A árvore segue conectada.
Só atributos que o servidor já aplica. Ícones reaproveitados.

| Grupo | Estilo | Classes | Liga ao nó | Maestria |
|---|---|---|---:|---|
| Ossuary Host | lacaios | Necromancer, Lich, Bone Lord | 470 | Ossuary Mastery |
| Creeping Blight | dano ao longo do tempo | Mystic, Elementalist, Illusionist | 451 | Blight Mastery |
| Shieldwall | bloqueio | Warrior, Juggernaut, Samurai, Templar, Sentinel | 415 | Shield Mastery |
| Killing Edge | crítico | Warrior, Ranger, Deadeye, Beastmaster, Mystic, Elementalist, Thief, Ninja, Samurai, Lich, Monk, Inquisitor | 562 | Edge Mastery |
| Wellspring | mana | Mystic, Elementalist, Illusionist, Necromancer, Lich, Templar, Sentinel | 524 | Wellspring Mastery |
| Radiant Choir | auras e cura | Templar, Inquisitor, Sentinel, Iron Sage, Illusionist | 581 | Choir Mastery |
| Quickstep | velocidade | Warrior, Berserker, Ranger, Deadeye, Beastmaster, Thief, Ninja, Samurai, Monk, Shadowfist | 506 | Quickstep Mastery |

Os grupos são de classe. O teste de caminhos (`passivetree_paths_test.lua`) exige rotas sem atributo inútil.
Um grupo aberto a todos abriria atalhos com atributos inúteis.

Berserker e Shadowfist ficaram fora do Killing Edge. Com ele, as builds Auto deles trocavam vida por crítico.
O Shadowfist perdia 20 de 20 duelos no nível 100 (limite 18). O Pyre Oath do Berserker caía para -15,7% no nível 1000.

Ajustes de equilíbrio por causa da fase 1:
- Killing Edge e Quickstep têm nós pequenos de vitalidade no anel.
- `rift_config.lua` `warn.levels`: tier 2 de 225 para 230 (a regra do `guardian_model.py`).
- `waystone_tiers_config.lua` `deep.damage.base`: 1,33 para 1,34. O tier XVI curava 2,60 x, o limite.

### Fase 2: ramos de classe (feita, O946)

Cinco ramos, 50 nós (ids 892-941). A árvore tem 910 nós.
Cada ramo dá um segundo estilo a uma classe que só tinha um caminho na sua seção de classe.
Cada ramo sai do primeiro notável do caminho de ascensão da classe e vai para fora do anel da seção.
Forma: um nó pequeno, um notável, dois garfos de dois nós pequenos e um notável, um nó pequeno onde os garfos se juntam,
um notável final. Dez nós, só para a classe, no grupo 104 (só a linha vê).

| Ramo | Classe | Liga ao nó | Estilo | Notáveis |
|---|---|---:|---|---|
| Warlord | Juggernaut | 677 | força, dano físico, roubo de vida | Iron Advance, Grinding Blows, Bloodied Ram, Warlord's Stride |
| Frenzy | Berserker | 680 | velocidade de ataque e crítico, com vida | Red Haze, Killing Frenzy, Blood Rhythm, Whirling Fury |
| Bone Knight | Bone Lord | 642 | dano físico e de morte, armadura | Marrow Plate, Grave Strength, Deathly Bulwark, Bone Knight |
| Flicker | Shadowfist | 649 | velocidade de ataque e crítico, com vida | Flicker Step, Hidden Hand, Wind Palm, Thousand Palms |
| Stone Fist | Iron Sage | 652 | força, dano físico, armadura | Granite Knuckles, Rolling Stone, Mountain Stance, Stone Fist |

Berserker e Shadowfist voltam a ter um caminho de velocidade de ataque e crítico. Os nós pequenos do caminho dão vida.
Só atributos que o servidor já aplica. Nenhuma keystone nova. Ícones reaproveitados.
Notáveis no máximo na mediana dos notáveis das seções (8). Nós pequenos: um atributo, no máximo 3.

Os valores seguem uma regra do gerador das builds Auto. Ele pesa cada atributo pela mediana do atributo na árvore.
Um nó novo que muda a mediana muda as builds Auto de todas as classes. Por isso os nós pequenos de vitalidade dão 1
e os notáveis dão no máximo 3 de dano físico. As medianas ficaram iguais. Só as builds das cinco classes mudaram,
e as das classes do Quickstep (abaixo).

Teto do Quickstep: o grupo sozinho chegava ao teto de velocidade de ataque da árvore (15).
Agora chega a 13: Flurry Rhythm dá 2 (era 3) e ganhou 1 de destreza; Blur of Steel dá 2 (era 3) e 2 de destreza (era 1).

Builds Auto que pegam os ramos: 26 de 110 das cinco classes (Juggernaut 4, Berserker 5, Bone Lord 3, Shadowfist 5, Iron Sage 9).
Todos os modelos passam com e sem `--today`. Nenhum ajuste de config foi preciso.

### Fase 3: encaixes de joia (feita, O949)

Pedido do dono em 2026-12-09: "Pode fazer esse sistema".

- 40 encaixes novos, nós 942-981. Cada um é uma folha presa a um nó que já existia.
  27 ficam na árvore comum e 13 nos sete grupos de estilo (só para as classes do grupo).
- Um ponto abre o encaixe. Sozinho ele não dá nada. As builds Auto e as faixas de classe nunca o pegam.
- A árvore tem 950 nós agora. Árvores e códigos antigos continuam valendo.
- Joias: seis tipos em dois graus, itens 60401-60412.
  Sangue (vitalidade), Ira (força), Sábio (inteligência), Ágil (destreza e velocidade de ataque),
  Guarda (redução de dano), Nascente (espírito e cura).
  Lascada a partir do nível 100 do monstro, Impecável a partir do 700. Sem rolagem: os números vêm do id.
- Cada joia soma no máximo 4 pontos de atributo. Um notável dá 8.
- No máximo 3 joias contam ao mesmo tempo. Os encaixes de id menor contam primeiro.
- Clique direito num encaixe alocado: colocar uma joia da mochila, tirar a joia, ou devolver o nó.
  O tooltip mostra a joia e os números.
- Queda: chance por 10.000 pelo tipo de loot (normal 1, mágico 3, raro 6, lendário 40, chefe 400) vezes o item find, até 25%.
  As mortes de chefe contam um piedade de caça (O753): p 0,04, rampa 0,25, n 70.
- Código de build no formato 7: uma parte de joias depois das maestrias.
  Uma build sem joia ainda sai como formato 6, byte a byte igual. Importar mostra as joias e não move nenhuma.
- Opcode 187. Storages 7103390-7103399, sem tabela nova.
- Passo de instalação `treejewels`: cópias dos ícones de gema do par 113 (passo `looticons2`), sem sprite novo e sem portão de par.
- Modelo: `tree_jewels_model.py --check` (e `--today`). As três melhores joias Impecáveis contra três pontos de árvore,
  em toda build Auto de toda classe nos níveis 500 e 1000: valor até +6%, dano até +6%, sobrevivência até +10%.
  A classe mediana ganha +2,6% no nível 1000. A faixa de classe do `class_dps_model.py` se mantém.
- server/README.md "Tree jewels (O949)".

## Regras de medição

- `chaos_build_trends`: a foto da temporada mostra quantos personagens pegam cada grupo e cada maestria.
  Um grupo que ninguém pega em uma temporada é revisto.
- `keystone_model.py --check` e `--check --today`: nenhuma keystone acima de +25% da sua linha, nenhuma abaixo de 5% de uso.
  O relatório da temporada (`season_balance_report.py`) mostra o uso.
- `class_dps_model.py`, `survival_model.py`, `pvp_model.py`, `card_set_model.py`: `--check` e `--check --today` passam.
- `rotation_sim.py --spells`, `--variants` e `--rites` com `--check` passam.
- Os modelos leem as builds Auto (`passive_builds_data.lua`). Mudar a árvore move os números. Gere de novo e rode todos.

## Riscos

- Mais nós, mais rotas. As builds Auto mudam e os modelos de PvP e keystone sentem. Rodar todos a cada fase.
- A velocidade de movimento da árvore é neutra no servidor. Wind Runner e Long Stride só valem fora de luta.
- Velocidade de ataque tem teto de 15 na árvore. O grupo Quickstep sozinho chega a 13 desde a fase 2 (antes chegava ao teto).
- Maestrias ficam fora das builds Auto (`masteries={}`). O jogador escolhe o efeito.
- Joias (fase 3) mexem no formato do código de build. O formato 7 lê os antigos, e uma build sem joia sai em formato 6.
- A tela da árvore tem limite de arrasto. Nós novos ficam dentro de |x| ≤ 3500 e |y| ≤ 3000.
