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

A arte que o jogo pode enviar são 368 efeitos e 24 mísseis do Par 121, listados em `server/data/lib/chaos_new_spell_pack_ids.lua`.
Do Par 122 em diante, o servidor põe por cima as tabelas do Vol. 4 e do Vol. 5. O comando lê toda tabela que `chaos_new_spell_fx.lua` carrega, até o par de `PAIR`, e mede também essas figuras. Os ids antigos continuam medidos, porque um servidor em par menor ainda os envia.
Uma simulação das 189 magias enviou 360 desses 392 ids. Os outros 32 são figuras sem direção de magias que usam direção, e as oito direções de `monk_eclipse_fist` e de `ranger_spirit_wolves`. Todos são medidos.
As 240 figuras desenhadas por código são só a reserva.

## Como o comando mede

`craft_check.py dat` lê o que o jogo desenha:

- **Todos os quadros** da animação. Antes parava no 16º, e 84 dos 368 efeitos têm mais que isso.
- **A aparência no primeiro quadro com desenho suficiente.** Tamanho, cor, ruído e contorno saem dele. O movimento usa a sequência inteira.
- **Os mísseis nas oito direções.** Reprova se uma direção reprova, e o comando diz qual. A direção do meio não conta: é o tiro no próprio tile.
- **`EMPTY` só para a figura sem nenhum quadro com 8 pixels visíveis**, e agora isso reprova. Uma figura de 1 a 7 pixels conta como vazia.

**Desenho suficiente** é ter pelo menos 5% dos pixels do quadro mais cheio, e nunca menos de 8 pixels.
Os 8 pixels são o mínimo que as medidas aceitam. Os 5% vêm da própria faixa: ela nasceu do primeiro quadro dos efeitos originais do jogo.
Em nove de cada dez originais esse quadro tem 4,7% do mais cheio, ou mais. Abaixo disso o quadro é uma faísca antes do desenho, e cor por pixel e ruído não dizem nada.
A regra vale para toda figura, não só para as que tinham menos de 8 pixels. Com 8 pixels fixos, 2% ou 10%, passam e reprovam as mesmas figuras.

A leitura do `check` e do `measure` sobre um PNG não mudou. O `craft_measure.py`, que fez a faixa, também lê como antes.

### O que mudou nos números

Par 121, até 3 medidas fora da faixa:

| Grupo | Leitura | PASS | FAIL | Não medidas |
|---|---|---|---|---|
| 392 figuras enviadas | antiga | 361 | 16 | 15 |
| 392 figuras enviadas | **nova** | **366** | **26** | **0** |
| 273 efeitos originais com desenho | antiga | 260 | 4 | 9 |
| 273 efeitos originais com desenho | nova | 268 | 5 | 0 |
| 115 mísseis originais | antiga | 108 | 7 | 0 |
| 115 mísseis originais | nova | 104 | 11 | 0 |

Outros 98 ids de efeito original estão vazios no par. A leitura nova os reprova como `EMPTY`; o jogo não tem desenho neles.

Depois das cinco trocas de 2026-12-22 a contagem das 392 enviadas é **371 PASS e 21 FAIL**. As cinco novas passam.

**A faixa continua a mesma.** Com a leitura nova ela ainda aprova 98% dos efeitos originais e 90% dos mísseis originais.
Refeita com a leitura nova, a dos efeitos quase não se move. O maior passo é o `fade_last`, de 0,904 para 0,842.
Três efeitos enviados passariam a reprovar por pouco (7615, 8481 e 9026) e nenhum sairia da lista.
A dos mísseis se move no tamanho, porque foi medida só na diagonal e um tiro reto é mais baixo ou mais estreito:
`art_h` iria de 15,8-31 para 10-32, `art_w` de 16-30 para 11-32 e `noise` de 16,83-50,09 para 16,31-52,15.
Só o míssil 353 passaria com ela. A faixa não foi mexida: isso é decisão à parte.

## As exceções

A lista fica em `client/tools/sprites/art_import/new_spell_craft_exceptions.csv`. É a única fonte. A tabela abaixo sai dela.
`client/tools/sprites/new_spell_craft.py` a confere de dois jeitos, e a CI roda os dois:

- `check`, sem o par: a lista contra os ids enviados e contra este documento (job `art-sprites`).
  Também lê os scripts e as configurações: todo nome de figura própria tem de estar entre os medidos, toda figura medida tem de ter quem a chame, e magia nova não envia efeito por número.
  O teste `server/tests/new_spell_fx_test.lua` confere que cada nome, em cada direção, envia o id medido.
  Fica de fora: um número escondido numa variável, um efeito comum chamado pelo nome e qual magia usa qual figura medida.
- `live DAT SPR`, no par do `windows-assets`: mede as figuras de verdade (job `live-pair`).

O `live` só passa se cada figura enviada passa ou está na lista **com as mesmas falhas**.
Ele acusa figura nova fora da lista, falha ou direção nova numa figura listada, valor que mudou e entrada que não falha mais.
**Estar na lista não é estar aceita.** Só as linhas "aceita pelo dono" são. As outras seguem abertas no F2.

São **22 figuras enviadas** na lista: 11 efeitos e 11 mísseis. A 22ª é o 9779, aceito em 2026-12-26. Eram 41 a revisar. Saíram as 15 que o comando não media, porque agora são medidas e passam. O 299 e o 338 tomaram o lugar do 308 e do 333. Depois saíram as cinco que o dono mandou trocar.

| Situação | Figuras |
|---|---|
| Aceitas pelo dono | 22 |
| Pendentes | 0 |

**Situação.** O dono aceitou 21 como exceção em 2026-12-22. Ele viu as imagens e sabe que elas reprovam no `craft_check.py`. Nenhuma está pendente.
Dezesseis vieram da folha de decisão do mesmo dia, que ele respondeu com "Sim, seguir todas": os efeitos 7503, 7522, 7536, 7626, 8761, 8998, 9009, 9010, 9011 e 9013 e os mísseis 269, 277, 279, 283, 294 e 301.
A aceitação vale para a figura com as falhas da lista. Se `live --write` medir outras falhas numa figura aceita, ela volta para "em avaliação".
Em 2026-12-26 o dono decidiu sobre as 29 figuras trocadas no Par 122 e mandou registrar o efeito **9779** (406 Hollow Momentum) como exceção.
Na mesma decisão, a 371 volta ao 9013. O 7626 (321 Thunder Cage) segue medido para servidores no Par 121.
Os mísseis **338** (265 Anvil Toss) e **299** (382 Skeletal Volley) são **exceções aceitas pelo dono** em 2026-12-22. Ele viu as imagens e sabe que as duas reprovam no `craft_check.py`.
Eles entraram com o PR [#855](https://github.com/lucas1089/cinders-of-chaos/pull/855), no lugar do 333 e do 308.
Os mísseis **330** (268 Colossus Rebound), **339** (295 Crossfire) e **353** (337 Venom Dart) também são **exceções aceitas pelo dono** em 2026-12-22, vendo as imagens. Ele aceitou o desenho.

As medidas: `art_w` e `art_h` são largura e altura em pixels; `semi_share`, a parte translúcida; `dither`, a malha de pixels alternados;
`tail_dither`, a mesma malha no fim; `colour_density`, cores por pixel; `noise`, contraste entre vizinhos; `rim_dark`, contorno escuro;
`change`, quanto muda de um quadro ao outro; `fade_last`, quanto sobra no último quadro; `specks`, pixels soltos; `phases`, número de quadros.

| Medida | Faixa do efeito | Faixa do míssil |
|---|---|---|
| `art_w` | | 16-30 |
| `art_h` | | 15,8-31 |
| `semi_share` | | 0 |
| `rim_dark` | | mín. 0,387 |
| `colour_density` | 0,014-0,278 | 0,028-0,334 |
| `noise` | 1,83-44,46 | 16,83-50,09 |
| `dither` | 0 | 0 |
| `tail_dither` | 0 | |
| `change` | 0,502-0,953 | |
| `fade_last` | máx. 0,904 | |
| `specks` | máx. 0,084 | |
| `phases` | 7-16 | |
| `ms` | 80,9-100 | |

<!-- new_spell_craft.py: início da lista -->
| Figura | Magia | Situação | Medidas fora da faixa |
|---|---|---|---|
| efeito 7503 `thief_petals` | 358 Falling Petal Counter | aceita pelo dono | `fade_last` 0,976, `noise` 64,295, `phases` 24, `specks` 0,106 |
| efeito 7522 `templar_oath_spikes` | 442 Sentinel's Oath | aceita pelo dono | `colour_density` 0,013, `fade_last` 0,97, `noise` 65,879, `phases` 24 |
| efeito 7536 `necromancer_soul_harvest` | 379 Soul Harvest | aceita pelo dono | `change` 0,307, `colour_density` 0,005, `fade_last` 0,984, `phases` 20 |
| efeito 7626 `mystic_cage_bolt` | 321 Thunder Cage | aceita pelo dono | `change` 0,974, `colour_density` 0,009, `noise` 67,677, `tail_dither` 0,12 |
| efeito 8761 `necromancer_bone_cage` | 389 Bone Cage | aceita pelo dono | `change` 0,478, `colour_density` 0,01, `noise` 48,723, `phases` 20 |
| efeito 8998 `mystic_unravel` | 317 Elemental Unravel | aceita pelo dono | `change` 0,403, `dither` 0,01, `fade_last` 0,921, `phases` 24, `tail_dither` 0,005 |
| efeito 9009 `ranger_pin_loop` | 290 Pinning Shot | aceita pelo dono | `change` 0,405, `noise` 55,082, `phases` 24, `tail_dither` 0,002 |
| efeito 9010 `templar_fury_eyes` | 433 Righteous Fury | aceita pelo dono | `change` 0,114, `fade_last` 0,98, `noise` 51,146, `phases` 24, `tail_dither` 0,006 |
| efeito 9011 `necromancer_calcify` | 388 Calcify | aceita pelo dono | `change` 0,086, `dither` 0,002, `fade_last` 0,986, `noise` 52,797, `phases` 24, `tail_dither` 0,005 |
| efeito 9013 `necromancer_enfeeble` | 371 Enfeeble | aceita pelo dono | `change` 0,335, `dither` 0,002, `fade_last` 0,91, `phases` 24, `tail_dither` 0,002 |
| efeito 9779 `monk_hollow_orbit` | 406 Hollow Momentum | aceita pelo dono | `change` 0,247, `colour_density` 0,009, `fade_last` 0,964, `phases` 24 |
| míssil 269 `ranger_black_bolt` | 296 Execution Bolt | aceita pelo dono | noroeste: `art_h` 42, `art_w` 42, `dither` 0,04, `semi_share` 0,338; nordeste, sudoeste: `art_h` 42, `art_w` 42, `dither` 0,009, `semi_share` 0,33; sudeste: `art_h` 42, `art_w` 42, `dither` 0,04, `semi_share` 0,31 |
| míssil 277 `mystic_conv_fire` | 322 Elemental Convergence | aceita pelo dono | noroeste: `art_h` 33, `art_w` 35, `colour_density` 0,02, `dither` 0,003, `semi_share` 0,232; nordeste: `art_h` 36, `art_w` 35, `colour_density` 0,02, `semi_share` 0,233; sudeste: `art_h` 35, `art_w` 33, `colour_density` 0,02, `semi_share` 0,224; sudoeste: `art_h` 36, `art_w` 36, `colour_density` 0,02, `semi_share` 0,238 |
| míssil 279 `mystic_meteor_shot` | 323 Cataclysm Rain | aceita pelo dono | noroeste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `noise` 15,782, `rim_dark` 0,269, `semi_share` 0,49; norte: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `noise` 16,385, `rim_dark` 0,269, `semi_share` 0,49; nordeste, sudoeste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `rim_dark` 0,343, `semi_share` 0,481; leste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `rim_dark` 0,343, `semi_share` 0,483; sudeste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `noise` 16,044, `rim_dark` 0,303, `semi_share` 0,487; sul: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `rim_dark` 0,361, `semi_share` 0,479; oeste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `noise` 16,583, `rim_dark` 0,269, `semi_share` 0,49 |
| míssil 283 `mystic_conv_ice` | 322 Elemental Convergence | aceita pelo dono | noroeste: `art_h` 33, `art_w` 35, `colour_density` 0,026, `dither` 0,003, `semi_share` 0,308; nordeste: `art_h` 35, `art_w` 33, `colour_density` 0,025, `semi_share` 0,309; sudeste: `art_h` 33, `art_w` 34, `colour_density` 0,026, `semi_share` 0,288; sudoeste: `art_h` 34, `art_w` 33, `colour_density` 0,025, `dither` 0,003, `semi_share` 0,306 |
| míssil 294 `ranger_heavy_bolt` | 292 Bolt Through, 293 Mark Detonation | aceita pelo dono | noroeste: `art_h` 41, `art_w` 40, `dither` 0,021, `semi_share` 0,238; norte: `art_h` 55, `art_w` 13, `dither` 0,007, `semi_share` 0,229; sudoeste: `art_h` 39, `art_w` 39, `dither` 0,006, `semi_share` 0,219; oeste: `art_h` 13, `art_w` 55, `dither` 0,007, `semi_share` 0,223 |
| míssil 299 `necromancer_bone_throw` | 382 Skeletal Volley | aceita pelo dono | noroeste: `art_w` 32, `colour_density` 0,025, `dither` 0,007, `semi_share` 0,036; sul: `art_h` 35, `colour_density` 0,023, `dither` 0,011, `semi_share` 0,074 |
| míssil 301 `ranger_sunray` | 284 Dawn Ricochet | aceita pelo dono | noroeste: `art_h` 41, `art_w` 40, `colour_density` 0,018, `noise` 50,603, `semi_share` 0,295; norte: `art_h` 46, `colour_density` 0,018, `noise` 51,073, `semi_share` 0,25; nordeste: `art_h` 43, `art_w` 41, `colour_density` 0,018, `semi_share` 0,265; leste: `art_w` 42, `colour_density` 0,018, `noise` 52,195, `semi_share` 0,27; sudeste: `art_h` 41, `art_w` 39, `colour_density` 0,019, `semi_share` 0,298; sul: `art_h` 44, `colour_density` 0,018, `dither` 0,003, `semi_share` 0,259; sudoeste: `art_h` 43, `art_w` 41, `colour_density` 0,018, `semi_share` 0,272; oeste: `art_w` 44, `colour_density` 0,018, `noise` 51,871, `semi_share` 0,273 |
| míssil 330 `warrior_shield` | 268 Colossus Rebound | aceita pelo dono | leste: `art_w` 37, `colour_density` 0,016, `dither` 0,016, `semi_share` 0,013; sul: `art_h` 39, `colour_density` 0,021, `dither` 0,012, `semi_share` 0,012; oeste: `art_w` 37, `colour_density` 0,026, `dither` 0,005, `semi_share` 0,034 |
| míssil 338 `warrior_anvil` | 265 Anvil Toss | aceita pelo dono | noroeste: `art_h` 33, `art_w` 33, `colour_density` 0,02, `noise` 16,444, `rim_dark` 0,208, `semi_share` 0,557; norte: `art_h` 32, `art_w` 33, `colour_density` 0,02, `noise` 15,922, `rim_dark` 0,215, `semi_share` 0,544; nordeste: `art_w` 40, `colour_density` 0,02, `noise` 15,098, `rim_dark` 0,292, `semi_share` 0,55; leste: `art_w` 38, `colour_density` 0,019, `noise` 13,84, `rim_dark` 0,305, `semi_share` 0,504; sudeste: `art_h` 38, `art_w` 33, `colour_density` 0,017, `noise` 12,784, `rim_dark` 0,262, `semi_share` 0,441; sul: `art_h` 36, `art_w` 33, `colour_density` 0,019, `noise` 15,069, `rim_dark` 0,381, `semi_share` 0,413; sudoeste: `art_w` 36, `colour_density` 0,019, `rim_dark` 0,385, `semi_share` 0,484; oeste: `art_w` 34, `colour_density` 0,02, `rim_dark` 0,33, `semi_share` 0,505 |
| míssil 339 `ranger_shock_bolt` | 295 Crossfire | aceita pelo dono | leste: `art_h` 7, `art_w` 33, `noise` 80,93, `semi_share` 0,058 |
| míssil 353 `thief_dart` | 337 Venom Dart | aceita pelo dono | oeste: `art_h` 13, `art_w` 32, `noise` 51,223, `semi_share` 0,022 |
<!-- new_spell_craft.py: fim da lista -->

### Por que cada uma sai da faixa

Cada figura foi olhada quadro a quadro. Nenhuma medida foi afrouxada.

| Figura | O que se vê |
|---|---|
| efeito 7503 | Pétalas rosadas caindo soltas. Os pixels soltos que a medida acusa são as próprias pétalas. |
| efeito 7522 | Anel solar fino com penas em órbita. Linhas claras e finas dão muito contraste com poucas cores. |
| efeito 7536 | Orbe roxo-escuro que puxa estilhaços. O miolo é uma massa escura grande: poucas cores e pouca mudança, só a borda se move. |
| efeito 7626 | Descarga que se parte em arcos soltos. Raio salta de um quadro ao outro e tem poucas cores muito contrastadas. A malha do fim são as faíscas. |
| efeito 8761 | Costelas fecham em volta de um anel verde. São 20 quadros, por isso `phases`. No fim ela some quase toda. |
| efeito 8998 | Corrente violeta até um disco de runas. A malha é pouca e fica no brilho em volta das runas. |
| efeito 9009 | Corrente dourada presa a um selo de oito lados. O brilho que corre nos elos explica o ruído. |
| efeito 9010 | Manoplas e ombreiras douradas sobre um anel. A armadura quase não se mexe, só brilha. O metal claro no escuro sobe o ruído. |
| efeito 9011 | Armadura cor de osso. É a mais parada da lista, e isso combina com um corpo que endurece. |
| efeito 9779 | Arco de costelas claras sobre o personagem. São 24 quadros, poucas cores, e muda pouco de um quadro ao outro. |
| efeito 9013 | Corrente preta e rosa ligada a um disco escuro. O `fade_last` passa do teto por 0,006, porque a corrente segue no alvo. |
| míssil 269 | Virote longo azul-escuro de ponta dourada. Passa de um tile porque é comprido, e o translúcido é o rastro. A ponta lê bem. |
| míssil 277 | Cometa de fogo com fagulhas. O halo translúcido aumenta a caixa em poucos pixels. |
| míssil 279 | Bola de fogo com cauda e uma sombra separada no chão. A sombra é lisa, translúcida e sem contorno: ela puxa quase todas as medidas. |
| míssil 283 | Par gelado do cometa de fogo. O halo azul é mais largo, daí a parte translúcida maior. |
| míssil 294 | Dardo pesado de ponta verde. O corpo é sólido; só a cauda é translúcida. O tamanho combina com um tiro que atravessa. |
| míssil 299 | Crânios e ossos claros voando juntos, com brilho verde. Lê como saraivada de ossos. Reprova só a noroeste e ao sul, por pouco: o bando se espalha além da faixa e a parte translúcida é pequena. |
| míssil 301 | Cometa dourado com brilho em estrela. O ruído passa do teto por pouco, no contraste entre a estrela e a cauda. |
| míssil 330 | Escudo redondo de aço com borda serrilhada. A faísca na frente e as lascas escuras atrás esticam a caixa quando o tiro é reto. |
| míssil 338 | Pedregulho marrom que gira, com lascas em volta. A sombra separada no chão e o halo translúcido em volta da pedra aumentam a caixa e enfraquecem cor, ruído e contorno, nas oito direções. |
| míssil 339 | Flecha fina branca e azul com fios elétricos soltos na cauda. Na horizontal é uma linha de 7 px de altura, e o branco ao lado do contorno escuro dá o ruído. |
| míssil 353 | Haste verde e fina de pontas rosadas, com uma folha que se solta. Na horizontal fica comprida e baixa. O ruído passa do teto por cerca de 1 ponto. |

### As cinco trocadas

O dono mandou trocar cinco figuras em 2026-12-22, na mesma folha de decisão. As figuras novas já estavam no Par 121 e passam na medida. Os quatro efeitos são só dessas magias. O míssil 28 também é enviado por conteúdo antigo, que não muda.

| Magia | Antes | Agora | Posição | Motivo |
|---|---|---|---|---|
| 420 Hallowed Spear | míssil 304 | míssil 28 | na linha do tiro | uma lança de verdade no lugar do raio de luz |
| 361 Unwavering Focus | efeito 9006 | efeito 8303 | 0,0 | espadas cruzadas acima da cabeça, que combinam com o aparo |
| 396 Still Mind | efeito 8478 | efeito 8012 | 1,1 | círculo de oração no chão, com o personagem à vista |
| 414 Mantra of Flowing Chi | efeito 8486 | efeito 7991 | 1,1 | anel de folhas ao vento, com o personagem à vista |
| 353 Shadow Bind | efeito 9007 | efeito 7944 | 1,1 | faixas de sombra no lugar de caveiras |

- **Só a figura muda.** Dano, alcance, duração da magia e som continuam iguais. O 8012 fica 3,7 s na tela; o 8478 ficava 2,0 s.
- **O Par 122 envia as mesmas cinco.** Linhas `keep` em `spellcraft4_spell_overrides.csv` seguram a escolha do dono.
- **Falta** gravar as cinco de novo e o dono confirmar no jogo.

### Os mísseis 330, 339 e 353

Os três foram olhados em tamanho de jogo, nas direções que reprovam, ao lado de um míssil original parecido.

- **O desenho não tem defeito que o jogador perceba.** Nada cortado na borda, nenhuma direção trocada, a mesma figura nas oito direções. O que sai da faixa é o comprimento de um tiro reto e alguns pixels de faísca.
- **Aqui vale só o desenho.** O desvio de posição dos mísseis 3x3 é medido à parte.
- **O dono aceitou os três desenhos** como exceção em 2026-12-22.

### As 15 que saíram da lista

Todas começam com um ponto de 3 a 5 pixels e abrem depois. O comando as pulava. Agora elas são medidas e passam.

| Magia | Efeitos | Quadro medido | Fora da faixa |
|---|---|---|---|
| 367 Soul Lance | 6932 a 6939 | 3º | nenhuma |
| 428 Wheel of Judgement | 7223 e 7225 | 2º | nenhuma |
| 385 Legion March | 7305 | 2º | nenhuma |
| 285 Sunflare Trap | 8011 | 2º | `phases` 45, `change` 0,239 |
| 277 Red Maelstrom | 8113 | 2º | `ms` 62 |
| 340 Shadow Cut Cross | 8144 | 2º | `ms` 62 |
| 256 Chain Haul | 8175 | 4º | `ms` 62 |

## Aprovação visual do dono

Aprovadas **21/21 classes e 189/189 magias** em 2026-12-22, no **Par 121 com HD desligado**, que é o padrão do cliente.
A aprovação não cobre o HD ligado nem figuras trocadas por um par novo.

**265 e 382.** O dono aprovou as figuras novas, 338 e 299, em 2026-12-22, vendo as imagens. Isso não é aprovação em jogo.
**353, 361, 396, 414 e 420.** O dono escolheu as figuras novas em 2026-12-22, na folha de decisão. Também não é aprovação em jogo.
**Pendente:** gravar de novo essas sete magias e as que tiverem a posição do tiro corrigida, e o dono confirmar no jogo.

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

- **Efeitos genéricos.** Acertos, brilhos e outros apoios que o conteúdo antigo também usa continuam em HD em parte das magias novas.
- **A figura própria** de cada magia nova continua a aprovada, mesmo com HD ligado. Entrou com o PR [#856](https://github.com/lucas1089/cinders-of-chaos/pull/856) e vale também para as cinco trocadas.
- **O projétil antigo** das magias 301, 303, 310, 311, 319 e 320 continua em HD. Ele ganha um número próprio no próximo par montado por outro motivo.

**Decisão do dono em 2026-12-22:** o HD continua desligado por padrão. Ligado, as magias novas mantêm as figuras aprovadas, e os efeitos que o jogo antigo também usa seguem em HD.

A lista fechada e testada dos efeitos que seguem em HD fica em `tools/ci/check_new_spell_hd.py`, não aqui.

Não se monta um par só por causa disso.
