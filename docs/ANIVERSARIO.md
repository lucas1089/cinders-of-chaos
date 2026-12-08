# Aniversário de Cinders (O925)

Evento anual do servidor. Em inglês: Cinders Anniversary. Chave no código: `aniversario`.

Pedido do dono em 2026-12-08: um evento de aniversário do servidor.
Feito no molde do Haunted Harvest e do evento de Natal.

Ligado: `aniversario_config.lua` `enabled = true`.
Mas ele só roda na data. Hoje `launch_config.lua` tem `launch = "open"`.
Sem data de lançamento, o evento não abre sozinho.

## A data

- Abre às 00:00 de Brasília no dia e mês do lançamento.
- Todo ano depois do ano do lançamento. Dura 7 dias.
- O relógio é o relógio do jogo (Brasília, `ChaosTimezone`).
- O número do ano conta do ano do lançamento: 1º, 2º, 3º...
- Lançou em 29 de fevereiro? Em ano sem 29, abre no dia 28.
- Outro dia: `dateOverride = {month = 6, day = 14}` no config.
  O ano continua contando do lançamento.

## Comandos da equipe

- `/aniversario` mostra o estado (grupo 4).
- `/aniversario on`, `off` ou `auto` (grupo 5, como `/harvest`).
  `auto` devolve a decisão para a data.
- Com `launch` aberto, `on` conta como 1º ano.
- Painel admin do jogo: Events > Cinders Anniversary.
- O gancho de evento `cinders_anniversary` faz o mesmo.

Não há comando novo no `chaos-ctl.sh`. Por isso não há botão novo no app admin.

## Na semana

- Experiência +25% e loot +15% para todos.
- A Celebrante Ilwen fica ao lado do templo de Cinderhold.
  Fale com ela (presente, vela) para abrir a janela.
- Presente do dia: 10 fichas de vela e 2 Orbs of Awakening.
  Às vezes um Orb of Upheaval (1 em 4).
- No dia do aniversário o presente é maior.
  30 fichas, 5 Orbs of Awakening, um Orb of Upheaval.
  Metade das vezes um Orb of Tempering.
- Um presente por dia por personagem.
  No máximo 2 personagens por conta por dia. Nível mínimo 8.
- Testadores não pegam presente nem usam a loja.

## Fichas de vela

- A vela do ano custa 80 fichas.
  1º ano: "Vela do 1º Ano", cor do nome no chat.
  2º ano: "Vela do 2º Ano", fundo da etiqueta de loot.
  Vale para a conta toda. Só vende na semana do próprio ano.
  Usa visuais que já existem. Nenhuma arte nova.
- Seis presentes comuns e o grande dão 90 fichas.
  Um personagem compra a vela na semana.
- Outras trocas: 3 Orbs of Awakening (10), Orb of Upheaval (20), 2 Whetstones (15).
- Sem ouro na loja.
- Sobrou ficha no fim? Vira ouro no banco.
  Cada ficha vale 0,1 minuto da curva de ouro de caça do nível.
  Na hora para quem está online. No próximo login para os outros.

## O boss de aniversário

- No dia do aniversário, às 20:00 de Brasília.
  Avisos às 19:30 e às 19:50.
- É o world boss com 1,5 vez a vida.
  Itens da recompensa 1,5 vez. Ouro do banco igual.
- Cada jogador premiado ganha 15 fichas.
  E o título "Matador do Aniversário" por 30 dias.
- Se outro world boss estiver rodando, tenta de novo a cada minuto até 20:30.

## Memória

A janela mostra três nomes do ano:

- Primeira Brasa: o primeiro personagem criado.
- Chama do Ano: o maior nível.
- Guilda do Ano: a maior soma de níveis dos membros.

Equipe, testadores e guildas com testador não aparecem.
Lido de novo a cada 10 minutos.

## Balanço

Linhas em `tools/gold_faucets_model.lua`, limite 1,5 vez a curva:

- Presente do dia, fichas como ouro: 0,33.
- Presente do dia do aniversário: 1,00.
- Caçar na semana com loot +15%: 1,15.
- Boss de aniversário no nível 300: 1,18.

## Para publicar

1. Rode a atualização do servidor.
   App admin: Painel > Atualizar servidor > Verificar, depois Aplicar e reiniciar.
   Linha de comando, se precisar: `chaos-ctl.sh update-check` e depois a atualização (docs/ADMIN_APP.md "Atualizar servidor").
2. Cliente: o módulo `game_aniversario` vai no próximo pacote.
3. Para testar antes da data: `/aniversario on`. Depois `/aniversario auto`.

## Arquivos

- Servidor: `aniversario_core.lua`, `aniversario_config.lua`, `aniversario.lua`.
- NPC: `data/npc/Celebrant Ilwen.xml`, `data/npc/scripts/aniversario_celebrant.lua`.
- Instalação: passo `aniversario` (`tools/install_aniversario.py`).
- Cliente: `game_aniversario`.
- Opcode 148. Storages 7103290 - 7103299. Tabela `chaos_aniversario_gifts`.
- Detalhes técnicos: server/README.md "Cinders Anniversary (O925)".
