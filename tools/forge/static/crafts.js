/* Cinders Forge: crafting and collections (O1159). Each number beside what it asks of a player at the chosen level: kills, gold and hours,
   by the server's own rules (core/crafts_store.py). Changed numbers are tried on a copy and saved in their configs. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, M = () => window.ForgeMaker, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => Number(n).toLocaleString('pt-BR');
  const st = { d: null, tab: 'orbs', level: 500, set: {}, r: null, turn: 0, wait: 0, only: false, error: '' };
  const TIME = { orbs: 'Um a cada', gems: 'Uma pronta em', essences: 'Uma a cada', runes: 'Uma a cada', cube: 'Tempo do ouro', rarityforge: 'Tempo do passo', trophies: 'Abates do chefe', jewels: 'Uma a cada', album: 'Uma alma em' };
  const hours = (h) => (h < 0 ? 'nunca' : h < 1 / 60 ? 'menos de 1 min' : h < 1 ? `${Math.round(h * 60)} min` : `${nf(+h.toFixed(h < 10 ? 1 : 0))} h`), body = () => ({ level: st.level, set: st.set }), dirty = () => Object.keys(st.set).length;

  const me = window.ForgeBridge.page({ tab: 'crafts', dirty: () => dirty(), loaded: () => st.d, reload: async () => { await load(); await run(); } });
  async function activate() { if (!me.fresh(st.d)) { $('crafts-body').innerHTML = '<p class="muted">Lendo o artesanato do servidor.</p>'; await load(); } else draw(); await run(); }
  async function load() { clearTimeout(st.wait); st.turn += 1; st.d = await M().load('crafts'); st.set = {}; st.r = null; draw(); }
  async function run() {
    const mine = ++st.turn, { ok, data } = await M().post('crafts', 'play', body()); if (mine !== st.turn) return;
    st.error = ok ? '' : data.error; if (ok) st.r = data; result();
  }
  const soon = () => { clearTimeout(st.wait); st.wait = setTimeout(run, 350); };
  const input = (id, label) => { const f = st.d.fields[id], v = id in st.set ? st.set[id] : f.value; return `<input class="input${id in st.set ? ' cf-changed' : ''}" type="number" min="${f.lo}" max="${f.hi}" step="${f.whole ? 1 : 'any'}" data-f="${esc(id)}" aria-label="${esc(label)}" value="${v}">`; };

  function draw() {
    const d = st.d, tabs = [...d.tables.map((t) => [t.key, t.title]), ['cards', 'Cartas'], ['recipes', 'Receitas das mesas']], t = d.tables.find((q) => q.key === st.tab);
    $('crafts-body').innerHTML = `<p class="muted">O que cada coisa pede de um jogador. As contas usam a caça comum no nível escolhido, sem bônus de achado e sem eventos.</p>
      <div class="cf-pick" role="group" aria-label="Sistema">${tabs.map(([k, n]) => `<button type="button" class="btn-chip${k === st.tab ? ' active' : ''}" data-tab="${k}">${esc(n)}</button>`).join('')}</div>
      ${t ? table(t) : st.tab === 'cards' ? cards() : recipes()}
      <div class="cf-bar"><label class="field"><span>Nível do jogador</span><input class="input" type="number" min="8" max="2500" id="cf-level" value="${st.level}"></label><p id="cf-note" role="status"></p>
        <button type="button" class="btn btn-ghost" id="cf-back">Descartar</button><button type="button" class="btn btn-secondary" id="cf-try">Testar numa cópia</button><button type="button" class="btn btn-primary" id="cf-save">Ver diferença e gravar</button></div><div id="cf-job"></div>`;
    wire(); result();
  }
  function table(t) {
    return `<h2>${esc(t.title)}</h2><p class="muted">${esc(t.note)}<span data-off></span></p><div class="cf-scroll"><table class="cf-table"><thead><tr><th></th>${t.heads.map((h) => `<th>${esc(h)}</th>`).join('')}${TIME[t.key] ? `<th>${esc(TIME[t.key])}</th><th></th>` : ''}</tr></thead>
      <tbody>${t.rows.map((r) => `<tr><td data-name="${esc(r.key)}">${esc(r.name)}</td>${t.heads.map((h, i) => `<td>${r.cells[i] ? input(r.cells[i], `${r.name || r.key}, ${h}`) : ''}</td>`).join('')}${TIME[t.key] ? `<td class="n" data-out="${esc(r.key)}"></td><td class="n" data-more="${esc(r.key)}"></td>` : ''}</tr>`).join('')}</tbody></table></div>
      ${t.extra.length ? `<div class="cf-extra">${t.extra.map((e) => `<label class="field"><span>${esc(e.label)}</span>${input(e.field, e.label)}</label>`).join('')}</div>` : ''}`;
  }
  const main = (sys, r) => (sys === 'trophies' ? r.boss : r.hours);
  function result() {
    const note = $('cf-note'); if (!note) return; const n = dirty(), t = st.tab;
    note.innerHTML = st.error ? `<span class="cf-up">${esc(st.error)}</span>` : `${n ? `${n === 1 ? '1 número mudado' : `${nf(n)} números mudados`}. ${(st.r ? st.r.linked : []).map(esc).join(' ')}` : 'Nada mudou.'}${st.r ? ` <span class="muted">${nf(Math.round(st.r.now.kills))} abates e ${nf(Math.round(st.r.now.gold))} de ouro por hora.</span>` : ''}`;
    ['cf-try', 'cf-save', 'cf-back'].forEach((id) => { $(id).disabled = !n || Boolean(st.error) && id !== 'cf-back'; });
    if (!st.r) return; const pick = (d, key) => d.rows.find((r) => r.sys === t && r.key === key), off = $('crafts-body').querySelector('[data-off]'); if (off && st.r.now.off[t]) off.textContent = ' Este sistema está desligado no servidor.';
    $('crafts-body').querySelectorAll('[data-out]').forEach((el) => {
      const now = pick(st.r.now, el.dataset.out), was = pick(st.r.was, el.dataset.out); if (!now) return; const a = main(t, was || now), b = main(t, now), show = (v) => (t === 'trophies' ? `${nf(+v.toFixed(1))}` : hours(v));
      el.innerHTML = `${show(b)}${Math.abs(a - b) > Math.max(1e-4, a * 0.002) ? `<small class="${b > a || b < 0 ? 'cf-up' : 'cf-down'}">antes ${show(a)}</small>` : ''}`;
      const more = [];
      if (t === 'trophies') more.push(now.gold ? `${nf(now.gold)} de ouro, ${hours(now.hours)}` : '1 troféu'); else if (now.kills) more.push(`${nf(Math.round(now.kills))} abates`);
      if (t !== 'trophies' && now.boss) more.push(`ou ${nf(+now.boss.toFixed(1))} chefes`);
      if (t === 'gems' && now.tries > 1) more.push(`${nf(now.tries)} da menor`); if (t === 'rarityforge') { more.push(`${nf(Math.round(now.gold))} de ouro`, `somando ${hours(now.sum)}`); if (now.tries > 1.01) more.push(`${nf(+now.tries.toFixed(1))} tentativas`); }
      if (t === 'album') more.push(`página em ${hours(now.sum)}`);
      if (now.gate) more.push(now.gate > 0 ? `só do nível ${nf(now.gate)}` : `só até o nível ${nf(-now.gate)}`);
      $('crafts-body').querySelector(`[data-more="${CSS.escape(el.dataset.out)}"]`).innerHTML = `<small>${esc(more.join(', '))}</small>`;
      if (t === 'rarityforge') $('crafts-body').querySelector(`[data-name="${CSS.escape(el.dataset.out)}"]`).textContent = now.name;
    });
  }
  function cards() {
    const by = new Map(), what = { convert: 'Troca o elemento', bow: 'Aumenta o tempo e a força' };
    st.d.cards.forEach((c) => by.set(c.spell || c.name, [...(by.get(c.spell || c.name) || []), c]));
    return `<h2>Cartas</h2><p class="muted">Quatro raridades por magia. A chance delas está no saque do jogo base. O efeito dos conjuntos fica em Conjuntos de cartas.</p><div class="cf-scroll"><table class="cf-table"><thead><tr><th>Magia</th><th>Comum</th><th>Rara</th><th>Épica</th><th>Mítica</th></tr></thead><tbody>${[...by].map(([spell, list]) => `<tr><td>${esc(spell)}<small>${esc(what[list[0].kind] || '')}</small></td>${[1, 2, 3, 4].map((t) => { const c = list.find((q) => q.tier === t); return `<td>${c ? `<button type="button" class="btn-chip" data-item="${c.id}">${esc(c.pt || c.name)}</button>${c.pct ? `<small>${nf(c.pct)}%${c.secs ? `, ${nf(c.secs)} s` : ''}</small>` : ''}` : ''}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>`;
  }
  function recipes() {
    const loops = st.d.recipes.filter((r) => r.loop).length, list = st.only ? st.d.recipes.filter((r) => r.loop) : st.d.recipes;
    return `<h2>Receitas das mesas</h2><p class="muted">São do jogo base, e aqui são só para consulta. ${loops ? `Em ${nf(loops)} delas, o resultado vende por mais do que a taxa mais o valor de venda dos materiais.` : ''}</p>${loops ? `<button type="button" class="btn-chip${st.only ? ' active' : ''}" aria-pressed="${st.only}" id="cf-only">Só as que dão lucro na venda</button>` : ''}
      <div class="cf-scroll"><table class="cf-table"><thead><tr><th>Resultado</th><th>Nível</th><th>Taxa</th><th>Materiais</th><th>Vende por</th><th>Materiais valem</th></tr></thead><tbody>${list.map((r) => `<tr><td><button type="button" class="btn-chip" data-item="${r.id}">${esc(r.name)}</button>${r.count > 1 ? ` ${nf(r.count)}` : ''}<small>${esc(r.book)}</small></td><td class="n">${nf(r.level)}</td><td class="n">${nf(r.cost)}</td><td>${r.materials.map((m) => `${nf(m.count)} ${esc(m.name)}`).join(', ')}</td><td class="n${r.loop ? ' cf-up' : ''}">${nf(r.sale)}</td><td class="n">${nf(r.worth)}</td></tr>`).join('')}</tbody></table></div>`;
  }
  function wire() {
    const el = $('crafts-body'), each = (q, fn) => el.querySelectorAll(q).forEach(fn);
    each('[data-tab]', (b) => { b.onclick = () => { st.tab = b.dataset.tab; draw(); }; });
    each('[data-f]', (i) => { i.oninput = () => { const f = st.d.fields[i.dataset.f], v = i.value === '' ? NaN : Number(i.value); if (v === f.value) delete st.set[i.dataset.f]; else st.set[i.dataset.f] = v; i.classList.toggle('cf-changed', i.dataset.f in st.set); soon(); }; });
    each('[data-item]', (b) => { b.onclick = () => M().go(() => window.ForgeLinks.open('item', Number(b.dataset.item))); });
    $('cf-level').onchange = (e) => { st.level = Math.min(2500, Math.max(8, Math.round(Number(e.target.value)) || 500)); e.target.value = st.level; M().go(run); };
    if ($('cf-only')) $('cf-only').onclick = () => { st.only = !st.only; draw(); };
    $('cf-back').onclick = () => { st.set = {}; draw(); M().go(run); };
    $('cf-try').onclick = () => M().go(async () => { await M().follow(await M().must('crafts', 'try', body()), $('cf-job'), 'Testando numa cópia'); });
    $('cf-save').onclick = () => M().go(() => M().save('crafts', body(), async () => { await load(); await run(); await M().follow(await M().must('crafts', 'remake', {}), $('cf-job'), 'Refazendo o que lê estes números'); }));
  }
  window.ForgeCrafts = { activate, state: st };
})();
