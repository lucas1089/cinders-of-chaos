/* Monster lab of the Forge (O1348): the loot table of the open monster, unsaved changes included, rolled over many kills by the server's rule, and
 * two or three monsters side by side. The rules are pure and run in node (monlab_test.js); nothing here saves. */
(function (root) {
  'use strict';
  const COINS = { 2148: 1, 2152: 100, 2160: 10000 }, TOP = 100000;
  const num = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
  /** mulberry32: the same seed gives the same kills */
  function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  /** the rows the server rolls: the monster's own and the ones scripts add at the start; `prices` id -> [name, gold] */
  function rows(loot, added, prices, rate) {
    const one = (r, from) => {
      const id = num(r.id), chance = num(r.chance), known = (prices || {})[id], max = Math.max(1, Math.floor(num(r.countmax) || 1));
      if (id <= 0 || chance <= 0) return null;
      return { id, name: (known && known[0]) || r.comment || r.name || `item ${id}`, p: Math.min(1, chance * Math.max(0, rate) / TOP), max, min: Math.max(1, Math.min(max, Math.floor(num(r.countmin) || 1))), gold: COINS[id] || (known ? known[1] : num(r.price)), from };
    };
    return [...(loot || []).map((r) => one(r, '')), ...(added || []).map((r) => one(r, r.source || 'script'))].filter(Boolean);
  }
  /** how many kills in a row of misses come before a hit with chance p: one draw for the whole gap, so a rare row costs nothing */
  const gap = (p, r) => (p >= 1 ? 0 : Math.floor(Math.log(1 - r()) / Math.log(1 - p)));
  /** `kills` kills: for each row how often it dropped, pieces, gold and the longest wait; the gold of the whole run */
  function run(list, kills, seed) {
    const r = rng(seed), out = list.map((q) => ({ hits: 0, pieces: 0, gold: 0, wait: 0 })); let gold = 0;
    list.forEach((q, i) => {
      const o = out[i]; let at = -1;
      for (;;) {
        const g = gap(q.p, r), next = at + 1 + g;
        if (next >= kills) { o.wait = Math.max(o.wait, kills - 1 - at); break; }
        o.wait = Math.max(o.wait, g); at = next; o.hits++;
        const n = q.min + Math.floor(r() * (q.max - q.min + 1)); o.pieces += n; o.gold += n * q.gold;
      }
      gold += o.gold;
    });
    return { rows: out, gold };
  }
  /** one shown run, and `times` more for what luck does to the gold: the run only one in ten is worse than, the middle and the top */
  function simulate(list, kills, seed, times) {
    const first = run(list, kills, seed), golds = [first.gold];
    for (let t = 1; t < (times || 200); t++) golds.push(run(list, kills, seed + t * 7919).gold);
    golds.sort((a, b) => a - b); const at = (q) => golds[Math.min(golds.length - 1, Math.floor(q * golds.length))];
    return { kills, seed, gold: first.gold, low: at(0.1), mid: at(0.5), high: at(0.9), each: list.reduce((s, q) => s + q.p * (q.min + q.max) / 2 * q.gold, 0),
      rows: list.map((q, i) => Object.assign({}, q, first.rows[i], { every: 1 / q.p, none: Math.pow(1 - q.p, kills) })) };
  }
  /** the facts of one monster as the comparison shows them; `d` is /api/monsters/detail, `model` the open one with its changes */
  function facts(d, model) {
    const m = model || d.model, def = m.defenses || {}, hp = num((m.health || {}).max), hit = (a) => Math.max(Math.abs(num(a.min)), Math.abs(num(a.max)));
    const atk = (m.attacks || []).filter((a) => hit(a) > 0), rate = d.rate_loot || 1, list = rows(m.loot, d.added_loot, d.prices, rate);
    // what the attacks would deal a second if every one that fires hits: interval and chance as the file says
    const dps = atk.reduce((s, a) => s + (Math.abs(num(a.min)) + Math.abs(num(a.max))) / 2 * Math.min(100, num(a.chance) || 100) / 100 / Math.max(0.2, (num(a.interval) || 2000) / 1000), 0);
    const heal = (def.spells || []).filter((a) => /heal/i.test(a.name || '')).reduce((s, a) => s + (Math.abs(num(a.min)) + Math.abs(num(a.max))) / 2 * Math.min(100, num(a.chance) || 100) / 100 / Math.max(0.2, (num(a.interval) || 2000) / 1000), 0);
    const xp = num((m.root || {}).experience), gold = list.reduce((s, q) => s + q.p * (q.min + q.max) / 2 * q.gold, 0), some = 1 - list.reduce((s, q) => s * (1 - q.p), 1);
    return { name: (m.root || {}).name || d.meta.name, level: d.meta.level || 0, hp, xp, speed: num((m.root || {}).speed), armor: num(def.armor), defense: num(def.defense), attacks: atk.length, hit: Math.max(0, ...atk.map(hit)), dps, heal, gold, rows: list.length, some, xphp: hp ? xp / hp : 0, goldhp: hp ? gold / hp * 1000 : 0, elements: (m.elements || []).filter((e) => num(e.value)).map((e) => [String(e.key).replace(/Percent$/i, ''), num(e.value)]), readonly: !d.editable };
  }
  const pure = { rng, rows, run, simulate, facts };
  if (typeof module !== 'undefined' && module.exports) { module.exports = pure; return; }

  const B = () => root.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(s), fmt = (n) => B().fmtNum(Math.round(n));
  const st = { kills: 1000, seed: 1, others: [], got: new Map() };
  const chance = (p) => (p >= 0.995 ? '100%' : p < 0.001 ? '< 0,1%' : `${(p * 100).toFixed(p < 0.1 ? 1 : 0).replace('.', ',')}%`);
  function paint() {
    const el = $('ml-out'), s = B().state; if (!el || !s.detail || !s.model) return;
    const list = rows(s.model.loot, s.detail.added_loot, s.detail.prices, s.detail.rate_loot || 1);
    if (!list.length) { el.innerHTML = '<p class="muted">Sem itens para rolar.</p>'; return; }
    const r = simulate(list, st.kills, st.seed, st.kills > 2000 ? 60 : 200);
    el.innerHTML = `<p><strong class="mono">${fmt(r.gold)}</strong> de ouro em ${fmt(r.kills)} mortes, ${fmt(r.gold / r.kills)} por morte. Com azar ${fmt(r.low)}, no meio ${fmt(r.mid)}, com sorte ${fmt(r.high)}.</p>
      <table class="data-table"><thead><tr><th>Item</th><th>Caiu</th><th>Peças</th><th>Ouro</th><th>Uma vez a cada</th><th>Maior espera</th><th>Chance de não cair nenhum</th></tr></thead><tbody>${
      r.rows.slice().sort((a, b) => a.p - b.p).map((q) => `<tr><td>${esc(q.name)}${q.from ? ` <span class="badge">${esc(q.from)}</span>` : ''}</td><td class="mono">${fmt(q.hits)}</td><td class="mono">${fmt(q.pieces)}</td><td class="mono">${q.gold ? fmt(q.gold) : '<span class="muted">sem preço</span>'}</td><td class="mono">${fmt(Math.max(1, q.every))}</td><td class="mono">${fmt(q.wait)}</td><td class="mono ${q.none > 0.5 ? 'danger' : ''}">${chance(q.none)}</td></tr>`).join('')}</tbody></table>
      <p class="muted">Vale a tabela desta tela, com o que você ainda não gravou, e o que os scripts somam. Orbes, gemas, únicos, raridade e o corte de lixo por nível ficam de fora: eles rolam depois, no servidor.</p>`;
  }
  /** the box under the loot table; forge.js calls it when the tab is drawn and after a change */
  function box(body) {
    const div = document.createElement('div'); div.className = 'section-box';
    div.innerHTML = `<div class="section-head"><h3 class="section-title">Simular mortes</h3><span><select id="ml-kills" class="select" aria-label="Mortes">${[10, 100, 1000, 10000].map((n) => `<option value="${n}" ${n === st.kills ? 'selected' : ''}>${n.toLocaleString('pt-BR')}</option>`).join('')}</select> <button id="ml-again" type="button" class="btn btn-secondary btn-sm">Rolar de novo</button></span></div><div id="ml-out"></div>`;
    body.appendChild(div);
    $('ml-kills').onchange = (e) => { st.kills = Number(e.target.value); paint(); }; $('ml-again').onclick = () => { st.seed = (st.seed % 1e6) + 1; paint(); };
    paint();
  }

  const LINES = [['level', 'Nível'], ['hp', 'Vida'], ['xp', 'Experiência'], ['xphp', 'Experiência por ponto de vida', 2], ['hit', 'Maior golpe'], ['dps', 'Dano por segundo, se tudo acertar'], ['heal', 'Cura por segundo'], ['attacks', 'Ataques'], ['speed', 'Velocidade'], ['armor', 'Armadura'], ['defense', 'Defesa'], ['gold', 'Ouro esperado por morte', 1], ['goldhp', 'Ouro por mil de vida', 1], ['rows', 'Itens no loot'], ['some', 'Chance de cair algo']];
  const ELEMENTS = { physical: 'Resiste a físico', fire: 'Resiste a fogo', ice: 'Resiste a gelo', energy: 'Resiste a energia', earth: 'Resiste a terra', holy: 'Resiste a sagrado', death: 'Resiste a morte' };
  async function compare() {
    const s = B().state; if (!s.detail) return; B().openModal('modal-moncompare');
    const me = facts(s.detail, s.model), list = [me], miss = [];
    for (const id of st.others) { if (!st.got.has(id)) { try { st.got.set(id, (await B().api(`/api/monsters/detail?id=${encodeURIComponent(id)}`)).data); } catch (e) { miss.push(id); continue; } } list.push(facts(st.got.get(id))); }
    const show = (f, k, dec) => (k === 'some' ? chance(f.some) : dec ? f[k].toFixed(dec).replace('.', ',') : fmt(f[k]));
    const ratio = (f, k) => { if (f === me || !me[k] || !f[k]) return ''; const q = f[k] / me[k]; return q > 0.95 && q < 1.05 ? '' : ` <small class="muted">${q < 0.1 ? '< 0,1' : q.toFixed(q < 10 ? 1 : 0).replace('.', ',')}x</small>`; };
    const names = [...new Set(list.flatMap((f) => f.elements.map((e) => e[0])))].sort();
    $('mc-body').innerHTML = `<table class="data-table"><thead><tr><th></th>${list.map((f, i) => `<th>${esc(f.name)}${i ? ` <button type="button" class="btn btn-ghost btn-xs" data-mc-drop="${i - 1}" aria-label="Tirar">×</button>` : ''}</th>`).join('')}</tr></thead><tbody>
      ${LINES.map(([k, label, dec]) => `<tr><td>${label}</td>${list.map((f) => `<td class="mono">${f.readonly && (k === 'dps' || k === 'heal' || k === 'attacks' || k === 'rows' || k === 'some' || k === 'armor' || k === 'defense' || k === 'gold' || k === 'goldhp' || k === 'hit') && !f[k] ? '<span class="muted">não lido</span>' : show(f, k, dec) + (k === 'some' || k === 'level' ? '' : ratio(f, k))}</td>`).join('')}</tr>`).join('')}
      ${names.map((n) => `<tr><td>${esc(ELEMENTS[n] || n)}</td>${list.map((f) => { const e = f.elements.find((q) => q[0] === n); return `<td class="mono">${e ? `${e[1]}%` : '0%'}</td>`; }).join('')}</tr>`).join('')}</tbody></table>${miss.length ? '<p class="danger">Um monstro não abriu.</p>' : ''}<p class="muted">O número pequeno compara com o primeiro. A primeira coluna tem o que você ainda não gravou.</p>`;
    $('mc-body').querySelectorAll('[data-mc-drop]').forEach((b) => { b.onclick = () => { st.others.splice(Number(b.dataset.mcDrop), 1); compare(); }; });
    $('mc-pick').disabled = st.others.length >= 3;
  }
  function found() {
    const q = $('mc-pick').value.trim().toLowerCase(), s = B().state, el = $('mc-found'); if (q.length < 2) { el.innerHTML = ''; return; }
    el.innerHTML = (s.monsters || []).filter((m) => m.id !== s.selectedId && !st.others.includes(m.id) && m.name.toLowerCase().includes(q)).slice(0, 12).map((m) => `<button type="button" class="item-result-row" data-mc-add="${esc(m.id)}"><span>${esc(m.name)}</span><span class="muted mono">${m.level ? `nível ${m.level}` : ''}</span></button>`).join('') || '<span class="muted">Nenhum monstro.</span>';
    el.querySelectorAll('[data-mc-add]').forEach((b) => { b.onclick = () => { st.others.push(b.dataset.mcAdd); $('mc-pick').value = ''; el.innerHTML = ''; compare(); }; });
  }
  function start() { $('btn-moncompare').onclick = () => { st.got.clear(); compare(); }; $('mc-pick').oninput = found; }
  root.ForgeMonLab = Object.assign({ box, paint, compare, start, chosen: st }, pure);
}(typeof window === 'undefined' ? globalThis : window));
