# Cinders of Chaos: painel do dono

Nota pessoal. O que falta, o que lembrar, onde achar cada coisa.
O guia do jogo para jogadores agora está em [docs/GAME_GUIDE.md](docs/GAME_GUIDE.md).

## Datas

| Data | O quê |
|---|---|
| 31/10/2026 15:00 | Beta, primeiro fim de semana (já passou) |
| 07/11/2026 15:00 | Beta, segundo fim de semana (já passou) |
| Sex 29/01/2027 14:00 | Abertura prevista do beta (horário de Brasília, docs/BETA.md) |
| Dom 28/02/2027 23:00 | Encerramento previsto do beta (horário de Brasília) |
| Entre o beta e o lançamento | Wipe completo do beta (a tabela `chaos_beta_testers` fica) |
| Data em aberto | Lançamento. Começam a Season 1, a Season 1 de PvP e o Founder Pack. Para fixar a data: uma linha em `launch_config.lua` (docs/LAUNCH.md) |
| 4 semanas depois do lançamento | Fim do Founder Pack, nunca mais volta |
| 30 dias depois do lançamento | Fim do bônus de 15% dos criadores |
| 8 semanas depois do lançamento | Fim da Season 1 de PvP |
| 13 semanas depois do lançamento | Fim da Season 1 |
| Dia seguinte ao fim da Season 1, 15:00 | Season 2 (planejada) |

Patch notes toda quarta. Weekend Ritual toda sexta 18:00 até domingo 23:59, boss no sábado 19:00.

## Só eu posso fazer

### Antes do beta (abertura prevista para 29/01/2027 14:00; os fins de semana de 31/10 e 07/11 já passaram)
O que o repositório não prova (estado do VPS, chaves) fica aberto até você confirmar.
- [ ] Servidor do beta com o código do título "Beta Tester" desde o primeiro fim de semana.
- [ ] Fuso do VPS em São Paulo: app admin, aba Comandos > Ações rápidas > Sistema (VPS) > Saúde e espaço > Ver fuso horário, depois Ajustar para São Paulo, depois reiniciar o jogo (Painel > Servidor). No shell: `chaos-ctl.sh timezone` e `chaos-ctl.sh timezone set` (ou `sudo timedatectl set-timezone America/Sao_Paulo`).
- [ ] Antes de ligar o servidor do lançamento: app admin, aba Comandos > Ações rápidas > Servidor > Conferir lançamento > Conferir (shell: `chaos-ctl.sh launch-check`). Nenhuma linha FAIL.
- [x] Mandar a posição (x, y, z) ou a área das escadas sem descida. Feito: a captura de 26/10 virou o O264 (445 destinos sem chão achados por ferramenta e corrigidos, posição exata da captura sem confirmar; ROADMAP).

### Antes do lançamento (data em aberto)
- [ ] Decisões em aberto antes do lançamento (maxPlayers, parte dos criadores, wipe depois do lançamento, Founder Pack): lista em [docs/OWNER_TODO.md](docs/OWNER_TODO.md), seção "Open owner decisions before launch".
- [ ] Testar ao vivo o que entrou em 29/10: Loot Bag com mais de 250 itens (páginas), janela de cosméticos, TRY ON da loja, `/weekend status|off|on`, stash sem piscar, salvage de um clique.
- [ ] Certificado de assinatura de código (SSL.com IV ou OV com eSigner). Credenciais só como secrets do GitHub.
- [ ] Testar o launcher no Windows. Instalar fora de `C:\Program Files`.
- [ ] Testar "Publicar update" no app admin com um update que troca o `chaos.pack` (timeout de 30 s).
- [ ] Baixar e testar o app de gestão: GitHub > Releases > a `admin-desktop-v*` mais nova (hoje `admin-desktop-v0.4.1`, de 08/11) > `cinders-admin.exe`.
- [ ] Advogado: Termos de Doação seção 7 (15% dos criadores na janela de lançamento) e as outras cláusulas de [docs/OWNER_TODO.md](docs/OWNER_TODO.md).
- [ ] Discord: criar o servidor, ativar Comunidade, colocar o ícone e o banner (`website/art/`), webhooks do jogo, link em `CHAOS_DISCORD_URL`. Convite atual: https://discord.gg/xmGEdHxFM (17/12/2026). Ele expira por volta de 16/01/2027, antes do beta: troque por um convite sem validade.
- [ ] Domínio, hospedagem com proteção DDoS, SMTP, reCAPTCHA, Mercado Pago e PayPal ao vivo, chaves do updater e do client. Lista completa em [docs/OWNER_TODO.md](docs/OWNER_TODO.md).
- [ ] Lugar no hub para assinantes: precisa de tiles novos no mapa.

### APK (em espera desde 02/12/2026, O833)
O cliente Android e o cliente Unity estão em espera: o site e os textos dos jogadores não falam deles.
- [ ] Conta de desenvolvedor do Google com verificação (regra de apps fora da loja no Brasil desde 09/2026).
- [ ] Guardar o backup offline da keystore de release do APK.

## Em andamento

| Item | Estado |
|---|---|
| O312 App de gestão no PC | Fase 1 pronta. Falta: ao vivo, cards de status e métricas, reload por arquivo, updates assinados |
| O313 APK do jogo | Em espera (O833, 02/12/2026). Plano em [docs/ANDROID_CLIENT.md](docs/ANDROID_CLIENT.md) |
| O314 Launcher | Pronto no código, com abas de notícias e changelog. Falta testar no Windows |
| O320 Criadores | Kit de streamer sendo feito (overlays, banners, guia) |
| O323 Hunts | Avisos de caveira nas passagens para áreas mais fortes |
| 147 Tradução | Todo texto do client por `tr()`, pt-BR |
| O110 Bots de teste | Cobertura em andamento |
| O86, O186 | Bugs sem causa achada (summons, Auto setup) |
| 113, 188 | Shaders e prévia de cosméticos sem teste num client real |

Lista completa: [ROADMAP.md](ROADMAP.md).

## Ideias para depois
- Bot próprio do Discord (canais, cargos e avisos automáticos).
- Nível mínimo nas passagens de hunt extremas (ver docs/HUNT_TRANSITIONS.md quando existir).
- Pair 57 para restaurar as 13 roupas das rifts.
- Prévia da moldura de nome no mapa já existe. Ícone na lista de online: o client não tem lista.
- Mais ideias em [docs/IDEAS.md](docs/IDEAS.md).

## Lembretes
- Preços: 1 coin vale uns R$ 0,10. Tabela em [docs/PRICES.md](docs/PRICES.md).
- Pacto Completo 499 / 1350 / 2500 coins (30 / 90 / 180 dias). Pact ou Premium sozinho 299.
- Não pay to win: a loja nunca vende poder, orbs de sorte nem itens prontos ([página de fair-play](website/overlay/plugins/chaos/fairplay/fairplay_data.json)).
- Personagem permanente nunca sofre wipe depois do lançamento. Temporadas são personagens separados e opcionais.
- Para cada passo no VPS, procurar primeiro o botão no app admin ([docs/ADMIN_APP.md](docs/ADMIN_APP.md)).
- Bugs dos jogadores: app admin > Painel > Bugs e sugestões > Copiar tudo, e colar para o Claude.
- Nunca nomes de outros jogos ou servidores no repo (`check_names.py`).

## Onde está cada coisa

| Assunto | Arquivo |
|---|---|
| Tarefas do dono para o lançamento | [docs/OWNER_TODO.md](docs/OWNER_TODO.md) |
| Plano e passos do lançamento | [docs/LAUNCH.md](docs/LAUNCH.md), [docs/BETA.md](docs/BETA.md) |
| Segurança | [docs/SEGURANCA.md](docs/SEGURANCA.md) (plano), [docs/SECURITY_CHECKLIST.md](docs/SECURITY_CHECKLIST.md) (preparo da VPS) |
| Classes | [docs/CLASSES.md](docs/CLASSES.md) |
| Sistemas do servidor | [server/README.md](server/README.md) |
| Módulos do client | [client/MANIFEST.md](client/MANIFEST.md) |
| Site | [website/README.md](website/README.md) |
| Launcher | [launcher/README.md](launcher/README.md) |
| App de gestão no PC | [desktop/README.md](desktop/README.md) |
| GMs | [docs/GM_HANDBOOK.md](docs/GM_HANDBOOK.md) |
| Créditos | [docs/CREDITS.md](docs/CREDITS.md) |
| Comandos e checagens da CI | [CLAUDE.md](CLAUDE.md) |
