# Figuras das magias novas no portão F2

Escrito em 2026-12-22. Detalha o item 1 de docs/BETA.md seção 3.2.
O F2 continua aberto. Este arquivo trata só das figuras; a parte do bot está em docs/BETA_READINESS.md.

## O critério

Vale para os efeitos e os mísseis das magias novas (ids 256 a 444), na arte que o jogo envia:

1. `craft_check.py` sobre essa arte, lendo todos os quadros da animação.
2. Aprovação visual do dono.

`sprite_quality.py` e `style_check.py` deixam de valer para essas figuras.
Motivo: um foi medido num chefe de 4x4 tiles e o outro em ícones de equipamento de 32 px, então os dois julgam um efeito por outro tipo de imagem.
Eles seguem valendo para o resto da arte, como diz docs/SPRITE_STYLE.md.

A arte que o jogo envia são 368 efeitos e 24 mísseis do Par 121, listados em `server/data/lib/chaos_new_spell_pack_ids.lua`.
As 240 figuras desenhadas por código são só a reserva.

## O que o comando oficial ainda não faz

`craft_check.py dat` não cumpre o item 1 sozinho. Hoje ele tem quatro lacunas:

- **Lê no máximo 16 quadros** de cada animação. Não há opção para ler todos. Dos 368 efeitos, 84 têm mais de 16.
- **Pula a figura com o primeiro quadro quase vazio** (menos de 8 pixels visíveis). Escreve `EMPTY`, e isso não conta como reprovação no código de saída.
- **Mede a aparência só no primeiro quadro.** Tamanho, cor, ruído e contorno dos outros não são medidos. Só o movimento usa a sequência.
- **Lê o míssil numa direção só**, a noroeste.

Mudança mínima pendente no script, fora deste documento:

- uma opção do `dat` para ler todos os quadros, repassada a `pair_thing`;
- `EMPTY` passa a reprovar;
- a aparência medida no primeiro quadro legível, ou no mais cheio, quando o primeiro é quase vazio;
- os mísseis medidos nas oito direções.

Até lá, a leitura completa abaixo é uma medição à parte. Ela usa as funções do próprio `craft_check.py`, sem o limite de 16 quadros.

## Medição de 2026-12-22

Par 121, tolerância padrão de até 3 medidas fora da faixa, 392 ids:

| Leitura | PASS | FAIL | Não medidas |
|---|---|---|---|
| Comando oficial, até 16 quadros | 361 | 16 | 15 |
| Todos os quadros | 354 | 23 | 15 |

Esse recorte lê os mísseis só na direção noroeste. São **41 ids a revisar** no F2:

| De onde vem | Ids |
|---|---|
| Reprovam no comando oficial (seção 1) | 16 |
| O comando oficial não mede, `EMPTY` (seção 3) | 15 |
| Só reprovam com todos os quadros (seção 2) | 7 |
| **Recorte noroeste, todos os quadros** | **38** |
| Mísseis que só reprovam em outra direção (seção 4) | 3 |
| **Total** | **41** |

O comando oficial aponta 31 deles. Os outros dez só aparecem na leitura completa.
O PR [#855](https://github.com/lucas1089/cinders-of-chaos/pull/855) troca dois mísseis: 333 por 338 e 308 por 299.
**A conta é a mesma antes e depois dele**: os quatro reprovam no comando oficial, saem dois e entram dois. Nenhuma outra magia nova envia esses ids.
Cada uma foi olhada quadro a quadro. Nenhuma medida foi afrouxada.

**Situação.** O dono viu e aprovou nos vídeos as magias das 41. Isso cobre a parte visual do critério, não a medida.
Os mísseis **338** (265 Anvil Toss) e **299** (382 Skeletal Volley) são **exceções aceitas pelo dono** em 2026-12-22. Ele viu as imagens e sabe que as duas reprovam no `craft_check.py`.
Os mísseis 333 e 308, das mesmas magias, não são exceções aceitas: eles só valem até o #855 entrar na `main`.
Os mísseis 330, 339 e 353 são **pendências do F2**. Também não são exceções aprovadas.

As medidas nas tabelas: `art_w` e `art_h` são largura e altura em pixels; `semi_share`, a parte translúcida; `dither`, a malha de pixels alternados;
`tail_dither`, a mesma malha no fim; `colour_density`, cores por pixel; `noise`, contraste entre vizinhos; `rim_dark`, contorno escuro;
`change`, quanto muda de um quadro ao outro; `fade_last`, quanto sobra no último quadro; `specks`, pixels soltos; `phases`, número de quadros.
O número entre parênteses é a faixa.

### 1. Reprovadas no comando oficial (16)

As magias 265 e 382 contam uma vez cada. A linha que vale é a do míssil que a `main` envia: 333 e 308 sem o #855, 338 e 299 com ele.

| Figura | Magia | Medidas fora da faixa | Justificativa |
|---|---|---|---|
| míssil 269 `ranger_black_bolt` | 296 Execution Bolt | `art_w` 42 (16-30), `art_h` 42 (15,8-31), `dither` 0,04 (0), `semi_share` 0,338 (0) | Virote longo azul-escuro de ponta dourada. Passa de um tile porque é comprido, e o translúcido é o rastro. A ponta lê bem. |
| míssil 277 `mystic_conv_fire` | 322 Elemental Convergence | `art_w` 35, `art_h` 33, `colour_density` 0,02 (mín. 0,028), `dither` 0,003, `semi_share` 0,232 | Cometa de fogo com fagulhas. O halo translúcido aumenta a caixa em poucos pixels. |
| míssil 279 `mystic_meteor_shot` | 323 Cataclysm Rain | `art_w` 36, `art_h` 33, `colour_density` 0,018, `dither` 0,006, `noise` 15,78 (mín. 16,83), `rim_dark` 0,269 (mín. 0,387), `semi_share` 0,49 | Bola de fogo com cauda e uma sombra separada no chão. A sombra é lisa, translúcida e sem contorno: ela puxa quase todas as medidas. |
| míssil 283 `mystic_conv_ice` | 322 Elemental Convergence | `art_w` 35, `art_h` 33, `colour_density` 0,026, `dither` 0,003, `semi_share` 0,308 | Par gelado do cometa de fogo. O halo azul é mais largo, daí a parte translúcida maior. |
| míssil 294 `ranger_heavy_bolt` | 292 Bolt Through, 293 Mark Detonation | `art_w` 40, `art_h` 41, `dither` 0,021, `semi_share` 0,238 | Dardo pesado de ponta verde. O corpo é sólido; só a cauda é translúcida. O tamanho combina com um tiro que atravessa. |
| míssil 301 `ranger_sunray` | 284 Dawn Ricochet | `art_w` 40, `art_h` 41, `colour_density` 0,018, `noise` 50,60 (máx. 50,09), `semi_share` 0,295 | Cometa dourado com brilho em estrela. O ruído passa do teto por meio ponto, no contraste entre a estrela e a cauda. |
| míssil 304 `templar_spear` | 420 Hallowed Spear | `art_w` 42, `art_h` 42, `colour_density` 0,017, `rim_dark` 0,347, `semi_share` 0,363 | Lança de luz branca e dourada. É feita de luz, por isso não tem contorno escuro nem corpo todo sólido. |
| míssil 308 `necromancer_bone_throw` | 382 Skeletal Volley | `art_w` 34, `colour_density` 0,024, `rim_dark` 0,143, `semi_share` 0,478 | **Sai com o #855**, por decisão do dono. Parece uma bola marrom, não um osso. |
| míssil 299, no lugar do 308 | 382 Skeletal Volley | `art_w` 32 (16-30), `colour_density` 0,025 (mín. 0,028), `dither` 0,007 (0), `semi_share` 0,036 (0) | **Exceção aceita pelo dono.** Crânios e ossos claros voando juntos, com brilho verde. Lê como saraivada de ossos. São 4 medidas fora de 7, todas por pouco: o bando se espalha 2 px além da faixa e a parte translúcida é pequena. |
| míssil 333 `warrior_anvil` | 265 Anvil Toss | `art_w` 33, `colour_density` 0,024, `rim_dark` 0,278, `semi_share` 0,578 | **Sai com o #855**, por decisão do dono. Parece uma estrela de aço de quatro pontas, não uma bigorna. |
| míssil 338, no lugar do 333 | 265 Anvil Toss | `art_w` 33 (16-30), `art_h` 33 (15,8-31), `colour_density` 0,02 (mín. 0,028), `noise` 16,44 (mín. 16,83), `rim_dark` 0,208 (mín. 0,387), `semi_share` 0,557 (0) | **Exceção aceita pelo dono.** Pedregulho marrom que gira, com lascas em volta. São 6 medidas fora de 7. A sombra separada no chão e o halo translúcido em volta da pedra aumentam a caixa e enfraquecem cor, ruído e contorno. |
| efeito 7626 `mystic_cage_bolt` | 321 Thunder Cage | `change` 0,974 (0,502-0,953), `colour_density` 0,009 (mín. 0,014), `noise` 67,68 (máx. 44,46), `tail_dither` 0,12 (0) | Descarga que se parte em arcos soltos. Raio salta de um quadro ao outro e tem poucas cores muito contrastadas. A malha do fim são as faíscas. |
| efeito 8478 `monk_still_mind` | 396 Still Mind, aura | `change` 0,368, `colour_density` 0,008, `dither` 0,003, `fade_last` 0,972 (máx. 0,904), `tail_dither` 0,001 | Roda espiritual azul-esverdeada que gira devagar. É aura em laço: não pode sumir no fim. |
| efeito 8761 `necromancer_bone_cage` | 389 Bone Cage | `change` 0,371, `colour_density` 0,01, `fade_last` 0,928, `noise` 48,72 | Costelas fecham em volta de um anel verde. Tem 20 quadros: o `fade_last` some na leitura completa, porque ela termina quase vazia. Ainda reprova por `phases` 20 (7-16) e as outras três. |
| efeito 9007 `thief_bind` | 353 Shadow Bind, debuff | `change` 0,459, `dither` 0,002, `fade_last` 0,929, `noise` 46,26 | Corrente de caveiras presa a um anel de ossos. A corrente fica parada enquanto prende o alvo. O ruído vem dos elos miúdos. |
| efeito 9010 `templar_fury_eyes` | 433 Righteous Fury, buff | `change` 0,12, `fade_last` 0,972, `noise` 51,15, `tail_dither` 0,006 | Manoplas e ombreiras douradas sobre um anel. A armadura quase não se mexe, só brilha. O metal claro no escuro sobe o ruído. |
| efeito 9011 `necromancer_calcify` | 388 Calcify, buff | `change` 0,093, `dither` 0,002, `fade_last` 0,994, `noise` 52,80, `tail_dither` 0,005 | Armadura cor de osso. É a mais parada da lista, e isso combina com um corpo que endurece. |
| efeito 9013 `necromancer_enfeeble` | 371 Enfeeble, debuff | `change` 0,336, `dither` 0,002, `fade_last` 0,91, `tail_dither` 0,004 | Corrente preta e rosa ligada a um disco escuro. O `fade_last` passa do teto por 0,006, porque a corrente segue no alvo. |

### 2. Só reprovam na leitura de todos os quadros (7)

Todas passam de 16 quadros, então `phases` (7-16) conta sempre. As outras medidas mudam de figura para figura.

| Figura | Magia | Medidas fora da faixa | Justificativa |
|---|---|---|---|
| efeito 7503 `thief_petals` | 358 Falling Petal Counter | `phases` 24, `fade_last` 0,976, `noise` 64,30, `specks` 0,106 (máx. 0,084) | Pétalas rosadas caindo soltas. Os pixels soltos que a medida acusa são as próprias pétalas. |
| efeito 7522 `templar_oath_spikes` | 442 Sentinel's Oath, buff | `phases` 24, `colour_density` 0,013, `fade_last` 0,97, `noise` 65,88 | Anel solar fino com penas em órbita. Linhas claras e finas dão muito contraste com poucas cores. |
| efeito 7536 `necromancer_soul_harvest` | 379 Soul Harvest, buff | `phases` 20, `change` 0,307, `colour_density` 0,005, `fade_last` 0,984 | Orbe roxo-escuro que puxa estilhaços. O miolo é uma massa escura grande: poucas cores e pouca mudança, só a borda se move. |
| efeito 8486 `monk_flowing_mantra` | 414 Mantra of Flowing Chi, aura | `phases` 24, `change` 0,382, `colour_density` 0,012, `fade_last` 0,982, `tail_dither` 0,001 | Roda verde com cipós e flores. Gira devagar de propósito e fica acesa como aura. |
| efeito 8998 `mystic_unravel` | 317 Elemental Unravel, debuff | `phases` 24, `change` 0,403, `dither` 0,01, `fade_last` 0,921, `tail_dither` 0,005 | Corrente violeta até um disco de runas. A malha é pouca e fica no brilho em volta das runas. |
| efeito 9006 `thief_focus` | 361 Unwavering Focus, buff | `phases` 24, `change` 0,284, `fade_last` 0,925, `noise` 48,57, `tail_dither` 0,005 | Armadura de vento com lâminas em volta. O corpo fica firme e só as lâminas giram. |
| efeito 9009 `ranger_pin_loop` | 290 Pinning Shot, debuff | `phases` 24, `change` 0,405, `noise` 55,08, `tail_dither` 0,002 | Corrente dourada presa a um selo de oito lados. O brilho que corre nos elos explica o ruído. |

### 3. Não medidas (15)

Nenhuma está vazia. Todas começam com um ponto minúsculo e abrem depois.
Num ensaio à parte, a aparência foi medida no primeiro quadro com 8 pixels ou mais. As 15 ficaram dentro da tolerância, com no máximo 2 medidas fora.
O ensaio não substitui o comando: ele precisa da mudança pendente acima.

| Figura | Magia | Primeiro quadro e maior quadro | Fora da faixa no ensaio | Justificativa |
|---|---|---|---|---|
| efeito 6932 `necromancer_soul_lance`, norte | 367 Soul Lance | 3 e 3944 px | `colour_density`, `noise` | Esferas de fumaça roxa sobem a partir do conjurador. O pico vem no 7º de 9 quadros. |
| efeito 6933, nordeste | 367 | 3 e 3807 px | `colour_density`, `noise` | Mesma lança na diagonal de cima à direita. O 2º quadro tem só 25 px, daí o ruído. |
| efeito 6934, leste | 367 | 3 e 3797 px | `noise` | Avança para a direita e se desfaz até 135 px no fim. |
| efeito 6935, sudeste | 367 | 3 e 3824 px | `colour_density`, `noise` | Diagonal de baixo à direita. É a que mais sobra no fim, 476 px, ainda pouco. |
| efeito 6936, sul | 367 | 3 e 3886 px | `colour_density`, `noise` | Desce em direção à câmera, com as faíscas verdes e brancas bem visíveis. |
| efeito 6937, sudoeste | 367 | 3 e 3835 px | `colour_density`, `noise` | Diagonal de baixo à esquerda, com o mesmo volume das outras. |
| efeito 6938, oeste | 367 | 3 e 3782 px | `colour_density`, `noise` | Avança para a esquerda. É a que termina mais limpa, com 131 px. |
| efeito 6939, noroeste | 367 | 3 e 3802 px | `colour_density`, `noise` | Diagonal de cima à esquerda, terminando em 218 px. |
| efeito 7223 `templar_wheel_spark`, sudeste | 428 Wheel of Judgement | 4 e 6145 px | nenhuma | Chuva de faíscas douradas para baixo e à direita. O 2º quadro já tem 1145 px. |
| efeito 7225 `templar_wheel_spark`, sudoeste | 428 | 4 e 6306 px | nenhuma | A mesma chuva para baixo e à esquerda. É a figura mais cheia do grupo. |
| efeito 7305 `necromancer_legion_steps`, sudoeste | 385 Legion March | 3 e 2318 px | nenhuma | Colunas escuras e pedras pretas na diagonal. As outras sete direções são medidas normalmente. |
| efeito 8011 `ranger_sun_trap` | 285 Sunflare Trap | 3 e 1258 px | `phases` 45, `change` 0,239 | Círculo dourado com uma cruz. Abre devagar e fica armado no chão, por isso é longo e quase parado. |
| efeito 8113 `warrior_maelstrom` | 277 Red Maelstrom | 5 e 1370 px | `ms` 62 (80,9-100) | Anéis de lâminas de aço, azuladas e não vermelhas como no nome. O quadro é mais rápido que a faixa e o giro lê bem. |
| efeito 8144 `thief_shadowcut` | 340 Shadow Cut Cross | 5 e 300 px | `ms` 62 | Corte em X rosa e vermelho. É pequeno porque o traço é fino, e rápido porque é um golpe. |
| efeito 8175 `warrior_ironspark` | 256 Chain Haul | 3 e 599 px | `ms` 62, `colour_density` 0,636 (máx. 0,278) | Ponta de aço que cai e solta lascas. Os dois primeiros quadros têm 3 e 5 px; o 3º, com 22 px, tem quase uma cor por pixel. |

### 4. Mísseis que só reprovam em outra direção (3)

O jogo envia as oito direções, então elas entram na conta. Um ensaio à parte leu os 24 mísseis em todas elas.
Estes três passam a noroeste e têm 4 medidas fora em pelo menos uma outra direção. **Pendentes no F2.**

| Figura | Magia | Direção e medidas fora da faixa | O que se vê |
|---|---|---|---|
| míssil 330 `warrior_shield` | 268 Colossus Rebound | Oeste: `art_w` 37 (16-30), `colour_density` 0,026 (mín. 0,028), `dither` 0,005 (0), `semi_share` 0,034 (0). Leste: `art_w` 37, `colour_density` 0,016, `dither` 0,016, `semi_share` 0,013. Sul: `art_h` 39 (15,8-31), `colour_density` 0,021, `dither` 0,012, `semi_share` 0,012 | Escudo redondo de aço com borda serrilhada. Tem uma faísca na frente e lascas escuras atrás. Deitado ou em pé, a faísca e as lascas esticam a caixa. |
| míssil 339 `ranger_shock_bolt` | 295 Crossfire | Leste: `art_w` 33 (16-30), `art_h` 7 (15,8-31), `noise` 80,93 (máx. 50,09), `semi_share` 0,058 (0) | Flecha fina branca e azul com fios elétricos soltos na cauda. Na horizontal é uma linha de 7 px de altura, e o branco ao lado do contorno escuro dá o ruído. |
| míssil 353 `thief_dart` | 337 Venom Dart | Oeste: `art_w` 32 (16-30), `art_h` 13 (15,8-31), `noise` 51,22 (máx. 50,09), `semi_share` 0,022 (0) | Haste verde e fina de pontas rosadas, com uma folha que se solta. Na horizontal fica comprida e baixa. O ruído passa do teto por cerca de 1 ponto. |

## Aprovação visual do dono

Aprovadas **21/21 classes e 189/189 magias** em 2026-12-22, no **Par 121 com HD desligado**, que é o padrão do cliente.
A aprovação não cobre o HD ligado nem figuras trocadas por um par novo.

**265 e 382.** O dono aprovou as figuras novas, 338 e 299, em 2026-12-22, vendo as imagens. Isso não é aprovação em jogo.
**Pendente:** depois que o #855 entrar na `main`, as duas magias são gravadas de novo e o dono confirma no jogo.

| Run dos vídeos | Classes aprovadas a partir dele |
|---|---|
| [50986413165](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50986413165) | Warrior, Ranger, Mystic, Thief, Necromancer, Monk |
| [50986417094](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50986417094) | Juggernaut, Deadeye, Elementalist, Ninja, Lich, Shadowfist. O job falhou só no filme do Inquisitor. |
| [50986420859](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50986420859) | Berserker, Illusionist, Samurai, Bone Lord, Iron Sage, Sentinel |
| [51005005543](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51005005543) | Inquisitor |
| [51055232082](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51055232082) | Beastmaster |
| [51139016551](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51139016551) | Templar |

## Limitação conhecida com HD ligado

Só existe com a opção de efeitos HD ligada. Com HD desligado, o padrão, nada muda.
Os números vêm da sonda do PR [#856](https://github.com/lucas1089/cinders-of-chaos/pull/856), `check_new_spell_hd.py`: ela lança as 189 magias e anota os efeitos, os mísseis e o acerto no alvo.

**A figura própria.** Enquanto o #856 não entrar na `main`, **119 magias novas** trocam a própria figura por outra em HD.

**Os ids compartilhados.** Com o #856 ou sem ele, **21 ids** que o conteúdo antigo também usa continuam em HD. Eles aparecem em **70 magias novas**.
Nenhum deles é a figura própria de uma magia nova.

Onze são apoios. Contando também o acerto no alvo, eles aparecem em 46 das 70:

| Id | O que é | Magias novas |
|---|---|---|
| efeito 3036 | peso do lento | 265, 290, 308, 353, 355, 364, 373, 380, 389, 436 |
| efeito 452 | espinhos de terra | 258, 260, 269, 276 |
| efeito 530 | domo sagrado | 422, 431, 440 |
| efeito 389 | anel de sangue | 263, 272, 281 |
| efeito 13 | brilho azul | 273, 291, 315, 318, 324, 333 |
| efeito 15 | brilho verde | 264, 300, 309, 316, 325, 334, 336, 372, 381, 390, 399, 408, 409, 413, 417 |
| efeito 494 | corte pesado | 266, 275 |
| efeito 510 | garra | 256 |
| efeito 482 | pancada | 265 |
| efeito 4 | bloqueio | 358 |
| míssil 129 | lança sagrada | 438 |

Os outros dez são acertos e brilhos comuns do jogo: efeitos 1, 3, 10, 12, 14, 18, 21, 37, 40 e 44.
A lista por magia está na descrição e no teste do #856. O kit de elemento das Formas e dos despertares, comum a todas as magias, também segue em HD e fica fora desta conta.

Isso se resolve no próximo par de sprites que for montado por outro motivo. Não se monta um par só por causa disso.
Foi uma escolha da coordenação do projeto. O dono pode mudar depois.
