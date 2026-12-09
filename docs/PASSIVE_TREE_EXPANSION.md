# Expansão da árvore passiva (O944)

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

### Fase 2: ramos de classe e encaixes de joia (a fazer)

- Ramos de classe nas seções de classe, para as classes com um só grupo: Juggernaut, Bone Lord, Iron Sage, Berserker, Shadowfist.
- Encaixes de joia: nós vazios que recebem uma joia. Precisa de item, tooltip e código de build novos.
- Leva a árvore a 950-1.050 nós.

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
- Velocidade de ataque tem teto de 15 na árvore. O grupo Quickstep chega ao teto.
- Maestrias ficam fora das builds Auto (`masteries={}`). O jogador escolhe o efeito.
- Joias da fase 2 mexem no formato do código de build. Exige formato 7 e leitura dos formatos antigos.
- A tela da árvore tem limite de arrasto. Nós novos ficam dentro de |x| ≤ 3500 e |y| ≤ 3000.
