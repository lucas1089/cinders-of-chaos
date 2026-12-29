# Beta de janeiro: vai ou não vai

Escrito em 2026-12-11 (O984). Substitui a lista dos fins de semana de outubro e novembro de 2026.
O plano está em docs/BETA.md. Este arquivo só diz o que precisa ser verdade, quem faz e como conferir.
Evidências revistas em 2026-12-24, com a `main` em `a86fc6f46` (#933). F1, F2, F3, F4, F6, F7, S4, S6, B5 e B9 seguem abertos. A B3 fechou em 22/12, o F5 em 23/12 e o S2 em 24/12.

Datas, todas de Brasília (docs/BETA.md seção 1):
- **Congelamento de features: sex 08/01/2027, 23:59.** Três semanas antes do beta.
- Commit do beta: sex 22/01/2027.
- Teste de fumaça: qui 28/01/2027, 20:00.
- **O beta abre em 29/01/2027, sexta-feira, às 14h e termina em 28/02/2027, domingo, às 23h.** O dono mudou a janela em 22/12/2026. Antes era das 15h de 29/01 às 23h de 21/02.

## Como ler

| Classe | Quer dizer |
|---|---|
| **F** Portão do congelamento | Passa até sex 08/01. Se não passar, o sistema fica desligado no beta. |
| **B** Bloqueio | Sem isso, o beta não abre. Pronto até sex 22/01. |
| **S** Deveria | O beta abre sem isso, com o plano B da linha. |
| **L** Antes do lançamento | Depois do beta. |

Dono = o dono do projeto: decisão, conta, chave, texto ou dinheiro. Dev = o desenvolvedor.
Equipe = o dono, sozinho, como GM, administrador e dev de plantão (docs/BETA.md seção 10).

**Regra de ida.** Qui 28/01, 20:00, teste de fumaça do dono (B12). Vai quando toda linha B estiver conferida.
Uma linha B aberta: não vai, ou só o dono joga naquele fim de semana.

## Portões do congelamento (F)

| # | O quê | Quem | Como conferir | Se não passar |
|---|---|---|---|---|
| F1 | **Mapa da campanha estável.** Instalado no servidor de teste e andado por bots no mundo inteiro. | Dev | `campaign_audit.py --check` sem erro. Bots de jornada e de exploração visitam cada zona e cada cidade no mapa dos bots, sem passo recusado, ponto preso ou teleporte que não leva. A quest principal até o fim do ato 1 por um bot. **Aberto em 22/12.** A 3ª Campaign matrix ([51026080717](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51026080717)) foi **reprovada**: 12 de 105 bots concluíram, todos no Prólogo (12/15). Os Atos I a VI ficaram em 0/15 cada, com 0 erros Lua. A 4ª ([51116573334](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51116573334), `a153e32d3`) também foi **reprovada**: 15 de 105, os 15 do Prólogo. Os Atos I a VI seguem em 0/15 cada, com 0 erros Lua. A 5ª ([51402979877](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51402979877), `9addb7624`, 23/12) teve o Prólogo em 15/15 e, pela primeira vez, **o Ato I inteiro por ao menos um bot** (60 de 75 alvos). O Ato III também teve bot concluindo. Os Atos II, IV, V e VI ficaram em 0/15. A de 27/12 ([52066290664](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52066290664), `593324b3f` com #988 e #1000, já no mapa novo) foi a **primeira aprovada**: 91 de 105 bots concluíram e todo ato teve bot até o fim. Prólogo 14/15, Ato I 6/15, II 15/15, III 15/15, IV 14/15, V 13/15 e VI 14/15. Os Atos II a VI rodaram com experiência 3x, por isso o ritmo normal não foi medido. No Ato I, 5 bots ficaram sem caminho até o chefe e a causa ainda não é conhecida. Cada bot começou no seu ato. O bot não serve para medir a dificuldade. A quest principal do prólogo ao fim do Ato I por um mesmo bot **passou** no run [52102121055](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52102121055) (`c2f5f80d8`): 1 de 8 bots, a pé, com experiência normal (era dia de Blood Moon, 1,5x), uma morte e nenhum teleporte de teste. Os outros 7 pararam no Ato I, 5 deles por poções. **Falta:** cada zona e cidade visitada. O run [52102122908](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52102122908) (`c2f5f80d8`) foi **reprovado**: 190 de 270 alvos certos, 48 falhas, 32 pulados e 42 mortes. As 48 falhas são todas dos capítulos 2 a 5 dos Confins e dos portais deles. Eles estavam selados para os bots, porque o comando de teste só abria o capítulo 1 (corrigido no O1201). Os 32 pulados são dos Confins, onde os bots de nível 1000 a 1800 fugiram ou morreram. A repetição com nível 2500 ([52145919869](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52145919869), `bb0120400`) foi **aprovada** pela regra da ferramenta: 228 de 270 alvos certos, nenhuma falha, 42 pulados, 86 mortes e console limpo. Um alvo pulado não foi confirmado. Por isso os robôs passaram a voltar a cada lugar pulado, a pé e sem tomar dano (O1240). Com essa segunda visita, a caminhada de 29/12 ([52406017053](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52406017053), `9842c1ced`, no mapa com o O1216) foi **aprovada**: 223 de 223 lugares confirmados, 180 direto e 43 na segunda visita, nenhuma falha, 53 mortes. São 47 alvos a menos porque o O1216 tirou os portais de caçada das cidades. Isso prova que o mapa leva a cada lugar, não que um personagem sozinho sobrevive lá. Os portais novos da praça da primeira cidade e o salão das roletas entraram na lista dos robôs depois dessa caminhada. O primeiro teste deles ([52453342835](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52453342835)) achou um defeito do jogo: o portal do Memorial levava a uma praça que não existia no mapa da campanha. O O1290 põe no mapa essa praça, duas áreas da Crônica e a sala dos jogadores parados (Idle Hall). Com o mapa corrigido, os 21 alvos da cidade passaram num servidor local em 29/12, e na CI no run [52487353780](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52487353780). O run anterior, [52473696358](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52473696358), teve 20 de 21; o alvo que falhou não foi identificado. **Falta:** publicar esse mapa e instalar no servidor do beta. | O dev **avisa o dono antes** de voltar ao mapa antigo. O dono decide. |
| F2 | **Cada lote de magias novas.** Figuras e bot (docs/BETA.md seção 3.2). | Dev | Figuras: `craft_check.py` na arte que o jogo envia, lendo todos os quadros, mais a aprovação visual do dono. `sprite_quality.py` e `style_check.py` não valem para elas. Teste `new_spells` PASS ao vivo para cada magia do lote. CI e modelos `--check` e `--today`. **Aberto em 22/12.** Figuras: o dono aprovou 21/21 classes e 189/189 magias, no Par 121 com HD desligado. Em 22/12 ele trocou as figuras de 265 e 382 (PR #855) e de 353, 361, 396, 414 e 420. As sete foram gravadas de novo em 23/12 (run [51452825369](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51452825369)). As que tiveram a posição do tiro corrigida (#867) foram gravadas em 24/12 (runs [51556255512](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51556255512) e [51556258800](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51556258800), `winpkg-174`). Falta o dono confirmar no jogo. O `craft_check.py` já faz a leitura completa, e a CI confere a lista de exceções no Par 121. O dono aceitou as 21 exceções da lista; nenhuma está pendente. As duas do Par 121 que mudam no Par 122 (321 e 371) voltam a ser avaliadas nele. As 21 figuras da lista e a limitação com HD ligado estão em [FIGURAS_MAGIAS_F2.md](FIGURAS_MAGIAS_F2.md). Bot: vale o run [51152045171](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51152045171) (`b0d205995`), com **19 PASS e 2 FAIL** em 21 bots. As 189 magias passaram em ao menos um bot, e 187 em todos. A 257 falhou no Berserker e a 396 no Shadowfist. As duas passaram em outras classes. O #862 ajustou a sonda das duas. O run [51434296857](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51434296857) (`b131230d9`) as repetiu em 23/12 e as duas passaram: 17 PASS, 1 FAIL (a 364 no Bone Lord, que passou no run anterior) e 3 SKIP. **Somando os dois runs, 189/189 passaram em todas as classes que as usam: a parte do bot está cumprida.** As cinco figuras trocadas no #881 vieram depois dos dois runs e só mudam o desenho. | O lote fica fora do beta. Entra num patch depois. |
| F3 | **Altar das Brasas, Temporada 1.** | Dev | `tests/altar_test.lua` passa. A equipe acende um altar num cliente e recebe a oferta. [Bot aprovado em servidor isolado](https://github.com/lucas1089/cinders-of-chaos/actions/runs/49346010498) com temporada e morte simuladas. Falta a sessão da equipe no cliente. | `altar_config.lua` fica `enabled = false`. Espera a primeira temporada depois do beta. |
| F4 | **PvP só opcional** (O986). O beta abre com `worldType = "pvp"`, `protectionLevel = 50` e a adesão ligada (`pvp_optin_config.lua` `enabled = true`). Decisão do dono em 2026-12-15. | Dev | O patch `0102-pvp-optin` está na main. O motor do beta precisa ser compilado com ele. Em 15/12, o [ensaio local](../server/README.md#pvp-by-choice-o986) zerou as 15 falhas em `pvp` e as oito em `no-pvp`. As partidas 1v1, 2v2 e 3v3 passaram nos dois modos com personagens sintéticos. O cliente local automatizado confirmou o botão, a espera e a persistência após reconectar. Falta a sessão humana no pacote do beta. | Contingência: `worldType = "no-pvp"`, com o mesmo motor e a arena. Siga o procedimento abaixo. Nunca abrir com PvP irrestrito. |
| F5 | **Rift Atlas no mapa do beta.** | Dev | Um bot de nível 100 sela uma fenda de tier 1 no mundo instalado e ganha um ponto. A janela abre pelo cartão Adventure e pelo HUD. **Conferido em 23/12.** No run [51161282885](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51161282885), a janela abriu pelo Adventure e pela função do botão do HUD, só com a aba certa. O personagem estava na cidade. O clique no HUD dentro de uma fenda ainda não foi visto. O `rift_combat` (#858) **falhou** no run [51170330613](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51170330613): o bot morreu três vezes, com 11 de 173 monstros mortos. No run [51403989508](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51403989508) (#895), o `rift_combat` deu **PASS** para um de seis bots. O Mystic de nível 100 selou a fenda em combate em 779 s de 1000 s, com duas mortes, e o Atlas foi de 0 a 1 ponto. **O teste deu o equipamento (TEST ONLY)**, escolha do dono em 23/12: peças Magic de conjunto do nível 100 (elmo, armadura, calças, arma à distância, mão secundária, amuleto e anel). As botas foram compradas no Gambler. O teste também deu poções e ouro. Os outros cinco bots perderam. O jogo recomenda nível 180 para ir sozinho. | Achar e corrigir antes do commit do beta: é o único atlas. |
| F6 | **Sendas Errantes** no beta. | Dev | O teste fechado `wandering_paths` dá PASS ao vivo. **Falhou em 24/12** no mapa da campanha, com três bots, no run [51683823063](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51683823063): o guia vendia caçadas ainda seladas e a campanha mandava o jogador de volta. O #939 e o O1134 consertaram isso. No run [51701845880](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51701845880), de 25/12, dois dos três bots passaram (Mystic 450 e Ranger 700). O Warrior 1000 matou 4 monstros dos 5 pedidos, sem a arma que comprou: a mochila dos bots não abria. O bot foi consertado (O1134). No run [51713867353](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51713867353), do mesmo dia, o Warrior usou a arma e passou, e o Ranger também. O Mystic matou 8 monstros em 15 segundos e não sobrou nenhum para o teste conferir. Nenhuma das caçadas durou os 2 minutos que o teste exige para julgar o ouro: o Ranger ficou acima do limite em 64 segundos, amostra curta demais para concluir. O teste agora caça pelo menos 125 segundos e só para com monstros à vista. No run [51724930019](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51724930019), ainda de 25/12, só o Warrior passou. O Mystic ganhou ouro a 6.220.057 por hora, contra o limite de 1.578.750, com 48 mortes. A suspeita é o goblin do tesouro, que vem no máximo uma vez por senda, mas o run não dizia de onde o ouro veio. O Ranger matou os monstros antes da segunda conferência. O teste agora mostra a origem de cada ouro, julga a caçada sem o tesouro do goblin e para de atacar na conferência. No run [51736242642](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51736242642), com seis bots, Warrior, Deadeye e Illusionist passaram. O Mystic 450 e o Juggernaut 700 ficaram acima do limite, com 6,9 e 2,6 vezes o ouro da curva, e o Ranger 700 não teve a segunda conferência. O ouro veio do saque comum, não do goblin. Os monstros extras que a senda chama davam o saque e a experiência sem o corte dos monstros da caçada; o jogo foi corrigido (O1134). No run [51747193093](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51747193093), com a correção, três de seis passaram. O ouro alto que restou vem do Loot Frenzy, o evento de sexta: ele aumenta o ouro de todas as caçadas, não só das Sendas. Num servidor local, em 25/12, com o evento desligado, nenhum dos seis bots passou do limite de ouro. Cinco passaram; o sexto parou num erro do teste, já consertado. O teste não julga mais o ouro em dia de evento de saque. As moedas do evento também foram cortadas: um monstro comum paga 2,8 vezes o normal na sexta, e pagava 7,7. Com esse corte e o evento ligado, os seis bots passaram no servidor local. **O dono decidiu em 25/12: entram no beta.** Falta uma pessoa jogar uma Senda antes da abertura. | Volta para `enabled = false`. O NPC Pathwarden some junto (#807). |
| F7 | **Correção da posição (O920).** Motor com 0100 e cliente com 0242. | Dev | Compilados. Testado com a latência real do Brasil. **Parte automática cumprida em 24/12**: o cliente andou pelo teclado num servidor real, com 120, 185 e 260 ms e perda de pacotes. As 528 posições conferidas bateram, sem nenhum reparo da rede de segurança (server/README.md "Walk tour (O1133)"). Falta uma pessoa andar no host do beta. | Bloqueia o beta: é a base do movimento. Vira B. |

Feito em 2026-12-11 (O984): **um atlas só no beta.** O Waystone Atlas e o Atlas das Brasas estão desligados pela chave.
Os testes de bot dos dois dão SKIP com o nome da chave. O cliente esconde a aba e o cartão do Waystone Atlas.
O motivo da escolha está em docs/BETA.md seção 3.4.

Procedimento da contingência do F4: trocar o servidor de `pvp` para `no-pvp`, antes ou durante o beta.
Trocar no meio do beta não encerra as guerras de guilda ativas.
Cada uma segue até o prazo escolhido, de até 168 h. No fim, termina sem vencedor, mesmo com placar parcial, e as duas apostas voltam inteiras, sem taxa.
Ofertas pendentes expiram em 24 h e devolvem a aposta. Em `no-pvp`, declarar e aceitar guerras são recusados.
Para encerrar antes, a equipe usa `/guildwar end, <id>`, com a mesma devolução.
Esse comportamento está implementado em `guildwar_core.lua` e `guildwar.lua` (coberto em `tests/guildwar_test.lua`).

## Bloqueios do beta (B)

| # | O quê | Quem | Como conferir |
|---|---|---|---|
| B1 | **Host do beta.** Núcleo rápido, 3 GHz ou mais, 16 GB, MariaDB em NVMe local. | Dono | Teste `fio` de docs/LAUNCH.md seção 2: poucos ms ou menos. |
| B2 | **Domínio e HTTPS.** | Dono | `curl -I https://<site>` dá 200 com certificado válido. |
| B3 | **Decisões do dono em docs/BETA.md.** Data do beta, duração, modo beta, cron das moedas, equipe. **Fechada em 22/12/2026.** Janela: 29/01 às 14:00 a 28/02 às 23:00. Modo beta desligado, 500 moedas de teste por conta e sem o cron das moedas: decididos no mesmo dia. Equipe: só o dono, nos três papéis. O dono também aprovou o horário (10.1) e o texto aos jogadores (10.5). | Dono | Nenhum "O dono decide" sem resposta. |
| B4 | **Lista de chaves conferida no commit do beta.** A tabela de docs/BETA.md seção 3.1 bate com os `_config.lua`. O `config.lua` instalado tem `worldType = "pvp"` (F4). | Dev | No app, abra Comandos > Ações rápidas > Servidor > Conferir lançamento e toque em Conferir beta. No terminal, use `chaos-ctl.sh launch-check --beta`. A consulta lê o servidor instalado. A linha `world_pvp` deve dar OK: `worldType = "pvp"` com `pvp_optin_config.lua` `enabled = true` e `protectionLevel = 50`. Na contingência do F4, `no-pvp` dá aviso com proteção 50. Outro nível dá falha. PvP aberto dá falha. A linha só lê a configuração e lembra o motor com o patch `0102-pvp-optin`. |
| B5 | **Carga no host do beta.** | Dev | O app não oferece este ensaio. Com o servidor fechado para jogadores, siga o roteiro B5 abaixo. Registre os resultados para 300 bots e confira a limpeza. |
| B6 | **CI verde e instalação limpa.** | Dev | Todas as checagens do CLAUDE.md. `install_all.py --dry-run`, a real, e uma segunda com 0 mudanças. Aberta. As três passagens ficaram verdes nos mapas `base` e `campaign` com o par 121, no [run 51166342222](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51166342222) do PR #852. Falta repetir no commit do beta: Actions > Clean install > Run workflow. As checagens do CLAUDE.md entraram na CI em 23/12 (#871). |
| B7 | **Motor e cliente da release.** Patches do servidor e do cliente até o último número, par do beta no windows-assets. | Dev, dono inicia | `windows-package.yml` no commit do beta. O cliente Windows e o Linux entram no servidor do beta. |
| B8 | **Chave do cliente.** `CHAOS_CLIENT_KEY` no GitHub e em `/etc/chaos/chaos.env`. | Dono | Um cliente de release entra. Um cliente de desenvolvimento é recusado. |
| B9 | **Pagamentos desligados.** | Dono, dev | No app, abra Comandos > Ações rápidas > Discord e pagamentos > Pagamentos (doações) e toque em Estado. Confira `pix_provider=off` e `paypal_provider=off`. No site instalado, `php <site>/plugins/chaos/pay/worker.php --status --site <site>` deve mostrar `Methods on: none`. Substitua `<site>` pela pasta que contém `config.local.php`. Revise a saída antes de compartilhar. Confira que Doar sumiu do cliente e do site. No código, `beta_config.lua` `payments = false` desliga Pix e PayPal no beta (#807), e o `pay-set` sincroniza o item do site (#811). Falta esta conferência no servidor instalado. |
| B10 | **Site no ar.** SMTP, reCAPTCHA, limite de requisições no servidor web (`limit_req` no nginx ou equivalente no Apache). | Dono, dev | Cadastro com captcha. E-mail de recuperação chega. |
| B11 | **Título "Beta Tester".** `beta_config.lua` `tester.windows` com a janela de janeiro. | Dev (**feito**: código em 12/12, primeira run verde em 23/12) | Uma conta que entra na janela aparece em `chaos_beta_testers`. **Passou no run [51472053981](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51472053981)** (`52bee6d85`): abre sexta 29/01/2027 às 14:00 e termina domingo 28/02/2027 às 23:00, com todas as conferências ok. Se a janela mudar, repita na CI: Actions > Beta window live > Run workflow (`beta-window-live.yml`). O servidor roda com o relógio nas datas da janela instalada. O resumo começa com a janela lida: compare com a decisão do dono, porque uma data errada na configuração não deixa a run vermelha. O título só aparece com `beta_config.lua` `enabled = false`, no lançamento. |
| B12 | **Teste de fumaça, qui 28/01, 20:00.** Servidor fechado para jogadores. | Dono | Entrar, loja com moedas de teste, orbe de criação, banco, baú, uma fenda e um ponto no Rift Atlas, uma masmorra, um bug reportado por conta normal. |
| B13 | **Backups e um ensaio de restauração.** | Dono destino e chave, dev | `backup.log` com dump e a linha `offsite: done`, e o ensaio de docs/LAUNCH.md seção 7 feito com essa cópia. `offsite: not configured` não vale. No app, Conferir beta mostra `offsite` como OK. Na CI, `ops-restore.yml` ensaia com dados inventados: não substitui o ensaio no host. |
| B14 | **Unidades systemd, watchdog, failsafe, alertas.** | Dev | `kill -9` do motor: liga de novo em até 7 s, com alerta (meta do dono, 22/12/2026). O mapa carrega depois. O código está pronto: no máximo 3 s do aviso e 3 s de espera, com teste. Falta medir no host do beta. `chaos_health.py --test-alert` posta. |
| B15 | **Firewall.** | Dev | `nmap` de fora: só as portas do jogo (ou fechadas se o túnel Cloudflare já assumiu o tráfego), 80, 443 e SSH (restrito). |
| B16 | **Equipe do beta: só o dono.** | Dono | Horário aprovado em 22/12 (docs/BETA.md seção 10). Falta postar o texto da 10.5. O dono abre o painel no servidor do beta. |

### Ensaio de carga e referência histórica (B5)

Use `python3 -I server/tools/loadtest.py` no host do beta antes de abrir o acesso aos jogadores.

1. Confira que não há contas `loadbot` (sobras: `python3 -I server/tools/loadtest.py cleanup`) e instale a sonda e o script de caça apenas para o ensaio.
   Registre as versões de `loadtest_probe.lua` e `loadtest_hunt.lua` e mantenha `pace` ativo.
   Use `server/tools/loadtest_hunt.lua` do commit do beta, sem edição. Copie para `data/scripts/zz_loadtest_hunt.lua`.
   **Pré-requisito:** essa versão precisa ter três itens que o `loadtest.py` exige com `--classes`.
   São a mana cheia a cada conferência, o bot virado para o alvo e a arma da classe nas mãos.
   Sem eles, as magias falham no servidor, a carga fica menor que a dos jogadores e o resultado vira um falso PASS.
   A versão de `933ab94aa` não tem os três. É o blob `98ea920a6`, alterado por último em `45c8fe644`.
   A versão com os três também traz `server/tests/loadtest_hunt_test.lua` e escreve `armed`, `faced` e `mana_used` na linha do minuto.
   O resto continua igual: alvo a até 5 sqm, cura abaixo da metade da vida, morte recusada e conferência a cada 2 s.
   Não recrie a cópia histórica com vida x3. Ela serve só para explicar a diferença com a referência abaixo.
   **Conferência antes do ensaio:** rode `setup` e `run` com `--count 30` e as opções dos passos 2 e 3, com `--duration 180 --ramp 1.5`.
   A rampa conta: os bots já lançam magias enquanto os outros entram. Com 30 bots, `--ramp 1.5` dá a mesma parcela do ensaio de 300.
   A mesma conferência roda na CI, no mapa da campanha: Actions > Load rehearsal live > Run workflow (`loadtest-live.yml`).
   Ela prova os lugares, as armas e as magias. Não mede o host e não substitui o passo no beta.
   Em 22/12, o run [51166047597](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51166047597) (`d41e0bd1a`) passou: 30 de 30 armados, 0 desconexões e 0 contas `loadbot` no fim.
   Foram 15,94 ataques e 4,09 suportes por bot por minuto. O ensaio de 300 no host do beta segue aberto.
   Comece o `run` logo depois de uma linha `[loadtest-hunt]` do log. Ela sai a cada minuto, e assim os 30 já entraram na próxima.
   Em cada linha com bots, `armed` deve ser igual a `bots`, e `faced` e `mana_used` devem passar de zero.
   A linha `[loadtest-hunt-bots]` antes dela traz `faced/mana_used` de cada bot. Cada nível precisa de ao menos um bot ativo.
   Os 30 bots cobrem as 13 classes e os quatro níveis do passo 2, com pelo menos seis bots caçando em cada nível.
   No relatório, divida `casts` e `support_casts` pelo número de bots e pela duração do `run` em minutos.
   A referência dá 15,8 ataques e 3,8 suportes por bot por minuto, ou 79 e 19 por segundo com 300 bots.
   O relatório conta as magias enviadas. O `mana_used` mostra que o servidor aceitou e cobrou as magias.
   Se algum valor ficar abaixo de 90% da referência, corrija antes do ensaio. Repita a conferência no ensaio de 300 bots.
   Se o ensaio de 300 ficar abaixo disso, ele não substitui a referência e o B5 continua aberto.
2. Em `setup` e `run`, use `--count 300 --server-data SERVER_DIR --levels 100,300,600,1000`
   e `--classes "Elementalist:5,Berserker:4,Mystic:3,Beastmaster:3,Inquisitor:2,Bone Lord:2,Lich:1,Illusionist:1,Warrior:1,Deadeye:1,Thief:1,Monk:1,Samurai:1"`.
   `SERVER_DIR` contém `config.lua` e a pasta `data`. Com classes, o script lê dali as posições e ignora `--spread`.
   No mapa da campanha, os lugares saem dos spawns do próprio mapa, com monstros entre a metade e o nível do bot.
   O `setup` escreve `campaign map ...: hunting places by level`. Se um nível não tem lugar, `setup` e `run` param e dizem qual.
3. Em `setup`, acrescente `--power 1.6 --town-share 0.1`. Em `run`, use `--hunt --pull 8,6 --duration 600`
   e informe `--server-pid PID --server-log ARQUIVO` para medir a CPU da thread do jogo e ler a sonda.
   Use a chave de B8 pela variável protegida `CHAOS_CLIENT_KEY` e a versão da release em `--client-build N`.
   A chave de desenvolvimento do ensaio antigo é recusada em B8.
4. A duração começa após a entrada gradual dos bots. Descarte o primeiro minuto dos dez medidos.
   Calcule a mediana, o p90 e o pior valor dos `lag_p95_ms` das janelas restantes no log da sonda.
   O resumo automático usa outro recorte e omite o p90 dessas janelas.
   Registre a máquina que executou os bots, o mapa, os patches, `slowTaskLogMs` e os indicadores abaixo.
5. Ao terminar, execute `cleanup`, confirme na saída `loadbot accounts left: 0` e retire os scripts de teste antes da abertura.

O [relatório de `01330d01`](https://github.com/lucas1089/cinders-of-chaos/blob/01330d0165aa48eacaa98e64079af6700dd93633/server/README.md#L4542-L4579)
mediu 300 bots, 73% com classes de área, com `pace` ativo e o filtro de saque corrigido. O servidor e os bots dividiram 4 vCPUs de 2,1 GHz.
O mapa completo tinha cerca de 98,5 mil monstros vivos. O motor usava os patches 0001 a 0039 e `slowTaskLogMs = 50`.
O beta usa o mapa da campanha, motor com patches até 0102 ou posteriores e o host de B1.
A cópia histórica do script de caça triplicava a vida e curava abaixo de 75% a cada 250 ms.
Na base `933ab94aa`, o script cura abaixo de 50% e impede a morte. A frequência de golpes letais muda o custo do ensaio.

| Ensaio | Atraso médio | p95 por janela de 5 s em ms (mediana / p90 / pior) | Máximo | Janelas ≥ 500 ms | CPU da thread do jogo em um núcleo (média / p95) |
|---|---:|---:|---:|---:|---:|
| `a+fix` | 59,2 ms | 103 / 153 / 191 | 364 ms | 0 | 77,0% / 94,9% |
| `a+fix+perf` | 60,5 ms | 107 / 169 / 252 | 327 ms | 0 | 79,2% / 96,8% |

Esses valores servem para comparação. O relatório não define um limite de aprovação para o beta.

## Deveria (S)

| # | O quê | Quem | Como conferir | Plano B |
|---|---|---|---|---|
| S1 | **Roteiro da primeira hora** (O379) com 3 a 5 pessoas de fora, sem ajuda. | Dono, dev | O funil medido. | Medir no beta. |
| S2 | **Esconder menus fora do beta.** Todo sistema desligado não mostra cartão. | Dev | `check_topbar_tree.py` e uma volta pelo menu com um personagem novo. **Cumprido em 24/12**, run [51689119629](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51689119629): personagem de nível 1, 110 telas no computador e no celular, nenhum sistema desligado com cartão. | Lista de "ainda não" na nota de patch. |
| S3 | **Discord e convite.** | Dono | O link da barra do cliente abre o convite. | Link só no site. |
| S4 | **Fila de espera visível.** | Dev | Com o servidor cheio, o cliente mostra a posição. Em código: src-patch 0105 (posição contada da frente da fila e o total na mensagem) e o módulo `client_chaos_loginqueue` ("Você está na posição N de M na fila."). O src-patch 0106 renova o tempo de espera a cada nova tentativa (a base apagava o jogador da fila e ele voltava ao fim). Parte automática cumprida em 22/12: o run [51158282618](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51158282618) passou com o motor `winpkg-172`, que tem os dois patches. O servidor tinha 2 vagas e a fila, 3 bots. As posições andaram certo e dois entraram. Em 25/12 a janela foi vista no cliente real, num servidor local com 2 vagas, em português e em inglês: ela mostrou a posição, a fila andou e o cliente entrou no jogo sozinho quando chegou a vez. O fim da linha em inglês saía cortado e foi corrigido. Falta uma pessoa ver, na sessão humana. | Aviso no site. |
| S5 | **Alerta de fluxo de ouro** para personagem novo. | Dev | [Servidor descartável](https://github.com/lucas1089/cinders-of-chaos/pull/699) validou `gold_alert` a partir de 100 mil de ouro até o nível 30, com destinatário conectado e desconectado. A falha de crédito offline gerou `credit_unconfirmed`. | Revisar os registros do servidor. A tabela `chaos_bank` guarda estrelas, não ouro. |
| S6 | **Nota de patch do beta e lista de problemas conhecidos.** | Dev | Rascunho bilíngue pronto em `server/data/patchnotes/_2027-01-29.md` e `_2027-01-29.pt-br.md` (oculto por `_` até o commit do beta em 22/01; validado em `patchnotes_test.lua` e, no glossário pt-BR, em `check_pt_terms.py`). Falta revisar após o congelamento de 08/01, renomear sem `_` e confirmar a abertura na primeira entrada. | |
| S7 | **Atualizador assinado.** | Dono | `make_update_manifest.py verify` passa. | Baixar o cliente inteiro. |

## Antes do lançamento (L)

| # | O quê | Quem | Como conferir |
|---|---|---|---|
| L1 | **Wipe** de docs/BETA.md seção 9, ensaiado antes numa cópia. | Dev, dono | `launch_wipe.py --verify` sai 0. |
| L2 | **Pagamentos reais.** Sandbox, depois uma doação real de cada e o reembolso. | Dono, dev | docs/LAUNCH.md "Donations". |
| L3 | **Revisão jurídica** dos textos legais. | Dono | Assinatura do advogado. |
| L4 | **Decidir os atlas do lançamento.** Ligar o Atlas das Brasas e esconder os dois antigos, ou manter o Rift Atlas. | Dono | Decisão escrita em docs/ENDGAME_ATLAS.md. |
| L5 | **Lotes de magias que ficaram fora** do beta. | Dev | Cada um passa o mesmo portão F2. |
| L6 | **Perda na morte** medida no beta. | Dono decide | Horas perdidas por morte perto do 1000. |
| L7 | **`maxPlayers` do lançamento** com os dados do pico do beta. | Dono decide | Laço do jogo e lag no pico. |
| L8 | **Beta desligado.** `beta_config.lua` `enabled = false`, cron das moedas apagado. | Dev | Conta nova não ganha moedas. |

## Nunca rodou com jogadores reais

O beta é o primeiro lugar para isto. Os itens marcados em docs/BETA.md seção 8 têm horário marcado.

| O quê | O que já rodou | O que falta |
|---|---|---|
| Mapa da campanha | Montado offline, auditado, bots em servidor descartável (matriz de 27/12 com todos os atos concluídos por bot, II a VI com experiência 3x; a caminhada por todas as zonas e cidades confirmou os 223 lugares no run [52406017053](https://github.com/lucas1089/cinders-of-chaos/actions/runs/52406017053)) | Jogadores andando nele (F1 antes) |
| Raide, Presságios em grupo, campo de batalha 5v5+, Descida em grupo, fendas em grupo, Marchas | Solo, simulado, bots em modo fechado | Um grupo real |
| Detecção de bots | Traços sintéticos, bots de teste | Taxa de falso positivo com jogadores |
| Rift Atlas | Testes, bots de fenda | Uma semana de jogadores reais |
| Magias novas que entrarem | Testes, bot, vídeo | Uso e dano reais |
| Altar das Brasas, se entrar | Testes, equipe, bot | Uma temporada com jogadores |
