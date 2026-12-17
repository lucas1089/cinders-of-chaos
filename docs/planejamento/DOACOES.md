# Como ligar as doações (Pix e PayPal)

Escrito em 14/12/2026. Decisão do dono: Pix pelo Mercado Pago em reais e PayPal em dólares.
O guia técnico é o [PAYMENTS.md](../PAYMENTS.md). Este arquivo não tem chaves, contas ou dados pessoais. Eles ficam só na VPS.

## Resumo

O código das doações já está pronto no repositório. Pix entra em **reais** pelo Mercado Pago e PayPal entra em **dólares**. As moedas (Chaos Coins) caem sozinhas na conta do jogador em segundos, sem relogar.

Falta só a sua parte: abrir as duas contas, criar as chaves, colar no app admin e testar. Este guia segue essa ordem.

O guia técnico do repositório (`docs/PAYMENTS.md`) tem os mesmos passos com mais detalhe. Aqui eles vêm conferidos com as taxas e regras de hoje.

## Como funciona hoje no código

- O jogo grava o pedido (`server/data/scripts/chaos/shop_payments.lua` e `shop_payments_core.lua`).
- O worker `chaos-payworker` (`server/deploy/chaos-payworker.service`, código em `website/overlay/plugins/chaos/pay/worker.php`) cria a cobrança.
  - Pix: `MercadoPago.php`, API de pagamentos v1, sempre em BRL, QR code válido por 30 minutos.
  - PayPal: `PayPal.php`, Orders v2, sempre em USD.
- O provedor avisa o site em `website/overlay/chaos_pay_webhook.php`. O site confere a assinatura e consulta o pagamento de novo antes de creditar.
- Página de doação do site: `website/overlay/plugins/chaos/pages/coins.php`. No client: Loja > Doar.
- Reembolso pelo app admin: `Refund.php`. Reembolso ou chargeback tira as moedas que o jogador ainda não gastou.
- Preços: `server/data/scripts/chaos/shop_coins_config.lua`. Uma tabela em dólar (`usdCents`); o Pix cobra dólar x 5 (`brlPerUsd`).

| Pacote | Pix | PayPal |
| --- | --- | --- |
| 100 moedas | R$ 9,90 | US$ 1,98 |
| 250 moedas | R$ 24,90 | US$ 4,98 |
| 500 + 5% | R$ 49,90 | US$ 9,98 |
| 1.000 + 10% | R$ 99,90 | US$ 19,98 |
| 2.500 + 15% | R$ 249,90 | US$ 49,98 |
| 5.000 + 20% | R$ 499,90 | US$ 99,98 |
| Starter (uma vez por conta) | R$ 14,90 | US$ 2,98 |

- As chaves ficam só na VPS, em `/etc/chaos/payments.env` (modelo: `website/payments.env.example`). Nunca no repositório, num chat ou num print.

## 0. Antes de abrir as contas

1. **CPF ou CNPJ.** Os dois provedores aceitam conta de pessoa física, mas o guia do repositório recomenda CNPJ (um MEI serve). Motivo prático: os textos legais mostram o documento do responsável numa página pública, e um CPF ali expõe você. Converse com um contador sobre qual CNAE e regime servem para o jogo antes de abrir o MEI.
2. **Textos legais.** Preencha os campos `[...]` de `docs/legal/` (lista em `docs/legal/README.md`): nome, CPF ou CNPJ, e-mail de contato, cidade, prazos. São os Termos de Uso, a Política de Privacidade e os Termos de Doação. Depois: app admin > Comandos > Site e update do client > Reinstalar o site.
3. **Site em HTTPS.** Os dois provedores só chamam o webhook em endereço `https://`.
4. **App admin e VPS atualizados.** O cartão Pagamentos (doações) precisa do app novo. Na VPS: Painel > Atualizar servidor > Aplicar e reiniciar.
5. **Pegue os endereços de webhook.** App admin > Comandos > Ações rápidas > Discord e pagamentos > cartão **Pagamentos (doações)** > **Estado**. Aparecem dois endereços com o botão Copiar: um termina em `chaos_pay_webhook.php?psp=mercadopago`, o outro em `chaos_pay_webhook.php?psp=paypal`. Se não aparecerem, preencha "Endereço do site" e toque em Salvar.

## 1. Pix pelo Mercado Pago (reais)

**Sua parte, no Mercado Pago:**

1. Crie a conta no Mercado Pago (CNPJ, se seguir a recomendação). Confirme e-mail, celular e documento.
2. Cadastre uma **chave Pix** na conta: app do Mercado Pago > Pix > Minhas chaves > Cadastrar chave. Sem chave Pix a API não gera o QR code.
3. Abra o painel de desenvolvedores do Mercado Pago > Suas integrações > **Criar aplicação**.
   - Nome: Cinders of Chaos.
   - Tipo: pagamentos online, Checkout Transparente (API de pagamentos).
   - Os termos dessa tela são seus para ler e aceitar.
4. Na aplicação, abra **Credenciais de produção**, preencha setor e site e ative. Copie o **Access Token** (começa com `APP_USR-`). Trate como senha.
5. Na aplicação, abra **Webhooks > Configurar notificações**, aba Modo produção.
   - URL: o endereço do Mercado Pago do passo 0.5.
   - Eventos: marque só **Pagamentos**.
   - Salve e copie a **assinatura secreta**. Também é senha.
6. **Contas de teste:** no mesmo painel, crie um vendedor e um comprador de teste. Entre como vendedor de teste e copie as credenciais dele para o teste sem dinheiro.

## 2. PayPal (dólares)

**Sua parte, no PayPal:**

1. Crie uma conta **PayPal Empresarial** no Brasil. O formulário aceita CPF ou CNPJ. Confirme o e-mail e ligue sua conta bancária para sacar.
2. Entre no painel de desenvolvedores do PayPal com a mesma conta > **Apps & Credentials**.
3. **Sandbox primeiro.** Deixe a chave no alto em Sandbox > Create App, tipo Merchant, nome Cinders of Chaos. Copie o **Client ID** e o **Secret** (o Secret é senha).
4. Na tela do app, desça até **Webhooks > Add Webhook**.
   - URL: o endereço do PayPal do passo 0.5.
   - Marque estes 7 eventos (os que `PayPal.php` confere): `CHECKOUT.ORDER.APPROVED`, `PAYMENT.CAPTURE.COMPLETED`, `PAYMENT.CAPTURE.DENIED`, `PAYMENT.CAPTURE.PENDING`, `PAYMENT.CAPTURE.REFUNDED`, `PAYMENT.CAPTURE.REVERSED`, `CUSTOMER.DISPUTE.CREATED`.
   - Salve e copie o **Webhook ID**.
5. Em Testing Tools > Sandbox Accounts já existe uma conta pessoal de teste. É ela que paga no Sandbox.
6. **Live depois.** Troque a chave para Live e repita os passos 3 e 4. O Live tem Client ID, Secret e Webhook ID próprios; os do Sandbox não servem lá.
7. **Categoria do item.** O código manda `DONATION` por padrão. O PayPal só dá tratamento de doação a quem pede e é pré-aprovado como entidade beneficente. Para uma pessoa ou MEI, minha sugestão é salvar `DIGITAL_GOODS` em `CHAOS_PAYPAL_CATEGORY`. O item continua escrito "doação voluntária" para o jogador.

**Dólar vira real como?** O dinheiro entra em USD no seu saldo PayPal. Ao converter para reais, o PayPal cobra 3,50% acima do câmbio base. O saque para banco brasileiro não tem tarifa.

## 3. Ligar no servidor (app admin)

App admin > Comandos > Ações rápidas > cartão **Pagamentos (doações)**. Cada campo tem seu Salvar. O valor vai pelo SSH direto para `/etc/chaos/payments.env` e o app nunca mostra de volta.

1. **Endereço do site**, só se o do `site.env` não for o público.
2. **Mercado Pago: Access Token** (o do vendedor de teste, para começar).
3. **Mercado Pago: assinatura secreta do webhook.**
4. **Ligar Pix.**
5. **Sandbox (teste).**
6. **PayPal: Client ID**, **Secret** e **Webhook ID** do Sandbox.
7. **PayPal: categoria** `DIGITAL_GOODS`, se seguir a sugestão do passo 2.7 (pelo shell: `pay-set CHAOS_PAYPAL_CATEGORY`).
8. **Ligar PayPal.**
9. **E-mail para Pix sem e-mail da conta**, se houver contas sem e-mail. Exemplo: `doacao+{account}@seu-dominio`. O Mercado Pago exige um e-mail do pagador.
10. **Ativar worker.** Instala e liga o `chaos-payworker`.
11. **Testar.** Só lê, não cria cobrança. O resultado certo:
    - `pix=200 ok site=MLB`
    - `paypal=200 ok env=sandbox`
    - `webhook_pix=401 ok` e `webhook_paypal=401 ok` (a página existe e recusa chamada sem assinatura)
12. **Estado.** A primeira linha diz "Falta: ..." enquanto algo não foi salvo.

Se o Testar falhar:

- `pix=401 fail`: Access Token errado. Copie de novo.
- `paypal=401 fail`: Client ID e Secret não batem, ou são do outro modo (Sandbox contra Live).
- `webhook_...=503 fail`: falta a assinatura secreta ou o Webhook ID.
- `webhook_...=404 fail`: reinstale o site, ou o método está desligado.
- `...=000 fail`: sem conexão; veja DNS, HTTPS e firewall.

## 4. Testes sem dinheiro

No client e no site:

1. Doe por Pix com o comprador de teste. O QR code e o copia e cola aparecem; ao aprovar, as moedas caem em segundos.
2. Doe por PayPal com a conta de teste do Sandbox. O navegador abre, você aprova, as moedas caem.
3. Cancele uma doação e deixe outra expirar (30 minutos).
4. Reembolse uma de cada pelo app: **Buscar doação**, depois **Reembolsar**. Confira que as moedas não gastas saíram.

## 5. Live e a primeira doação real

1. Cole o **Access Token de produção** do Mercado Pago (o seu `APP_USR-`, não o do vendedor de teste). O Estado avisa "token de teste" se ainda for o de teste.
2. Cole Client ID, Secret e Webhook ID do app **Live** do PayPal.
3. Toque em **Live (real)** e confirme. Rode o **Testar**: agora `paypal=200 ok env=live`.
4. Faça uma doação real com a sua conta de jogador no menor pacote: R$ 9,90 no Pix e US$ 1,98 no PayPal.
5. Reembolse as duas pelo app. As taxas do provedor podem não voltar; é o custo do teste.
6. Nos primeiros dias, olhe o Estado. As linhas `@log` e `@worker` mostram só ids e valores.

Para desligar: **Desligar Pix** ou **Desligar PayPal** some com o método do site. **Desativar worker** pausa tudo. Nunca use o provedor `mock` com o servidor no ar: ele aprova doação sem dinheiro.

## 6. Taxas: comparação

Valores publicados entre julho e dezembro de 2026. Taxas mudam; confira no painel de cada um antes de decidir.

| Provedor | Moeda | Taxa por doação | No menor pacote | No pacote médio |
| --- | --- | --- | --- | --- |
| **Mercado Pago, Pix (já no código)** | BRL | 0,99% | R$ 0,10 de R$ 9,90 | R$ 0,49 de R$ 49,90 |
| Efí, Pix pela API | BRL | 1,19% | R$ 0,12 | R$ 0,59 |
| PagBank, checkout | BRL | 1,89% | R$ 0,19 | R$ 0,94 |
| Asaas | BRL | R$ 1,99 fixo (R$ 0,99 nos 3 primeiros meses) | R$ 1,99 (20%) | R$ 1,99 |
| **PayPal, de fora do Brasil (já no código)** | USD | 4,79% + 1,61% internacional + US$ 0,30 | US$ 0,43 de US$ 1,98 (22%) | US$ 0,94 de US$ 9,98 (9%) |

O que isso quer dizer:

- **Fique com o Mercado Pago para o Pix.** É o mais barato da lista e o único já ligado no código. Trocar para Efí ou Asaas exigiria escrever um adaptador novo em `website/overlay/plugins/chaos/pay/` (ao lado de `MercadoPago.php`, seguindo `Provider.php`).
- **O PayPal pesa nos pacotes pequenos.** A tarifa fixa de US$ 0,30 come quase um quarto do pacote de US$ 1,98, e ainda vem a conversão de 3,50% ao passar para reais. No pacote de US$ 99,98 o custo cai para cerca de 7%. Os preços são decisão sua (`docs/PRICES.md`); se quiser, dá para pensar num pacote mínimo maior só no PayPal.

## 7. Doação ou venda? (informação, não é conselho jurídico)

- **PayPal:** a tarifa e a categoria de doação exigem pedido e pré-aprovação como beneficente. Sem isso, o PayPal trata como transação comercial. Vale ler a Política de Uso Aceitável do PayPal sobre moedas e itens virtuais antes do Live; eu não consegui abrir essa página daqui.
- **Imposto:** quando a "doação" dá algo em troca (as moedas), a Receita pode entender o dinheiro como renda da atividade, mesmo que voluntária. Doação pura, sem contrapartida, cairia no ITCMD, imposto estadual. Isso é a opinião de uma contadora num fórum público, não uma decisão oficial: confirme com um contador.
- **Reembolso:** o guia do repositório segue o direito de arrependimento do Código de Defesa do Consumidor (7 dias para compra pela internet). Os Termos de Doação já dizem isso.

## O que é seu e o que eu não fiz

Abrir as contas, aceitar os termos de cada provedor, enviar documentos, ligar o banco e colar as chaves são passos seus. Este guia não muda código.

## Fontes

- Repositório lucas1089/cinders-of-chaos, versão de 14/12/2026: `docs/PAYMENTS.md`, `docs/LAUNCH.md` (Donations), `docs/legal/README.md`, `website/payments.env.example`, `shop_coins_config.lua`, `MercadoPago.php`, `PayPal.php`.
- PayPal Brasil, página Tarifas de Vendedor (atualizada em 16/07/2025): 4,79% + tarifa fixa, +1,61% internacional, US$ 0,30 / R$ 0,60 fixos, 3,50% na conversão, saque sem tarifa, tarifa beneficente com pré-aprovação.
- PayPal Brasil, ajuda "Como criar uma conta do PayPal": campo CPF/CNPJ.
- SellSync, "Taxas Mercado Pago 2026" (atualizado em 01/12/2026): Pix online 0,99%.
- Dardo Studio, "Gateway de pagamento" (atualizado em 08/11/2026): Pix de Mercado Pago, Efí, PagBank, Stripe e Asaas.
- Asaas, página Preços e taxas: R$ 1,99 por Pix, R$ 0,99 nos 3 primeiros meses.
- APIs.io, cópia da tabela da Efí (20/09/2026): 1,19% por Pix pela API.
- Portal Contábeis, fórum "Tributação de arrecadação via Ko-fi recebida por pessoa física" (junho de 2026).
