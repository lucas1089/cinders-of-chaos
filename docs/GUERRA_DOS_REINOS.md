# Guerra dos Reinos (O864)

Design. Nada disto está no código ainda. Pedido do dono em 2026-12-05: "Escreva o design da Guerra dos Reinos".

## 1. Em uma frase

Toda semana o Céu em ruínas e o Inferno disputam a Fronteira.
O jogador escolhe um lado.
Tudo o que ele já faz no fim do jogo soma pontos para esse lado.
O mapa da Fronteira muda de cara conforme quem está ganhando.

## 2. Por que

- O fim do jogo tem muito conteúdo solto: rifts, waystones, pinnacles, Greater Rift, Descent.
  Falta uma meta que junte tudo e dê motivo para logar toda semana.
- A arte dos dois reinos já existe no pair 98 (O857, O863), cada piso nas duas versões.
- Facções (O368), Conquest Tokens, invasões e o passe de temporada já existem.
  A guerra se apoia neles, não cria uma economia nova.

## 3. Pilares

1. **Jogar normal conta.** Nenhuma atividade nova obrigatória. Hunt, boss e rift já somam.
2. **Ninguém perde poder.** O lado que perde não fica mais fraco. Prêmio de vitória é leve e dura uma semana.
3. **O mapa conta a história.** O placar aparece no chão, não só numa janela.
4. **Sem bola de neve.** O lado menor ou que perdeu na semana anterior pontua um pouco mais.
5. **PvP é opcional.** A guerra é PvE. Quem quer PvP vai ao Campo da Fronteira.

## 4. Quem entra

- **Nível 1500.** Abaixo disso a janela mostra a guerra, mas não deixa escolher lado.
  É o mesmo tipo de trava de nível das facções (`minLevel`).
- **Escolha do lado:** um NPC em cada templo dos reinos, mais a janela da guerra.
- **O lado vale para a conta toda.** Todos os personagens da conta ficam no mesmo lado.
  Isso evita espiões e o "jogar nos dois lados" com personagens alternativos.
- **Troca de lado:** uma vez por temporada, pagando em Conquest Tokens, e só na virada da semana.
  Os pontos da semana ficam com o lado antigo.
- Personagens de temporada (season characters) têm lado próprio, como já têm reputação própria nas facções.
- Bots de teste nunca contam no placar público.

## 5. A semana

- Começa segunda às 06:00 (horário de Brasília), a mesma regra do quadro de recompensas e das facções.
- Domingo às 22:00 o placar congela. O resultado sai na hora.
- Na reinicialização de segunda às 06:00 o mapa muda e os prêmios são entregues.

## 6. A Fronteira

- Faixa de **9 zonas** entre o continente do Céu e o do Inferno.
  Cada zona é uma área de hunt do planejador de áreas, nível 1500 a 2500.
- Cada zona tem uma **barra de controle** de -100 (Inferno) a +100 (Céu). Começa em 0 na primeira semana.
- **A zona vira** quando a barra passa de 60 para um lado. Para voltar, a barra precisa cruzar -60 do outro lado.
  Essa folga evita que a zona fique trocando de dono a cada hora.
- **O que muda quando a zona vira:**
  - Na segunda às 06:00, o piso da zona troca de tema.
    No Céu fica mármore branco com filete dourado e estradas de ouro.
    No Inferno fica calçada de lava, ossos e obsidiana.
  - O layout é o mesmo nas duas versões: paredes, passagens, escadas e spawns ficam no lugar.
    Só piso, borda e decoração mudam. Ninguém fica preso em parede nova.
  - Os monstros da zona trocam para o elenco do dono, na mesma faixa de nível.
- **Durante a semana**, a disputa aparece sem trocar o chão:
  - Partículas na zona: brasa subindo quando o Inferno avança, penas e luz caindo quando o Céu avança.
  - A intensidade segue a barra.
  - É camada do cliente (opcode da guerra), sem mexer no mapa.

### Como trocar o tema sem risco

- Cada zona é compilada **duas vezes** pelo planejador, com a mesma semente e o mesmo layout.
  Uma vez com o tema `sky_heaven`, outra com o tema `hell_pit`.
- As duas versões vão para o repositório como os blocos de `areaplan/import_rooms/` (O791).
- A troca roda na reinicialização, por um passo de instalação como o `importrooms`.
  Passa pela trava de escrita do mapa (O512): só os tiles da zona podem mudar.
- Um teste prova que as duas versões têm os mesmos tiles andáveis, as mesmas escadas e os mesmos spawns.

## 7. Pontos

Todo ponto passa por uma função só, `ChaosRealmWarCore.gain`, como as facções fazem com `ChaosFactionsCore.gain`.

| Fonte | Pontos | Onde soma |
|---|---|---|
| Matar monstro numa zona da Fronteira | 1 por monstro normal, 5 por elite | na barra daquela zona e no placar |
| Boss de reino (seção 8) | 400 | na zona do boss e no placar |
| Rift, Greater Rift, Descent, waystone XVI+ concluídos | 20 a 80 pelo nível do conteúdo | no placar e na zona que o jogador escolheu apoiar |
| Pinnacle derrotado | 150 | no placar e na zona escolhida |
| Contrato semanal da guerra (3 por semana) | 120 cada | na zona do contrato |
| Invasão defendida | 60 pela parte do jogador | no placar |

- **Zona apoiada:** quem pontua fora da Fronteira escolhe na janela uma zona para receber os pontos.
  Assim quem gosta de rift também empurra o mapa.
- **Queda diária:** depois de um teto por dia, as fontes de atividade valem menos.
  Contratos não caem. Mesma ideia das faixas diárias das facções.
- **Teto semanal** por personagem. Ninguém ganha a guerra sozinho.
- **Correção de tamanho:** os pontos de cada lado são divididos pelo número de jogadores ativos dele na semana.
  O placar é a média por jogador ativo, não a soma.
- **Correção de quem perdeu:** o lado que perdeu a semana anterior ganha +10% na seguinte. Nunca acumula.
- Personagem em multi-client não pontua com abate, só com contrato. Mesma regra das facções.

## 8. Bosses de reino

- **O Serafim Caído** guarda a zona central quando ela é do Céu.
  Anjo gigante sem cabeça, asas de pena podre e auréola rachada.
- **O Senhor do Poço** guarda a mesma zona quando ela é do Inferno.
  Massa de ossos e lava com um trono nas costas.
- **O Anjo do Caos** é o terceiro boss: metade celestial, metade demônio, uma asa só.
  Aparece quando a zona está empatada, com a barra a 10 pontos ou menos do meio, no lugar dos outros dois.
  Não segura a zona para ninguém. Quem participa da morte ganha pontos para o próprio lado: quem mata desempata.
- Fora do empate, o boss que aparece é o do **lado que está perdendo** naquela zona. O lado que ganha precisa matá-lo para manter a vantagem.
- Formato dos pinnacles para 5 jogadores, mesmo tamanho de luta (`pinnacle_model.py` mede).
- Renasce a cada 6 horas.
- A arte segue as regras de monstro do CLAUDE.md: ângulo oblíquo, boss 7x7 (desenhado no dobro do tamanho), corpo escuro com um acento só.
  Dourado no Serafim, vermelho lava no Senhor do Poço, violeta no Anjo do Caos.

## 9. Prêmios

Nada de poder permanente. Tudo dura até a semana seguinte ou é cosmético.

- **Lado vencedor, para quem pontuou o mínimo da semana:**
  - +5% de experiência e +5% de chance de loot por uma semana. Não soma com outro prêmio da guerra.
  - Baú da Vitória: Conquest Tokens e orbes baratos. O ouro entra no `gold_faucets_model.lua`.
- **Lado perdedor, para quem pontuou o mínimo:** baú menor, cerca de metade do vencedor. Quem jogou nunca sai de mãos vazias.
- **Temporada inteira:**
  - Título e asas do lado que venceu mais semanas, para quem participou de pelo menos metade delas.
  - Moldura de retrato por patente de participação, para os dois lados.
- **Ranking por zona:** os 10 que mais pontuaram em cada zona aparecem no site e no templo.
  Bots de teste ficam fora, como nas outras listas públicas.
- Uma trilha "Guerra dos Reinos" no passe de temporada, com desafios semanais (O818).

## 10. Campo da Fronteira (PvP opcional)

- Arena de 10 contra 10 entre os lados, no motor do battleground que já existe.
- Só entra quem quer, pela fila.
- Vitória vale 200 pontos ao lado, com teto de 3 vitórias por personagem na semana.
- Segue a regra de cura do PvP e a metade do dano das melhorias de feitiço (design 5.2).
- Fora do Campo, as zonas da Fronteira não são PvP.

## 11. Janela e avisos

- **Janela da guerra** no menu do hub. Mostra:
  - o placar da semana, a média por jogador e o tempo até o congelamento;
  - o mapa das 9 zonas com a barra de cada uma;
  - os contratos da semana e a zona que o jogador apoia;
  - os prêmios.
- **Avisos curtos (toasts):**
  - "A Fronteira da Ponte Partida está a um passo do Inferno."
  - "O Serafim Caído surgiu na zona central."
- Todo texto em inglês e pt-BR, pela checagem de locales.
- O cliente Unity recebe o mesmo opcode (lista de opcodes do Unity).

## 12. Balanço

Um modelo novo, `realm_war_model.py --check`, nos moldes dos outros:

- Pontos por hora de cada fonte para a classe mediana nos níveis 1500, 2000 e 2500.
  Nenhuma fonte paga mais que 1,5x a média das outras.
- Uma semana de jogo médio move uma zona entre 30 e 70 pontos de barra.
  Nem trava, nem vira em uma noite.
- Simulação de semanas com lados de tamanhos diferentes, de 30/70 a 70/30.
  Com as correções, o lado menor ainda vence de 35% a 65% das semanas.
- Ouro e tokens dos baús entram no `gold_faucets_model.lua` e no `conquest_config.lua` com teto.

## 13. Fases

1. **Núcleo e placar:** `realmwar_core.lua`, config, tabelas `chaos_realmwar_*`, pontos das fontes atuais, janela simples, semana em horário de Brasília. Testes do núcleo.
2. **Fronteira:** as 9 zonas compiladas nos dois temas, teste de layout igual, passo de troca na reinicialização com a trava de escrita do mapa.
3. **Partículas e avisos** no cliente.
4. **Bosses:** arte, scripts, modelo.
5. **Prêmios, passe, ranking e site.**
6. **Campo da Fronteira.**
7. **Bots de teste** com uma linha na corrida guiada (O820) e checagem de pontos contra o modelo.

As fases 1 e 2 já dão uma guerra jogável. O resto acrescenta.

## 14. Decisões do dono

1. **Onde fica a Fronteira no mapa ao vivo.** Os reinos hoje existem no gerador de mundo, não no mapa do servidor.
   Proposta: um continente novo de 9 zonas, importado no mapa ao vivo pelo passo `importrooms`, ligado aos templos por teleporte.
2. **Nível de entrada:** 1500 ou mais baixo.
3. **Lado pela conta toda:** sim ou não.
4. **Tamanho do prêmio de vitória:** +5% de experiência e loot está bom?
5. **Nomes:** "Guerra dos Reinos", "Fronteira", "Serafim Caído", "Senhor do Poço".
