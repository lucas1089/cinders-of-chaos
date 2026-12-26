/* Cinders Forge: play what was edited (O1076). One click: the test server comes up with it, the client opens, the character is there. */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s));
  const st = { state: null, info: {}, cls: 0, level: 0, radius: 64, timer: 0, job: null, target: null, bound: false, said: [], immortal: false, open: false };
  const BAND = [8, 50, 100, 250, 500, 1000, 1500, 2000, 2500];

  /** what the open tab shows, as something to do in the game */
  async function targetOf() {
    const S = B().state, near = (n) => (Number(n) ? Math.max(8, Math.min(2500, Number(n))) : 0);
    if (S.tab === 'monsters') { const m = S.monsters.find((q) => q.id === S.selectedId); if (m) return { kind: 'monster', text: `o monstro ${m.name}`, level: near(m.level), name: m.name, dirty: S.dirty }; }
    if (S.tab === 'items' && window.ForgeItems.current()) { const it = window.ForgeItems.current(); return { kind: 'item', text: `o item #${it.id}`, id: it.id }; }
    if (S.tab === 'spells' && window.ForgeSpells.current()) { const v = window.ForgeSpells.values(); return { kind: 'spell', text: `a magia ${v.name}`, name: v.name, words: v.words, level: near(v.level), cls: v.cls }; }
    if (S.tab === 'npcs' && window.ForgeNpcs.current()) { const n = window.ForgeNpcs.current(); return { kind: 'npc', text: `o NPC ${n.name}`, name: n.name }; }
    if (S.tab === 'editor') { const p = await window.ForgeEditor.spot(); if (p) return { kind: 'map', text: `o mapa em volta de ${p.x}, ${p.y}, ${p.z}`, ...p }; }
    return { kind: '', text: '' };
  }
  function wants() {
    const t = st.target || {}, out = [];
    if (st.cls && st.level) out.push({ do: 'class', vocation: st.cls, level: st.level });
    if (t.kind === 'monster') out.push({ do: 'monster', name: t.name, count: 1 });
    if (t.kind === 'item') out.push({ do: 'item', item: t.id, count: 1 });
    if (t.kind === 'spell') out.push({ do: 'spell', name: t.name });
    if (t.kind === 'npc') out.push({ do: 'npc', name: t.name });
    return out;
  }
  const call = async (path, body) => { const { ok, data } = await B().api(path, { method: 'POST', body: body || {}, allowError: true }); if (!ok) throw new Error(data.error || 'Não deu certo.'); return data; };
  const guard = async (fn) => { try { await fn(); } catch (e) { B().toast(e.message, true); } };

  async function load() {
    st.state = (await B().api('/api/play/state')).data;
    st.info = st.state.running ? await B().api('/api/play/info', { allowError: true }).then((r) => (r.ok ? r.data : {})) : {};
    const j = B().state.jobs.find((q) => q.kind === 'play'); if (j && (!st.job || st.job.id === j.id)) st.job = j;
  }
  function draw() {
    const s = st.state, el = $('play-body'); if (!s || !el) return;
    const busy = st.job && st.job.status === 'running', t = st.target || {}, on = st.info.online;
    if (!s.ready) {
      el.innerHTML = `<p>${esc(s.reason)}</p><p class="muted">É a pasta do pacote completo do jogo, a que tem <code>server</code>, <code>mariadb</code> e <code>client</code>. A Forge só lê essa pasta: o teste roda numa cópia dela, com um banco separado.</p>
        <pre class="mono play-log">"game_dir": "C:/CindersOfChaos"</pre>`; return;
    }
    const pend = s.pending, line = !s.made ? 'Primeira vez: leva cerca de um minuto e meio.' : pend && pend.mode === 'full' ? 'Há mudanças que passam pela instalação. Leva cerca de um minuto.' : pend && pend.count ? `${pend.count} arquivo(s) mudado(s). Leva segundos.` : 'A cópia está em dia.';
    el.innerHTML = `
      <div class="play-top"><span class="badge ${s.running ? 'badge-ok' : ''}">${s.running ? 'servidor no ar' : 'servidor parado'}</span><span class="badge ${on ? 'badge-ok' : ''}">${on ? `no jogo: ${esc(st.info.vocation)}, nível ${st.info.level}` : 'fora do jogo'}</span><span class="muted">${esc(line)}</span></div>
      ${s.taken ? `<p class="badge badge-warn">Já existe outro servidor na porta 7171 deste computador. Feche-o antes.</p>` : ''}
      <div class="play-row"><label class="field"><span>Classe</span><select id="play-cls" class="select"><option value="0">Como está</option>${s.classes.map((c) => `<option value="${c.id}"${c.id === st.cls ? ' selected' : ''}>${esc(c.name)}</option>`).join('')}</select></label>
        <label class="field"><span>Nível</span><input id="play-lvl" class="input mono" type="number" min="1" max="2500" list="play-lvls" value="${st.level || ''}"><datalist id="play-lvls">${BAND.map((q) => `<option value="${q}">`).join('')}</datalist></label>
        ${t.kind === 'map' ? `<label class="field"><span>Alcance do mapa</span><select id="play-rad" class="select">${[32, 64, 100, 150, 200].map((r) => `<option value="${r}"${r === st.radius ? ' selected' : ''}>${r} quadrados</option>`).join('')}</select></label>` : ''}</div>
      ${t.dirty ? '<p class="badge badge-warn">Há mudanças que você ainda não gravou. O jogo só vê o que está gravado.</p>' : ''}
      ${t.kind === 'spell' && t.words ? `<p class="muted">No jogo, diga <code>${esc(t.words)}</code>.</p>` : ''}
      <div class="play-row"><button type="button" class="btn btn-primary" data-play="go"${busy || s.taken ? ' disabled' : ''}>${t.text ? `▶ Testar ${esc(t.text)}` : '▶ Abrir o jogo'}</button>
        ${busy ? `<button type="button" class="btn btn-ghost" data-play="cancel">Cancelar</button>` : ''}</div>
      ${st.job ? `<div class="play-job ${esc(st.job.status)}">${busy ? `<progress max="100" value="${st.job.progress}"></progress>` : ''}<span>${esc(st.job.output || '')}</span></div>` : ''}
      ${s.client ? '' : `<p class="muted">Não achei o cliente nessa pasta. Abra o cliente local e entre com a conta <b>${esc(s.account)}</b>, senha <b>${esc(s.password)}</b>, personagem <b>${esc(s.character)}</b>.</p>`}
      ${s.running ? `<div class="play-tools"><b>Enquanto joga</b><div class="chip-row">
        <button type="button" class="btn-chip" data-do='{"do":"heal"}'>Encher vida</button><button type="button" class="btn-chip${st.immortal ? ' active' : ''}" data-play="immortal">Vida sempre cheia</button>
        <button type="button" class="btn-chip" data-do='{"do":"kit"}'>Dar equipamento da classe</button><button type="button" class="btn-chip" data-do='{"do":"clear"}'>Tirar os monstros criados</button>
        ${t.kind === 'monster' ? `<button type="button" class="btn-chip" data-play="pack">Criar 5 de ${esc(t.name)}</button>` : ''}</div>
        <div class="chip-row"><input id="play-pos" class="input mono" placeholder="x, y, z" aria-label="Posição"><button type="button" class="btn-chip" data-play="pos">Ir para a posição</button></div>
        <ul class="play-said">${st.said.slice(-5).map((a) => `<li class="${a.ok ? '' : 'bad'}">${esc(a.text)}</li>`).join('')}</ul></div>` : ''}
      <details${s.errors.length ? ' open' : ''}><summary>Registro do servidor${s.errors.length ? `: ${s.errors.length} linha(s) com erro` : ''}</summary><pre class="mono play-log">${esc((s.errors.length ? s.errors : s.log.slice(-25)).join('\n') || 'vazio')}</pre></details>
      <div class="play-row play-end">${s.running ? '<button type="button" class="btn btn-secondary" data-play="stop">Fechar o servidor de teste</button>' : ''}${s.made ? `<button type="button" class="btn btn-ghost" data-play="forget"${busy ? ' disabled' : ''}>Apagar a cópia e começar de novo</button>` : ''}</div>`;
    bind(el);
  }
  const say = async (list) => { const r = await call('/api/play/do', { do: list }); st.said.push(...r.answers); await refresh(); };
  function bind(el) {
    const c = $('play-cls'); if (c) c.onchange = () => { st.cls = Number(c.value); if (st.cls && !st.level) { st.level = 100; draw(); } };
    const l = $('play-lvl'); if (l) l.onchange = () => { st.level = Math.max(0, Math.min(2500, Number(l.value) || 0)); };
    const r = $('play-rad'); if (r) r.onchange = () => { st.radius = Number(r.value); };
    el.querySelectorAll('[data-do]').forEach((b) => { b.onclick = () => guard(() => say([JSON.parse(b.dataset.do)])); });
    el.querySelectorAll('[data-play]').forEach((b) => { b.onclick = () => guard(() => ACT[b.dataset.play]()); });
  }
  const ACT = {
    async go() { const t = st.target || {}; st.job = await call('/api/play/go', { do: wants(), area: t.kind === 'map' ? { x: t.x, y: t.y, z: t.z, radius: st.radius } : null }); B().pollJobs(); await refresh(); },
    async cancel() { await call(`/api/jobs/${st.job.id}/cancel`); await refresh(); },
    async stop() { B().toast('Fechando. O servidor salva antes.'); await call('/api/play/stop'); await refresh(); },
    async forget() { if (!confirm('Apagar a cópia de teste e o banco dela? A pasta do jogo não muda.')) return; await call('/api/play/forget'); st.job = null; st.said = []; await refresh(); },
    async immortal() { st.immortal = !st.immortal; await say([{ do: 'immortal', on: st.immortal }]); },
    async pack() { await say([{ do: 'monster', name: st.target.name, count: 5 }]); },
    async pos() { const p = ($('play-pos').value.match(/\d+/g) || []).map(Number); if (p.length !== 3) throw new Error('Escreva x, y, z.'); await say([{ do: 'go', x: p[0], y: p[1], z: p[2] }]); },
  };
  async function refresh() { // a field in use is left alone
    await load(); const a = document.activeElement, busy = a && a.closest && a.closest('#play-body') && /INPUT|SELECT/.test(a.tagName);
    if (st.job && st.job.status === 'running') { const { ok, data } = await B().api(`/api/jobs/${st.job.id}`, { allowError: true }); if (ok) st.job = data; }
    if (!busy) draw();
    await window.ForgeRobots.refresh();
  }
  function loop() { // the robots' part draws itself
    clearTimeout(st.timer);
    if ($('modal-play').classList.contains('hidden')) return;
    st.timer = setTimeout(async () => { try { await refresh(); } catch (e) { /* the Forge is closing */ } loop(); }, (st.job && st.job.status === 'running') || window.ForgeRobots.busy() ? 700 : 3000);
  }
  /** at: a place of the open map, else what the tab shows */
  async function open(at) {
    st.target = at && at.z !== undefined ? { kind: 'map', text: `o mapa em volta de ${at.x}, ${at.y}, ${at.z}`, x: at.x, y: at.y, z: at.z } : await targetOf(); await load();
    if (st.target.level) st.level = st.target.level;
    if (st.target.cls) { const c = st.state.classes.find((q) => q.name === st.target.cls); if (c) st.cls = c.id; } else if (st.target.level && !st.cls && st.state.classes.length) st.cls = st.state.classes[0].id;
    B().openModal('modal-play'); draw(); await window.ForgeRobots.open(Object.assign({}, st.target, st.target.kind === 'map' ? {} : { level: st.target.level }), st.state.ready); loop();
  }
  document.addEventListener('DOMContentLoaded', () => { $('btn-play').onclick = () => guard(() => open()); });
  if (document.readyState !== 'loading') $('btn-play').onclick = () => guard(() => open());
  window.ForgePlay = { open, radius: () => st.radius };
})();
