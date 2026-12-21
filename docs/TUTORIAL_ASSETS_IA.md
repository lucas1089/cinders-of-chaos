# Tutorial: gerar assets, efeitos e missiles com o Gemini ou o ChatGPT

Método da comunidade (Discord, canal tutoriais, 2026-12-20), escrito em passos. Ele vale para itens, sets, cenário,
paredes, pisos com bordas, efeitos e missiles. No fim de cada passo está o que conferir antes de seguir.

Ferramentas do repositório citadas aqui: `client/tools/sprites/` (`gemini_redraw.py`, `pixel_grid.py`, `sheet_cut.py`,
`idle_loop.py`, `craft_check.py`, `style_check.py`). Guias completos: docs/SPRITE_STYLE.md, docs/SPRITE_CRAFT.md,
docs/SPRITE_FORGE.md.

## 0. Regra das fontes: leia antes

- Só vai para o Gemini ou o ChatGPT arte **nossa**: desenhada por nós, gerada pelos nossos scripts ou do dono.
- Arte comprada, de pack, de doadores, da biblioteca do dono ou de outros jogos **nunca** vai para um gerador ou site.
  Use essa arte só para olhar e escolher. Descreva em palavras o que você gosta nela.
- O prompt é escrito por nós. Guarde cada prompt num csv de palavras ao lado da arte.
- Dentro do repositório, `gemini_redraw.py send` confere isso por código: ele recusa uma referência que não esteja nas
  pastas de arte nossa (`OWN_ART`) ou que tenha mudado desde o commit.
- Toda arte que entra no jogo ganha uma linha em docs/CREDITS.md (linha "Google Gemini image model" ou a do gerador usado).

## 1. Monte a pasta de referências

Escolha os sprites que servem de guia de estilo: pisos, árvores, flores, baús, armas. Separe uma pasta por tipo:

```
effects/        efeitos de magia e de golpe
missiles/       projéteis
paredes/        paredes
pisos/          pisos sem borda
piso + borda/   um piso e as peças da borda dele
sets + backpack/ equipamento e mochilas
others/         o resto
Esmeralda/      uma pasta por tema que você vai gerar
```

Se não quiser separar à mão, peça à IA para listar e exportar do `.dat` do par de sprites só os itens do tipo que você
quer. Exporte só arte nossa (regra 0).

**Confira:** cada pasta tem de 3 a 9 exemplos do mesmo tipo, no mesmo ângulo.

## 2. Abra um projeto no Gemini ou no ChatGPT

1. Crie um projeto e suba a pasta de referências como arquivos do projeto.
2. Peça para ele analisar os sprites que você quer criar: tamanho em pixels, contorno, sombra, paleta, de onde vem a luz.
3. Diga logo o que quer: estático ou animado, e a vista. No nosso jogo é sempre **perspectiva 45 graus**, nunca top-down.

**Confira:** a resposta da análise fala em pixels de 32 ou 64, contorno preto, luz em cima à esquerda e vista oblíqua.
Se falar em arte suave ou em 3D, corrija antes de gerar.

## 3. Sets de equipamento

Peça um atlas 3x3: nove ícones, um por célula. Prompt usado no tutorial:

> Create one square pixel art RPG equipment atlas, EXACT 3x3 equally spaced grid of nine isolated icons, no grid lines.
> Transparent background. Use the reference as style guide: old school tiny 32x32 pixel sprites, bold black one pixel
> contours, sharp chunky square pixel clusters, bright white specular pixels, strong dark shadows, no antialiasing, no
> soft effects. Original matching emerald dragon knight set in deep emerald green enamel, antique gold trim, luminous
> mint gemstones and blackened steel. Row 1: closed horned knight helmet, ornate chestplate with pauldrons, armored
> leggings. Row 2: pair of boots, kite shield, leather backpack with green flap. Row 3: diagonal emerald sword hilt
> bottom left blade tip upper right, gold ring emerald gemstone, gold necklace with emerald drop. Slightly elevated 45
> degree RPG inventory view. Each object fully inside its own square with 10 percent margins, no shadows outside
> objects, no text.

Acrescente o tamanho em pixels e o realce (seção 11): "every icon is drawn on a 32 x 32 pixel grid and is at most
30 pixels wide and 30 pixels tall", "a few bright highlight pixels on the lit upper left side".

Para outro tema, troque só a frase do tema e as cores. Exemplos do tutorial: Forja, Gelo, Egito.
Para a versão animada, gere o estático primeiro e anime por código (passo 9).

**Confira:** nove peças, nenhuma cortada, a espada na diagonal, nada de texto.

## 4. Cenário: objetos do mapa

Prompt usado no tutorial, tema Esmeralda:

> Create a square transparent pixel-art sprite sheet, strict 3x3 evenly spaced grid, nine independent objects with
> generous empty margins inside equal square cells. No text, ground, shadow, lines or frames. Reference is a style
> guide for classic 32-64 pixel RPG map objects, oblique 45 degree view from above with front aligned horizontally and
> depth going up-left, crisp black pixel outlines, dark high contrast clustered shading, light upper left. Emerald
> dragon temple theme with gold trim, green jewels and dark stone. Row one: wooden treasure chest with emerald clasp,
> squat round stone brazier with green flame, upright carved obelisk with glowing green runes. Row two: golden statue of
> seated winged dragon on square plinth, large lush emerald oak with twisted roots, large cluster of mint emerald
> crystals. Row three: round golden altar with floating green orb, ancient stone arch portal with swirling emerald
> vortex, wooden supply crate with gilded corners and green straps. Precisely one sprite centered per cell.

O ponto que mais importa: **"front aligned horizontally and depth going up-left"**. É o ângulo do nosso mapa.
Objetos grandes, como a árvore e o portal, ocupam 2x2 tiles de 32 px; o resto cabe em 1 tile.

**Confira:** a frente de cada objeto está reta, a profundidade sobe para a esquerda, não há chão desenhado embaixo.

## 5. Paredes

Mande junto a pasta `paredes/`. Peça as peças que o editor usa: parede norte, parede oeste, canto e poste, nas duas
direções da vista.

> Create a square transparent pixel-art sprite sheet, strict 2x4 grid of wall pieces for a 32 pixel tile RPG map,
> oblique 45 degree view, front aligned horizontally and depth going up-left, light upper left. Reference is the style
> guide: same wall thickness, same height, crisp black outlines, clustered shading, no antialiasing. Theme: emerald
> temple, dark green glazed bricks with thin gold mortar lines. Row 1: straight wall running left to right, straight
> wall running top to bottom. Row 2: corner piece, short post. Row 3 and 4: the same four pieces broken and cracked.
> Every piece ends exactly where the next one starts. No floor, no text, no shadow outside the wall.

**Confira:** a espessura e a altura batem com a referência. Recorte com `sheet_cut.py walls SHEET.png PASTA`. Depois `sheet_cut.py room PASTA QUARTO.png`
monta as quatro peças como um cômodo fechado, para ver se emendam.

## 6. Pisos

Pisos são vistos de cima e precisam emendar sem costura.

> Create a square pixel-art sheet, strict 4x5 grid of seamless 32x32 floor tiles, flat top view, light upper left.
> Reference is the style guide. Theme: emerald temple floor, green stone slabs with gold inlay, one rune slab, one
> cracked slab. Every tile tiles with itself and with the others in the same row. No border, no text, no perspective.

**Confira:** monte 3x3 do mesmo tile; não pode aparecer linha nem degrau de cor na emenda.

## 7. Pisos com bordas

O nosso gerador de áreas usa **12 peças de borda** por piso: 4 lados, 4 cantos de fora, 4 cantos de dentro.
Mande junto a pasta `piso + borda/`, com um piso nosso e as 12 peças dele.

> Create a pixel-art sheet with one seamless 32x32 ground tile and its 12 border pieces for a 32 pixel tile RPG map,
> flat top view, light upper left. Reference shows the exact shapes: keep the same 12 shapes and only change the
> material. Theme: emerald moss. Pieces on transparent background, the irregular edge breaks into small clusters, no
> straight cut. No text, no grid lines.

**Confira:** a borda tem o recorte irregular da referência, não uma linha reta; cada peça encosta no piso sem degrau.
Depois do recorte, `craft_check.py check --kind border` mede contra a nossa barra de qualidade.

## 8. Efeitos e missiles

Efeitos e missiles são **animados** e transparentes. A IA desenha os quadros numa folha; o código monta a animação.

### Efeitos

> Create a pixel-art animation sheet, strict 4x2 grid, eight frames of one spell effect played left to right, top row
> first, on flat magenta #FF00FF. Effect fits a 64x64 area centred on a 32 pixel tile, oblique 45 degree RPG view.
> Reference is the style guide: crisp pixels, no antialiasing, no soft glow, light core with darker clustered edges.
> Effect: emerald poison burst, a small green spark grows into a ring of toxic bubbles and fades to nothing. Frame 1 and
> frame 8 almost empty. No text, no ground, no character.

### Missiles

Um missile precisa de 8 direções. Peça a direção para a direita e a diagonal; as outras saem por rotação no código.

> Create a pixel-art sheet, strict 4x2 grid on flat magenta #FF00FF. Row 1: four frames of an emerald magic bolt flying
> to the right. Row 2: the same four frames flying up-right on the diagonal. Each frame fits a 32x32 tile, crisp
> pixels, no antialiasing, a bright head and a short trail of 3 to 5 pixels behind it. No text, no background object.

**Confira:**
- só três níveis de transparência: 0, 144 ou 255; nada de brilho borrado;
- o primeiro e o último quadro de um efeito quase vazios, para não piscar;
- o loop de um missile fecha: o quadro 4 emenda no quadro 1;
- 100 ms por quadro, ou 83 ms para algo rápido.

## 9. Recorte, limpeza e animação por código

A IA entrega uma imagem de 2048 px. Cada pixel de arte vira um bloco de 5 a 7 px, e cada objeto tem um bloco próprio,
quase nunca um número inteiro. Passe sempre por estes passos:

1. **Recorte e volte para um pixel por pixel, peça por peça:**
   `python3 -I client/tools/sprites/ai_sheet_cells.py RESPOSTA.png PASTA --names bau,braseiro,obelisco,... --report PASTA/relatorio.json`
   Ele corta a grade 3x3, acha o bloco de cada peça, tira o fundo magenta e a franja rosa, deixa a transparência dura,
   reduz a paleta e põe cada peça na tela do jogo. Uma peça de 1 tile fica centrada embaixo; uma de 2x2 fica no canto de
   baixo à direita, que é como o client desenha.
   Para uma imagem que já tem um bloco inteiro, como um sprite ampliado 4x, `pixel_grid.py clean` serve.
   Paredes num conjunto 2x2: `sheet_cut.py walls`.
2. **Olhe cada peça no tamanho do jogo** ao lado de uma peça nossa. Uma peça que ficou do tamanho errado volta para o
   prompt com o tamanho pedido em tiles.
3. **Anime por código o que for estático:** brilho de gemas, chama, faíscas, gelo.
   `python3 -I client/tools/sprites/idle_loop.py make PECA.png SAIDA.png --element earth --layer pulse --layer motes`
   Use `idle_loop.py effects` para ver os efeitos e os elementos. Depois `idle_loop.py check` confere a tira.
4. **Confira a qualidade:**
   `python3 -I client/tools/sprites/craft_check.py check --kind item PECA.png` e
   `python3 -I client/tools/sprites/style_check.py check --theme TEMA PECA.png`.
   Tipos do `--kind`: `craft_check.py kinds` lista todos, como `ground`, `border`, `wall`, `decor_large`, `item`.
   Corrija o que eles apontarem antes de importar.

Para redesenhar um sprite nosso que já existe, com a mesma pose e o mesmo tamanho, use o fluxo completo do
`gemini_redraw.py` (`ref`, `send`, `cut`, `check`): CLAUDE.md "Redraws with Gemini" e docs/SPRITE_NB3.md.

## 10. Erros comuns

| Problema | Causa | Correção |
|---|---|---|
| Objeto visto de frente | o prompt não fixou o ângulo | repita "front aligned horizontally and depth going up-left" |
| Arte borrada, com degradê | a IA suavizou | "no antialiasing, no soft effects", depois `ai_sheet_cells.py` |
| Franja rosa nas bordas | sobra do fundo magenta | `ai_sheet_cells.py` tira; confira os galhos e as pontas finas |
| Cada objeto num tamanho | a IA escolhe a escala de cada um | normal; `ai_sheet_cells.py` acha o bloco de cada peça |
| Peças de tamanhos diferentes | a grade não foi fixada | "EXACT 3x3 equally spaced grid", "10 percent margins" |
| Texto ou números na imagem | a IA rotulou as células | "no text" no fim do prompt |
| Sombra ou chão embaixo do objeto | a IA pôs uma base | "No ground, no shadow outside objects" |
| Borda reta no piso | a referência não foi seguida | mande as 12 peças nossas e peça "keep the same 12 shapes" |
| Efeito pisca no fim | o último quadro está cheio | "frame 8 almost empty" |

## 11. Teste do tutorial (2026-12-21)

Dois testes com o Gemini (modelo `gemini-nano-banana-3`). Arquivos em
`client/tools/sprites/art_import/nb3_tests/`: prompt, referência, resposta, peças, relatório do corte e prévia.

### Teste A: cenário (passo 4), pasta `tutorial_cenario/`

- Referência: os nossos dois baús de 32 px de `art_import/chest_looks/ref/`.
- Prompt: o do passo 4 com o tema brasa da cripta e o fundo magenta.
- Resposta: nove peças certas, no ângulo oblíquo, contorno escuro, acento laranja nas bordas.
- Blocos achados: baú 5,35 px; os outros oito de 6,8 a 6,95 px. Cada objeto vem numa escala própria.
  Por isso `pixel_grid.py` leu escala 1 e `sheet_cut.py pack` não achou a grade. O `ai_sheet_cells.py` nasceu daqui.
- Tamanhos: baú e braseiro em 1 tile, o resto em 2x2. A árvore tem 42 x 48 px, o portal 44 x 44 px.
- `craft_check.py`: 9 de 9 passam. Avisos sem reprovar: altar sem desvio de matiz, árvore sem realce claro,
  cristais com poucas tonalidades.

### Teste B: set de equipamento (passo 3), pasta `tutorial_set/`

- Referência: o nosso set Cinderwrought de `gear_sets/cinderwrought.png`, nove ícones de 32 px. A pasta
  `gear_sets` entrou no `OWN_ART` de `gemini_redraw.py`: é arte do dono feita para nós.
- Tema pedido: cavaleiro do vazio, aço azul-marinho, couro carvão, um acento violeta.
- Tentativa 1 (`prompt_1.txt`): ícones de 29 a 44 px. Grandes demais para um slot de 32 px.
- Tentativa 2 (`prompt.txt`): o prompt pede o tamanho em pixels. Ícones de 20 a 28 px, cabem em 32.
- O corte apagava o violeta junto com a franja do magenta. A regra agora é por matiz: só sai a cor
  entre 292 e 335 graus. O teste `ai_sheet_cells_test.py` cobre o caso.
- `craft_check.py --kind item`: 9 de 9 passam. Aviso em todos: falta um realce claro (`luma_p95`).

### O que aprendemos

- Peça o tamanho em pixels no prompt. Frase que funcionou:
  "every icon is drawn on a 32 x 32 pixel grid and is at most 30 pixels wide and 30 pixels tall".
- Peça um realce: "a few bright highlight pixels on the lit upper left side". Sem isso o tema escuro fica sem brilho.
- Use sempre `ai_sheet_cells.py` para cortar. Ele acha o bloco de cada célula sozinho.
- Nada disso entrou no jogo. Para entrar: importar com as ferramentas do par e pôr uma linha em docs/CREDITS.md.
