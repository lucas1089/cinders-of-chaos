/* A small page for Node: enough of a document to run the Forge's real index.html and scripts in a test, with no browser. It knows
   elements, attributes, the fields' values, the selectors our scripts use, and events that go up. It draws nothing. */
'use strict';
const VOID = new Set(['input', 'br', 'hr', 'img', 'meta', 'link', 'source', 'col', 'wbr']);
const NAMED = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: '\u00a0', times: '×', middot: '·', rarr: '→', larr: '←', hellip: '…' };
const plain = (s) => s.replace(/&(#x?[0-9a-fA-F]+|\w+);/g, (all, n) => (n[0] === '#' ? String.fromCodePoint(n[1] === 'x' ? parseInt(n.slice(2), 16) : Number(n.slice(1))) : NAMED[n] || all));
const escaped = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const nothing = () => new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => 0 : k === 'then' ? undefined : k === 'data' ? [] : nothing()), set: () => true, apply: () => nothing(), construct: () => nothing() });

class Element {
  constructor(doc, tag) {
    this.ownerDocument = doc; this.localName = tag; this.tagName = tag.toUpperCase(); this.attrs = new Map(); this.childNodes = []; this.parentNode = null; this.style = { setProperty() {}, removeProperty() {} }; this.heard = {};
    this.width = 0; this.height = 0; this.scrollTop = 0; this.scrollLeft = 0; this.clientWidth = 800; this.clientHeight = 600; this.offsetWidth = 800; this.offsetHeight = 600; this.selectionStart = 0; this.selectionEnd = 0;
    this.dataset = new Proxy({}, { get: (_, k) => (typeof k === 'string' ? this.attrs.get(this.dash(k)) : undefined), set: (_, k, v) => { this.attrs.set(this.dash(k), String(v)); return true; }, has: (_, k) => this.attrs.has(this.dash(k)), deleteProperty: (_, k) => { this.attrs.delete(this.dash(k)); return true; },
      ownKeys: () => [...this.attrs.keys()].filter((k) => k.startsWith('data-')).map((k) => k.slice(5).replace(/-(\w)/g, (a, c) => c.toUpperCase())), getOwnPropertyDescriptor: () => ({ enumerable: true, configurable: true }) });
    const names = () => (this.attrs.get('class') || '').split(/\s+/).filter(Boolean), put = (l) => this.attrs.set('class', [...new Set(l)].join(' '));
    this.classList = { contains: (c) => names().includes(c), add: (...c) => put([...names(), ...c]), remove: (...c) => put(names().filter((q) => !c.includes(q))),
      toggle: (c, on) => { const want = on === undefined ? !names().includes(c) : Boolean(on); put(want ? [...names(), c] : names().filter((q) => q !== c)); return want; } };
  }
  dash(k) { return 'data-' + k.replace(/[A-Z]/g, (c) => '-' + c.toLowerCase()); }
  get id() { return this.attrs.get('id') || ''; } set id(v) { this.attrs.set('id', v); }
  get className() { return this.attrs.get('class') || ''; } set className(v) { this.attrs.set('class', v); }
  get children() { return this.childNodes.filter((c) => c instanceof Element); }
  get firstElementChild() { return this.children[0] || null; } get lastElementChild() { return this.children.slice(-1)[0] || null; }
  get parentElement() { return this.parentNode; }
  get isConnected() { let e = this; while (e.parentNode) e = e.parentNode; return e === this.ownerDocument.documentElement; }
  get offsetParent() { return this.isConnected ? this.parentNode : null; }
  get nextElementSibling() { const l = this.parentNode ? this.parentNode.children : []; return l[l.indexOf(this) + 1] || null; }
  get textContent() { return this.childNodes.map((c) => (typeof c === 'string' ? c : c.textContent)).join(''); }
  set textContent(v) { this.empty(); if (String(v)) this.childNodes = [String(v)]; } get innerText() { return this.textContent; } set innerText(v) { this.textContent = v; }
  get innerHTML() { return this.childNodes.map((c) => (typeof c === 'string' ? escaped(c) : c.outerHTML)).join(''); }
  set innerHTML(v) { this.empty(); parse(this, String(v)); }
  get outerHTML() { return `<${this.localName}${[...this.attrs].map(([k, v]) => ` ${k}="${escaped(v)}"`).join('')}>${VOID.has(this.localName) ? '' : this.innerHTML + `</${this.localName}>`}`; }
  empty() { const d = this.ownerDocument; if (d.activeElement !== this && this.contains(d.activeElement)) d.activeElement = d.body; this.childNodes.forEach((c) => { if (c instanceof Element) c.parentNode = null; }); this.childNodes = []; }
  flag(k) { return this['_' + k] === undefined ? this.attrs.has(k) : this['_' + k]; }
  get checked() { return this.flag('checked'); } set checked(v) { this._checked = Boolean(v); } get disabled() { return this.flag('disabled'); } set disabled(v) { this._disabled = Boolean(v); }
  get selected() { return this.flag('selected'); } set selected(v) { this._selected = Boolean(v); } get hidden() { return this.flag('hidden'); } set hidden(v) { this._hidden = Boolean(v); } get open() { return this.flag('open'); } set open(v) { this._open = Boolean(v); }
  get type() { return this.attrs.get('type') || (this.localName === 'input' ? 'text' : ''); } set type(v) { this.attrs.set('type', v); } get name() { return this.attrs.get('name') || ''; } get title() { return this.attrs.get('title') || ''; } set title(v) { this.attrs.set('title', v); }
  get placeholder() { return this.attrs.get('placeholder') || ''; } set placeholder(v) { this.attrs.set('placeholder', v); }
  get options() { return this.querySelectorAll('option'); } get selectedOptions() { const o = this.options.filter((q) => q.selected); return o.length ? o.slice(-1) : this.options.slice(0, 1); } get selectedIndex() { return this.options.indexOf(this.selectedOptions[0]); }
  get value() {
    if (this.localName === 'select') return this.selectedOptions[0] ? this.selectedOptions[0].value : ''; if (this._value !== undefined) return this._value;
    if (this.localName === 'textarea') return this.textContent.replace(/^\n/, ''); if (this.localName === 'option') return this.attrs.has('value') ? this.attrs.get('value') : this.textContent; return this.attrs.get('value') || '';
  }
  set value(v) { if (this.localName === 'select') this.options.forEach((o) => { o.selected = o.value === String(v); }); else this._value = String(v); }
  getAttribute(k) { return this.attrs.has(k) ? this.attrs.get(k) : null; } setAttribute(k, v) { this.attrs.set(k, String(v)); } hasAttribute(k) { return this.attrs.has(k); } removeAttribute(k) { this.attrs.delete(k); }
  toggleAttribute(k, on) { if (on === undefined ? !this.attrs.has(k) : on) this.attrs.set(k, ''); else this.attrs.delete(k); }
  contains(e) { while (e) { if (e === this) return true; e = e.parentNode; } return false; }
  appendChild(c) { if (c instanceof Element) { c.remove(); c.parentNode = this; } this.childNodes.push(c); return c; } append(...l) { l.forEach((c) => this.appendChild(c)); } prepend(c) { this.appendChild(c); this.childNodes.unshift(this.childNodes.pop()); }
  insertBefore(c, at) { this.appendChild(c); this.childNodes.pop(); const i = this.childNodes.indexOf(at); this.childNodes.splice(i < 0 ? this.childNodes.length : i, 0, c); return c; } replaceChildren(...l) { this.empty(); this.append(...l); }
  insertAdjacentHTML(where, html) { const t = new Element(this.ownerDocument, 'div'); parse(t, html); const l = t.childNodes.slice(), to = /^before(begin)|^afterend/.test(where) ? this.parentNode : this; if (/begin$/.test(where)) l.reverse().forEach((c) => (to === this ? this.prepend(c) : to.insertBefore(c, this))); else l.forEach((c) => to.appendChild(c)); }
  remove() { if (this.parentNode) { this.parentNode.childNodes = this.parentNode.childNodes.filter((c) => c !== this); this.parentNode = null; } }
  matches(sel) { return sel.split(',').some((one) => fits(this, steps(one))); }
  closest(sel) { let e = this; while (e) { if (e.matches(sel)) return e; e = e.parentNode; } return null; }
  querySelectorAll(sel) { const out = [], all = sel.split(',').map(steps), walk = (e) => e.children.forEach((c) => { if (all.some((s) => fits(c, s))) out.push(c); walk(c); }); walk(this); return out; }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  addEventListener(n, fn) { (this.heard[n] = this.heard[n] || []).push(fn); } removeEventListener(n, fn) { this.heard[n] = (this.heard[n] || []).filter((f) => f !== fn); }
  dispatchEvent(ev) { fire(this, ev.type, ev); return true; }
  focus() { const d = this.ownerDocument; if (d.activeElement === this) return; const was = d.activeElement; d.activeElement = this; if (was && was !== d.body) { fire(was, 'blur', {}, true); fire(was, 'focusout', { relatedTarget: this }); } fire(this, 'focus', {}, true); fire(this, 'focusin'); }
  blur() { const d = this.ownerDocument; if (d.activeElement !== this) return; d.activeElement = d.body; fire(this, 'blur', {}, true); fire(this, 'focusout'); }
  click() { if (!this.disabled) fire(this, 'click'); }
  getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600, width: 800, height: 600, x: 0, y: 0 }; }
  getContext() { return nothing(); } toDataURL() { return 'data:,'; } scrollIntoView() {} scrollTo() {} select() {} setSelectionRange(a, b) { this.selectionStart = a; this.selectionEnd = b; } setPointerCapture() {} releasePointerCapture() {} animate() { return nothing(); } play() { return Promise.resolve(); } pause() {} load() {}
}
function parse(top, html) {
  let at = top, i = 0; const doc = top.ownerDocument, tag = /<!--[\s\S]*?-->|<!\w[^>]*>|<(\/?)([a-zA-Z][\w-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>/g; let m;
  while ((m = tag.exec(html))) {
    if (m.index > i) at.childNodes.push(plain(html.slice(i, m.index))); i = tag.lastIndex; if (!m[2]) continue;
    const name = m[2].toLowerCase();
    if (m[1]) { let e = at; while (e !== top && e.localName !== name) e = e.parentNode; if (e !== top) at = e.parentNode; continue; }
    if (at.localName === 'option' && (name === 'option' || name === 'optgroup')) at = at.parentNode;
    const e = new Element(doc, name); for (const a of m[3].matchAll(/([^\s=/"']+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"']+)))?/g)) e.attrs.set(a[1].toLowerCase(), plain(a[2] !== undefined ? a[2] : a[3] !== undefined ? a[3] : a[4] || ''));
    e.parentNode = at; at.childNodes.push(e);
    if (name === 'script' || name === 'style') { const end = html.indexOf(`</${name}`, i); e.childNodes = [html.slice(i, end)]; tag.lastIndex = i = html.indexOf('>', end) + 1; } else if (!VOID.has(name) && !/\/$/.test(m[3])) at = e;
  }
  if (i < html.length) at.childNodes.push(plain(html.slice(i)));
}
const known = new Map();
/** a selector cut into [how, test] from the right: tags, #id, .class, [a], [a="b"], :not(), :checked, :disabled, with space and > */
function steps(sel) {
  if (known.has(sel)) return known.get(sel);
  const out = []; let how = ' ';
  for (const part of sel.trim().replace(/\s*>\s*/g, ' > ').match(/(?:\[[^\]]*\]|\([^)]*\)|[^\s])+/g)) { if (part === '>') { how = '>'; continue; } out.unshift([how, one(part)]); how = ' '; }
  known.set(sel, out); return out;
}
function one(part) {
  const tests = [];
  for (const m of part.matchAll(/#([\w-]+)|\.([\w-]+)|\[([\w-]+)(?:([\^$*]?=)"?([^"\]]*)"?)?\]|:not\(([^)]*)\)|:([\w-]+)(?:\([^)]*\))?|([\w-]+|\*)/g)) {
    if (m[1]) tests.push((e) => e.id === m[1]); else if (m[2]) tests.push((e) => e.classList.contains(m[2]));
    else if (m[3]) tests.push((e) => { const v = e.attrs.get(m[3]); return v !== undefined && (!m[4] || (m[4] === '=' ? v === m[5] : m[4] === '^=' ? v.startsWith(m[5]) : m[4] === '$=' ? v.endsWith(m[5]) : v.includes(m[5]))); });
    else if (m[6]) { const no = one(m[6]); tests.push((e) => !no(e)); } else if (m[7]) tests.push((e) => (m[7] === 'checked' ? e.checked || (e.localName === 'option' && e.selected) : m[7] === 'disabled' ? e.disabled : m[7] === 'first-child' ? !e.parentNode || e.parentNode.children[0] === e : false));
    else if (m[8] !== '*') tests.push((e) => e.localName === m[8].toLowerCase());
  }
  return (e) => tests.every((t) => t(e));
}
function fits(e, list) {
  if (!list[0][1](e)) return false;
  const rest = list.slice(1); if (!rest.length) return true; const how = list[0][0];
  for (let p = e.parentNode; p; p = p.parentNode) { if (fits(p, rest)) return true; if (how === '>') return false; }
  return false;
}
/** an event on an element and on all it lies in, to the window */
function fire(el, type, more, still) {
  let stop = false; const ev = Object.assign({ type, target: el, bubbles: true, defaultPrevented: false, button: 0 }, more, { preventDefault() { ev.defaultPrevented = true; }, stopPropagation() { stop = true; }, stopImmediatePropagation() { stop = true; } }), win = el.ownerDocument.defaultView;
  for (let e = el; e && !stop; e = still ? null : e.parentNode) { ev.currentTarget = e; for (const fn of [e['on' + type], ...(e.heard[type] || [])]) if (fn && !stop) fn.call(e, ev); }
  if (!still && !stop && win) win.tell(type, ev);
  return ev;
}
function makeDocument(html) {
  const doc = { heard: {}, hidden: false, visibilityState: 'visible', title: '' }; doc.documentElement = new Element(doc, 'html'); parse(doc.documentElement, html.replace(/<\/?html[^>]*>/g, ''));
  doc.body = doc.documentElement.querySelector('body'); doc.head = doc.documentElement.querySelector('head'); doc.activeElement = doc.body;
  Object.assign(doc, { createElement: (t) => new Element(doc, t.toLowerCase()), createTextNode: (t) => String(t), getElementById: (id) => { const find = (e) => { for (const c of e.childNodes) { if (typeof c === 'string') continue; if (c.attrs.get('id') === id) return c; const got = find(c); if (got) return got; } return null; }; return find(doc.documentElement); }, querySelector: (s) => doc.documentElement.querySelector(s), querySelectorAll: (s) => doc.documentElement.querySelectorAll(s),
    addEventListener: (n, fn) => { (doc.heard[n] = doc.heard[n] || []).push(fn); }, removeEventListener: () => {}, createTreeWalker: () => ({ nextNode: () => null }), execCommand: () => true });
  return doc;
}

const fs = require('fs'), path = require('path'), vm = require('vm');
const STATIC = path.join(__dirname, 'static'), html = fs.readFileSync(path.join(STATIC, 'index.html'), 'utf8');
const files = [...html.matchAll(/<script src="\/static\/([\w.]+)"/g)].map((m) => m[1]), scripts = files.map((f) => new vm.Script(fs.readFileSync(path.join(STATIC, f), 'utf8'), { filename: f }));
const sleep = (ms) => new Promise((r) => { setTimeout(r, ms); });
const SAFE = /^\/api\/(editor\/|studio\/(facts|picture)$|plan\/\w+\/(play|diff|judge|suggest|fit)$|(monsters|items|spells|npcs|map|texts)\/(diff|validate)$)/; // what a page asks with POST and writes nothing

/** the Forge's page, started: every script of index.html runs in it. The server at `URL0` only answers; a write is answered by the case */
async function openPage(URL0) {
  const document = makeDocument(html), heard = {}, routes = [], calls = [], asked = [], store = new Map();
  const w = { document, console: Object.assign({}, console, { error: () => {} }), setTimeout, clearTimeout, setInterval: () => 0, clearInterval() {}, requestAnimationFrame: (f) => setTimeout(() => f(performance.now()), 0), cancelAnimationFrame: clearTimeout, performance, URL, URLSearchParams, Blob, FormData: class { constructor(f) { this.f = f; } * [Symbol.iterator]() { for (const e of this.f.querySelectorAll('input,select,textarea')) if (e.name) yield [e.name, e.value]; } get(n) { const e = this.f.querySelector(`[name="${n}"]`); return e ? e.value : null; } },
    localStorage: { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => { store.set(k, String(v)); }, removeItem: (k) => { store.delete(k); } }, navigator: { userAgent: 'node', clipboard: { writeText: async () => {} } }, location: { href: URL0 + '/', origin: URL0, hash: '', search: '', reload() {} }, history: { replaceState() {}, pushState() {} },
    matchMedia: () => ({ matches: false, addEventListener() {}, addListener() {} }), getComputedStyle: () => ({ getPropertyValue: () => '' }), devicePixelRatio: 1, innerWidth: 1280, innerHeight: 800, scrollX: 0, scrollY: 0, scrollTo() {}, scroll() {}, open() {}, alert() {}, btoa, atob, TextEncoder, TextDecoder, AbortController, structuredClone, Uint8Array, Uint8ClampedArray, crypto: globalThis.crypto,
    addEventListener: (n, fn) => { (heard[n] = heard[n] || []).push(fn); }, removeEventListener: (n, fn) => { heard[n] = (heard[n] || []).filter((f) => f !== fn); }, tell: (n, ev) => (heard[n] || []).forEach((fn) => fn(ev)), dispatchEvent: (ev) => w.tell(ev.type, ev), Event: class { constructor(type, o) { Object.assign(this, { type }, o); } }, CustomEvent: class { constructor(type, o) { Object.assign(this, { type }, o); } },
    Node: { TEXT_NODE: 3, ELEMENT_NODE: 1 }, NodeFilter: { SHOW_TEXT: 4, SHOW_ELEMENT: 1 }, CSS: { escape: (s) => s }, Image: class { set src(v) { this._s = v; setTimeout(() => { this.complete = true; this.naturalWidth = this.width = 32; this.naturalHeight = this.height = 32; if (this.onload) this.onload({}); }, 0); } get src() { return this._s; } decode() { return Promise.resolve(); } addEventListener(n, f) { this['on' + n] = f; } }, OffscreenCanvas: class { constructor(a, b) { this.width = a; this.height = b; } getContext() { return nothing(); } }, Path2D: class { rect() {} moveTo() {} lineTo() {} closePath() {} arc() {} }, ImageData: class {}, createImageBitmap: async () => ({ width: 32, height: 32, close() {} }),
    CanvasRenderingContext2D: class { fillText() {} strokeText() {} measureText() { return { width: 10 }; } },
    HTMLElement: document.body.constructor, Element: document.body.constructor, MutationObserver: class { observe() {} disconnect() {} takeRecords() { return []; } }, ResizeObserver: class { observe() {} disconnect() {} }, IntersectionObserver: class { observe() {} disconnect() {} unobserve() {} }, Audio: class { play() { return Promise.resolve(); } pause() {} addEventListener() {} }, BroadcastChannel: undefined };
  w.window = w; w.self = w; w.answer = true; w.confirm = (t) => { asked.push(t); return w.answer; }; w.prompt = () => null; document.defaultView = w;
  /** route(/part of a url/, fn(url, body, real)): fn gives the answer, or real() asks the server */
  w.fetch = async (url, o = {}) => {
    const u = String(url), body = typeof o.body === 'string' ? JSON.parse(o.body) : o.body, real = async () => {
      if ((o.method || 'GET') !== 'GET' && !SAFE.test(u)) throw new Error('a case must not write: ' + u);
      const r = await fetch(URL0 + u, o); return r;
    };
    calls.push([u, body]); const rule = routes.slice().reverse().find(([re]) => re.test(u)); if (!rule) return real();
    const got = await rule[1](u, body, real); if (got && typeof got.text === 'function') return got;
    return { ok: !(got && got.error), status: got && got.error ? 400 : 200, text: async () => JSON.stringify(got), json: async () => got, blob: async () => new Blob([]), arrayBuffer: async () => new ArrayBuffer(0) };
  };
  const context = vm.createContext(w), p = { w, document, routes, calls, asked, $: (s) => document.querySelector(s), all: (s) => document.querySelectorAll(s) };
  for (const s of scripts) s.runInContext(context);
  p.until = async (fn, what, ms) => { const end = Date.now() + (ms || 60000); for (;;) { let v = null; try { v = fn(); } catch (e) { v = null; } if (v) return v; if (Date.now() > end) throw new Error('waited in vain for ' + what + '; toast: ' + p.$('#toast').textContent); await sleep(20); } };
  p.tab = async (id, sel) => { w.ForgeBridge.switchTab(id); return p.until(() => p.$(sel), `${sel} on ${id}`); };
  p.type = (el, v, type) => { el.focus(); el.value = v; fire(el, type || 'input'); };
  p.change = (el, v) => { el.value = v; fire(el, 'change'); };
  p.route = (re, fn) => routes.push([re, fn]); p.open = (id) => !p.$('#' + id).classList.contains('hidden');
  await p.until(() => w.ForgeBridge && w.ForgeBridge.state.monsters && w.ForgeBridge.state.selectedId, 'the start');
  return p;
}
module.exports = { makeDocument, fire, sleep, openPage };
