// Made-up map files for the tests: a shapefile's parts built by hand, and a zip to put them in.
"use strict";
const zlib = require("zlib");
/* rings: [[[x, y], ...], ...] for each shape -> the bytes of a .shp file of polygons */
function shpOf(shapes) {
  const recs = shapes.map((rings) => {
    const pts = rings.flat(), b = Buffer.alloc(44 + rings.length * 4 + pts.length * 16);
    b.writeInt32LE(5, 0);
    b.writeInt32LE(rings.length, 36); b.writeInt32LE(pts.length, 40);
    let at = 0; rings.forEach((r, i) => { b.writeInt32LE(at, 44 + i * 4); at += r.length; });
    pts.forEach((p, i) => { b.writeDoubleLE(p[0], 44 + rings.length * 4 + i * 16); b.writeDoubleLE(p[1], 44 + rings.length * 4 + i * 16 + 8); });
    return b;
  });
  const head = Buffer.alloc(100); head.writeInt32BE(9994, 0); head.writeInt32LE(1000, 28); head.writeInt32LE(5, 32);
  const parts = [head];
  recs.forEach((r, i) => { const h = Buffer.alloc(8); h.writeInt32BE(i + 1, 0); h.writeInt32BE(r.length / 2, 4); parts.push(h, r); });
  const all = Buffer.concat(parts); all.writeInt32BE(all.length / 2, 24);
  return all;
}
/* fields: [[name, length]], rows: [[text, ...]] -> the bytes of a .dbf table */
function dbfOf(fields, rows) {
  const headLen = 32 + fields.length * 32 + 1, recLen = 1 + fields.reduce((s, f) => s + f[1], 0), b = Buffer.alloc(headLen + rows.length * recLen, 0x20);
  b.fill(0, 0, headLen); b[0] = 3; b.writeUInt32LE(rows.length, 4); b.writeUInt16LE(headLen, 8); b.writeUInt16LE(recLen, 10);
  fields.forEach((f, i) => { b.write(f[0], 32 + i * 32, "latin1"); b[32 + i * 32 + 11] = (f[2] || "C").charCodeAt(0); b[32 + i * 32 + 16] = f[1]; });
  b[headLen - 1] = 0x0d;
  rows.forEach((row, r) => { let p = headLen + r * recLen + 1; row.forEach((v, i) => { b.write(String(v), p, "latin1"); p += fields[i][1]; }); });
  return b;
}
/* {name: bytes} -> a zip file, each part deflated */
function zipOf(files) {
  const locals = [], central = []; let at = 0;
  for (const [name, raw] of Object.entries(files)) {
    const data = zlib.deflateRawSync(raw), n = Buffer.from(name, "utf8"), h = Buffer.alloc(30), c = Buffer.alloc(46), crc = zlib.crc32(raw);
    h.writeUInt32LE(0x04034b50, 0); h.writeUInt16LE(20, 4); h.writeUInt16LE(8, 8); h.writeUInt32LE(crc, 14); h.writeUInt32LE(data.length, 18); h.writeUInt32LE(raw.length, 22); h.writeUInt16LE(n.length, 26);
    c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(20, 4); c.writeUInt16LE(20, 6); c.writeUInt16LE(8, 10); c.writeUInt32LE(crc, 16); c.writeUInt32LE(data.length, 20); c.writeUInt32LE(raw.length, 24); c.writeUInt16LE(n.length, 28); c.writeUInt32LE(at, 42);
    locals.push(h, n, data); central.push(c, n); at += 30 + n.length + data.length;
  }
  const cd = Buffer.concat(central), end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(central.length / 2, 8); end.writeUInt16LE(central.length / 2, 10); end.writeUInt32LE(cd.length, 12); end.writeUInt32LE(at, 16);
  return Buffer.concat([...locals, cd, end]);
}
module.exports = {shpOf, dbfOf, zipOf};
