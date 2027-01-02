# Cinders Admin: o app Android do servidor

Controla a VPS pelo celular. Nada fica aberto na internet: o app fala SSH com a sua VPS, com uma chave que nasce e fica
só no celular. Código em `android/`, parte do servidor em `server/deploy/chaos-ctl.sh`.

## O que o app faz

Visual escuro e quente, a mesma rampa de cinzas do app do PC (`desktop/src/theme.rs`). Brasa só no botão principal e no ponto do servidor no ar; dourado só na aba selecionada. Títulos em texto normal, ícones de traço fino num tamanho só. Quatro abas embaixo:

| Aba | Para quê |
|---|---|
| Painel | Estado do servidor em texto colorido (no ar, parado, falhou, ligando, sem serviço; no ar leva o ponto brasa), há quanto tempo está no ar, jogadores (toque: quem está online, com a classe), erros desde o último início (toque: abre os erros), memória e disco com barra, carga, último backup. Puxe para baixo para atualizar; atualiza sozinho a cada 30 s (muda em Config). Botões grandes: Ligar, Desligar, Salvar, Reiniciar, Reiniciar em… (1 a 15 min, com aviso aos jogadores), Backup. Os perigosos pedem confirmação; a resposta aparece num cartão, em português, com os detalhes escondidos e os botões **Copiar** e **Compartilhar** (uma resposta grande, como o log dos testers, vai como arquivo .txt para salvar ou anexar). Cartões **Atualizar servidor** e **Recompilar engine** (abaixo) |
| Comandos | Ações rápidas: aviso para todos, expulsar, abrir e fechar o login, versão por tag (layout padrão), **Taxa de XP**, **Par do cliente**, **Contas** (criar, trocar senha), **Saúde e espaço** (verificar, limpar sobras, ver backups, ver e ajustar o fuso horário), **Conferir lançamento** (a lista do lançamento contra o servidor instalado), **Servidor como usuário chaos** (Ver, Corrigir, Corrigir e reiniciar, Log do reinício), **Testers** (iniciar, parar, status, relatório, log das ações, apagar, contar como jogadores), **Site e update do client** (reinstalar o site, publicar o update de uma release). Painel do jogo: todos os comandos do painel de admin, por categoria, com busca e formulário (Chaos Coins: Store > Give Chaos Coins; grupo/GM: Players > Set group) |
| Logs | Console, Erros, Updates (servidor, publicação do client, instalação do site), GM e Terminal. GM: os logs de comando do staff (`data/logs/<nome> commands.log`, mais novo primeiro) e o registro do painel de admin (tabela `chaos_admin_log`), de todos ou de um membro do staff. Fonte monoespaçada, 50 a 500 linhas, Acompanhar (recarrega a cada 5 s), copiar. Erros: só desde o último início do servidor, linhas iguais juntas com a contagem (×56); "Incluir inícios anteriores" mostra os antigos, cada um com a data do início. "Limpar lista" (`errors clear`) zera a lista e o contador do Painel: só contam os erros novos; o log do servidor não é apagado. Terminal: qualquer comando na VPS, a pasta é guardada, botão `sudo -n` |
| Config | Endereço, porta, usuário, caminho do chaos-ctl.sh, personagem admin, intervalo do painel. Chave: gerar, mostrar, copiar, compartilhar, copiar o comando de instalação. Impressão digital da VPS com o botão Esquecer. Testar conexão |

Erros comuns viram frases claras: chave recusada, VPS sem resposta, porta fechada, impressão digital mudou, sem sudo,
script fora do caminho, unidade do systemd que não existe (código 5), cliente do banco ausente (código 127).

## Layout compacto (O798)

Pedido do dono (2026-11-29): "Em vez de deixar todos os textos abertos do jeito que está, coloque botões para abrir certas
coisas." Precisa do APK novo (Config > Atualização do app). Os botões rodam os mesmos comandos de antes; só a arrumação
mudou.

- **Cartões fechados.** Cada cartão aparece numa linha: ícone, título, uma linha de estado quando o cartão tem uma
  (servidor, atualização, testers rodando, atualização automática ligada) e a seta. Toque na linha para abrir; toque de
  novo para fechar. O app lembra quais cartões você deixou abertos.
- **Painel.** O bloco do estado (servidor, jogadores, erros, memória, disco, carga, backup) fica sempre aberto em cima.
  O cartão Ações começa aberto; Atualizar servidor, Recompilar engine, Atualização automática, as métricas, Novos
  jogadores, Saúde do jogo, Relatório de equilíbrio e Bugs e sugestões começam fechados.
- **Ajuda.** Os textos longos de explicação ficam escondidos. Dentro do cartão aberto, toque em **Ajuda** para ver.
- **Mais.** O que é raro ou perigoso fica em **Mais**, no fim do cartão aberto, com a mesma confirmação de antes. Por
  exemplo: Voltar versão, Apagar os testers, o modo fechado dos testers, Novo endereço do mapa, Reiniciar VPS, Limpar
  sobras, Ajustar para São Paulo, Desfazer (unidade antiga), as chaves e os webhooks do Discord e dos Pagamentos.
- **Comandos > Ações rápidas.** Os cartões ficam em sete seções: **Servidor** (Versão do servidor, Login, Taxa de XP,
  Modo beta, Recarregar uma tabela, Conferir lançamento), **Jogadores** (Aviso para todos, Expulsar, Assistir jogador,
  Contas), **Testers e bots** (Testers, Bots de jornada, Mapa dos bots, Detecção de bots), **Mapa e conteúdo** (Mapas
  pedidos, Casas do mapa, Itens das casas, Mundo gerado, Dados de spawn), **Cliente e site** (Par do cliente, Site e update do client, Serviços da tela
  de login), **Discord e pagamentos** (Discord, Bot do Discord, Ember, Pagamentos) e **Sistema (VPS)** (Saúde e espaço, VPS,
  Serviços, Servidor como usuário chaos, Ids largos de magia). A fileira de botões no topo (Todas, Servidor, Jogadores...) mostra só uma seção.
- **Busca.** O campo "Buscar ação" acha um cartão pelo título ou pelo texto dos botões, em todas as seções, sem ligar
  para acento ou maiúscula ("deteccao" acha Detecção de bots, "testers" acha Testers). O X limpa a busca.
- **Config.** Os cartões também fecham; Servidor, Chave SSH e Primeira vez começam abertos enquanto o app não está
  configurado.

Os caminhos desta página seguem a seção: Comandos > Ações rápidas > Testers e bots > Testers, por exemplo.

## Aba Comandos (o painel de admin inteiro)

Banir, dar itens, premium, spawn, eventos e tudo que o painel de admin do jogo faz. O app pede ao jogo a lista de
comandos do seu grupo e monta o formulário de cada um (texto, número, caixa, escolha, jogador, posição, IP).

1. Aba **Config**, campo **Personagem admin**: o nome de um personagem seu com grupo de admin. Salvar.
2. **O personagem não precisa estar online.** Os comandos rodam como ele, com o grupo dele: grupo 4 ou mais vê
   os comandos, ações perigosas pedem grupo 5 ou 6. Os limites do painel continuam valendo. Offline, só as ações que
   dependem do corpo do personagem no mapa (posição, teleporte, modo fantasma, velocidade) respondem "precisa do
   personagem no jogo"; as outras (banir, itens para outro jogador, premium, eventos, servidor) funcionam normal.
3. Aba **Comandos**, **Painel do jogo**, **Atualizar lista** (até 15 s). Toque numa categoria, depois no comando,
   preencha e **Executar**. A busca procura em todas as categorias.
   Ações marcadas como perigosas pedem confirmação. A resposta do jogo aparece abaixo.

O pedido vai por `chaos-ctl.sh catalog NOME` e `chaos-ctl.sh panel NOME ACAO JSON`: o script grava uma linha em
`remote.cmd`, o jogo executa pelo mesmo caminho do painel (com registro no log de admin) e responde em `remote.result`.

## Atualizar servidor (Painel)

O pedido do dono (2026-10-21): "um botão que busca no GitHub e, se for mais novo, aplica o update e reinicia o
servidor; também o client e os downloads do site". Para o kit Linux (`/opt/chaos-trial`).

1. **Verificar** (`chaos-ctl.sh update-check`): busca o ramo `CHAOS_UPDATE_BRANCH` (padrão `main`) e mostra os commits
   novos (a primeira linha de cada), a release instalada e a mais nova (`winpkg-N` de `CHAOS_RELEASE_REPO`), o update
   do client publicado, a release dos downloads do site, se o site mudou e a linha **Mapa**: a versão do mapa mestre
   (o mapa editado pelo dono, `server/README.md` "Map master") contra a instalada.
2. **Aplicar e reiniciar** (confirmação: os jogadores são desconectados). Caixas, todas marcadas: publicar o update do
   client, trocar os downloads do site, reinstalar o site se o código dele mudou. O app mostra o passo (1 a 10) com uma
   barra e as últimas linhas do log, lendo `update-log` a cada 4 s, e no fim um cartão: concluída, concluída com avisos,
   falhou, ou falhou e voltou à versão anterior. Se o app fechar, o Painel retoma o acompanhamento ao abrir.
3. **Voltar à versão anterior** (`update-rollback`): engine, `config.lua`, `data/`, o mapa (se a última atualização o
   trocou), o commit e os downloads de antes.

O que roda na VPS (`server/deploy/chaos_kit_update.sh`, em segundo plano, com trava: um por vez):

| Passo | O quê |
|---|---|
| 1 verificar | checkout sem mudanças locais e sem commits fora do GitHub; a release `winpkg-N` mais nova com o `CindersOfChaos-Server-Linux.tar.gz` |
| 2 baixar | só quando a release é mais nova que a instalada: download https, tamanho igual ao do GitHub, SHA-256 mostrado e comparado com o do GitHub, só o `server/tfs` sai do tar (caminhos conferidos), `ldd` sem biblioteca faltando. Qualquer falha aqui: nada mudou |
| 3 mapa | o mapa mestre (`world/` do ramo `CHAOS_MAP_BRANCH`, padrão `windows-assets`): se a versão é mais nova que a do mapa instalado, baixa só `world/` (fetch raso sem blobs), confere cada parte com o `SHA256SUMS` e o mapa inteiro com o `MAP_MASTER.json`. Sem mapa mestre: nada. Falhou: nada mudou (`--no-map` pula) |
| 4 backup | `backup.sh` com o servidor no ar (salva antes): dump do banco e `config.lua` + `data/` |
| 5 instalar | guarda as taxas de XP, checkout do ramo, e instala numa **cópia** da pasta do servidor (`server.new`, ao lado dela): troca o `tfs` (o antigo fica `tfs.antes-N`), troca o mapa pelo mapa mestre novo (o antigo fica em `$KIT/map-backups/<mapa>.otbm.<data-hora>`, os 3 mais novos), `install_all.py --no-sql`, devolve as taxas. **O jogo continua no ar nesse passo** (são os minutos do `install_all.py`). Se a instalação falhar na cópia: "falhou", o servidor nunca parou e o checkout volta ao que era. Sem espaço para a cópia (ou `CHAOS_STAGING=0`): o jeito antigo, servidor parado, instalando na pasta de verdade |
| 6 banco | para o servidor (ele salva todo mundo), leva para a cópia o que o jogo mudou na pasta de verdade desde a cópia (arquivos que só o jogo mexeu; um arquivo que o jogo e a instalação mudaram recusa a troca: "falhou", o servidor liga de novo, nada mudou), troca as pastas (`server.new` vira `server`, a antiga fica `server.old`), arquivos auxiliares do kit, dono da pasta = usuário da unidade, liga o servidor (o MariaDB do kit roda dentro da unidade), espera o banco, `install_all.py --only sql`, reinicia (o motor sobe com as tabelas novas). **É aqui que o jogo fica fora do ar** |
| 7 conferir | unidade ativa e "Server Online" no log em até 15 min. Falhou nos passos 6 e 7: volta sozinho (renomeia `server.old` de volta, em segundos; sem troca de pastas: engine, `config.lua` e `data/` do backup, o mapa do `map-backups`), commit anterior, liga e confere de novo |
| 8 client | `publish_client_update.sh winpkg-N` se a release é mais nova que o update publicado |
| 9 downloads | `CindersOfChaos-Client-Windows.zip` e `CindersOfChaos-Client-Linux.tar.gz` em `CHAOS_DL_DIR` (padrão `/var/www/chaos/dl`): nome temporário, tamanho e SHA-256 conferidos, o antigo fica como `NOME.prev`, troca atômica; `NOME.sha256` e `downloads.json` (a página de downloads mostra release, data, tamanho e SHA-256) |
| 10 site | `website/install_site.sh CHAOS_ENV CHAOS_SITE_ENV` se `website/` mudou e `/etc/chaos/site.env` existe |

Passos 8 a 10 nunca desfazem o servidor: uma falha neles termina com "concluída com avisos".

**Taxas de XP.** O passo `lategame` do `install_all.py` reescreve a tabela `experienceStages` do `config.lua` com a da
release, o que apagava um x10 posto à mão. Agora a atualização guarda a tabela e as linhas `rateExp`, `rateSkill`,
`rateLoot`, `rateMagic`, `rateSpawn` antes (`chaos_config_rates.py save`) e devolve depois (`restore`); o log diz o que
voltou. Uma tabela nova da release (`late_game.py`) só entra com Taxa de XP > Voltar ao padrão (ou um x N de novo).

**Banco.** A volta automática não mexe no banco: os arquivos `server/sql/*.sql` só criam tabelas e colunas que faltam,
e a versão anterior roda com elas. Restaurar um dump é o "Incident runbook" do `docs/LAUNCH.md`.

Configuração em `/etc/chaos/ctl.conf` (veja `server/deploy/ctl.conf.trial.example`): `CHAOS_KIT_DIR`,
`CHAOS_UPDATE_BRANCH`, `CHAOS_RELEASE_REPO`, `CHAOS_DL_DIR`, `CHAOS_SITE_DIR`, `CHAOS_SITE_ENV`, `CHAOS_BOOT_TIMEOUT`,
`CHAOS_KIT_STATE` (estado: `/var/lib/chaos/kit-update/state`, com a release instalada). Na primeira vez a release
instalada é desconhecida: o passo 2 baixa a mais nova e, se o `tfs` for igual ao instalado, só anota o número.

## Recompilar engine (Painel)

O pedido do dono (2026-11-08): "Pode montar o botão de recompilar no app". O engine do servidor (o `tfs`, com todos os
patches de `server/src-patches/`, hoje até o 0092, a Rune Bag usada de dentro da purse) é compilado no GitHub Actions pelo workflow manual
`windows-package.yml`, que publica a prerelease `winpkg-N` com o `CindersOfChaos-Server-Linux.tar.gz`. Antes, alguém tinha
de abrir a página do workflow e rodá-lo. Agora o cartão **Recompilar engine** (Painel no app do celular; Atualizações >
Recompilar engine no app do PC), logo abaixo de Atualizar servidor, faz isso e acompanha.

O caminho inteiro, sem terminal:

1. **Recompilar** (confirmação: leva de 20 a 60 minutos no GitHub, a primeira vez ou depois de uma mudança grande pode
   passar de uma hora; o jogo segue no ar e nada é trocado no servidor). A VPS pede ao GitHub o workflow na branch
   `CHAOS_UPDATE_BRANCH` (`chaos-ctl.sh engine-build start`).
2. O cartão mostra o estado e se atualiza sozinho a cada 20 s enquanto a rodada está na fila ou rodando: na fila, compilando
   há N min (com o job e o passo), pronto, falhou (com o job e o passo que falharam) ou cancelada. Pode fechar o app: a
   compilação continua no GitHub e o cartão retoma ao abrir. **Atualizar estado** pergunta na hora; **Ver passos** mostra os
   jobs da rodada, os passos que falharam e o histórico das partidas (o log completo fica na página da rodada no GitHub).
3. Terminou e a release é mais nova que a instalada: o cartão diz "Pronto: winpkg-N tem o engine novo" e aponta para
   **Atualizar servidor**. Lá, Verificar mostra `Servidor (engine): winpkg-A → winpkg-N` e Aplicar e reiniciar instala o
   engine com backup, reinicia e confere, como sempre. O botão Recompilar nunca troca nada no servidor.

Só uma rodada por vez: com uma na fila ou rodando, Recompilar é recusado (também quando a rodada foi aberta na página do
GitHub). Se uma rodada falhar, nada mudou; corrija o motivo (o job e o passo estão no cartão) e rode de novo.

Logs > Updates mostrava só "404" (O591): cada atualização zera o seu log ao começar, e com o repositório privado e sem token
o único conteúdo era o erro do GitHub. Agora `update-log` e `publish-log` (`chaos-ctl.sh`, `show_log`) dizem em uma frase quando
o log ainda não existe ("no update log yet ... no update was run") ou está vazio, mostram o log, e quando ele termina num 404 /
`curl: (22)` sem a palavra do motivo (`private-repo:`, `token-refused:`, `no-access:`) juntam a dica: salve o token
(**Definir token do GitHub**) e rode a atualização de novo. Os dois apps leem os mesmos comandos; a tabela do app do PC não mudou.

### Repositório privado e o token do GitHub (O530, uma vez)

O repositório `lucas1089/cinders-of-chaos` é **privado** (2026-11-12). Sem login, o GitHub responde 404 a tudo: o `git fetch`
da VPS, a lista de releases, o download dos pacotes e o auto-atualizar do app do PC. A VPS guarda **um** token e todo
acesso ao GitHub passa por ele (`server/deploy/chaos_github.sh`). O token nunca sai da VPS: nem o app do PC nem o
celular têm token.

O que usa o token: Atualizar servidor (`update-check`, `update-apply`, `update-downloads`: git fetch, releases, o pacote do
engine e os downloads do site), `update TAG` (git fetch), Publicar update do client / app Android / client Unity (o zip da
release), o download do par de sprites (`spectate-pair fetch`), Recompilar engine (Actions) e o auto-atualizar do app do PC
(a VPS pede o endereço do arquivo e o app baixa de lá; a assinatura Ed25519 continua sendo a trava). Os jogadores não usam
nada disso: o client, o launcher, o APK e os downloads do site saem da própria VPS, sem GitHub e sem token.

Crie um token que só serve para isto:

1. GitHub > sua foto > Settings > Developer settings > Personal access tokens > **Fine-grained tokens** > Generate new token.
2. Nome: `cinders-vps`. Expiração: a que preferir (90 dias, por exemplo; ao vencer o app diz "O GitHub recusou o token" e
   basta definir outro). Resource owner: a conta dona do repositório.
3. Repository access: **Only select repositories** e escolha só `lucas1089/cinders-of-chaos`.
4. Repository permissions: **Contents: Read-only** (git fetch e os arquivos das releases), **Metadata: Read-only** (vem
   sozinho) e **Actions: Read and write** (só para Recompilar engine; sem ela tudo o mais funciona). Nenhuma outra.
5. Generate token e copie o `github_pat_...` (ele só aparece uma vez).
6. No app: Painel > Recompilar engine > **Definir token do GitHub**, cole e **Salvar token** (no app do PC: Atualizações >
   **Repositório privado** > Definir token do GitHub). Campo vazio apaga o token. No app do PC, **Estado do token** diz se o
   repositório é privado, se o token alcança o código (`contents`) e o Actions, e `ready`.
7. Pelo shell da VPS, só se o app não puder: `printf '%s\n' "$TOKEN" | sudo /opt/chaos/repo/server/deploy/chaos-ctl.sh
   github-token-set` (leia o token com `read -rs TOKEN` antes, para não ficar no histórico) e `sudo ...chaos-ctl.sh
   github-token-status`.

O token vai pelo SSH no stdin do `chaos-ctl.sh github-token-set`, nunca numa linha de comando. A VPS confere o formato,
pergunta ao GitHub se ele lê o ramo (Contents; um token recusado não é guardado; o Actions só gera um aviso), guarda em
`/etc/chaos/github.token` (só root, modo 600; `CHAOS_GITHUB_TOKEN_FILE` no `ctl.conf` muda o caminho; o nome antigo
`CHAOS_ENGINE_TOKEN_FILE` e o arquivo `/etc/chaos/engine-build.token` de antes continuam valendo; `engine-build-token-set`
é o mesmo comando) e nunca o mostra: nem na saída, nem no log, nem na lista de processos (o `curl` lê o cabeçalho de um
arquivo de configuração no stdin; o `git` pede o token a um *credential helper* que lê o arquivo na hora, e a URL do
`origin` e o `.git/config` ficam sem ele). Esse token não escreve código nem tem acesso a outros repositórios.

**Primeira vez (o ovo e a galinha):** a VPS ainda tem o `chaos-ctl.sh` antigo, sem `github-token-set`, e não consegue
baixar o novo. Salve o token com o comando que ela já tem (`engine-build-token-set`, no app: Recompilar engine > Definir
token do GitHub; o token precisa ter Actions leitura e escrita além de Contents), e traga o código com o token no ambiente do
git, sem pôr nada na URL nem numa linha de comando:

```
sudo bash -c 'T=$(tr -d "[:space:]" < /etc/chaos/engine-build.token); cd /opt/chaos/repo &&
  GIT_TERMINAL_PROMPT=0 GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0= \
  GIT_CONFIG_KEY_1=http.extraHeader \
  GIT_CONFIG_VALUE_1="Authorization: Basic $(printf "x-access-token:%s" "$T" | base64 -w0)" git pull --ff-only origin main'
```

Daí em diante tudo (inclusive o app) usa o `chaos-ctl.sh` novo. O **app do PC** v0.4.1 não consegue atualizar a si mesmo
(ele pedia as releases ao GitHub sem token): baixe a versão nova uma vez, logado, na página de Releases do repositório
(`admin-desktop-vX.Y.Z`, o `cinders-admin.exe`), e troque o arquivo; as seguintes se atualizam pela VPS.

Sem token e com o repositório privado, o app diz **"Repositório privado: defina o token do GitHub"** (`private-repo`).

### O número do client (`client_build`)

O workflow tem o input `client_build` (o número que o executável do client carrega e que o servidor confere; também é o
`Services.update.package`). Regra do botão, pensada para o número nunca voltar nem apontar para dois executáveis:

- O padrão é o **número do client publicado**: o `min_package` do manifesto assinado ao vivo
  (`$CHAOS_SITE_DIR/updates/live/manifest.json`), o mesmo que `publish_client_update.sh` usa. Os outros inputs ficam no padrão
  do workflow e `allow_dev_key` é sempre `false` (sem os segredos `CHAOS_CLIENT_KEY` e `CHAOS_RSA_PUBLIC` do repositório a
  rodada falha, e é o certo).
- Com o mesmo número, o executável só é o mesmo se o programa do client não mudou. A VPS compara, com o próprio checkout, o
  commit do client publicado (guardado pelo botão; antes disso, o último commit instalado por Atualizar servidor) com a
  ponta da branch, nos caminhos `client/base-patches`, `client/overlay/src`, `client/tools/chaos_hardening.cmake` e
  `launcher`. Mudou: **recusa** (`client-changed`) e nada é pedido ao GitHub. Mudar só Lua, dados, servidor ou site não
  conta, porque esses vão pelo update assinado e não pelo executável.
- Número menor que o publicado: recusado (`client-build-backwards`). Sem update de client publicado e sem número dado:
  recusado (`client-build-unknown`).
- Programa do client mudou de verdade (é o caso quando o `main` mexeu em `client/base-patches`): o estado traz
  `client_changed=yes` e `client_next=N` (publicado + 1), e o cartão mostra o segundo botão **Recompilar com client
  novo (build N)** (no app do PC: o botão de mesmo nome; `chaos-ctl.sh engine-build start --new-client`). A confirmação
  explica: sai um client novo com o build N, os jogadores o recebem pelo atualizador depois de Atualizar servidor, e o APK
  do Android precisa acompanhar (`android-client.yml` com `client_build` N), senão os celulares ficam sem poder jogar.
  O servidor aceita o N sozinho: ao começar, a VPS põe N na lista `clientGuardBuilds` do `config.lua` (`eb_guard_add`,
  backup `config.lua.before-guard-DATA`, os builds antigos ficam; lista vazia já aceita qualquer build; sem a linha ou sem
  o arquivo, o app avisa para pôr N à mão). Adiantar é inofensivo, porque os antigos continuam aceitos; o servidor lê o
  `config.lua` no próximo início, que o Atualizar servidor faz, e o manifesto publicado no passo 8 (`min_package` N) só
  passa a recusar os builds abaixo de N depois disso. Nada é removido neste passo: tirar os builds antigos da lista é
  decisão sua, depois que os jogadores atualizaram. Recusa `update-running` se uma atualização está rodando (para não
  editar o `config.lua` no meio da instalação). `--client-build N` continua existindo para outro número.
- Sprites criptografadas (O1126): quando a VPS tem a chave do par da `main` (card Chave das sprites), os dois botões pedem
  o pacote criptografado e ofuscado sozinhos (`encrypt_pair=yes` no estado). Ligar a criptografia muda o programa do
  client, então o primeiro pacote sai por **Recompilar com client novo**. O secret `CHAOS_PAIR_KEY` do GitHub precisa ter a
  mesma chave. Com o client criptografado no ar, a VPS recusa voltar para um client aberto (`pair-key-missing`), e
  Publicar update do client recusa um pacote cuja chave falta (`pair-key-missing`) ou é outra (`pair-key-different`) na VPS.
- Atualizar servidor e Publicar update do client põem o build do client publicado em `clientGuardBuilds` (O1126), também
  quando o pacote foi disparado direto no GitHub.
- Com o mesmo número, Atualizar servidor publica o client novo como uma versão nova do manifesto (a versão é o número da
  rodada, sempre maior) com o mesmo `min_package`: ninguém precisa baixar o client de novo, os módulos novos chegam pelo
  update assinado, e `publish_client_update.sh` recusa republicar uma versão que não é maior que a publicada.

### Erros que o cartão traduz

`token-missing` (sem token), `private-repo` (repositório privado e sem token: "Repositório privado: defina o token do
GitHub"), `token-refused` (401: vencido ou apagado), `no-access` (o token não alcança o repositório ou falta Contents
leitura, ou Actions leitura e escrita para recompilar), `build-running`, `client-changed`, `pair-key-missing` (client publicado criptografado e VPS sem a chave do par novo), `client-build-backwards`, `client-build-unknown`,
`client-check-failed` (sem commit para comparar: rode Atualizar servidor uma vez), `fetch-failed`, `workflow-refused`
(422: a branch não tem o workflow manual), `dispatch-failed` e `github-unreachable`.

Pelo SSH: `chaos-ctl.sh engine-build status | start [--client-build N] | log [N]` e `chaos-ctl.sh github-token-set`
(token no stdin; `engine-build-token-set` é o nome de antes). Testes: `server/deploy/chaos_ctl_test.py` (`test_engine_build`, com um `curl` falso no lugar do GitHub),
`android/.../EngineBuildInfoTest.java` e `desktop/src/engine.rs`.

## Atualização automática (Painel, O767)

Pedido do dono (2026-11-25): uma atualização automática por dia, no server save, em vez de várias à mão. Vem
desligada. Precisa do APK novo do app (Config > Atualização do app) e do token do GitHub (Recompilar engine > Definir
token do GitHub).

- **Ligar**: Painel > Atualização automática > Ligar (confirma). Desligar no mesmo botão. Pelo SSH:
  `chaos-ctl.sh auto-update on` / `off`.
- **Horário do server save**: vazio usa o horário do jogo (`globalevents.xml`, padrão 06:00). Ou HH:MM + Salvar
  horário (`auto-update time HH:MM`, `auto-update time game`).
- **Como funciona**:
  - 3 horas antes do save, o preparo pede ao GitHub as builds cujo código mudou: engine do servidor, client Android
    (com número de client novo) e app admin. No máximo uma vez por dia. O jogo segue no ar.
  - 45 minutos antes do save, a instalação começa numa cópia. O próprio save faz a única reinicialização.
  - Depois: o par do client sobe só para o par do client publicado. O APK do Android do build ao vivo é publicado.
  - CI vermelho: o dia é pulado e o Discord avisa. Nada novo: nada acontece.
  - Falha: volta a versão anterior, o servidor fica no ar e o Discord avisa (DM do bot).
  - A build de hoje não terminou a tempo: instala a release anterior e diz isso no estado.
- **Ver estado**: ligada ou não, horários, próximo preparo e próximo save, o que o último preparo disparou e o que o
  último save instalou (commit, engine, par, client, APK).
- **Rodar preparo agora**, **Rodar no próximo save** e **Rodar agora (reinicia já)**: cada um com confirmação. O
  último reinicia o jogo na hora. **Ver log**: o histórico.
- O envio do par para `windows-assets` fica de fora: precisa do dono cada vez.

Pelo SSH: `chaos-ctl.sh auto-update [status | on | off | time HH:MM|game | run-prep | run-save [--now] | log [N]]`.
Detalhes: server/README.md "Automatic daily update (O767)". Testes: `chaos_ctl_test.py` (`test_auto_update`),
`chaos_kit_update_test.py` (`test_at_save`), `chaos_units_test.py`, `android/.../AutoUpdateInfoTest.java`.

## Comandos frequentes (Ações rápidas)

- **Taxa de XP** (`xp-rate show | set N | reset [restart]`): x1 a x100 sobre os estágios da release, com backup do
  `config.lua` (`config.lua.before-xp-DATA`). Gravar vale no próximo reinício; Gravar e reiniciar reinicia já.
- **Chave das sprites** (`pair-key-install N`, `pair-key-status`, O827; aba Comandos > Ações rápidas > Cliente e site >
  cartão Chave das sprites > Ver chaves / Gravar chave): o cliente publicado traz as sprites cifradas e o servidor de login
  entrega a chave do par só a um cliente oficial, depois do login. Grave a chave do par (64 dígitos hex, gerada na máquina
  do build com `client/tools/encrypt_pair.py keygen`) antes de publicar o cliente desse par. A chave vai pelo stdin, fica só
  na VPS (`/etc/chaos/pair_keys/N`, modo 600) e o app mostra só a impressão digital. Uma chave diferente para um par que já
  tem chave é recusada; trocar é pela VPS: `read -rs K; printf '%s\n' "$K" | sudo .../chaos-ctl.sh pair-key-install N
  --replace`. Pela VPS também: `sudo .../chaos-ctl.sh pair-key-install N ARQUIVO` com o arquivo da chave enviado por scp
  (apague o arquivo depois). Botão novo: precisa do APK novo (Config > Atualização do app). server/README.md "Sprite key
  on the server (O827)".
- **Proteções do cliente** (`hardening-status [ARQUIVO]`, O828; aba Comandos > Ações rápidas > Cliente e site > cartão
  Chave das sprites > Proteções do cliente): só leitura. Mostra o que o cliente publicado diz que liga (`hardening.json`
  de `updates/live`, escrito pela publicação a partir do `chaos_hardening.json` do pacote): sprites cifradas, marca da
  versão (`release_id`: build e execução do workflow), chave mascarada, antidepurador, trava do processo, flags de
  compilação, Play Integrity; e a chave da Play Integrity do servidor (`playintegrity_config.lua`: ligada, modo,
  verificador) e se o arquivo da conta de serviço do Google existe (nunca o conteúdo). Botão novo: precisa do APK novo
  (Config > Atualização do app). server/README.md "Raising the cost of a memory dump (O828)". As linhas `protected_*`
  contam as entradas com o cliente de teste da proteção nos últimos 14 dias, sem nomes (O1142, docs/SEGURANCA.md seção 6).
  Elas precisam só do servidor atualizado, não de um APK novo.
- **Par do cliente** (`client-pair show | set N`, aba Comandos > cartão Par do cliente > Ver / Gravar): grava no `config.lua` (`chaosClientPair`) o par de sprites do cliente já publicado. O
  Atualizar servidor só instala os itens de um par novo (par 55: globos e brasa; par 56: armas de punho novas e as armas acima
  do nível 800) depois de gravar o número do par, depois de publicar a atualização do cliente. Número menor que o gravado é
  recusado. Com uma atualização em andamento o Gravar responde `update-running`: grave o par antes de começar o Atualizar
  servidor ou depois que ele terminar (O486). server/README.md "Client pair guard".
- **Modo beta (testes)** (`beta-mode status | on | off [restart]`, aba Comandos > cartão Modo beta (testes) > Ver / Ligar /
  Desligar / Ligar e reiniciar / Desligar e reiniciar): tira os limites semanais e diários do jogo para os testers
  (trava semanal do raide e do chefe da guilda, tarefas de caça, ofertas semanais do Candlemarks e das facções, teto de
  honra e da comunidade, espera das masmorras; lista em server/README.md "Beta test mode"). Os limites da loja
  (dinheiro real, como a Poção de XP em dobro) não mudam. Edita a linha `enabled` de `beta_mode_config.lua` (backup
  `.before-beta`); vale no próximo reinício ou já com "e reiniciar". Atualizar servidor mantém a chave. Desligue no
  lançamento. O app precisa ser recompilado para ter o cartão; o comando funciona pelo SSH sem isso.
- **Serviços da tela de login (Rust)** (`clientservices-impl status | rust | python`, aba Comandos > cartão Serviços da
  tela de login (Rust) > Ver / Ligar Rust / Voltar ao Python): quem responde a porta 8090 da tela de login (criatura do
  dia, eventos, jogadores online). Padrão: o Python (`server/tools/clientservices.py`). Ligar o Rust compila
  `server/services/clientservices-rs` no servidor (precisa do `cargo`, `--locked`, alguns minutos), instala o binário em
  `/opt/chaos/bin`, grava o drop-in `10-rust.conf` do systemd e reinicia só `chaos-clientservices` (o jogo não
  reinicia). Compilação que falha não muda nada; serviço que não sobe volta sozinho para o Python. Atualizar servidor
  recompila enquanto estiver ligado. O app precisa ser recompilado para ter o cartão; o comando funciona pelo SSH sem isso.
- **Túnel Cloudflare** (O826; `cf-tunnel-setup ENDEREÇO`, `cf-tunnel-status`, `cf-tunnel-firewall on`, `wsbridge
  start | stop | build | status`; aba Comandos > Ações rápidas > Sistema (VPS) > cartão Túnel Cloudflare): o jogo pela
  Cloudflare num WebSocket, com o IP da VPS escondido. Configurar recebe o endereço (ex.: `play.seudominio.com`) e o
  token do túnel (o texto longo `eyJ...` da Cloudflare; vai pelo stdin do SSH, nunca na linha de comando; vazio
  mantém o salvo): instala o `cloudflared` do repositório da Cloudflare, guarda o token em
  `/etc/chaos/cloudflared.env` (modo 600), compila a ponte `server/services/wsbridge-rs` (cargo, alguns minutos), põe
  `127.0.0.2` em `proxyProtocolTrusted` do `config.lua` (vale no próximo reinício do jogo) e liga
  `chaos-wsbridge` e `chaos-cloudflared`. Ver mostra túnel, ponte, borda (ok quando `https://ENDEREÇO/login` responde
  a ponte) e portas. Fechar portas fecha 7171 e 7172 à internet só se ainda não houver firewall (com gateways não
  muda nada); o SSH (este app) e o site ficam abertos. Passo a passo: server/README.md "Cloudflare WebSocket tunnel
  (O826)". O app precisa ser recompilado (APK novo) para ter o cartão; os comandos funcionam pelo SSH sem isso.
- **Failsafe (volta sozinho)** (O830; Comandos > Ações rápidas > Sistema (VPS) > cartão Failsafe (volta sozinho):
  Estado `failsafe-status`, Instalar ou atualizar `failsafe-install`, Ligar / Desligar volta automática `failsafe-set
  autoRollback on | off`; no app desktop: VPS e manutenção > Failsafe (volta sozinho)): o vigia da VPS, a cada minuto,
  reinicia o banco que caiu (e o jogo depois que o banco responde), os serviços ao lado do jogo que caíram, liga depois de
  um reinício da VPS o que estava ligado, compacta os logs com o disco cheio e avisa no Discord quando o jogo cai 5 vezes
  em 15 minutos. Estado mostra as chaves, o banco, os serviços, o disco e as últimas ações. Instalar copia o vigia e o
  reinício automático do banco e liga o timer (não reinicia nada; rode uma vez e de novo quando uma atualização mudar o
  vigia). A volta automática de versão vem ligada (dono 2026-12-02); ligada, volta à versão anterior uma vez quando as quedas vêm logo
  depois de uma atualização (o banco não é mexido). Detalhes: server/README.md "Failsafe (O830)"; o que fazer fora da VPS:
  docs/LAUNCH.md "Running it". O cartão é novo: precisa do APK novo (Config > Atualização do app); os comandos funcionam
  pelo SSH sem isso.
- **Contas** (`account-create NOME`, `account-password NOME`): a senha vai pela entrada do comando (stdin do SSH),
  nunca na linha de comando nem em log, e vira hash PBKDF2 como o site grava. O personagem se cria no client ou no site.
- **Mini-eventos** (O829; Comandos > Ações rápidas > Jogadores > cartão Mini-eventos > Estado: `minievent-status`; no app
  desktop: Jogadores > Mini-eventos > Estado): o evento curto de agora (tipo, fase, fim, inscritos) e os próximos horários em
  horário de Brasília (08:00, 10:00, 12:00, 13:00, 14:00, 16:00, 17:00, 23:00 e 00:00). Só leitura. Começar, parar ou escolher o próximo é no
  jogo, com o comando de staff `/minievent start TIPO`, `/minievent stop` ou `/minievent next TIPO`. Detalhes:
  server/README.md "Scheduled mini-events (O829)". O cartão é novo: o app instalado precisa da versão nova (Config >
  Atualização do app); o comando funciona pelo SSH sem isso.
- **Discord** (`discord-set CANAL`, `discord-enable`, `discord-disable`, `discord-test`, `discord-status`; aba Comandos >
  Ações rápidas > Discord e pagamentos > cartão Discord (anúncios do jogo) > um campo por canal + Salvar / Ativar / Desativar / Testar /
  Atualizar status): a URL do webhook vai pela entrada do comando (stdin do SSH), nunca na linha de comando nem em log, e
  fica só em `/etc/chaos/discord.env` (modo 600, dono www-data); o app confere o formato antes de enviar e não mostra a URL
  de volta (só o final do id). Ativar instala as unidades `chaos-discord.service/.timer` e o logrotate do repositório e liga
  o timer. Passo a passo: docs/LAUNCH.md "Discord announcements". O app precisa ser recompilado para ter o cartão.
- **Ember, a IA do canal Help** (O1260; `help-ai status | on | off | set-key | logs [N]`; aba Comandos > Ações rápidas >
  Discord e pagamentos; no desktop, Discord): responde os jogadores no canal Help do jogo, uma pergunta a cada 30 segundos
  por jogador. Ligar usa a chave salva em Salvar chave (em Mais) ou, se não houver, copia a do bot do Discord; sem nenhuma,
  para com `no-key`. Não reinicia o jogo. Estado mostra se ela está no ar e as perguntas e os dólares do mês (teto de
  US$ 20). A chave vai pela entrada do comando, fica em `/etc/chaos/helpai.env` (modo 600) e não aparece em lugar nenhum.
- **Bot do Discord** (`discord-bot status | install | set NOME | start | stop | restart | logs [N] | patchnotes`; aba Comandos >
  Ações rápidas > Discord e pagamentos > cartão Bot do Discord (bugs e patch notes); no desktop, Discord > Bot do Discord): lê o canal de
  bugs com o Claude, avisa por DM os bugs críticos e ajuda a escrever os patch notes. Instalar cria o usuário `chaosbot`, o
  virtualenv com as versões fixas e o `chaos-discordbot.service`; Salvar grava um valor em `/etc/chaos/discord-bot.env` (modo
  600): o token e a chave da API vão pela entrada do comando, nunca na linha de comando nem em log, e o app não os mostra de
  volta. Iniciar recusa com `config-missing` e os nomes que faltam. Levar patch notes ao jogo copia os arquivos novos para
  `data/patchnotes`. O campo Endereço do site (O951, `discord-bot set DISCORD_BOT_SITE_URL`) dá o link e o logo do post dos patch
  notes; Instalar já copia do ajuste do site, o campo é só para trocar (precisa de um APK novo: Config > Atualização do app).
  O bot também lê o canal de sugestões (O1096): acha pelo nome, ou pelo campo Id do canal de sugestões (`discord-bot set
  DISCORD_SUGGESTIONS_CHANNEL_ID`; no Android precisa de um APK novo, no desktop é o Guardar ajuste).
  Passo a passo para o dono: `server/deploy/discord_bot/README.md`. O app precisa ser recompilado para ter o cartão.
- **Pagamentos (doações)** (`pay-status`, `pay-set NOME`, `pay-test`, `pay-enable`, `pay-disable`, O413; aba Comandos >
  Ações rápidas > Discord e pagamentos > cartão Pagamentos (doações); no desktop, VPS e manutenção > Pagamentos (doações)): um campo por chave
  com Salvar (Access Token e assinatura do Mercado Pago, Client ID, Secret e Webhook ID do PayPal, endereço do site,
  e-mail para Pix), Ligar / Desligar Pix e PayPal, Sandbox / Live, Categoria, os dois endereços de webhook com Copiar,
  Ativar worker / Desativar, Testar e Estado. O valor vai pela entrada do comando, nunca na linha de comando nem em log,
  e fica só em `/etc/chaos/payments.env` (modo 640, root:www-data; o primeiro Salvar cria o arquivo do exemplo e o salt
  dos pagadores). O app confere o formato antes de enviar; o Estado diz só sim ou não. Testar só lê: `/users/me` do
  Mercado Pago, o token OAuth do PayPal do ambiente salvo e uma chamada sem assinatura a cada webhook (401 = certo).
  Ativar instala o `chaos-payworker.service` do repositório com os caminhos reais. Passo a passo: docs/PAYMENTS.md. O app
  precisa ser recompilado para ter o cartão.
  Reembolso em um toque (O918, `pay-find`, `pay-refund PEDIDO [CENTAVOS] [--already CENTAVOS] --yes`): Buscar doação (pedido, conta,
  personagem ou id do pagamento; só ids e valores) e Reembolsar (pedido e valor em R$ ou US$, vazio devolve o que falta;
  a confirmação mostra a linha do pedido). O reembolso vai pela API do Mercado Pago ou do PayPal com as chaves da VPS e
  uma chave de idempotência; o jogo tira as moedas que sobraram em segundos. Uma parte vai com o que já tinha sido devolvido
  na confirmação (`--already`): se esse valor mudou, nada é devolvido. A confirmação avisa em destaque quando já houve
  devolução. Um APK antigo faz só a primeira parte de um pedido. Os botões precisam de um APK novo (Config >
  Atualização do app). Regras: docs/PAYMENTS.md "Reembolso em um toque".
- **Login com Google e Discord** (`oauth-status`, `oauth-set PROVEDOR`, `oauth-test`, O903; aba Comandos > Ações rápidas > Discord e pagamentos > cartão Login com Google e Discord; no desktop, VPS e manutenção > Login com Google e Discord): Client ID e Client Secret do Google e do Discord com Salvar e Desligar, o endereço do site, o endereço de retorno com Copiar (o mesmo para o Google e o Discord) e a origem do Google, Testar e Estado. As chaves vão pela entrada do comando ("ID SECRET"), nunca na linha de comando nem em log, e ficam só em `/etc/chaos/oauth.env` (modo 640, root:www-data). O app confere o formato antes de enviar e deixa a janela segura enquanto o campo do segredo tem texto; o Estado diz só sim ou não. Testar só lê: um código inventado no Google e no Discord (invalid_grant = chaves certas) e a lista de provedores do site. Passo a passo: server/README.md "Login with Google or Discord (O903)". O app precisa da versão nova para ter o cartão.
- **Saúde e espaço** (`health`, `cleanup [--yes]`, `backups`): servidor, banco, serviços web (nginx, apache, php-fpm),
  disco e memória. Limpar mostra a lista e pede confirmação antes de apagar: pastas de trabalho de atualizações e
  publicações em `/var/tmp` com mais de um dia, pastas `srvNN` lá, `tfs.antes-*` além dos 2 mais novos,
  `config.lua.before-*` além dos 5 mais novos. Backups: lista os dumps e arquivos; restaurar continua sendo pela VPS.
  Fuso horário (O439; `timezone`, `timezone set`): **Ver fuso horário** mostra o fuso da VPS, a hora de lá, o desvio de UTC e o
  fuso esperado (America/Sao_Paulo, UTC-3), certo ou ERRADO. O jogo usa a hora da VPS (Season 1, Founder Pack, bônus de
  lançamento dos criadores, salvamento das 06:00). **Ajustar para São Paulo** pede confirmação, ajusta com `timedatectl` e diz
  no resultado para reiniciar o jogo em Painel > Servidor: um processo que já roda guarda o fuso antigo. O botão não reinicia
  nada. O app precisa ser recompilado para ter os dois botões. No desktop: VPS e manutenção > Saúde e espaço, os mesmos dois.
- **Conferir lançamento** (`launch-check`; Comandos > Ações rápidas > Servidor > cartão Conferir lançamento > Conferir; O440): lê o servidor
  instalado e não muda nada. Mostra uma linha de resumo ("3 falhas, 2 avisos" ou "Tudo certo para o lançamento") e as linhas
  com as falhas primeiro: beta e modo beta desligados, cron das moedas de teste ausente, pagamentos sem mock, arquivos de
  teste, fuso horário, `maxPlayers`, a data do lançamento (`launch_config.lua`; "em aberto" é um aviso: "nenhuma data de lançamento
  definida"), datas da Season 1, da temporada PvP, do Founder Pack e do bônus dos criadores contra ela, chave e modo do guarda do client (só presença: a chave nunca aparece), o PvP do mundo (`worldType = "pvp"` com o PvP por
  escolha ligado e `protectionLevel` exatamente 50 nos dois modos; `no-pvp` é aviso, a contingência do F4; PvP aberto é falha), patch notes do lançamento,
  contagens do banco (sem nomes), backup de menos de 24 horas, cópia fora da máquina (`offsite`) e a versão instalada. Copiar leva o resultado para o
  clipboard. No mesmo cartão, **Conferir beta** aceita moedas iniciais ligadas (`launch-check --beta`).
  As demais regras continuam iguais. Se o botão faltar, use Config > Atualização do app. No desktop: VPS e manutenção > Conferir lançamento > Conferir
  (as linhas do próprio comando). Detalhes das regras: server/README.md "Launch check (O440)". A linha `mc_salt` falha
  sem `CHAOS_MC_SALT` em `/etc/chaos/chaos.env`, o sal do `/ipallow` (só o tamanho é lido). A próxima atualização por tag
  cria o sal uma vez, e o log da atualização mostra "CHAOS_MC_SALT made once". Sem botão novo.
- **Servidor como usuário chaos** (`server-user status | fix [--restart 300] | rollback | log`; Comandos > Ações rápidas > cartão
  Servidor como usuário chaos > Ver / Corrigir / Corrigir e reiniciar (5 min) / Log do reinício): o motor avisa "executed
  as root user" quando a unidade do systemd roda o jogo como root. **Ver** mostra com que usuário o motor roda, o `User=` da
  unidade, o dono das pastas e se o repositório continua só do root; não muda nada. **Corrigir** cria o usuário `chaos`
  (sem login), passa a ele só as pastas que o jogo grava (no kit: server, database, run, logs, crashes e o chaos.env; nunca o
  repositório), dá ao banco do kit o administrador `chaos` pelo socket, instala a unidade do layout certo com `User=chaos`
  (a antiga fica em `/var/lib/chaos/server-user`) e confere com `systemd-analyze verify`; se algo falha, a unidade antiga
  volta. Não reinicia: o motor segue como root até a unidade reiniciar (o salvamento diário não reinicia a unidade).
  **Corrigir e reiniciar (5 min)** avisa os jogadores, para (salva), passa as pastas de novo, liga como chaos e confere; se
  não subir como chaos, a unidade antiga volta e liga sozinha. Pode ser repetido. A atualização do servidor (Painel >
  Atualizar servidor) avisa quando a unidade ainda roda como root. Detalhes: server/README.md "Server user (O271)".
- **Testers** (`testers start N MINUTOS --checks --restart 300`: desde O800 o Iniciar faz a rodada completa com a checagem de sistemas, sem ela a prova REAL de charms, descida, esconderijo, torre, pets, fendas e missões de magia some do relatório; precisa de uma release nova do app (Config > Atualização do app); com o botão **Iniciar testando a árvore** `testers start N MINUTOS --keystones --restart 300`, `testers stop`, `testers status`, `testers report`, `testers log 5000`, `testers cleanup --yes`): os
  testers no servidor ao vivo (server/README.md "Tester bots"). Iniciar reinicia o servidor com 5 minutos de aviso
  só quando o ajudante de teste ainda não carregou. A chave fica em /etc/chaos/tester-client-key (criada pela VPS).
  Status mostra quantos testers estão online agora, o pico da rodada e a contagem do servidor.
  **Modo fechado (bots entre si)** (O582; Comandos > Ações rápidas > Testers e bots > card Testers > linha "Modo fechado" > Status / Ligar / Desligar: `testers closed status`, `testers closed on`, `testers closed off`; no app desktop: Testers > "Modo fechado: estado / ligar / desligar"): com o modo ligado os testers jogam PvP, arena, campo de batalha, guilda, guerra de guildas, mercado e o bloqueio do bazar, só entre si; também a raid, as dungeons, a fila de grupo, o party finder, o siege e o guild boss (O588 a O592: as checagens `closed_*`; o siege dos testers é curto, nunca é anunciado nem gravado e nunca começa perto do siege dos jogadores; a guilda de tester ganha um guild hall de graça para o guild boss). Nenhum botão mudou: tudo isso roda dentro de **Iniciar em modo fechado**; a checagem aberta `rift_walk` anda até o templo e pelo rift a pé. Jogador nunca é pareado, atacado, negociado nem vê ordem de tester, com o modo ligado ou desligado. Vem desligado. O servidor lê o interruptor em até 5 segundos, sem reiniciar. O botão **Iniciar em modo fechado** (`testers start N MINUTOS --closed --restart 300`, precisa do modo ligado e de 6 testers ou mais) cria duas guildas de tester e roda as checagens fechadas; no fim as guildas, as guerras, as ordens do mercado dos testers e os registros da arena somem (Apagar os testers também limpa). server/README.md "Closed test mode (O582)".
  **Contar como jogadores** (O797; Comandos > Ações rápidas > Testers e bots > card Testers > linha "Contar como jogadores" > Status / Ligar 4h / Desligar: `testers counted status`, `testers counted on 4`, `testers counted off`; botão **Iniciar contando como jogadores**: `testers start N MINUTOS --counted --checks --restart 300` (com a checagem de sistemas desde O800); no app desktop: Testers > "Contar como jogadores: estado / ligar 4h / desligar" e "Iniciar contando como jogadores"): um interruptor com hora para acabar, desligado por padrão. Ligado, os testers contam como jogadores online no Painel do app, no site (lista de quem está online), na lista do servidor (protocolo de status, listas de servidores, avisos de saúde no Discord) e na contagem da tela de login do client, para acompanhar a rodada. Nunca contam, ligado ou desligado: o recorde de jogadores (uma rodada de testers nunca marca recorde), a fila de entrada e o limite de jogadores (um tester nunca toma o lugar de um jogador), as métricas, o funil de novos jogadores, a retenção, os rankings e as temporadas, e o `!online` dentro do jogo. Ligar 4h vale 4 horas (na VPS de 1 a 12: `testers counted on HORAS`) e desliga sozinho; o servidor lê em até 5 segundos, sem reiniciar. Com **Iniciar contando como jogadores** (até 720 minutos) vale a rodada e mais 15 minutos, e desliga quando a rodada para (sozinha ou em Parar); um interruptor ligado à mão continua até a hora dele. Status diz ligado ou desligado e quanto falta; o Status do card também mostra "Contam como jogadores". Os botões chegaram depois do APK instalado: precisa de uma release nova do app (Config > Atualização do app). server/README.md "Tester bots".
  **Jornada a pé** (O654; Comandos > Ações rápidas > Testers e bots > card Testers > botão "Iniciar jornada a pé (nível 8)": `testers start N M --journey --level 8 --restart 300`; precisa de testers novos, "Apagar os testers" antes): os bots começam no templo de Cinderhold e sobem de nível como um jogador, a pé: teleporte do templo, escada da sala de teleportes, a caçada do nível, Town Portal de volta, venda, poções e depot. O relatório tem a seção "Levelling journey on foot (O654)": minutos por nível contra o modelo e cada teleporte do helper no lugar de andar (server/README.md "The levelling journey on foot (O654)").
  **Rodada guiada** (O820; Comandos > Ações rápidas > Testers e bots > card Testers > botão "Iniciar rodada guiada (4 bots)": `testers start 4 90 --guided --restart 300`; no app desktop: Testers > "Iniciar rodada guiada (4 bots)"): 4 bots dividem uma lista fixa de todos os sistemas por área (cada checagem, uma ação de cada módulo dos bots, a caminhada, cada janela por opcode) e fazem item por item: andam até lá, fazem, provam e anotam OK, FALHA ou PULADO; um item que falha tenta mais uma vez. Para os itens fechados ligue antes Mais > Modo fechado > Ligar; sem ele ficam PULADO "closed mode off". Os sistemas que nenhum bot testa ainda aparecem como "no test yet" com o motivo. O relatório tem a seção "Guided run (O820)", com as FALHAS primeiro; o mapa dos bots mostra "Teste: <item>". O botão chegou depois do APK instalado: precisa de uma release nova do app (Config > Atualização do app). server/README.md "Guided tester run (O820)".
  **Checagens de conteúdo solo** (O595, nenhum botão novo; rodam com `testers start ... --checks`, e o modo fechado não precisa estar ligado): `tower_walk` (Torre Infinita: 2 andares, o ouro do andar no banco), `descent_walk` (Ember Descent: uma sala, as bênçãos escolhidas), `trial_walk` (o trial da vocação, só as famílias sem puzzle de selos ou marcas) e `hideout` (entrar, decorar, tirar, sair). O bot anda até o templo, abre a janela do jogo como um jogador e luta pelo caminho do motor; um grupo de tester com jogador nunca se forma e o tester só ocupa um salão enquanto sobram salões para os jogadores (Torre 4 de 16, Descent e trials 2 de 8). Um tester nunca entra no hideout de um jogador (nem o contrário) e o world boss recusa testers. O resultado aparece em "Checagens do sistema" do `testers report`.
  **Iniciar testando a árvore** (O249): cada tester aloca os keystones e masteries da sua classe como um jogador, confere
  se o efeito aparece, anota "não observável" onde o cliente não vê, e zera a árvore; o resultado por nó é uma seção do
  Relatório (server/README.md "Tester bots", Keystones and masteries).
- **Bots de jornada** (O542; Comandos > Ações rápidas > Testers e bots > card Bots de jornada > Iniciar / Parar / Status / Relatório / Apagar os bots de jornada: `journey start N MINUTOS`, `journey stop`, `journey status`, `journey report`, `journey cleanup --yes`; no app desktop: Testers > Bots de jornada, os mesmos cinco botões): personagens "Tester" novos, nível 1, jogam como jogadores até o nível 25 (ou até o tempo acabar): andam, caçam por nível, lutam, pegam o loot, vendem e compram nos NPCs, exploram cidades, falam com NPCs e abrem os sistemas do jogo. Sem teleporte e sem comando de GM; as regras de tester valem no servidor (nunca entram na contagem de jogadores, sem combate, troca, grupo, mercado nem correio com jogadores). Não reinicia o servidor. De 1 a 10 bots (padrão 3: Warrior, Ranger, Mystic). Precisa da chave do client (a mesma dos testers) e do programa dos bots, que a VPS monta sozinha com `dotnet publish` se faltar. **Relatório** compara os minutos por nível com o modelo do servidor, lista mortes (causa e posição), lugares onde o bot travou e a tabela do que ele tocou (sistemas, opcodes, cidades, caças, áreas). **Apagar** para os bots e apaga as contas e personagens (espera 2 minutos). Detalhes: server/README.md "Journey bots (O542)".
- **Mapa dos bots** (O727; Comandos > Ações rápidas > Testers e bots > card Mapa dos bots > Abrir o mapa / Status / Montar o mapa / Novo endereço do mapa: `botmap-status`, `botmap-build`, `botmap-build --rotate`; no app desktop: Testers > Mapa dos bots, os mesmos três botões): um mapa do mundo com zoom onde cada bot de teste (Testers e bots de jornada) aparece com nome, nível e objetivo; tocando num bot, o painel mostra posição, objetivo (e há quanto tempo), o motivo, o lugar, a ação de agora, o plano e as últimas linhas do log. Só para a equipe: **Abrir o mapa** abre a página do site no navegador do telefone (só https), e o site pede o login de staff dele (conta do painel de admin com personagem de grupo 4 ou mais); o app não guarda nem passa senha nenhuma. Nunca mostra jogadores. **Montar o mapa** desenha o mapa do mundo instalado, andar por andar, numa pasta com código secreto no site (alguns minutos, não reinicia o servidor; precisa de python3 com numpy e Pillow na VPS); refaça depois de mudar o mapa do jogo. **Novo endereço do mapa** monta de novo com outro código e apaga a pasta antiga. Um bot sem notícia há 2 minutos fica cinza e some depois de 10. Detalhes: server/README.md "Bot live map (O727)".
- **VPS** (`vps info`, `vps upgrade`, `vps upgrade-log 200`, `vps reboot MIN`, `vps reboot-cancel`): memória, disco,
  carga, atualizações do sistema pendentes (e quantas são do PHP), o pacote do PHP (php*-fpm ou o mod_php do Apache) e se precisa reiniciar. Atualizar sistema roda `apt-get update` e `upgrade`
  em segundo plano, mantendo os arquivos de configuração. Reiniciar VPS avisa os jogadores, salva o jogo e reinicia a
  máquina em 1 a 60 minutos; dá para cancelar.
- **Serviços** (`services`, `service NOME start|stop|restart`, `service-log NOME 200`): cada unidade `chaos-*`
  (servidor, backup, ajuda, Discord, pagamentos, saúde, watchdog) e o servidor web (apache2, nginx, php-fpm), ligada
  ou não; depois de atualizar o PHP, reinicie o apache2 (ou o php-fpm) aqui; ver log, reiniciar, ligar, desligar.
- **Site e update do client** (`site-install`, `site-log`, `publish-update TAG`, `publish-apk TAG`, `publish-unity TAG`, `publish-log`). "Publicar client Unity" (`publish-unity unity-N`, O433 fase 16; campo "Release do client Unity (beta)") assina o client Unity, do zip anexado a mão a uma release (artefato do workflow Unity prototype), como `updates/unity` do site: o launcher passa a oferecer "Cliente Unity (beta)"; o update do client principal não muda. "Publicar app Android" (`publish-apk android-N`, O313) publica o APK do celular, da release do workflow Android client, como atualização do app: os celulares oferecem a troca ao abrir; "Tirar o app do update" remove a oferta. "Trocar os downloads do site" (`update-downloads`, O165) põe o pacote completo mais novo (Windows e Linux) na pasta `dl/` do site sem reiniciar o servidor; "Log da atualização" mostra o andamento. `publish-update` publica só a atualização assinada, não os pacotes.
- **Mapas pedidos** (`areas-publish [--pictures] [--rotate]`, O192; Comandos > card "Mapas pedidos"). "Publicar áreas" monta, a partir das áreas pendentes e aprovadas da pasta `server/tools/areaplan/inbox/` do repositório na VPS (traga com Painel > Atualizar servidor depois de unir na main), os arquivos do editor de mapas em `dl/areas-TOKEN/` do site e mostra a linha `url=`; copie-a (botão de copiar do resultado) e rode `fetch-areas.bat` no Windows. "Novo endereço" (`--rotate`) cria outro TOKEN e apaga a pasta antiga. O site não tem login para arquivos estáticos: o TOKEN (32 dígitos hexa, `/var/lib/chaos/areas/token`) é a proteção. Não reinicia nem altera o mapa do jogo. docs/MAP_GUIDE.md "Map inbox".
- **Casas do mapa** (`house-fix [--write]`, O758; Comandos > Ações rápidas > Mapa e conteúdo > card "Casas do mapa"). "Ver correções de casas" roda o corretor de casas (`server/tools/fix_houses.py`, O742) só lendo o mapa: quantos tiles de casa teriam a flag de zona corrigida (PZ_ADD, PVP_CLEAR) e o que fica para uma pessoa (casa sem porta, tamanho, andares). O servidor continua ligado. "Corrigir casas" pede confirmação, para o servidor (salva todos), copia o mapa para `<mapa>.otbm.house-fix-AAAAmmdd-HHMMSS`, grava só os tiles planejados (map_write_guard.py recusa qualquer outra diferença e o mapa fica como estava), devolve dono e permissão do arquivo e liga o servidor de novo, também depois de uma recusa. O resultado diz quantos tiles mudaram e o nome da cópia. No app do PC: Ajustes do jogo > Mapa. server/README.md "House fixer (O742)".
- **Itens das casas** (`house-store-check [--rescue [--write]]`, O953; Comandos > Ações rápidas > Mapa e conteúdo > cartão "Itens das casas"). "Ver itens das casas" lê a tabela `tile_store` do banco e procura itens guardados em casas que o mapa não tem mais, ou num tile que não é mais da casa. Mostra cada casa com dono e quantos itens. Não muda nada e o servidor continua ligado. Rode antes de ligar o servidor num mapa novo: o engine apaga essas linhas no primeiro save. "Plano de resgate" mostra o que iria para a caixa de correio de cada dono. Itens que não se pegam com a mão, como móveis, ficam para uma pessoa. "Resgatar itens" (em Mais, pede confirmação) para o servidor se estiver ligado, move os itens numa transação só e liga de novo. Uma linha só sai do banco junto com os seus itens já colocados. No app do PC: Ajustes do jogo > Mapa. Conferir lançamento avisa quando há itens órfãos. server/README.md "House item store check (O953)".
- **Mapa revelado (beta)** (`revealmap-status`, `revealmap-build --force`, O1254; Comandos > Ações rápidas > Mapa e conteúdo > cartão "Mapa revelado (beta)" > Estado do mapa / Montar agora; no app desktop: Mapa; precisa do APK novo). Durante o beta todo jogador vê o mapa inteiro já explorado. O arquivo é feito sozinho em cada atualização do servidor e em cada mundo instalado, então o botão só serve se o arquivo faltar. Não reinicia o jogo. Detalhes: server/README.md "Map revealed in the beta (O1254)".
- **Mapa do site** (`worldmap-status`, `worldmap-build --force`, O1351; Comandos > Ações rápidas > Mapa e conteúdo > cartão "Mapa do site" > Estado do mapa / Desenhar agora; no app desktop: Mapa; precisa do APK novo). É o mapa do mundo que os jogadores abrem no site. Ele é desenhado sozinho em cada atualização do servidor e em cada mundo instalado, e leva uns dois minutos. Não reinicia o jogo. Detalhes: server/README.md "Public world map (O1351)".
- **Mundo gerado** (`world-status`, `world-install NOME [--write]`, `world-revert [--write]`, O963; Comandos > Ações rápidas > Mapa e conteúdo > cartão "Mundo gerado"; precisa do APK novo). Põe um mundo do gerador no lugar do mapa base. A pasta do mundo fica em `CHAOS_ROOT/worlds/NOME/`. "Baixar mundo" (`world-fetch NOME`) traz a pasta do release `world-NOME` do repositório privado, com o token do GitHub, e não mexe no servidor. "Ver estado" mostra o mundo instalado e os mundos da pasta; com um só, o nome vai para o campo. "Conferir mundo" só lê: confere mapa, casas, grades das instâncias e auditorias, e o servidor continua ligado. "Instalar mundo" (pede confirmação) para o servidor, copia o mundo com backup em `world-backups`, troca o mapName, desliga os eventos e as raids do mapa base que usam posições dele (`patch_world_base_scripts.py --off`, O988, O1059) e deixa o servidor desligado. Num mundo já instalado, o botão também desliga esses eventos. Antes de ligar, rode Itens das casas e o wipe de lançamento. "Voltar ao mapa anterior" (em Mais, pede confirmação) volta o mapName, religa esses eventos e raids (`--on`) e liga o servidor se estava ligado. A linha `world_scripts=off|on|failed` mostra o resultado. Um APK anterior a esta mudança mostra o resumo antigo: atualize em Config > Atualização do app. No app do PC: Ajustes do jogo > Mapa. server/README.md "Installing a generated world (new map phase 1) (O963)".
- **Wipe de lançamento** (`launch-wipe [--write]`): sem botão nos dois apps, por decisão do dono em 22/12/2026. É um passo de shell na VPS. `sudo /opt/chaos/repo/server/deploy/chaos-ctl.sh launch-wipe` só lê: mostra por tabela quantas linhas sairiam. Com `--write` faz um backup, para o servidor, apaga todos os personagens e o progresso e liga o servidor de novo se estava ligado. As contas ficam. Um app instalado antes disso ainda mostra o botão. No fim do beta, siga docs/BETA.md seção 9.
- **Guerra dos Reinos** (`realmwar-swap [--write]`, O864; Comandos > Ações rápidas > Mapa e conteúdo > card "Guerra dos Reinos"). A troca semanal da Fronteira: as zonas que mudaram de dono na virada da semana (segunda 06:00) ganham a versão do outro lado (`server/tools/install_realm_frontier.py --swap`). "Ver troca da Fronteira" só lê o mapa e diz quantas zonas trocariam. "Trocar a Fronteira" pede confirmação; se alguma zona mudou, para o servidor (salva todos), copia o mapa para `<mapa>.otbm.realmwar-swap-AAAAmmdd-HHMMSS`, grava só os tiles das zonas (map_write_guard.py recusa qualquer outra diferença), devolve dono e permissão e liga o servidor de novo; sem zona para trocar, o servidor continua ligado. Com a guerra desligada (`realmwar_config.lua` `enabled = false`, o padrão) os dois botões só avisam e nada roda. Precisa do APK novo (Config > Atualização do app). No app do PC: Ajustes do jogo > Mapa. server/README.md "Realm War (O864)".
- **Dados de spawn** (`spawn-data [--write]`, O765; Comandos > Ações rápidas > Mapa e conteúdo > card "Dados de spawn"). O passo que a documentação pedia na VPS depois de colocar áreas no mapa ou mudar spawns (`gen_bounty_pool.py`, `gen_bestiary_spawns.py`, `gen_poi.py`). "Ver dados de spawn" refaz o quadro de caçadas (bounty) e o bestiário a partir do mapa carregado numa pasta temporária e compara com os instalados: nada é gravado. "Gravar dados de spawn" pede confirmação, troca os arquivos que mudaram em `data/scripts/chaos` (o antigo fica como `ARQUIVO.before-spawn-data`) e refaz os marcadores do mapa (`data/chaos_poi.lua`). O servidor continua ligado; vale no próximo reinício (Painel > Reiniciar em...). Atualizar servidor copia de volta a cópia do repositório: o resultado avisa quando ela está atrasada (rode de novo depois de cada atualização até o repositório receber os arquivos novos). No app do PC: Ajustes do jogo > Mapa. server/README.md "Spawn data from the loaded map (O765)".
- **Recarregar uma tabela** (`reload-files`, `reload-file NOME [CONFIG]`, O312 / O765; Comandos > Ações rápidas > Servidor > card "Recarregar uma tabela"). "Listar" mostra as tabelas `*_config.lua` do servidor; toque numa para preencher o campo. "Recarregar" pede confirmação e lê de novo só aquela tabela no jogo, sem /reload e sem reiniciar, como o personagem admin da aba Config (grupo 6). No app do PC: Painel do jogo > Recarregar um arquivo.
- **Direitos de staff e classes** (`gm-set NOME GRUPO`, `vocations`, O765; Comandos > Ações rápidas > Jogadores > card "Contas" > "Direitos de staff" e "Classes (ids)"). Campos Personagem e Grupo (1 jogador, 2 tutor, 3 tutor sênior, 4 GM, 5 CM, 6 god); confirmação; o personagem precisa estar offline e o grupo vale no próximo login. Serve também quando ainda não existe personagem admin. "Classes (ids)" lista id=classe.
- **Desfazer servidor como chaos** (`server-user rollback`, O765; Comandos > Ações rápidas > Sistema (VPS) > card "Servidor como usuário chaos" > "Desfazer (unidade antiga)"). Põe de volta a unidade guardada pelo último Corrigir; não reinicia.
- **Publicar áreas com imagens** (`areas-publish --pictures`, O765; Comandos > Ações rápidas > Mapa e conteúdo > card "Mapas pedidos" > "Publicar com imagens"). Também uma imagem de cada área; precisa de numpy, Pillow e dos sprites na VPS (card "Assistir jogador" > Baixar sprites).
- **Estado do token do GitHub** (`github-token-status`, O765; Painel > card "Recompilar engine" > "Definir token do GitHub" > "Estado do token"). Só leitura: o repositório é privado? o token alcança o código e o Actions?
- **Logs de GM** (aba Logs, GM; `gm-logs [N] [NOME]`).
- **Métricas dos jogadores** (aba Painel, card "Métricas dos jogadores", botão "Atualizar métricas"; `metrics [--json]`, O253). Só
  leitura. Mostra por faixa de nível quantos personagens pararam de jogar (sem login há 14 dias ou mais), as 10 áreas e os 10
  monstros com mais mortes, a duração da primeira sessão de personagens novos e o tempo mediano jogado até os níveis 10, 25,
  50, 100 e 200. São contadores anônimos (sem nomes, contas nem IPs; testers e GMs ficam de fora), lidos da tabela
  `chaos_progress_metrics`; server/README.md "Progress metrics (O253)". Precisa do passo `sql` do `install_all.py` (ou o
  servidor cria a tabela ao ligar) e de um app recompilado para o card; o comando funciona pelo SSH sem isso.
  O258: o card "Funil dos jogadores" (logo abaixo, preenchido pelo mesmo botão) mostra a volta dos personagens novos nos dias 1, 3 e 7 por semana de entrada, quando cada sistema (masmorra, fenda, torre, mercado, guilda...) é usado pela primeira vez e as áreas onde ficaram os personagens que pararam; níveis até 2000 entram no tempo mediano. server/README.md "Funnel metrics (O258)".
  O437: o mesmo card "Funil dos jogadores" (no app desktop: Jogadores > "Métricas dos jogadores", tabela "Retenção por dia de criação") mostra, por dia de criação (dia do servidor), quantos personagens novos voltaram no dia 1 (o dia seguinte), nos dias 2 a 7, nos dias 8 a 30 e em algum dia de 1 a 7 e de 1 a 30, com a porcentagem de cada janela e um total dos dias com janela terminada. Cada personagem conta uma vez por janela; "dia 1" mais "dias 2-7" não é o mesmo que "algum dia de 1-7" (o mesmo personagem pode estar nos dois). A porcentagem só aparece com a janela terminada e a partir do dia em que a contagem começou (dias antes disso aparecem como "parcial"); grupos com menos de 5 aparecem como "<5". Sem nomes, contas nem IPs; testers e GMs ficam de fora. Precisa de um app recompilado para a seção nova e do servidor atualizado e reiniciado uma vez (Painel > Atualizar servidor); pelo SSH: `chaos-ctl.sh metrics`. server/README.md "Retention by creation day (O437)".
- **Novos jogadores** (aba Painel > card "Novos jogadores" > botões "Funil", "Pesquisa" e "Copiar"; no app desktop: Jogadores > Novos jogadores > Funil / Pesquisa; `newplayer-funnel [--days N] [--json] [--pt]` e `survey [--days N] [--json] [--pt] [--texts N]`, O374). Só leitura. O campo "Últimos dias" (1 a 3650, padrão 30) escolhe o período. "Funil": dos personagens que entraram pela primeira vez no período, quantos chegaram aos níveis 10, 20, 30, 50 e 100, quantos jogaram 1, 5 e 10 horas, e dos que pararam (sem login há 7 dias ou mais) em que faixa de nível, depois de quantos minutos jogados e depois de qual sistema (masmorra, fenda, mercado... ou "nenhum (só caçou)"). Grupos com menos de 5 aparecem como "<5". "Pesquisa": as respostas da janela que abre no jogo nos níveis 20 e 50 (uma vez por conta): quantos responderam e pularam, a nota média de diversão (1 a 5) e a distribuição, quantos recomendariam, e os textos de "O que te confundiu até agora?" (os mais novos primeiro, com nível e tempo jogado). Sem nomes, contas nem IPs; testers e GMs ficam de fora. "Copiar" copia o relatório para colar no Claude. Precisa do repositório atualizado na VPS (Painel > Atualizar servidor; o comando lê `server/tools/newplayer_report.py`), do passo `sql` do `install_all.py` para a tabela `chaos_survey` (ou o servidor cria ao ligar) e de um app recompilado para o card; pelo SSH: `chaos-ctl.sh newplayer-funnel --pt` e `chaos-ctl.sh survey --pt`. server/README.md "New player funnel and survey (O374)".
- **Saúde do jogo** (aba Painel > card "Saúde do jogo" > botão "Atualizar saúde do jogo"; no app desktop: Jogadores > Saúde do jogo > "Carregar gráficos (7 dias)" ou "Ver como texto"; `game-health [--days N] [--kv | --json] [--pt]`, O397). Só leitura. O campo "Últimos dias" (1 a 90, padrão 7) escolhe o período. Mostra: jogadores online por hora (barras com a média de cada hora; um buraco = servidor sem amostra), a média por hora do dia com a hora mais cheia e a mais vazia, mortes por hora e por hora de jogo, as 10 hunts mais usadas e as 10 menos usadas (horas caçando, personagem-horas, abates, mortes; toda hunt do mapa aparece, mesmo com 0), o ouro que entrou e saiu por fonte, e o funil dos novos jogadores dos últimos 30 dias (o mesmo do card Novos jogadores). Grupos com menos de 5 aparecem como "<5". Sem nomes, contas nem IPs. As hunts só enchem a partir desta atualização. Precisa do repositório atualizado (Painel > Atualizar servidor), do passo `sql` do `install_all.py` para a tabela `chaos_telemetry_area` (ou o servidor cria ao ligar) e de um app recompilado; pelo SSH: `chaos-ctl.sh game-health --pt`. server/README.md "Game health panel (O397)".
- **Relatório de equilíbrio** (aba Painel > card "Relatório de equilíbrio" > botões "Últimos dias", "Season atual", "Enviar por DM", "Último salvo", "Ligar automático", "Desligar" e "Copiar"; no app desktop: Jogadores > Relatório de equilíbrio; `balance-report [--days N | --season ID|current] [--pt] [--json] [--save] [--dm]`, `balance-report last`, `balance-report timer on|off|status`, O398). Compara as classes por faixa de nível: minutos por nível, mortes por hora caçando, dano por hora e a parte de cada classe no dano da faixa, e os 3 feitiços mais usados. Toda classe a mais de 15% da mediana da faixa (mortes: 25%) ganha uma sugestão, por exemplo "uns +6% de dano ou experiência". É só sugestão: nada muda no jogo. Classe com menos de 5 horas caçando na faixa aparece como "<5" e não é comparada. "Últimos dias" usa o campo (1 a 730, padrão 30); "Season atual" usa as datas da season (com os ajustes de `/season start|end`). "Enviar por DM" guarda em `/var/lib/chaos/balance` e o bot do Discord manda por DM em até 1 minuto (precisa do bot instalado e atualizado: Comandos > Bot do Discord > Instalar ou atualizar). "Ligar automático" liga um timer diário: quando uma season termina, o relatório dela é guardado e vai por DM sozinho. "Último salvo" mostra o mais novo guardado. O dano só conta com o log de combate ligado. Pelo SSH: `chaos-ctl.sh balance-report --pt`. server/README.md "Season balance report (O398)".
- **Builds da temporada** (aba Painel > card "Relatório de equilíbrio" > botão "Builds da temporada"; no app desktop: Jogadores > Relatório de equilíbrio > Builds da temporada; `season-builds [--pt] [--json] [--notes]`, O873). Lê o retrato diário das builds do ranking e lista, por linha de classe, as keystones que menos de 5% usa e os feitiços que nenhuma rotação usa. Sugere +10 a 20% para elas pelo modelo das keystones. Uma build acima de 40% só leva corte se o modelo a põe acima de +25%; fora isso fica (a regra do topo). Traz um rascunho das notas do patch. É só sugestão: nada muda no jogo. Botão novo: precisa do APK novo (Config > Atualização do app). Pelo SSH: `chaos-ctl.sh season-builds --pt --notes`. server/README.md "Build diversity (O873)".
- **Bugs e sugestões** (aba Painel > card "Bugs e sugestões" > botões "Atualizar", "Copiar tudo" e, em cada relato, "Fechar"; `feedback [--days N] [--all] [--category C] [--names]` e `feedback-close ID [NOTA]`). Mostra o que os jogadores mandaram em System > Report a Bug, os mais novos primeiro: número, data (UTC), categoria (Mapa, Texto errado, Técnico, Outro, Sugestão), o texto, a posição e o nível e a classe de quem mandou. O campo "Últimos dias" (1 a 3650, padrão 30) e a caixa "Incluir os já fechados" filtram. "Copiar tudo" copia a lista em texto simples, com uma linha pedindo ao Claude para classificar e priorizar: cole direto na conversa. "Fechar" (com a nota opcional do campo "Nota ao fechar") marca o relato como fechado. O app nunca pede nomes, e o servidor nunca imprime contas, IPs nem e-mails; sem `--names` o texto copiado não leva dado de jogador. Sugestões: o cliente base não tem a opção, então o jogador escreve `sugestão:` ou `suggestion:` no começo do texto em "Outro" (server/README.md "Bug reports"). Os bugs que os jogadores relatam no Discord também entram na lista, depois dos relatos do jogo: o bot guarda eles no banco dele (`bugs.sqlite3`), e o comando lê esse banco com `server/tools/feedback_discord.py`. Eles aparecem com o número 900000000 mais o número do bot (o bug #3 do Discord é o #900000003), a categoria Discord, a gravidade e quantos relatos teve. Não aparecem quando um filtro de categoria está escolhido. As sugestões do Discord que esperam decisão ou que você aceitou vêm em seguida, com o número 800000000 mais o número do bot e a categoria Sugestão (O1162). Elas se decidem na mensagem do bot, então "Fechar" não vale para elas. O texto de "Copiar tudo" pode ser colado na aba Tarefas da Forge. "Fechar" num bug do Discord marca ele como Corrigido no banco do bot, com a nota. O app instalado já mostra esses bugs, com a categoria "Outro"; o próximo APK escreve "Discord". Precisa do repositório atualizado na VPS (Painel > Atualizar servidor; o comando lê `server/tools/feedback_format.py`) e de um app recompilado para o card; pelo SSH: `chaos-ctl.sh feedback`.
- **Assistir jogador** (Comandos > Ações rápidas > Jogadores > Assistir jogador). Só leitura: o jogador não é avisado e nada
  muda no jogo.
  - **Ao vivo** (`cast NOME`): o jogo como o jogador vê, em movimento, uns 30 quadros por segundo. Os 15 x 11
    quadrados do andar dele, com itens animados, criaturas andando, magias, projéteis, barras de vida, nomes, falas e
    números de dano. Desenha também os outros andares que o jogo mostra (o de cima some quando há telhado ou teto
    sobre o jogador, como no jogo) e a luz: o escuro da noite e das cavernas, com um brilho redondo em volta de
    tochas, criaturas e magias que brilham. Nível, vida e mana embaixo. Para no botão Parar, ao trocar de aba, ao sair
    do app, num erro e depois de 30 minutos. Uma visão ao vivo por vez. Não desenha a interface do jogo. Precisa do app
    novo e do relay novo juntos para ver andares e luz; um dos dois antigos ainda mostra o andar do jogador.
  - **Tela preta (O265, 2026-10-26):** só nomes e barras de vida apareciam. O escuro do jogo (noite: luz do mundo 40 de
    255; subsolo: 0) era multiplicado sobre o quadro e os nomes são desenhados depois da luz. Agora o mapa nunca fica
    abaixo de uns 40% (botão **Luz clara**; **Luz do jogo** volta ao escuro de verdade) e as luzes dos itens (tochas)
    brilham de fato. Falhas de sprite aparecem na linha de estado: "Sprites: N sprite(s) não vieram (chave: motivo)" (o
    relay manda `sprerr`; o app conta imagens ilegíveis) e "Nenhum sprite chegou da VPS" quando há mapa e nenhuma
    folha. Precisa do app novo (APK) e do `cast_relay.py` novo na VPS (atualizar o repositório em Comandos > Versão do
    servidor).
  - **Ligar a porta de cast (uma vez):** o motor precisa do src-patch 0064 e de `castPort` no `config.lua` (porta só
    em 127.0.0.1, desligada por padrão). No app: Painel > Atualizar servidor com uma versão que tenha o patch 0064. A
    atualização roda o `install_all.py`, e o passo `castport` liga a porta (7179). Sem o app, na VPS:
    `sudo python3 -I /opt/chaos/repo/server/tools/install_all.py /opt/chaos/server --only castport`, depois Painel >
    Reiniciar (ou `chaos-ctl.sh restart`). Sem a porta o Ao vivo avisa "A porta de cast está desligada". Para ver as
    linhas JSON na VPS: `sudo /opt/chaos/repo/server/deploy/chaos-ctl.sh cast NOME` (Ctrl+C para parar).
  - **Foto** (`spectate NOME`): uma imagem só, desenhada na VPS, com nome, nível, vocação, vida, mana e posição
    embaixo. Funciona sem a porta de cast. No máximo uma a cada 0,8 s.
  Antes da primeira vez a VPS precisa do par de sprites do client: no mesmo card, **Baixar sprites** (confirmar;
  `spectate-pair fetch`) baixa o arquivo do ramo `windows-assets`, confere as somas SHA-256 e troca a pasta
  `/opt/chaos/pair` (a mesma do `CHAOS_SPRITE_PAIR` do site); acompanhe em **Log do download**
  (`spectate-pair log`) e confira em **Sprites na VPS** (`spectate-pair status`). Leva alguns minutos e usa uns
  2,3 GB de disco temporário. Sem o app, na VPS: `sudo /opt/chaos/repo/server/deploy/chaos-ctl.sh spectate-pair fetch`.
  A VPS precisa de `python3-numpy` e `python3-pil` (`sudo apt-get install python3-numpy python3-pil`).

## Atualização do app (O765)

Pedido do dono (2026-11-25): "coloque um auto update no app do celular". Config > card "Atualização do app" >
"Procurar atualização"; além disso o app procura sozinho uma vez por dia, depois do bloqueio de tela.

- Lê a lista de releases do GitHub (repositório público, sem token, sem conta, sem dado do servidor; só um
  User-Agent). Vale a release `adminapp-N` de maior N (prerelease conta, rascunho não) que tenha `CindersAdmin.apk` e
  `CindersAdmin.apk.sha256`. N é o versionCode que o workflow Admin app grava; a versão aparece como 2.N.
- Se N for maior que a versão instalada, o app pergunta. "Baixar e instalar" baixa o APK para o cache do app,
  continua de onde parou se a conexão cair, confere o tamanho e o SHA-256 e abre o instalador do Android.
- Na primeira vez o Android pede "Permitir desta fonte": o app abre a tela certa, e a instalação continua quando você
  volta.
- A chave SSH e as configurações ficam só se o APK novo tiver a mesma assinatura (os secrets `ANDROID_KEYSTORE_B64`,
  `ANDROID_KEYSTORE_PASS`, `ANDROID_KEY_ALIAS`, seção abaixo). Sem eles o Android recusa a troca.
- A primeira instalação de um app com este botão ainda é manual (o app antigo, até adminapp-139, não sabe se
  atualizar). Daí em diante ele se atualiza sozinho.
- Releases antigas sem o `.sha256` são ignoradas. Código: `AppUpdater.java` (tela), `AppUpdateInfo.java` (escolha da
  release, versão, SHA-256) e `AppApkFetcher.java` (download), testados por `AppUpdateInfoTest` (ci.yml).

## Instalar o app

1. No GitHub: Actions, **Admin app**, Run workflow. No fim, a Release `adminapp-N` tem o `CindersAdmin.apk` e o
   `CindersAdmin.apk.sha256` (a atualização do app confere).
2. Baixe o APK no celular, permita instalar desta fonte e instale.
3. **Assinatura estável (faça uma vez):** sem ela cada APK novo tem outra assinatura e você precisa desinstalar o app
   antes de instalar o novo (a chave SSH some junto). Crie a chave de assinatura num computador:
   `keytool -genkeypair -keystore admin.jks -alias cinders -keyalg RSA -keysize 3072 -validity 9125`
   e cadastre em Settings, Secrets, Actions: `ANDROID_KEYSTORE_B64` (`base64 -w0 admin.jks`),
   `ANDROID_KEYSTORE_PASS` e `ANDROID_KEY_ALIAS` (`cinders`). Guarde o `admin.jks` num cofre de senhas.

## Ligar o app à VPS (3 minutos)

1. A VPS precisa do repositório em `/opt/chaos/repo` (o mesmo de `docs/LAUNCH.md`). Traga a versão nova:
   `cd /opt/chaos/repo && git fetch origin --tags && git checkout <tag>` (ou `git pull`). O repositório é privado: o
   `git` precisa do token (a seção "Repositório privado e o token do GitHub", acima; o `chaos-ctl.sh update-apply` já o
   usa sozinho; à mão, com `GIT_CONFIG_*` como no passo "primeira vez").
2. App, aba **Config**: endereço da VPS, porta (22), usuário `chaosadmin`. Salvar.
3. **Gerar chave**, depois **Copiar comando do servidor**. Cole esse comando no terminal da VPS (como root ou com sudo).
   Ele cria o usuário `chaosadmin`, instala a chave e libera `sudo` só para o `chaos-ctl.sh`.
4. **Testar conexão**. Na primeira vez o app mostra a impressão digital do servidor: confira com
   `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` na VPS. Daí em diante ela fica fixada; se mudar, o app recusa
   (proteção contra alguém no meio do caminho).

### Acesso total (root)

O padrão é o mínimo: o `chaosadmin` só roda o `chaos-ctl.sh` como root. Isso já cobre o servidor do jogo. Para o
terminal do app ser root de verdade (instalar pacotes, mexer no sistema), rode na VPS, no lugar do passo 3:
`echo 'ssh-rsa AAAA...' | sudo /opt/chaos/repo/server/deploy/chaos-ctl.sh install-admin --full -`
(a chave pública vem de **Copiar chave pública**). Quem pegar o celular desbloqueado fica com a VPS inteira.

O `install-admin` **adiciona** a chave e mantém as que já estão lá (desde 2026-10-30): o celular e o app de admin do
Windows podem ter cada um a sua chave. Rodar de novo com a mesma chave não duplica nada.

## Segurança

- A chave privada fica criptografada com uma chave do Keystore do Android. Não vai para backup da nuvem.
- O app pede a senha, PIN ou digital do celular ao abrir e depois de 1 minuto fora. Sem bloqueio de tela ele avisa.
- Captura de tela: **Config > Tela > Permitir captura de tela**, ligada por padrão (para o dono poder mostrar um erro
  num print). Desligada, o Android bloqueia prints e a miniatura na lista de apps recentes. Em qualquer caso a janela
  fica bloqueada enquanto o campo Senha de Comandos > Contas está em foco ou tem texto. A chave privada nunca aparece
  na tela.
- O app não abre porta nenhuma na VPS e nenhum painel na internet. Só SSH, com chave (sem senha).
- O token do GitHub (repositório privado, O530) fica só na VPS, em `/etc/chaos/github.token` (root, modo 600). Os apps o
  enviam uma vez pelo stdin e nunca o recebem de volta; o app do PC se atualiza pedindo à VPS um endereço assinado de
  poucos minutos para cada arquivo, e confere a assinatura Ed25519 antes de trocar o programa. Perdeu um aparelho ou o
  token vazou: apague o token em Settings > Developer settings do GitHub e defina outro.
- Para tirar o acesso: apague `/home/chaosadmin/.ssh/authorized_keys` e `/etc/sudoers.d/chaos-admin` na VPS.
- Perdeu o celular: faça isso na hora, de outro aparelho.
- Recomendado na VPS: `PasswordAuthentication no` e `PermitRootLogin no` (`tools/linux/harden_vps.sh` faz isso).

## Comandos do servidor (`chaos-ctl.sh`)

`status`, `start`, `stop`, `restart [segundos]`, `save`, `backup`, `backups`, `logs [n]`, `errors [n]`,
`gm-logs [n] [NOME]`, `metrics [--json]`, `testers start [N] [MINUTOS] [--restart SEGUNDOS] [--keystones] [--checks] [--closed] [--journey [--level L]] [--guided] | closed on|off|status | stop | status | report | log [N] | cleanup [--yes]` (bots de teste, server/README.md "Tester bots"), `errors clear`, `vps [info] | upgrade | upgrade-log [N] | reboot MIN | reboot-cancel`, `services`, `service NOME start|stop|restart`, `service-log NOME [N]`, `players`, `vocations`, `broadcast TEXTO`, `kick NOME`, `open`, `close`, `catalog NOME`,
`panel NOME ACAO JSON`, `reload-files`, `reload-file NOME [CONFIG]` (uma tabela `*_config.lua` no jogo sem /reload, grupo 6), `update TAG now|at-save` e `rollback now|at-save` (layout padrão; no kit, `rollback now` é
`update-rollback`), `update-check`, `update-apply [--no-client] [--no-downloads] [--no-site] [--no-map]`, `update-status`,
`update-rollback`, `update-log`, `engine-build [status | start [--client-build N] | log [N]]` (recompila o engine no GitHub, O436), `github-token-set` (o token do repositório privado no stdin, O530; `engine-build-token-set` é o mesmo) e `github-token-status`, `admin-desktop-releases` e `admin-desktop-asset-url TAG NOME` (o auto-atualizar do app do PC pergunta à VPS), `publish-update TAG` (atualização do cliente, docs/LAUNCH.md "Publishing a client
update"), `publish-log`, `site-install`, `site-log`, `areas-publish [--pictures] [--rotate]`, `house-fix [--write]`, `revealmap-build [--force]`, `revealmap-status`, `spawn-data [--write]`, `xp-rate`, `client-pair [show | set N]`, `beta-mode [status | on | off] [restart]`, `clientservices-impl [status | rust | python]`, `cf-tunnel-setup ENDEREÇO` (token no stdin), `cf-tunnel-status`, `cf-tunnel-firewall [status | on]`, `wsbridge [status | start | stop | build]`, `health`, `cleanup [--yes]`, `account-create NOME`,
update"), `publish-log`, `site-install`, `site-log`, `areas-publish [--pictures] [--rotate]`, `house-fix [--write]`, `spawn-data [--write]`, `xp-rate`, `client-pair [show | set N]`, `pair-key-install N [ARQUIVO] [--replace]` e `pair-key-status` (chave das sprites, O827), `beta-mode [status | on | off] [restart]`, `clientservices-impl [status | rust | python]`, `health`, `cleanup [--yes]`, `account-create NOME`,
update"), `publish-log`, `site-install`, `site-log`, `areas-publish [--pictures] [--rotate]`, `house-fix [--write]`, `spawn-data [--write]`, `xp-rate`, `client-pair [show | set N]`, `beta-mode [status | on | off] [restart]`, `clientservices-impl [status | rust | python]`, `cf-tunnel-setup ENDEREÇO` (token no stdin), `cf-tunnel-status`, `cf-tunnel-firewall [status | on]`, `wsbridge [status | start | stop | build]`, `health`, `cleanup [--yes]`, `account-create NOME`, `minievent-status`,
update"), `publish-log`, `site-install`, `site-log`, `areas-publish [--pictures] [--rotate]`, `house-fix [--write]`, `spawn-data [--write]`, `xp-rate`, `client-pair [show | set N]`, `pair-key-install N [ARQUIVO] [--replace]` e `pair-key-status` (chave das sprites, O827), `hardening-status [ARQUIVO]` (proteções do cliente, O828), `beta-mode [status | on | off] [restart]`, `clientservices-impl [status | rust | python]`, `health`, `cleanup [--yes]`, `account-create NOME`,
update"), `publish-log`, `site-install`, `site-log`, `areas-publish [--pictures] [--rotate]`, `house-fix [--write]`, `spawn-data [--write]`, `xp-rate`, `client-pair [show | set N]`, `beta-mode [status | on | off] [restart]`, `clientservices-impl [status | rust | python]`, `cf-tunnel-setup ENDEREÇO` (token no stdin), `cf-tunnel-status`, `cf-tunnel-firewall [status | on]`, `wsbridge [status | start | stop | build]`, `health`, `cleanup [--yes]`, `failsafe-status`, `failsafe-set KEY VALUE`, `failsafe-install`, `widespellids-status`, `widespellids-on [restart]`, `widespellids-off [restart]` (ids largos de magia, O982), `account-create NOME`, `minievent-status`,
`account-password NOME`, `discord-set CANAL` (URL no stdin) | `discord-enable` | `discord-disable` | `discord-test [CANAL|all]` | `discord-status`, `discord-bot status | install | set NOME | start | stop | restart | logs [N] | patchnotes`, `pay-status`, `pay-set NOME` (valor no stdin), `pay-test`, `pay-enable`, `pay-disable`, `pay-find` (busca no stdin), `pay-refund PEDIDO [CENTAVOS] --yes`, `newplayer-funnel`, `survey`, `game-health [--days N] [--kv | --json] [--pt]`, `balance-report [--days N | --season ID|current] [--pt] [--json] [--save] [--dm] | last | auto | timer on|off|status`, `season-builds [--pt] [--json] [--notes]`, `install-admin`, `spectate NOME`, `spectate-pair [status | fetch | log [N]]`. Todos com argumentos conferidos (números, nomes, tags de release), nada de
shell livre. Rode `chaos-ctl.sh help`. Aviso, expulsar, abrir, fechar e salvar passam pelo arquivo `remote.cmd`
(`server/README.md`, "Remote admin commands"): o servidor do jogo precisa estar com os scripts novos.

## Onde fica cada comando (O765)

Pedido do dono (2026-11-25): "Eu não tenho essa opção das casas no app de admin. Veja quais funções estão faltando e
adicione". O botão das casas já estava no código (O758), mas o app instalado era o adminapp-139 (2026-11-08): tudo
depois dessa data só aparece com o APK novo (Atualização do app, acima). Cada comando de `chaos-ctl.sh` e o seu
lugar no app (aba > card > botão). AR = Comandos > Ações rápidas; depois de AR vem a seção do layout compacto (O798,
acima).

| Comando | Onde no app |
|---|---|
| `status`, `players` | Painel (atualiza sozinho) |
| `start`, `stop`, `save`, `restart [S]`, `backup` | Painel > Ações |
| `logs`, `errors [clear]`, `gm-logs`, `update-log`, `publish-log`, `site-log` | Logs |
| `metrics`, `newplayer-funnel`, `survey`, `game-health`, `balance-report`, `feedback`, `feedback-close` | Painel > cards de métricas, Novos jogadores, Saúde do jogo, Relatório de equilíbrio, Bugs e sugestões |
| `forge-data [--days N] [--text]` | Painel > Saúde do jogo > Copiar para o Forge (O1149; no app desktop: Jogadores > Saúde do jogo > Dados para o Forge). O botão do Android precisa de um APK novo |
| `season-builds [--pt] [--json] [--notes]` | Painel > Relatório de equilíbrio > Builds da temporada (O873; no app desktop: Jogadores > Relatório de equilíbrio > Builds da temporada) |
| `update-check`, `update-apply`, `update-status`, `update-rollback` | Painel > Atualizar servidor (Voltar à versão anterior em Mais) |
| `engine-build`, `github-token-set`, `github-token-status` | Painel > Recompilar engine (> Definir token do GitHub) |
| `auto-update status / on / off / time / run-prep / run-save [--now] / log` | Painel > Atualização automática (O767; Rodar agora em Mais). Uma versão que foi desfeita não volta sozinha: espera um commit ou release novo, ou Painel > Atualizar servidor à mão |
| `launch-check` | AR > Servidor > Conferir lançamento |
| `broadcast`, `kick`, `open`, `close` | AR > Jogadores > Aviso para todos / Expulsar um personagem; AR > Servidor > Login |
| `spectate`, `cast`, `spectate-pair status / fetch / log` | AR > Jogadores > Assistir jogador |
| `update TAG`, `rollback` | AR > Servidor > Versão do servidor (Voltar versão em Mais) |
| `xp-rate`, `client-pair`, `beta-mode`, `clientservices-impl` | AR > Servidor > Taxa de XP / Modo beta (testes); AR > Cliente e site > Par do cliente / Serviços da tela de login (Rust) |
| `pair-key-install`, `pair-key-status` | AR > Cliente e site > Chave das sprites (Gravar chave / Ver chaves; O827, APK novo) |
| `hardening-status` | AR > Cliente e site > Chave das sprites > Proteções do cliente (O828, APK novo) |
| `account-create`, `account-password`, `gm-set`, `vocations` | AR > Jogadores > Contas (Direitos de staff e Classes (ids) em Mais) |
| `minievent-status` | AR > Jogadores > Mini-eventos > Estado (O829) |
| `discord-*`, `discord-bot *` | AR > Discord e pagamentos > Discord / Bot do Discord (webhooks, Instalar, os valores e o patch automático em Mais) |
| `help-ai status / on / off / logs`, `help-ai set-key` (chave no stdin) | AR > Discord e pagamentos > Ember, a IA do canal Help > Estado / Ligar / Desligar / Logs (Salvar chave em Mais; O1260, precisa do APK novo; desktop: Discord > Ember, a IA do canal Help) |
| `pay-*` | AR > Discord e pagamentos > Pagamentos (doações) (chaves, Sandbox / Live, categoria, webhooks e Desativar em Mais) |
| `pay-find [BUSCA]` (busca no stdin) | AR > Discord e pagamentos > Pagamentos (doações) > Buscar doação (O918; desktop: VPS e manutenção > Pagamentos (doações) > Buscar doação) |
| `pay-refund PEDIDO [CENTAVOS] [--already CENTAVOS] --yes` | AR > Discord e pagamentos > Pagamentos (doações) > Reembolsar, com confirmação que mostra a linha do pedido (O918; desktop: Reembolsar tudo / Reembolsar parte) |
| `oauth-status`, `oauth-set PROVEDOR` (chaves no stdin), `oauth-test` | AR > Discord e pagamentos > Login com Google e Discord > Estado / Salvar Google / Salvar Discord / Salvar endereço / Testar (O903; endereço de retorno e Desligar em Mais; precisa do APK novo) |
| `health`, `cleanup`, `backups`, `timezone [set]` | AR > Sistema (VPS) > Saúde e espaço (Limpar sobras e Ajustar para São Paulo em Mais) |
| `failsafe-status`, `failsafe-install`, `failsafe-set autoRollback on / off` | AR > Sistema (VPS) > Failsafe (volta sozinho) > Estado / Instalar ou atualizar / Ligar volta automática / Desligar volta automática (O830; Instalar e Ligar em Mais; precisa do APK novo). No kit do beta, Estado mostra `kit_paths=installed`; com `missing`, toque em Instalar ou atualizar |
| `widespellids-status`, `widespellids-on [restart]`, `widespellids-off` | AR > Sistema (VPS) > Ids largos de magia > Estado / Ligar / Ligar e reiniciar / Desligar (O982; Ligar e reiniciar e Desligar em Mais; precisa do APK novo; desktop: VPS e manutenção > Ids largos de magia) |
| `cf-tunnel-setup HOST` (token no stdin), `cf-tunnel-status`, `cf-tunnel-firewall [status / on]`, `wsbridge status / start / stop / build` | AR > Sistema (VPS) > Túnel Cloudflare > Configurar / Ver / Fechar portas / Ligar ponte / Desligar ponte / Recompilar ponte (O826; precisa do APK novo) |
| `r2-set CONTA BUCKET ENDEREÇO` (chave no stdin), `r2-status`, `r2-push`, `r2-off`, `r2-game-push`, `r2-game-off` | AR > Cliente e site > Downloads no R2 > Salvar / Ver / Enviar pacotes / Desligar / Enviar o jogo / Jogo pela VPS (O1138, O1139; precisa do APK novo; desktop: Downloads no R2) |
| `site-cloudflare [status / on / off]` | AR > Sistema (VPS) > Site pela Cloudflare > Ver / Ligar / Desligar (O1137; precisa do APK novo; desktop: VPS e manutenção > Site pela Cloudflare) |
| `server-user status / fix / log / rollback` | AR > Sistema (VPS) > Servidor como usuário chaos (Corrigir e reiniciar e Desfazer em Mais) |
| `vps info / upgrade / upgrade-log / reboot / reboot-cancel` | AR > Sistema (VPS) > VPS (Reiniciar em, Reiniciar VPS e Cancelar reinício em Mais) |
| `services`, `service`, `service-log` | AR > Sistema (VPS) > Serviços |
| `testers *`, `journey *`, `botmap-build`, `botmap-status`, `botcheck-top` | AR > Testers e bots > Testers / Bots de jornada / Mapa dos bots / Detecção de bots (no Testers: modo fechado, Iniciar em modo fechado, Iniciar jornada a pé e Apagar os testers em Mais; Apagar os bots de jornada e Novo endereço do mapa em Mais) |
| `testers start 4 90 --guided --restart 300` | AR > Testers e bots > Testers > botão "Iniciar rodada guiada (4 bots)" (O820; precisa do APK novo) |
| `testers counted status / on 4 / off`, `testers start N M --counted --checks --restart 300` | AR > Testers e bots > Testers > linha "Contar como jogadores" > Status / Ligar 4h / Desligar, e o botão "Iniciar contando como jogadores" (O797; precisa do APK novo) |
| `site-install`, `publish-update`, `publish-apk`, `publish-unity`, `update-downloads` | AR > Cliente e site > Site e update do client (Tirar o app do update, client Unity e Trocar os downloads em Mais) |
| `areas-publish [--pictures] [--rotate]` | AR > Mapa e conteúdo > Mapas pedidos (Novo endereço e Publicar com imagens em Mais) |
| `house-fix [--write]` | AR > Mapa e conteúdo > Casas do mapa |
| `house-store-check [--rescue [--write]]` | AR > Mapa e conteúdo > Itens das casas |
| `world-status`, `world-install NOME [--write]`, `world-revert [--write]` | AR > Mapa e conteúdo > Mundo gerado (O963; precisa do APK novo) |
| `revealmap-status`, `revealmap-build [--force]` | AR > Mapa e conteúdo > Mapa revelado (beta) (O1254; precisa do APK novo) |
| `worldmap-status`, `worldmap-build [--force]` | AR > Mapa e conteúdo > Mapa do site (O1351; precisa do APK novo) |
| `world-fetch NOME` | AR > Mapa e conteúdo > Mundo gerado > Baixar mundo (precisa do APK novo) |
| `spawn-data [--write]` | AR > Mapa e conteúdo > Dados de spawn |
| `realmwar-swap [--write]` | AR > Mapa e conteúdo > Guerra dos Reinos (O864; precisa do APK novo) |
| `reload-files`, `reload-file` | AR > Servidor > Recarregar uma tabela (também Comandos > Painel do jogo) |
| `catalog`, `panel` | Comandos > Painel do jogo |
| `install-admin` | Config > Chave SSH deste celular > Copiar comando de instalação (o comando roda na VPS) |

Sem botão de propósito: `launch-wipe` (dono, 22/12/2026; docs/BETA.md seção 9),
`spectate-pair fetch-now` (o mesmo download em primeiro plano; o botão usa `fetch`),
`engine-build-token-set` (nome antigo de `github-token-set`), `admin-desktop-releases` e `admin-desktop-asset-url`
(o auto-atualizar do app do PC), `server-user-impl` (interno), `balance-report auto` (o timer roda),
`clientservices-impl` sem argumento é o mesmo que status. O app do PC (desktop/) tem os mesmos comandos
(`tools/ci/check_desktop_commands.py`).

## Limites conhecidos

- Nada disso rodou num servidor e num celular de verdade ainda. Testados: o script (`chaos_ctl_test.py`), a
  atualização do kit (`chaos_kit_update_test.py`: repositório, releases, systemctl e banco falsos) e os comandos do
  jogo (`remote_cmd_test.lua`) com motor simulado. O app 2.1 foi compilado; as telas novas (Atualizar servidor, Taxa
  de XP, Contas, Saúde, Logs GM) não foram abertas num aparelho.
- Assistir jogador: a Foto foi testada com um motor simulado e sprites sintéticos (`spectate_test.lua`,
  `spectate_render_test.py`, `chaos_ctl_test.py`). O Ao vivo tem testes do relay com quadros sintéticos
  (`cast_relay_test.py`, agora também andares, regra do telhado, luz e efeitos de outros andares) e do motor
  (`chaoscast_test.cpp`); o motor com o patch 0064 compila. O app compila só contra o `android.jar` com o `javac` (a
  máquina de build não tem o Android SDK, então o gradle não rodou); a conta de andares e luz (`CastMath`) rodou numa
  JVM. O card não foi aberto num celular: andares, luz e a regra do telhado nunca foram vistos na tela.
- O terminal executa um comando por vez (sem programas interativos como `nano` ou `top`). Use `top -bn1` no lugar de `top`.
- O layout assumido é o de `docs/LAUNCH.md` (`/opt/chaos`, unidade `chaos-server`). Outro layout: veja abaixo.

## Outro layout na VPS (o kit em /opt/chaos-trial)

O `chaos-ctl.sh` roda pelo `sudo -n`, que apaga as variáveis de ambiente: `CHAOS_UNIT=... ` no shell não chega nele.
Os caminhos ficam em `/etc/chaos/ctl.conf` (dono root, sem escrita para grupo e outros; só linhas `CHAVE=valor`, nunca
executado). Para o kit Linux em `/opt/chaos-trial`, como root:

    cp server/deploy/chaos-trial-server.service /etc/systemd/system/chaos-server.service
    # deixe User=chaos e Group=chaos (nunca o dono de /opt/chaos-trial: se o root extraiu o kit, o jogo rodaria como root).
    # Depois, no app: Comandos > Ações rápidas > Sistema (VPS) > Servidor como usuário chaos > Corrigir (cria o usuário e passa as pastas)
    /opt/chaos-trial/stop-server.sh        # se ele estiver rodando à mão
    systemctl daemon-reload && systemctl enable --now chaos-server
    mkdir -p /etc/chaos && cp server/deploy/ctl.conf.trial.example /etc/chaos/ctl.conf && chmod 644 /etc/chaos/ctl.conf

O exemplo aponta o log, o `chaos.env` do kit (banco na porta 3307), o pid do motor (salvar e backup mandam o sinal só
para ele) e o cliente do banco do kit (`/opt/chaos-trial/mariadb/bin/mariadb`; a VPS não tem `mysql`). Detalhes:
`server/README.md`, "Remote admin commands".
