/* Cinders Forge map editor, small scripts of the owner (O1350): a few lines of JavaScript that say what goes on which tile. A script runs in a worker of
 * a closed frame (no address of its own, no network, no files, no page) and only answers a list of orders; the editor lays them with its own brushes, as
 * a preview. The rules (the header, the orders) are pure and run in node. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', C = node ? require('./editor_core.js') : root.ForgeCore, { key, unkey, idOf } = C;
  const MAX = 200000, SIDE = 512, SECONDS = 10, KINDS = ['numero', 'escolha', 'chao', 'parede', 'decoracao', 'texto'];
  /** `// @titulo Nome` and `// @numero largura 5 1 20 Rótulo` in the first lines: the name and the fields of the form */
  function parse(src) {
    const out = { title: '', params: [], floors: 0, bad: [] }, seen = new Set();
    for (const line of String(src || '').split('\n')) {
      const t = line.trim(); if (!t) continue; if (!t.startsWith('//')) break;
      const w = t.slice(2).trim().split(' ').filter(Boolean), tag = w[0] || ''; if (!tag.startsWith('@')) continue;
      const kind = tag.slice(1).toLowerCase(), rest = (i) => w.slice(i).join(' ');
      if (kind === 'titulo') { out.title = rest(1).slice(0, 60); continue; }
      if (kind === 'andares') { out.floors = Math.max(0, Math.min(3, Math.round(Number(w[1])) || 0)); continue; }
      if (!KINDS.includes(kind)) { out.bad.push(`Não conheço ${tag}.`); continue; }
      const id = w[1] || ''; if (!/^[a-zA-Z_][a-zA-Z0-9_]{0,30}$/.test(id) || seen.has(id)) { out.bad.push(`O campo ${id || tag} precisa de um nome só dele, sem espaço nem acento.`); continue; } seen.add(id);
      if (kind === 'numero') { const [v, a, b] = [w[2], w[3], w[4]].map(Number); if (![v, a, b].every(Number.isFinite) || a > b) { out.bad.push(`${id}: escreva valor, menor e maior.`); continue; } out.params.push({ id, kind, value: Math.max(a, Math.min(b, v)), min: a, max: b, label: rest(5) || id }); }
      else if (kind === 'escolha') { const list = (w[2] || '').split('|').filter(Boolean); if (!list.length) { out.bad.push(`${id}: escreva as opções com | no meio.`); continue; } out.params.push({ id, kind, value: list[0], list, label: rest(3) || id }); }
      else if (kind === 'texto') out.params.push({ id, kind, value: '', label: rest(2) || id });
      else out.params.push({ id, kind, value: '', label: rest(2) || id });
    }
    return out;
  }
  /** what the form gives, held to the header */
  function values(params, had) {
    return Object.fromEntries(params.map((p) => { const v = (had || {})[p.id]; if (v === undefined || v === '') return [p.id, p.value]; if (p.kind === 'numero') { const n = Number(v); return [p.id, Number.isFinite(n) ? Math.max(p.min, Math.min(p.max, n)) : p.value]; } if (p.kind === 'escolha') return [p.id, p.list.includes(v) ? v : p.value]; return [p.id, String(v).slice(0, 200)]; }));
  }
  /** the tiles a script may read: [x, y, z, ground name, item ids, house, free to stand on] */
  function snapshot(world, cat, box, floors) {
    const out = []; for (let z = Math.max(0, box.z - floors); z <= Math.min(15, box.z + floors); z++) for (let y = box.y0; y <= box.y1; y++) for (let x = box.x0; x <= box.x1; x++) { const t = world.get(x, y, z); if (t && t[2].length) out.push([x, y, z, cat.groundName(t) || '', t[2].map(idOf), t[1] || 0, cat.walkable(t) ? 1 : 0]); }
    return out;
  }
  const whole = (v) => typeof v === 'number' && Number.isInteger(v);
  /** the orders of a script laid on `tx` in their order; what it may not do is refused with words: outside the area, a name we do not have */
  function lay(tx, orders, box, floors, edge, seed) {
    const cat = tx.cat, r = C.rng(seed), out = { keys: new Set(), spawns: [], count: {} }; if (!Array.isArray(orders)) throw new Error('O script não devolveu nada.'); if (orders.length > MAX) throw new Error('O script pediu mudanças demais: até 200 mil por vez.');
    const have = { chao: cat.grounds, parede: cat.walls, decoracao: cat.doodads };
    for (let i = 0; i < orders.length;) {
      const [what, , , , arg] = orders[i], keys = [], at = new Set();
      for (; i < orders.length && orders[i][0] === what && orders[i][4] === arg; i++) { // one brush stroke for a run of the same order
        const [, x, y, z] = orders[i]; if (!whole(x) || !whole(y) || !whole(z) || x < box.x0 || x > box.x1 || y < box.y0 || y > box.y1 || Math.abs(z - box.z) > floors || z < 0 || z > 15) throw new Error(`O script saiu da área em ${[x, y, z].map(String).join(', ').slice(0, 60)}.`);
        const k = key(x, y, z); if (!at.has(k)) { at.add(k); keys.push(k); out.keys.add(k); }
      }
      out.count[what] = (out.count[what] || 0) + keys.length;
      if (have[what] && !Object.prototype.hasOwnProperty.call(have[what], String(arg))) throw new Error(`Não há ${what === 'chao' ? 'chão' : what === 'parede' ? 'parede' : 'decoração'} com o nome ${String(arg).slice(0, 60)}.`);
      if (what === 'chao') C.paintGround(tx, keys, arg, edge, r); else if (what === 'parede') C.paintWall(tx, keys, arg, r); else if (what === 'decoracao') C.paintDoodad(tx, keys, [arg], r, 1);
      else if (what === 'porta') keys.forEach((k) => C.placeDoor(tx, k, r));
      else if (what === 'item') { if (!whole(arg) || arg < 100 || arg > 65535) throw new Error('O item precisa de um id entre 100 e 65535.'); keys.forEach((k) => C.placeThing(tx, ...unkey(k), arg)); }
      else if (what === 'limpa') C.erase(tx, keys, arg === 'tudo' ? 'all' : 'objects', edge, r);
      else if (what === 'criatura') { if (typeof arg !== 'string' || !arg || arg.length > 60) throw new Error('A criatura precisa de um nome.'); keys.forEach((k) => { const [x, y, z] = unkey(k); if (out.spawns.length >= 3000) throw new Error('O script pôs criaturas demais: até 3 mil por vez.'); if (cat.walkable(tx.get(x, y, z))) out.spawns.push({ x, y, z, r: 1, m: [[arg, 0, 0, 60, 0, 2]] }); }); }
      else throw new Error(`O script pediu algo que não existe: ${String(what).slice(0, 30)}.`);
    }
    return out;
  }
  /** the program round the script, as text: it runs in the worker, so it uses nothing of this page. post(answer) ends it */
  const INSIDE = String(function (job, post) {
    const { box: b, floors, tiles, p, seed, src } = job, M = new Map(), orders = [], lines = [], K = (x, y, z) => x + ',' + y + ',' + z;
    for (const t of tiles) M.set(K(t[0], t[1], t[2]), { chao: t[3], itens: t[4], casa: t[5], livre: !!t[6] });
    let a = seed >>> 0; const acaso = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    const spot = (x, y) => { let h = (Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(seed, 2147483647)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
    const ruido = (x, y, escala) => { const s = Math.max(1, escala || 8), u = x / s, v = y / s, i = Math.floor(u), j = Math.floor(v), e = (q) => q * q * (3 - 2 * q), fx = e(u - i), fy = e(v - j), m = (p0, p1, q) => p0 + (p1 - p0) * q; return m(m(spot(i, j), spot(i + 1, j), fx), m(spot(i, j + 1), spot(i + 1, j + 1), fx), fy); };
    const put = (what) => (x, y, arg, z) => { if (orders.length >= 200000) throw new Error('Mudanças demais: até 200 mil por vez.'); orders.push([what, Math.round(x), Math.round(y), z === undefined ? b.z : z, arg]); };
    const inside = new Set(job.keys || []), dentro = (x, y) => (inside.size ? inside.has(x + ',' + y) : x >= b.x0 && x <= b.x1 && y >= b.y0 && y <= b.y1);
    const area = { x0: b.x0, y0: b.y0, x1: b.x1, y1: b.y1, z: b.z, largura: b.x1 - b.x0 + 1, altura: b.y1 - b.y0 + 1, dentro, cada: (fn) => { for (let y = b.y0; y <= b.y1; y++) for (let x = b.x0; x <= b.x1; x++) if (dentro(x, y)) fn(x, y); } };
    const ground = put('chao'), clean = put('limpa'), mapa = { tile: (x, y, z) => M.get(K(x, y, z === undefined ? b.z : z)) || null, chao: ground, parede: put('parede'), decoracao: put('decoracao'), item: put('item'), criatura: put('criatura'), porta: (x, y, z) => put('porta')(x, y, '', z), limpa: (x, y, tudo, z) => clean(x, y, tudo ? 'tudo' : '', z) };
    const diz = (...v) => { if (lines.length < 200) lines.push(v.map((q) => (typeof q === 'object' ? JSON.stringify(q) : String(q))).join(' ').slice(0, 400)); };
    try { new Function('area', 'mapa', 'p', 'acaso', 'ruido', 'diz', '"use strict";\n' + src)(area, mapa, Object.freeze(p), acaso, ruido, diz); post({ orders, lines }); } catch (e) { post({ error: String((e && e.message) || e).slice(0, 400), lines }); }
  });
  const TEXTS = node ? require('../data/editor_scripts.json') : { examples: {}, guide: [] }, EXAMPLES = {}; let GUIDE = '';
  /** the examples and the guide, from data/editor_scripts.json */
  function texts(d) { for (const [n, l] of Object.entries(d.examples)) EXAMPLES[n] = l.join('\n') + '\n'; GUIDE = d.guide.join('\n'); }
  texts(TEXTS);
  const pure = { parse, values, snapshot, lay, INSIDE, EXAMPLES, SIDE, MAX };
  if (node) { module.exports = pure; return; }
  root.ForgeScripts = pure; const E = root.ForgeEd; if (!E || !E.ui) return;
  const U = E.ui, { $ } = E, { esc, on, panels } = U, T = E.T, V = T.script = { name: '', src: '', had: {}, lines: [] };

  // ---------------------------------------------------------------- the closed frame: opaque origin, and a policy that lets nothing be fetched
  let frame = null, wait = null;
  const PAGE = `<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; worker-src blob:"><script>
    let w = null; const stop = () => { if (w) { w.terminate(); w = null; } };
    addEventListener('message', (e) => { if (e.source !== parent) return; stop(); if (!e.data || !e.data.job) return; const n = e.data.n;
      w = new Worker(URL.createObjectURL(new Blob(['onmessage=(e)=>{(' + e.data.inside + ')(e.data,(m)=>postMessage(m));}'], { type: 'text/javascript' })));
      w.onmessage = (m) => { parent.postMessage({ n, got: m.data }, '*'); stop(); }; w.onerror = (m) => { parent.postMessage({ n, got: { error: m.message || 'O script parou.' } }, '*'); stop(); }; w.postMessage(e.data.job); });
    parent.postMessage({ ready: true }, '*');<\/script>`;
  function room() {
    if (frame) return frame.ready; frame = document.createElement('iframe'); frame.setAttribute('sandbox', 'allow-scripts'); frame.style.display = 'none'; frame.title = 'Script';
    frame.ready = new Promise((ok) => { root.addEventListener('message', (e) => { if (!frame || e.source !== frame.contentWindow || !e.data) return; if (e.data.ready) ok(); else if (wait && e.data.n === wait.n) { const w = wait; wait = null; clearTimeout(w.timer); w.ok(e.data.got || {}); } }); });
    frame.srcdoc = PAGE; document.body.appendChild(frame); return frame.ready;
  }
  let count = 0;
  async function execute(job) {
    await room(); if (wait) throw new Error('Um script já está rodando.');
    return new Promise((ok, no) => { const n = ++count; wait = { n, ok, timer: setTimeout(() => { wait = null; frame.contentWindow.postMessage({ stop: true }, '*'); no(new Error(`O script passou de ${SECONDS} segundos e foi parado.`)); }, SECONDS * 1000) }; frame.contentWindow.postMessage({ n, inside: INSIDE, job }, '*'); });
  }
  E.runScript = async (src, had) => {
    if (!E.map) throw new Error('Abra um mapa antes.'); const head = parse(src); if (head.bad.length) throw new Error(head.bad[0]); const sel = [...E.sel], z = sel.length ? unkey(sel[0])[2] : E.cam.z, keys = sel.length ? sel.filter((k) => unkey(k)[2] === z) : [];
    if (!keys.length) throw new Error('Selecione no mapa a área em que o script vai trabalhar.'); const q = C.boxOf(keys), box = { x0: q[0], y0: q[1], x1: q[3], y1: q[4], z };
    if (box.x1 - box.x0 >= SIDE || box.y1 - box.y0 >= SIDE) throw new Error(`Área grande demais: até ${SIDE} x ${SIDE}.`);
    const p = values(head.params, had), full = keys.length === (box.x1 - box.x0 + 1) * (box.y1 - box.y0 + 1), all = []; for (let f = Math.max(0, z - head.floors); f <= Math.min(15, z + head.floors); f++) all.push(key(box.x0, box.y0, f), key(box.x1, box.y1, f));
    await U.draft(head.title || V.name || 'Script', async (seed) => {
      const got = await execute({ src, p, seed, box, floors: head.floors, keys: full ? null : keys.map((k) => { const [x, y] = unkey(k); return `${x},${y}`; }), tiles: snapshot(E.world, E.cat, box, head.floors) });
      V.lines = Array.isArray(got.lines) ? got.lines.map(String) : []; says(); if (got.error) throw new Error(`O script parou: ${got.error}`);
      const ids = [...new Set((got.orders || []).filter((o) => o[0] === 'item' && whole(o[4])).map((o) => o[4]))].slice(0, 400); if (ids.length) await E.facts(ids);
      const tx = E.tx(head.title || 'Script'), made = lay(tx, got.orders, box, head.floors, E.edge, seed); if (!made.keys.size) throw new Error('O script não pediu nenhuma mudança.');
      return { tx, keys: [...made.keys], side: { add: { spawns: made.spawns } }, info: `${made.keys.size.toLocaleString('pt-BR')} tiles` };
    }, 1, async () => { await U.ready(all, 2); });
  };
  const says = () => { const el = $('sc-says'); if (el) el.innerHTML = V.lines.length ? `<pre class="mono" style="white-space:pre-wrap">${esc(V.lines.join('\n'))}</pre>` : ''; };
  const mine = () => (E.cat.raw.library && E.cat.raw.library.scripts) || {};
  function form(head) {
    const names = { chao: E.cat.grounds, parede: E.cat.walls, decoracao: E.cat.doodads }, now = values(head.params, V.had);
    return head.params.map((p) => { const id = `data-sc="${p.id}"`, v = now[p.id]; const pick = (list) => `<select class="select" ${id}>${list.map((n) => `<option value="${esc(n)}" ${n === v ? 'selected' : ''}>${esc(n || 'escolha')}</option>`).join('')}</select>`; return U.field(esc(p.label), p.kind === 'numero' ? `<input class="input" type="number" ${id} min="${p.min}" max="${p.max}" value="${esc(v)}">` : p.kind === 'escolha' ? pick(p.list) : p.kind === 'texto' ? `<input class="input" ${id} value="${esc(v)}">` : pick(['', ...Object.keys(names[p.kind]).sort()])); }).join('');
  }
  let asked = false;
  panels.scripts = () => {
    if (!asked) { asked = true; E.api('scripts').then((d) => { texts(d); if (!V.src) V.src = Object.values(EXAMPLES)[0]; if (T.panel === 'scripts') panels.scripts(); }, (e) => { asked = false; E.fail(e); }); }
    const head = parse(V.src), own = Object.keys(mine()).sort();
    $('ed-panel').innerHTML = `${U.field('Script', `<select class="select" id="sc-open"><option value="">${V.name ? esc(V.name) : 'Abrir um script'}</option>${own.length ? `<optgroup label="Meus">${own.map((n) => `<option value="m:${esc(n)}">${esc(n)}</option>`).join('')}</optgroup>` : ''}<optgroup label="Exemplos">${Object.keys(EXAMPLES).map((n) => `<option value="e:${esc(n)}">${esc(n)}</option>`).join('')}</optgroup></select>`)}
      <div id="sc-form">${form(head)}</div>${head.bad.length ? `<p class="danger">${esc(head.bad.join(' '))}</p>` : ''}
      <div class="ed-row"><button id="sc-run" class="btn btn-primary" type="button">Rodar na seleção</button><button id="sc-save" class="btn btn-secondary" type="button">Guardar</button>${own.includes(V.name) ? '<button id="sc-del" class="btn btn-ghost" type="button">Apagar</button>' : ''}<button id="sc-guide" class="btn btn-ghost" type="button">Copiar guia</button></div><div id="sc-says"></div>
      <textarea id="sc-src" class="input mono" rows="18" spellcheck="false" aria-label="Texto do script" style="width:100%;font-size:12px;white-space:pre;overflow:auto">${esc(V.src)}</textarea>
      <p class="muted">O resultado aparece como prévia e só entra no mapa quando você confirma. O script roda fechado: não vê arquivos, internet nem o resto da Forge. Sem saber programar, use "Copiar guia", cole em um assistente e diga o que quer.</p>`;
    says(); const keep = () => { $('ed-panel').querySelectorAll('[data-sc]').forEach((i) => { V.had[i.dataset.sc] = i.value; }); };
    $('ed-panel').querySelectorAll('[data-sc]').forEach((i) => { i.onchange = keep; });
    $('sc-src').onchange = (ev) => { keep(); V.src = ev.target.value; panels.scripts(); };
    $('sc-open').onchange = (ev) => { const v = ev.target.value, n = v.slice(2); if (!v) return; const src = v[0] === 'm' ? mine()[n] : EXAMPLES[n]; if (src === undefined) return; const was = v[0], clean = V.src === mine()[V.name] || Object.values(EXAMPLES).includes(V.src); if (!clean && !root.confirm('O script aberto tem mudanças não guardadas. Trocar mesmo assim?')) { panels.scripts(); return; } V.src = src; V.name = was === 'm' ? n : ''; V.had = {}; V.lines = []; panels.scripts(); };
    on('sc-run', async () => { keep(); V.src = $('sc-src').value; V.lines = []; await E.runScript(V.src, V.had); });
    on('sc-save', async () => { V.src = $('sc-src').value; const n = parse(V.src).title || V.name; if (!n) throw new Error('Dê um nome na primeira linha: // @titulo Meu script'); const l = E.cat.raw.library || (E.cat.raw.library = {}); l.scripts = Object.assign({}, l.scripts, { [n]: V.src }); await U.saveLib(); V.name = n; panels.scripts(); E.toast('Script guardado.'); });
    on('sc-del', async () => { if (!root.confirm(`Apagar o script ${V.name}?`)) return; const l = E.cat.raw.library; delete l.scripts[V.name]; await U.saveLib(); V.name = ''; panels.scripts(); });
    on('sc-guide', async () => { await root.ForgeBridge.copyText(GUIDE); });
  };
}(typeof window === 'undefined' ? globalThis : window));
