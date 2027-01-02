/* Cinders Forge map editor, the view: the open map in memory, sprites, drawing, undo and the line to the server. The tools and panels
   are in editor.js; both share window.ForgeEd. */
(() => {
  'use strict';
  const C = window.ForgeCore;
  const $ = (id) => document.getElementById(id);
  const store = {
    get(k, d) { try { const v = localStorage.getItem('forge.editor.' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem('forge.editor.' + k, JSON.stringify(v)); } catch (e) { /* private window */ } },
  };
  const VIEW = { grid: false, lower: true, shade: true, items: false, ids: true, zones: true, houses: true, spawns: true, light: false, walk: false, anim: true, notes: true, mechs: true, hidden: false,
    card: true, flash: true, wind: false, quality: 'alta' };
  const E = {
    C, $, store, cat: null, world: new C.World(), map: null, cam: { x: 512, y: 512, z: 7, tile: 32 }, back: [], view: Object.assign({}, VIEW, store.get('view', {})), edge: Object.assign({ auto: true, mode: 'both',
      replaceManual: true, vary: true, onPaste: false }, store.get('edge', {})), sel: new Set(), mask: null, locks: store.get('locks', []), mechs: [], marks: [], ghost: null, hover: null, spawns: [], houses: [], towns: [], waypoints: [], notes: [],
    undo: [], redo: [], pending: new Map(), aside: new Map(), edits: 0, sideDirty: new Set(), sprites: new Map(), wanted: new Set(), asked: new Set(), loading: new Map(), mini: new Map(), play: null, flashes: [], dirty: true, saved: true, looks: new Map(), draft: null, hits: [],
  };
  window.ForgeEd = E;
  const B = () => window.ForgeBridge;
  E.api = async (path, body) => (await B().api('/api/editor/' + path, body === undefined ? {} : { method: 'POST', body })).data;
  E.toast = (m, bad) => B().toast(m, bad);
  E.esc = (s) => B().esc(s);
  E.fail = (e) => E.toast(e.message || String(e), true);
  E.redraw = () => { E.dirty = true; };

  // ---------------------------------------------------------------- the map
  E.reset = (state) => {
    E.map = state; E.world = new C.World(); E.loading.clear(); E.mini.clear(); E.undo = []; E.redo = []; E.pending.clear(); E.aside.clear(); E.sideDirty.clear(); E.sel = new Set(); E.mask = null; E.ghost = null; E.draft = null; E.play = null; E.hits = [];
    E.spawns = state.spawns; E.houses = state.houses; E.towns = state.towns; E.waypoints = state.waypoints; E.notes = state.notes; E.mechs = state.mechs || []; E.saved = !state.dirty;
    [E.cam.x, E.cam.y, E.cam.z] = state.start;
    E.redraw();
  };
  const CK = (cx, cy, z) => C.key(cx, cy, z);
  async function fetchChunks(list) {
    const need = list.filter(([x, y, z]) => x >= 0 && y >= 0 && x < 2048 && y < 2048 && !E.world.chunks.has(CK(x, y, z)) && !E.loading.has(CK(x, y, z)));
    const world = E.world;
    for (let i = 0; i < need.length; i += 200) {
      const part = need.slice(i, i + 200), job = E.api('chunks', { chunks: part }).then((d) => {
        if (world !== E.world) return;
        for (const [cx, cy, z, rows] of d.chunks) { E.world.load(cx, cy, z, rows); E.loading.delete(CK(cx, cy, z)); }
        E.redraw();
      });
      for (const [x, y, z] of part) E.loading.set(CK(x, y, z), job);
      job.catch((e) => { for (const [x, y, z] of part) E.loading.delete(CK(x, y, z)); E.fail(e); });
    }
    await Promise.all(list.map(([x, y, z]) => E.loading.get(CK(x, y, z))).filter(Boolean));
  }
  /** loads the map round a box before something works on it */
  E.ensure = (x0, y0, x1, y1, z0, z1, pad) => {
    const m = pad === undefined ? 10 : pad, list = [];
    for (let z = Math.max(0, z0); z <= Math.min(15, z1); z++) for (let y = Math.max(0, y0 - m) >> 5; y <= (y1 + m) >> 5; y++) for (let x = Math.max(0, x0 - m) >> 5; x <= (x1 + m) >> 5; x++) list.push([x, y, z]);
    return fetchChunks(list);
  };
  E.ensureKeys = (keys, pad) => { const b = C.boxOf(keys); return b ? E.ensure(b[0], b[1], b[3], b[4], b[2], b[5], pad) : Promise.resolve(); };

  // ---------------------------------------------------------------- edits
  E.locked = (x, y, z) => E.locks.some((l) => l.map === E.map.open && l.z === z && x >= l.x0 && x <= l.x1 && y >= l.y0 && y <= l.y1);
  E.allow = (x, y, z) => E.world.has(x, y, z) && !(E.mask && !E.mask.has(C.key(x, y, z))) && !(E.locks.length && E.locked(x, y, z));
  E.tx = (label) => new C.Tx(E.world, E.cat, label, E.allow);
  const SIDE = ['spawns', 'houses', 'towns', 'waypoints'];
  /** takes an edit in: `side` holds new lists of spawns, houses, towns or waypoints; `join` adds it to the last entry (one stroke) */
  E.commit = (tx, side, join) => {
    const ch = tx ? tx.commit() : [], s = {};
    for (const k of SIDE) if (side && side[k] && side[k] !== E[k]) { s[k] = [E[k], side[k]]; E[k] = side[k]; sideChanged(k); }
    if (tx && tx.refused) E.refused = (E.refused || 0) + tx.refused;
    if (!ch.length && !Object.keys(s).length) return 0;
    const last = E.undo[E.undo.length - 1];
    if (join && last && last.join === join) {
      for (const c of ch) { const k = C.key(c[0], c[1], c[2]), old = last.at.get(k); if (old) old[4] = c[4]; else { last.ch.push(c); last.at.set(k, c); } }
      for (const k of Object.keys(s)) last.side[k] = [last.side[k] ? last.side[k][0] : s[k][0], s[k][1]];
    } else {
      E.undo.push({ label: (tx && tx.label) || (side && side.label) || 'edição', ch, side: s, join, at: join ? new Map(ch.map((c) => [C.key(c[0], c[1], c[2]), c])) : null, when: Date.now() });
      if (E.undo.length > 300) E.undo.shift();
    }
    E.redo = [];
    show(ch, join ? 'stroke' : '', side && side.fx);
    touched(ch);
    return ch.length;
  };
  /** the arrival of an edit: the wave of editor_fx.js, or the plain glow when the effects are off */
  function show(ch, kind, o) {
    if (!ch.length) return;
    if (E.view.flash && window.ForgeFx && window.ForgeFx.start(ch, Object.assign({ kind }, o))) return;
    if (E.view.flash && kind !== 'stroke' && ch.length < 6000) E.flashes.push({ at: performance.now(), pts: ch.map((c) => [c[0], c[1], c[2]]) });
  }
  function touched(ch) {
    for (const c of ch) { const at = C.key(c[0], c[1], c[2]); E.pending.set(at, c[4]); E.aside.delete(at); const ck = CK(c[0] >> 8, c[1] >> 8, c[2]), m = E.mini.get(ck); if (m && m.data) paintMini(m, c[0], c[1], c[4]); else if (m && !m.asked) E.mini.delete(ck); }
    changed(); E.redraw(); later();
    if (E.onChange) E.onChange();
  }
  /** counts the edits, so a save knows whether the map changed while it was being written */
  function changed() { E.saved = false; E.edits++; }
  function sideChanged(k) { E.sideDirty.add(k); E.aside.delete(k); }
  // what reads the map from the server before it writes runs one after the other
  let line = Promise.resolve();
  E.inTurn = (fn) => { const p = line.then(fn).catch(E.fail); line = p; return p; };
  /** loads the parts of the map these changes touch, and only them */
  const loadOf = (ch) => { const m = new Map(); for (const [x, y, z] of ch) m.set(CK(x >> 5, y >> 5, z), [x >> 5, y >> 5, z]); return fetchChunks([...m.values()]); };
  async function step(name, back) {
    const u = E[name][E[name].length - 1], world = E.world;
    if (!u) { E.toast(back ? 'Nada para desfazer.' : 'Nada para refazer.'); return; }
    if (u.op) {
      await E.flush(); const d = await E.api('undo', { op: u.op }); if (d.spawns) E.spawns = d.spawns; if (d.houses) E.houses = d.houses; E.reload();
    } else {
      // a floor or place that is not loaded would be written empty round the changed tiles; when it cannot be read the entry stays
      try { await loadOf(u.ch); } catch (e) { return; }
      if (E.world !== world || E[name][E[name].length - 1] !== u) return;
      const ch = u.ch.map(([x, y, z, a, b]) => [x, y, z, b, back ? a : b]);
      for (const [x, y, z, , t] of ch) E.world.set(x, y, z, t);
      for (const [k, v] of Object.entries(u.side)) { E[k] = back ? v[0] : v[1]; sideChanged(k); }
      show(ch, back ? 'undo' : '');
      touched(ch);
    }
    u.join = null;
    E[name] = E[name].filter((q) => q !== u); E[back ? 'redo' : 'undo'].push(u);
    if (E.onChange) E.onChange();
  }
  E.doUndo = () => E.inTurn(() => step('undo', true));
  E.doRedo = () => E.inTurn(() => step('redo', false));
  /** the server changed the map by itself: drop what is loaded and read it again */
  E.reload = () => { E.world = new C.World(); E.loading.clear(); E.mini.clear(); changed(); E.redraw(); };
  E.bulkDone = (res) => { if (res.spawns) E.spawns = res.spawns; if (res.houses) E.houses = res.houses; E.undo.push({ label: res.label, op: res.op, side: {}, ch: [], when: Date.now() }); E.redo = []; E.reload(); if (E.onChange) E.onChange(); };

  /** lists the server already took in (an XML file): one step of the undo, nothing to send now */
  E.tookIn = (label, lists) => {
    const s = {}; for (const [k, v] of Object.entries(lists)) { s[k] = [E[k], v]; E[k] = v; E.sideDirty.delete(k); E.aside.delete(k); }
    E.undo.push({ label, ch: [], side: s, join: null, at: null, when: Date.now() }); E.redo = []; changed(); E.redraw(); if (E.onChange) E.onChange();
  };

  let timer = null, sending = null;
  function later() { clearTimeout(timer); timer = setTimeout(() => E.flush().catch(() => {}), 500); }
  E.flush = async () => {
    clearTimeout(timer);
    while (sending) await sending.catch(() => {});
    if (!E.pending.size && !E.sideDirty.size) return;
    const work = async () => {
      while (E.pending.size || E.sideDirty.size) {
        const part = [...E.pending].slice(0, 20000), sides = [...E.sideDirty], body = { open: E.map.open, tiles: part.map(([k, t]) => { const p = C.unkey(k); return t ? [...p, ...t] : p; }) };
        for (const k of sides) body[k] = E[k];
        for (const [k] of part) E.pending.delete(k);
        E.sideDirty.clear();
        try { setAside((await E.api('apply', body)).bad || [], new Map(part)); } catch (e) { for (const [k, t] of part) if (!E.pending.has(k)) E.pending.set(k, t); sides.forEach((k) => E.sideDirty.add(k)); E.fail(e); throw e; }
      }
    };
    sending = work();
    try { await sending; } finally { sending = null; }
  };
  const SAID = { spawns: 'Os spawns', houses: 'As casas', towns: 'As cidades', waypoints: 'Os waypoints' };
  /** what the server refused waits here, out of the next sends, until it is changed or undone */
  function setAside(bad, sent) {
    const says = [];
    for (const b of bad) { const k = b.side || C.key(...b.at); if (b.side ? E.sideDirty.has(k) : E.pending.has(k)) continue; E.aside.set(k, b.side ? E[k] : sent.get(k)); says.push(`${b.side ? SAID[k] : 'O tile ' + b.at.join(', ')}: ${b.why}`); }
    if (says.length) E.toast(`Não entrou no mapa. ${says.slice(0, 3).join('. ')}. Corrija ou desfaça.`, true);
  }
  E.save = async (label) => { await E.flush(); const n = E.edits, r = await E.api('save', { label: label || '' }); E.saved = n === E.edits && !E.pending.size && !E.sideDirty.size && !E.aside.size; if (E.onChange) E.onChange(); return r; };

  // ---------------------------------------------------------------- sprites
  let sheetBusy = false;
  function want(id) { if (!E.asked.has(id)) { E.asked.add(id); E.wanted.add(id); } }
  E.want = want;
  async function loadSheets() {
    if (sheetBusy || !E.wanted.size || !E.cat) return;
    sheetBusy = true;
    const ids = [...E.wanted].slice(0, 220);
    ids.forEach((i) => E.wanted.delete(i));
    try {
      const d = await E.api('items', { ids });
      let bmp = null;
      if (d.png) bmp = await createImageBitmap(await (await fetch('data:image/png;base64,' + d.png)).blob());
      for (const [id, m] of Object.entries(d.meta)) { E.cat.learn(Number(id), m); E.sprites.set(Number(id), { m, bmp: m.w ? bmp : null }); }
      E.redraw();
      if (E.onSprites) E.onSprites();
    } catch (e) { E.fail(e); }
    sheetBusy = false;
  }
  /** facts of items before a rule needs them (what blocks, what is ground) */
  E.facts = async (ids) => { ids.forEach(want); while (ids.some((i) => !E.sprites.has(i))) { if (!sheetBusy) { if (!E.wanted.size) break; await loadSheets(); } else await new Promise((r) => setTimeout(r, 30)); } };
  /** the address of a look's picture; a missing colour (-1) reads as 0 */
  E.lookUrl = (l) => { const [a, b, c, d, e, f] = [0, 1, 2, 3, 4, 5].map((i) => Math.max(0, Number(l[i]) || 0)); return `/api/sprite/outfit?look=${a}&dir=s&head=${b}&body=${c}&legs=${d}&feet=${e}&addons=${f}`; };
  E.look = (l) => {
    const k = l.join('.');
    if (!E.looks.has(k)) {
      const img = new Image();
      img.onload = () => { img.ok = true; E.redraw(); };
      img.src = E.lookUrl(l);
      E.looks.set(k, img);
    }
    return E.looks.get(k);
  };

  // ---------------------------------------------------------------- colours and the small map
  const col8 = (c) => [Math.floor(c / 36) * 51, (Math.floor(c / 6) % 6) * 51, (c % 6) * 51];
  E.colour = (c) => (c ? `rgb(${col8(c).join()})` : '#000');
  const tileColour = (t) => { let c = 0; if (t) for (const i of t[2]) c = E.cat.fact(C.idOf(i)).c || c; return c || (t && t[2].length ? 1 : 0); };
  E.tileRgb = (t) => { const c = tileColour(t); return c ? (c === 1 ? [70, 60, 52] : col8(c)) : null; };
  function paintMini(m, x, y, t) { const i = ((y & 255) * 256 + (x & 255)) * 4, c = tileColour(t), [r, g, b] = c === 1 ? [70, 60, 52] : col8(c); m.data.data.set([r, g, b, c ? 255 : 0], i); m.stale = true; }
  E.miniArea = (ax, ay, z) => {
    if (ax < 0 || ay < 0 || ax > 255 || ay > 255) return null;
    const k = CK(ax, ay, z);
    let m = E.mini.get(k);
    if (!m) {
      const f = E.map.floors[z];
      E.mini.set(k, m = { cv: null, data: null });
      const touchedHere = E.undo.length || (f && ax * 256 <= f[2] && ay * 256 <= f[3] && ax * 256 + 255 >= f[0] && ay * 256 + 255 >= f[1]);
      m.asked = !!touchedHere; if (touchedHere) fetch(`/api/editor/minimap?ax=${ax}&ay=${ay}&z=${z}`).then((r) => r.arrayBuffer()).then((b) => {
        const raw = new Uint8Array(b), cv = document.createElement('canvas'); cv.width = cv.height = 256;
        const g = cv.getContext('2d'), d = g.createImageData(256, 256);
        for (let i = 0; i < 65536; i++) if (raw[i]) { const [r, gg, bb] = raw[i] === 1 ? [70, 60, 52] : col8(raw[i]); d.data.set([r, gg, bb, 255], i * 4); }
        m.cv = cv; m.data = d; for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) { const t = E.world.get(ax * 256 + x, ay * 256 + y, z); if (t) paintMini(m, x, y, t); } // edits newer than the answer
        g.putImageData(d, 0, 0); m.stale = false; E.redraw();
      });
    }
    if (m.stale) { m.cv.getContext('2d').putImageData(m.data, 0, 0); m.stale = false; }
    return m.cv;
  };
  E.drawMini = (g, w, h, cx, cy, z, scale) => {
    g.imageSmoothingEnabled = false; g.fillStyle = '#0a0807'; g.fillRect(0, 0, w, h);
    const x0 = cx - w / 2 / scale, y0 = cy - h / 2 / scale;
    for (let ay = Math.floor(y0) >> 8; ay <= Math.floor(y0 + h / scale) >> 8; ay++) for (let ax = Math.floor(x0) >> 8; ax <= Math.floor(x0 + w / scale) >> 8; ax++) { const cv = E.miniArea(ax, ay, z); if (cv) g.drawImage(cv, (ax * 256 - x0) * scale, (ay * 256 - y0) * scale, 256 * scale, 256 * scale); }
    return [x0, y0];
  };

  /** a draft seen from far: one small picture of its tiles */
  function ghostMini(g, z, s) {
    const gh = E.ghost; if (!gh || !gh.tx || !gh.all) return;
    if (!gh.mini || gh.mini.z !== z) {
      const pts = gh.all.map(C.unkey).filter((p) => p[2] === z); if (!pts.length) return;
      let x0 = 1e9, y0 = 1e9, x1 = 0, y1 = 0; for (const [x, y] of pts) { if (x < x0) x0 = x; if (y < y0) y0 = y; if (x > x1) x1 = x; if (y > y1) y1 = y; }
      const cv = document.createElement('canvas'); cv.width = x1 - x0 + 1; cv.height = y1 - y0 + 1; const c = cv.getContext('2d'), d = c.createImageData(cv.width, cv.height);
      for (const [x, y] of pts) { const v = tileColour(gh.tx.get(x, y, z)); if (v) d.data.set([...(v === 1 ? [70, 60, 52] : col8(v)), 255], ((y - y0) * cv.width + x - x0) * 4); }
      c.putImageData(d, 0, 0); gh.mini = { cv, x0, y0, z };
    }
    const [X, Y] = E.screen(gh.mini.x0, gh.mini.y0); g.drawImage(gh.mini.cv, X, Y, gh.mini.cv.width * s, gh.mini.cv.height * s);
  }

  // ---------------------------------------------------------------- drawing
  const get = (x, y, z) => (E.ghost && E.ghost.tx ? E.ghost.tx.get(x, y, z) : E.world.get(x, y, z));
  E.at = get;
  function drawItem(g, it, X, Y, x, y, z, s, lift, now, hook) {
    const id = C.idOf(it), sp = E.sprites.get(id);
    if (!sp) { want(id); return 0; }
    const m = sp.m;
    if (!sp.bmp) { if (m.o !== 1) { g.fillStyle = m.c ? E.colour(m.c) : '#3a332d'; const q = m.o === 0 ? 0 : s * 0.22; g.fillRect(X + q, Y + q, s - 2 * q, s - 2 * q); } return 0; }
    const [px, py, pz] = m.p, k = s / 32;
    let ax = x % px, ay = y % py;
    if (m.st && px >= 4 && py >= 2) { const n = typeof it === 'object' ? it.n || 1 : 1, i = n < 2 ? 0 : n < 3 ? 1 : n < 4 ? 2 : n < 5 ? 3 : n < 10 ? 4 : n < 25 ? 5 : n < 50 ? 6 : 7; ax = i % 4; ay = i >> 2; } else if (m.hg && px >= 3) { ax = hook === 's' ? 1 : hook === 'e' ? 2 : 0; ay = 0; }
    const ph = m.f > 1 && E.view.anim ? Math.floor(now / (m.ms || 150)) % m.f : 0;
    if (m.f > 1) E.moving = true;
    const n = ((ph * pz + (z % pz)) * py + ay) * px + ax, w = m.w * 32, h = m.h * 32, d = m.d || [0, 0];
    let dx = X - (w - 32 + d[0] + lift) * k;
    const dy = Y - (h - 32 + d[1] + lift) * k;
    const blow = E.view.wind && m.o === 5 && E.windOf ? E.windOf(typeof it === 'object' ? it.id : it, m) : 0; if (blow) { dx += Math.sin(now / 700 + x * 0.9 + y * 0.6) * k * 1.5 * blow; E.moving = true; }
    g.drawImage(sp.bmp, m.x + (n % m.cols) * w, m.y + Math.floor(n / m.cols) * h, w, h, Math.round(dx), Math.round(dy), Math.ceil(w * k), Math.ceil(h * k));
    return m.e || 0;
  }
  const ORDER = [0, 1, 2, 5, 3];
  function drawTile(g, t, X, Y, x, y, z, s, now) {
    let lift = 0, hook = null;
    for (const it of t[2]) { const f = E.cat.fact(C.idOf(it)); if (f.hk) hook = f.hk; }
    for (const o of ORDER) for (const it of t[2]) if (E.cat.fact(C.idOf(it)).o === o) lift = Math.min(24, lift + drawItem(g, it, X, Y, x, y, z, s, o === 3 ? 0 : lift, now, hook));
  }
  /** a tile while it arrives: what was there, then the ground, the walls growing from their foot, and the loose things on their way in */
  function drawArriving(g, st, t, X, Y, x, y, z, s, now) {
    const old = st.old && st.old[2].length ? st.old : null, fresh = t && t[2].length, part = Math.min(1, st.ground);
    if (st.ground < 0) { if (old) drawTile(g, old, X, Y, x, y, z, s, now); return; }
    if (old && part < 1) { g.globalAlpha = fresh ? 1 : 1 - part; drawTile(g, old, X, Y, x, y, z, s, now); g.globalAlpha = 1; }
    if (!fresh) return;
    const flat = [], edge = [], high = [], late = []; let hook = null;
    for (const i of t[2]) { const f = E.cat.fact(C.idOf(i)); if (f.hk) hook = f.hk; (f.o === 0 || f.o === 1 ? flat : E.cat.borderIds.has(C.idOf(i)) ? edge : E.cat.wallOf.has(C.idOf(i)) ? high : late).push([f.o, i]); }
    const put = (list) => { let lift = 0; for (const o of ORDER) for (const [q, i] of list) if (q === o) lift = Math.min(24, lift + drawItem(g, i, X, Y, x, y, z, s, o === 3 ? 0 : lift, now, hook)); };
    /** the pieces at a pose, standing on the foot of the tile */
    const pose = (list, dx, dy, w, h, alpha, turn) => { g.save(); g.globalAlpha = alpha; g.translate(X + s / 2 + dx * s, Y + s + dy * s); if (turn) g.rotate(turn); g.scale(w, h); g.translate(-X - s / 2, -Y - s); put(list); g.restore(); };
    // a raised ground is drawn up and to the left of its own place: until the edge beside it stands, the same rock fills that place
    if (!st.fade && st.thing < 1) for (const [q, i] of flat) { const sp = E.sprites.get(C.idOf(i)), d = sp && sp.m.d; if (q === 0 && d && (d[0] || d[1])) { g.globalAlpha = part; drawItem(g, i, X + (d[0] * s) / 32, Y + (d[1] * s) / 32, x, y, z, s, 0, now, hook); g.globalAlpha = 1; } }
    if (part >= 1 || st.fade) { g.globalAlpha = st.fade ? part : 1; put(flat); g.globalAlpha = 1; } else { const q = part - 1, e = 1 + 2.1 * q * q * q + 1.1 * q * q, k = 0.55 + 0.45 * e; g.save(); g.globalAlpha = Math.min(1, part * 2.4); g.translate(X + s / 2, Y + s / 2 + 0.22 * (1 - e) * s); g.scale(k, k); g.translate(-X - s / 2, -Y - s / 2); put(flat); g.restore(); }
    if (edge.length) { const q = Math.min(1, Math.max(0, (st.ground - 0.3) / 0.9)) - 1, e = 1 + q * q * q; if (e >= 1) put(edge); else if (e > 0) pose(edge, 0, 0, 1, 0.3 + 0.7 * e, Math.min(1, e * 1.6), 0); }
    if (high.length && st.wall > 0) { if (st.wall >= 1) put(high); else { const q = st.wall - 1, e = 1 + 2.5 * q * q * q + 1.5 * q * q; pose(high, 0, 0, 0.9 + 0.1 * e, Math.max(0.03, e), Math.min(1, st.wall * 4), 0); } }
    if (late.length && st.thing > 0) {
      const [dx, dy, w, h, alpha, turn, shade] = st.move(st.thing, st.luck);
      if (shade > 0.02) window.ForgeFx.shade(g, X, Y, s, shade * alpha);
      if (st.trail && st.thing < 1) for (const [d, a] of [[0.16, 0.12], [0.08, 0.26]]) if (st.thing > d) { const m = st.move(st.thing - d, st.luck); pose(late, m[0], m[1], m[2], m[3], a * m[4], m[5]); }
      pose(late, dx, dy, w, h, alpha, turn);
    }
    g.globalAlpha = 1;
  }
  E.drawItem = drawItem; E.drawTile = drawTile;
  /** a piece of the open map on another canvas (the stage of a cutscene): w x h tiles from x0, y0 */
  E.piece = (g, x0, y0, z, w, h, s, now) => {
    if (!E.map || !E.cat) return; const floors = [], list = []; for (let f = Math.min(15, z <= 7 ? 7 : z + 2); f >= z; f--) floors.push(f);
    for (const f of floors) for (let cy = y0 >> 5; cy <= (y0 + h + 4) >> 5; cy++) for (let cx = x0 >> 5; cx <= (x0 + w + 4) >> 5; cx++) list.push([cx, cy, f]);
    fetchChunks(list).catch(() => {});
    for (const f of floors) for (let y = y0 - f + z; y < y0 + h + 3; y++) for (let x = x0 - f + z; x < x0 + w + 3; x++) { const t = get(x, y, f); if (t && t[2].length) drawTile(g, t, (x - x0 + f - z) * s, (y - y0 + f - z) * s, x, y, f, s, now); }
  };
  E.screen = (x, y) => { const s = E.cam.tile, c = E.canvas; return [Math.round((x - E.cam.x) * s + c.w / 2), Math.round((y - E.cam.y) * s + c.h / 2)]; };
  E.tileAt = (mx, my) => { const s = E.cam.tile, c = E.canvas; return [Math.floor((mx - Math.round(c.w / 2)) / s + E.cam.x), Math.floor((my - Math.round(c.h / 2)) / s + E.cam.y)]; };
  function visible(pad) { const s = E.cam.tile, c = E.canvas, a = E.tileAt(0, 0), b = E.tileAt(c.w, c.h); return [Math.max(0, a[0] - 1), Math.max(0, a[1] - 1), Math.min(65535, b[0] + (s < 10 ? 0 : pad)), Math.min(65535, b[1] + (s < 10 ? 0 : pad))]; }
  E.visible = visible;

  function draw(now) {
    const cv = E.canvas;
    if (!cv || !cv.w || !E.map || !E.cat) return;
    const g = cv.getContext('2d'), s = E.cam.tile, z = E.cam.z, [x0, y0, x1, y1] = visible(4);
    g.setTransform(cv.dpr, 0, 0, cv.dpr, 0, 0); g.imageSmoothingEnabled = false;
    g.fillStyle = '#080605'; g.fillRect(0, 0, cv.w, cv.h);
    E.moving = false; E.fast = false;
    const tiny = s < 10, small = tiny || !!E.view.flat, fx = window.ForgeFx, waves = fx && fx.busy(), jolt = waves ? fx.shake(now) : null;
    if (jolt) g.translate(...jolt);
    if (small) { E.drawMini(g, cv.w, cv.h, E.cam.x, E.cam.y, z, s); ghostMini(g, z, s); }
    else {
      const floors = [];
      if (E.view.lower) for (let f = Math.min(15, z <= 7 ? 7 : z + 2); f > z; f--) floors.push(f);
      floors.push(z);
      const list = [];
      for (const f of floors) for (let cy = y0 >> 5; cy <= y1 >> 5; cy++) for (let cx = x0 >> 5; cx <= x1 >> 5; cx++) list.push([cx, cy, f]);
      if (E.T && E.T.tool === 'mountain' && z > 0) for (const [cx, cy, f] of list.slice()) if (f === z) list.push([cx, cy, z - 1]); // its top goes one floor up
      fetchChunks(list);
      for (const f of floors) {
        const off = f - z;
        if (off === 0 && E.view.lower && E.view.shade && floors.length > 1) { g.fillStyle = 'rgba(8,6,5,.5)'; g.fillRect(0, 0, cv.w, cv.h); }
        for (let y = y0 - off; y <= y1; y++) for (let x = x0 - off; x <= x1; x++) {
          const t = get(x, y, f), st = waves ? fx.tile(x, y, f, now) : null;
          if (!st && (!t || !t[2].length)) continue;
          const [X, Y] = E.screen(x + off, y + off);
          if (st) { drawArriving(g, st, t, X, Y, x, y, f, s, now); continue; }
          drawTile(g, t, X, Y, x, y, f, s, now);
        }
      }
    }
    overlay(g, x0, y0, x1, y1, s, z, tiny, now);
    if (fx) { try { if (fx.draw(g, s, z, now)) E.moving = E.fast = true; } catch (e) { fx.clear(); console.error(e); g.setTransform(cv.dpr, 0, 0, cv.dpr, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; E.redraw(); } } // a broken effect never freezes the map
    if (E.veil && fx) { fx.veil(g, s, z, now, E.veil); E.moving = E.fast = true; if (E.veil.gone && now - E.veil.gone > 260) E.veil = null; }
    if (E.stage && E.stage(g, s, z, now, box)) E.moving = E.fast = true;
  }
  function box(g, x, y, s, fill, stroke) { const [X, Y] = E.screen(x, y); if (fill) { g.fillStyle = fill; g.fillRect(X, Y, s, s); } if (stroke) { g.strokeStyle = stroke; g.strokeRect(X + 0.5, Y + 0.5, s - 1, s - 1); } }
  function edgeOf(g, set, x, y, z, s, colour, wide) {
    const [X, Y] = E.screen(x, y);
    g.strokeStyle = colour; g.lineWidth = wide || 1; g.beginPath();
    if (!set.has(C.key(x, y - 1, z))) { g.moveTo(X, Y + 0.5); g.lineTo(X + s, Y + 0.5); }
    if (!set.has(C.key(x, y + 1, z))) { g.moveTo(X, Y + s - 0.5); g.lineTo(X + s, Y + s - 0.5); }
    if (!set.has(C.key(x - 1, y, z))) { g.moveTo(X + 0.5, Y); g.lineTo(X + 0.5, Y + s); }
    if (!set.has(C.key(x + 1, y, z))) { g.moveTo(X + s - 0.5, Y); g.lineTo(X + s - 0.5, Y + s); }
    g.stroke(); g.lineWidth = 1;
  }
  function overlay(g, x0, y0, x1, y1, s, z, small, now) {
    const v = E.view, hue = (n) => (n * 47) % 360;
    g.font = `${Math.max(9, Math.min(12, s * 0.32))}px ui-monospace, monospace`; g.textBaseline = 'top';
    if (!small && (v.zones || v.houses || v.walk || v.items || v.ids || v.hidden)) for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      const t = get(x, y, z);
      if (!t) continue;
      if (window.ForgeFx) { const f = window.ForgeFx.guest(x, y, z, now); if (f !== null && f < 0) continue; } // marks come with their tile
      if (v.zones && t[0]) box(g, x, y, s, t[0] & 1 ? 'rgba(70,190,110,.22)' : t[0] & 4 ? 'rgba(90,150,230,.22)' : t[0] & 16 ? 'rgba(220,80,70,.24)' : 'rgba(220,190,80,.22)');
      if (v.houses && t[1]) box(g, x, y, s, `hsla(${hue(t[1])},70%,55%,.26)`);
      if (v.walk) box(g, x, y, s, E.cat.walkable(t, true) ? 'rgba(80,200,120,.25)' : 'rgba(210,70,60,.3)');
      if (v.items && t[2].some((i) => E.cat.fact(C.idOf(i)).o > 2)) box(g, x, y, s, null, 'rgba(214,162,74,.8)');
      if (v.hidden && t[2].some((i) => E.cat.fact(C.idOf(i)).nv)) box(g, x, y, s, 'rgba(230,220,60,.3)', '#e6dc3c');
      if (v.ids && s >= 20) { const it = t[2].find((i) => typeof i === 'object' && (i.a || i.u || i.to)); if (it) { const [X, Y] = E.screen(x, y), txt = it.a ? 'A' + it.a : it.u ? 'U' + it.u : '→'; g.fillStyle = 'rgba(10,8,7,.75)'; g.fillRect(X, Y, g.measureText(txt).width + 4, 13); g.fillStyle = it.a ? '#e0b04a' : it.u ? '#8fc2ff' : '#d59bff'; g.fillText(txt, X + 2, Y + 1); } }
    }
    if (v.grid && s >= 8) { g.strokeStyle = 'rgba(236,228,216,.13)'; g.beginPath(); for (let x = x0; x <= x1; x++) { const X = E.screen(x, 0)[0] + 0.5; g.moveTo(X, 0); g.lineTo(X, E.canvas.h); } for (let y = y0; y <= y1; y++) { const Y = E.screen(0, y)[1] + 0.5; g.moveTo(0, Y); g.lineTo(E.canvas.w, Y); } g.stroke(); }
    if (v.light && !small) lights(g, x0, y0, x1, y1, s, z);
    if (v.spawns) for (const q of E.spawns.concat((E.ghost && E.ghost.spawns) || [])) {
      if (q.z !== z || q.x + q.r < x0 || q.x - q.r > x1 || q.y + q.r < y0 || q.y - q.r > y1) continue;
      const [X, Y] = E.screen(q.x - q.r, q.y - q.r);
      const own = window.ForgeFx ? window.ForgeFx.guest(q.x, q.y, z, now) : null;
      if (s >= 6 && (own === null || own > 0)) { g.strokeStyle = 'rgba(224,87,79,.55)'; g.setLineDash([4, 4]); g.strokeRect(X + 0.5, Y + 0.5, (2 * q.r + 1) * s, (2 * q.r + 1) * s); g.setLineDash([]); }
      for (const [name, a, b] of q.m) {
        const came = window.ForgeFx ? window.ForgeFx.guest(q.x + a, q.y + b, z, now) : null; if (came !== null && came <= 0) continue; // it comes after its tile
        const [PX, PY] = E.screen(q.x + a, q.y + b), grow = came !== null && came < 1 ? 1 + 2.7 * (came - 1) ** 3 + 1.7 * (came - 1) ** 2 : 1, look = E.lookOf && E.lookOf(name), img = look && s >= 14 ? E.look(look) : null;
        if (img && img.ok) { const w = (img.naturalWidth * s) / 32, h = (img.naturalHeight * s) / 32; if (grow === 1) g.drawImage(img, PX + s - w, PY + s - h, w, h); else { g.globalAlpha = Math.min(1, came * 3); g.drawImage(img, PX + s - w * (0.5 + 0.5 * grow), PY + s - h * grow, w * grow, h * grow); g.globalAlpha = 1; } } else { g.fillStyle = '#e0574f'; g.beginPath(); g.arc(PX + s / 2, PY + s / 2, Math.max(1.5, s * 0.22), 0, 7); g.fill(); }
        if (s >= 40) { g.fillStyle = '#7fe08c'; g.textAlign = 'center'; g.fillText(name, PX + s / 2, PY - 12); g.textAlign = 'left'; }
      }
    }
    for (const [list, tag, colour] of [[E.towns, 'Templo: ', '#ffd27a'], [E.waypoints, '', '#9ad7ff']]) for (const t of list) if (t.pos[2] === z) { const f = window.ForgeFx ? window.ForgeFx.guest(...t.pos, now) : null; if (f !== null && f < 0) continue; const [X, Y] = E.screen(t.pos[0], t.pos[1]); g.strokeStyle = colour; g.strokeRect(X + 0.5, Y + 0.5, s, s); g.fillStyle = colour; g.fillText(tag + t.name, X + s + 3, Y); }
    if (v.notes) for (const n of E.notes) if (n.area && n.area[4] === z && n.status !== 'fechado') {
      const [X, Y] = E.screen(n.area[0], n.area[1]), w = (n.area[2] - n.area[0] + 1) * s, h = (n.area[3] - n.area[1] + 1) * s;
      g.strokeStyle = n.colour || '#d6a24a'; g.setLineDash([6, 4]); g.strokeRect(X + 0.5, Y + 0.5, w, h); g.setLineDash([]); g.fillStyle = 'rgba(14,12,10,.8)'; const txt = n.title.slice(0, 40); g.fillRect(X, Y - 15, g.measureText(txt).width + 8, 15); g.fillStyle = n.colour || '#d6a24a'; g.fillText(txt, X + 4, Y - 13);
    }
    for (const f of E.marks) f(g, x0, y0, x1, y1, s, z, box);
    for (const l of E.locks) if (l.map === E.map.open && l.z === z) { const [X, Y] = E.screen(l.x0, l.y0); g.strokeStyle = '#ff7a6e'; g.strokeRect(X + 0.5, Y + 0.5, (l.x1 - l.x0 + 1) * s, (l.y1 - l.y0 + 1) * s); g.fillStyle = '#ff7a6e'; g.fillText('trancado', X + 3, Y + 2); }
    if (E.mask) for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) { const k = C.key(x, y, z); if (!E.mask.has(k)) box(g, x, y, s, 'rgba(8,6,5,.45)'); }
    const shown = (set, fill, colour) => { if (set.size > 60000 && small) return; for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (set.has(C.key(x, y, z))) { if (fill) box(g, x, y, s, fill); edgeOf(g, set, x, y, z, s, colour, 2); } };
    if (E.sel.size) shown(E.sel, 'rgba(120,180,255,.18)', '#8fc2ff');
    if (E.ghost && E.ghost.pic && E.ghost.pic.z === z) { const q = E.ghost.pic, [X, Y] = E.screen(q.x, q.y); if (q.plain || small) { g.globalAlpha = 0.8; g.imageSmoothingEnabled = false; g.drawImage(q.cv, X, Y, q.w * s, q.h * s); g.globalAlpha = 1; } g.strokeStyle = '#ffd27a'; g.lineWidth = 2; g.strokeRect(X, Y, q.w * s, q.h * s); g.lineWidth = 1; }
    if (E.ghost && E.ghost.keys) shown(E.ghost.keys, null, '#ffd27a');
    for (const h of E.hits) if (h[2] === z) box(g, h[0], h[1], s, 'rgba(255,210,122,.35)', '#ffd27a');
    if (E.drag && E.drag.rect) { const [a, b, c, d] = E.drag.rect, [X, Y] = E.screen(Math.min(a, c), Math.min(b, d)), w = Math.abs(c - a) + 1, h = Math.abs(d - b) + 1; g.strokeStyle = '#8fc2ff'; g.fillStyle = 'rgba(120,180,255,.12)'; g.fillRect(X, Y, w * s, h * s); g.strokeRect(X + 0.5, Y + 0.5, w * s, h * s); g.fillStyle = '#cfe4ff'; g.fillText(`${w} x ${h}`, X + 4, Y + 4); }
    if (E.cursor && !E.play) E.cursor(g, s, z, box);
    E.flashes = E.flashes.filter((f) => now - f.at < 420);
    for (const f of E.flashes) { const a = 1 - (now - f.at) / 420; g.fillStyle = `rgba(255,214,140,${(a * 0.5).toFixed(3)})`; for (const [x, y, fz] of f.pts) if (fz === z && x >= x0 && x <= x1 && y >= y0 && y <= y1) { const [X, Y] = E.screen(x, y); g.fillRect(X, Y, s, s); } E.moving = true; }
    if (E.play) playLayer(g, s, now);
  }
  function lights(g, x0, y0, x1, y1, s, z) {
    const cv = E.lightCv || (E.lightCv = document.createElement('canvas')), w = E.canvas.w, h = E.canvas.h;
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    const q = cv.getContext('2d');
    q.globalCompositeOperation = 'source-over'; q.fillStyle = z > 7 ? 'rgb(28,24,34)' : 'rgb(70,66,84)'; q.fillRect(0, 0, w, h); q.globalCompositeOperation = 'lighter';
    const spot = (x, y, r, c) => { const [X, Y] = E.screen(x, y), cx = X + s / 2, cy = Y + s / 2, k = q.createRadialGradient(cx, cy, 0, cx, cy, r * s), [a, b, d] = col8(c); k.addColorStop(0, `rgba(${a},${b},${d},.9)`); k.addColorStop(1, 'rgba(0,0,0,0)'); q.fillStyle = k; q.fillRect(cx - r * s, cy - r * s, 2 * r * s, 2 * r * s); };
    for (let y = y0 - 6; y <= y1 + 6; y++) for (let x = x0 - 6; x <= x1 + 6; x++) { const t = get(x, y, z); if (t) for (const i of t[2]) { const l = E.cat.fact(C.idOf(i)).l; if (l && l[0] > 0) spot(x, y, Math.min(9, l[0]) + 0.5, l[1] || 206); } }
    if (E.play && E.play.torch) spot(E.play.x, E.play.y, 6, 206);
    g.globalCompositeOperation = 'multiply'; g.drawImage(cv, 0, 0); g.globalCompositeOperation = 'source-over';
  }
  function playLayer(g, s, now) {
    const p = E.play, look = E.look(p.look || [128, 78, 69, 58, 76, 0]), [X, Y] = E.screen(p.x, p.y);
    if (look.ok) { const w = (look.naturalWidth * s) / 32, h = (look.naturalHeight * s) / 32; g.drawImage(look, X + s - w - s * 0.25, Y + s - h - s * 0.25, w, h); } else { g.fillStyle = '#ffd27a'; g.beginPath(); g.arc(X + s / 2, Y + s / 2, s * 0.35, 0, 7); g.fill(); }
    E.moving = E.moving || now - (p.at || 0) < 200;
  }

  // ---------------------------------------------------------------- the loop
  let last = 0;
  function loop() {
    requestAnimationFrame(loop);
    const now = performance.now(); // the frame's own time can lie before an event of the same frame
    if (!E.active) return;
    if (E.wanted.size) loadSheets();
    if (!E.map) return;
    if (E.tick) E.tick(now);
    if (!E.dirty && !(E.moving && now - last > (E.view.quality === 'baixa' ? (E.fast ? 30 : 250) : E.fast ? 0 : 80))) return;
    E.dirty = false; last = now;
    const f = E.glide, q = f ? Math.min(1, (now - f.at) / f.ms) : 1, to = [E.cam.x, E.cam.y];
    if (q < 1) { const e = q < 0.5 ? 4 * q * q * q : 1 - (-2 * q + 2) ** 3 / 2; E.cam.x = f.x + (to[0] - f.x) * e; E.cam.y = f.y + (to[1] - f.y) * e; } else E.glide = null;
    try { draw(now); } finally { [E.cam.x, E.cam.y] = to; }
    if (E.glide) E.moving = E.fast = true;
    if (E.after) E.after();
  }
  E.fit = () => {
    const cv = E.canvas, r = cv.parentElement.getBoundingClientRect(), d = E.view.quality === 'baixa' ? 1 : Math.min(E.view.quality === 'alta' ? 3 : 1.25, window.devicePixelRatio || 1);
    cv.w = Math.floor(r.width); cv.h = Math.floor(r.height); cv.dpr = d; cv.width = Math.round(cv.w * d); cv.height = Math.round(cv.h * d); cv.style.width = cv.w + 'px'; cv.style.height = cv.h + 'px';
    E.redraw();
  };
  E.start = (canvas) => { E.canvas = canvas; new ResizeObserver(E.fit).observe(canvas.parentElement); E.fit(); requestAnimationFrame(loop); };
  E.setView = (k, v) => { E.view[k] = v; store.set('view', E.view); if (k === 'quality') { E.view.anim = v !== 'baixa'; E.fit(); } E.redraw(); };
  /** goes to a place: the camera is there at once, the picture glides after it when the way is short */
  E.go = (x, y, z, keep) => { const far = Math.hypot(x - E.cam.x, y - E.cam.y), same = z === undefined || z === null || z === E.cam.z; E.glide = same && far > 0.6 && far < 160 && E.view.anim && !E.play ? { x: E.cam.x, y: E.cam.y, at: performance.now(), ms: Math.min(460, 170 + far * 4) } : null; if (!keep && !E.play && window.ForgeFx) window.ForgeFx.beacon(Math.floor(x), Math.floor(y), same ? E.cam.z : z); if (!keep) { E.back.push([E.cam.x, E.cam.y, E.cam.z]); if (E.back.length > 50) E.back.shift(); } E.cam.x = x + 0.5; E.cam.y = y + 0.5; if (z !== undefined && z !== null) E.cam.z = z; E.redraw(); if (E.onChange) E.onChange(); };
  E.zoom = (f, mx, my) => {
    const cv = E.canvas, steps = [1, 2, 4, 6, 8, 12, 16, 20, 24, 32, 40, 48, 64, 96], i = steps.indexOf(E.cam.tile), n = steps[Math.max(0, Math.min(steps.length - 1, i + f))];
    if (n === E.cam.tile) return;
    const px = (mx === undefined ? cv.w / 2 : mx) - cv.w / 2, py = (my === undefined ? cv.h / 2 : my) - cv.h / 2;
    E.cam.x += px / E.cam.tile - px / n; E.cam.y += py / E.cam.tile - py / n; E.cam.tile = n; E.redraw(); if (E.onChange) E.onChange();
  };
})();
