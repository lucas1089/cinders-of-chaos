/* Cinders Forge: the place of every widget of a client window (O1164), by the client engine's rules: anchors with margins, lists, rows and grids,
   widgets that grow with their text or their children, and texts broken by the game's own letters. Pure: runs on the page and in node. */
(() => {
  'use strict';
  const num = (v, d = 0) => { const n = parseInt(v, 10); return Number.isFinite(n) ? n : d; }, yes = (v) => v === 'true', two = (v) => String(v || '').trim().split(/\s+/).map((q) => num(q));
  const mid = (a, b) => a + Math.trunc((b - a) / 2);

  /** margin, padding and border with their one line forms, in the order the file gives them */
  function sides(p, name) {
    const out = { top: 0, right: 0, bottom: 0, left: 0 };
    for (const [k, v] of Object.entries(p)) {
      if (k === name) { const q = two(v); [out.top, out.right, out.bottom, out.left] = q.length === 1 ? [q[0], q[0], q[0], q[0]] : q.length === 2 ? [q[0], q[1], q[0], q[1]] : q.length === 3 ? [q[0], q[1], q[2], q[1]] : q; } else if (k.startsWith(`${name}-`) && k.slice(name.length + 1) in out) out[k.slice(name.length + 1)] = num(v);
    }
    return out;
  }
  function anchors(p) {
    const out = {}, set = (e, hook, edge) => { out[e] = [hook, edge]; };
    for (const [k, v] of Object.entries(p)) {
      if (!k.startsWith('anchors.')) continue;
      const e = k.slice(8);
      if (v === 'none') { if (e !== 'fill' && e !== 'centerIn') delete out[e]; continue; }
      if (e === 'fill') ['left', 'right', 'top', 'bottom'].forEach((q) => set(q, v, q)); else if (e === 'centerIn') ['horizontalCenter', 'verticalCenter'].forEach((q) => set(q, v, q)); else { const at = v.lastIndexOf('.'); if (at > 0) set(e, v.slice(0, at), v.slice(at + 1)); }
    }
    return out;
  }

  // ---------------------------------------------------------------- letters
  const CP = { '€': 128, '‚': 130, 'ƒ': 131, '„': 132, '…': 133, '†': 134, '‡': 135, '‰': 137, 'Š': 138, '‹': 139, 'Œ': 140, 'Ž': 142, '‘': 145, '’': 146, '“': 147, '”': 148, '•': 149, '–': 150, '—': 151, '™': 153, 'š': 154, '›': 155, 'œ': 156, 'ž': 158, 'Ÿ': 159 };
  const code = (c) => CP[c] || c.charCodeAt(0);
  const glyph = (f, c) => { const n = code(c); return n === 32 ? f.space : (f.widths && f.widths[n]) || (f.widths ? 0 : 7); };
  const width = (f, s) => { let w = 0; for (const c of s) w += glyph(f, c) + f.spacing[0]; return s ? w - f.spacing[0] : 0; };
  function wrap(f, text, room) {
    const out = [];
    for (const part of text.split('\n')) { let line = ''; for (const word of part.split(' ')) { const t = line ? `${line} ${word}` : word; if (line && width(f, t) > room) { out.push(line); line = word; } else line = t; } out.push(line); }
    return out;
  }
  const box = (f, lines) => ({ w: Math.max(0, ...lines.map((l) => width(f, l))), h: f.y + f.height * lines.length + f.spacing[1] * (lines.length - 1) });

  // ---------------------------------------------------------------- one tree
  /** o: {w, h: the screen, fonts, lang: 'en' | 'pt'} -> the root with x, y, w, h, lines, hidden on every node */
  function layout(tree, o) {
    const fonts = o.fonts, plain = fonts['verdana-11px-rounded'] || Object.values(fonts)[0];
    const make = (n, up) => {
      const p = n.props, q = { n, up, m: sides(p, 'margin'), pad: sides(p, 'padding'), a: anchors(p), lay: n.layout.type ? n.layout : null, x: 0, y: 0, w: 0, h: 0, off: two(p['text-offset']), font: fonts[p.font] || plain, lines: [] };
      if (q.off.length < 2) q.off = [0, 0];
      for (const [k, v] of Object.entries(p)) { if (k === 'size') { const s = two(v); if (s.length === 2) [q.w, q.h] = s; } else if (k === 'width') q.w = num(v); else if (k === 'height') q.h = num(v); }
      q.text = n.words.text && !n.words.text.code ? n.words.text[o.lang] || '' : ''; q.gone = p.visible === 'false'; q.wrap = yes(p['text-wrap']);
      q.growW = yes(p['text-auto-resize']) || yes(p['text-horizontal-auto-resize']); q.growH = yes(p['text-auto-resize']) || yes(p['text-vertical-auto-resize']); q.bareW = q.w <= 0; q.bareH = q.h <= 0;
      q.kids = n.children.map((c) => make(c, q)); return q;
    };
    const fit = (q) => {
      q.lines = q.text ? (q.wrap && q.w > 0 ? wrap(q.font, q.text, q.w - q.off[0]) : q.text.split('\n')) : [];
      if (!q.text && !q.growW && !q.growH) return;
      const b = q.text ? box(q.font, q.lines) : { w: 0, h: q.font.height };
      if (q.w <= 0 || (q.growW && !q.wrap)) q.w = b.w + q.pad.left + q.pad.right + q.off[0];
      if (q.h <= 0 || q.growH) q.h = b.h + q.pad.top + q.pad.bottom + q.off[1];
    };
    const inner = (q) => ({ x: q.x + q.pad.left, y: q.y + q.pad.top, w: q.w - q.pad.left - q.pad.right, h: q.h - q.pad.top - q.pad.bottom });
    const edge = (r, e) => (e === 'left' ? r.x : e === 'right' ? r.x + r.w - 1 : e === 'top' ? r.y : e === 'bottom' ? r.y + r.h - 1 : e === 'horizontalCenter' ? mid(r.x, r.x + r.w - 1) : mid(r.y, r.y + r.h - 1));
    function hang(q, kids, i, area, done, busy) {
      if (done.has(q) || busy.has(q)) return; busy.add(q);
      let h = false, v = false;
      for (const [e, [hook, to]] of Object.entries(q.a)) {
        const other = hook === 'parent' ? null : hook === 'prev' ? kids[i - 1] : hook === 'next' ? kids[i + 1] : kids.find((k) => k.n.id === hook);
        if (hook !== 'parent') { if (!other) continue; hang(other, kids, kids.indexOf(other), area, done, busy); }
        const at = edge(other || area, to);
        if (e === 'horizontalCenter') { q.x += at + q.m.left - q.m.right - edge(q, e); h = true; } else if (e === 'verticalCenter') { q.y += at + q.m.top - q.m.bottom - edge(q, e); v = true; } else if (e === 'left') { const x = at + q.m.left; if (h) q.w += q.x - x; q.x = x; h = true; } else if (e === 'top') { const y = at + q.m.top; if (v) q.h += q.y - y; q.y = y; v = true; } else if (e === 'right') { const r = at - q.m.right; if (h) q.w = r - q.x + 1; else q.x = r - q.w + 1; h = true; } else if (e === 'bottom') { const b = at - q.m.bottom; if (v) q.h = b - q.y + 1; else q.y = b - q.h + 1; v = true; }
      }
      done.add(q); busy.delete(q); fit(q);
    }
    function place(q) {
      const r = inner(q), L = q.lay, kids = q.kids, seen = kids.filter((k) => !k.gone);
      if (!L) { const done = new Set(), busy = new Set(); kids.forEach((k, i) => { if (!Object.keys(k.a).length) { k.x = r.x + k.m.left; k.y = r.y + k.m.top; k.loose = true; fit(k); done.add(k); } }); kids.forEach((k, i) => hang(k, kids, i, r, done, busy)); } else if (L.type === 'grid') {
        const c = two(L['cell-size']), cw = num(L['cell-width'], c[0] || 16), ch = num(L['cell-height'], c[1] || c[0] || 16), s0 = num(L['cell-spacing']), cols = Math.max(1, yes(L.flow) && cw > 0 ? Math.trunc((r.w + s0) / (cw + s0)) : num(L['num-columns'], 1)), s = yes(L['auto-spacing']) && cols > 1 ? Math.trunc((r.w - cols * cw) / (cols - 1)) : s0; let end = 0;
        seen.forEach((k, i) => { const x = (i % cols) * (cw + s), y = Math.trunc(i / cols) * (ch + s); end = y + ch; k.x = r.x + x + k.m.left; k.y = r.y + y + k.m.top; k.w = cw - k.m.left - k.m.right; k.h = ch - k.m.top - k.m.bottom; fit(k); });
        if (yes(L['fit-children'])) q.h = end + q.pad.top + q.pad.bottom;
      } else {
        const row = L.type === 'horizontalBox', s = num(L.spacing), back = yes(L[row ? 'align-right' : 'align-bottom']), list = back ? [...seen].reverse() : seen; let at = back ? (row ? r.x + r.w - 1 : r.y + r.h - 1) : row ? r.x : r.y, all = 0;
        for (const k of list) {
          const al = String(k.n.props['text-align'] || '').toLowerCase(), fixed = yes(k.n.props['fixed-size']);
          if (row) { if (!fixed) { k.h = r.h - k.m.top - k.m.bottom; k.y = r.y + Math.trunc((r.h - k.h) / 2); } else k.y = al.includes('top') ? r.y + k.m.top : al.includes('bottom') ? Math.max(r.y, r.y + r.h - 1 - k.h - k.m.bottom) : Math.max(r.y, r.y + Math.trunc((r.h - k.m.top - k.h - k.m.bottom) / 2)); fit(k); const g = back ? -(k.m.right + k.w) : k.m.left; at += g; k.x = at; const f = back ? -k.m.left - Math.abs(s) : k.w + k.m.right + s; at += f; all += g + f; } else { if (!fixed) { k.w = r.w - k.m.left - k.m.right; k.x = r.x + Math.trunc((r.w - k.w) / 2); } else k.x = al.includes('left') ? r.x + k.m.left : Math.max(r.x, r.x + Math.trunc((r.w - k.m.left - k.w - k.m.right) / 2)); fit(k); const g = back ? -(k.m.bottom + k.h) : k.m.top; at += g; k.y = at; const f = back ? -k.m.top - Math.abs(s) : k.h + k.m.bottom + s; at += f; all += g + f; }
        }
        if (yes(L['fit-children'])) { if (row) q.w = all - s + q.pad.left + q.pad.right; else q.h = all - s + q.pad.top + q.pad.bottom; }
      }
      kids.forEach(place);
    }
    const root = make(tree, null), screen = { x: 0, y: 0, w: o.w, h: o.h, pad: { top: 0, right: 0, bottom: 0, left: 0 }, kids: [root], lay: null, n: { layout: {}, props: {} } };
    if (!Object.keys(root.a).length) { root.a = { horizontalCenter: ['parent', 'horizontalCenter'], verticalCenter: ['parent', 'verticalCenter'] }; root.free = true; }
    if (root.w <= 0) root.w = Math.min(320, o.w); if (root.h <= 0) root.h = root.n.children.length ? 200 : 20;
    const all = []; (function list(q) { all.push(q); q.kids.forEach(list); })(root);
    const fitAll = () => all.forEach(fit); fitAll();
    let mark = ''; for (let i = 0; i < 12; i++) { place(screen); const m = all.map((q) => `${q.x},${q.y},${q.w},${q.h}`).join(';'); if (m === mark) break; mark = m; }
    return { root, all };
  }

  // ---------------------------------------------------------------- what is wrong with it
  /** rows {at, id, kind, more}: a widget past its parent, a text wider or taller than its place, a button too small for a finger, a window larger than the screen */
  function faults(res, o) {
    const out = [], shown = (q) => !q.gone && (!q.up || shown(q.up)), add = (q, kind, more) => out.push({ q, key: `${kind}:${(function path(k) { return k.up ? `${path(k.up)}.${k.up.kids.indexOf(k)}` : ''; })(q)}`, id: q.n.id || q.n.tag, kind, more });
    for (const q of res.all) {
      if (!shown(q)) continue;
      if (!q.up) { if (q.w > o.w || q.h > o.h) add(q, 'screen', `${q.w} x ${q.h}`); continue; }
      const u = q.up, scrolls = (function up(k) { return k && (k.n.cls === 'UIScrollArea' || (k.lay && !k.n.children.length) || up(k.up)); })(u);
      if (q.w <= 0 || q.h <= 0) { if (Object.keys(q.a).length > 1 && (q.w < 0 || q.h < 0)) add(q, 'none', ''); continue; }
      if (!scrolls && (q.x < u.x || q.y < u.y || q.x + q.w > u.x + u.w || q.y + q.h > u.y + u.h)) add(q, 'out', `${Math.max(u.x - q.x, q.x + q.w - u.x - u.w, u.y - q.y, q.y + q.h - u.y - u.h)} px`);
      if (q.text && q.lines.length && !/UITextEdit|UICheckBox/.test(q.n.cls)) { const b = box(q.font, q.lines), over = b.w - (q.w - q.off[0]), tall = b.h - q.h; if (over > 0) add(q, 'wide', `${over} px`); else if (q.wrap && tall > 3) add(q, 'tall', `${tall} px`); }
      if (o.phone && q.n.cls === 'UIButton' && (q.w < 32 || q.h < 28)) add(q, 'finger', `${q.w} x ${q.h}`);
    }
    return out;
  }
  const api = { layout, faults, sides, anchors, wrap, width, box, code, num, two };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else window.ForgeWindowLayout = api;
})();
