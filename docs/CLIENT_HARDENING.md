# Proteções do cliente contra cópia da memória (O828)

Este texto diz o que o cliente faz para dificultar a cópia das sprites durante o jogo. Também diz o que isso não
impede e o que pode dar errado para um jogador honesto. A parte técnica está em `client/BASE.md` (patches 0225 a 0229)
e em `server/README.md` "Raising the cost of a memory dump (O828)".

## O que muda

| Medida | Onde | Liga quando |
| --- | --- | --- |
| Antidepurador | patch 0225 | build de jogador (`harden_runtime`) |
| Trava do processo | patch 0226 | build de jogador, Windows e Linux |
| Chave em duas metades | patch 0227 | sempre |
| Buffers zerados, leitor com 4 pedaços | patch 0228 | sempre |
| Marca da versão no cabeçalho | `encrypt_pair.py --release-id` | todo `encrypt-dir` dos workflows |
| Play Integrity | patch 0229, servidor | APK com `play_integrity` e `enabled = true` no servidor |

O build de desenvolvimento (padrão) não barra nada. Só registra o que o antidepurador vê.

## O que não impede

- **Administrador, root ou driver.** Quem tem esses poderes lê a memória de qualquer processo. Também esconde o
  depurador ou tira o teste do exe. As medidas só barram ferramentas comuns rodando como usuário normal.
- **A placa de vídeo.** Toda sprite desenhada vira textura na GPU e pixels na tela. Uma ferramenta de captura de GPU
  ou de tela copia isso. É a exposição que sobra, e não tem conserto do lado do cliente.
- **Quem lê o código.** As duas metades da chave ficam no mesmo processo. A máscara vence uma busca pelos bytes da
  chave, não alguém que estuda o exe.
- **Um cliente modificado.** A hello do guarda diz "release" pela palavra do cliente. O servidor não usa essa palavra
  para nada além de decidir se pede a Play Integrity.

## Por que não há marca por sprite

A ideia era mudar uns pixels de cada sprite por build, para saber de onde veio uma cópia. Não foi feito. A arte é de
paleta com alfa duro (0 ou 255, às vezes 144). Um pixel trocado aparece como erro na arte. Uma troca de paleta ou um
redesenho apaga a marca. A marca fica no cabeçalho dos arquivos cifrados: ela diz de qual build e execução do
workflow saiu um arquivo vazado (`client/tools/pair_watermark.py read`). Ela não sobrevive a uma cópia feita da tela.

## Falsos positivos e efeitos colaterais

- **Antidepurador.** Só um sinal forte (depurador de verdade ligado) barra o login. Relógio lento, máquina muito
  carregada ou /proc fechado viram "suspect" e só vão para o log. Um jogador que roda o jogo dentro de uma ferramenta
  de depuração por engano vê a mensagem e precisa abrir o jogo normalmente.
- **Trava do processo no Windows.** Overlays que se injetam no jogo (gravação, chat de voz, contador de FPS) podem
  parar de aparecer. Gravar a tela inteira continua funcionando. O dump completo de uma queda não sai mais. O log do
  cliente continua.
- **Teclados antigos no Windows.** A trava recusa um jeito antigo de outros programas entrarem no jogo. Alguns teclados
  de idiomas asiáticos e leitores de mouse antigos usam esse jeito. Acentos do português não dependem dele.
- **Antivírus.** Alguns antivírus estranham um processo que mexe no próprio DACL. Se um jogador relatar alerta, o log
  do cliente mostra o passo `p=` do sinal do guarda.
- **Trava no Linux.** O jogo fica "não despejável". `gdb` e `strace` do mesmo usuário não se ligam mais. Uma queda não
  grava core.
- **Play Integrity.** Aparelho com root, ROM própria ou emulador pode falhar no "aparelho íntegro". Por isso o padrão
  é `mode = "log"`: veja o log alguns dias antes de passar para `enforce`. Erro do Google ou falta de resposta nunca
  barram.

## Teste com jogadores (O1142)

`client-hardened-test.yml` pega o cliente de um pacote publicado e troca só o `Chaos.exe` por um com a proteção ligada. O
resultado sai na release `clienttest-N`. Antes de publicar, o workflow abre os dois clientes no Windows e confere que outro
programa pode pedir a memória do cliente comum e não pode pedir a do protegido. Os passos do teste e o critério para ligar
estão em [SEGURANCA.md](SEGURANCA.md), seção 6.

## Onde ver o estado

App de admin: aba Comandos > Ações rápidas > Cliente e site > card Chave das sprites > Proteções do cliente (precisa
do APK novo: Config > Atualização do app). Linha de comando, se o app não der:
`sudo /opt/chaos/repo/server/deploy/chaos-ctl.sh hardening-status`.
