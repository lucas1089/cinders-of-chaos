/* Cinders Forge: robots play a piece of map or a fight before it is published (O1148). Part of the window "Testar no jogo"; the report also
   lands on the open map: where they walked, died and got stuck. The run is core/bots_store.py. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), nf = (n) => Math.round(n).toLocaleString('pt-BR');
  const st = { info: null, picks: ['Warrior', 'Mystic'], level: 0, seconds: 300, count: 1, care: 0.8, job: null, last: {}, target: null, show: true };
  const TIMES = [[60, '1 minuto'], [120, '2 minutos'], [300, '5 minutos'], [600, '10 minutos'], [1200, '20 minutos']];
  const CARE = [[1, 'Todos'], [0.8, 'Quase todos'], [0.5, 'Metade'], [0, 'Nenhum']];
  const sel = (id, rows, now) => `<select id="${id}" class="select">${rows.map(([v, t]) => `<option value="${esc(v)}"${String(v) === String(now) ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select>`;
  const guard = async (fn) => { try { await fn(); } catch (e) { B().toast(e.message, true); } };
  const send = async (path, body) => { const { ok, data } = await B().api(path, { method: 'POST', body: body || {}, allowError: true }); if (!ok) throw new Error(data.error || 'Não deu certo.'); return data; };
  const kind = () => (st.target && st.target.kind === 'map' ? 'map' : st.target && st.target.kind === 'monster' ? 'fight' : '');
  const busy = () => st.job && st.job.status === 'running';

  async function refresh() {
    if (st.job && st.job.status === 'running') { const { ok, data } = await B().api(`/api/jobs/${st.job.id}`, { allowError: true }); if (ok) st.job = data; if (!busy()) st.last = (await B().api('/api/robots/last')).data; } else if (!st.job) { const j = B().state.jobs.find((q) => q.kind === 'bots' && q.status === 'running'); if (j) st.job = j; }
    const a = document.activeElement; if (!(a && a.closest && a.closest('#robots-body') && /INPUT|SELECT/.test(a.tagName))) draw();
  }

  function report(r) {
    if (!r.lines) return '';
    const w = r.want, what = w.kind === 'map' ? `o mapa em volta de ${w.x}, ${w.y}, ${w.z}` : w.count > 1 ? `${w.count} x ${w.name}` : w.name, here = w.kind === 'map' && window.ForgeEd && window.ForgeEd.map && window.ForgeEd.map.open === w.map;
    return `<h3>Último teste: ${esc(what)}</h3><p class="muted">${esc(r.when)}, nível ${w.level}</p>
      <ul class="robots-said">${r.lines.map((l) => `<li class="${esc(l.level)}">${esc(l.text)}${l.pos && here ? ` <button type="button" class="btn-chip" data-at="${l.pos.join(',')}">Ver no mapa</button>` : ''}</li>`).join('')}</ul>
      <table class="robots-tab"><thead><tr><th>Robô</th>${w.kind === 'map' ? '<th>Experiência por hora</th><th>Lutando</th>' : ''}<th>Menor vida</th><th>Mortes</th></tr></thead><tbody>${r.bots.map((b) => `<tr><td>${esc(b.cls)}</td>${w.kind === 'map' ? `<td>${nf(b.xph)}</td><td>${b.fight}%</td>` : ''}<td>${b.low}%</td><td>${b.deaths}</td></tr>`).join('')}</tbody></table>
      ${r.kills.length ? `<table class="robots-tab"><thead><tr><th>Monstro</th><th>Mortos</th><th>Tempo para matar</th></tr></thead><tbody>${r.kills.map((k) => `<tr><td>${esc(k.name)}</td><td>${k.n}</td><td>${esc(String(k.secs).replace('.', ','))} s</td></tr>`).join('')}</tbody></table>` : ''}
      ${here ? `<label class="check-line"><input type="checkbox" id="rb-show"${st.show ? ' checked' : ''}> Mostrar no mapa por onde andaram, morreram e travaram</label>` : ''}
      ${r.errors.length ? `<pre class="mono play-log">${esc(r.errors.join('\n'))}</pre>` : ''}`;
  }

  function draw() {
    const el = $('robots-body'); if (!el || !st.info) return;
    const k = kind(), t = st.target || {}; el.hidden = !st.ready; if (!st.ready) return;
    el.innerHTML = `<h3>Testar com robôs</h3>
      ${k ? `<p class="muted">${k === 'map' ? 'Os robôs entram no servidor de teste, andam pelo mapa todo, caçam, usam os mecanismos e falam com os NPCs. O relatório diz onde ninguém chega, onde travam, onde morrem, o que não funciona e quanto rende.' : 'Os robôs lutam contra o monstro numa arena vazia. O relatório diz quanto durou, quem caiu e quantos avisos levaram.'} Cada robô tem a força do personagem típico da classe nesse nível.</p>
      <div class="play-row"><label class="field"><span>Nível</span><input id="rb-lvl" class="input mono" type="number" min="1" max="2500" value="${st.level || ''}"></label>
        <label class="field"><span>Tempo</span>${sel('rb-secs', TIMES, st.seconds)}</label>
        ${k === 'fight' ? `<label class="field"><span>Monstros</span><input id="rb-count" class="input mono" type="number" min="1" max="20" value="${st.count}"></label><label class="field"><span>Avisos que desviam</span>${sel('rb-care', CARE, st.care)}</label>` : ''}</div>
      <div class="chip-row robots-pick">${st.picks.map((c, i) => `<label class="field"><span>Robô ${i + 1}</span>${sel(`rb-c${i}`, [...st.info.classes.map((q) => [q, q]), ...(st.picks.length > 1 ? [['', 'Tirar']] : [])], c)}</label>`).join('')}${st.picks.length < st.info.most ? '<button type="button" class="btn-chip" data-rb="more">Mais um</button>' : ''}</div>
      <div class="play-row"><button type="button" class="btn btn-primary" data-rb="go"${busy() ? ' disabled' : ''}>${k === 'map' ? 'Soltar os robôs no mapa' : `Lutar contra ${esc(t.name)}`}</button>${busy() ? '<button type="button" class="btn btn-ghost" data-rb="stop">Parar e ver o relatório</button>' : ''}</div>`
      : '<p class="muted">Abra um mapa no Editor ou um monstro na aba Monstros para soltar robôs nele.</p>'}
      ${st.job ? `<div class="play-job ${esc(st.job.status)}">${busy() ? `<progress max="100" value="${st.job.progress}"></progress>` : ''}<span>${esc(st.job.output || '')}</span></div>` : ''}
      ${report(st.last)}`;
    const on = (id, fn) => { const q = $(id); if (q) q.onchange = () => fn(q); };
    on('rb-lvl', (q) => { st.level = Math.max(1, Math.min(2500, Number(q.value) || 0)); }); on('rb-secs', (q) => { st.seconds = Number(q.value); }); on('rb-count', (q) => { st.count = Math.max(1, Math.min(20, Number(q.value) || 1)); }); on('rb-care', (q) => { st.care = Number(q.value); });
    st.picks.forEach((_c, i) => on(`rb-c${i}`, (q) => { if (q.value) st.picks[i] = q.value; else st.picks.splice(i, 1); q.blur(); draw(); }));
    on('rb-show', (q) => { st.show = q.checked; paint(); });
    el.querySelectorAll('[data-rb]').forEach((b) => { b.onclick = () => guard(() => ACT[b.dataset.rb]()); });
    el.querySelectorAll('[data-at]').forEach((b) => { b.onclick = () => { B().closeModals(); window.ForgeEd.go(...b.dataset.at.split(',').map(Number)); }; });
  }
  const ACT = {
    async more() { st.picks.push(st.info.classes.find((c) => !st.picks.includes(c)) || st.info.classes[0]); draw(); },
    async go() {
      const t = st.target, k = kind(); if (!st.level) throw new Error('Diga o nível dos robôs, de 1 a 2500.');
      st.job = await send('/api/robots/go', Object.assign({ kind: k, classes: st.picks, level: st.level, seconds: st.seconds }, k === 'map' ? { x: t.x, y: t.y, z: t.z, radius: window.ForgePlay.radius(), map: window.ForgeEd.map.open } : { name: t.name, count: st.count, care: st.care }));
      B().pollJobs(); draw();
    },
    async stop() { await send(`/api/jobs/${st.job.id}/cancel`); },
  };
  async function open(target, ready) {
    st.target = target; st.ready = ready; if (target && target.level) st.level = target.level; if (!st.level) st.level = 100;
    if (!st.info) st.info = (await B().api('/api/robots/info')).data;
    if (!busy()) st.last = (await B().api('/api/robots/last')).data;
    if (st.last && st.last.want && !st.job && kind() === st.last.want.kind) { st.picks = st.last.want.classes.slice(); if (kind() === 'map') st.level = st.last.want.level; }
    draw();
  }

  // ---------------------------------------------------------------- the last run on the open map
  let heat = null;
  const paint = () => { if (window.ForgeEd && window.ForgeEd.map) window.ForgeEd.redraw(); };
  const layer = (g, x0, y0, x1, y1, s, z, box) => {
    const r = st.last, E = window.ForgeEd; if (!st.show || !r || !r.want || r.want.kind !== 'map' || r.want.map !== E.map.open || E.view.robots === false) return;
    if (!heat || heat.of !== r) heat = { of: r, top: Math.max(1, ...r.trail.map((t) => t[3])) };
    for (const [x, y, tz, n] of r.trail) if (tz === z && x >= x0 && x <= x1 && y >= y0 && y <= y1) box(g, x, y, s, `rgba(90,190,255,${(0.12 + 0.4 * Math.sqrt(n / heat.top)).toFixed(2)})`);
    const mark = (p, txt, c) => { if (p.z !== z || p.x < x0 || p.x > x1 || p.y < y0 || p.y > y1) return; box(g, p.x, p.y, s, `${c}55`, c); const [X, Y] = E.screen(p.x, p.y), u = s / 4; g.strokeStyle = c; g.lineWidth = Math.max(2, s / 10); g.beginPath(); if (txt === '✕') { g.moveTo(X + u, Y + u); g.lineTo(X + 3 * u, Y + 3 * u); g.moveTo(X + 3 * u, Y + u); g.lineTo(X + u, Y + 3 * u); } else { g.moveTo(X + 2 * u, Y + u); g.lineTo(X + 2 * u, Y + 2.4 * u); g.moveTo(X + 2 * u, Y + 2.9 * u); g.lineTo(X + 2 * u, Y + 3.2 * u); } g.stroke(); g.lineWidth = 1; };
    for (const p of r.stuck) mark(p, '!', '#ffb84a');
    for (const p of r.deaths) mark(p, '✕', '#ff5a5a');
  };
  const join = () => { if (window.ForgeEd && window.ForgeEd.marks) window.ForgeEd.marks.push(layer); };
  join();
  window.ForgeRobots = { open, refresh, busy };
})();
