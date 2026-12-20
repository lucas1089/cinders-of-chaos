# Cinders Forge: plano do editor completo

Dono, 2026-12-20: "Veja se podemos fazer um editor completo assim. Coloque todas as funções que não temos e integre todas em
uma ferramenta só." Depois: "Escreva um .MD com tudo o que seria necessário e ponha no repo primeiro" e "Ainda não comece a
criação".

Status: **só plano.** Nada foi construído ainda. As escolhas do dono (2026-12-20): app web local, e primeiro monstros e loot.

A referência foi um kit de outro servidor, visto em capturas de tela. Dele vêm só as ideias, escritas aqui com as nossas
palavras. Nenhum código, arte ou nome dele entra no repo (`check_names.py`).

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

Legenda: **Temos** são os scripts e checagens que já existem. **Falta** é o que a Forge precisa ganhar.

### 3.1 Monstros e loot (fase 1)

- **Temos:**
  - os 153 monstros nossos em XML (`server/data/monster/monsters/chaos/`);
  - `tune_monsters.py` (ajustes por tabela) e `fix_monster_xml.py` (a lista de magias, efeitos e flags que existem);
  - `check_content.py`, `audit_monster_loot.py` (Legendary por kill e por hora, defeitos de loot) e `onehit_model.py` (um golpe contra a vida mais fraca);
  - `gen_bounty_pool.py`, as looks (`monster_*_looks.csv`, `audit_idle_looks.py`, `audit_shared_looks.py`);
  - os nomes de item (`base_item_names.csv`, `chaos_items.xml`) e os nomes pt-BR dos bosses (`boss_names_pt.csv`).
- **Falta:**
  - **Lista** com busca, filtro por faixa de level, boss / hunt, raça e elemento.
  - **Formulário:** nome, descrição, raça, experiência, velocidade, vida, level, look e cores, cadáver, flags, elementos, imunidades, troca de alvo, vozes, summons, script.
  - **Ataques e defesas:** tabela clicável. Nome, intervalo, chance, mínimo e máximo, alcance, raio, comprimento e spread, efeitos, duração e speedchange. Listas fechadas tiradas de `fix_monster_xml.py`.
  - **Loot:** busca de item por nome ou id com o ícone, chance em % (1 a 100000), contagem, e o valor esperado por kill.
  - **"Como aparece no jogo":** o texto do look ("You see a ..."), e o nome pt-BR quando é boss.
  - **Prévia da look:** as 4 direções, parado e andando, no chão do par (a renderização de `datspr.py`).
  - **Comparação com os vizinhos:** vida, golpe, experiência e ouro por kill contra os monstros de level parecido, em percentil.
  - **Checagens ao salvar:** `tune_monsters.py --check`, `check_content.py`, `audit_monster_loot.py`, `onehit_model.py --check`, `gen_bounty_pool.py --check`.
  - **Aviso de conflito:** um campo que uma linha de `tune_monsters.py TUNING` segura é mostrado travado, com a linha. A gravação direta seria desfeita pelo script.
  - **Novo monstro "copiar de":** um nome novo e a linha de registro nos arquivos que o registram.

Cuidado: gravar o XML sem reformatar o arquivo inteiro. Só os blocos alterados são reescritos, no formato da casa. O resto do
texto, comentários incluídos, fica igual byte a byte. O teste de ida e volta faz isso em todos os 153 arquivos.

### 3.2 Itens (fase 2)

- **Temos:**
  - `chaos_items.xml` (273 itens), `items_xml.py` (o leitor único);
  - os `install_*.py` que gravam `items.otb` e `items.xml`;
  - as regras de equipar (`chaos_equip_rules.lua`, `audit_equip_tooltips.py`) e os tipos de arma (`audit_weapon_types.py`);
  - as cobertura por classe (`weapon_coverage.lua`, `gear_coverage.lua`) e os preços (`check_npc_prices.py`, `store_model.lua`).
- **Falta:**
  - Uma grade de sprites e uma lista, com filtros: armas, armaduras, containers, sem entrada no items.xml, sprite nova sem otb.
  - Formulário de atributos com as listas fechadas do motor, e "copiar atributos de".
  - O texto da tooltip como o jogo mostra, os bônus nossos e as regras de equipar.
  - "Usado em": loot de quem, loja de qual NPC, quest, receita.
  - O próximo id livre no otb.
  - Gravação no arquivo nosso certo, ou uma linha de `install_*`.

### 3.3 Magias de jogador e de monstro (fase 3)

- **Temos:**
  - `spells_chaos.xml`, `gen_spell_data.py` (a spelldata do cliente) e os ícones (`check_spell_icons.py`);
  - as Formas e o despertar (`forms.csv`, `gen_forms_data.lua`, `gen_awakened.py`);
  - `check_attack_counts.py`, `check_class_access.py`, `check_rotation_kit.py` e `spell_inputs_test.lua` (toda magia lê level e magic level);
  - os modelos de equilíbrio: `class_dps_model.py`, `rotation_sim.py`, `pvp_model.py`, `survival_model.py`;
  - os efeitos (`check_spell_fx.py`, `effects_catalog.csv`).
- **Falta:**
  - Formulário de magia: palavras, mana, cooldown, level, classes, área, elemento e fórmula.
  - A prévia do efeito, no palco de prévia do Spellbook (`gen_spell_previews.py`).
  - A calculadora de dano por level e magic level, com a mediana da classe.
  - Checagens ao salvar: os modelos acima com `--check`, na faixa de ±25% da mediana.

### 3.4 Vocações e calculadora (fase 3)

- **Temos:**
  - `add_vocations.py`, `docs/CLASSES.md`;
  - `progression_model.lua` (minutos por level), `skill_model.lua` e os modelos de chefe, torre e fenda.
- **Falta:**
  - Tela de vocação: vida, mana e capacidade por level, regeneração, fórmulas.
  - Gráficos de vida, mana e dano por level das 21 classes, com a mediana.
  - A calculadora geral: o golpe de um monstro contra uma classe, o tempo para matar, e a experiência e o ouro por hora de uma hunt.

### 3.5 NPCs, missões e storages (fase 4)

- **Temos:**
  - 37 NPCs em `server/data/npc/`;
  - as quests (`tales_config.lua`, `mainquest_config.lua`, `campaign_config.lua`) e `check_quest_npcs.py` (as marcas de quest);
  - a tabela de storages no `server/README.md` "Storage keys" (blocos de 7100000 a 7127999), e as lojas com `check_npc_prices.py`.
- **Falta:**
  - Editor de NPC: falas por palavra-chave, loja (compra e venda com a checagem de laço de ouro), look e posição no mapa.
  - Editor de missão: passos, a storage de cada passo, as recompensas, e o NPC que dá e recebe.
  - Navegador de storages: quem usa cada chave, as chaves livres de cada bloco, e o alerta de colisão.
  - Os textos pt-BR de cada fala (`check_pt_terms.py`).

### 3.6 Ações de item, scripts e tiles (fase 4)

- **Temos:** as revscripts em `server/data/scripts/chaos/` (core, config e arquivo do motor) e os action ids do mapa (`gen_place_marks.py`).
- **Falta:**
  - A lista de action ids e unique ids com os scripts que os usam, e o próximo livre.
  - Um modelo de script novo no padrão da casa: `*_core.lua`, `*_config.lua`, o arquivo fino do motor e o teste `*_test.lua`.
  - Raids e eventos: o calendário (`season_config.lua`, mini-eventos, invasões) em uma tela de leitura com o horário de Brasília.

### 3.7 Gerador de mapa (fase 5)

- **Temos:** muito, mas em linha de comando e dentro do editor de mapa.
  - **Planejador de área:** `area_plan_*.py`, `areagen_core.lua` e os campos do O1054: ritmo, nichos e arena, veios, cristas e abismos, ilhas, manchas de tom, set pieces e cidades.
  - **Mundo:** `world_gen.py`, `world_campaign.py`, `campaign_audit.py`.
  - **Aprender estilo:** `area_style_learn.py` e `world_learn.py`, a partir de um .otbm, só estatísticas.
  - **Checagens:** `audit_map_tiles.py`, `audit_houses.py`, `audit_hunts.py`, `audit_plan_look.py` e o `map_write_guard.py`.
  - **Editor de mapa:** File > New world, Generate here, Link hunts, Teleport room e Fill all hunts.
- **Falta:**
  - Uma tela com abas: Biblioteca de estilos, Mundo, Terra e água, Natureza, Subterrâneo, Cidades e estradas, Hunts, Spawns, Biomas, Monstros, Paleta, Regras.
  - Os campos de cada aba ligados aos campos do plano.
  - **Biblioteca de estilos:** uma pasta de .otbm e capturas por tipo (hunt, cidade, casa, caverna). "Aprender" roda os learners e mostra, por arquivo, o que foi aprendido. As capturas entram com peso menor.
  - **Prévia:** o mapa gerado com as sprites do par, o zoom de minimapa, as camadas e o andar de cima transparente.
  - **Checar e salvar:** tamanho, terra e água, cidades, casas, hunts, entradas de caverna e spawns, e as regras (nada pegável no chão, ids sem sprite, todo buraco com escada embaixo, casas fechadas, hunts alcançáveis, nenhum pedaço copiado da referência). Grava `.otbm`, `-spawn.xml` e `-house.xml`.

### 3.8 Gráficos e sprites (fase 6)

- **Temos:**
  - **Leitura e checagem do par:** `datspr.py`, `check_pair.py`, `craft_check.py` e `sprite_quality.py`.
  - **Geração:** `gemini_redraw.py`, `nb3_craft.py`, as ferramentas de PixelLab, `pixel_grid.py`, `idle_loop.py`, `oblique_lean.py` e os construtores de par por versão.
- **Falta:**
  - **Navegador do par:** itens, roupas, efeitos e mísseis, com animação e flags.
  - **Montador de objeto:** uma sprite nova vira um item ou uma roupa por um construtor de par (nunca um par editado à mão).
  - **Gerar e comparar:** palavras, manequim ou referência nossa, a resposta, o corte, a checagem e a comparação com as nossas sprites no chão. A regra Sources continua no código: só arte nossa sai.

### 3.9 Site, módulos do cliente, config e servidor (fase 7)

- **Temos:**
  - o site (`website/overlay`, testes PHP) e os módulos do cliente (`client/overlay/modules`, `check_modules.py`, `check_locales.py`);
  - o `chaos-ctl.sh` com o app de admin Android e o desktop.
- **Falta:**
  - Leitura dos módulos e das janelas do cliente com os textos pt-BR faltando.
  - Os configs `*_config.lua` em formulário, com o modelo de equilíbrio de cada um.
  - Um atalho para os comandos do Cinders Admin. A Forge não fala com o VPS: isso continua no app de admin.

## 4. O que vale para todas as telas

- **Barra de status:** o par carregado, quantos efeitos, mísseis, magias e monstros, e "tudo salvo" ou "alterado".
- **Desfazer:** cada gravação guarda a versão anterior. O git continua sendo o histórico.
- **Diff antes de gravar:** a tela mostra só as linhas que mudam no arquivo.
- **Checagens:** o resultado de cada checagem com o comando e a saída, verde ou vermelho. Nada é escondido.
- **Ajuda:** cada tela aponta a seção do README que explica o sistema.
- **Idioma:** os textos da tela em pt-BR e em inglês.
- **Testes:** cada módulo de `core/` tem um teste sem servidor, nas fixtures do repo, rodado no CI. A API tem um teste com o servidor numa porta livre.

## 5. Fases e tamanho

| Fase | Telas | Tamanho | Depende de |
|---|---|---|---|
| 1 | Monstros e loot | grande | só do repo; base e par opcionais |
| 2 | Itens | grande | fase 1 (busca de item, ícones) |
| 3 | Magias, vocações e calculadora | grande | os modelos de equilíbrio |
| 4 | NPCs, missões, storages, scripts e raids | médio | fase 2 (lojas) |
| 5 | Gerador de mapa | grande | o planejador de área e os learners |
| 6 | Gráficos e sprites | médio | o par |
| 7 | Site, cliente, config | pequeno | nenhuma |

Cada fase é um PR. Uma fase só começa com o ok do dono depois de ver a anterior funcionando.

## 6. Perguntas em aberto

- Os monstros da base também entram na lista? Se sim, só leitura, e uma mudança vira uma linha de `tune_monsters.py` ou de um `patch_*.py`.
- A Forge pode fazer commit sozinha, ou só gravar os arquivos e deixar o commit com o dono ou com o Claude?
- O PC do dono tem Python 3.10 ou mais novo, com o checkout do repo? Se não, um `.exe` empacotado entra na fase 1.
- O nome "Cinders Forge" está bom?
