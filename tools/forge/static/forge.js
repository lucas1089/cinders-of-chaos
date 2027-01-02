/* Cinders Forge: what every page and window shares about unsaved work. A page that keeps what it loaded says so here once: `dirty` when
   something typed is not saved, `reload` to read its file again. The undo, the browser's close and the windows ask here. Runs in Node too. */
(function (root) {
  'use strict';
  const OVER = new Set(['modal-diff', 'modal-cmdk', 'modal-owner', 'modal-guide']); // these lie over another window and give it back
  /** env: tab() the page on screen, label(p) its name, ask(text), toast(text, bad), windows() every window of the sheet, sheet(open) */
  function make(env) {
    const pages = [], sure = (fn) => { try { return Boolean(fn()); } catch (_) { return false; } }; // a page not loaded yet has nothing to lose
    let shown = '', under = [];
    const open = (p) => !p.modal || p.modal === shown || under.includes(p.modal);
    const dirty = (p) => open(p) && (!p.old || p.keeps) && sure(p.draft ? () => p.first !== undefined && JSON.stringify(p.draft()) !== p.first : p.dirty || (() => false));
    const words = (list) => { const n = [...new Set(list.map(env.label))]; return `As mudanças que você não gravou em ${n.join(', ')} serão perdidas. Continuar?`; };
    const ask = (list) => !list.length || Boolean(env.ask(words(list)));
    /** p: tab, modal for a window, dirty() or draft() (compared with the one at base()), loaded(), reload(), keeps: a reload leaves the draft */
    function page(p) {
      pages.push(p);
      return { dirty: () => dirty(p), leave: () => ask(dirty(p) ? [p] : []), base: () => { p.first = JSON.stringify(p.draft()); },
        /** true when what is loaded still holds; false once after the files changed: the page reads again */
        fresh: (loaded) => { const ok = Boolean(loaded) && !p.old; p.old = false; return ok; } };
    }
    const unsaved = () => pages.filter(dirty);
    /** the files changed under the pages: by our own undo (asked before), or elsewhere: then a page with unsaved work keeps it */
    async function changed(mine) {
      const kept = [];
      for (const p of pages) {
        if (!p.reload || !open(p) || !sure(p.loaded)) continue;
        if (!mine && !p.keeps && dirty(p)) { kept.push(p); continue; }
        if (!p.modal && !p.now && env.tab() !== p.tab) { p.old = true; continue; }
        p.old = false; try { await p.reload(); } catch (e) { env.toast(e.message, true); }
      }
      if (kept.length) env.toast(`Um arquivo voltou atrás. O que você não gravou ficou na tela: ${[...new Set(kept.map(env.label))].join(', ')}.`, true);
    }
    const paint = () => { env.windows().forEach((w) => w.classList.toggle('hidden', w.id !== shown)); env.sheet(Boolean(shown)); };
    function openModal(id) {
      if (!env.windows().some((w) => w.id === id)) throw new Error(`Janela ${id} não existe.`);
      if (!OVER.has(id)) under = []; else if (shown && shown !== id) under = [...under.filter((q) => q !== id), shown];
      shown = id; paint();
    }
    function closeModals() { shown = ''; under = []; paint(); }
    /** the person closes the window on top: the covered one comes back, a maker with unsaved work asks; false when they stay */
    function dismiss() {
      if (under.length) { shown = under.pop(); paint(); return true; }
      if (!ask(pages.filter((p) => p.modal && dirty(p)))) return false;
      closeModals(); return true;
    }
    /** every window goes, asked once */
    const dismissAll = () => { if (!ask(pages.filter((p) => p.modal && dirty(p)))) return false; closeModals(); return true; };
    return { page, unsaved, mayLose: () => ask(unsaved().filter((p) => !p.keeps)), changed, openModal, closeModals, dismiss, dismissAll, shown: () => shown };
  }
  /** the save of the difference window: one at a time; when the file was refused the button works again */
  function saver(button, isOpen, toast) {
    let fn = null;
    return { set: (f) => { fn = f; }, drop: () => { fn = null; }, run: async () => {
      if (!fn) return; const mine = fn, was = button.disabled; fn = null; button.disabled = true;
      try { await mine(); } catch (e) { toast(e.message, true); } finally { if (isOpen() && !fn) { fn = mine; button.disabled = was; } }
    } };
  }
  const api = { make, saver };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.ForgePages = api;
}(typeof window === 'undefined' ? globalThis : window));
(() => {
  'use strict';
  if (typeof document === 'undefined') return; // Node reads only the part above

  const TABS = [
    { id: 'monsters', g: 'content', pt: 'Monstros', en: 'Monsters', phase: 1, ready: true },
    { id: 'items', g: 'content', pt: 'Itens', en: 'Items', phase: 2, ready: true, descPt: 'Grade de sprites, atributos, bônus do Cinders, regras de equipar e XML isolado com .bak.' },
    { id: 'spells', g: 'content', pt: 'Magias', en: 'Spells', phase: 3, ready: true, descPt: 'Formulário de magias, Forms, Despertar, prévia de efeitos e calculadora de dano.' },
    { id: 'vocations', g: 'content', pt: 'Vocações', en: 'Vocations', phase: 3, ready: true, descPt: 'Cartões lado a lado das 21 classes, matriz por nível e sistemas próprios.' },
    { id: 'groups', g: 'world', pt: 'Raides e eventos', en: 'Raids and events', phase: 8, ready: true, descPt: 'As masmorras, a raide, as invasões e os mini-eventos: salas, ondas, chefes e prêmios, com o tempo de cada luta.' },
    { id: 'scenes', g: 'content', pt: 'Cutscenes', en: 'Cutscenes', phase: 8, ready: true, descPt: 'Cenas numa linha do tempo: câmera, falas, figuras e efeitos, e quando cada uma toca.' },
    { id: 'season', g: 'content', pt: 'Temporada', en: 'Season', phase: 8, ready: true, descPt: 'O passe, os desafios, os marcos e os poderes da temporada, e o rascunho da próxima.' },
    { id: 'tree', g: 'content', pt: 'Árvore de passivas', en: 'Passive tree', phase: 8, ready: true, descPt: 'Os nós da árvore: atributos, classes, ligações e nós novos, com o teste das construções.' },
    { id: 'npcs', g: 'content', pt: 'NPCs', en: 'NPCs', phase: 4, ready: true, descPt: 'Falas por palavra-chave, lojas com checagem de laço de ouro e posição no mapa.' },
    { id: 'quests', g: 'content', pt: 'Missões', en: 'Quests', phase: 4, ready: true, descPt: 'Passos, storages, recompensas e NPCs de entrega.' },
    { id: 'crafts', g: 'content', pt: 'Artesanato', en: 'Crafting', phase: 8, ready: true, descPt: 'Orbes, gemas, essências, forja, troféus, joias, cartas e receitas, com chance, ouro e horas.' },
    { id: 'feats', g: 'content', pt: 'Conquistas', en: 'Achievements', phase: 8, ready: true, descPt: 'Conquistas ligadas a monstro, zona ou conto, os títulos de todos os sistemas e os contos.' },
    { id: 'shop', g: 'content', pt: 'Loja', en: 'Store', phase: 8, ready: true, descPt: 'Preços, vitrine da semana, promoções e passe, com cada aparência vestida no personagem.' },
    { id: 'map', g: 'world', pt: 'Mapa', en: 'Map', phase: 5, ready: true, descPt: '12 sub-abas, biblioteca mista .otbm + .png, revisão em 8 seeds e compile como job.' },
    { id: 'editor', g: 'world', pt: 'Editor', en: 'Editor', phase: 8, ready: true, descPt: 'Editor de mapas: pincéis, geradores, busca, diagnóstico e teste andando.' },
    { id: 'hunt', g: 'world', pt: 'Nova caçada', en: 'New hunt', phase: 8, ready: true, descPt: 'Uma caçada inteira num fluxo só: lugar, monstros, saque, inimigo do fim e missão.' },
    { id: 'campaign', g: 'world', pt: 'Campanha', en: 'Campaign', phase: 8, ready: true, descPt: 'Capítulos, zonas, monstros, cidades e chefes do mundo, com a auditoria.' },
    { id: 'calendar', g: 'world', pt: 'Calendário', en: 'Calendar', phase: 8, ready: true, descPt: 'Temporadas, invasões e eventos numa linha do tempo, e o que cai junto.' },
    { id: 'sprites', g: 'art', pt: 'Sprites', en: 'Sprites', phase: 6, ready: true, descPt: 'Catálogo de aprovação, palco 4 direções, exportadores (.obd/GIF/MP4) e refino.' },
    { id: 'looks', g: 'art', pt: 'Looks', en: 'Looks', phase: 7, ready: true, descPt: 'Navegador de outfits, mounts e addons com máscara de 4 cores e busca reversa.' },
    { id: 'sounds', g: 'art', pt: 'Sons', en: 'Sounds', phase: 8, ready: true, descPt: 'Ouvir, trocar e ajustar o volume dos sons do jogo, e a voz de cada monstro.' },
    { id: 'windows', g: 'art', pt: 'Janelas', en: 'Windows', phase: 8, ready: true, descPt: 'As janelas do cliente: mova e mude o tamanho, a cor e o texto das peças, no computador e no celular.' },
    { id: 'studio', g: 'art', pt: 'Divulgação', en: 'Promotion', phase: 8, ready: true, descPt: 'Imagem e texto de uma zona, um chefe ou um item, prontos para você revisar e postar.' },
    { id: 'study', g: 'art', pt: 'Estudar', en: 'Study', phase: 5, ready: true, descPt: 'Central de Estudo: sprites, mapas, artes/UI, FX, áudio, balanceamento e textos.' },
    { id: 'calc', g: 'check', pt: 'Calculadora', en: 'Calculator', phase: 3, ready: true, descPt: 'Dano, vida, tempo para matar e XP/ouro por hora por classe e nível.' },
    { id: 'buildlab', g: 'check', pt: 'Builds', en: 'Builds', phase: 8, ready: true, descPt: 'Monte dois personagens e compare dano, vida e tempo em cada chefe.' },
    { id: 'journey', g: 'check', pt: 'Jornada', en: 'Journey', phase: 8, ready: true, descPt: 'O que abre em cada nível, as horas de jogo até lá e os trechos longos sem novidade.' },
    { id: 'links', g: 'check', pt: 'Ligações', en: 'Links', phase: 8, ready: true, descPt: 'Tudo que usa um item, um monstro ou um NPC, e o que para de funcionar sem ele.' },
    { id: 'history', g: 'check', pt: 'Histórico', en: 'History', phase: 8, ready: true, descPt: 'Antes e depois de qualquer conteúdo, e a volta de uma parte só.' },
    { id: 'economy', g: 'check', pt: 'Economia', en: 'Economy', phase: 8, ready: true, descPt: 'O que uma mudança de saque ou de preço faz com o ouro do servidor em semanas.' },
    { id: 'ideas', g: 'check', pt: 'Tarefas', en: 'Tasks', phase: 8, ready: true, descPt: 'O quadro do que fazer, com os bugs e as sugestões dos jogadores, e a ferramenta certa de cada um.' },
    { id: 'health', g: 'check', pt: 'Saúde', en: 'Health', phase: 8, ready: true, descPt: 'O que falta, o que ninguém usa e o que está quebrado.' },
    { id: 'players', g: 'check', pt: 'Jogadores', en: 'Players', phase: 8, ready: true, descPt: 'Onde os jogadores morrem, as caçadas vazias, os chefes que ninguém vence e as magias sem uso.' },
    { id: 'news', g: 'check', pt: 'Novidades', en: 'News', phase: 8, ready: true, descPt: 'A nota de atualização para os jogadores, nas duas línguas, com o que mudou desde a última.' },
    { id: 'texts', g: 'check', pt: 'Textos', en: 'Texts', phase: 4, ready: true, descPt: 'Pares en / pt-BR com regras do check_pt_terms.py e check_locales.py.' },
    { id: 'ids', g: 'check', pt: 'Ids', en: 'IDs', phase: 4, ready: true, descPt: 'Blocos de storages, opcodes e action ids com próximo livre e colisão.' },
    { id: 'credits', g: 'check', pt: 'Créditos', en: 'Credits', phase: 7, ready: true, descPt: 'Leitura e validação de docs/CREDITS.md com gen_credits.py, áudio, QA, pacotes e configs.' },
    { id: 'settings', g: 'foot', pt: 'Ajustes', en: 'Settings', phase: 1, ready: true },
    { id: 'help', g: 'foot', pt: 'Ajuda', en: 'Help', phase: 1, ready: true },
  ];

  // the rail: groups in this order, one line icon a page (24 x 24, drawn here)
  const RAIL = [['content', 'Conteúdo', 'Content'], ['world', 'Mundo', 'World'], ['art', 'Arte', 'Art'], ['check', 'Conferir', 'Check'], ['foot', '', '']];
  const ICONS = {
    monsters: 'M5 4c1 3 2 4 4 5h6c2-1 3-2 4-5 1 5 0 8-2 10l-2 6H9l-2-6C5 12 4 9 5 4zM9.500 13.500h.01M14.500 13.500h.01',
    items: 'M14 4l6-1-1 6-9 9-4-1-1-4zM6 17l-3 4M5 13l6 6',
    spells: 'M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 1-3-1-5 1-9zM8 21h8',
    vocations: 'M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6zM12 8v7M9 11h6',
    scenes: 'M3 9h18v11H3zM3 9l2-5 17 2M9 4l-2 5M15 5l-2 4M10 12l5 3-5 3z',
    groups: 'M3 21V9l4-3 4 3v12M11 13h10v8M15 21v-4h3v4M3 21h18',
    history: 'M3 12a9 9 0 1 0 3-6.7M3 4v5h5M12 7v5l3 2',
    windows: 'M4 5h16v14H4zM4 9h16M7 7h.01M13 13h4v3h-4z',
    studio: 'M4 10v4h3l7 4V6l-7 4zM17 9a4 4 0 0 1 0 6',
    ideas: 'M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v6h-4z',
    feats: 'M8 4h8v6a4 4 0 0 1-8 0zM8 6H4v1a4 4 0 0 0 4 4M16 6h4v1a4 4 0 0 1-4 4M12 14v4M8 20h8',
    shop: 'M4 9h16l-1 12H5zM8 9V7a4 4 0 0 1 8 0v2',
    crafts: 'M5 21h14M7 21l2-6h6l2 6M4 9h12l4 3-4 3H9c-3 0-5-2-5-6zM9 9V5h5v4',
    journey: 'M4 20c6 0 4-8 10-8s4-8 6-8M4 20v-4M20 4h-4M14 12h.01',
    links: 'M6 8a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 22a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM8 7l3 9M16.500 8.500L13 16M9 5l6 1',
    buildlab: 'M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3M7.5 14h9',
    economy: 'M3 17l6-6 4 4 8-9M15 6h6v6',
    players: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
    npcs: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c1-4 4-6 8-6s7 2 8 6',
    quests: 'M7 3h11v15a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3h9a3 3 0 0 0 3 3M7 3v15M10 8h5M10 12h5',
    map: 'M9 4L3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14',
    editor: 'M4 20l1-4L16 5l3 3L8 19zM13 8l3 3M14 20h6',
    hunt: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 1v4M12 19v4M1 12h4M19 12h4',
    campaign: 'M6 21V4M6 5c4-3 7 3 12 0v9c-5 3-8-3-12 0',
    news: 'M4 5h13v14H6a2 2 0 01-2-2V5zM17 9h3v8a2 2 0 01-2 2M7.5 9h6M7.5 12.5h6M7.5 16h4',
    sounds: 'M4 9v6h4l5 4V5L8 9H4zM16 8.5a5 5 0 010 7M18.5 6a8.5 8.5 0 010 12',
    season: 'M12 3a9 9 0 100 18 9 9 0 000-18M12 7v5l3 2M4 4l3 2M20 4l-3 2',
    tree: 'M12 21v-7M12 14l-5-4M12 14l5-4M12 14V8M12 8a2 2 0 100-4 2 2 0 000 4M6 10a2 2 0 100-4 2 2 0 000 4M18 10a2 2 0 100-4 2 2 0 000 4',
    calendar: 'M4 6h16v14H4zM4 10h16M8 3v4M16 3v4M8 14h3M13 14h3',
    sprites: 'M4 4h16v16H4zM4 9.330h16M4 14.660h16M9.330 4v16M14.660 4v16',
    looks: 'M12 3a4 4 0 0 1 4 4c0 2-1 3-1 4l5 3v7H4v-7l5-3c0-1-1-2-1-4a4 4 0 0 1 4-4z',
    study: 'M12 6c-2-2-5-2-8-2v14c3 0 6 0 8 2 2-2 5-2 8-2V4c-3 0-6 0-8 2zM12 6v14',
    calc: 'M5 3h14v18H5zM8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16h.01M12 16h.01M16 16h.01',
    health: 'M3 12h4l2-6 4 12 3-8 1 2h4',
    texts: 'M4 6V4h16v2M12 4v16M9 20h6',
    ids: 'M9 4L7 20M17 4l-2 16M4 9h16M4 15h16',
    credits: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM15 9.500a4 4 0 1 0 0 5',
    settings: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 9.500a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5zM9 19.500a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5z',
    help: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.500 9.500c0-3 5-3 5 0 0 2-2.500 2-2.500 4M12 17h.01',
  };
  const icon = (id) => `<svg class="rail-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[id] || ICONS.help}"/></svg>`;

  const I18N = {
    'pt-BR': {
      search_cmd: 'Buscar', undo: 'Desfazer', check: 'Checar', commit: 'Publicar', save: 'Gravar ✓',
      new_monster: '+ Novo', duplicate: 'Duplicar', select_monster: 'Selecione um monstro na lista à esquerda.',
      copy: 'Copiar', unsaved: 'alterado', revert: 'Reverter',
      readonly_notice: 'Somente leitura. Mudanças em monstros da base ou Lua passam por script de patch ou tune_monsters.py.',
      in_game: 'Como aparece no jogo', look_preview: 'Prévia da look', neighbors: 'Comparação com vizinhos',
      check_and_save: 'Checar e gravar', run_ci: 'Rodar CI',
      settings_title: 'Ajustes locais (forge.json)',
      settings_desc: 'Caminhos locais são editados direto em tools/forge/forge.json por segurança. Aqui você altera idioma e porta.',
      repo_dir: 'Pasta do repositório', base_dir: 'Pasta data/ da base (opcional, somente leitura)',
      pair_dir: 'Pasta do par Tibia.dat / Tibia.spr (opcional, somente leitura)',
      language: 'Idioma', port: 'Porta local', save_settings: 'Salvar ajustes', help_title: 'Ajuda e atalhos',
      sub_general: 'Geral', sub_attacks: 'Ataques', sub_defense: 'Defesa', sub_loot: 'Loot', sub_looks: 'Looks', sub_script: 'Script',
      all: 'Todos', boss: 'Boss', hunt: 'Hunt', base: 'Base', lua: 'Lua',
      saved_all: '● tudo salvo', dirty_one: '● alterações não gravadas',
      no_pair: 'sem par (silhueta)', pair_ok: 'par carregado',
      no_errors: 'Nenhum erro nas regras locais.',
    },
    en: {
      search_cmd: 'Search', undo: 'Undo', check: 'Check', commit: 'Publish', save: 'Save ✓',
      new_monster: '+ New', duplicate: 'Duplicate', select_monster: 'Select a monster from the list on the left.',
      copy: 'Copy', unsaved: 'modified', revert: 'Revert',
      readonly_notice: 'Read-only. Changes to base or Lua monsters go through a patch script or tune_monsters.py.',
      in_game: 'In-game preview', look_preview: 'Look preview', neighbors: 'Neighbor comparison',
      check_and_save: 'Check & save', run_ci: 'Run CI',
      settings_title: 'Local settings (forge.json)',
      settings_desc: 'Local paths are edited directly in tools/forge/forge.json for safety. Change language and port here.',
      repo_dir: 'Repository path', base_dir: 'Base server data/ path (optional, read-only)',
      pair_dir: 'Tibia.dat / Tibia.spr folder (optional, read-only)',
      language: 'Language', port: 'Local port', save_settings: 'Save settings', help_title: 'Help & shortcuts',
      sub_general: 'General', sub_attacks: 'Attacks', sub_defense: 'Defense', sub_loot: 'Loot', sub_looks: 'Looks', sub_script: 'Script',
      all: 'All', boss: 'Boss', hunt: 'Hunt', base: 'Base', lua: 'Lua',
      saved_all: '● all saved', dirty_one: '● unsaved changes',
      no_pair: 'no pair (silhouette)', pair_ok: 'pair loaded',
      no_errors: 'No local rule errors.',
    },
  };

  const state = {
    lang: 'pt-BR',
    tab: 'monsters',
    subtab: 'general',
    status: null,
    lists: null,
    monsters: [],
    filter: { q: '', source: 'all', level: 'all', race: 'all', sort: 'name' },
    selectedId: null,
    detail: null,
    origModel: null,
    model: null,
    dirty: false,
    validation: { ok: true, errors: [], warnings: [] },
    previewMode: 'stand',
    previewZoom: 2,
    previewPhase: 0,
    previewTimer: null,
    paletteTarget: 'head',
    jobs: [],
    jobPoll: null,
    lastDiff: null,
  };

  const $ = (id) => document.getElementById(id);
  const t = (k) => (I18N[state.lang] && I18N[state.lang][k]) || I18N['pt-BR'][k] || k;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const clone = (x) => JSON.parse(JSON.stringify(x));
  const fmtNum = (n) => Number(n || 0).toLocaleString(state.lang === 'en' ? 'en-US' : 'pt-BR');

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: opts.body ? { 'Content-Type': 'application/json' } : undefined,
      ...opts,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    const text = await res.text();
    const data = text ? JSON.parse(text) : {};
    if (!res.ok && !opts.allowError) {
      throw new Error(data.error || `HTTP ${res.status}`);
    }
    return { ok: res.ok, status: res.status, data };
  }

  let toastTimer = null;
  function toast(msg, isErr = false) {
    const el = $('toast');
    el.textContent = msg;
    el.style.borderColor = isErr ? 'var(--err)' : 'var(--accent)';
    el.classList.remove('hidden');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add('hidden'), 3200);
  }

  function applyI18n() {
    document.documentElement.lang = state.lang;
    window.ForgeLang.set(state.lang).catch((e) => toast(e.message, true));
    $('btn-lang').textContent = state.lang === 'en' ? 'EN' : 'PT-BR';
    document.querySelectorAll('[data-i18n]').forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    renderTabs();
    renderSourceChips();
    renderSubtabs();
    renderStatusbar();
  }

  function renderTabs() {
    const nav = $('primary-tabs');
    nav.innerHTML = RAIL.map(([g, pt, en]) => {
      const head = pt ? `<h2 class="rail-head">${esc(state.lang === 'en' ? en : pt)}</h2>` : '';
      return `<div class="rail-group rail-${g}">${head}${TABS.filter((tb) => tb.g === g).map((tb) => {
        const label = state.lang === 'en' ? tb.en : tb.pt;
        const on = state.tab === tb.id;
        return `<button class="rail-tab${on ? ' active' : ''}" type="button" data-tab="${tb.id}" title="${esc(label)}"${on ? ' aria-current="page"' : ''}>${icon(tb.id)}<span>${esc(label)}</span></button>`;
      }).join('')}</div>`;
    }).join('');
    const now = nav.querySelector('.active');
    if (now) now.scrollIntoView({ block: 'nearest' });
    nav.querySelectorAll('[data-tab]').forEach((btn) => {
      btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });
  }

  function switchTab(id) {
    state.tab = id;
    renderTabs();
    const isKnown = Boolean($(`view-${id}`));
    document.querySelectorAll('.main-area > [id^="view-"]').forEach((v) => v.classList.toggle('hidden', v.id !== (isKnown ? `view-${id}` : 'view-roadmap')));
    if (id !== 'editor' && window.ForgeEditor) window.ForgeEditor.sleep();
    if (id !== 'looks' && window.ForgeLooks && window.ForgeLooks.stopTimer) window.ForgeLooks.stopTimer();

    if (id === 'items') {
      if (window.ForgeItems) window.ForgeItems.activate();
    } else if (id === 'spells') {
      if (window.ForgeSpells) window.ForgeSpells.activate();
    } else if (id === 'vocations') {
      if (window.ForgeVocations) window.ForgeVocations.activate();
    } else if (id === 'calc') {
      if (window.ForgeCalc) window.ForgeCalc.activate();
    } else if (id === 'npcs') {
      if (window.ForgeNpcs) window.ForgeNpcs.activate();
    } else if (id === 'quests') {
      if (window.ForgeQuests) window.ForgeQuests.activate();
    } else if (id === 'texts') {
      if (window.ForgeTexts) window.ForgeTexts.activate();
    } else if (id === 'ids') {
      if (window.ForgeIds) window.ForgeIds.activate();
    } else if (id === 'map') {
      if (window.ForgeMap) window.ForgeMap.activate();
    } else if (id === 'editor') {
      if (window.ForgeEditor) window.ForgeEditor.activate();
    } else if (id === 'sprites') {
      if (window.ForgeSprites) window.ForgeSprites.activate();
    } else if (id === 'looks') {
      if (window.ForgeLooks) window.ForgeLooks.activate();
    } else if (id === 'study') {
      if (window.ForgeStudy) window.ForgeStudy.activate();
    } else if (id === 'calendar') {
      if (window.ForgeCalendar) window.ForgeCalendar.activate().catch((e) => toast(e.message, true));
    } else if (id === 'hunt') {
      if (window.ForgeHunt) window.ForgeHunt.activate().catch((e) => toast(e.message, true));
    } else if (id === 'campaign') {
      if (window.ForgeCampaign) window.ForgeCampaign.activate().catch((e) => toast(e.message, true));
    } else if (id === 'news') {
      if (window.ForgeNews) window.ForgeNews.activate().catch((e) => toast(e.message, true));
    } else if (id === 'sounds') {
      if (window.ForgeSounds) window.ForgeSounds.activate().catch((e) => toast(e.message, true));
    } else if (id === 'season') {
      if (window.ForgeSeason) window.ForgeSeason.activate().catch((e) => toast(e.message, true));
    } else if (id === 'tree') {
      if (window.ForgeTree) window.ForgeTree.activate().catch((e) => toast(e.message, true));
    } else if (id === 'scenes') {
      if (window.ForgeCutscenes) window.ForgeCutscenes.activate().catch((e) => toast(e.message, true));
    } else if (id === 'groups') {
      if (window.ForgeGroups) window.ForgeGroups.activate().catch((e) => toast(e.message, true));
    } else if (id === 'history') {
      if (window.ForgeHistory) window.ForgeHistory.activate().catch((e) => toast(e.message, true));
    } else if (id === 'windows') {
      if (window.ForgeWindows) window.ForgeWindows.activate().catch((e) => toast(e.message, true));
    } else if (id === 'studio') {
      if (window.ForgeStudio) window.ForgeStudio.activate().catch((e) => toast(e.message, true));
    } else if (id === 'ideas') {
      if (window.ForgeIdeas) window.ForgeIdeas.activate().catch((e) => toast(e.message, true));
    } else if (id === 'feats') {
      if (window.ForgeFeats) window.ForgeFeats.activate().catch((e) => toast(e.message, true));
    } else if (id === 'shop') {
      if (window.ForgeShop) window.ForgeShop.activate().catch((e) => toast(e.message, true));
    } else if (id === 'crafts') {
      if (window.ForgeCrafts) window.ForgeCrafts.activate().catch((e) => toast(e.message, true));
    } else if (id === 'journey') {
      if (window.ForgeJourney) window.ForgeJourney.activate().catch((e) => toast(e.message, true));
    } else if (id === 'links') {
      if (window.ForgeLinks) window.ForgeLinks.activate().catch((e) => toast(e.message, true));
    } else if (id === 'buildlab') {
      if (window.ForgeBuildLab) window.ForgeBuildLab.activate().catch((e) => toast(e.message, true));
    } else if (id === 'economy') {
      if (window.ForgeEconomy) window.ForgeEconomy.activate().catch((e) => toast(e.message, true));
    } else if (id === 'players') {
      if (window.ForgePlayers) window.ForgePlayers.activate().catch((e) => toast(e.message, true));
    } else if (id === 'health') {
      if (window.ForgeHealth) window.ForgeHealth.activate().catch((e) => toast(e.message, true));
    } else if (id === 'credits') {
      if (window.ForgeOps) window.ForgeOps.activate();
    } else if (id === 'settings') {
      loadSettingsForm();
    } else if (!isKnown) {
      const info = TABS.find((x) => x.id === id);
      $('rm-phase').textContent = `Fase ${info.phase} no plano`;
      $('rm-title').textContent = state.lang === 'en' ? info.en : info.pt;
      $('rm-desc').textContent = info.descPt || '';
    }
    if (id === 'monsters') {
      $('btn-save').disabled = !isEditable() || !state.dirty || !state.validation.ok;
    } else if (id === 'items' && window.ForgeItems) {
      window.ForgeItems.syncSaveButton();
    } else if (id === 'spells' && window.ForgeSpells) {
      window.ForgeSpells.syncSaveButton();
    } else if (id === 'npcs' && window.ForgeNpcs) {
      window.ForgeNpcs.syncSaveButton();
    } else if (id === 'map' && window.ForgeMap) {
      window.ForgeMap.syncSaveButton();
    } else {
      $('btn-save').disabled = true;
    }
  }

  function renderSourceChips() {
    const row = $('source-chips');
    const items = [
      ['all', t('all')],
      ['boss', t('boss')],
      ['hunt', t('hunt')],
      ['base', t('base')],
      ['lua', t('lua')],
    ];
    row.innerHTML = items.map(([val, label]) =>
      `<button type="button" class="btn-chip ${state.filter.source === val ? 'active' : ''}" data-src="${val}">${esc(label)}</button>`
    ).join('');
    row.querySelectorAll('[data-src]').forEach((b) => {
      b.addEventListener('click', () => {
        state.filter.source = b.dataset.src;
        renderSourceChips();
        renderMonsterList();
      });
    });
  }

  function populateRaceFilter() {
    const sel = $('filter-race');
    const races = (state.lists && state.lists.races) || [];
    sel.innerHTML = `<option value="all">${state.lang === 'en' ? 'Race' : 'Raça'}</option>` +
      races.map((r) => `<option value="${esc(r)}">${esc(r)}</option>`).join('');
  }

  function filteredMonsters() {
    const q = state.filter.q.trim().toLowerCase();
    const src = state.filter.source;
    const lv = state.filter.level;
    const race = state.filter.race;
    const list = state.monsters.filter((m) => {
      if (src === 'boss' && !m.is_boss) return false;
      if (src === 'hunt' && m.category !== 'hunt') return false;
      if (src === 'base' && m.source !== 'base') return false;
      if (src === 'lua' && m.source !== 'lua') return false;
      if (race !== 'all' && m.race.toLowerCase() !== race.toLowerCase()) return false;
      if (lv !== 'all') {
        const ml = m.level || 0;
        if (lv === '1-100' && !(ml >= 1 && ml <= 100)) return false;
        if (lv === '101-400' && !(ml >= 101 && ml <= 400)) return false;
        if (lv === '401-800' && !(ml >= 401 && ml <= 800)) return false;
        if (lv === '801-1500' && !(ml >= 801 && ml <= 1500)) return false;
        if (lv === '1501+' && !(ml >= 1501)) return false;
      }
      if (q) {
        const hay = `${m.name} ${m.pt_name} ${m.family} ${m.rel_path} ${m.look_type} ${m.element}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    const sort = state.filter.sort;
    list.sort((a, b) => {
      if (sort === 'level-desc') return (b.level || 0) - (a.level || 0) || a.name.localeCompare(b.name);
      if (sort === 'level-asc') return (a.level || 0) - (b.level || 0) || a.name.localeCompare(b.name);
      if (sort === 'hp-desc') return (b.health || 0) - (a.health || 0) || a.name.localeCompare(b.name);
      if (sort === 'xp-desc') return (b.experience || 0) - (a.experience || 0) || a.name.localeCompare(b.name);
      return a.name.localeCompare(b.name);
    });
    return list;
  }

  // the picture of a list row; a look the pair does not have leaves an empty square
  const lookTint = (l) => ['head', 'body', 'legs', 'feet', 'addons'].map((k) => `&${k}=${Math.max(0, Number((l || {})[k]) || 0)}`).join('');
  const rowPic = (kind, id, tint = '') => {
    const ready = state.status && state.status.sprites && state.status.sprites.available;
    if (kind === 'monster') return `<span class="mr-pic">${ready && id ? `<img src="/api/sprite/monster?m=${encodeURIComponent(id)}" alt="" loading="lazy">` : ''}</span>`;
    if (!ready || !Number(id)) return '<span class="mr-pic"></span>';
    const url = kind === 'item' ? `/api/sprite/item?id=${Number(id)}` : `/api/sprite/outfit?look=${Number(id)}&dir=s${tint}`;
    return `<span class="mr-pic"><img src="${url}" alt="" loading="lazy"></span>`;
  };
  document.addEventListener('error', (ev) => {
    const img = ev.target;
    if (img.tagName === 'IMG' && img.parentElement && img.parentElement.classList.contains('mr-pic')) img.remove();
  }, true);

  function renderMonsterList() {
    const list = filteredMonsters();
    $('list-count').textContent = `${list.length} / ${state.monsters.length}`;
    const el = $('monster-list');
    el.innerHTML = list.slice(0, 600).map((m) => {
      const tags = [];
      if (m.is_boss) tags.push('<span class="mr-tag boss">boss</span>');
      else if (m.source === 'base') tags.push('<span class="mr-tag">base</span>');
      else if (m.source === 'lua') tags.push('<span class="mr-tag">lua</span>');
      if (m.locked_count > 0) tags.push(`<span class="mr-tag lock" title="Campos travados">🔒${m.locked_count}</span>`);
      const active = m.id === state.selectedId ? 'active' : '';
      return `<button type="button" class="monster-row ${active}" data-mid="${esc(m.id)}" role="option" aria-selected="${active ? 'true' : 'false'}">
        ${rowPic('monster', m.look_type || (m.look || {}).item ? m.id : '')}
        <div style="min-width:0">
          <div class="mr-name">${esc(m.name)}${tags.join('')}</div>
          <div class="mr-sub">${esc([m.family || m.race || m.source, m.element].filter((v) => v && v !== '-').join(' · '))}</div>
        </div>
        <div class="mr-lv">${m.level ? m.level : ''}</div>
      </button>`;
    }).join('');
    if (list.length > 600) {
      el.innerHTML += `<div class="muted" style="padding:8px;font-size:11.5px;text-align:center;">+${list.length - 600} (refine a busca)</div>`;
    }
    el.querySelectorAll('[data-mid]').forEach((btn) => {
      btn.addEventListener('click', () => { if (!(state.dirty && state.selectedId === btn.dataset.mid)) selectMonster(btn.dataset.mid); });
    });
  }

  async function selectMonster(id) {
    if (state.dirty && id !== state.selectedId) {
      if (!confirm('Existem alterações não gravadas. Descartar e abrir outro monstro?')) return;
    }
    const mine = state.asked = (state.asked || 0) + 1, { data } = await api(`/api/monsters/detail?id=${encodeURIComponent(id)}`);
    if (mine !== state.asked) return; // another monster was chosen meanwhile
    state.selectedId = id;
    state.detail = data;
    state.origModel = clone(data.model);
    state.model = clone(data.model);
    state.validation = data.validation || { ok: true, errors: [], warnings: [] };
    state.dirty = false;
    $('editor-empty').classList.add('hidden');
    $('editor-content').classList.remove('hidden');
    renderMonsterList();
    renderEditor();
    renderPreview();
    renderValidation();
    renderStatusbar();
  }

  function findLock(field) {
    const locks = (state.detail && state.detail.locked_fields) || [];
    return locks.find((l) => l.field === field) || locks.find((l) => l.field === field.split('.')[0]);
  }

  function lockBadge(field) {
    const lk = findLock(field);
    if (!lk) return '';
    return `<button type="button" class="lock-btn" data-lock-field="${esc(field)}" title="${esc(lk.owner_file)}">🔒 tune</button>`;
  }

  function fieldErrors(field) {
    return (state.validation.errors || []).filter((e) => e.field === field);
  }

  function errorHtml(field) {
    const errs = fieldErrors(field);
    if (!errs.length) return '';
    return errs.map((e) => `<div class="field-error">${esc(e.message)}</div>`).join('');
  }

  function isEditable() {
    return Boolean(state.detail && state.detail.editable);
  }

  function renderSubtabs() {
    const tabs = [
      ['general', t('sub_general')],
      ['attacks', t('sub_attacks')],
      ['defense', t('sub_defense')],
      ['loot', t('sub_loot')],
      ['looks', t('sub_looks')],
      ['script', t('sub_script')],
    ];
    const el = $('editor-subtabs');
    el.innerHTML = tabs.map(([id, label]) =>
      `<button type="button" class="subtab ${state.subtab === id ? 'active' : ''}" data-sub="${id}" role="tab">${esc(label)}</button>`
    ).join('');
    el.querySelectorAll('[data-sub]').forEach((b) => {
      b.addEventListener('click', () => {
        state.subtab = b.dataset.sub;
        renderSubtabs();
        renderEditorBody();
      });
    });
  }

  function renderEditor() {
    if (!state.detail) return;
    const m = state.detail.meta;
    $('ed-title').textContent = state.model.root.name || m.name;
    $('ed-source-badge').textContent = m.source.toUpperCase();
    $('ed-source-badge').className = 'badge ' + (m.editable ? 'badge-gold' : '');
    $('ed-category-badge').textContent = m.category;
    $('ed-file').textContent = m.repo_rel;
    $('readonly-banner').classList.toggle('hidden', m.editable);
    $('ed-dirty-badge').classList.toggle('hidden', !state.dirty);
    $('btn-revert').classList.toggle('hidden', !state.dirty);
    $('btn-save').disabled = !m.editable || !state.dirty || !state.validation.ok;
    $('btn-dup-monster').disabled = m.source !== 'xml';
    $('btn-bossfight').classList.toggle('hidden', !m.is_boss);
    window.ForgeMonLab.start();
    $('btn-bossfight').onclick = () => window.ForgeBossFight.open(m.name.toLowerCase());
    renderSubtabs();
    renderEditorBody();
  }

  function markDirty() {
    state.dirty = JSON.stringify(state.model) !== JSON.stringify(state.origModel);
    $('ed-dirty-badge').classList.toggle('hidden', !state.dirty);
    $('btn-revert').classList.toggle('hidden', !state.dirty);
    $('btn-save').disabled = !isEditable() || !state.dirty || !state.validation.ok;
    renderPreview();
    renderStatusbar();
    scheduleValidate();
  }

  let valTimer = null;
  function scheduleValidate() {
    clearTimeout(valTimer);
    valTimer = setTimeout(async () => {
      if (!state.selectedId || !isEditable()) return;
      try {
        const { data } = await api('/api/monsters/validate', {
          method: 'POST',
          body: { id: state.selectedId, model: state.model, orig_model: state.origModel },
        });
        state.validation = data;
        $('btn-save').disabled = !state.dirty || !state.validation.ok;
        renderValidation();
        // Refresh inline errors without destroying focus when possible
        $('ed-title').textContent = state.model.root.name || '';
      } catch (e) {
        console.error(e);
      }
    }, 180);
  }

  function getFlag(key) {
    const fl = (state.model.flags || []).find((f) => f.key.toLowerCase() === key.toLowerCase());
    return fl ? String(fl.value) : '';
  }

  function setFlag(key, value) {
    state.model.flags = state.model.flags || [];
    const idx = state.model.flags.findIndex((f) => f.key.toLowerCase() === key.toLowerCase());
    if (value === '' || value == null) {
      if (idx >= 0) state.model.flags.splice(idx, 1);
    } else if (idx >= 0) {
      state.model.flags[idx].value = String(value);
    } else {
      state.model.flags.push({ key, value: String(value) });
    }
    markDirty();
  }

  function renderEditorBody() {
    const body = $('editor-body');
    if (!state.model) { body.innerHTML = ''; return; }
    const ro = !isEditable() ? 'disabled' : '';
    const sub = state.subtab;

    if (sub === 'general') {
      const r = state.model.root;
      const h = state.model.health;
      const lv = state.model.level || { min: '', max: '' };
      const tc = state.model.targetchange || { attr_name: 'interval', interval: '', chance: '' };
      const boolFlags = (state.lists.bool_flags || []);
      body.innerHTML = `
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Identidade e base</h3></div>
          <div class="field-row">
            <label class="field">
              <span class="field-label">Nome ${lockBadge('root.name')}</span>
              <input class="input" data-bind="root.name" value="${esc(r.name)}" ${ro}>
              ${errorHtml('root.name')}
            </label>
            <label class="field">
              <span class="field-label">nameDescription ${lockBadge('root.nameDescription')}</span>
              <input class="input" data-bind="root.nameDescription" value="${esc(r.nameDescription)}" ${ro}>
              ${errorHtml('root.nameDescription')}
            </label>
          </div>
          <div class="field-row-4">
            <label class="field">
              <span class="field-label">Raça</span>
              <select class="select" data-bind="root.race" ${ro}>
                <option value=""></option>
                ${state.lists.races.map((x) => `<option value="${esc(x)}" ${r.race === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}
              </select>
            </label>
            <label class="field">
              <span class="field-label">Experiência ${lockBadge('root.experience')}</span>
              <input class="input mono" type="number" data-bind="root.experience" value="${esc(r.experience)}" ${ro}>
            </label>
            <label class="field">
              <span class="field-label">Velocidade ${lockBadge('root.speed')}</span>
              <input class="input mono" type="number" data-bind="root.speed" value="${esc(r.speed)}" ${ro}>
              ${errorHtml('root.speed')}
            </label>
            <label class="field">
              <span class="field-label">Skull</span>
              <select class="select" data-bind="root.skull" ${ro}>
                <option value=""></option>
                ${state.lists.skulls.map((x) => `<option value="${esc(x)}" ${r.skull === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}
              </select>
            </label>
          </div>
          <div class="field-row-4">
            <label class="field">
              <span class="field-label">Vida atual ${lockBadge('health.now')}</span>
              <input class="input mono" type="number" data-bind="health.now" value="${esc(h.now)}" ${ro}>
            </label>
            <label class="field">
              <span class="field-label">Vida máx. ${lockBadge('health.max')}</span>
              <input class="input mono" type="number" data-bind="health.max" value="${esc(h.max)}" ${ro}>
              ${errorHtml('health.max')}
            </label>
            <label class="field">
              <span class="field-label">Level mín. ${lockBadge('level.min')}</span>
              <input class="input mono" type="number" data-bind="level.min" value="${esc(lv.min)}" ${ro}>
            </label>
            <label class="field">
              <span class="field-label">Level máx. ${lockBadge('level.max')}</span>
              <input class="input mono" type="number" data-bind="level.max" value="${esc(lv.max)}" ${ro}>
            </label>
          </div>
        </div>

        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Target change e postura</h3></div>
          <div class="field-row-4">
            <label class="field">
              <span>Intervalo (ms)</span>
              <input class="input mono" type="number" data-tc="interval" value="${esc(tc.interval)}" ${ro}>
            </label>
            <label class="field">
              <span>Chance (%)</span>
              <input class="input mono" type="number" data-tc="chance" value="${esc(tc.chance)}" ${ro}>
            </label>
            <label class="field">
              <span>targetDistance</span>
              <input class="input mono" type="number" data-num-flag="targetdistance" value="${esc(getFlag('targetdistance'))}" ${ro}>
            </label>
            <label class="field">
              <span>staticAttack (%)</span>
              <input class="input mono" type="number" data-num-flag="staticattack" value="${esc(getFlag('staticattack'))}" ${ro}>
            </label>
          </div>
          <div class="field-row-3">
            <label class="field">
              <span>runOnHealth</span>
              <input class="input mono" type="number" data-num-flag="runonhealth" value="${esc(getFlag('runonhealth'))}" ${ro}>
            </label>
            <label class="field">
              <span>lightLevel</span>
              <input class="input mono" type="number" data-num-flag="lightlevel" value="${esc(getFlag('lightlevel'))}" ${ro}>
            </label>
            <label class="field">
              <span>lightColor</span>
              <input class="input mono" type="number" data-num-flag="lightcolor" value="${esc(getFlag('lightcolor'))}" ${ro}>
            </label>
          </div>
        </div>

        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Flags (pílulas)</h3></div>
          <div class="flag-pills">
            ${boolFlags.map((fk) => {
              const on = getFlag(fk) === '1';
              return `<button type="button" class="flag-pill ${on ? 'on' : ''}" data-flag-pill="${esc(fk)}" ${ro}>${esc(fk)}</button>`;
            }).join('')}
          </div>
        </div>
      `;
    } else if (sub === 'attacks') {
      body.innerHTML = renderSpellsSection('attacks', state.model.attacks || [], ro);
    } else if (sub === 'defense') {
      const df = state.model.defenses || { armor: '', defense: '', spells: [] };
      const caps = (state.detail && state.detail.resist_caps) || { normal: 40, boss: 75, fire_resist_percent: 90 };
      const isBoss = getFlag('isboss') === '1';
      body.innerHTML = `
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Armadura e defesa ${lockBadge('defenses.armor')}</h3></div>
          <div class="field-row">
            <label class="field"><span>Armor</span><input class="input mono" type="number" data-bind="defenses.armor" value="${esc(df.armor)}" ${ro}></label>
            <label class="field"><span>Defense</span><input class="input mono" type="number" data-bind="defenses.defense" value="${esc(df.defense)}" ${ro}></label>
          </div>
        </div>
        ${renderSpellsSection('defenses', df.spells || [], ro)}
        <div class="section-box">
          <div class="section-head">
            <h3 class="section-title">Elementos (teto ${isBoss ? caps.boss : caps.normal}%) ${lockBadge('elements')}</h3>
            <button type="button" class="btn btn-secondary btn-xs" id="btn-add-elem" ${ro}>+ Elemento</button>
          </div>
          <div id="elements-list" class="form-grid">
            ${(state.model.elements || []).map((el, i) => `
              <div class="field-row-3" style="align-items:center">
                <select class="select" data-el-idx="${i}" data-el-k="key" ${ro}>
                  ${state.lists.elements.map((k) => `<option value="${esc(k)}" ${el.key === k ? 'selected' : ''}>${esc(k)}</option>`).join('')}
                </select>
                <input class="input mono" type="number" data-el-idx="${i}" data-el-k="value" value="${esc(el.value)}" ${ro}>
                <button type="button" class="btn btn-danger btn-xs" data-del-elem="${i}" ${ro}>×</button>
              </div>
            `).join('') || '<span class="muted">Sem elementos definidos.</span>'}
          </div>
        </div>
        <div class="section-box">
          <div class="section-head">
            <h3 class="section-title">Imunidades (sem fogo)</h3>
            <button type="button" class="btn btn-secondary btn-xs" id="btn-add-imm" ${ro}>+ Imunidade</button>
          </div>
          <div class="flag-pills">
            ${state.lists.immunities.map((ik) => {
              const on = (state.model.immunities || []).some((x) => x.key.toLowerCase() === ik && (x.value === '1' || x.style === 'name'));
              return `<button type="button" class="flag-pill ${on ? 'on' : ''}" data-imm-pill="${esc(ik)}" ${ro}>${esc(ik)}</button>`;
            }).join('')}
          </div>
        </div>
      `;
    } else if (sub === 'loot') {
      const rate = (state.detail && state.detail.rate_loot) || 1;
      const loot = state.model.loot || [];
      const added = (state.detail && state.detail.added_loot) || [];
      body.innerHTML = `
        <div class="section-box">
          <div class="loot-summary">
            <div>
              <strong>rateLoot:</strong> <span class="mono badge badge-gold">${rate}×</span>
              <span class="muted" style="margin-left:8px;">chance 100000 = 100%</span>
              ${lockBadge('loot')}
            </div>
            <div>
              <span class="muted">Ouro esperado/kill:</span>
              <strong id="loot-gold-est" class="mono"></strong>
            </div>
          </div>
          <div class="loot-search-wrap">
            <input id="loot-item-search" class="input" type="search" placeholder="+ Buscar item por nome ou id para adicionar..." autocomplete="off" ${ro}>
            <div id="loot-item-results" class="item-results hidden"></div>
          </div>
          <table class="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Item / comentário</th>
                <th>Chance</th>
                <th>%</th>
                <th>Qtd máx.</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              ${loot.map((it, i) => {
                const pct = Math.min(100, (Number(it.chance || 0) * rate) / 1000).toFixed(2);
                return `<tr>
                  <td><input class="input mono" style="width:74px" data-loot-i="${i}" data-loot-k="id" value="${esc(it.id)}" ${ro}></td>
                  <td><input class="input" data-loot-i="${i}" data-loot-k="comment" value="${esc(it.comment)}" placeholder="comentário" ${ro}></td>
                  <td><input class="input mono" style="width:82px" type="number" min="1" max="100000" data-loot-i="${i}" data-loot-k="chance" value="${esc(it.chance)}" ${ro}></td>
                  <td class="mono muted">${pct}%</td>
                  <td><input class="input mono" style="width:62px" type="number" min="1" data-loot-i="${i}" data-loot-k="countmax" value="${esc(it.countmax)}" ${ro}></td>
                  <td><button type="button" class="btn btn-danger btn-xs" data-del-loot="${i}" ${ro}>×</button></td>
                </tr>`;
              }).join('') || '<tr><td colspan="6" class="muted">Sem itens no XML.</td></tr>'}
            </tbody>
          </table>
        </div>
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Loot efetivo adicionado no boot (addLoot)</h3><span class="badge">${added.length}</span></div>
          ${added.length ? `<table class="data-table mono"><thead><tr><th>Origem</th><th>ID</th><th>Item</th><th>Chance</th><th>Preço</th></tr></thead><tbody>
            ${added.map((r) => `<tr><td>${esc(r.source)}</td><td>${r.id}</td><td>${esc(r.name)}</td><td>${r.chance} (${(r.chance / 1000).toFixed(2)}%)</td><td>${fmtNum(r.price)} gp</td></tr>`).join('')}
          </tbody></table>` : '<span class="muted">Nenhuma linha addLoot encontrada para este monstro (ou luajit indisponível).</span>'}
        </div>
      `;
      updateGoldEstimate();
      window.ForgeMonLab.box(body);
    } else if (sub === 'looks') {
      const lk = state.model.look || {};
      const pal = state.lists.outfit_palette || [];
      const curTarget = state.paletteTarget || 'head';
      const curIdx = Number(lk[curTarget] || 0);
      body.innerHTML = `
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Aparência e corpo ${lockBadge('look.type')}</h3></div>
          <div class="field-row-3">
            <label class="field"><span>lookType</span><input class="input mono" type="number" data-bind="look.type" value="${esc(lk.type)}" ${ro}>${errorHtml('look.type')}</label>
            <label class="field"><span>corpse (id)</span><input class="input mono" type="number" data-bind="look.corpse" value="${esc(lk.corpse)}" ${ro}>${errorHtml('look.corpse')}</label>
            <label class="field"><span>mount</span><input class="input mono" type="number" data-bind="look.mount" value="${esc(lk.mount)}" ${ro}></label>
          </div>
          <div class="field-row-4">
            <label class="field"><span>typeex</span><input class="input mono" type="number" data-bind="look.typeex" value="${esc(lk.typeex)}" ${ro}></label>
            <label class="field"><span>addons</span><input class="input mono" type="number" min="0" max="3" data-bind="look.addons" value="${esc(lk.addons)}" ${ro}></label>
            <label class="field"><span>Cor ativa</span><span class="mono">${esc(curTarget)}: ${curIdx}</span></label>
          </div>
        </div>
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Cores (133 cores do cliente) ${lockBadge('look.head')}</h3></div>
          <div class="palette-wrap">
            <div class="palette-tabs">
              ${['head', 'body', 'legs', 'feet'].map((part) => {
                const idx = Number(lk[part] || 0);
                const hex = pal[idx] || '#444';
                return `<button type="button" class="btn-chip ${curTarget === part ? 'active' : ''}" data-pal-part="${part}">
                  <span class="palette-swatch-bar" style="background:${hex}"></span> ${part}: ${idx}
                </button>`;
              }).join('')}
            </div>
            <div class="palette-grid">
              ${pal.map((hex, idx) => `<button type="button" class="pal-cell ${idx === curIdx ? 'active' : ''}" style="background:${hex}" data-pal-idx="${idx}" title="#${idx} ${hex}" ${ro}></button>`).join('')}
            </div>
          </div>
        </div>
      `;
    } else if (sub === 'script') {
      const evs = state.model.events || [];
      const vo = state.model.voices || { attr_name: 'interval', interval: '5000', chance: '10', entries: [] };
      const su = state.model.summons || { maxSummons: '1', entries: [] };
      body.innerHTML = `
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Script raiz e eventos</h3></div>
          <label class="field">
            <span>script (server/data/monster/scripts/)</span>
            <select class="select mono" data-bind="root.script" ${ro}>
              <option value="">(nenhum)</option>
              ${(state.lists.monster_scripts || []).map((s) => `<option value="${esc(s)}" ${state.model.root.script === s ? 'selected' : ''}>${esc(s)}</option>`).join('')}
            </select>
          </label>
          <div class="field-row">
            <label class="field">
              <span>Adicionar CreatureEvent</span>
              <select class="select mono" id="ev-add-select" ${ro}>
                <option value="">(escolha)</option>
                ${(state.lists.events || []).map((ev) => `<option value="${esc(ev)}">${esc(ev)}</option>`).join('')}
              </select>
            </label>
            <div style="display:flex;align-items:flex-end;"><button type="button" class="btn btn-secondary btn-sm" id="btn-add-ev" ${ro}>+ Evento</button></div>
          </div>
          <div class="flag-pills">
            ${evs.map((ev, i) => `<button type="button" class="flag-pill on" data-del-ev="${i}" title="Remover" ${ro}>${esc(ev)} ×</button>`).join('') || '<span class="muted">Sem eventos.</span>'}
          </div>
        </div>
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Summons ${lockBadge('summons')}</h3><button type="button" class="btn btn-secondary btn-xs" id="btn-add-summon" ${ro}>+ Summon</button></div>
          <label class="field" style="max-width:140px"><span>maxSummons</span><input class="input mono" type="number" id="su-max" value="${esc(su.maxSummons)}" ${ro}></label>
          ${(su.entries || []).map((s, i) => `
            <div class="field-row-4" style="align-items:center">
              <input class="input" placeholder="nome" data-su-i="${i}" data-su-k="name" value="${esc(s.name)}" ${ro}>
              <input class="input mono" placeholder="interval" type="number" data-su-i="${i}" data-su-k="interval" value="${esc(s.interval)}" ${ro}>
              <input class="input mono" placeholder="chance" type="number" data-su-i="${i}" data-su-k="chance" value="${esc(s.chance)}" ${ro}>
              <button type="button" class="btn btn-danger btn-xs" data-del-su="${i}" ${ro}>×</button>
            </div>
          `).join('') || '<span class="muted">Sem summons.</span>'}
        </div>
        <div class="section-box">
          <div class="section-head"><h3 class="section-title">Falas (voices)</h3><button type="button" class="btn btn-secondary btn-xs" id="btn-add-voice" ${ro}>+ Fala</button></div>
          <div class="field-row">
            <label class="field"><span>interval (ms)</span><input class="input mono" type="number" id="vo-iv" value="${esc(vo.interval)}" ${ro}></label>
            <label class="field"><span>chance (%)</span><input class="input mono" type="number" id="vo-ch" value="${esc(vo.chance)}" ${ro}></label>
          </div>
          ${(vo.entries || []).map((v, i) => `
            <div class="field-row" style="grid-template-columns:1fr auto;align-items:center">
              <input class="input" data-vo-i="${i}" value="${esc(v.sentence)}" ${ro}>
              <button type="button" class="btn btn-danger btn-xs" data-del-vo="${i}" ${ro}>×</button>
            </div>
          `).join('') || '<span class="muted">Sem falas.</span>'}
        </div>
      `;
    }

    wireEditorEvents(body);
  }

  function renderSpellsSection(block, list, ro) {
    const title = block === 'attacks' ? 'Ataques' : 'Magias de defesa';
    const lockTag = block === 'attacks' ? lockBadge('attacks') : lockBadge('defenses.spells');
    return `
      <div class="section-box">
        <div class="section-head">
          <h3 class="section-title">${title} ${lockTag}</h3>
          <button type="button" class="btn btn-secondary btn-xs" data-add-spell="${block}" ${ro}>+ Adicionar</button>
        </div>
        <div class="form-grid">
          ${list.map((sp, i) => `
            <div class="section-box" style="background:var(--inset);padding:8px">
              <div class="field-row-4">
                <label class="field"><span>Magia</span>
                  <select class="select mono" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="name" ${ro}>
                    <option value="">(script)</option>
                    ${state.lists.spells.map((sn) => `<option value="${esc(sn)}" ${(sp.name || '').toLowerCase() === sn ? 'selected' : ''}>${esc(sn)}</option>`).join('')}
                  </select>
                </label>
                <label class="field"><span>interval</span><input class="input mono" type="number" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="interval" value="${esc(sp.interval)}" ${ro}></label>
                <label class="field"><span>chance %</span><input class="input mono" type="number" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="chance" value="${esc(sp.chance)}" ${ro}></label>
                <div style="display:flex;align-items:flex-end;justify-content:flex-end;"><button type="button" class="btn btn-danger btn-xs" data-del-sp-b="${block}" data-del-sp-i="${i}" ${ro}>Remover</button></div>
              </div>
              <div class="field-row-4">
                <label class="field"><span>min</span><input class="input mono" type="number" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="min" value="${esc(sp.min)}" ${ro}></label>
                <label class="field"><span>max</span><input class="input mono" type="number" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="max" value="${esc(sp.max)}" ${ro}></label>
                <label class="field"><span>range</span><input class="input mono" type="number" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="range" value="${esc(sp.range)}" ${ro}></label>
                <label class="field"><span>radius</span><input class="input mono" type="number" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="radius" value="${esc(sp.radius)}" ${ro}></label>
              </div>
              <div class="field-row-4">
                <label class="field"><span>areaEffect</span>
                  <select class="select mono" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="areaEffect" ${ro}>
                    <option value=""></option>
                    ${state.lists.magic_effects.map((fx) => `<option value="${esc(fx)}" ${sp.areaEffect === fx ? 'selected' : ''}>${esc(fx)}</option>`).join('')}
                  </select>
                </label>
                <label class="field"><span>shootEffect</span>
                  <select class="select mono" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="shootEffect" ${ro}>
                    <option value=""></option>
                    ${state.lists.shoot_effects.map((fx) => `<option value="${esc(fx)}" ${sp.shootEffect === fx ? 'selected' : ''}>${esc(fx)}</option>`).join('')}
                  </select>
                </label>
                <label class="field"><span>length</span><input class="input mono" type="number" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="length" value="${esc(sp.length)}" ${ro}></label>
                <label class="field"><span>speedchange</span><input class="input mono" type="number" data-sp-b="${block}" data-sp-i="${i}" data-sp-k="speedchange" value="${esc(sp.speedchange)}" ${ro}></label>
              </div>
            </div>
          `).join('') || '<span class="muted">Nenhuma entrada.</span>'}
        </div>
      </div>
    `;
  }

  function wireEditorEvents(body) {
    body.querySelectorAll('[data-lock-field]').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        openOwnerModal(btn.dataset.lockField);
      });
    });

    body.querySelectorAll('[data-bind]').forEach((el) => {
      el.addEventListener('input', () => {
        const [sec, key] = el.dataset.bind.split('.');
        if (sec === 'level') {
          state.model.level = state.model.level || { min: '', max: '' };
          state.model.level[key] = el.value;
        } else {
          state.model[sec] = state.model[sec] || {};
          state.model[sec][key] = el.value;
        }
        markDirty();
      });
    });

    body.querySelectorAll('[data-tc]').forEach((el) => {
      el.addEventListener('input', () => {
        state.model.targetchange = state.model.targetchange || { attr_name: 'interval', interval: '', chance: '' };
        state.model.targetchange[el.dataset.tc] = el.value;
        markDirty();
      });
    });

    body.querySelectorAll('[data-num-flag]').forEach((el) => {
      el.addEventListener('input', () => setFlag(el.dataset.numFlag, el.value));
    });

    body.querySelectorAll('[data-flag-pill]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const fk = btn.dataset.flagPill;
        const next = getFlag(fk) === '1' ? '0' : '1';
        setFlag(fk, next);
        btn.classList.toggle('on', next === '1');
      });
    });

    // Spells add/edit/del
    body.querySelectorAll('[data-add-spell]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const b = btn.dataset.addSpell;
        const arr = b === 'attacks' ? (state.model.attacks = state.model.attacks || []) : (state.model.defenses.spells = state.model.defenses.spells || []);
        arr.push({ name: b === 'attacks' ? 'physical' : 'healing', interval: '2000', chance: '20', min: b === 'attacks' ? '-100' : '50', max: b === 'attacks' ? '-200' : '120', areaEffect: '', shootEffect: '' });
        markDirty();
        renderEditorBody();
      });
    });
    body.querySelectorAll('[data-del-sp-b]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const b = btn.dataset.delSpB;
        const i = Number(btn.dataset.delSpI);
        const arr = b === 'attacks' ? state.model.attacks : state.model.defenses.spells;
        arr.splice(i, 1);
        markDirty();
        renderEditorBody();
      });
    });
    body.querySelectorAll('[data-sp-b]').forEach((el) => {
      el.addEventListener('input', () => {
        const b = el.dataset.spB;
        const i = Number(el.dataset.spI);
        const arr = b === 'attacks' ? state.model.attacks : state.model.defenses.spells;
        arr[i][el.dataset.spK] = el.value;
        markDirty();
      });
    });

    // Elements / Immunities
    const addElem = $('btn-add-elem');
    if (addElem) addElem.addEventListener('click', () => {
      state.model.elements = state.model.elements || [];
      state.model.elements.push({ key: 'firePercent', value: '10' });
      markDirty();
      renderEditorBody();
    });
    body.querySelectorAll('[data-el-idx]').forEach((el) => {
      el.addEventListener('input', () => {
        state.model.elements[Number(el.dataset.elIdx)][el.dataset.elK] = el.value;
        markDirty();
      });
    });
    body.querySelectorAll('[data-del-elem]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.model.elements.splice(Number(btn.dataset.delElem), 1);
        markDirty();
        renderEditorBody();
      });
    });
    body.querySelectorAll('[data-imm-pill]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const ik = btn.dataset.immPill;
        state.model.immunities = state.model.immunities || [];
        const idx = state.model.immunities.findIndex((x) => x.key.toLowerCase() === ik);
        if (idx >= 0) state.model.immunities.splice(idx, 1);
        else state.model.immunities.push({ key: ik, value: '1', style: 'attr' });
        markDirty();
        btn.classList.toggle('on', idx < 0);
      });
    });

    // Loot editing & search
    body.querySelectorAll('[data-loot-i]').forEach((el) => {
      el.addEventListener('input', () => {
        state.model.loot[Number(el.dataset.lootI)][el.dataset.lootK] = el.value;
        markDirty();
        updateGoldEstimate();
        window.ForgeMonLab.paint();
      });
    });
    body.querySelectorAll('[data-del-loot]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.model.loot.splice(Number(btn.dataset.delLoot), 1);
        markDirty();
        renderEditorBody();
      });
    });
    const ls = $('loot-item-search');
    const lr = $('loot-item-results');
    if (ls && lr) {
      let ltimer = null;
      ls.addEventListener('input', () => {
        clearTimeout(ltimer);
        const q = ls.value.trim();
        if (!q) { lr.classList.add('hidden'); return; }
        ltimer = setTimeout(async () => {
          const { data } = await api(`/api/items?q=${encodeURIComponent(q)}&limit=18`);
          lr.innerHTML = (data.items || []).map((it) =>
            `<button type="button" class="item-result-row" data-pick-id="${it.id}" data-pick-name="${esc(it.name)}">
              <span><strong class="mono">${it.id}</strong> ${esc(it.name || '(sem nome)')}</span>
              <span class="muted mono">${it.price ? fmtNum(it.price) + ' gp' : ''}</span>
            </button>`
          ).join('') || '<div class="muted" style="padding:8px">Nenhum item.</div>';
          if (state.detail.prices) (data.items || []).forEach((it) => { state.detail.prices[it.id] = [it.name || '', it.price || 0]; });
          lr.classList.remove('hidden');
          lr.querySelectorAll('[data-pick-id]').forEach((row) => {
            row.addEventListener('click', () => {
              state.model.loot = state.model.loot || [];
              state.model.loot.push({ id: row.dataset.pickId, chance: '5000', countmax: '1', comment: row.dataset.pickName });
              ls.value = '';
              lr.classList.add('hidden');
              markDirty();
              renderEditorBody();
            });
          });
        }, 140);
      });
    }

    // Palette
    body.querySelectorAll('[data-pal-part]').forEach((btn) => {
      btn.addEventListener('click', () => { state.paletteTarget = btn.dataset.palPart; renderEditorBody(); });
    });
    body.querySelectorAll('[data-pal-idx]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.model.look = state.model.look || {};
        state.model.look[state.paletteTarget || 'head'] = btn.dataset.palIdx;
        markDirty();
        renderEditorBody();
      });
    });

    // Script / Summons / Voices
    const addEv = $('btn-add-ev');
    if (addEv) addEv.addEventListener('click', () => {
      const val = $('ev-add-select').value;
      if (!val) return;
      state.model.events = state.model.events || [];
      if (!state.model.events.includes(val)) state.model.events.push(val);
      markDirty();
      renderEditorBody();
    });
    body.querySelectorAll('[data-del-ev]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.model.events.splice(Number(btn.dataset.delEv), 1);
        markDirty();
        renderEditorBody();
      });
    });
    const suMax = $('su-max');
    if (suMax) suMax.addEventListener('input', () => {
      state.model.summons = state.model.summons || { maxSummons: '1', entries: [] };
      state.model.summons.maxSummons = suMax.value;
      markDirty();
    });
    const addSu = $('btn-add-summon');
    if (addSu) addSu.addEventListener('click', () => {
      state.model.summons = state.model.summons || { maxSummons: '1', entries: [] };
      state.model.summons.entries.push({ name: 'Skeleton', interval: '2000', chance: '15' });
      markDirty();
      renderEditorBody();
    });
    body.querySelectorAll('[data-su-i]').forEach((el) => {
      el.addEventListener('input', () => {
        state.model.summons.entries[Number(el.dataset.suI)][el.dataset.suK] = el.value;
        markDirty();
      });
    });
    body.querySelectorAll('[data-del-su]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.model.summons.entries.splice(Number(btn.dataset.delSu), 1);
        markDirty();
        renderEditorBody();
      });
    });
    const voIv = $('vo-iv');
    if (voIv) voIv.addEventListener('input', () => {
      state.model.voices = state.model.voices || { attr_name: 'interval', interval: '5000', chance: '10', entries: [] };
      state.model.voices.interval = voIv.value;
      markDirty();
    });
    const voCh = $('vo-ch');
    if (voCh) voCh.addEventListener('input', () => {
      state.model.voices = state.model.voices || { attr_name: 'interval', interval: '5000', chance: '10', entries: [] };
      state.model.voices.chance = voCh.value;
      markDirty();
    });
    const addVo = $('btn-add-voice');
    if (addVo) addVo.addEventListener('click', () => {
      state.model.voices = state.model.voices || { attr_name: 'interval', interval: '5000', chance: '10', entries: [] };
      state.model.voices.entries.push({ sentence: '...' });
      markDirty();
      renderEditorBody();
    });
    body.querySelectorAll('[data-vo-i]').forEach((el) => {
      el.addEventListener('input', () => {
        state.model.voices.entries[Number(el.dataset.voI)].sentence = el.value;
        markDirty();
      });
    });
    body.querySelectorAll('[data-del-vo]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.model.voices.entries.splice(Number(btn.dataset.delVo), 1);
        markDirty();
        renderEditorBody();
      });
    });
  }

  function updateGoldEstimate() {
    const el = $('loot-gold-est');
    if (!el || !state.detail) return;
    const rate = state.detail.rate_loot || 1;
    const loot = state.model.loot || [];
    let coins = 0;
    for (const it of loot) {
      const id = Number(it.id);
      const ch = Number(it.chance || 0);
      const mx = Math.max(1, Number(it.countmax || 1));
      const p = Math.min(1, (ch * rate) / 100000);
      const u = id === 2148 ? 1 : (id === 2152 ? 100 : (id === 2160 ? 10000 : 0));
      coins += p * ((1 + mx) / 2) * u;
    }
    el.textContent = `${fmtNum(coins.toFixed(1))} gp (moedas)`;
  }

  function silhouetteSvg(look, colors, dir) {
    const head = colors.head || '#d6a24a';
    const body = colors.body || '#3a4a5e';
    const legs = colors.legs || '#2c2926';
    const feet = colors.feet || '#1d1916';
    const size = 28 * state.previewZoom;
    const dx = dir === 'e' ? 2 : (dir === 'w' ? -2 : 0);
    return `<svg width="${size}" height="${size}" viewBox="0 0 32 32" aria-label="look ${look}">
      <ellipse cx="16" cy="27" rx="8" ry="3" fill="rgba(0,0,0,0.45)"/>
      <rect x="${12 + dx}" y="22" width="3" height="5" rx="1" fill="${feet}"/>
      <rect x="${17 + dx}" y="22" width="3" height="5" rx="1" fill="${feet}"/>
      <rect x="${11 + dx}" y="17" width="10" height="6" rx="1" fill="${legs}"/>
      <rect x="${10 + dx}" y="11" width="12" height="7" rx="2" fill="${body}"/>
      <circle cx="${16 + dx}" cy="8" r="4" fill="${head}"/>
    </svg>`;
  }

  function renderPreview() {
    if (!state.detail || !state.model) return;
    const ig = state.detail.in_game_text || {};
    const name = state.model.root.name || state.detail.meta.name;
    const desc = state.model.root.nameDescription || `a ${name.toLowerCase()}`;
    $('ingame-line-en').textContent = `You see ${desc}.`;
    $('ingame-line-pt').textContent = ig.pt_name ? `Você vê ${ig.pt_name}.` : `Você vê ${desc}.`;
    $('ingame-stats').textContent = `HP ${fmtNum(state.model.health.max)} · XP ${fmtNum(state.model.root.experience)} · SPD ${state.model.root.speed || 0}`;

    const look = Number((state.model.look && state.model.look.type) || 0);
    const pal = (state.lists && state.lists.outfit_palette) || [];
    const colors = {
      head: pal[Number((state.model.look && state.model.look.head) || 0)] || '#d6a24a',
      body: pal[Number((state.model.look && state.model.look.body) || 0)] || '#44505e',
      legs: pal[Number((state.model.look && state.model.look.legs) || 0)] || '#2c2824',
      feet: pal[Number((state.model.look && state.model.look.feet) || 0)] || '#1c1816',
    };
    const pairReady = state.status && state.status.sprites && state.status.sprites.available;
    const dirs = [['n', 'N'], ['e', 'L'], ['s', 'S'], ['w', 'O']];
    const lookStage = $('look-stage');
    lookStage.innerHTML = dirs.map(([d, label]) => {
      const inner = pairReady && look > 0
        ? `<img src="/api/sprite/outfit?look=${look}&dir=${d}&phase=${state.previewPhase}${lookTint(state.model.look)}" data-look-dir="${d}" width="${32 * state.previewZoom}" height="${32 * state.previewZoom}" style="object-fit:contain" alt="${label}">`
        : silhouetteSvg(look, colors, d);
      return `<div class="look-cell"><span class="look-dir">${label}</span>${inner}</div>`;
    }).join('');
    lookStage.querySelectorAll('img[data-look-dir]').forEach((img) => {
      img.addEventListener('error', () => {
        const d = img.dataset.lookDir || 's';
        img.outerHTML = silhouetteSvg(look, colors, d);
      }, { once: true });
    });
    const idle = state.detail.look_idle || {};
    $('look-meta').textContent = `lookType ${look || '-'} · idle: ${idle.idle ? (state.lang === 'en' ? 'yes' : 'sim') : (state.lang === 'en' ? 'no' : 'não')} · walk: ${idle.walk_frames || 1}q${pairReady ? '' : ' · silhueta'}`;

    const nb = state.detail.neighbors;
    if (nb) {
      $('neighbors-band').textContent = nb.mode === 'hp' ? `n=${nb.count} (por HP)` : `n=${nb.count} (lv ${nb.level_min}–${nb.level_max})`;
      const rows = [['health', 'Vida'], ['max_hit', 'Golpe'], ['experience', 'XP'], ['expected_gold', 'Ouro']];
      $('neighbors-bars').innerHTML = rows.map(([k, lbl]) => {
        const m = nb.metrics[k] || { value: 0, median: 0, percentile: 50 };
        return `<div class="nb-row">
          <div class="nb-head"><span>${lbl}: <strong class="mono">${fmtNum(m.value)}</strong></span><span class="muted mono">med ${fmtNum(m.median)} · p${m.percentile}</span></div>
          <div class="nb-track"><div class="nb-fill" style="width:${m.percentile}%"></div></div>
        </div>`;
      }).join('');
    } else {
      $('neighbors-band').textContent = '-';
      $('neighbors-bars').innerHTML = '<span class="muted">Sem vizinhos para monstros somente leitura.</span>';
    }
  }

  function renderValidation() {
    const v = state.validation || { ok: true, errors: [], warnings: [] };
    const rows = [];
    if (v.ok && !v.warnings.length) {
      rows.push(`<div class="val-row ok">✓ ${esc(t('no_errors'))}</div>`);
    }
    for (const e of v.errors || []) {
      rows.push(`<div class="val-row err">✗ <span>[${esc(e.code)}] ${esc(e.message)}</span></div>`);
    }
    for (const w of v.warnings || []) {
      rows.push(`<div class="val-row warn">⚠ <span>[${esc(w.code)}] ${esc(w.message)}</span></div>`);
    }
    $('validation-list').innerHTML = rows.join('');
  }

  function renderStatusbar() {
    if (!state.status) return;
    const c = state.status.counts;
    const pairTxt = state.status.sprites && state.status.sprites.available ? t('pair_ok') : t('no_pair');
    $('status-left').textContent = `${state.status.pair_name} (${pairTxt}) · ${c.xml_monsters} xml · ${c.spells} magias · ${c.effects} efeitos`;
    $('status-right').textContent = state.dirty ? t('dirty_one') : t('saved_all');
    $('status-right').className = 'status-right mono ' + (state.dirty ? 'status-dirty' : 'status-saved');
    $('btn-undo').disabled = !(state.status.undo_count > 0);
  }

  function renderDiffHtml(diffText) {
    if (!diffText) return '<span class="muted">(sem alterações)</span>';
    return diffText.split('\n').map((line) => {
      if (line.startsWith('+++') || line.startsWith('---') || line.startsWith('@@')) return `<span class="diff-hdr">${esc(line)}</span>`;
      if (line.startsWith('+')) return `<span class="diff-add">${esc(line)}</span>`;
      if (line.startsWith('-')) return `<span class="diff-del">${esc(line)}</span>`;
      return esc(line);
    }).join('\n');
  }

  /* who has unsaved work, and which window lies over which (ForgePages, above) */
  const pages = window.ForgePages.make({
    tab: () => state.tab,
    label: (p) => { const q = TABS.find((x) => x.id === p.tab); return p.name || (q ? (state.lang === 'en' ? q.en : q.pt) : p.tab); },
    ask: (text) => window.confirm(text),
    toast,
    windows: () => [...document.querySelectorAll('#modal-backdrop > .modal')],
    sheet: (open) => { $('modal-backdrop').classList.toggle('hidden', !open); $('modal-backdrop').setAttribute('aria-hidden', String(!open)); },
  });
  const { openModal, closeModals } = pages;
  function dismissModal() {
    const was = pages.shown();
    if (pages.dismiss() && was === 'modal-diff') saving.drop();
  }
  pages.page({ tab: 'monsters', dirty: () => state.dirty, loaded: () => state.selectedId, now: true, reload: async () => {
    state.dirty = false;
    if (state.monsters.some((m) => m.id === state.selectedId)) await selectMonster(state.selectedId);
  } });
  for (const [tab, its] of [['study', () => window.ForgeStudy], ['sprites', () => window.ForgeSprites]]) pages.page({ tab, now: true, loaded: its, reload: () => its().reload() });
  window.addEventListener('beforeunload', (e) => { if (pages.unsaved().length) { e.preventDefault(); e.returnValue = ''; } });

  function openOwnerModal(field) {
    const lk = findLock(field);
    if (!lk) return;
    $('owner-text').textContent = 'Este campo é reaplicado automaticamente por um script do repositório.';
    $('owner-field').textContent = lk.field;
    $('owner-file').textContent = lk.owner_file;
    $('owner-key').textContent = lk.key;
    $('owner-summary').textContent = lk.summary;
    $('btn-copy-owner').onclick = () => copyText(lk.owner_file);
    openModal('modal-owner');
  }

  const saving = window.ForgePages.saver($('btn-confirm-save'), () => pages.shown() === 'modal-diff', toast);

  function openDiffModal(data, onConfirm) {
    $('diff-pre').innerHTML = renderDiffHtml(data.diff);
    $('diff-validation').innerHTML = data.validation.ok
      ? '<div class="val-row ok">✓ Pronto para gravar com backup automático.</div>'
      : data.validation.errors.map((e) => `<div class="val-row err">✗ ${esc(e.message)}</div>`).join('');
    $('btn-confirm-save').disabled = !data.validation.ok || !data.changed;
    saving.set(onConfirm);
    openModal('modal-diff');
  }

  async function openDiffAndSave() {
    if (state.tab === 'items' && window.ForgeItems) {
      await window.ForgeItems.openDiffAndSave();
      return;
    }
    if (state.tab === 'spells' && window.ForgeSpells) {
      await window.ForgeSpells.openDiffAndSave();
      return;
    }
    if (state.tab === 'npcs' && window.ForgeNpcs) {
      await window.ForgeNpcs.openDiffAndSave();
      return;
    }
    if (state.tab === 'map' && window.ForgeMap) {
      await window.ForgeMap.openDiffAndSave();
      return;
    }
    if (!state.selectedId || !isEditable() || !state.dirty) return;
    try {
      const { data } = await api('/api/monsters/diff', {
        method: 'POST',
        body: { id: state.selectedId, model: state.model },
      });
      state.validation = data.validation;
      renderValidation();
      openDiffModal(data, async () => {
        const { ok, data: sdata } = await api('/api/monsters/save', {
          method: 'POST',
          body: { id: state.selectedId, model: state.model },
          allowError: true,
        });
        if (!ok || !sdata.ok) {
          toast(sdata.error || 'Falha ao gravar', true);
          return;
        }
        closeModals();
        toast('Monstro gravado com backup.');
        await refreshAll();
        await selectMonster(state.selectedId);
      });
    } catch (e) {
      toast(e.message, true);
    }
  }

  /* other windows of the Forge hear that a file went back */
  const air = typeof BroadcastChannel === 'function' ? new BroadcastChannel('forge') : null;
  if (air) air.onmessage = () => refreshAll().then(() => pages.changed(false)).catch((e) => toast(e.message, true));

  async function undoLast() {
    if (!pages.mayLose()) return;
    const { ok, data } = await api('/api/undo', { method: 'POST', allowError: true });
    if (!ok || !data.ok) { toast(data.error || 'Nada para desfazer', true); return; }
    toast(`Desfeito: ${data.name || data.id || data.domain || data.kind || 'última ação'}`);
    await refreshAll();
    await pages.changed(true);
    document.dispatchEvent(new Event('forge:undo'));
    if (air) air.postMessage('undo');
  }

  /* a file changed by another page of this window: open pages read it again, unsaved work stays */
  async function filesChanged() {
    await pages.changed(false);
    if (air) air.postMessage('undo');
  }

  function openCreateModal(copyFrom = '') {
    $('cr-name').value = '';
    $('cr-desc').value = '';
    $('cr-pt').value = '';
    $('cr-error').classList.add('hidden');
    $('cr-diff').classList.add('hidden');
    $('cr-folder').innerHTML = (state.lists.folders || ['']).map((f) => `<option value="${esc(f)}">${esc(f || '(raiz)')}</option>`).join('');
    $('cr-family').innerHTML = '<option value="">(nenhuma)</option>' + (state.lists.families || []).map((f) => `<option value="${esc(f)}">${esc(f)}</option>`).join('');
    const xmls = state.monsters.filter((m) => m.source === 'xml');
    $('cr-copy-from').innerHTML = '<option value="">(template padrão)</option>' + xmls.map((m) => `<option value="${esc(m.id)}" ${m.id === copyFrom ? 'selected' : ''}>${esc(m.name)}</option>`).join('');
    openModal('modal-create');
    setTimeout(() => $('cr-name').focus(), 20);
  }

  async function submitCreate(dryRun) {
    $('cr-error').classList.add('hidden');
    const body = {
      name: $('cr-name').value.trim(),
      name_description: $('cr-desc').value.trim(),
      folder: $('cr-folder').value,
      copy_from: $('cr-copy-from').value,
      family: $('cr-family').value,
      pt_name: $('cr-pt').value.trim(),
      dry_run: dryRun,
    };
    const { ok, data } = await api('/api/monsters/create', { method: 'POST', body, allowError: true });
    if (!ok || !data.ok) {
      $('cr-error').textContent = data.error || (data.validation && data.validation.errors.map((e) => e.message).join(' · ')) || 'Erro ao criar.';
      $('cr-error').classList.remove('hidden');
      return;
    }
    if (dryRun) {
      $('cr-diff').innerHTML = renderDiffHtml(data.diff);
      $('cr-diff').classList.remove('hidden');
      return;
    }
    closeModals();
    toast(`Criado: ${data.rel_path}`);
    await refreshAll();
    await selectMonster(data.monster_id);
  }

  async function runCiChecks() {
    const { data } = await api('/api/checks/run', { method: 'POST', body: { target: 'all' } });
    toast(`Checagens iniciadas (${data.id})`);
    pollJobs();
  }

  function pollJobs() {
    clearTimeout(state.jobPoll);
    api('/api/jobs').then(({ data }) => {
      state.jobs = data.jobs || [];
      renderJobsBar();
      const latestCheck = state.jobs.find((j) => j.kind === 'checks');
      if (latestCheck && latestCheck.steps) {
        const html = latestCheck.steps.map((s) =>
          `<details class="ci-step ${s.status}"><summary>[${s.status.toUpperCase()}] ${esc(s.label)}</summary><pre>${esc(s.output || '(sem saída)')}</pre></details>`
        ).join('');
        $('ci-results').innerHTML = html;
        const icr = $('item-ci-results');
        if (icr) icr.innerHTML = html;
        const scr = $('spell-ci-results');
        if (scr) scr.innerHTML = html;
        const vcr = $('voc-ci-results');
        if (vcr) vcr.innerHTML = html;
        ['npc-ci-results', 'qst-ci-results', 'txt-ci-results', 'ids-ci-results', 'map-ci-results', 'study-ci-results', 'sprites-ci-results'].forEach((cid) => {
          const el = $(cid);
          if (el) el.innerHTML = html;
        });
      }
      if (state.jobs.some((j) => j.status === 'running' || j.status === 'pending')) {
        state.jobPoll = setTimeout(pollJobs, 900);
      }
    }).catch(() => {});
  }

  function renderJobsBar() {
    const active = state.jobs.find((j) => j.status === 'running' || j.status === 'pending');
    const el = $('status-jobs');
    if (!active) { el.innerHTML = ''; return; }
    el.innerHTML = `<span class="job-pill">
      <span>${esc(active.label)}</span>
      <span class="job-bar"><span class="job-bar-fill" style="width:${active.progress}%"></span></span>
      <span class="mono">${active.progress}%</span>
      <button type="button" class="btn-close" id="btn-cancel-job" style="font-size:13px;padding:0 2px" title="Cancelar">×</button>
    </span>`;
    $('btn-cancel-job').onclick = async () => {
      await api(`/api/jobs/${active.id}/cancel`, { method: 'POST' });
      pollJobs();
    };
  }

  // the rail narrow or wide, kept on this computer
  function setRail(narrow) {
    document.getElementById('app').classList.toggle('rail-narrow', narrow);
    $('btn-rail').setAttribute('aria-expanded', String(!narrow));
    try { localStorage.setItem('forge.rail', narrow ? '1' : ''); } catch (e) { /* a private window */ }
  }

  function openCmdK() {
    $('cmdk-input').value = '';
    renderCmdK('');
    openModal('modal-cmdk');
    setTimeout(() => $('cmdk-input').focus(), 20);
  }

  function renderCmdK(query) {
    const q = query.trim().toLowerCase();
    const out = [];
    TABS.forEach((tb) => {
      const label = state.lang === 'en' ? tb.en : tb.pt;
      if (!q || label.toLowerCase().includes(q)) {
        out.push({ kind: 'Aba', label, action: () => switchTab(tb.id) });
      }
    });
    const actions = [
      ['Novo monstro', () => openCreateModal('')],
      ['Rodar checagens CI', runCiChecks],
      ['Desfazer última gravação', undoLast],
      ['Publicar o que mudou', () => window.ForgePublish.open()],
      ['Testar no jogo', () => window.ForgePlay.open()],
    ];
    actions.forEach(([label, fn]) => {
      if (!q || label.toLowerCase().includes(q)) out.push({ kind: 'Ação', label, action: fn });
    });
    state.monsters.forEach((m) => {
      if (out.length >= 36) return;
      if (!q || m.name.toLowerCase().includes(q) || (m.pt_name && m.pt_name.toLowerCase().includes(q))) {
        out.push({ kind: m.source, label: m.name, action: () => { switchTab('monsters'); selectMonster(m.id); } });
      }
    });
    const el = $('cmdk-results');
    el.innerHTML = out.slice(0, 36).map((item, i) =>
      `<button type="button" class="cmdk-row" data-ck="${i}"><span>${esc(item.label)}</span><span class="muted mono">${esc(item.kind)}</span></button>`
    ).join('') || '<div class="muted" style="padding:10px">Nada encontrado.</div>';
    el.querySelectorAll('[data-ck]').forEach((btn) => {
      btn.addEventListener('click', () => { if (pages.dismissAll()) out[Number(btn.dataset.ck)].action(); });
    });
  }

  function loadSettingsForm() {
    if (!state.status) return;
    const c = state.status.config;
    $('cfg-repo-dir').value = c.repo_dir_raw || c.repo_dir || '';
    $('cfg-base-dir').value = c.base_dir || '';
    $('cfg-pair-dir').value = c.pair_dir || '';
    $('cfg-lang').value = c.lang || 'pt-BR';
    $('cfg-port').value = c.port || 8765;
    const extra = $('cfg-extra-info');
    if (extra) {
      const sp = state.status.sprites || {};
      const lines = [
        `base_dir: ${c.base_dir_exists ? 'ok' : 'não configurado'}`,
        `pair_dir: ${sp.available ? 'carregado' : (sp.reason || 'não configurado')}`,
        `items.otb: ${sp.otb_found ? 'encontrado' : 'ausente'}${sp.item_map_size ? ` (${sp.item_map_size} IDs mapeados)` : ''}`,
        `map_style_dirs: ${c.map_style_dirs_count || 0} pasta(s)${(c.map_style_dirs || []).length ? ' — ' + c.map_style_dirs.map((d) => `${d.label} (${d.category})`).join(', ') : ''}`,
        `study_dirs: ${c.study_dirs_count || 0} pasta(s)${(c.study_dirs || []).length ? ' — ' + c.study_dirs.map((d) => `${d.label} (${d.category})`).join(', ') : ''}`,
        `counts: ${(state.status.counts && state.status.counts.looks) || 0} looks · ${(state.status.counts && state.status.counts.credits) || 0} créditos · ${(state.status.counts && state.status.counts.client_modules) || 0} módulos cliente · ${(state.status.counts && state.status.counts.configs) || 0} configs Lua`,
      ];
      extra.innerHTML = lines.map((l) => `<div>${esc(l)}</div>`).join('');
    }
  }

  async function saveSettings(e) {
    e.preventDefault();
    const { ok, data } = await api('/api/config', {
      method: 'POST',
      body: {
        lang: $('cfg-lang').value,
        port: Number($('cfg-port').value || 8765),
      },
      allowError: true,
    });
    if (!ok || !data.ok) {
      $('settings-msg').textContent = data.error || 'Erro';
      toast(data.error || 'Erro ao salvar ajustes', true);
      return;
    }
    state.lang = data.config.lang;
    $('settings-msg').textContent = 'Ajustes salvos.';
    toast('Ajustes salvos.');
    await refreshAll();
    applyI18n();
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(() => toast('Copiado.'), () => toast(text));
    } else {
      toast(text);
    }
  }

  async function refreshAll() {
    const [st, cl, ms] = await Promise.all([
      api('/api/status'),
      api('/api/closed-lists'),
      api('/api/monsters'),
    ]);
    state.status = st.data;
    state.lists = cl.data;
    state.monsters = ms.data.items || [];
    state.lang = st.data.lang || 'pt-BR';
    $('repo-path').textContent = st.data.config.repo_dir;
    populateRaceFilter();
    renderMonsterList();
    renderStatusbar();
  }

  function setupWalkTimer() {
    clearInterval(state.previewTimer);
    if (state.previewMode === 'walk') {
      state.previewTimer = setInterval(() => {
        state.previewPhase = (state.previewPhase + 1) % 8;
        renderPreview();
      }, 150);
    } else {
      state.previewPhase = 0;
      renderPreview();
    }
  }

  async function boot() {
    try {
      await refreshAll();
      applyI18n();
      renderTabs();
      renderSubtabs();
      renderSourceChips();
      const first = state.monsters.find((m) => m.id === 'xml:ormathulak.xml') || state.monsters.find((m) => m.source === 'xml');
      if (first) await selectMonster(first.id);
      if (!localStorage.getItem('forge_guide_seen')) {
        localStorage.setItem('forge_guide_seen', '1');
      }
    } catch (e) {
      toast(`Falha ao iniciar: ${e.message}`, true);
      console.error(e);
    }

    $('monster-search').addEventListener('input', (e) => { state.filter.q = e.target.value; renderMonsterList(); });
    $('filter-level').addEventListener('change', (e) => { state.filter.level = e.target.value; renderMonsterList(); });
    $('filter-race').addEventListener('change', (e) => { state.filter.race = e.target.value; renderMonsterList(); });
    $('filter-sort').addEventListener('change', (e) => { state.filter.sort = e.target.value; renderMonsterList(); });

    $('btn-lang').addEventListener('click', () => {
      state.lang = state.lang === 'pt-BR' ? 'en' : 'pt-BR';
      applyI18n();
      renderMonsterList();
      renderPreview();
    });
    $('btn-cmdk').addEventListener('click', openCmdK);
    let narrow = window.innerWidth < 1280;
    try { const kept = localStorage.getItem('forge.rail'); if (kept !== null) narrow = kept === '1'; } catch (e) { /* a private window */ }
    setRail(narrow);
    $('btn-rail').addEventListener('click', () => setRail(!document.getElementById('app').classList.contains('rail-narrow')));
    $('cmdk-input').addEventListener('input', (e) => renderCmdK(e.target.value));
    $('btn-undo').addEventListener('click', undoLast);
    $('btn-check').addEventListener('click', runCiChecks);
    $('btn-run-ci').addEventListener('click', runCiChecks);
    $('btn-save').addEventListener('click', openDiffAndSave);
    $('btn-confirm-save').addEventListener('click', saving.run);
    $('btn-revert').addEventListener('click', () => {
      state.model = clone(state.origModel);
      state.dirty = false;
      state.validation = state.detail.validation || { ok: true, errors: [], warnings: [] };
      renderEditor();
      renderPreview();
      renderValidation();
      renderStatusbar();
    });
    $('btn-copy-path').addEventListener('click', () => state.detail && copyText(state.detail.meta.repo_rel));
    $('btn-new-monster').addEventListener('click', () => openCreateModal(''));
    $('btn-dup-monster').addEventListener('click', () => openCreateModal(state.selectedId || ''));
    $('btn-cr-preview').addEventListener('click', () => submitCreate(true));
    $('btn-cr-confirm').addEventListener('click', () => submitCreate(false));
    $('settings-form').addEventListener('submit', saveSettings);
    $('btn-rm-back').addEventListener('click', () => switchTab('monsters'));
    $('btn-show-guide').addEventListener('click', () => openModal('modal-guide'));
    $('btn-guide-ok').addEventListener('click', closeModals);

    $('btn-prev-stand').addEventListener('click', () => {
      state.previewMode = 'stand';
      $('btn-prev-stand').classList.add('active');
      $('btn-prev-walk').classList.remove('active');
      setupWalkTimer();
    });
    $('btn-prev-walk').addEventListener('click', () => {
      state.previewMode = 'walk';
      $('btn-prev-walk').classList.add('active');
      $('btn-prev-stand').classList.remove('active');
      setupWalkTimer();
    });
    $('btn-prev-zoom').addEventListener('click', () => {
      state.previewZoom = state.previewZoom === 1 ? 2 : (state.previewZoom === 2 ? 3 : 1);
      $('btn-prev-zoom').textContent = `${state.previewZoom}×`;
      renderPreview();
    });

    document.querySelectorAll('[data-close-modal]').forEach((b) => b.addEventListener('click', dismissModal));
    $('modal-backdrop').addEventListener('click', (e) => { if (e.target === $('modal-backdrop')) dismissModal(); });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') { if (pages.shown()) dismissModal(); return; }
      if (!(e.ctrlKey || e.metaKey)) return;
      const k = e.key.toLowerCase();
      if (k === 'k') { e.preventDefault(); openCmdK(); }
      else if (k === 's') { e.preventDefault(); if (!pages.shown() && !$('btn-save').disabled) openDiffAndSave(); }
      else if (k === 'z' && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) {
        e.preventDefault(); if (!$('btn-undo').disabled) undoLast();
      }
      else if (k === 'd') { e.preventDefault(); if (state.selectedId && !pages.shown()) openCreateModal(state.selectedId); }
    });
  }

  async function jumpTo(tab, id) {
    if (tab === 'map' && id && window.ForgeMap && window.ForgeMap.activate) {
      state.tab = 'map';
      renderTabs();
      if (window.ForgeEditor) window.ForgeEditor.sleep();
      document.querySelectorAll('.main-area > [id^="view-"]').forEach((v) => v.classList.add('hidden'));
      $('view-map').classList.remove('hidden');
      await window.ForgeMap.activate(id);
      return;
    }
    if (tab === 'sprites' && id && window.ForgeSprites && window.ForgeSprites.activate) {
      switchTab('sprites');
      await window.ForgeSprites.activate(id);
      return;
    }
    if (tab === 'looks' && id && window.ForgeLooks && window.ForgeLooks.selectLook) {
      switchTab('looks');
      await window.ForgeLooks.activate();
      await window.ForgeLooks.selectLook(Number(id), 'outfit');
      return;
    }
    if (tab === 'credits' && window.ForgeOps && window.ForgeOps.activate) {
      switchTab('credits');
      await window.ForgeOps.activate(id || 'credits');
      return;
    }
    switchTab(tab);
    if (!id) return;
    if (tab === 'monsters') {
      await selectMonster(id);
    } else if (tab === 'texts') {
      const s = $('txt-search');
      if (s) {
        s.value = id;
        s.dispatchEvent(new Event('input'));
      }
    } else if (tab === 'npcs') {
      const ns = $('npc-search');
      if (ns) {
        ns.value = id.replace(/\.xml$/i, '');
        ns.dispatchEvent(new Event('input'));
      }
    }
  }

  const BUCKET_LABELS = {
    maps: 'Mapas',
    sprites: 'Sprites',
    art_ui: 'Artes / UI',
    audio: 'Áudio',
  };

  function renderSmartImportReport(results) {
    const card = $('smart-import-report');
    const title = $('smart-import-title');
    const list = $('smart-import-list');
    if (!card || !title || !list) return;
    const okCount = results.filter((r) => r.ok).length;
    const errCount = results.length - okCount;
    title.textContent = errCount
      ? `Importação: ${okCount} ok, ${errCount} erro(s)`
      : `${okCount} arquivo(s) importado(s) e classificado(s)`;
    list.innerHTML = results.map((r, idx) => {
      if (!r.ok) {
        return `<div class="smart-import-row err">
          <div class="mr-main">
            <span class="mr-name mono">${esc(r.name)}</span>
            <span class="mr-meta" style="color:var(--err,#e28d7f)">${esc(r.error || 'falha')}</span>
          </div>
        </div>`;
      }
      const bLabel = BUCKET_LABELS[r.bucket] || r.bucket;
      return `<div class="smart-import-row">
        <div class="mr-main">
          <span class="mr-name mono">${esc(r.name)}</span>
          <span class="mr-meta">${esc(bLabel)} · ${esc(r.category)} · ${esc(r.reason || r.confidence)}</span>
        </div>
        <button type="button" class="btn-chip" data-si-open="${idx}">Abrir</button>
      </div>`;
    }).join('');
    list.querySelectorAll('[data-si-open]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const r = results[Number(btn.dataset.siOpen)];
        if (!r || !r.ok) return;
        if (r.bucket === 'maps') {
          switchTab('map');
          if (window.ForgeMap && window.ForgeMap.activate) await window.ForgeMap.activate();
        } else {
          switchTab('study');
          if (window.ForgeStudy && window.ForgeStudy.activate) await window.ForgeStudy.activate(r.bucket);
        }
      });
    });
    card.classList.remove('hidden');
  }

  async function smartImportFiles(fileList, opts = {}) {
    const files = Array.from(fileList || []);
    if (!files.length) return [];
    const hint = opts.hint || (state.tab === 'map' ? 'maps' : (state.tab === 'sprites' ? 'sprites' : ''));
    const bucket = opts.bucket || 'auto';
    const category = opts.category || 'auto';
    const results = [];
    const touchedBuckets = new Set();

    for (const file of files) {
      try {
        const url = `/api/study/import?bucket=${encodeURIComponent(bucket)}&category=${encodeURIComponent(category)}&hint=${encodeURIComponent(hint)}&filename=${encodeURIComponent(file.name)}`;
        const resp = await fetch(url, { method: 'POST', body: file });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || !data.ok) {
          results.push({ ok: false, name: file.name, error: data.error || resp.statusText });
        } else {
          results.push(data);
          touchedBuckets.add(data.bucket);
        }
      } catch (e) {
        results.push({ ok: false, name: file.name, error: e.message });
      }
    }

    renderSmartImportReport(results);
    const okCount = results.filter((r) => r.ok).length;
    if (okCount) {
      toast(`${okCount} arquivo(s) classificado(s) e importado(s). Aprendendo...`);
    } else if (results.length) {
      toast(results[0].error || 'Falha ao importar arquivo.', true);
    }

    // Trigger background learning jobs automatically for every touched bucket.
    if (touchedBuckets.has('maps')) {
      try {
        await api('/api/map/learn', { method: 'POST', body: { sqm_px: 32, include_main_map: false }, allowError: true });
      } catch (_e) {}
    }
    for (const dom of touchedBuckets) {
      try {
        await api('/api/study/run', { method: 'POST', body: { domain: dom }, allowError: true });
      } catch (_e) {}
    }
    pollJobs();
    if (touchedBuckets.has('maps') && state.tab === 'map' && window.ForgeMap && window.ForgeMap.reload) {
      window.ForgeMap.reload();
    }
    if (state.tab === 'study' && window.ForgeStudy && window.ForgeStudy.reload) {
      window.ForgeStudy.reload();
    }
    return results;
  }

  function bindGlobalDrop() {
    const overlay = $('global-drop-overlay');
    const closeBtn = $('smart-import-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', () => {
        const card = $('smart-import-report');
        if (card) card.classList.add('hidden');
      });
    }
    if (!overlay) return;
    let dragDepth = 0;
    const hasFiles = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files');

    window.addEventListener('dragenter', (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      dragDepth += 1;
      overlay.classList.remove('hidden');
    });
    window.addEventListener('dragover', (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
    });
    window.addEventListener('dragleave', (e) => {
      if (!hasFiles(e)) return;
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) overlay.classList.add('hidden');
    });
    window.addEventListener('drop', (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      dragDepth = 0;
      overlay.classList.add('hidden');
      const target = e.target;
      let hint = '';
      if (target && target.closest && target.closest('#map-import-drop')) hint = 'maps';
      else if (target && target.closest && target.closest('#view-sprites')) hint = 'sprites';
      else if (target && target.closest && target.closest('#study-sources-pane')) {
        const activeChip = document.querySelector('#study-domain-tabs .btn-chip.active');
        if (activeChip && activeChip.dataset && activeChip.dataset.sdom) hint = activeChip.dataset.sdom;
      }
      if (hint === 'sprites' && state.tab === 'sprites' && window.ForgeSprites.drop(e.dataTransfer.files)) return;
      smartImportFiles(e.dataTransfer.files, { bucket: 'auto', category: 'auto', hint });
    });
  }

  window.ForgeBridge = {
    search: (q) => { openCmdK(); $('cmdk-input').value = q; renderCmdK(q); },
    tabs: () => TABS,
    rowPic,
    lookTint,
    state,
    api,
    esc,
    fmtNum,
    toast,
    copyText,
    openModal,
    closeModals,
    page: pages.page,
    unsaved: () => pages.unsaved(),
    filesChanged,
    openDiffModal,
    renderDiffHtml,
    switchTab,
    jumpTo,
    selectMonster,
    refreshAll,
    pollJobs,
    smartImportFiles,
  };

  bindGlobalDrop();
  boot();
})();
