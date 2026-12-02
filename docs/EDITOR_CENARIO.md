# Editor de mapa: painel de cenário, paletas rápidas, grupos e cartões da paleta, carimbos (O824, O825, O836, O838)

Guia curto para o dono. Detalhes técnicos: mapeditor/README.md, seções "Scenario panel, quick palettes and select
same (O824)", "Palette groups and item cards (O825)" e "Usage palettes, theme palettes, stamps and scatter
(O836)".

Estas funções chegam na próxima versão do editor que o CI do Windows compilar (patches 0015 a 0027).

## Painel de cenário

1. Abra o mapa. Menu Tools > Scenario Panel... (atalho Ctrl+Shift+E).
2. Escolha a área:
   - Selecione uma área no mapa. O cenário usa a forma da seleção, no andar atual.
   - Sem seleção, o painel usa o tamanho escolhido (20 a 120) em volta do cursor.
3. Escreva o que a área é, em português ou inglês:
   - caverna, floresta, deserto, pântano, lava, neve, grama, estrada, caminho, rio, água, ruínas, montanha, praia;
   - em inglês: cave, forest, desert, swamp, mire, snow, grass, plains, road, path, river, water, ruins, mountain, beach.
4. Junte conceitos com "com", "e", "with", "and" ou vírgula. O primeiro é o chão base. Os outros viram manchas ou
   caminhos. Exemplos:
   - "caverna com floresta": chão de caverna com manchas de grama e árvores.
   - "deserto com cavernas": areia com manchas de chão de caverna.
   - "grama, rio, estrada": grama com um rio e uma estrada sinuosos.
5. Clique em Generate in area. A área aparece em cerca de um segundo, com bordas automáticas.
6. Não gostou? Ctrl+Z (ou o botão Undo) desfaz tudo de uma vez. Clique em New variation para outra versão.

Outras opções do painel:

- Variation #N: o número da variação. As mesmas palavras, tamanho e número dão sempre a mesma área.
- Floors 1-3: também gera os andares de baixo, com chão de caverna ou terra.
- Decoration %: mais ou menos árvores, arbustos e pedras. 0 não põe decoração.
- Preview: mostra uma imagem pequena antes de aplicar. Show on map mostra a área no mapa sem gravar.
  Apply grava. Clear apaga a prévia.
- Animate creation: a área surge em ondas a partir do centro, com brilho nos tiles. Desligado, o resultado é o
  mesmo, sem animação.
- Organic edge: borda irregular quando não há seleção.
- Presets: salve palavras, tamanho, variação e andares com um nome. Escolha depois no menu Presets.
- O log mostra o que foi gravado, por exemplo "cave: 438 SQMs" e "Done, 2/2 concepts applied".

## Aprender do mapa

O painel aprende o estilo de uma área que você já pintou e usa como preset para áreas novas.

1. Selecione no mapa uma área pintada, com pelo menos 25 tiles com chão.
2. No painel de cenário, escreva um nome no campo "Preset name", por exemplo "Minha Caverna".
3. Clique em "Learn from Map (Aprender do mapa)". Também está em Tools e no botão direito do mapa.
4. O painel guarda só proporções: quanto de cada chão, quais decorações e com que densidade, quais paredes.
   Nenhum tile é copiado. A área nova sai sempre diferente da original.
5. Aparece um preset com o nome. A palavra do prompt é o nome sem espaços nem acentos ("minhacaverna").
   Ela funciona como as outras palavras: "minhacaverna com estrada".
6. O chão principal vira o chão base. Outro chão com 5% ou mais vira manchas. As paredes ficam só anotadas:
   o gerador não põe paredes.
7. Apagar o preset apaga o perfil aprendido. Um nome que já é palavra do painel ("caverna") é recusado.

## Auto-completar e auto-organizar a seleção

No botão direito do mapa e no menu Tools:

- "Auto-complete Selection (Auto-completar seleção)": preenche os tiles vazios da seleção com o chão que mais
  aparece nela, com variações e bordas. Vazio é um tile selecionado sem chão ou um buraco dentro da área. A área é o
  retângulo que você arrastou, quando todos os tiles dele estão selecionados. Senão, são os buracos cercados pela
  seleção. Tiles de casa ficam como estão.
- "Auto-organize Selection (Auto-organizar seleção)": arruma cada tile da seleção. Fica um chão só, embaixo. Itens
  repetidos iguais (mesmo id e quantidade, sem action id, texto ou outro atributo) saem. Bordas e paredes ficam na
  ordem do editor, os outros itens na ordem que tinham. Depois as bordas são refeitas.

Cada um é um só Ctrl+Z. O aviso embaixo diz quantos tiles mudaram.

## Pincel orgânico

Embaixo dos tamanhos do pincel, marque "Organic shape". Um clique pinta uma mancha de borda irregular do tamanho
do pincel, em vez de quadrado ou círculo. A borda automática funciona como sempre. Cada clique faz uma mancha nova.

## Selecionar iguais

1. Clique com o botão direito num tile.
2. Select Same:
   - Same Item in View: todos os tiles da tela com o mesmo item no topo.
   - Same Ground in View: todos com o mesmo chão.
   - Com uma área selecionada, a busca fica dentro da seleção ("in Selection").
   - "on Whole Floor": o andar inteiro. Para em 100.000 tiles e avisa.
3. Depois use Delete, Cut, Copy ou Replace Items como sempre.
4. Replace Same with Current Brush: troca todos os iguais pelo pincel atual, com bordas, num só Ctrl+Z.

Atalho: Edit > Select Same (Ctrl+Shift+A), com um tile selecionado.

## Outras opções do botão direito

- Erase Top Layer: tira o item de cima (nunca o chão) dos tiles selecionados ou do tile clicado.
- Borderize Selection: refaz as bordas da seleção (também Ctrl+B).
- Re-borderize Around: refaz as bordas em volta do tile clicado.
- Capture Brush: o pincel do tile clicado vira o pincel atual (conta-gotas).
- Copy Position: copia a coordenada (já existia).

## Paletas rápidas

Acima da grade da paleta:

- Recent: os últimos 18 pincéis usados. Clique para usar de novo. Clear limpa a lista.
- Save as group: salva a faixa Recent como um grupo com nome.
- Groups: os grupos salvos. Clique abre o grupo. Botão direito: renomear, adicionar os recentes ou apagar.
- Para um grupo com itens escolhidos: selecione vários itens na grade, botão direito, My Palettes > New palette.

Grupos e recentes ficam nas configurações do editor, nunca no mapa.

## Barra da paleta (O825)

Embaixo da faixa Recent, acima da grade de itens, há uma linha de botões. Ela aparece nas paletas de itens
(Terrain, Item, RAW, Collection, Door, Recent, Favorites, My Palettes). Não aparece na Doodad, Creature e House.

- Sort: ordem da paleta, por ID, por nome ou por tipo.
- Filtro de tipo: chãos, paredes, tapetes, mesas, decorações, portas ou itens soltos.
- Filtro de marca: andável, bloqueia passagem, fixo, bloqueia projéteis, pode pegar, empilhável, pendurável,
  girável, luz ou cor no minimapa.
- Group / Ungroup: junta os itens de cada pincel numa célula só.
- Cards: liga ou desliga o cartão do item.
- Reset: volta para a ordem da paleta, todos os tipos e qualquer marca.
- A busca (Search...) continua filtrando a grade enquanto você digita. Com texto na busca, nada é agrupado.

As escolhas ficam salvas nas configurações do editor. Group começa desligado e Cards ligado.

## Grupos na grade (O825)

1. Clique em Group na barra da paleta.
2. Cada pincel vira uma célula: um chão com as variações, as peças de uma parede, um tapete, uma mesa, os itens
   de uma decoração, uma porta e o outro estado dela.
3. Triângulo amarelo no canto de cima: a célula guarda um grupo ou variações.
   Bolinha amarela no canto: decoração com várias peças juntas (composta).
4. Clique na célula. Ela vira o pincel como antes e abre os membros embaixo. Clique num membro para usar aquele.
5. Botão direito na célula: "New Palette from Group" salva o grupo como paleta sua. "Copy Group Server IDs" copia
   os IDs.

## Cartão do item (O825)

Com Cards ligado, pare o mouse sobre uma célula. Um cartão escuro aparece ao lado:

- ícone, nome e o pincel;
- a linha do tipo, por exemplo "Carpet | SID 4398 / CID 4858" (SID é o ID do servidor, CID o do cliente);
- Properties: cor no minimapa com a amostra, "Rotates (2/8)" (posição no ciclo de giro), luz e velocidade do chão;
- Attributes: bolinhas coloridas (andável, bloqueia passagem, fixo, bloqueia projéteis, pode pegar, empilhável,
  pendurável, girável, luz);
- à direita, conforme o tipo: Variants (3 miniaturas e depois "N+", N a mais), Composite (as peças juntas),
  Wall Pieces (Pole, H, V, NW, NE, SW, SE, pontas, T e Cross), Carpet Layout (3 x 3: CNW N CNE / W center E /
  CSW S CSE), Table Pieces ou o outro estado da porta.

O cartão só mostra o que o editor lê dos arquivos. Decaimento ("Decays to") não aparece: o editor não lê esse dado.

## Selecionar o grupo inteiro no mapa (O825)

1. Botão direito num tile do mapa.
2. Select Same > Same Brush Group in View (ou in Selection, ou on Whole Floor).
3. O editor seleciona todo tile com um item do mesmo pincel: todas as peças da parede, o tapete, a decoração ou
   o chão com as variações.
4. Depois use Delete, Cut, Copy ou Replace Items. Replace Same não aceita um grupo, porque ele tem vários itens.

## Grupos por aparência e sprites duplicados (O838)

Roda no seu PC, com o par do cliente. Nada sai do PC: nenhuma imagem é gravada nem enviada.
Não precisa de versão nova do editor. O resultado é uma paleta que o editor já lê.

1. Precisa de Python 3 com numpy e Pillow (`pip install numpy pillow`) e de uma cópia do repositório.
2. Feche o editor de mapa.
3. Num terminal, na pasta do repositório, rode (troque os caminhos pelos seus):

   ```
   python -I mapeditor\tools\group_by_look.py C:\cliente\data\things\1098\Tibia.dat C:\cliente\data\things\1098\Tibia.spr C:\servidor\data\items\items.xml --otb C:\servidor\data\items\items.otb --out C:\grupos --editor-data C:\editor\data\1098 --lang pt
   ```

   - `Tibia.dat` e `Tibia.spr`: o par do cliente do jogo.
   - `items.xml` e `items.otb`: os da pasta do servidor (dão o nome e o id de servidor de cada item).
   - `--out`: uma pasta fora do repositório. O script recusa uma pasta dentro dele.
   - `--editor-data`: a pasta `data\1098` do editor. Sem ela o script só grava os relatórios.
   - Leva uns 3 minutos com o par inteiro.
4. Abra o editor. Paleta RAW: "Grupos por aparência" mostra os itens parecidos lado a lado, grupo após grupo, o
   maior primeiro. "Duplicados por aparência" mostra as cópias exatas e as quase iguais, em pares.
5. Os relatórios ficam em `--out`:
   - `look_groups.csv`: grupo, tamanho, id do cliente, id do servidor, nome.
   - `look_duplicates.csv`: pares iguais (`exact`) e quase iguais (`near`).
   - `look_duplicate_sprites.csv`: sprites com os mesmos pixels e os itens que as usam.
6. A atualização automática do editor troca o `tilesets.json`. Depois dela, rode o passo 3 de novo.

Ajustes, se os grupos ficarem largos ou estreitos demais: `--group-bits` (padrão 24; menor = grupos mais justos),
`--group-hist` (padrão 0.30), `--near-bits` (padrão 6, no máximo 7) e `--near-hist` (padrão 0.15).

## Paleta do que o mapa usa (O836)

Na barra de paletas rápidas, linha Usage:

1. From selection (Paleta da seleção): selecione uma área e clique. O editor conta os pincéis e itens da área.
2. From map (Paleta do mapa): o mesmo para o mapa inteiro. Um mapa com mais de 3.000.000 tiles é lido em saltos;
   a linha embaixo avisa.
3. Nasce um grupo novo em My Palettes, "Usage: selection" ou "Usage: map". Uma célula por pincel, o mais usado
   primeiro, até 64. As bordas que o editor põe sozinho ficam de fora.

## Usado junto com (O836)

Logo abaixo, a faixa "Used with" (Usado junto com) mostra até 12 pincéis que mais aparecem no mesmo tile ou ao
lado do pincel atual. O chão que está em todo lugar não ganha a frente: conta o quanto aparece acima do acaso.

- Clique numa miniatura para usar o pincel.
- Pare o mouse em cima para ver a parte dos tiles e quantas vezes acima do acaso.
- "Read map" lê o mapa sem criar grupo. Use de novo depois de editar muito.

## Paletas por tema (O836)

Na paleta Collections aparecem 22 paletas "Cinders theme":

- "area NOME": um tema do gerador de áreas (emberdeep, ossuary, vault e os outros). Primeiro os chãos, depois a
  decoração, obstáculos, luzes e móveis, o mais usado primeiro.
- "kit NOME": um kit de decoração do planejador (cave, crypt, forest, ice, lava, swamp e os outros).
- "area grounds": um chão de cada família do gerador.

Clique numa célula: o editor usa o pincel daquele item. As paletas vêm das tabelas do servidor e são atualizadas
a cada versão do editor.

## Carimbos (O836)

Um carimbo é um pedaço do mapa salvo, com variações. Linha Stamps (Carimbos) da barra de paletas rápidas:

1. Selecione os tiles no andar atual (até 32 x 32).
2. Marque "Keep the ground" (Guardar o chão) se o chão vai junto. As bordas sempre ficam de fora; o editor
   põe de novo.
3. Clique em "+ Selection". Nasce "Stamp 1".
4. Para outra variação: selecione outro pedaço, botão direito no carimbo, "Add Selection as Variant"
   (Adicionar seleção como variação). Até 16.
5. Botão direito > Weight: o peso de cada variação. Peso 3 sai três vezes mais que peso 1.
6. Botão direito > Random turn (Girar ao acaso) e Random mirror (Espelhar ao acaso).
7. Clique no carimbo para usar. Cada clique no mapa põe uma variação, sorteada pelo peso, centrada no tile.
   Ctrl+Z desfaz o carimbo inteiro.
8. Clique de novo no carimbo, ou escolha outro pincel, para parar.

O giro e o espelho só acontecem quando todos os itens da variação deixam. Um item com ciclo de giro de 2 ou 4
gira junto. Parede, porta, borda, tapete e mesa não giram: a variação fica como foi desenhada. Os carimbos ficam
nas configurações do editor, nunca no mapa.

## Pincel de espalhar (O836)

Embaixo do tamanho do pincel: "Scatter brush" (Pincel de espalhar), Density (Densidade) e Spacing (Espaçamento).

1. Ligue o Scatter brush.
2. Escolha um item ou uma decoração na paleta.
3. Arraste no mapa. Cada tile livre da área do pincel ganha um item com a chance da densidade. Nunca ficam dois
   mais perto que o espaçamento.
4. Ctrl+Z desfaz o traço inteiro.

Tile livre: tem chão e só bordas em cima. Um tile nunca recebe dois itens. Para espalhar vários itens juntos:
selecione as células na grade, botão direito, "Scatter these items" (Espalhar estes itens). Num grupo de My
Palettes, o botão direito do grupo tem a mesma opção. Chão, parede, tapete, mesa e porta pintam como antes.

## Ainda não feito

- Cartão e marcas na grade própria da paleta Doodad.
- Marcas criadas por você. O filtro de marca lê só as propriedades dos itens.
- "Itens parecidos" no cartão do item (O838). Hoje os parecidos ficam só na paleta e no relatório.
- Prévia do carimbo sob o cursor antes do clique.
- Carimbos de um computador em outro: eles ficam nas configurações de um editor só.

## Regras e ferramentas novas (O837)

Pedido do dono em 2026-12-02: construir as funções da pesquisa sobre outros editores. A lógica está pronta e testada
(patches 0040 a 0046). Ainda não há menu nem botão no editor: um próximo passo liga cada parte na tela. Detalhes
técnicos: mapeditor/README.md, seção "Rule cores (O837)".

O que vem, com os nomes que vão aparecer no editor:

- **Regras automáticas (Auto Rules).** Regras que você liga e desliga por grupo: borda de água com areia e
  juncos, tochas nas paredes a cada tantos tiles, flores na campina, beira de estrada, neve, caverna. Rodam na
  seleção ou depois de cada pincelada. As regras ficam num arquivo JSON (cinders_autorules.json) que você pode
  editar. A mesma semente dá sempre o mesmo resultado.
- **Preencher como a amostra (WFC).** Pinte uma área pequena do jeito que quer. Clique com o botão direito >
  "Aprender vizinhos da seleção". Depois selecione uma área vazia > "Preencher como a amostra". O editor enche a
  área seguindo quem fica ao lado de quem na amostra, sem copiar pedaços dela.
- **Mapa a partir de desenho de cores.** Desenhe um mapa em qualquer programa de pintura, com cores chapadas:
  verde para grama, amarelo para areia, cinza para estrada. File > Import > "Mapa a partir de desenho de cores".
  Cada cor vira o chão dela, com bordas automáticas. Cor que não está na tabela não vira nada: o editor avisa
  qual é. A tabela de cores é cinders_sketch.json.
- **Verificar erros do mapa.** As mesmas regras das auditorias do servidor (tiles e casas): tile sem chão, item
  repetido, borda solta, parede errada, porta, teleporte, telhado, casa sem porta. Cada erro vem com a correção
  sugerida, em português. Clique no erro para ir até o tile.
- **Mobiliar sala por tema.** Selecione uma sala com paredes e porta. Escolha o tema (cripta, câmara, caverna,
  floresta, gelo, lava, pântano, abismo, prefeitura), a densidade e a luz. O editor põe tapeçarias e tochas nas
  paredes, coisas nos cantos e junto às paredes e peças no meio com detalhes em volta. O caminho entre as portas
  fica livre e nada bloqueia a passagem.
- **Pincel de estrada.** Clique nos pontos por onde a estrada passa. O editor acha o caminho, contorna água e
  paredes, deixa a estrada reta onde dá, com largura 1 a 3, e põe as bordas.
- **Exportar plano de área.** Selecione uma região, marque as zonas (acampamento, caça, tesouro, chefe), as
  estradas e os rios. File > Export > "Exportar plano de área" grava um plano que o gerador de áreas do servidor
  aceita (server/tools/area_planner.py). O editor lista o que ajustou, por exemplo uma zona grande demais.
