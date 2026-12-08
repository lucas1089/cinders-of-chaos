# Pactos de Brasa (O921)

Pedido do dono, 2026-12-08: "outro tipo de evento, no qual o player escolhe a recompensa baseada nos buffs dos monstros".

Detalhes técnicos em server/README.md, seção "Ember Pacts (O921)". Em inglês o evento se chama "Ember Pacts". No código o nome é `bargain`, porque `pact.lua` já é o Pacto do Caos.

## A ideia

Numa fenda, o jogador escolhe quanto risco aceita. Cada carta junta duas coisas:

- um reforço para todos os monstros da fenda;
- uma recompensa que combina com esse reforço.

Um reforço mais forte paga mais. A recompensa só sai se a condição da carta for cumprida.

## Como funciona

- No começo da fenda aparecem três cartas, e de novo em cada marco.
- Os marcos ficam em 34%, 67% e 100% dos abates que chamam o guardião.
- Qualquer membro do grupo pode escolher. A primeira escolha vale para todos.
- O chat diz quem escolheu.
- A carta não escolhida passa em 30 segundos.
- Uma fenda aceita no máximo 3 pactos. A partir do tier 10, aceita 4.
- Só pode haver uma marca elemental por vez (fogo, gelo ou energia).
- Uma chave que já marca os monstros só oferece o pacto do mesmo elemento.
- O grau (I, II ou III) depende do tier da chave. O grau III aparece a partir do tier 5.

## As cartas

| Pacto | Os monstros ganham | Você ganha | Paga quando |
|---|---|---|---|
| Vigor | +15 / 25 / 40% de vida | +1 / 2 / 3 sorteios de item no baú | o guardião morre |
| Pressa | +30 / 60 / 90 de velocidade | +15 / 25 / 40% de ouro no baú | no próximo marco |
| Brutalidade | +5 / 8 / 12% de dano | 3 / 5 / 8 minutos de experiência | 4 / 6 / 8 abates de Magic, Rare ou Legendary |
| Brasas | +6 / 10 / 14% do golpe como fogo | 1 / 2 / 3 essências de Chama | 3 / 5 / 7 abates com afixo |
| Gelo | o mesmo, como gelo | essências de Gelo | 3 / 5 / 7 abates com afixo |
| Tempestades | o mesmo, como energia | essências de Tempestade | 3 / 5 / 7 abates com afixo |
| Podridão | 10 / 15 / 20% de chance de ferida pútrida | essências de Veneno | 3 / 5 / 7 abates com afixo |
| Reunião | 3 / 5 / 8 monstros viram Rare na hora | +15 / 25 / 40% de raridade no baú | esses Rares morrem |
| Proteção | +10 / 15 / 20% de resistência elemental | +1 / 2 / 3 Orbs of Upheaval no baú | o guardião morre |

Por que cada par faz sentido:

- Mais vida nos monstros dá mais itens do guardião.
- Monstros rápidos dão mais ouro, porque a fenda acaba antes.
- Golpes mais fortes dão mais experiência.
- Um elemento dá essências desse elemento.
- Mais Rares dão um baú mais raro.
- Monstros mais resistentes dão orbs de criação.

## O que o jogador vê

- **Janela de escolha.** Três cartas lado a lado. O reforço vem em vermelho e a recompensa em dourado. Embaixo fica o que a carta pede. Tem os botões "Aceitar este pacto" e "Deixar passar".
- **Painel da fenda**, à direita do mapa. Mostra o relógio, cada pacto com sua barra de progresso, os marcos e os Rares restantes. Pode ser arrastado pelo título.
- **Barra dos monstros.** Cada monstro da fenda mostra um ícone por pacto ativo.

## Quando paga e quando perde

- Experiência e essências saem na hora para cada membro presente, com o bônus de grupo da fenda.
- Ouro, sorteios, raridade e orbs entram no baú de cada um que fecha a fenda, mesmo offline.
- Se a fenda falhar, todo pacto não pago se perde.

## Equilíbrio

- **Ouro.** O pacto mais rico põe a fenda em no máximo 1,21x a curva de ouro. O limite é 1,5x.
- **Sem loop de ouro.** Nenhum pacto paga ouro por abate. As essências não têm preço de venda em NPC.
- **Sem drops de caça.** Nenhum pacto dá único, peça de set ou fragmento. A raridade para no teto da fenda.
- **Sobrevivência.** `tools/bargain_model.py --check` testa a pilha mais dura de cada tier. A classe mediana ainda cura pelo menos 0,90x o dano da pilha. O pior caso dá 1,02x, no nível 200. Os números iniciais de dano davam 0,86x e foram reduzidos.

## Por que nas fendas primeiro

O núcleo (`bargain_core.lua`) não conhece fendas. Qualquer conteúdo de corrida pode usá-lo.

A fenda veio primeiro porque já tem tudo o que ele precisa:

- tempo;
- contagem de abates para os marcos;
- monstros com afixo;
- guardião;
- baú por jogador, com regras de grupo;
- efeitos de golpe lidos ao vivo.

## Ligar e desligar

`bargain_config.lua` traz `enabled = false`: desligado até o dono ver o sistema no cliente. Assim nada aparece e as
fendas seguem como antes. Com `true`, os pactos ligam sem outra mudança. O Rito das Cinzas também segue desligado.
