/* Cinders Forge: the sprite workshop (O1116). An item of the pair, or a floor picture of ours, recoloured live and painted by hand, alone or as a
   whole ground with its 12 edges. The pictures are drawn by the server (core/atelier_store.py); this page keeps the numbers and the painted pixels. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, C = window.ForgeCore, Q = window.ForgePiece, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), box = () => $('spr-view-atelier');
  const SLIDERS = [['hue', 'Matiz', 180], ['sat', 'Saturação', 100], ['light', 'Brilho', 100], ['contrast', 'Contraste', 100], ['warm', 'Temperatura', 100]];
  const READY = [['Original', {}], ['Cinza', { tint: '8a8580', much: 85, light: -20 }], ['Brasa', { tint: 'c2441a', much: 70, contrast: 15 }], ['Sangue', { tint: '8c1c1c', much: 75, light: -12 }], ['Gelo', { tint: '7fb6d6', much: 70, light: 12 }], ['Veneno', { tint: '6f9a2a', much: 70 }], ['Vazio', { tint: '6b3fa0', much: 70, light: -15 }], ['Noite', { light: -35, warm: -45, contrast: 10 }], ['Ouro', { tint: 'c99a3a', much: 65, light: 5 }], ['Osso', { tint: 'cfc3a4', much: 65, light: 10 }]];
  const TOOLS = [['pencil', 'Lápis', 'P'], ['eraser', 'Borracha', 'E'], ['bucket', 'Balde', 'B'], ['pick', 'Conta-gotas', 'I'], ['line', 'Linha', 'L'], ['rect', 'Retângulo', 'R'], ['sel', 'Selecionar', 'S']];
  const SIDE = { n: 'norte', e: 'leste', s: 'sul', w: 'oeste', cnw: 'canto noroeste', cne: 'canto nordeste', csw: 'canto sudoeste', cse: 'canto sudeste', dnw: 'curva noroeste', dne: 'curva nordeste', dse: 'curva sudeste', dsw: 'curva sudoeste' };
  const st = { src: null, tex: '', ours: false, from: '', whole: false, make: true, seed: 1, rough: 2, wide: 9, colour: {}, pieces: [], at: 0, tool: 'pencil', hex: 'c2441a', hexes: ['c2441a'], every: false, zoom: 0, name: '', name_pt: '', kind: 'decor', speed: 150, replace: '', undo: [], redo: [], asked: 0, wait: 0, orig: false, sel: null, held: null, clip: null, over: null };
  const hexOf = (d, i) => ((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]).toString(16).padStart(6, '0');
  /** a colour field as six digits, whatever was in it */
  const six = (v) => ((parseInt(String(v).replace('#', ''), 16) || 0) & 0xffffff).toString(16).padStart(6, '0');
  const go = (fn) => (ev) => Promise.resolve().then(() => fn(ev)).catch((e) => B().toast(e.message, true));

  // ---------------------------------------------------------------- the pieces: what is drawn, and the pixels painted over it
  const colour = () => Object.fromEntries(Object.entries(st.colour).filter(([k, v]) => (k === 'only' ? v : k === 'much' ? st.colour.tint : v)));
  function lay() {
    const old = new Map(st.pieces.map((p) => [p.id, p])), rows = [], f = st.src && st.src.family;
    const put = (id, name, item, edge, kind, w) => rows.push(Object.assign(old.get(id) || { over: new Map() }, { id, name, item, edge, kind, w }));
    if (st.tex) for (let i = 0; i < st.tiles; i++) put(`t${i}`, `Ladrilho ${i + 1}`, i, null, 'ground', 1);
    else if (st.whole && f) f.items.forEach(([c, w], i) => put(`g${c}`, `Chão ${i + 1}`, c, null, 'ground', w)); else if (st.src) put(`g${st.src.cid}`, 'Item', st.src.cid, null, st.kind, 1);
    if (st.whole) C.SLOTS.forEach((s, i) => { if (st.tex || st.make || !f.edge.length) put(`m${s}`, SIDE[s], st.tex ? 0 : f.items[0][0], { piece: s, seed: st.seed, rough: st.rough, wide: st.wide }, 'border', 1); else put(`e${s}`, SIDE[s], f.edge[i], null, 'border', 1); });
    st.pieces = rows; st.at = Math.min(st.at, Math.max(0, rows.length - 1));
  }
  const recipe = (p, paint, plain) => Object.assign({ item: p.item }, plain || !Object.keys(colour()).length ? {} : { colour: colour() }, p.edge ? { edge: p.edge } : {}, paint && p.over.size ? { paint: runs(p) } : {});
  function runs(p) { // [row, column, length, colour] of the painted pixels
    const out = [], W = p.base.width; for (const i of [...p.over.keys()].sort((a, b) => a - b)) { const y = Math.floor(i / W), x = i % W, c = p.over.get(i), q = out[out.length - 1]; if (q && q[0] === y && q[1] + q[2] === x && q[3] === c) q[2]++; else out.push([y, x, 1, c]); }
    return out;
  }
  async function read(b64) { const im = new Image(); im.src = `data:image/png;base64,${b64}`; await im.decode(); const c = Object.assign(document.createElement('canvas'), { width: im.width, height: im.height }).getContext('2d', { willReadFrequently: true }); c.drawImage(im, 0, 0); return c.getImageData(0, 0, im.width, im.height); }
  async function render() {
    if (!st.pieces.length) return; const mine = ++st.asked, rows = st.pieces.slice(), plain = st.orig;
    const { data } = await B().api('/api/atelier/render', { method: 'POST', body: { recipes: rows.map((p) => recipe(p, false, plain)), texture: st.tex || undefined } }), pics = await Promise.all(data.sheets.map((s) => read(s.png))); if (mine !== st.asked) return;
    rows.forEach((p, i) => { if (p.base && (p.base.width !== pics[i].width || p.base.height !== pics[i].height)) p.over.clear(); p.base = pics[i]; p.nums = data.sheets[i]; blend(p); }); show();
  }
  const soon = () => { clearTimeout(st.wait); st.wait = setTimeout(go(render), 60); };
  function blend(p) {
    const d = new ImageData(new Uint8ClampedArray(p.base.data), p.base.width); if (!st.orig) for (const [i, c] of p.over) { const v = c ? parseInt(c, 16) : 0; d.data[i * 4] = v >> 16; d.data[i * 4 + 1] = (v >> 8) & 255; d.data[i * 4 + 2] = v & 255; d.data[i * 4 + 3] = c ? 255 : 0; }
    p.see = d; p.canvas = p.canvas || document.createElement('canvas'); p.canvas.width = d.width; p.canvas.height = d.height; p.canvas.getContext('2d').putImageData(d, 0, 0);
  }

  // ---------------------------------------------------------------- opening
  async function open(id) { page(); if (id) await load(Number(id)); }
  function clear() { Object.assign(st, { src: null, tex: '', tiles: 0, ours: false, from: '', whole: false, pieces: [], at: 0, colour: {}, name: '', name_pt: '', replace: '', undo: [], redo: [], sel: null, held: null, over: null }); }
  async function load(id) {
    if (!(id >= 100)) throw new Error('Escreva o id de um item.'); const { data } = await B().api(`/api/atelier/open?id=${id}`); clear();
    Object.assign(st, { src: data, kind: data.kind, speed: data.speed, light: data.light, offset: data.offset, whole: !!data.family, make: !(data.family && data.family.edge.length) }); lay(); page(); await render();
  }
  /** a recipe of the open lot, to change it */
  async function edit(o) {
    const r = o.recipe; await load(r.item + 4000).catch(() => { clear(); st.src = { sid: 0, cid: r.item, name: o.name_pt, family: null }; });
    st.src.cid = r.item; Object.assign(st, { whole: false, kind: o.kind, speed: o.speed || 150, light: o.light, offset: o.offset, colour: Object.assign({}, r.colour), name: o.name, name_pt: o.name_pt, replace: o.key }); st.pieces = []; lay(); const p = st.pieces[0]; p.edge = r.edge || null; page(); await render();
    for (const [y, x, n, c] of r.paint || []) for (let k = 0; k < n; k++) p.over.set(y * p.base.width + x + k, c); blend(p); show();
  }
  async function texture(file) {
    const url = await new Promise((yes, no) => { const r = new FileReader(); r.onload = () => yes(r.result); r.onerror = no; r.readAsDataURL(file); }), im = new Image(); im.src = url; await im.decode().catch(() => { throw new Error('Esse arquivo não é uma imagem.'); });
    if (im.height !== 32 || im.width % 32 || im.width > 512) throw new Error('A textura tem 32 px de altura e um ladrilho de 32 px, ou vários lado a lado.');
    const c = Object.assign(document.createElement('canvas'), { width: im.width, height: 32 }); c.getContext('2d').drawImage(im, 0, 0); clear(); Object.assign(st, { tex: c.toDataURL('image/png').split(',')[1], tiles: im.width / 32, whole: true, make: true, kind: 'ground', speed: 150, from: file.name.replace(/["<>&]/g, '') }); lay(); page(); await render();
  }

  // ---------------------------------------------------------------- the page
  const slide = (k, label, lo, hi, v) => `<label class="at-s"><span>${label}</span><input type="range" data-s="${k}" min="${lo}" max="${hi}" value="${v}"><output class="mono">${v}</output></label>`;
  function page() {
    const f = st.src && st.src.family, c = st.colour, some = st.pieces.length > 0, make = st.whole && (st.make || st.tex || !(f && f.edge.length));
    box().innerHTML = `<div class="at-grid">
      <section class="card-block">
        <div class="card-title">De onde parte</div>
        <form id="at-open" class="at-row"><input class="input mono" id="at-id" inputmode="numeric" placeholder="id do item" value="${st.src && st.src.sid ? st.src.sid : ''}"><button class="btn btn-secondary btn-sm" type="submit">Abrir</button></form>
        <div class="at-row"><button class="btn-chip" type="button" id="at-tex">Textura nossa em PNG</button><input type="file" id="at-file" accept="image/png" class="hidden"></div>
        ${some ? `<p>${st.tex ? `${esc(st.from)}, ${st.tiles} ${st.tiles > 1 ? 'ladrilhos' : 'ladrilho'}` : `${esc(st.src.name || 'Item')} <span class="muted mono">${st.src.sid || ''}</span>`}${st.replace ? `<br>Editando <span class="mono">${esc(st.replace)}</span>` : ''}</p>` : '<p class="muted">Abra um item pelo id, ou clique nele com o botão direito no mapa. A arte do par nunca vai para o repositório: guardo só a receita da mudança.</p>'}
        ${some && f && !st.replace ? `<label class="lf-bool"><input type="checkbox" id="at-whole"${st.whole ? ' checked' : ''}> O chão inteiro, ${esc(f.name)}, com as bordas</label>` : ''}
        ${st.whole && f && f.edge.length ? `<label class="lf-bool"><input type="checkbox" id="at-make"${st.make ? ' checked' : ''}> Bordas novas, feitas do próprio chão</label>` : ''}
        ${make && some ? slide('wide', 'Largura', 5, 14, st.wide) + slide('rough', 'Recorte', 0, 4, st.rough) + slide('seed', 'Desenho', 0, 99, st.seed) : ''}
        <div class="at-pieces" id="at-pieces"></div>
      </section>
      <section class="card-block at-mid"${some ? '' : ' hidden'}>
        <div class="at-row">${TOOLS.map(([k, t, key]) => `<button type="button" class="btn-chip${st.tool === k ? ' active' : ''}" data-tool="${k}" title="Tecla ${key}">${t}</button>`).join('')}<button type="button" class="btn-chip" id="at-undo" title="Ctrl+Z">Desfazer</button><button type="button" class="btn-chip" id="at-redo" title="Ctrl+Y">Refazer</button><button type="button" class="btn-chip" id="at-wipe">Tirar pintura</button></div>
        <div class="at-row${st.tool === 'sel' ? '' : ' hidden'}" id="at-sel"><button type="button" class="btn-chip" data-pc="frame" title="O quadro sob o mouse, ou o primeiro">Quadro inteiro</button><button type="button" class="btn-chip" data-pc="copy" title="Ctrl+C">Copiar</button><button type="button" class="btn-chip" data-pc="cut" title="Ctrl+X">Recortar</button><button type="button" class="btn-chip" data-pc="paste" title="Ctrl+V, no quadro sob o mouse">Colar</button><button type="button" class="btn-chip" data-pc="over" title="Ctrl+Shift+V. Apaga também onde a cópia é vazia">Colar trocando tudo</button><button type="button" class="btn-chip" data-pc="mirror">Espelhar</button><button type="button" class="btn-chip" data-pc="flip">Virar de ponta-cabeça</button><button type="button" class="btn-chip" data-pc="turn">Girar</button><button type="button" class="btn-chip" data-pc="drop" title="Enter">Soltar</button><span class="muted">Arraste a seleção ou use as setas.</span></div>
        <div class="at-row"><input type="color" id="at-hex" value="#${st.hex}" aria-label="Cor"><span class="at-cols" id="at-last"></span></div><p class="muted">Cores da sprite</p><div class="at-cols" id="at-cols"></div>
        <div class="at-stage"><canvas id="at-draw" tabindex="0"></canvas></div>
        <label class="lf-bool" id="at-every-l"><input type="checkbox" id="at-every"${st.every ? ' checked' : ''}> Pintar em todos os quadros</label>
      </section>
      <section class="card-block"${some ? '' : ' hidden'}>
        <div class="card-title-row"><span class="card-title">Cor</span><button type="button" class="btn-chip" id="at-orig" title="Segure para ver">Ver o original</button></div>
        <div class="chip-row">${READY.map(([t], i) => `<button type="button" class="btn-chip" data-ready="${i}">${t}</button>`).join('')}</div>
        ${SLIDERS.map(([k, t, m]) => slide(k, t, -m, m, c[k] || 0)).join('')}
        <div class="at-row"><label class="lf-bool"><input type="checkbox" id="at-tint"${c.tint ? ' checked' : ''}> Colorir com</label><input type="color" id="at-tinthex" value="#${c.tint || 'c2441a'}" aria-label="Cor para colorir"></div>${c.tint ? slide('much', 'Quanto', 0, 100, c.much === undefined ? 100 : c.much) : ''}
        <label class="lf-bool"><input type="checkbox" id="at-only"${c.only ? ' checked' : ''}> Só uma faixa de cor</label>${c.only ? slide('from', 'De', 0, 359, c.only[0]) + slide('to', 'Até', 0, 359, c.only[1]) + '<div class="at-wheel" id="at-wheel"></div>' : ''}
        <div class="card-title">Como fica</div><canvas id="at-see" class="at-see"></canvas>
        <div class="obj-nums"><label class="obj-f"><span>Nome em português</span><input class="input" id="at-pt" maxlength="50" value="${esc(st.name_pt)}"></label><label class="obj-f"><span>Nome em inglês</span><input class="input" id="at-en" maxlength="50" value="${esc(st.name)}"></label></div>
        ${st.tex ? `<label class="obj-f"><span>De onde veio a arte</span><input class="input" id="at-from" maxlength="80" value="${esc(st.from)}"></label><label class="lf-bool"><input type="checkbox" id="at-ours"${st.ours ? ' checked' : ''}> Confirmo que esta arte é nossa</label>` : ''}
        <button class="btn btn-primary" type="button" id="at-save">${st.replace ? 'Gravar mudanças' : st.whole ? 'Guardar chão e pincel' : 'Guardar no próximo par'}</button>
      </section></div>`;
    wire(); show();
  }
  const cur = () => st.pieces[st.at];
  function show() {
    const list = $('at-pieces'), p = cur(); if (!list || !p || st.pieces.some((q) => !q.see)) return;
    list.innerHTML = st.pieces.map((q, i) => `<button type="button" class="${i === st.at ? 'active' : ''}" data-p="${i}" title="${esc(q.name)}"></button>`).join('');
    list.querySelectorAll('[data-p]').forEach((b) => { const q = st.pieces[b.dataset.p], c = Object.assign(document.createElement('canvas'), { width: q.nums.w * 32, height: q.nums.h * 32 }); c.getContext('2d').drawImage(q.canvas, 0, 0); b.append(c); b.onclick = () => { drop(); st.sel = st.over = null; st.at = Number(b.dataset.p); show(); }; });
    const used = new Map(), d = p.see.data; for (let i = 0; i < d.length; i += 4) if (d[i + 3]) { const h = hexOf(d, i); used.set(h, (used.get(h) || 0) + 1); }
    $('at-cols').innerHTML = [...used].sort((a, b) => b[1] - a[1]).slice(0, 64).map(([h]) => `<button type="button" data-hex="${h}" style="background:#${h}" title="#${h}"></button>`).join(''); $('at-last').innerHTML = st.hexes.slice(0, 12).map((h) => `<button type="button" data-hex="${h}" style="background:#${h}" title="#${h}"></button>`).join('');
    box().querySelectorAll('[data-hex]').forEach((b) => { b.onclick = () => ink(six(b.dataset.hex)); }); $('at-every-l').classList.toggle('hidden', p.nums.frames[0] * p.nums.patterns[0] * p.nums.patterns[1] < 2); stage(); scene();
  }
  function ink(h) { st.hex = h; $('at-hex').value = `#${h}`; if (st.tool === 'eraser' || st.tool === 'pick') tool('pencil'); }
  function tool(k) { if (k !== 'sel') { drop(); st.sel = null; } st.tool = k; $('at-sel').classList.toggle('hidden', k !== 'sel'); box().querySelectorAll('[data-tool]').forEach((b) => b.classList.toggle('active', b.dataset.tool === k)); }
  /** the sheet, big, with the lines of its pixels and frames */
  function stage(ghost) {
    const c = $('at-draw'), p = cur(); if (!c || !p || !p.see) return; const w = p.see.width, h = p.see.height, z = st.zoom || Math.max(2, Math.min(16, Math.floor(512 / Math.max(Math.min(w, 128), Math.min(h, 128))))); st.z = z; c.width = w * z; c.height = h * z; const g = c.getContext('2d'); g.imageSmoothingEnabled = false;
    for (let y = 0; y < h * 2; y++) for (let x = y % 2; x < w * 2; x += 2) { g.fillStyle = '#211d1a'; g.fillRect(x * z / 2, y * z / 2, z / 2, z / 2); } g.drawImage(p.canvas, 0, 0, w * z, h * z);
    for (const i of ghost || []) { g.fillStyle = st.tool === 'eraser' ? '#000' : `#${st.hex}`; g.fillRect((i % w) * z, Math.floor(i / w) * z, z, z); }
    if (st.held) for (const [i, c] of held(p)) { const X = (i % w) * z, Y = Math.floor(i / w) * z; if (c) { g.fillStyle = `#${c}`; g.fillRect(X, Y, z, z); } else for (let q = 0; q < 4; q++) { g.fillStyle = (q + (q >> 1)) % 2 ? '#15120f' : '#211d1a'; g.fillRect(X + (q % 2) * z / 2, Y + (q >> 1) * z / 2, z / 2, z / 2); } }
    if (z > 5) { g.strokeStyle = 'rgba(255,255,255,.07)'; g.beginPath(); for (let x = 1; x < w; x++) { g.moveTo(x * z + 0.5, 0); g.lineTo(x * z + 0.5, h * z); } for (let y = 1; y < h; y++) { g.moveTo(0, y * z + 0.5); g.lineTo(w * z, y * z + 0.5); } g.stroke(); }
    g.strokeStyle = 'rgba(216,162,74,.55)'; g.beginPath(); for (let x = 32; x < w; x += 32) { g.moveTo(x * z + 0.5, 0); g.lineTo(x * z + 0.5, h * z); } for (let y = 32; y < h; y += 32) { g.moveTo(0, y * z + 0.5); g.lineTo(w * z, y * z + 0.5); } g.stroke();
    const b = boxed(); if (b) { g.lineWidth = 2; g.strokeStyle = '#0a0807'; g.strokeRect(b[0] * z + 1, b[1] * z + 1, (b[2] - b[0] + 1) * z - 2, (b[3] - b[1] + 1) * z - 2); g.setLineDash([5, 4]); g.strokeStyle = '#8fc2ff'; g.strokeRect(b[0] * z + 1, b[1] * z + 1, (b[2] - b[0] + 1) * z - 2, (b[3] - b[1] + 1) * z - 2); g.setLineDash([]); g.lineWidth = 1; }
  }
  /** a patch of the ground with its edges, or the item on a plain floor */
  const PATCH = ['.........', '..###....', '.#####.#.', '.#######.', '..#.####.', '.....##..', '.........'];
  function scene() {
    const c = $('at-see'), p0 = st.pieces[0]; if (!c || !p0 || !p0.see) return; const ground = p0.kind === 'ground', W = ground ? 9 : p0.nums.w + 2, H = ground ? 7 : p0.nums.h + 2; c.width = W * 32; c.height = H * 32; c.style.width = `${Math.min(432, W * 48)}px`; const g = c.getContext('2d');
    for (let y = 0; y < H * 8; y++) for (let x = 0; x < W * 8; x++) { const n = (x * 7 + y * 13 + ((x * y) % 5) * 3) % 7; g.fillStyle = ['#2c2823', '#2f2a25', '#29251f'][n % 3]; g.fillRect(x * 4, y * 4, 4, 4); }
    if (!ground) { g.drawImage(p0.canvas, 0, 0, p0.nums.w * 32, p0.nums.h * 32, 32, 32, p0.nums.w * 32, p0.nums.h * 32); return; }
    const own = st.pieces.filter((p) => p.kind === 'ground'), edge = Object.fromEntries(st.pieces.filter((p) => p.kind === 'border').map((p) => [p.id.slice(1), p])), on = (x, y) => (PATCH[y] || '')[x] === '#', far = [[0, -1], [1, 0], [0, 1], [-1, 0], [1, -1], [-1, -1], [1, 1], [-1, 1]];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      if (on(x, y)) { const q = own[(x * 5 + y * 3) % own.length], [px, py] = q.nums.patterns; g.drawImage(q.canvas, 0, ((y % py) * px + (x % px)) * 32, 32, 32, x * 32, y * 32, 32, 32); } else for (const s of C.borderPieces(...far.map(([a, b]) => on(x + a, y + b)))) if (edge[s]) g.drawImage(edge[s].canvas, 0, 0, 32, 32, x * 32, y * 32, 32, 32);
    }
  }

  // ---------------------------------------------------------------- painting
  /** the pixels a stroke touches, in every frame when asked */
  function spread(p, list) { if (!st.every) return list; const w = p.see.width, h = p.see.height, fw = p.nums.w * 32, fh = p.nums.h * 32, out = new Set(); for (const i of list) { const x = (i % w) % fw, y = Math.floor(i / w) % fh; for (let b = y; b < h; b += fh) for (let a = x; a < w; a += fw) out.add(b * w + a); } return [...out]; }
  const put = (p, list, c) => write(p, new Map(spread(p, list).map((i) => [i, c])), c);
  /** one step of the undo: index -> colour, '' clears */
  function write(p, map, ink) {
    const was = []; for (const [i, c] of map) { const d = p.base.data, had = p.over.get(i), base = d[i * 4 + 3] ? hexOf(d, i * 4) : ''; if (had === c || (had === undefined && base === c && (!c || d[i * 4 + 3] === 255))) continue; was.push([i, had]); if (base === c && (!c || d[i * 4 + 3] === 255)) p.over.delete(i); else p.over.set(i, c); }
    if (!was.length) return; st.undo.push([p.id, was]); st.undo = st.undo.slice(-200); st.redo = []; if (ink && !st.hexes.includes(ink)) st.hexes.unshift(ink); blend(p); show();
  }
  // a selection, and the piece of it in the hand: it goes down when something else starts
  const frameOf = (p, x, y) => { const fw = p.nums.w * 32, fh = p.nums.h * 32; return [Math.floor(x / fw) * fw, Math.floor(y / fh) * fh, fw, fh]; };
  const held = (p) => Q.writes(st.held.piece, st.held.x, st.held.y, p.see.width, p.see.height, { hole: st.held.hole, whole: st.held.whole, fw: p.nums.w * 32, fh: p.nums.h * 32, every: st.every });
  const boxed = () => (st.held ? [st.held.x, st.held.y, st.held.x + st.held.piece.w - 1, st.held.y + st.held.piece.h - 1] : st.sel);
  const pixel = (p) => (x, y) => { const i = (y * p.see.width + x) * 4; return p.see.data[i + 3] ? hexOf(p.see.data, i) : ''; };
  function grab() { const p = cur(); if (!st.held) { if (!st.sel) throw new Error('Selecione um pedaço antes.'); const piece = Q.lift(pixel(p), st.sel); st.held = { piece, was: piece, x: st.sel[0], y: st.sel[1], hole: st.sel }; } return st.held; }
  function drop() { const p = cur(); if (!st.held || !p) return; const b = boxed(), q = st.held, map = q.hole && q.piece === q.was && q.x === q.hole[0] && q.y === q.hole[1] ? new Map() : held(p); st.held = null; st.sel = [Math.max(0, b[0]), Math.max(0, b[1]), Math.min(p.see.width - 1, b[2]), Math.min(p.see.height - 1, b[3])]; if (st.sel[0] > st.sel[2] || st.sel[1] > st.sel[3]) st.sel = null; write(p, map); stage(); }
  const PIECE = {
    frame() { drop(); const p = cur(), f = frameOf(p, ...(st.over || [0, 0])); st.sel = [f[0], f[1], f[0] + f[2] - 1, f[1] + f[3] - 1]; stage(); },
    copy() { if (!boxed()) throw new Error('Selecione um pedaço antes.'); const p = cur(), b = boxed(), f = frameOf(p, Math.max(0, b[0]), Math.max(0, b[1])); st.clip = { piece: st.held ? st.held.piece : Q.lift(pixel(p), st.sel), x: b[0] - f[0], y: b[1] - f[1] }; },
    cut() { PIECE.copy(); const p = cur(), hole = st.held ? st.held.hole : st.sel; st.held = null; st.sel = null; if (hole) write(p, Q.writes({ w: 0, h: 0, px: [] }, 0, 0, p.see.width, p.see.height, { hole, fw: p.nums.w * 32, fh: p.nums.h * 32, every: st.every })); stage(); },
    paste(whole) { if (!st.clip) throw new Error('Nada copiado.'); drop(); if (st.tool !== 'sel') tool('sel'); const p = cur(), f = frameOf(p, ...(st.over || [0, 0])); st.held = { piece: st.clip.piece, x: Math.min(f[0] + st.clip.x, f[0] + f[2] - 1), y: Math.min(f[1] + st.clip.y, f[1] + f[3] - 1), hole: null, whole: whole === true }; stage(); },
    over() { PIECE.paste(true); }, mirror() { grab(); st.held.piece = Q.mirror(st.held.piece); stage(); }, flip() { grab(); st.held.piece = Q.flip(st.held.piece); stage(); }, turn() { grab(); st.held.piece = Q.turn(st.held.piece); stage(); }, drop,
    nudge(a, b) { grab(); st.held.x += a; st.held.y += b; stage(); }, clear() { if (st.held && !st.held.hole) { st.held = null; stage(); return; } const c = st.clip; PIECE.cut(); st.clip = c; }, cancel() { if (st.held) { st.sel = st.held.hole || null; st.held = null; } else st.sel = null; stage(); },
  };
  function back(from, to) { if (st.held) { PIECE.cancel(); return; } const q = st[from].pop(); if (!q) return; const p = st.pieces.find((k) => k.id === q[0]); if (!p) return; const was = q[1].map(([i]) => [i, p.over.get(i)]); for (const [i, c] of q[1]) if (c === undefined) p.over.delete(i); else p.over.set(i, c); st[to].push([q[0], was]); st.at = st.pieces.indexOf(p); blend(p); show(); }
  function lineOf(a, b, w) { return C.line(a[0], a[1], b[0], b[1]).map(([x, y]) => y * w + x); }
  function fill(p, x, y) { // the touching pixels of one colour, inside one frame
    const w = p.see.width, d = p.see.data, fw = p.nums.w * 32, fh = p.nums.h * 32, x0 = Math.floor(x / fw) * fw, y0 = Math.floor(y / fh) * fh, of = (i) => (d[i * 4 + 3] ? hexOf(d, i * 4) : ''), first = y * w + x, want = of(first), seen = new Set([first]), todo = [first];
    while (todo.length) { const i = todo.pop(), a = i % w, b = Math.floor(i / w); for (const [u, v] of [[a + 1, b], [a - 1, b], [a, b + 1], [a, b - 1]]) { const k = v * w + u; if (u >= x0 && v >= y0 && u < x0 + fw && v < y0 + fh && !seen.has(k) && of(k) === want) { seen.add(k); todo.push(k); } } }
    return [...seen];
  }
  function draws(c) {
    let from = null, last = null, got = null, moved = null; const at = (ev) => { const b = c.getBoundingClientRect(), p = cur(); return [Math.max(0, Math.min(p.see.width - 1, Math.floor((ev.clientX - b.left) / b.width * p.see.width))), Math.max(0, Math.min(p.see.height - 1, Math.floor((ev.clientY - b.top) / b.height * p.see.height)))]; };
    c.onpointerdown = (ev) => {
      if (st.orig) return; const p = cur(), [x, y] = at(ev), w = p.see.width; c.focus({ preventScroll: true }); ev.preventDefault();
      if (st.tool === 'pick' || ev.button === 2) { const i = (y * w + x) * 4; if (p.see.data[i + 3]) ink(hexOf(p.see.data, i)); return; } if (st.tool === 'bucket') { put(p, fill(p, x, y), st.hex); return; }
      if (st.tool === 'sel') { const b = boxed(); c.setPointerCapture(ev.pointerId); if (b && x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3]) { moved = { x, y, b }; return; } drop(); from = [x, y]; const f = frameOf(p, x, y); got = f; st.sel = [x, y, x, y]; stage(); return; }
      c.setPointerCapture(ev.pointerId); from = last = [x, y]; got = new Set([y * w + x]); stage(got);
    };
    c.onpointermove = (ev) => {
      if (cur() && cur().see) st.over = at(ev); if (moved) { const q = at(ev), a = q[0] - moved.x, b = q[1] - moved.y; if (st.held || a || b) { grab(); st.held.x = moved.b[0] + a; st.held.y = moved.b[1] + b; stage(); } return; }
      if (from && st.tool === 'sel') { const q = at(ev), f = got, X = Math.max(f[0], Math.min(f[0] + f[2] - 1, q[0])), Y = Math.max(f[1], Math.min(f[1] + f[3] - 1, q[1])); st.sel = [Math.min(from[0], X), Math.min(from[1], Y), Math.max(from[0], X), Math.max(from[1], Y)]; stage(); return; }
      if (!from) return; const p = cur(), q = at(ev), w = p.see.width; if (st.tool === 'line') got = new Set(lineOf(from, q, w)); else if (st.tool === 'rect') { const [a, b] = [Math.min(from[0], q[0]), Math.max(from[0], q[0])], [d, e] = [Math.min(from[1], q[1]), Math.max(from[1], q[1])]; got = new Set([...lineOf([a, d], [b, d], w), ...lineOf([a, e], [b, e], w), ...lineOf([a, d], [a, e], w), ...lineOf([b, d], [b, e], w)]); } else lineOf(last, q, w).forEach((i) => got.add(i));
      last = q; stage(got);
    };
    c.onpointerup = () => { moved = null; if (!from) return; const was = from; from = null; if (st.tool === 'sel') { const b = st.sel; if (b && b[0] === b[2] && b[1] === b[3] && was) st.sel = null; stage(); return; } put(cur(), [...got], st.tool === 'eraser' ? '' : st.hex); stage(); }; c.onpointercancel = () => { from = moved = null; stage(); }; c.oncontextmenu = (ev) => ev.preventDefault();
    c.onkeydown = (ev) => {
      const k = ev.key.toLowerCase(), t = TOOLS.find((q) => q[2].toLowerCase() === k), far = ev.shiftKey ? 8 : 1;
      const act = ev.ctrlKey || ev.metaKey ? { c: PIECE.copy, x: PIECE.cut, v: () => PIECE.paste(ev.shiftKey), a: PIECE.frame }[k] : boxed() ? { arrowleft: () => PIECE.nudge(-far, 0), arrowright: () => PIECE.nudge(far, 0), arrowup: () => PIECE.nudge(0, -far), arrowdown: () => PIECE.nudge(0, far), delete: PIECE.clear, backspace: PIECE.clear, enter: drop, escape: PIECE.cancel }[k] : null;
      if (act) { ev.preventDefault(); ev.stopPropagation(); if (k === 'a') tool('sel'); go(act)(); return; } if ((ev.ctrlKey || ev.metaKey) && (k === 'z' || k === 'y')) { ev.preventDefault(); ev.stopPropagation(); if (k === 'y' || ev.shiftKey) back('redo', 'undo'); else back('undo', 'redo'); } else if (t && !ev.ctrlKey && !ev.metaKey && !ev.altKey) { ev.stopPropagation(); tool(t[0]); } };
    c.onwheel = (ev) => { if (!ev.ctrlKey) return; ev.preventDefault(); st.zoom = Math.max(1, Math.min(24, st.z + (ev.deltaY < 0 ? 1 : -1))); stage(); };
  }

  // ---------------------------------------------------------------- the form
  const wheel = () => { const w = $('at-wheel'), o = st.colour.only; if (w && o) w.style.background = `linear-gradient(90deg,${Array.from({ length: 37 }, (_v, i) => { const h = (i * 10) % 360, a = (h - o[0] + 360) % 360 <= (o[1] - o[0] + 360) % 360 ? 1 : 0.15; return `hsla(${h},80%,50%,${a}) ${i / 0.36}%`; }).join()})`; };
  async function save() {
    drop();
    st.name = $('at-en').value.trim(); st.name_pt = $('at-pt').value.trim(); const ground = st.pieces.filter((p) => p.kind === 'ground'), edge = st.pieces.filter((p) => p.kind === 'border'), f = st.src && st.src.family;
    const body = { fields: { name: st.name, name_pt: st.name_pt, kind: st.kind, speed: st.speed, offset: st.offset || [0, 0], light: st.light || null }, texture: st.tex || undefined, ours: st.ours, from: st.from };
    if (st.whole) body.family = { items: ground.map((p) => [recipe(p, true), p.w]), edge: edge.map((p) => recipe(p, true)), z: f ? f.z : 3000, solid: !!(f && f.solid) }; else { body.recipes = [recipe(st.pieces[0], true)]; if (st.replace) { body.replace = st.replace; body.fields.key = st.replace; } if (st.kind !== 'ground') delete body.fields.speed; if (st.kind === 'pickup' || st.kind === 'stack') body.fields.weight = 100; }
    const { data } = await B().api('/api/atelier/save', { method: 'POST', body }); if (data.library) await learn(data.library);
    B().toast(data.brush ? `Chão guardado no par ${data.pair}, com o pincel ${data.brush} em Minhas, no mapa.` : `Guardado: ${data.key}, id ${data.id} no par ${data.pair}.`); B().refreshAll();
  }
  /** the map editor of this page sees the new brush without a reload */
  async function learn(library) { const E = window.ForgeEd; if (!E || !E.cat) return; E.cat.raw.library = library || (await E.api('catalog')).library; const facts = E.cat.facts; E.cat = new C.Catalog(E.cat.raw); E.cat.facts = facts; if (E.palette) E.palette(); }
  function wire() {
    box().querySelectorAll('[data-pc]').forEach((b) => { b.onclick = go(() => { $('at-draw').focus({ preventScroll: true }); return PIECE[b.dataset.pc](); }); });
    const el = box(), on = (id, ev, fn) => { const n = $(id); if (n) n[ev] = go(fn); }, redo = () => { lay(); page(); return render(); };
    $('at-open').onsubmit = (ev) => { ev.preventDefault(); go(() => load(Number($('at-id').value)))(); }; $('at-tex').onclick = () => $('at-file').click(); on('at-file', 'onchange', (ev) => ev.target.files[0] && texture(ev.target.files[0]));
    on('at-whole', 'onchange', (ev) => { st.whole = ev.target.checked; return redo(); }); on('at-make', 'onchange', (ev) => { st.make = ev.target.checked; return redo(); });
    el.querySelectorAll('[data-s]').forEach((i) => { i.oninput = () => { const k = i.dataset.s, v = Number(i.value); i.nextElementSibling.textContent = v; if (['wide', 'rough', 'seed'].includes(k)) { st[k] = v; lay(); } else if (k === 'from') st.colour.only[0] = v; else if (k === 'to') st.colour.only[1] = v; else st.colour[k] = v; wheel(); soon(); }; i.ondblclick = () => { if (i.min < 0) { i.value = 0; i.oninput(); } }; });
    el.querySelectorAll('[data-ready]').forEach((b) => { b.onclick = go(() => { st.colour = Object.assign({}, READY[b.dataset.ready][1]); page(); return render(); }); });
    on('at-tint', 'onchange', (ev) => { if (ev.target.checked) { st.colour.tint = six($('at-tinthex').value); st.colour.much = 80; } else { delete st.colour.tint; delete st.colour.much; } page(); return render(); }); if ($('at-tinthex')) $('at-tinthex').oninput = (ev) => { if (st.colour.tint) { st.colour.tint = six(ev.target.value); soon(); } };
    on('at-only', 'onchange', (ev) => { if (ev.target.checked) st.colour.only = [0, 60]; else delete st.colour.only; page(); return render(); }); wheel();
    const o = $('at-orig'); if (o) { const see = (v) => () => { if (st.orig === v) return; st.orig = v; soon(); }; o.onpointerdown = see(true); o.onpointerup = o.onpointerleave = see(false); }
    el.querySelectorAll('[data-tool]').forEach((b) => { b.onclick = () => tool(b.dataset.tool); }); if ($('at-hex')) $('at-hex').oninput = (ev) => ink(six(ev.target.value));
    on('at-undo', 'onclick', () => back('undo', 'redo')); on('at-redo', 'onclick', () => back('redo', 'undo')); on('at-wipe', 'onclick', () => { const p = cur(); st.undo.push([p.id, [...p.over]]); p.over.clear(); blend(p); show(); });
    if ($('at-every')) $('at-every').onchange = (ev) => { st.every = ev.target.checked; }; on('at-pt', 'oninput', (ev) => { st.name_pt = ev.target.value; }); on('at-en', 'oninput', (ev) => { st.name = ev.target.value; }); on('at-from', 'oninput', (ev) => { st.from = ev.target.value; }); if ($('at-ours')) $('at-ours').onchange = (ev) => { st.ours = ev.target.checked; };
    on('at-save', 'onclick', save); if ($('at-draw')) draws($('at-draw'));
    if (!st.bound) { st.bound = true; document.addEventListener('forge:undo', go(() => learn(null))); }
  }
  window.ForgeAtelier = { show: open, learn, take: (file) => texture(file).catch((e) => B().toast(e.message, true)), edit, async open(id) { await B().switchTab('sprites'); window.ForgeSprites.openAtelier(id); }, async change(o) { window.ForgeSprites.openAtelier(0); await edit(o); } };
})();
