"use strict";
/* The 3D height map: the same areas as the flat map, each standing as a block. Full page only, and only where the browser
   will draw 3D; where it will not, the page says so and the flat map carries everything.
   The top of a block is painted with exactly what the flat map paints its area with (paintOf in explore.js), and the rings
   round marked polls are the flat map's own (Map2d.drawMarks). The height of a block is what the key says it is (heightOf).
   Drawn with the browser's own WebGL. The only outside code is earcut (vendor/earcut.js), which cuts each top into triangles. */
const Map3d = (() => {
const FOV = 32 * Math.PI / 180, MAX_POINTS = 330000;
const TALL = 0.11;                                    // the tallest block, as a share of the distance from the eye to the spot it looks at
const HATCH = [201, 200, 193];

// ---------- a little matrix arithmetic (a matrix is 16 numbers, column by column, as WebGL wants them)
function perspective(fov, aspect, near, far) {
  const f = 1 / Math.tan(fov / 2), m = new Float32Array(16);
  m[0] = f / aspect; m[5] = f; m[10] = (far + near) / (near - far); m[11] = -1; m[14] = 2 * far * near / (near - far);
  return m;
}
function lookAt(e, c) {                                // the eye, the spot it looks at; up is +z
  let zx = e[0] - c[0], zy = e[1] - c[1], zz = e[2] - c[2], l = Math.hypot(zx, zy, zz) || 1; zx /= l; zy /= l; zz /= l;
  let xx = -zy, xy = zx, xz = 0; l = Math.hypot(xx, xy) || 1; xx /= l; xy /= l;                 // up × z
  const yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx;                // z × x
  return new Float32Array([xx, yx, zx, 0, xy, yy, zy, 0, xz, yz, zz, 0, -(xx * e[0] + xy * e[1] + xz * e[2]), -(yx * e[0] + yy * e[1] + yz * e[2]), -(zx * e[0] + zy * e[1] + zz * e[2]), 1]);
}
function mul(a, b) {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  return o;
}
/* Where a point of the scene lands on a picture w by h. -> [x, y], or null when it is behind the eye. */
function project(m, x, y, z, w, h) {
  const cw = m[3] * x + m[7] * y + m[11] * z + m[15];
  if (!(cw > 1e-9)) return null;
  return [((m[0] * x + m[4] * y + m[8] * z + m[12]) / cw + 1) / 2 * w, (1 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / cw) / 2 * h];
}

// ---------- the blocks
/* Is (x, y) inside the ring that starts at point a and has n points? */
function inRing(flat, a, n, x, y) {
  let odd = false;
  for (let i = a, j = a + n - 1, e = a + n; i < e; j = i++) { const yi = flat[i * 2 + 1], yj = flat[j * 2 + 1]; if ((yi > y) !== (yj > y) && x < (flat[j * 2] - flat[i * 2]) * (y - yi) / (yj - yi) + flat[i * 2]) odd = !odd; }
  return odd;
}
/* Every area as a block: a top cut into triangles, and a wall under each edge of its outline. Made once for a map file.
   -> {level, P, nVert, pos (x, y for each corner, the map scaled to about -1..1), meta (the way the face looks: nx, ny, nz; then 1 for a
       corner that rises with the block), ids (the area's number, as a colour), tri, nTri, line, nLine, range (the corners of area f are
       range[f] to range[f + 1]), half (metres for one unit), mid, failed (areas whose top could not be cut and was fanned instead)} */
/* How fine the outlines need to be in each part of the map. The map is cut into TILES by TILES squares; each square holds a grid
   step: an eighth of the size (the side of a square of the same area) of the smallest area that reaches into it.
   -> {want, tile (the square each point of the file is in), tileOf} */
const TILES = 256, ACROSS = 8;
function tiles(map) {
  const n = TILES, size = Math.max(map.wide, map.tall) || 1, step = size / n, x0 = map.flatBox[0], y0 = map.flatBox[1], flat = map.flat, b = map.fbox;
  const col = (x) => Math.min(n - 1, Math.max(0, Math.floor((x - x0) / step))), row = (y) => Math.min(n - 1, Math.max(0, Math.floor((y - y0) / step)));
  const tileOf = (x, y) => row(y) * n + col(x);
  const want = new Float64Array(n * n).fill(Infinity), floor = size / 60000; let coarse = floor;
  for (let f = 0; f < map.F; f++) {
    const s = Math.max(Math.sqrt(map.area[f]) / ACROSS, floor); if (!(s > 0)) continue;
    if (s > coarse) coarse = s;
    for (let r = row(b[f * 4 + 1]), r1 = row(b[f * 4 + 3]); r <= r1; r++) for (let c = col(b[f * 4]), c1 = col(b[f * 4 + 2]); c <= c1; c++) if (s < want[r * n + c]) want[r * n + c] = s;
  }
  for (let t = 0; t < n * n; t++) if (!Number.isFinite(want[t])) want[t] = coarse;
  const tile = new Uint16Array(map.P);
  for (let i = 0; i < map.P; i++) tile[i] = tileOf(flat[i * 2], flat[i * 2 + 1]);
  return {want, tile, tileOf};
}
/* A thinner copy of the outlines: every point moves to the nearest crossing of a grid, and points that land together become one.
   The grid is fine where the areas are small (a city) and coarser where they are large, but never coarser than `cap`.
   Its step depends only on the place, so two areas that share a border still share it afterwards.
   A ring that closes on nothing is dropped; an area left with no ring stands as one square of the grid, where the area is. */
function thinBy(map, cap, T) {
  const flat = map.flat, out = new Float32Array(flat.length + map.F * 8), ringStart = [0], featRing = [0];
  let n = 0, squares = 0, finest = Infinity;
  for (let f = 0; f < map.F; f++) {
    const before = ringStart.length;
    for (let r = map.featRing[f]; r < map.featRing[f + 1]; r++) {
      const a = map.ringStart[r], b = map.ringStart[r + 1], start = n;
      let px = NaN, py = NaN, least = Infinity;
      for (let i = a; i < b; i++) {
        const c = Math.min(cap, T.want[T.tile[i]]), x = Math.round(flat[i * 2] / c) * c, y = Math.round(flat[i * 2 + 1] / c) * c;
        if (c < least) least = c;
        if (x !== px || y !== py) { out[n++] = x; out[n++] = y; px = x; py = y; }
      }
      if (n - start >= 4 && out[start] === out[n - 2] && out[start + 1] === out[n - 1]) n -= 2;      // the closing point repeats the first
      let s = 0;
      for (let i = start, j = n - 2; i < n; j = i, i += 2) s += out[j] * out[i + 1] - out[i] * out[j + 1];
      if (n - start < 6 || !(Math.abs(s) > 0.5 * least * least)) n = start; else { ringStart.push(n / 2); if (least < finest) finest = least; }
    }
    if (ringStart.length === before && map.featRing[f + 1] > map.featRing[f]) {
      const c = Math.min(cap, T.want[T.tileOf(map.at[f * 2], map.at[f * 2 + 1])]), x = Math.floor(map.at[f * 2] / c) * c, y = Math.floor(map.at[f * 2 + 1] / c) * c;
      out.set([x, y, x + c, y, x + c, y + c, x, y + c], n); n += 8; ringStart.push(n / 2); squares++;
      if (c < finest) finest = c;
    }
    featRing.push(ringStart.length - 1);
  }
  return {cell: Number.isFinite(finest) ? finest : 0, flat: out.slice(0, n), ringStart: Int32Array.from(ringStart), featRing: Int32Array.from(featRing), points: n / 2, squares};
}
/* The finest outlines the page can afford to stand up: the file's own, or a thinner copy with no more than MAX_POINTS points. */
function fit(map) {
  const L = Geo.levels(map), full = L[L.length - 1];
  if (full.points <= MAX_POINTS) return full;
  const T = tiles(map), size = Math.max(map.wide, map.tall) || 1;
  let lo = size / 60000, hi = size / 300, best = null;
  for (let i = 0; i < 9; i++) { const cap = Math.sqrt(lo * hi), t = thinBy(map, cap, T); if (t.points <= MAX_POINTS) { best = t; best.cap = cap; hi = cap; } else lo = cap; }
  return best || Geo.thin(map, hi);                       // even the coarsest step keeps the small areas too fine: one coarse grid for all
}
function build(map) {
  if (map.mesh3) return map.mesh3;
  const level = fit(map), size = Math.max(map.wide, map.tall) || 1;
  let squares = level.squares || 0;
  const flat = level.flat, F = map.F, mid = [(map.flatBox[0] + map.flatBox[2]) / 2, (map.flatBox[1] + map.flatBox[3]) / 2], half = Math.max(map.wide, map.tall) / 2 || 1;
  // the rings worth drawing: three or more different points (a closing point that repeats the first is dropped)
  const least = Math.max(level.cell * level.cell * 0.5, size * size * 1e-12);       // twice the area of the smallest shape worth a top
  const ringsOf = (f) => {
    const out = [];
    for (let r = level.featRing[f]; r < level.featRing[f + 1]; r++) {
      const a = level.ringStart[r]; let n = level.ringStart[r + 1] - a;
      if (n > 1 && flat[a * 2] === flat[(a + n - 1) * 2] && flat[a * 2 + 1] === flat[(a + n - 1) * 2 + 1]) n--;
      if (n < 3) continue;
      let s = 0, x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (let i = a, j = a + n - 1; i < a + n; j = i++) { const xi = flat[i * 2], yi = flat[i * 2 + 1]; s += flat[j * 2] * yi - xi * flat[j * 2 + 1]; if (xi < x0) x0 = xi; if (xi > x1) x1 = xi; if (yi < y0) y0 = yi; if (yi > y1) y1 = yi; }
      if (!(Math.abs(s) > least)) continue;
      out.push({src: flat, a, n, s, x0, y0, x1, y1, hole: false, parent: -1});
    }
    if (!out.length && level.featRing[f + 1] > level.featRing[f]) {
      const d = (level.cell || size / 4000) / 2, x = map.at[f * 2], y = map.at[f * 2 + 1];
      out.push({src: [x - d, y - d, x + d, y - d, x + d, y + d, x - d, y + d], a: 0, n: 4, s: 8 * d * d, x0: x - d, y0: y - d, x1: x + d, y1: y + d, hole: false, parent: -1});
      squares++;
    }
    // a ring that lies inside an odd number of the area's larger rings is a hole in the smallest of them
    if (out.length > 1) {
      out.sort((p, q) => Math.abs(q.s) - Math.abs(p.s));
      for (let i = 1; i < out.length; i++) {
        const r = out[i], x = flat[r.a * 2], y = flat[r.a * 2 + 1]; let depth = 0, last = -1;
        for (let j = 0; j < i; j++) { const q = out[j]; if (x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1 && inRing(flat, q.a, q.n, x, y)) { depth++; last = j; } }
        if (depth % 2) { r.hole = true; r.parent = out[last].hole ? out[last].parent : last; }
      }
    }
    return out;
  };
  let P = 0; const all = new Array(F);
  for (let f = 0; f < F; f++) { all[f] = ringsOf(f); for (const r of all[f]) P += r.n; }
  const nVert = P * 5, pos = new Float32Array(nVert * 2), meta = new Int8Array(nVert * 4), ids = new Uint8Array(nVert * 4), range = new Int32Array(F + 1);
  const tri = new Uint32Array(P * 11 + 6), line = new Uint32Array(P * 2);
  let v = 0, nTri = 0, nLine = 0, failed = 0;
  const sx = (r, i) => (r.src[i * 2] - mid[0]) / half, sy = (r, i) => (r.src[i * 2 + 1] - mid[1]) / half;
  const corner = (x, y, nx, ny, nz, top, f) => { pos[v * 2] = x; pos[v * 2 + 1] = y; meta[v * 4] = nx; meta[v * 4 + 1] = ny; meta[v * 4 + 2] = nz; meta[v * 4 + 3] = top; const id = f + 1; ids[v * 4] = id & 255; ids[v * 4 + 1] = (id >> 8) & 255; ids[v * 4 + 2] = (id >> 16) & 255; ids[v * 4 + 3] = 255; return v++; };
  for (let f = 0; f < F; f++) {
    range[f] = v;
    const rs = all[f];
    rs.forEach((outer, oi) => {
      if (outer.hole) return;
      const group = [outer].concat(rs.filter((r) => r.hole && r.parent === oi)), data = [], holes = [], base = v;
      for (const r of group) {
        if (r !== outer) holes.push(data.length / 2);
        const first = v;
        for (let i = r.a; i < r.a + r.n; i++) { data.push(sx(r, i), sy(r, i)); corner(sx(r, i), sy(r, i), 0, 0, 127, 1, f); }
        for (let i = 0; i < r.n; i++) { line[nLine++] = first + i; line[nLine++] = first + (i + 1) % r.n; }
      }
      let cut = [];
      try { cut = Earcut(data, holes.length ? holes : null, 2); } catch (e) { cut = []; }
      if (!cut.length) { failed++; cut = []; for (let i = 1; i + 1 < outer.n; i++) cut.push(0, i, i + 1); }     // never leave an area without a top
      for (const t of cut) tri[nTri++] = base + t;
      // a wall under every edge, facing out of the block (into a hole, for a hole's edges)
      for (const r of group) {
        const sign = (r.hole ? -1 : 1) * (r.s > 0 ? 1 : -1);
        for (let k = 0; k < r.n; k++) {
          const xi = sx(r, r.a + k), yi = sy(r, r.a + k), xj = sx(r, r.a + (k + 1) % r.n), yj = sy(r, r.a + (k + 1) % r.n), dx = xj - xi, dy = yj - yi, len = Math.hypot(dx, dy) || 1, nx = Math.round(sign * dy / len * 127), ny = Math.round(-sign * dx / len * 127);
          const b = corner(xi, yi, nx, ny, 0, 0, f); corner(xj, yj, nx, ny, 0, 0, f); corner(xj, yj, nx, ny, 0, 1, f); corner(xi, yi, nx, ny, 0, 1, f);
          tri[nTri++] = b; tri[nTri++] = b + 1; tri[nTri++] = b + 2; tri[nTri++] = b; tri[nTri++] = b + 2; tri[nTri++] = b + 3;
        }
      }
    });
  }
  range[F] = v;
  map.mesh3 = {level, P, nVert: v, pos, meta, ids, tri, nTri, line, nLine, range, half, mid, failed, squares};
  return map.mesh3;
}

// ---------- what a block's height means
const PILE = 1.5;                                     // how tall the tallest sand pile may stand, beside the tallest block
const ZOOM_KEY = /Mac|iPhone|iPad/.test(typeof navigator !== "undefined" ? navigator.platform || "" : "") ? "⌘" : "Ctrl";
const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const calm = () => typeof window !== "undefined" && !!window.matchMedia && (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !!(typeof S !== "undefined" && S.still));   // no gliding where the reader asked for none
const isPile = (kind) => kind === "pile-first" || kind === "pile-second";
/* The first answer's share of question j in every poll of the file together. */
function pooled(j) {
  const T = S.T, Q = T.Q; let a = 0, b = 0;
  for (let u = 0; u < T.U; u++) { const x = T.o1[u * Q + j], y = T.o2[u * Q + j]; if (Number.isFinite(x) && Number.isFinite(y)) { a += x; b += y; } }
  return a + b > 0 ? a / (a + b) : NaN;
}
/* The choices for the mode that is showing, the first being the one used until another is picked. */
function heights() { return S.mode === "check" ? ["far", "ballots", "flat"] : ["first", "second", "flat", "pile-first", "pile-second"]; }
function heightNow() { const list = heights(); S.h3 = S.h3 || {}; if (!list.includes(S.h3[S.mode])) S.h3[S.mode] = list[0]; return S.h3[S.mode]; }
/* For the two heights of "The check": each poll's number, and the largest among the polls that have an area on the map (that block stands tallest).
   "far": how many standard deviations the poll's furthest count sits from its prediction, the number the grey shows.
   "ballots": the ballots involved in the poll's marked counts, added up, as in the List. */
function scale() {
  const kind = heightNow(), G = S.geo, U = S.T.U, by = new Float64Array(U); let max = 0;
  if (kind === "ballots") for (const m of S.marks) by[m.u] += m.ballots || 0;
  else if (kind === "far") for (let u = 0; u < U; u++) by[u] = S.byPoll[u].some(Boolean) ? S.maxz[u] : 0;
  for (let u = 0; u < U; u++) if (by[u] > max && (!G || G.shapesT[u])) max = by[u];
  return {kind, by, max};
}
/* How tall poll u's block stands, from 0 (flat) to 1 (the tallest). sc: scale(), when the caller has it already. Under the sand the land is flat. */
function heightOf(u, sc) {
  const kind = heightNow();
  if (kind === "flat" || isPile(kind) || u < 0) return 0;
  if (kind === "ballots" || kind === "far") { const v = sc || scale(); return v.max > 0 ? Math.min(1, v.by[u] / v.max) : 0; }
  const s = S.T.arr[u * S.T.Q + S.mapQ];
  return Number.isFinite(s) ? (kind === "first" ? s : 1 - s) : 0;
}
const sideOf = (kind) => optName(S.mapQ, kind === "first" || kind === "pile-first" ? 0 : 1);
function heightWords() {
  const kind = heightNow();
  return kind === "flat" ? W.key3_flat : kind === "ballots" ? t("key3_ballots", {max: fmt(Math.round(scale().max))}) : kind === "far" ? t("key3_far", {max: zText(scale().max)}) : t(isPile(kind) ? "key3_pile" : "key3_share", {side: sideOf(kind)});
}
const heightName = (kind) => (kind === "flat" ? W.h3_flat : kind === "ballots" ? W.h3_ballots : kind === "far" ? W.h3_far : t(isPile(kind) ? "h3_pile" : "h3_share", {side: sideOf(kind)}));
/* The ballots as dots: one dot for every so many valid ballots on the question showing, scattered inside the poll's own area.
   The same dots every time (the scatter is seeded by the area's number). -> {unit, n, at: [x, y, area] for each dot, in the map's own units} */
function dots(map, mesh) {
  const G = S.geo, T = S.T, Q = T.Q, j = S.mapQ, key = j + ":" + T.U;
  if (G.dots3 && G.dots3.key === key && G.dots3.mesh === mesh) return G.dots3;
  let total = 0; for (let u = 0; u < T.U; u++) if (G.shapesT[u] && Number.isFinite(T.valid[u * Q + j])) total += T.valid[u * Q + j];
  let unit = 100; while (total / unit > 20000) unit *= 10; while (unit > 1 && total / unit < 1500) unit /= 10;
  const L = mesh.level, out = [], b = map.fbox;
  for (let u = 0; u < T.U; u++) {
    const v = T.valid[u * Q + j]; if (!G.shapesT[u] || !Number.isFinite(v)) continue;
    const f = Map2d.mainShape(u), n = Math.round(v / unit); let seed = (f + 1) * 2654435761 >>> 0;
    const rnd = () => { seed = seed + 0x6D2B79F5 | 0; let x = Math.imul(seed ^ seed >>> 15, 1 | seed); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; };
    const inside = (x, y) => { let c = false; for (let r = L.featRing[f]; r < L.featRing[f + 1]; r++) if (inRing(L.flat, L.ringStart[r], L.ringStart[r + 1] - L.ringStart[r], x, y)) c = !c; return c; };
    for (let k = 0; k < n; k++) {
      let x = map.at[f * 2], y = map.at[f * 2 + 1];
      for (let tries = 0; tries < 24; tries++) { const px = b[f * 4] + rnd() * (b[f * 4 + 2] - b[f * 4]), py = b[f * 4 + 1] + rnd() * (b[f * 4 + 3] - b[f * 4 + 1]); if (inside(px, py)) { x = px; y = py; break; } }
      out.push((x - mesh.mid[0]) / mesh.half, (y - mesh.mid[1]) / mesh.half, f);
    }
  }
  return (G.dots3 = {key, mesh, unit, n: out.length / 3, at: new Float32Array(out)});
}
/* Is the height a share, so that the sides of a block can carry the scale and the whole file's result can be drawn as a line? */
const shareHeight = () => { const kind = heightNow(); return S.mode !== "check" && (kind === "first" || kind === "second"); };

// ---------- can this browser draw it?
function context(canvas) {
  const o = {antialias: true, alpha: false, depth: true, stencil: false, preserveDrawingBuffer: false, powerPreference: "default"};
  let gl = null;
  try { gl = canvas.getContext("webgl2", o); } catch (e) { gl = null; }
  if (gl) return gl;
  try { gl = canvas.getContext("webgl", o); } catch (e) { gl = null; }
  return gl && gl.getExtension("OES_element_index_uint") ? gl : null;
}
const can = () => typeof Earcut === "function" && !!(S.cap && S.cap.webgl);

/* uKind: 0 the blocks, 1 their outlines, 2 each area in the colour that is its number (to find what is under the pointer),
   3 a loose shape in its own colour, see-through where its colour says so (the sand, the frame at the result's height).
   Where the height is a share (uRamp), the side of a block is not one colour: at each height it has the key's colour for that
   share, so a tall block's side runs through the whole scale. The whole file's result is a dark line at its height (uLevel). */
const VS = `
attribute vec2 aPos; attribute vec4 aMeta; attribute float aH; attribute vec4 aCol; attribute vec4 aId;
uniform mat4 uM; uniform float uLift; uniform vec3 uLight; uniform float uKind;
varying vec4 vCol; varying float vShade; varying float vShade2; varying float vRise; varying float vWall;
void main() {
  float rise = aMeta.w * aH;
  gl_Position = uM * vec4(aPos, rise * uLift, 1.0);
  vec3 n = normalize(aMeta.xyz);
  vWall = aMeta.z > 0.5 ? 0.0 : 1.0;
  vShade = aMeta.z > 0.5 ? 1.0 : 0.6 + 0.34 * max(dot(n, uLight), 0.0);
  vShade2 = 0.88 + 0.12 * max(dot(n.xy, vec2(-0.55, 0.83)), 0.0);
  vRise = rise;
  vCol = uKind > 1.5 && uKind < 2.5 ? aId : aCol;
}`;
const FS = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
varying vec4 vCol; varying float vShade; varying float vShade2; varying float vRise; varying float vWall;
uniform float uKind; uniform float uPx; uniform vec3 uStops[9]; uniform float uSide; uniform float uRamp; uniform float uLevel; uniform float uLevelW; uniform vec3 uInk;
vec3 ramp(float a) {
  float x = clamp(a, 0.0, 1.0) * 8.0; vec3 c = uStops[0];
  for (int i = 1; i < 9; i++) c = mix(c, uStops[i], clamp(x - float(i - 1), 0.0, 1.0));
  return c;
}
void main() {
  if (uKind > 2.5) { gl_FragColor = vCol; return; }
  if (uKind > 1.5) { gl_FragColor = vCol; return; }
  vec3 c = vCol.rgb;
  bool hatch = vCol.a < 0.5;
  vec3 pale = vec3(${HATCH.map((x) => (x / 255).toFixed(4)).join(", ")});
  if (uKind > 0.5) { gl_FragColor = vec4((hatch || min(c.r, min(c.g, c.b)) > 0.99) ? pale : mix(c, vec3(1.0), 0.75), 1.0); return; }
  if (hatch) c = mod(gl_FragCoord.x - gl_FragCoord.y, 6.0 * uPx) < uPx ? pale : vec3(1.0);
  float shade = vShade;
  if (uRamp > 0.5 && vWall > 0.5 && !hatch) { c = mix(ramp(1.0 - vRise), ramp(vRise), uSide); shade = vShade2; }
  if (uLevel > -1.0 && vWall > 0.5 && abs(vRise - uLevel) < uLevelW) { c = uInk; shade = 1.0; }
  gl_FragColor = vec4(c * shade, 1.0);
}`;

let live = null;                                       // the one 3D picture that is on screen: a browser allows only a few at a time
function release() {
  if (!live) return;
  try { const x = live.gl.getExtension("WEBGL_lose_context"); if (x) x.loseContext(); } catch (e) { /* already gone */ }
  live.dead = true; live = null;
}

/* Puts the 3D map into `wrap`, w by h. o: {marked: [polls with a marked count that have an area], onFocus(u)}.
   -> null where 3D cannot be drawn, else {canvas, zoom(by), whole(), goTo(u), turn(da, de), redraw(), picture(w, h), state()} */
function mount(wrap, w, h, o) {
  release();
  const G = S.geo, map = G.map;
  const cv = el("canvas", {class: "map three", id: "map", tabindex: 0, role: "img", "aria-label": o.label || ""}), over = el("canvas", {class: "marks", "aria-hidden": "true"});
  const gl = context(cv);
  if (!gl) return null;
  const me = {gl, dead: false}; live = me;
  const mesh = build(map), dpr = Math.min(window.devicePixelRatio || 1, 2);
  cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cv.style.aspectRatio = `${w} / ${h}`;
  over.width = cv.width; over.height = cv.height;
  const say = el("div", {class: "maptip", "aria-hidden": "true"});
  add(wrap, cv, over, say);
  const g2 = over.getContext("2d");

  // ---- the program and its lists of numbers
  const shader = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || "shader"); return s; };
  let prog;
  try {
    prog = gl.createProgram(); gl.attachShader(prog, shader(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog) || "link");
  } catch (e) { release(); cv.remove(); over.remove(); say.remove(); return null; }
  gl.useProgram(prog);
  const U = {}; for (const k of ["uM", "uLift", "uLight", "uKind", "uPx", "uSide", "uRamp", "uLevel", "uLevelW", "uInk"]) U[k] = gl.getUniformLocation(prog, k);
  U.uStops = gl.getUniformLocation(prog, "uStops[0]");
  const loc = {}; for (const k of ["aPos", "aMeta", "aH", "aCol", "aId"]) loc[k] = gl.getAttribLocation(prog, k);
  const mk = (data, usage) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, usage || gl.STATIC_DRAW); return b; };
  const point = (name, buf, size, type, norm) => { if (loc[name] < 0) return; gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.enableVertexAttribArray(loc[name]); gl.vertexAttribPointer(loc[name], size, type, !!norm, 0, 0); };
  const n = mesh.nVert, hs = new Float32Array(n), cols = new Uint8Array(n * 4);
  const posBuf = mk(mesh.pos.subarray(0, n * 2)), metaBuf = mk(mesh.meta.subarray(0, n * 4)), idBuf = mk(mesh.ids.subarray(0, n * 4)), hBuf = mk(hs, gl.DYNAMIC_DRAW), cBuf = mk(cols, gl.DYNAMIC_DRAW);
  /* The blocks' own lists; and a loose shape's (the sand, the frame at the result's height), which has no walls and no number. */
  const useBlocks = () => { point("aPos", posBuf, 2, gl.FLOAT); point("aMeta", metaBuf, 4, gl.BYTE); point("aId", idBuf, 4, gl.UNSIGNED_BYTE, true); point("aH", hBuf, 1, gl.FLOAT); point("aCol", cBuf, 4, gl.UNSIGNED_BYTE, true); };
  const useLoose = (pb, hb, cb) => {
    point("aPos", pb, 2, gl.FLOAT); point("aH", hb, 1, gl.FLOAT); point("aCol", cb, 4, gl.UNSIGNED_BYTE, true);
    for (const k of ["aMeta", "aId"]) if (loc[k] >= 0) gl.disableVertexAttribArray(loc[k]);
    if (loc.aMeta >= 0) gl.vertexAttrib4f(loc.aMeta, 0, 0, 127, 1);
  };
  const triBuf = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, triBuf); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.tri.subarray(0, mesh.nTri), gl.STATIC_DRAW);
  const lineBuf = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, lineBuf); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.line.subarray(0, mesh.nLine), gl.STATIC_DRAW);
  gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.disable(gl.CULL_FACE);
  const light = [-0.45, -0.62, 0.64], ll = Math.hypot(...light); gl.uniform3f(U.uLight, light[0] / ll, light[1] / ll, light[2] / ll);
  gl.uniform3fv(U.uStops, new Float32Array(STOPS.flat().map((c) => c / 255)));
  { const k = hexRgb(INK); gl.uniform3f(U.uInk, k[0] / 255, k[1] / 255, k[2] / 255); }

  const halfW = map.wide / 2 / mesh.half, halfH = map.tall / 2 / mesh.half, tanF = Math.tan(FOV / 2);
  const spot = (f) => [(map.at[f * 2] - mesh.mid[0]) / mesh.half, (map.at[f * 2 + 1] - mesh.mid[1]) / mesh.half];

  // ---- each area's colour and height, as the flat map and the key have them. What is on screen (hOf, cOf, view) moves to
  //      what the key now says (h1, c1, the target view) over three quarters of a second, so a change of question can be followed.
  const F = map.F, hOf = new Float32Array(F), cOf = new Uint8Array(F * 4), h1 = new Float32Array(F), c1 = new Uint8Array(F * 4);
  let h0 = null, c0 = null, anim = null, grow = 1, glides = 0;                 // glides: how many changes have been drawn as a glide, for the tests
  let view = {side: 1, level: -9, ramp: 0, pile: false};
  const rgb = (css) => { const m = /^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/.exec(css) || (/^#([0-9a-f]{6})$/i.exec(css) ? [0, ...css.slice(1).match(/../g).map((x) => parseInt(x, 16))] : null); return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null; };
  function targets() {
    const sc = scale(), kind = heightNow(), pile = isPile(kind), share = S.mode !== "check" && (kind === "first" || kind === "second"), Q = S.T.Q;
    for (let f = 0; f < F; f++) {
      const u = G.pollT[f], fill = u >= 0 ? paintOf(u, S.mode, S.mapQ) : null;
      const c = !fill ? null : pile ? LAND : rgb(fill);                // under the sand the land is plain: the only vote colour there is the sand's
      h1[f] = c ? heightOf(u, sc) : 0;
      { const pp = hexRgb(PAPER); c1[f * 4] = c ? c[0] : pp[0]; c1[f * 4 + 1] = c ? c[1] : pp[1]; c1[f * 4 + 2] = c ? c[2] : pp[2]; } c1[f * 4 + 3] = c || u === Map2d.NO_POLL ? 255 : 0;   // no colour to give: hatched, as on the flat map; an area with no poll: white
    }
    const A = S.mode !== "check" ? pooled(S.mapQ) : NaN, first = kind === "first" || kind === "pile-first";
    return {side: first ? 1 : 0, level: share && Number.isFinite(A) ? (first ? A : 1 - A) : -9, ramp: share ? 1 : 0, pile, Q};
  }
  function write() {
    for (let f = 0; f < F; f++) {
      const hh = hOf[f], r = cOf[f * 4], g = cOf[f * 4 + 1], b = cOf[f * 4 + 2], a = cOf[f * 4 + 3];
      for (let i = mesh.range[f]; i < mesh.range[f + 1]; i++) { hs[i] = hh; cols[i * 4] = r; cols[i * 4 + 1] = g; cols[i * 4 + 2] = b; cols[i * 4 + 3] = a; }
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, hBuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, hs);
    gl.bindBuffer(gl.ARRAY_BUFFER, cBuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, cols);
    G.prev3 = {mesh, h: hOf.slice(), c: cOf.slice(), view: Object.assign({}, view)};        // what is on screen now, for the next picture of this map to start from
  }
  function settle() {                                   // what the key says, at once
    if (flight) { Object.assign(V, flight.b); flight = null; }
    if (anim) { hOf.set(h1); cOf.set(c1); view = anim.to; grow = 1; anim = null; write(); }
  }
  let dressed = false;
  function dress() {
    const to = targets(), prev = dressed ? {h: hOf.slice(), c: cOf.slice(), view} : G.prev3 && G.prev3.mesh === mesh ? G.prev3 : null;
    dressed = true;
    if (to.pile) buildSand(to.side === 1);
    if (prev && !calm()) {
      h0 = prev.h; c0 = prev.c; hOf.set(h0); cOf.set(c0);
      anim = {t0: performance.now(), ms: 750, from: prev.view, to}; glides++;
      view = Object.assign({}, to, {side: prev.view.side, level: prev.view.level > -1 && to.level > -1 ? prev.view.level : to.level}); grow = to.pile && !prev.view.pile ? 0 : 1;
    } else { hOf.set(h1); cOf.set(c1); view = to; anim = null; grow = 1; }
    write();
  }

  // ---- the sand: every vote for one answer is a grain dropped at its poll and left to settle a little way around it. Piles add up,
  //      so a tall pile is many such votes close together. Heights are measured against the tallest pile that ALL the votes on the
  //      question would make, so the two answers can be compared fairly.
  // How far a grain settles goes by how close together the polls are: four tenths of the usual distance between two of them,
  // so that neighbours run into one hill and a poll far from any other stands as its own small one.
  let onMap = 0; for (let u = 0; u < S.T.U; u++) if (G.shapesT[u]) onMap++;
  const SAND_SPREAD = Math.max(0.005, Math.min(0.06, 0.4 * Math.sqrt(4 * halfW * halfH / Math.max(1, onMap)))), SAND_CELL = SAND_SPREAD * 0.6;
  const gx = Math.ceil(2 * halfW / SAND_CELL) + 1, gy = Math.ceil(2 * halfH / SAND_CELL) + 1;
  let sand = null, sandInfo = {n: 0, of: 0};
  function buildSand(first) {
    const T = S.T, Q = T.Q, j = S.mapQ, R = Math.ceil(3 * SAND_SPREAD / SAND_CELL), N = gx * gy;
    if (!sand) {
      const pos = new Float32Array(N * 2), idx = new Uint32Array((gx - 1) * (gy - 1) * 6); let k = 0;
      for (let y = 0; y < gy; y++) for (let x = 0; x < gx; x++) { pos[(y * gx + x) * 2] = -halfW + x * SAND_CELL; pos[(y * gx + x) * 2 + 1] = -halfH + y * SAND_CELL; if (x && y) { const a = (y - 1) * gx + x - 1; idx[k++] = a; idx[k++] = a + 1; idx[k++] = a + gx; idx[k++] = a + 1; idx[k++] = a + gx + 1; idx[k++] = a + gx; } }
      const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
      sand = {pb: mk(pos), hb: mk(new Float32Array(N), gl.DYNAMIC_DRAW), cb: mk(new Uint8Array(N * 4), gl.DYNAMIC_DRAW), ib, n: idx.length, H: new Float32Array(N), A: new Float32Array(N), hs: new Float32Array(N), cs: new Uint8Array(N * 4)};
    }
    const {H, A} = sand; H.fill(0); A.fill(0); let tot = 0, all = 0;
    for (let u = 0; u < T.U; u++) {
      const a = T.o1[u * Q + j], b = T.o2[u * Q + j];
      if (!G.shapesT[u] || !Number.isFinite(a) || !Number.isFinite(b)) continue;
      const mine = first ? a : b, s = spot(Map2d.mainShape(u)), ci = Math.round((s[0] + halfW) / SAND_CELL), cj = Math.round((s[1] + halfH) / SAND_CELL);
      tot += mine; all += a + b;
      for (let y = Math.max(0, cj - R); y <= Math.min(gy - 1, cj + R); y++) for (let x = Math.max(0, ci - R); x <= Math.min(gx - 1, ci + R); x++) {
        const dx = -halfW + x * SAND_CELL - s[0], dy = -halfH + y * SAND_CELL - s[1], wgt = Math.exp(-(dx * dx + dy * dy) / (2 * SAND_SPREAD * SAND_SPREAD));
        H[y * gx + x] += mine * wgt; A[y * gx + x] += (a + b) * wgt;
      }
    }
    let top = 0; for (let v = 0; v < N; v++) if (A[v] > top) top = A[v];
    const col = STOPS[first ? 7 : 1], at = (x, y) => H[Math.min(gy - 1, Math.max(0, y)) * gx + Math.min(gx - 1, Math.max(0, x))] / (top || 1);
    for (let y = 0; y < gy; y++) for (let x = 0; x < gx; x++) {
      const v = y * gx + x, hh = top ? H[v] / top : 0;
      const sh = Math.max(0.74, Math.min(1.12, 0.93 + 1.5 * (-(at(x + 1, y) - at(x - 1, y)) * -0.55 - (at(x, y + 1) - at(x, y - 1)) * 0.83)));      // lit from the north-west, like the blocks
      sand.hs[v] = hh * PILE;
      sand.cs[v * 4] = Math.min(255, col[0] * sh); sand.cs[v * 4 + 1] = Math.min(255, col[1] * sh); sand.cs[v * 4 + 2] = Math.min(255, col[2] * sh); sand.cs[v * 4 + 3] = Math.round(255 * Math.min(1, hh / 0.004));   // faint sand is see-through
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, sand.hb); gl.bufferSubData(gl.ARRAY_BUFFER, 0, sand.hs);
    gl.bindBuffer(gl.ARRAY_BUFFER, sand.cb); gl.bufferSubData(gl.ARRAY_BUFFER, 0, sand.cs);
    let peak = 0; for (let v = 0; v < N; v++) if (H[v] > peak) peak = H[v];
    sandInfo = {n: tot, of: all, top: top ? peak / top : 0};
    G.sand3 = sandInfo;
  }
  // the frame round the map at the height of the whole file's result
  const e = 1.03, framePos = mk(new Float32Array([-halfW * e, -halfH * e, halfW * e, -halfH * e, halfW * e, halfH * e, -halfW * e, halfH * e])), frameH = mk(new Float32Array(4), gl.DYNAMIC_DRAW), frameC = mk(new Uint8Array([29, 29, 27, 140, 29, 29, 27, 140, 29, 29, 27, 140, 29, 29, 27, 140]));

  // ---- the eye: it looks at a spot on the ground from a distance, turned and tilted
  const homeDist = 1.18 * Math.max(halfH / tanF, halfW / (tanF * w / h)), HOME = {tx: 0, ty: 0, dist: homeDist, az: 0, el: 0.95};
  if (!G.view3) G.view3 = Object.assign({}, HOME);
  const V = G.view3;
  let flight = null;
  dress();
  const clamp = () => {
    V.dist = Math.max(homeDist / 4000, Math.min(homeDist * 1.5, V.dist)); V.el = Math.max(0.22, Math.min(1.52, V.el));
    V.tx = Math.max(-halfW, Math.min(halfW, V.tx)); V.ty = Math.max(-halfH, Math.min(halfH, V.ty));
  };
  const matrix = (aspect) => {
    const ce = Math.cos(V.el), eye = [V.tx - V.dist * ce * Math.sin(V.az), V.ty - V.dist * ce * Math.cos(V.az), V.dist * Math.sin(V.el)];
    return mul(perspective(FOV, aspect, V.dist * 0.02, V.dist * 12 + 4), lookAt(eye, [V.tx, V.ty, 0]));
  };
  const lift = () => TALL * V.dist * (S.lift3 || 1);
  /* Where each marked poll's ring goes: the top of its block. */
  const ringPoints = (M, pw, ph) => {
    const pts = [];
    for (const u of o.marked) { const f = Map2d.mainShape(u), s = spot(f), p = project(M, s[0], s[1], hOf[f] * lift(), pw, ph); if (p && p[0] > -10 && p[0] < pw + 10 && p[1] > -10 && p[1] < ph + 10) pts.push({u, x: p[0], y: p[1]}); }
    return pts;
  };
  const focusPoint = (M, pw, ph) => { if (!(G.focus >= 0 && G.shapesT[G.focus])) return null; const f = Map2d.mainShape(G.focus), s = spot(f); return project(M, s[0], s[1], hOf[f] * lift(), pw, ph); };

  // ---- drawing
  let M = null, marks = [], waiting = false, pickStale = true, pick = null, hoverF = -1;
  function scene(kind, M2, px, ph) {
    useBlocks();
    gl.uniformMatrix4fv(U.uM, false, M2); gl.uniform1f(U.uLift, lift()); gl.uniform1f(U.uPx, px);
    gl.uniform1f(U.uKind, kind);
    gl.uniform1f(U.uRamp, kind === 0 ? view.ramp : 0); gl.uniform1f(U.uSide, view.side);
    gl.uniform1f(U.uLevel, kind === 0 ? view.level : -9); gl.uniform1f(U.uLevelW, 1.1 * 2 * tanF / (ph * TALL * (S.lift3 || 1)));        // about two dots of the screen, at the spot the eye looks at
    gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1, 1);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, triBuf); gl.drawElements(gl.TRIANGLES, mesh.nTri, gl.UNSIGNED_INT, 0);
    gl.disable(gl.POLYGON_OFFSET_FILL);
    if (kind !== 0) return;
    gl.uniform1f(U.uKind, 1); gl.uniform1f(U.uRamp, 0); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, lineBuf); gl.drawElements(gl.LINES, mesh.nLine, gl.UNSIGNED_INT, 0);
    gl.uniform1f(U.uKind, 3); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    if (view.level > -1) {
      gl.bindBuffer(gl.ARRAY_BUFFER, frameH); gl.bufferSubData(gl.ARRAY_BUFFER, 0, new Float32Array(4).fill(view.level));
      useLoose(framePos, frameH, frameC); gl.drawArrays(gl.LINE_LOOP, 0, 4);
    }
    if (view.pile && sand) {
      useLoose(sand.pb, sand.hb, sand.cb); gl.uniform1f(U.uLift, lift() * grow);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, sand.ib); gl.drawElements(gl.TRIANGLES, sand.n, gl.UNSIGNED_INT, 0);
    }
    gl.disable(gl.BLEND); useBlocks();
  }
  /* The outline of area f, lifted to the top of its block. */
  function outline(g, M2, pw, ph, f, width) {
    const L = mesh.level, z = hOf[f] * lift();
    g.beginPath();
    for (let r = L.featRing[f]; r < L.featRing[f + 1]; r++) {
      let open = false;
      for (let i = L.ringStart[r]; i < L.ringStart[r + 1]; i++) { const p = project(M2, (L.flat[i * 2] - mesh.mid[0]) / mesh.half, (L.flat[i * 2 + 1] - mesh.mid[1]) / mesh.half, z, pw, ph); if (!p) { open = false; continue; } if (open) g.lineTo(p[0], p[1]); else { g.moveTo(p[0], p[1]); open = true; } }
      g.closePath();
    }
    g.lineJoin = "round"; g.strokeStyle = paperA(0.9); g.lineWidth = width + 2; g.stroke(); g.strokeStyle = INK; g.lineWidth = width; g.stroke();
  }
  const words = (g, text, x, y, o2) => {
    g.font = `${o2.bold ? 600 : 500} ${o2.size || 12}px Inter, system-ui, sans-serif`; g.textAlign = o2.align || "left"; g.textBaseline = o2.base || "middle";
    const lines = []; let line = "";
    for (const word of text.split(" ")) { const next = line ? line + " " + word : word; if (o2.max && g.measureText(next).width > o2.max && line) { lines.push(line); line = word; } else line = next; }
    lines.push(line);
    lines.forEach((l, i) => { const yy = y + i * (o2.size || 12) * 1.25; g.lineJoin = "round"; g.strokeStyle = paperA(0.92); g.lineWidth = 3.5; g.strokeText(l, x, yy); g.fillStyle = INK; g.fillText(l, x, yy); });
  };
  /* What is written and outlined over the picture: the block under the pointer, the pinned block and its name, the words on the result's line. */
  function overlay(g, M2, pw, ph, k) {
    if (S.dots3) { const d = dots(map, mesh), L2 = lift(), sz = 1.7 * k; g.fillStyle = view.pile ? sh(29, 29, 27, 0.4) : sh(20, 20, 18, 0.6);
      for (let i = 0; i < d.n; i++) { const p = project(M2, d.at[i * 3], d.at[i * 3 + 1], hOf[d.at[i * 3 + 2]] * L2, pw, ph); if (p) g.fillRect(p[0] - sz / 2, p[1] - sz / 2, sz, sz); } }
    const pinned = S.pin >= 0 && G.shapesT[S.pin] ? Map2d.mainShape(S.pin) : -1;
    if (hoverF >= 0 && hoverF !== pinned) outline(g, M2, pw, ph, hoverF, 2 * k);
    if (pinned >= 0) {
      for (let f = 0; f < F; f++) if (G.pollT[f] === S.pin) outline(g, M2, pw, ph, f, 3 * k);
      const s = spot(pinned), p = project(M2, s[0], s[1], hOf[pinned] * lift(), pw, ph);
      if (p) words(g, S.T.names[S.pin], p[0] + 10 * k, p[1], {bold: true, size: 12.5 * k});
    }
    if (view.level > -1) {
      const p = project(M2, 0, -halfH * 1.03, view.level * lift(), pw, ph), kind = heightNow(), side = optName(S.mapQ, kind === "first" ? 0 : 1);
      if (p) words(g, t("map3d_level", {share: pct(view.level), side}), Math.max(130 * k, Math.min(pw - 130 * k, p[0])), p[1] + 8 * k, {bold: true, size: 12 * k, align: "center", base: "top", max: 250 * k});
    }
  }
  function paintNow() {
    waiting = false;
    if (me.dead) return;
    const now = performance.now(); let more = false;
    if (flight) {
      const tt = Math.min(1, (now - flight.t0) / flight.ms), k = ease(tt);
      for (const key of ["tx", "ty", "az", "el"]) V[key] = flight.a[key] + (flight.b[key] - flight.a[key]) * k;
      V.dist = flight.a.dist * Math.pow(flight.b.dist / flight.a.dist, k);
      if (tt >= 1) flight = null; else more = true;
    }
    if (anim) {
      const tt = Math.min(1, (now - anim.t0) / anim.ms), k = ease(tt);
      for (let f = 0; f < F; f++) hOf[f] = h0[f] + (h1[f] - h0[f]) * k;
      for (let i = 0; i < F * 4; i++) cOf[i] = i % 4 === 3 ? c1[i] : Math.round(c0[i] + (c1[i] - c0[i]) * k);
      view.side = anim.from.side + (anim.to.side - anim.from.side) * k;
      if (anim.from.level > -1 && anim.to.level > -1) view.level = anim.from.level + (anim.to.level - anim.from.level) * k;
      if (anim.to.pile && !anim.from.pile) grow = k;
      if (tt >= 1) { view = anim.to; grow = 1; anim = null; } else more = true;
      write();
    }
    clamp();
    M = matrix(w / h);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, cv.width, cv.height);
    { const k = hexRgb(MAPBG); gl.clearColor(k[0] / 255, k[1] / 255, k[2] / 255, 1); } gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    scene(0, M, dpr, h);
    g2.setTransform(dpr, 0, 0, dpr, 0, 0); g2.clearRect(0, 0, w, h);
    overlay(g2, M, w, h, 1);
    marks = Map2d.drawMarks(g2, ringPoints(M, w, h), focusPoint(M, w, h));
    pickStale = true;
    cv._view = {three: true, w, h, dist: V.dist, home: homeDist, az: V.az, el: V.el, rings: marks.reduce((k, m) => k + m.list.length, 0), badges: marks.filter((m) => m.list.length > 1).length, areas: map.F, points: mesh.P, level: mesh.level.cell, failed: mesh.failed, height: heightNow(),
      ramp: view.ramp, side: view.side, line: view.level, glides, pile: view.pile, sand: view.pile ? sandInfo : null, dots: S.dots3 ? {n: dots(map, mesh).n, unit: dots(map, mesh).unit} : null, moving: more, hover: hoverF, pin: S.pin >= 0 ? S.pin : -1};
    if (more) redraw();
  }
  function redraw(atOnce) { if (atOnce) return paintNow(); if (waiting) return; waiting = true; requestAnimationFrame(paintNow); }
  /* Which area is drawn at a point of the picture: the scene is drawn once more, out of sight, with each area in a colour that is its number. */
  function areaAt(px, py) {
    if (me.dead || !M) return -1;
    const pw = Math.max(1, Math.round(w / 2)), ph = Math.max(1, Math.round(h / 2));
    if (!pick) {
      const fb = gl.createFramebuffer(), tex = gl.createTexture(), rb = gl.createRenderbuffer();
      gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, pw, ph, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      gl.bindRenderbuffer(gl.RENDERBUFFER, rb); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, pw, ph);
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
      pick = {fb, ok: gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE};
    }
    if (!pick.ok) return -1;
    gl.bindFramebuffer(gl.FRAMEBUFFER, pick.fb);
    if (pickStale) { gl.viewport(0, 0, pw, ph); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); scene(2, M, 1, ph); pickStale = false; }
    const out = new Uint8Array(4), x = Math.max(0, Math.min(pw - 1, Math.floor(px / w * pw))), y = Math.max(0, Math.min(ph - 1, Math.floor((1 - py / h) * ph)));
    gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, out);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return out[0] + out[1] * 256 + out[2] * 65536 - 1;
  }
  /* What is under a point of the picture: a marked poll's ring first, else the block there. Same answers as the flat map's. */
  function under(px, py) {
    const hit = Map2d.markAt(marks, px, py);
    if (hit) return hit;
    const f = areaAt(px, py);
    return f >= 0 && f < map.F ? {u: G.pollT[f], f} : null;
  }

  // for the tests: where the middle of poll u's top is in the picture and whether that top is what is drawn there; and a fresh drawing, at once
  cv._probe = (u) => { settle(); paintNow(); const f = Map2d.mainShape(u), s = spot(f), p = M && project(M, s[0], s[1], hOf[f] * lift(), w, h); return p ? {x: p[0], y: p[1], seen: areaAt(p[0], p[1]) === f, tall: hOf[f]} : null; };
  cv._now = () => { settle(); paintNow(); };
  /* The picture against its own key, from the numbers and not from the code that draws it: every block stands as tall as the key says and
     its top is the key's colour for its share. -> how many blocks differ. */
  cv._check = () => {
    settle(); const sc = scale(), kind = heightNow(); let bad = 0;
    for (let f = 0; f < F; f++) {
      const u = G.pollT[f], fill = u >= 0 ? paintOf(u, S.mode, S.mapQ) : null, want = fill ? heightOf(u, sc) : 0, c = !fill ? hexRgb(PAPER) : isPile(kind) ? LAND : rgb(fill);
      if (Math.abs(hOf[f] - want) > 1e-5 || cOf[f * 4] !== c[0] || cOf[f * 4 + 1] !== c[1] || cOf[f * 4 + 2] !== c[2]) bad++;
    }
    return {areas: F, bad, kind, ramp: view.ramp, side: view.side, line: view.level, pooled: pooled(S.mapQ)};
  };

  // ---- moving about
  const perPixel = () => 2 * V.dist * tanF / h;
  function pan(dx, dy) {                               // the ground follows the pointer
    const k = perPixel(), rx = Math.cos(V.az), ry = -Math.sin(V.az), fx = Math.sin(V.az), fy = Math.cos(V.az), up = dy * k / Math.max(0.2, Math.sin(V.el));
    V.tx += -dx * k * rx + up * fx; V.ty += -dx * k * ry + up * fy;
  }
  /* The eye goes to a new place on an eased path, so the reader can see where the map went. */
  function fly(to, ms) {
    tipAt();
    if (calm() || !ms) { flight = null; Object.assign(V, to); return redraw(true); }
    const b = Object.assign({}, V, to); b.dist = Math.max(homeDist / 4000, Math.min(homeDist * 1.5, b.dist));
    flight = {t0: performance.now(), ms, a: Object.assign({}, V), b}; redraw();
  }
  function zoom(by) { fly({dist: (flight ? flight.b.dist : V.dist) / by}, 300); }
  function zoomAt(by, px, py) { flight = null; const d0 = V.dist; V.dist /= by; clamp(); const real = d0 / V.dist; pan(-(px - w / 2) * (real - 1), -(py - h / 2) * (real - 1)); tipAt(); redraw(true); }   // the spot under the pointer stays under it
  function turn(da, de) { fly({az: (flight ? flight.b.az : V.az) + da, el: Math.max(0.22, Math.min(1.52, (flight ? flight.b.el : V.el) + de))}, 250); }
  function whole() { fly(HOME, 1200); }
  function goTo(u) {
    if (!(u >= 0) || !G.shapesT[u]) return redraw(true);
    const f = Map2d.mainShape(u), s = spot(f), b = map.fbox, span = Math.max(b[f * 4 + 2] - b[f * 4], b[f * 4 + 3] - b[f * 4 + 1], 1e-9) / mesh.half;
    fly({tx: s[0], ty: s[1], dist: Math.min(homeDist, Math.max(homeDist / 4000, span * 9)), el: Math.max(V.el, 0.67)}, 1400);        // never looking at a poll from too low
  }
  let sayTimer = 0;
  const tell = (text) => { say.textContent = text; say.classList.add("on"); clearTimeout(sayTimer); sayTimer = setTimeout(() => say.classList.remove("on"), 1500); };
  const at = (ev) => { const r = cv.getBoundingClientRect(); return [(ev.clientX - r.left) * w / r.width, (ev.clientY - r.top) * h / r.height]; };
  const hover = (f) => { if (f !== hoverF) { hoverF = f; cv.classList.toggle("onpoll", f >= 0 && G.pollT[f] >= 0); redraw(); } };
  const tip = (ev) => {
    const [px, py] = at(ev), hit = under(px, py);
    hover(hit && hit.f != null ? hit.f : hit && hit.u >= 0 && G.shapesT[hit.u] ? Map2d.mainShape(hit.u) : -1);
    if (!hit) return tipAt(ev);
    if (hit.several) return Map2d.severalTip(ev, hit, V.dist <= homeDist / 4000 * 1.001);
    if (hit.u >= 0) return cardUp() ? tipAt(ev) : pollTip(ev, hit.u);
    const i = G.unitOfShape[hit.f], x = i >= 0 ? S.reading.units[i] : null;
    tipAt(ev, x ? (!namedBy(x.name, x.id) ? x.name + " · " + x.id : x.name || x.id) : Map2d.shapeLabel(hit.f), hit.u === Map2d.NO_POLL ? W.key_no_poll : W.tip_no_numbers);
  };
  const focusOf = (u) => (S.mode === "check" && S.worst[u] >= 0 ? S.worst[u] : S.mapQ);
  const down = new Map(); let moved = 0, pinch = 0, moving = false;
  cv.addEventListener("pointerdown", (ev) => { cv.setPointerCapture(ev.pointerId); down.set(ev.pointerId, at(ev)); moved = 0; pinch = 0; moving = ev.shiftKey || ev.button === 1 || ev.button === 2; tipAt(ev); });
  cv.addEventListener("pointermove", (ev) => {
    if (!down.has(ev.pointerId)) return tip(ev);
    const p = at(ev), q = down.get(ev.pointerId);
    if (down.size === 1) {
      const dx = p[0] - q[0], dy = p[1] - q[1];
      moved += Math.abs(dx) + Math.abs(dy); down.set(ev.pointerId, p);
      if (moved > 4) { flight = null; closeCard(); if (moving) pan(dx, dy); else { V.az -= dx * 0.007; V.el += dy * 0.005; } cv.classList.add("dragging"); redraw(); }
      return;
    }
    down.set(ev.pointerId, p);
    const [a, b2] = [...down.values()], d = Math.hypot(a[0] - b2[0], a[1] - b2[1]);
    if (pinch && d > 0) { flight = null; V.dist *= pinch / d; redraw(); }
    pinch = d; moved = 99;
  });
  const up = (ev) => {
    if (!down.has(ev.pointerId)) return;
    const p = down.get(ev.pointerId); down.delete(ev.pointerId); cv.classList.remove("dragging"); pinch = 0;
    if (moved > 4 || ev.type !== "pointerup") return;
    const hit = under(p[0], p[1]);
    if (hit && hit.several) {
      closeCard();
      if (hit.same || V.dist <= homeDist / 4000 * 1.001) return openPoll(hit.several[0], focusOf(hit.several[0]));
      const d0 = V.dist; V.dist /= 3; clamp(); const real = d0 / V.dist; pan(-(hit.x - w / 2) * (real - 1), -(hit.y - h / 2) * (real - 1)); const to = {tx: V.tx, ty: V.ty, dist: V.dist}; V.dist = d0; pan((hit.x - w / 2) * (real - 1) / real, (hit.y - h / 2) * (real - 1) / real);
      return fly(to, 500);
    }
    // the first click on a block brings up its poll's card; a second on the same block opens the full record. With a card up, a click anywhere else only puts it away.
    pickPoll(hit && hit.u >= 0 ? hit.u : -1, ev, hit && hit.u >= 0 ? focusOf(hit.u) : null); redraw();
  };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  cv.addEventListener("pointerleave", (ev) => { if (!down.size) { tipAt(ev); hover(-1); } });
  cv.addEventListener("contextmenu", (ev) => ev.preventDefault());
  cv.addEventListener("wheel", (ev) => {
    if (!(ev.ctrlKey || ev.metaKey)) { const hint = $("map-hint"); if (hint) hint.classList.add("loud"); return tell(t("map_zoom_tip", {key: ZOOM_KEY})); }       // a plain scroll moves the page, as it does everywhere else
    ev.preventDefault(); say.classList.remove("on"); const [px, py] = at(ev); zoomAt(Math.exp(-ev.deltaY * 0.01), px, py);
  }, {passive: false});
  cv.addEventListener("keydown", (ev) => {
    const arrow = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[ev.key];
    if (arrow && ev.shiftKey) turn(arrow[0] * 0.12, -arrow[1] * 0.08);
    else if (arrow) { flight = null; pan(-arrow[0] * 60, -arrow[1] * 60); redraw(true); }
    else if (ev.key === "+" || ev.key === "=") zoom(1.6);
    else if (ev.key === "-" || ev.key === "_") zoom(1 / 1.6);
    else if (ev.key === "0") whole();
    else if (ev.key === "Enter" && G.focus >= 0 && o.open) o.open();
    else return;
    ev.preventDefault();
  });
  cv.addEventListener("webglcontextlost", (ev) => { ev.preventDefault(); if (me.dead) return; me.dead = true; live = null; if (o.lost) o.lost(); });

  /* The scene as it stands, drawn pw by ph for a picture to keep. -> {canvas, marks: the rings' places in that picture} */
  function picture(pw, ph) {
    settle();
    const keep = [cv.width, cv.height], out = document.createElement("canvas"); out.width = pw; out.height = ph;
    cv.width = pw; cv.height = ph;
    const M2 = matrix(pw / ph);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, pw, ph);
    { const k = hexRgb(MAPBG); gl.clearColor(k[0] / 255, k[1] / 255, k[2] / 255, 1); } gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    scene(0, M2, Math.max(1, pw / w), ph);
    const g = out.getContext("2d"); g.drawImage(cv, 0, 0);
    const keepHover = hoverF; hoverF = -1; overlay(g, M2, pw, ph, pw / w); hoverF = keepHover;
    const pts = ringPoints(M2, pw, ph), focus = focusPoint(M2, pw, ph);
    cv.width = keep[0]; cv.height = keep[1];
    paintNow();
    return {canvas: out, points: pts, focus, scale: pw / w};
  }
  paintNow();
  return {canvas: cv, zoom, whole, goTo, turn, redraw, picture, fly, settle, dress: () => { dress(); redraw(true); }, setLift: (v) => { S.lift3 = v; redraw(); }, under, state: () => cv._view, sand: () => sandInfo};
}

return {can, mount, build, fit, thinBy, tiles, release, heights, heightNow, heightOf, scale, heightName, heightWords, dotUnit: () => dots(S.geo.map, S.geo.map.mesh3).unit, pooled, isPile, shareHeight, calm, ZOOM_KEY, project, perspective, lookAt, mul};
})();

if (typeof module !== "undefined" && module.exports) module.exports = Map3d;
