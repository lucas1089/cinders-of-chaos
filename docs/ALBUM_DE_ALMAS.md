# Álbum de Almas (O930)

Coleção de almas de monstros. Em inglês: Soul Album. Chave no código: `soulalbum`.

Ideia aprovada pelo dono em 2026-12-08.
Desligado: `soulalbum_config.lua` `enabled = false`.
Nada muda no live até o dono ligar.

É uma página do Bestiário, não uma segunda coleção.
As famílias, os estágios e a contagem de kills são os do Bestiário.

## Páginas

- Uma página é uma família do Bestiário numa faixa de dificuldade.
  Exemplo: Humanoids - Easy.
- Ela tem os 8 primeiros monstros dessa família e faixa que nascem no mapa, por nível.
- Faixa com menos de 3 monstros não tem página.
- Bosses e "Other" não têm página.

## Almas

- Toda kill que o Bestiário conta para você pode dar a alma do monstro.
  Vale para quem matou, quem deu mais dano e a party por perto.
- Em média uma alma a cada X kills.
  X é a kill do estágio Mastered do monstro, no mínimo 10.
- Monstro desconhecido aparece sem nome e sem visual na página.

## Página completa

- Uma alma de cada espaço completa a página.
- Bônus: +1% de dano contra toda a família.
  No máximo +2% por família.
- O bônus soma com o bônus de entrada completa do Bestiário.
  Os dois juntos ficam em no máximo 5%.
- Títulos: 1 página (Soulbinder), 10 páginas (Soul Archivist), 40 páginas (Keeper of Souls).

## Pó de Alma

- Um contador, não um item.
- "Reciclar repetidas": cada alma acima de uma vira 1 de pó.
- Marque "Cartas repetidas também" para reciclar as cartas repetidas do Deck of Cards.
  Common 1, Rare 2, Epic 3, Mythic 5.
  A última cópia fica. Cartas Legendary nunca são recicladas.
- Uma alma que falta custa 4 a 6 de pó, pela faixa.
  Só para um monstro que você já estudou (estágio Studied).
- Nada vende pó. Pó só compra almas.

## Equilíbrio

`server/tools/soulalbum_model.py --check` segura:

- O bônus do álbum em no máximo 2%, e com o do Bestiário em no máximo 5%.
- O bônus é igual para todas as classes.
  A diferença entre classes do `class_dps_model.py` não muda.
  Um pack da família morre no máximo 2% mais rápido.
- Uma página leva de 0,5 a 2,5 horas no nível da sua faixa.
- Uma alma vem entre o estágio Studied e o Completed.
- Uma alma comprada custa pelo menos 3 repetidas.
  Comprar e reciclar nunca dá lucro.
- Não sai ouro, item nem moeda.

## Janela

- Aba "Álbum" na janela do Bestiário.
- Esquerda: as páginas, verde quando completas.
- Direita: os espaços da página aberta, com o botão Comprar.
  Quando o botão está apagado, a dica diz o motivo.
- Embaixo: o pó, a reciclagem com o ganho e o próximo título.

Detalhes técnicos: `server/README.md` "Soul Album (O930)".
