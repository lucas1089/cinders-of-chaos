# Cinders of Chaos | Guia do Codex

Este guia vale para todo o repositório. Reúne as orientações de
[CLAUDE.md](CLAUDE.md) e as decisões de Lucas. Aplique as instruções mais
recentes de Lucas ao trabalho atual. Mantenha aqui as preferências duradouras.
Registre o andamento das tarefas nos PRs e em [ROADMAP.md](ROADMAP.md).

## Como trabalhar com Lucas

- Responda em português do Brasil. Comece pelo resultado. Prefira frases
  curtas, em geral de oito a dez palavras. Evite preâmbulos, frases feitas,
  travessões, parênteses dispensáveis e explicações longas sem pedido.
  Preserve a clareza do código e o idioma de cada arquivo.
- Ao retomar, confira o estado local, a versão atual da main, os PRs abertos
  e integrados, as revisões e os relatórios das últimas execuções. Use o
  histórico do Claude como contexto. Confirme as pendências no código.
  [HANDOFF.md](HANDOFF.md) é um retrato antigo.
- Prossiga com as recomendações aprovadas. Enquanto uma compilação, teste,
  download ou outra operação estiver em andamento, adiante tarefas
  independentes. Acompanhe o resultado, investigue falhas e valide a correção.
  Evite repetir execuções que já cobrem a mesma versão.
- Nas revisões gerais, examine o código e os PRs relacionados. Priorize perda
  de dados, economia, progressão e movimento. Reproduza os bugs, corrija
  a causa e acrescente testes de regressão. Reúna as correções da mesma
  revisão em um único PR. Preserve o trabalho existente.
- Use branches e PRs no GitHub. Confira o diff, as revisões, a versão testada
  e os resultados antes do merge. Para correções autorizadas, integre quando
  prontas. Para mudanças visuais, apresente imagens e aguarde a aprovação
  de Lucas. Respeite rascunhos e bloqueios. Trate deploy, publicação e
  ativação em produção como decisões separadas.
- Informe o que mudou, o que passou, o que falhou e o que falta. Inclua
  links diretos. Diferencie simulação, teste em servidor descartável e
  sessão humana no cliente. Identifique dados de demonstração e limitações.
- Entregue imagens das telas para aprovação. Para uma visão da campanha,
  prefira um MP4 de cerca de um minuto, em português, com o personagem
  andando, a escala do mapa, as etapas principais e as opcionais. Identifique
  percursos renderizados. Para entregas solicitadas no Google Drive ou quando
  o download pelo chat falhar, use o Drive privado de Lucas se autorizado.
  Verifique o arquivo e o link. Preserve as permissões.

## Direção do jogo e do beta

- Preserve a fantasia sombria, a arte original e a paleta do Cinders.
  Use referências de RPG de ação para entender interações, posições e
  atalhos. Descreva ideias com palavras próprias.
- A prioridade do beta previsto para 29/01/2027, às 14h, é o mapa novo,
  o balanceamento e o acabamento. Consulte [BETA.md](docs/BETA.md) e
  [BETA_READINESS.md](docs/BETA_READINESS.md) para datas e critérios atuais.
- A campanha introduz mecânicas permanentes e sazonais, passa pelo prólogo
  e seis atos e termina em Caelith. Depois vem o conteúdo de fim de jogo.
  Mantenha as regiões conectadas a pé, sem portões obrigatórios entre atos.
  Confira cidades, andares, escadas, NPCs, instâncias, chefes e pontos de viagem.
  Teste a missão principal e as opcionais, incluindo marcadores, diálogos,
  objetivos, entrega e recompensa. Verifique os locais no mapa gerado.
- No beta, mantenha o PvP por adesão e apenas o Rift Atlas a partir do nível
  100. Confira o acesso pelo menu e pelo HUD da fenda. Waystone Atlas e
  Ember Atlas ficam desligados. Magias novas e Altar das Brasas dependem dos
  critérios do beta. Oculte recursos desligados nos menus.
- Priorize o cliente principal. Os clientes de jogo em `unity/` e
  `client/android/` estão pausados, inclusive builds, portes, geradores
  e opcodes. O app administrativo em `android/` permanece ativo.

## Janelas e controles no PC

- Com o chat desligado, use somente WASD para o movimento pelo teclado.
  Preserve as diagonais por combinação. Remova setas, teclado numérico
  e teclas diagonais avulsas dos vínculos de movimento, inclusive em
  perfis antigos. Preserve os demais atalhos, o toque e a digitação.
- C abre o perfil à esquerda. I abre o inventário à direita. Permita os
  dois juntos, com o personagem visível. Esc fecha os painéis. P abre a
  árvore de passivas, U o diário, G o Rift Atlas, O os ajustes e M a loja.
  Tab alterna o mapa. Em conflito com um atalho pessoal, confira a
  alternativa com Shift e mostre a combinação efetiva na janela. Respeite o foco do chat, buscas e campos de texto.
- Inclua conversas com NPCs à esquerda e comércio à direita. Confira busca,
  ordenação, preços, colunas, respostas e botões de fechar nas resoluções
  suportadas. Mantenha legíveis os textos em português.
- Oculte minimapa, mapa sobreposto e mapa completo ao abrir janelas.
  Restaure o estado anterior somente quando fechar a última janela.
  Confira também a passagem de conversa para comércio e o mapa já oculto.
- Use uma única janela de notificações no centro superior. Exiba uma por
  vez e enfileire as demais. Pause avisos comuns que encobririam menus.
  Alertas urgentes usam o mesmo espaço. Retome o aviso interrompido.
- Valide no cliente com capturas de cada estado, incluindo dois avisos
  consecutivos. Teste o atalho de fato. Abrir pelo menu pode esconder
  uma falha do teclado.

## Arquitetura e manutenção

- Protocolo 10.98, servidor derivado de TFS 1.4.2 e cliente próprio. As
  bases são externas. Trabalhe nas alterações versionadas. Dados da base
  passam por scripts idempotentes `server/tools/patch_*.py` ou
  `install_*.py`, registrados em `server/tools/install_all.py`.
- Adicione patches numerados em ordem em `server/src-patches/` e
  `client/base-patches/`. Confira o próximo número disponível e aplique
  a sequência completa numa cópia limpa. Preserve os patches anteriores.
- Em `server/data/scripts/chaos/`, separe regras puras em `*_core.lua`,
  valores em `*_config.lua` e integração com a engine em revscripts finos.
  Use `chaos_constants.lua` para recursos compartilhados. Confira colisões
  de opcodes e storages, os blocos reservados de 7100000 a 7127999
  e as tabelas `chaos_*` em `server/sql/`.
- Use JSON em opcodes estendidos, um por módulo. Acima de 8192 bytes,
  use `Chaos.sendChunked`. Atualize os dois lados do protocolo.
- Módulos ficam em `client/overlay/modules/<nome>/`, com arquivos
  `.otmod`, `.otui` e `.lua`. Use `tr()`, tradução pt-BR e os geradores
  de `client/tools/`. Verifique menu, foco, fechamento e redimensionamento.
- Consulte [CLASSES.md](docs/CLASSES.md) e `server/tools/add_vocations.py`.
  Magias de dano e cura usam nível e nível mágico. Linhas de arma também
  usam a habilidade da arma conforme `spell_scaling_config.lua`.
  Rode `server/tests/spell_inputs_test.lua` ao alterar essas entradas.
- Sincronize a documentação afetada no mesmo PR. Use [servidor](server/README.md),
  [módulos](client/MANIFEST.md), [patches](client/BASE.md),
  [editor](mapeditor/README.md) e [balanceamento](server/data/spells/README.md).
  Mantenha os arquivos gerados atualizados.

## Administração e privacidade

- Ao orientar uma operação de VPS, indique primeiro se o app administrativo
  oferece a ação. Dê o caminho por aba, cartão e botão. Em seguida, ofereça
  o comando de terminal como alternativa. Siga essa ordem também na documentação.
- Exponha scripts operacionais por `chaos-ctl.sh` e teste em `chaos_ctl_test.py`.
  Inclua o botão correspondente e a linha em [ADMIN_APP.md](docs/ADMIN_APP.md)
  na mesma mudança. Se o APK instalado for anterior ao botão, informe a
  necessidade de uma nova versão em Config > Atualização do app.
- Proteja contas, registros de jogadores, credenciais, chaves e material
  privado. Revise logs e capturas antes de compartilhá-los. Deixe fora do
  repositório dados reais, exportações de conversas e segredos.
- Evite nomes de outros jogos, clientes e servidores nos arquivos. Nomes
  de pacotes de arte ficam apenas nos créditos e seus derivados. Registre
  toda fonte, biblioteca, ferramenta e arte de terceiros distribuída em
  [CREDITS.md](docs/CREDITS.md) e rode `python3 -I client/tools/gen_credits.py`.

## Arte e animação

- Siga [SPRITE_STYLE.md](docs/SPRITE_STYLE.md) e a seção de arte de
  monstros do [guia técnico](CLAUDE.md#monster-art-owner-2026-12-03).
  Confira primeiro o ângulo oblíquo. Compare com personagens em piso real
  do par, em escala 1x. Inclinação sul ou leste de 9 a 26 pixels.
- Humanoides começam em quatro direções, modo `standard` e vista `oblique`. Evite
  corrigir uma pose frontal por inclinação artificial. Para feras e objetos,
  use `oblique_lean.py` com fator 0,25 quando aplicável. Monstros de caça
  ocupam 3×3, tamanho 72 a 96 e figura de 30 a 73 pixels. Chefes usam
  4×4 e tamanho 112.
- Corpo escuro em carvão, marinho ou ameixa. Use uma cor de destaque
  saturada nas bordas, paleta curta, sombras com variação de matiz e
  contorno seletivo. Programe pulsos, partículas e mudanças de fase em
  camadas separadas. Use alfa 0, 144 ou 255 para os efeitos.
- Aprove as quatro poses antes de animar. Confira mãos, equipamentos,
  asas e escala em cada quadro. Use os modelos `walking-8-frames` e `breathing-idle`.
  A respiração deve ser visível. Siga o procedimento específico de peças móveis e figuras grandes
  do guia técnico. Mostre antes e depois em MP4, nas quatro direções e no piso.
- Lucas permite inspecionar seu acervo para avaliação e escolha. Não envie
  arte comprada, doada, de bibliotecas, do Drive ou de terceiros a geradores
  ou serviços externos. Consulte o saldo antes de consumir créditos.
  Para redesenhos, use somente arte própria já versionada e siga o processo
  de referência 4×4, recorte, limpeza, validação e créditos de `CLAUDE.md`.
  Em redesenhos, preserve a inclinação da fonte e valide `craft_check outfit_3`.
  Registre imagens, tabela, somas e texto usado. Preserve a linha dos pés.
- Para gerar sprites de personagens e criaturas com Nano Banana 3 (modelo
  de imagem Gemini), use o método `nb3-pixel-character-craft` instalado em
  `client/tools/sprites/nb3/` e `.agents/skills/nb3-pixel-character-craft/SKILL.md`
  (guia completo em [SPRITE_STYLE.md](docs/SPRITE_STYLE.md)).
- Carimbe as poses nos manequins CC0 `ref2` em fundo `#FF00FF` plano, com
  blocos virtuais `>= 10x` em 2K: cartas `4:3 2×4` para 8 quadros por chamada
  (`studio_64` para 2×2 e `quad_pet_64` para quadrúpedes) ou `16:9 1×4`
  `h0+h1` para chefes 4×4 (`heroic_128`).
- Aprove `ref1` e uma direção piloto antes do lote. Nomeie a mão que segura
  arma, cajado ou asa em todos os 8 quadros. Mantenha costas sem olhos na
  vista norte, coluna viva sem `--lock-head` em 64/128 px e pés firmes
  (`floatingFootAlert == false`).
- Adaptação obrigatória do Cinders: mantenha paleta sombria própria, sem
  starters anime. Em figuras oblíquas, nunca espelhe `W` a partir de `E`, pois
  o espelho inverte a inclinação de 9 a 26 px. Extraia com
  `extract_nb3_strip.py`, audite com `assemble_sheet.py --emit-meta` e
  valide com `oblique_lean.py`, `walk_sheet.py`, `craft_check.py`,
  `style_check.py`, `sprite_quality.py` e `sprite_gate.py`.
- Regra oficial de qualidade (`client/tools/sprites/sprite_gate.py`,
  testada por `sprite_gate_test.py`): paleta `<= 48` cores na caminhada S,
  alfa duro `0/255`, zero `#FF00FF`, zero recorte nas bordas, `lean` positivo
  `>= 9 px` nas 4 direções com S ou E em `9–26 px` (alvo `14–22 px`),
  eixo `105°–155°`, `W` sem espelho (`flip_h IoU <= 0,85`), luz `lit_x <= -10`,
  `luma_p95 >= 140`, `rim_dark >= 0,75`, `craft_check PASS`, caminhada 8q
  com `feet_span <= 4` e `idle` 4q com respiração visível (`top_bob >= 1` ou
  `h_span >= 1`, `distinct >= 3`, sem repetidos consecutivos).
- Referências oficiais: `class_redraw`, `plaguemedic` e `crimsonlich`.
  O `ghoulshaman` fica descartado como referência de qualidade.
- O par compilado de sprites fica fora da branch de código. Use os
  importadores de `client/tools/sprites/` e registre os hashes no manifesto.
  O pacote Windows é manual e usa a branch privada `windows-assets`.

## Verificação antes de entregar

Consulte [ci.yml](.github/workflows/ci.yml) e o catálogo em
[CLAUDE.md](CLAUDE.md#commands) para os testes específicos. Use Python
isolado com `-I`. Todo Lua deve funcionar em LuaJIT e Lua 5.3.
Na raiz, execute os blocos aplicáveis. Comece pelos testes afetados.

```bash
(
  set -e
  cd server
  for t in tests/*_test.lua; do
    luajit "$t"
    lua5.3 "$t"
  done
)
```

```bash
(
  set -e
  for t in client/overlay/modules/*/*_test.lua; do
    luajit "$t"
    lua5.3 "$t"
  done
  python3 -I tools/ci/check_modules.py
  python3 -I tools/ci/check_locales.py
  python3 -I tools/ci/check_topbar_widgets.py
  python3 -I tools/ci/check_topbar_tree.py
  python3 -I tools/ci/check_window_close.py
)
```

- Rode `python3 -I tools/ci/check_content.py`, `python3 -I tools/ci/check_names.py`
  e `python3 -I tools/ci/check_credits.py` quando aplicáveis. Confira o diff.
- Em cópias de teste, use `python3 -I server/tools/install_all.py SERVER_DIR --dry-run`
  e `client/tools/assemble_client.sh BASE_CLIENTE SAIDA`. Confira a instalação
  real e a repetição do instalador quando o fluxo mudar.
- Para interface, use `ui-tour.yml`. Para campanha, use `live-testers.yml`
  com `world=campaign` e `mode=worldwalk`. Leia os relatórios e os logs.
  Diferencie PASS, SKIP, FAIL e INCOMPLETE. Verifique cada classe e cada
  magia. A ausência de recusa por si só não comprova recarga, cura, dano
  ou efeito. Mantenha chaves experimentais restritas ao ambiente de teste.
