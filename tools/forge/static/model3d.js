/* Cinders Forge: a 3D model drawn at the angle of the game (O1355). Reads a .glb (meshes, materials, textures, bones, clips) or an .obj, turns it to the
 * four sides, and draws it small with hard edges, few colours and a dark rim. Everything happens in the page: the file goes to no server. Runs in node. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined', MAXTRI = 400000, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  // ---------------------------------------------------------------- matrices, column by column as the file keeps them
  const ONE = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  const mul = (a, b) => { const o = new Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
  const trs = (t, q, s) => { const [x, y, z, w] = q; return [(1 - 2 * (y * y + z * z)) * s[0], 2 * (x * y + z * w) * s[0], 2 * (x * z - y * w) * s[0], 0, 2 * (x * y - z * w) * s[1], (1 - 2 * (x * x + z * z)) * s[1], 2 * (y * z + x * w) * s[1], 0, 2 * (x * z + y * w) * s[2], 2 * (y * z - x * w) * s[2], (1 - 2 * (x * x + y * y)) * s[2], 0, t[0], t[1], t[2], 1]; };
  const slerp = (a, b, t) => { let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], s = 1; if (d < 0) { d = -d; s = -1; } let u = 1 - t, v = t; if (d < 0.9995) { const o = Math.acos(d), n = Math.sin(o); u = Math.sin(u * o) / n; v = Math.sin(v * o) / n; } const q = a.map((e, i) => e * u + b[i] * s * v), l = Math.hypot(...q) || 1; return q.map((e) => e / l); };
  const srgb = (v) => 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(Math.max(0, v), 1 / 2.4) - 0.055);

  // ---------------------------------------------------------------- the files
  /** {prims: [{pos, nor, uv, col, joints, weights, index, mat, node}], mats, nodes, skins, clips, images} */
  function glb(buf) {
    const dv = new DataView(buf); if (buf.byteLength < 20 || dv.getUint32(0, true) !== 0x46546C67) throw new Error('Esse arquivo não é um .glb.'); if (dv.getUint32(4, true) !== 2) throw new Error('Só leio .glb da versão 2.');
    let js = null, bin = null; for (let p = 12; p + 8 <= buf.byteLength;) { const n = dv.getUint32(p, true), t = dv.getUint32(p + 4, true); if (p + 8 + n > buf.byteLength) throw new Error('O arquivo está cortado.'); if (t === 0x4E4F534A && !js) js = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, p + 8, n))); else if (t === 0x004E4942 && !bin) bin = { at: p + 8, n }; p += 8 + n; }
    if (!js) throw new Error('O arquivo está cortado.'); const need = (js.extensionsRequired || []).filter((e) => !['KHR_materials_unlit', 'KHR_texture_transform', 'KHR_mesh_quantization', 'KHR_materials_emissive_strength', 'KHR_materials_specular'].includes(e)); if (need.length) throw new Error(`O modelo usa uma compressão que não leio: ${need.join(', ')}. Exporte sem compressão.`);
    const KIND = { 5120: [1, 'getInt8', 127], 5121: [1, 'getUint8', 255], 5122: [2, 'getInt16', 32767], 5123: [2, 'getUint16', 65535], 5125: [4, 'getUint32', 1], 5126: [4, 'getFloat32', 1] }, WIDE = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
    const view = (i) => { const v = js.bufferViews[i]; if (!v || v.buffer || !bin || (v.byteOffset || 0) + v.byteLength > bin.n) throw new Error('O modelo guarda dados fora do arquivo. Exporte em um .glb só.'); return v; };
    const read = (i) => {
      const a = js.accessors[i], w = WIDE[a.type], [size, get, top] = KIND[a.componentType] || []; if (!w || !size) throw new Error('O modelo tem um dado que não leio.'); if (a.sparse) throw new Error('O modelo usa dados esparsos, que não leio. Exporte de novo sem isso.'); const out = new Float32Array(a.count * w); if (a.bufferView === undefined) return out;
      const v = view(a.bufferView), step = v.byteStride || size * w, at = bin.at + (v.byteOffset || 0) + (a.byteOffset || 0); if (at + step * (a.count - 1) + size * w > bin.at + bin.n) throw new Error('O arquivo está cortado.');
      for (let k = 0; k < a.count; k++) for (let c = 0; c < w; c++) { const q = dv[get](at + k * step + c * size, true); out[k * w + c] = a.normalized ? Math.max(-1, q / top) : q; } return out;
    };
    const nodes = (js.nodes || []).map((n) => ({ name: n.name || '', kids: n.children || [], m: n.matrix || null, t: n.translation || [0, 0, 0], r: n.rotation || [0, 0, 0, 1], s: n.scale || [1, 1, 1], mesh: n.mesh, skin: n.skin })), prims = [];
    const scene = (js.scenes || [])[js.scene || 0], tops = scene && scene.nodes ? scene.nodes : nodes.map((_n, i) => i).filter((i) => !nodes.some((q) => q.kids.includes(i))), seen = new Set(); const walk = (i) => { if (seen.has(i) || !nodes[i]) return; seen.add(i); nodes[i].kids.forEach(walk); }; tops.forEach(walk);
    nodes.forEach((n, i) => {
      if (n.mesh === undefined || !seen.has(i)) return;
      for (const p of js.meshes[n.mesh].primitives) {
        if (p.mode !== undefined && p.mode !== 4) continue; const a = p.attributes; if (a.POSITION === undefined) continue; const pos = read(a.POSITION), col = a.COLOR_0 === undefined ? null : read(a.COLOR_0);
        prims.push({ pos, nor: a.NORMAL === undefined ? null : read(a.NORMAL), uv: a.TEXCOORD_0 === undefined ? null : read(a.TEXCOORD_0), col, colw: col ? WIDE[js.accessors[a.COLOR_0].type] : 0, joints: a.JOINTS_0 === undefined ? null : read(a.JOINTS_0), weights: a.WEIGHTS_0 === undefined ? null : read(a.WEIGHTS_0), index: p.indices === undefined ? Float32Array.from({ length: pos.length / 3 }, (_v, k) => k) : read(p.indices), mat: p.material === undefined ? -1 : p.material, node: i });
      }
    });
    const mats = (js.materials || []).map((m) => { const q = m.pbrMetallicRoughness || {}, f = q.baseColorFactor || [1, 1, 1, 1], t = q.baseColorTexture, e = m.emissiveFactor || [0, 0, 0]; return { rgb: f.slice(0, 3).map(srgb), a: m.alphaMode === 'OPAQUE' || !m.alphaMode ? 1 : f[3], cut: m.alphaMode === 'MASK' ? (m.alphaCutoff === undefined ? 0.5 : m.alphaCutoff) : m.alphaMode === 'BLEND' ? 0.35 : 0, image: t && js.textures[t.index] ? js.textures[t.index].source : undefined, glow: Math.max(...e) > 0.25 && !m.emissiveTexture ? e.map(srgb) : null }; });
    const images = (js.images || []).map((m) => { if (m.bufferView === undefined) return null; const v = view(m.bufferView); return { mime: m.mimeType || 'image/png', bytes: new Uint8Array(buf, bin.at + (v.byteOffset || 0), v.byteLength) }; });
    const skins = (js.skins || []).map((s) => { const ib = s.inverseBindMatrices === undefined ? null : read(s.inverseBindMatrices); return { joints: s.joints, inv: s.joints.map((_j, k) => (ib ? Array.from(ib.subarray(k * 16, k * 16 + 16)) : ONE)) }; });
    const clips = (js.animations || []).map((a, n) => { let end = 0; const ways = a.channels.filter((c) => c.target.node !== undefined && ['translation', 'rotation', 'scale'].includes(c.target.path)).map((c) => { const s = a.samplers[c.sampler], time = read(s.input), val = read(s.output); end = Math.max(end, time[time.length - 1] || 0); return { node: c.target.node, path: c.target.path, time, val, step: s.interpolation === 'STEP', cubic: s.interpolation === 'CUBICSPLINE' }; }); return { name: a.name || `clipe ${n + 1}`, end, ways }; });
    return check({ prims, mats, nodes, tops, skins, clips, images });
  }
  function obj(text, mtl) {
    const colour = { '': [170, 170, 170] }; let now = ''; for (const l of String(mtl || '').split('\n')) { const w = l.trim().split(/\s+/); if (w[0] === 'newmtl') { now = w.slice(1).join(' '); colour[now] = [170, 170, 170]; } else if (/^Kd$/.test(w[0]) && w.length > 3) colour[now] = w.slice(1, 4).map((v) => clamp(Number(v) * 255, 0, 255)); }
    const P = [], N = [], by = new Map(); let mat = ''; const num = (w) => w.slice(1, 4).map(Number), at = (s, n) => { const i = parseInt(s, 10); return i < 0 ? n + i : i - 1; };
    for (const l of String(text).split('\n')) {
      const w = l.trim().split(/\s+/); if (w[0] === 'v') P.push(num(w)); else if (w[0] === 'vn') N.push(num(w)); else if (w[0] === 'usemtl') mat = w.slice(1).join(' ');
      else if (w[0] === 'f') { const c = w.slice(1).map((q) => { const s = q.split('/'); return [P[at(s[0], P.length)], s[2] ? N[at(s[2], N.length)] : null]; }); if (c.some((q) => !q[0])) throw new Error('O .obj tem uma face sem ponto.'); if (!by.has(mat)) by.set(mat, { pos: [], nor: [], full: true }); const m = by.get(mat); for (let i = 2; i < c.length; i++) for (const q of [c[0], c[i - 1], c[i]]) { m.pos.push(...q[0]); if (q[1]) m.nor.push(...q[1]); else m.full = false; } }
    }
    const keys = [...by.keys()]; return check({ prims: keys.map((k, i) => { const m = by.get(k); return { pos: Float32Array.from(m.pos), nor: m.full ? Float32Array.from(m.nor) : null, uv: null, col: null, colw: 0, joints: null, weights: null, index: Float32Array.from({ length: m.pos.length / 3 }, (_v, n) => n), mat: i, node: 0 }; }), mats: keys.map((k) => ({ rgb: colour[k] || colour[''], a: 1, cut: 0, image: undefined, glow: null })), nodes: [{ name: '', kids: [], m: null, t: [0, 0, 0], r: [0, 0, 0, 1], s: [1, 1, 1] }], tops: [0], skins: [], clips: [], images: [] });
  }
  function check(m) {
    m.tris = m.prims.reduce((n, p) => n + Math.floor(p.index.length / 3), 0); if (!m.tris) throw new Error('O modelo não tem nenhuma face.'); if (m.tris > MAXTRI) throw new Error(`O modelo tem ${m.tris.toLocaleString('pt-BR')} faces. O limite é ${MAXTRI.toLocaleString('pt-BR')}: reduza antes.`);
    for (const p of m.prims) { const n = p.pos.length / 3; for (const i of p.index) if (!(i < n)) throw new Error('O modelo aponta para um ponto que não existe.'); } return m;
  }

  // ---------------------------------------------------------------- a pose: every corner of every face in the world, [x, height, towards the viewer]
  function sample(way, t) {
    const T = way.time, w = way.path === 'rotation' ? 4 : 3, get = (k) => { const o = way.cubic ? (k * 3 + 1) * w : k * w; return Array.from(way.val.subarray(o, o + w)); }; let i = 0; while (i + 1 < T.length && T[i + 1] <= t) i++; if (i + 1 >= T.length || t <= T[0]) return get(i);
    if (way.step) return get(i); const u = (t - T[i]) / (T[i + 1] - T[i] || 1), a = get(i), b = get(i + 1); return w === 4 ? slerp(a, b, u) : a.map((v, k) => v + (b[k] - v) * u);
  }
  function pose(m, clip, t) {
    const now = m.nodes.map((n) => ({ t: n.t, r: n.r, s: n.s, m: n.m })); if (clip) for (const w of clip.ways) { const q = now[w.node]; if (!q) continue; q[{ translation: 't', rotation: 'r', scale: 's' }[w.path]] = sample(w, t); q.m = null; }
    const G = []; const walk = (i, up) => { if (G[i]) return; const q = now[i]; G[i] = mul(up, q.m || trs(q.t, q.r, q.s)); m.nodes[i].kids.forEach((k) => walk(k, G[i])); }; m.tops.forEach((i) => walk(i, ONE));
    return m.prims.map((p) => {
      const n = p.pos.length / 3, out = new Float32Array(n * 3), nor = p.nor && new Float32Array(n * 3), skin = p.joints && p.weights && m.nodes[p.node].skin !== undefined ? m.skins[m.nodes[p.node].skin] : null, J = skin ? skin.joints.map((j, k) => mul(G[j] || ONE, skin.inv[k])) : null;
      for (let i = 0; i < n; i++) {
        let M = G[p.node] || ONE; if (J) { M = new Array(16).fill(0); let sum = 0; for (let k = 0; k < 4; k++) { const w = p.weights[i * 4 + k], j = J[p.joints[i * 4 + k]]; if (!w || !j) continue; sum += w; for (let c = 0; c < 16; c++) M[c] += j[c] * w; } if (!sum) M = G[p.node] || ONE; else if (Math.abs(sum - 1) > 1e-3) M = M.map((v) => v / sum); }
        const x = p.pos[i * 3], y = p.pos[i * 3 + 1], z = p.pos[i * 3 + 2]; for (let c = 0; c < 3; c++) out[i * 3 + c] = M[c] * x + M[4 + c] * y + M[8 + c] * z + M[12 + c];
        if (nor) { const a = p.nor[i * 3], b = p.nor[i * 3 + 1], d = p.nor[i * 3 + 2]; for (let c = 0; c < 3; c++) nor[i * 3 + c] = M[c] * a + M[4 + c] * b + M[8 + c] * d; }
      }
      return { pos: out, nor };
    });
  }
  const bounds = (ps) => { const b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]; for (const p of ps) for (let i = 0; i < p.pos.length; i++) { const c = i % 3, v = p.pos[i]; if (v < b[c]) b[c] = v; if (v > b[c + 3]) b[c + 3] = v; } return b; };
  /** the times of `n` frames over a clip that loops: the last frame is not the first again */
  const times = (clip, n) => Array.from({ length: n }, (_v, i) => (clip ? (clip.end * i) / n : 0));
  const WALK = ['walk', 'andar', 'run', 'correr', 'move'], IDLE = ['idle', 'breath', 'stand', 'parado', 'respira'], find = (clips, words) => { for (const w of words) { const i = clips.findIndex((c) => c.name.toLowerCase().includes(w)); if (i >= 0) return i; } return -1; };

  // ---------------------------------------------------------------- the picture
  const LOOKS = { figure: { label: 'Criatura ou personagem', lean: 0.25, tilt: 0.34, high: 0.94 }, thing: { label: 'Objeto do cenário', lean: 0.5, tilt: 1, high: 0.5 } };
  const SIDES = [[-1, 0], [0, 1], [1, 0], [0, -1]]; // north, east, south, west: [cos, sin] of the turn about the height; a model looks at the viewer
  /** where a point of the world falls on the picture, before the scale */
  const place = (o) => (x, h, z) => [x - o.lean * h, o.tilt * z - o.high * h];
  /** draws every frame of every side: {w, h, cols, rows, data}. rows = frames (or the one side of a thing is one row of frames) */
  function draw(m, o, tex) {
    const SS = 3, S = o.size * 32, W = S * SS, sides = o.look === 'figure' ? [0, 1, 2, 3] : [o.side === undefined ? 2 : o.side], idle = m.clips[o.idle], walk = m.clips[o.walk], list = [...times(idle, idle ? o.idles : 1).map((t) => [idle, t]), ...(o.look === 'figure' && walk ? times(walk, o.walks).map((t) => [walk, t]) : [])];
    const first = pose(m, list[0][0], list[0][1]), b0 = bounds(first), tall = b0[4] - b0[1] || 1, mid = [(b0[0] + b0[3]) / 2, b0[1], (b0[2] + b0[5]) / 2], poses = [], put = place(o);
    // a walk that travels stays on the spot: the way from the first to the last moment is taken off evenly
    const drift = new Map(); for (const c of [idle, walk]) if (c && !drift.has(c)) { const a = bounds(pose(m, c, 0)), z = bounds(pose(m, c, c.end)), d = [0, 2].map((k) => (z[k] + z[k + 3] - a[k] - a[k + 3]) / 2); drift.set(c, Math.hypot(...d) > tall * 0.2 ? d : [0, 0]); }
    const box = [Infinity, Infinity, -Infinity, -Infinity], base = [Infinity, Infinity, -Infinity, -Infinity];
    for (const [c, t] of list) {
      const ps = pose(m, c, t), d = c && c.end ? drift.get(c).map((v) => (v * t) / c.end) : [0, 0]; poses.push(ps);
      for (const p of ps) for (let i = 0; i < p.pos.length; i += 3) {
        p.pos[i] -= mid[0] + d[0]; p.pos[i + 1] -= mid[1]; p.pos[i + 2] -= mid[2] + d[1];
        for (const s of sides) { const [co, si] = SIDES[s], x = p.pos[i] * co + p.pos[i + 2] * si, z = -p.pos[i] * si + p.pos[i + 2] * co, [u, v] = put(x, p.pos[i + 1], z); box[0] = Math.min(box[0], u); box[1] = Math.min(box[1], v); box[2] = Math.max(box[2], u); box[3] = Math.max(box[3], v); if (p.pos[i + 1] < tall * 0.06) { base[0] = Math.min(base[0], x); base[1] = Math.min(base[1], o.tilt * z); base[2] = Math.max(base[2], x); base[3] = Math.max(base[3], o.tilt * z); } }
      }
    }
    // the standing point of our figures, the corner of the tile for a thing; the largest scale that keeps every frame inside
    const foot = o.look === 'figure' ? [(o.size - 1) * 32 + 16.5, (o.size - 1) * 32 + (o.size === 1 ? 24 : o.size === 2 ? 24 : 21)] : null, room = (k) => (foot ? [foot[0] + box[0] * k, foot[1] + box[1] * k, S - foot[0] - box[2] * k, S - foot[1] - box[3] * k] : [S - (box[2] - box[0]) * k - 2, S - (box[3] - box[1]) * k - 2]).every((v) => v >= 1); let lo = 0, hi = (S * 4) / tall; for (let i = 0; i < 40; i++) { const k = (lo + hi) / 2; if (room(k)) lo = k; else hi = k; }
    const scale = lo * clamp(o.scale || 1, 0.1, 1), at = foot || (() => { const wide = (base[2] - base[0]) * scale, deep = (base[3] - base[1]) * scale, x = wide > 32 ? S - 1 - base[2] * scale : S - 16 - ((base[0] + base[2]) / 2) * scale, y = deep > 32 ? S - 1 - base[3] * scale : S - 16 - ((base[1] + base[3]) / 2) * scale; return [clamp(x, 1 - box[0] * scale, S - 1 - box[2] * scale), clamp(y, 1 - box[1] * scale, S - 1 - box[3] * scale)]; })();
    const cols = foot ? sides.length : list.length, rows = foot ? list.length : 1, sheet = { w: cols * S, h: rows * S, cols, rows, size: S, data: new Uint8ClampedArray(cols * S * rows * S * 4), frames: [idle ? o.idles : 1, ...(foot && walk ? [o.walks] : [])], tall: Math.round(tall * o.high * scale) };
    const light = (() => { const v = [-0.62, 0.66, 0.42], l = Math.hypot(...v); return v.map((q) => q / l); })(), deepest = new Float32Array(W * W), ink = new Float32Array(W * W * 3), lit = new Uint8Array(W * W);
    poses.forEach((ps, f) => sides.forEach((s, c) => { deepest.fill(-Infinity); lit.fill(0); raster(m, ps, SIDES[s], o, scale, at, W, SS, light, tex, deepest, ink, lit); small(sheet, foot ? c : f, foot ? f : 0, S, SS, W, deepest, ink, lit, o, scale); }));
    palette(sheet, o.colours || 32); return sheet;
  }
  const bands = [0.34, 0.58, 0.82, 1, 1.16];
  function raster(m, ps, [co, si], o, scale, at, W, SS, L, tex, deepest, ink, lit) {
    const k = scale * SS, near = o.tilt ? o.high / o.tilt : 1, strength = o.contrast === undefined ? 1 : o.contrast;
    m.prims.forEach((p, pi) => {
      const q = ps[pi], n = q.pos.length / 3, X = new Float32Array(n), Y = new Float32Array(n), D = new Float32Array(n), R = new Float32Array(n * 3), mat = m.mats[p.mat] || { rgb: [170, 170, 170], a: 1, cut: 0 }, im = mat.image === undefined || !p.uv ? null : tex && tex[mat.image];
      for (let i = 0; i < n; i++) { const a = q.pos[i * 3], h = q.pos[i * 3 + 1], b = q.pos[i * 3 + 2], x = a * co + b * si, z = -a * si + b * co; X[i] = (x - o.lean * h) * k + at[0] * SS; Y[i] = (o.tilt * z - o.high * h) * k + at[1] * SS; D[i] = h + near * z + o.lean * x; R[i * 3] = x; R[i * 3 + 1] = h; R[i * 3 + 2] = z; }
      for (let t = 0; t + 2 < p.index.length; t += 3) {
        const i = p.index[t], j = p.index[t + 1], l = p.index[t + 2], area = (X[j] - X[i]) * (Y[l] - Y[i]) - (X[l] - X[i]) * (Y[j] - Y[i]); if (!area) continue;
        // the light of the face, or of its corners when the file has them; always the side the viewer sees
        const e = [0, 1, 2].map((c) => R[j * 3 + c] - R[i * 3 + c]), g = [0, 1, 2].map((c) => R[l * 3 + c] - R[i * 3 + c]), face = [e[1] * g[2] - e[2] * g[1], e[2] * g[0] - e[0] * g[2], e[0] * g[1] - e[1] * g[0]], seen = face[0] * o.lean + face[1] + face[2] * near < 0 ? -1 : 1, fl = Math.hypot(...face) || 1;
        const shine = q.nor ? [i, j, l].map((v) => { const a = q.nor[v * 3], h = q.nor[v * 3 + 1], b = q.nor[v * 3 + 2], x = a * co + b * si, z = -a * si + b * co, len = Math.hypot(x, h, z) || 1, sgn = (x * face[0] + h * face[1] + z * face[2]) * seen < 0 ? -1 : 1; return (sgn * (x * L[0] + h * L[1] + z * L[2])) / len; }) : new Array(3).fill((seen * (face[0] * L[0] + face[1] * L[1] + face[2] * L[2])) / fl);
        const x0 = Math.max(0, Math.ceil(Math.min(X[i], X[j], X[l]) - 0.5)), x1 = Math.min(W - 1, Math.floor(Math.max(X[i], X[j], X[l]) - 0.5)), y0 = Math.max(0, Math.ceil(Math.min(Y[i], Y[j], Y[l]) - 0.5)), y1 = Math.min(W - 1, Math.floor(Math.max(Y[i], Y[j], Y[l]) - 0.5));
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
          const px = x + 0.5, py = y + 0.5, v = ((px - X[i]) * (Y[l] - Y[i]) - (X[l] - X[i]) * (py - Y[i])) / area, w = ((X[j] - X[i]) * (py - Y[i]) - (px - X[i]) * (Y[j] - Y[i])) / area, u = 1 - v - w; if (u < -1e-6 || v < -1e-6 || w < -1e-6) continue;
          const d = u * D[i] + v * D[j] + w * D[l], c = y * W + x; if (d <= deepest[c]) continue; let [r, gr, b] = mat.rgb, al = mat.a;
          if (im) { const s = u * p.uv[i * 2] + v * p.uv[j * 2] + w * p.uv[l * 2], tt = u * p.uv[i * 2 + 1] + v * p.uv[j * 2 + 1] + w * p.uv[l * 2 + 1], ix = Math.min(im.w - 1, Math.floor((s - Math.floor(s)) * im.w)), iy = Math.min(im.h - 1, Math.floor((tt - Math.floor(tt)) * im.h)), a = (iy * im.w + ix) * 4; r = (r * im.data[a]) / 255; gr = (gr * im.data[a + 1]) / 255; b = (b * im.data[a + 2]) / 255; al *= im.data[a + 3] / 255; }
          if (p.col) { const cw = p.colw, mix = (z) => srgb(u * p.col[i * cw + z] + v * p.col[j * cw + z] + w * p.col[l * cw + z]) / 255; r *= mix(0); gr *= mix(1); b *= mix(2); }
          if (mat.cut && al < mat.cut) continue; deepest[c] = d; lit[c] = 1; let sh = 1, glow = mat.glow;
          if (glow) { r = glow[0]; gr = glow[1]; b = glow[2]; } else { const raw = u * shine[0] + v * shine[1] + w * shine[2], bn = bands[clamp(Math.floor((raw * 0.5 + 0.5) * 5), 0, 4)]; sh = 1 + (bn - 1) * strength; }
          // shadows turn towards blue, lights towards yellow, as our pixel art does
          const cool = clamp(1 - sh, 0, 1) * 0.22, warm = clamp(sh - 1, 0, 1) * 0.5, br = glow ? 1 : o.bright === undefined ? 0.9 : o.bright; ink[c * 3] = r * sh * br * (1 - cool * 0.5 + warm); ink[c * 3 + 1] = gr * sh * br * (1 - cool * 0.25 + warm * 0.6); ink[c * 3 + 2] = b * sh * br * (1 + cool) + cool * 14;
        }
      }
    });
  }
  /** SS x SS samples a pixel: half covered is drawn, no half-transparent edge; the rim and the steps inside the figure are dark */
  function small(sheet, c, f, S, SS, W, deepest, ink, lit, o, scale) {
    const on = new Uint8Array(S * S), deep = new Float32Array(S * S), rgb = new Float32Array(S * S * 3), in_ = (x, y) => x >= 0 && y >= 0 && x < S && y < S && on[y * S + x];
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { let n = 0, d = -Infinity; const q = y * S + x, s = [0, 0, 0]; for (let b = 0; b < SS; b++) for (let a = 0; a < SS; a++) { const k = (y * SS + b) * W + x * SS + a; if (!lit[k]) continue; n++; d = Math.max(d, deepest[k]); for (let z = 0; z < 3; z++) s[z] += ink[k * 3 + z]; } if (n * 2 < SS * SS) continue; on[q] = 1; deep[q] = d; for (let z = 0; z < 3; z++) rgb[q * 3 + z] = s[z] / n; }
    const step = 7 / (scale || 1);
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      const q = y * S + x; if (!on[q]) continue; const near = [[1, 0], [-1, 0], [0, 1], [0, -1]], edge = near.some(([a, b]) => !in_(x + a, y + b)), behind = !edge && near.some(([a, b]) => deep[(y + b) * S + x + a] - deep[q] > step); let m = edge ? (o.rim === undefined ? 0.34 : o.rim) : behind ? 0.62 : 1;
      if (edge && !near.some(([a, b]) => in_(x + a, y + b))) continue; // a lone dot is no figure
      const p = ((f * S + y) * sheet.w + c * S + x) * 4; for (let z = 0; z < 3; z++) sheet.data[p + z] = rgb[q * 3 + z] * m + (m < 1 && z === 2 ? 6 : 0); sheet.data[p + 3] = 255;
    }
  }
  /** one palette for the whole sheet: median cut in a light space, then each pixel takes its nearest colour */
  function palette(sheet, n) {
    const d = sheet.data, count = new Map(); for (let i = 0; i < d.length; i += 4) if (d[i + 3]) { const k = ((d[i] >> 2) << 12) | ((d[i + 1] >> 2) << 6) | (d[i + 2] >> 2); const c = count.get(k) || [0, 0, 0, 0]; c[0] += d[i]; c[1] += d[i + 1]; c[2] += d[i + 2]; c[3]++; count.set(k, c); } if (!count.size) throw new Error('O modelo não apareceu na figura.');
    const pts = [...count.values()].map((c) => [c[0] / c[3], c[1] / c[3], c[2] / c[3], c[3]]), W = [0.9, 1.2, 0.7]; let boxes = [pts];
    while (boxes.length < n) { let best = -1, top = 0, ax = 0; boxes.forEach((b, i) => { if (b.length < 2) return; for (let a = 0; a < 3; a++) { let lo = 255, hi = 0, w = 0; for (const p of b) { lo = Math.min(lo, p[a]); hi = Math.max(hi, p[a]); w += p[3]; } const v = (hi - lo) * W[a] * Math.pow(w, 0.25); if (v > top) { top = v; best = i; ax = a; } } }); if (best < 0) break; const b = boxes[best].slice().sort((p, q) => p[ax] - q[ax] || p[0] - q[0] || p[1] - q[1] || p[2] - q[2]), half = b.reduce((s, p) => s + p[3], 0) / 2; let s = 0, i = 0; while (i < b.length - 1 && (i === 0 || s + b[i][3] <= half)) { s += b[i][3]; i++; } boxes.splice(best, 1, b.slice(0, i), b.slice(i)); }
    const pal = boxes.map((b) => { const w = b.reduce((s, p) => s + p[3], 0); return [0, 1, 2].map((a) => Math.round(b.reduce((s, p) => s + p[a] * p[3], 0) / w)); }), memo = new Map();
    for (let i = 0; i < d.length; i += 4) if (d[i + 3]) { const k = (d[i] << 16) | (d[i + 1] << 8) | d[i + 2]; let c = memo.get(k); if (!c) { let best = Infinity; for (const p of pal) { const v = ((p[0] - d[i]) * W[0]) ** 2 + ((p[1] - d[i + 1]) * W[1]) ** 2 + ((p[2] - d[i + 2]) * W[2]) ** 2; if (v < best) { best = v; c = p; } } if (c[0] > 250 && c[1] < 6 && c[2] > 250) c = [244, 8, 244]; memo.set(k, c); } d[i] = c[0]; d[i + 1] = c[1]; d[i + 2] = c[2]; }
    sheet.colours = new Set([...memo.values()].map(String)).size;
  }
  const pure = { glb, obj, pose, bounds, draw, LOOKS, WALK, IDLE, find, MAXTRI };
  if (node) { module.exports = pure; return; }
  root.ForgeModel3D = pure;

  // ---------------------------------------------------------------- the page
  const B = () => root.ForgeBridge, $ = (id) => document.getElementById(id), esc = (s) => B().esc(String(s === undefined || s === null ? '' : s)), box = () => $('spr-view-model');
  const fresh = (look) => ({ look, size: look === 'figure' ? 2 : 1, side: 2, scale: 1, bright: 0.9, contrast: 1, colours: 32, rim: 0.34, idles: 4, walks: 8, idle: -1, walk: -1, ...(({ lean, tilt, high }) => ({ lean, tilt, high }))(LOOKS[look]) });
  const st = { m: null, name: '', tex: [], o: fresh('figure'), sheet: null, timer: 0, tick: 0, wait: 0, zoom: 3, turn: 0 }, go = (fn) => (ev) => Promise.resolve().then(() => fn(ev)).catch((e) => B().toast(e.message, true));
  async function picture(im) { if (!im) return null; const bm = await createImageBitmap(new Blob([im.bytes], { type: im.mime })), k = Math.min(1, 1024 / Math.max(bm.width, bm.height)), w = Math.max(1, Math.round(bm.width * k)), h = Math.max(1, Math.round(bm.height * k)), c = Object.assign(document.createElement('canvas'), { width: w, height: h }).getContext('2d'); c.drawImage(bm, 0, 0, w, h); return { w, h, data: c.getImageData(0, 0, w, h).data }; }
  async function take(files) {
    const list = [...(files.length === undefined || files.name ? [files] : files)], f = list.find((q) => /\.(glb|obj)$/i.test(q.name)); if (!f) throw new Error('Escolha um arquivo .glb ou .obj.'); if (f.size > 80e6) throw new Error('O modelo passa de 80 MB.');
    const turn = ++st.turn, mtl = list.find((q) => /\.mtl$/i.test(q.name)), m = /\.glb$/i.test(f.name) ? glb(await f.arrayBuffer()) : obj(await f.text(), mtl ? await mtl.text() : ''), tex = await Promise.all(m.images.map((i) => picture(i).catch(() => null))); if (turn !== st.turn) return;
    Object.assign(st, { m, tex, name: f.name.replace(/\.[^.]+$/, '') }); const moves = m.clips.length > 0; st.o = fresh(moves || st.o.look === 'figure' ? 'figure' : 'thing'); st.o.walk = find(m.clips, WALK); st.o.idle = find(m.clips, IDLE); show(); make();
  }
  const soon = () => { clearTimeout(st.wait); st.wait = setTimeout(make, 200); };
  function make() { if (!st.m) return; const t0 = performance.now(); try { st.sheet = draw(st.m, st.o, st.tex); } catch (e) { st.sheet = null; B().toast(e.message, true); } paint(Math.round(performance.now() - t0)); }
  const canvas = (s) => { const c = Object.assign(document.createElement('canvas'), { width: s.w, height: s.h }); c.getContext('2d').putImageData(new ImageData(s.data, s.w, s.h), 0, 0); return c; };
  function paint(ms) {
    const s = st.sheet, see = $('m3-see'); stop(); if (!see) return; if (!s) { see.innerHTML = '<p class="muted">Abra um modelo para ver a figura.</p>'; return; }
    see.innerHTML = `<canvas id="m3-stage" width="${s.size * (s.cols > 1 && st.o.look === 'figure' ? 4 : 1)}" height="${s.size}" style="image-rendering:pixelated;max-width:100%;border-radius:6px;background:#3b4238;width:${s.size * (st.o.look === 'figure' ? 4 : 1) * st.zoom}px"></canvas>
      <p class="muted">${esc(s.w)} x ${esc(s.h)} px, ${esc(s.colours)} cores, ${esc(s.tall)} px de altura, ${esc(s.frames.join(' + '))} quadros, feito em ${esc(ms)} ms.</p><div class="ed-row"><button type="button" class="btn btn-primary" id="m3-use">Levar ao montador</button><button type="button" class="btn btn-secondary" id="m3-save">Baixar PNG</button></div>`;
    const pic = canvas(s), g = $('m3-stage').getContext('2d'), fig = st.o.look === 'figure', n = fig ? s.rows : s.cols, from = fig && s.frames.length > 1 ? s.frames[0] : 0; st.tick = 0;
    const play = () => { const len = n - from, i = from + (st.tick++ % len); g.clearRect(0, 0, g.canvas.width, g.canvas.height); if (fig) g.drawImage(pic, 0, i * s.size, s.w, s.size, 0, 0, s.w, s.size); else g.drawImage(pic, i * s.size, 0, s.size, s.size, 0, 0, s.size, s.size); }; play(); if (n - from > 1) st.timer = setInterval(play, from ? 100 : 200);
    $('m3-save').onclick = () => { const a = document.createElement('a'); a.href = pic.toDataURL('image/png'); a.download = `${st.name || 'modelo'}.png`; a.click(); };
    $('m3-use').onclick = go(async () => { const blob = await new Promise((ok) => { pic.toBlob(ok, 'image/png'); }); await root.ForgeSprites.toObjects(new File([blob], `${st.name || 'modelo'}.png`, { type: 'image/png' }), { cat: fig ? 'outfit' : 'item', size: st.o.size, frames: s.frames, ms: fig ? [s.frames[0] > 1 ? 250 : 300, 100] : [s.frames[0] > 1 ? 120 : 120] }); });
  }
  function stop() { clearInterval(st.timer); st.timer = 0; }
  function show() {
    const o = st.o, m = st.m, sel = (id, rows, v) => `<select class="select" id="${id}">${rows.map(([k, t]) => `<option value="${esc(k)}"${String(k) === String(v) ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select>`, dial = (k, label, a, b, s) => `<label class="obj-f"><span>${label}</span><input type="range" data-m3="${k}" min="${a}" max="${b}" step="${s}" value="${esc(o[k])}"></label>`, clips = m ? [[-1, 'nenhum'], ...m.clips.map((c, i) => [i, `${c.name}, ${c.end.toFixed(1).replace('.', ',')} s`])] : [];
    box().innerHTML = `<div class="mk-grid"><section class="card-block obj-form"><div class="card-title">Modelo 3D no ângulo do jogo</div><p class="muted">Abra um .glb, ou um .obj com o .mtl junto. O modelo é desenhado aqui mesmo e não sai do seu computador.</p>
      <div class="ed-row"><input type="file" id="m3-file" class="hidden" accept=".glb,.obj,.mtl" multiple><button type="button" class="btn btn-secondary" id="m3-open">Abrir modelo</button><span class="mono muted">${m ? `${esc(st.name)}, ${m.tris.toLocaleString('pt-BR')} faces` : ''}</span></div>
      <div class="chip-row">${Object.entries(LOOKS).map(([k, l]) => `<button type="button" class="btn-chip${o.look === k ? ' active' : ''}" data-m3look="${k}">${esc(l.label)}</button>`).join('')}</div>
      <label class="obj-f"><span>Tamanho</span>${sel('m3-size', (o.look === 'figure' ? [1, 2, 3, 4, 5, 7] : [1, 2, 3, 4, 5]).map((n) => [n, `${n} x ${n} tiles`]), o.size)}</label>
      ${o.look === 'thing' ? `<label class="obj-f"><span>Lado virado para quem joga</span>${sel('m3-side', [[2, 'Frente'], [1, 'Lado direito'], [0, 'Costas'], [3, 'Lado esquerdo']], o.side)}</label>` : ''}
      ${m && m.clips.length ? `<label class="obj-f"><span>${o.look === 'figure' ? 'Movimento parado' : 'Movimento'}</span>${sel('m3-idle', clips, o.idle)}</label>${o.look === 'figure' ? `<label class="obj-f"><span>Movimento andando</span>${sel('m3-walk', clips, o.walk)}</label>` : ''}` : ''}
      ${dial('scale', 'Altura na figura', 0.3, 1, 0.02)}${dial('lean', 'Inclinação', 0, 0.7, 0.01)}${dial('tilt', 'Quanto se vê por cima', 0.15, 1, 0.01)}${dial('bright', 'Brilho', 0.4, 1.6, 0.02)}${dial('contrast', 'Força da sombra', 0, 1.6, 0.05)}${dial('rim', 'Contorno, escuro a claro', 0.1, 1, 0.02)}${dial('colours', 'Cores', 8, 48, 1)}
      <button type="button" class="btn btn-ghost btn-sm" id="m3-back">Voltar ao ângulo do jogo</button></section><section class="card-block" id="m3-see"></section></div>`;
    $('m3-open').onclick = () => $('m3-file').click(); $('m3-file').onchange = go((ev) => { const f = [...ev.target.files]; ev.target.value = ''; return f.length ? take(f) : 0; });
    box().querySelectorAll('[data-m3look]').forEach((b) => { b.onclick = () => { const was = st.o; st.o = { ...fresh(b.dataset.m3look), idle: was.idle, walk: was.walk }; show(); make(); }; });
    box().querySelectorAll('[data-m3]').forEach((i) => { i.oninput = () => { o[i.dataset.m3] = Number(i.value); soon(); }; });
    for (const k of ['size', 'side', 'idle', 'walk']) if ($(`m3-${k}`)) $(`m3-${k}`).onchange = (ev) => { o[k] = Number(ev.target.value); make(); };
    $('m3-back').onclick = () => { const l = LOOKS[o.look]; Object.assign(o, { lean: l.lean, tilt: l.tilt, high: l.high }); show(); make(); }; paint(0);
  }
  Object.assign(pure, { open: show, stop, take: (files) => take(files).catch((e) => B().toast(e.message, true)) });
}(typeof window === 'undefined' ? globalThis : window));
