# Beta aberto de janeiro de 2027

Estado: **plano, escrito em 2026-12-11 (O984).** Substitui o plano dos fins de semana de outubro e novembro de 2026.
Aqueles dois fins de semana já aconteceram. As decisões de 2026-10-29 continuam valendo: beta aberto, sem chave de convite,
um wipe completo entre o beta e o lançamento, título "Beta Tester".
Os horários são de Brasília, UTC-3, o fuso do servidor.

Ligados a este: docs/BETA_READINESS.md (vai ou não vai), docs/LAUNCH.md (instalação, backups, dia do lançamento),
docs/GM_HANDBOOK.md (equipe), docs/NOVAS_MAGIAS.md (lotes de magias), docs/ENDGAME_ATLAS.md (atlas), ROADMAP.md.

Neste documento, "a equipe" é o dono, sozinho (seção 10).

## 1. Datas

Janela decidida pelo dono em 22/12/2026: abertura sexta 29/01/2027 às 14:00, fim domingo 28/02/2027 às 23:00. O beta dura um mês.
Antes, a janela de 12/12 era: abertura **Sex 29/01/2027, 15:00**, fim Dom 21/02/2027, 23:00. O código (`beta_config.lua`) e o calendário do site já usam a janela nova (confirmado no B11).
O congelamento, o commit do beta e o teste de fumaça não mudaram. Se o dia da abertura mudar, o congelamento anda junto: sempre 3 semanas antes.

| Quando | O quê |
|---|---|
| Sex 18/12/2026 | Mapa da campanha instalado no servidor de teste. Primeira rodada de bots no mundo inteiro. |
| **Sex 08/01/2027, 23:59** | **Congelamento de features.** Só entra no beta o que passou no seu portão até aqui (seção 3). Depois disso, só correção de bug. |
| Seg 11/01 a qui 21/01 | Correções. Teste de carga no host do beta. Pacote do cliente da release. |
| Sex 22/01/2027 | Commit do beta marcado. Instalação no host do beta. Todas as linhas B de BETA_READINESS.md conferidas. |
| Qui 28/01/2027, 20:00 | Teste de fumaça do dono, servidor fechado para jogadores. Vai ou não vai. |
| **Sex 29/01/2027, 14:00** | **Beta abre.** Nota de patch do beta na primeira entrada. |
| Dom 28/02/2027, 23:00 | **Encerramento do beta.** |
| Depois do beta | Backup final, wipe (seção 9), instalação do lançamento. A data do lançamento segue em aberto (docs/LAUNCH.md). |

O feriado de fim de ano cai antes do congelamento. Quem tem um portão para passar deve contar com isso.

## 2. Quem entra

- Beta aberto, sem chave. Conta no site e o cliente oficial. O guarda do cliente fica em `enforce`.
- `maxPlayers` 300. Com 300 bots o teste de carga passou; com 400 falhou num host de 4 vCPU (BETA_READINESS.md B5).
- As regras normais valem: a página de Regras, denúncias e banimentos.
- Até 2 personagens por internet ao mesmo tempo (`Chaos.multiClient.maxPerIp`, multiclient.lua).
  Dois da mesma internet não entram juntos em masmorras, na Torre nem nas fendas, e o segundo não ataca jogadores.
  O FAQ do wiki explica isso aos jogadores (`wiki/guides/faq.*.md`). O pedido de liberação temporária chega pelo Discord.
  A equipe (GM ou acima) libera com `/ipallow <personagem online>, <horas>, <motivo>`, de 1 a 720 h, sem valor padrão.
  A equipe nunca digita nem vê o IP: `/ipallow list` mostra um `#id`; o console usa uma máscara. `/ipallow revoke <personagem ou #id>` encerra antes.
  A liberação vale para a conexão: até 4 online, sem as travas de multi-client. Eles ainda não se atacam entre si.
  A arena mantém a separação por IP e as Candlemarks não mudam. Ao expirar, ninguém cai, e o próximo login volta ao limite de 2.
  No ticket, a equipe pede os nomes de quem divide a conexão e concede por pouco tempo. O motivo fica registrado.
  A tabela `chaos_ip_allow` não guarda o IP, só um código derivado dele. O IP fica só na memória enquanto o personagem está online. O código expira em até 30 dias e é apagado no wipe do lançamento.
  O código usa o sal `CHAOS_MC_SALT` do `chaos.env`, conferido pela linha `mc_salt` do launch-check. Sem ele, toda liberação acaba no próximo reinício.
- Título "Beta Tester": `beta_config.lua` `tester.windows` guarda a janela do beta aberto (29/01/2027 14:00 a 28/02/2027 23:00, conferido no B11).
  Só quem entra em uma das janelas configuradas fica registrado.

## 3. O que o beta liga, e o portão de cada coisa

Regra geral: **um sistema entra ligado só se passou no seu teste até o congelamento, sex 08/01/2027.**
O que não passou fica desligado pela sua chave. O código fica. Nada é apagado.
Um sistema desligado não mostra janela nem cartão no menu, e os testes de bot dele dão SKIP com o motivo.

### 3.1 Tabela de chaves

| Sistema | Chave | No beta | Portão |
|---|---|---|---|
| Rift Atlas | `atlas_config.lua`, sem chave | **ligado** | Já ligado. Precisa das fendas funcionando no mapa do beta (3.4). |
| Waystone Atlas | `waystone_atlas_config.lua` `enabled` | **desligado** (O984) | Decisão do dono: um atlas só no beta (3.4). |
| Atlas das Brasas | `emberatlas_config.lua` `enabled` | **desligado** | Decisão do dono: um atlas só no beta (3.4). |
| Magias novas, lotes 1 a 7 | `server/tools/disabled_spell_lines.txt` e `chaosWideSpellIds` | **só os lotes que passarem** | Seção 3.2. |
| Altar das Brasas, mecânica da Temporada 1 | `altar_config.lua` `enabled` | **só se passar** | Seção 3.3. |
| Mapa da campanha, continente contínuo | mundo instalado, `mapName` | **sim, se estável** | Seção 3.5. |
| PvP | `pvp_optin_config.lua` `enabled` (O986) | **só opcional, por escolha do jogador** | Seção 3.6. |
| Masmorras novas 11, 12 e 13 | `areagen_config.lua` `enabled` de `cellars`, `cloister` e `priory` | **só se passarem** (O1174) | Um bot conclui cada uma no nível dela: 50, 100 e 300. O tempo medido na dificuldade 6 fica abaixo de 15 minutos. Uma pessoa aprova no cliente. Contingência: `enabled = false` na masmorra que falhar. |
| Masmorras novas 14, 15 e 16 | `areagen_config.lua` `enabled` de `gaol`, `barrow` e `masquerade` | **só se passarem** (O1203) | Um bot conclui cada uma no nível dela: 400, 700 e 1150. O tempo medido na dificuldade 6 fica abaixo de 15 minutos. Uma pessoa aprova no cliente. Contingência: `enabled = false` na masmorra que falhar. |
| Mecanismos das masmorras geradas | `dungeon_mechs_config.lua` `enabled` | **só se passarem** (O1173) | O mesmo portão: o bot termina o mecanismo sem o portão ceder, o tempo fica abaixo de 15 minutos na dificuldade 6 e uma pessoa aprova no cliente. Contingência: `enabled = false`. O chefe volta a abrir só com 85% dos monstros. |
| Moedas de teste | `beta_config.lua` `enabled` | ligado | 500 por conta (dono, 22/12/2026). Desligar no lançamento. |
| Modo beta, limites diários e semanais | `beta_mode_config.lua` `enabled` | **desligado** (dono, 22/12/2026) | Os limites diários e semanais valem no beta, para medir o ritmo real. |
| Bazar de personagens | `bazaar_config.lua` | desligado (O868) | |
| Guerra dos Reinos | `realmwar_config.lua` | desligado (dono) | |
| Sendas Errantes | `wandering_paths_config.lua` | **ligado** (dono, 25/12/2026) | Os seis bots passaram no teste `wandering_paths`, num servidor local. Abre no nível 400. Falta uma pessoa jogar. |
| Rito das Cinzas, Pactos de Brasa, Forja de Raridade, Álbum de Almas, Troféus, corrida Self-Found | `ashrite`, `bargain`, `rarityforge`, `soulalbum`, `trophies`, `ssf_race` `_config.lua` | desligados | Nenhum foi visto num cliente. Ficam para depois do beta. |
| Play Integrity | `playintegrity_config.lua` | desligado | O cliente Android está pausado. |
| Anti-bot | `antibot_config.lua` `failAction` | só log | Sem punição automática. A equipe decide. |

No app, use Comandos > Ações rápidas > Servidor > Conferir lançamento > Conferir beta.
Se faltar o botão, atualize em Config > Atualização do app.
No terminal, use `chaos-ctl.sh launch-check --beta`. A consulta informa as moedas iniciais ligadas como OK.
O botão Conferir e o comando sem `--beta` mantêm FAIL para essas moedas no lançamento.
O modo de testes e o cron continuam com verificações separadas. A consulta não cobre todas as chaves da tabela.
Confira também `protectionLevel = 50`, inclusive na contingência `no-pvp`.

### 3.2 Magias novas (O982)

São 7 lotes de linha, um por classe base com as suas avançadas. Depois vêm o lote 8, integração, e o lote 9, teste ao vivo.
Um lote entra no beta só com os dois testes passando até 08/01:

1. **Figuras.** Valem duas coisas para os efeitos e os mísseis das magias novas:
   `craft_check.py` na arte que o jogo envia, lendo todos os quadros da animação, e a aprovação visual do dono.
   `sprite_quality.py` e `style_check.py` não valem para essas figuras: um foi medido num chefe de 4x4 tiles e o outro em ícones de equipamento.
   A aprovação do dono vale para o Par 121 com HD desligado.
   O comando `craft_check.py dat` lê todos os quadros e as oito direções dos mísseis. `new_spell_craft.py` confere as exceções, e a CI o roda no par publicado.
   As 22 figuras na lista de exceções, a situação de cada uma e a aprovação estão em [FIGURAS_MAGIAS_F2.md](FIGURAS_MAGIAS_F2.md).
   Um par novo só vai para o windows-assets com o OK do dono.
2. **Bot.** O teste `new_spells` de `tester_checks.py` dá PASS ao vivo para cada magia do lote:
   a magia é aceita, a recarga chega com o id de 16 bits, o golpe, a cura, a barra de buffs, o ícone de debuff, a aura.

Além disso, as checagens de CI do lote passam e os modelos rodam com `--check` e `--today`.
Os ids largos são pré-requisito de qualquer lote: `chaosWideSpellIds` ligado.
Pelo app: Comandos > Ações rápidas > Sistema (VPS) > Ids largos de magia > Ligar. Pelo shell: `chaos-ctl.sh widespellids-on`.

Para excluir lotes, liste em `server/tools/disabled_spell_lines.txt` uma linha por lote.
Use `warrior`, `ranger`, `mystic`, `thief`, `necromancer`, `monk` ou `templar`.
O arquivo só com comentários mantém os sete ligados. Preserve todos os arquivos originais.

Use o mesmo commit para a instalação completa com `server/tools/install_all.py` e a montagem
do cliente com `client/tools/assemble_client.sh`. Isso vale também para atualizações.
A instalação substitui os scripts do lote por arquivos inativos, retira as 27 magias de
`spells.xml` e filtra formas e despertares. A montagem filtra os catálogos e rotações do cliente.
Reinicie o servidor e use o cliente atualizado. Um pacote antigo ainda pode mostrar nomes locais.
Confira o livro, os atalhos e a rotação das três classes do lote.
Um despertar pago continua ocupando o mesmo espaço e conta para o limite de três.
O cliente mostra o espaço indisponível, sem identificar a magia.
Para religar, remova a linha e repita os dois processos. Os dados dos personagens ficam preservados.

### 3.3 Temporada 1: Altar das Brasas (O874)

`altar_config.lua` `enabled = false` hoje. `season_config.lua` nomeia `mechanic = "altar"` para a Temporada 1.
Nunca foi visto num cliente.

O Altar liga no beta só se, até 08/01:
- `tests/altar_test.lua` passa nos dois interpretadores (já passa);
- um personagem de temporada da equipe acende um altar num cliente, aceita uma das duas ofertas e recebe a recompensa;
- um bot de teste faz o mesmo ao vivo, em modo fechado.

O [teste fechado de 14/12](https://github.com/lucas1089/cinders-of-chaos/actions/runs/49346010498) passou com um Mystic de nível 100. O servidor descartável simulou a temporada e a morte que dispara o Altar. O bot recebeu duas ofertas, escolheu `orbfire` e confirmou dois monstros marcados e a chance de 250 em 10.000 por 600 segundos. Falta validar a ativação natural e a recompensa no cliente da equipe.

Para repetir, use `live-testers.yml` com `mode=checks`, `world=campaign`, `only=closed_altar`, `bots=1`, `minutes=5`, `levels=100`, `switch_on=true` e `switches=altar`. Confira o resultado de `closed_altar` no relatório. Um teste pulado não vale como aprovação.

Sem isso, o Altar espera a primeira temporada depois do beta. A temporada do beta roda sem mecânica.

### 3.4 Atlas: um só no beta, o Rift Atlas

Decisão do dono, 2026-12-11: ficar com o atlas mais completo e mais testado, desligar os outros dois no beta, sem apagar.

**Escolhido: Rift Atlas** (`atlas.lua`, opcode 210). Por quê:
- **Abre no nível 100**, com a primeira fenda. É o único dos três que o jogador do beta alcança. O Waystone Atlas abre no 1100.
- **É o mais antigo e o mais ligado ao jogo.** Está na quest principal, passo 4.3 "Ganhe um ponto no Rift Atlas".
  Tem botão no HUD da fenda e o tempo Swift de cada tier vem do modelo da fenda.
- **Tem mais testes.** `tests/riftatlas_test.lua` testa o núcleo e os ganchos com e sem atlas.
  Os bots já rodam fendas ao vivo: `rift`, `rift_layout` e o modo `rift_walk` da rodada guiada.
- **Não depende de outro atlas.** O Atlas das Brasas lê os pontos dos outros dois e soma 275 de custo.
  Ele está desligado e nunca foi visto num cliente.

Como ficam os outros dois:
- **Waystone Atlas** (`waystone_atlas_config.lua` `enabled = false`, O984): sem janela, sem aba, sem cartão Adventure.
  Nenhum efeito nas corridas e nenhuma mensagem. A primeira conclusão de cada mapa fica gravada em silêncio, para o quadro de metas e o Atlas das Brasas.
  A página Endgame some junto. Ela mora na aba do Waystone. Os pontos dela continuam sendo contados.
  As pedras-guia, os mapas e o dispositivo continuam ligados.
- **Atlas das Brasas** (`emberatlas_config.lua` `enabled = false`): continua como estava. Fase 3 do O871 pronta e desligada.

Portão do Rift Atlas no beta: as fendas precisam abrir no mapa da campanha. As grades de instância seguem como antes.
Em 14/12, um Mystic de nível 100 abriu uma fenda de tier 1 no mundo instalado. O [teste do Atlas](https://github.com/lucas1089/cinders-of-chaos/actions/runs/49330338359)
confirmou que o saldo disponível passou de zero a três pontos. A configuração concede um por conclusão inédita, um por terminar sem mortes e outro pelo tempo.
O teste usou o comando de teste para selar a fenda. A conclusão em combate veio em 23/12, como descrito abaixo.
Em 22/12, o run [51161282885](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51161282885) abriu a janela pelo menu Adventure e pela função do botão do HUD, só com a aba do Rift Atlas.
O personagem estava na cidade. O clique no HUD dentro de uma fenda ainda não foi visto.

A [checagem de combate](../server/README.md#f5-a-tier-one-rift-won-in-combat) usa `live-testers.yml` com
`mode=checks`, `world=campaign` e `only=rift_combat`. A prova exige PASS nessa linha do relatório,
com golpes e magias nos grupos e no guardião, vitória na mesma fenda e crédito no Atlas.
A CI automática cobre a simulação. Em 22/12, o run [51170330613](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51170330613) **falhou**: o Mystic de nível 100 morreu três vezes em 81 segundos.
Ele matou 11 de 173 monstros e não chegou ao guardião.
Em 23/12, o run [51403989508](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51403989508) **passou** com um de seis bots: o Mystic de nível 100 selou a fenda em 779 segundos e ganhou um ponto.
O teste deu o equipamento (TEST ONLY, escolha do dono): peças Magic de conjunto do nível 100. As botas foram compradas no Gambler.
Warrior, Deadeye, Illusionist e Berserker morreram três vezes. O Ninja ficou sem tempo.

Para o endgame: o Rift Atlas abre no 100, dentro da faixa de 300 a 500. Não precisa mudar.
O que fica tarde são os mapas de pedra-guia, do nível 1100 em diante. Nenhum jogador chega lá no beta.

### 3.5 Mapa do beta: o mapa da campanha

O beta usa o mapa novo da campanha, um continente contínuo (O968, O972, O974, O976, O980).
Hoje ele foi montado offline e auditado, mas nunca foi instalado nem andado num jogo.

O portão, até 08/01:
- instalado no servidor de teste. Pelo app: AR > Mapa e conteúdo > Mundo gerado > Instalar mundo.
  Pelo shell: `chaos-ctl.sh world-install NOME --write`;
- `campaign_audit.py --check` sem erro, e o mundo instalado sem falha de mapa;
- bots no mundo inteiro: bots de jornada do nível 1 e bots que exploram, até cada zona e cada cidade ser visitada no mapa dos bots.
  Sem achado de passo recusado, ponto preso, teleporte ou escada que não leva;
- a quest principal até o fim do ato 1, por um bot;
- as fendas abrem e os chefes de ato morrem.

Se o mapa não estiver estável em 08/01: **o dev avisa o dono antes de trocar.** A volta ao mapa antigo é decisão do dono.
Pelo app: AR > Mapa e conteúdo > Mundo gerado > Voltar ao mapa anterior. Pelo shell: `chaos-ctl.sh world-revert --write`.

### 3.6 PvP: só opcional

No beta o PvP é **só por escolha do jogador**. Ninguém ataca quem não ligou o PvP.
O986 está pronto: botão PvP no canto inferior esquerdo, troca em 10 s, nunca durante luta (server/README.md "PvP by choice (O986)").
Dois bots passaram no [teste de adesão ao PvP](https://github.com/lucas1089/cinders-of-chaos/actions/runs/49329327936) de 14/12 com `closed_pvp_optin`. A equipe ainda precisa conferir o botão e as restrições no cliente do beta.
O beta só abre com o PvP opcional pronto e testado. Os testes de PvP dos bots (O811) rodam só entre bots que ligaram o PvP.
Se o O986 não passar no seu teste até 08/01, o beta abre com `worldType "no-pvp"` e a arena. Nunca com PvP aberto.

## 4. Loja no beta

- Pagamentos desligados. Pix e PayPal em `off` no `/etc/chaos/payments.env`, nunca `mock`.
  No jogo, `beta_config.lua` `payments = false` desliga Pix e PayPal enquanto o beta está ligado. A aba Doar some do cliente.
  No site, o item Doar do menu some quando nenhum método tem provedor. O `pay-set` de um provedor já mostra ou esconde o item.
- Mapa inteiro revelado para todos (dono, 28/12/2026): `beta_config.lua` `revealMap = true`. Viajar por waypoint continua pedindo a descoberta.
  Com `enabled = false` ou `revealMap = false` cada jogador volta a ver só o que explorou (server/README.md "Map revealed in the beta (O1254)").
- Moedas de teste: `beta_config.lua` dá 500 Chaos Coins uma vez por conta, na primeira entrada do primeiro personagem novo (dono, 22/12/2026).
- O cron `/etc/cron.d/chaos-beta-coins`, que mantinha todo saldo em 100.000.000, **não é usado no beta** (dono, 22/12/2026).
  Nenhum instalador cria esse cron. O `launch-check --beta` dá FAIL em `beta_cron` se o arquivo existir: apagar.
  Antes do wipe e do lançamento: conferir que o cron não existe e pôr `beta_config.lua` `enabled = false` (docs/LAUNCH.md seção 11).
- Correção pontual: `/coins <personagem>, <quantia>` (grupo 5+), ou o painel de admin, Loja > Dar Chaos Coins.
- Dizer em todo lugar: as moedas do beta não são reais e somem no lançamento.

## 5. Temporada 1 e temporadas de PvP

A Temporada 1 começa com o lançamento, não com o beta. `season_config.lua` lê a data de `launch_config.lua`, que está em aberto.
Para testar personagens de temporada no beta, a equipe começa a temporada à mão: `/season start 1` (conta god).
O wipe apaga essas linhas. A Temporada 1 do lançamento começa limpa.
O Altar só roda na temporada do beta se passou no portão da seção 3.3.

## 6. Feedback

- **No jogo:** Sistema > Reportar bug e clique direito > Denunciar jogador. Tudo cai em `chaos_reports`.
- **Discord:** `#beta-anuncios` (só leitura), `#bugs` (um bug por mensagem: o quê, onde, quando, personagem, imagem),
  `#equilibrio`, `#grupos`, `#duvidas`. Webhooks `CHAOS_REPORTS_WEBHOOK` e `CHAOS_ALERT_WEBHOOK` em canais que só o dono vê.
- **Toda segunda:** uma pesquisa curta. Classe, nível, o que foi ruim, se jogaria no lançamento.
- Triagem diária, no horário da seção 10: cada bug ganha gravidade (queda ou duplicação, trava o jogo, errado, visual) e uma ordem na fila.

## 7. O que medir

Cada medida tem um número de comparação. O beta serve para ver se o número real bate com o modelo.

| O quê | Contra o quê |
|---|---|
| Experiência e ouro por hora, por faixa e por classe | `progression_model.lua`, telemetria |
| Mortes por hora e perda por morte perto do nível 1000 | a fórmula de `gentledeath` |
| Laço do jogo, lag e CPU no pico | teste de carga: 300 bots passaram |
| Funil da primeira hora: conta, primeiro personagem, nível 10, 20, 50 | o roteiro do O379 |
| Falsos positivos do anti-bot | `chaos_antibot_log`, só log |
| Fluxo de ouro para personagens novos | alerta de transferência grande |
| Fendas e Rift Atlas: pontos por semana | a grade de 96 pontos |
| Magias novas dos lotes que entraram: uso e dano | `class_dps_model.py`, `rotation_sim.py` |

## 8. Testes em grupo marcados

Com 300 vagas, grupos não se formam sozinhos. O dono marca horário no Discord, um dia antes, com recompensa cosmética. Um teste por vez.
Raide, Presságios em grupo, campo de batalha 5v5, Descida em grupo, fendas de tier alto em grupo, Marchas Calcinadas.
Os personagens de teste preparados ficam em contas de teste separadas. O wipe apaga tudo.

## 9. Wipe depois do beta

Decidido em 2026-10-29: um wipe completo entre o beta e o lançamento.
Contas ficam. Personagens, itens, casas, guildas, moedas e progresso somem.
A tabela completa está em `server/deploy/launch_wipe_tables.json`. Cada tabela tem uma ação e um motivo.
`chaos_beta_testers` fica, para o título "Beta Tester".

O passo a passo, como root no servidor do jogo, depois do fim do beta:

1. **Fechar e parar.** Avisar 30, 10 e 1 minuto antes. Pelo app: Painel > Servidor. Pelo shell: `sudo systemctl stop chaos-server`.
2. **Backup final do beta, guardado para sempre.** `backup.sh` guarda 14 dias; este precisa ficar mais.
   ```
   sudo bash -c 'set -a; . /etc/chaos/chaos.env; set +a; /opt/chaos/repo/server/tools/backup.sh --server-dir /opt/chaos/server'
   sudo install -d -m 0700 /var/backups/chaos-beta-final
   sudo cp /var/backups/chaos/db/<dump novo> /var/backups/chaos/data/<arquivo novo> /var/backups/chaos-beta-final/
   ```
   Mandar uma cópia para fora da máquina com `backup_offsite.sh` e restaurar uma vez num banco de rascunho.
3. **Ensaio sem escrever.** `sudo python3 -I /opt/chaos/repo/server/deploy/launch_wipe.py`.
   Ler as linhas de decisão do dono. Uma tabela fora da política para a ferramenta: acrescentar ao JSON com motivo.
4. **O wipe.**
   ```
   sudo python3 -I /opt/chaos/repo/server/deploy/launch_wipe.py --execute \
     --confirm "WIPE $CHAOS_DB_NAME" --backup /var/backups/chaos-beta-final/<o dump>
   ```
   Uma transação só. Uma falha desfaz tudo e sai com código 3.
5. **Conferir.** `sudo python3 -I /opt/chaos/repo/server/deploy/launch_wipe.py --verify`.
   Zero jogadores, contas iguais, contagem de `chaos_beta_testers` igual, as moedas compradas de volta em cada conta (o que ela pagou em moedas, menos reembolsos; dono 2026-12-17), zero casas com dono.
6. **Desligar o beta.** `beta_config.lua` `enabled = false`, apagar o cron das moedas.
7. **Instalação do lançamento.** docs/LAUNCH.md seções 4, 11 e 13.

O wipe do fim do beta é um passo de shell, como root. O dono decidiu em 22/12/2026 tirar o botão de wipe do app.
O cartão "Wipe de lançamento" saiu do app Android e a ação saiu do app desktop. Um app instalado antes disso ainda mostra o botão: não use.
Ensaiar uma vez numa cópia restaurada antes: docs/LAUNCH.md seção 7 "Wipe rehearsal".

## 10. Equipe

**Decidido em 22/12/2026: a equipe do beta é só o dono, nos três papéis.** Ele é GM, administrador e dev de plantão.
O plano antigo pedia três pessoas e turnos de 4 horas. Ele não vale mais.
Uma pessoa não cobre a madrugada nem o fim de semana inteiro. O servidor precisa aguentar sozinho boa parte do tempo.

### 10.1 Horário (aprovado pelo dono em 22/12/2026)

Tudo no horário de Brasília, UTC-3, o fuso do servidor (`timezone_config.lua`).

| Quando | No jogo | Por quê |
|---|---|---|
| Qui 28/01 | 20:00 às 21:30 | Teste de fumaça, servidor fechado. |
| **Sex 29/01, abertura** | 13:30 às 18:00 e 19:00 às 22:00 | Abre às 14:00. Pausa das 18:00 às 19:00. |
| **Sábados** | 21:30 às 22:45 | Cerco de guilda às 22:00. As inscrições fecham 5 minutos antes. Dura até cerca de 22:30. |
| **Domingos** | 18:45 às 19:30 | Invasão às 19:00, no máximo 20 minutos. |
| Segundas, terças e sextas | 20:00 às 21:00 | Denúncias e bugs do dia. Na segunda, também a pesquisa. |
| Quartas | 18:45 às 19:45 | Invasão das 19:00, depois as denúncias. |
| Quintas | Folga | Só alcançável pelos avisos. |
| Dom 28/02, fim | 18:45 às 19:30 e 22:15 às 23:15 | Encerramento às 23:00. |

A rotina semanal vale até 28/02.

- **Alcançável:** 09:00 às 23:00, todos os dias, pelo celular. Não precisa estar no jogo nem no computador.
- **Pausas:** 12:00 às 13:00 e 18:00 às 19:00. Nelas, só uma queda que não voltou sozinha justifica parar.
- **Sono:** 23:00 às 09:00, com o celular em silêncio. Ninguém responde nesse período.
- **09:00:** ler o resumo diário, as quedas da noite e as denúncias novas.
- **Atualizações:** de manhã ou à tarde, com 2 horas livres depois. Nunca à noite nem na gravação das 06:00.
- **Nota do dia:** denúncias abertas, bugs achados, jogadores a observar. Ela substitui a nota de passagem.
- Os testes em grupo da seção 8 cabem nesse horário, um por vez.

Eventos que ficam sem ninguém olhando:
- Chefes de mundo às 03:00, 09:00, 15:00 e 21:00. Pedem nível 300, longe para os primeiros dias.
- Mini-eventos às 08:00, 10:00, 12:00, 13:00, 14:00, 16:00, 17:00, 23:00 e 00:00, e as invasões surpresa.
- Gravação diária às 06:00 e reset semanal na segunda, também às 06:00.

### 10.2 Quando ninguém está olhando

- **Queda do jogo:** o systemd religa sozinho. A meta é o motor ligar de novo em até 7 segundos (dono, 22/12/2026): no máximo 3 do aviso e 3 de espera. Depois disso ainda há o tempo de carregar o mapa.
- **Jogo travado:** o vigia reinicia depois de 3 checagens sem resposta, cerca de 3 minutos.
- **Banco de dados caído:** o failsafe reinicia o banco e depois o jogo.
- **5 quedas em 15 minutos:** se houve atualização nas últimas 2 horas, a versão anterior volta sozinha. Sem atualização recente, só sai o aviso.
- **Eventos:** começam e terminam sozinhos. O cerco é cancelado com menos de 2 guildas. A invasão marcada pede 3 jogadores de nível 30.
- **Denúncias e bugs:** ficam em `chaos_reports` até alguém ler.
- **O que espera o dono:** banir, soltar um personagem preso, devolver item, fechar o servidor por duplicação.

Isso só vale com as unidades de docs/LAUNCH.md seção 5 instaladas e ligadas (BETA_READINESS.md B14).

### 10.3 Avisos automáticos que já existem

Conferidos no código em 22/12/2026. **Nenhum chega sem configuração.**

| Aviso | O que dispara | Canal | O que falta configurar |
|---|---|---|---|
| Queda do jogo (`server/tools/chaos_crashlog.sh`) | O jogo parou sem ser a parada normal. | Discord, `CHAOS_ALERT_WEBHOOK` | O webhook, vazio por padrão. A unidade `chaos-server` do layout padrão chama o script; no kit Linux (`/opt/chaos-trial`), é o `start-server.sh` atualizado que o chama. |
| Saúde (`server/tools/chaos_health.py`) | A cada 5 minutos: serviço, porta, banco, fuso, disco ou backup falhou ou voltou. Erro novo no log. Gravações lentas no banco. | O mesmo | O webhook e o `chaos-health.timer` ligado. Backup externo só com destino configurado. |
| Resumo diário (o mesmo script) | Todo dia às 09:00: pico, quedas, reinícios, backups, erros e disco. | O mesmo | O mesmo. |
| Failsafe (`server/tools/chaos_failsafe.py`) | A cada minuto: banco caído, serviço auxiliar que não volta, 5 quedas em 15 minutos, volta de versão, disco quase cheio. | O mesmo | O webhook e a instalação. App: Comandos > Ações rápidas > Sistema (VPS) > Failsafe (volta sozinho) > Instalar ou atualizar. As opções vêm ligadas. |
| Denúncia ou bug do jogo (`server/data/scripts/chaos/reports.lua`) | Cada envio de jogador. Traz número, tipo, nome e lugar, nunca o texto. | Discord, `CHAOS_REPORTS_WEBHOOK`, e mensagem para a equipe conectada | O webhook, vazio por padrão. |
| Bug crítico no Discord (`server/deploy/discord_bot/`) | O bot classifica uma mensagem do canal de bugs como crítica. Também manda um resumo às 09:00. | Mensagem direta ao dono | Instalar o bot, com as chaves e os canais. App: Comandos > Ações rápidas > Discord e pagamentos > Bot do Discord. |

- Os webhooks não mencionam ninguém. O celular só toca se o canal estiver em "todas as mensagens".
- Os apps de administração não mandam notificação ao celular. O dono precisa abrir para ver.
- A saúde precisa de duas falhas seguidas nas checagens do jogo, cerca de 10 minutos. Ela avisa na mudança, sem repetir.
- Antes da abertura, faça o teste de aviso do B14 e veja o celular tocar.

### 10.4 O que fica sem aviso

- VPS desligada ou sem rede, e o próprio Discord fora do ar. Um monitor externo resolve o primeiro caso (docs/LAUNCH.md seção 5). Ele ainda não existe.
- Travamento que o vigia resolveu. Aparece no registro do vigia e no resumo das 09:00.
- Lag, queda no número de jogadores e servidor cheio.
- Duplicação de item ou ouro. O `gold_alert` só escreve no log do servidor.
- Suspeita de bot. Só log e a lista de revisão no jogo.
- Evento que não começou, chefe ou quest presos, se não houver erro de Lua.
- Gravidade de uma denúncia feita no jogo. O aviso é igual para um erro de texto e para uma duplicação.
- Site com erro enquanto o nginx e o PHP seguem ativos.
- Webhook errado ou apagado. O sinal é o resumo das 09:00 não chegar.

Por isso o dono olha três coisas todo dia: o resumo, as denúncias e o log de transferências grandes.

### 10.5 Texto para os jogadores (aprovado pelo dono em 22/12/2026)

Para `#beta-anuncios`.

pt-BR:

> **Suporte no beta**
> Uma pessoa só cuida deste beta. Ela lê todas as denúncias e bugs, mas não responde na hora.
> A resposta costuma sair em até 24 horas. Entre 23:00 e 09:00 (Brasília, UTC-3), ninguém responde.
> Se o servidor cair, ele tenta voltar sozinho. Espere alguns minutos e entre de novo.
> Achou um problema? No jogo, use Sistema > Reportar um bug. Se não conseguir entrar, escreva em #bugs.
> Conte o que houve, onde, a hora e o nome do personagem. Itens duplicados ou perdidos: avise logo e não repita o erro.

English:

> **Support during the beta**
> One person runs this beta. They read every report and bug, but cannot answer right away.
> Most answers come within 24 hours. Nobody answers between 23:00 and 09:00 (Brasília time, UTC-3).
> If the server goes down, it tries to come back by itself. Wait a few minutes and log in again.
> Found a problem? In the game, use System > Report a Bug. If you cannot log in, write in #bugs.
> Tell us what happened, where, the time and your character name. Duplicated or lost items: tell us at once and do not repeat the bug.
