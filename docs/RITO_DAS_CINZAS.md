# Rito das Cinzas (O922)

Evento de hunt. Em inglês: Ashen Rite. Chave no código: `ashrite`.

Pedido do dono em 2026-12-08: "tente fazer um evento desse jeito".
A ideia veio de um vídeo de outro jogo. Nada de lá foi copiado.
Nomes, textos e arte são nossos.

Desligado: `ashrite_config.lua` `enabled = false`.
Nada muda no live até o dono ligar.

## O ciclo

1. Uma kill na hunt deixa um círculo.
   A chance é 1 em 4000 kills.
   Numa temporada com `mechanic = "ashrite"` a chance é 1 em 2000.
2. O círculo precisa de espaço aberto.
   Um anel de raio 4 com 60% de chão andável.
   Sem água, lava, casa ou zona de proteção.
3. No centro fica um braseiro.
   Runas de fogo brilham em 12 pontos do anel.
   Sem uso, o círculo apaga em 5 minutos.
4. Quem usa o braseiro começa o Anel 1.
   Pode ser o dono do círculo ou alguém da party dele.
5. Monstros da própria hunt surgem no anel.
   Alguns surgem Mágicos ou Raros, com afixos.
6. Abata os monstros antes do relógio acabar.
7. Anel vencido: uma explosão de loot.
   Ouro, essências e orbes saem voando do braseiro.
8. Depois vem a escolha, em 20 segundos.
   **Atiçar**: o próximo anel, mais duro e mais rico.
   **Selar**: pega o selo e para ali.
   Sem resposta, o rito sela sozinho.
9. São cinco anéis.
   Depois do Anel 5 surge o Nascido das Cinzas.
   É o monstro mais forte da hunt, Lendário, com 1,5x de vida.
   Tem 150 segundos. A morte dele sela o rito.
10. Rito selado: chega Vesk, o Funileiro das Cinzas.
    Ele fica 90 segundos e vende quatro ofertas.

## Risco

Morrer, deslogar ou deixar o relógio acabar perde o rito.
As explosões já pagas ficam.
O selo se perde.
Vesk não vem.

## Os anéis

| Anel | Kills | Tempo | Vivos | Velocidade | Mágicos | Raros | Ouro (min da curva) | Essências | Orbes |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 15 | 170 s | 5 | +0% | 6% | 1% | 1,0 | 0 | 1 |
| 2 | 19 | 160 s | 6 | +10% | 10% | 2% | 1,5 | 0 | 1 |
| 3 | 22 | 150 s | 7 | +20% | 14% | 3% | 2,0 | 1 | 2 |
| 4 | 24 | 140 s | 8 | +30% | 19% | 4,5% | 2,5 | 1 | 2 |
| 5 | 26 | 130 s | 9 | +40% | 24% | 6% | 3,5 | 2 | 3 |

O selo paga 0,75 minuto da curva por anel vencido.
O Nascido das Cinzas paga 1 essência, 2 orbes e às vezes um Orbe do Destino (25%).
Ouro é medido em minutos de `hunt_gold_config.lua` no nível de quem começou.
Abaixo da primeira faixa de essências, a essência vira orbe.

## Party

Membros da party a até 12 SQM participam.
Cada membro extra soma 50% das kills e 2 monstros vivos.
Cada membro extra soma 50% do ouro de cada explosão.
O total cresce. A parte de cada um fica menor que a solo.

## Vesk, o Funileiro das Cinzas

Vem só num rito selado.
Fica 90 segundos ao lado do braseiro.
Mostra 4 ofertas sorteadas:

- Essência de Brasa (1)
- Feixe de Essências (3)
- Orbes da Reviravolta (5)
- Orbes de Douração (3)
- Orbes do Despertar (10)
- Orbe do Destino (1)
- Runa de Engaste (1)

O preço é em minutos da curva de ouro.
Nunca abaixo de 500 de ouro.
Cada personagem compra cada oferta uma vez.
Paga com moedas e depois com o banco.
É um ralo de ouro: `ashrite` em `metrics_config.lua`.
Diga "mercadoria" ou "wares" a ele para abrir a janela de novo.

## Balanço

- Ouro: `tools/gold_faucets_model.lua` (`M.ashrite`).
  Todos os anéis e o selo, sempre.
  Fica entre 1,25 e 1,39 vezes a curva. O limite é 1,5.
- Ritmo e risco: `tools/ashrite_model.py --check`.
  O Anel 1 pede 14% a 28% do ritmo de kill da classe mediana.
  O Anel 5 pede 45% a 91%.
  No Anel 1 a cura da classe mediana cobre 1,9 a 2,8 vezes o dano.
  No Anel 5 cobre 0,82 a 1,17 vezes. É risco de verdade, sem parede.
  O Nascido das Cinzas morre em 43 a 85 segundos.
  O ouro por minuto sobe a cada anel.
- Nenhum drop de caça: sem única, sem peça de set, sem fragmento.

## Para ligar

1. Em `ashrite_config.lua`, troque `enabled = false` por `enabled = true`.
2. Rode a atualização do servidor.
   App admin: Painel > Atualizar servidor > Verificar, depois Aplicar e reiniciar.
   Linha de comando, se precisar: `chaos-ctl.sh update-check` e depois a atualização (docs/ADMIN_APP.md "Atualizar servidor").
3. Cliente: o módulo `game_ashrite` vai no próximo pacote.

Não há comando novo no `chaos-ctl.sh`.

## Arquivos

- Servidor: `ashrite_core.lua`, `ashrite_config.lua`, `ashrite.lua`.
- NPC: `data/npc/Vesk the Ash Tinker.xml`, `data/npc/scripts/ashrite_pedlar.lua`.
- Instalação: passo `ashrite` (`tools/install_ashrite.py`).
- Cliente: `game_ashrite` (HUD, escolha, janela do Vesk, resumo).
- Opcode 132. Storages 7103240 - 7103249. Action id 47953.
- Detalhes técnicos: server/README.md "Ashen Rite (O922)".
