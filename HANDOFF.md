# Cinders of Chaos | Status e Handoff

Atualizado em **2026-12-24**, à noite (`main` em `a86fc6f46`, PR #933).
Consulte também [AGENTS.md](AGENTS.md), [ROADMAP.md](ROADMAP.md), [docs/BETA.md](docs/BETA.md) e [docs/BETA_READINESS.md](docs/BETA_READINESS.md).

## Estado atual
- Branch `main`: os PRs abertos estão logo abaixo.
- **Regra do dono (23/12):** mergear cada PR assim que ele ficar verde.
- Beta previsto para **29/01/2027 às 14h** (encerra **28/02/2027 às 23h**). O dono mudou a janela em 22/12/2026. Congelamento de features: **08/01/2027 23:59**.
- **Continuam abertos: F1, F2, F3, F4, F6, F7, S4, S6, B5 e B9.** A B3 fechou em 22/12, o F5 em 23/12 e o S2 em 24/12. O par 122 saiu junto com o 123 (#931).
- **A equipe do beta é só o dono**, nos três papéis (22/12/2026). O dono aprovou o horário e o texto aos jogadores (docs/BETA.md seção 10).
- **As matrizes completas da campanha estão pausadas.** O bot não serve para medir a dificuldade.
- **Cinders Forge** na `main`. Rode `python3 -I tools/forge/forge.py` e abra `http://127.0.0.1:8765`. Configure `base_dir` e `pair_dir` na aba **Ajustes**. Detalhes em [tools/forge/README.md](tools/forge/README.md).

## PRs abertos em 24/12, à noite
- **#937** (rascunho): Slagborer, a rainha dele e Vharzul redesenhados, par 124.
- **#938** (rascunho): 69 defeitos achados numa varredura do repositório.
- **#939**: caçadas longas do bot e as Sendas Errantes, que vendiam caçadas ainda seladas (F6).
- **#940** (rascunho): portal para a cidade fora da porta do templo e poções na barra do Helper.

## PRs integrados em 24/12
- **Jogo**: #929 (nenhuma classe passa de 2 s sem magia, veneno do Thief, seta da missão), #936 (o Gambler vende varinhas e todos os tipos de arma), #925 (contos no mapa da campanha), #917, #922 (sinal de digitação, marcas de grupo, controle).
- **Mundo e arte**: #914 (mapas da campanha maiores, O1110), #927 e #931 (abismo e céu astral, pares 122 e 123).
- **Segurança**: #932 (docs/SEGURANCA.md) e #933 (pacote do cliente cifrado, etapa 1).
- **Bot da campanha**: #930, #934 e #935.
- **Beta**: #915 e #918 (login social), #916 (B14), #920 (teasers), #924 (F2), #926 (bot do Discord).
- **Cinders Forge**: #919, #921 e #928.

## PRs integrados em 23/12
- **Portões**: #895 (F5, fenda vencida por bot), #867 (F2, tiros na linha certa, src-patch 0107), #881 (F2, cinco figuras trocadas), #870 e #913 (bot da campanha), #910 (F2 e F1, provas do bot).
- **Prontidão do beta**: #866 e #880 (B3, janela e equipe), #863 (B3, moedas de teste), #876 (B11, teste do título), #871, #879 e #882 (B6), #877 (B13, ensaio de backup).
- **Jogo**: #907 (arma branca usa a melhor perícia), #908 (DPS na janela do item), #894 (caçadas de 700 a 2500), #905 (cidades e monstros mais bonitos), #868 e #878 (textos), #911 e #912 (itens, monstros e rascunho de novidades).
- **Cliente e site**: #864, #899, #902 (WASD e setas andam), #904 (texto mais legível), #901 (site novo).
- **Cinders Forge**: #875, #883 a #893, #897, #898, #900, #906.
- **Bot do Discord**: #903 e #909 (canal de sugestões).

## PRs integrados em 22/12 depois do #842
- **F2, magias novas**: #845 (cura só conta com o bot ferido), #855 (projéteis novos de `265` e `382`), #854 (portão e critério das figuras), #860 (`craft_check.py` lê todos os quadros, com lista de exceções), #862 (sonda da `257` e da `396`), #856 (figuras aprovadas valem com "Efeitos em HD" ligado).
- **F2, vídeos**: #844 (cenas do Templar), #846 (21 classes com um inimigo), #853 (caverna isolada), #861 (palco isolado e rato fora de vista).
- **S4, fila de login**: #840 (ensaio da fila), #847 (src-patch 0106), #848 (workflow manual).
- **Prontidão do beta**: #849 (S2, chaves do beta em ranking, atlas e missões), #850 (B4, lotes reversíveis e Conferir beta), #851 (B5, ensaio no mapa da campanha), #859 (B3, 500 moedas de teste e modo beta desligado).
- **F5**: #858 (checagem `rift_combat`).
- **B6**: #852 (instalação limpa em três passagens). Falta repetir no commit do beta.
- **Ferramentas**: #872, #873 e #874 (editor de mapas do Forge no navegador).
- **Cliente**: #857 (menus, busca e ranking no UI tour), #865 (telas cortadas e sobrepostas).
- **Registro**: #843 (este arquivo).

## PRs integrados do #802 ao #842
O #840 entrou depois e está na lista acima.
- **Campanha, mundo e servidor**: #802 (preto além do mar e da rocha), #819 (Ato VI para 150 jogadores), #821 (respawn dos chefes de ato, totens e enrage), #822 (`windows-package` monta a campanha por padrão), #827 (Ysolde em posto aberto, sistemas do mapa base desligados), #828 (teto dos totens restantes), #831 (barracas preservadas, callbacks de monstros).
- **Campanha, bots**: #809, #812, #815, #816, #817, #818, #820 (matrix por ato), #825, #826, #832 (reprova ato com zero conclusões), #839 (conta peças do Gambler equipadas direto) e #842 (retoma após morte e desvia de filas).
- **F2, magias novas**: #813, #823, #824, #829, #830, #833, #834, #835, #836, #837 e #841 (isola curas e repete `297` e `359` com verificação).
- **Prontidão do beta**: #803 e #805 (S6), #804 (S4), #807 (F6 e B9), #811 (B9).
- **F4 e cenas**: #806. Em `no-pvp`, a adesão ao PvP se desliga sozinha. Também corrige cutscenes e o guia de quest.
- **Ferramentas**: #808, #810 e #814 (Forge), #838 (modelos de progressão e de magia no Windows sem `ls`).

## Testes e resultados (servidor descartável / CI)

### Campanha (F1): cinco matrizes, o Ato I já foi concluído por bot
Cada matriz usa 105 bots Mystic, 15 por ato. A conclusão é passar por todos os alvos do ato.

| Matriz | Commit | Concluíram | Prólogo | Atos I a VI | Erros Lua |
|---|---|---:|---:|---:|---:|
| 1ª, [50917783128](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50917783128) | `60403c9ac` (#820) | 0/105 | 0/15 | 0/90 | 0 |
| 2ª, [50965396987](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50965396987) | `7d0c4eaec` (#826) | 13/105 | 13/15 | 0/90 | 0 |
| 3ª, [51026080717](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51026080717) | `06bc8a81e` (#832) | 12/105 | 12/15 | 0/90 | 0 |
| 4ª, [51116573334](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51116573334) | `a153e32d3` (#842) | 15/105 | 15/15 | 0/90 | 0 |
| 5ª, [51402979877](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51402979877) | `9addb7624` | ver abaixo | 15/15 | Atos I e III com ao menos um bot | ver abaixo |

**5ª matriz (23/12): pela primeira vez um bot terminou o Ato I.** Todos os alvos do ato ficaram OK para ele, sem teleporte de teste.
- Alvos OK por ato, de 75: Prólogo 75, I 60, II 33, III 60, IV 32, V 33, VI 30. No total, 323 de 525. Nenhum bot ficou preso.
- O gate segue vermelho pelos Atos II, IV, V e VI, com 0/15 cada. O log não diz quantos bots passaram nos Atos I e III, só que foi ao menos um em cada. O número exato e os erros Lua estão no resumo do run.
- Cada bot começou no seu ato, com os anteriores marcados como feitos. Nesta matriz nenhum bot andou do Prólogo ao fim do Ato I sem parar.
- A partir do PR #910 o job do relatório escreve a tabela por ato e por bot também no log.

**A 3ª matriz foi REPROVADA.** Os 7 atos rodaram até o fim. O job `Campaign matrix report` falhou no gate por ato: os Atos I a VI tiveram zero conclusões.
Os jobs verdes por ato só dizem que a infraestrutura funcionou.

| Ato (3ª matriz) | Concluíram | Taxa | Alvos OK | Mortes |
|---|---:|---:|---:|---:|
| Prólogo | 12/15 | 80% | 64/75 | 3 |
| I | 0/15 | 0% | 29/75 | 14 |
| II | 0/15 | 0% | 31/75 | 15 |
| III | 0/15 | 0% | 54/75 | 10 |
| IV | 0/15 | 0% | 29/75 | 15 |
| V | 0/15 | 0% | 37/75 | 13 |
| VI | 0/15 | 0% | 20/75 | 5 |
| **Total** | **12/105** | **11%** | **264/525** | **75** |

- Dos 86 alvos que falharam, 75 foram por morte e 11 por rota. Outros sete bots esgotaram as 4 horas.
- Mortes concentradas em Vilas Dizimadas (13), Catacumbas (10), Salões do Coro (14) e Rios de Lava (10).
- No Ato VI, dez bots pararam na rota do Lago de Fogo.
- **4ª matriz, também REPROVADA.** Com o #842, o Prólogo fechou em 15/15, com 75 de 75 alvos e nenhuma morte.
  - Alvos OK por ato, de 75: I 39, II 35, III 59, IV 32, V 40, VI 34. No total, 314 de 525. Nenhum bot ficou preso.
  - Mortes na história por ato: I 35, II 34, III 10, IV 30, V 31, VI 34. No total, 174.
- Sem prova ao vivo: chefes dos Atos I a VI, teto e reinício do enrage (#821) e cópias extras do Ato VI (#819).

### Magias novas (F2): parte do bot cumprida, faltam as figuras
- **Repetição de 23/12, run [51434296857](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51434296857)** (`b131230d9`, 21 bots de nível 750): **17 PASS, 1 FAIL e 3 SKIP**, sem mortes.
  - A `257` passou no Berserker e no Juggernaut. A `396` passou no Monk, no Iron Sage e no Shadowfist.
  - O FAIL é a `364` no Bone Lord: ela bate 0,5 s depois num tile só, e o rato do teste saiu do tile. Passou no Necromancer e no Lich.
  - Os SKIP: a `257` no Warrior ("not possible") e quatro auras (`342`, `360`, `423`, `432`), sem parceiro livre de outra aura.
  - **Somando este run e o 51152045171, 189/189 magias passaram em todas as classes que as usam.** Cada falha de um run passou no outro.
  - A sonda agora tira a velocidade do rato, repete a `364` uma vez se ela errar e procura mais parceiros para as auras.
- **Conferência da sonda corrigida, run [51447509021](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51447509021)** (`39782b6e6`, 21 bots de nível 750): **16 PASS, 4 FAIL e 1 SKIP** em `new_spells`.
  - A `364` passou nas quatro classes que a usam, e as auras que faltavam acharam parceiro.
  - As falhas são novas e não se repetem: `256` no Warrior, `416` no Iron Sage, `310` no Elementalist e `288` no Ranger saíram como "no target". A `293` no Deadeye ficou sem o aviso de recarga.
  - A `288` é lançada em si mesmo, então o aviso não era sobre ela. A sonda agora só aceita "Target lost." como recusa se o servidor não lançou a magia. Essa última correção foi testada só fora do servidor.
  - Todas elas passaram nessas classes em run anterior. O 189/189 continua valendo.
- **Bot, run anterior: [51152045171](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51152045171)** (`b0d205995`, 21 bots de nível 750): `new_spells` com **19 PASS e 2 FAIL**, 0 erros Lua.
  - **189/189 magias em ao menos um bot e 187/189 em todos.** As nove curas e a `364` passaram.
  - A `257` falhou no Berserker: o alvo estava um tile fora da linha. Passou no Warrior e no Juggernaut.
  - A `396` falhou no Shadowfist: sem barra de buff nem aura no grupo. Passou no Monk e no Iron Sage.
  - O run é anterior ao #855. Ele não cobre as figuras novas de `265` e `382`.
- Run anterior: [51113523442](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51113523442) (`51e09fcda`), com 11 PASS e 10 FAIL. Nove curas ficaram sem prova, com o bot de vida cheia.
- **Correção do run [51066658829](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51066658829)** (`5bab8ebc7`, 15 PASS, 1 FAIL, 5 SKIP): a sonda aceitava cura com a vida cheia. Exigindo vida recuperada no servidor, **185 cai para 176** (ao menos um bot) e **183 cai para 175** (todos os bots que tentaram).
- O run [51136897045](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51136897045) rodou no modo guided e não serve como prova.
- **Aprovação visual do dono**: **21/21 classes e 189/189 magias**, no Par 121 com HD desligado. Em 22/12 ele trocou as figuras de `265` e `382` (PR #855) e de `353`, `361`, `396`, `414` e `420`, e aceitou as 21 exceções ao `craft_check.py`. As sete foram gravadas de novo em 23/12 (run 51452825369). Falta o dono confirmar no jogo.
- **Critério das figuras**: `craft_check.py` na arte enviada, lendo todos os quadros, mais a aprovação do dono. `sprite_quality.py` e `style_check.py` saíram.
- Runs dos vídeos, 21 figuras na lista de exceções, todas aceitas, e limitação com HD ligado: [docs/FIGURAS_MAGIAS_F2.md](docs/FIGURAS_MAGIAS_F2.md).

### Fila, carga e Rift Atlas
- **S4**, run [51158282618](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51158282618) (`8d913bba3`): passou com o motor `winpkg-172`, patches 0105 e 0106. Servidor com 2 vagas e 3 bots na fila. Dois entraram, na ordem.
- **B5, passo 1**, run [51166047597](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51166047597) (`d41e0bd1a`): passou com 30 bots no mapa da campanha. Não mede o host do beta.
- **F5**, run [51161282885](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51161282885) (`8d913bba3`): a janela do Rift Atlas abriu pelo Adventure e pela função do botão do HUD, só com a aba certa. O personagem estava na cidade.
- **F5, combate**, run [51170330613](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51170330613) (`32477f1d0`): `rift_combat` com **FAIL**. O Mystic de nível 100 morreu três vezes em 81 segundos, com 11 de 173 monstros mortos. O job ficou verde mesmo assim.

### Registros anteriores
- `worldwalk` completo do F1: **171/171 alvos OK**, 0 erros Lua, somando `50702035666`, `50713402316` e [50732129579](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50732129579). Prova o mapa andável, não a quest principal.
- `story:Mystic` nível 8, run [50810312398](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50810312398), antes do #800: 7/35 alvos. Substituído pelas matrizes acima.
- **B6 local** (21/12): 377 arquivos Lua do cliente e 8 checadores Python passaram. Instalação e atualização completas são validadas no CI (`Update from the live code`).

## Chaves e pendências do Beta
- `pvp_optin_config.lua`: `enabled = true` (F4). Falta a sessão humana no pacote do beta.
- `beta_config.lua`: `enabled = true`, com a janela certa, `2027-01-29 14:00` a `2027-02-28 23:00` (#880). O B11 fechou na CI em 23/12: no run [51472053981](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51472053981) (`52bee6d85`), só quem entrou na janela ganhou o título, e as 500 moedas saíram uma vez por conta.
- `altar_config.lua`: `enabled = false` (F3, falta a sessão da equipe no cliente).
- `wandering_paths_config.lua`: `enabled = true` desde 25/12, por decisão do dono (F6). Com `false`, o NPC Pathwarden some junto (#807). O teste ao vivo falhou em 24/12 ([51683823063](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51683823063)). O #939 e o O1134 consertaram. Em 25/12 ([51701845880](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51701845880)) dois de três bots passaram; o Warrior 1000 lutou sem a arma comprada, por um defeito do bot já consertado. Na repetição ([51713867353](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51713867353)) o Warrior e o Ranger passaram; o Mystic matou tudo antes da conferência, e nenhuma caçada durou o bastante para julgar o ouro por hora. O teste agora caça pelo menos 125 segundos. No run [51724930019](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51724930019) só o Warrior passou: o ouro do Mystic ficou em 3,9 vezes o limite, e o Ranger matou os monstros antes da segunda conferência. No run [51736242642](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51736242642), com seis bots, três passaram. O goblin do tesouro foi descartado: o ouro a mais veio do saque comum. A causa achada no código são os monstros extras que a senda chama: eles davam o saque e a experiência sem o corte que os monstros da caçada têm. Isso foi corrigido no jogo. O teste também passou a achar os monstros pelo número na segunda conferência. No run [51747193093](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51747193093) três de seis passaram. O ouro alto que restou vem do Loot Frenzy, o evento de sexta, que aumenta o ouro de todas as caçadas. Num servidor local, em 25/12, com o evento desligado, o ouro ficou abaixo do limite nos seis bots. As moedas do evento foram cortadas (`loot_config.lua` `eventRollCoins`): de 7,7 para 2,8 vezes o normal. Com o evento ligado e o corte, os seis passaram, sem julgar o ouro por hora. Falta uma pessoa jogar uma Senda.
- **Pares 122 e 123**: montados e no `windows-assets` (#931, `PAIR_ASSETS = 123`). O jogador recebe com o próximo pacote.
- **F7**: a parte automática passou em 24/12. O cliente andou num servidor real com até 260 ms e perda de pacotes, e as 528 posições bateram (`tools/ci/walk_tour.py`, workflow `walk-tour.yml`). Falta uma pessoa andar no host do beta.
- **S4 (fila de espera visível)**: parte automática cumprida. Em 25/12 o cliente real esperou na fila de um servidor local e entrou sozinho, em português; a janela também foi vista em inglês. Falta só uma pessoa ver, na sessão humana.
- **S6 (nota de patch do beta)**: rascunho bilíngue `_2027-01-29.md` e `_2027-01-29.pt-br.md` em `server/data/patchnotes/`, oculto por `_` (#803). O CI confere o glossário (#805). Falta revisar após 08/01, renomear e ver abrir na primeira entrada.
- **B9 (pagamentos desligados)**: código pronto. `beta_config.lua` tem `payments = false` (#807) e o `pay-set` sincroniza o item Doar do site (#811). Falta a conferência no app e no site instalado.
- **B3, fechada em 22/12/2026**: janela nova, equipe só com o dono, horário e texto aos jogadores aprovados, `beta_mode` desligado, 500 moedas de teste por conta, sem o cron das moedas.
- **B14**: depois de uma queda, o motor liga de novo em até 7 segundos: no máximo 3 do aviso e 3 de espera. O mapa carrega depois. Falta medir no host do beta.
- **Wipe**: o botão saiu dos dois apps. O wipe é um passo de shell na VPS (docs/BETA.md seção 9). O app precisa de um release novo para o botão sumir do celular.
- **Pós-beta**: o lançamento em fevereiro não cabe mais. Datas pendentes do dono em docs/planejamento/POS_BETA.md.
- **Bloqueios humanos/VPS**: `B1, B2, B5, B7 a B10, B12 a B16` em [docs/BETA_READINESS.md](docs/BETA_READINESS.md).

## Próximos passos ao retomar
1. **F5**: feito em 23/12 (#895). Um Mystic de nível 100 venceu a fenda com equipamento dado pelo teste, run [51403989508](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51403989508).
2. **F2**: a `257` e a `396` já passaram ao vivo (run 51434296857). As sete figuras trocadas foram gravadas de novo no run [51452825369](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51452825369). Falta o dono confirmar no jogo. As magias com a posição do tiro corrigida estão no item 5.
3. **F1**: a meta mínima do bot saiu na 5ª matriz (run 51402979877): Prólogo 15/15 e o Ato I inteiro por ao menos um bot. Esse run é do mapa antigo. Os Atos I e II rodam de novo no mapa novo: [51680016384](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51680016384). Falta decidir se vale um bot só do Prólogo ao fim do Ato I, e a sessão humana.
4. **Sessão humana no cliente** para F1, F3 e F4, além dos bots em servidor descartável.
5. **Vídeos do F2**: gravados em 24/12 com o `winpkg-174`, que já tem o #867. São 14 classes, uma por vídeo, nos runs [51556255512](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51556255512) (Warrior, Juggernaut, Ranger, Deadeye, Beastmaster, Mystic, Elementalist) e [51556258800](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51556258800) (Illusionist, Thief, Ninja, Necromancer, Lich, Bone Lord, Inquisitor). Falta o dono ver os 22 projéteis.
6. **S4 e B5**: ver a fila num cliente, com uma pessoa. Rodar o ensaio de 300 bots no host do beta.
7. **Dono**: datas do pós-beta, conferência do B9 e infraestrutura (B1 a B16).

## Observações do ambiente
- Clientes em `unity/` e `client/android/` estão pausados. App admin em `android/` segue ativo.
- Não commitar `tools/forge/forge.json`, `tools/forge/data/`, `tools/forge/out/`, `tools/forge/backups/` nem binários.
- `server/tests/*_test.lua` completo excede 10 min localmente; use o job de CI `Server and client unit tests (Lua 5.3 and LuaJIT, parallel)`.
