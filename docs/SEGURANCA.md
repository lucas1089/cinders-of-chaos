# Plano de segurança do jogo

Decidido pelo dono em 24/12/2026: duas etapas no cliente, mais proteção contra DDoS e contra roubo de sprites. Este é o
documento principal. Ele diz o que já existe, o que falta, quem faz e em que ordem. Os detalhes ficam nos textos citados.

Regra de tudo aqui: chave, senha ou token nunca vai para o repositório, chat, captura de tela ou PR. O IP da VPS também não.

## 1. Resumo

| # | O que | Protege | Situação | Quem |
|---|---|---|---|---|
| 1 | Par de sprites criptografado e ofuscação do Linux | sprites | pronto no código, desligado, nunca testado com um cliente real | Claude testa, dono grava a chave |
| 2 | Trava na publicação e no botão do app | jogadores e sprites | a fazer | Claude |
| 3 | Limite de pedidos da chave, com aviso | sprites | a fazer | Claude |
| 4 | Conferência de vazamento antes de publicar | sprites | em parte (`--require-pair`) | Claude |
| 5 | Jogo pela Cloudflare | DDoS | pronto no código, nunca ligado na VPS | Claude testa em CI, dono liga |
| 6 | Site pela Cloudflare | DDoS | desligado | dono |
| 7 | IP novo na VPS | DDoS | depois de 5 e 6 | dono |
| 8 | Proteção do jogo aberto | sprites e trapaça | pronta no código, desligada | Claude, com teste de jogadores do beta |

Datas: o beta abre em 29/01/2027 e o congelamento de novidades é em 08/01/2027 (docs/BETA.md). Os itens 1 a 7 precisam estar
decididos antes do congelamento. Se faltar tempo, o item 5 vem primeiro: um ataque para o jogo na hora.

## 2. O que já protege o jogo

- **Login:** a senha viaja cifrada com a nossa chave, e há limite de tentativas por endereço e por conta.
- **Conexões:** antes do login, cada endereço abre no máximo 5 conexões, e uma conexão parada cai em 15 segundos (O200).
- **Cliente oficial:** o servidor confere se o cliente é o nosso (server/README.md "Client guard").
- **Atualizações:** assinadas, e cada arquivo é conferido. Ninguém consegue trocar um arquivo no caminho.
- **Scripts e janelas:** saem dentro de um arquivo criptografado (client/BASE.md "Client packs").
- **Regras do jogo:** dano, itens, ouro e magia são decididos no servidor. É a proteção que mais vale contra trapaça.
- **Bots:** detecção por comportamento (docs/BOT_DETECTION.md).
- **VPS:** firewall, bloqueio de tentativas repetidas, atualizações de segurança e entrada só por chave
  (`tools/linux/harden_vps.sh`, docs/SECURITY_CHECKLIST.md).
- **Quedas:** o servidor volta sozinho e o banco é vigiado (server/README.md "Failsafe (O830)").

## 3. Pontos fracos de hoje (24/12/2026)

1. O nome do jogo e o do site apontam direto para a VPS. Um ataque nela derruba os dois juntos.
2. O par de sprites é publicado sem criptografia. O que já foi baixado não dá para recuperar.
3. O botão "Recompilar com client novo" do app sempre pede o par aberto. Depois de ligar a criptografia, ele a desfaria.
4. Nada impede publicar um cliente criptografado sem a chave no servidor. Nesse caso ninguém entraria.
5. A atualização tem cerca de 2 GB e sai da mesma VPS do jogo. Muitos downloads ao mesmo tempo disputam a rede com o jogo.

## 4. Etapa 1: sprites

**Claude**
- [ ] Teste em CI: servidor com a chave, cliente com o par criptografado, login até o mapa. Também o caso sem a chave, que
      deve parar com uma mensagem clara.
- [ ] Trava: `publish-update` recusa um cliente criptografado se a chave do par não estiver na VPS ou for outra.
- [ ] O app pede a criptografia sozinho quando a chave do par está gravada.
- [ ] Limite de pedidos da chave por conta e por endereço, registro e aviso para a equipe quando alguém exagera.
- [ ] Conferência final: o pacote de jogador não sai se algum arquivo de arte estiver aberto.
- [ ] Ofuscação do cliente Linux ligada no mesmo pacote. O de Windows já sai sem símbolos.

**Dono**, só depois do teste passar
- [ ] Gerar uma chave nova para o par, na sua máquina, e guardar uma cópia fora da VPS.
- [ ] App admin: Comandos > Ações rápidas > Cliente e site > Chave das sprites > Gravar chave. Precisa do APK novo
      (Config > Atualização do app).
- [ ] GitHub: segredo `CHAOS_PAIR_KEY` com a mesma chave. Conferir a impressão digital em Ver chaves.
- [ ] Publicar pelo app, como sempre.

**Regras**
- Um par novo usa uma chave nova. Assim, uma chave vazada abre um par só.
- A ordem é sempre: chave na VPS, pacote, publicação.
- Voltar atrás: publicar um pacote sem criptografia. A chave antiga fica na VPS enquanto houver cliente daquele par.

Passo a passo técnico: server/README.md "Sprite key on the server (O827)".

## 5. DDoS

### 5.1 Jogo pela Cloudflare
O cliente passa a falar com a Cloudflare, e a VPS só faz conexões de saída. O endereço dela deixa de aparecer. Funciona no plano
grátis. Não medimos o ping ainda.

**Claude**
- [ ] Teste em CI da ponte com o servidor real e o cliente real, usando um endereço local no lugar da Cloudflare.
- [ ] Medição de ping, direto e pela Cloudflare, para comparar antes de fechar as portas.

**Dono**
- [ ] Criar o túnel na Cloudflare e ligar no app: Comandos > Ações rápidas > Sistema (VPS) > Túnel Cloudflare. Os oito passos
      estão em server/README.md "Cloudflare WebSocket tunnel (O826)".
- [ ] Deixar desligados, para o endereço do jogo, o modo "Under Attack" e o "Bot Fight Mode". O cliente do jogo não
      consegue responder a essas telas, e o login falharia.
- [ ] Jogar alguns dias com os dois caminhos abertos. Só depois tocar em Fechar portas.

### 5.2 Site pela Cloudflare
- [ ] **Dono:** ligar a nuvem laranja no domínio e no `www`, com SSL em **Full (strict)**.
- [ ] **Dono:** rodar `sudo ./harden_vps.sh --admin-user NOME --cloudflare`, para o site continuar vendo o endereço real de cada
      visitante. **Claude:** criar o botão disso no app, que hoje não existe.
- [ ] **Claude:** estudar servir os downloads grandes fora da VPS do jogo. Parte dos arquivos passa do limite de cache do plano
      grátis, então isso precisa de conta antes de decidir.

### 5.3 IP novo
- [ ] **Dono:** pedir outro IP ao provedor depois que jogo e site estiverem na Cloudflare. O atual já é conhecido.
- [ ] Conferir que nada mostra o IP novo: DNS, e-mail do site, página de erro, link no Discord, captura de tela.

### 5.4 Durante um ataque
1. Confirmar que é ataque e não queda: o app mostra a máquina normal, mas ninguém entra.
2. Avisar os jogadores no Discord. Não dizer o que está sendo atacado.
3. Site atacado: modo "Under Attack" só para o site.
4. VPS atacada direto: o IP vazou. Falar com o provedor e trocar o IP.
5. Não reiniciar o servidor várias vezes: não ajuda e arrisca a sessão de quem ainda joga.

Alternativa mais cara, com máquinas de entrada próprias: docs/LAUNCH.md "Gateways and DDoS".

## 6. Etapa 2: jogo aberto

Dificulta que outro programa interfira no jogo ou copie dados dele. Alguns programas de gravação, chat de voz ou contador de FPS
podem deixar de aparecer por cima do jogo. Detalhes: docs/CLIENT_HARDENING.md.

- [ ] **Claude:** pacote de teste com a proteção ligada, separado do pacote dos jogadores.
- [ ] **Dono e alguns jogadores do beta:** uma semana de uso com os programas que costumam abrir junto.
- [ ] Ligar para todos só se ninguém honesto for barrado.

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

- **Toda semana:** ver no app a saúde do servidor e os avisos do cliente oficial, e reiniciar a VPS se houver atualização pendente.
- **A cada par novo:** chave nova, conferência de vazamento, proteções do cliente no cartão Chave das sprites.
- **A cada pacote:** entrar no jogo com ele antes de publicar.
- **Uma vez por ano, ou logo após um vazamento:** trocar as chaves (docs/SECURITY_CHECKLIST.md 2.11).

## 10. Outros textos

- docs/SECURITY_CHECKLIST.md: preparo da VPS e das chaves, passo a passo.
- docs/CLIENT_HARDENING.md: proteções do cliente e seus efeitos.
- docs/HOSTING.md: provedores, custos e latência.
- docs/LAUNCH.md: portas, incidentes e máquinas de entrada.
