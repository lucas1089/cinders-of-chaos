/* Cinders Forge: a piece of a sprite sheet lifted, turned and put down again (O1345), without a page. Used by atelier.js and editor_core_test.js.
   A piece is {w, h, px}: px[y * w + x] is "rrggbb", or '' where the sprite is clear. */
(function (root) {
  'use strict';
  /** at(x, y) gives the colour of the sheet; box [x0, y0, x1, y1], both ends in */
  function lift(at, box) { const [x0, y0, x1, y1] = box, w = x1 - x0 + 1, h = y1 - y0 + 1, px = []; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) px.push(at(x0 + x, y0 + y)); return { w, h, px }; }
  const remap = (w, h, from) => { const px = []; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) px.push(from(x, y)); return { w, h, px }; };
  const mirror = (p) => remap(p.w, p.h, (x, y) => p.px[y * p.w + (p.w - 1 - x)]);
  const flip = (p) => remap(p.w, p.h, (x, y) => p.px[(p.h - 1 - y) * p.w + x]);
  const turn = (p) => remap(p.h, p.w, (x, y) => p.px[(p.h - 1 - x) * p.w + y]);
  /** what putting the piece at x, y writes on a sheet of W x H: index -> colour. `hole` is the box it was lifted from, cleared first;
      `whole` writes its clear pixels too. Nothing leaves the frame (fw x fh) the piece's corner is in; `every` repeats it in every frame */
  function writes(p, x, y, W, H, { hole, whole, fw, fh, every } = {}) {
    const out = new Map(), FW = fw || W, FH = fh || H, fx = Math.floor(Math.max(0, Math.min(W - 1, x + p.w / 2)) / FW) * FW, fy = Math.floor(Math.max(0, Math.min(H - 1, y + p.h / 2)) / FH) * FH;
    const put = (a, b, c) => { if (a < 0 || b < 0 || a >= W || b >= H) return; if (!every) { out.set(b * W + a, c); return; } for (let v = b % FH; v < H; v += FH) for (let u = a % FW; u < W; u += FW) out.set(v * W + u, c); };
    if (hole) for (let b = hole[1]; b <= hole[3]; b++) for (let a = hole[0]; a <= hole[2]; a++) put(a, b, '');
    for (let b = 0; b < p.h; b++) for (let a = 0; a < p.w; a++) { const c = p.px[b * p.w + a], u = x + a, v = y + b; if ((c || whole) && u >= fx && v >= fy && u < fx + FW && v < fy + FH) put(u, v, c); }
    return out;
  }
  const api = { lift, mirror, flip, turn, writes };
  root.ForgePiece = api;
  if (typeof module !== 'undefined') module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
