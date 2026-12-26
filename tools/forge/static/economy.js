/* Cinders Forge: the economy simulator (O1153). The published game against the files as they are now, with what-ifs on top: the gold of the
   server week by week. Nothing is saved here. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => Number(n).toLocaleString('pt-BR');
  const st = { d: null, crowd: null, what: [], r: null, show: 'held', busy: false, error: '', wait: null, turn: 0 };
  const big = (n) => (n >= 1e9 ? `${nf(+(n / 1e9).toFixed(1))} bi` : n >= 1e6 ? `${nf(+(n / 1e6).toFixed(1))} mi` : n >= 1e3 ? `${nf(+(n / 1e3).toFixed(1))} mil` : nf(Math.round(n)));
  const VIEW = { held: ['Ouro no servidor', 'A soma do ouro guardado por quem ainda joga.', big], each: ['Ouro por personagem', 'O que um personagem tem guardado, em média.', big], hours: ['Guardado em horas de caça', 'Quantas horas de caça valem o ouro guardado de um personagem. Quando sobe muito, os preços do jogo ficam baratos.', (n) => `${nf(+n.toFixed(1))} h`], made: ['Criado por semana', 'O ouro que entra no servidor a cada semana.', big] };
  const FIELDS = [['weeks', 'Semanas'], ['players', 'Jogadores no começo'], ['fresh', 'Novos por semana'], ['leave', 'Param por semana (%)'], ['hours', 'Horas por semana de cada um'], ['busy', 'Tempo em luta (%)'], ['content', 'Desse tempo, em fendas e masmorras (%)'], ['start', 'Nível no começo']];
  const SPEND = [['supplies', 'Poções e runas (% do ouro ganho)'], ['services', 'Forja, apostas e serviços (%)'], ['trade', 'Vendido no mercado (%)']];
  const KIND = { price: 'Preço de um item', chance: 'Chance de um item', loot: 'Saque de um monstro', all: 'Todo o saque', content: 'Ouro de fendas e masmorras', tax: 'Imposto do mercado' };
  const pct = (a, b) => (a ? 100 * (b - a) / a : 0), sign = (p) => (Math.abs(p) < 0.05 ? 'igual' : `${p > 0 ? '+' : '-'}${nf(+Math.abs(p).toFixed(1))}%`);

  async function activate() {
    if (!st.d) { $('economy-body').innerHTML = '<p class="muted">Lendo os modelos do servidor.</p>'; st.d = (await B().api('/api/economy')).data; st.crowd = Object.fromEntries(Object.entries(st.d.crowd).map(([k, v]) => [k, v[2]])); }
    draw(); await run(); // the files may have moved since the last visit
  }
  const soon = () => { clearTimeout(st.wait); st.wait = setTimeout(run, 500); };
  const ready = () => st.what.filter((q) => (q.kind === 'price' || q.kind === 'chance' ? q.id : q.kind === 'loot' ? q.name : true) && Number.isFinite(q.to));
  async function run() {
    const turn = ++st.turn; st.busy = true; result();
    const { ok, data } = await B().api('/api/economy/run', { method: 'POST', body: { crowd: st.crowd, what: ready() }, allowError: true });
    if (turn !== st.turn) return;
    st.busy = false; st.error = ok ? '' : data.error || 'Não deu certo.'; if (ok) st.r = data; result();
  }

  const num = (k, label, group) => { const [lo, hi] = st.d.crowd[k]; return `<label class="field"><span>${label}</span><input class="input" type="number" min="${lo}" max="${hi}" step="1" data-crowd="${k}" value="${st.crowd[k]}"></label>`; };
  function row(q, i) {
    const name = q.kind === 'loot' ? `<input class="input" list="ec-monsters" data-name="${i}" placeholder="Monstro" aria-label="Monstro" value="${esc(q.name || '')}">` : q.kind === 'price' || q.kind === 'chance' ? `<input class="input" list="ec-items" data-name="${i}" placeholder="Item" aria-label="Item" value="${esc(q.label || '')}">` : '<span></span>';
    const unit = q.kind === 'price' ? 'gold' : q.kind === 'tax' ? '%' : 'vezes';
    return `<div class="ec-what"><b>${KIND[q.kind]}</b>${name}<label><input class="input" type="number" min="0" step="any" data-to="${i}" aria-label="Valor novo" value="${q.to ?? ''}"> ${unit}</label><button type="button" class="btn-chip" data-off="${i}">Tirar</button></div>`;
  }
  function draw() {
    const d = st.d, el = $('economy-body');
    el.innerHTML = `<p class="muted ec-lead">Compara o jogo publicado com os arquivos como estão agora, mais as hipóteses abaixo. Nada aqui é gravado.</p>
      <div class="ec-grid"><div class="ec-side">
        <h2>E se?</h2><div id="ec-whats">${st.what.map(row).join('')}</div>
        <label class="field"><span>Somar uma hipótese</span><select id="ec-add" class="select"><option value="">Escolher</option>${Object.entries(KIND).map(([k, t]) => `<option value="${k}">${t}</option>`).join('')}</select></label>
        <h2>Quem joga</h2><p class="muted">São suposições. Mude para o que você espera.</p><div class="ec-fields">${FIELDS.map(([k, t]) => num(k, t)).join('')}</div>
        <h2>Para onde vai o ouro</h2><p class="muted">Também são suposições. O jogador gasta o mesmo tanto de gold antes e depois, porque os preços são fixos.</p><div class="ec-fields">${SPEND.map(([k, t]) => num(k, t)).join('')}</div>
        ${d.measured ? `<button type="button" id="ec-real" class="btn btn-secondary btn-sm">Usar o medido em poções: ${d.measured.supplies}%</button><p class="muted">Dos dados que você colou na aba Jogadores, de ${d.measured.days} dias.</p>` : '<p class="muted">Cole os dados dos jogadores na aba Jogadores para usar o gasto real com poções.</p>'}
      </div><div class="ec-main" id="ec-result" aria-live="polite"></div></div>
      <datalist id="ec-items">${d.items.map((q) => `<option value="${esc(q.name)} (${q.id})">${nf(q.price)} gold, ${q.monsters} monstros</option>`).join('')}</datalist><datalist id="ec-monsters">${d.monsters.map((n) => `<option value="${esc(n)}">`).join('')}</datalist>`;
    const all = (q, fn) => el.querySelectorAll(q).forEach(fn), val = (i) => (i.value.trim() === '' ? NaN : Number(i.value));
    all('[data-crowd]', (i) => { i.oninput = () => { const v = val(i); if (Number.isFinite(v)) { st.crowd[i.dataset.crowd] = v; soon(); } }; });
    all('[data-to]', (i) => { i.oninput = () => { st.what[i.dataset.to].to = val(i); soon(); }; });
    all('[data-name]', (i) => { i.onchange = () => {
      const q = st.what[i.dataset.name], v = i.value.trim(); if (q.kind === 'loot') { q.name = v; soon(); return; }
      const m = /\((\d+)\)$/.exec(v), it = d.items.find((t) => (m ? t.id === Number(m[1]) : t.name.toLowerCase() === v.toLowerCase())); if (!it) { B().toast('Escolha um item da lista.', true); return; }
      q.id = it.id; q.label = `${it.name} (${it.id})`; if (q.kind === 'price' && !Number.isFinite(q.to)) q.to = it.price; draw(); soon();
    }; });
    all('[data-off]', (b) => { b.onclick = () => { st.what.splice(Number(b.dataset.off), 1); draw(); soon(); }; });
    $('ec-add').onchange = (e) => { const k = e.target.value; if (!k) return; st.what.push({ kind: k, to: k === 'price' ? NaN : k === 'tax' ? d.tax[0] : 1 }); draw(); const l = el.querySelector(`#ec-whats .ec-what:last-child input`); if (l) l.focus(); };
    if ($('ec-real')) $('ec-real').onclick = () => { st.crowd.supplies = d.measured.supplies; draw(); soon(); };
    result();
  }

  function result() {
    const el = $('ec-result'), r = st.r; if (!el) return;
    if (st.error) { el.innerHTML = `<div class="val-row error">${esc(st.error)}</div>`; return; }
    if (!r) { el.innerHTML = '<p class="muted">Fazendo as contas.</p>'; return; }
    const [a, b] = r.end, v = VIEW[st.show], weeks = r.crowd.weeks, p = pct(a.held, b.held);
    const say = r.same ? 'Os arquivos estão iguais ao jogo publicado no que mexe com ouro. Some uma hipótese para ver o efeito.' : Math.abs(p) < 0.05 ? `Em ${weeks} semanas o ouro do servidor fica igual.` : p > 0 ? `Em ${weeks} semanas o servidor teria ${nf(+p.toFixed(1))}% mais ouro.` : `Em ${weeks} semanas o servidor teria ${nf(+(-p).toFixed(1))}% menos ouro.`;
    const far = r.levels.filter((q) => Math.abs(pct(q.was, q.now)) >= 5);
    el.innerHTML = `<div class="ec-say${st.busy ? ' busy' : ''}"><strong>${say}</strong><span class="muted">${r.from === 'main' ? `Comparado com a versão publicada, ${esc(r.sha)}.` : `Comparado com o último commit, ${esc(r.sha)}.`}</span></div>
      <div class="hl-tiles">${Object.entries(VIEW).map(([k, q]) => `<button type="button" class="hl-tile ok${st.show === k ? ' on' : ''}" aria-pressed="${st.show === k}" data-show="${k}"><b>${q[2](b[k])}</b><span>${q[0]}, ${sign(pct(a[k], b[k]))}</span></button>`).join('')}</div>
      <h2>${v[0]}</h2><p class="muted">${v[1]}</p>${chart(r, v)}
      ${r.missing.length ? `<div class="val-row warn">! Nenhum monstro das contas derruba: ${esc(r.missing.join(', '))}.</div>` : ''}
      ${far.length ? `<div class="val-row warn">! O ouro por hora muda 5% ou mais nos níveis ${far.map((q) => q.level).join(', ')}. Os preços do jogo são feitos em horas de caça, então a curva em hunt_gold_config.lua teria de mudar junto.</div>` : ''}
      ${r.over.length ? `<div class="val-row warn">! Passam a pagar mais do que o limite do jogo: ${esc(r.over.slice(0, 5).join('; '))}.${r.over.length > 5 ? ` E mais ${r.over.length - 5}.` : ''}</div>` : ''}
      <h2>Ouro por hora de caça</h2><table class="hl-tab pl-tab ec-tab"><thead><tr><th>Nível</th><th>Publicado</th><th>Agora</th><th>Diferença</th></tr></thead><tbody>${r.levels.map((q) => `<tr><td>${q.level}</td><td>${nf(q.was)}</td><td>${nf(q.now)}</td><td>${sign(pct(q.was, q.now))}</td></tr>`).join('')}</tbody></table>
      <details class="ec-more"><summary>Semana a semana</summary><table class="hl-tab pl-tab ec-tab"><thead><tr><th>Semana</th><th>Jogadores</th><th>Nível médio</th><th>${v[0]}, publicado</th><th>${v[0]}, agora</th></tr></thead><tbody>${r.weeks[0].map((w, i) => `<tr><td>${i + 1}</td><td>${nf(w.crowd)}</td><td>${nf(w.level)}</td><td>${v[2](w[st.show])}</td><td>${v[2](r.weeks[1][i][st.show])}</td></tr>`).join('')}</tbody></table></details>
      <p class="muted">As contas usam os modelos do servidor para o saque, o conteúdo e o tempo por nível. O ouro de quem para de jogar sai da soma. Eventos, presentes do dia e vendas de peças raras a NPC ficam de fora. O saque é medido nas caças perto dos níveis da tabela.</p>`;
    el.querySelectorAll('[data-show]').forEach((t) => { t.onclick = () => { st.show = t.dataset.show; result(); }; }); hover(el, r, v);
  }

  const W = 720, H = 260, L = 64, R = 92, T = 14, F = 30;
  const step = (top) => { const e = 10 ** Math.floor(Math.log10(top / 4)); return [1, 2, 2.5, 5, 10].map((q) => q * e).find((q) => top / q <= 4.5) || 10 * e; };
  function at(r) { const n = r.weeks[0].length, top = Math.max(1e-9, ...r.weeks.flat().map((w) => w[st.show])), s = step(top), max = Math.ceil(top / s) * s; return { n, s, max, x: (i) => L + (W - L - R) * i / Math.max(1, n - 1), y: (q) => T + (H - T - F) * (1 - q / max) }; }
  function chart(r, v) {
    const c = at(r), line = (k) => r.weeks[k].map((w, i) => `${i ? 'L' : 'M'}${c.x(i).toFixed(1)} ${c.y(w[st.show]).toFixed(1)}`).join(''), end = [0, 1].map((k) => c.y(r.weeks[k][c.n - 1][st.show]));
    if (Math.abs(end[0] - end[1]) < 15) { const m = (end[0] + end[1]) / 2, up = end[1] <= end[0] ? 1 : 0; end[up] = m - 8; end[1 - up] = m + 8; }
    const ticks = []; for (let q = 0; q <= c.max + 1e-9; q += c.s) ticks.push(q); const every = Math.max(1, Math.ceil(c.n / 12));
    return `<div class="ec-chart"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${v[0]} por semana, publicado e agora">
      ${ticks.map((q) => `<line x1="${L}" x2="${W - R}" y1="${c.y(q)}" y2="${c.y(q)}" class="ec-rule"/><text x="${L - 8}" y="${c.y(q) + 4}" text-anchor="end">${v[2](q)}</text>`).join('')}
      ${r.weeks[0].map((w, i) => (i % every ? '' : `<text x="${c.x(i)}" y="${H - 10}" text-anchor="middle">${i + 1}</text>`)).join('')}<text x="${W - R + 8}" y="${H - 10}">semana</text>
      <path d="${line(0)}" class="ec-was"/>${r.same ? '' : `<path d="${line(1)}" class="ec-now"/>`}
      <text x="${W - R + 8}" y="${end[0] + 4}">publicado</text>${r.same ? '' : `<text x="${W - R + 8}" y="${end[1] + 4}" class="ec-lab">agora</text>`}
      <g class="ec-mark" visibility="hidden"><line y1="${T}" y2="${H - F}"/><circle r="4.5" class="a"/><circle r="4.5" class="b"/></g><rect x="${L - 8}" y="0" width="${W - L - R + 16}" height="${H}" fill="transparent"/></svg><div class="ec-tip hidden"></div></div>`;
  }
  function hover(el, r, v) {
    const box = el.querySelector('.ec-chart'), svg = box.querySelector('svg'), mark = box.querySelector('.ec-mark'), tip = box.querySelector('.ec-tip'), c = at(r);
    svg.onpointermove = (e) => {
      const q = svg.getBoundingClientRect(), x = (e.clientX - q.left) * W / q.width, i = Math.max(0, Math.min(c.n - 1, Math.round((x - L) / (W - L - R) * (c.n - 1)))), [a, b] = r.weeks.map((w) => w[i][st.show]), px = c.x(i);
      mark.setAttribute('visibility', 'visible'); mark.firstElementChild.setAttribute('x1', px); mark.firstElementChild.setAttribute('x2', px);
      [['.a', a], ['.b', b]].forEach(([k, n]) => { const o = mark.querySelector(k); o.setAttribute('cx', px); o.setAttribute('cy', c.y(n)); });
      tip.classList.remove('hidden'); tip.innerHTML = `<b>Semana ${i + 1}</b><span>Publicado: ${v[2](a)}</span><span>Agora: ${v[2](b)}, ${sign(pct(a, b))}</span>`;
      const left = px * q.width / W; tip.style.left = `${left > q.width * 0.6 ? left - tip.offsetWidth - 12 : left + 12}px`;
    };
    svg.onpointerleave = () => { mark.setAttribute('visibility', 'hidden'); tip.classList.add('hidden'); };
  }
  window.ForgeEconomy = { activate };
})();
