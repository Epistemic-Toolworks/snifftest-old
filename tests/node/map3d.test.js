// The 3D map's blocks, without a browser: every area gets a top that covers what its outline covers, a wall under every edge,
// and its own number for the pointer to find it by. Thinning a large file keeps small areas whole and shared borders shared.
// (What is drawn on screen, and what height and colour mean, are checked in real browsers by tests/browser.mjs.)
"use strict";
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), path = require("path");
const {ROOT, SAMPLES, Xlsx} = require("./helpers.js");
const Geo = require(path.join(ROOT, "app/geo.js"));
globalThis.Geo = Geo; globalThis.Earcut = require(path.join(ROOT, "vendor/earcut.js"));
const Map3d = require(path.join(ROOT, "app/map3d.js"));

const mapOf = (features) => { const bytes = Buffer.from(JSON.stringify({type: "FeatureCollection", features})); return Geo.open({name: "areas.geojson", bytes, kind: Xlsx.kind(bytes, "areas.geojson")}); };
const feature = (id, coordinates, type) => ({type: "Feature", properties: {ID: id}, geometry: {type: type || "Polygon", coordinates}});
const sq = (x, y, s) => [[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]];
/* What a mesh holds for each area: the ground its top covers (in the map's own flat units, squared), its walls, and the numbers its corners carry. */
function measure(map, m) {
  const F = map.F, top = new Float64Array(F), walls = new Int32Array(F), areaOf = new Int32Array(m.nVert);
  for (let f = 0; f < F; f++) for (let i = m.range[f]; i < m.range[f + 1]; i++) {
    areaOf[i] = f;
    assert.equal(m.ids[i * 4] + m.ids[i * 4 + 1] * 256 + m.ids[i * 4 + 2] * 65536, f + 1, "a corner carries another area's number");
  }
  for (let k = 0; k < m.nTri; k += 3) {
    const a = m.tri[k], b = m.tri[k + 1], c = m.tri[k + 2], f = areaOf[a];
    assert.ok(areaOf[b] === f && areaOf[c] === f, "a triangle joins two areas");
    if (m.meta[a * 4 + 2]) top[f] += Math.abs((m.pos[b * 2] - m.pos[a * 2]) * (m.pos[c * 2 + 1] - m.pos[a * 2 + 1]) - (m.pos[c * 2] - m.pos[a * 2]) * (m.pos[b * 2 + 1] - m.pos[a * 2 + 1])) / 2 * m.half * m.half;
    else walls[f]++;
  }
  return {top, walls};
}

test("made-up shapes: a square, a square with a hole, an area in two pieces and an L all get tops that cover what the outlines cover", () => {
  const hole = [sq(2, 0, 1), sq(2.25, 0.25, 0.5).reverse()];
  const two = [[sq(4, 0, 1)], [sq(6, 0, 0.5)]];
  const ell = [[[0, 2], [2, 2], [2, 3], [1, 3], [1, 4], [0, 4], [0, 2]]];
  const map = mapOf([feature("a", [sq(0, 0, 1)]), feature("b", hole), feature("c", two, "MultiPolygon"), feature("d", ell)]);
  const m = Map3d.build(map), got = measure(map, m);
  assert.equal(m.failed, 0); assert.equal(m.squares, 0);
  assert.equal(m.level.cell, 0, "a small file is stood up as it is, not thinned");
  for (let f = 0; f < map.F; f++) assert.ok(Math.abs(got.top[f] - map.area[f]) < 1e-6 * map.area[f], `area ${f}: the top covers ${got.top[f]}, the outline ${map.area[f]}`);
  assert.ok(Math.abs(map.area[1] / map.area[0] - 0.75) < 1e-3, "the hole is left out of the area");
  // a wall is two triangles under one edge: 4 edges; 4 + 4 for the hole; 4 + 4 for the two pieces; 6 for the L
  assert.deepEqual([...got.walls], [8, 16, 16, 12]);
  // a wall faces out of its block: the square's four walls look down, right, up and left (the hole's look into the hole)
  const looks = new Set(); for (let i = m.range[0]; i < m.range[1]; i++) if (!m.meta[i * 4 + 2]) looks.add(m.meta[i * 4] + "," + m.meta[i * 4 + 1]);
  assert.deepEqual([...looks].sort(), ["-127,0", "0,-127", "0,127", "127,0"]);
  const mid = (f) => [(map.at[f * 2] - m.mid[0]) / m.half, (map.at[f * 2 + 1] - m.mid[1]) / m.half];
  for (let i = m.range[0]; i < m.range[1]; i += 1) if (!m.meta[i * 4 + 2]) { const c = mid(0); assert.ok((m.pos[i * 2] - c[0]) * m.meta[i * 4] + (m.pos[i * 2 + 1] - c[1]) * m.meta[i * 4 + 1] > 0, "a wall of the square faces inward"); }
  // the outline: one line for each edge
  assert.equal(m.nLine / 2, 4 + 8 + 8 + 6);
  assert.equal(Map3d.build(map), m, "the blocks are made once for a map file");
});

test("an outline that closes on nothing still stands as a small square, so no poll is lost", () => {
  const map = mapOf([feature("a", [sq(0, 0, 1)]), feature("flat", [[[3, 3], [4, 3], [5, 4], [4, 3], [3, 3]]])]);       // out along a line and back along it
  const m = Map3d.build(map), got = measure(map, m);
  assert.equal(m.squares, 1);
  assert.ok(got.top[1] > 0 && got.walls[1] === 8, "the area with no ground got no block");
});

test("a large file is thinned to what a browser can stand up: fine where areas are small, and neighbours still share their borders", () => {
  // a town of 40 by 40 small squares inside open country of 6 by 6 large ones, every border wiggly
  const feats = [], wiggle = (a, b, n, amp) => { const out = []; for (let i = 0; i < n; i++) { const t = i / n, x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t, w = Math.sin((x * 7 + y * 13) * 900) * amp; out.push([x + w * (b[1] - a[1]) / Math.hypot(b[0] - a[0], b[1] - a[1]), y - w * (b[0] - a[0]) / Math.hypot(b[0] - a[0], b[1] - a[1])]); } return out; };
  const ring = (x, y, s, n, amp) => { const c = [[x, y], [x + s, y], [x + s, y + s], [x, y + s]], out = []; for (let k = 0; k < 4; k++) out.push(...wiggle(c[k], c[(k + 1) % 4], n, amp)); out.push(out[0]); return out; };
  // an edge's wiggle depends only on where the edge is, so the square on each side of it traces the same points
  for (let r = 0; r < 6; r++) for (let c = 0; c < 6; c++) if (!(r === 2 && c === 2)) feats.push(feature("big" + r + "_" + c, [ring(-114 + c * 0.6, 51 + r * 0.6, 0.6, 2600, 0.0004)]));
  for (let r = 0; r < 40; r++) for (let c = 0; c < 40; c++) feats.push(feature("town" + r + "_" + c, [ring(-114 + 1.2 + c * 0.015, 51 + 1.2 + r * 0.015, 0.015, 3, 0)]));
  const map = mapOf(feats);
  assert.ok(map.P > 330000, "the made-up file is not large enough to need thinning: " + map.P);
  const m = Map3d.build(map), got = measure(map, m);
  assert.ok(m.P <= 330000 && m.level.cell > 0, "the outlines were not thinned");
  assert.equal(m.failed, 0); assert.equal(m.squares, 0);
  let all = 0, real = 0, worst = 0;
  for (let f = 0; f < map.F; f++) { assert.ok(got.top[f] > 0, `area ${f} has no top`); all += got.top[f]; real += map.area[f]; worst = Math.max(worst, Math.abs(got.top[f] - map.area[f]) / map.area[f]); }
  assert.ok(worst < 0.2, `a top covers ${Math.round(worst * 100)}% more or less than its area`);
  assert.ok(Math.abs(all / real - 1) < 0.002, `the tops together cover ${all / real} of the map: borders have come apart or overlap`);
});

// ---------- the real boundary files
const have = fs.existsSync(path.join(SAMPLES, "_built.json")), skip = have ? false : "the real sample files are not here";
const real = (dir, name) => { const bytes = fs.readFileSync(path.join(SAMPLES, dir, name)); return Geo.open({name, bytes, kind: Xlsx.kind(bytes, name)}); };

test("Alberta's 4,904 voting areas: thinned to fit, with every area standing and none bent out of shape", {skip}, () => {
  const map = real("alberta-2026", "voting_areas_2026.zip"), m = Map3d.build(map), got = measure(map, m);
  assert.ok(map.P > 1e6 && m.P <= 330000, "over a million points, thinned to at most 330,000");
  assert.equal(m.failed, 0); assert.equal(m.squares, 0);
  let all = 0, total = 0, worst = 0;
  for (let f = 0; f < map.F; f++) { assert.ok(got.top[f] > 0, `area ${f} has no top`); all += got.top[f]; total += map.area[f]; worst = Math.max(worst, Math.abs(got.top[f] - map.area[f]) / map.area[f]); }
  assert.ok(worst < 0.25, `a top covers ${Math.round(worst * 100)}% more or less than its area`);
  assert.ok(Math.abs(all / total - 1) < 0.001, `the tops together cover ${all / total} of the province`);
});

test("Maricopa's precincts and the Swiss communes are stood up exactly as their files draw them", {skip}, () => {
  for (const [dir, name] of [["arizona-2022-maricopa-ballot", "maricopa_voting_precincts_2022.geojson"], ["switzerland-2026-11-29", "swiss_communes_2025.geojson"]]) {
    const map = real(dir, name), m = Map3d.build(map), got = measure(map, m);
    assert.equal(m.level.cell, 0, name + " was thinned"); assert.equal(m.failed, 0, name);
    let all = 0, total = 0;
    for (let f = 0; f < map.F; f++) { assert.ok(got.top[f] > 0 || !(map.area[f] > 0), `${name}: area ${f} has no top`); all += got.top[f]; total += map.area[f]; }
    assert.ok(Math.abs(all / total - 1) < 0.001, `${name}: the tops together cover ${all / total} of the map`);
  }
});
