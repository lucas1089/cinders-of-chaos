# Cinders Forge

Ferramenta web local e offline de edição, validação e estudo do Cinders of Chaos.
Roda exclusivamente em `127.0.0.1` usando apenas Python stdlib no servidor e HTML/CSS/JS puro no cliente, sem dependências externas ou CDN.

Consulte a especificação completa em [docs/FORGE.md](../../docs/FORGE.md).

## Como iniciar

```bash
python3 -I tools/forge/forge.py
```

Opções de linha de comando:

| Flag | Padrão | Descrição |
|---|---|---|
| `--port` | `forge.json` ou `8765` | Porta local em `127.0.0.1`. |
| `--config` | `tools/forge/forge.json` | Caminho alternativo do arquivo de configuração local. |
| `--no-open` | falso | Não abre o navegador automaticamente. |

## Configuração local (`tools/forge/forge.json`)

O arquivo `tools/forge/forge.json` fica fora do git e não guarda segredos, tokens ou senhas.
Ele pode ser editado pela aba **Ajustes** ou diretamente em JSON:

```json
{
  "repo_dir": "",
  "base_dir": "/caminho/para/server/data",
  "pair_dir": "/caminho/para/par",
  "lang": "pt-BR",
  "port": 8765,
  "auto_update": true,
  "map_style_dirs": [
    {"path": "/caminho/para/mapas", "category": "hunts"}
  ],
  "study_dirs": [
    {"path": "/caminho/para/referencias", "category": "geral"}
  ]
}
```

- `base_dir`: pasta `data/` da base externa com `items/items.otb` e `items/items.xml`. Usada para resolver `server_id -> client_id` e filtrar itens pegáveis (`FLAG_PICKUPABLE`) ao estudar mapas `.otbm`.
- `pair_dir`: pasta com o par `.dat` e `.spr` compilado para miniaturas de itens, outfits (com máscara RGBY de 4 cores e addons), efeitos e mísseis.
- `game_dir`: pasta do pacote completo do jogo, para o botão `Testar no jogo`. Só pelo arquivo, nunca pela página.
- `auto_update`: a Forge se atualiza sozinha ao abrir. Muda também no botão `⟳`.
- `map_style_dirs`: pastas extras com `.otbm` ou `.png`/`.webp` para a biblioteca de estilos da aba **Mapa**.
- `study_dirs`: pastas locais lidas em modo somente leitura pela aba **Estudar** (`.otbm`, `.png`, `.webp`, `.obd`, `.dat`, `.spr`, `.otb`, `.otui`, `.ogg`, `.wav`, `.mp3`).

## Abas disponíveis (fases 1 a 8)

| Fase | Abas | Principais funções |
|---|---|---|
| 1 | `Monstros e Loot`, `Ajustes`, `?` | Edição cirúrgica de XML de monstros, loot, diff, backup `.bak`, undo e configuração local. |
| 2 | `Itens` | Consulta dos itens da base e únicos, bônus, uso reverso e criação guiada. |
| 3 | `Magias`, `Vocações`, `Calculadora` | Magias XML/Lua, 21 vocações em 7 linhas, sistemas próprios e simulação de combate/hunt. |
| 4 | `NPCs`, `Missões`, `Textos`, `Ids` | NPCs e lojas (com alerta de loop de ouro), missões, strings i18n/pt-BR, mapa de storages e calendário. |
| 5 | `Mapa`, `Estudar` | Planos `areaplan` em 12 sub-abas, prévia em memória, ranking de 8 seeds, compilação `.otbm`, botão **Importar mapa/imagem** (`auto`) e Central de Estudo em 7 domínios com **Importar arquivos** e arrastar e soltar global com classificação automática. |
| 6 | `Sprites` | Catálogo `OWN_ART`, palco 4 direções, caneta vermelha, 10 exportadores (incl. `.obd` v2 LZMA), `sprite_gate.py`, suporte a §3.8.1 e §3.8.2 (`struct_refs`), navegador do par e botão **Importar p/ aprender**. |
| 7 | `Looks`, `Créditos`, `Áudio & QA`, `Empacotamento`, `Cliente & Site`, `Configs Lua`, `Admin Ref` | Prévia de máscara de 4 cores e busca reversa de outfits/mounts, `CREDITS.md`, jobs locais permitidos, dry-run de empacotamento, leitura de configs Lua e atalho para `ADMIN_APP.md`. |
| 8 | `Editor` | Editor de mapa `.otbm` completo no navegador. Veja a seção abaixo. |

## Editor de mapas (aba `Editor`, O1066)

Editor de mapa no navegador, só nesta máquina. Abre `.otbm`, `.otgz` ou `.zip`, com ou sem os XML de spawns e casas.
Trabalha em uma cópia em `tools/forge/out/editor/NOME/`. O mapa da pasta base nunca é alterado.
Tiles que você não toca voltam para o arquivo byte por byte iguais.

Com `base_dir` e `pair_dir` nos Ajustes, o editor usa os itens e os sprites reais. Sem eles, mostra cores no lugar dos sprites.

| Parte | O que faz |
|---|---|
| Ferramentas | Selecionar, varinha, chão com borda automática, balde, parede que se alinha, porta, decoração com mistura (Ctrl + clique), tapete, item por id, borda à mão, montanha com topo, borracha, zonas, casas, criaturas e notas. Tamanhos 1 a 9, quadrado ou redondo. |
| Paleta | 58 chãos nossos e os da base, paredes, decoração, itens, bordas, criaturas, favoritos e recentes. `Novo pincel` cria chão, parede, decoração ou tapete. |
| Cenário | Escreva "floresta com rio e estrada". Gera até 4 variações em prévia. Uma seleção pode virar conceito com nome próprio. |
| Geradores | Masmorras, terreno, hunts (até 3 andares, grade até 4 x 4), estruturas, cidades, um continente pequeno e o gerador de mundo do servidor (`server/tools/world_gen.py`, precisa do luajit). |
| Seleção | Copiar, girar, espelhar, refazer bordas, preencher pelo exemplo em volta, suavizar, corroer, manchas, arrumar decoração, trocar itens, máscara de pintura e áreas trancadas. |
| Pesquisar | Itens (também dentro de baús), criaturas, action id, unique id, textos, teleportes e depósitos no mapa inteiro. |
| Diagnóstico | Nota de 0 a 100, problemas com link para o lugar e limpezas que Ctrl+Z desfaz. |
| Famílias | Lê um mapa e propõe pincéis de chão com as 12 bordas, paredes e decoração, com a confiança de cada um. |
| Agrupar por aparência | Junta todos os itens do par pela imagem, também os que nunca foram usados num mapa. Veja abaixo. |
| Notas, Missões | Notas por área com quadro e histórico. Rascunho de missão com placas no mapa; a missão de verdade continua no servidor. |
| Casas e cidades | Casas com entrada, aluguel e cidade, templos e waypoints. |
| Arquivos | Gravar, gravar sozinho, baixar em `.zip`, trazer outro mapa para dentro do aberto e 20 pontos de restauração. |
| Testar andando | Enter. WASD anda com colisão, escadas, buracos e teleportes. L liga a tocha. |

O botão `Atalhos` mostra todas as teclas. `Exibir` liga grade, luz, zonas, passagem e qualidade. `Layout` muda a posição e esconde ferramentas.

Arquivos: `core/otbm_edit.py` (formato), `core/editor_catalog.py` (pincéis do repositório), `core/editor_store.py` (projeto e tarefas),
`static/editor_core.js` (regras), `static/editor_gen.js` (geradores), `static/editor_view.js` (desenho), `static/editor.js` (tela).
As regras de borda e parede são iguais às de `areagen_core.lua`; o teste compara todos os casos.

### Agrupar por aparência (O1143)

O painel **Agrupar por aparência** lê o par inteiro neste computador e junta o que se parece. Precisa de `pair_dir` nos Ajustes, numpy e Pillow.
Botão direito em um tile do mapa, `Ver parecidos`, abre o grupo daquele item.

- **O que sai:** variações de um chão, conjuntos de 12 bordas já postos cada um no seu lado, peças de parede, decoração, itens de pegar e imagens repetidas.
- **Quão iguais:** quase iguais, parecidos ou do mesmo tom. A primeira leitura leva cerca de um minuto; trocar depois leva uns 15 segundos.
- **Arrumar:** abra um grupo, clique nas peças que não são dali e separe ou tire. Na lista, marque grupos e junte.
- **Salvar:** chão com as 12 bordas, chão, conjunto de borda, parede, decoração ou paleta, em `Minhas`. Um chão com bordas nasce por cima dos outros chãos, na ordem 6000. Imagem repetida não entra no pincel.
- **Paleta sua:** botão direito em um item dela, `Excluir a paleta`.

Medido no par 124, com os pincéis feitos à mão como gabarito: as variações de um mesmo chão ficam 91% juntas, com 4% de mistura. De 93 conjuntos de borda, 76 saíram iguais, peça por peça.
Os outros trazem uma peça emprestada de outro conjunto ou não têm recorte que diga o lado. A porcentagem na tela fala da certeza dos lados, não do chão a que a borda pertence.
O cache `out/editor/_looks.npz` guarda números, nunca imagens. Código: `core/look_groups.py`, `static/editor_looks.js`, `look_groups_test.py`.

### Enviar mapa ao jogo (O1145)

O painel **Enviar mapa ao jogo** põe o mapa aberto no mundo da campanha, num lugar só dele. Nada da campanha muda.
Precisa de `base_dir` nos Ajustes, a pasta `data` do servidor, e de numpy.

1. **Conferir:** dê o nome nos dois idiomas, a cidade do portal e a faixa de nível. Selecione o tile da chegada e clique em `Conferir o mapa`.
   São as mesmas regras que o servidor usa para aceitar um mundo. Clique em um problema para ir até ele.
2. **Enviar:** guarda o mapa em `server/tools/areaplan/world/extras/` e abre o painel Publicar.
3. **Montar o mundo:** depois que o pedido for aceito, o GitHub monta a campanha com o seu mapa. Leva cerca de meia hora.
4. **Pôr no servidor:** app admin, Comandos > Ações rápidas > Mapa e conteúdo > Mundo gerado: Baixar mundo, Conferir mundo e Instalar mundo.

- **O que impede:** criatura que o servidor não tem, item desconhecido, tile sem chão, porta ou teleporte sem saída, casa sem porta ou sem entrada, item com action id ou unique id.
- **O que só avisa:** peça de parede ou borda que não combina, casa com pouco telhado, criatura onde ninguém chega, item solto no chão.
- **Limites:** 1024 x 1024 tiles de área usada, 600 mil tiles, 200 casas, 64 mapas enviados.
- **Mandar de novo:** o mesmo mapa volta ao mesmo lugar, e as casas dos jogadores ficam. `Tirar` remove o mapa do próximo mundo e perde as casas dele.

Código: `core/send_map.py`, `static/editor_send.js`, `server/tools/world_extras.py`, `send_map_test.py`. Detalhes: `server/README.md` "Sent maps (O1145)".

### Mecanismos (O1147)

O painel **Mecanismos** dá função aos tiles do mapa. Selecione os tiles e escolha o tipo. Tudo passa a funcionar no jogo depois de Enviar mapa ao jogo.

| Tipo | O que faz |
|---|---|
| Alavanca | Abre uma ou mais paredes. Se o tile estiver vazio, o painel põe a alavanca. |
| Parede que abre | Some por um tempo quando as alavancas dela são puxadas. Dá para exigir uma ordem. |
| Baú | Dá ouro e itens, uma vez por personagem. |
| Porta trancada | Deixa passar quem tem um item, abriu um baú do mapa ou chegou a um nível. A saída é livre. |
| Passagem secreta | Usar o objeto leva a outro tile. Serve qualquer objeto, até uma parede. |
| Armadilha | Tira parte da vida de quem pisa. Nunca mata. |
| Emboscada | Chama até 8 monstros quando alguém pisa. |

- **Exemplo:** uma alavanca abre a parede da primeira sala, o baú dessa sala abre a porta da segunda.
- **Baú:** o prêmio vale no máximo 30 minutos de caçada no menor nível do mapa. Moedas, chaves, orbes, itens de missão, da loja e únicos ficam de fora.
- **Conferência:** o Enviar mapa anda pelo mapa a partir da chegada e recusa alavanca, baú ou porta onde ninguém chega.
- **Atenção:** o Desfazer do mapa não desfaz um mecanismo. Copiar um pedaço do mapa não leva os mecanismos dele.

Código: `static/editor_mechs.js`, `core/mechs.py`, `server/tools/map_mechs.py`. Detalhes: `server/README.md` "Mechanisms of a sent map (O1147)".

### Aprender com mapas e imagens (O1067)

A Forge vem com o que aprendeu de 257 mapas e 22 imagens: 67 milhões de tiles, em `data/map_model.json` (cerca de 420 KB).
O arquivo guarda só contagens: formas de caverna, costa e montanha, tamanhos de sala, corredores, portas, prédios, ruas e decoração.
Não guarda posição, nome nem pedaço de mapa, então não dá para refazer um mapa a partir dele.

| Onde | O que faz |
|---|---|
| Painel `Geradores`, grupo `Aprendidos` | Caverna, masmorra, campo aberto, costa e ilhas, montanha, cidade e construção. |
| Tema `Como nos mapas reais` | Escolhe o bioma na proporção em que ele aparece nos mapas. |
| `Decoração como nos mapas reais` | Usa as peças, a quantidade e a distância da parede que os mapas usam. |
| Painel `Aprender` | Ensina com `.otbm`, `.otmm` (o minimapa que um client salva), `.zip`, `.png`, `.jpg` ou `.webp`, com o mapa aberto, com os mapas do projeto ou com as pastas de `map_style_dirs`. O que você ensina pesa 20 vezes mais e fica em `out/editor/_learned.json`. `Esquecer` apaga só isso. |
| `Imagem vira mapa` | Lê um print ou um desenho e monta o terreno dele com as nossas peças. |

Limites: imagem e minimapa ensinam só terreno, porque parede e sala não se leem pela cor. Trechos com muitos itens desconhecidos são pulados.
O mesmo trecho nunca conta duas vezes. As imagens precisam de Pillow e numpy.

Para somar mapas ou imagens ao que ela já sabe: `python3 -I tools/forge/learn_maps.py --add ARQUIVOS... --base DATA --pair PAR`, uma vez por arquivo.
Com `--beside MAPAS_ANTIGOS...` ela compara lugar por lugar e só conta o que é novo, mesmo quando o mesmo mapa vem em outra versão.
Com `--otb ITEMS.otb` ela lê mapas de um servidor que tem lista de itens própria. O que também existe no nosso estoque conta como nosso; do resto ela sabe só se o quadrado abre ou fecha, e nunca o usa como decoração. Some `--client-ids` quando o mapa guarda os ids do cliente.
Para refazer o arquivo com mais mapas: `python3 -I tools/forge/learn_maps.py --looks --base DATA --pair PAR MAPAS...` (uns 5 minutos). `--check` confere.

### Efeitos, chefes, níveis e temporada (O1068)

| Onde | O que faz |
|---|---|
| `Geradores` | 139, em grupos, com busca e `Surpresa`. De 5 x 5 a 1024 x 1024: abaixo do mínimo de um gerador sai a versão pequena dele. |
| `Detalhar` | Passa por cima do que já está no mapa: manchas de outro chão, luz nas paredes e decoração do bioma. Não mexe no que existe nem fecha passagem. |
| `Contorno` | Orgânico, com braços, raiz, meia-lua, estrela torta, serpente, bolsões ligados ou sorteado. Vale para qualquer gerador. Escadas, chefe, casas e templo nunca são cortados. |
| `Becos sem saída` | De 0 a 1. Cava braços tortos que não levam a lugar nenhum. Alguns terminam em um achado. |
| Forma sua | Selecione os tiles com Ctrl ou a varinha e gere: a área se fecha dentro da forma, ligada e com parede ou rocha em volta. |
| `Criaturas por nível` | Escolha de que nível até que nível, como sobe, quantos, quantas espécies, família, facção, só estes ou nunca estes. `Conferir o que há` mostra densidade, nível médio e teto de experiência. |
| `Chefes` | Golpes de verdade do servidor. `Gerar arena`, `Pôr aqui`, `Conferir arena` (há espaço e tempo de sair?) e `Ensaiar luta`. Com `Testar andando` ligado, o chefe mira em você. |
| `Criar os golpes de um chefe` | 12 formas com raio, alcance e força. Ensaia na hora e exporta o perfil em Lua. |
| `Temporada e eventos` | Poderes da temporada, calendário, enfeites que entram e saem, 15 lugares prontos, ensaio de invasão e teste do Altar das Brasas. |
| `Efeitos e clima` | 18 temas de chegada, 17 ordens, ondas, tremor, som, efeitos mágicos do nosso jogo, clima sobre o mapa e o filme da construção, que pode virar vídeo. |

No cenário, "hunt irregular nível 80" ou "caverna com becos sem saída" já usam o contorno e os becos.

Os botões de exportar gravam em `out/editor/NOME/`. O servidor só muda quando alguém colar o texto lá.
O ensaio usa as formas, os avisos e os intervalos do servidor; o dano dos ajudantes na tela é só ilustrativo. Os tiros que andam acertam aqui o caminho todo de uma vez; em `Luta por fases` eles andam.

Depois de mudar um perfil de chefe, uma facção, a temporada ou um evento: `python3 -I tools/forge/gen_mechanics.py`.
Arquivos: `static/editor_fx.js`, `editor_kinds.js`, `editor_shape.js`, `editor_boss.js`, `editor_more.js` e `data/mechanics.json`.

Não tem conta, nuvem nem sala online: a Forge escuta só em `127.0.0.1`. Para editar em dupla, use o editor de desktop (File > Co-op).

### Chegada fluida e preto preenchido (O1069)

- **Chegada.** Cada tile entra em três tempos que se sobrepõem: chão, paredes e bordas subindo do pé, objetos.
  Os objetos caem, brotam ou giram com peso, sombra e um assentar no fim. Uma luz suave anda na frente da onda.
  Uma onda dura de 0,25 a 4,6 s, conforme o tamanho e a velocidade. `ForgeFx.plan` e `ForgeFx.MOVES` são puros e testados: nenhum salto entre dois quadros.
  Em PC lento saem menos faíscas; o ritmo não muda. De longe, com o tile em poucos pixels, a onda aparece também.
- **Névoa.** Enquanto uma área grande é montada, a área mostra a etapa e a porcentagem.
- **Preto.** Todo gerador, cenário, imagem e mundo fecha em volta com água ou rocha até onde o jogador enxerga: 9 tiles para os lados, 7 para cima e para baixo.
  `G.fillBlack` só ocupa lugares vazios. Nada novo pode ser pisado e nenhum caminho fecha. Um andar de cima mostra o de baixo; o que falta é preenchido no térreo.
  A caixa `Preencher em volta` desliga. O botão `Preencher o preto` faz o mesmo na seleção ou na tela, em mapa já pronto.
- **Limpar ilhas** deixa o que ainda é visto de onde se anda, para não abrir buraco preto.
- **Também:** `Repetir a última chegada`, som de fundo com as músicas e os ambientes do jogo, a câmera desliza até o lugar e marca onde parou, `Você quis dizer` no cenário, exportar e trazer os próprios pincéis.

### Cachoeiras e modelos de prédios (O1070)

**Cachoeiras** (painel `Cachoeiras`, regras em `static/editor_build.js`). Sete conjuntos do par 116, da tabela `mapeditor/data/1098/cinders/cinders_waterfalls.json`.

- A queda segue o mouse e se encaixa no penhasco mais perto, de 1 a 4 andares, para o sul ou o leste. A cortina só cai para o sul.
- Ela traz a poça, um lago de tamanho à escolha, a espuma, a borda no topo e a água de onde cai.
- O lago nunca fecha a única passagem. Quando não cabe, fica menor.
- Sem penhasco perto, a opção `criar a rocha` levanta uma no tema escolhido.
- `Espalhar` põe várias na seleção ou na tela. O motivo de uma recusa aparece na barra de baixo.
- Geradores novos: `Cachoeira e lago` e `Vale das cachoeiras`. O conjunto segue o tema.
- Um par de sprites antes do 116 não tem a arte: o painel avisa e não coloca nada.

**Modelos de prédios** (painel `Modelos de prédios`). Casa, loja, depot, templo ou outro, até 60 x 60 e 3 andares.

- 14 modelos prontos. `Copiar e editar` abre uma cópia no estúdio.
- No estúdio: arraste pinta um retângulo, Shift faz só a moldura, botão direito apaga. Há desfazer, girar, espelhar, tamanho, andares, item por id e o ponto onde o jogador nasce.
- O desenho usa os sprites reais no tema escolhido. O modelo guarda a planta, não o tema.
- A conferência aponta porta, passagem fechada e escada sem piso. Um modelo com erro pode ser salvo, mas não colocado.
- `Copiar da seleção` lê um prédio do mapa. O que não é parede, porta ou piso vira item por id.
- `Nas cidades geradas` faz os geradores de cidade usarem o modelo no lugar do prédio deles. A cidade murada e a em anéis aumentam os lotes para ele caber. Se não couber, a barra do rascunho diz qual ficou sem lote. Os andares de cima vão junto.
- Uma casa colocada vira casa de verdade, com porta de entrada. Um templo traz o ponto da cidade.
- Os modelos ficam na biblioteca do editor e saem em `Exportar meus pincéis`.

### Mapa importado no mouse, jeito da decoração e barra de pincéis (O1071)

- **Trazer outro mapa** mostra ele sob o mouse antes de colocar. Até 9 mil tiles aparece com os sprites; maior, com as cores do minimapa. A barra de baixo conta os tiles já ocupados. `Na mesma posição de origem` pula essa etapa.
- **Como fica no mapa** (botão direito em uma decoração, ou na barra da ferramenta): onde nasce, moitas, distância mínima entre iguais, ids virados para a parede ao lado e o vento de cada grupo. Vale para o pincel e para os geradores. Um clique em um tile só nunca é recusado.
- **Barra de pincéis:** botão direito em algo da paleta, `Fixar na barra`. Até 10, com Alt+1 a Alt+0. Arraste para trocar a ordem.
- **Cores ao acaso** no visual da criatura sorteia cores que combinam. Vale para a paleta da Forge: a cor no jogo vem do monstro no servidor.
- Tudo fica na biblioteca do editor e sai em `Exportar meus pincéis`.

### Andares de cima nas cidades e decoração nos geradores (O1072)

- **Andares de cima.** Nas cidades geradas, um modelo de 2 ou 3 andares fica inteiro, com a escada. A casa é dona de todos os andares. O térreo fica no andar em que você está.
  Em andares debaixo da terra, ou sem espaço acima, só o térreo é usado.
- **Jeito da decoração.** O que você define em "Como fica no mapa" vale também nos geradores, no detalhamento e nos cenários por palavras: lugar, moitas, distância e ids virados para a parede.

### Medir, comparar, traçar e ir a qualquer coisa (O1345)

- **Destino do teleporte.** Em `Propriedades`, `Escolher no mapa` ao lado do destino. Troque de andar se precisar e clique no tile. Esc cancela.
- **Ids em muitos itens.** Selecione uma área e abra `Propriedades`. Escolha o item da lista, ou o do topo de cada tile, e ponha o mesmo action id em todos.
  `Dar unique ids em sequência` usa só ids que o mapa e os scripts do servidor não usam. `Próximo livre` faz isso para um item.
- **Régua** (Shift+R): arraste para ver largura, altura, passos e quantas telas do jogo. Esc apaga.
- **Retângulo.** Shift e arraste com um pincel preenche o retângulo em um passo. Com a parede, faz só o contorno.
- **Comparar mapas.** Com um ponto de restauração, outro mapa seu ou um arquivo. As diferenças aparecem por região e por cor.
  `Ver o outro` mostra o trecho no lugar, sem mudar nada. `Trazer as marcadas` traz tiles, criaturas e a casa que faltar, e Ctrl+Z desfaz.
- **Caminho entre dois pontos.** O trajeto mais rápido de um jogador por portas, escadas e teleportes, com cada troca na lista. Também no botão direito de um tile. No mundo inteiro da campanha leva cerca de um minuto.
- **Imagem de referência.** Uma imagem sua por cima do mapa, com opacidade, para desenhar seguindo. Não entra no mapa, não é gravada e não sai da página.
- **Ctrl+K ou J** no editor vai a qualquer coisa: posição colada em qualquer formato, cidade, casa, nota, criatura, painel, ferramenta, pincel ou item. A última linha procura em toda a Forge.
- **Diagnóstico** confere também: portas e saídas de casas, depósito sem cidade, teleportes que se devolvem, escadas e buracos para o nada,
  pontos onde não se anda, criaturas que o servidor não conhece, spawns vazios, duas criaturas no mesmo tile e pilhas acima de 10 itens.

`core/editor_aids.py` faz o que lê o mapa inteiro, `static/editor_aid_rules.js` tem as regras puras e `static/editor_aids.js` os painéis.

### Região natural, traçado, formas e modos de ver (O1346)

- **Região natural completa.** Gerador do grupo Terreno: lagos, rios com afluentes, montanhas com topo e escada, mata, ruínas, acampamentos e cavernas embaixo, tudo de uma vez.
  Sete controles dizem quanto de cada coisa. A trilha procura o terreno fácil e contorna a água. Quando precisa passar, faz vau, ponte de 3 tiles ou passagem na rocha. Todo lugar fica alcançável, também o topo e as cavernas.
  De 34 x 34 para cima. Com uma seleção, a região nasce dentro dela.
- **Traçado** (Shift+T). Clique ponto a ponto e Enter põe uma curva no mapa: rio, trilha, rocha, chão, parede, decoração ou borracha. Largura até 25 e margem torta à escolha. Botão direito volta um ponto.
- **Formas.** Com Shift e um pincel: cheio, moldura, círculo ou anel. Moldura e anel têm a espessura do tamanho do pincel. Na ferramenta Selecionar a forma vale sem Shift.
- **Selecionar em vários andares.** Este andar, com os de baixo, com os de cima ou todos. Copiar, mover e apagar valem para todos os andares selecionados.
- **Exibir** ganhou quatro modos: `Falta chão ou item desconhecido`, `Só o que mudei` desde que o mapa abriu, `Contagem de criaturas` por quadrado de 16 tiles e `Cores do minimapa` em qualquer zoom.
- **Trocar por um parecido.** Botão direito em um item, ou `Parecidos` em Seleção > Trocar. Mostra os 30 itens mais parecidos em cor e forma. Precisa do par de sprites; a primeira leitura leva cerca de um minuto.
- **Minimapa do client.** No painel Minimapa, um arquivo `.otmm` com o mapa inteiro explorado, com o que ainda não foi gravado. Precisa de `base_dir` e numpy. Guarde uma cópia do `minimap.otmm` do client antes de pôr este no lugar.

`static/editor_region.js` tem o gerador e as regras puras, `static/editor_draw.js` a tela.

### Meus scripts (O1350)

Painel `Meus scripts` do editor. Selecione a área, escolha um exemplo ou um script seu e clique em `Rodar na seleção`.
O resultado vem como prévia, com outras variações, e um Ctrl+Z desfaz depois de confirmado.

- As primeiras linhas do script, em comentário, viram os campos da tela: número, escolha, chão, parede, decoração ou texto.
- `Copiar guia` copia tudo o que um script pode usar. Quem não programa cola em um assistente e diz o que quer.
- **O script roda fechado.** Ele não tem rede, não vê arquivos, a página nem o resto da Forge, e para em 10 segundos. Ele só devolve pedidos, e a Forge recusa o que sai da área ou usa um nome que não existe.
- Áreas travadas e a máscara de pintura continuam valendo. Até 512 x 512 por vez e 200 mil mudanças.
- Os scripts guardados ficam em `_library.json`, junto dos seus pincéis, e vão com a exportação da biblioteca.

`static/editor_scripts.js` tem as regras e a tela, `data/editor_scripts.json` os exemplos e o guia.

## Simular mortes e comparar monstros (O1348)

- Aba `Monstros` > `Loot`, embaixo da tabela: `Simular mortes` rola de 10 a 10.000 mortes com a tabela que está na tela, gravada ou não. Mostra o ouro com azar, no meio e com sorte,
  e por item quantas vezes caiu, quantas peças, a maior espera e a chance de não cair nenhum.
- `Comparar`, no alto do monstro, põe até três outros ao lado: vida, experiência, golpe, dano por segundo, cura, ouro por vida, loot e resistências.
- Orbes, gemas, únicos, raridade e o corte de lixo por nível ficam de fora, porque o servidor os rola depois.

`static/monlab.js` tem a conta e a tela.

## Configs e missões em formulário (O1073)

- **Configs:** aba `Créditos` > `Configs Lua`. Escolha o arquivo e mude os valores. A busca acha por nome, texto ou número. Linhas de uma lista podem ser copiadas ou tiradas.
- **Missões:** aba `Missões` > `Editar`. `+ Novo passo` pergunta o que o jogador faz e o que ele lê, em português e inglês. `+ Nova história` cria uma história da Arquivista.
- **Testar antes** copia o repositório para `tools/forge/out/trial`, muda o arquivo na cópia e roda o que lê aquele arquivo: testes, modelos de equilíbrio e checagens. O motivo da falha aparece na linha. O arquivo real não muda.
  Uma checagem que já falhava antes da mudança é marcada assim.
- **Gravar** troca só o texto dos valores tocados. Comentários e o resto do arquivo ficam iguais. Se o arquivo mudou no disco depois de aberto, a Forge pede para abrir de novo. `Desfazer` volta o arquivo.
- Código dentro de um config aparece, mas só se muda no arquivo. O que você digita vira valor, nunca código.
- `core/lua_tree.py` lê o Lua com o lugar de cada valor; `core/configs_store.py` testa e grava; `static/luaform.js` desenha; `static/questform.js` é a parte das missões.

## Par inteiro no navegador (O1074)

- Aba `Sprites` > `Par (.dat/.spr)`: todos os itens, roupas, efeitos e mísseis, por página. Filtros: com animação, sem uso, sem `items.xml`, vazios e por flag. Um clique mostra a coisa se movendo, com flags, tempo e quem usa.
- Aba `Itens` > `Grade`: a sprite real de cada item, com atalhos para os itens sem `items.xml` e para as sprites livres.
- **Comparar com outro par** (O1345): escreva a pasta do outro par. A Forge lista o que é novo, o que sumiu, o que mudou de desenho e o que mudou só de flags ou tempo, com as duas figuras lado a lado.
  O desenho conta pelos pixels, então um par só renumerado não aparece como mudança. Leva cerca de um minuto na primeira vez.
- Só leitura. `core/pair_store.py` lê o par, `static/pair.js` desenha.

## Montador de objetos (O1075)

Aba `Sprites` > `Montar objeto`. Precisa do numpy e do Pillow.

1. **Imagem.** Uma sprite aprovada do catálogo vira roupa: tamanho, quadros e ponto dos pés saem dela, pela mesma conta dos nossos monstros. Um PNG vira item ou roupa: diga de onde veio e confirme que a arte é nossa.
   Item: um quadro por coluna, um padrão por linha. Roupa: colunas norte, leste, sul e oeste, uma linha por quadro, primeiro o parado.
2. **Números.** Tipo (enfeite, bloqueia, parede, chão, se pega e outros), tamanho, tempo, luz, minimapa, velocidade e peso.
3. **Conferência.** Param o objeto: transparência fora de 0, 144 e 255, resto do fundo rosa, quadro vazio, animação parada e folha do tamanho errado. A inclinação e a barra de acabamento são só informação.
4. **Efeito ou projétil (O1078).** Um PNG com um quadro por coluna.
   - Projétil: basta um desenho. Diga para onde a ponta olha e a Forge gira para as oito direções, sem criar cor nova.
   - Efeito: sempre igual, com quatro ou com oito direções. Também aceita a folha já com as linhas prontas.
   - Clique no centro da arte e diga onde ele cai: meio do quadrado, pés ou corpo do alvo. A prévia mostra o golpe no alvo e o voo em volta.
   - O elemento dá o som e a cor esperada. A Forge avisa quando a cor da arte não combina.
5. **Guardar** grava em `client/tools/sprites/art_import/forge_objects/` e em `server/data/items/forge_objects.csv`. `Desfazer` volta tudo. Tirar um objeto muda o id dos que vêm depois; a tela diz quais.
6. **Montar.** Cria um par novo em `tools/forge/out/pair_objects` e confere cada pixel. O seu par não muda. Um par anterior ao lote só dá um **par de teste**, com os ids que faltam vazios: serve para olhar, não para publicar.

- **Ids.** O primeiro lote é o par 123: itens a partir de 48490, roupas a partir de 3796, efeitos a partir de 10443, projéteis a partir de 447, depois do par 122. O id no servidor é o do cliente mais 4000. Quando o par do lote é publicado (`PAIR_ASSETS`), a Forge abre outro lote e o antigo não muda mais.
- **Servidor.** O passo `forgeobjects` do `install_all.py` põe os itens no `items.otb` e no `items.xml`. Cada linha espera o seu par em `chaosClientPair`.
- **Efeito e projétil** saem no servidor pela chave: `ChaosForgeFx.at(pos, "chave")` e `ChaosForgeFx.shoot(de, para, "chave")`, em `server/data/lib/chaos_forge_fx.lua`. Antes do par, não sai nada. `Guardar` também atualiza a tabela de elementos, os sons, o mapa HD e o projétil de reserva.
- **Roupa** não tem passo próprio. Com o par no ar, escolha o id novo na aba `Monstros`.
- `core/objects_store.py` prepara e grava, `static/objects.js` desenha, `client/tools/sprites/forge_objects.py` tem as regras e monta.

### Modelo 3D no ângulo do jogo (O1355)

Aba `Sprites` > `Modelo 3D`. Abra um `.glb`, ou um `.obj` com o `.mtl` junto, ou solte o arquivo na tela.

- **Criatura ou personagem.** Sai a folha pronta: norte, leste, sul e oeste, com o movimento parado e o andar que você escolher entre os do arquivo. Os pés caem no ponto das nossas roupas e um andar que sai do lugar fica no lugar.
- **Objeto do cenário.** Mostra o topo e dois lados, como os móveis do mapa. Escolha qual lado fica virado para quem joga.
- Inclinação, quanto se vê por cima, brilho, sombra, contorno e número de cores têm controle. `Voltar ao ângulo do jogo` traz os valores certos.
- `Levar ao montador` abre o `Montar objeto` já com tamanho, quadros e tempos. Lá a Forge mede a inclinação e o acabamento, e você diz de onde veio a arte.
- O modelo é lido e desenhado na página e não sai do seu computador. Limite de 80 MB e 400 mil faces. Arquivo com compressão própria precisa ser exportado de novo sem ela.
- Modelo de outra pessoa segue a licença dela, como qualquer arte: o crédito vai em `docs/CREDITS.md`.

`static/model3d.js` faz tudo, sem biblioteca.

### Terra podre e cripta infestada (O1170)

O lote do par 125 traz 135 peças feitas por código. No editor de mapas elas são os temas `Terra podre` e `Cripta infestada`, com chão, paredes,
bordas e enfeites próprios. Os fios, drenos e cascatas de ácido são colocados à mão: a cascata vai no piso a sudeste da parede.
O par 125 ainda não foi montado, então o jogo não mostra essas peças.

### Abismo e céu astral (O1121)

O lote do par 123 já traz 123 peças feitas por código: os chãos, bordas, pontes, paredes e enfeites de dois ambientes. No editor de mapas eles são os temas `Abismo em brasa` e `Céu astral` de qualquer gerador, as paletas `Cinders abyss` e `Cinders astral heaven` e palavras do painel de cenários (`abismo com carne`, `astral com nuvem`).
Sem o par 123 os mapas abrem, mas estas peças aparecem sem desenho. Um par de teste montado em `Montar objeto` mostra tudo.
As peças se redesenham com `client/tools/sprites/gen_two_realms.py make --write`. Não mude o desenho delas pela tela: a próxima rodada do gerador põe o seu de volta.

## Desenhar magia (O1079)

Aba `Magias` > uma magia de ataque > `Desenhar magia`. Vale para as magias de ataque com linha nos configs (`attack_kit_config.lua` e `new_spells_*_config.lua`).

1. **Área.** Escolha a forma ou `Desenho livre`: clique e arraste nos quadrados. Um desenho tem até 12 quadros, cada um com tempo, força ou só aviso. Pode virar para onde o jogador olha: desenhe olhando para o norte. `Passar para desenho livre` parte da forma de agora.
2. **Efeitos.** O efeito em cada quadrado, o projétil e o aviso, pelo nome, com a figura ao lado. Os efeitos feitos na Forge aparecem quando existem.
3. **Palco.** A magia toca com os sprites do seu par. A Forge roda o script real e mostra o que o servidor envia.
4. **Dano por nível.** Conta para um personagem comum da classe, de 1 alvo e de 5, com a diferença para o que está gravado. A última coluna compara com a magia mais forte da classe; abaixo de 60% fica vermelha. É estimativa, não medição.
5. **Testar numa cópia** refaz os arquivos gerados e roda as checagens das magias, sem mexer no repositório. Leva cerca de quatro minutos.
6. **Ver diferença e gravar** muda de uma vez o config, `spells_chaos.xml`, `rotation_model.csv`, a área do Livro de Magias e o tipo nos suportes. `Desfazer` volta tudo. Depois, `Refazer gerados` atualiza os dados do cliente, as prévias e as rotações, em cerca de um minuto.

- **Script próprio.** Uma magia cujo script faz a própria área não troca de forma aqui. Os números e os efeitos mudam.
- **Preso.** Recarga e nível das magias novas são do lugar delas na classe. A tela mostra o campo travado.
- **Textos.** A frase da magia no script e nos textos do jogo não muda sozinha. A tela lembra.
- `core/spelldraw_store.py` grava, `spelldraw.lua` pergunta às regras do servidor, `static/spelldraw.js` desenha. `static/spell_shapes.js` tem as mesmas áreas do servidor, conferidas por `spelldraw_test.py`.

## Montar NPC (O1082)

Aba `NPCs` > `+ Novo NPC`. Um NPC feito aqui tem o botão `Conversa e loja` na ficha.

1. **Quem ele é.** Nome, aparência com as quatro cores e onde fica: um ponto do mapa ou ao lado do templo de uma cidade. `Usar o ponto do editor de mapas` pega o lugar que está na tela do editor. `Só neste mapa` serve para um NPC que não existe em outro mundo.
2. **Conversa.** Cada resposta ouve palavras do jogador, em inglês e português. Uma resposta pode ter outras depois dela. `+ Pergunta de sim ou não` monta as duas de uma vez. Palavra entre chaves vira um link que o jogador clica.
3. **Preço e ação.** Uma resposta pode pedir nível, ouro e itens que empilham. Ela pode levar o jogador a um lugar, curar, dar itens ou abrir uma janela dos NPCs de serviço. Ninguém viaja em luta.
4. **Loja.** O que ele vende e o que ele compra, com busca de item. Um item sem nome no repositório pede o nome em inglês.
5. **Conversar com ele.** A página fala com o NPC pelo script do próprio jogo (`npctalk.lua` roda `forge_npc.lua`). Dá para mudar a língua, o nível, o ouro e a luta.
6. **O que impede a gravação.** Fala sem português, termo fora do glossário, palavra oferecida que ninguém ouve, item de graça, ouro sem fim contra todas as lojas do jogo e contra o Loot Buyer, nome repetido.
7. **O que muda.** Uma linha de `forge_npcs_config.lua`, o XML, um script de duas linhas e as traduções. O nome não muda depois de gravado. `Apagar NPC` tira a linha e os dois arquivos, e as traduções ficam.

Chega ao servidor na próxima atualização, pelo passo `forgenpcs` do `install_all.py`. `Testar numa cópia` roda as checagens de NPC, preço, nome e tradução.

`npcmaker_test.py` faz um NPC numa cópia, confere com os testes do servidor e desfaz tudo.

## Saque em massa (O1084)

Aba `Itens` > `Saque em massa`. Dá dono aos itens prontos que ninguém entrega. A aba `Saúde` também abre esta tela, no botão `Distribuir`.

1. **Itens.** Os desenhos de saque dos pares 108 e 113, os equipamentos que ninguém entrega e os objetos do montador. Cajados, armaduras e frascos avisam que são só desenho, sem atributos.
2. **Quem recebe.** Faixa de nível, quantos monstros por item, chance e quanto do ouro da hora cada item vale. O tema do item escolhe a família do monstro, ou você escolhe. Dá para ficar só nos monstros do mundo da campanha. Vale para monstro nosso e do jogo base.
3. **Conferir.** Cada monstro mostra os itens, a chance, o preço e o ouro a mais por hora, pelas regras do próprio servidor (`lootplan.lua`). Nenhum passa de 5%.

Item novo recebe um preço que cabe no limite. Item que já tem preço fica com ele e cai menos. `Gravar saque` muda `forge_loot_config.lua` e `item_price_rules.csv`, e refaz a tabela de preços.
Nenhum arquivo de monstro muda. Chega ao servidor na próxima atualização.

`core/file_plan.py` e `static/maker.js` são a parte comum das telas que gravam vários arquivos: diferença, cópia de teste, gravação e desfazer.
`lootplan_test.py` distribui, grava numa cópia, refaz os preços e roda os testes do servidor.

## Calendário (O1087)

Aba `Calendário`. Temporadas, invasões e eventos numa linha do tempo, no horário de Brasília.

- **Ano:** uma linha por festa, temporada e ciclo, com as datas do lançamento e um ponto vermelho em cada choque de horário. Clique leva à semana.
- **Semana:** os eventos por hora. O que se choca fica com contorno. Clique abre a config daquele evento em `Créditos` > `Configs Lua`.
- **Caem juntos ou com menos de 1 hora:** cada par de eventos que disputa o jogador ou começa com menos de 1 hora de diferença, quantas vezes no ano e quando.
- **Bônus que se somam:** os dias em que experiência ou saque de dois eventos se multiplicam.
- **E se o lançamento fosse em:** mostra a temporada, o PvP, a Torre e o aniversário a partir de outra data. Nada é gravado.

As horas saem dos scripts do próprio servidor (`calendar.lua`), inclusive o dia sorteado de cada invasão surpresa. Os betas vêm do calendário do site. A aba só lê.
Código: `core/calendar_store.py`, `static/calendar.js`, `calendar_test.py`. Um evento novo do servidor precisa de uma linha em `calendar.lua` e outra em `KINDS`.

## Nova caçada (O1086)

A aba `Nova caçada` monta uma caçada inteira em seis passos e grava tudo de uma vez.

1. **Ideia:** nome, faixa de nível e tema, ou um lugar que já existe na campanha.
2. **Lugar:** tamanho, andares, capítulo e monstros. A Forge sugere os monstros pelo nível e procura espaço no mapa sozinha. `Montar o mapa` gera a zona de verdade e audita.
3. **Saque:** itens que nenhum monstro derruba hoje, com o preço calculado pelo ouro da hora. É opcional.
4. **Missão:** matar as criaturas, vencer o inimigo do fim e voltar à Arquivista. Os textos vêm com um rascunho nas duas línguas.
5. **NPC e cena:** alguém na cidade mais perto que fala do lugar e do inimigo, e uma cena na primeira vez que o jogador acha a zona. Os dois são opcionais.
6. **Conferir:** teste numa cópia, uma diferença só, um desfazer só. Depois a tabela de preços é refeita e o painel de publicar abre com título e texto.

- O inimigo do fim é uma versão forte e com nome de um monstro da zona. Chefe com luta própria fica no fim de um capítulo e se faz na aba `Campanha`.
- A missão só aparece no jogo quando o mundo novo da campanha for instalado.
- `Tirar a missão` guarda o lugar de memória dela, que nunca é usado de novo. A zona e o saque continuam nas abas deles.
- Código: `core/hunt_store.py`, `huntmaker.lua` (as regras do servidor), `static/huntmaker.js`, `hunt_test.py`. No servidor: `server/README.md` "Forge hunts (O1086)".

Um lugar novo pede também o nome em inglês, que aparece para quem joga em inglês.

**Pela frase (O1152).** O primeiro passo tem uma caixa de texto. Escreva, por exemplo, "pântano amaldiçoado, nível 300 a 350, com mortos-vivos e um rio, chefe Old Mirethroat" e clique em `Montar pela frase`. A Forge preenche os seis passos, mostra o que entendeu e diz quais palavras não usou.

- O nível é obrigatório. O resto tem um valor padrão: tema, tamanho, andares, água, platôs, criaturas, nome do lugar, nome do inimigo e quantos matar.
- Nada sai do computador e nenhuma IA é usada. As palavras em português e inglês ficam em `data/hunt_words.json`. Uma palavra nova entra lá.
- O chefe da frase é o inimigo do fim da missão, uma versão forte de um monstro da zona. Uma luta própria se faz na aba da luta por fases.
- A zona nova entra pelo nível, no meio das outras do capítulo.
- Código: `core/hunt_words.py`. O NPC e a cena passam pelos mesmos montadores das abas NPCs e Cutscenes, e se mudam lá depois de gravados.

## Campanha (O1085)

Aba `Campanha`. Capítulos, zonas, monstros, cidades e chefes do mundo gerado, numa tela só. Grava `campaign_world.json`.

1. **Lista.** Os capítulos com suas zonas. `+ Zona` põe uma antes da zona do chefe. O nome do capítulo abre a cidade: nome, casas e lojas.
2. **Mapa.** Onde cada zona fica e por onde se chega. Uma zona nova pode não caber. `Procurar outro encaixe` muda a semente até todas caberem, e então o mundo inteiro muda de lugar.
3. **Zona.** Nível, tamanho, andares, bioma, rio, platôs, cachoeira, ruínas, chefe e monstros. Ao lado aparecem o golpe mais forte, a passagem da zona anterior e quantos jogadores cabem.
4. **Montar esta zona.** Gera o mapa de verdade em segundos e passa a zona pela auditoria do servidor. As bordas com o terreno em volta só aparecem na auditoria do mundo inteiro.
5. **Auditar o mundo inteiro.** A mesma auditoria da CI. A primeira vez demora vários minutos. As zonas prontas ficam em `tools/forge/out/plan-cache`, então as próximas refazem só o que mudou.

O que impede a gravação: ato da história fora do lugar, chefe sem a sua zona ou com outro nível, zona de capítulo sem chefe no fim, monstro que não existe, zona que não cabe, mais de 90 zonas. Mudar a ordem das zonas troca os pontos de viagem que os jogadores já abriram, e a tela avisa.

O mundo só muda no servidor depois do workflow `World release` e de `Instalar mundo` no app admin.

`campaign_check.py` roda o próprio gerador (`world_campaign.py`) até a hora de montar as zonas, então os números são os do mundo real. `campaign_test.py` testa numa cópia, e `server/tools/campaign_spec_test.py` segura as regras do arquivo.

Cada zona, capítulo e cidade tem também o nome em inglês, ao lado do nome em português. A gravação leva esse nome para a tabela da O1064 (`core/place_names.py`), e um lugar sem ele não é gravado.

## Árvore de passivas (O1089)

A página `Árvore de passivas` desenha a árvore inteira como o cliente e muda os nós.

1. **Achar.** Filtre por classe ou atributo, ou busque por nome ou número. `Enter` leva ao próximo achado. Com uma classe escolhida, o nó mostra o que aquela classe recebe.
2. **Mudar.** Ao lado ficam nome, tipo, atributos, efeitos de maestria, classes, desenho e ligações. `Mover` arrasta um nó. `Ligar` une ou separa dois nós. `Novo nó` cria um nó ligado ao que você clicou.
3. **Conferir.** `tree.lua` aplica as regras do teste de desenho do jogo a cada mudança. Ele recusa um nó em cima de outro, uma linha que passa por um nó, um nó sem caminho até o início e uma classe que perde o acesso. Um atributo maior que o de hoje só avisa.
4. **Testar numa cópia.** Refaz a árvore do servidor e as construções automáticas numa cópia e roda os testes da árvore e oito modelos de balanceamento.
5. **Gravar.** Muda só os nós tocados de `treedata/nodes.lua`. Depois refaz a árvore do servidor, as construções, o wiki e a tabela de keystones.

O poder de uma keystone é código do servidor, então ele não passa para outro nó. Um nó gravado não sai da árvore, porque jogadores podem ter pontos nele. As faixas por classe são de `gen_class_lanes.lua` e aparecem só para leitura.

`tree_test.py` testa numa cópia, com os testes do jogo sobre o resultado.

## Temporada (O1090)

A página `Temporada` põe numa tela só o passe, os desafios, os marcos e os poderes da temporada.

1. **Passe.** Os 50 níveis com o prêmio grátis e o premium. Clique para mudar um prêmio e arraste para trocar dois de lugar. A lista de cosméticos do passe e a descrição da loja acompanham.
2. **Temporada.** Nome, marca, duração e modificador de experiência. As datas de todas se acertam: uma começa no dia seguinte ao fim da anterior.
3. **Desafios e marcos.** Escolha o que fazer e quantos. Os textos em inglês e português saem do alvo.
4. **Poderes.** Até três, só para o que quase ninguém usa. `Calcular` mostra quanto cada classe ganha, com o modelo do servidor.
5. **Criar próxima temporada.** Escolha um tema. O rascunho copia o ritmo do passe, com títulos novos no lugar dos cosméticos, e repete a jornada sem os visuais. Troque o que quiser antes de gravar.

A página recusa o que o jogo recusa: moedas devolvidas diferentes do preço, prêmio repetido, ouro na trilha premium, bônus acima do teto. O teste numa cópia roda os testes e modelos que leem a temporada. Ao gravar, a Forge refaz o wiki, o calendário do site e os cartões de ajuda.

Os pacotes e os prêmios da jornada mudam na página `Configs`. Um prêmio ligado a outro arquivo, como um portal ou um enfeite, fica no nível dele.

Arquivos: `core/season_store.py`, `season.lua`, `season_gain.py`, `static/season.js`. `season_editor_test.py` testa numa cópia, com os testes do jogo sobre uma temporada 2.

## Novidades (O1092)

A página `Novidades` escreve a nota de atualização dos jogadores, em português e inglês lado a lado.

1. **Montar rascunho.** Escolha o dia da última nota. A Forge compara o conteúdo daquele dia com o de agora e lista caçadas, monstros, chefes, magias, itens únicos e NPCs novos, magias que saíram e mudanças de vida.
2. **Completar.** A aba `Mudanças` mostra os commits que mexeram no que o jogador recebe. Um clique põe o texto na nota, e a outra língua você escreve.
3. **Conferir.** Enquanto você escreve, a página avisa o que o jogo recusaria: texto longo, língua faltando, palavra que trocamos, nome proibido. A prévia mostra a nota como no jogo.
4. **Gravar.** Um rascunho fica só com a equipe. Ao desmarcar `Rascunho`, a nota sai no jogo, no Discord e no site na próxima atualização.

Confira se o conteúdo novo já está ligado no servidor antes de publicar: a comparação vê os arquivos, e alguns sistemas ficam desligados por escolha.

Numa cópia do git com histórico cortado, a comparação começa no commit mais antigo, e a página avisa.

Arquivos: `core/news_store.py`, `static/news.js`. `news_test.py` testa com um repositório pequeno e todas as notas que já temos.

## Sons (O1091)

A página `Sons` toca todos os sons do jogo com a força que eles têm nele, e muda o que não agrada.

1. **Ouvir.** Combate, magias, monstros, mundo, eventos, janelas, passos, música e ambiente. `Ouvir uma luta` toca uma luta curta, para julgar o conjunto. O `Volume de escuta` só vale na página.
2. **Volume e espera.** Cada som tem a força em dB e o tempo mínimo entre dois iguais. Nos monstros, o valor vale para todas as famílias.
3. **Trocar um arquivo.** Clique no nome dele, escolha uma gravação do seu computador, arraste na onda para marcar o trecho e corte. O corte sai limpo e nivelado pelo mesmo código dos sons do jogo.
4. **Origem.** Só entra gravação sua ou do Freesound com licença CC0. Os créditos do jogo e do site acompanham a troca.
5. **Voz de cada monstro.** Escolha a família de sons de cada um dos monstros.

A troca de um passo acerta o ganho daquele chão, para todos os chãos soarem iguais. Músicas, ambientes, avisos e o peso do golpe são feitos por código, então só tocam. A troca de arquivo precisa do ffmpeg e do numpy.

O teste numa cópia roda os testes de som do cliente e as checagens dos geradores. Ao gravar, a Forge refaz os níveis, as vozes e os créditos.

Arquivos: `core/sounds_store.py`, `static/sounds.js`. `sounds_test.py` testa numa cópia, com uma gravação nova em cada tipo de som.

## A cara da Forge (O1095)

- As páginas ficam no menu à esquerda, em quatro grupos: `Conteúdo`, `Mundo`, `Arte` e `Conferir`. O botão no alto encolhe o menu para só ícones, e a escolha fica guardada neste computador.
- Monstros, itens e NPCs mostram a figura na lista quando o par está carregado.
- Os títulos usam a letra do jogo, lida de `client/fonts-src/Cinzel`. O resto usa a letra do sistema.
- Uma página nova entra em `TABS` de `static/forge.js` com o grupo em `g` e um desenho em `ICONS`.

## Refinar uma sprite (O1088)

Aba `Sprites` > uma sprite > `Refinar`. Melhora a figura ou cria uma variação, e mostra antes e depois nas quatro direções.

1. **Por código, sem custo.** Tira pixels soltos, acerta contorno, luz, paleta, inclinação e respiração. Vale para qualquer sprite do catálogo. Se o conserto piorar as medidas, a tela avisa antes de você guardar.
2. **Redesenhar com o gerador.** Escolha os atalhos, escreva o que mudar e marque o lugar com a caneta vermelha. `Preparar o pedido` monta a folha e o texto de cada direção, e nada é enviado ainda.
3. **Custo.** O botão diz quantas imagens vai gerar e pede a sua confirmação. Cada imagem é cobrada na sua conta, mesmo quando não serve. Comece por `Gerar só o sul primeiro`.
4. **Antes e depois.** Andando e parado, com as medidas do padrão. As direções que você não pediu ficam iguais, e a nova usa as cores delas.
5. **Guardar no catálogo.** O resultado vira uma sprite nova, pendente, só neste computador. Aprove e use `Montar como roupa do jogo`.

- Só sai arte nossa das pastas de `OWN_ART` em `gemini_redraw.py`, igual à do último commit. As outras pastas só têm o conserto por código.
- A chave é a variável `GEMINI_API_KEY` do computador, definida antes de abrir a Forge. A tela não pede nem mostra a chave.
- Os atalhos cuidam do lado que o rosto olha. Confira isso no resultado: a Forge não mede os olhos.
- Uma sprite de classe tem máscaras de cor e addons na mesma folha. Eles não vão junto.
- Se o pedido traz uma cor nova, ela fica, e a tela diz quais direções faltam gerar para a sprite inteira combinar.
- Um clique durante o carregamento da aba vale para a sprite clicada, nunca para a anterior.
- `core/refine_store.py` faz tudo, `static/refine.js` desenha, `refine_test.py` testa com um gerador de mentira.

## Saúde do conteúdo (O1081)

Aba `Saúde`. Junta num lugar o que falta, o que ninguém usa e o que está quebrado. Lê o repositório na hora, em cerca de um segundo.

- **Faixas com pouca caçada:** quantas caçadas servem cada faixa de nível, no mapa de hoje e no mundo da campanha. Menos de 3 vira linha.
- **Quebrado:** ficha de monstro com erro, texto sem tradução ou com campos trocados, NPC sem script, laço de ouro.
- **Sem uso:** monstro que não nasce em lugar nenhum, equipamento que nenhum monstro, loja ou receita entrega, desenho de saque que veio com o par e está parado, magia de ataque fora de todas as rotações.
- **Incompleto:** chefe sem luta própria, chefe sem nome em português, item único sem efeito ou sem texto.

O botão de cada linha abre a ferramenta que resolve. `Está certo assim` tira a linha da conta só neste computador, em `tools/forge/out/health_fine.json`. `Mostrar os que estão certos` traz de volta.

- A magia conta como usada quando o Auto setup a tem em algum nível, nas rotações, nas variações ou como suprema. As situacionais ficam em `server/data/spells/rotation_situational.csv`, com o motivo.
- Chefe é quem tem a marca `isboss`. Os da incursão e dos eventos lutam pelo script deles e não entram na lista. As magias supremas ficam fora das rotações por regra.
- A origem dos equipamentos vem das auditorias do servidor, `weapon_coverage.lua` e `gear_coverage.lua`, lidas por `health.lua`.
- `core/health_store.py` faz as listas, `static/health.js` desenha. `health_test.py` testa no repositório e num pequeno com um defeito de cada tipo.

## Luta por fases (O1080)

Aba `Monstros` > um chefe > `Luta por fases`. Abre a luta do chefe em `boss_mechanics_config.lua`, ou um começo com dois ataques para o chefe que ainda não tem.

1. **O que dá para pôr.** Ataque marcado (12 formas), golpe especial (canalização com totem, círculo para dividir, esconder atrás do pilar), ajudantes, fases com outro elemento, acúmulo e fúria. Um golpe pode aparecer só em algumas fases.
   - **Tiros que andam (O1352).** O aviso marca o caminho. Depois os tiros cruzam os tiles um a um. Escolha quantos, quantos vão em jogadores, o tempo por tile, a largura e quantas vezes voltam na parede. A arena mostra os tiros andando.
2. **Pela vida do chefe.** Cada mecânica é uma faixa entre 100% e 0% da vida. Arraste para mudar quando começa, clique para editar.
3. **A luta inteira.** A Forge joga a luta com as regras do próprio servidor: quando cada golpe sai, quanto tempo avisa, quem consegue sair, quando os ajudantes morrem e quando o chefe morre. A arena toca a luta com os efeitos do par. Clique na linha do tempo para ir a um momento.
4. **Avisos.** Um golpe novo pede o aviso em inglês e em português. `%s` é o nome do chefe. A tradução entra em `i18n_strings.lua` junto.
5. **O que para a gravação.** As regras de `boss_mechanics_test.lua`: dano de 1% a 60% da vida, um jogador sozinho consegue nas lutas feitas para um, a luta não fica mais longa do que a vida compensa.
6. **Testar numa cópia** roda os testes e os modelos dos chefes, em cerca de um minuto. `Desfazer` volta tudo. `Refazer gerados` atualiza a wiki e o editor de mapas.

- **Vida do monstro.** A Referência só diz ao servidor quanto a luta deve durar. A vida fica na ficha do monstro.
- **Sistema próprio.** Os chefes Ascended, o Cinderheart e o chefe da guilda têm ataques marcados do sistema deles. Aqui ficam só os golpes a mais.
- **A sala** se confere no `Editor` de mapas, na parte de chefes (O1068).
- `core/bosses_store.py` lê e grava, `bossplay.lua` joga a luta com `boss_mechanics_core.lua`, `static/bossfight.js` desenha. `bosses_test.py` testa numa cópia.

## Testar no jogo (O1076)

Botão `▶ Testar no jogo`, no alto. Sobe um servidor neste computador com o que está gravado e abre o jogo no lugar.

1. **Uma vez:** baixe o pacote completo do jogo, o que tem `server`, `mariadb` e `client`. Em `forge.json`, escreva a pasta em `"game_dir"`. A Forge só lê essa pasta. O teste roda numa cópia, em `tools/forge/play/`, com um banco só dela.
2. **O alvo é a aba aberta.** Monstro: aparece na sua frente. Item: vai para a mochila. Magia: aprendida, com a classe e o nível certos. NPC: você chega ao lado dele. `Editor`: o pedaço do mapa em volta da seleção ou da câmera, com os monstros; também pelo botão direito, `Testar no jogo daqui`.
3. **Primeira vez:** cerca de um minuto e meio. Depois, uma mudança de monstro ou script leva segundos. Uma mudança que passa pela instalação refaz a cópia em cerca de um minuto.
4. **Enquanto joga:** encher vida, vida sempre cheia, equipamento da classe, criar e tirar monstros, ir para uma posição. O painel mostra os erros do servidor.
5. **Conta:** `forja`, senha `forja`, personagem `Forja Teste`. O cliente entra sozinho quando o pacote tem o módulo `test_forgeplay`; num pacote mais antigo, entre à mão.

- **Só neste computador.** O servidor e o banco atendem em 127.0.0.1. O módulo do cliente recusa outro endereço.
- **Missão** não tem alvo próprio: vá até o NPC ou a posição dela.
- **Feche** pelo painel. Fechar a Forge não fecha o servidor de teste, e ela o acha de novo ao abrir.
- `core/play_store.py` faz a cópia, liga e fala com o servidor. `playtest/forge_play.lua` e `forge_play_core.lua` só existem na cópia. `play_test.py` testa sem servidor.

### Cutscenes (O1151)

A aba **Cutscenes** monta uma cena numa linha do tempo. O palco toca a cena como o cliente toca.

1. Escolha uma cena, ou um modelo em **Nova cena**: vazia, chegada a um lugar, alguém fala com você, o chefe aparece.
2. Ponha passos no ponto da linha: faixas pretas, escurecer, tremer, câmera, legenda, figura, andar, virar, falar, sumir e efeito.
3. Arraste um bloco para mudar a hora dele. Puxe a ponta direita para mudar a duração. As setas do teclado movem 0,1 segundo e Delete tira o passo.
4. Clique no palco para escolher o lugar do passo selecionado. O lugar vai até 7 tiles para o lado e 5 para cima ou para baixo do jogador.
5. Em **Quando toca**, escolha o momento: primeira entrada, um nível, uma zona descoberta, o fim de um ato ou o chefe de um ato vencido. Sem momento, só o comando `/cutscene CHAVE` toca a cena.

- **Sobre o mapa aberto** põe a cena no lugar que você está olhando no Editor.
- **Aparência de** copia a aparência de um monstro ou NPC.
- Toda fala pede inglês e português. A cena precisa terminar com a câmera no jogador, sem faixas e com a tela clara.
- Uma cena com momento toca uma vez por personagem. Quem já passou do momento não a vê.
- São 30 números de cena. O número de uma cena tirada não volta a ser usado, porque ele marca quem já viu.

Para ver no jogo, grave, abra **Testar no jogo** e digite `/cutscene CHAVE`.
Partes: `core/cutscene_store.py`, `sceneplay.lua`, `static/cutscenes.js`, `static/cutscene_play.js`. Teste: `python3 -I tools/forge/cutscene_test.py`.

### Raides e eventos (O1150)

A aba **Raides e eventos** edita o conteúdo de grupo. O desenho das salas, os tempos e as ondas saem das regras do próprio servidor.

- **Masmorras:** tema, salas, monstros, chefe, vida por dificuldade e prêmio. O desenho mostra a entrada, os grupos e o chefe, e a tabela diz quanto leva uma corrida em cada dificuldade.
  - **Ajustar sozinho** acha um desenho com 100 monstros ou mais e acerta a vida do chefe e dos monstros para o tempo das outras masmorras.
  - **Nova masmorra** começa por uma cópia. Dê um nome, um nível, um tema, um chefe e os monstros. Ela entra na fila das masmorras quando o servidor atualiza. Há 11 lugares livres. A arte da janela é a genérica.
  - O nível das cinco masmorras de hoje é fixo, porque conquistas, textos e balanço dependem dele.
- **Raide:** clique na sala do chefe. Fases, mecânicas, gritos, corredor, equipamento e prêmios. Texto novo pede o português ao lado. A ordem dos chefes é fixa. A vida e os ataques ficam na ficha do monstro.
- **Invasões:** facções, comandantes, ondas e prêmios. Escolha o lugar e o número de defensores para ver cada onda. **Nova facção** entra no sorteio e não dá reputação.
- **Mini-eventos:** ordem, duração, ouro, goblins, lugares e campeões, com cinco dias de agenda.

O que quebraria uma regra do jogo aparece em vermelho e não grava. **Testar numa cópia** roda os testes e os modelos que leem o arquivo.
Partes: `core/groups_store.py`, `groupplay.lua`, `static/groups.js`. Teste: `python3 -I tools/forge/groups_test.py`.

### Laboratório de builds (O1155)

A aba **Builds** monta dois personagens lado a lado e compara dano, vida e o tempo em cada chefe. Ela só lê o jogo.

1. Escolha a classe e o nível de cada lado. O que ficar sem escolha segue o personagem comum daquele nível.
2. Escolha a árvore pronta, a rotação de magias ou até cinco magias uma a uma, três pedras-chave, cinco cartas, três joias e os itens únicos.
3. A tabela mostra a diferença, as barras mostram de qual magia vem o dano, e a lista mostra o tempo em cada chefe perto do nível.
4. **Melhores combinações** testa toda árvore pronta com toda rotação e uma pedra-chave.

- As contas são dos modelos de `server/tools`: `class_dps_model.py`, `survival_model.py`, `rotation_sim.py`, `keystone_model.py`, `card_set_model.py` e `tree_jewels_model.py`. São estimativas, não medidas no jogo.
- Ficam de fora as passivas próprias dos itens únicos, o roubo de vida e de mana, e os efeitos de item que a tela lista. A varinha de um mago só conta pela magia que dá.
- Abaixo do nível 600, mais ou menos, os modelos não têm caçada medida em toda faixa. Nesse caso o tempo de vida aparece como sem medida.
- Código: `build_lab.py`, `core/build_lab_store.py`, `static/buildlab.js`, `build_lab_test.py`.

### Montador de itens únicos (O1156)

Aba Itens, botão Montar único. O editor de únicos que já existia muda atributos um a um. O montador cria um item inteiro.

1. Escolha uma peça livre dos pacotes de itens. Ela dá o visual, o tipo e o peso. Uma arma só acerta com as classes e a partir do nível da peça.
2. Escolha o nível, as classes, o nome e o texto nos dois idiomas.
3. Os números vêm sugeridos: os da peça naquele nível, um quarto a mais, e os extras do único mais próximo. Ao lado de cada um aparece o que os únicos parecidos têm, e "acima" quando passa deles.
4. Escolha o efeito especial entre as famílias do servidor e mude os números dele. O texto aparece como o jogador lê. O montador recusa um efeito fora do limite que o jogo aceita.
5. Escolha quem larga e com que chance.

Medir a força veste o item num personagem de cada classe, com a conta do laboratório de builds, e compara com os únicos do mesmo lugar e faixa. Essa conta não inclui o efeito especial.

Testar numa cópia roda os testes de itens do servidor. Gravar escreve quatro arquivos, dentro de marcas próprias, e refaz o Codex, a wiki e os textos. A figura da wiki só é refeita com Pillow e numpy instalados. Um item feito aqui pode ser mudado ou tirado aqui. Quem já tem o item fica com ele.

O item só aparece no jogo depois da atualização do servidor, e só com o par da peça (100 ou 113) ou mais novo.

### Mapa de ligações (O1157)

Aba Ligações. Procure um item, um monstro ou um NPC pelo nome ou pelo número. A página mostra todos os lugares do jogo que citam ele: saque, missões, chefes, masmorras, mapa, lojas e registros.

- O desenho mostra quem aparece junto dele. Um clique num vizinho troca o centro, e o caminho fica no alto para voltar.
- A página diz quantos lugares precisam de ajuste se ele sair do jogo. Tabelas de nomes, sons e figuras ficam em Registros e não contam.
- Abrir leva à ferramenta que edita aquele lugar.
- Um número igual que pode ser outra coisa, como um tempo ou uma vida, fica na lista Talvez.

A busca lê os arquivos Lua, csv, json e xml do servidor. Arquivos gerados ficam de fora, porque a fonte deles já aparece. O mapa `.otbm` e o cliente não entram. Nada é gravado.

### Jornada do jogador (O1158)

Aba Jornada. Mostra o que abre em cada nível, do 1 ao 2500, numa linha de horas de jogo ou de níveis: sistemas, história, caçadas, fendas, masmorras, waystones, chefes, metas e as magias de uma classe.

- As faixas escuras são os trechos longos sem novidade. O tamanho mínimo é seu, em horas, e você escolhe o que conta como novidade.
- A tabela diz o que veio antes e o que vem depois de cada trecho.
- Mundo troca entre a campanha e o mapa antigo.
- Um sistema desligado aparece como círculo vazio e não conta.

As horas vêm do modelo de níveis do servidor, para um jogador comum sozinho. Elas não foram medidas no jogo. Nada é gravado.

Um sistema novo com `minLevel` no config precisa de uma linha em `SYSTEMS` de `journey.lua`. O teste avisa.

### Artesanato e coleções (O1159)

Aba Artesanato. Cada sistema mostra seus números e o que eles pedem de um jogador no nível escolhido: abates, ouro e horas. Estão ali orbes, gemas, essências, runas de encaixe, cubo de receitas, forja de raridade, troféus, joias da árvore, álbum de almas e conjuntos de cartas.

- Mude um número e a conta se refaz, com o valor de antes ao lado.
- A garantia do Divine e a das joias acompanham a chance sozinhas.
- Testar numa cópia roda os testes e os modelos do servidor que leem aqueles arquivos.
- Gravar muda só aqueles números, com backup, e refaz os arquivos gerados. Desfazer volta atrás.
- Cartas e Receitas das mesas são para consulta. Um item abre no mapa de ligações.

As contas usam a caça comum: os abates e o ouro por hora dos modelos do servidor e a mistura de monstros mágicos, raros e lendários. Bônus de achado, eventos e baús ficam de fora, então o tempo real costuma ser menor. As receitas das mesas são do jogo base, e a Forge não muda elas.

### Loja e passe (O1160)

Aba Loja, em três partes.

- **Vitrine:** os destaques de cada semana, já sorteados como o servidor vai sortear, pelas próximas oito semanas. Dali se muda quantos são, o desconto e o que entra no sorteio. As promoções e a marca de novidade têm data de começo e de fim.
- **Ofertas e preços:** cada oferta com o preço, o que ela dá e o botão Tirar da loja. O provador veste a peça no personagem, nas quatro direções.
- **Passe:** o que se compra do passe. A trilha e os prêmios ficam na aba Temporada.

A cada mudança, as regras de preço do servidor respondem embaixo: desconto fora do limite, coin que vira ouro, oferta que dá poder. O preço de uma aparência é livre, de 80 a 800 coins. Os preços do Pacto, do Premium, dos pacotes, dos serviços e dos consumíveis foram aprovados um a um, e um teste do servidor guarda cada valor.

Asas, capas e peças de cabeça compradas têm o preço na tabela da arte, e aqui ele só aparece. Os trajes e montarias vêm de uma lista gerada: a Forge grava o preço na lista e também na ferramenta que a gera. Os pacotes de coins em dinheiro não estão nesta aba.

### Conquistas, títulos e contos (O1161)

Aba Conquistas, em três partes.

- **Conquistas:** a lista inteira, nos dois idiomas. Uma conquista nova espera por uma de três coisas: abater um monstro certo número de vezes, chegar a uma zona da campanha ou terminar um conto. A Forge escreve um primeiro texto, e você muda à vontade. Dali saem também os pontos, o título do jogador e a recompensa.
- **Títulos:** cada título do jogo com o sistema que o dá. Os que saem de mais de um sistema aparecem primeiro.
- **Contos:** cada conto com o nível, os passos e a conquista dele. Um conto novo nasce na aba Nova caçada.

No abate, conta todo jogador que feriu o monstro. O bicho invocado conta para o dono. Quem já terminou o conto ganha a conquista no próximo login. Abates e zonas visitadas contam a partir da instalação.

Uma conquista tirada da lista guarda os pontos de quem já ganhou, e o nome interno dela nunca volta a ser usado. Só as feitas aqui podem sair.

### Tarefas e ideias (O1162)

Aba Tarefas: um quadro com quatro colunas, Chegou, A fazer, Fazendo e Feito. Cada cartão muda de coluna arrastando ou pela lista embaixo dele.

- **Suas tarefas:** o botão Nova tarefa.
- **Relatos dos jogadores:** no app admin, Painel > Bugs e sugestões > Copiar tudo. O texto colado traz os relatos feitos no jogo, com o lugar no mapa, e os bugs e as sugestões do Discord. Colar de novo só atualiza: o que o servidor encerrou vai para Feito ou Não vai entrar, e o que você escreveu fica.

Em cada cartão há botões com a ferramenta que resolve. A Forge procura no texto nomes de item, monstro, NPC, magia, zona e conto, e depois palavras do assunto. Um relato com lugar abre o Editor naquele ponto. Se ela errar, escolha a aba dentro do cartão.

Um bug do Discord em Feito ganha o botão Publicar a correção. Quando o servidor atualiza, o bot fecha o bug e responde aos jogadores. As sugestões se decidem na mensagem do bot no Discord.

O quadro fica em `tools/forge/out/ideas.json`, só neste computador. A lista não traz nome, conta nem endereço de jogador.

### Estúdio de divulgação (O1163)

Aba Divulgação: a imagem e o texto de um post sobre uma zona da campanha, um chefe ou monstro, ou um item único.

- **Imagem:** quadrado, retrato, story, paisagem e faixa de perfil, com o logo e as letras do site. A figura vem do par do cliente. Numa zona, você escolhe até três monstros.
- **Fundo:** o castelo do site, uma imagem sua ou a vista do mapa aberto no Editor.
- **Texto:** um primeiro rascunho com os dados do jogo, em português e em inglês. A Forge avisa se o texto cita outro jogo ou usa uma palavra que o projeto trocou.

A data do beta vem de `website/tools/promo_source.json`, com o aviso de data prevista. Ela sai com um clique.

A Forge não publica nada. Você salva a imagem, copia o texto e posta. Precisa de Pillow e numpy. O fundo que você mandou fica em `tools/forge/out/studio`.

### Janelas do cliente (O1164)

Aba Janelas: as janelas do cliente, desenhadas com as imagens e as letras do jogo.

- **Mudar:** arraste uma peça, puxe o canto dela, use as setas ou escreva os valores ao lado. Dá para trocar cor, letra, texto e esconder.
- **Computador e celular:** cada vista tem a sua tela. O que você muda na vista do celular vale só nele.
- **Texto:** vai nos dois idiomas. A página avisa quando o mesmo texto aparece em outras janelas.
- **Avisos:** a página diz quando a mudança faz um texto não caber, uma peça sair da janela ou um botão ficar pequeno para o dedo.
- **Estilos:** muitas peças vêm de um estilo comum. A página abre o estilo, e mudar nele muda todas as janelas que o usam.

O que o jogo cria enquanto roda não está nos arquivos: listas, itens e números aparecem vazios. A página não cria nem apaga peças, porque o código do jogo procura cada uma pelo nome.

`Testar numa cópia` roda os testes da janela e as conferências do cliente. O jogo recebe a mudança no próximo pacote do cliente.

A posição segue as regras do motor (`static/window_layout.js`) e o teste compara com uma foto do cliente. Os estilos do cliente base não estão no repositório: os números deles ficam em `data/window_base.json`.

### Histórico (O1154)

A aba **Histórico** mostra qualquer conteúdo como era e como está agora, e devolve só a parte que você escolher.

1. À esquerda ficam as mudanças ainda não publicadas e as últimas publicações, com os arquivos de cada uma. A busca acha qualquer arquivo pelo nome.
2. Ao abrir um arquivo, a comparação é com a versão anterior. Em **Comparar com** estão as outras versões do Git e os backups que a Forge fez antes de cada gravação.
3. Cada mudança é uma parte com nome, como `profiles > hollow rider`. Números e textos aparecem lado a lado, itens com o nome, aparências e imagens desenhadas, sons para ouvir.
4. Marque o que deve voltar. `Testar numa cópia` roda as checagens daquele tipo de conteúdo. `Voltar` mostra a diferença e grava com backup, e o Desfazer do alto vale aqui também.

- Uma parte que sozinha deixa o arquivo quebrado é recusada. Marque também a vizinha.
- Um arquivo apagado volta inteiro. Imagem e som também voltam inteiros. Algumas imagens têm a soma guardada num arquivo `.sums` ao lado, que precisa voltar junto.
- Arquivo gerado não volta por aqui. Volte o arquivo de onde ele sai, e o Publicar refaz o gerado.
- Código: `core/history_store.py`, `static/history.js`, `history_test.py`.

### Economia (O1153)

A aba **Economia** responde: se eu mudar este saque ou este preço, quanto ouro o servidor tem daqui a algumas semanas? Ela não grava nada.

1. A comparação é entre o jogo publicado, na `main`, e os arquivos como estão no seu computador. Mude um saque ou um preço nas outras abas, grave, e volte aqui.
2. Em **E se?** some hipóteses sem gravar: preço ou chance de um item, saque de um monstro, todo o saque, ouro de fendas e masmorras, imposto do mercado.
3. Em **Quem joga** e **Para onde vai o ouro** estão as suposições: quantos jogadores, quantas horas, quanto gastam. Mude para o que você espera. Se você colou dados novos na aba Jogadores, um botão usa o gasto real com poções.

O resultado mostra o ouro no servidor, por personagem, em horas de caça e criado por semana. Avisa quando o ouro por hora muda 5% ou mais em algum nível e quando um conteúdo passa do limite do jogo.

- O ouro por hora, o conteúdo e o tempo por nível vêm dos modelos do servidor (`loot_model.lua`, `gold_faucets_model.lua`, `progression_model.lua`). O número de jogadores e os gastos são suposições, então olhe a diferença entre as duas linhas mais do que o valor exato.
- O jogador gasta o mesmo tanto de gold antes e depois, porque os preços são fixos. Só o imposto do mercado acompanha o que ele ganha.
- O saque é medido nas caças perto dos níveis da tabela. Eventos, presentes do dia e peças raras vendidas a NPC ficam de fora.
- A cópia do jogo publicado fica em `out/economy`. Código: `core/economy_store.py`, `economy.lua`, `static/economy.js`, `economy_test.py`.

### Jogadores (O1149)

A aba **Jogadores** mostra o que os jogadores fazem de verdade.

1. No app admin, abra Painel, depois Saúde do jogo, e toque em **Copiar para o Forge**. No app do computador: Jogadores, Saúde do jogo, **Dados para o Forge**.
2. Cole o texto na aba e toque em **Ler os dados**.

O que aparece:

- **Onde mais morrem:** os 20 quadrados do mapa com mais mortes. **Ver no mapa** leva até lá no Editor.
- **Caçadas:** horas, monstros e mortes por hora. **Vazia** quer dizer que ninguém caçou e houve quem jogasse no nível. **Mortal** mata três vezes mais por hora que a caçada do meio da lista, com pelo menos 5 mortes.
- **Chefes:** quantas vezes apareceram, caíram e mataram. **Ninguém vence** nunca caiu. **Fácil** caiu 10 vezes ou mais e não matou.
- **Magias:** usos por hora jogada pelas classes que podem usar. **Sem uso** só aparece com 20 horas ou mais jogadas pela classe no nível.
- **Quem mais mata:** os 30 monstros que mais matam.
- **No mapa:** pinta as mortes ou o tempo caçando sobre o mapa aberto no Editor. Abra o mapa que está no servidor. Para um mapa enviado, escolha o nome dele na lista, porque no servidor ele fica em outro lugar.

São só somas, sem nome, conta ou número de pessoas. As últimas 12 leituras ficam em `tools/forge/out/players/`, só neste computador.
Partes: `core/players_store.py`, `static/players.js`, `server/tools/forge_data.py`. Teste: `python3 -I tools/forge/players_test.py`.

### Testar com robôs (O1148)

Na mesma janela, embaixo. Robôs jogam o conteúdo no servidor de teste, e um relatório diz o que acharam. Precisa do `game_dir` acima. O cliente não abre.

- **Mapa:** abra o mapa no Editor e olhe para onde os jogadores chegam. Os robôs andam por tudo e caçam. O relatório mostra os monstros aonde ninguém chega, onde
  travaram, onde morreram, a experiência por hora comparada com a normal do nível e o quanto do mapa foi visto. `Ver no mapa` leva até o ponto.
- **Monstro ou chefe:** selecione na aba Monstros. De 1 a 5 robôs lutam numa arena vazia. O relatório mostra quanto durou, quem caiu, as fases e os avisos que levaram.
- **No mapa:** o caminho dos robôs fica em azul, `!` onde travaram e `✕` onde morreram. Liga e desliga em `Teste com robôs`, nas camadas do Editor.
- **Força:** cada robô tem o dano, a vida, a cura e a defesa do personagem típico da classe no nível, pelos modelos de equilíbrio. Equipamento não conta.
- **Chefe:** a vida é a do arquivo do monstro. Um conteúdo que muda a vida do chefe, como uma masmorra, não entra nessa conta.
- **Mecanismos do mapa (O1166):** os robôs puxam as alavancas na ordem certa, passam pela parede que abre, abrem baús e portas, usam passagens e pisam em
  armadilhas e emboscadas. O relatório diz o que ninguém alcançou, a parede que fecha antes de alguém passar e a porta cujo item não está em nenhum baú dali.
  Nesse último caso o robô recebe o item, para a porta também ser testada.
- **NPCs (O1166):** um robô diz `hi`, pergunta até quatro palavras das que o NPC oferece entre chaves e diz `bye`. Ele não compra, não vende e não responde a perguntas de sim ou não.
  O relatório diz qual NPC não respondeu e qual o servidor não conhece.
- **O trecho testado** tem um limite de tamanho. Um mecanismo com uma parte fora dele não é testado, e o relatório diz qual.

Código: `core/bots_store.py`, `bot_numbers.py`, `playtest/forge_bots.lua`, `static/robots.js`, `robots_test.py`. O login é o de `server/tools/loadtest.py`.

## Atualizar (O1184)

Botão `⟳`, no alto. Fica dourado quando há algo para buscar. A Forge olha ao abrir a página e a cada hora.

- **Buscar tudo** traz a versão nova da Forge e os arquivos mais novos do jogo, e reabre a Forge. A página volta sozinha.
- **Atualizar sozinha ao abrir:** antes de abrir a página, a Forge busca a versão nova e já abre com ela. Só no ramo principal, e só quando dá para avançar sem mexer nas suas mudanças. Sem internet, abre como está. `--no-update` pula uma vez.
- **No seu ramo**, com mudanças suas, ela espera o clique. Se a versão nova mexe nas suas linhas, para e não muda nada, como no Publicar.
- **Arquivos do jogo:** mapa, itens, monstros, NPCs, montarias e o par de sprites, do pacote mais novo do GitHub (`winpkg-N`). São uns 560 MB para baixar e 2 GB no disco, em `tools/forge/out/files/vN`. Os Ajustes passam a usar essa pasta, e a versão antiga é apagada. `Voltar às pastas de antes` devolve as suas.
- Um download parado continua de onde estava. Cada pacote é conferido pelo sha256 do GitHub e só entra em uso inteiro. O mapa que você abriu no editor é uma cópia e não muda.
- Com um trabalho rodando, um mapa sem gravar ou o jogo de teste aberto, a Forge não se reabre e diz o motivo.
- **Programas que faltam** diz o que instalar e como. No Windows, o LuaJIT vem com os arquivos do jogo.
- O download usa o seu `gh`. Sem ele, usa o endereço público, que só funciona com o projeto aberto.
- O pacote completo do `Testar no jogo` (`game_dir`) continua à parte.

Código: `core/sync_store.py`, `static/sync.js`, `sync_test.py`.

## Publicar (O1077)

Botão `Publicar`, no alto. Mostra o que mudou desde a última publicação e leva até o pedido de mudança no GitHub.

1. **Escolha.** Os arquivos vêm em grupos: monstros, itens, magias e outros. `Ver` mostra as linhas. Um arquivo com senha ou chave, e o par de sprites, não podem ir.
2. **Escreva** o título e o porquê. A Forge já sugere os dois.
3. **Checar e publicar.** Atualiza os arquivos gerados, roda as checagens dos grupos que mudaram e o teste do script mexido. Um erro para tudo: nada é gravado no git nem enviado.
4. **PR.** Cria um ramo `forge/...`, envia e abre o PR em rascunho. Mais mudanças entram no mesmo PR enquanto ele estiver aberto. O painel mostra as checagens do GitHub.

- **Só guardar neste computador** faz o commit e não envia.
- **Atualizar com a versão mais nova** traz o que entrou no projeto. Se mexe nas suas linhas, para e não muda nada.
- **Depois de um PR aceito** a próxima publicação começa do ramo principal novo, só com o que veio depois. O que já entrou não vai de novo. Se não encaixa, nada muda aqui e nada é enviado.
- A Forge nunca envia para o ramo principal, nunca reescreve o histórico e não aceita o PR por você.
- O envio usa o login do seu `git`. O PR usa o programa `gh`; sem ele, um botão abre a página do GitHub já preenchida.
- `core/publish_store.py` faz o trabalho, `static/publish.js` desenha, `publish_test.py` testa num repositório temporário.

## Atalhos de teclado

- `Ctrl+K`: paleta rápida de comandos e navegação. Com um mapa aberto no Editor, vai a qualquer coisa do mapa.
- `Ctrl+S`: salvar alterações na aba ativa (mostra diff antes de gravar quando aplicável).
- `Ctrl+Z`: desfazer a última gravação. Se um arquivo dela mudou depois (à mão, por um Atualizar, por outra ferramenta), a Forge recusa, diz o nome dele e não mexe em nada. A gravação continua na lista: volte o arquivo ao que a Forge gravou e desfaça de novo.

## Segurança e privacidade

- Escuta apenas em `127.0.0.1` e valida caminhos via `ensure_under`.
- Só responde pelo nome `127.0.0.1` ou `localhost`. Uma página de outro site não grava nem lê. Uma resposta dada antes de ler o corpo do pedido fecha a conexão, para o resto nunca virar outro pedido.
- Arquivos estáticos, configs Lua, sprites `OWN_ART` e jobs usam listas fechadas (`STATIC_FILES`, `WHITELISTED_OPS_JOBS`, `known_sprites`).
- Nenhum arquivo comprado, doado ou de `study_dirs` sai da máquina; perfis salvos em `tools/forge/data/*_profile.json` guardam apenas estatísticas agregadas (sem caminhos ou nomes externos).
- A Forge não fala com o VPS nem faz deploy automático; operações de produção continuam no app de admin.

### Criar sprites e tiles (O1144)

`Sprites` > `Criar`. Você descreve a peça, escolhe as cores e vê o pedido antes de enviar. Uma imagem do Gemini traz 9 itens ou decorações, ou 4 chãos ou paredes.

- **Item e decoração:** cada opção é cortada para um pixel de arte por pixel, com a borda dura, e posta no lugar certo do tile. A decoração vai até 3 x 3.
- **Chão e parede:** o gerador só desenha a textura. O código fecha a textura nela mesma, faz as 12 bordas do chão e monta as quatro peças da parede, então elas sempre encaixam.
- **O que ele aprende:** a luz e o número de cores das nossas peças, as cores dos nossos sete sets e o que você guarda. Cada peça guardada vale por três e vira uma opção de cores.
- **De onde não aprende:** o par, os pacotes comprados e a biblioteca ficam de fora, porque esses números entrariam no pedido.
- **O que sai do computador:** o texto. Item e decoração podem levar uma folha de estilo de `OWN_ART`, pela mesma trava do Refinar. Chão e parede vão só com o texto.
- **Custo:** cada envio pede confirmação de 1 imagem. Trocar luz e cores depois é de graça.
- **Sem chave:** `Copiar o pedido`, gere na página do Gemini e use `Usar uma resposta que já tenho`.
- **Guardar:** a peça entra no lote aberto do próximo par (`Montar objeto`). Chão e parede também viram pincel em `Minhas`, no editor de mapas. `Desfazer` tira tudo.
- **Personagem ou monstro:** o botão abre a base humana no Refinar, em `Criar variação`.

O corte foi conferido em quatro respostas reais guardadas em `art_import/nb3_tests`: itens, decoração, chão e parede. Os quatro chãos passam em todas as medidas. Uma parede muito escura passa em 10 a 12 de 17, porque a medida espera mais brilho e mais cores do que o tema pede: decida pela figura.
Código: `core/maker_store.py`, `core/maker_art.py` (textura e paredes), `static/spritemaker.js`, `spritemaker_test.py`. As criações ficam em `out/maker/`.

### Revisar, decorar por regras e o ateliê (O1116)

No editor de mapas:

- **Revisar composição** lê a seleção, ou a área à vista, e dá uma nota de 0 a 100. Aponta bordas retas, migalhas de chão, peças iguais lado a lado ou em fila, porta apertada, chão vazio ou cheio demais, subsolo escuro e preto à vista. Corrige um tipo ou todos, com prévia, e recusa a correção que fecharia uma passagem.
- **Decorar por regras** põe coisas no mapa por uma lista sua: o que nasce, em que chão, quanto, a que distância. Começa de um tema. Os conjuntos ficam na sua biblioteca.
- **Recortes guardados** guarda um pedaço do mapa, com andares e criaturas, e mostra a foto dele. Um clique cola em qualquer mapa.
- **Passeio de câmera** passa por pontos marcados, ou pela trilha da seleção, e grava um vídeo.
- **Botão direito** em um tile: `Achar iguais no mapa` e `Abrir no ateliê`. A busca e a troca de itens também escolhem **pela imagem**.
- **Ajustes da borda > Chãos sem borda entre si** junta dois chãos que devem se encostar sem peça de borda.
- Cinco geradores: Palácio espelhado, Fortaleza sobre a lava, Rosto de demônio, Cidade redonda em ruínas e Arena em estrela.
- Se a Forge fechar sem gravar, ela oferece as edições perdidas na próxima vez que você abrir o mapa. Um mapa novo já nasce gravado no disco.

Em **Sprites > Ateliê**:

- Abra um item pelo id. Mude matiz, saturação, brilho, contraste e temperatura, use uma cor pronta ou mexa só em uma faixa de cor. `Ver o original` compara enquanto você segura.
- Pinte por cima com lápis, borracha, balde, conta-gotas, linha e retângulo.
- Se o item é de um chão, tudo vale para o chão inteiro e as 12 bordas. As bordas novas são feitas do próprio chão. `Guardar chão e pincel` cria os itens do próximo par e o pincel em `Minhas`, e o editor de mapas já os desenha antes de o par ser montado.
- Uma textura nossa, em PNG de 32 px de altura, vira chão do mesmo jeito.

A arte do par nunca vai para o repositório. O `objects.json` guarda só a receita: o item de origem, a mudança de cor, o formato da borda e os pixels que você pintou. `client/tools/sprites/forge_recipes.py` desenha a figura na montagem e recusa um par cuja figura de origem mudou.

**Selecionar** (S, O1345): arraste uma área e depois arraste a seleção, ou use as setas. Ctrl+C, Ctrl+X e Ctrl+V funcionam, e a cópia cai no quadro sob o mouse, no mesmo lugar dele.
`Quadro inteiro` com `Colar trocando tudo` copia um quadro por cima de outro. Há também espelhar, virar e girar. Com `Pintar em todos os quadros`, a mudança vale em todos. O número de quadros é o do item de origem.

Um PNG solto em cima de `Montar objeto` ou do ateliê abre direto nele.

## Módulos CLI da Central de Estudo (§10.2)

Cada módulo roda sozinho em modo somente leitura e imprime estatísticas agregadas (sem nomes ou caminhos externos):

```bash
python3 -I tools/forge/core/art_study.py --repo . --json
python3 -I tools/forge/core/fx_study.py --repo . --json
python3 -I tools/forge/core/audio_study.py --repo . --json
python3 -I tools/forge/core/balance_study.py --repo . --json
python3 -I tools/forge/core/text_study.py --repo . --json
```

`art_study.py` e `audio_study.py` aceitam `--study-dir PASTA` (opcional, somente leitura; usa Pillow e `ffprobe` se instalados). `balance_study.py` aceita `--model-json ARQUIVO`.

## Testes

```bash
python3 -I -m py_compile tools/forge/forge.py tools/forge/forge_test.py tools/forge/editor_test.py tools/forge/core/*.py
for f in tools/forge/static/*.js; do node --check "$f"; done
python3 -I tools/forge/forge_test.py
python3 -I tools/forge/lua_form_test.py # configs e missões em formulário
python3 -I tools/forge/objects_test.py  # montador de objetos (numpy e Pillow)
python3 -I tools/forge/editor_test.py   # editor de mapas; as regras em JavaScript rodam com node
```

**Casos de página (O1168).** `page_cases.js` abre o `index.html` de verdade com todos os scripts num DOM pequeno para Node (`page_dom.js`, sem
dependências), contra um servidor da Forge de verdade. `page_run.py` roda os casos a partir dos `*_test.py` de cada área. Um caso novo cabe ali
quando o defeito está no que a pessoa clica ou digita: desfazer, cancelar, colar, trocar de página com algo não gravado.

**Trabalho não gravado.** Uma página que guarda edições se registra em `ForgePages` (começo de `static/forge.js`): `dirty` ou `draft`, e `reload`.
O desfazer, o fechar do navegador e as janelas perguntam ali antes de perder algo. `forge_test.py` falha quando uma página que grava não está registrada.

Os arquivos gerados em tempo de execução (`tools/forge/forge.json`, `tools/forge/data/`, `tools/forge/out/`, `tools/forge/backups/`) são ignorados pelo git.

## Forge em inglês (O1105)

O botão `PT-BR` / `EN` no topo troca os textos de todas as telas. O que você digitou, o código e as diferenças de arquivo não mudam.

As telas são escritas em português. `static/lang.js` troca o que aparece na página com a tabela `static/lang_en.json`. Na tabela, `{}` é um valor que a tela preenche. Quando o inglês pede outra ordem, use `{1}`, `{2}`.

Ao escrever um texto novo em uma tela ou em `core/`:

1. Rode `python3 -I tools/forge/lang_scan.py --missing`. Ele lista os textos sem inglês.
2. Ponha cada um em `static/lang_en.json`.
3. Rode `python3 -I tools/forge/lang_test.py`. O CI reprova um texto sem inglês.

Nomes de monstros, itens e lugares vêm dos arquivos do jogo e ficam como estão lá.
