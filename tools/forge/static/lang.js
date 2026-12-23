/* The Forge in English (O1105). The pages are written in Portuguese; this file swaps what they show, with the table lang_en.json made
   for tools/forge/lang_scan.py: a text node or a tooltip at a time, `{}` standing for a value the page put in. Portuguese again puts
   the original back. What the user types, code and diffs are never touched. Runs in Node too (lang_test.js). */
(function (root) {
  'use strict';
  const SHOWN = ['title', 'placeholder', 'aria-label', 'data-tip', 'alt', 'label'], SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'PRE', 'CODE']);
  const quote = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), letters = (s) => (s.match(/[A-Za-zÀ-ÿ]/g) || []).length;

  /* the translator of a table: text -> English, or the text itself */
  function reader(table) {
    const exact = new Map(), shapes = [], seen = new Map();
    for (const [pt, en] of Object.entries(table)) {
      if (!pt.includes('{}')) { exact.set(pt, en); continue; }
      const parts = pt.split('{}'), solid = letters(parts.join(''));
      if (solid < 2) continue; // "{} x {}" says nothing about the language
      const key = parts.slice().sort((a, b) => letters(b) - letters(a))[0]; // looked for first: a regex only runs where it can match
      const edge = (x) => x.replace(/^(\{\d?\}|\s)+|(\{\d?\}|\s)+$/g, ''), bare = edge(pt); // the value at an end can be an icon or a tag: the text stands alone
      if (!bare.includes('{') && letters(bare) > 1 && !(bare in table) && edge(en) && !edge(en).includes('{')) exact.set(bare, edge(en));
      shapes.push({ key, solid, re: new RegExp('^' + parts.map(quote).join('([^]*?)') + '$'), en });
    }
    shapes.sort((a, b) => b.solid - a.solid);
    function one(text, deep) {
      if (exact.has(text)) return exact.get(text);
      for (const s of shapes) {
        const m = text.includes(s.key) && s.re.exec(text);
        if (!m) continue;
        let k = 0;
        const value = (i) => { const v = m[i] || ''; return deep < 3 ? spaced(v, deep + 1) : v; };
        if (s.solid < 4 && s.en[0] === '{' && !m.slice(1).every((v) => /^[\d.,%\s]+$/.test(v))) continue; // "{} de {}" is for "3 de 8", not for "Moedas de platina"
        // "Andar {}" is a text for "Andar 7", not for the title "Andar mais fluido": a short frame wants a value, not the rest of a sentence
        if (s.solid < 12 && m.slice(1).some((v) => /^[a-zà-ÿ]\S* /.test(v) && value(m.indexOf(v)) === v)) continue;
        return s.en.replace(/\{(\d?)\}/g, (_, n) => value(n ? Number(n) : (k += 1)));
      }
      return text;
    }
    /* keeps the blanks round a text; a text of several sentences the page glued together goes sentence by sentence */
    function spaced(text, deep) {
      const m = /^(\s*)([^]*?)(\s*)$/.exec(text), core = m[2].replace(/\s+/g, ' ');
      if (!letters(core)) return text;
      let out = one(core, deep);
      if (out === core && /[.!?] /.test(core)) out = core.split(/(?<=[.!?]) /).map((q) => one(q, deep)).join(' ');
      if (out === core && core.includes(' · ')) out = core.split(' · ').map((q) => one(q, deep)).join(' · ');
      return out === core ? text : m[1] + out + m[3];
    }
    return (text) => {
      if (!seen.has(text)) { if (seen.size > 20000) seen.clear(); seen.set(text, spaced(text, 0)); }
      return seen.get(text);
    };
  }

  if (typeof module !== 'undefined' && module.exports) { module.exports = { reader }; return; }

  const doc = root.document, was = new WeakMap(); // node -> {what: [original, shown]}
  let read = null, table = null, want = 'pt-BR';
  function swap(node, what, get, set) {
    const now = get(), kept = was.get(node) || {}, old = kept[what];
    const src = old && old[1] === now ? old[0] : now; // a text the page wrote since then is a new original
    const out = read ? read(src) : src;
    if (out !== now) set(out);
    if (out !== src || old) { kept[what] = [src, out]; was.set(node, kept); }
  }
  function visit(node) {
    if (node.nodeType === 3) { if (node.data.trim()) swap(node, '#', () => node.data, (v) => { node.data = v; }); return; }
    if (node.nodeType !== 1 || SKIP.has(node.tagName)) return;
    for (const a of SHOWN) if (node.hasAttribute(a)) swap(node, a, () => node.getAttribute(a), (v) => node.setAttribute(a, v));
    for (let c = node.firstChild; c; c = c.nextSibling) visit(c);
  }
  const free = (n) => { for (let e = n.nodeType === 1 ? n : n.parentElement; e; e = e.parentElement) if (SKIP.has(e.tagName)) return false; return true; };
  const eye = new MutationObserver((list) => {
    for (const m of list) {
      if (m.type === 'childList') m.addedNodes.forEach((n) => { if (free(n)) visit(n); }); else if (free(m.target)) {
        if (m.type === 'characterData') visit(m.target); else swap(m.target, m.attributeName, () => m.target.getAttribute(m.attributeName) || '', (v) => m.target.setAttribute(m.attributeName, v));
      }
    }
    eye.takeRecords(); // our own writes
  });
  for (const name of ['confirm', 'alert']) { const real = root[name].bind(root); root[name] = (text) => real(read ? read(String(text)) : text); }

  for (const name of ['fillText', 'strokeText', 'measureText']) { // the words drawn on the maps and charts
    const P = root.CanvasRenderingContext2D.prototype, real = P[name];
    P[name] = function (text, ...rest) { return real.call(this, read ? read(String(text)) : text, ...rest); };
  }

  async function set(lang) {
    want = lang;
    if (lang === 'en' && !table) table = await (await fetch('/static/lang_en.json')).json();
    if (want !== lang) return; // switched back while it loaded
    read = lang === 'en' ? reader(table) : null;
    eye.disconnect(); visit(doc.body);
    if (read) eye.observe(doc.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: SHOWN });
  }
  root.ForgeLang = { set };
}(typeof window === 'undefined' ? globalThis : window));
