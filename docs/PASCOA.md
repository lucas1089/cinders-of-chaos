# Páscoa das Brasas (O924)

Evento sazonal de Páscoa. Em inglês: Ember Easter. Chave no código: `easter`.

Ligado: `easter_event_config.lua` `enabled = true`.
Só roda dentro da janela.

## A janela

- Do Domingo de Ramos ao domingo depois da Páscoa.
- Ou seja, Páscoa menos 7 dias até Páscoa mais 7 dias.
- Hora de Brasília, relógio fixo em UTC-3.
- A data da Páscoa vem de `data/lib/chaos_easter.lua` (`ChaosEaster.date`).
- 2027: Páscoa em 28 de março. Janela de 21/03 a 04/04.
- 2028: Páscoa em 16 de abril. Janela de 09/04 a 23/04.

## Ovos de brasa nas hunts

- Monstro de hunt pode soltar um ovo de brasa no chão.
- Chance por faixa de nível do matador:
  - até 299: 0,25%;
  - de 300 a 999: 0,35%;
  - de 1000 em diante: 0,45%.
- Dá uns 4 ovos por hora de hunt.
- Nível mínimo 8.
- No máximo 30 ovos de hunt por dia, por personagem.
- Invocação e boss não soltam ovo.
- Tester não recebe nada.

## Caça aos ovos

- Todo dia, ovos escondidos aparecem perto dos templos.
- Cinderhold e mais três cidades. Dois ovos por cidade.
- Os lugares mudam a cada dia.
- Só o primeiro a achar cada ovo ganha o presente.
- Presente:
  - 6 ovos de brasa;
  - ouro no banco, 2% de uma hora de hunt do nível;
  - 60% de chance de um Orb of Awakening.
- No máximo 3 ovos achados por dia, por personagem.

## Ovo Ancestral

- Boss do evento. Em inglês: Ancestral Egg.
- Choca todo dia às 19:00 de Brasília.
- Aviso para todos às 18:50, com o nome da hunt.
- A hunt é sorteada dentro de uma faixa de nível.
- Faixas:

| Níveis | Nível do boss | Vida | Dano |
|---|---|---|---|
| 50-249 | 150 | 90.000 | 0,45x |
| 250-749 | 500 | 420.000 | 1,0x |
| 750-1499 | 1100 | 1.100.000 | 1,8x |
| 1500-2500 | 2000 | 2.400.000 | 2,6x |

- Arte de um monstro que já existe, com outras cores. Nenhuma arte nova.
- Some depois de 30 minutos se ninguém matar.
- Quem causou dano ganha 15 ovos de bônus, uma vez por dia.

## Ovidia, a Guardiã dos Ovos

- NPC em Cinderhold, perto do templo.
- Diga "ovos" ou "troca". Ela abre a janela do evento.
- A janela mostra a janela de datas, seus ovos, os achados do dia e o próximo boss.
- Trocas:

| Oferta | Preço em ovos |
|---|---|
| Swift Ears (peça de cabeça) | 120 |
| Flower Crown (peça de cabeça) | 100 |
| Petal Cape | 150 |
| Dove Wing Capelet | 150 |
| Petal Trail (pegadas) | 90 |
| Cesta de Brasas | 20 |
| 3 Orbs of Awakening | 8 |
| Orb of Upheaval | 15 |
| 2 Whetstones | 10 |

- Os cosméticos são da conta. Quem já tem não paga de novo.
- A Cesta de Brasas sorteia: orbes baratos, 30 ovos ou um cosmético que falta.
- Quem tem todos os cosméticos recebe 60 ovos no lugar.

## Fim do evento

- Ovos que sobrarem viram ouro no banco.
- Taxa: 0,06% de uma hora de hunt do nível por ovo.
- Acontece uma vez, no primeiro login depois da janela.
- Desligar com `/pascoa off` dentro da janela não converte nada.

## Controle da staff

- `/pascoa on`: abre agora.
- `/pascoa off`: fecha agora.
- `/pascoa auto`: volta para a janela.
- `/pascoa` sozinho mostra o estado.
- Também há um gancho no painel de admin.
- Só grupo de staff. Jogador não tem comando.

## Ouro

- `tools/gold_faucets_model.lua --check` segue verde.
- Ovo escondido: 0,30x da curva de hunt.
- Ovo Ancestral: no máximo 0,17x da curva.
- Ovos de hunt em ouro: quase nada além da hunt.

## Técnico

- Opcode 143 (`ChaosOpcodes.easter`).
- Storages 7103270 a 7103279.
- Action ids 47980 a 47989.
- Tabela `chaos_easter_finds`.
- Passo de instalação `easter` (NPC Ovidia).
- Cliente: módulo `game_easter`.
- Testes: `server/tests/easter_event_test.lua`, `easterlogic_test.lua`, `install_easter_test.py`.
- Detalhes: server/README.md "Ember Easter (O924)".
