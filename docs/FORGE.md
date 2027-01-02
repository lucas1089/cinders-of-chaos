# Cinders Forge: plano do editor completo

Dono, 2026-12-20: "Veja se podemos fazer um editor completo assim. Coloque todas as funções que não temos e integre todas em
uma ferramenta só." Depois: "Escreva um .MD com tudo o que seria necessário e ponha no repo primeiro" e "Ainda não comece a
criação".

Status: **Fases 1 a 7 implementadas** em `tools/forge/` (**todas as 16 abas ativas**: Monstros e Loot, Itens, Magias, Vocações e Sistemas, NPCs, Missões, Mapa, Sprites, Looks, Estudar, Calculadora, Textos, Ids, Créditos e Operações Locais, Ajustes e `?`). As escolhas do dono (2026-12-20): app web local, e primeiro monstros e loot.

O plano reúne ideias de duas referências visuais enviadas em capturas de tela em 2026-12-20:
- Um kit completo de criação e edição de servidor e conteúdo em 19 abas: magias, monstros, magias de monstro, NPCs, missões e storages, ações de item, editor de itens, scripts, looks, vocações, raids e tiles, gerador de mapa, gerador de gráficos, site, módulos do cliente, config, calculadora, sprites (dat/spr), ajustes, créditos e ajuda.
- Um estúdio visual de revisão, exportação e refinamento iterativo de sprites e outfits: catálogo com aprovação e amostras de paleta, palco animado em quatro direções, exportadores em um clique, atalhos de melhoria, anotação em caneta vermelha sobre a imagem e fila de execução por agente/script.

Delas vêm só as ideias, escritas aqui com as nossas palavras. Nenhum código, arte, marca ou nome externo entra no repo (`check_names.py`).

## 1. O que é

Um programa só para criar e editar o conteúdo do jogo: monstros, loot, itens, magias, NPCs, vocações, mapas e gráficos.
Cada tela tem quatro partes:
- um formulário;
- uma prévia: a sprite e o texto do jogo;
- as checagens que o CI já roda, chamadas ao salvar;
- a gravação no arquivo certo do repo.

Ele não substitui os nossos scripts: a Forge chama esses scripts. O que não muda:
- **A base não é editada à mão.** A Forge grava só nos nossos arquivos: `server/data/...`, os configs `*_config.lua` e as
  tabelas csv. Uma mudança na base vira uma linha de um `patch_*.py` ou `install_*.py`, como hoje.
- **O CI continua sendo o juiz.** Ao salvar, a Forge roda as mesmas checagens que o CLAUDE.md lista para aquele arquivo e
  mostra o resultado antes do commit.
- **Os arquivos gerados continuam gerados.** Uma tela que muda uma fonte roda o gerador (`gen_*.py`, `gen_*.lua`) logo depois.

## 2. Plataforma (escolha do dono)

App web local, em Python:
- Um servidor em `127.0.0.1` só, sem acesso de fora. A página abre no navegador do PC.
- Só a biblioteca padrão do Python no servidor. O venv fx (numpy, Pillow) só para as sprites.
- A página é HTML, CSS e JS sem framework e sem nada baixado da internet, para funcionar offline.
- Ela roda a partir do checkout do repo no PC do dono, e usa direto os ~300 scripts Python que já temos.

Configuração em `tools/forge/forge.json`, fora do git (`forge.example.json` no git):
- a pasta da base do servidor, só para leitura: `items.xml`, `items.otb` e os monstros da base;
- o par de sprites (`Tibia.dat` / `Tibia.spr`), só para leitura;
- a pasta do repo;
- o idioma da tela, pt-BR ou inglês.

Sem senha e sem chave em arquivo. A tela de gráficos usa as credenciais do ambiente, como `gemini_redraw.py` faz hoje.

### Arquivos previstos

```
tools/forge/forge.py            servidor e API JSON
tools/forge/core/               um módulo puro por tela (ler, validar, gravar), testado sem servidor
tools/forge/static/             index.html, forge.js, forge.css, ícones gerados por script
tools/forge/forge_test.py       testes dos módulos e da API, com fixtures
tools/forge/forge.example.json  modelo da configuração
```

Abrir: `python3 -I tools/forge/forge.py` e o endereço que ele imprimir. Uma linha nova no CLAUDE.md (testes) e em ci.yml.

## 3. As telas: o que temos e o que falta

Legenda: **Temos** são os scripts e checagens que já existem. **Na Forge** é o que a tela já faz (conferido no código em 2026-12-23).
**Falta** é só o que a Forge ainda não faz.

### 3.1 Monstros e loot (fase 1)

- **Temos:**
  - os **318 monstros XML** nossos em `server/data/monster/monsters/chaos/` (18 pastas) e **5 monstros Lua** em `server/data/monster/lua/chaos/`;
  - `tune_monsters.py` (ajustes por tabela) e `fix_monster_xml.py` (a lista de magias, efeitos e flags que existem);
  - `check_content.py`, `audit_monster_loot.py` (Legendary por kill e por hora, defeitos de loot) e `onehit_model.py` (um golpe contra a vida mais fraca);
  - `gen_bounty_pool.py`, as looks (`monster_*_looks.csv`, `audit_idle_looks.py`, `audit_shared_looks.py`);
  - os nomes de item (`base_item_names.csv`, `chaos_items.xml`) e os nomes pt-BR dos bosses (`boss_names_pt.csv`).
- **Na Forge:**
  - **Lista** com busca, filtro por faixa de level, boss / hunt, raça e elemento.
  - **Formulário:** nome, descrição, raça, experiência, velocidade, vida atual/máxima, level, armor, defense, **`Look`** (`outfit`, `item`, `corpse`, `mount`), **`Colours`** (`head`, `body`, `legs`, `feet`, `addons`), **`Target change`** (`every ms`, `chance %`, `script`), `target distance`, `static attack %`, `run on health`, elementos, imunidades, vozes, summons e script.
  - **Flags clicáveis em pílulas:** `summonable`, `attackable`, `hostile`, `illusionable`, `convinceable`, `pushable`, `canpushitems`, `hidden health`, `challengeable`, `ignores spawn block`, `walks on energy/fire/poison` e demais flags de `fix_monster_xml.py`.
  - **Ataques e defesas:** tabela clicável. Nome, intervalo, chance, mínimo e máximo, alcance, raio, comprimento e spread, efeitos, duração e speedchange. Listas fechadas tiradas de `fix_monster_xml.py`.
  - **Loot:** contexto de `rateLoot` do servidor no cabeçalho, busca de item por nome ou id com ícone, `+ Adicionar`, chance em `%` (`100 000 = 100%`), contagem mínima e máxima, valor esperado por kill e botão `×` por linha.
  - **"Como aparece no jogo":** o texto do look ("You see a ..."), e o nome pt-BR quando é boss.
  - **Prévia da look:** as 4 direções, parado e andando, no chão do par (a renderização de `datspr.py`).
  - **Comparação com os vizinhos:** vida, golpe, experiência e ouro por kill contra os monstros de level parecido, em percentil.
  - **Checagens ao salvar:** `tune_monsters.py --check`, `check_content.py`, `audit_monster_loot.py`, `onehit_model.py --check`, `gen_bounty_pool.py --check`.
  - **Aviso de conflito:** um campo que uma linha de `tune_monsters.py TUNING` segura é mostrado travado, com a linha. A gravação direta seria desfeita pelo script.
  - **Novo monstro "copiar de":** um nome novo e a linha de registro nos arquivos que o registram.

Cuidado: gravar o XML sem reformatar o arquivo inteiro. Só os blocos alterados são reescritos, no formato da casa. O resto do
texto, comentários incluídos, fica igual byte a byte. O teste de ida e volta faz isso em todos os **318 arquivos XML**.

### 3.2 Itens (fase 2)

- **Temos:**
  - `chaos_items.xml` (273 itens), `items_xml.py` (o leitor único);
  - a forja e variantes de itens (`item_forge.py`, `item_forge_learn.py` com `style.json` / `parts.json`, `item_post.py`, `theme_recolour.py`, `theme_sets.py`);
  - os `install_*.py` que gravam `items.otb` e `items.xml`;
  - as regras de equipar (`chaos_equip_rules.lua`, `audit_equip_tooltips.py`) e os tipos de arma (`audit_weapon_types.py`);
  - as coberturas por classe (`weapon_coverage.lua`, `gear_coverage.lua`) e os preços (`check_npc_prices.py`, `store_model.lua`).
- **Na Forge:**
  - Lista com paginação e contadores nos chips de filtro: todos, únicos, csv, armas, armaduras, containers, usados e fora do nosso XML.
  - Formulário de atributos com `Copiar atributos de`, remoção individual (`×`), botão `+ Adicionar` com listas fechadas do motor e bloco próprio de **bônus do Cinders** (dano, penetração, velocidade de ataque, crítico) com conversão efetiva ao lado de cada campo.
  - Prévia ao vivo do texto de tooltip exatamente como o jogo mostra (incluindo requisitos de nível e vocação).
  - Painel **Regras de equipar** (`chaos_equip_rules.lua` / `movements.xml`): chips de vocações alternáveis, `slot`, `level`, `magic level`, `premium` e botão `remover`.
  - Prévia de **XML isolado**: só a entrada editada muda, linhas vizinhas ficam intactas e gera cópia `.bak`, com botão `Editar XML à mão`.
  - **"Usado em":** loot de quem, loja de qual NPC, quest e receita.
  - Botão **`Próximo id livre no otb`** e gravação no arquivo nosso certo ou em linha de `install_*`.
  - **`Saque em massa` (O1084):** os itens prontos que ninguém entrega vão para os monstros por nível e tema, com o ouro a mais por hora ao lado.
  - A lista alterna com uma **grade de sprites** reais. Dois atalhos abrem os itens do `items.otb` sem linha no `items.xml` e as sprites que nenhum item usa (O1074).

### 3.3 Magias de jogador e de monstro (fase 3)

- **Temos:**
  - `spells_chaos.xml`, `gen_spell_data.py` (a spelldata do cliente) e os ícones (`check_spell_icons.py`);
  - as Formas e o despertar (`forms.csv`, `gen_forms_data.lua`, `gen_awakened.py`);
  - `check_attack_counts.py`, `check_class_access.py`, `check_rotation_kit.py` e `spell_inputs_test.lua` (toda magia lê level e magic level);
  - os modelos de equilíbrio: `class_dps_model.py`, `rotation_sim.py`, `pvp_model.py`, `survival_model.py`;
  - os efeitos (`check_spell_fx.py`, `effects_catalog.csv`).
- **Na Forge:**
  - Formulário de magia: palavras, mana, cooldown, level, classes, área, elemento e fórmula.
  - A prévia do efeito, no palco de prévia do Spellbook (`gen_spell_previews.py`).
  - A calculadora de dano por level e magic level, com a mediana da classe.
  - Checagens ao salvar: os modelos acima com `--check`, na faixa de ±25% da mediana.

### 3.4 Vocações, sistemas próprios e calculadora (fase 3)

- **Temos:**
  - `add_vocations.py`, `docs/CLASSES.md`;
  - `progression_model.lua` (minutos por level), `skill_model.lua` e os modelos de chefe, torre e fenda;
  - sistemas próprios com modelos e tabelas: **Rift Atlas** (`tools/ci/rift_looks.py`), **Descent**, **Tower**, **Pinnacle**, **Realm War**, **Rarity Forge**, **Star Inlay**, **Soul Album**, **Troféus** e **Árvore de Passivas e Joias** (`passivetree_data.lua`, `tree_jewels_model.py`).
- **Na Forge:**
  - **Cartões lado a lado por vocação:** `HP/level`, `Mana/level`, `Cap/level`, regeneração, fórmulas e `Base DMG %`.
  - **Comparador de níveis configurável:** chips editáveis (`50`, `100`, `200`, `500`, `1000`, `2000`, `3000`, `5000`, `+ adicionar nível`), matriz comparativa de HP/Mana por nível e gráficos de linha comparando todas as 21 classes com a mediana.
  - Painéis de leitura e checagem para os sistemas próprios do Cinders (Rift Atlas, Descent, Tower, Pinnacle, Realm War, Rarity Forge, Star Inlay, Soul Album, Troféus e Árvore de Passivas/Joias).
  - A calculadora geral: o golpe de um monstro contra uma classe, o tempo para matar, e a experiência e o ouro por hora de uma hunt.

### 3.5 NPCs, missões e storages (fase 4)

- **Temos:**
  - **31 NPCs XML e 33 scripts Lua** em `server/data/npc/`;
  - as quests (`tales_config.lua`, `mainquest_config.lua`, `campaign_config.lua`) e `check_quest_npcs.py` (as marcas de quest);
  - a tabela de storages no `server/README.md` "Storage keys" (blocos de 7100000 a 7127999), e as lojas com `check_npc_prices.py`.
- **Na Forge:**
  - Editor de NPC: falas por palavra-chave, loja (compra e venda com a checagem de laço de ouro) e look. A posição no mapa se marca na aba `Editor`.
  - Navegador de storages: quem usa cada chave, as chaves livres de cada bloco, e o alerta de colisão.
  - Os textos pt-BR de cada fala (`check_pt_terms.py`).
  - **Editor de missão (O1073):** botão `Editar`: textos nos dois idiomas, passos, recompensas, falas e NPCs. `+ Novo passo` na missão principal e nas histórias da Arquivista, `+ Nova história` com lugar livre nos storages.
    Quem já joga guarda o passo por número. Por isso o passo novo da missão principal entra no fim, e as checagens dizem o que quebra.

### 3.6 Ações de item, scripts e tiles (fase 4)

- **Temos:** as revscripts em `server/data/scripts/chaos/` (core, config e arquivo do motor) e os action ids do mapa (`gen_place_marks.py`).
- **Na Forge:**
  - A lista de action ids e unique ids com os scripts que os usam, e o próximo livre.
  - Um modelo de script novo no padrão da casa: `*_core.lua`, `*_config.lua`, o arquivo fino do motor e o teste `*_test.lua`.
  - Raids e eventos: o calendário (`season_config.lua`, mini-eventos, invasões) em uma tela de leitura com o horário de Brasília.

### 3.7 Gerador de mapa (fase 5)

- **Temos:** muito, mas em linha de comando e dentro do editor de mapa.
  - **Planejador de área:** `area_plan_*.py`, `areagen_core.lua` e os campos do O1054: ritmo, nichos e arena, veios, cristas e abismos, ilhas, manchas de tom, set pieces e cidades.
  - **Mundo:** `world_gen.py`, `world_campaign.py`, `campaign_audit.py`.
  - **Map Studio (`tools/mapstudio/`):** cerca de 40 ferramentas de estudo de mapa de referência, gerador dirigido por kit e página HTML de revisão com **8 seeds clicáveis** e notas por ponto (`tools/batch.py`).
  - **Analisador de mapas (`tools/map/`):** `analyze.py`, `survey.py`, `score_area.py`, `derive_borders.py` e `render.py`, pontuando áreas contra `docs/MAP_GUIDE.md`.
  - **Aprender estilo:** `area_style_learn.py` e `world_learn.py`, a partir de um `.otbm`, só estatísticas.
  - **Checagens e utilitários do editor:** `audit_map_tiles.py`, `audit_houses.py`, `audit_hunts.py`, `audit_plan_look.py`, `map_write_guard.py`, `mapeditor/tools/merge_brushes.py` e `mapeditor/tools/group_by_look.py`.
  - **Editor de mapa:** File > New world, Generate here, Link hunts, Teleport room e Fill all hunts.
- **Na Forge:**
  - Tela com 12 sub-abas: `Biblioteca de estilos`, `Mundo`, `Terra e água`, `Natureza`, `Subterrâneo`, `Cidades e estradas`, `Hunts`, `Spawns`, `Biomas`, `Monstros`, `Paleta` e `Regras`.
  - Os campos de cada aba ligados diretamente aos campos de `areaplan/schema.json`.
  - **Biblioteca de estilos mista (`.otbm` + `.png`):** pasta de referências por tipo (`hunts`, `cidades`, `casas`, `quests`, `cavernas`, `navios`), botões **`+ Adicionar pasta`**, **`Reescanear`**, checkbox **`usar mapa principal também`**, campo **`.png sqm [32] px`** e botão **`Aprender`**.
  - **Prioridade e limpeza no aprendizado:** cortes de `.otbm` entram como fonte principal (exibindo `tiles`, `recortes` e **`itens pegáveis ignorados`**, para nunca aprender loot solto no chão); capturas `.png` de mapas entram como apoio de menor prioridade (`lower priority`), cada arquivo com selo `aprendido`.
  - **Prévia:** o mapa gerado com as sprites do par, o zoom de minimapa, as camadas e o andar de cima transparente, integrando o loop de 8 seeds clicáveis do `tools/mapstudio/`.
  - **Checar e salvar:** tamanho, terra e água, cidades, casas, hunts, entradas de caverna e spawns, nota do `score_area.py` e as regras (nada pegável no chão, ids sem sprite, todo buraco com escada embaixo, casas fechadas, hunts alcançáveis, nenhum pedaço copiado da referência). Grava `.otbm`, `-spawn.xml` e `-house.xml`.

#### 3.7.1 Editor de mapas (fase 8, O1066)

Aba `Editor`: um editor de `.otbm` no navegador, só em `127.0.0.1`, feito por nós. O gerador de planos da aba `Mapa` continua igual.
Pincéis, geradores, busca, diagnóstico, famílias, notas, casas, pontos de restauração e teste andando: `tools/forge/README.md` "Editor de mapas".
O mapa da base não é alterado: o editor grava em `tools/forge/out/editor/`.

#### 3.7.2 Aprender com mapas e imagens (O1067)

O editor gera mapas com o que aprendeu de mapas e imagens reais, tudo nesta máquina e sem serviço externo.
`core/map_learn.py` lê mapas em trechos de 48 x 48 e guarda só contagens. `core/image_learn.py` lê prints pelo aspecto de cada tile.
`static/editor_learned.js` gera. O modelo é `data/map_model.json`; o uso está em `tools/forge/README.md` "Aprender com mapas e imagens".

#### 3.7.3 Efeitos, chefes, níveis e temporada (O1068)

O editor anima o que entra no mapa, gera áreas de qualquer tamanho e contorno, enche hunts por nível e ensaia as lutas dos nossos chefes.
Os números vêm das configs do servidor por `tools/forge/gen_mechanics.py`; o CI confere se estão em dia.
O que serve ao servidor sai como texto em `out/`: a Forge não muda `server/data` por esses painéis. Guia: `tools/forge/README.md`.

#### 3.7.4 Chegada fluida e preto preenchido (O1069)

A chegada tem três tempos sobrepostos por tile e uma névoa com a etapa enquanto gera. Todo gerador fecha em volta com água ou rocha até onde o jogador enxerga (`G.fillBlack`, testado em todos os geradores). Detalhes: `tools/forge/README.md`.

#### 3.7.5 Cachoeiras e modelos de prédios (O1070)

As sete cachoeiras do par 116 se encaixam no penhasco sob o mouse e vêm em dois geradores. O estúdio de modelos desenha casa, loja, depot e templo em até 3 andares, com conferência, e as cidades geradas podem usar esses modelos. Detalhes: `tools/forge/README.md`.

#### 3.7.6 Confortos do editor (O1071)

Mapa importado visto sob o mouse antes de colocar, jeito de cada decoração (onde, moitas, distância, virada para a parede, vento), barra de até 10 pincéis fixados e cores ao acaso para criaturas. Detalhes: `tools/forge/README.md`.

#### 3.7.7 Andares de cima nas cidades (O1072)

Um modelo com andar de cima fica inteiro nas cidades geradas, com a escada, e a casa é dona dos dois andares.
O jeito de cada decoração vale também nos geradores e nos cenários por palavras. Detalhes: `tools/forge/README.md`.

#### 3.7.8 Revisão, regras, recortes e ateliê (O1116)

Feito. `static/editor_review.js` tem as regras puras (revisão, correções e decoração por regras), `static/editor_tools.js` os painéis,
`static/atelier.js` e `core/atelier_store.py` o ateliê, `client/tools/sprites/forge_recipes.py` as receitas de cor e borda. As edições
não gravadas ficam em `journal.jsonl` ao lado do mapa (`core/editor_store.py`). O uso está em `tools/forge/README.md` "Revisar, decorar por regras e o ateliê".

#### 3.7.8b Medir, comparar e traçar (O1345)

Destino de teleporte clicado no mapa, ids em muitos itens, régua, retângulo com Shift, comparação de dois mapas com a escolha do que trazer, caminho entre dois pontos,
imagem de referência, Ctrl+K a qualquer coisa do mapa, mais conferências no diagnóstico, seleção no ateliê e comparação de dois pares. Detalhes: `tools/forge/README.md`.

#### 3.7.8c Região natural, traçado e formas (O1346)

Um gerador faz água, montanha com topo, trilhas, vaus, ruínas, acampamentos e cavernas ligados entre si. Traçado por pontos, formas no arraste, seleção em vários andares,
quatro modos de ver, troca por item parecido e o minimapa do client. Detalhes: `tools/forge/README.md`.

#### 3.7.8d Meus scripts (O1350)

O dono escreve poucas linhas e a área selecionada muda por elas, como prévia. O script roda em um worker dentro de um quadro sem origem e com uma política que não deixa buscar nada.
Ele só devolve pedidos, conferidos um a um antes de entrar na prévia. Detalhes: `tools/forge/README.md` "Meus scripts (O1350)".

#### 3.7.8e Modelo 3D no ângulo do jogo (O1355)

A aba Sprites lê um `.glb` ou `.obj` na página, toca os movimentos do arquivo e desenha os quatro lados no ângulo oblíquo, com borda dura, poucas cores e contorno escuro.
A folha vai para o montador de objetos. Detalhes: `tools/forge/README.md` "Modelo 3D no ângulo do jogo (O1355)".

#### 3.7.9 Agrupar por aparência (O1143)

O painel do editor lê o par inteiro no computador do dono e junta os itens pela imagem: variações de chão, conjuntos de 12 bordas, paredes, decoração e repetidos.
Os grupos viram pincel ou paleta. O cache guarda números, e nenhuma imagem sai da máquina. Detalhes: `tools/forge/README.md` "Agrupar por aparência (O1143)".

#### 3.7.10 Criar sprites e tiles (O1144)

A aba Sprites ganhou `Criar`: item, decoração, chão com bordas e parede a partir de texto, com o modelo de imagem do Gemini.
A referência continua presa ao `OWN_ART`. O pedido só com texto passa por `gemini_redraw.py` `send_words` e fica no mesmo registro. Detalhes: `tools/forge/README.md` "Criar sprites e tiles (O1144)".

#### 3.7.11 Enviar mapa ao jogo (O1145)

O painel do editor confere o mapa com as regras do servidor, guarda em `server/tools/areaplan/world/extras/`, abre o Publicar e pede a montagem do mundo.
O mapa vira um lugar da campanha com portal em uma cidade. Detalhes: `tools/forge/README.md` "Enviar mapa ao jogo (O1145)".

#### 3.7.12 Mecanismos (O1147)

O painel do editor dá função aos tiles: alavanca, parede que abre, baú, porta trancada, passagem secreta, armadilha e emboscada. Eles vão com o mapa enviado
e o servidor os liga ao iniciar. Detalhes: `tools/forge/README.md` "Mecanismos (O1147)".

### 3.8 Gráficos, sprites e Estúdio de Revisão e Refinamento (fase 6)

- **Temos:**
  - **Leitura e checagem do par:** `datspr.py`, `check_pair.py`, `craft_check.py`, `sprite_quality.py`, `style_check.py` e a regra oficial **`sprite_gate.py`** + `sprite_gate_test.py` (referências: `class_redraw`, `plaguemedic` e `crimsonlich`; `ghoulshaman` descartado).
  - **Forja de itens, variantes e encaixes:** `item_forge.py`, `item_forge_learn.py` (`style.json`, `parts.json`), `item_post.py`, `theme_recolour.py`, `theme_sets.py`, `rift_variants.py` e `set_rider_seat.py`.
  - **Geradores de arte de UI, HUD e HD (`client/tools/gen_*.py`, ~50 scripts):** `gen_ui_kit.py`, `gen_hd_overlay.py`, `gen_minimap_swatches.py`, `gen_kill_dissolve.py`, `gen_lootbeam_art.py`, `gen_lootburst_art.py`, `gen_spell_icons.py`, `gen_keystone_icons.py`, `gen_orb_art.py`, `gen_aura_art.py`, `gen_chestshow_art.py` e `render_outfit_shaders.py`.
  - **Geração e manequins:** `gemini_redraw.py`, `nb3_craft.py` (`docs/SPRITE_NB3.md`), o pacote `client/tools/sprites/nb3/` (`build_cinders_oblique_mannequins.py`, `extract_nb3_strip.py`, `assemble_sheet.py`, `stabilize_strip.py`, `build_quad_mannequins.py`), as ferramentas de PixelLab, `pixel_grid.py`, `idle_loop.py`, `fix_idle_breath.py`, `oblique_lean.py` e os construtores de par por versão.
- **Na Forge, navegador do par e montador:**
  - **Navegador do par:** todos os ids de itens, roupas, efeitos e mísseis, com animação, flags, filtros e quem usa (O1074).
  - **Montador de objeto:** uma sprite aprovada ou um PNG nosso vira item ou roupa do próximo par, por um construtor. Um par nunca é editado à mão (O1075).
  - **Efeito e projétil:** o mesmo montador corta os quadros, gira para as oito direções, centra no alvo e dá o id (O1078).
  - **Desenhar magia:** a área nos quadrados, os efeitos, a magia tocando e o dano por nível (O1079).
  - **Montador de NPC:** aparência, lugar, conversa em árvore, loja e as duas línguas, com a conversa testada na página pelo script do próprio jogo (O1082).
  - **Saúde do conteúdo:** faixas com pouca caçada, o que ninguém usa e o que está quebrado, cada linha com o botão que abre a correção (O1081).
  - **Luta por fases:** as fases, os golpes e os ajudantes de um chefe numa linha do tempo, com a luta jogada pelas regras do servidor (O1080).
  - **Testar no jogo:** um servidor local com o que foi editado e o cliente no lugar (O1076).
  - **Testar com robôs:** robôs com a força da classe típica andam pelo mapa ou lutam com o monstro, usam os mecanismos e falam com os NPCs, e um relatório diz o que acharam (O1148, O1166).
  - **Jogadores:** o que os jogadores fazem de verdade, colado do app admin: mortes no mapa, caçadas vazias, chefes que ninguém vence, magias sem uso (O1149).
  - **Builds:** dois personagens montados lado a lado, com dano, vida e tempo em cada chefe (O1155).
  - **Montador de únicos:** um item único inteiro a partir de uma peça livre, com efeito, texto nos dois idiomas, quem larga e a força contra a faixa (O1156).
  - **Ligações:** tudo que usa um item, um monstro ou um NPC, e o que precisa de ajuste sem ele (O1157).
  - **Jornada:** o que abre em cada nível, as horas de jogo até lá e os trechos longos sem novidade (O1158).
  - **Artesanato:** orbes, gemas, essências, runas, cubo, forja de raridade, troféus, joias, álbum e conjuntos de cartas, com abates, ouro e horas ao lado de cada número (O1159).
  - **Loja:** preços, destaques da semana, promoções, marca de novidade e o que sai da loja, com as regras de preço do servidor e um provador de aparências (O1160).
  - **Conquistas:** conquistas ligadas a monstro, zona ou conto, nos dois idiomas, os títulos de todos os sistemas com os repetidos à vista, e os contos (O1161).
  - **Tarefas:** quadro do que fazer, com os bugs e as sugestões dos jogadores colados do app admin, e o botão da ferramenta certa em cada cartão (O1162).
  - **Divulgação:** imagem e texto de uma zona, um chefe ou um item único, nos dois idiomas e em cinco formatos, para o dono revisar e postar; nada é publicado sozinho (O1163).
  - **Janelas:** as janelas do cliente desenhadas com as imagens e as letras do jogo; mover, redimensionar, trocar cor, letra e texto, no computador e no celular (O1164).
  - **Atualizar:** a Forge se atualiza sozinha ao abrir, e um botão busca o mapa, os itens, os monstros e o par mais novos (O1184).
  - **Histórico:** o antes e o depois de qualquer conteúdo, separado em partes com nome, e a volta de uma parte só (O1154).
  - **Economia:** o que uma mudança de saque ou de preço faz com o ouro do servidor em semanas, o jogo publicado contra os arquivos de agora, com hipóteses (O1153).
  - **Raides e eventos:** masmorras, raide, invasões e mini-eventos: salas, grupos, fases, ondas e prêmios, com o tempo de cada luta (O1150).
  - **Cutscenes:** cenas numa linha do tempo, com câmera, falas, figuras e efeitos, e o momento em que cada uma toca (O1151).
  - **Publicar:** o que mudou, as checagens, o commit, o envio e o PR em rascunho (O1077).
- **Na Forge, estúdio visual de revisão, exportação e refinamento iterativo:**
  1. **Catálogo visual com fluxo de aprovação:** campo de busca por nome, slug, tag ou categoria; chips com contadores (`Todos`, `✓ Aprovados`, `✗ Desaprovados`, `Pendentes`); filtro de categoria, botão `Agrupar` e `+ Categoria`. Cada cartão mostra miniatura, nome, `slug`, tag de categoria, **4 amostras de cor da paleta dominante**, rodapé técnico (`Base: <ref>` · `✓ 0 rosa` zero vazamento `#FF00FF` · **âncora `(x, y)`** ex.: `(63,63)` / pé · selo **`sprite_gate.py` PASS/FAIL** e `lean`), botões rápidos de **`Copiar` ID/caminho** e 4 ações rápidas (`✓ Aprovar`, `✗ Desaprovar`, `✎ Renomear/Categoria`, `🗑 Excluir`).
  2. **Palco de inspeção interativa:** alternância entre `Stand (Respirando)`, `Walk`, `Sheet completa` e `Etapas (Escadinha)`; modo `4 Direções` simultâneas (`N Costas`, `L Direita`, `S Frente`, `O Esquerda`) ou direção isolada (`N/E/S/W`); zoom inteiro exato (`1×`, `2×`, `3×`); fundos alternáveis (`Grade` xadrez, `Piso/Grama` real 32×32 do par, `Escuro`).
  3. **Exportadores em um clique:**
     - **`.obd`** (exportação de objeto compatível com inspetores externos — exige novo serializador Python sobre `datspr.py`);
     - linha pronta de `art_import/*.csv` para `import_art_things.py`;
     - `Sheet completa` (layout do motor ou `256×320`) e `Sheet reduzida` (`256×192`);
     - `Preview GIF` e `Preview MP4` (1× e 3× no piso real);
     - `Escadinha PNG` (quadro a quadro / etapas de transformação);
     - `Preset JSON`, `Metadata` (incluindo relatório JSON de `sprite_gate.py` e histórico de revisões) e **`Apresentação HTML`** autônoma para revisão de lotes.
  4. **Painel de refinamento iterativo e variações:**
     - alternância **`Melhorar / Refazer este item`** (mantém o mesmo ID/slug com histórico de revisões e antes/depois) vs **`Criar Variação / Novo`**;
     - **atalhos de melhoria clicáveis** (gerais: cabelo/silhueta, rosto/olhos/acessório, sombreamento/dobras, braços/postura, roupa/cores/costuras, animação Stand/Walk, remover pixels soltos; e específicos do Cinders: corrigir inclinação oblíqua 14–22 px, corrigir recorte na borda, travar arma nos 8 quadros, escurecer contorno + luz topo-esquerda, limpar costas do Norte sem olhos);
     - **anotação em caneta vermelha no preview** para marcar a região exata que precisa de correção antes de reenviar ao gerador;
     - **dois caminhos (O1088):** por código, sem custo, ou redesenhar com o Gemini depois de ver o pedido e o número de imagens. Antes e depois nas quatro direções, e o resultado entra no catálogo.
  - A regra de fontes continua travada no código: só arte nossa (`OWN_ART`), texto em nossas palavras ou manequins CC0 saem da máquina.

#### 3.8.1 Método aprovado: base oblíqua do PixelLab e duas passadas do Nano Banana 3 (dono, 2026-12-20)

Teste aprovado: o cultista de brasa em `client/tools/sprites/art_import/nb3_tests/ember_cultist_full/final`.
É o método padrão do botão `Gerar` da tela de sprites para figuras com forma de gente.

1. **Base no ângulo do jogo.** PixelLab `create_character`, modo `standard`, vista `oblique`, 4 direções, tela de 128 px.
   Depois `walking-8-frames` e `breathing-idle`. Nunca gerar de frente e inclinar depois: perde qualidade.
   A base vira uma folha nossa no git (linhas N, L, S, O; colunas 0-7 andar, 8-11 idle).
2. **Uma folha por direção.** `gemini_redraw.py ref --tight --dir D`: os 12 quadros da direção e uma fileira de 4 âncoras de estilo, já no visual final.
   Folhas separadas por andar e idle saíram com estilos diferentes, e o idle ficou em pé.
3. **Duas passadas.** O Nano Banana 3 (`gemini-nano-banana-3`) redesenha a folha com as nossas palavras.
   A segunda passada manda o corte da primeira de volta, com as mesmas âncoras. A segunda limpou rosto no norte e detalhes soltos.
4. **Fundo.** A resposta às vezes vem em branco, cinza ou tingida. O fundo sai pela cor da borda, por preenchimento, antes do `cut`.
5. **Paleta única.** As quatro direções vão para uma paleta só (`reduce_sheet` em todos os quadros, depois `art_pass`).
   Um conserto de uma direção usa a paleta das outras três, e elas ficam com os mesmos bytes.
6. **Direção do rosto antes do commit.** `gemini_redraw.py check DIR --eyes LO-HI` com a cor só dos olhos.
   A câmera fica a sudeste: só leste e sul mostram o rosto. Norte é a nuca. Oeste é a nuca vista de lado, com no máximo um fio do capuz ou um olho na borda esquerda.
   Oeste nunca é o leste espelhado. Cada redesenho ganha uma linha em `art_import/facing.csv`, que o CI confere.
7. **Conserto de uma direção.** Só os 12 quadros dela vão numa folha (`ref --dir D`), com o pedido de uma mudança só ("o resto igual").
   O oeste do cultista precisou de duas: a primeira virou o rosto para a esquerda, e o dono reprovou; a segunda mostrou a nuca.

Na tela de Refino, o atalho `Corrigir direção do rosto` roda o passo 7 e depois o passo 6.
O atalho `Limpar costas do Norte sem olhos` usa a mesma regra para o norte.
Fica aberto: a inclinação do teste deu 27-37 px, acima da faixa de 9 a 26, como na base do PixelLab. A tela mostra isso como aviso até a faixa ser revista com o dono.

#### 3.8.2 Referência estrutural nossa e o Nano Banana 3 desenhando por cima (dono, 2026-12-20)

Teste: o cultista de brasa em `client/tools/sprites/art_import/nb3_tests/ember_cultist_struct`, sobre `art_import/struct_refs/human_base.png`.
A referência estrutural é uma folha nossa que já tem a pose, o tamanho, os quadros e o ângulo. O modelo só veste a figura.
É a outra opção de base do botão `Gerar`, no lugar do passo 1 do 3.8.1, quando já existe uma folha estrutural.

1. **A folha estrutural.** Só arte nossa, confirmada pelo dono, entra em `art_import/struct_refs/` (pasta de `OWN_ART`).
   `human_base.png`: 4 colunas (norte, leste, sul, oeste) por 7 linhas (quadros), células de 32 x 64. Os quadros 1 e 5 ficam em pé, os outros andam.
   O README da pasta diz de quem é cada folha e quando o dono confirmou.
2. **Uma folha por direção.** `gemini_redraw.py ref OUT.png FOLHA.png@x,y,32,64 ... --tight --dir D`: os 7 quadros da coluna, recortados da folha commitada.
3. **O pedido.** "Mantenha a estrutura exatamente" (corpo, pose, pernas, braços, tamanho, lugar na célula, linha dos pés, luz e grade de pixels) e, em seguida, o que vestir, em palavras nossas.
   Cada direção diz para onde o rosto olha: norte sem olho nenhum; leste e sul com os olhos; oeste a nuca, com no máximo um pixel na borda esquerda.
   Primeiro o sul como piloto. Se seguir a base quadro a quadro, as outras três vão juntas.
4. **Corte.** `cut --layout REF.json` pega o bloco da largura da resposta. As quatro direções vão para uma paleta só de 40 cores.
5. **Conferência.** `check DIR --kind outfit_2 --eyes LO-HI` e uma linha em `art_import/facing.csv`.

Resultado do teste: uma passada só bastou, sem âncoras. O cultista seguiu a pose e os pés da base nos 28 quadros, e a direção do rosto passou nas quatro direções.
Fica aberto: a base é reta (inclinação 0), e a figura também. A faixa de 9 a 26 px vale para monstros (O728). Para roupas de jogador do tamanho 2 x 2, a inclinação vem da folha estrutural.
O artesanato (`craft_check`) reprova 4 a 6 linhas no leste e no oeste. São detalhes de ruído e de poucas faixas de luz, corrigíveis pelo passo de arte.
Implementado na Forge: `struct_refs/human_base.png` e `ember_cultist_struct/sheet.png` indexados no catálogo com executor `Ref. estrutural (§3.8.2 — struct_refs)`. Guia de uso local em [tools/forge/README.md](../tools/forge/README.md).

### 3.9 Looks, áudio, QA, empacotamento, site, cliente, créditos, config, ajustes e ajuda (fase 7)

- **Temos:**
  - o site (`website/overlay`, testes PHP) e os módulos do cliente (`client/overlay/modules`, `check_modules.py`, `check_locales.py`);
  - **pipeline completo de áudio (`client/tools/gen_*`):** `gen_music.py`, `gen_ambience.py`, `gen_sfx.py`, `gen_monster_sfx.py`, `gen_footstep_sfx.py`, `gen_world_sfx.py` e `gen_sound_levels.py`;
  - **bots, tours e vídeos de QA (`tools/ci/` e `server/tools/`):** `ui_tour.sh`, `ui_compare.py`, `boss_video.sh`, `spells_video.sh`, `loot_video.sh`, `dock_video.sh`, `clip_tour.sh`, `live_testers.sh`, 25+ `tester_*.py`, `game_health.py` e `fresh_db_check.py`;
  - **empacotamento do cliente:** `pack_client.py`, `encrypt_pair.py`, `make_update_manifest.py` e `slim_client.py`;
  - `docs/CREDITS.md`, `gen_credits.py`, `check_credits.py`;
  - o `chaos-ctl.sh` com o app de admin Android e o desktop.
- **Na Forge:**
  - **Aba `Looks`:** navegador de outfits, mounts e addons com prévia ao vivo da máscara de 4 cores (`#ffff00`, `#ff0000`, `#00ff00`, `#0000ff`) e busca reversa ("usado por quais monstros, NPCs e scripts").
  - **Painel de Áudio e QA:** disparar os geradores de áudio (`--check` / rebuild), tours de UI, vídeos de revisão (`boss_video`, `spells_video`, `loot_video`) e `tester_*.py` como jobs locais com log e preview.
  - **Painel de Empacotamento (somente dry-run/local):** prévia e execução de `pack_client.py`, `encrypt_pair.py` e `make_update_manifest.py` (sem deploy nem publicação automática).
  - **Aba `Créditos`:** leitura e validação de `docs/CREDITS.md` com botão para rodar `gen_credits.py` e `check_credits.py` e botões `Copiar` para links/fontes.
  - **Aba `Ajustes`:** edição guiada de `tools/forge/forge.json` (caminhos da base, do par e idioma pt-BR/en) sem expor segredos.
  - **Aba `Ajuda / ?`:** atalhos de teclado, guia rápido e links diretos para os READMEs de cada sistema.
  - Leitura dos módulos e das janelas do cliente com os textos pt-BR faltando.
  - Um atalho para os comandos do Cinders Admin. A Forge não fala com o VPS: isso continua no app de admin.
  - **Configs em formulário (O1073):** aba `Créditos` > `Configs Lua`. Cada `*_config.lua` abre com campos, tabelas, busca e o comentário do arquivo ao lado do valor.
    `Ver diferença` mostra a mudança. `Testar antes` roda, numa cópia do repositório, os testes, modelos e checagens que leem aquele arquivo. `Gravar` muda só os valores tocados, e `Desfazer` volta.

### 3.10 Árvore de passivas (O1089)

A aba `Árvore de passivas` desenha a árvore do cliente e muda nós, ligações e classes, com nós novos no fim da lista. As
regras do desenho são as do teste do jogo. O teste numa cópia refaz as construções automáticas e roda os modelos.
Guia: `tools/forge/README.md` "Árvore de passivas (O1089)".

### 3.11 Temporada (O1090)

A aba `Temporada` junta passe, desafios, marcos e poderes numa tela e cria o rascunho da próxima temporada por tema. As
regras são as do servidor. Guia: `tools/forge/README.md` "Temporada (O1090)".

### 3.12 Sons (O1091)

A aba `Sons` toca cada som com a força do jogo, muda volume e espera, troca uma gravação e escolhe a voz de cada monstro.
O corte usa o código dos geradores de som. Guia: `tools/forge/README.md` "Sons (O1091)".

### 3.13 Novidades (O1092)

A aba `Novidades` monta a nota de atualização com o que mudou no conteúdo desde a última, nas duas línguas.
As regras são as do jogo e do site. Guia: `tools/forge/README.md` "Novidades (O1092)".

### 3.14 Calendário (O1087)

A aba `Calendário` mostra temporadas, invasões e eventos no ano e na semana, avisa quando dois caem juntos e deixa ver outra data de lançamento. Uso: `tools/forge/README.md` "Calendário (O1087)".

### 3.15 Nova caçada (O1086)

A aba `Nova caçada` junta o que a `Campanha`, o `Saque em massa` e as histórias da Arquivista já fazem: lugar, monstros, saque, inimigo do fim e missão num plano só, com uma diferença, um desfazer e a publicação no fim. Uso e regras: `tools/forge/README.md` "Nova caçada (O1086)". Desde O1152 uma frase como "pântano amaldiçoado, nível 300 a 350" preenche tudo, e o plano leva também um NPC e uma cena.

### 3.16 Campanha (O1085)

A aba `Campanha` edita `campaign_world.json`: capítulos, zonas, monstros, cidades e chefes, com o mapa das zonas, a zona montada em segundos e a auditoria do mundo. Uso e regras: `tools/forge/README.md` "Campanha (O1085)".

## 4. O que vale para todas as telas

- **Barra de status:** o par carregado, quantos efeitos, mísseis, magias e monstros, e "tudo salvo" ou "alterado".
- **Desfazer:** cada gravação guarda a versão anterior. O git continua sendo o histórico.
- **Diff antes de gravar:** a tela mostra só as linhas que mudam no arquivo.
- **Checagens:** o resultado de cada checagem com o comando e a saída, verde ou vermelho. Nada é escondido.
- **Ajuda:** cada tela aponta a seção do README que explica o sistema.
- **Idioma:** os textos da tela em pt-BR e em inglês. O botão `PT-BR` / `EN` no topo troca todas as telas na hora, sem perder o que está aberto (O1105, `static/lang.js`).
- **Testes:** cada módulo de `core/` tem um teste sem servidor, nas fixtures do repo, rodado no CI. A API tem um teste com o servidor numa porta livre.

## 5. Fases e tamanho

| Fase | Telas | Tamanho | Depende de |
|---|---|---|---|
| 1 | Monstros e loot | grande | só do repo; base e par opcionais |
| 2 | Itens | grande | fase 1 (busca de item, ícones) |
| 3 | Magias, vocações e calculadora | grande | os modelos de equilíbrio |
| 4 | NPCs, missões, storages, scripts e raids | médio | fase 2 (lojas) |
| 5 | Gerador de mapa e biblioteca de estilos (`.otbm` + `.png`) | grande | o planejador de área e os learners |
| 6 | Gráficos, sprites e Estúdio de Revisão e Refinamento | grande | o par, `sprite_gate.py`, `nb3/` e fila de jobs |
| 7 | Looks, site, cliente, créditos, config, ajustes e ajuda | médio | fase 6 (navegador de looks) |

A **Central de Estudo (`Estudar`)** começa nas fases 5–6 (sprites e mapas `.otbm`/`.png`/`.webp`) e cresce de forma modular com módulos CLI offline independentes para artes/UI, FX, áudio, balanceamento e textos, todos plugados na fila de jobs da Forge.

Cada fase é um PR. Uma fase só começa com o ok do dono depois de ver a anterior funcionando.

## 6. Decisões do dono (2026-12-20: "Sim para todos")

- Os monstros da base entram na lista, só para leitura. Uma mudança vira uma linha de `tune_monsters.py` ou de um `patch_*.py`.
- A Forge pode fazer commit sozinha. Cada commit leva a mensagem com o que mudou e passa pelas checagens antes.
- O PC do dono tem Python 3.10 ou mais novo, com o checkout do repo. A fase 1 não precisa de `.exe`.
- O nome fica "Cinders Forge".

## 7. Inventário detalhado (levantamento de 2026-12-20)

Contagem feita no repo, sem servidor instalado. Serve de base para cada tela.

### 7.1 Monstros e loot

- 318 monstros XML nossos em `server/data/monster/monsters/chaos/`, em 18 pastas.
- 5 monstros Lua em `server/data/monster/lua/chaos/`. Os da base não estão no repo: só hashes e `base_monster_names.csv`.
- Registro: `register_monsters.py`, passo `monsters` do `install_all.py`. Spawns vêm do mapa e de `patch_base_spawns.py`.
- Quem escreve os arquivos:
  - `fix_monster_xml.py` arruma o XML. O `check_content.py` recusa o que ele mudaria.
  - `tune_monsters.py` tem 32 linhas TUNING por arquivo: vida, xp, velocidade, ataques, defesas, loot, look.
  - Passos de instalação reescrevem resistências, defesa fixa e loot lixo.
- Tabelas ao lado: 18 `monster_*_looks.csv`, `monster_families.csv` com 1042 linhas, `boss_names_pt.csv` com 118, as listas de idle e de looks repetidos.
- Gerados, nunca à mão: `bounty_pool.lua`, `bestiary_spawns.lua`, `chaos_boss_names.lua`.
- Loot:
  - O bloco `<loot>` de cada XML, chance por 100000.
  - Linhas somadas no boot por `addLoot`: `class_loot.lua`, `jewelry.lua`, `weapons800.lua`, `gear_sets.lua`, `item_packs.lua`.
  - Regras em `loot_config.lua` e `corpse_config.lua`.
  - Auditoria completa só num servidor instalado: `audit_monster_loot.py`.
- Listas fechadas espalhadas: flags, elementos, efeitos e magias em `fix_monster_xml.py`; raças, caveiras e limites em `check_content.py`.
- Os XML são ISO-8859-1.

### 7.2 Itens

- `items.xml` e `items.otb` da base não estão no repo. Uns 30 passos `install_*` os escrevem a partir de 55 CSVs em `server/data/items/`.
- A coluna `extra` desses CSVs é `chave=valor` separada por `|`: set, tipo, nível, elemento, loot, descrição.
- Únicos: 273 em `chaos_items.xml`. `gen_unique_specs.py` gera a tabela e os textos pt-BR.
- Regras de equipar: `equip_rules.py` e o gerado `chaos_equip_rules.lua`, conferido por `audit_equip_tooltips.py`.
- Preços: `gen_item_prices.py --check` gera `chaos_item_prices_data.lua` e `sell_prices.lua`. `check_npc_prices.py` barra laço de ouro.
- Leitor único de `items.xml`: `items_xml.py`.

### 7.3 Magias, vocações e equilíbrio

- 361 magias em `spells_chaos.xml`. O comportamento está em scripts Lua por classe, em 26 pastas e 16 bibliotecas.
- CSVs: `forms.csv` com 1338 Forms, `awakened.csv` com 275 despertares, `rotation_named.csv`, `spell_viability.csv`, `spell_fx_elements.csv` com 5140 efeitos.
- Configs: escala, fatores, ranks, combos, despertar e 8 `new_spells_*_config.lua`.
- Cliente: `gen_spell_data.py` gera `spelldata.lua`. Ícones e prévias têm seus geradores.
- Magias de monstro: 30 nomes de ataque nos XML. A lista fechada é `XML_BUILTIN` em `monster_spells.py`.
- 21 classes em 7 linhas. As vocações ficam em 4 arquivos XML: `chaos_vocations.xml` e os de monge, necro e templário.
- Árvore passiva: `passivetree_data.lua`, gerada do `nodes.lua` do cliente.
- 44 modelos de equilíbrio, Python e Lua. Todos imprimem tabelas. Só `progression_model.lua --curve-json` fala JSON.
- Sistemas próprios com tabelas e modelos: Rift Atlas (`tools/ci/rift_looks.py`), Descent, Tower, Pinnacle, Realm War, Rarity Forge, Star Inlay, Soul Album, Troféus e Árvore de Passivas e Joias (`tree_jewels_model.py`).
- Ordem de recálculo: `rotation_sim --write` duas vezes, depois `class_dps_model`, depois os modelos que dependem dele.

### 7.4 NPCs, missões, storages e scripts

- 31 NPCs XML e 33 scripts Lua em `server/data/npc/`. 6 CSVs de nomes e looks.
- Lojas de três jeitos: XML, Lua com `ShopModule` e tabelas de ouro nos configs.
- Muitos NPCs nascem por script no boot, não no mapa: 8 scripts chamam `createNpc`.
- Textos pt-BR: `i18n_strings.lua` com 10448 linhas, mais pares `{en, pt}` dentro dos configs.
- Missões:
  - `tales_config.lua`: passos kill, report e deliver.
  - `mainquest_config.lua`: o passo salvo é um índice, então nunca se reordena.
  - `campaign_config.lua`, `spellquest_config.lua`, `ascension_quest_config.lua`.
- Storages: tabela à mão no `server/README.md`, uns 100 blocos. Não há checagem automática de colisão.
- Opcodes: tabela à mão e um teste por sistema.
- Action ids: sem registro central. Ficam soltos nos configs e no README.
- Scripts: 996 arquivos em `server/data/scripts/chaos/`, 321 cores, 288 configs. 621 testes Lua.
- Eventos: invasões, mini-eventos, temporadas, raid semanal e os eventos de data. O calendário do site sai de `gen_calendar_data.py`.

### 7.5 Mapa

- Planejador de área: `area_planner.py` com validate, compile, render, stats, approve, suggest, place e install.
- O plano tem 40 campos em `areaplan/schema.json`. Um plano nunca guarda id de item.
- 17 exemplos, 90 planos, 1 estilo, 11 prefabs e 3 salas em `server/tools/areaplan/`.
- **Map Studio (`tools/mapstudio/`):** cerca de 40 ferramentas de estudo de mapa, gerador por kit e revisão em 8 seeds clicáveis (`tools/batch.py`).
- **Analisador (`tools/map/`):** `analyze.py`, `survey.py`, `score_area.py`, `derive_borders.py` e `render.py` contra `docs/MAP_GUIDE.md`.
- `compile` grava `.otbm`, spawn, casas e um JSON com zonas, baús, portais e QA. `render` grava PNG por andar.
- QA e utilitários: `audit_map_tiles.py`, `audit_houses.py`, `audit_hunts.py`, `audit_plan_look.py`, `map_write_guard.py`, `mapeditor/tools/merge_brushes.py` e `mapeditor/tools/group_by_look.py`.
- Mundo: `world_gen.py`, `world_campaign.py`, `world_continent.py`, `campaign_audit.py`. Uma campanha leva uns 4 min.
- Learners: `world_learn.py` e `area_style_learn.py`.
- Prévia rápida sem par: as cores do minimapa HD, como faz `gen_bot_map_tiles.py`.
- O editor de mapa já roda o mesmo Python em New world e Generate here.

### 7.6 Sprites

- **369 scripts** em `client/tools/sprites/` (incluindo `client/tools/sprites/nb3/`), 128 geradores e 8 `build_pair*`.
- Forja de itens e variantes: `item_forge.py`, `item_forge_learn.py` (`style.json`, `parts.json`), `item_post.py`, `theme_recolour.py`, `theme_sets.py`, `rift_variants.py` e `set_rider_seat.py`.
- Geradores de UI, HUD e HD em `client/tools/`: cerca de 50 scripts (`gen_ui_kit.py`, `gen_hd_overlay.py`, `gen_minimap_swatches.py`, `gen_kill_dissolve.py`, `gen_lootbeam_art.py`, `gen_lootburst_art.py`, `gen_spell_icons.py`, `gen_keystone_icons.py`, `gen_orb_art.py`, `gen_aura_art.py`, `gen_chestshow_art.py`, `render_outfit_shaders.py`).
- Leitor: `datspr.py`. Conferência: `check_pair.py`.
- Barras e regra oficial: `craft_check.py`, `sprite_quality.py`, `style_check.py` e **`sprite_gate.py`** (6 regras; referências oficiais: `class_redraw`, `plaguemedic` e `crimsonlich`; `ghoulshaman` descartado).
- Redesenho por IA e manequins: `gemini_redraw.py`, `nb3_craft.py` (`docs/SPRITE_NB3.md`), `client/tools/sprites/nb3/` (`build_cinders_oblique_mannequins.py`, `extract_nb3_strip.py`, `assemble_sheet.py`, `stabilize_strip.py`, `build_quad_mannequins.py`) e os geradores PixelLab.
- `import_art_things.py` é o mais perto de um "adicionar coisa". O montador da Forge (`forge_objects.py`, O1075) prepara o objeto e chama esse importador.
- 71 portões `PAIR_*` em `client_pair.py`. O par tem 1,7 GB e fica fora do git.

### 7.7 Áudio, QA, empacotamento, site, cliente e admin

- Áudio (`client/tools/gen_*`): `gen_music.py`, `gen_ambience.py`, `gen_sfx.py`, `gen_monster_sfx.py`, `gen_footstep_sfx.py`, `gen_world_sfx.py` e `gen_sound_levels.py`.
- QA, tours e vídeos (`tools/ci/` e `server/tools/`): `ui_tour.sh`, `ui_compare.py`, `boss_video.sh`, `spells_video.sh`, `loot_video.sh`, `dock_video.sh`, `clip_tour.sh`, `live_testers.sh`, 25+ `tester_*.py`, `game_health.py` e `fresh_db_check.py`.
- Empacotamento do cliente: `pack_client.py`, `encrypt_pair.py`, `make_update_manifest.py` e `slim_client.py`.
- Site: 58 entradas em `website/overlay/plugins/chaos/`, 62 testes.
- Cliente: 224 módulos. `check_modules.py` e `check_locales.py` conferem.
- Admin: `chaos-ctl.sh` com uns 205 comandos, o app desktop e o app Android. O painel de jogo tem 198 ações.
- A Forge fica só no trabalho offline. O VPS continua no app de admin.

## 8. O que faltava no começo, e a base

### 8.1 As lacunas de 20/12

Este é o levantamento do primeiro dia. As fases entregaram o que está nele. A seção 3 diz como cada tela está hoje.

| Área | Função que faltava | O que foi construído | Base já existente no repo | Fase |
|---|---|---|---|---|
| **Shell / UI** | App web unificado em 19 abas com barra de status, desfazer, diff e `Ctrl+K` | Servidor `tools/forge/forge.py` (stdlib), módulos `core/` e SPA HTML/CSS/JS offline | Tokens em `docs/UI_DESIGN_SYSTEM.md` | 1 |
| **Monstros** | Formulário visual (Look, Colours, Flags em pílulas, Target change, ataques e loot com `rateLoot` e ícones) | Leitor/escritor XML ISO-8859-1 byte-exato, bloqueio de campos `TUNING` e prévia 4 direções | 318 XMLs, `tune_monsters.py`, `fix_monster_xml.py`, `datspr.py` | 1 |
| **Itens** | Grade de sprites com filtros/contagens, cópia de atributos, bônus efetivos, tooltip ao vivo, `Regras de equipar` e XML isolado com `.bak` | Interface unificada sobre CSVs/`chaos_items.xml` + índice reverso "Usado em" + próximo id livre no `.otb` | `items_xml.py`, `item_forge.py`, `chaos_items.xml`, `equip_rules.py`, `install_*.py` | 2 |
| **Vocações e sistemas** | Cartões lado a lado (`HP/Mana/Cap/Base DMG`), chips de níveis (`50..5000+`), gráficos multi-classe e painéis dos sistemas próprios | Saída `--json` nos modelos e componente de gráfico SVG local sem libs externas | `add_vocations.py`, `docs/CLASSES.md`, `progression_model.lua`, `rift_looks.py`, `tree_jewels_model.py` | 3 |
| **NPCs / Missões / Ids** | Editores de falas/lojas/passos, navegador de storages/opcodes/action ids e alerta de colisão | Parser único do README, `chaos_constants.lua` e configs + botão "próximo livre" + modelo de revscript | `tales_config.lua`, `mainquest_config.lua`, `check_quest_npcs.py` | 4 |
| **Mapa — Estilo** | Aprendiz de capturas `.png` (32 px/sqm, baixa prioridade), contagem de pegáveis ignorados e integração do loop de 8 seeds clicáveis | Módulo `map_png_learn.py` + relatório de `pickupable` nos learners `.otbm` + ponte com `tools/mapstudio/` | `area_style_learn.py`, `world_learn.py`, `tools/mapstudio/`, `tools/map/score_area.py`, `areaplan/schema.json` | 5 |
| **Sprites — Catálogo** | Catálogo visual de revisão (`Todos / Aprovados / Desaprovados / Pendentes`), categorias, `Agrupar`, 4 swatches, selo `0 rosa`, **âncora `(x, y)`**, botões **`Copiar` ID/caminho** e ações rápidas | Store JSON local (`tools/forge/data/catalog.json` fora do git), extrator de 4 cores dominantes, contador `#FF00FF` e leitura de âncora | `sprite_gate.py`, `pixel_grid.py`, `nb3/extract_nb3_strip.py`, `item_forge_learn.py` | 6 |
| **Sprites — Palco** | Inspeção interativa (`Stand`, `Walk`, `Sheet`, `Etapas`), 4 direções juntas ou isoladas, zoom `1×/2×/3×`, fundos `Grade / Piso real / Escuro` | Canvas pixel-exact (`image-rendering: pixelated`) usando pisos 32×32 do par via `datspr.py` | `datspr.py`, `nb3/assemble_sheet.py` | 6 |
| **Sprites — Export** | Exportação em 1 clique: **`.obd`**, `Sheet completa/reduzida`, `GIF`, `MP4`, `Escadinha PNG`, `Preset JSON`, `Metadata` e `Apresentação HTML` | Serializador `.obd` em Python (sobre `datspr.py`), empacotador GIF/MP4 (`Pillow`/`ffmpeg`), gerador de escadinha e template HTML estático | `datspr.py`, `import_art_things.py`, `sprite_gate.py --json` | 6 |
| **Sprites — Refino** | Fluxo `Melhorar / Refazer` vs `Criar Variação`, **seletor `quem executa` com histórico**, **atalhos clicáveis** e **anotação em caneta vermelha no preview** | Camada canvas de desenho livre (máscara PNG enviada ao prompt), log de responsável/revisão, catálogo de atalhos Cinders e fila de jobs | `build_cinders_oblique_mannequins.py`, `nb3_craft.py`, `gemini_redraw.py`, `craft_fix.py` | 6 |
| **Looks / Áudio / QA / Apoio** | Aba `Looks` (máscara 4 cores), painel local de áudio/QA/vídeos/bots/empacotamento, abas `Créditos`, `Ajustes` e `Ajuda / ?` | Compositor de máscara + wrappers de jobs para `gen_*`, `ui_tour`, `*_video.sh`, `tester_*.py` e `pack_client.py` (dry-run) | `compose_outfit.py`, `gen_sound_levels.py`, `ui_tour.sh`, `boss_video.sh`, `pack_client.py`, `gen_credits.py` | 7 |
| **Estudar (Central)** | Central unificada para estudar bibliotecas de sprites (pares/pastas), mapas (`.otbm` + fotos `.png`/`.webp`), artes/UI, efeitos, áudio, balanceamento e textos, gerando perfis numéricos e filas de correção | Módulos locais offline (`map_png_learn.py`, `art_study.py`, `fx_study.py`, `audio_study.py`, `balance_study.py`, `text_study.py`), cache por hash, agregador `*_profile.json` e aba `Estudar` | `craft_measure.py`, `craft_check.py`, `sprite_gate.py`, `tools/mapstudio/`, `tools/map/score_area.py`, `item_forge_learn.py`, `gen_sound_levels.py`, 44 modelos, `check_pt_terms.py` | 5–6 (modular) |

### 8.2 Fundação obrigatória antes das telas

Isto é a fundação. Sem ela, cada tela vira um remendo.

1. **Leitores e escritores únicos.** Um para o XML de monstro, que guarda ISO-8859-1, a ordem dos atributos e os comentários. Um para `chaos_items.xml`. Um para a coluna `extra` dos CSVs de item. Um para os configs Lua só de leitura, pelo `luajit`.
2. **Mapa de dono por campo.** Cada campo diz quem manda nele: o arquivo, uma linha TUNING, um CSV de looks ou um passo de instalação. A tela mostra um cadeado e leva até o dono certo. Sem isso, uma edição volta na instalação ou quebra o CI.
3. **Listas fechadas exportadas.** Flags, elementos, raças, caveiras, efeitos, mísseis, magias, tipos de slot e de arma, linhas de classe, chaves de `over` dos Forms. Um só módulo junta as listas que hoje estão em cinco scripts.
4. **Registro de ids.** Storages, opcodes, action ids e unique ids lidos do README, do `chaos_constants.lua` e dos configs. Um botão "próximo livre" e uma checagem de colisão, que também entra no CI.
5. **Loot efetivo.** Junta o bloco do XML e as linhas `addLoot`, para a tela mostrar o que o monstro solta de fato.
6. **Caminho de criação.** Um monstro novo cria de uma vez: arquivo, registro, família, nome pt-BR se for boss, look com idle e linha do bestiário.
7. **Checagens como funções.** `check_content`, `sprite_gate.py`, `score_area.py`, `gen_item_prices --check`, os geradores e os modelos chamados por subprocesso, com a saída guardada e mostrada.
8. **Modelos com saída JSON.** Um `--json` em cada modelo que a calculadora usa: `class_dps_model`, `survival_model`, `pack_model`, `boss_model`, `pvp_model`, `tree_jewels_model`.
9. **Prévias.** Look e item pelo `datspr.py` quando o par está no PC. Sem o par, uma silhueta e o id. Mapa pelas cores do minimapa.
10. **Fila de jobs.** Compile de mapa, campanha, aprendiz de estilo, `NB3 Oblíquo`, PixelLab, Gemini, validação em lote com `sprite_gate.py`, geradores de áudio, tours de UI, vídeos (`boss_video`, `spells_video`, `loot_video`), `tester_*.py` e dry-run de `pack_client.py` rodam em segundo plano, com barra de progresso, responsável e cancelar.
11. **Textos.** Uma tela para os pares en / pt-BR, com as regras do `check_pt_terms.py` e do `check_locales.py`.

## 9. UX/UI

### 9.1 Ideia

Simples, moderna e rápida. Uma janela, poucas cores, nada escondido. Quem sabe o jogo deve achar tudo sem ler manual.

### 9.2 Moldura

```
+--------------------------------------------------------------------------+
| ◆ Cinders Forge   ~/cinders-of-chaos          [Abrir projeto] [Gravar ✓] |
+--------------------------------------------------------------------------+
| (Monstros) (Itens) (Magias) (Vocações) (NPCs) (Missões) (Mapa) (Sprites) |
| (Looks) (Estudar) (Calculadora) (Textos) (Ids) (Créditos) (Ajustes) (?)  |
+----------------------+----------------------------+----------------------+
| 🔎 buscar...         | Frost Maiden          [⋯]  | Como aparece no jogo |
| [boss] [hunt] [500+] |                            |                      |
|                      | Geral  Ataques  Defesa     |    [ sprite 4 dir ]  |
| ▸ Ashen Wyrm    820  | Loot   Looks    Script     |                      |
| ▸ Frost Maiden  640  |                            |  HP 18.400 · XP 9.100|
| ▸ Grave Hound   310  | Nome      [Frost Maiden ]  |  nível 640 · gelo    |
| ▸ ...                | Vida      [18400] 🔒tune   |                      |
|                      | XP        [9100 ]          | Checar e gravar      |
|                      | Velocidade[220  ]          |  ✓ XML válido        |
|                      |                            |  ✓ loot 1..100000    |
| [+ Novo] [Duplicar]  |                            |  ⚠ look sem idle     |
+----------------------+----------------------------+----------------------+
| par 122 carregado · 318 monstros · 361 magias · ● 2 alterações não gravadas |
+--------------------------------------------------------------------------+
```

- **Barra de cima:** nome, pasta do projeto, abrir projeto e o botão principal de gravar.
- **Abas em pílula:** uma linha só. A aba ativa fica cheia na cor de destaque.
- **Três colunas:** lista à esquerda, formulário no meio, prévia e checagens à direita.
- **Sub-abas:** dentro de uma tela grande, como Mapa ou Monstros, em chips menores.
- **Barra de baixo:** o par carregado, as contagens e o estado de gravação.

### 9.3 Cores e tipo

- Tema escuro. Fundo `#14110f`, painéis `#1d1916`, bordas `#2e2823`.
- Um destaque dourado `#d6a24a` para a aba ativa, o botão principal e o foco.
- Verde `#5fbf77` para ok, âmbar `#e0a43a` para aviso, vermelho `#e0574f` para erro.
- Texto `#ece4d8`, texto fraco `#9a8f82`. Contraste AA em tudo.
- Fonte do sistema, 14 px. Números em fonte mono. Cantos de 6 px. Sem sombras pesadas.
- Os tokens são os do kit do cliente (`docs/UI_DESIGN_SYSTEM.md`), para a Forge parecer o jogo.

### 9.4 Componentes

- **Lista:** busca que filtra enquanto digita, chips de filtro, contagem, ordem por coluna, seleção múltipla.
- **Campo:** rótulo, valor, unidade e uma dica curta. Erro em vermelho embaixo do campo, nunca num pop-up.
- **Cadeado:** campo que outro arquivo controla. Um clique leva ao dono certo.
- **Escolha fechada:** lista com busca para flags, elementos, efeitos, magias e itens. Nunca um número solto.
- **Item:** o ícone, o nome e o id juntos. Busca por nome ou id.
- **Tabela editável:** loot e ataques em linhas, com arrastar, duplicar e apagar.
- **Painel de checagens:** cada regra com ✓, ⚠ ou ✗, o comando e a saída ao abrir.
- **Diff:** só as linhas que mudam, antes de gravar.
- **Job:** barra de progresso, tempo e cancelar, num canto da barra de baixo.
- **Paleta de comandos:** Ctrl+K acha qualquer monstro, item, magia, tela ou ação.

### 9.5 Regras de uso

- Toda tela segue o mesmo fluxo: escolher na lista, mexer no formulário, ver a prévia, checar, gravar.
- Nada grava sem o diff. Cada gravação guarda a versão anterior.
- O botão "Gravar" fica cinza enquanto houver erro. Aviso não trava.
- Atalhos: Ctrl+S grava, Ctrl+Z desfaz, Ctrl+K busca, Ctrl+D duplica, Esc fecha.
- Dados em português, nomes do jogo como estão no jogo.
- Tela larga mostra as três colunas. Tela estreita junta lista e formulário, e a prévia vira uma aba.
- Sem par no PC, a tela funciona igual. Só a prévia mostra a silhueta.
- Primeiro uso: um guia curto de três passos, que some depois.

### 9.6 Telas em uma linha

- **Monstros:** abas Geral, Ataques, Defesa, Loot, Looks, Script. Flags em pílulas, `Target change`, `rateLoot`, prévia do look em 4 direções e tempo para matar.
- **Itens:** alternador Lista/Sprites com filtros, `Copiar atributos de`, bônus Cinders, `Regras de equipar`, XML isolado com `.bak` e tooltip do jogo.
- **Magias:** abas XML, Forms, Despertar, Efeitos. Prévia da animação e o dano por nível.
- **Vocações:** cartões lado a lado (`HP/Mana/Cap/Base DMG`), chips de níveis (`50..5000+`), matriz e gráficos multi-classe.
- **Calculadora:** escolher classe e nível, ver dano, vida, tempo para matar e xp por hora em gráficos.
- **NPCs e missões:** lista de NPCs com loja e falas. Missões como uma lista de passos que só cresce no fim.
- **Mapa:** 12 sub-abas (`Biblioteca de estilos`, `Mundo`, `Terra e água`, `Natureza`, `Subterrâneo`, `Cidades e estradas`, `Hunts`, `Spawns`, `Biomas`, `Monstros`, `Paleta`, `Regras`). Biblioteca mista `.otbm` + `.png` (`lower priority`, contagem de itens pegáveis ignorados), prévia e compile como job.
- **Sprites:** sub-abas `Catálogo / Revisão` (aprovação, 4 swatches, selo `0 rosa` e `sprite_gate.py`, palco `Stand/Walk/Sheet/Etapas`, export `.obd`/GIF/MP4/HTML, refino com atalhos e caneta vermelha), `Par` (navegador e montador) e atalho para `Estudar > Sprites`.
- **Looks:** navegador de outfits, mounts e addons com prévia da máscara de 4 cores e busca reversa.
- **Estudar:** central de estudo com 7 módulos (`Sprites`, `Mapas`, `Artes/UI`, `FX`, `Áudio`, `Balanceamento`, `Textos`), gráficos casa vs referência e clique direto das anomalias para a aba de correção.
- **Textos:** pares en / pt-BR lado a lado, com as faltas em destaque.
- **Ids:** blocos de storage, opcodes e action ids, com "próximo livre".
- **Créditos, Ajustes e Ajuda (`?`):** `docs/CREDITS.md` + `gen_credits.py`, `forge.json` offline, atalhos e links para READMEs.

## 10. Central de Estudo: bibliotecas de sprites, mapas, artes e dados do jogo (pedido do dono, 2026-12-20)

### 10.1 Objetivo

Medir bibliotecas externas (somente leitura local) e o próprio jogo para aprender perfis estatísticos de qualidade, comparar a casa contra referências, achar o que destoa e alimentar os geradores e validadores da Forge. Nenhuma imagem, recorte de mapa ou nome de terceiro entra no git nem sai da máquina.

### 10.2 Os 7 módulos de estudo

1. **Biblioteca de sprites (pares `.dat/.spr`, folhas PNG e pastas)**
   - **Já existia:** `craft_check.py` (mede densidade de cor, rampas, contorno, ruído, dither, pixels soltos, inclinação, margens, fases, tempo por quadro e classifica em 19 tipos), `craft_measure.py` (grava `craft_bar.json` com p10..p90 por tipo), `item_forge_learn.py` (aprende `style.json` e `parts.json` de itens e variantes), `craft_check.pair_thing` (lê sul, camada 0, até 16 fases), `style_check.py`, `sprite_quality.py` e **`sprite_gate.py`** (`sprite_gate_test.py` no CI, 6 regras: paleta `<= 48` cores e alfa duro, zero recorte nas bordas, `lean` oblíquo `>= 9 px` nas 4 direções com S ou E em `9–26 px`, eixo `105°–155°` sem espelho em `W`, luz topo-esquerda `lit_x <= -10` / `luma_p95 >= 140` / `rim_dark >= 0,75` / `craft_check PASS`, caminhada 8q + `idle` 4q com respiração visível).
   - **Referências oficiais:** `class_redraw`, `plaguemedic` e `crimsonlich`. **O `ghoulshaman` fica descartado como referência de qualidade** (4115 cores na caminhada S, `rim_dark 0,34`, eixo fora e `craft_check FAIL 4/16`).
   - **Velocidade medida no par de hoje:** cerca de 185 itens e 44 outfits por segundo em um núcleo. O par inteiro (48 mil itens, 3,7 mil outfits, 9,7 mil efeitos e 419 mísseis) leva cerca de 5 minutos em 4 núcleos.
   - **O que a Forge faz:** mede cada item, outfit, efeito e míssil (uma figura igual é medida só uma vez); gera `tools/forge/data/sprite_profile.json` com p10, p50 e p90; separa por origem (`base`, `pacote`, `biblioteca`, `código`, `IA`, lidas de `art_import` e dos portões `PAIR_*`); compara casa vs biblioteca; julga arte nova com três notas juntas (`sprite_gate.py`, perfil da casa e barra da biblioteca); e ordena os piores direto para o Estúdio de Refinamento.

2. **Mapas (`.otbm` e capturas/fotos `.png` / `.webp`)**
   - **Já existia:** `area_style_learn.py` e `world_learn.py` para `.otbm` (fonte principal: largura de corredores e salas, nichos, arenas, proporção terra/água/abismo, bordas, luzes, densidade de spawns, filtro e contagem de itens pegáveis ignorados), **`tools/mapstudio/`** (~40 ferramentas de estudo de mapa e revisão de 8 seeds clicáveis via `tools/batch.py`) e **`tools/map/`** (`analyze.py`, `survey.py`, `score_area.py`, `derive_borders.py`, `render.py` contra `docs/MAP_GUIDE.md`).
   - **Criado (`map_png_learn.py`):** leitor/aprendiz offline de capturas e fotos de mapas (`.png`/`.webp`) como apoio de menor prioridade (`lower priority`), com grade configurável (padrão `32 px/sqm`): paleta por bioma, contraste piso/parede, razão espaço aberto vs obstáculo e pontos de luz.
   - **Saída:** `tools/forge/data/map_style_profile.json`, alimentando o gerador de mapa e `audit_plan_look.py`. **Nunca copia recortes literais de tiles.**

3. **Artes, referências visuais e UI (ilustrações, banners, telas de HUD, ícones)**
   - **Já existia:** cerca de 50 geradores em `client/tools/gen_*.py` (`gen_ui_kit.py`, `gen_hd_overlay.py`, `gen_minimap_swatches.py`, `gen_kill_dissolve.py`, `gen_lootbeam_art.py`, `gen_spell_icons.py`, `render_outfit_shaders.py`), `check_text_fit.py` e `check_mobile_layout.py`.
   - **Criado (`art_study.py`):** script offline (Pillow + numpy) para extrair paletas em CIE Lab (cores base, destaque saturado, proporção 60/30/10, giro de matiz sombra → luz), histogramas de luminância, contraste WCAG AA de textos e botões, separação figura/fundo em `1×`/`2×` e margens.
   - **Saída:** `tools/forge/data/art_profile.json` e sugestões de paleta/tokens para `style_check.py` e `docs/UI_DESIGN_SYSTEM.md`, além de comparação com telas do cliente.

4. **Efeitos visuais e projéteis (FX, partículas, auras)**
   - **Já existia:** `craft_check.py --kind effect|missile`, `effects_catalog.csv` e `spell_fx_elements.csv`.
   - **Criado (`fx_study.py`):** audita quantidade de quadros, `ms`/quadro, `peak_at`, `fade_last`, aderência ao alfa da casa (`0/144/255`), área ocupada no tile e legibilidade elemental sobre piso escuro.
   - **Saída:** `tools/forge/data/fx_profile.json` e lista de efeitos fora da curva ou com cauda poluída.

5. **Áudio (SFX, passos, vozes, ambiente e música)**
   - **Já existia:** `gen_sound_levels.py`, `gen_music.py`, `gen_ambience.py`, `gen_sfx.py`, `gen_monster_sfx.py`, `gen_footstep_sfx.py`, `gen_world_sfx.py`, `ffmpeg` e `ffprobe`.
   - **Criado (`audio_study.py`):** audita `LUFS`, pico nos 50 ms mais altos, duração, silêncio morto nas pontas, clipping e fechamento de loop por categoria.
   - **Saída:** `tools/forge/data/audio_profile.json` e fila de relevel/corte para `gen_sfx.py` e geradores irmãos.

6. **Balanceamento, combate e economia**
   - **Já existia:** 44 modelos Python/Lua (`class_dps_model`, `rotation_sim`, `survival_model`, `onehit_model`, `audit_monster_loot`, `progression_model`, `check_npc_prices`).
   - **Criado (`balance_study.py`):** consome a saída `--json` dos modelos e gera um mapa de anomalias por nível, ato e classe (risco de one-hit, hunts fora da curva, dispersão além de `±25%` da mediana e laços de ouro).
   - **Saída:** `tools/forge/data/balance_profile.json` e atalhos diretos para o monstro, item ou magia responsável.

7. **Textos, diálogos e localização (`pt-BR` / `en`)**
   - **Já existia:** `check_pt_terms.py`, `check_locales.py` e `check_text_fit.py`.
   - **Criado (`text_study.py`):** consolida consistência de glossário, estouro de largura em botões/janelas/tooltips e traduções ausentes.
   - **Saída:** `tools/forge/data/text_profile.json` e fila direta para a aba `Textos`.

### 10.3 Tela (`Estudar`)

- Sub-abas por domínio: **`Sprites`**, **`Mapas`**, **`Artes/UI`**, **`FX`**, **`Áudio`**, **`Balanceamento`** e **`Textos`**.
- Seletor de fontes: `+ Adicionar pasta`, `.otbm`, `.dat/.spr`, `.png`/`.webp`, `Reescanear`, **cache por hash** (para não re-medir o que não mudou) e botão **`Estudar`**, rodando como job com barra de progresso e cancelar.
- **Três colunas:**
  - esquerda: categorias e fontes analisadas (com selo `aprendido`, prioridade e contagem de itens ignorados, como pegáveis em `.otbm`);
  - meio: gráficos de faixas (a da casa em dourado, a da biblioteca/referência em cinza, a mediana como um ponto);
  - direita: fila de anomalias/piores com miniatura ou resumo, motivo, dica de conserto e clique direto para abrir no editor correspondente ou no Estúdio de Refinamento de Sprites.
- Botão **`Gravar perfil`** mostra o diff do JSON `tools/forge/data/*_profile.json` antes de gravar.

### 10.4 Regras de privacidade, direitos autorais e fontes (`Sources`)

- Somente leitura nas pastas de biblioteca e no par; nada é escrito nem alterado na fonte.
- **Zero envio externo:** nenhuma arte comprada, doada, de biblioteca, do Drive ou de terceiros sai do PC nem vai para serviço de IA ou rede.
- **Apenas estatísticas no git:** `tools/forge/data/*_profile.json` guarda somente números agregados (p10/p50/p90, histogramas e proporções), nunca imagens, recortes de tiles, IDs privados nem nomes de pacotes/jogos externos (`check_names.py`).
- **Zero cópia literal:** os learners aprendem proporções, paletas, ritmos e métricas; nunca recortam nem colam arte ou mapa de terceiros.
- Cache por hash e relatórios com IDs ficam fora do git, na pasta de trabalho local.
- Cada perfil é refeito quando sua fonte muda; a Forge avisa quando um perfil ficou velho.

### 10.5 Tamanho e entrega incremental

- **Sprites** (`craft_check`, `craft_measure`, `sprite_gate.py`) e **Mapas `.otbm`** (`area_style_learn`, `world_learn`) são quase todo reuso (pequeno, fases 5–6).
- **Implementados em `tools/forge/core/`:** `map_png_learn.py`, `art_study.py`, `fx_study.py`, `audio_study.py`, `balance_study.py` e `text_study.py` (cada um com CLI `--repo . --json`, somente leitura e sem dados externos nos perfis).
