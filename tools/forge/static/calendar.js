/* Cinders Forge: the calendar of events (O1087). The year as lanes, one week by the hour, and what falls together. The hours are the server's
   own (calendar.lua); this page moves nothing, it opens the config that does. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const DAY = 86400, OFF = -3 * 3600, st = { d: null, year: 0, launch: '', week: 0, hide: new Set(['mini']), asked: 0 };
  const COLOR = { season: '#d9813f', pvp: '#b0564a', tower: '#4f8fb0', beta: '#7d8a99', carnaval: '#c9a227', easter: '#7fae5a', harvest: '#c06a2b', xmas: '#4f9a78', anniversary: '#b57ad0', launch: '#f0d9b0', wipe: '#f0d9b0', founderEnd: '#f0d9b0', weekend: '#a9663a', day: '#7a5b8c', siege: '#c94f4f', invasion: '#d98a3d', surprise: '#8a6a4a', worldboss: '#8a4fb0', highlight: '#b04f9a', birthdayboss: '#b57ad0', parade: '#c9a227', egg: '#7fae5a', mini: '#5f7a86' };
  const MONTHS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'], WD = ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom'];
  const at = (t) => new Date((t + OFF) * 1000), two = (n) => String(n).padStart(2, '0'), hm = (t) => `${two(at(t).getUTCHours())}:${two(at(t).getUTCMinutes())}`, dm = (t) => `${two(at(t).getUTCDate())}/${two(at(t).getUTCMonth() + 1)}`;
  const midnight = (t) => Math.floor((t + OFF) / DAY) * DAY - OFF, monday = (t) => { const m = midnight(t); return m - ((at(m).getUTCDay() + 6) % 7) * DAY; }, unix = (y, m, d) => Date.UTC(y, m, d) / 1000 - OFF;
  const kind = (k) => st.d.kinds[k], named = (r) => r[3] || kind(r[0]).name;
  async function load() {
    const mine = ++st.asked, { ok, data } = await B().api(`/api/calendar?year=${st.year}&launch=${encodeURIComponent(st.launch)}`, { allowError: true }); if (mine !== st.asked) return; if (!ok) throw new Error(data.error);
    st.d = data; if (st.week < monday(data.from) || st.week >= data.to) st.week = monday(data.now >= data.from && data.now < data.to ? data.now : data.from + 6 * DAY); draw();
  }
  function draw() {
    const d = st.d, open = d.launch === 'open'; $('ca-facts').textContent = `Horário de Brasília. ${open ? 'Lançamento sem data.' : `Lançamento${d.tried ? ' em teste' : ''}: ${d.launch.replace(/^(\d+)-(\d+)-(\d+)/, '$3/$2/$1')}`}`;
    $('ca-body').innerHTML = `<div class="lp-tools ca-top"><button type="button" class="btn-chip" data-y="-1" aria-label="Ano anterior">◀</button><b>${d.year}</b><button type="button" class="btn-chip" data-y="1" aria-label="Próximo ano">▶</button>
        <label class="obj-f"><span>E se o lançamento fosse em</span><input class="input" type="datetime-local" id="ca-launch" value="${esc(st.launch.replace(' ', 'T'))}"></label>${st.launch ? '<button type="button" class="btn-chip" data-ca="real">Voltar à data de verdade</button>' : ''}</div>
      ${open ? '<p class="muted">Sem a data do lançamento, a temporada, o PvP, a Torre e o aniversário não têm dia. Ponha uma data acima para ver como ficaria. Nada é gravado.</p>' : ''}${d.off.length ? `<p class="muted">Desligados hoje: ${esc(d.off.join(', '))}.</p>` : ''}
      <div class="lf-scroll"><div id="ca-year"></div></div>
      <div class="ca-two"><div><div class="lp-tools"><button type="button" class="btn-chip" data-w="-7">◀ Semana</button><b id="ca-week-name"></b><button type="button" class="btn-chip" data-w="7">Semana ▶</button></div><div class="chip-row" id="ca-chips"></div><div class="lf-scroll"><div id="ca-week"></div></div></div><div id="ca-side"></div></div>`;
    year(); week(); side();
    $('ca-body').querySelectorAll('[data-y]').forEach((b) => { b.onclick = () => { st.year += Number(b.dataset.y); st.week = 0; load().catch(fail); }; }); $('ca-body').querySelectorAll('[data-w]').forEach((b) => { b.onclick = () => step(Number(b.dataset.w)); });
    $('ca-launch').onchange = (e) => { st.launch = e.target.value.replace('T', ' ').slice(0, 16); load().catch(fail); }; const real = $('ca-body').querySelector('[data-ca=real]'); if (real) real.onclick = () => { st.launch = ''; load().catch(fail); };
  }
  const fail = (e) => B().toast(e.message, true);
  function step(n) { const to = monday(st.week + n * DAY + DAY / 2); if (to + 6 * DAY < st.d.from || to >= st.d.to) { st.year += n > 0 ? 1 : -1; st.week = to; load().catch(fail); return; } go(to); }
  function go(t) { st.week = monday(t); year(); week(); }
  // ---------------------------------------------------------------- the year
  function year() {
    const d = st.d, span = d.to - d.from, x = (t) => ((Math.max(d.from, Math.min(d.to, t)) - d.from) / span) * 100, lanes = new Map();
    for (const r of d.rows) if (['long', 'mark'].includes(kind(r[0]).group)) { const k = kind(r[0]).group === 'mark' ? 'mark' : r[0]; (lanes.get(k) || lanes.set(k, []).get(k)).push(r); }
    const hard = d.together.filter((c) => c.level === 2).map((c) => c.first);
    $('ca-year').innerHTML = `<div class="ca-months"><span></span><div>${MONTHS.map((m, i) => `<button type="button" data-t="${unix(d.year, i, 4)}" style="left:${x(unix(d.year, i, 1))}%">${m}</button>`).join('')}</div></div>
      ${[...lanes].map(([k, rows]) => `<div class="ca-lane"><span>${k === 'mark' ? 'Datas do lançamento' : esc(kind(k).name)}</span><div>${rows.map((r) => (k === 'mark' ? `<button type="button" class="ca-mark" data-t="${r[1]}" style="left:${x(r[1])}%" title="${esc(named(r))}, ${dm(r[1])} às ${hm(r[1])}">◆</button>` : `<button type="button" class="ca-bar" data-t="${Math.max(r[1], d.from)}" style="left:${x(r[1])}%;width:${Math.max(0.6, x(r[2]) - x(r[1]))}%;background:${COLOR[k]}" title="${esc(named(r))}, ${dm(r[1])} a ${dm(r[2] - 1)}">${esc(k === 'pvp' || k === 'tower' ? named(r).split(' ').pop() : named(r))}</button>`)).join('')}</div></div>`).join('')}
      <div class="ca-lane"><span>Horários que se chocam</span><div>${hard.map((t) => `<button type="button" class="ca-hit" data-t="${t}" style="left:${x(t)}%" title="${dm(t)} às ${hm(t)}"></button>`).join('')}</div></div><div class="ca-now" aria-hidden="true"><i style="left:${x(st.week)}%;width:${(7 * DAY / span) * 100}%"></i></div>`;
    $('ca-year').querySelectorAll('[data-t]').forEach((b) => { b.onclick = () => go(Number(b.dataset.t)); });
  }
  // ---------------------------------------------------------------- one week by the hour
  function week() {
    const d = st.d, a = st.week, b = a + 7 * DAY, rows = d.rows.filter((r) => r[1] < b && (r[2] > a || r[1] >= a)), use = [...new Set(d.rows.map((r) => r[0]))].filter((k) => !['long', 'mark'].includes(kind(k).group)), H = 22;
    $('ca-week-name').textContent = `${dm(a)} a ${dm(b - 1)}`;
    $('ca-chips').innerHTML = use.map((k) => `<button type="button" class="btn-chip${st.hide.has(k) ? '' : ' active'}" data-k="${k}" aria-pressed="${!st.hide.has(k)}"><i style="background:${COLOR[k]}"></i>${esc(kind(k).name)}</button>`).join('');
    $('ca-chips').querySelectorAll('[data-k]').forEach((c) => { c.onclick = () => { if (!st.hide.delete(c.dataset.k)) st.hide.add(c.dataset.k); week(); }; });
    const col = (n) => {
      const s = a + n * DAY, e = s + DAY, mine = rows.filter((r) => r[1] < e && r[2] > s && !st.hide.has(r[0]) && ['hour', 'small'].includes(kind(r[0]).group)), whole = rows.filter((r) => r[1] < e && (r[2] > s || r[1] >= s) && (['days', 'long', 'mark'].includes(kind(r[0]).group)) && !st.hide.has(r[0]));
      const ends = []; const put = mine.map((r) => { let c = ends.findIndex((t) => t <= r[1]); if (c < 0) c = ends.length; ends[c] = r[2]; return [r, c]; }), hit = (r) => kind(r[0]).group === 'hour' && mine.some((q) => q !== r && kind(q[0]).group === 'hour' && q[1] < r[2] && r[1] < q[2]);
      return `<div class="ca-col"><div class="ca-day"><b>${WD[n]}</b> ${dm(s)}</div><div class="ca-whole">${whole.map((r) => `<span style="border-color:${COLOR[r[0]]}">${esc(named(r))}</span>`).join('')}</div><div class="ca-hours" style="height:${24 * H}px">${put.map(([r, c]) => { const top = ((Math.max(r[1], s) - s) / 3600) * H, wide = 100 / ends.length; return `<button type="button" class="ca-ev${hit(r) ? ' hit' : ''}" data-f="${kind(r[0]).file}" style="top:${top}px;height:${Math.max(13, ((Math.min(r[2], e) - Math.max(r[1], s)) / 3600) * H)}px;left:${c * wide}%;width:${wide}%;background:${COLOR[r[0]]}" title="${esc(named(r))}, ${hm(r[1])} a ${hm(r[2])}. Clique para abrir a config.">${hm(r[1])} ${esc(named(r))}</button>`; }).join('')}</div></div>`;
    };
    $('ca-week').innerHTML = `<div class="ca-grid"><div class="ca-clock"><div class="ca-day"></div><div class="ca-whole"></div><div class="ca-hours" style="height:${24 * H}px">${Array.from({ length: 8 }, (_, i) => `<i style="top:${i * 3 * H}px">${two(i * 3)}h</i>`).join('')}</div></div>${WD.map((_, n) => col(n)).join('')}</div>`;
    const tall = Math.max(...[...$('ca-week').querySelectorAll('.ca-whole')].map((q) => q.scrollHeight)); $('ca-week').querySelectorAll('.ca-whole').forEach((q) => { q.style.height = `${tall}px`; });
    $('ca-week').querySelectorAll('[data-f]').forEach((q) => { q.onclick = () => config(q.dataset.f); });
  }
  const config = (file) => { B().switchTab('credits'); return window.ForgeOps.openConfig(file).catch(fail); };
  // ---------------------------------------------------------------- what falls together
  function side() {
    const d = st.d, hard = d.together.filter((c) => c.level === 2), soft = d.together.filter((c) => c.level === 1), num = (v) => String(v).replace('.', ',');
    const row = (c) => `<li><button type="button" class="link-btn" data-see="${c.first}">${esc(c.text)}</button><small>${c.count > 1 ? `${c.count} vezes em ${d.year}, ${esc(c.when)}` : esc(c.when)}${c.minutes ? `, até ${c.minutes} min juntos` : ''}</small><span>${[...new Set(c.kinds.map((k) => kind(k).file).filter(Boolean))].map((f) => `<button type="button" class="btn-chip" data-f="${f}">${f === 'chaos_constants.lua' ? 'Ver a tabela geral' : `Mudar ${esc((Object.values(d.kinds).find((q) => q.file === f) || {}).name.toLowerCase())}`}</button>`).join('')}</span></li>`;
    $('ca-side').innerHTML = `<h3>Caem juntos ou com menos de 1 hora</h3>${hard.length ? `<p class="lf-bad-t">O jogador precisa escolher um.</p><ul class="ca-list">${hard.map(row).join('')}</ul>` : '<p class="lf-ok-t">Nenhum evento grande se choca neste ano.</p>'}${soft.length ? `<h3>Vale olhar</h3><ul class="ca-list">${soft.map(row).join('')}</ul>` : ''}
      ${d.boosts.length ? `<h3>Bônus que se somam</h3><ul class="ca-list">${d.boosts.slice(0, 8).map((q) => `<li><button type="button" class="link-btn" data-see="${q.first}">${num(q.total)}x de ${q.what}</button><small>${esc(q.names.join(' e '))}, ${num(q.days)} dias no ano. ${q.what === 'experiência' ? 'O teto de experiência do servidor ainda vale.' : ''}</small></li>`).join('')}</ul>` : ''}`;
    $('ca-side').querySelectorAll('[data-see]').forEach((b) => { b.onclick = () => { go(Number(b.dataset.see)); $('ca-week').scrollIntoView({ block: 'nearest' }); }; }); $('ca-side').querySelectorAll('[data-f]').forEach((b) => { b.onclick = () => config(b.dataset.f); });
  }
  async function activate() { if (!st.year) st.year = new Date(Date.now() + OFF * 1000 + 45 * DAY * 1000).getUTCFullYear(); await load(); }
  window.ForgeCalendar = { activate, state: st };
})();
