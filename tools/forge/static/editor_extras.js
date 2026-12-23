/* Cinders Forge map editor, the comforts of O1071: an imported map seen under the mouse before it is placed, how each decoration is laid and
   sways, the bar of pinned brushes, random creature colours. The placing rules are in editor_core.js (C.placing). */
(() => {
  'use strict';
  const E = window.ForgeEd, U = E.ui, C = E.C, { $, store } = E, { esc, field, opts } = U;
  const lib = () => E.cat.raw.library || (E.cat.raw.library = {});

  // ---------------------------------------------------------------- an imported map under the mouse
  const MODES = [['empty', 'manter o que existe'], ['add', 'somar os objetos por cima'], ['replace', 'trocar pelo que chega']];
  /** the colours of the imported floor as a small canvas */
  function picture(v) {
    const cv = document.createElement('canvas'), raw = atob(v.data); cv.width = v.w; cv.height = v.h; const g = cv.getContext('2d'), im = g.createImageData(v.w, v.h);
    for (let i = 0; i < raw.length; i++) { const c = raw.charCodeAt(i); if (!c) continue; im.data[i * 4] = Math.floor(c / 36) * 51; im.data[i * 4 + 1] = (Math.floor(c / 6) % 6) * 51; im.data[i * 4 + 2] = (c % 6) * 51; im.data[i * 4 + 3] = 255; }
    g.putImageData(im, 0, 0); return cv;
  }
  E.importGhost = async (d) => {
    const v = await E.api('import-view', {}), box = v.box, W = box[3] - box[0] + 1, H = box[4] - box[1] + 1;
    const q = await U.ask(`Trazer ${d.import}`, [['mode', 'Onde já existe mapa', store.get('importMode', 'empty'), MODES], ['how', 'Onde colocar', 'mouse', [['mouse', 'escolher com o mouse'], ['same', 'na mesma posição de origem']]]], 'Continuar'); if (!q) return;
    store.set('importMode', q.mode);
    const put = async (at) => { const r = await U.job('import', { at, mode: q.mode, box }, 'Trazendo'); E.bulkDone(r); E.toast(`${r.tiles} tiles e ${r.spawn_count} spawns trazidos. Ctrl+Z desfaz.`); };
    if (q.how === 'same') { await put(box.slice(0, 3)); E.go(box[0] + (W >> 1), box[1] + (H >> 1), v.main); return; }
    const pic = picture(v), corner = (x, y, z) => [x - (W >> 1), y - (H >> 1), z - (v.main - box[2])];
    if (v.tiles) await E.facts([...new Set(v.tiles.flatMap((t) => t[4].map(C.idOf)))]);
    const fits = ([x, y, z]) => (x < 0 || y < 0 || x + W > E.map.width || y + H > E.map.height ? 'Sai da borda do mapa.' : z < 0 || z + box[5] - box[2] > 15 ? 'Os andares dele não cabem a partir deste.' : '');
    U.startStamp({ label: `Trazer ${d.import}`, pad: v.tiles ? (Math.max(W, H) >> 1) + 2 : 8, up: v.tiles ? v.main - box[2] : 0,
      build(tx, x, y, z) {
        const at = corner(x, y, z), why = fits(at); if (why) return { why };
        const out = { keys: [], pic: { cv: pic, x: at[0], y: at[1], w: W, h: H, z, plain: !v.tiles }, info: `${W} x ${H}, ${v.count} tiles` }; if (!v.tiles) return out;
        let over = 0;
        for (const [a, b, c, flags, items] of v.tiles) {
          const p = [at[0] + a, at[1] + b, at[2] + c], old = tx.get(...p), full = old && old[2].length; if (full) over++;
          if (full && q.mode === 'empty') continue;
          const have = full && q.mode === 'add' ? new Set(old[2].map(C.idOf)) : null;
          tx.set(...p, have ? [old[0] | flags, old[1], [...old[2], ...items.filter((i) => !E.cat.isGround(i) && !have.has(C.idOf(i)))]] : [flags, 0, items]); out.keys.push(C.key(...p));
        }
        if (over) out.info += `, ${over} já ocupados`; return out;
      },
      async drop(x, y, z) { const at = corner(x, y, z), why = fits(at); if (why) throw new Error(why); await put(at); return true; } });
    E.toast('Clique onde o mapa fica. Troque de andar com PgUp e PgDn. Esc cancela.');
  };

  // ---------------------------------------------------------------- how a decoration is laid
  const plain = (n) => n.replace(/^cinders /, '').replace(/_/g, ' ');
  E.placeForm = async (name) => {
    const d = E.cat.doodads[name]; if (!d) return; const l = lib(), p = (l.placing || {})[name] || {}, w = (l.wind || {})[name];
    const q = await U.ask(`Como fica: ${plain(name)}`, [
      ['where', 'Onde nasce', p.where || '', [['', 'em qualquer lugar'], ['wall', 'encostado em parede ou rocha'], ['edge', 'na beira do terreno'], ['open', 'longe de paredes']]],
      ['group', 'Agrupamento', String(p.group || 0), [['0', 'espalhado'], ['4', 'moitas pequenas'], ['8', 'moitas médias'], ['14', 'manchas grandes']]],
      ['gap', 'Distância mínima entre iguais', p.gap || 0, 'number'],
      ['h', 'Ids virados para parede ao norte ou sul', (p.h || []).join(', ')], ['v', 'Ids virados para parede a leste ou oeste', (p.v || []).join(', ')],
      ['wind', 'Vento', w === undefined ? '' : String(w), [['', 'automático'], ['0', 'parado'], ['1', 'leve'], ['2', 'médio'], ['3', 'forte']]]], 'Salvar');
    if (!q) return; const ids = (t) => [...new Set((String(t).match(/\d+/g) || []).map(Number).filter((i) => i >= 100 && i <= 65535))], next = { where: q.where, group: Number(q.group), gap: Math.max(0, Math.min(12, Number(q.gap) || 0)), h: ids(q.h), v: ids(q.v) };
    const had = JSON.stringify([l.placing, l.wind]); l.placing = Object.assign({}, l.placing); l.wind = Object.assign({}, l.wind);
    if (next.where || next.group || next.gap || next.h.length || next.v.length) l.placing[name] = next; else delete l.placing[name];
    if (q.wind === '') delete l.wind[name]; else l.wind[name] = Number(q.wind);
    try { await U.saveLib(); } catch (e) { [l.placing, l.wind] = JSON.parse(had); throw e; }
    await E.facts([...next.h, ...next.v]); E.toast(`${plain(name)}: jeito salvo.`); E.redraw();
  };
  /** how far an item sways: what the owner set for its group, else trees and tall plants by name */
  E.windOf = (id, m) => { const own = E.cat && (lib().wind || {})[E.cat.doodadOf.get(id)]; return own !== undefined ? own : m.b && m.h > 1 && /tree|bush|grass|fern|palm|vine/.test(m.n) ? 1 : 0; };

  // ---------------------------------------------------------------- pinned brushes
  const MOST = 10, pins = () => (Array.isArray(lib().pins) ? lib().pins : []), same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  E.isPin = (k) => pins().some((q) => same(q, k));
  E.pin = async (k) => { const l = lib(), had = pins(); if (!E.isPin(k) && had.length >= MOST) throw new Error(`A barra tem ${MOST} lugares. Tire um antes.`); l.pins = E.isPin(k) ? had.filter((q) => !same(q, k)) : [...had, k]; try { await U.saveLib(); } catch (e) { l.pins = had; throw e; } E.pinBar(); };
  E.pinBar = () => {
    const bar = $('ed-pins'); if (!bar || !E.cat) return; const list = pins().map((k) => U.resolve(k, ''));
    bar.classList.toggle('hidden', !list.some(Boolean));
    bar.innerHTML = list.map((e, i) => (e ? `<button type="button" class="ed-pin${E.T.tool === e.kind && U.active(e) ? ' active' : ''}" data-pin="${i}" title="${esc(plain(e.name))} (Alt+${(i + 1) % 10}). Botão direito tira.">${e.look ? `<img src="${E.lookUrl(e.look)}" alt="">` : U.icon(e.id, 28)}<kbd>${(i + 1) % 10}</kbd></button>` : '')).join('');
    bar.querySelectorAll('[data-pin]').forEach((b) => { const k = pins()[b.dataset.pin]; b.onclick = () => E.usePin(Number(b.dataset.pin)); b.oncontextmenu = (ev) => { ev.preventDefault(); E.pin(k).catch(E.fail); }; b.draggable = true; b.ondragstart = (ev) => ev.dataTransfer.setData('text/pin', b.dataset.pin); b.ondragover = (ev) => ev.preventDefault(); b.ondrop = (ev) => { ev.preventDefault(); ev.stopPropagation(); const from = Number(ev.dataTransfer.getData('text/pin') || -1), to = Number(b.dataset.pin), l = pins().slice(); if (from < 0 || from === to || !l[from]) return; l.splice(to, 0, ...l.splice(from, 1)); lib().pins = l; U.saveLib().then(E.pinBar).catch(E.fail); }; });
    U.paintIcons(bar);
  };
  E.usePin = (i) => { const k = pins()[i]; if (!k) return false; U.choose(k[0], k[1], false); return true; };

  // ---------------------------------------------------------------- creature colours that go together
  /** the engine's palette is 7 rows of 19 hues, hue 0 grey: [head, body, legs, feet] from one or two hues */
  E.someColours = (r) => { const hue = () => 1 + Math.floor(r() * 18), a = hue(), b = r() < 0.5 ? a : r() < 0.5 ? 1 + ((a + 8) % 18) : 1 + ((a + 2) % 18), at = (row, h) => row * 19 + h, row = (n, m) => n + Math.floor(r() * (m - n + 1)); return [at(row(0, 6), r() < 0.35 ? 0 : b), at(row(3, 6), a), at(row(4, 6), r() < 0.4 ? 0 : a), at(row(4, 6), r() < 0.5 ? 0 : b)]; };
})();
