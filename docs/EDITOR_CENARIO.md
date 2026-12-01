# Editor de mapa: painel de cenário, paletas rápidas e selecionar iguais (O824)

Guia curto para o dono. Detalhes técnicos: mapeditor/README.md, seção "Scenario panel, quick palettes and select
same (O824)".

Estas funções chegam na próxima versão do editor que o CI do Windows compilar (patches 0015 a 0018).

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

## Ainda não feito

- "Learn from map" no painel de cenário. O Terrain Generator do editor já aprende um perfil do mapa.
- Auto-complete in selection e Auto-organize selection.
