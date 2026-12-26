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
  const BIOMES = { caverna: 'ossos', cripta: 'ossos', ruina: 'pedreiro', pedra: 'pedreiro', escura: 'portal', lava: 'lava', gelo: 'geada', floresta: 'raiz', pantano: 'veneno', deserto: 'areia', ceu: 'graca', abismo: 'lava', astral: 'graca', podre: 'veneno', infestada: 'veneno' };
  const mix = (a, b, s) => C.hash2(a, b, s); // 0..1
  /** when each tile of a box starts, 0..1; `walk` holds the steps from the entry when the order follows the way */
  function orderOf(name, b, s, walk) {
    const w = Math.max(1, b[2] - b[0]), h = Math.max(1, b[3] - b[1]), cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2, far = Math.max(1, Math.hypot(w, h) / 2);
    const dist = (x, y) => Math.min(1, Math.hypot(x - cx, y - cy) / far), turn = (x, y) => (Math.atan2(y - cy, x - cx) + Math.PI) / (2 * Math.PI);
    const all = {
      onda: dist, implosao: (x, y) => 1 - dist(x, y), anel: (x, y) => { const d = dist(x, y); return 0.72 * d + 0.28 * (0.5 - 0.5 * Math.cos(d * Math.PI * 6)); }, diagonal: (x, y) => (x - b[0] + y - b[1]) / (w + h),
      cortina: (x, y) => (y - b[1]) / h, vento: (x, y) => 0.85 * (x - b[0]) / w + 0.15 * mix(x, y, s), espiral: (x, y) => 0.55 * dist(x, y) + 0.45 * ((turn(x, y) + dist(x, y) * 1.5) % 1), caracol: (x, y) => (Math.min(3, Math.floor(dist(x, y) * 4)) + turn(x, y)) / 4,
      espalhado: (x, y) => 0.6 * C.noise(x, y, 7, 3 + Math.floor(s)) + 0.25 * mix(x, y, s) + 0.15 * dist(x, y), linhas: (x, y) => ((y - b[1]) % 2 ? 1 - (x - b[0]) / w : (x - b[0]) / w) * 0.8 + 0.2 * (y - b[1]) / h, colunas: (x, y) => 0.55 * C.noise(x, 3, 4, Math.floor(s)) + 0.45 * (y - b[1]) / h, xadrez: (x, y) => (((x >> 1) + (y >> 1)) % 2) * 0.22 + 0.78 * dist(x, y),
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
  const QUALITY = { off: { motes: 0, share: 0 }, baixa: { motes: 140, share: 0.4 }, media: { motes: 520, share: 1 }, alta: { motes: 1300, share: 1.7 } };
  const TAIL = 0.4; // how long a thing settles after it lands, as a share of its flight
  /** the length of a wave of n tiles, before speed: a dab is quick, a big area takes its time and never more than 4.6 s */
  const lengthOf = (n) => (n < 2 ? 0 : n <= 12 ? 240 : Math.min(4600, 750 + Math.sqrt(n) * 36));
  /** the whole wave: cells are [x, y, z, before, after]. Ground, walls and loose things each have their own start (ms, one number a cell) and overlap,
      so something always moves while the wave runs. Pure: same seed, same show */
  function plan(cells, o) {
    const t = THEMES[o.theme] || THEMES.brasa, n = cells.length, order = o.order && o.order !== 'tema' && ORDERS[o.order] ? o.order : t.order, b = [Infinity, Infinity, -Infinity, -Infinity], sp = o.speed || 1, staged = order === 'etapas';
    for (const c of cells) { if (c[0] < b[0]) b[0] = c[0]; if (c[1] < b[1]) b[1] = c[1]; if (c[0] > b[2]) b[2] = c[0]; if (c[1] > b[3]) b[3] = c[1]; }
    const total = (o.total === undefined ? lengthOf(n) : o.total) / sp, seed = o.seed || 1, f = orderOf(order === 'passos' && n > 60000 ? 'onda' : order, b, seed, order === 'passos' && n <= 60000 ? walkOrder(cells, o.open || (() => true), o.entry) : null);
    const ground = new Float32Array(n), wall = new Float32Array(n), thing = new Float32Array(n), [g1, w0, w1, h0, h1, h2] = staged ? [0.34, 0.38, 0.22, 0.64, 0.24, 0.1] : [0.54, 0.2, 0.52, 0.32, 0.54, 0.12];
    let lo = Infinity, hi = -Infinity; for (let i = 0; i < n; i++) { const v = f(cells[i][0], cells[i][1]); wall[i] = v; if (o.seen && !o.seen(cells[i][0], cells[i][1])) continue; if (v < lo) lo = v; if (v > hi) hi = v; }
    if (lo > hi) { lo = 0; hi = 1; }
    for (let i = 0; i < n; i++) { // the first tile in sight starts at once and the last at the end, whatever the order
      const [x, y] = cells[i], q = (hi > lo ? 0.95 * Math.max(0, Math.min(1, (wall[i] - lo) / (hi - lo))) : 0) + 0.05 * mix(x, y, seed + 3);
      ground[i] = total * g1 * q; wall[i] = total * (w0 + w1 * q); thing[i] = total * (h0 + h1 * q + h2 * mix(x, y, seed + 9));
    }
    const slow = 1 / Math.sqrt(sp) * (n <= 12 ? 0.75 : 1); // a faster show moves faster too, but stays readable
    return { ground, wall, thing, total, box: b, order, staged, dur: [430 * slow, 520 * slow, 640 * slow] };
  }
  const pickTheme = (name, biome, r) => { if (name === 'sorteio') { const l = Object.keys(THEMES).filter((k) => k !== 'discreto'); return l[Math.floor(r() * l.length)]; } if (name === 'bioma') return BIOMES[biome] || 'brasa'; return THEMES[name] ? name : 'brasa'; };

  // ---------------------------------------------------------------- movement
  const clamp = (v) => Math.max(0, Math.min(1, v)), out3 = (p) => 1 - (1 - p) ** 3, soft = (p) => 1 - (1 - p) * (1 - p), glide = (p) => p * p * (3 - 2 * p);
  const back = (p) => { const q = p - 1; return 1 + 2.7 * q * q * q + 1.7 * q * q; }, spring = (p) => (p <= 0 ? 0 : 1 - 2 ** (-9 * p) * Math.cos(p * Math.PI * 4) * (1 - p));
  const hop = (p) => { const n = 7.5625, d = 2.75; if (p < 1 / d) return n * p * p; if (p < 2 / d) return n * (p - 1.5 / d) ** 2 + 0.75; if (p < 2.5 / d) return n * (p - 2.25 / d) ** 2 + 0.9375; return n * (p - 2.625 / d) ** 2 + 0.984375; };
  /** after the landing (k 0..1): it gives under its own weight and swings back, less each time */
  const settle = (k, a) => { const d = a * Math.exp(-3.2 * k) * Math.sin(k * Math.PI * 3) * (1 - k); return [0, 0, 1 + d, 1 - d, 1, 0, 1 - k]; };
  /** how a loose thing stands at p of its way in: 0..1 the flight, up to 1 + TAIL the settling; v (0..1) is its own luck.
      Returns [dx, dy (tiles), width, height, alpha, turn, shadow]. Starts out of sight, has no jump, ends exactly in place */
  const FLY = {
    cair: (p, v) => [0, -(2.6 + 2.2 * v) * (1 - p * p), 1 - 0.2 * p * (1 - p), 1 + 0.5 * p * (1 - p), p * 2.6, 0, p * p],
    despencar: (p, v) => { const q = p ** 2.3; return [(2.6 + v) * (1 - q), -(6 + 3 * v) * (1 - q), 1 - 0.4 * p * (1 - p), 1 + p * (1 - p), p * 3, 0, q]; },
    girar: (p, v) => { const e = out3(p); return [0, -0.5 * (1 - e), e, e, p * 2.4, (v < 0.5 ? -1 : 1) * 2.6 * (1 - e), 0.5 * e]; },
    brotar: (p, v) => { const e = back(p); return [0, 0, 0.45 + 0.55 * e, Math.max(0.02, e), p * 4, 0.16 * (v - 0.5) * Math.sin(p * 9) * (1 - p), 0.4 * p]; },
    estalar: (p) => { const e = Math.max(0.02, spring(p)); return [0, 0, e, e, p * 5, 0, 0.3 * p]; },
    emergir: (p) => { const e = out3(p); return [0, 0.75 * (1 - e), 1, 0.55 + 0.45 * e, soft(p), 0, 0]; },
    raio: (p) => { const e = clamp((p - 0.3) / 0.7); return [0, 0, 1 - 0.3 * (1 - e) ** 2, 1 + 0.5 * (1 - e) ** 2, clamp((p - 0.28) * 7), 0, e]; },
    pulsar: (p) => { const e = 1 + 0.3 * Math.sin(p * Math.PI * 3) * (1 - p); return [0, 0, e, e, p * 2, 0, 0]; },
    pousar: (p, v) => { const a = 1 - p; return [0.55 * Math.sin(p * 5 + v * 6) * a, -(2 + 1.4 * v) * a * a, 1, 1, p * 1.8, 0.22 * Math.sin(p * 5 + v * 6 + 1) * a, p * p]; },
    assentar: (p, v) => [0, -(1.2 + 0.7 * v) * (1 - p * p), 1, 1, p * 3, 0, p],
    varrer: (p, v) => { const e = out3(p); return [-(2.2 + 1.4 * v) * (1 - e), -0.25 * Math.sin(p * Math.PI) * v, 1 + 0.25 * (1 - e), 1, p * 2, -0.12 * (1 - e), 0.4 * e]; },
    condensar: (p) => { const e = out3(p); return [0, -0.3 * (1 - e), 1.7 - 0.7 * e, 1.7 - 0.7 * e, e, 0, 0]; },
    quicar: (p, v) => [0, -(2.2 + 1.2 * v) * (1 - hop(p)), 1, 1, p * 4, 0.3 * (v - 0.5) * (1 - p), hop(p)],
    clarear: (p) => [0, 0, 1, 1, glide(p), 0, 0],
  };
  const WEIGHT = { cair: 0.2, despencar: 0.34, assentar: 0.12, quicar: 0.1, brotar: 0.07, pousar: 0.05, girar: 0.08, varrer: 0.08, raio: 0.14, emergir: 0.06 }, TRAIL = new Set(['cair', 'despencar', 'varrer', 'quicar']);
  const MOVES = Object.fromEntries(Object.keys(FLY).map((k) => [k, (p, v) => { if (p >= 1) return settle(Math.min(1, (p - 1) / TAIL), WEIGHT[k] || 0); const m = FLY[k](Math.max(0, p), v === undefined ? 0.5 : v); m[4] = clamp(m[4]); return m; }]));
  const DEFAULTS = { theme: 'sorteio', order: 'tema', quality: 'media', speed: 1, flash: true, ring: true, shake: true, finale: true, game: true, strokes: true, undo: true, sound: true, volume: 0.25 };
  const WEATHER = {
    nada: { label: 'Sem clima' }, bioma: { label: 'Conforme o bioma' }, chuva: { label: 'Chuva', n: 260, v: [-2, 26], shape: 'risco', colours: ['#9ec4e8'], life: 700 }, tempestade: { label: 'Tempestade com raios', n: 380, v: [-7, 30], shape: 'risco', colours: ['#a8c4e8'], life: 650, bolt: true, dark: 0.22 }, neve: { label: 'Neve', n: 170, v: [0.5, 2.2], shape: 'floco', colours: ['#ffffff', '#dceeff'], life: 7000 },
    nevasca: { label: 'Nevasca', n: 360, v: [9, 5], shape: 'floco', colours: ['#ffffff'], life: 2600, fog: 'rgba(225,238,255,.16)' }, folhas: { label: 'Folhas ao vento', n: 46, v: [2, 1.4], shape: 'folha', colours: ['#c8792a', '#a8b83a', '#d8a83a'], life: 7000 }, petalas: { label: 'Pétalas', n: 54, v: [1.2, 1], shape: 'folha', colours: ['#ffc8dc', '#ffe4ee'], life: 8000 },
    vagalumes: { label: 'Vagalumes', n: 42, v: [0, 0], shape: 'luz', colours: ['#e8ff8a', '#ffe66a'], life: 5000, dark: 0.18 }, brasas: { label: 'Brasas', n: 90, v: [0.4, -1.8], shape: 'luz', colours: ['#ff8a3a', '#ffce5a', '#ff5a2a'], life: 3600 }, cinzas: { label: 'Cinzas', n: 130, v: [0.8, 1], shape: 'poeira', colours: ['#a8a29a', '#6a645e'], life: 7000, fog: 'rgba(70,62,58,.14)' },
    nevoa: { label: 'Névoa', n: 14, v: [0.35, 0], shape: 'nuvem', colours: ['#c8d0d8'], life: 14000 }, esporos: { label: 'Esporos', n: 80, v: [0.2, -0.5], shape: 'luz', colours: ['#8affc0', '#c88aff'], life: 6000 }, areia: { label: 'Areia', n: 300, v: [17, 1.5], shape: 'poeira', colours: ['#e8c98a', '#d8b06a'], life: 1500, fog: 'rgba(216,176,106,.13)' },
    bolhas: { label: 'Bolhas', n: 60, v: [0.1, -1.3], shape: 'bolha', colours: ['#bfeaff'], life: 5200 }, estrelas: { label: 'Poeira de estrelas', n: 90, v: [0, 0.3], shape: 'estrela', colours: ['#fff6c8', '#b9d4ff'], life: 5000, dark: 0.12 }, confete: { label: 'Confete', n: 90, v: [0.4, 2.4], shape: 'confete', colours: ['#ff4a7a', '#ffd23a', '#4ad0ff', '#7aff7a'], life: 6000 },
  };
  const SKY = { gelo: 'neve', floresta: 'folhas', pantano: 'esporos', deserto: 'areia', lava: 'brasas', abismo: 'brasas', astral: 'estrelas', podre: 'cinzas', infestada: 'esporos', ceu: 'estrelas', cripta: 'nevoa', caverna: 'nevoa', escura: 'cinzas' };
  const api = { THEMES, ORDERS, SPECIAL, BIOMES, MOVES, TAIL, WEATHER, SKY, DEFAULTS, QUALITY, orderOf, plan, lengthOf, pickTheme, walkOrder };
  root.ForgeFx = api;
  if (node) { module.exports = api; return; }

  // ---------------------------------------------------------------- the stage (browser only)
  const E = root.ForgeEd, still = root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const cfg = Object.assign({}, DEFAULTS, still ? { quality: 'off', sound: false } : {}, E.store.get('fx', {}));
  let waves = [], motes = [], rings = [], bolts = [], sprites = [], shake = null, sheen = null, load = 1, pace = 16, before = 0, sky = E.store.get('sky', { kind: 'nada', force: 1 }), drops = [], sheets = new Map(), lists = null;
  const rand = Math.random, now = () => performance.now(), one = (l) => l[Math.floor(rand() * l.length)], rgb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)), q = () => QUALITY[cfg.quality] || QUALITY.media;
  api.cfg = cfg; api.sky = sky;
  api.set = (k, v) => { cfg[k] = v; E.store.set('fx', cfg); };
  api.setSky = (k, v) => { sky[k] = v; E.store.set('sky', sky); drops = []; E.redraw(); };
  api.busy = () => waves.length > 0 || motes.length > 0 || rings.length > 0 || bolts.length > 0 || sprites.length > 0 || !!sheen;
  api.clear = () => { waves = []; motes = []; rings = []; bolts = []; sprites = []; shake = null; sheen = null; };
  /** cell numbers by place: a flat table while the box is small enough, else a map */
  function index(cells, b) {
    const w = b[2] - b[0] + 1, h = b[3] - b[1] + 1, zs = [...new Set(cells.map((c) => c[2]))];
    if (w * h * zs.length > 4300000) { const m = new Map(); cells.forEach((c, i) => m.set(key(c[0], c[1], c[2]), i)); return (x, y, z) => { const i = m.get(key(x, y, z)); return i === undefined ? -1 : i; }; }
    const at = new Map(zs.map((z) => [z, new Int32Array(w * h).fill(-1)])); cells.forEach((c, i) => { at.get(c[2])[(c[1] - b[1]) * w + c[0] - b[0]] = i; });
    return (x, y, z) => { const a = x < b[0] || y < b[1] || x > b[2] || y > b[3] ? null : at.get(z); return a ? a[(y - b[1]) * w + x - b[0]] : -1; };
  }
  const plain = (t) => (t ? t[2].filter((i) => !E.cat.borderIds.has(C.idOf(i))).map(C.idOf).join() : '');
  /** starts a show. cells: [x, y, z, before, after]. kind: '' an edit, 'stroke' one dab of a brush, 'undo' */
  api.start = (list, o) => {
    const opt = o || {}, stroke = opt.kind === 'stroke', undo = opt.kind === 'undo';
    if (!list.length || cfg.quality === 'off' || (stroke && !cfg.strokes) || (undo && !cfg.undo)) return null;
    const cells = stroke ? list.filter((c) => plain(c[3]) !== plain(c[4])) : list; if (!cells.length) return null; // an edge that only turned does not jump again
    const t0 = now(), r = rng((t0 * 7) | 0), name = opt.theme || (stroke && api.last) || pickTheme(cfg.theme, opt.biome, r), t = THEMES[name]; api.last = name;
    const [sx0, sy0, sx1, sy1] = E.visible(0), p = plan(cells, { theme: name, order: undo ? 'implosao' : stroke ? 'onda' : opt.order || cfg.order, total: stroke ? 60 : undo ? lengthOf(cells.length) * 0.4 : undefined, speed: cfg.speed || 1, seed: 1 + Math.floor(rand() * 1e5), entry: opt.entry, seen: (x, y) => x >= sx0 && x <= sx1 && y >= sy0 && y <= sy1, open: (c) => c[4] && E.cat.walkable(c[4], true) });
    if (stroke) p.dur = p.dur.map((d) => d * 0.6);
    const w = Object.assign(p, { t0, t, name, z: cells[0][2], cells, at: index(cells, p.box), next: 0, undo, stroke, done: opt.done, move: undo ? MOVES.clarear : stroke ? MOVES.assentar : MOVES[t.move] || MOVES.clarear, trail: !undo && !stroke && TRAIL.has(t.move) });
    w.end = p.total + p.dur[2] * (1 + TAIL) + 60;
    // what happens at an exact moment: the front passes (0), a wall stands (1), a thing lands (2)
    const mine = []; cells.forEach((c, i) => { if (c[2] === E.cam.z && c[4]) mine.push(i); });
    const step = Math.max(1, mine.length / 2600); w.events = [];
    for (let k = 0; k < mine.length; k += step) { const i = mine[Math.floor(k)], items = cells[i][4][2]; w.events.push([p.ground[i], 0, i]); if (items.some((q2) => E.cat.wallOf.has(C.idOf(q2)))) w.events.push([p.wall[i] + p.dur[1] * 0.7, 1, i]); else if (items.some((q2) => E.cat.fact(C.idOf(q2)).o > 1)) w.events.push([p.thing[i] + p.dur[2] * (t.move === 'raio' ? 0.3 : 0.98), 2, i]); }
    w.events.sort((a, b) => a[0] - b[0]);
    waves.push(w); const most = stroke ? 60 : 8; while (waves.length > most) waves.shift();
    tone(t, stroke ? 0.3 : 0.6, stroke ? 0.05 : 0.18); if (cfg.game && t.el && !stroke) wantSheets(t.el);
    E.redraw(); return name;
  };
  const luck = (x, y) => mix(x, y, 41);
  /** the state of a tile while it arrives, or null when it stands as it is. ground, wall and thing run 0..1 (thing goes on to 1 + TAIL while it settles; below 0 it is not there yet) */
  api.tile = (x, y, z, t) => {
    for (let k = waves.length - 1; k >= 0; k--) {
      const w = waves[k], i = w.at(x, y, z); if (i < 0) continue;
      const a = t - w.t0, thing = (a - w.thing[i]) / w.dur[2]; if (thing >= 1 + TAIL) return null;
      return { old: w.cells[i][3], ground: (a - w.ground[i]) / w.dur[0], wall: (a - w.wall[i]) / w.dur[1], thing, move: w.move, luck: luck(x, y), trail: w.trail && load > 0.7 && q().share >= 1, fade: w.undo };
    }
    return null;
  };
  /** how far a creature on this tile has come in: null when nothing arrives here, below 0 not yet */
  api.guest = (x, y, z, t) => { for (const w of waves) { if (w.undo || w.stroke) continue; const i = w.at(x, y, z); if (i >= 0) return (t - w.t0 - w.thing[i] - w.dur[2] * 0.5) / 420; } return null; };
  const ring = (x, y, z, r, life, c) => { if (rings.length < 46) rings.push({ x: x + 0.5, y: y + 0.6, z, born: clock, life, r, c: c || '#ffffff' }); };
  let clock = 0; // the time of the frame being drawn: everything born in it starts at 0, never before
  function burst(x, y, z, t, n, up) {
    if (!t.motes || !t.mote) return;
    const want = n * q().share * load, count = Math.min(q().motes - motes.length, Math.floor(want) + (rand() < want % 1 ? 1 : 0)), rise = t.pull < 0;
    for (let i = 0; i < count; i++) { const a = rand() * 6.283, v = (0.7 + rand() * 2.4) * (up || 1); motes.push({ x: x + 0.5 + (rand() - 0.5) * 0.5, y: y + 0.75, z, vx: Math.cos(a) * v, vy: Math.sin(a) * v * 0.45 - (rise ? 0.5 : 1.4 + rand() * 1.5) * (up || 1), g: t.pull, born: clock, life: 520 + rand() * 760, c: one(t.colours), s: 0.055 + rand() * 0.075, k: t.mote, r: rand() * 6 }); }
  }
  function lands(t) {
    for (const w of waves) {
      const a = t - w.t0, many = w.events.length, few = Math.min(1, 220 / Math.max(1, many));
      while (w.next < many && w.events[w.next][0] <= a) {
        const [, what, i] = w.events[w.next++], [x, y, z] = w.cells[i]; if (w.undo) { if (rand() < few * 0.5) burst(x, y, z, w.t, 0.7); continue; }
        if (what === 0) { if (rand() < 0.25 + few) burst(x, y, z, w.t, 0.5, 0.6); continue; }
        if (what === 1) { burst(x, y, z, w.t, 0.8 * few + 0.3, 0.7); if (rand() < 0.05) tone(w.t, 0.22, 0.06); continue; }
        burst(x, y, z, w.t, w.t.motes * (0.25 + 0.6 * few));
        if (w.stroke) continue;
        const heavy = w.t.shake > 2; if (cfg.ring && rand() < 0.16 + few * 0.6) ring(x, y, z, heavy ? 1.5 : 0.95, heavy ? 520 : 430, w.t.glow);
        if (w.t.move === 'raio' && bolts.length < 7 && rand() < 0.2 + few) bolt(x, y, z, w.t);
        if (w.t.shake && cfg.shake && rand() < 0.1 + few * 0.4) shake = { t, life: 360, n: w.t.shake };
        if (cfg.game && sprites.length < 26 && rand() < Math.min(0.45, 22 / many + 0.02)) gameFx(x, y, z, w.t.el);
        if (rand() < 0.1 + few * 0.3) tone(w.t, 0.25, 0.07);
      }
      if (a >= w.end - 380 && !w.sealed) {
        w.sealed = true;
        if (cfg.finale && !w.undo && !w.stroke && w.t.glow && w.cells.length > 12) {
          const b = w.box, wide = Math.hypot(b[2] - b[0], b[3] - b[1]);
          if (cfg.flash) sheen = { t, c: rgb(w.t.glow), box: b, z: w.z };
          if (cfg.ring) rings.push({ x: (b[0] + b[2] + 1) / 2, y: (b[1] + b[3] + 1) / 2, z: w.z, born: t, life: 1200, r: wide * 0.6, c: w.t.glow });
          for (let n = w.t.finale ? 60 : 26; n > 0; n--) { const i = Math.floor(rand() * w.cells.length); burst(w.cells[i][0], w.cells[i][1], w.z, w.t, w.t.finale ? 4 : 1, w.t.finale ? 1.6 : 0.8); }
          if (cfg.shake && w.t.shake) shake = { t, life: 520, n: w.t.shake * 1.3 }; chord(w.t);
        }
        if (w.done) w.done();
      }
    }
    waves = waves.filter((w) => t - w.t0 < w.end);
  }
  function bolt(x, y, z, t) { const p = [[x + 0.5, y + 0.6]]; for (let i = 1; i < 9; i++) p.push([p[i - 1][0] + (rand() - 0.5) * 1.5, p[i - 1][1] - 1.1]); bolts.push({ p, z, born: clock || now(), life: 300, c: t.colours[0] }); }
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
  api.play = async (id, x, y, z) => { if (!sheets.has(id)) await loadSheets([id]); const s = sheets.get(id); if (s) { sprites.push({ s, x, y, z, born: Math.max(clock, now()) }); E.redraw(); } };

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
  // the game's own music and biome sounds, while you map
  api.SONGS = [['', 'Nada'], ...Object.entries({ music_login: 'Música: abertura', music_town: 'Música: cidade', music_hunt: 'Música: hunt', music_dungeon: 'Música: masmorra', music_arena: 'Música: arena', music_boss: 'Música: chefe', amb_forest: 'Som de floresta', amb_plains: 'Som de campo', amb_shore: 'Som de praia', amb_swamp: 'Som de pântano', amb_snow: 'Som de neve', amb_desert: 'Som de deserto', amb_cave: 'Som de caverna', amb_crypt: 'Som de cripta', amb_lava: 'Som de lava', amb_town: 'Som de cidade', amb_sky: 'Som de céu', amb_hell: 'Som de inferno', amb_void: 'Som de vazio' })];
  let player = null, playing = ['', 0.35]; api.songNow = () => playing;
  api.song = (name, loud) => { playing = [name, loud]; if (!name) { if (player) player.pause(); return; } if (!player) { player = new Audio(); player.loop = true; } const src = '/api/editor/sound?name=' + name; if (!player.src.endsWith(src)) player.src = src; player.volume = loud; player.play().catch(() => E.toast('O navegador não tocou este som.', true)); };
  /** marks the place the view just went to */
  api.beacon = (x, y, z) => { if (cfg.quality === 'off') return; clock = Math.max(clock, now()); for (const [r, d, c] of [[1.6, 0, '#ffd27a'], [2.6, 140, '#ff9a3c']]) rings.push({ x: x + 0.5, y: y + 0.5, z, born: clock + d, life: 900, r, c }); bolts.push({ p: [[x + 0.5, y + 0.5]], z, born: clock, life: 900, c: '#ffd27a' }); E.redraw(); };
  const chord = (t) => [1, 1.25, 1.5, 2].forEach((f, i) => tone(t, 0.4, 0.22, 0.02 + i * 0.07, f));

  // ---- drawing
  api.shake = (t) => { if (!shake) return null; const p = (t - shake.t) / shake.life; if (p >= 1) { shake = null; return null; } const a = shake.n * Math.exp(-3.5 * Math.max(0, p)) * (1 - Math.max(0, p)); return [Math.round(Math.sin(t * 0.075) * a), Math.round(Math.sin(t * 0.094 + 1) * a * 0.8)]; };
  /** a round soft light of one colour, drawn once and then stamped */
  const lamps = new Map();
  function lamp(c) {
    let cv = lamps.get(c);
    if (!cv) { cv = document.createElement('canvas'); cv.width = cv.height = 64; const g = cv.getContext('2d'), [r, a, b] = rgb(c), k = g.createRadialGradient(32, 32, 0, 32, 32, 32); for (const [at, v] of [[0, 1], [0.25, 0.55], [0.55, 0.16], [1, 0]]) k.addColorStop(at, `rgba(${r},${a},${b},${v})`); g.fillStyle = k; g.fillRect(0, 0, 64, 64); if (lamps.size > 60) lamps.clear(); lamps.set(c, cv); }
    return cv;
  }
  const light = (g, c, X, Y, r, a) => { g.globalAlpha = a; g.drawImage(lamp(c), X - r, Y - r, r * 2, r * 2); };
  api.shade = (g, X, Y, s, a) => { g.globalAlpha = 0.5 * a; g.drawImage(lamp('#000000'), X - s * 0.1, Y + s * 0.5, s * 1.1, s * 0.62); };
  /** the wave seen from far (a tile is a few pixels): what has not come yet still shows the old map, and its front glows */
  function far(g, s, z, t) {
    for (const w of waves) {
      const b = w.box, W = b[2] - b[0] + 1, H = b[3] - b[1] + 1; if (W * H > 4300000) continue;
      if (!w.far) w.far = {};
      if (!w.far[z]) { const list = []; w.cells.forEach((c, i) => { if (c[2] === z) list.push(i); }); if (!list.length) { w.far[z] = { list }; } else { const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const c = cv.getContext('2d'); w.far[z] = { list, cv, c, d: c.createImageData(W, H), old: list.map((i) => E.tileRgb(w.cells[i][3]) || [8, 6, 5]) }; } }
      const f = w.far[z]; if (!f.cv) continue;
      const px = f.d.data, a = t - w.t0, [r0, g0, b0] = rgb(w.t.glow || '#ffffff');
      for (let k = 0; k < f.list.length; k++) {
        const i = f.list[k], c = w.cells[i], j = ((c[1] - b[1]) * W + c[0] - b[0]) * 4, e = a - w.ground[i];
        if (e < 0) { const o = f.old[k], m = e > -160 ? 0.6 * (1 + e / 160) : 0; px[j] = o[0] + (r0 - o[0]) * m; px[j + 1] = o[1] + (g0 - o[1]) * m; px[j + 2] = o[2] + (b0 - o[2]) * m; px[j + 3] = 255; } else { px[j] = r0; px[j + 1] = g0; px[j + 2] = b0; px[j + 3] = e > 900 ? 0 : 190 * Math.exp(-e / 200); }
      }
      f.c.putImageData(f.d, 0, 0); const [X, Y] = E.screen(b[0], b[1]); g.globalAlpha = 1; g.drawImage(f.cv, X, Y, W * s, H * s);
    }
  }
  /** the light of the front: it comes up just before the ground does and cools down behind it */
  function front(g, s, z, t) {
    const [x0, y0, x1, y1] = E.visible(1), step = s < 16 ? 2 : 1;
    for (const w of waves) {
      if (!w.t.glow || w.undo) continue; const b = w.box, a = t - w.t0;
      for (let y = Math.max(y0, b[1]); y <= Math.min(y1, b[3]); y += step) for (let x = Math.max(x0, b[0]); x <= Math.min(x1, b[2]); x += step) {
        const i = w.at(x, y, z); if (i < 0) continue;
        const e = a - w.ground[i], v = e < 0 ? (e > -150 ? 1 + e / 150 : 0) : Math.exp(-e / 230); if (v < 0.05) continue;
        const [X, Y] = E.screen(x, y); light(g, w.t.glow, X + s / 2, Y + s / 2, s * 2.1 * step, v * (step > 1 ? 0.22 : 0.16));
      }
    }
  }
  function shape(g, k, x, y, s, r, c, a) {
    g.globalAlpha = a; g.fillStyle = c; g.strokeStyle = c;
    if (k === 'poeira' || k === 'brasa' || k === 'faisca') { g.fillRect(x - s / 2, y - s / 2, s, s); return; }
    if (k === 'risco') { g.lineWidth = Math.max(1, s * 0.35); g.beginPath(); g.moveTo(x, y); g.lineTo(x - r[0] * s * 0.5, y - r[1] * s * 0.5); g.stroke(); g.lineWidth = 1; return; }
    if (k === 'luz') { light(g, c, x, y, s * 2.8, a); return; }
    if (k === 'nuvem') { const q2 = g.createRadialGradient(x, y, 0, x, y, s); q2.addColorStop(0, c); q2.addColorStop(1, 'rgba(200,208,216,0)'); g.fillStyle = q2; g.fillRect(x - s, y - s, s * 2, s * 2); return; }
    if (k === 'bolha' || k === 'gota') { g.beginPath(); g.arc(x, y, s * 0.6, 0, 7); if (k === 'bolha') g.stroke(); else g.fill(); return; }
    g.save(); g.translate(x, y); g.rotate(typeof r === 'number' ? r : 0); g.beginPath();
    if (k === 'estrela') { for (let i = 0; i < 8; i++) { const d = i % 2 ? s * 0.28 : s, q2 = (i * Math.PI) / 4; g.lineTo(Math.cos(q2) * d, Math.sin(q2) * d); } g.fill(); } else if (k === 'floco') { for (let i = 0; i < 3; i++) { const q2 = (i * Math.PI) / 3; g.moveTo(Math.cos(q2) * s * 0.8, Math.sin(q2) * s * 0.8); g.lineTo(-Math.cos(q2) * s * 0.8, -Math.sin(q2) * s * 0.8); } g.stroke(); } else if (k === 'folha' || k === 'pena') { g.ellipse(0, 0, s, s * 0.42, 0, 0, 7); g.fill(); } else if (k === 'runa') { g.moveTo(-s * 0.5, s * 0.8); g.lineTo(-s * 0.5, -s * 0.8); g.lineTo(s * 0.5, -s * 0.2); g.lineTo(-s * 0.5, s * 0.2); g.stroke(); } else g.fillRect(-s * 0.6, -s * 0.35, s * 1.2, s * 0.7);
    g.restore();
  }
  /** everything over the tiles; returns true while something still moves */
  api.draw = (g, s, z, t) => {
    clock = t; if (before) { const d = Math.min(120, t - before); if (d > 0) pace += (d - pace) * 0.08; load = pace > 34 ? 0.35 : pace > 24 ? 0.65 : 1; } before = api.busy() ? t : 0; // a slow machine gets fewer sparks, not a slower show
    lands(t);
    const at = (x, y) => { const [X, Y] = E.screen(0, 0); return [X + x * s, Y + y * s]; }, W = E.canvas.w, H = E.canvas.h, live = (l) => l.filter((q2) => t - q2.born < q2.life);
    g.save();
    if (waves.length && s < 10) far(g, s, z, t);
    g.globalCompositeOperation = 'lighter';
    if (waves.length && s >= 10) front(g, s, z, t);
    for (const w of waves) if (w.t.front === 'onda' && w.z === z && !w.stroke && !w.undo) { const p = (t - w.t0) / (w.total * 0.56); if (p < 0 || p > 1) continue; const y = w.box[1] + (w.box[3] - w.box[1] + 1) * p, [X, Y] = at(w.box[0], y), L = (w.box[2] - w.box[0] + 1) * s; for (const [d, a] of [[0, 0.5], [0.5, 0.28], [1, 0.14]]) { g.globalAlpha = a * Math.min(1, (1 - p) * 6, p * 8); g.strokeStyle = '#bfeaff'; g.lineWidth = Math.max(1.5, s * 0.16); g.beginPath(); for (let i = 0; i <= 40; i++) g.lineTo(X + (L * i) / 40, Y - d * s + Math.sin(i * 0.7 + t / 160 + d) * s * 0.28); g.stroke(); } }
    rings = live(rings);
    for (const r of rings) if (r.z === z) { const p = clamp((t - r.born) / r.life), [X, Y] = at(r.x, r.y), R = r.r * s * out3(p), a = (1 - p) * (1 - p); g.strokeStyle = r.c; for (const [w, v] of [[0.34, 0.22], [0.1, 0.8]]) { g.globalAlpha = a * v; g.lineWidth = Math.max(1, s * w * (1 - 0.6 * p)); g.beginPath(); g.ellipse(X, Y, R, R * 0.62, 0, 0, 7); g.stroke(); } }
    g.globalCompositeOperation = 'source-over'; sprites = sprites.filter((f) => t - f.born < f.s.m.f * f.s.m.ms);
    for (const f of sprites) if (f.z === z) { const m = f.s.m, n = Math.max(0, Math.min(m.f - 1, Math.floor((t - f.born) / m.ms))), w = m.w * 32, h = m.h * 32, k = s / 32, [X, Y] = E.screen(f.x, f.y); g.globalAlpha = 1; g.drawImage(f.s.bmp, m.x + (n % m.cols) * w, m.y + Math.floor(n / m.cols) * h, w, h, X - (w - 32) * k + (m.w > 1 ? (m.w >> 1) * s : 0), Y - (h - 32) * k + (m.h > 1 ? (m.h >> 1) * s : 0), w * k, h * k); }
    g.globalCompositeOperation = 'lighter'; bolts = live(bolts);
    for (const b of bolts) if (b.z === z) { const p = clamp((t - b.born) / b.life), a = (1 - p) * (1 - p), [X, Y] = at(...b.p[0]); light(g, b.c, X, Y, s * 2.4, a * 0.8); g.globalAlpha = a; for (const [c, w] of [[b.c, 0.34], ['#ffffff', 0.1]]) { g.strokeStyle = c; g.lineWidth = Math.max(1, s * w * (1 - 0.5 * p)); g.beginPath(); b.p.forEach((q2) => g.lineTo(...at(...q2))); g.stroke(); } }
    motes = live(motes); const hot = new Set(['faisca', 'brasa', 'estrela', 'runa', 'luz']);
    for (const m of motes) if (m.z === z) {
      // the air slows a spark down, so it bursts out fast and then floats
      const e = Math.max(0, t - m.born) / 1000, p = (e * 1000) / m.life, air = (1 - Math.exp(-2.4 * e)) / 2.4, [X, Y] = at(m.x + m.vx * air + 0.06 * Math.sin(e * 5 + m.r), m.y + m.vy * air + 0.32 * m.g * e * e); if (X < -20 || Y < -20 || X > W + 20 || Y > H + 20) continue;
      const size = Math.max(1.4, m.s * s * 1.7) * (1 - 0.55 * p), a = Math.min(1, p * 9) * (1 - p) ** 1.2 * (0.8 + 0.2 * Math.sin(e * 24 + m.r));
      g.globalCompositeOperation = hot.has(m.k) ? 'lighter' : 'source-over'; if (hot.has(m.k)) light(g, m.c, X, Y, size * 3, a * 0.6);
      if (m.k === 'faisca' || m.k === 'brasa') { const vx = m.vx * Math.exp(-2.4 * e), vy = m.vy * Math.exp(-2.4 * e) + 0.64 * m.g * e; g.globalAlpha = a; g.strokeStyle = m.c; g.lineCap = 'round'; g.lineWidth = size * 0.8; g.beginPath(); g.moveTo(X, Y); g.lineTo(X - vx * s * 0.07, Y - vy * s * 0.07 - 0.1); g.stroke(); g.lineCap = 'butt'; } else shape(g, m.k, X, Y, size, m.r + e * 3, m.c, a);
    }
    if (sheen) { // one soft band of light crosses the finished area
      const p = (t - sheen.t) / 950; if (p >= 1) sheen = null; else if (sheen.z === z) {
        const b = sheen.box, [X, Y] = at(b[0], b[1]), L = (b[2] - b[0] + 1) * s, K = (b[3] - b[1] + 1) * s, d = L + K, q2 = glide(clamp(p)) * 1.5 - 0.25, half = 0.16, k = g.createLinearGradient(X, Y, X + d / 2, Y + d / 2), c = sheen.c.join(); for (const [e, v] of [[q2 - half, 0], [q2, 0.5 * (1 - p * 0.6)], [q2 + half, 0]]) k.addColorStop(clamp(e), `rgba(${c},${v})`);
        g.globalCompositeOperation = 'lighter'; g.globalAlpha = 1; g.fillStyle = k; g.fillRect(X, Y, L, K);
      }
    }
    g.restore(); g.globalAlpha = 1; g.lineWidth = 1;
    return api.busy() || weather(g, s, t);
  };
  /** the veil over an area while it is being made: drifting light, a frame and how far it is. v: {box: [x0, y0, x1, y1], z, label, part 0..1, at, gone} */
  api.veil = (g, s, z, t, v) => {
    if (v.z !== z) return; const a = clamp((t - v.at) / 180) * (v.gone ? 1 - clamp((t - v.gone) / 260) : 1), [X, Y] = E.screen(v.box[0], v.box[1]), L = (v.box[2] - v.box[0] + 1) * s, K = (v.box[3] - v.box[1] + 1) * s, x0 = Math.max(X, 0), y0 = Math.max(Y, 0), x1 = Math.min(X + L, E.canvas.w), y1 = Math.min(Y + K, E.canvas.h); if (a <= 0 || x1 - x0 < 4 || y1 - y0 < 4) return;
    const w = x1 - x0, h = y1 - y0, e = (t - v.at) / 1000; g.save(); g.beginPath(); g.rect(x0, y0, w, h); g.clip(); g.globalAlpha = 0.34 * a; g.fillStyle = '#120c08'; g.fillRect(x0, y0, w, h); g.globalCompositeOperation = 'lighter';
    for (let i = 0; i < 14; i++) { const u = mix(i, 1, 5), q2 = (e * (0.07 + 0.05 * u) + mix(i, 2, 5)) % 1; light(g, i % 3 ? '#8a5a2a' : '#ffb45a', x0 + w * ((mix(i, 3, 5) + 0.07 * Math.sin(e * 0.8 + i)) % 1), y0 + h * (1.1 - 1.2 * q2), Math.max(w, h) * (0.12 + 0.12 * u), 0.3 * a * Math.sin(q2 * Math.PI)); }
    for (let i = 0; i < 26; i++) { const q2 = (e * (0.22 + 0.2 * mix(i, 7, 5)) + mix(i, 8, 5)) % 1; light(g, '#ffd27a', x0 + w * mix(i, 9, 5) + Math.sin(e * 2 + i) * 6, y0 + h * (1 - q2), 5, 0.9 * a * Math.sin(q2 * Math.PI)); }
    g.restore(); g.save(); g.globalAlpha = a; g.strokeStyle = '#d6a24a'; g.lineWidth = 1.5; g.setLineDash([9, 6]); g.lineDashOffset = -e * 34; g.strokeRect(X + 0.5, Y + 0.5, L - 1, K - 1); g.setLineDash([]);
    if (w > 130 && h > 44) { const T = `${v.label} ${Math.round(100 * v.part)}%`; g.font = '600 13px Inter, system-ui, sans-serif'; const m = Math.min(w - 16, g.measureText(T).width + 28), cx = x0 + w / 2, cy = y0 + h / 2; g.fillStyle = 'rgba(16,11,8,.88)'; g.fillRect(cx - m / 2, cy - 15, m, 30); g.fillStyle = '#ffd27a'; g.fillRect(cx - m / 2, cy + 13, m * v.part, 2); g.fillStyle = '#ece4d8'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(T, cx, cy); }
    g.restore();
  };
  /** plays the last arrival of this session again; returns false when there is none */
  api.again = () => { const u = E.undo.filter((q2) => q2.ch.length).pop(); if (!u) return false; const b = C.boxOf(u.ch.map((c) => key(c[0], c[1], c[2]))); E.cam.z = u.ch[0][2]; if (E.cam.x < b[0] || E.cam.x > b[3] || E.cam.y < b[1] || E.cam.y > b[4]) { E.cam.x = (b[0] + b[3]) / 2; E.cam.y = (b[1] + b[4]) / 2; } api.clear(); api.start(u.ch, { theme: cfg.theme === 'sorteio' || cfg.theme === 'bioma' ? undefined : cfg.theme }); return true; };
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
        const m = lengthOf(u.ch.length) / (cfg.speed || 1); api.start(u.ch, {}); await wait(steps.length > 25 ? Math.max(260, m * 0.45) : m + 950);
      }
      await wait(700);
    } finally { api.filming = false; if (E.ghost === ghost) E.ghost = null; Object.assign(E.cam, cam); E.redraw(); }
    if (rec) { await new Promise((r) => { rec.onstop = r; rec.stop(); }); const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(parts, { type: 'video/webm' })); a.download = `${E.map.open || 'mapa'}.webm`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 20000); }
    return steps.length;
  };
  api.stopFilm = () => { api.filming = false; };
})(typeof window !== 'undefined' ? window : globalThis);
