# Forja de Raridade (O931)

Caminho de raridade passo a passo. Em inglês: Rarity Forge. Chave no código: `rarityforge`.

Ideia aprovada pelo dono em 2026-12-08.
Desligado: `rarityforge_config.lua` `enabled = false`.
Nada muda no live até o dono ligar.

## O que já existia

- O refinamento da Conquista já sobe uma peça vestida um passo de raridade.
  Ele cobra Conquest Tokens e para em Legendary.
- Divine só vinha por sorte, com o Orb of Fate.
- A Forja não copia o refinamento.
  O passo foi para `ChaosConquest.raiseRarity` e os dois caminhos usam ele.
  Todos os modificadores ficam e entra um novo que combine com a peça.
- A Forja é o caminho de ouro e essências ao lado do caminho de tokens.
  E ela abre o último passo: Legendary para Divine.

## Onde fica

- Janela Criação (Crafting), aba Raridade.
- A lista mostra as peças vestidas.
- Clique numa peça para ver o próximo passo.
- O botão Forjar paga e sobe a peça.

## Passos

| De | Para | Ouro | Essências |
|---|---|---|---|
| Common | Uncommon | 10.000 | 1 Faint |
| Uncommon | Magic | 30.000 | 2 Faint |
| Magic | Rare | 100.000 | 2 Lucid |
| Rare | Legendary | 300.000 | 2 Vivid |
| Legendary | Divine | 600.000 | 1 Searing |

- O ouro cresce com o nível do item: ouro x (1 + nível do item / 100).
- Nunca fica abaixo de 1,25 x o que um NPC paga a mais pelo item depois do passo.
  Assim subir e vender no NPC sempre perde ouro.
- As essências são as do Recipe Cube (O870), de qualquer família.
  A família que você tem mais sai primeiro.
- Abre no nível 100.

## Chance e proteção

- Todo passo até Legendary é garantido.
- O passo Divine tem 10% por tentativa.
- Uma falha mantém o item como estava e gasta o ouro e as essências.
- Cada falha aumenta a próxima chance (proteção da caça, fonte `divine`).
- A tentativa 27 é sempre garantida.
- A janela mostra a chance da próxima tentativa e quantas faltam até a garantida.
  São os números do servidor, os mesmos que ele sorteia.

## Equilíbrio

`server/tools/rarityforge_model.py --check`:

- Todo passo custa pelo menos 1,25 x o ganho de venda no NPC.
  Vale para todo item de equipamento da tabela de preços, nível 0, 50, 100 e 150.
- Um passo garantido custa 0,12 a 0,40 hora de ouro de caça no nível em que suas essências caem.
- Common até Legendary: 1,08 hora de ouro de caça (item nível 100).
- Divine: 9,02 tentativas em média, uns 10,8 milhões de ouro.
  São 6 horas de ouro de caça no nível 1550. No pior caso, 17,9 horas.
- Não cria ouro, item nem moeda. É só um ralo de ouro (`rarityforge`).

## Protocolo

Opcode 180, JSON `{action, data}`.

- Cliente: `open`, `forge {slot}`.
- Servidor: `state`, `result`.

Detalhes: `server/README.md` "Rarity Forge (O931)".
