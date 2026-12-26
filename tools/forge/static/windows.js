/* Cinders Forge: the client's windows (O1164): a window drawn with the game's own pictures and letters, for the computer and for the phone; a part is
   dragged, resized, recoloured, retexted or hidden, and the .otui file changes one line at a time (core/windows_store.py). window_layout.js places. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, L = () => window.ForgeWindowLayout, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), low = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const KIND = { UIWindow: 'Janela', UILabel: 'Texto', UIButton: 'Botão', UIScrollArea: 'Lista com rolagem', UIScrollBar: 'Barra de rolagem', UICheckBox: 'Caixa de marcar', UIComboBox: 'Caixa de escolha', UITextEdit: 'Campo de escrever', UIItem: 'Item', UIProgressBar: 'Barra de progresso', UICreature: 'Criatura', UIWidget: 'Painel' };
  const FAULT = { screen: 'maior que a tela', out: 'passa para fora de quem a contém', wide: 'o texto não cabe na largura', tall: 'o texto não cabe na altura', finger: 'pequeno para o dedo', none: 'ficou sem tamanho' };
  const st = { d: null, find: '', all: false, open: null, edits: [], past: [], got: null, view: 'desktop', lang: 'pt', zoom: 1, ghosts: false, pick: null, res: null, was: null, turn: 0, drag: null, side: 'props' };
  const pics = new Map(), tinted = new Map(), size = () => { const [w, h] = st.d.sizes[st.view]; return { w, h, fonts: st.d.fonts, lang: st.lang, phone: st.view === 'phone' }; };

  // ------------------------------------------------------------ pictures and letters
  function pic(path) {
    let p = pics.get(path); if (p) return p.ok ? p.im : null;
    p = { ok: false, im: new Image() }; pics.set(path, p); p.im.onload = () => { p.ok = true; later(); }; p.im.onerror = () => { p.bad = true; later(); }; p.im.src = `/api/windows/image?path=${encodeURIComponent(path)}`; return null;
  }
  const bare = (path) => { const p = pics.get(path); return Boolean(p && p.bad); };
  /** where an `image-source` stands under client/overlay */
  function source(v, n) { const s = v.replace(/\.png$/, ''); if (s.startsWith('/')) return /^\/(game|client|corelib|test)_/.test(s) ? `modules${s}.png` : `data${s}.png`; const home = (n.from || st.open).file.split('/').slice(2, -1).join('/'); return `${home}/${s}.png`; }
  const seen = new Map(); function rgba(col) { if (!seen.has(col)) { const g = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d'); if (/^#[0-9a-f]{8}$/i.test(col)) seen.set(col, [1, 3, 5, 7].map((i) => parseInt(col.slice(i, i + 2), 16))); else { g.fillStyle = col; g.fillRect(0, 0, 1, 1); seen.set(col, [...g.getImageData(0, 0, 1, 1).data]); } } return seen.get(col); }
  function tint(im, key, col) {
    if (!col || /^(#ffffff(ff)?|white)$/i.test(col)) return im; const k = `${key}|${col}`; if (tinted.has(k)) return tinted.get(k);
    const c = Object.assign(document.createElement('canvas'), { width: im.width, height: im.height }), g = c.getContext('2d', { willReadFrequently: true }), m = rgba(col); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, c.width, c.height), px = d.data;
    for (let i = 0; i < px.length; i += 4) for (let n = 0; n < 4; n++) px[i + n] = (px[i + n] * m[n]) / 255; g.putImageData(d, 0, 0); tinted.set(k, c); return c;
  }
  let wait = 0; const later = () => { clearTimeout(wait); wait = setTimeout(() => { if (st.got) { measure(); place(); } }, 30); };
  /** the width of every letter, read from its sheet as the client does */
  function measure() {
    for (const f of Object.values(st.d.fonts)) {
      if (f.widths) continue; const im = pic(f.sheet); if (!im) continue;
      const c = Object.assign(document.createElement('canvas'), { width: im.width, height: im.height }), g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0); const px = g.getImageData(0, 0, im.width, im.height).data, [cw, ch] = f.cell, cols = Math.floor(im.width / cw), out = {};
      for (let b = f.first; b < 256; b++) { const x0 = ((b - f.first) % cols) * cw, y0 = Math.floor((b - f.first) / cols) * ch; if (y0 + ch > im.height) break; let w = 0; for (let x = cw - 1; x >= 0 && !w; x--) for (let y = 0; y < ch; y++) if (px[((y0 + y) * im.width + x0 + x) * 4 + 3]) { w = x + 1; break; } out[b] = f.fixed || w; }
      f.widths = out; f.cols = cols;
    }
  }
  const paintOf = (v) => (!v || v === 'alpha' ? null : v);
  function letters(g, q) {
    const f = q.font, im = pic(f.sheet), al = low(q.n.props['text-align'] || (/UILabel|UICheckBox|UITextEdit/.test(q.n.cls) ? 'left' : 'center')), col = paintOf(q.n.props.color || '#ffffff'); if (!im || !f.widths || !col) return;
    const t = tint(im, f.sheet, col), w = q.w - q.off[0], h = q.h - q.off[1], b = L().box(f, q.lines), top = al.includes('top') ? 0 : al.includes('bottom') ? h - b.h : Math.trunc((h - b.h) / 2);
    g.save(); g.beginPath(); g.rect(q.x + q.off[0], q.y + q.off[1], w, h); g.clip();
    q.lines.forEach((l, i) => { const lw = L().width(f, l); let x = q.x + q.off[0] + (al.includes('right') ? w - lw : al.includes('left') ? 0 : Math.trunc((w - lw) / 2)); const y = q.y + q.off[1] + top + f.y + i * (f.height + f.spacing[1]); for (const c of l) { const n = L().code(c), gw = n === 32 ? f.space : f.widths[n] || 0, k = n - f.first; if (n !== 32 && gw) g.drawImage(t, (k % f.cols) * f.cell[0], Math.floor(k / f.cols) * f.cell[1], gw, f.height, x, y, gw, f.height); x += gw + f.spacing[0]; } });
    g.restore();
  }
  function tiles(g, im, s, d) { if (s.w <= 0 || s.h <= 0 || d.w <= 0 || d.h <= 0) return; for (let y = 0; y < d.h; y += s.h) for (let x = 0; x < d.w; x += s.w) { const w = Math.min(s.w, d.w - x), h = Math.min(s.h, d.h - y); g.drawImage(im, s.x, s.y, w, h, d.x + x, d.y + y, w, h); } }
  function image(g, q) {
    const p = q.n.props, v = p['image-source']; if (!v || v === 'none') return; const path = source(v, q.n), raw = pic(path);
    if (!raw) { if (bare(path) && !q.n.children.length && !q.text) { g.save(); g.strokeStyle = 'rgba(180,170,150,.35)'; g.setLineDash([3, 3]); g.strokeRect(q.x + 0.5, q.y + 0.5, q.w - 1, q.h - 1); g.restore(); } return; }
    const c = L().two(p['image-clip']), r = L().two(p['image-rect']), o = L().two(p['image-offset']), s = c.length === 4 && c[2] > 0 ? { x: c[0], y: c[1], w: c[2], h: c[3] } : { x: 0, y: 0, w: raw.width, h: raw.height }, b = L().sides(p, 'image-border'), im = tint(raw, path, paintOf(p['image-color']) || (p['image-color'] === 'alpha' ? '#00000000' : ''));
    const d = { x: q.x + (r.length === 4 ? r[0] : o[0] || 0), y: q.y + (r.length === 4 ? r[1] : o[1] || 0), w: r.length === 4 && r[2] > 0 ? r[2] : q.w, h: r.length === 4 && r[3] > 0 ? r[3] : q.h };
    if (d.w <= 0 || d.h <= 0) return;
    if (b.top || b.right || b.bottom || b.left) {
      const mx = s.w - b.left - b.right, my = s.h - b.top - b.bottom, dw = d.w - b.left - b.right, dh = d.h - b.top - b.bottom, X = [[0, b.left, 0, b.left], [b.left, mx, b.left, dw], [s.w - b.right, b.right, b.left + dw, b.right]], Y = [[0, b.top, 0, b.top], [b.top, my, b.top, dh], [s.h - b.bottom, b.bottom, b.top + dh, b.bottom]];
      for (const [sy, sh, dy, hh] of Y) for (const [sx, sw, dx, ww] of X) tiles(g, im, { x: s.x + sx, y: s.y + sy, w: sw, h: sh }, { x: d.x + dx, y: d.y + dy, w: ww, h: hh });
    } else if (p['image-repeated'] === 'true') tiles(g, im, s, d); else { g.imageSmoothingEnabled = p['image-smooth'] === 'true'; g.drawImage(im, s.x, s.y, s.w, s.h, d.x, d.y, d.w, d.h); g.imageSmoothingEnabled = false; }
  }
  function paintNode(g, q) {
    const p = q.n.props; if (q.gone && !st.ghosts) return; g.save(); g.globalAlpha *= (p.opacity === undefined ? 1 : Number(p.opacity)) * (q.gone ? 0.35 : 1);
    const bg = paintOf(p['background-color'] || p.background); if (bg && q.w > 0 && q.h > 0) { g.fillStyle = bg; g.fillRect(q.x, q.y, q.w, q.h); }
    image(g, q);
    if (p['icon-source'] && p['icon-source'] !== 'none') { const path = source(p['icon-source'], q.n), im = pic(path), c = L().two(p['icon-size']), o = L().two(p['icon-offset']); if (im) { const w = c[0] > 0 ? c[0] : im.width, h = c[1] > 0 ? c[1] : im.height; g.drawImage(tint(im, path, paintOf(p['icon-color'])), q.x + (q.text ? 0 : Math.trunc((q.w - w) / 2)) + (o[0] || 0), q.y + Math.trunc((q.h - h) / 2) + (o[1] || 0), w, h); } }
    if (/UIItem|UICreature/.test(q.n.cls) && q.w > 14 && q.h > 14) { g.fillStyle = 'rgba(236,228,216,.10)'; g.beginPath(); g.ellipse(q.x + q.w / 2, q.y + q.h / 2, q.w * 0.28, q.h * 0.32, 0, 0, 7); g.fill(); }
    if (q.text) letters(g, q);
    const b = L().sides({ 'border-width': p['border-width'] || (p.border || '').split(' ')[0], ...Object.fromEntries(Object.entries(p).filter(([k]) => k.startsWith('border-width-'))) }, 'border-width'), bc = paintOf(p['border-color'] || (p.border || '').split(' ')[1]); if (bc) { g.fillStyle = bc; if (b.top) g.fillRect(q.x, q.y, q.w, b.top); if (b.bottom) g.fillRect(q.x, q.y + q.h - b.bottom, q.w, b.bottom); if (b.left) g.fillRect(q.x, q.y, b.left, q.h); if (b.right) g.fillRect(q.x + q.w - b.right, q.y, b.right, q.h); }
    if (q.n.cls === 'UIScrollArea' || p.clipping === 'true') { g.beginPath(); g.rect(q.x, q.y, q.w, q.h); g.clip(); }
    q.kids.forEach((k) => paintNode(g, k)); g.restore();
  }
  const same = (q) => st.pick && JSON.stringify(path(q)) === JSON.stringify(st.pick), path = (q) => (q.up ? [...path(q.up), q.up.kids.indexOf(q)] : []);
  const picked = () => { if (!st.res || !st.pick) return null; let q = st.res.root; for (const i of st.pick) { q = q && q.kids[i]; } return q || null; };
  function frame() { const r = st.res.root; return { x: r.x - 24, y: r.y - 24, w: r.w + 48, h: r.h + 48 }; }
  function paint() {
    const c = $('wn-canvas'); if (!c || !st.res) return; const f = frame(), z = st.zoom, g = c.getContext('2d'), o = size(); st.frame = f; c.width = Math.round(f.w * z); c.height = Math.round(f.h * z); c.style.aspectRatio = `${f.w} / ${f.h}`; c.style.width = `${c.width}px`;
    g.imageSmoothingEnabled = false; g.setTransform(z, 0, 0, z, -f.x * z, -f.y * z); g.fillStyle = '#0b0908'; g.fillRect(f.x, f.y, f.w, f.h); g.fillStyle = '#1b1613'; g.fillRect(Math.max(0, f.x), Math.max(0, f.y), Math.min(o.w, f.x + f.w) - Math.max(0, f.x), Math.min(o.h, f.y + f.h) - Math.max(0, f.y));
    paintNode(g, st.res.root);
    const q = picked(); if (q) { g.lineWidth = 1 / z; g.strokeStyle = '#ffb454'; g.strokeRect(q.x - 0.5, q.y - 0.5, q.w + 1, q.h + 1); if (canSize(q)) { g.fillStyle = '#ffb454'; g.fillRect(q.x + q.w - 3, q.y + q.h - 3, 7, 7); } }
    if (st.guide) { g.strokeStyle = '#5cc8ff'; g.lineWidth = 1 / z; g.beginPath(); for (const x of st.guide.x) { g.moveTo(x + 0.5, f.y); g.lineTo(x + 0.5, f.y + f.h); } for (const y of st.guide.y) { g.moveTo(f.x, y + 0.5); g.lineTo(f.x + f.w, y + 0.5); } g.stroke(); }
  }
  function place() { st.res = L().layout(st.got.now[st.view], size()); st.was = L().layout(st.got.was[st.view], size()); paint(); faults(); tree(); }

  // ------------------------------------------------------------ changes
  /** the edits of one step; `mix`: the same step goes on (a key held down) */
  function change(rows, mix) {
    if (!rows.length) return; if (!mix) st.past.push(JSON.stringify(st.edits)); const n = picked() && picked().n; if (!n || !n.at) return;
    for (const [key, value] of rows) { const phone = st.view === 'phone' && !['text', 'tooltip', 'placeholder'].includes(key), id = { file: st.open.file, top: st.open.top, at: n.at, key, phone }; st.edits = st.edits.filter((e) => !(e.file === id.file && e.top === id.top && e.key === key && e.phone === phone && JSON.stringify(e.at) === JSON.stringify(n.at))); st.edits.push({ ...id, value }); }
    return again();
  }
  /** the values beside the drawing, unless the person is typing in them for this widget: then they wait until the focus leaves */
  function values() {
    const el = $('wn-props'), a = document.activeElement;
    if (el && a && el.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && st.shows === who()) { st.late = true; return; } props();
  }
  const who = () => JSON.stringify([st.open, st.pick, st.view, st.lang]);
  async function again() {
    const mine = ++st.turn; try { const d = await M().must('windows', 'play', { ...st.open, edits: st.edits }); if (mine !== st.turn) return; st.got = d; place(); values(); bar(); } catch (e) { if (mine !== st.turn) return; if (st.past.length) st.edits = JSON.parse(st.past.pop()); B().toast(e.message, true); bar(); values(); }
  }
  const free = (q) => q.up && !q.up.lay && !q.loose && q.n.at, hooks = (q) => ({ l: 'left' in q.a, r: 'right' in q.a, t: 'top' in q.a, b: 'bottom' in q.a });
  /** the margins that move a widget by dx, dy */
  function shift(q, dx, dy) { const h = hooks(q), out = []; if (dx) { if (h.l || q.a.horizontalCenter) out.push(['margin-left', q.m.left + dx]); if (h.r) out.push(['margin-right', q.m.right - dx]); } if (dy) { if (h.t || q.a.verticalCenter) out.push(['margin-top', q.m.top + dy]); if (h.b) out.push(['margin-bottom', q.m.bottom - dy]); } return out; }
  const canSize = (q) => q.n.at && (!q.up || q.up.lay ? !q.up || q.up.lay.type !== 'grid' : !q.loose);
  /** what makes a widget dw, dh larger from its lower right corner */
  function grow(q, dw, dh) {
    const h = hooks(q), out = [], row = q.up && q.up.lay && q.up.lay.type === 'horizontalBox', col = q.up && q.up.lay && !row; let w = null, t = null;
    if (dw && !col) { if (h.l && h.r) out.push(['margin-right', q.m.right - dw]); else w = Math.max(1, q.w + (q.a.horizontalCenter ? 2 * dw : dw)); } if (dh && !row) { if (h.t && h.b) out.push(['margin-bottom', q.m.bottom - dh]); else t = Math.max(1, q.h + (q.a.verticalCenter ? 2 * dh : dh)); }
    return out.concat(sized(q, w, t));
  }
  /** a width or a height goes into the line that already gives it: `size`, or its own */
  function sized(q, w, h) {
    const n = q.n, mine = st.view === 'phone' ? { ...n.own, ...n.phone } : n.own, out = [], pair = 'size' in mine; if (w === null && h === null) return out;
    if (pair && !('width' in mine) && !('height' in mine)) { const s = L().two(mine.size); return [['size', `${w === null ? s[0] : w} ${h === null ? s[1] : h}`]]; }
    if (w !== null) out.push(['width', w]); if (h !== null) out.push(['height', h]); return out;
  }
  const text = (rows) => rows.map(([k, v]) => [k, v === null || typeof v === 'object' ? v : String(v)]);

  // ------------------------------------------------------------ hands on the drawing
  function under(x, y) { let hit = null; (function walk(q) { if (q.gone && !st.ghosts) return; if (x >= q.x && x < q.x + q.w && y >= q.y && y < q.y + q.h) hit = q; else if (q.n.cls === 'UIScrollArea') return; q.kids.forEach(walk); })(st.res.root); return hit; }
  function snap(q, dx, dy) {
    const near = q.up.kids.filter((k) => k !== q && !k.gone).map((k) => [k.x, k.y, k.x + k.w, k.y + k.h]), u = q.up; near.push([u.x + u.pad.left, u.y + u.pad.top, u.x + u.w - u.pad.right, u.y + u.h - u.pad.bottom]); const g = { x: [], y: [] };
    const best = (a, b, list) => { let d = 5, at = null; for (const v of list) for (const e of [a, b]) if (Math.abs(v - e) < Math.abs(d)) { d = v - e; at = v; } return at === null ? [0, null] : [d, at]; };
    const [sx, gx] = best(q.x + dx, q.x + q.w + dx, near.flatMap((r) => [r[0], r[2]])), [sy, gy] = best(q.y + dy, q.y + q.h + dy, near.flatMap((r) => [r[1], r[3]])); if (gx !== null) g.x.push(gx); if (gy !== null) g.y.push(gy); return [dx + sx, dy + sy, g];
  }
  function hands() {
    const c = $('wn-canvas'), at = (e) => { const r = c.getBoundingClientRect(); return [st.frame.x + ((e.clientX - r.left) / r.width) * st.frame.w, st.frame.y + ((e.clientY - r.top) / r.height) * st.frame.h]; };
    c.onpointerdown = (e) => {
      if (!st.res) return; const [x, y] = at(e), old = picked(); c.setPointerCapture(e.pointerId); c.focus();
      if (old && canSize(old) && Math.abs(x - old.x - old.w) < 7 && Math.abs(y - old.y - old.h) < 7) { st.drag = { q: old, x, y, size: true }; return; }
      const q = old && x >= old.x && x < old.x + old.w && y >= old.y && y < old.y + old.h && old.up ? old : under(x, y); st.drag = { q, x, y, was: old, first: q !== old }; if (q !== old) { st.pick = q ? path(q) : null; paint(); tree(); props(); }
    };
    c.onpointermove = (e) => {
      const d = st.drag; if (!d || !d.q) return; const [x, y] = at(e); let dx = Math.round(x - d.x), dy = Math.round(y - d.y); if (!d.on && Math.abs(dx) + Math.abs(dy) < 4) return; if (!d.size && !free(d.q)) return; d.on = true; st.guide = null;
      if (d.size) d.rows = grow(d.q, dx, dy); else { if (!e.altKey) [dx, dy, st.guide] = snap(d.q, dx, dy); d.rows = shift(d.q, dx, dy); }
      const n = d.q.n, props0 = { ...n.props }; for (const [k, v] of d.rows) { delete n.props[k]; n.props[k] = String(v); } const keep = st.res; st.res = L().layout(st.got.now[st.view], size()); paint(); n.props = props0; d.keep = d.keep || keep;
    };
    c.onpointerup = c.onpointercancel = (e) => {
      const d = st.drag; st.drag = null; st.guide = null; if (!d || !d.q) return;
      if (d.on && d.rows && d.rows.length && e.type === 'pointerup') { change(text(d.rows)); return; } if (d.keep) { st.res = d.keep; paint(); }
      if (!d.first && !d.size) { const q = under(...at(e)); if (q && q !== d.q) { st.pick = path(q); paint(); tree(); props(); } }
    };
    let held = 0;
    c.onkeydown = (e) => {
      const q = picked(), by = e.shiftKey ? 8 : 1, k = { ArrowLeft: [-by, 0], ArrowRight: [by, 0], ArrowUp: [0, -by], ArrowDown: [0, by] }[e.key]; if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); e.stopPropagation(); back(); return; } if (!k || !q) return; e.preventDefault(); if (!free(q)) return;
      const go = Date.now() - held < 700; held = Date.now(); const rows = text(shift(q, k[0], k[1])); for (const [key, v] of rows) q.n.props[key] = v; change(rows, go); st.res = L().layout(st.got.now[st.view], size()); paint();
    };
  }
  function back() { if (!st.past.length) return; st.edits = JSON.parse(st.past.pop()); again(); }

  // ------------------------------------------------------------ the page
  const name = (q) => q.n.id || q.n.base || q.n.tag, kind = (n) => KIND[n.cls] || n.cls.replace(/^UI/, '');
  function tree() {
    const el = $('wn-tree'); if (!el) return; const rows = []; (function walk(q, deep) { rows.push(`<button type="button" class="wn-node${same(q) ? ' active' : ''}${q.gone ? ' gone' : ''}" style="padding-left:${6 + deep * 11}px" data-at="${path(q).join('.')}"><b>${esc(name(q))}</b><small>${esc(q.text ? `“${q.text.slice(0, 26)}”` : kind(q.n))}</small></button>`); q.kids.forEach((k) => walk(k, Math.min(deep + 1, 9))); })(st.res.root, 0);
    el.innerHTML = rows.join(''); el.querySelectorAll('[data-at]').forEach((b) => { b.onclick = () => { st.pick = b.dataset.at ? b.dataset.at.split('.').map(Number) : []; paint(); tree(); props(); }; }); const on = el.querySelector('.active'); if (on && (on.offsetTop < el.scrollTop || on.offsetTop > el.scrollTop + el.clientHeight - 24)) el.scrollTop = on.offsetTop - el.clientHeight / 2;
  }
  function faults() {
    const el = $('wn-faults'); if (!el) return; const o = size(), was = new Map(L().faults(st.was, o).map((f) => [f.key, f])), all = L().faults(st.res, o), fresh = all.filter((f) => !was.has(f.key) || was.get(f.key).more !== f.more), old = all.length - fresh.length;
    el.innerHTML = `${fresh.map((f) => `<button type="button" class="wn-fault" data-q="${path(f.q).join('.')}"><b>${esc(f.id)}</b> ${FAULT[f.kind]}${f.more ? `, ${esc(f.more)}` : ''}</button>`).join('') || `<span class="muted">${st.edits.length ? 'A mudança não criou problema de espaço nesta tela.' : 'Arraste uma peça, puxe o canto dela ou mude os valores ao lado.'}</span>`}${old ? `<span class="muted">${old === 1 ? 'Um aviso já existia antes.' : `${old} avisos já existiam antes.`}</span>` : ''}`;
    el.querySelectorAll('[data-q]').forEach((b) => { b.onclick = () => { st.pick = b.dataset.q ? b.dataset.q.split('.').map(Number) : []; paint(); tree(); props(); }; });
  }
  const hex = (v) => (/^#[0-9a-f]{6}/i.test(v || '') ? v.slice(0, 7) : '#000000');
  function props() {
    const el = $('wn-props'); if (!el) return; st.late = false; st.shows = who();
    el.onfocusout = (e) => { if (st.late && !(e.relatedTarget && el.contains(e.relatedTarget))) setTimeout(() => { if (st.late) values(); }); };
    const q = picked(); if (!q) { el.innerHTML = '<p class="muted">Clique numa peça do desenho ou da lista.</p>'; return; }
    const n = q.n, p = n.props, mine = st.view === 'phone' ? n.phone : n.own, h = hooks(q), has = (k) => (k in mine ? ' own' : ''), F = (k, label, v, more = '') => `<label class="field${has(k)}"><span>${label}</span><input class="input" type="number" data-k="${k}" value="${v}" ${more}></label>`;
    const head = `<h2>${esc(name(q))}</h2><p class="muted">${esc(kind(n))}${q.up ? `, <button type="button" class="wn-link" id="wn-up">dentro de ${esc(name(q.up))}</button>` : ''}. ${q.w} por ${q.h}.</p>`;
    if (!n.at) { el.innerHTML = `${head}<p>Esta peça vem de um estilo. Mudar lá muda todas as janelas que o usam.</p><button type="button" class="btn btn-secondary btn-sm" id="wn-style">Abrir ${esc(open(n.from).name)}</button>`; $('wn-style').onclick = () => M().go(() => show(n.from.file, n.from.top)); if ($('wn-up')) $('wn-up').onclick = up; return; }
    const colour = (k, label) => `<div class="field wn-colour${has(k)}"><span>${label}</span><input type="color" data-c="${k}" value="${hex(p[k])}" aria-label="${label}"><input class="input" data-t="${k}" value="${esc(p[k] || '')}" placeholder="nenhuma" aria-label="${label}, código">${k in mine ? `<button type="button" class="btn-chip" data-less="${k}">Voltar ao estilo</button>` : ''}</div>`;
    const word = (k, label) => { const w = n.words[k]; return !w ? (k === 'text' && /UILabel|UIButton|UICheckBox|UIWindow/.test(n.cls) ? '<p class="muted">O jogo escreve o texto desta peça enquanto roda.</p>' : '') : w.code ? `<p class="muted">${label}: montado pelo código do jogo.</p>` : `<label class="field"><span>${label} em português</span><textarea class="input" rows="2" data-w="${k}" data-l="pt" maxlength="600">${esc(w.pt)}</textarea></label><label class="field"><span>${label} em inglês</span><textarea class="input" rows="2" data-w="${k}" data-l="en" maxlength="600">${esc(w.en)}</textarea></label>${w.uses > 1 ? `<p class="muted">Este texto está em ${w.uses} arquivos. Mudar só o português muda em todos. Para mudar só aqui, mude também o inglês.</p>` : ''}`; };
    el.innerHTML = `${head}${word('text', 'Texto')}${word('tooltip', 'Dica')}${word('placeholder', 'Texto de exemplo')}
      <h3>Lugar</h3>${free(q) ? `<div class="wn-four">${h.l || q.a.horizontalCenter ? F('margin-left', 'Esquerda', q.m.left) : ''}${h.t || q.a.verticalCenter ? F('margin-top', 'Topo', q.m.top) : ''}${h.r || q.a.horizontalCenter ? F('margin-right', 'Direita', q.m.right) : ''}${h.b || q.a.verticalCenter ? F('margin-bottom', 'Base', q.m.bottom) : ''}</div>` : `<p class="muted">${q.up && q.up.lay ? 'Fica na ordem da lista que a contém. As margens abrem espaço em volta.' : q.up ? 'O código do jogo põe esta peça no lugar.' : 'A janela abre no meio da tela.'}</p>${q.up && q.up.lay ? `<div class="wn-four">${['left', 'top', 'right', 'bottom'].map((k, i) => F(`margin-${k}`, ['Esquerda', 'Topo', 'Direita', 'Base'][i], q.m[k])).join('')}</div>` : ''}`}
      <h3>Tamanho</h3><div class="wn-four"><label class="field"><span>Largura</span><input class="input" type="number" min="1" data-s="w" value="${q.w}"${canSize(q) && !(h.l && h.r) ? '' : ' disabled'}></label><label class="field"><span>Altura</span><input class="input" type="number" min="1" data-s="h" value="${q.h}"${canSize(q) && !(h.t && h.b) ? '' : ' disabled'}></label></div>${h.l && h.r || h.t && h.b ? '<p class="muted">Presa dos dois lados: o tamanho segue as margens.</p>' : ''}
      <h3>Aparência</h3><label class="lf-bool"><input type="checkbox" id="wn-see"${q.gone ? '' : ' checked'}> Aparece ao abrir</label>${/UILabel|UIButton|UICheckBox|UITextEdit|UIWindow/.test(n.cls) ? `<div class="wn-four"><label class="field${has('font')}"><span>Letra</span><select class="input" data-v="font">${p.font && !st.d.fonts[p.font] ? `<option value="" selected>${esc(p.font)}</option>` : ''}${Object.keys(st.d.fonts).map((f) => `<option${f === p.font ? ' selected' : ''}>${esc(f)}</option>`).join('')}</select></label><label class="field${has('text-align')}"><span>Alinhar</span><select class="input" data-v="text-align">${Object.entries({ '': 'Do estilo', left: 'Esquerda', center: 'Centro', right: 'Direita', top: 'Topo', bottom: 'Base', topLeft: 'Topo, esquerda', topRight: 'Topo, direita', bottomLeft: 'Base, esquerda', bottomRight: 'Base, direita' }).map(([k, t]) => `<option value="${k}"${k === (p['text-align'] || '') ? ' selected' : ''}>${t}</option>`).join('')}</select></label></div>${colour('color', 'Cor do texto')}` : ''}${colour('background-color', 'Cor do fundo')}${p['image-source'] ? colour('image-color', 'Tom da imagem') : ''}
      <details><summary>Cores do jogo</summary><p class="muted">Clique para pôr na ${/UILabel|UIButton|UICheckBox|UITextEdit|UIWindow/.test(n.cls) ? 'cor do texto' : 'cor do fundo'}.</p><div class="wn-swatches">${st.d.colours.map(([k, v]) => `<button type="button" data-token="${v}" style="background:${esc(v)}" title="${esc(k)}" aria-label="${esc(k)}"></button>`).join('')}</div></details>
      ${st.view === 'phone' ? '<p class="muted">Mudanças de lugar, tamanho e cor nesta vista valem só no celular.</p>' : n.state ? '<p class="muted">O celular pode ter valores próprios para esta peça. Confira as duas vistas.</p>' : '<p class="muted">Vale no computador e no celular.</p>'}
      ${n.styles.length ? `<p class="muted">Estilo: ${n.styles.slice(0, 3).map((s, i) => `<button type="button" class="wn-link" data-style="${i}">${esc(s.name)}</button>`).join(', ')}</p>` : ''}`;
    const each = (s, fn) => el.querySelectorAll(s).forEach(fn), say = (k, v) => change([[k, v]]);
    each('[data-k]', (i) => { i.onchange = () => say(i.dataset.k, String(Math.round(Number(i.value) || 0))); }); each('[data-s]', (i) => { i.onchange = () => { const v = Math.max(1, Math.round(Number(i.value) || 1)); change(text(sized(picked() || q, i.dataset.s === 'w' ? v : null, i.dataset.s === 'h' ? v : null))); }; });
    each('[data-c]', (i) => { i.onchange = () => { const was = (picked() || q).n.props[i.dataset.c] || ''; say(i.dataset.c, i.value + (was.length === 9 ? was.slice(7) : '')); }; }); each('[data-t]', (i) => { i.onchange = () => say(i.dataset.t, i.value.trim() || null); }); each('[data-less]', (b) => { b.onclick = () => say(b.dataset.less, null); }); each('[data-v]', (i) => { i.onchange = () => say(i.dataset.v, i.value || null); });
    each('[data-w]', (i) => { i.onchange = () => { const k = i.dataset.w, v = (l) => el.querySelector(`[data-w="${k}"][data-l="${l}"]`).value.trim(); if (v('en') && v('pt')) say(k, { en: v('en'), pt: v('pt') }); }; }); each('[data-token]', (b) => { b.onclick = () => say(/UILabel|UIButton|UICheckBox|UITextEdit|UIWindow/.test(n.cls) ? 'color' : 'background-color', b.dataset.token); });
    $('wn-see').onchange = (e) => say('visible', String(e.target.checked)); each('[data-style]', (b) => { b.onclick = () => { const s = n.styles[Number(b.dataset.style)]; M().go(() => show(s.file, s.top)); }; }); if ($('wn-up')) $('wn-up').onclick = up;
  }
  const up = () => { st.pick = st.pick.slice(0, -1); paint(); tree(); props(); };
  const open = (o) => st.d.windows.find((w) => w.file === o.file && w.top === o.top) || { name: 'o estilo', module: '', file: o.file, top: o.top };
  function bar() {
    const el = $('wn-bar'); if (!el) return; const n = st.edits.length, bad = st.got && st.got.problems[0];
    el.innerHTML = `${bad ? `<span class="cf-up">${esc(bad)}</span>` : `<span class="muted">${n === 0 ? 'Nada mudou ainda.' : n === 1 ? 'Uma mudança.' : `${n} mudanças.`}</span>`}<button type="button" class="btn btn-ghost btn-sm" id="wn-back"${st.past.length ? '' : ' disabled'}>Voltar um passo</button><button type="button" class="btn btn-ghost btn-sm" id="wn-drop"${n ? '' : ' disabled'}>Descartar</button><button type="button" class="btn btn-secondary btn-sm" id="wn-try"${n && !bad ? '' : ' disabled'}>Testar numa cópia</button><button type="button" class="btn btn-primary btn-sm" id="wn-save"${n && !bad ? '' : ' disabled'}>Ver e gravar</button>`;
    $('wn-back').onclick = back; $('wn-drop').onclick = () => { st.past.push(JSON.stringify(st.edits)); st.edits = []; again(); };
    $('wn-try').onclick = () => M().go(async () => { await M().follow(await M().must('windows', 'try', { edits: st.edits }), $('wn-job'), 'Testando numa cópia'); });
    $('wn-save').onclick = () => M().go(() => M().save('windows', { edits: st.edits }, async () => { await renew(); $('wn-job').innerHTML = '<p>Gravado. O jogo recebe a mudança no próximo pacote do cliente.</p>'; }));
  }
  function list() {
    const q = low(st.find.trim()), rows = st.d.windows.filter((w) => (st.all || w.window) && (!q || low(`${w.pt} ${w.title} ${w.name} ${w.module}`).includes(q)));
    $('wn-list').innerHTML = rows.map((w) => `<button type="button" class="wn-row${st.open && w.file === st.open.file && w.top === st.open.top ? ' active' : ''}" data-i="${st.d.windows.indexOf(w)}"><b>${esc(w.pt || w.name)}</b><small>${esc(w.pt ? `${w.name}, ${w.module}` : w.module)}</small></button>`).join('') || '<p class="muted">Nenhuma janela com esse nome.</p>';
    $('wn-list').querySelectorAll('[data-i]').forEach((b) => { b.onclick = () => { const w = st.d.windows[Number(b.dataset.i)]; M().go(() => show(w.file, w.top)); }; });
  }
  async function show(file, top) { st.open = { file, top }; st.pick = []; list(); await again(); const w = open(st.open); $('wn-name').textContent = w.pt || w.name; $('wn-where').textContent = `${file.replace('client/overlay/', '')}`; }

  /** the files as they are now, without the edits of the page */
  async function renew() { st.edits = []; st.past = []; st.d = { ...(await M().load('windows')), fonts: st.d.fonts }; list(); await again(); }
  const me = window.ForgeBridge.page({ tab: 'windows', dirty: () => st.edits.length, loaded: () => st.d && $('wn-canvas'), reload: () => renew() });
  async function activate() {
    const kept = me.fresh(st.d);
    if (!st.d) { $('windows-body').innerHTML = '<p class="muted">Abrindo as janelas.</p>'; st.d = await M().load('windows'); }
    if ($('wn-canvas')) { if (!kept) await renew(); return; }
    $('windows-body').innerHTML = `<div class="wn-grid"><aside class="wn-side"><label class="field"><span>Procurar</span><input class="input" type="search" id="wn-find"></label><label class="lf-bool"><input type="checkbox" id="wn-all"> Mostrar também estilos e peças soltas</label><div id="wn-list" class="wn-list"></div></aside>
      <main class="wn-main"><div class="wn-title"><h2 id="wn-name"></h2><small id="wn-where" class="muted"></small></div>
        <div class="lp-tools"><div class="cf-pick" role="group" aria-label="Tela"><button type="button" class="btn-chip active" data-view="desktop">Computador</button><button type="button" class="btn-chip" data-view="phone">Celular</button></div><div class="cf-pick" role="group" aria-label="Idioma"><button type="button" class="btn-chip active" data-lang="pt">Português</button><button type="button" class="btn-chip" data-lang="en">Inglês</button></div><div class="cf-pick" role="group" aria-label="Zoom"><button type="button" class="btn-chip active" data-zoom="1">1x</button><button type="button" class="btn-chip" data-zoom="2">2x</button></div><label class="lf-bool"><input type="checkbox" id="wn-ghosts"> Mostrar o que está escondido</label></div>
        <div class="wn-stage"><canvas id="wn-canvas" tabindex="0" aria-label="Desenho da janela"></canvas></div><div id="wn-faults" class="wn-faults" aria-live="polite"></div><div id="wn-bar" class="lp-tools"></div><div id="wn-job"></div>
        <p class="muted">Listas, itens e números que o jogo preenche enquanto roda aparecem vazios aqui. Setas movem a peça escolhida, com Shift andam 8. Alt solta do alinhamento.</p></main>
      <aside class="wn-side"><div id="wn-props" class="wn-props"></div><h3>Peças</h3><div id="wn-tree" class="wn-tree"></div></aside></div>`;
    const each = (q, fn) => $('windows-body').querySelectorAll(q).forEach(fn), one = (k, fn) => each(`[data-${k}]`, (b) => { b.onclick = () => { each(`[data-${k}]`, (o) => o.classList.toggle('active', o === b)); fn(b.dataset[k]); }; });
    $('wn-find').oninput = (e) => { st.find = e.target.value; list(); }; $('wn-all').onchange = (e) => { st.all = e.target.checked; list(); }; $('wn-ghosts').onchange = (e) => { st.ghosts = e.target.checked; paint(); };
    one('view', (v) => { st.view = v; place(); props(); }); one('lang', (v) => { st.lang = v; place(); props(); }); one('zoom', (v) => { st.zoom = Number(v); paint(); }); hands();
    measure(); const w = st.d.windows.find((q) => q.name === 'dungeonsWindow') || st.d.windows[0]; await show(w.file, w.top);
  }
  window.ForgeWindows = { activate, show, state: st };
})();
