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

## Como o comando mede

`craft_check.py dat` lê o que o jogo desenha:

- **Todos os quadros** da animação. Antes parava no 16º, e 84 dos 368 efeitos têm mais que isso.
- **A aparência no primeiro quadro com desenho suficiente.** Tamanho, cor, ruído e contorno saem dele. O movimento usa a sequência inteira.
- **Os mísseis nas oito direções.** Reprova se uma direção reprova, e o comando diz qual. A direção do meio não conta: é o tiro no próprio tile.
- **`EMPTY` só para a figura vazia em todos os quadros**, e agora isso reprova.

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
- `live DAT SPR`, no Par 121 do `windows-assets`: mede as figuras de verdade (job `live-pair`).

O `live` só passa se cada figura enviada passa ou está na lista **com as mesmas falhas**.
Ele acusa figura nova fora da lista, falha ou direção nova numa figura listada, valor que mudou e entrada que não falha mais.
**Estar na lista não é estar aceita.** Só as linhas "aceita pelo dono" são. As outras seguem abertas no F2.

São **26 figuras enviadas** na lista: 14 efeitos e 12 mísseis. Antes eram 41 a revisar. As 15 que o comando não media saíram, porque agora são medidas e passam. Nenhuma entrou.

| Situação | Sem o #855 | Com o #855 |
|---|---|---|
| Aceitas pelo dono | 0 | 2 (299 e 338) |
| Em avaliação | 3 (330, 339 e 353) | 3 |
| Pendentes | 23 | 21 |

**Situação.** O dono viu e aprovou nos vídeos as magias das 26. Isso cobre a parte visual do critério, não a medida.
Os mísseis **338** (265 Anvil Toss) e **299** (382 Skeletal Volley) são **exceções aceitas pelo dono** em 2026-12-22. Ele viu as imagens e sabe que as duas reprovam no `craft_check.py`.
Os mísseis 333 e 308, das mesmas magias, não são exceções aceitas: eles só valem até o PR [#855](https://github.com/lucas1089/cinders-of-chaos/pull/855) entrar na `main`.
Os mísseis 330, 339 e 353 são **pendências do F2**, em avaliação. Também não são exceções aprovadas.

**A lista vale antes e depois do #855.** Cada um dos quatro mísseis traz o seu par de troca: um dos dois é enviado, nunca os dois. O `live` mede os quatro nas duas situações.
Depois do merge do #855, as linhas de 333 e 308 podem sair.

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
| efeito 7503 `thief_petals` | 358 Falling Petal Counter | pendente | `fade_last` 0,976, `noise` 64,295, `phases` 24, `specks` 0,106 |
| efeito 7522 `templar_oath_spikes` | 442 Sentinel's Oath | pendente | `colour_density` 0,013, `fade_last` 0,97, `noise` 65,879, `phases` 24 |
| efeito 7536 `necromancer_soul_harvest` | 379 Soul Harvest | pendente | `change` 0,307, `colour_density` 0,005, `fade_last` 0,984, `phases` 20 |
| efeito 7626 `mystic_cage_bolt` | 321 Thunder Cage | pendente | `change` 0,974, `colour_density` 0,009, `noise` 67,677, `tail_dither` 0,12 |
| efeito 8478 `monk_still_mind` | 396 Still Mind | pendente | `change` 0,37, `colour_density` 0,008, `dither` 0,003, `fade_last` 0,997, `phases` 24, `tail_dither` 0,003 |
| efeito 8486 `monk_flowing_mantra` | 414 Mantra of Flowing Chi | pendente | `change` 0,382, `colour_density` 0,012, `fade_last` 0,982, `phases` 24, `tail_dither` 0,001 |
| efeito 8761 `necromancer_bone_cage` | 389 Bone Cage | pendente | `change` 0,478, `colour_density` 0,01, `noise` 48,723, `phases` 20 |
| efeito 8998 `mystic_unravel` | 317 Elemental Unravel | pendente | `change` 0,403, `dither` 0,01, `fade_last` 0,921, `phases` 24, `tail_dither` 0,005 |
| efeito 9006 `thief_focus` | 361 Unwavering Focus | pendente | `change` 0,284, `fade_last` 0,925, `noise` 48,565, `phases` 24, `tail_dither` 0,005 |
| efeito 9007 `thief_bind` | 353 Shadow Bind | pendente | `change` 0,457, `dither` 0,002, `noise` 46,261, `phases` 24, `tail_dither` 0,003 |
| efeito 9009 `ranger_pin_loop` | 290 Pinning Shot | pendente | `change` 0,405, `noise` 55,082, `phases` 24, `tail_dither` 0,002 |
| efeito 9010 `templar_fury_eyes` | 433 Righteous Fury | pendente | `change` 0,114, `fade_last` 0,98, `noise` 51,146, `phases` 24, `tail_dither` 0,006 |
| efeito 9011 `necromancer_calcify` | 388 Calcify | pendente | `change` 0,086, `dither` 0,002, `fade_last` 0,986, `noise` 52,797, `phases` 24, `tail_dither` 0,005 |
| efeito 9013 `necromancer_enfeeble` | 371 Enfeeble | pendente | `change` 0,335, `dither` 0,002, `fade_last` 0,91, `phases` 24, `tail_dither` 0,002 |
| míssil 269 `ranger_black_bolt` | 296 Execution Bolt | pendente | noroeste: `art_h` 42, `art_w` 42, `dither` 0,04, `semi_share` 0,338; nordeste, sudoeste: `art_h` 42, `art_w` 42, `dither` 0,009, `semi_share` 0,33; sudeste: `art_h` 42, `art_w` 42, `dither` 0,04, `semi_share` 0,31 |
| míssil 277 `mystic_conv_fire` | 322 Elemental Convergence | pendente | noroeste: `art_h` 33, `art_w` 35, `colour_density` 0,02, `dither` 0,003, `semi_share` 0,232; nordeste: `art_h` 36, `art_w` 35, `colour_density` 0,02, `semi_share` 0,233; sudeste: `art_h` 35, `art_w` 33, `colour_density` 0,02, `semi_share` 0,224; sudoeste: `art_h` 36, `art_w` 36, `colour_density` 0,02, `semi_share` 0,238 |
| míssil 279 `mystic_meteor_shot` | 323 Cataclysm Rain | pendente | noroeste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `noise` 15,782, `rim_dark` 0,269, `semi_share` 0,49; norte: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `noise` 16,385, `rim_dark` 0,269, `semi_share` 0,49; nordeste, sudoeste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `rim_dark` 0,343, `semi_share` 0,481; leste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `rim_dark` 0,343, `semi_share` 0,483; sudeste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `noise` 16,044, `rim_dark` 0,303, `semi_share` 0,487; sul: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `rim_dark` 0,361, `semi_share` 0,479; oeste: `art_h` 33, `art_w` 36, `colour_density` 0,018, `dither` 0,006, `noise` 16,583, `rim_dark` 0,269, `semi_share` 0,49 |
| míssil 283 `mystic_conv_ice` | 322 Elemental Convergence | pendente | noroeste: `art_h` 33, `art_w` 35, `colour_density` 0,026, `dither` 0,003, `semi_share` 0,308; nordeste: `art_h` 35, `art_w` 33, `colour_density` 0,025, `semi_share` 0,309; sudeste: `art_h` 33, `art_w` 34, `colour_density` 0,026, `semi_share` 0,288; sudoeste: `art_h` 34, `art_w` 33, `colour_density` 0,025, `dither` 0,003, `semi_share` 0,306 |
| míssil 294 `ranger_heavy_bolt` | 292 Bolt Through, 293 Mark Detonation | pendente | noroeste: `art_h` 41, `art_w` 40, `dither` 0,021, `semi_share` 0,238; norte: `art_h` 55, `art_w` 13, `dither` 0,007, `semi_share` 0,229; sudoeste: `art_h` 39, `art_w` 39, `dither` 0,006, `semi_share` 0,219; oeste: `art_h` 13, `art_w` 55, `dither` 0,007, `semi_share` 0,223 |
| míssil 299 `necromancer_bone_throw` | 382 Skeletal Volley | aceita pelo dono, par de troca do 308 | noroeste: `art_w` 32, `colour_density` 0,025, `dither` 0,007, `semi_share` 0,036; sul: `art_h` 35, `colour_density` 0,023, `dither` 0,011, `semi_share` 0,074 |
| míssil 301 `ranger_sunray` | 284 Dawn Ricochet | pendente | noroeste: `art_h` 41, `art_w` 40, `colour_density` 0,018, `noise` 50,603, `semi_share` 0,295; norte: `art_h` 46, `colour_density` 0,018, `noise` 51,073, `semi_share` 0,25; nordeste: `art_h` 43, `art_w` 41, `colour_density` 0,018, `semi_share` 0,265; leste: `art_w` 42, `colour_density` 0,018, `noise` 52,195, `semi_share` 0,27; sudeste: `art_h` 41, `art_w` 39, `colour_density` 0,019, `semi_share` 0,298; sul: `art_h` 44, `colour_density` 0,018, `dither` 0,003, `semi_share` 0,259; sudoeste: `art_h` 43, `art_w` 41, `colour_density` 0,018, `semi_share` 0,272; oeste: `art_w` 44, `colour_density` 0,018, `noise` 51,871, `semi_share` 0,273 |
| míssil 304 `templar_spear` | 420 Hallowed Spear | pendente | noroeste: `art_h` 42, `art_w` 42, `colour_density` 0,017, `rim_dark` 0,347, `semi_share` 0,363; norte: `art_h` 32, `art_w` 15, `colour_density` 0,024, `rim_dark` 0,233, `semi_share` 0,301; nordeste: `art_h` 42, `art_w` 42, `colour_density` 0,017, `rim_dark` 0,296, `semi_share` 0,361; leste: `art_h` 15, `art_w` 32, `colour_density` 0,024, `rim_dark` 0,281, `semi_share` 0,307; sudeste: `art_h` 42, `art_w` 42, `colour_density` 0,017, `rim_dark` 0,312, `semi_share` 0,351; sul: `art_h` 32, `art_w` 15, `colour_density` 0,024, `rim_dark` 0,281, `semi_share` 0,296; sudoeste: `art_h` 42, `art_w` 42, `colour_density` 0,017, `rim_dark` 0,316, `semi_share` 0,343; oeste: `art_h` 15, `art_w` 32, `colour_density` 0,024, `rim_dark` 0,322, `semi_share` 0,301 |
| míssil 308 `necromancer_bone_throw` | 382 Skeletal Volley | pendente, par de troca do 299 | noroeste, norte, oeste: `art_w` 34, `colour_density` 0,024, `rim_dark` 0,143, `semi_share` 0,478; nordeste, leste, sudoeste: `art_w` 34, `colour_density` 0,024, `rim_dark` 0,153, `semi_share` 0,474; sudeste: `art_w` 34, `colour_density` 0,022, `rim_dark` 0,141, `semi_share` 0,471; sul: `art_w` 34, `colour_density` 0,024, `rim_dark` 0,245, `semi_share` 0,464 |
| míssil 330 `warrior_shield` | 268 Colossus Rebound | em avaliação | leste: `art_w` 37, `colour_density` 0,016, `dither` 0,016, `semi_share` 0,013; sul: `art_h` 39, `colour_density` 0,021, `dither` 0,012, `semi_share` 0,012; oeste: `art_w` 37, `colour_density` 0,026, `dither` 0,005, `semi_share` 0,034 |
| míssil 333 `warrior_anvil` | 265 Anvil Toss | pendente, par de troca do 338 | noroeste: `art_w` 33, `colour_density` 0,024, `rim_dark` 0,278, `semi_share` 0,578; norte: `art_h` 32, `art_w` 33, `colour_density` 0,024, `rim_dark` 0,204, `semi_share` 0,578; nordeste: `art_w` 33, `colour_density` 0,024, `rim_dark` 0,333, `semi_share` 0,57; leste: `art_h` 32, `art_w` 33, `colour_density` 0,024, `rim_dark` 0,258, `semi_share` 0,568; sudeste: `art_w` 33, `colour_density` 0,022, `rim_dark` 0,126, `semi_share` 0,606; sul: `art_w` 33, `colour_density` 0,024, `rim_dark` 0,247, `semi_share` 0,576; sudoeste: `art_w` 33, `colour_density` 0,024, `rim_dark` 0,269, `semi_share` 0,564; oeste: `art_h` 32, `art_w` 33, `colour_density` 0,022, `rim_dark` 0,204, `semi_share` 0,587 |
| míssil 338 `warrior_anvil` | 265 Anvil Toss | aceita pelo dono, par de troca do 333 | noroeste: `art_h` 33, `art_w` 33, `colour_density` 0,02, `noise` 16,444, `rim_dark` 0,208, `semi_share` 0,557; norte: `art_h` 32, `art_w` 33, `colour_density` 0,02, `noise` 15,922, `rim_dark` 0,215, `semi_share` 0,544; nordeste: `art_w` 40, `colour_density` 0,02, `noise` 15,098, `rim_dark` 0,292, `semi_share` 0,55; leste: `art_w` 38, `colour_density` 0,019, `noise` 13,84, `rim_dark` 0,305, `semi_share` 0,504; sudeste: `art_h` 38, `art_w` 33, `colour_density` 0,017, `noise` 12,784, `rim_dark` 0,262, `semi_share` 0,441; sul: `art_h` 36, `art_w` 33, `colour_density` 0,019, `noise` 15,069, `rim_dark` 0,381, `semi_share` 0,413; sudoeste: `art_w` 36, `colour_density` 0,019, `rim_dark` 0,385, `semi_share` 0,484; oeste: `art_w` 34, `colour_density` 0,02, `rim_dark` 0,33, `semi_share` 0,505 |
| míssil 339 `ranger_shock_bolt` | 295 Crossfire | em avaliação | leste: `art_h` 7, `art_w` 33, `noise` 80,93, `semi_share` 0,058 |
| míssil 353 `thief_dart` | 337 Venom Dart | em avaliação | oeste: `art_h` 13, `art_w` 32, `noise` 51,223, `semi_share` 0,022 |
<!-- new_spell_craft.py: fim da lista -->

### Por que cada uma sai da faixa

Cada figura foi olhada quadro a quadro. Nenhuma medida foi afrouxada.

| Figura | O que se vê |
|---|---|
| efeito 7503 | Pétalas rosadas caindo soltas. Os pixels soltos que a medida acusa são as próprias pétalas. |
| efeito 7522 | Anel solar fino com penas em órbita. Linhas claras e finas dão muito contraste com poucas cores. |
| efeito 7536 | Orbe roxo-escuro que puxa estilhaços. O miolo é uma massa escura grande: poucas cores e pouca mudança, só a borda se move. |
| efeito 7626 | Descarga que se parte em arcos soltos. Raio salta de um quadro ao outro e tem poucas cores muito contrastadas. A malha do fim são as faíscas. |
| efeito 8478 | Roda espiritual azul-esverdeada que gira devagar. É aura em laço: não pode sumir no fim. |
| efeito 8486 | Roda verde com cipós e flores. Gira devagar de propósito e fica acesa como aura. |
| efeito 8761 | Costelas fecham em volta de um anel verde. São 20 quadros, por isso `phases`. No fim ela some quase toda. |
| efeito 8998 | Corrente violeta até um disco de runas. A malha é pouca e fica no brilho em volta das runas. |
| efeito 9006 | Armadura de vento com lâminas em volta. O corpo fica firme e só as lâminas giram. |
| efeito 9007 | Corrente de caveiras presa a um anel de ossos. A corrente fica parada enquanto prende o alvo. O ruído vem dos elos miúdos. |
| efeito 9009 | Corrente dourada presa a um selo de oito lados. O brilho que corre nos elos explica o ruído. |
| efeito 9010 | Manoplas e ombreiras douradas sobre um anel. A armadura quase não se mexe, só brilha. O metal claro no escuro sobe o ruído. |
| efeito 9011 | Armadura cor de osso. É a mais parada da lista, e isso combina com um corpo que endurece. |
| efeito 9013 | Corrente preta e rosa ligada a um disco escuro. O `fade_last` passa do teto por 0,006, porque a corrente segue no alvo. |
| míssil 269 | Virote longo azul-escuro de ponta dourada. Passa de um tile porque é comprido, e o translúcido é o rastro. A ponta lê bem. |
| míssil 277 | Cometa de fogo com fagulhas. O halo translúcido aumenta a caixa em poucos pixels. |
| míssil 279 | Bola de fogo com cauda e uma sombra separada no chão. A sombra é lisa, translúcida e sem contorno: ela puxa quase todas as medidas. |
| míssil 283 | Par gelado do cometa de fogo. O halo azul é mais largo, daí a parte translúcida maior. |
| míssil 294 | Dardo pesado de ponta verde. O corpo é sólido; só a cauda é translúcida. O tamanho combina com um tiro que atravessa. |
| míssil 299 | Crânios e ossos claros voando juntos, com brilho verde. Lê como saraivada de ossos. Reprova só a noroeste e ao sul, por pouco: o bando se espalha além da faixa e a parte translúcida é pequena. |
| míssil 301 | Cometa dourado com brilho em estrela. O ruído passa do teto por pouco, no contraste entre a estrela e a cauda. |
| míssil 304 | Lança de luz branca e dourada. É feita de luz, por isso não tem contorno escuro nem corpo todo sólido. |
| míssil 308 | Sai com o #855, por decisão do dono. Parece uma bola marrom, não um osso. |
| míssil 330 | Escudo redondo de aço com borda serrilhada. A faísca na frente e as lascas escuras atrás esticam a caixa quando o tiro é reto. |
| míssil 333 | Sai com o #855, por decisão do dono. Parece uma estrela de aço de quatro pontas, não uma bigorna. |
| míssil 338 | Pedregulho marrom que gira, com lascas em volta. A sombra separada no chão e o halo translúcido em volta da pedra aumentam a caixa e enfraquecem cor, ruído e contorno, nas oito direções. |
| míssil 339 | Flecha fina branca e azul com fios elétricos soltos na cauda. Na horizontal é uma linha de 7 px de altura, e o branco ao lado do contorno escuro dá o ruído. |
| míssil 353 | Haste verde e fina de pontas rosadas, com uma folha que se solta. Na horizontal fica comprida e baixa. O ruído passa do teto por cerca de 1 ponto. |

### Os três mísseis em avaliação

Os três foram olhados em tamanho de jogo, nas direções que reprovam, ao lado de um míssil original parecido.

- **O desenho não tem defeito que o jogador perceba.** Nada cortado na borda, nenhuma direção trocada, a mesma figura nas oito direções. O que sai da faixa é o comprimento de um tiro reto e alguns pixels de faísca.
- **A posição tem.** A arte dos três é 3x3 com a figura no tile do meio. Ela aparece cerca de um tile acima e à esquerda da linha de tiro, em todas as direções.
- **A correção da posição não pede par novo.** É somar um tile à direita e um abaixo nas duas pontas do tiro. O #855 faz isso para o 299, só para o cliente que desenha a arte. Falta estender aos outros mísseis 3x3, entre eles estes três.
- Essa correção não muda as medidas. Aceitar os três como exceção ou trocar de figura é escolha do dono.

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

- **Efeitos genéricos.** Acertos, brilhos e outros apoios que o conteúdo antigo também usa continuam em HD em parte das magias novas.
- **A figura própria** de cada magia nova é tratada no PR [#856](https://github.com/lucas1089/cinders-of-chaos/pull/856). Sem ele na `main`, parte delas ainda é trocada por outra com HD ligado.

A lista fechada e testada dos efeitos que seguem em HD fica no #856, não aqui.

Os efeitos genéricos se resolvem no próximo par de sprites que for montado por outro motivo. Não se monta um par só por causa disso.
Foi uma escolha da coordenação do projeto. O dono pode mudar depois.
