/* Map files: reads the boundary file an election office already publishes and ties its shapes to the polls in the results.

   Reads a zipped shapefile (.shp + .dbf, with .prj and .cpg when they are there) and GeoJSON. All of it is written here: there is
   no outside library. Shapes are drawn in the file's own coordinates when those are already flat (metres or feet), and with a
   plain conic projection fitted to the file when they are longitude and latitude. The page never moves a shape to "fix" it.

   Nothing here draws on screen and nothing reaches the network. Works in a browser (window.Geo) and in Node (module.exports). */
(function (root) {
"use strict";
const Xl = root.Xlsx || (typeof require !== "undefined" ? require("./xlsx.js") : null);
class Problem extends Error { constructor(kind, more) { super(kind); this.kind = kind; this.more = more || {}; } }
const R_EARTH = 6371008.8, R_MERCATOR = 6378137;
const MAX_AREAS = 1000000, MAX_LAYERS = 40;          // more areas than any poll map holds; more layers than anyone would look through
const bare = () => Object.create(null);              // a record's values by field name, with nothing else in it (a field may be called "constructor")

// ---------- a store for many shapes: one long list of points, and where each ring and each shape starts
/* A coordinate: a number, or a number written as text (some converters write "-114.05"). Anything else is no coordinate, and the file is refused. */
const num = (v) => (typeof v === "number" ? v : typeof v === "string" && v.trim() !== "" ? Number(v) : NaN);
function builder() {
  let xy = new Float64Array(1 << 16), n = 0;
  const ringStart = [0], featRing = [0], props = [];
  const need = (more) => { if (n + more > xy.length) { const big = new Float64Array(Math.max(xy.length * 2, n + more)); big.set(xy.subarray(0, n)); xy = big; } };
  return {
    ring(points, from, count) { need(count * 2); xy.set(points.subarray(from * 2, (from + count) * 2), n); n += count * 2; ringStart.push(n / 2); },
    ringOf(list) { need(list.length * 2); for (const p of list) { const ok = Array.isArray(p); xy[n++] = ok ? num(p[0]) : NaN; xy[n++] = ok ? num(p[1]) : NaN; } ringStart.push(n / 2); },
    feature(p) { props.push(p || {}); featRing.push(ringStart.length - 1); },
    done() { return {xy: xy.slice(0, n), ringStart: Int32Array.from(ringStart), featRing: Int32Array.from(featRing), props, F: props.length}; },
  };
}

// ---------- shapefile
function readShp(bytes) {
  if (bytes.length < 100) throw new Problem("map_broken");
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (dv.getInt32(0, false) !== 9994) throw new Problem("map_broken");
  const type = dv.getInt32(32, true);
  if (![5, 15, 25, 0].includes(type)) throw new Problem([1, 11, 21, 8, 18, 28].includes(type) ? "map_points" : [3, 13, 23].includes(type) ? "map_lines" : type === 31 ? "map_shape_type" : "map_broken", {type});
  const shapes = [];
  let off = 100;
  while (off + 8 <= bytes.length) {
    const len = dv.getInt32(off + 4, false) * 2, at = off + 8;
    if (len < 4 || at + len > bytes.length) { shapes.cut = true; break; }
    if (shapes.length >= MAX_AREAS) throw new Problem("map_too_many");
    const t = dv.getInt32(at, true);
    if (t === 0) shapes.push(null);
    else if (t === 5 || t === 15 || t === 25) {
      const parts = dv.getInt32(at + 36, true), points = dv.getInt32(at + 40, true), pAt = at + 44, xAt = pAt + parts * 4;
      if (parts < 0 || points < 0 || xAt + points * 16 > at + len + 0) throw new Problem("map_broken");
      const starts = []; for (let i = 0; i < parts; i++) starts.push(dv.getInt32(pAt + i * 4, true));
      for (let i = 0; i < parts; i++) if (starts[i] < 0 || starts[i] > points || (i ? starts[i] < starts[i - 1] : starts[i] !== 0)) throw new Problem("map_broken");
      const copy = bytes.buffer.slice(bytes.byteOffset + xAt, bytes.byteOffset + xAt + points * 16);
      shapes.push({starts, points, xy: new Float64Array(copy)});
    } else throw new Problem("map_broken");
    off = at + len;
  }
  if (dv.getInt32(24, false) * 2 > bytes.length) shapes.cut = true;       // the file's own stated length is more than what is here
  return shapes;
}
/* Which letters the table's text is written in: what the .cpg file beside it says, else the table's own code-page byte.
   -> {encoding, unknown: the name given, when the page has no way to read it} */
function encodingOf(cpg, ldid) {
  const said = String(cpg || "").trim(), c = said.toLowerCase().replace(/[\s_]+/g, "-");
  const works = (label) => { try { new TextDecoder(label); return label; } catch (e) { return null; } };
  if (c) {
    if (/utf-?8|65001/.test(c)) return {encoding: "utf-8"};
    const iso = c.match(/8859-?(\d{1,2})(?!\d)/);
    if (iso && works("iso-8859-" + iso[1])) return {encoding: "iso-8859-" + iso[1]};
    const m = c.match(/(?:^|[^0-9])(125[0-8]|874|866|932|936|949|950)(?![0-9])/);
    const named = m ? ({932: "shift_jis", 936: "gbk", 949: "euc-kr", 950: "big5", 866: "ibm866", 874: "windows-874"})[m[1]] || "windows-" + m[1] : /^(ansi|system|oem)?$/.test(c) ? "windows-1252" : c;
    return works(named) ? {encoding: named} : {encoding: "windows-1252", unknown: said};
  }
  const byByte = {0x03: "windows-1252", 0x57: "windows-1252", 0x58: "windows-1252", 0x59: "windows-1252", 0xc8: "windows-1250", 0xc9: "windows-1251", 0xca: "windows-1254", 0xcb: "windows-1253", 0xcc: "windows-1257",
    0x7d: "windows-1255", 0x7e: "windows-1256", 0x7b: "shift_jis", 0x7a: "gbk", 0x79: "euc-kr", 0x78: "big5", 0x7c: "windows-874", 0x26: "ibm866", 0x65: "ibm866"}[ldid];
  return {encoding: (byByte && works(byByte)) || "windows-1252"};
}
/* cpg: the text of the .cpg file, when there is one. -> {fields, rows (null for a row marked as deleted), count (rows the table says it has), cut, encoding, unknown} */
function readDbf(bytes, cpg) {
  if (bytes.length < 33) throw new Problem("map_broken");
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const count = dv.getUint32(4, true), headLen = dv.getUint16(8, true), recLen = dv.getUint16(10, true), fields = [];
  if (recLen < 1 || headLen < 33 || headLen > bytes.length) throw new Problem("map_broken");
  const enc = encodingOf(cpg, bytes[29]), dec = new TextDecoder(enc.encoding), ascii = new TextDecoder("windows-1252");
  for (let p = 32; p + 32 <= headLen && bytes[p] !== 0x0d; p += 32) {
    let end = p; while (end < p + 11 && bytes[end] !== 0) end++;
    fields.push({name: ascii.decode(bytes.subarray(p, end)).trim(), type: String.fromCharCode(bytes[p + 11]), len: bytes[p + 16]});
  }
  const there = Math.min(count, Math.floor((bytes.length - headLen) / recLen));
  if (there > MAX_AREAS) throw new Problem("map_too_many");
  const rows = [];
  for (let r = 0; r < there; r++) {
    const at = headLen + r * recLen, row = bare();
    let p = at + 1;
    for (const f of fields) {
      let v = dec.decode(bytes.subarray(p, Math.min(p + f.len, at + recLen))).replace(/\u0000+$/, "").trim(); p += f.len;
      // a whole number that a program wrote with a point or as a power of ten ("38.00000000000", "3.8e+001") is that whole number
      if ((f.type === "N" || f.type === "F") && /[.eE]/.test(v) && Number.isSafeInteger(Number(v))) v = String(Number(v));
      row[f.name] = v;
    }
    rows.push(bytes[at] === 0x2a ? null : row);
  }
  return {fields: fields.map((f) => f.name), rows, count, cut: there < count, encoding: enc.encoding, unknown: enc.unknown || ""};
}
/* What the .prj file says the coordinates are. */
function readPrj(text) {
  const whole = String(text || "").trim();
  if (!whole) return {kind: "unknown", name: "", unit: ""};
  if (!/^\s*(PROJCS|PROJCRS|PROJECTEDCRS|GEOGCS|GEOGCRS|GEODCRS|GEODETICCRS|GEOGRAPHICCRS|COMPD_CS|COMPOUNDCRS|BOUNDCRS)\b/i.test(whole)) return {kind: "unknown", name: "", unit: "", strange: true};       // not a description this page knows: it says so, and goes by the numbers
  const t = whole.split(/,\s*(?:VERT_?CS|VERTCRS|VERTICALCRS)\s*\[/i)[0];                                        // heights have their own unit, which is not the map's
  const inner = (t.match(/(?:PROJCS|PROJCRS|PROJECTEDCRS)\s*\[\s*"([^"]*)"/i) || t.match(/^\s*\w+\s*\[\s*"([^"]*)"/) || [])[1] || "";
  const projected = /^\s*(PROJCS|PROJCRS|PROJECTEDCRS)\b/i.test(t) || (/^\s*(COMPD_CS|COMPOUNDCRS|BOUNDCRS)\b/i.test(t) && /PROJCS|PROJCRS|PROJECTEDCRS/i.test(t));
  const units = [...t.matchAll(/(?:UNIT|LENGTHUNIT)\s*\[\s*"([^"]*)"\s*,\s*([0-9.eE+-]+)/gi)];
  const last = units.length ? units[units.length - 1] : null;
  const unit = projected && last ? last[1] : projected ? "" : "degree", perUnit = projected && last && Number.isFinite(Number(last[2])) && Number(last[2]) > 0 ? Number(last[2]) : 1;
  return {kind: projected ? "projected" : "geographic", name: inner.replace(/_/g, " "), unit: unit.replace(/_/g, " "), metres: perUnit,
    mercator: projected && /Mercator_Auxiliary_Sphere|Pseudo.?Mercator|Web.?Mercator|Popular.?Visuali[sz]ation/i.test(t), south: projected && /South.?Orientated|South.?Oriented/i.test(t)};
}
/* files: name -> {read()}: what a zip holds, or the loose parts of a shapefile chosen together. */
function fromShapefileFiles(zip, name, which) {
  const names = [...zip.keys()].filter((k) => !/(^|\/)(__MACOSX\/|\._)/.test(k));
  const shps = names.filter((k) => /\.shp$/i.test(k));
  if (!shps.length) throw new Problem("map_no_shp");
  const pick = which || shps[0], base = pick.replace(/\.shp$/i, ""), find = (ext) => names.find((k) => k.toLowerCase() === (base + ext).toLowerCase());
  const dbfName = find(".dbf"), prjName = find(".prj"), cpgName = find(".cpg");
  if (!dbfName) throw new Problem("map_no_dbf");
  const text = (k) => new TextDecoder("utf-8").decode(zip.get(k).read());
  const shapes = readShp(zip.get(pick).read()), dbf = readDbf(zip.get(dbfName).read(), cpgName ? text(cpgName) : ""), b = builder();
  const count = Math.min(shapes.length, dbf.rows.length);
  let empty = 0;
  for (let i = 0; i < count; i++) {
    const s = shapes[i], row = dbf.rows[i];
    if (!row) continue;
    let rings = 0;
    if (s) for (let k = 0; k < s.starts.length; k++) { const from = s.starts[k], to = k + 1 < s.starts.length ? s.starts[k + 1] : s.points; if (to - from >= 3) { b.ring(s.xy, from, to - from); rings++; } }
    if (!rings) empty++;
    b.feature(row);
  }
  const crs = prjName ? readPrj(text(prjName)) : {kind: "unknown", name: "", unit: ""};
  // the outlines and the table are paired in order; when one is longer or cut short, that pairing is in doubt
  const uneven = shapes.length !== dbf.count || shapes.cut || dbf.cut ? {shapes: shapes.length, rows: dbf.count} : null;
  return finish(b.done(), {name, layer: pick.replace(/^.*\//, ""), fields: dbf.fields, crs, otherLayers: shps.length - 1, empty, said: !!prjName, uneven, textAs: dbf.unknown});
}
const fromShapefileZip = (bytes, name, which) => fromShapefileFiles(Xl.unzip(bytes), name, which);

// ---------- GeoJSON
const LONLAT = /CRS:?84|CRS:?83|EPSG:+(?:[\d.]*:+)?(?:4326|4269|4617|4258|4283|7844|4674|6318|4167|4612|6668|4148|4759|4152|4619|4171|4230|4267|4277|4322|4979)\s*$/i;
const MERCATOR = /EPSG:+(?:[\d.]*:+)?(?:3857|900913|102100|102113|3785)\s*$/i;
/* A file made to exhaust the page holds far more records than any map of polls: counted in the bytes, before they are turned
   into text and records. Every record needs at least one "{"; a real area has three or more. */
function notABomb(bytes) {
  if (bytes.length < 2e7) return;
  let n = 0; const most = MAX_AREAS * 8;
  for (let i = 0; i < bytes.length; i++) if (bytes[i] === 0x7b && ++n > most) throw new Problem("map_too_many");
}
const textOf = (bytes) => { notABomb(bytes); return new TextDecoder("utf-8").decode(bytes).replace(/^\ufeff/, ""); };
function fromGeoJSON(text, name) {
  // a file made to exhaust the page: far more records than any map of polls has
  if (text.length > 2e7) { let n = 0; for (let i = text.indexOf('"Feature"'); i >= 0; i = text.indexOf('"Feature"', i + 9)) if (++n > MAX_AREAS + 1) throw new Problem("map_too_many"); }
  let j; try { j = JSON.parse(text); } catch (e) { throw new Problem("map_broken"); }
  if (!j || typeof j !== "object") throw new Problem("map_broken");
  if (j.type === "Topology") throw new Problem("topojson");
  if (!j.type && (j.geometryType || j.spatialReference || (Array.isArray(j.features) && j.features[0] && j.features[0].attributes))) throw new Problem("esri_json");
  const feats = j.type === "FeatureCollection" ? (Array.isArray(j.features) ? j.features : []) : j.type === "Feature" ? [j] : j.type ? [{type: "Feature", properties: {}, geometry: j}] : null;
  if (!feats) throw new Problem("map_broken");
  if (feats.length > MAX_AREAS) throw new Problem("map_too_many");
  const b = builder(), fields = new Map();
  let other = 0, empty = 0;
  const polys = (g) => (!g || typeof g !== "object" ? [] : g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? (Array.isArray(g.coordinates) ? g.coordinates : []) : g.type === "GeometryCollection" ? (Array.isArray(g.geometries) ? g.geometries : []).flatMap(polys) : (other++, []));
  for (const f of feats) {
    if (!f || typeof f !== "object") continue;
    const p = Object.assign(bare(), f.properties && typeof f.properties === "object" ? f.properties : {});
    if (f.id != null && !("id" in p)) p.id = f.id;
    const list = polys(f.geometry);
    if (!list.length && f.geometry && !/Polygon|Collection/.test(String(f.geometry.type))) continue;             // a point or a line: not an area
    let rings = 0;
    for (const poly of list) for (const ring of Array.isArray(poly) ? poly : []) if (Array.isArray(ring) && ring.length >= 3) { b.ringOf(ring); rings++; }
    if (!rings) empty++;
    for (const k of Object.keys(p)) { if (p[k] != null && typeof p[k] === "object") { delete p[k]; continue; } p[k] = p[k] == null ? "" : String(p[k]); fields.set(k, true); }
    b.feature(p);
  }
  const store = b.done();
  if (!store.F) throw new Problem(other ? "map_points" : "map_empty");
  const said = j.crs && j.crs.properties && j.crs.properties.name ? String(j.crs.properties.name) : "";
  // GeoJSON is longitude and latitude unless it says otherwise. A system the page does not know by name is not taken on trust: the numbers decide, and the page says it went by them.
  const crs = !said || LONLAT.test(said) ? {kind: "geographic", name: said || "WGS 84", unit: "degree", metres: 1}
    : MERCATOR.test(said) ? {kind: "projected", name: said, unit: "metre", metres: 1, mercator: true} : {kind: "unknown", name: "", unit: "", named: said};
  return finish(store, {name, layer: "", fields: [...fields.keys()], crs, otherLayers: 0, empty, said: true});
}

// ---------- after reading: check the coordinates make sense, then make the flat picture
function bboxOf(xy, from, to) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (let i = from * 2; i < to * 2; i += 2) { const x = xy[i], y = xy[i + 1]; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  return [x0, y0, x1, y1];
}
function finish(store, meta) {
  const P = store.xy.length / 2;
  if (!store.F) throw new Problem("map_empty");
  if (!P) throw new Problem("map_empty");
  for (let i = 0; i < store.xy.length; i++) if (!Number.isFinite(store.xy[i])) throw new Problem("map_broken");
  const crs = Object.assign({}, meta.crs), notes = [], xy = store.xy, D = Math.PI / 180;
  let box = bboxOf(xy, 0, P);
  crs.box = box.slice();                                 // as the file writes them, before anything is turned or converted: a number to hold against a GIS program
  if (Math.max(Math.abs(box[0]), Math.abs(box[1]), Math.abs(box[2]), Math.abs(box[3])) > 1e9) throw new Problem("map_far");       // no map of the Earth has a number this large
  const degrees = box[0] >= -181 && box[2] <= 181 && box[1] >= -91 && box[3] <= 91;       // a file that says web Mercator but holds numbers this small holds degrees: it is left as it is, and the page says so
  if (crs.mercator && !degrees && Math.max(Math.abs(box[0]), Math.abs(box[2])) <= R_MERCATOR * Math.PI * 1.01) {
    // "web Mercator" stretches everything away from the equator, so it is turned back into longitude and latitude and drawn like any other such file
    for (let i = 0; i < P; i++) { xy[i * 2] = xy[i * 2] / R_MERCATOR / D; xy[i * 2 + 1] = (2 * Math.atan(Math.exp(xy[i * 2 + 1] / R_MERCATOR)) - Math.PI / 2) / D; }
    box = bboxOf(xy, 0, P); crs.kind = "geographic"; crs.unit = "degree"; crs.metres = 1; crs.unwound = true;
  }
  const looksLonLat = box[0] >= -181 && box[2] <= 181 && box[1] >= -91 && box[3] <= 91;
  if (crs.kind === "unknown") { crs.kind = looksLonLat ? "geographic" : "projected"; crs.guessed = true; crs.unit = looksLonLat ? "degree" : ""; crs.metres = looksLonLat ? 1 : 0; }
  else if (crs.kind === "geographic" && !looksLonLat) { crs.kind = "projected"; crs.mismatch = true; crs.metres = 0; }      // says degrees, holds something else: draw it as it is and say so
  else if (crs.kind === "projected" && looksLonLat && (box[2] - box[0]) < 60 && Math.abs(box[0]) > 1) { notes.push("small_numbers"); }
  // the flat picture: x to the right, y up, in metres from the middle of the file
  const flat = new Float32Array(P * 2);
  let wide, tall;
  if (crs.kind === "geographic") {
    // a file that crosses the 180th meridian (Fiji, Chukotka, the Aleutians) is measured from the other side, so it stays in one piece
    let turn = false;
    if (box[2] - box[0] > 180) { let lo = Infinity, hi = -Infinity; for (let i = 0; i < P; i++) { const x = xy[i * 2] < 0 ? xy[i * 2] + 360 : xy[i * 2]; if (x < lo) lo = x; if (x > hi) hi = x; } if (hi - lo < box[2] - box[0] - 1) { turn = true; box = [lo, box[1], hi, box[3]]; crs.turned = true; } }
    const lonOf = turn ? (i) => (xy[i * 2] < 0 ? xy[i * 2] + 360 : xy[i * 2]) : (i) => xy[i * 2];
    const lat1 = box[1] + (box[3] - box[1]) / 6, lat2 = box[3] - (box[3] - box[1]) / 6, lon0 = (box[0] + box[2]) / 2 * D, lat0 = (box[1] + box[3]) / 2 * D;
    const T = (lat) => Math.tan(Math.PI / 4 + lat * D / 2);
    let n = Math.abs(lat2 - lat1) < 1e-9 ? Math.sin(lat1 * D) : Math.log(Math.cos(lat1 * D) / Math.cos(lat2 * D)) / Math.log(T(lat2) / T(lat1));
    if (Math.abs(n) < 0.02 || Math.max(Math.abs(box[1]), Math.abs(box[3])) > 88 || box[3] - box[1] > 100) {
      const k = Math.cos(lat0);                                                                                // near the equator or a huge span: plain degrees, narrowed for latitude
      for (let i = 0; i < P; i++) { flat[i * 2] = (lonOf(i) * D - lon0) * k * R_EARTH; flat[i * 2 + 1] = (xy[i * 2 + 1] * D - lat0) * R_EARTH; }
      crs.drawn = "plain";
    } else {
      const F = Math.cos(lat1 * D) * Math.pow(T(lat1), n) / n, rho0 = F / Math.pow(Math.tan(Math.PI / 4 + lat0 / 2), n);
      for (let i = 0; i < P; i++) { const rho = F / Math.pow(T(xy[i * 2 + 1]), n), th = n * (lonOf(i) * D - lon0); flat[i * 2] = rho * Math.sin(th) * R_EARTH; flat[i * 2 + 1] = (rho0 - rho * Math.cos(th)) * R_EARTH; }
      crs.drawn = "conic";
    }
  } else {
    const cx = (box[0] + box[2]) / 2, cy = (box[1] + box[3]) / 2, m = crs.metres || 1, sign = crs.south ? -1 : 1;       // a "south-orientated" grid counts west and south as positive
    for (let i = 0; i < P; i++) { flat[i * 2] = sign * (xy[i * 2] - cx) * m; flat[i * 2 + 1] = sign * (xy[i * 2 + 1] - cy) * m; }
    crs.drawn = "own";
  }
  for (let i = 0; i < flat.length; i++) if (!Number.isFinite(flat[i])) throw new Problem("map_far");
  const fb = bboxOf(flat, 0, P); wide = fb[2] - fb[0]; tall = fb[3] - fb[1];
  // each shape: its box, its area, and a point inside it for a ring or a label
  const F = store.F, fbox = new Float32Array(F * 4), area = new Float32Array(F), at = new Float32Array(F * 2);
  const ringIn = (a, b, x, y) => { let odd = false; for (let i = a, j = b - 1; i < b; j = i++) { const yi = flat[i * 2 + 1], yj = flat[j * 2 + 1]; if ((yi > y) !== (yj > y) && x < (flat[j * 2] - flat[i * 2]) * (y - yi) / (yj - yi) + flat[i * 2]) odd = !odd; } return odd; };
  for (let f = 0; f < F; f++) {
    const r0 = store.featRing[f], r1 = store.featRing[f + 1], sizes = [];
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, bestA = -1, best = -1;
    for (let r = r0; r < r1; r++) {
      const a = store.ringStart[r], b = store.ringStart[r + 1];
      let s = 0, rx0 = Infinity, ry0 = Infinity, rx1 = -Infinity, ry1 = -Infinity;
      for (let i = a, j = b - 1; i < b; j = i++) { const xi = flat[i * 2], yi = flat[i * 2 + 1], xj = flat[j * 2], yj = flat[j * 2 + 1]; s += xj * yi - xi * yj; if (xi < rx0) rx0 = xi; if (xi > rx1) rx1 = xi; if (yi < ry0) ry0 = yi; if (yi > ry1) ry1 = yi; }
      sizes.push([Math.abs(s) / 2, rx0, ry0, rx1, ry1]);
      if (rx0 < x0) x0 = rx0; if (rx1 > x1) x1 = rx1; if (ry0 < y0) y0 = ry0; if (ry1 > y1) y1 = ry1;
      if (Math.abs(s) > bestA) { bestA = Math.abs(s); best = r; }
    }
    // the ground the shape covers: a ring that lies inside an odd number of the shape's other rings is a hole and is taken away, whichever way round the file draws it
    let total = 0;
    for (let r = r0; r < r1; r++) {
      const me = sizes[r - r0], a = store.ringStart[r], x = flat[a * 2], y = flat[a * 2 + 1];
      let depth = 0;
      if (r1 - r0 > 1) for (let q = r0; q < r1; q++) { const o = sizes[q - r0]; if (q !== r && o[0] > me[0] && x >= o[1] && x <= o[3] && y >= o[2] && y <= o[4] && ringIn(store.ringStart[q], store.ringStart[q + 1], x, y)) depth++; }
      total += depth % 2 ? -me[0] : me[0];
    }
    fbox.set(r1 > r0 ? [x0, y0, x1, y1] : [NaN, NaN, NaN, NaN], f * 4);
    area[f] = Math.max(0, total);
    const c = best >= 0 ? pointInside(flat, store, f, best) : [NaN, NaN];
    at[f * 2] = c[0]; at[f * 2 + 1] = c[1];
  }
  if (meta.uneven) notes.push("uneven");
  if (meta.textAs) notes.push("text_unread");
  return Object.assign(store, meta, {crs, notes, P, box, flat, flatBox: fb, wide, tall, fbox, area, at, levels: null});
}
/* Is the point inside this shape? (Holes count as outside: rings are tested together, odd crossings = inside.) */
function inside(map, f, x, y) {
  const b = map.fbox;
  if (!(x >= b[f * 4] && x <= b[f * 4 + 2] && y >= b[f * 4 + 1] && y <= b[f * 4 + 3])) return false;
  const flat = map.flat;
  let odd = false;
  for (let r = map.featRing[f]; r < map.featRing[f + 1]; r++) {
    const a = map.ringStart[r], e = map.ringStart[r + 1];
    for (let i = a, j = e - 1; i < e; j = i++) { const yi = flat[i * 2 + 1], yj = flat[j * 2 + 1]; if ((yi > y) !== (yj > y) && x < (flat[j * 2] - flat[i * 2]) * (y - yi) / (yj - yi) + flat[i * 2]) odd = !odd; }
  }
  return odd;
}
/* A point that is inside the shape: the middle of its biggest ring if that is inside, else the middle of the widest stretch
   of the shape along a line through the ring's middle height. */
function pointInside(flat, store, f, ring) {
  const a = store.ringStart[ring], b = store.ringStart[ring + 1];
  let cx = 0, cy = 0, s = 0, y0 = Infinity, y1 = -Infinity;
  for (let i = a, j = b - 1; i < b; j = i++) { const xi = flat[i * 2], yi = flat[i * 2 + 1], xj = flat[j * 2], yj = flat[j * 2 + 1], w = xj * yi - xi * yj; s += w; cx += (xi + xj) * w; cy += (yi + yj) * w; if (yi < y0) y0 = yi; if (yi > y1) y1 = yi; }
  const within = (x, y) => { let odd = false; for (let r = store.featRing[f]; r < store.featRing[f + 1]; r++) { const p = store.ringStart[r], e = store.ringStart[r + 1]; for (let i = p, j = e - 1; i < e; j = i++) { const yi = flat[i * 2 + 1], yj = flat[j * 2 + 1]; if ((yi > y) !== (yj > y) && x < (flat[j * 2] - flat[i * 2]) * (y - yi) / (yj - yi) + flat[i * 2]) odd = !odd; } } return odd; };
  if (Math.abs(s) > 0) { const x = cx / (3 * s), y = cy / (3 * s); if (within(x, y)) return [x, y]; }
  let best = null;
  for (const frac of [0.5, 0.35, 0.65, 0.2, 0.8]) {
    const y = y0 + (y1 - y0) * frac, xs = [];
    for (let r = store.featRing[f]; r < store.featRing[f + 1]; r++) { const p = store.ringStart[r], e = store.ringStart[r + 1]; for (let i = p, j = e - 1; i < e; j = i++) { const yi = flat[i * 2 + 1], yj = flat[j * 2 + 1]; if ((yi > y) !== (yj > y)) xs.push((flat[j * 2] - flat[i * 2]) * (y - yi) / (yj - yi) + flat[i * 2]); } }
    xs.sort((p, q) => p - q);
    for (let i = 0; i + 1 < xs.length; i += 2) if (!best || xs[i + 1] - xs[i] > best[2]) best = [(xs[i] + xs[i + 1]) / 2, y, xs[i + 1] - xs[i]];
    if (best) break;
  }
  return best ? [best[0], best[1]] : [flat[a * 2], flat[a * 2 + 1]];
}

// ---------- thinner outlines for drawing the whole map at once
/* Snaps every point to a grid and drops points that land on the one before. Neighbours share their snapped points, so no gaps
   open between them. A shape too small for the grid is kept as one grid square: no shape is ever dropped. */
function thin(map, cell) {
  const flat = map.flat, out = new Float32Array(flat.length), ringStart = [0], featRing = [0];
  let n = 0, squares = 0;
  for (let f = 0; f < map.F; f++) {
    const before = ringStart.length;
    for (let r = map.featRing[f]; r < map.featRing[f + 1]; r++) {
      const a = map.ringStart[r], b = map.ringStart[r + 1], start = n;
      let px = NaN, py = NaN;
      for (let i = a; i < b; i++) { const x = Math.round(flat[i * 2] / cell) * cell, y = Math.round(flat[i * 2 + 1] / cell) * cell; if (x !== px || y !== py) { out[n++] = x; out[n++] = y; px = x; py = y; } }
      if (n - start >= 4 && out[start] === out[n - 2] && out[start + 1] === out[n - 1]) n -= 2;      // the closing point repeats the first
      if (n - start < 6) n = start; else ringStart.push(n / 2);
    }
    if (ringStart.length === before && map.featRing[f + 1] > map.featRing[f]) {                         // too small for this grid: one square, where the shape is
      const x = Math.floor(map.at[f * 2] / cell) * cell, y = Math.floor(map.at[f * 2 + 1] / cell) * cell;
      out.set([x, y, x + cell, y, x + cell, y + cell, x, y + cell], n); n += 8; ringStart.push(n / 2); squares++;
    }
    featRing.push(ringStart.length - 1);
  }
  return {cell, flat: out.slice(0, n), ringStart: Int32Array.from(ringStart), featRing: Int32Array.from(featRing), points: n / 2, squares};
}
/* Three thinner copies, made once. The drawing picks the coarsest one whose grid is finer than a screen pixel. */
function levels(map) {
  if (map.levels) return map.levels;
  const size = Math.max(map.wide, map.tall) || 1;
  map.levels = [thin(map, size / 1400), thin(map, size / 5600), thin(map, size / 22400), {cell: 0, flat: map.flat, ringStart: map.ringStart, featRing: map.featRing, points: map.P, squares: 0}];
  return map.levels;
}

// ---------- tying shapes to polls
/* A poll number in one plain form: capitals, pieces joined by "-", numbers without their leading zeros. "01-001" and "1 / 1" agree.
   Letters of every alphabet count, so two polls told apart by a place name written in Chinese or Greek stay two polls. */
const canon = (s) => (String(s == null ? "" : s).toUpperCase().match(/\p{L}+|\p{N}+/gu) || []).map((t) => (/^\d+$/.test(t) ? t.replace(/^0+(?=\d)/, "") : t)).join("-");
const firstWord = (s) => (String(s == null ? "" : s).trim().split(/[\s,;:|/]+/)[0]) || "";
const firstPiece = (s) => canon(firstWord(s));
/* The same number with nothing between its pieces and nothing taken off: "01-001-001", "01001 001" and "01001001" agree.
   Used only where the plain form ties fewer polls and this one does not make two different numbers look the same. */
const packed = (s) => (String(s == null ? "" : s).toUpperCase().match(/[\p{L}\p{N}]+/gu) || []).join("");
/* Fields that are not poll numbers, by their names: a record counter, or a measurement or a date. */
const COUNTER = /^(objectid|fid|gid|ogc_fid|oid|id|shape_?id|.*histid|rowid|index|(objectid|fid|oid|gid)_?\d+|orig_fid|target_fid|join_fid|join_count|recno|rec_?num)$/i;
const MEASURE = /^(area|shape_?(area|len|leng|length|le_\d+|ar_\d+)|st_?(area|length).*|perimeter|length|len|acres?|hectares?|sq_?(km|mi|m|ft).*|.*_(ha|km2?|sqkm|sqmi|sqm|acres|area|len|length)|x|y|lat|lon|long|latitude|longitude|x_?(min|max|cntr|coord)|y_?(min|max|cntr|coord)|[enz]_(min|max|cntr|avg|med)|elev.*|pop.*|.*date|created.*|edited.*|updated.*)$/i;
const unlikely = (f) => (COUNTER.test(f) ? "counter" : MEASURE.test(f) ? "measure" : "");
/* Up to two fields that name an area in words (a place, a hall, a district), for a person to check a match against. */
function nameFields(map) {
  if (map.names) return map.names;
  const out = [], step = Math.max(1, Math.floor(map.F / 300));
  for (const f of map.fields) {
    if (unlikely(f)) continue;
    let n = 0, worded = 0; const seen = new Set();
    for (let i = 0; i < map.F; i += step) { const v = map.props[i][f]; if (v == null || v === "") continue; n++; seen.add(v); if (/\p{L}{3}/u.test(v) && String(v).length <= 80) worded++; }
    if (n && worded >= n * 0.6 && seen.size > Math.min(n, 3) / 2) out.push(f);
  }
  map.names = out;
  return out;
}
/* spec: {fields: [name] or [name, name], side: "whole" | "first"}  ->  how the shapes and the polls line up under it.
   A record in the map file that has no outline cannot be drawn, so it holds no poll: its poll is "not on the map" like any other without an area. */
function join(map, units, spec, ballots) {
  const fields = spec.fields.filter((f) => f != null && f !== ""), cut = spec.side === "first" ? firstWord : (x) => x;
  const drawn = (f) => map.featRing[f + 1] > map.featRing[f];
  const tie = (form) => {
    const key = form === "packed" ? packed : canon, keyOfShape = form === "packed" ? (p) => packed(fields.map((f) => p[f]).join("")) : (p) => canon(fields.map((f) => p[f]).join("-"));
    const shapesBy = new Map(), blank = new Set(), pollKeys = new Set();
    for (let f = 0; f < map.F; f++) { const k = keyOfShape(map.props[f]); if (!k) continue; if (!drawn(f)) { blank.add(k); continue; } if (!shapesBy.has(k)) shapesBy.set(k, []); shapesBy.get(k).push(f); }
    const pollOf = new Int32Array(map.F).fill(-1), shapesOf = units.map(() => null), pollsBy = new Map();
    let matched = 0, on = 0, all = 0, shared = 0, noOutline = 0;
    units.forEach((x, u) => {
      const k = key(cut(x.id)), w = ballots ? ballots[u] || 0 : 0; all += w;
      if (k) pollKeys.add(k);
      if (!k || !shapesBy.has(k)) { if (k && blank.has(k)) noOutline++; return; }
      if (pollsBy.has(k)) { shared++; return; }                                    // a second poll with the same key: the shape stays with the first
      pollsBy.set(k, u); shapesOf[u] = shapesBy.get(k); for (const f of shapesOf[u]) pollOf[f] = u;
      matched++; on += w;
    });
    return {form, pollOf, shapesOf, matched, on, all, shared, noOutline, shapeKeys: shapesBy.size + blank.size, pollKeys: pollKeys.size};
  };
  let r = tie("dash");
  if (r.matched < units.length) { const q = tie("packed"); if (q.matched > r.matched && q.pollKeys >= r.pollKeys && q.shapeKeys >= r.shapeKeys) r = q; }
  const {pollOf, shapesOf} = r;
  const shapesLeft = []; let outlines = 0;            // a record with no outline is not an area anyone could look for on the map
  for (let f = 0; f < map.F; f++) { if (!drawn(f)) continue; outlines++; if (pollOf[f] < 0) shapesLeft.push(f); }
  const pollsLeft = [], tied = []; units.forEach((x, u) => { if (shapesOf[u]) tied.push(u); else pollsLeft.push(u); });
  // five examples from all through the results, each with what else the map file says about that area
  const names = nameFields(map).filter((f) => !fields.includes(f)).slice(0, 2), pairs = [];
  for (let k = 0; k < Math.min(5, tied.length); k++) {
    const u = tied[Math.min(tied.length - 1, Math.floor((k + 0.5) * tied.length / Math.min(5, tied.length)))], p = map.props[shapesOf[u][0]];
    pairs.push([units[u].id, fields.map((f) => p[f]).join(" + "), names.map((f) => p[f]).filter((v) => v != null && v !== "").join(" · "), u]);
  }
  const shapesMatched = outlines - shapesLeft.length, polls = units.length;
  const doubt = fields.length === 1 ? unlikely(fields[0]) : "";
  return {spec, form: r.form, pollOf, shapesOf, matched: r.matched, polls, shapes: outlines, shapesMatched, shapesLeft, pollsLeft, ballotsOn: r.on, ballotsAll: r.all, shared: r.shared, noOutline: r.noOutline, pairs, names,
    weak: r.matched > 0 && r.matched < polls * 0.5 && shapesMatched < outlines * 0.5,                       // few of the polls and few of the areas: probably not this vote's map, or not the right field
    doubt,                                                                                              // tied by a field that is a counter or a measurement by its name
    folded: spec.side === "first" && (r.shared > r.matched || shapesMatched > r.matched * 3)};           // "the first part" has put many polls, or many areas, under one number
}
/* Tries every field, and the likelier pairs of fields, and keeps the reading that ties the most polls to a shape. Between two
   readings that tie the same number, the one whose values are written exactly as the results file writes them wins ("0410"
   over a record counter that happens to say 410), then the one with fewer fields. A record counter or a measurement never
   wins while a plainer field ties at least half as many polls. A reading that ties next to nothing is no reading. */
function guessJoin(map, units, ballots) {
  const F = map.F, step = Math.max(1, Math.floor(F / 400)), sample = []; for (let i = 0; i < F && sample.length < 400; i += step) sample.push(map.props[i]);
  const usable = map.fields.filter((f) => { const vals = sample.map((p) => p[f]).filter((v) => v !== "" && v != null); return vals.length && !vals.every((v) => /^-?\d+\.\d{3,}$/.test(v)) && vals.some((v) => String(v).length <= 40); });
  if (!usable.length || !units.length) return null;
  const ids = units.map((x) => x.id);
  const sets = {dash: {whole: new Set(ids.map(canon)), first: new Set(ids.map(firstPiece))}, packed: {whole: new Set(ids.map(packed)), first: new Set(ids.map((x) => packed(firstWord(x))))}};
  const raw = {whole: new Set(ids.map((x) => String(x).trim().toUpperCase())), first: new Set(ids.map((x) => firstWord(x).toUpperCase()))};
  const packedOk = {whole: sets.packed.whole.size >= sets.dash.whole.size, first: sets.packed.first.size >= sets.dash.first.size};
  // a large file is first read in part (every nth area), to find the few readings worth trying on all of it
  const partStep = Math.max(1, Math.floor(F / 4000)), part = []; for (let i = 0; i < F; i += partStep) part.push(map.props[i]);
  const score = (fields, rows) => {
    const keys = new Set(), packs = new Set(), raws = new Set(), out = [];
    for (const p of rows) { keys.add(canon(fields.map((f) => p[f]).join("-"))); packs.add(packed(fields.map((f) => p[f]).join(""))); raws.add(fields.map((f) => String(p[f] == null ? "" : p[f]).trim().toUpperCase()).join("-")); }
    for (const side of ["whole", "first"]) {
      let hit = 0, exact = 0;
      for (const k of keys) if (k && sets.dash[side].has(k)) hit++;
      if (packedOk[side] && packs.size >= keys.size) { let h2 = 0; for (const k of packs) if (k && sets.packed[side].has(k)) h2++; if (h2 > hit) hit = h2; }
      for (const k of raws) if (k && raw[side].has(k)) exact++;
      const odd = fields.map(unlikely).find(Boolean) || "";
      if (hit > 0) out.push({hit, odd, s: hit + 0.3 * exact / Math.max(1, keys.size) - fields.length * 0.01 - (side === "first" ? 0.005 : 0) - (odd ? 0.2 : 0), spec: {fields, side}});
    }
    return out;
  };
  const lengthOf = (f) => { let n = 0, sum = 0; for (const p of sample) { const v = p[f]; if (v != null && v !== "") { n++; sum += String(v).length; } } return n ? sum / n : 99; };
  const forPairs = usable.filter((f) => !unlikely(f)).sort((a, b) => lengthOf(a) - lengthOf(b)).slice(0, 14);       // short, code-like fields are the ones that make a poll number together
  let cands = [];
  for (const f of usable) cands.push(...score([f], part));
  for (const a of forPairs) for (const b of forPairs) if (a !== b) cands.push(...score([a, b], part));
  if (partStep > 1) { cands.sort((p, q) => q.s - p.s); const plain = cands.filter((c) => !c.odd).slice(0, 4), top = cands.slice(0, 4), again = [...new Set([...top, ...plain])]; cands = again.flatMap((c) => score(c.spec.fields, map.props).filter((d) => d.spec.side === c.spec.side)); }
  if (!cands.length) return null;
  cands.sort((p, q) => q.s - p.s);
  let best = cands[0];
  if (best.odd) { const plain = cands.find((c) => !c.odd); if (plain && plain.hit >= best.hit / 2) best = plain; }
  const J = join(map, units, best.spec, ballots);
  return J.matched && !(J.matched < J.polls * 0.03 && J.shapesMatched < J.shapes * 0.03) ? J : null;
}

// ---------- opening a file
/* file: {name, bytes, kind} as the page's own file sniffing gives it.
   -> the layers in it: [{name, read()}]. A plain file has one. A zip may hold several; the page reads each and keeps the one that
   ties the most polls to a shape. read() gives the map, or throws a Problem with a kind the page has words for. */
function layers(file) {
  if (file.kind === "shapefile_parts") {
    // the parts of one shapefile, chosen together instead of zipped: the same reading
    const zip = new Map(file.parts.map((q) => [q.name, {name: q.name, read: () => q.bytes}]));
    return [...zip.keys()].filter((k) => /\.shp$/i.test(k)).map((k) => ({name: k, read: () => fromShapefileFiles(zip, file.name, k)}));
  }
  if (file.kind === "shapefile" || file.kind === "zip" || file.kind === "zip_geojson") {
    const zip = Xl.unzip(file.bytes), names = [...zip.keys()].filter((k) => !/(^|\/)(__MACOSX\/|\._)/.test(k)), out = [];
    for (const k of names.filter((k) => /\.shp$/i.test(k))) out.push({name: k.replace(/^.*\//, ""), read: () => fromShapefileZip(file.bytes, file.name, k)});
    for (const k of names.filter((k) => /\.(geo)?json$/i.test(k))) out.push({name: k.replace(/^.*\//, ""), read: () => Object.assign(fromGeoJSON(textOf(zip.get(k).read()), file.name), {layer: k.replace(/^.*\//, "")})});
    if (!out.length) throw new Problem("map_no_shp");
    if (out.length > MAX_LAYERS) { const kept = out.slice(0, MAX_LAYERS); kept.more = out.length - MAX_LAYERS; return kept; }       // the page says how many it did not look at
    return out;
  }
  if (file.kind === "geojson" || file.kind === "json") return [{name: file.name, read: () => fromGeoJSON(textOf(file.bytes), file.name)}];
  if (file.kind === "topojson") throw new Problem("topojson");
  throw new Problem("map_broken");
}
const open = (file) => layers(file)[0].read();
/* The size of the mapped area in words a person can check: "about 660 km wide and 1,220 km tall". */
const sizeOf = (map) => ({wideKm: map.wide / 1000, tallKm: map.tall / 1000});

const api = {open, layers, fromGeoJSON, fromShapefileZip, fromShapefileFiles, readShp, readDbf, readPrj, encodingOf, join, guessJoin, nameFields, unlikely, canon, firstPiece, packed, inside, thin, levels, sizeOf, Problem, MAX_AREAS, MAX_LAYERS};
if (typeof module !== "undefined" && module.exports) module.exports = api; else root.Geo = api;
})(typeof window !== "undefined" ? window : globalThis);
