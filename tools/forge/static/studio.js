/* Cinders Forge: the studio of posts (O1163): a picture and a text about a zone, a boss or a unique item in both languages. The owner reads both,
   saves the picture, copies the text and posts them; nothing leaves this machine from here (core/studio_store.py draws). */
(() => {
  'use strict';
  const B = () => window.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), low = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const st = { d: null, kind: 'zone', key: '', f: null, w: null, lang: 'pt-BR', format: 'square', own: false, dark: 35, who: [], beta: true, pic: null, told: [], turn: 0, wait: 0, error: '' };
  const go = (fn) => Promise.resolve().then(fn).catch((e) => B().toast(e.message, true));
  const send = async (act, body) => { const { ok, data } = await B().api(`/api/studio/${act}`, { method: 'POST', body, allowError: true }); if (!ok) throw new Error(data.error || 'Não deu certo.'); return data; };
  const w = () => st.w[st.lang], full = () => `${w().post}${st.beta && w().date ? `\n\n${w().date}` : ''}\n${w().site}`.trim();

  async function activate() { if (!st.d) { $('studio-body').innerHTML = '<p class="muted">Abrindo o estúdio.</p>'; st.d = (await B().api('/api/studio')).data; await pick(st.d.subjects.zone[0].key); } else draw(); }
  async function pick(key) { st.key = key; const kind = st.kind, f = await send('facts', { kind, key }); if (st.key !== key || st.kind !== kind) return; st.f = f; st.w = JSON.parse(JSON.stringify(st.f.words)); st.who = st.f.who.slice(0, 3).map((q) => q.key); st.pic = null; draw(); paint(); read(); }
  async function paint() {
    clearTimeout(st.wait); old(); const mine = ++st.turn, el = $('su-pic'); if (el) el.classList.add('busy');
    try { const p = await send('picture', { kind: st.kind, key: st.key, lang: st.lang, format: st.format, kicker: w().kicker, title: w().title, line: w().line, date: st.beta ? w().date : '', own: st.own, dark: st.dark / 100, who: st.who }); if (mine !== st.turn) return; st.pic = p; st.error = ''; } catch (e) { if (mine !== st.turn) return; st.error = e.message; }
    see();
  }
  const old = () => { const b = $('su-save'); if (b) b.disabled = true; }; // the picture on screen no longer says what the fields say
  const soon = () => { st.turn += 1; old(); clearTimeout(st.wait); st.wait = setTimeout(paint, 500); };
  async function read() { const d = await send('read', { text: `${w().title}\n${w().line}\n${full()}`, lang: st.lang }); st.told = d.told; const el = $('su-told'); if (el) el.innerHTML = told(); }
  const told = () => st.told.map((t) => `<p class="cf-up">${esc(t)}</p>`).join('');
  function see() {
    const el = $('su-pic'); if (!el) return; el.classList.remove('busy');
    el.innerHTML = st.error ? `<p class="cf-up">${esc(st.error)}</p>` : st.pic ? `<img src="${st.pic.image}" alt="Imagem de ${esc(w().title)}">` : '<p class="muted">Desenhando.</p>';
    $('su-save').disabled = !st.pic || Boolean(st.error); $('su-size').textContent = st.pic ? `${st.pic.width} por ${st.pic.height}` : '';
  }

  function draw() {
    const rows = st.d.subjects[st.kind], now = rows.find((r) => r.key === st.key), text = (k, label, most, area) => `<label class="field"><span>${label}</span>${area ? `<textarea class="input" rows="3" maxlength="${most}" data-w="${k}">${esc(w()[k])}</textarea>` : `<input class="input" maxlength="${most}" data-w="${k}" value="${esc(w()[k])}">`}</label>`;
    $('studio-body').innerHTML = `<p class="muted">A Forge desenha a imagem e escreve um primeiro texto com os dados do jogo. Você revisa e posta. Nada sai daqui sozinho.</p>
      <div class="su-split"><div class="su-form">
        <h2>Sobre o quê</h2><div class="cf-pick" role="group" aria-label="Assunto">${Object.entries(st.d.kinds).map(([k, n]) => `<button type="button" class="btn-chip${k === st.kind ? ' active' : ''}" data-kind="${k}">${esc(n)}</button>`).join('')}</div>
        <label class="field"><span>${esc(st.d.kinds[st.kind])}</span><input class="input" id="su-key" list="su-keys" value="${esc(now ? now.pt : '')}"><datalist id="su-keys">${rows.map((r) => `<option value="${esc(r.pt)}">${r.level ? `Nível ${r.level}` : ''}${r.pt !== r.en ? ` ${esc(r.en)}` : ''}</option>`).join('')}</datalist></label>
        ${st.f.who.length > 1 ? `<div><span class="muted">Quem aparece, até três</span><div class="su-who">${st.f.who.map((q) => `<label class="lf-bool"><input type="checkbox" data-who="${esc(q.key)}"${st.who.includes(q.key) ? ' checked' : ''}${!st.who.includes(q.key) && st.who.length > 2 ? ' disabled' : ''}> ${esc(q.name)}</label>`).join('')}</div></div>` : ''}
        <h2>Imagem</h2><div class="ft-row"><label class="field"><span>Formato</span><select class="input" id="su-format">${Object.entries(st.d.formats).map(([k, v]) => `<option value="${k}"${k === st.format ? ' selected' : ''}>${esc(v[0])}</option>`).join('')}</select></label><label class="field"><span>Idioma</span><select class="input" id="su-lang"><option value="pt-BR">Português</option><option value="en"${st.lang === 'en' ? ' selected' : ''}>Inglês</option></select></label></div>
        ${text('kicker', 'Linha de cima', 40)}${text('title', 'Título', 60)}${text('line', 'Frase', 220, true)}
        <label class="lf-bool"><input type="checkbox" id="su-beta"${st.beta ? ' checked' : ''}> Pôr a data do beta</label>${st.beta ? text('date', 'Data', 90) : ''}
        <h2>Fundo</h2><label class="field"><span>Imagem de fundo</span><select class="input" id="su-own"><option value="">O castelo do site</option>${st.d.background ? `<option value="1"${st.own ? ' selected' : ''}>A imagem que você mandou</option>` : ''}</select></label>
        <div class="lp-tools"><label class="btn btn-secondary btn-sm">Mandar uma imagem<input type="file" id="su-file" accept="image/png,image/jpeg,image/webp" hidden></label><button type="button" class="btn btn-secondary btn-sm" id="su-map">Usar a vista do Editor</button></div>
        <label class="field"><span>Escurecer o fundo</span><input type="range" id="su-dark" min="0" max="80" step="5" value="${st.dark}"></label>
      </div><div class="su-see">
        ${st.d.pair ? '' : '<p class="cf-up">Sem o par do cliente a figura não aparece. Aponte a pasta dele em Ajustes.</p>'}<div class="su-pic" id="su-pic"></div>
        <div class="lp-tools"><button type="button" class="btn btn-primary" id="su-save">Salvar a imagem</button><span class="muted" id="su-size"></span></div>
        <h2>Texto do post</h2><textarea class="input" id="su-post" rows="8" maxlength="4000" aria-label="Texto do post">${esc(w().post)}</textarea><p class="muted">${st.beta && w().date ? 'A data do beta e o endereço do site entram no fim quando você copia.' : 'O endereço do site entra no fim quando você copia.'}</p><div id="su-told">${told()}</div>
        <div class="lp-tools"><button type="button" class="btn btn-primary" id="su-copy">Copiar o texto</button></div>
      </div></div>`;
    wire(); see();
  }
  async function background(data) { await send('background', { data }); st.d.background = true; st.own = true; draw(); paint(); }
  function wire() {
    const el = $('studio-body'), each = (q, fn) => el.querySelectorAll(q).forEach(fn);
    each('[data-kind]', (b) => { b.onclick = () => go(() => { st.kind = b.dataset.kind; return pick(st.d.subjects[st.kind][0].key); }); });
    $('su-key').onchange = (e) => go(() => { const v = low(e.target.value.trim()), r = st.d.subjects[st.kind].find((q) => low(q.pt) === v || low(q.en) === v); if (!r) throw new Error('Escolha um nome da lista.'); return pick(r.key); });
    each('[data-who]', (c) => { c.onchange = () => { st.who = c.checked ? [...st.who, c.dataset.who] : st.who.filter((k) => k !== c.dataset.who); draw(); paint(); }; });
    $('su-format').onchange = (e) => { st.format = e.target.value; paint(); }; $('su-lang').onchange = (e) => { st.lang = e.target.value; draw(); paint(); go(read); };
    each('[data-w]', (i) => { i.oninput = () => { w()[i.dataset.w] = i.value; soon(); }; i.onchange = () => go(read); });
    $('su-beta').onchange = (e) => { st.beta = e.target.checked; draw(); paint(); }; $('su-own').onchange = (e) => { st.own = Boolean(e.target.value); paint(); }; $('su-dark').onchange = (e) => { st.dark = Number(e.target.value); paint(); };
    $('su-file').onchange = (e) => { const f = e.target.files[0]; if (!f) return; go(async () => { // at most 2400 points a side, so a photo of any size fits
      let im; try { im = await createImageBitmap(f); } catch (x) { throw new Error('Não consegui abrir a imagem. Use PNG, JPG ou WebP.'); }
      const k = Math.min(1, 2400 / Math.max(im.width, im.height)), c = Object.assign(document.createElement('canvas'), { width: Math.round(im.width * k), height: Math.round(im.height * k) }); c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); await background(c.toDataURL('image/jpeg', 0.93));
    }); };
    $('su-map').onclick = () => go(async () => { const E = window.ForgeEd, at = E && E.map && await window.ForgeEditor.spot(); if (!at) throw new Error('Abra um mapa no Editor, deixe o lugar na tela e volte aqui.');
      const N = 34, S = 64, c = Object.assign(document.createElement('canvas'), { width: N * S, height: N * S }), g = c.getContext('2d'), paintMap = () => { g.imageSmoothingEnabled = false; g.fillStyle = '#000'; g.fillRect(0, 0, c.width, c.height); E.piece(g, at.x - N / 2, at.y - N / 2, at.z, N, N, S, 0); };
      paintMap(); await new Promise((r) => setTimeout(r, 1500)); paintMap(); return background(c.toDataURL('image/jpeg', 0.93)); });
    $('su-post').oninput = (e) => { w().post = e.target.value; }; $('su-post').onchange = () => go(read);
    $('su-save').onclick = () => { const a = document.createElement('a'); a.href = st.pic.image; a.download = st.pic.name; a.click(); };
    $('su-copy').onclick = () => go(async () => { await navigator.clipboard.writeText(full()); B().toast('Texto copiado.'); });
  }
  window.ForgeStudio = { activate, state: st };
})();
