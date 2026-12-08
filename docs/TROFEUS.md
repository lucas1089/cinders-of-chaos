# Troféus de boss (O932)

Troféus de boss em graus, com fusão. Em inglês: Boss trophies. Chave no código: `trophies`.

Ideia aprovada pelo dono em 2026-12-08.
Desligado: `trophies_config.lua` `enabled = false`.
Nada muda no live até o dono ligar.

## O que já existia

- O esconderijo já mostra 14 troféus de boss como decoração.
- Cada um abre quando o personagem mata o boss.
- Eles são só enfeite. O texto diz o dono, o boss e as mortes.
- A janela de fusão da base (opcode 67) só funde os equipamentos da lista.
  Ela dá uma Upgrade Rune.
- Não há um segundo sistema de troféus.
  São os mesmos 14 bosses, as mesmas contagens e as mesmas decorações.

## Itens

- Cada boss tem um troféu de Bronze, um de Prata e um de Ouro.
- Ids 60301 a 60342.
- O passo `trophies` do install copia o visual da própria decoração.
  Não há arte nova.
- Os três graus têm o mesmo visual. O nome diz o grau.
- Nenhum NPC compra troféu.

## Queda

- A primeira morte de cada boss sempre dá um troféu de Bronze.
- As mortes seguintes dão um com 25% de chance.
- Com a mochila cheia, nada cai e o jogo avisa.

## Fusão

- Três cópias simples de um grau e ouro fazem um do grau seguinte.
- Bronze para Prata: 50.000 de ouro.
- Prata para Ouro: 250.000 de ouro.
- Cópia com trabalho em cima não entra (mesma regra da fusão da base).
- O ouro vai para o ralo `trophies`.

## Dar ao esconderijo

- Um troféu dado ao esconderijo sobe o grau que a decoração mostra.
- Exemplo: "Um troféu de ouro de Ann: Gravewarden Ulthar, derrotado 12 vezes."
- Só aceita grau maior que o mostrado.
- Só para um boss que o personagem já matou.
- O texto muda na próxima vez que a sala é montada.

## Equilíbrio

`server/tools/trophies_model.py --check`:

- Prata: 9 mortes de um boss em média.
- Ouro: 33 mortes de um boss em média.
- Ouro custa 400.000 de ouro em fusões.
  São 0,30 hora de ouro de caça no nível 800.
- Só enfeite: nenhum bônus de dano, experiência ou descanso.
- Não cria ouro nem moeda.

## Onde fica

- Janela Esconderijo, aba Troféus.
- Uma linha por boss: mortes, troféus por grau, grau mostrado.
- Botão Fundir e botão Dar ao esconderijo.

## Protocolo

Opcode 182, JSON `{action, data}`.

- Cliente: `open`, `fuse {id}`, `dedicate {id}`.
- Servidor: `state`, `result`.

Detalhes: `server/README.md` "Boss trophies (O932)".
