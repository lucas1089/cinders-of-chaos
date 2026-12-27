# Plano de segurança do jogo

Decidido pelo dono em 24/12/2026: duas etapas no cliente, mais proteção contra DDoS e contra roubo de sprites. Este é o
documento principal. Ele diz o que já existe, o que falta, quem faz e em que ordem. Os detalhes ficam nos textos citados.

Guarde senhas, tokens, chaves privadas e o IP da VPS fora do repositório, do chat, das capturas de tela e dos PRs.
Para conferir uma chave, compare a impressão digital. Registre só o resultado da comparação.

**Como usar este plano.** A equipe de desenvolvimento verifica o código. O dono confirma o que está ativo no ambiente
do beta e decide se libera o acesso. Para cada item, registre em local privado a data, a versão, o responsável, o
resultado e a próxima ação. Use “pendente” quando faltar evidência. Uma execução de CI cobre apenas a versão e o
ambiente testados. As verificações de abertura estão na [seção 10](#10-antes-de-abrir-o-beta).

## 1. Resumo

| # | O que | Protege | Situação | Quem |
|---|---|---|---|---|
| 1 | Par de sprites criptografado e ofuscação do Linux | sprites | pronto e testado em CI, desligado | dono grava a chave |
| 2 | Trava na publicação e no botão do app | jogadores e sprites | pronta | feito |
| 3 | Limite de pedidos da chave, com aviso | sprites | pronto, vale com o engine novo | feito |
| 4 | Conferência de vazamento antes de publicar | sprites | pronta | feito |
| 5 | Jogo pela Cloudflare | DDoS | pronto e testado em CI, nunca ligado na VPS | dono liga |
| 6 | Site e downloads pela Cloudflare | DDoS | prontos no código, desligados | dono |
| 7 | IP novo na VPS | DDoS | depois de 5 e 6 | dono |
| 8 | Proteção do jogo aberto | sprites e trapaça | pacote de teste pronto, desligada para os jogadores | dono, com teste de jogadores do beta |
| 9 | Pacote, atualizador e acessos à publicação | distribuição do cliente | validar a cada versão | desenvolvimento e dono |
| 10 | Acesso administrativo, site e pagamentos | contas e economia | confirmar na instalação | dono |
| 11 | Cópia externa cifrada e restauração | personagens e dados pessoais | ensaiar com uma cópia real | dono e desenvolvimento |
| 12 | Alertas, resposta e comunicação | continuidade e privacidade | ensaiar antes de abrir | dono |

Datas: o beta abre em 29/01/2027 e o congelamento de novidades é em 08/01/2027 (docs/BETA.md). Os itens 1 a 7 precisam estar
decididos antes do congelamento. Se faltar tempo, o item 5 vem primeiro: um ataque para o jogo na hora.

## 2. O que o código oferece

| Controle | Como confirmar |
|---|---|
| Login e conexões | Confira a impressão digital da chave do servidor, o limite de tentativas e o tempo de espera da versão instalada. Se encontrar uma chave padrão ou de desenvolvimento, suspenda a publicação. |
| Cliente oficial | Em ambiente fechado, confirme que a versão oficial entra e a de desenvolvimento é recusada. O modo `log` apenas registra. Para o beta, confira `enforce` e a lista de versões aceitas. |
| Atualizações | O atualizador verifica a assinatura do manifesto e a integridade dos arquivos quando configurado. Confira a chave pública embarcada e teste a atualização do pacote anterior. |
| Scripts, janelas e sprites | Verifique o pacote entregue ao jogador. O empacotamento dos scripts e a proteção das sprites são opções distintas. |
| Regras do jogo | O servidor valida ações e decide dano, itens, ouro e magia. Teste também cancelamento, reconexão e repetição de pedidos de compra, troca e recompensa. Aplicar cada efeito uma única vez e conferir os registros correspondentes. |
| Bots | Revise os [sinais de comportamento](BOT_DETECTION.md) com o histórico da conta. Registre a justificativa de uma sanção e ofereça um canal de revisão. |
| VPS e recuperação | Confira firewall, SSH, atualizações e alertas na máquina instalada. Ensaie a recuperação com o jogo fechado para jogadores. Consulte B13 a B15 em [Prontidão do beta](BETA_READINESS.md). |

## 3. Pendências registradas em 24/12/2026

Confirme o estado atual no painel e na instalação antes de agir.

1. O nome do jogo e o do site apontam direto para a VPS. Um ataque nela derruba os dois juntos.
2. O par de sprites é publicado sem criptografia. O que já foi baixado não dá para recuperar.
3. O botão "Recompilar com client novo" do app sempre pede o par aberto. Depois de ligar a criptografia, ele a desfaria.
4. Nada impede publicar um cliente criptografado sem a chave no servidor. Nesse caso ninguém entraria.
5. A atualização tem cerca de 2 GB e sai da mesma VPS do jogo. Muitos downloads ao mesmo tempo disputam a rede com o jogo.

## 4. Etapa 1: sprites

**Claude**
- [x] Teste em CI (workflow `pair-key-live.yml`, O1126): servidor com a chave, cliente com o par criptografado, login até o mapa. Também o caso sem a chave, que
      deve parar com uma mensagem clara.
- [x] Trava: `publish-update` recusa um cliente criptografado se a chave do par não estiver na VPS ou for outra.
- [x] O app pede a criptografia sozinho quando a chave do par está gravada.
- [x] Limite de pedidos da chave por conta e por endereço, registro e aviso para a equipe quando alguém exagera.
- [x] Conferência final: o pacote de jogador não sai se algum arquivo de arte estiver aberto.
- [x] Ofuscação do cliente Linux ligada no mesmo pacote criptografado. O de Windows já sai sem símbolos.

**Dono**, só depois do teste passar
- [ ] Gerar uma chave nova para o par, na sua máquina, e guardar uma cópia fora da VPS.
- [ ] App admin: Comandos > Ações rápidas > Cliente e site > Chave das sprites > Gravar chave. Precisa do APK novo
      (Config > Atualização do app).
- [ ] GitHub: segredo `CHAOS_PAIR_KEY` com a mesma chave. Conferir a impressão digital em Ver chaves.
- [ ] Publicar pelo app, como sempre.

**Regras**
- Um par novo usa uma chave nova. Assim, uma chave vazada abre um par só.
- A ordem é sempre: chave na VPS, pacote, publicação.
- Para desfazer uma publicação com defeito, suspenda a distribuição e retome o último pacote assinado e compatível
  já validado. Confira a versão mínima do cliente e o par aceito pelo servidor. Teste o login e a atualização antes de reabrir.
- Publicar arte aberta é uma decisão separada do dono. Uma cópia distribuída não pode ser recolhida. Mantenha apenas
  as chaves dos pares ainda autorizados. Em caso de vazamento, siga a seção 11.

Passo a passo técnico: server/README.md "Sprite key on the server (O827)".

## 5. DDoS

### 5.1 Jogo pela Cloudflare
O túnel usa uma conexão de saída da VPS para transportar o login e o jogo por WebSocket seguro. O site, o SSH,
os downloads e a transmissão para espectadores têm caminhos próprios. Confira a elegibilidade e os limites do plano
com o provedor. A latência ainda precisa ser medida.

**Claude**
- [x] Teste em CI da ponte com o servidor real e o cliente real, usando um endereço local no lugar da Cloudflare (O1136).
      Login, troca de mapa, queda, volta e ponte desligada passaram. O ping foi de 8 ms com e sem a ponte.
- [ ] Medição de ping pela Cloudflare real, direto e pela Cloudflare, para comparar antes de fechar as portas.

**Dono**
- [ ] Criar o túnel na Cloudflare e ligar no app: Comandos > Ações rápidas > Sistema (VPS) > Túnel Cloudflare. Os oito passos
      estão em [server/README.md](../server/README.md), seção O826.
- [ ] Confirmar `edge=ok` em `chaos-ctl.sh cf-tunnel-status` e a variável `CHAOS_WS_URL` no pacote novo.
      Testar login, troca de mapa e reconexão pelo túnel. A ponte na porta 8099 deve permanecer local.
- [ ] Conferir o acesso administrativo por uma segunda sessão e o console de recuperação do provedor.
      Se o túnel falhar, manter a última rota funcional até corrigir a causa.
- [ ] Deixar o "Bot Fight Mode" desligado no domínio todo (ele não tem exceção por regra, segundo
      developers.cloudflare.com/bots/get-started/bot-fight-mode). Só o modo "Under Attack" pode ser definido por
      endereço, com uma Configuration Rule que mantenha o endereço do jogo fora dele. O cliente do jogo não consegue
      responder a essas telas, e o login falharia.
- [ ] Jogar alguns dias com os dois caminhos abertos. Só depois tocar em Fechar portas.

Depois da mudança, conferir as regras efetivas para IPv4 e IPv6. No modo túnel, as portas 7171 e 7172 deixam de
receber conexões públicas diretas. Com gateways próprios, só os gateways autorizados devem chegar ao motor pela rede.
O comando de fechamento do túnel pode deixar 8090 aberta. Confira se o cliente usa o site HTTPS para os serviços
da tela inicial antes de restringir essa porta. Revise também a transmissão de espectadores, o SSH e os bancos.
Guarde uma lista das portas necessárias, com a finalidade de cada uma.

### 5.2 Site pela Cloudflare
- [x] **Claude:** botão no app para o site reconhecer o endereço do visitante atrás da Cloudflare (O1137).
- [ ] **Dono:** no app, Comandos > Ações rápidas > Sistema (VPS) > Site pela Cloudflare > Ligar. Precisa do APK novo.
      Pelo shell: `sudo chaos-ctl.sh site-cloudflare on`. Vale para Apache; com nginx o comando recusa e nada muda.
- [ ] **Dono:** depois disso, ligar a nuvem laranja no domínio e no `www`, com SSL em **Full (strict)**.
      Tocar em Ver no mesmo cartão: deve aparecer `setting=on` e `proxied=yes`.
- [ ] Validar os limites de login por visitante e a renovação do certificado.
- [ ] Conferir que o site recebe tráfego apenas pelos caminhos previstos, incluindo IPv6. Testar o acesso ao site,
      a recuperação de conta e a atualização do cliente depois da mudança.
- [x] **Claude:** estudo dos downloads grandes, abaixo.
- [x] **Dono:** levar os dois pacotes de instalação para o R2 (decidido em 25/12/2026).
- [x] **Claude:** comandos e botão no app para o R2 (O1138).
- [ ] **Dono:** os passos abaixo.
- [x] **Claude:** arquivos do launcher e das atualizações do jogo no R2 (O1139). É de lá que vem a maior parte do peso.
- [ ] **Dono:** o passo 8 abaixo.

**Downloads fora da VPS (estudo de 25/12/2026)**

A nuvem laranja sozinha não tira os downloads da VPS:
- O pacote 175 do Windows tem 524 MB. O cache do plano grátis aceita até 512 MB por arquivo.
- Os arquivos de atualização não têm extensão, e a Cloudflare só guarda sozinha os tipos da lista dela.
- Um volume de sprites pode chegar a 1 GB, acima do mesmo limite.

**Passos do dono**

1. Na Cloudflare, abra R2 e ative o serviço. Ela pode pedir um cartão, mesmo para usar só a parte grátis.
2. Crie um bucket, por exemplo `chaos-downloads`, na localização automática.
3. No bucket, abra Settings > Custom Domains e conecte um endereço do seu domínio, como `dl.seudominio.com`.
   Espere aparecer Active. Deixe o endereço `r2.dev` desligado.
4. Em R2 > Manage API tokens, crie um token com permissão Object Read & Write, só para esse bucket.
   Copie o Access Key ID e o Secret Access Key. O segredo aparece uma vez só. Não mande esses valores no chat.
5. No app: Comandos > Ações rápidas > Cliente e site > Downloads no R2. Preencha os campos e toque em Salvar.
   A chave é testada antes de ser gravada. Precisa do APK novo.
6. Toque em Enviar pacotes. O site só troca o link depois de conferir cada arquivo no endereço novo.
7. Abra a página de downloads e baixe um pacote para conferir.
8. No mesmo cartão, toque em Enviar o jogo. Depois toque em Ver: deve aparecer `game=on`. Instale o jogo pelo launcher
   uma vez para conferir. Cada publicação do cliente envia a versão nova sozinha.

Pelo shell: `sudo chaos-ctl.sh r2-set CONTA BUCKET dl.seudominio.com`, com a chave na entrada, e depois
`sudo chaos-ctl.sh r2-push` e `sudo chaos-ctl.sh r2-game-push`. Para voltar aos arquivos da VPS: Desligar e Jogo pela VPS,
ou `sudo chaos-ctl.sh r2-off` e `sudo chaos-ctl.sh r2-game-off`.

**Como funciona.** O launcher e o jogo continuam pedindo os arquivos ao site. O site manda para o R2 o pedido de cada
arquivo que já foi conferido lá. Funciona com os clientes que já estão com os jogadores. Precisa de Apache.

**O que ainda sai da VPS.** O instalador do launcher, a lista assinada da versão e os arquivos com menos de 1 MB.

**Se o R2 sair do ar.** Os downloads falham até você tocar em Desligar e em Jogo pela VPS. Quem já está jogando não é afetado.

Recomendação do estudo: guardar os arquivos no R2, o armazenamento da Cloudflare, com um endereço próprio como `dl.seudominio.com`.
- Custo: a saída de dados não é cobrada. São grátis 10 GB guardados e 10 milhões de leituras por mês. Os pacotes
  de Windows e Linux de uma versão somam cerca de 1 GB. Acima da franquia, cada GB custa US$ 0,015 por mês, e
  US$ 0,0185 em assinaturas abertas a partir de 1º de janeiro de 2027. As antigas mudam em 15 de março de 2027.
- Endereço: usar um domínio próprio. O endereço `r2.dev` é só para testes e tem limite de velocidade.
- Primeiro passo: os dois pacotes de instalação, prontos acima.
- Segundo passo: os arquivos do launcher e das atualizações, prontos acima.
- A assinatura e a conferência de cada arquivo não mudam. Uma cópia trocada no R2 é recusada pelo cliente.

Fontes: [preços do R2](https://developers.cloudflare.com/r2/pricing/),
[cache padrão](https://developers.cloudflare.com/cache/concepts/default-cache-behavior/),
[buckets públicos](https://developers.cloudflare.com/r2/buckets/public-buckets/).

### 5.3 IP novo
- [ ] **Dono:** pedir outro IP ao provedor depois que jogo e site estiverem na Cloudflare. O atual já é conhecido.
- [ ] Conferir que nada mostra o IP novo: DNS, e-mail do site, página de erro, link no Discord, captura de tela.

### 5.4 Durante um ataque
1. Anotar o início e o alcance da falha. Comparar o estado do jogo local, do banco, da ponte, do DNS e do provedor.
   Uma VPS saudável com login indisponível também pode indicar falha no túnel, no certificado ou na última versão.
2. Se houver saturação ou indicação do provedor, acionar a mitigação e acompanhar tráfego, recusas e latência.
   Evitar reinícios repetidos enquanto houver sessões ativas.
3. Usar desafios interativos somente nas páginas do site que os aceitam. Preservar o acesso do jogo, do atualizador
   e das integrações automáticas. Verificar o alcance de qualquer ajuste antes de aplicá-lo ao domínio inteiro.
4. Comunicar o impacto e o horário da próxima atualização em canal independente. O dono avalia uma troca de IP
   com o provedor depois de conferir as rotas de acesso. Validar a recuperação conforme a seção 11.

Alternativa mais cara, com máquinas de entrada próprias: docs/LAUNCH.md "Gateways and DDoS".

## 6. Etapa 2: jogo aberto

Dificulta que outro programa interfira no jogo ou copie dados dele. Alguns programas de gravação, chat de voz ou contador de FPS
podem deixar de aparecer por cima do jogo. Detalhes: docs/CLIENT_HARDENING.md.

- [x] **Claude:** pacote de teste com a proteção ligada, separado do pacote dos jogadores (O1142). O workflow
      `client-hardened-test.yml` publica `clienttest-N`. A VPS e a atualização dos jogadores nunca pegam esse pacote.
- [x] **Claude:** registro do que a proteção viu em cada entrada, para decidir com números.
- [ ] **Dono:** baixar `CindersOfChaos-Client-Test.zip` da release `clienttest-N` e mandar para 5 a 10 pessoas, com
      Windows, placa de vídeo e antivírus diferentes. As instruções estão no `LEIA-ME.txt` do zip.
- [ ] **Testadores:** uma semana de uso com os programas que costumam abrir junto.
- [ ] **Dono:** no fim, no app, Comandos > Ações rápidas > Cliente e site > Chave das sprites > Proteções do cliente.
- [ ] Ligar para todos só se ninguém honesto for barrado.

**Como ler o resultado.** As linhas `protected_*` contam os últimos 14 dias:
- `protected_logins` e `protected_characters`: quantas entradas e quantos personagens testaram.
- `protected_clean`: entradas sem nada estranho. É o esperado para todas.
- `protected_suspect`: PC lento ou travado na abertura. Não barra ninguém.
- `protected_debugger`: seria barrado com as sprites criptografadas. Pergunte ao jogador o que estava aberto.
- `protected_lock_failed`: uma parte da trava não ligou naquele PC. O nome da parte vem ao lado.

**Para ligar.** Pelo menos 5 PCs diferentes, 7 dias, `protected_debugger=0` e nenhum relato de jogo que fecha ou não abre.
Durante o teste a proteção não barra ninguém, porque o par ainda não está criptografado. Quem não consegue abrir o jogo não
aparece nas contas: por isso os relatos valem tanto quanto os números.

Fica separada da etapa 1 para sabermos a causa se alguém não conseguir entrar.

## 7. Contas e equipe

- [ ] Verificação em duas etapas em todas as contas que controlam o jogo: GitHub, Cloudflare, provedor da VPS, registro do domínio,
      Discord e meios de pagamento. Perder uma delas vale mais que qualquer ataque ao cliente.
- [ ] Contas da equipe no jogo com autenticador e senha própria, nunca a mesma do e-mail.
- [ ] Cada pessoa com o menor acesso que precisa. Revisar quando alguém sair.
- [ ] Trocar qualquer senha que já passou por chat.
- [ ] Backup diário com cópia fora da VPS e um ensaio de restauração (docs/BETA_READINESS.md, linha B13).

## 8. O que nenhuma proteção resolve

- Quem joga pode capturar o que aparece na tela.
- Tudo o que roda no computador do jogador pode ser estudado por alguém com tempo. A proteção afasta a cópia fácil.
- Se a nossa arte aparecer em outro jogo, o caminho é guardar provas com data e pedir a remoção. A marca de versão nos arquivos
  ajuda a saber de qual pacote saiu a cópia (docs/CLIENT_HARDENING.md).

## 9. Rotina

- **Toda semana:** revisar alertas e atualizações. Agendar o reinício quando necessário, após salvar e conferir a cópia.
- **A cada par novo:** chave nova, conferência de vazamento, proteções do cliente no cartão Chave das sprites.
- **A cada pacote:** entrar no jogo com ele antes de publicar.
- **Uma vez por ano:** revisar as chaves e planejar a troca conforme o [guia da VPS](SECURITY_CHECKLIST.md), seção 2.11. Em caso de exposição, agir imediatamente conforme a seção 11.

## 10. Antes de abrir o beta

Use a mesma versão do pacote e do servidor que os jogadores vão receber. Faça os testes com contas de teste,
em ambiente isolado ou com o acesso público fechado. Guarde resultados sem dados pessoais.

### 10.1 Publicação e dependências

- [ ] **Desenvolvimento.** Registrar o commit, a execução de build, o número do cliente e o par de sprites. Conferir
      a revisão das mudanças e a CI dessa versão. Revisar alertas do Dependabot e do CodeQL, registrar o componente
      afetado, a decisão, o responsável e a data de revisão. Um alerta sem acesso aos detalhes continua pendente.
- [ ] **Dono.** Proteger a branch de publicação e o acesso aos segredos. Limitar os tokens por repositório, permissão e
      validade. Separar teste e produção. Revisar mudanças nos workflows e nas ações externas antes de liberar segredos.
      Fixar ações externas em revisões verificadas e conferir as versões de dependências. Revisar também as permissões
      de aplicativos conectados, bots do Discord e integrações de pagamento.
- [ ] **Dono.** Distribuir apenas o pacote de jogador. O pacote completo com servidor local pode incluir a chave do
      próprio par de teste. Conferir o conteúdo do arquivo final, inclusive os anexos de release e os arquivos de diagnóstico.
- [ ] **Desenvolvimento.** Conferir `allow_dev_key` desligado, manifesto HTTPS, chave pública do atualizador e versão
      mínima. Em cópia descartável, confirmar que uma assinatura inválida interrompe a atualização e preserva a instalação
      funcional. Guardar a versão anterior verificada e ensaiar a volta. [Atualizador e rollback](LAUNCH.md).

### 10.2 Servidor, contas e dinheiro

- [ ] **Dono.** Rodar `chaos-ctl.sh launch-check --beta` na instalação. Ler avisos e itens que não puderam ser lidos.
      Conferir as opções do beta na [lista B4 a B16](BETA_READINESS.md). O modo de testes e as moedas iniciais são
      controles distintos. Remover ferramentas, scripts e contas de teste conforme a seção 11 de [LAUNCH.md](LAUNCH.md).
- [ ] **Dono.** Proteger também o e-mail de recuperação. Guardar códigos de recuperação fora do aparelho e testar
      o acesso de emergência. Usar uma chave SSH por dispositivo. No [app administrativo](ADMIN_APP.md), exigir
      bloqueio de tela e desativar capturas durante a administração. Conferir a identidade do servidor ao trocar de VPS.
- [ ] **Desenvolvimento.** Testar cadastro, recuperação por link de uso único, encerramento das sessões antigas após
      troca de senha e acesso com conta comum sem privilégios de equipe. Conferir separadamente os provedores externos
      habilitados. O segundo fator do site está desligado na configuração descrita em [website/README.md](../website/README.md).
      Confirmar o autenticador da equipe no jogo separadamente.
- [ ] **Desenvolvimento.** Validar HTTPS e renovação, cookies de sessão protegidos, expiração e saída da conta,
      limites de requisição e autorização de cada ação no servidor. Confirmar que páginas privadas ficam fora do
      cache compartilhado. Verificar que logs e respostas de erro omitem segredos e dados pessoais desnecessários.
- [ ] **Dono.** Durante o beta, conferir `pix_provider=off`, `paypal_provider=off` e `Methods on: none` conforme B9.
      Confirmar que o provedor simulado ficou fora da instalação. Em homologação, conferir que um evento de pagamento
      repetido não gera crédito adicional e que o saldo confere com o histórico.

### 10.3 Recuperação e dados pessoais

- [ ] **Dono.** Definir quanta progressão pode ser perdida e em quanto tempo o serviço deve voltar. Registrar os dois
      limites e comparar com o intervalo dos backups e a duração real do ensaio.
- [ ] **Dono.** Conferir o horário do último dump completo e a cópia externa. No [script de envio](../server/tools/backup_offsite.sh),
      `offsite: done` confirma a etapa de envio. Exigir também criptografia e conferir o arquivo remoto mais recente.
      `encryption none` significa que o script não cifrou os arquivos. `offsite: not configured` indica ausência de destino.
      Proteger a chave de recuperação separadamente e manter uma cópia que a conta de envio não possa apagar.
- [ ] **Dono.** Guardar separadamente a versão do mapa, motor, configurações privadas, chaves necessárias, site,
      arquivos enviados pelos usuários e configuração dos serviços. O backup padrão não reúne todos esses itens.
      Registrar onde recuperar cada parte e quem tem acesso. Manter os segredos fora da documentação.
- [ ] **Desenvolvimento e dono.** Restaurar uma cópia externa real em ambiente isolado, com e-mails, pagamentos e avisos
      externos desativados. Conferir login, personagens, itens e saldos. Medir tempo e perda de dados. Apagar a cópia
      de trabalho com segurança. A CI de restauração usa dados fictícios. Ver [LAUNCH.md, seção 7](LAUNCH.md).
- [ ] **Dono.** Testar a entrega de alertas em um canal independente. Cobrir falhas de backup, disco cheio, certificado próximo do
      vencimento, indisponibilidade, mudanças de privilégios e variações anormais de moedas. Registrar quem recebe e
      como agir se o aviso não chegar.
- [ ] **Dono.** Conferir se as práticas reais de proteção, retenção, exclusão e acesso aos registros correspondem à
      [política de privacidade](legal/privacy.pt-BR.md), inclusive para menores. A política menciona filtragem na entrada
      e cópias externas cifradas. Verificar essas condições antes da abertura e corrigir qualquer divergência.

### 10.4 O que ainda exige uma decisão

| Pendência | Evidência necessária | Consequência enquanto faltar |
|---|---|---|
| Proteção das sprites | Login real com o par correto e bloqueio de publicação com chave ausente ou diferente | Manter o pacote experimental separado da distribuição pública. |
| Túnel do jogo | Teste de login e reconexão, comparação da latência e confirmação das rotas de administração | Preservar a rota validada e registrar o risco de indisponibilidade. |
| Integridade da versão | Origem do pacote, assinatura, instalação e retorno a uma versão confiável verificados | Suspender a publicação do pacote em dúvida. |
| Cópia externa | Arquivo recente, criptografia e restauração real demonstradas | Manter B13 pendente e resolver antes de abrir o beta. |
| Privacidade | Conferência da política publicada com os serviços e fornecedores ativos | Corrigir a configuração ou revisar o texto antes de oferecer o serviço. |

## 11. Incidentes e reabertura

O dono coordena a resposta e registra o horário da próxima comunicação. Mantenha fora da VPS os contatos do provedor, do registro do domínio, do responsável
pela privacidade e o acesso de recuperação. Combine um canal privado para relatos de segurança.

| Sinal | Primeira ação | Condição para retomar |
|---|---|---|
| Celular perdido ou acesso administrativo indevido | De outro aparelho confiável, revogar a chave do dispositivo, sessões e tokens afetados. Conferir acessos e alterações recentes. | Acesso anterior revogado, acesso legítimo testado e privilégios revisados. |
| Chave de publicação ou assinatura comprometida | Suspender a distribuição e preservar a lista de versões publicadas. Identificar o período e os pacotes afetados. | Gerar nova chave em ambiente confiável e distribuir o pacote com a nova chave pública por canal verificado de forma independente. |
| Conta ou saldo alterado sem autorização | Suspender a função afetada, preservar registros e conferir as transações. | Reconciliar saldos e itens, testar a correção e confirmar que repetir a operação não duplica a entrega. |
| Suspeita de exposição de dados pessoais | Conter o acesso, preservar evidências com acesso restrito e registrar quando a equipe tomou conhecimento. | Avaliar alcance, risco e obrigações legais. Documentar a decisão sobre avisos à ANPD e aos titulares e observar os prazos aplicáveis. |

1. Anotar horários com fuso, impacto, versão, ações e responsável. Preservar registros antes de substituir arquivos.
   Manter os originais sob acesso restrito e retirar identificadores, tokens e endereços dos resumos compartilhados.
2. Revogar as credenciais comprometidas em um dispositivo confiável. A janela de convivência entre chaves vale só para uma troca planejada.
   Um retorno de versão nunca deve reativar uma credencial comprometida.
3. Validar a causa corrigida, o acesso de uma conta comum, o saldo e os alertas. Observar a estabilidade antes
   de reabrir gradualmente. Informar o estado do serviço e o que o jogador precisa fazer.
4. Depois do incidente, registrar o que falhou, a correção, o teste que evitará a repetição e a data da próxima revisão.

### Registro de uma verificação

Use uma linha por controle no registro privado da equipe. Só marque como verificado após observar o resultado esperado.
Se a correção exigir mudança de ambiente, repita a verificação após a mudança.

| Controle | Ambiente e versão | Evidência sem segredos | Resultado | Responsável e data da revisão |
|---|---|---|---|---|
| B13, recuperação | Preencher | Hora da cópia, método de proteção, tempo de restauração e conferência de saldo | Pendente | Dono e desenvolvimento, antes da abertura |

## 12. Outros textos

- [Guia da VPS](SECURITY_CHECKLIST.md) com o preparo das chaves e do servidor.
- [Proteções do cliente](CLIENT_HARDENING.md) e seus efeitos sobre o uso do jogo.
- [Hospedagem](HOSTING.md) sobre provedores, custos e latência.
- [Operação](LAUNCH.md) sobre portas, incidentes e máquinas de entrada.
