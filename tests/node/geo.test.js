// Map files: the page's own shapefile and GeoJSON reader, the flat picture it draws from, and tying areas to polls.
// The first tests build tiny map files by hand. The last ones use the real boundary files, which are not part of this repository
// (each sample's results as the CSV of docs/INPUT.md, *.spec.csv, made once from the office's own file), and check the page's reading against two outside libraries (shpjs and proj4) that the page itself does not use.
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), path = require("path"), zlib = require("zlib");
const {ROOT, SAMPLES, Xlsx, Words, load} = require("./helpers.js");
const Geo = require(path.join(ROOT, "app/geo.js"));

const kindOf = (fn) => { try { fn(); } catch (e) { return e instanceof Geo.Problem ? e.kind : "threw " + e.message; } return "read"; };
const {shpOf, dbfOf, zipOf} = require("./shapefile.js");       // made-up shapefiles, built by hand
const sq = (x, y, s) => [[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]];
const PRJ = 'PROJCS["NAD_1983_10TM_AEP_Forest",GEOGCS["GCS_North_American_1983",DATUM["D_North_American_1983",SPHEROID["GRS_1980",6378137.0,298.257222101]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],PARAMETER["Central_Meridian",-115.0],UNIT["Meter",1.0]]';
// three areas side by side, 1 km squares; the middle one has a 200 m hole in it
const SHAPES = [[sq(500000, 5900000, 1000)], [sq(501000, 5900000, 1000), sq(501400, 5900400, 200).reverse()], [sq(502000, 5900000, 1000)]];
const TABLE = dbfOf([["OBJECTID", 6], ["ED_NUM", 4], ["VA_NUMBER", 5], ["NAME", 20]], [[1, "01", "001", "North"], [2, "01", "002", "Café Middle"], [3, "02", "001", "South"]]);
const mapZip = (extra) => zipOf(Object.assign({"areas/Areas.shp": shpOf(SHAPES), "areas/Areas.dbf": TABLE, "areas/Areas.prj": Buffer.from(PRJ)}, extra || {}));
const fileOf = (bytes, name) => ({name, bytes, kind: Xlsx.kind(bytes, name)});

test("a zipped shapefile: its shapes, the hole in one of them, its table and what its coordinates are", () => {
  const file = fileOf(mapZip(), "areas.zip");
  assert.equal(file.kind, "shapefile");
  const map = Geo.open(file);
  assert.equal(map.F, 3);
  assert.deepEqual(map.fields, ["OBJECTID", "ED_NUM", "VA_NUMBER", "NAME"]);
  assert.deepEqual({...map.props[1]}, {OBJECTID: "2", ED_NUM: "01", VA_NUMBER: "002", NAME: "Café Middle"});
  assert.deepEqual([map.crs.kind, map.crs.name, map.crs.unit, map.crs.drawn], ["projected", "NAD 1983 10TM AEP Forest", "Meter", "own"]);
  assert.equal(Math.round(map.wide), 3000); assert.equal(Math.round(map.tall), 1000);
  assert.equal(Math.round(map.area[0]), 1e6);
  assert.equal(Math.round(map.area[1]), 1e6 - 200 * 200, "the hole is taken off the area");
  const at = (x, y) => [x - 501500, y - 5900500];                       // the flat picture is measured from the middle of the file
  assert.equal(Geo.inside(map, 1, ...at(501100, 5900100)), true);
  assert.equal(Geo.inside(map, 1, ...at(501500, 5900500)), false, "a point in the hole is not in the shape");
  assert.equal(Geo.inside(map, 0, ...at(501100, 5900100)), false);
  for (let f = 0; f < map.F; f++) assert.ok(Geo.inside(map, f, map.at[f * 2], map.at[f * 2 + 1]), "the point a ring is drawn at is inside its shape");
});

test("map files the page cannot use each say why", () => {
  assert.equal(kindOf(() => Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.prj": Buffer.from(PRJ)}), "a.zip"))), "map_no_dbf");
  const points = shpOf(SHAPES); points.writeInt32LE(1, 32);
  assert.equal(kindOf(() => Geo.open(fileOf(zipOf({"a.shp": points, "a.dbf": TABLE}), "a.zip"))), "map_points");
  const lines = shpOf(SHAPES); lines.writeInt32LE(3, 32);
  assert.equal(kindOf(() => Geo.open(fileOf(zipOf({"a.shp": lines, "a.dbf": TABLE}), "a.zip"))), "map_lines");
  assert.equal(kindOf(() => Geo.fromGeoJSON('{"type":"FeatureCollection","features":[{"type":"Feature","properties":{"a":1},"geometry":{"type":"Point","coordinates":[1,2]}}]}', "p.geojson")), "map_points");
  assert.equal(kindOf(() => Geo.fromGeoJSON('{"type":"FeatureCollection","features":[]}', "e.geojson")), "map_empty");
  assert.equal(kindOf(() => Geo.fromGeoJSON('{"type":"Topology","objects":{}}', "t.json")), "topojson");
  assert.equal(kindOf(() => Geo.fromGeoJSON("{not json", "x.geojson")), "map_broken");
  const cut = shpOf(SHAPES).subarray(0, 60);
  assert.equal(kindOf(() => Geo.open(fileOf(zipOf({"a.shp": cut, "a.dbf": TABLE}), "a.zip"))), "map_broken");
});

test("a shapefile that does not say what its coordinates are: the page says it is guessing", () => {
  const map = Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": TABLE}), "a.zip"));
  assert.equal(map.crs.guessed, true);
  assert.equal(map.crs.kind, "projected");
  const ll = Geo.open(fileOf(zipOf({"a.shp": shpOf([[sq(-114, 51, 1)], [sq(-113, 51, 1)]]), "a.dbf": dbfOf([["ID", 3]], [["1"], ["2"]])}), "a.zip"));
  assert.equal(ll.crs.guessed, true);
  assert.equal(ll.crs.kind, "geographic", "numbers that fit longitude and latitude are drawn as longitude and latitude");
});

test("GeoJSON in longitude and latitude: polygons in several pieces, and distances that come out right", () => {
  const gj = {type: "FeatureCollection", features: [
    {type: "Feature", properties: {GDENR: 1, name: "A", nested: {x: 1}}, geometry: {type: "Polygon", coordinates: [sq(8, 46, 1)]}},
    {type: "Feature", id: 77, properties: {GDENR: 2, name: null}, geometry: {type: "MultiPolygon", coordinates: [[sq(9, 46, 0.4)], [sq(9.5, 46.5, 0.4)]]}},
    {type: "Feature", properties: {GDENR: 3}, geometry: null}]};
  const map = Geo.fromGeoJSON(JSON.stringify(gj), "x.geojson");
  assert.equal(map.F, 3);
  assert.equal(map.featRing[2] - map.featRing[1], 2, "two pieces, one area");
  assert.equal(map.empty, 1, "an area with no shape is kept, so it can be listed");
  assert.deepEqual({...map.props[1]}, {GDENR: "2", name: "", id: "77"});
  assert.ok(!("nested" in map.props[0]));
  assert.equal(map.crs.kind, "geographic");
  assert.ok(Math.abs(map.tall / 1000 - 111.2) < 1.5, `one degree of latitude is about 111 km: ${map.tall / 1000}`);
  assert.ok(Math.abs(map.wide / 1000 - 1.9 * 111.2 * Math.cos(46.5 * Math.PI / 180)) < 4, `1.9 degrees of longitude at this latitude: ${map.wide / 1000}`);
});

test("poll numbers are compared in one plain form", () => {
  assert.equal(Geo.canon("01-001"), "1-1");
  assert.equal(Geo.canon(" 1 / 1 "), "1-1");
  assert.equal(Geo.canon("0410"), "410");
  assert.equal(Geo.canon("12a"), "12-A");
  assert.equal(Geo.canon("000"), "0");
  assert.equal(Geo.canon(null), "");
  assert.equal(Geo.firstPiece("0054 BEARDSLEY"), "54");
});

test("tying areas to polls: the page finds the fields, counts what did not match, and says how many ballots are on the map", () => {
  const map = Geo.open(fileOf(mapZip(), "areas.zip"));
  const units = [{id: "01-001"}, {id: "01-002"}, {id: "02-001"}, {id: "01-900"}, {id: "02-901"}], ballots = [100, 200, 300, 150, 250];
  const j = Geo.guessJoin(map, units, ballots);
  assert.deepEqual(j.spec, {fields: ["ED_NUM", "VA_NUMBER"], side: "whole"});
  assert.equal(j.matched, 3); assert.equal(j.shapesMatched, 3);
  assert.deepEqual(j.pollsLeft, [3, 4]);
  assert.deepEqual([j.ballotsOn, j.ballotsAll], [600, 1000]);
  assert.deepEqual([...j.pollOf], [0, 1, 2]);
  assert.deepEqual(j.pairs[0], ["01-001", "01 + 001", "North", 0], "an example: the poll, the matched value, and what else the map file calls that area");
  // one field, polls numbered 1 to 3: a record counter would match as well as the real number, and must not win
  const plain = Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": dbfOf([["OBJECTID", 6], ["PRECINCT", 6]], [[3, "0001"], [1, "0002"], [2, "0003"]])}), "a.zip"));
  const k = Geo.guessJoin(plain, [{id: "0001 NORTH"}, {id: "0002 MIDDLE"}, {id: "0003 SOUTH"}], null);
  assert.deepEqual(k.spec, {fields: ["PRECINCT"], side: "first"});
  assert.equal(k.matched, 3);
  // the user's own choice is taken as given, and an area can be left without a poll
  const own = Geo.join(map, units.slice(0, 2), {fields: ["ED_NUM", "VA_NUMBER"], side: "whole"}, null);
  assert.deepEqual(own.shapesLeft, [2]);
  assert.equal(Geo.guessJoin(map, [{id: "X1"}, {id: "X2"}], null), null, "nothing matches: the page says so and does not pick a field");
  // two polls with the same number: the area stays with the first
  assert.equal(Geo.join(map, [{id: "01-001"}, {id: "1-1"}], {fields: ["ED_NUM", "VA_NUMBER"], side: "whole"}, null).shared, 1);
});

test("thinner outlines for drawing: no area is ever dropped, and a tiny one becomes a square where it stands", () => {
  const shapes = [[sq(0, 0, 100000)], [sq(100000, 0, 100000)], [sq(40000, 150000, 3)]];        // the third is 3 m across in a 200 km map
  const map = Geo.open(fileOf(zipOf({"a.shp": shpOf(shapes), "a.dbf": dbfOf([["ID", 3]], [["1"], ["2"], ["3"]]), "a.prj": Buffer.from(PRJ)}), "a.zip"));
  const L = Geo.levels(map);
  assert.equal(L.length, 4);
  assert.equal(L[3].points, map.P, "the last level is the file as it is");
  for (const level of L) {
    assert.equal(level.featRing.length, map.F + 1);
    for (let f = 0; f < map.F; f++) assert.ok(level.featRing[f + 1] > level.featRing[f], "every area still has an outline");
  }
  assert.equal(L[0].squares, 1);
  const r = L[0].ringStart[L[0].featRing[2]], x = L[0].flat[r * 2], y = L[0].flat[r * 2 + 1];
  assert.ok(Math.abs(x - map.at[4]) <= L[0].cell && Math.abs(y - map.at[5]) <= L[0].cell, "the square is where the area is");
});

test("a zip with several layers: each can be read by name", () => {
  const gj = (id) => Buffer.from(JSON.stringify({type: "FeatureCollection", features: [{type: "Feature", properties: {K: id}, geometry: {type: "Polygon", coordinates: [sq(8, 46, 1)]}}]}));
  const file = fileOf(zipOf({"cantons.geojson": gj("c"), "communes.geojson": gj("m"), "__MACOSX/._communes.geojson": Buffer.from("junk")}), "layers.zip");
  assert.equal(file.kind, "zip_geojson");
  const list = Geo.layers(file);
  assert.deepEqual(list.map((l) => l.name), ["cantons.geojson", "communes.geojson"]);
  assert.equal(list[1].read().props[0].K, "m");
});

// ---------- what a hard look at the map reading turned up
const gjFile = (features, more) => { const bytes = Buffer.from(JSON.stringify(Object.assign({type: "FeatureCollection", features}, more || {}))); return fileOf(bytes, "areas.geojson"); };
const area = (props, x, y, s) => ({type: "Feature", properties: props, geometry: {type: "Polygon", coordinates: [sq(x, y, s || 1)]}});
const shapesIn = (n) => Array.from({length: n}, (_, i) => [sq(500000 + i * 1000, 5900000, 1000)]);

test("a poll number a program wrote with decimals (38.00000000000) is that number; a long one and a true fraction are left alone", () => {
  const dbf = dbfOf([["PRECINCT", 19, "N"], ["LONG", 19, "N"], ["SHARE", 8, "N"]], [["1.00000000000", "123456789012345678", "0.500"], ["2.0", "7", "1.5"], ["3.0e+000", "8", "2.25"]]);
  const map = Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": dbf}), "a.zip"));
  assert.deepEqual(map.props.map((p) => p.PRECINCT), ["1", "2", "3"]);
  assert.equal(map.props[0].LONG, "123456789012345678"); assert.equal(map.props[1].SHARE, "1.5");
  const j = Geo.guessJoin(map, [{id: "1"}, {id: "2"}, {id: "3"}], null);
  assert.deepEqual(j.spec, {fields: ["PRECINCT"], side: "whole"}); assert.equal(j.matched, 3);
});

test("poll numbers told apart by words in any alphabet stay apart, and a number run together matches the same number in pieces", () => {
  assert.notEqual(Geo.canon("臺北市|北投區|0001"), Geo.canon("新北市|石門區|0001"));
  assert.equal(Geo.canon("Zürich 04"), "ZÜRICH-4"); assert.equal(Geo.canon("Αθήνα-7"), "ΑΘΉΝΑ-7");
  assert.equal(Geo.packed("01-001-001"), "01001001");
  const dbf = dbfOf([["OEVK", 6], ["SZK", 4]], [["01001", "001"], ["01001", "002"], ["01002", "001"]]);
  const map = Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": dbf}), "a.zip")), units = [{id: "01001001"}, {id: "01001002"}, {id: "01002001"}];
  const j = Geo.guessJoin(map, units, null);
  assert.deepEqual(j.spec.fields, ["OEVK", "SZK"]); assert.equal(j.matched, 3); assert.equal(j.form, "packed");
  assert.equal(Geo.join(map, units, {fields: ["OEVK", "SZK"], side: "whole"}, null).matched, 3, "and by the user's own choice of fields");
  // run together only where that cannot make two numbers one: 1-11 and 11-1 would both be 111
  const loose = Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": dbfOf([["A", 4], ["B", 4]], [["1", "11"], ["11", "1"], ["2", "2"]])}), "a.zip"));
  assert.equal(Geo.join(loose, [{id: "111"}, {id: "22"}], {fields: ["A", "B"], side: "whole"}, null).matched, 0);
});

test("a record counter or a measurement is not taken for the poll number while a plainer field does nearly as well, and is called out when it is all there is", () => {
  // five precincts numbered 1 to 5; the map lacks precinct 4 and has a lake; the counter runs 1 to 5 and so ties one more poll than the true field
  const units = [1, 2, 3, 4, 5].map((n) => ({id: String(n)}));
  const a = Geo.open(fileOf(zipOf({"a.shp": shpOf(shapesIn(5)), "a.dbf": dbfOf([["OBJECTID", 6], ["PRECINCT", 6]], [[1, "3"], [2, "1"], [3, "5"], [4, ""], [5, "2"]])}), "a.zip"));
  assert.deepEqual(Geo.guessJoin(a, units, null).spec, {fields: ["PRECINCT"], side: "whole"});
  // a counter under another name, listed first, tying just as many
  const b = Geo.open(fileOf(zipOf({"a.shp": shpOf(shapesIn(5)), "a.dbf": dbfOf([["OBJECTID_1", 10], ["PRECINCT", 6]], [[1, "3"], [2, "1"], [3, "5"], [4, "4"], [5, "2"]])}), "a.zip"));
  const jb = Geo.guessJoin(b, units, null);
  assert.deepEqual(jb.spec, {fields: ["PRECINCT"], side: "whole"}); assert.equal(jb.doubt, "");
  // only a measurement matches: it is used, and the page is told to say so
  const c = Geo.open(fileOf(zipOf({"a.shp": shpOf(shapesIn(5)), "a.dbf": dbfOf([["AREA_HA", 8], ["NAME", 12]], [["3", "Alder"], ["1", "Birch"], ["5", "Cedar"], ["4", "Dogwood"], ["2", "Elm"]])}), "a.zip"));
  const jc = Geo.guessJoin(c, units, null);
  assert.deepEqual(jc.spec.fields, ["AREA_HA"]); assert.equal(jc.doubt, "measure");
  assert.equal(Geo.join(a, units, {fields: ["OBJECTID"], side: "whole"}, null).doubt, "counter");
  // the examples carry the map file's own name for the area, so a wrong match can be seen
  assert.deepEqual(jc.pairs.map((r) => r[2]), ["Birch", "Elm", "Alder", "Dogwood", "Cedar"]);
});

test("the poll number is found wherever it is in the table, and a map that ties next to nothing is not called a match", () => {
  const junk = Array.from({length: 24}, (_, i) => ["TXT" + i, 6]), n = 60;
  const rows = Array.from({length: n}, (_, r) => [...junk.map((_, i) => "q" + ((r * 7 + i) % 9)), "P" + String(r + 1).padStart(3, "0")]);
  const map = Geo.open(fileOf(zipOf({"a.shp": shpOf(shapesIn(n)), "a.dbf": dbfOf([...junk, ["POLL", 6]], rows)}), "a.zip"));
  const units = Array.from({length: 100}, (_, i) => ({id: "P" + String(i + 1).padStart(3, "0")}));
  const j = Geo.guessJoin(map, units, null);
  assert.deepEqual(j.spec, {fields: ["POLL"], side: "whole"}); assert.equal(j.matched, 60); assert.equal(j.weak, false);
  // a quarter of the polls and a third of the areas: used, but marked as probably not this vote's map
  const part = Geo.guessJoin(map, [...units.slice(0, 20), ...Array.from({length: 60}, (_, i) => ({id: "Z" + i}))], null);
  assert.equal(part.matched, 20); assert.equal(part.weak, true);
  // one poll in 100 and one area in 60: no reading at all
  assert.equal(Geo.guessJoin(map, [units[0], ...Array.from({length: 99}, (_, i) => ({id: "Z" + i}))], null), null);
  // a map of one county with the whole country's results ties few polls but all its areas: that is a match
  const county = Geo.guessJoin(map, [...units.slice(0, 60), ...Array.from({length: 5000}, (_, i) => ({id: "Z" + i}))], null);
  assert.equal(county.matched, 60); assert.equal(county.weak, false);
});

test("a record with no outline holds no poll: its poll is counted as not on the map", () => {
  const shp = shpOf(SHAPES), cutAt = 100 + 8 + (44 + 4 + 5 * 16);                 // make the second record a "null shape"
  const second = shp.readInt32BE(cutAt + 4) * 2; shp.writeInt32LE(0, cutAt + 8);
  assert.ok(second > 0);
  const map = Geo.open(fileOf(zipOf({"a.shp": shp, "a.dbf": TABLE}), "a.zip"));
  assert.equal(map.F, 3); assert.equal(map.empty, 1);
  const j = Geo.join(map, [{id: "01-001"}, {id: "01-002"}, {id: "02-001"}], {fields: ["ED_NUM", "VA_NUMBER"], side: "whole"}, [10, 20, 30]);
  assert.equal(j.matched, 2); assert.deepEqual(j.pollsLeft, [1]); assert.equal(j.noOutline, 1); assert.deepEqual([j.ballotsOn, j.ballotsAll], [40, 60]);
  assert.equal(j.shapesOf[1], null);
});

test("outlines and table that do not line up, parts out of order, an empty table: noticed or refused, never read without a word", () => {
  const four = dbfOf([["ID", 3]], [["1"], ["2"], ["3"], ["4"]]);
  const uneven = Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": four}), "a.zip"));
  assert.ok(uneven.notes.includes("uneven")); assert.deepEqual(uneven.uneven, {shapes: 3, rows: 4});
  const short = shpOf(SHAPES).subarray(0, 300);
  assert.ok(Geo.open(fileOf(zipOf({"a.shp": short, "a.dbf": TABLE}), "a.zip")).notes.includes("uneven"), "a shapefile cut short");
  assert.ok(!Geo.open(fileOf(mapZip(), "areas.zip")).notes.includes("uneven"));
  const bad = shpOf(SHAPES); bad.writeInt32LE(7, 100 + 8 + 44);                    // the first shape's only part starts at point 7 of 5
  assert.equal(kindOf(() => Geo.open(fileOf(zipOf({"a.shp": bad, "a.dbf": TABLE}), "a.zip"))), "map_broken");
  const zero = Buffer.from(TABLE); zero.writeUInt16LE(0, 10); zero.writeUInt32LE(4e9 > 0xffffffff ? 0xffffffff : 4e9, 4);
  assert.equal(kindOf(() => Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": zero}), "a.zip"))), "map_broken", "a table whose rows have no length");
  assert.equal(kindOf(() => Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": Buffer.alloc(10)}), "a.zip"))), "map_broken", "a table of ten bytes");
  const many = Buffer.alloc(33 + 1 + 1200001, 0x20); many[0] = 3; many.writeUInt32LE(1200001, 4); many.writeUInt16LE(34, 8); many.writeUInt16LE(1, 10); many[33] = 0x0d;
  assert.equal(kindOf(() => Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": many}), "a.zip"))), "map_too_many");
});

test("GeoJSON that is not what it seems: a missing coordinate, a number off the Earth, Esri's own JSON, odd field names", () => {
  const nul = area({POLL: "1"}, 8, 46); nul.geometry.coordinates[0][2] = [null, 47];
  assert.equal(kindOf(() => Geo.open(gjFile([nul]))), "map_broken");
  // a coordinate written as text is still that number (some converters write them so); words where a number should be are not
  const texts = area({POLL: "1"}, 8, 46); texts.geometry.coordinates[0] = texts.geometry.coordinates[0].map((q) => q.map(String));
  assert.deepEqual([...Geo.open(gjFile([texts])).box], [8, 46, 9, 47]);
  const words = area({POLL: "1"}, 8, 46); words.geometry.coordinates[0][1] = ["nine", ""];
  assert.equal(kindOf(() => Geo.open(gjFile([words]))), "map_broken");
  // a file made to exhaust the page is turned away by counting, before it is unpacked into records
  assert.equal(kindOf(() => Geo.open({name: "bomb.geojson", bytes: Buffer.alloc(21e6, "{"), kind: "geojson"})), "map_too_many");
  // a file that says web Mercator but holds degrees is drawn as it is, with the page's note that the numbers are small
  const said = Geo.open({name: "said.geojson", kind: "geojson", bytes: Buffer.from(JSON.stringify({type: "FeatureCollection", crs: {type: "name", properties: {name: "urn:ogc:def:crs:EPSG::3857"}}, features: [area({POLL: "1"}, -114, 51)]}))});
  assert.ok(!said.crs.unwound && said.notes.includes("small_numbers"));
  const far = area({POLL: "1"}, 8, 46); far.geometry.coordinates[0][2] = [1e300, 47];
  assert.equal(kindOf(() => Geo.open(gjFile([far]))), "map_far");
  const esri = Buffer.from(JSON.stringify({geometryType: "esriGeometryPolygon", spatialReference: {wkid: 4326}, features: [{attributes: {POLL: 1}, geometry: {rings: [sq(8, 46, 1)]}}]}));
  assert.equal(kindOf(() => Geo.open({name: "layer.json", bytes: esri, kind: "json"})), "esri_json");
  const odd = Geo.open(gjFile([area({constructor: "a", toString: "b", __proto__x: "c", POLL: "1"}, 8, 46), area({POLL: "2"}, 9, 46)]));
  assert.equal(odd.props[0].constructor, "a"); assert.equal(odd.props[0].toString, "b");
  assert.equal(odd.props[1].constructor, undefined, "a record without the field has nothing there, not the program's own text");
  assert.equal(kindOf(() => Geo.open(gjFile("not a list"))), "map_empty");
  assert.equal(kindOf(() => Geo.open(gjFile([null, 7, {type: "Feature", properties: null, geometry: {type: "Polygon", coordinates: "x"}}]))), "map_empty", "junk where records should be is passed over, not tripped on");
});

test("what the coordinates are: other longitude-and-latitude systems, web Mercator, the 180th meridian, heights, and a description the page does not know", () => {
  const named = (name) => ({crs: {type: "name", properties: {name}}});
  const etrs = Geo.open(gjFile([area({P: "1"}, 8, 46)], named("urn:ogc:def:crs:EPSG::4258")));
  assert.equal(etrs.crs.kind, "geographic"); assert.ok(!etrs.crs.guessed);
  assert.ok(Math.abs(etrs.wide / 1000 - 77.3) < 2 && Math.abs(etrs.tall / 1000 - 111.2) < 2, `one degree at 46 north is about 77 by 111 km, not ${etrs.wide / 1000} by ${etrs.tall / 1000}`);
  const strange = Geo.open(gjFile([area({P: "1"}, 8, 46)], named("urn:ogc:def:crs:EPSG::99999")));
  assert.equal(strange.crs.kind, "geographic"); assert.equal(strange.crs.guessed, true, "a system the page does not know: it goes by the numbers and says so");
  const feet = Geo.open(gjFile([area({P: "1"}, 2000000, 700000, 5280)], named("EPSG:2227")));
  assert.equal(feet.crs.kind, "projected"); assert.equal(feet.crs.guessed, true); assert.ok(!feet.crs.metres, "the unit is not known, so no size is claimed");
  // web Mercator: one degree square at 53 north
  const R = 6378137, mx = (lon) => R * lon * Math.PI / 180, my = (lat) => R * Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
  const merc = {type: "Feature", properties: {P: "1"}, geometry: {type: "Polygon", coordinates: [[[mx(-114), my(53)], [mx(-113), my(53)], [mx(-113), my(54)], [mx(-114), my(54)], [mx(-114), my(53)]]]}};
  const m = Geo.open(gjFile([merc], named("EPSG:3857")));
  assert.equal(m.crs.kind, "geographic");
  assert.ok(Math.abs(m.wide / 1000 - 66.5) < 2 && Math.abs(m.tall / 1000 - 111.2) < 2, `web Mercator: ${m.wide / 1000} by ${m.tall / 1000} km`);
  const prjMerc = Geo.readPrj('PROJCS["WGS_1984_Web_Mercator_Auxiliary_Sphere",GEOGCS["GCS_WGS_1984",UNIT["Degree",0.0174532925199433]],PROJECTION["Mercator_Auxiliary_Sphere"],UNIT["Meter",1.0]]');
  assert.equal(prjMerc.mercator, true);
  // two areas either side of the 180th meridian are neighbours, not a world apart
  const fiji = Geo.open(gjFile([area({P: "1"}, 179, -18), area({P: "2"}, -180, -18)]));
  assert.ok(fiji.wide / 1000 < 250, `across the 180th meridian: ${fiji.wide / 1000} km wide`);
  assert.ok(Math.abs(fiji.at[0] - fiji.at[2]) / 1000 < 130, "the two areas sit side by side");
  // heights in feet beside a map in metres
  const high = Geo.readPrj('COMPD_CS["NAD83 / UTM 12N + NAVD88",PROJCS["NAD_1983_UTM_Zone_12N",GEOGCS["GCS",UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],UNIT["Meter",1.0]],VERT_CS["NAVD88",VERT_DATUM["x",2005],UNIT["Foot_US",0.3048006096012192]]]');
  assert.equal(high.kind, "projected"); assert.equal(high.metres, 1); assert.equal(high.name, "NAD 1983 UTM Zone 12N");
  const esriHigh = Geo.readPrj('PROJCS["NAD_1983_UTM_Zone_12N",GEOGCS["GCS",UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],UNIT["Meter",1.0]],VERTCS["NAVD_1988",VDATUM["x"],UNIT["Foot_US",0.3048006096012192]]');
  assert.equal(esriHigh.metres, 1);
  assert.deepEqual([Geo.readPrj("this is not a projection file").kind, Geo.readPrj("this is not a projection file").strange], ["unknown", true]);
  const south = Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": TABLE, "a.prj": Buffer.from('PROJCS["Lo29",GEOGCS["GCS",UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator_South_Orientated"],UNIT["Meter",1.0]]')}), "a.zip"));
  assert.ok(south.at[0] > south.at[4], "a south-orientated grid counts west as positive: the first area is drawn to the east of the third");
});

test("the ground an area covers does not depend on which way round its outline is drawn", () => {
  const outer = sq(8, 46, 1), hole = sq(8.25, 46.25, 0.5);
  const twice = (a, b) => Geo.open(gjFile([{type: "Feature", properties: {P: "1"}, geometry: {type: "Polygon", coordinates: [a, b]}}])).area[0];
  const full = Geo.open(gjFile([area({P: "1"}, 8, 46)])).area[0];
  for (const [a, b] of [[outer, hole], [outer, hole.slice().reverse()], [outer.slice().reverse(), hole], [outer.slice().reverse(), hole.slice().reverse()]]) assert.ok(Math.abs(twice(a, b) / full - 0.75) < 0.01, "a hole is taken away however it is wound");
  const pieces = Geo.open(gjFile([{type: "Feature", properties: {P: "1"}, geometry: {type: "MultiPolygon", coordinates: [[sq(8, 46, 1)], [sq(10, 46, 1).reverse()]]}}])).area[0];
  assert.ok(Math.abs(pieces / full - 2) < 0.02, "two pieces add up however they are wound");
});

test("a zip too large for the page is told apart from a damaged one, and a zip that only holds another zip from one with nothing in it", () => {
  const z = zipOf({"a.shp": shpOf([[sq(8, 46, 1)]])}), big = Buffer.from(z); big.writeUInt16LE(0xffff, big.length - 22 + 10);
  assert.equal(Xlsx.kind(big, "big.zip"), "zip64");
  assert.equal(Xlsx.kind(z.subarray(0, z.length - 30), "cut.zip"), "bad_zip");
  assert.equal(Xlsx.kind(zipOf({"inner.zip": z}), "outer.zip"), "zip_in_zip");
  assert.equal(Xlsx.kind(zipOf({"readme.txt": Buffer.from("hello")}), "other.zip"), "zip");
  for (const k of ["zip64", "zip_in_zip", "map_too_many", "map_far", "esri_json"]) assert.ok(Words.W["err_" + k], "no words for " + k);
});

test("the parts of a shapefile chosen together are read like the zip; the table's letters follow its code page; a zip of very many layers is not read for hours", () => {
  const parts = [{name: "Areas.shp", bytes: shpOf(SHAPES)}, {name: "Areas.dbf", bytes: TABLE}, {name: "Areas.prj", bytes: Buffer.from(PRJ)}];
  const list = Geo.layers({name: "Areas.shp", kind: "shapefile_parts", parts});
  assert.equal(list.length, 1);
  const map = list[0].read(); assert.equal(map.F, 3); assert.equal(map.crs.kind, "projected"); assert.equal(map.props[1].NAME, "Café Middle");
  assert.equal(kindOf(() => Geo.layers({name: "Areas.shp", kind: "shapefile_parts", parts: parts.slice(0, 1)})[0].read()), "map_no_dbf");
  assert.deepEqual(Geo.encodingOf("UTF-8"), {encoding: "utf-8"});
  assert.deepEqual(Geo.encodingOf("1251"), {encoding: "windows-1251"});
  assert.deepEqual(Geo.encodingOf("ISO 88595"), {encoding: "iso-8859-5"});
  assert.deepEqual(Geo.encodingOf("OEM 437"), {encoding: "windows-1252", unknown: "OEM 437"});
  assert.deepEqual(Geo.encodingOf("", 0xc9), {encoding: "windows-1251"});
  const ru = dbfOf([["NAME", 10]], [["x"], ["y"], ["z"]]); ru[29] = 0xc9; ru.write("\xcf\xee\xeb\xe5", 32 + 32 + 1 + 1, "latin1");       // "Поле" in Windows-1251, with no .cpg beside it
  assert.equal(Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": ru}), "a.zip")).props[0].NAME, "Поле");
  assert.ok(Geo.open(fileOf(zipOf({"a.shp": shpOf(SHAPES), "a.dbf": TABLE, "a.cpg": Buffer.from("OEM 437")}), "a.zip")).notes.includes("text_unread"));
  const gj = Buffer.from(JSON.stringify({type: "FeatureCollection", features: [area({K: "1"}, 8, 46)]})), files = {};
  for (let i = 0; i < 45; i++) files["layer" + i + ".geojson"] = gj;
  const layers = Geo.layers(fileOf(zipOf(files), "many.zip"));
  assert.equal(layers.length, 40); assert.equal(layers.more, 5);
});

test("a large map file with many fields is matched in seconds, not minutes", () => {
  const n = 60000, fields = Array.from({length: 14}, (_, i) => "F" + i), props = [];
  const feats = Array.from({length: n}, (_, i) => { const p = {}; fields.forEach((f, k) => { p[f] = k === 9 ? String(Math.floor(i / 300) + 1).padStart(3, "0") : k === 11 ? String(i % 300 + 1).padStart(3, "0") : "v" + ((i * (k + 3)) % 977); }); props.push(p); return {type: "Feature", properties: p, geometry: {type: "Polygon", coordinates: [sq(8 + (i % 300) * 0.001, 46 + Math.floor(i / 300) * 0.001, 0.001)]}}; });
  const map = Geo.open(gjFile(feats)), units = props.map((p) => ({id: p.F9 + "-" + p.F11}));
  const t0 = Date.now(), j = Geo.guessJoin(map, units, null);
  assert.deepEqual(j.spec, {fields: ["F9", "F11"], side: "whole"}); assert.equal(j.matched, n);
  assert.ok(Date.now() - t0 < 6000, `it took ${Date.now() - t0} ms`);
});

// ---------- the real boundary files
const have = fs.existsSync(path.join(SAMPLES, "_built.json")), skip = have ? false : "the real sample files are not here";
const ballotsOf = (x) => { const out = new Float64Array(x.rd.units.length); for (let u = 0; u < x.T.U; u++) { let m = 0; for (let j = 0; j < x.T.Q; j++) { const v = x.T.valid[u * x.T.Q + j]; if (v > m) m = v; } out[x.T.unitOf.get(x.T.units[u])] = m; } return out; };

test("Elections Alberta's own boundary zip: every area ties to a poll, and the page's reading agrees with two outside libraries", {skip}, async () => {
  const bytes = fs.readFileSync(path.join(SAMPLES, "alberta-2026", "voting_areas_2026.zip")), map = Geo.open(fileOf(bytes, "voting_areas_2026.zip"));
  assert.equal(map.F, 4904);
  assert.equal(map.crs.kind, "projected"); assert.match(map.crs.name, /10TM/);
  assert.ok(map.wide > 600e3 && map.wide < 720e3 && map.tall > 1150e3 && map.tall < 1300e3, "Alberta is about 660 km by 1,220 km");
  const x = load(path.join(SAMPLES, "alberta-2026", "alberta_2026.spec.csv")), j = Geo.guessJoin(map, x.rd.units, ballotsOf(x));
  assert.deepEqual(j.spec, {fields: ["ED_NUM", "VA_NUMBER"], side: "whole"});
  assert.deepEqual([j.matched, j.polls, j.shapesMatched, j.shapes], [4904, 5449, 4904, 4904]);
  assert.equal(Math.round(100 * j.ballotsOn / j.ballotsAll), 45);
  const L = Geo.levels(map);
  for (const level of L) for (let f = 0; f < map.F; f++) if (map.featRing[f + 1] > map.featRing[f]) assert.ok(level.featRing[f + 1] > level.featRing[f]);
  assert.ok(L[0].points < map.P / 5, "the whole province draws from far fewer points");
  for (let f = 0; f < map.F; f++) assert.ok(Geo.inside(map, f, map.at[f * 2], map.at[f * 2 + 1]), "ring point inside area " + f);
  // the same file through shpjs (another shapefile reader) and proj4 (a projection library): same areas, same table, same places on Earth
  const shp = (await import("shpjs")).default, proj4 = require("proj4"), zip = Xlsx.unzip(bytes), prjName = [...zip.keys()].find((k) => /\.prj$/i.test(k));
  const theirs = await shp(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)), feats = (Array.isArray(theirs) ? theirs[0] : theirs).features;
  assert.equal(feats.length, map.F);
  const toLonLat = proj4(new TextDecoder().decode(zip.get(prjName).read()), "WGS84");
  let worst = 0;
  for (let f = 0; f < map.F; f += 7) {
    assert.equal(String(feats[f].properties.VA_NUMBER), map.props[f].VA_NUMBER);
    assert.equal(String(feats[f].properties.ED_NUM), map.props[f].ED_NUM);
    const g = feats[f].geometry, first = g.type === "Polygon" ? g.coordinates[0][0] : g.coordinates[0][0][0], p = map.ringStart[map.featRing[f]];
    const mine = toLonLat.forward([map.xy[p * 2], map.xy[p * 2 + 1]]);
    worst = Math.max(worst, Math.abs(mine[0] - first[0]), Math.abs(mine[1] - first[1]));
  }
  assert.ok(worst < 1e-6, `the first point of each area is where shpjs puts it (worst difference ${worst} degrees)`);
});

test("Swiss communes: the page's own flat picture of longitude and latitude agrees with the surveyors' own flat coordinates", {skip}, () => {
  const file = fileOf(fs.readFileSync(path.join(SAMPLES, "switzerland-2026-11-29", "swiss_commune_boundaries_2025.zip")), "swiss.zip"), list = Geo.layers(file);
  assert.ok(list.length > 10, "this zip holds many layers");
  const lonlat = list.find((l) => l.name === "Communes_K4_20250101_4326.geojson").read(), metres = list.find((l) => l.name === "Communes_K4_20250101_2056.geojson").read();
  assert.equal(lonlat.crs.kind, "geographic"); assert.equal(lonlat.crs.drawn, "conic");
  assert.equal(metres.crs.kind, "projected");
  assert.equal(lonlat.F, metres.F);
  // distances between communes, measured both ways
  let worst = 0, n = 0;
  for (let a = 0; a < lonlat.F; a += 37) for (let b = a + 11; b < lonlat.F; b += 53) {
    const d1 = Math.hypot(lonlat.at[a * 2] - lonlat.at[b * 2], lonlat.at[a * 2 + 1] - lonlat.at[b * 2 + 1]), d2 = Math.hypot(metres.at[a * 2] - metres.at[b * 2], metres.at[a * 2 + 1] - metres.at[b * 2 + 1]);
    if (d2 < 5000) continue;
    worst = Math.max(worst, Math.abs(d1 / d2 - 1)); n++;
  }
  assert.ok(n > 500 && worst < 0.01, `${n} distances agree to within 1% (worst ${(worst * 100).toFixed(2)}%)`);
  const x = load(path.join(SAMPLES, "switzerland-2026-11-29", "switzerland_2026-11-29.spec.csv")), j = Geo.guessJoin(lonlat, x.rd.units, ballotsOf(x));
  assert.deepEqual(j.spec, {fields: ["GDENR"], side: "whole"});
  assert.equal(j.matched, 2102);
  assert.ok(j.ballotsOn / j.ballotsAll > 0.98);
  // the layer of cantons in the same zip ties to a handful of polls by chance (canton 1, commune 1), so the page keeps the communes
  const cantons = Geo.guessJoin(list.find((l) => /^Cantons_K4_20250101_4326/.test(l.name)).read(), x.rd.units, null);
  assert.ok(!cantons || cantons.matched < 30);
});

test("Maricopa precincts: the precinct number is the first part of the poll's name in the results", {skip}, () => {
  const map = Geo.open(fileOf(fs.readFileSync(path.join(SAMPLES, "arizona-2022-maricopa-ballot", "maricopa_voting_precincts_2022.geojson")), "maricopa.geojson"));
  const x = load(path.join(SAMPLES, "arizona-2022-maricopa-ballot", "maricopa_2022_ballot.spec.csv")), j = Geo.guessJoin(map, x.rd.units, ballotsOf(x));
  assert.deepEqual(j.spec, {fields: ["BdVal"], side: "first"});
  assert.deepEqual([j.matched, j.polls, j.shapes], [904, 904, 935]);
  assert.equal(j.shapesLeft.length, 31);
});
