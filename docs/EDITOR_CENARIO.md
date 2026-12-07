# Editor de mapa: painel de cenário, caça completa, paletas rápidas, grupos e cartões da paleta, carimbos, ferramentas de regras (O824, O825, O836, O838, O839, O845)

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
- Templates: salve palavras, tamanho, variação e andares com um nome (Save to Template). Escolha depois no menu Templates.
- O log mostra o que foi gravado, por exemplo "cave: 438 SQMs" e "Done, 2/2 concepts applied".

## Caça completa (O845)

Chega na próxima versão do editor que o CI compilar (patches 0052 e 0053).

1. Fique num andar com andar acima livre (o 7, por exemplo). Selecione a área ou use o tamanho em volta do cursor.
   Use 40 x 40 ou mais.
2. Escreva uma frase com "caça" (ou "hunt") e um tema. Exemplos:
   - "caça completa de montanha de dragão com gruta, nível 300"
   - "full hunt of ice mountain, twin, with ramps"
   - "caça de vulcão com cratera"
3. Temas: dragão, vulcão, gelo, deserto, floresta, cripta (mortos-vivos), pântano, orc.
4. Embaixo da frase, cada palavra mostra o que virou. Palavra em vermelho o painel não conhece.
5. Botões de receita: +ridge, +jagged, +flat plateau, +twin, +crater, +with ramps, +with stairs, +with cave, +dense,
   +with lake, +boss. Um clique põe ou tira a palavra.
6. Reformulate prompt reescreve a frase nas palavras do painel, sem internet.
7. Floors: 2 ou 3 andares de montanha. Generate in area cria tudo: montanha, topo, túneis de 3 SQM, escadas e
   spawns com nossos monstros. A animação mostra as fases: chão, montanha, túneis, escadas, spawns.
8. Menu de monstros: todos os nossos monstros com o nível. Busque pelo nome ou filtre por nível e marque os que
   quer. Os marcados entram na caça de qualquer tema. Sem nenhum marcado, o tema escolhe pelo nível.
9. A lista ao lado mostra os spawns e quantos monstros de cada. Ctrl+Z desfaz tudo de uma vez.
10. Save to Template guarda a frase, o tamanho, a variação, os andares e os monstros marcados.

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
(patches 0040 a 0046). Desde a O839 cada parte tem menu ou botão no editor (patches 0047 a 0051). O passo a
passo está em "Ferramentas de regras no editor (O839)", abaixo. Detalhes técnicos: mapeditor/README.md, seção
"Rule cores (O837)".

O que cada parte faz:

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

## Ferramentas de regras no editor (O839)

Chegam na próxima versão do editor que o CI do Windows compilar (patches 0047 a 0051). Os menus aparecem em inglês
com o português entre parênteses. Cada ferramenta que muda o mapa é um Ctrl+Z só. A linha da última ferramenta
aparece na barra de status, embaixo.

**Regras automáticas.**

1. Tools > "Auto rules while painting" (Regras automáticas ao pintar): liga e desliga. O editor lembra.
2. Com ela ligada, pinte normalmente. Ao soltar o mouse, as regras rodam na área do traço. Um Ctrl+Z desfaz o traço
   e o que as regras puseram. A borracha não roda regras.
3. Para rodar numa área pronta: selecione e use Tools > "Apply auto rules to selection" (Aplicar regras automáticas
   na seleção).
4. Tools > "Auto rule groups" (Grupos de regras automáticas): marque ou desmarque cada grupo. "Reload auto rules"
   lê de novo o arquivo cinders_autorules.json depois que você editar.

**Preencher pelo exemplo.**

1. Pinte uma área pequena do jeito que quer, com chão e decoração.
2. Selecione essa área. Tools > "Learn sample from selection" (Aprender amostra da seleção). As bordas ficam de
   fora; o editor põe de novo.
3. Apague os tiles que quer preencher. Só tiles vazios são preenchidos.
4. Selecione a área vazia, de preferência com um pouco do que está pintado em volta. Tools > "Fill selection by
   example" (Preencher seleção pelo exemplo).
5. A barra de status diz quantos tiles foram postos. Se não achou solução perfeita, diz quantos pares de vizinhos
   ficaram diferentes da amostra. Ctrl+Z e tente de novo: cada vez sai outra variação.

**Mobiliar sala.**

1. Selecione a sala: o chão e, se quiser, as paredes e portas em volta.
2. Tools > "Furnish room..." (Mobiliar sala...).
3. Escolha o kit (cripta, câmara, caverna e os outros do gerador de áreas), a densidade e a luz, de 0 a 250 %.
4. "Furnish selection". Tile que já tem item fica como está. O caminho das portas fica livre.
5. Não gostou: Undo, "New variation" e de novo.

**Mapa a partir de desenho de cores.**

1. Desenhe um PNG com cores chapadas. As cores estão em cinders_sketch.json, ou use as cores do painel de cenário.
2. File > Import > "Colour sketch..." (Desenho de cores...). "Choose picture..." e escolha o PNG.
3. Escolha a paleta, os pixels por tile (1 = um pixel por tile), a suavização e a tolerância de cor.
4. "Preview" mostra o resultado e lista as cores que não estão na paleta. Elas ficam vazias; o editor não chuta.
5. Ponha o mouse no mapa onde quer o canto de cima à esquerda, ou marque "Place at the selection corner" e selecione
   o canto. "Lay on map". Tiles de casa ficam como estão. As bordas saem sozinhas.

**Erros do mapa.**

1. Tools > "Map errors" (Erros do mapa) abre o painel. No topo: Left, Right ou Float, para encaixar do lado do mapa
   ou deixar solto.
2. Escolha "Selection" ou "Whole map" e clique em "Refresh".
3. Cada linha traz o erro em inglês e português, a posição e a correção sugerida. A lista de cima filtra por tipo.
4. Dois cliques numa linha levam até o tile. Erro de casa leva até a entrada da casa.
5. Corrija e clique em "Refresh" de novo. Mapa grande demora alguns segundos.

**Pincel de estrada.**

1. Embaixo do tamanho do pincel, marque "Road brush" (Pincel de estrada).
2. Escolha a largura, de 1 a 3, e o chão da estrada.
3. Clique no mapa nos pontos por onde a estrada passa. O caminho aparece por cima do mapa.
4. "Lay road" põe a estrada, contornando água, paredes, portas, casas e itens que bloqueiam. "Clear" apaga os
   pontos.
5. Desmarque "Road brush" para voltar a pintar.

**Exportar plano de área.**

1. Selecione a região, de 24 a 200 tiles de cada lado. File > Export > "Export area plan..." (Exportar plano de
   área...). "Use the selection as the region".
2. Preencha id, nome, bioma, níveis e semente.
3. Para cada zona: selecione dentro da região, dê um id, escolha o papel (caça, acampamento, chefe, tesouro,
   passagem) e clique em "Add zone". "Add raised" marca um platô.
4. As estradas feitas com o pincel de estrada nesse andar entram sozinhas.
5. "Preview" mostra as notas, o que foi ajustado ou deixado de fora, e o JSON. "Save..." grava o arquivo para o
   gerador de áreas do servidor (server/tools/area_planner.py).

Ainda não feito: rios no plano exportado (só estradas hoje), botão de corrigir no painel de erros, entradas no
botão direito do mapa.

## Conceitos e variações (O881)

Um conceito guarda a essência de uma área pronta: os chãos e quanto de cada, o tamanho das manchas, quais chãos
se encostam, a decoração e os itens soltos com a densidade, as paredes. Nunca guarda posição. Depois o editor faz
cópias novas com ruído, cada uma diferente.

1. Selecione uma área pronta, por exemplo um pântano. Clique com o botão direito e escolha "Save concept..."
   (Salvar conceito...). Também está em Select.
2. Dê um nome, por exemplo "pantano", e clique em Save. O arquivo fica em `<pasta do mapa>/<mapa>.concepts/`.
3. Selecione a área vazia que vai receber a cópia. Pode ser água: a borda com a água sai certa.
4. Abra o painel de cenário e digite o nome. Os nomes salvos aparecem como botões enquanto você digita.
5. Clique em "Generate 4x" (Gerar 4x) ou aperte Enter. As quatro variações saem ao mesmo tempo. A barra mostra
   "Gerando 4 variações em paralelo... 35%".
6. Uma barra aparece em cima do mapa: V1 V2 V3 V4. Passe o mouse para ver cada uma no lugar. O clique fixa a escolhida.
   Nada é gravado ainda.
7. "Confirm Vn" (Confirmar Vn) grava a escolhida, com bordas, num só Ctrl+Z. "+4" faz mais quatro. O x ou Esc cancela.

"Só em tiles vazios", travas de região e tiles de casa são respeitados.

## Menu do botão direito e ferramentas de arrumação (O882)

**Menu curto.** O botão direito no mapa abre um menu curto. No topo vem "Tile (x, y, z)" e uma engrenagem.

1. Com seleção, aparecem Copiar, Recortar, Girar 90°, Bordas na seleção, as bordas artesanais, o WFC, o Auto-organizar
   e Apagar. Arrastar com o botão esquerdo move a seleção.
2. Sem seleção, aparecem a ferramenta de seleção (C), a varinha mágica (W), Propriedades do piso, Pegar pincel,
   Selecionar raw, Selecionar raw do chão, Preencher área aqui (Shift+F), Bordas em volta, Copiar coordenada e Apagar
   a camada de cima.
3. A engrenagem abre "Visible items". Marque ou desmarque cada entrada, escolha o idioma (EN ou pt-BR) e clique em
   Done. A escolha fica salva no editor.
4. "All actions..." abre o menu completo de antes.

**Varinha mágica.** Botão direito no chão, "Varinha mágica aqui", ou W com o mouse em cima. Seleciona a área ligada do
mesmo chão. Na engrenagem: "Mesma família de chão" junta as variações do pincel; "Incluir a decoração em cima" pega os
pisos com árvore ou pedra. Parede e porta param a seleção.

**WFC num buraco.**

1. Selecione o buraco vazio e um pouco do chão em volta.
2. Botão direito, "Auto-completar com WFC na seleção". O preenchimento aparece em rosa.
3. Na barra em cima do mapa: Confirmar põe tudo de uma vez (Ctrl+Z desfaz), Variação sorteia outro, Cancelar apaga a
   prévia. As bordas se ajustam sozinhas na emenda.

**Bordas artesanais.** Selecione a borda entre dois chãos e escolha no botão direito:

- Bordas artesanais bonitas: a borda fica irregular, sem trecho reto longo, com a mesma área.
- Embelezar bordas artesanais: só suaviza.
- Bordas bonitas (montanha): o mesmo para a beira de rocha ou montanha.

Cada clique sorteia outra forma. Ctrl+Z volta.

**Auto-organizar.**

1. Selecione a área e escolha "Auto-organizar seleção..." no botão direito.
2. Escolha o padrão: Trilha + margem, Clareira / praça ou Simétrico / parede.
3. O quadrado 3x3 puxa a decoração para um lado; o meio junta no centro; outro clique desliga.
4. "Gerar trilha caminhável": eixo, curvatura, chão, largura e margem.
5. Opções: bordas automáticas, preencher vazios, variar o chão, manter paredes e enfeites, criaturas em piso
   caminhável.
6. A prévia marca a trilha em laranja e a decoração nova em verde. Variação sorteia outra; Aplicar põe tudo de uma vez.

## Palavras do cenário e ferramentas de forma (O883)

**Criar um conceito novo.**

1. Escreva o prompt no painel de cenário. Uma palavra que o editor não conhece aparece com "(+ criar)".
2. Escolha no palete o chão ou o item que a palavra deve usar e clique em "(+ criar)".
3. O conceito fica salvo em `<mapa>.concepts/` ao lado do mapa. Gere de novo: a palavra agora funciona.
4. "Concepts (Conceitos)" abre o editor. "+ Concept" cria um vazio. As abas Grounds, Doodads, Walls e Creatures
   são as listas com peso. "Add" põe o que está no palete, "Remove" tira. Conceito da tabela só se copia ("Copy").

**Casas pelo prompt.**

1. Escreva, por exemplo, "grama com 2 casas em L, cama e tocha" ou "casa redonda com telhado, dois andares".
2. Formas: quadrada, em L, redonda. Tamanho: pequena, grande. Andares: "dois andares" ou "sobrado".
3. Sem cama, tocha ou telhado no prompt, a casa vem com camas e telhado. "sem telhado" tira o telhado.
4. "Apply" grava as casas de verdade: tiles de casa, porta, entrada e aluguel, na primeira cidade do mapa.
5. As paredes usam a peça certa em cada junta (canto, reta, ponta) e a porta fica no meio da parede reta. O telhado
   não vira tile de casa. As bordas em volta de cada casa são refeitas.

**Monstros pelo prompt.**

1. Escreva o nome do monstro: "floresta com lobos", "3 spawns de aranha, nível 30".
2. Vale o nome em inglês ou em português (lobo, urso, porco, elfo, aranha, esqueleto, dragão sem acento...).
3. "nível N" pega só monstros perto do nível N. Os spawns ficam longe das escadas e da borda.

**Refazer uma camada da hunt.**

1. Depois de uma hunt completa, aparecem as marcas Base, Montanha, Túneis, Escadas e Spawns.
2. Marque só o que quer trocar e clique em "Refazer marcados". O resto fica igual.
3. Trocar a montanha também mexe nos túneis, escadas e spawns, que ficam em cima dela. O painel avisa.

**Girar a seleção.**

1. Selecione a área. Na barra do pincel, clique "↻ 90°" (horário) ou "↺ 90°" (anti-horário).
2. Chão, Itens, Bordas e Paredes dizem o que gira e o que é refeito depois. Borda não gira: é refeita na área e
   no anel em volta pela regra das bordas. Paredes ganham a peça certa de cada junta.
3. Tile travado ou de outra casa no caminho cancela o giro e o editor diz onde. Ctrl+Z desfaz.

**Pincel de montanha.**

1. Marque "Mountain brush" (Pincel de montanha). Escolha tamanho, rampas (0 = sem escada) e o tipo de penhasco.
2. Clique no mapa os pontos do traço. Dois cliques, ou "Lay mountain", levanta a montanha: a parede de rocha neste
   andar e o topo no andar de cima.
3. Com o pair 83 o penhasco usa as peças de pedra ou terra. Um traço encostado numa montanha velha junta com ela.
   A hunt completa também põe as faces de penhasco e a borda do topo com o pair 83.

**Parede diagonal.**

1. Marque "Diagonal steps" (Degraus diagonais) e escolha o pincel de parede.
2. Clique no início e depois no fim. Sai uma escada de peças de parede, cada degrau ligado ao próximo. A parede
   velha encostada na escada troca para a peça de junta do próprio pincel.
3. "Snap to 45°" deixa a linha em 45 graus. Tiles travados ou de casa ficam de fora.

Os conceitos salvos da seleção (O881) e os conceitos de palavra ficam na mesma pasta `<mapa>.concepts/` e um lê o
arquivo do outro. Um conceito salvo da seleção aparece no editor de conceitos só para leitura: "Copy" faz uma cópia
que dá para mudar.

## Lotes C e D (O884)

Ferramentas novas do editor de mapas, todas no menu Ferramentas. Detalhes técnicos: mapeditor/README.md, seção
"Batches C and D (O884)".

- **Analisar mapa.** Grupos de monstros do mapa viram propostas de zona de caça, com faixa de nível e nome.
  "Adicionar como zona de caça" guarda as propostas.
- **Extrair hunt para modelo.** Cada zona de caça vira um arquivo em `<mapa>.templates/`.
- **Gerar na zona de caça.** Selecione um piso dentro de uma zona: a zona inteira vira a seleção. Os geradores usam
  a seleção como máscara.
- **Pendurar nas paredes.** Selecione uma sala: tochas, estandartes e tapeçarias do kit nas paredes. Um Ctrl+Z desfaz.
- **Caverna.** A caverna do pacote de scripts com mais opções: autômato celular, segundo chão com chance, tamanho
  mínimo e máximo das salas, andares acima e abaixo. Predefinições com nome e ícone.
- **Novo chão e Nova parede.** A grade de 12 peças da borda, com o botão "Invertida". Verificar mostra os erros;
  Salvar grava o pincel.
- **Dicas do mouse.** As teclas da ferramenta em uso no rodapé. "Mostrar dicas do mouse" desliga.
- **Nomes dos itens em português.** A barra de status mostra "Grass #4526 (grama)". Os arquivos de itens só têm
  nomes em inglês, então é uma tabela pequena nossa: chãos comuns, paredes, portas, luzes e os nossos 12 pincéis.

- **Continuar vizinhos.** Marcação no painel de cenário e no Gerar aqui, ligada por padrão. Estradas, rios e chãos
  em volta da área continuam para dentro dela.
- **Refazer marcados.** Depois de gerar, na Caverna e no Gerar aqui: marque as camadas e só elas mudam, com uma
  semente nova. O resto fica como estava.
- **Monstros vivos.** Exibir > Monstros vivos. Na prévia do jogo os monstros andam dentro do raio do spawn, com nome
  e barra de vida. Sem combate.
- **Original.** Botão ao lado de "Reformulate prompt": mostra as palavras digitadas.
- **Som ao terminar.** Ferramentas > Som ao terminar, desligado por padrão. É o bipe do sistema.
- **Grade de progresso.** A grade acende sobre a área enquanto o cenário e o Gerar aqui trabalham.
- **Paredes e bordas.** Ao continuar vizinhos, as bordas e as margens dos rios na emenda são refeitas. Um rio que
  segue pela emenda não ganha margem no meio. Peças penduradas só vão em parede reta: nunca em canto, ponta, porta ou
  janela. Um chão novo pede as 12 peças da borda; uma parede nova pede as 4 peças.
- **Caverna só na seleção.** Na Caverna, marque "Só na seleção" depois de "Gerar na zona de caça": a caverna fica
  dentro da zona, com parede na beirada. Aplicar já coloca as bordas.

## Varinha, trocar itens e antes / depois (O913)

Três ferramentas novas do editor de mapas. Detalhes técnicos: mapeditor/README.md, seção "Magic wand, replace items
and before / after (O913)".

- **Varinha por pincel.** Alt+W liga a ferramenta; Esc desliga. Um clique seleciona os tiles ligados pelos lados com
  o mesmo pincel de parede ou, sem parede, o mesmo pincel de chão. "Área %" (25, 50, 75, 100) guarda essa parte,
  os mais perto primeiro; Alt+rolagem muda. Ctrl+clique soma ou tira. O rodapé diz quantos tiles ficaram.
- **Trocar itens.** Alt+R ou botão direito. Abas Paredes e Chãos. "De" mostra os pincéis com a contagem de tiles;
  "Para" busca por nome ou id. Clique duplo troca. Paredes se alinham sozinhas e porta continua porta. Chãos ganham
  borda e variação por posição. Um Ctrl+Z desfaz. Tiles travados ficam de fora e entram na contagem.
- **Antes / Depois.** Exibir > Antes / Depois ou botão direito. Compara a área com o arquivo salvo ou com uma foto
  tirada antes. Arraste ou role a linha. Mostra o tamanho, o andar e quantos tiles mudaram. Nada no mapa muda.
