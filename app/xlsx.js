/* Zip files with no outside code (inflate, RFC 1951), for zipped maps, and what kind a dropped file is, from its first bytes.
   Results are read only as the CSV of docs/INPUT.md (read.js); a workbook, a dBase table or a zip of results is turned away.
   Works in a browser (window.Xlsx) and in Node. */
(function (root) {
"use strict";

// ---------- inflate: the standard way zip files are packed
const LBASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const LEXT = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DBASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const DEXT = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
const ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
function table(lengths) {
  const count = new Uint16Array(16), symbol = new Uint16Array(lengths.length), offs = new Uint16Array(16);
  for (let i = 0; i < lengths.length; i++) count[lengths[i]]++;
  count[0] = 0;
  for (let i = 1; i < 16; i++) offs[i] = offs[i - 1] + count[i - 1];
  for (let s = 0; s < lengths.length; s++) if (lengths[s]) symbol[offs[lengths[s]]++] = s;
  return {count, symbol};
}
let FIXED = null;
function fixedTables() {
  if (FIXED) return FIXED;
  const l = new Uint8Array(288);
  for (let i = 0; i < 288; i++) l[i] = i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8;
  return (FIXED = [table(l), table(new Uint8Array(30).fill(5))]);
}
const MAX_UNPACKED = 400 * 1024 * 1024;       // no results file comes near this; a file that unpacks to more is refused
function inflate(src, sizeHint) {
  let pos = 0, buf = 0, cnt = 0, op = 0;
  let out = new Uint8Array(Math.min(sizeHint || Infinity, Math.max(1024, src.length * 8), MAX_UNPACKED));       // room is made as the bytes come, not on the zip's say-so
  const need = (n) => {
    if (op + n <= out.length) return;
    if (op + n > MAX_UNPACKED) throw Object.assign(new Error("This file unpacks to more than 400 MB."), {code: "too_big"});
    const b = new Uint8Array(Math.min(MAX_UNPACKED, Math.max(out.length * 2, op + n))); b.set(out); out = b;
  };
  const bits = (n) => {
    while (cnt < n) { if (pos >= src.length) throw new Error("The zip data ends early."); buf |= src[pos++] << cnt; cnt += 8; }
    const v = buf & ((1 << n) - 1); buf >>>= n; cnt -= n; return v;
  };
  const sym = (h) => {
    let code = 0, first = 0, index = 0;
    for (let len = 1; len <= 15; len++) {
      if (!cnt) { if (pos >= src.length) throw new Error("The zip data ends early."); buf = src[pos++]; cnt = 8; }
      code |= buf & 1; buf >>>= 1; cnt--;
      const c = h.count[len];
      if (code - c < first) return h.symbol[index + (code - first)];
      index += c; first += c; first <<= 1; code <<= 1;
    }
    throw new Error("The zip data is damaged.");
  };
  let last;
  do {
    last = bits(1);
    const type = bits(2);
    if (type === 0) {
      buf = 0; cnt = 0;
      const len = src[pos] | (src[pos + 1] << 8);
      pos += 4; need(len); out.set(src.subarray(pos, pos + len), op); op += len; pos += len;
    } else if (type === 1 || type === 2) {
      let lit, dist;
      if (type === 1) [lit, dist] = fixedTables();
      else {
        const nlen = bits(5) + 257, ndist = bits(5) + 1, ncode = bits(4) + 4, lens = new Uint8Array(19);
        for (let i = 0; i < ncode; i++) lens[ORDER[i]] = bits(3);
        const lh = table(lens), all = new Uint8Array(nlen + ndist);
        for (let i = 0; i < nlen + ndist;) {
          const s = sym(lh);
          if (s < 16) all[i++] = s;
          else { let rep, val = 0; if (s === 16) { if (!i) throw new Error("The zip data is damaged."); val = all[i - 1]; rep = 3 + bits(2); } else if (s === 17) rep = 3 + bits(3); else rep = 11 + bits(7); while (rep-- && i < nlen + ndist) all[i++] = val; }
        }
        lit = table(all.subarray(0, nlen)); dist = table(all.subarray(nlen));
      }
      for (;;) {
        const s = sym(lit);
        if (s < 256) { if (op >= out.length) need(1); out[op++] = s; }
        else if (s === 256) break;
        else {
          const k = s - 257;
          if (k >= 29) throw new Error("The zip data is damaged.");
          const len = LBASE[k] + bits(LEXT[k]), ds = sym(dist), d = DBASE[ds] + bits(DEXT[ds]);
          if (d > op) throw new Error("The zip data is damaged.");
          need(len);
          for (let i = 0; i < len; i++, op++) out[op] = out[op - d];
        }
      }
    } else throw new Error("The zip data is damaged.");
  } while (!last);
  return out.subarray(0, op);
}

// ---------- a zip file: its list of files, each unpacked when asked for
function unzip(bytes) {
  const b = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes), v = new DataView(b.buffer, b.byteOffset, b.byteLength);
  let e = b.length - 22;
  while (e >= 0 && v.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0) throw new Error("This is not a zip file, or it is damaged.");
  const n = v.getUint16(e + 10, true);
  let p = v.getUint32(e + 16, true);
  if (n === 0xffff || p === 0xffffffff) throw new Error("This zip file is too large for this page (it uses the zip64 format).");
  const files = new Map(), dec = new TextDecoder("utf-8"), counted = new Set();
  let unpacked = 0;
  const within = (name, bytes) => { if (!counted.has(name)) { counted.add(name); unpacked += bytes.length; if (unpacked > MAX_UNPACKED) throw Object.assign(new Error("This file unpacks to more than 400 MB."), {code: "too_big"}); } return bytes; };
  for (let i = 0; i < n; i++) {
    if (v.getUint32(p, true) !== 0x02014b50) throw new Error("This zip file is damaged.");
    const method = v.getUint16(p + 10, true), csize = v.getUint32(p + 20, true), usize = v.getUint32(p + 24, true), nl = v.getUint16(p + 28, true), xl = v.getUint16(p + 30, true), cl = v.getUint16(p + 32, true), local = v.getUint32(p + 42, true);
    const name = dec.decode(b.subarray(p + 46, p + 46 + nl));
    files.set(name, {name, size: usize, read() {
      const start = local + 30 + v.getUint16(local + 26, true) + v.getUint16(local + 28, true), data = b.subarray(start, start + csize);
      if (method === 0) return within(name, data);
      if (method === 8) return within(name, inflate(data, usize || undefined));
      throw new Error("This zip file is packed in a way this page cannot open.");
    }});
    p += 46 + nl + xl + cl;
  }
  return files;
}

// ---------- the workbook
const ENT = {lt: "<", gt: ">", amp: "&", quot: '"', apos: "'"};
const unescape = (s) => (s.indexOf("&") < 0 && s.indexOf("_x") < 0 ? s : s.replace(/&(#x[0-9a-fA-F]+|#\d+|\w+);/g, (m, k) => (k[0] === "#" ? String.fromCodePoint(k[1] === "x" ? parseInt(k.slice(2), 16) : parseInt(k.slice(1), 10)) : ENT[k] != null ? ENT[k] : m))
  .replace(/_x([0-9A-Fa-f]{4})_/g, (m, h) => { const c = parseInt(h, 16); return c === 13 ? "" : String.fromCharCode(c); }));
const attr = (tag, name) => { const m = tag.match(new RegExp("(?:^|\\s)" + name + "\\s*=\\s*(?:\"([^\"]*)\"|'([^']*)')")); return m ? unescape(m[1] != null ? m[1] : m[2]) : null; };
/* Some programs write every tag with a prefix (<x:row>, <ss:c>). The prefix is dropped, so the same reading serves. */
// ---------- what a dropped file is, from its first bytes
function kind(bytes, name) {
  const b = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const head = String.fromCharCode(...b.subarray(0, 16));
  if (b[0] === 0x50 && b[1] === 0x4b) {
    let names;
    try { names = [...unzip(b).keys()]; } catch (e) { return /zip64/.test(e.message) ? "zip64" : "bad_zip"; }
    if (names.includes("xl/workbook.xml")) return "xlsx";
    if (names.some((n) => /\.gdb\//i.test(n))) return "geodatabase";
    if (names.some((n) => /\.shp$/i.test(n))) return "shapefile";
    if (names.includes("content.xml")) return "ods";
    if (names.some((n) => /\.(geojson|json)$/i.test(n))) return "zip_geojson";
    if (names.some((n) => /\.zip$/i.test(n))) return "zip_in_zip";
    return "zip";
  }
  if (b[0] === 0xd0 && b[1] === 0xcf && b[2] === 0x11 && b[3] === 0xe0) return "xls";
  if (/\.dbf$/i.test(name || "") && b.length > 32 && [0x02, 0x03, 0x30, 0x31, 0x43, 0x63, 0x83, 0x8b, 0xcb, 0xf5].includes(b[0])) return "dbf";
  if (head.startsWith("SQLite format 3")) return "geopackage";
  if (head.startsWith("%PDF")) return "pdf";
  if (b[0] === 0 && b[1] === 0 && b[2] === 0x27 && b[3] === 0x0a) return "shp_alone";
  let i = 0;
  if (b[0] === 0xef && b[1] === 0xbb && b[2] === 0xbf) i = 3;
  while (i < b.length && (b[i] === 32 || b[i] === 9 || b[i] === 10 || b[i] === 13)) i++;
  if (b[i] === 0x7b) {
    const start = new TextDecoder("utf-8").decode(b.subarray(i, Math.min(b.length, i + 4000)));
    if (/"snifftest_layout"/.test(start)) return "layout";
    if (/"(FeatureCollection|Feature|features|GeometryCollection|Topology)"/.test(start)) return /"Topology"/.test(start) ? "topojson" : "geojson";
    return "json";
  }
  if (/^snifftest_review\b/.test(new TextDecoder("utf-8").decode(b.subarray(i, i + 40)))) return "review";
  if (/\.(kml|kmz|gml)$/i.test(name || "") || /^\s*<\?xml|^\s*<kml/.test(head)) return "xml";
  return "text";
}

const api = {inflate, unzip, kind, MAX_UNPACKED};
if (typeof module !== "undefined" && module.exports) module.exports = api; else root.Xlsx = api;
})(typeof window !== "undefined" ? window : globalThis);
