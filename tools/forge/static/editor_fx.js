/* Cinders Forge map editor, the show (O1068): what is put on the map arrives in a wave (order, movement, sparks, shake, sound), the weather
   over the view and the film of a build. All drawn by code; nothing here changes a tile. The plan of a wave is pure and runs in node. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', C = node ? require('./editor_core.js') : root.ForgeCore, { rng, key } = C;

  // ---------------------------------------------------------------- themes and orders
  // move: how loose things arrive; mote: the shape of a spark; pull: its gravity (negative rises); el: the element our own game effects are taken from
  const THEMES = {
    brasa: { label: 'Brasa e cinza', say: 'O chão acende do centro e as peças caem em brasa.', order: 'onda', move: 'cair', mote: 'faisca', pull: 6, colours: ['#ffd27a', '#ff9a3c', '#ff5a2a', '#fff2d0'], glow: '#ff9a3c', motes: 5, note: [220, 'triangle'], el: 'fire' },
    estrelas: { label: 'Céu estrelado', say: 'Peças descem devagar com rastro de estrelas.', order: 'espalhado', move: 'cair', mote: 'estrela', pull: 1.5, colours: ['#fff6c8', '#b9d4ff', '#e3c6ff', '#ffffff'], glow: '#b9d4ff', motes: 5, note: [523, 'sine'], el: 'holy' },
    meteoros: { label: 'Queda de meteoros', say: 'Tudo despenca, bate, solta estilhaço e treme.', order: 'espalhado', move: 'despencar', mote: 'faisca', pull: 11, colours: ['#ffb14a', '#ff5a1f', '#c62f12', '#ffe9b8'], glow: '#ff6a1f', motes: 9, shake: 3, note: [82, 'sawtooth'], el: 'fire' },
    portal: { label: 'Portal do vazio', say: 'As bordas fecham no centro e as peças giram para fora do vazio.', order: 'implosao', move: 'girar', mote: 'runa', pull: -3, colours: ['#b26bff', '#e08bff', '#6a4bff', '#ffffff'], glow: '#9a5bff', motes: 5, note: [147, 'sine'], el: 'death' },
    raiz: { label: 'Raiz e broto', say: 'O verde se espalha e as peças crescem do chão.', order: 'raizes', move: 'brotar', mote: 'folha', pull: 2, colours: ['#7fd34a', '#b8e36a', '#3f9c3a', '#ffe79a'], glow: '#8fe05a', motes: 5, note: [330, 'triangle'], el: 'earth' },
    geada: { label: 'Geada', say: 'Um redemoinho congela o chão e as peças estalam como cristal.', order: 'espiral', move: 'estalar', mote: 'floco', pull: 1, colours: ['#dff4ff', '#8fd3ff', '#ffffff', '#b6c4ff'], glow: '#a8dcff', motes: 5, note: [880, 'sine'], el: 'ice' },
    lava: { label: 'Rio de lava', say: 'A lava atravessa em diagonal e tudo emerge das chamas.', order: 'diagonal', move: 'emergir', mote: 'brasa', pull: -4, colours: ['#ff4a1a', '#ff9a2a', '#ffd34a', '#7a1a0a'], glow: '#ff5a1a', motes: 6, shake: 1, note: [98, 'sawtooth'], el: 'fire' },
    mare: { label: 'Maré', say: 'Uma onda cobre a área e recua deixando o mapa.', order: 'cortina', move: 'emergir', mote: 'gota', pull: 7, colours: ['#4aa8ff', '#9be0ff', '#ffffff', '#2a6ad0'], glow: '#5ab8ff', motes: 5, note: [262, 'sine'], el: 'ice', front: 'onda' },
    raio: { label: 'Tempestade', say: 'Cada peça chega num raio, com clarão e trovão.', order: 'espalhado', move: 'raio', mote: 'faisca', pull: 3, colours: ['#cfe6ff', '#8fb4ff', '#ffffff', '#ffe98a'], glow: '#cfe0ff', motes: 5, shake: 2, note: [65, 'square'], el: 'energy' },
    ossos: { label: 'Cripta que se ergue', say: 'O chão racha em linhas e as peças sobem com pó de osso.', order: 'linhas', move: 'emergir', mote: 'poeira', pull: 5, colours: ['#e6dcc2', '#a89a7a', '#8a7ab0', '#ffffff'], glow: '#b8a8d8', motes: 6, shake: 1, note: [110, 'triangle'], el: 'death' },
    sangue: { label: 'Ritual de sangue', say: 'Um círculo se fecha e as peças pulsam até firmar.', order: 'anel', move: 'pulsar', mote: 'gota', pull: 8, colours: ['#d01a2a', '#ff5a5a', '#7a0a1a', '#ffb0a0'], glow: '#d0203a', motes: 6, note: [73, 'sawtooth'], el: 'physical' },
    graca: { label: 'Graça', say: 'Luz desce em colunas e as peças pousam leves.', order: 'colunas', move: 'pousar', mote: 'pena', pull: 1, colours: ['#fff4c0', '#ffffff', '#ffd77a', '#ffe9f0'], glow: '#ffe9a0', motes: 4, note: [659, 'sine'], el: 'holy' },
    pedreiro: { label: 'Mestre de obras', say: 'Chão, depois paredes, depois portas e por fim a mobília.', order: 'etapas', move: 'assentar', mote: 'poeira', pull: 6, colours: ['#d8c49a', '#a8916a', '#ffffff', '#c8b48a'], glow: '#ffd27a', motes: 4, shake: 0.6, note: [185, 'square'], el: 'physical' },
    areia: { label: 'Tempestade de areia', say: 'O vento varre de lado e descobre o que estava enterrado.', order: 'vento', move: 'varrer', mote: 'poeira', pull: 0, colours: ['#e8c98a', '#c89a5a', '#fff0c8', '#a87a4a'], glow: '#e8c07a', motes: 7, note: [196, 'triangle'], el: 'earth' },
    veneno: { label: 'Alquimia', say: 'Bolhas sobem e as peças condensam do vapor.', order: 'xadrez', move: 'condensar', mote: 'bolha', pull: -2, colours: ['#7aff6a', '#c8ff7a', '#4ad0a0', '#e0ffd0'], glow: '#8aff7a', motes: 6, note: [294, 'sine'], el: 'earth' },
    festa: { label: 'Festa', say: 'Confete, pulos e fogos. Para as praças de temporada.', order: 'caracol', move: 'quicar', mote: 'confete', pull: 4, colours: ['#ff4a7a', '#ffd23a', '#4ad0ff', '#7aff7a', '#c88aff'], glow: '#ffd23a', motes: 9, note: [440, 'square'], el: 'holy', finale: 'fogos' },
    caminho: { label: 'Passos do aventureiro', say: 'O mapa se revela por onde dá para andar, a partir da entrada.', order: 'passos', move: 'pousar', mote: 'faisca', pull: 2, colours: ['#ffd27a', '#fff0c0', '#d6a24a'], glow: '#ffd27a', motes: 3, note: [392, 'triangle'], el: 'any' },
    discreto: { label: 'Discreto', say: 'Só um clarear suave. Bom para mapas enormes e PC fraco.', order: 'onda', move: 'clarear', mote: '', pull: 0, colours: ['#ffffff'], glow: '', motes: 0, note: null, el: '' },
  };
  const ORDERS = { tema: 'Do tema', onda: 'Onda do centro', implosao: 'Das bordas para o centro', anel: 'Anéis', diagonal: 'Diagonal', cortina: 'De cima para baixo', vento: 'Da esquerda para a direita', espiral: 'Redemoinho', caracol: 'Caracol', espalhado: 'Espalhado', linhas: 'Linhas alternadas', colunas: 'Colunas', xadrez: 'Xadrez', raizes: 'Raízes', passos: 'Por onde se anda', etapas: 'Obra: chão, parede, mobília', portas: 'Das quatro pontas' };
  const SPECIAL = { sorteio: 'Sortear a cada vez', bioma: 'Conforme o bioma' };
  const BIOMES = { caverna: 'ossos', cripta: 'ossos', ruina: 'pedreiro', pedra: 'pedreiro', escura: 'portal', lava: 'lava', gelo: 'geada', floresta: 'raiz', pantano: 'veneno', deserto: 'areia', ceu: 'graca' };
  const mix = (a, b, s) => C.hash2(a, b, s); // 0..1
  /** when each tile of a box starts, 0..1; `walk` holds the steps from the entry when the order follows the way */
  function orderOf(name, b, s, walk) {
    const w = Math.max(1, b[2] - b[0]), h = Math.max(1, b[3] - b[1]), cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2, far = Math.max(1, Math.hypot(w, h) / 2);
    const dist = (x, y) => Math.min(1, Math.hypot(x - cx, y - cy) / far), turn = (x, y) => (Math.atan2(y - cy, x - cx) + Math.PI) / (2 * Math.PI);
    const all = {
      onda: dist, implosao: (x, y) => 1 - dist(x, y), anel: (x, y) => { const d = dist(x, y), k = Math.floor(d * 5); return (k % 2 ? 0.5 : 0) + d * 0.5; }, diagonal: (x, y) => (x - b[0] + y - b[1]) / (w + h),
      cortina: (x, y) => (y - b[1]) / h, vento: (x, y) => 0.85 * (x - b[0]) / w + 0.15 * mix(x, y, s), espiral: (x, y) => 0.55 * dist(x, y) + 0.45 * ((turn(x, y) + dist(x, y) * 1.5) % 1), caracol: (x, y) => (Math.min(3, Math.floor(dist(x, y) * 4)) + turn(x, y)) / 4,
      espalhado: (x, y) => mix(x, y, s), linhas: (x, y) => ((y - b[1]) % 2 ? 1 - (x - b[0]) / w : (x - b[0]) / w) * 0.8 + 0.2 * (y - b[1]) / h, colunas: (x, y) => 0.7 * mix(x >> 1, 3, s) + 0.3 * (y - b[1]) / h, xadrez: (x, y) => (((x >> 1) + (y >> 1)) % 2) * 0.5 + 0.5 * dist(x, y),
      raizes: (x, y) => Math.min(1, dist(x, y) * (0.6 + 0.8 * C.noise(x, y, 5, 7 + Math.floor(s)))), passos: (x, y) => (walk && walk.get(x + ',' + y)) || 0, etapas: (x, y) => 0.6 * (y - b[1]) / h + 0.4 * (x - b[0]) / w,
      portas: (x, y) => 1 - Math.min(1, Math.abs(Math.abs(x - cx) / w - Math.abs(y - cy) / h) * 1.2 + dist(x, y) * 0.5),
    };
    return all[name] || all.onda;
  }
  /** steps from the middle-most walkable cell, or from `entry`, 0..1; cells nobody walks take their nearest walked neighbour's turn */
  function walkOrder(cells, open, entry) {
    const at = new Map(cells.map((c) => [c[0] + ',' + c[1], c])), step = new Map(), list = [], first = entry && at.has(entry[0] + ',' + entry[1]) ? entry : cells.find(open);
    if (!first) return step;
    list.push([first[0], first[1], 0]); step.set(first[0] + ',' + first[1], 0);
    let far = 1;
    for (const [x, y, d] of list) for (const [a, b] of C.N8) { const k = (x + a) + ',' + (y + b), c = at.get(k); if (!c || step.has(k)) continue; step.set(k, d + 1); far = Math.max(far, d + 1); if (open(c)) list.push([x + a, y + b, d + 1]); }
    for (const [k, v] of step) step.set(k, v / far);
    for (const c of cells) { const k = c[0] + ',' + c[1]; if (!step.has(k)) step.set(k, 1); }
    return step;
  }
  const QUALITY = { off: { motes: 0, tiles: 0, share: 0 }, baixa: { motes: 120, tiles: 6000, share: 0.4 }, media: { motes: 420, tiles: 40000, share: 1 }, alta: { motes: 1100, tiles: 120000, share: 1.7 } };
  /** the whole wave: cells are [x, y, z, before, after]; returns the time of each tile (ms) and the length. Pure: same seed, same show */
  function plan(cells, o) {
    const t = THEMES[o.theme] || THEMES.brasa, order = o.order && o.order !== 'tema' && ORDERS[o.order] ? o.order : t.order, b = [Infinity, Infinity, -Infinity, -Infinity];
    for (const c of cells) { b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]); b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]); }
    const total = cells.length < 2 ? 0 : Math.min(3200, 260 + Math.sqrt(cells.length) * 26) / (o.speed || 1), f = orderOf(order, b, o.seed || 1, order === 'passos' ? walkOrder(cells, o.open || (() => true), o.entry) : null), at = new Map();
    for (const c of cells) at.set(key(c[0], c[1], c[2]), Math.round(Math.max(0, Math.min(1, f(c[0], c[1]))) * total));
    return { at, total, box: b, order, staged: order === 'etapas' };
  }
  const pickTheme = (name, biome, r) => { if (name === 'sorteio') { const l = Object.keys(THEMES).filter((k) => k !== 'discreto'); return l[Math.floor(r() * l.length)]; } if (name === 'bioma') return BIOMES[biome] || 'brasa'; return THEMES[name] ? name : 'brasa'; };

  /** how a loose thing stands at p (0..1) of its arrival: [dx, dy (tiles), size, alpha, turn] */
  const back = (p) => { const q = p - 1; return 1 + 2.7 * q * q * q + 1.7 * q * q; }, soft = (p) => 1 - (1 - p) * (1 - p);
  const MOVES = {
    cair: (p) => [0, -5 * (1 - p * p), 1, Math.min(1, p * 3), 0], despencar: (p) => [2.5 * (1 - p), -9 * (1 - p * p * p), 1, Math.min(1, p * 4), 0], girar: (p) => [0, 0, soft(p), p, (1 - p) * 4], brotar: (p) => [0, 0, Math.max(0.05, back(p)), Math.min(1, p * 2), 0],
    estalar: (p) => [0, 0, p < 0.6 ? 0.2 + p : 1 + 0.25 * Math.sin(p * 20) * (1 - p), p < 0.6 ? 0.5 : 1, 0], emergir: (p) => [0, 0.9 * (1 - soft(p)), 1, soft(p), 0], raio: (p) => [0, 0, 1, p < 0.5 ? 0 : 1, 0], pulsar: (p) => [0, 0, 1 + 0.35 * Math.sin(p * Math.PI * 3) * (1 - p), Math.min(1, p * 1.6), 0],
    pousar: (p) => [0.5 * Math.sin(p * 6) * (1 - p), -2.6 * (1 - soft(p)), 1, soft(p), 0], assentar: (p) => [0, p < 0.75 ? -1.4 * (1 - p / 0.75) : 0, 1, Math.min(1, p * 2.5), 0], varrer: (p) => [-2.5 * (1 - soft(p)), 0, 1, p, 0], condensar: (p) => [0, 0, 1.6 - 0.6 * soft(p), soft(p), 0],
    quicar: (p) => [0, -2.4 * Math.abs(Math.cos(p * Math.PI * 1.5)) * (1 - p), 1, Math.min(1, p * 4), 0], clarear: (p) => [0, 0, 1, p, 0],
  };
  const DEFAULTS = { theme: 'sorteio', order: 'tema', quality: 'media', speed: 1, flash: true, ring: true, shake: true, finale: true, game: true, strokes: true, undo: true, sound: true, volume: 0.25 };
  const WEATHER = {
    nada: { label: 'Sem clima' }, bioma: { label: 'Conforme o bioma' }, chuva: { label: 'Chuva', n: 260, v: [-2, 26], shape: 'risco', colours: ['#9ec4e8'], life: 700 }, tempestade: { label: 'Tempestade com raios', n: 380, v: [-7, 30], shape: 'risco', colours: ['#a8c4e8'], life: 650, bolt: true, dark: 0.22 }, neve: { label: 'Neve', n: 170, v: [0.5, 2.2], shape: 'floco', colours: ['#ffffff', '#dceeff'], life: 7000 },
    nevasca: { label: 'Nevasca', n: 360, v: [9, 5], shape: 'floco', colours: ['#ffffff'], life: 2600, fog: 'rgba(225,238,255,.16)' }, folhas: { label: 'Folhas ao vento', n: 46, v: [2, 1.4], shape: 'folha', colours: ['#c8792a', '#a8b83a', '#d8a83a'], life: 7000 }, petalas: { label: 'Pétalas', n: 54, v: [1.2, 1], shape: 'folha', colours: ['#ffc8dc', '#ffe4ee'], life: 8000 },
    vagalumes: { label: 'Vagalumes', n: 42, v: [0, 0], shape: 'luz', colours: ['#e8ff8a', '#ffe66a'], life: 5000, dark: 0.18 }, brasas: { label: 'Brasas', n: 90, v: [0.4, -1.8], shape: 'luz', colours: ['#ff8a3a', '#ffce5a', '#ff5a2a'], life: 3600 }, cinzas: { label: 'Cinzas', n: 130, v: [0.8, 1], shape: 'poeira', colours: ['#a8a29a', '#6a645e'], life: 7000, fog: 'rgba(70,62,58,.14)' },
    nevoa: { label: 'Névoa', n: 14, v: [0.35, 0], shape: 'nuvem', colours: ['#c8d0d8'], life: 14000 }, esporos: { label: 'Esporos', n: 80, v: [0.2, -0.5], shape: 'luz', colours: ['#8affc0', '#c88aff'], life: 6000 }, areia: { label: 'Areia', n: 300, v: [17, 1.5], shape: 'poeira', colours: ['#e8c98a', '#d8b06a'], life: 1500, fog: 'rgba(216,176,106,.13)' },
    bolhas: { label: 'Bolhas', n: 60, v: [0.1, -1.3], shape: 'bolha', colours: ['#bfeaff'], life: 5200 }, estrelas: { label: 'Poeira de estrelas', n: 90, v: [0, 0.3], shape: 'estrela', colours: ['#fff6c8', '#b9d4ff'], life: 5000, dark: 0.12 }, confete: { label: 'Confete', n: 90, v: [0.4, 2.4], shape: 'confete', colours: ['#ff4a7a', '#ffd23a', '#4ad0ff', '#7aff7a'], life: 6000 },
  };
  const SKY = { gelo: 'neve', floresta: 'folhas', pantano: 'esporos', deserto: 'areia', lava: 'brasas', ceu: 'estrelas', cripta: 'nevoa', caverna: 'nevoa', escura: 'cinzas' };
  const api = { THEMES, ORDERS, SPECIAL, BIOMES, MOVES, WEATHER, SKY, DEFAULTS, QUALITY, orderOf, plan, pickTheme, walkOrder };
  root.ForgeFx = api;
  if (node) { module.exports = api; return; }

  // ---------------------------------------------------------------- the stage (browser only)
  const E = root.ForgeEd, still = root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const cfg = Object.assign({}, DEFAULTS, still ? { quality: 'off', sound: false } : {}, E.store.get('fx', {}));
  let waves = [], motes = [], rings = [], bolts = [], sprites = [], shake = null, glow = null, sky = E.store.get('sky', { kind: 'nada', force: 1 }), drops = [], sheets = new Map(), lists = null;
  const rand = Math.random, now = () => performance.now(), one = (l) => l[Math.floor(rand() * l.length)], q = () => QUALITY[cfg.quality] || QUALITY.media;
  api.cfg = cfg; api.sky = sky;
  api.set = (k, v) => { cfg[k] = v; E.store.set('fx', cfg); };
  api.setSky = (k, v) => { sky[k] = v; E.store.set('sky', sky); drops = []; E.redraw(); };
  api.busy = () => waves.length > 0 || motes.length > 0 || rings.length > 0 || bolts.length > 0 || sprites.length > 0;
  api.clear = () => { waves = []; motes = []; rings = []; bolts = []; sprites = []; shake = null; glow = null; };
  /** starts a show. cells: [x, y, z, before, after]. kind: '' an edit, 'stroke' one dab of a brush, 'undo', 'draft' */
  api.start = (cells, o) => {
    const opt = o || {};
    if (!cells.length || cfg.quality === 'off' || (opt.kind === 'stroke' && !cfg.strokes) || (opt.kind === 'undo' && !cfg.undo)) return null;
    const t0 = now(), r = rng((t0 * 7) | 0), name = opt.theme || pickTheme(cfg.theme, opt.biome, r), t = THEMES[name];
    if (opt.kind === 'stroke') { for (const c of cells.slice(0, 40)) { rings.length < 60 && rand() < 0.15 && ring(c[0], c[1], c[2], 0.9, 260, t.glow); burst(c[0], c[1], c[2], t, 1); } tone(t, 0.35, 0.05); E.redraw(); return name; }
    const big = cells.length > q().tiles, list = big ? [] : cells, p = plan(big ? cells.filter((_, i) => i % Math.ceil(cells.length / 4000) === 0) : cells, { theme: name, order: opt.kind === 'undo' ? 'implosao' : opt.order || cfg.order, speed: (cfg.speed || 1) * (opt.kind === 'undo' ? 2 : 1), seed: 1 + Math.floor(rand() * 1e5), entry: opt.entry, open: (c) => c[4] && E.cat.walkable(c[4], true) });
    const w = { t0, t, name, total: p.total, box: p.box, z: cells[0][2], tiles: new Map(), land: [], at: 0, staged: p.staged, undo: opt.kind === 'undo', done: opt.done, dur: Math.max(140, 420 / (cfg.speed || 1)) };
    for (const c of list) { const k = key(c[0], c[1], c[2]), at = t0 + p.at.get(k); w.tiles.set(k, [at, c[3] || null]); if (c[2] === E.cam.z && (rand() < 0.5 || cells.length < 400)) w.land.push([at + w.dur * 0.8, c[0], c[1], c[2], !!(c[4] && c[4][2].length > 1)]); }
    w.land.sort((a, b) => a[0] - b[0]); w.end = t0 + p.total * (p.staged ? 1.9 : 1) + w.dur * 1.6;
    waves.push(w); if (waves.length > 6) waves.shift();
    if (big) rings.push({ x: (p.box[0] + p.box[2] + 1) / 2, y: (p.box[1] + p.box[3] + 1) / 2, z: w.z, born: t0, life: 1100, r: Math.hypot(p.box[2] - p.box[0], p.box[3] - p.box[1]) / 1.6, c: t.glow || '#fff' });
    tone(t, 0.6, 0.18); if (cfg.game && t.el) wantSheets(t.el);
    E.redraw(); return name;
  };
  /** the state of a tile while it arrives: null (as it is), or {old, p (the ground, 0..1), q (loose things, 0..1), move} */
  api.tile = (x, y, z, t) => {
    if (!waves.length) return null;
    const k = key(x, y, z);
    for (let i = waves.length - 1; i >= 0; i--) {
      const w = waves[i], c = w.tiles.get(k); if (!c) continue;
      const p = (t - c[0]) / (w.dur * 0.55), lag = w.staged ? w.total * 0.9 : w.dur * 0.3, b = (t - c[0] - lag) / w.dur;
      if (b >= 1) return null;
      return { old: c[1], p: Math.max(0, Math.min(1, p)), wait: p < 0, q: Math.max(0, b), hold: b < 0, wall: w.staged ? Math.max(0, Math.min(1, (t - c[0] - w.total * 0.45) / (w.dur * 0.6))) : null, move: w.undo ? MOVES.clarear : MOVES[w.t.move] || MOVES.clarear, name: w.t.move, glow: w.t.glow };
    }
    return null;
  };
  const ring = (x, y, z, r, life, c) => rings.push({ x: x + 0.5, y: y + 0.5, z, born: now(), life, r, c: c || '#fff' });
  function burst(x, y, z, t, share) {
    if (!t.motes || !t.mote) return;
    const room = q().motes - motes.length, n = Math.min(room, Math.round(t.motes * q().share * share * (0.5 + rand())));
    for (let i = 0; i < n; i++) { const a = rand() * 6.3, v = 0.8 + rand() * 2.6; motes.push({ x: x + 0.5, y: y + 0.6, z, vx: Math.cos(a) * v, vy: Math.sin(a) * v * 0.5 - (t.pull < 0 ? 0.6 : 1.8 + rand()), g: t.pull, born: now(), life: 380 + rand() * 520, c: one(t.colours), s: 0.06 + rand() * 0.09, k: t.mote, r: rand() * 6 }); }
  }
  function lands(t) {
    for (const w of waves) {
      let made = 0;
      while (w.at < w.land.length && w.land[w.at][0] <= t) {
        const [, x, y, z, thing] = w.land[w.at++];
        if (made++ > 14) continue;
        const often = Math.min(1, 260 / w.land.length);
        if (thing || rand() < often * 0.6) burst(x, y, z, w.t, thing ? 0.7 : 0.3);
        if (thing && cfg.ring && w.t.motes && rand() < 0.35 && rings.length < 50) ring(x, y, z, w.t.shake > 2 ? 1.5 : 0.9, 360, w.t.glow);
        if (thing && w.t.move === 'raio' && bolts.length < 9 && rand() < 0.5) bolt(x, y, z, w.t);
        if (thing && w.t.shake && cfg.shake && rand() < 0.4) shake = { t, life: 180, n: w.t.shake };
        if (thing && cfg.game && sprites.length < 40 && rand() < Math.min(0.5, 24 / w.land.length + 0.03)) gameFx(x, y, z, w.t.el);
        if (thing && rand() < 0.12) tone(w.t, 0.25, 0.07);
      }
      if (t >= w.end - w.dur * 0.6 && !w.sealed) {
        w.sealed = true;
        if (cfg.finale && !w.undo && w.t.glow && w.tiles.size > 12) {
          glow = { t, c: w.t.glow, box: w.box, z: w.z };
          const cx = (w.box[0] + w.box[2] + 1) / 2, cy = (w.box[1] + w.box[3] + 1) / 2; if (cfg.ring) rings.push({ x: cx, y: cy, z: w.z, born: t, life: 900, r: Math.hypot(w.box[2] - w.box[0], w.box[3] - w.box[1]) * 0.6, c: w.t.glow });
          const n = w.t.finale ? 12 : 3; for (let i = 0; i < n; i++) burst(w.box[0] + rand() * (w.box[2] - w.box[0]), w.box[1] + rand() * (w.box[3] - w.box[1]), w.z, w.t, w.t.finale ? 5 : 1.5);
          if (cfg.shake && w.t.shake) shake = { t, life: 300, n: w.t.shake * 1.5 }; chord(w.t);
        }
        if (w.done) w.done();
      }
    }
    waves = waves.filter((w) => t < w.end);
  }
  function bolt(x, y, z, t) { const p = [[x + 0.5, y + 0.6]]; for (let i = 1; i < 9; i++) p.push([p[i - 1][0] + (rand() - 0.5) * 1.5, p[i - 1][1] - 1.1]); bolts.push({ p, z, born: now(), life: 190, c: t.colours[0] }); }
  api.bolt = bolt;

  // ---- our own game effects, from the client's sprites
  async function wantSheets(el) {
    if (!lists) { lists = {}; try { const d = await E.api('fxlist'); for (const [id, name, e] of d.effects) (lists[e] = lists[e] || []).push([id, name]); lists.ready = true; api.effects = d.effects; } catch (e) { lists.ready = true; } }
    if (!lists.ready) return;
    const pool = lists[el === 'any' ? 'holy' : el] || [], have = pool.filter(([id]) => sheets.has(id));
    if (have.length < 6 && pool.length) { const ids = Array.from({ length: 5 }, () => one(pool)[0]).filter((id) => !sheets.has(id)); if (ids.length) await loadSheets(ids); }
  }
  async function loadSheets(ids) {
    ids.forEach((id) => sheets.set(id, null));
    try {
      const d = await E.api('effects', { ids }); if (!d.png) return;
      const bmp = await createImageBitmap(await (await fetch('data:image/png;base64,' + d.png)).blob());
      for (const [id, m] of Object.entries(d.meta)) sheets.set(Number(id), { bmp, m });
    } catch (e) { /* no sprite pair here: the drawn sparks are enough */ }
  }
  function gameFx(x, y, z, el) { const pool = (lists && lists[el === 'any' ? 'holy' : el]) || [], ready = pool.filter(([id]) => sheets.get(id)); if (ready.length) api.play(one(ready)[0], x, y, z); }
  api.play = async (id, x, y, z) => { if (!sheets.has(id)) await loadSheets([id]); const s = sheets.get(id); if (s) { sprites.push({ s, x, y, z, born: now() }); E.redraw(); } };

  // ---- sound: a few soft notes made on the spot
  let ac = null, lastTone = 0;
  function tone(t, gain, len, at, f) {
    if (!cfg.sound || !cfg.volume || !t.note) return;
    const T = now(); if (!at && T - lastTone < 45) return; lastTone = T;
    try {
      ac = ac || new AudioContext(); if (ac.state === 'suspended') { ac.resume(); }
      const o = ac.createOscillator(), g = ac.createGain(), t1 = ac.currentTime + (at || 0), hz = (f || 1) * t.note[0] * (at ? 1 : 0.9 + rand() * 0.35);
      o.type = t.note[1]; o.frequency.setValueAtTime(hz, t1); o.frequency.exponentialRampToValueAtTime(Math.max(30, hz * (t.pull < 0 ? 1.5 : 0.7)), t1 + len * 2);
      g.gain.setValueAtTime(0.0001, t1); g.gain.exponentialRampToValueAtTime(Math.max(0.0002, gain * cfg.volume * (t.note[1] === 'sawtooth' || t.note[1] === 'square' ? 0.35 : 1)), t1 + 0.012); g.gain.exponentialRampToValueAtTime(0.0001, t1 + len * 2.2);
      o.connect(g).connect(ac.destination); o.start(t1); o.stop(t1 + len * 2.4);
    } catch (e) { cfg.sound = false; }
  }
  const chord = (t) => [1, 1.25, 1.5, 2].forEach((f, i) => tone(t, 0.4, 0.22, 0.02 + i * 0.07, f));

  // ---- drawing
  api.shake = (t) => { if (!shake || t - shake.t > shake.life) { shake = null; return null; } const a = shake.n * (1 - (t - shake.t) / shake.life); return [Math.round((rand() - 0.5) * 2 * a), Math.round((rand() - 0.5) * 2 * a)]; };
  function shape(g, k, x, y, s, r, c, a) {
    g.globalAlpha = a; g.fillStyle = c; g.strokeStyle = c;
    if (k === 'faisca' || k === 'brasa' || k === 'poeira') { g.fillRect(x - s / 2, y - s / 2, s, s); return; }
    if (k === 'risco') { g.lineWidth = Math.max(1, s * 0.35); g.beginPath(); g.moveTo(x, y); g.lineTo(x - r[0] * s * 0.5, y - r[1] * s * 0.5); g.stroke(); g.lineWidth = 1; return; }
    if (k === 'luz') { const q2 = g.createRadialGradient(x, y, 0, x, y, s * 2.6); q2.addColorStop(0, c); q2.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q2; g.fillRect(x - s * 3, y - s * 3, s * 6, s * 6); return; }
    if (k === 'nuvem') { const q2 = g.createRadialGradient(x, y, 0, x, y, s); q2.addColorStop(0, c); q2.addColorStop(1, 'rgba(200,208,216,0)'); g.fillStyle = q2; g.fillRect(x - s, y - s, s * 2, s * 2); return; }
    if (k === 'bolha' || k === 'gota') { g.beginPath(); g.arc(x, y, s * 0.6, 0, 7); if (k === 'bolha') g.stroke(); else g.fill(); return; }
    g.save(); g.translate(x, y); g.rotate(typeof r === 'number' ? r : 0); g.beginPath();
    if (k === 'estrela') { for (let i = 0; i < 8; i++) { const d = i % 2 ? s * 0.28 : s, q2 = (i * Math.PI) / 4; g.lineTo(Math.cos(q2) * d, Math.sin(q2) * d); } g.fill(); } else if (k === 'floco') { for (let i = 0; i < 3; i++) { const q2 = (i * Math.PI) / 3; g.moveTo(Math.cos(q2) * s * 0.8, Math.sin(q2) * s * 0.8); g.lineTo(-Math.cos(q2) * s * 0.8, -Math.sin(q2) * s * 0.8); } g.stroke(); } else if (k === 'folha' || k === 'pena') { g.ellipse(0, 0, s, s * 0.42, 0, 0, 7); g.fill(); } else if (k === 'runa') { g.moveTo(-s * 0.5, s * 0.8); g.lineTo(-s * 0.5, -s * 0.8); g.lineTo(s * 0.5, -s * 0.2); g.lineTo(-s * 0.5, s * 0.2); g.stroke(); } else g.fillRect(-s * 0.6, -s * 0.35, s * 1.2, s * 0.7);
    g.restore();
  }
  /** everything over the tiles; returns true while something still moves */
  api.draw = (g, s, z, t) => {
    lands(t);
    const at = (x, y) => { const [X, Y] = E.screen(0, 0); return [X + x * s, Y + y * s]; };
    g.save();
    for (const w of waves) if (w.t.front === 'onda' && w.z === z && t < w.t0 + w.total) { const y = w.box[1] + (w.box[3] - w.box[1]) * ((t - w.t0) / w.total), [X, Y] = at(w.box[0], y), W = (w.box[2] - w.box[0] + 1) * s; g.globalAlpha = 0.5; g.fillStyle = '#8fd8ff'; g.beginPath(); g.moveTo(X, Y); for (let i = 0; i <= 24; i++) g.lineTo(X + (W * i) / 24, Y + Math.sin(i + t / 90) * s * 0.3); g.lineTo(X + W, Y - s * 1.2); g.lineTo(X, Y - s * 1.2); g.fill(); }
    rings = rings.filter((r) => t - r.born < r.life);
    for (const r of rings) if (r.z === z) { const p = (t - r.born) / r.life, [X, Y] = at(r.x, r.y); g.globalAlpha = (1 - p) * 0.7; g.strokeStyle = r.c; g.lineWidth = Math.max(1, s * 0.12 * (1 - p)); g.beginPath(); g.ellipse(X, Y, r.r * s * soft(p), r.r * s * soft(p) * 0.72, 0, 0, 7); g.stroke(); }
    sprites = sprites.filter((f) => t - f.born < f.s.m.f * f.s.m.ms);
    for (const f of sprites) if (f.z === z) { const m = f.s.m, n = Math.min(m.f - 1, Math.floor((t - f.born) / m.ms)), w = m.w * 32, h = m.h * 32, k = s / 32, [X, Y] = E.screen(f.x, f.y); g.globalAlpha = 1; g.drawImage(f.s.bmp, m.x + (n % m.cols) * w, m.y + Math.floor(n / m.cols) * h, w, h, X - (w - 32) * k + (m.w > 1 ? (m.w >> 1) * s : 0), Y - (h - 32) * k + (m.h > 1 ? (m.h >> 1) * s : 0), w * k, h * k); }
    g.globalCompositeOperation = 'lighter'; bolts = bolts.filter((b) => t - b.born < b.life);
    for (const b of bolts) if (b.z === z) { g.globalAlpha = 1 - (t - b.born) / b.life; for (const [c, w] of [[b.c, 0.28], ['#ffffff', 0.09]]) { g.strokeStyle = c; g.lineWidth = Math.max(1, s * w); g.beginPath(); b.p.forEach((q2) => g.lineTo(...at(...q2))); g.stroke(); } }
    g.globalCompositeOperation = 'source-over'; motes = motes.filter((m) => t - m.born < m.life);
    for (const m of motes) if (m.z === z) { const a = (t - m.born) / 1000, [X, Y] = at(m.x + m.vx * a, m.y + m.vy * a + 0.5 * m.g * a * a); shape(g, m.k, X, Y, Math.max(1.5, m.s * s * 1.5), m.r + a * 4, m.c, 1 - (t - m.born) / m.life); }
    if (glow && cfg.flash) { const p = (t - glow.t) / 420; if (p >= 1) glow = null; else if (glow.z === z) { const [X, Y] = at(glow.box[0], glow.box[1]); g.globalAlpha = 0.32 * (1 - p); g.fillStyle = glow.c; g.fillRect(X, Y, (glow.box[2] - glow.box[0] + 1) * s, (glow.box[3] - glow.box[1] + 1) * s); } }
    g.restore(); g.globalAlpha = 1; g.lineWidth = 1;
    return api.busy() || weather(g, s, t);
  };
  let skyAt = 0, skyBiome = '', nextBolt = 0;
  function weather(g, s, t) {
    let kind = sky.kind; if (kind === 'nada' || cfg.quality === 'off') return false;
    if (kind === 'bioma') { if (t - skyAt > 900) { skyAt = t; const n = E.cat.groundName(E.world.get(Math.floor(E.cam.x), Math.floor(E.cam.y), E.cam.z)) || ''; skyBiome = /snow|ice/.test(n) ? 'neve' : /sand|clay/.test(n) ? 'areia' : /lava|hell|basalt|ember|rockfloor/.test(n) ? 'brasas' : /swamp|bog|moss/.test(n) ? 'esporos' : /heaven|sky/.test(n) ? 'estrelas' : /crypt|cave|earth|slate/.test(n) ? 'nevoa' : /grass|loam|wild/.test(n) ? 'folhas' : ''; } kind = skyBiome; }
    const w = WEATHER[kind]; if (!w || !w.n) return sky.kind === 'bioma';
    const W = E.canvas.w, H = E.canvas.h, want = Math.round(w.n * (sky.force || 1) * Math.min(1, q().share) * Math.min(1.6, (W * H) / 700000)), px = Math.max(10, s) * 0.5 + 8; g.save();
    if (w.dark) { g.fillStyle = `rgba(12,14,30,${w.dark})`; g.fillRect(0, 0, W, H); } if (w.fog) { g.fillStyle = w.fog; g.fillRect(0, 0, W, H); }
    while (drops.length < want) drops.push({ x: rand() * W * 1.3 - W * 0.15, y: rand() * H * 1.2 - H * 0.1, born: t - rand() * w.life, life: w.life * (0.7 + rand() * 0.6), c: one(w.colours), r: rand() * 6, d: 0.6 + rand() * 0.8 }); drops.length = Math.min(drops.length, want);
    for (const p of drops) {
      let a = (t - p.born) / p.life; if (a >= 1) { p.born = t; a = 0; p.x = rand() * W * 1.3 - W * 0.15; p.y = w.v[1] > 3 ? -rand() * H * 0.4 : rand() * H; }
      const e = ((t - p.born) / 1000) * px * p.d, sway = w.v[1] < 4 ? Math.sin(t / 700 + p.r) * px * 0.7 : 0, X = p.x + w.v[0] * e + sway, Y = p.y + w.v[1] * e + (w.v[1] === 0 ? Math.cos(t / 900 + p.r) * px * 0.6 : 0);
      if (X < -60 || Y > H + 40) { p.born = t - p.life; continue; }
      shape(g, w.shape, X, Y, w.shape === 'nuvem' ? W * 0.22 * p.d : w.shape === 'risco' ? 11 * p.d : 2.4 + 2.4 * p.d, w.shape === 'risco' ? [w.v[0] / 12, w.v[1] / 12] : p.r + t / 900, p.c, (w.shape === 'nuvem' ? 0.13 : w.shape === 'risco' ? 0.4 : 0.85) * Math.min(1, a * 5, (1 - a) * 5));
    }
    if (w.bolt && t > nextBolt) { if (nextBolt) { bolt(E.cam.x + (rand() - 0.5) * (W / s), E.cam.y + (rand() - 0.5) * (H / s), E.cam.z, THEMES.raio); g.globalAlpha = 0.3; g.fillStyle = '#dfe8ff'; g.fillRect(0, 0, W, H); tone(THEMES.raio, 0.8, 0.4); } nextBolt = t + 2500 + rand() * 6000; }
    g.restore(); g.globalAlpha = 1; return true;
  }

  // ---------------------------------------------------------------- the film: the steps of this session built again, one wave each
  api.film = async (o) => {
    const opt = o || {}, steps = E.undo.filter((u) => u.ch.length).slice(-(opt.last || 60)); if (!steps.length) throw new Error('Ainda não há passos para filmar nesta sessão.');
    const over = new Map(); for (let i = steps.length - 1; i >= 0; i--) for (const c of steps[i].ch) over.set(key(c[0], c[1], c[2]), c[3]);
    const ghost = { tx: { get: (x, y, z) => { const k = key(x, y, z); return over.has(k) ? over.get(k) : E.world.get(x, y, z); } }, keys: null, spawns: [], film: true };
    let rec = null; const parts = [];
    if (opt.record) { if (!root.MediaRecorder) throw new Error('Este navegador não grava vídeo.'); rec = new MediaRecorder(E.canvas.captureStream(30), { mimeType: ['video/webm;codecs=vp9', 'video/webm'].find((m) => MediaRecorder.isTypeSupported(m)), videoBitsPerSecond: 9e6 }); rec.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); }; rec.start(500); }
    const cam = Object.assign({}, E.cam); api.clear(); E.ghost = ghost; api.filming = true; const wait = (ms) => new Promise((r) => { setTimeout(r, ms); });
    try {
      for (const u of steps) {
        if (!api.filming) break;
        const b = C.boxOf(u.ch.map((c) => key(c[0], c[1], c[2])));
        if (opt.follow !== false) { E.cam.x = (b[0] + b[3] + 1) / 2; E.cam.y = (b[1] + b[4] + 1) / 2; E.cam.z = u.ch[0][2]; }
        for (const c of u.ch) over.set(key(c[0], c[1], c[2]), c[4]);
        const m = Math.min(3400, 300 + Math.sqrt(u.ch.length) * 30) / (cfg.speed || 1); api.start(u.ch, {}); await wait(steps.length > 25 ? Math.max(220, m * 0.45) : m + 350);
      }
      await wait(700);
    } finally { api.filming = false; if (E.ghost === ghost) E.ghost = null; Object.assign(E.cam, cam); E.redraw(); }
    if (rec) { await new Promise((r) => { rec.onstop = r; rec.stop(); }); const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(parts, { type: 'video/webm' })); a.download = `${E.map.open || 'mapa'}.webm`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 20000); }
    return steps.length;
  };
  api.stopFilm = () => { api.filming = false; };
})(typeof window !== 'undefined' ? window : globalThis);
