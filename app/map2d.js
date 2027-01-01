"use strict";
/* The flat map: a map file tied to the polls, and drawn. Full page only.
   Reading the file and tying shapes to polls is geo.js; this file is the two screens ("How the map file was matched" and "Map").
   An area is painted with exactly what a tile is painted with (paintOf in explore.js), so the map and the tiles cannot disagree. */
const Map2d = (() => {
const NO_POLL = -1, NO_NUMBERS = -2;                 // what an area can hold instead of a poll that was checked

// ---------- taking a map file in
/* How much each poll in the results holds, for "how much of the vote is on the map": ballots cast where the file gives it for
   every poll, else the votes on the poll's fullest question (the page then says "votes", and never mixes the two). */
function ballots() {
  const {T} = S, units = S.reading.units, out = new Float64Array(units.length);
  if (units.length && units.every((x) => Number.isFinite(x.cast) && x.cast >= 0)) { units.forEach((x, i) => { out[i] = x.cast; }); out.cast = true; return out; }
  for (let u = 0; u < T.U; u++) { let m = 0; for (let j = 0; j < T.Q; j++) { const v = T.valid[u * T.Q + j]; if (v > m) m = v; } out[T.unitOf.get(T.units[u])] = m; }
  return out;
}
/* A map file that could not be used: the page's own words for the reason, never the browser's. */
const fail = (e, file) => {
  busy(null);
  if (S.mapComing) { S.mapComing = false; if (S.view === "page") redo.map(); }       // the room kept for this map is given back
  const key = e instanceof Geo.Problem && W["err_" + e.message] ? "err_" + e.message : e && e.code === "too_big" ? "err_too_big" : "err_map_broken";
  if (!(e instanceof Geo.Problem)) console.error(e);
  S.err = t(key, {file: file.name}); again();
};
const what = () => (S.geo.cast ? W.word_ballots : W.word_votes);
/* A share in words that never rounds to "all" while something is missing, nor to "none" while something is there. */
const shareWords = (on, all) => (on < all && pct(on / all) === pct(1) ? W.share_nearly_all : on > 0 && pct(on / all) === pct(0) ? W.share_under_one : pct(on / all));
/* Is there a reason to look at the match before trusting the map? */
const inDoubt = (G) => !!(G.join && (G.join.weak || G.join.doubt || G.join.folded)) || G.map.notes.includes("uneven");
/* Reads every layer in the file and keeps the one that ties the most polls to an area. A map that matches the polls is used
   at once, on the page; one that matches poorly, or not at all, stops on the matching screen. */
/* withResults: the map came in the same drop as the results, so the page stays at its top instead of jumping to the map. */
function take(file, withResults) {
  let list;
  try { list = Geo.layers(file); } catch (e) { return fail(e, file); }
  const B = ballots(), tried = [];
  let best = null, firstError = null;
  const step = (i) => {
    busy(list.length > 1 ? t("busy_map_layer", {done: Math.min(i + 1, list.length), of: list.length}) : W.busy_map);
    setTimeout(() => {
      try {
        if (i < list.length) {
          let map = null, join = null;
          try { map = list[i].read(); join = Geo.guessJoin(map, S.reading.units, B); } catch (e) { firstError = firstError || e; }
          tried.push({name: list[i].name, ok: !!map, matched: join ? join.matched : 0});
          if (map && (!best || (join ? join.matched : 0) > (best.join ? best.join.matched : 0))) best = {ix: i, map, join};
          return step(i + 1);
        }
        if (!best) return fail(firstError || new Geo.Problem("map_broken"), file);
        S.geo = {file, layers: tried, layersMore: list.more || 0, layerIx: best.ix, map: best.map, join: best.join, view: null, seen: false, focus: -1, cast: !!B.cast};
        settle();
        busy(null);
        S.mapComing = false;
        const G = S.geo;
        if (G.join && G.join.matched && !inDoubt(G)) { G.seen = true; if (S.view === "page") { redraw(["map"]); if (!withResults) Page.go("map"); } else show("page"); return; }
        show("join");
      } catch (e) { fail(e, file); }
    }, 20);
  };
  step(0);
}
/* After the join changes, or the results are read again: which checked poll each area holds, and which areas each poll has. */
function settle() {
  const G = S.geo, {T} = S, J = G.join, tOf = new Int32Array(S.reading.units.length).fill(-1);
  for (let u = 0; u < T.U; u++) tOf[T.unitOf.get(T.units[u])] = u;
  G.pollT = new Int32Array(G.map.F).fill(NO_POLL); G.unitOfShape = new Int32Array(G.map.F).fill(-1); G.shapesT = new Array(T.U).fill(null);
  G.focus = -1;                                        // the polls may have changed places: a poll chosen before is not carried over to another
  if (!J) { G.left = [...Array(T.U).keys()]; return; }
  for (let f = 0; f < G.map.F; f++) { const i = J.pollOf[f]; if (i < 0) continue; G.unitOfShape[f] = i; G.pollT[f] = tOf[i] >= 0 ? tOf[i] : NO_NUMBERS; }
  J.shapesOf.forEach((list, i) => { if (list && tOf[i] >= 0) G.shapesT[tOf[i]] = list; });
  G.left = []; for (let u = 0; u < T.U; u++) if (!G.shapesT[u]) G.left.push(u);
}
/* spec: which fields to use ({fields, side}), or nothing to let the page choose again. */
/* same: the fields are the ones already in use (the results were checked again), so who chose them does not change. */
function rejoin(spec, same) {
  const G = S.geo, B = ballots();
  G.join = spec ? Geo.join(G.map, S.reading.units, spec, B) : Geo.guessJoin(G.map, S.reading.units, B);
  G.byHand = spec ? (same ? !!G.byHand : true) : false;
  G.cast = !!B.cast;
  settle();
}
function useLayer(ix) {
  const G = S.geo;
  busy(W.busy_map);
  setTimeout(() => {
    try { const map = Geo.layers(G.file)[ix].read(); Object.assign(G, {map, layerIx: ix, view: null, focus: -1}); rejoin(null); busy(null); show("join"); }
    catch (e) { fail(e, G.file); }
  }, 20);
}
const typeOfUnit = (x) => x.type || "";
/* "264 Advance, 281 Mobile": the polls in a list, counted by kind of poll, largest first. */
function byType(indices) {
  const m = new Map();
  for (const i of indices) { const k = typeOfUnit(S.reading.units[i]); m.set(k, (m.get(k) || 0) + 1); }
  return [...m].sort((a, b) => b[1] - a[1]);
}
const km = (v) => (v >= 100 ? fmt(Math.round(v / 10) * 10) : v >= 10 ? fmt(Math.round(v)) : v.toFixed(1));
/* What the page took the file's coordinates to be, and a size a person can check. It never says the file said something it did not. */
function crsLines(map) {
  const c = map.crs, out = [], lonlat = c.kind === "geographic";
  if (c.mismatch) out.push(W.join_crs_mismatch);
  else if (c.guessed && c.strange) out.push(lonlat ? W.join_crs_strange_lonlat : W.join_crs_strange_flat);
  else if (c.guessed && c.named) out.push(t(lonlat ? "join_crs_other_lonlat" : "join_crs_other_flat", {name: c.named}));
  else if (c.guessed) out.push(lonlat ? W.join_crs_guessed_lonlat : W.join_crs_guessed_flat);
  else if (c.unwound) out.push(t("join_crs_unwound", {name: c.name || W.join_crs_unnamed}));
  else if (lonlat) out.push(t("join_crs_lonlat", {name: c.name || W.join_crs_unnamed}));
  else out.push(t("join_crs_named", {name: c.name || W.join_crs_unnamed}));
  if (c.turned) out.push(W.join_crs_turned);
  if (c.south && !lonlat) out.push(W.join_crs_south);
  const size = {wide: km(map.wide / 1000), tall: km(map.tall / 1000)};
  if (lonlat) out.push(t("join_size", size));
  else if (c.metres && !c.guessed && !c.mismatch) out.push(t("join_size_flat", size));
  else if (c.named && !c.mismatch) out.push(t("join_size_if_metres", size));
  else out.push(W.join_size_unknown);
  if (c.box) { const deg = lonlat && !c.unwound, n = (x) => (deg ? x.toFixed(3) : fmt(Math.round(x))); out.push(t("join_extent", {x0: n(c.box[0]), x1: n(c.box[2]), y0: n(c.box[1]), y1: n(c.box[3])})); if (!lonlat && c.unit && !c.guessed && !c.mismatch) out.push(t("join_unit", {unit: c.unit})); }
  if (map.notes.includes("small_numbers")) out.push(W.join_small_numbers);
  if (map.notes.includes("text_unread")) out.push(t("join_text_unread", {said: map.textAs}));
  return out;
}

// ---------- the screen: how the map file was matched to the polls
function joinScreen(host) {
  const G = S.geo;
  if (!G) return show("page");
  const {map, join: J} = G, units = S.reading.units;
  const fields = J ? J.spec.fields : map.fields.slice(0, 1), side = J ? J.spec.side : "whole", shown = (v) => (v == null || v === "" ? "—" : v);
  const again = (f, s) => { rejoin({fields: f.filter(Boolean), side: s}); show("join"); };
  const fieldSel = (k, none) => { const s = el("select", {"data-join": "field" + k, onchange: (e) => { const f = fields.slice(); f[k] = e.target.value; again(k === 1 && !e.target.value ? [f[0]] : f, side); }},
    ...(none ? [el("option", {value: ""}, W.join_field_none)] : []), ...map.fields.map((f) => el("option", {value: f}, f))); s.value = fields[k] || ""; return s; };
  const sideSel = el("select", {"data-join": "side", onchange: (e) => again(fields, e.target.value)}, el("option", {value: "whole"}, W.join_side_whole), el("option", {value: "first"}, W.join_side_first)); sideSel.value = side;
  const layerSel = G.layers.length > 1 ? (() => { const s = el("select", {"data-join": "layer", onchange: (e) => useLayer(Number(e.target.value))}, ...G.layers.map((l, i) => el("option", {value: i, disabled: !l.ok}, l.name))); s.value = G.layerIx; return s; })() : null;
  // The way back that decides nothing, at the top where it is seen on any screen: a map already on the page stays on it, one not yet
  // shown stays off it (the map section then says so). It always goes back to the map section, the part of the page this screen is about.
  add(host, el("p", {class: "backrow"}, el("button", {class: "link", id: "join-back", onclick: () => Page.open("map")}, "‹ " + W.join_back)),
    el("h1", {}, W.join_h), el("p", {class: "note"}, W.join_intro),
    el("p", {id: "join-file"}, t("join_file", {file: G.file.name, areas: tn("area", map.F)}), layerSel ? [" ", el("label", {}, W.join_layer + " ", layerSel), " ", el("span", {class: "note"}, W.join_layer_note)] : null,
      map.empty ? " " + tn("join_file_empty", map.empty) : null, G.layersMore ? " " + t("join_layers_more", {n: fmt(G.layersMore)}) : null),
    el("p", {id: "join-crs"}, crsLines(map).join(" ")),
    map.fields.length ? el("div", {class: "controls", id: "join-how"}, el("label", {}, W.join_fields, fieldSel(0), W.join_and, fieldSel(1, true)), el("label", {}, W.join_side, sideSel))
      : el("div", {class: "doubt", id: "join-no-fields"}, el("p", {}, W.join_no_fields)));
  // how the numbers were tied, said plainly: the page chose, and it compares leniently
  if (map.fields.length && J) add(host, el("p", {class: "note", id: "join-how-note"}, G.byHand ? W.join_by_hand : W.join_by_page, " ", W.join_lenient, J.form === "packed" ? " " + W.join_packed : "", " ", W.join_vintage));
  // reasons to look before trusting the map: said in a box, and "Show the map" is then an ordinary button
  const doubts = [];
  if (map.notes.includes("uneven")) doubts.push(t("join_doubt_uneven", {rows: fmt(map.uneven.rows), shapes: fmt(map.uneven.shapes)}));
  if (J && J.weak) doubts.push(t("join_doubt_weak", {matched: fmt(J.matched), polls: fmt(J.polls), on: fmt(J.shapesMatched), shapes: fmt(J.shapes)}));
  if (J && J.doubt) doubts.push(t("join_doubt_" + J.doubt, {field: fields[0]}));
  if (J && J.folded) doubts.push(W.join_doubt_folded);
  if (doubts.length) add(host, el("div", {class: "doubt", id: "join-doubt"}, ...doubts.map((d) => el("p", {}, d))));
  if (!map.fields.length) { /* nothing to choose and nothing to show: the box above says why */ }
  else if (!J || !J.matched) add(host, el("div", {class: "doubt", id: "join-none"}, el("p", {}, W.join_none)), el("p", {class: "note"}, t("join_examples", {polls: units.slice(0, 5).map((x) => x.id).join(", "), field: fields.filter(Boolean).join(" + "), areas: map.props.slice(0, 5).map((p) => fields.filter(Boolean).map((f) => p[f]).join("-")).join(", ")})));
  else {
    const share = J.ballotsAll ? shareWords(J.ballotsOn, J.ballotsAll) : "", polls = fmt(J.polls), also = J.names.length > 0;
    add(host, el("p", {class: "lede", id: "join-cover"}, J.ballotsAll ? t("join_cover", {matched: fmt(J.matched), polls, share, what: what(), on: fmt(J.ballotsOn), all: fmt(J.ballotsAll)}) : t("join_cover_polls", {matched: fmt(J.matched), polls})),
      el("p", {id: "join-shapes"}, t("join_shapes", {matched: fmt(J.shapesMatched), shapes: fmt(J.shapes)}), J.shared ? " " + tn(side === "first" ? "join_shared_first" : "join_shared", J.shared) : null,
        J.noOutline ? el("span", {id: "join-no-outline"}, " " + tn("join_no_outline", J.noOutline)) : null,
        (() => { const multi = J.shapesOf.filter((l) => l && l.length > 1).length; return multi ? el("span", {id: "join-multi"}, " " + tn("join_multi", multi)) : null; })()),
      el("h2", {}, W.join_pairs_h),
      // beside each matched number, what else the map file says about that area: a wrong match shows as a name that is not the poll's
      el("table", {class: "mini", id: "join-pairs"}, el("tr", {}, el("th", {}, W.join_pairs_poll), el("th", {}, W.join_pairs_name), el("th", {}, t("join_pairs_shape", {field: fields.join(" + ")})), also ? el("th", {}, t("join_pairs_also", {field: J.names.join(" · ")})) : null),
        ...J.pairs.map(([id, shape, more, u]) => { const x = units[u] || {}; return el("tr", {}, el("td", {}, id), el("td", {}, x.name || x.place || ""), el("td", {}, shape), also ? el("td", {}, shown(more)) : null); })));
    const types = byType(units.map((_, i) => i));
    if (types.length > 1) {
      const on = new Map(byType(units.map((_, i) => i).filter((i) => J.shapesOf[i])));
      add(host, el("h2", {}, W.join_bytype_h), el("table", {class: "mini", id: "join-types"}, el("tr", {}, el("th", {}, W.join_type), el("th", {}, W.join_type_polls), el("th", {}, W.join_type_on)),
        ...types.map(([k, n]) => el("tr", {}, el("td", {}, k || W.join_type_none), el("td", {class: "num"}, fmt(n)), el("td", {class: "num"}, fmt(on.get(k) || 0))))));
    }
    const MANY = 40, some = (list, line) => el("ul", {class: "plain"}, ...list.slice(0, MANY).map((x) => el("li", {}, line(x))), list.length > MANY ? el("li", {class: "note"}, t("join_more", {n: fmt(list.length - MANY)})) : null);
    if (J.pollsLeft.length) add(host, el("details", {id: "join-polls-left"}, el("summary", {}, t("join_left_polls_h", {n: fmt(J.pollsLeft.length)})), el("p", {class: "note"}, W.join_left_polls_note), some(J.pollsLeft, (i) => units[i].id + (units[i].name && units[i].name !== units[i].id ? " · " + units[i].name : "") + (typeOfUnit(units[i]) ? " · " + typeOfUnit(units[i]) : ""))));
    if (J.shapesLeft.length) add(host, el("details", {id: "join-shapes-left"}, el("summary", {}, t("join_left_shapes_h", {n: fmt(J.shapesLeft.length)})), el("p", {class: "note"}, W.join_left_shapes_note), some(J.shapesLeft, (f) => fields.map((k) => k + " " + shown(map.props[f][k])).join(" · "))));
  }
  add(host, el("div", {class: "actions"}, J && J.matched ? el("button", {class: inDoubt(G) ? "" : "primary", id: "join-use", onclick: () => { G.seen = true; Page.open("map"); }}, W.join_use) : null,
    map.fields.length ? el("button", {id: "join-guess", onclick: () => { rejoin(null); show("join"); }}, W.join_guess) : null,
    // the whole match as a table, to hold against the layer in a GIS program
    J && J.matched ? el("button", {id: "join-save", onclick: () => saveFile(baseName() + "_map_match.csv", toCSV(["poll", "poll_name", "on_the_map", "areas", ...fields.map((f) => "map_" + f)],
      [...units.map((x, u) => { const l = J.shapesOf[u], p = l ? map.props[l[0]] : null; return [x.id, x.name || "", l ? "yes" : "no", l ? l.length : 0, ...fields.map((f) => (p && p[f] != null ? p[f] : ""))]; }),
        ...J.shapesLeft.map((f) => ["", "", "no poll", 1, ...fields.map((k) => (map.props[f][k] != null ? map.props[f][k] : ""))])]))}, W.join_save) : null, mapChooser(W.join_other), el("button", {id: "join-remove", onclick: () => { S.geo = null; Page.open("map"); }}, W.join_remove)));
}

// ---------- drawing
let ctl3 = null;                                     // the 3D map, when that is what is on screen
let cv_picture = null;                               // for the tests: what the last saved picture held
let repin = null;                                    // paints the map again where it stands, for a new poll in focus
const pollName = (u) => (!namedBy(S.T.names[u], S.T.units[u]) ? S.T.units[u] + " · " + S.T.names[u] : S.T.names[u] || S.T.units[u]);
let hatch = null;
function hatchOf(g) {
  if (hatch) return hatch;
  const c = document.createElement("canvas"); c.width = c.height = 6;
  const x = c.getContext("2d"); x.fillStyle = PAPER; x.fillRect(0, 0, 6, 6); x.strokeStyle = FAINT; x.lineWidth = 1; x.beginPath(); x.moveTo(-1, 7); x.lineTo(7, -1); x.stroke();
  hatch = g.createPattern(c, "repeat");
  return hatch;
}
const fitOf = (map, w, h) => Math.min((w - 24) / (map.wide || 1), (h - 24) / (map.tall || 1));
const middle = (map) => [(map.flatBox[0] + map.flatBox[2]) / 2, (map.flatBox[1] + map.flatBox[3]) / 2];
/* The shape a poll's ring sits on: its largest. */
function mainShape(u) { const list = S.geo.shapesT[u], a = S.geo.map.area; let best = list[0]; for (const f of list) if (a[f] > a[best]) best = f; return best; }
/* Draws the map into g, w by h, with view {cx, cy, k}: k is pixels for one unit of the flat picture. -> the marks drawn (a ring, or a badge for several), for finding one under the pointer. */
function paint(g, w, h, view, s) {
  s = s || 1;                                          // a picture to keep is drawn larger than the screen: its marks are the screen's, grown by the same amount
  const G = S.geo, map = G.map, L = Geo.levels(map), level = L.find((l) => l.cell * view.k <= 0.8) || L[L.length - 1], flat = level.flat, b = map.fbox;
  const X = (x) => w / 2 + (x - view.cx) * view.k, Y = (y) => h / 2 - (y - view.cy) * view.k;
  const pad = level.cell + 2 / view.k, x0 = view.cx - w / 2 / view.k - pad, x1 = view.cx + w / 2 / view.k + pad, y0 = view.cy - h / 2 / view.k - pad, y1 = view.cy + h / 2 / view.k + pad;
  g.save(); g.beginPath(); g.rect(0, 0, w, h); g.clip();
  g.fillStyle = MAPBG; g.fillRect(0, 0, w, h);
  g.lineJoin = "round";
  for (let f = 0; f < map.F; f++) {
    if (!(b[f * 4 + 2] >= x0 && b[f * 4] <= x1 && b[f * 4 + 3] >= y0 && b[f * 4 + 1] <= y1)) continue;
    g.beginPath();
    for (let r = level.featRing[f]; r < level.featRing[f + 1]; r++) {
      const a = level.ringStart[r], e = level.ringStart[r + 1];
      g.moveTo(X(flat[a * 2]), Y(flat[a * 2 + 1]));
      for (let i = a + 1; i < e; i++) g.lineTo(X(flat[i * 2]), Y(flat[i * 2 + 1]));
      g.closePath();
    }
    const u = G.pollT[f], fill = u >= 0 ? paintOf(u, S.mode, S.mapQ) : null, big = (b[f * 4 + 2] - b[f * 4]) * view.k > 5 || (b[f * 4 + 3] - b[f * 4 + 1]) * view.k > 5;
    g.fillStyle = fill || (u === NO_POLL ? PAPER : hatchOf(g)); g.fill("evenodd");
    if (!fill) { g.strokeStyle = FAINT; g.lineWidth = 0.75; g.stroke(); }
    else if (big) { g.strokeStyle = paperA(0.75); g.lineWidth = 0.6; g.stroke(); }
  }
  // marked polls: a ring of one size at any zoom, so a small area in a city is as easy to see as a large one in the country
  const rings = [];
  for (let u = 0; u < S.T.U; u++) {
    if (!sumOn(u) || !G.shapesT[u]) continue;
    const f = mainShape(u), x = X(map.at[f * 2]), y = Y(map.at[f * 2 + 1]);
    if (x < -10 * s || x > w + 10 * s || y < -10 * s || y > h + 10 * s) continue;
    rings.push({u, x, y});
  }
  const marks = drawMarks(g, rings, G.focus >= 0 && G.shapesT[G.focus] ? (() => { const f = mainShape(G.focus); return [X(map.at[f * 2]), Y(map.at[f * 2 + 1])]; })() : null, s);
  g.restore();
  return marks;
}
/* The rings round marked polls, on either map. pts: [{u, x, y}], where each marked poll's ring belongs in the picture.
   Marks that would sit on top of each other are drawn as one badge with their number, never as a blot.
   focus: [x, y] of the poll chosen in "Go to a marked poll", or nothing. k: how many times larger than the screen this picture is.
   -> the marks drawn: [{x, y, u, list: [polls], r}] */
function drawMarks(g, pts, focus, k) {
  k = k || 1;
  const size = (n) => (n === 1 ? 6 : n > 99 ? 14 : n > 9 ? 11 : 9) * k, marks = [];
  for (const r of pts) {
    const m = marks.find((q) => Math.abs(q.x - r.x) < 13 * k && Math.abs(q.y - r.y) < 13 * k);
    if (m) { m.x = (m.x * m.list.length + r.x) / (m.list.length + 1); m.y = (m.y * m.list.length + r.y) / (m.list.length + 1); m.list.push(r.u); } else marks.push({x: r.x, y: r.y, u: r.u, list: [r.u]});
  }
  // a badge moves and grows as it gathers polls, and can come to sit on a ring or on another badge: those are gathered in too,
  // until every marked poll in the picture is either a ring in the clear or counted in a badge's number
  for (let again = true, pass = 0; again && pass < 60; pass++) {
    again = false;
    for (let i = 0; i < marks.length; i++) for (let j = marks.length - 1; j > i; j--) {
      const a = marks[i], b = marks[j], na = a.list.length, nb = b.list.length;
      if (na === 1 && nb === 1) continue;
      const reach = size(na) + size(nb) - 2 * k;
      if ((a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y) >= reach * reach) continue;
      a.x = (a.x * na + b.x * nb) / (na + nb); a.y = (a.y * na + b.y * nb) / (na + nb); a.list.push(...b.list); marks.splice(j, 1); again = true;
    }
  }
  g.save();
  for (const pass of [[paperA(0.95), 5 * k], [INK, 2 * k]]) { g.strokeStyle = pass[0]; g.lineWidth = pass[1]; for (const m of marks) if (m.list.length === 1) { g.beginPath(); g.arc(m.x, m.y, 6 * k, 0, 2 * Math.PI); g.stroke(); } }
  g.font = `600 ${11 * k}px Inter, system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
  for (const m of marks) if (m.list.length > 1) {
    m.r = size(m.list.length);
    g.beginPath(); g.arc(m.x, m.y, m.r, 0, 2 * Math.PI); g.fillStyle = INK; g.fill(); g.strokeStyle = paperA(0.95); g.lineWidth = 2 * k; g.stroke();
    g.fillStyle = PAPER; g.fillText(String(m.list.length), m.x, m.y + 0.5 * k);
  }
  if (focus) { g.strokeStyle = INK; g.lineWidth = 1.5 * k; g.setLineDash([3 * k, 3 * k]); g.beginPath(); g.arc(focus[0], focus[1], 12 * k, 0, 2 * Math.PI); g.stroke(); g.setLineDash([]); }
  g.restore();
  return marks;
}
/* Do these marked polls sit on one spot? Their badge then never comes apart, however far in. */
function sameSpot(list) {
  const map = S.geo.map, at = map.at, near = (Math.max(map.wide, map.tall) || 1) * 1e-7, f0 = mainShape(list[0]);
  return list.every((u) => { const f = mainShape(u); return Math.abs(at[f * 2] - at[f0 * 2]) + Math.abs(at[f * 2 + 1] - at[f0 * 2 + 1]) <= near; });
}
/* The card for a badge. stuck: zooming in further will not take it apart, so a click opens its first poll. */
function severalTip(ev, hit, stuck) {
  if (!hit.same && !stuck) return tipAt(ev, tn("map_several", hit.several.length), W.map_several_click);
  const names = hit.several.slice(0, 4).map((u) => S.T.units[u]).join(", ") + (hit.several.length > 4 ? " …" : "");
  tipAt(ev, tn(hit.same ? "map_several_same" : "map_several", hit.several.length), names, W.map_several_open);
}
/* The mark under a point of the picture, if there is one. -> {u, f} for a ring, {several, x, y} for a badge, or null */
function markAt(marks, px, py) {
  let best = null, bd = Infinity;
  for (const r of marks) { const d = (r.x - px) * (r.x - px) + (r.y - py) * (r.y - py), reach = (r.r || 6) + 3; if (d <= reach * reach && d < bd) { bd = d; best = r; } }
  return !best ? null : best.list.length > 1 ? {several: best.list, x: best.x, y: best.y, same: sameSpot(best.list)} : {u: best.u, f: mainShape(best.u)};
}
/* What is under a point of the canvas: a marked poll's ring first, else the area there. Where one area lies over another, the one
   painted last is the one seen, so that is the one named. -> {u, f} (u: a poll, NO_POLL, NO_NUMBERS), {several: [polls]} for a badge, or null */
function under(px, py, w, h, view, rings) {
  const mark = markAt(rings, px, py);
  if (mark) return mark;
  const map = S.geo.map, x = view.cx + (px - w / 2) / view.k, y = view.cy - (py - h / 2) / view.k;
  for (let f = map.F - 1; f >= 0; f--) if (Geo.inside(map, f, x, y)) return {u: S.geo.pollT[f], f};
  return null;
}
const shapeLabel = (f) => { const G = S.geo, fields = G.join ? G.join.spec.fields : []; return fields.map((k) => G.map.props[f][k]).filter((v) => v !== "" && v != null).join("-") || W.map_area; };
function coverLine() {
  const J = S.geo.join;
  return J.ballotsAll ? t("map_cover", {matched: fmt(J.matched), polls: fmt(J.polls), share: shareWords(J.ballotsOn, J.ballotsAll), what: what()}) : t("join_cover_polls", {matched: fmt(J.matched), polls: fmt(J.polls)});
}
/* "Not on the map: 264 Advance, 281 Mobile, 3 polls with no numbers yet." The first are the polls shown as tiles under the map;
   together with the polls on the map they add up to every poll in the file. */
const leftLine = () => {
  const G = S.geo, T = S.T, left = G.left.map((u) => T.unitOf.get(T.units[u])), types = byType(left), blank = G.join.pollsLeft.length - left.length;
  const parts = !left.length ? [] : types.length > 1 || types[0][0] ? types.map(([k, n]) => fmt(n) + " " + (k || W.join_type_none)) : [tn("poll", left.length)];
  if (blank > 0) parts.push(tn("map_left_blank", blank));
  return parts.length ? t("map_left", {list: parts.join(", ")}) : "";
};

// ---------- the screen: the map
function draw(host) {
  const G = S.geo;
  // the marked polls the page is showing: all of them, or under a filter the ones the filter keeps. The rings, the words, the key
  // and "Go to a marked poll" all go by this one list, so they cannot say different numbers.
  const map = G.map, marked = []; for (let u = 0; u < S.T.U; u++) if (sumOn(u) && G.shapesT[u]) marked.push(u);
  const off = G.left.filter(sumOn), markedOff = off.length;       // marked polls with no area: in the tiles, and in "Go to a marked poll"
  const has3 = typeof Map3d !== "undefined", want3 = has3 && !!S.map3d;
  // the frame the map goes in is put on the page first, so its size is known and the 3D map can be tried before anything is said about it.
  // The map comes first, as large as one window allows; its words, controls and key stand beside it (under it in a narrow window).
  const tall = map.tall > map.wide * 1.15 && G.left.length > 0;         // a tall map (Alberta): the polls with no area go in the column beside it; a wide one has them under it
  host.classList.toggle("big", !!S.mapBig);
  document.body.classList.toggle("bigmap", !!S.mapBig);
  const wrap = el("div", {class: "mapwrap"}), side = el("div", {class: "mapside"}), row = el("div", {class: "maprow"}, wrap, side), hint = el("p", {class: "quiet", id: "map-hint"});
  add(host, el("h2", {}, W.sec_map), row);
  const avail = (row.clientWidth || 900) - 2, dpr = window.devicePixelRatio || 1, ratio = (map.tall || 1) / (map.wide || 1);
  const [w, h] = mapSize(avail, ratio);
  wrap.style.width = w + "px";
  const label = t("map_aria", {cover: coverLine(), marked: fmt(marked.length)});
  let three = null;
  if (want3 && Map3d.can()) three = Map3d.mount(wrap, w, h, {marked, label, open: () => openBtn.click(), lost: () => { S.map3d = false; S.lost3 = true; S.note = W.map3d_lost; redo.map(); tell(); }});
  if (want3 && !three && S.cap) S.cap.webgl = false;                   // tried and refused: the page now knows, and says so
  if (!three && has3) Map3d.release();
  ctl3 = three;
  const fit = fitOf(map, w, h), maxK = fit * 4000, mid = middle(map);
  const goto = el("select", {id: "map-goto", onchange: (e) => {
    const u = Number(e.target.value); G.focus = u; openBtn.disabled = u < 0;
    if (three) return three.goTo(u);
    if (u >= 0 && G.shapesT[u]) { const f = mainShape(u), b = map.fbox, span = Math.max(b[f * 4 + 2] - b[f * 4], b[f * 4 + 3] - b[f * 4 + 1], 1e-9); G.view = {cx: map.at[f * 2], cy: map.at[f * 2 + 1], k: Math.max(fit, Math.min(maxK, Math.min(w, h) / (span * 6)))}; }
    redraw(true);
  }}, el("option", {value: -1}, t("map_goto_n", {n: fmt(marked.length + off.length)})), ...marked.map((u) => el("option", {value: u}, pollName(u))),
    off.length ? el("optgroup", {label: W.map_goto_off}, ...off.map((u) => el("option", {value: u}, pollName(u)))) : null);
  const openBtn = el("button", {id: "map-open", disabled: true, onclick: () => { if (G.focus >= 0) openPoll(G.focus, S.mode === "check" && S.worst[G.focus] >= 0 ? S.worst[G.focus] : S.mapQ); }}, W.map_open);
  const heightSel = three ? picks("map-height", "h", Map3d.heights().map((k) => [k, Map3d.heightName(k)]), Map3d.heightNow(), (k) => { S.h3[S.mode] = k; redo.map(); }) : null;
  const taller = three ? el("input", {type: "range", id: "map-taller", min: 0.3, max: 5, step: 0.1, value: S.lift3 || 1, "aria-label": W.map3d_taller, oninput: (e) => three.setLift(Number(e.target.value))}) : null;
  const rampOn = three && Map3d.shareHeight(), pileOn = three && Map3d.isPile(Map3d.heightNow()), ctl = modeControls();
  const press = (id, words, sign, fn) => el("button", {id, "aria-label": words, title: words, onclick: fn}, sign);
  const keyBox = el("div", {class: "mapkey", id: "map-key"},
    pileOn ? key(["sq sand", Map3d.heightWords()], S.dots3 ? ["pt ink", t("key3_dots", {n: fmt(Map3d.dotUnit())})] : null, ["dot", W.key_marked], marked.length > 1 ? ["badge", W.key_several] : null)
      : modeKey([three ? ["tall", Map3d.heightWords()] : null, rampOn ? ["ramp", W.key3_sides_ramp] : null, rampOn ? ["level", W.key3_level] : null, three && S.dots3 ? ["pt ink", t("key3_dots", {n: fmt(Map3d.dotUnit())})] : null,
        marked.length > 1 ? ["badge", W.key_several] : null, G.join.shapesLeft.length ? ["sq nil", W.key_no_poll] : null].filter(Boolean), true));
  const sd = keyBox.querySelector("#sd-note"); if (sd) sd.remove();     // the long sentence goes with the small print under the key, not in it
  // beside the map: one line about the match, the controls, the key, and the small print last
  add(side,
    el("p", {id: "map-cover"}, coverLine(), el("span", {class: "onscreen"}, " · ", el("button", {class: "link", id: "map-how", onclick: () => show("join")}, W.map_how))),
    markedOff ? el("p", {id: "map-marks-off"}, el("b", {}, tn("map_marks_off", markedOff))) : null,
    want3 && !three ? el("p", {class: "notice", id: "map3d-no"}, W.map3d_no) : null,
    add(ctl, three ? ctlRow(W.map3d_height, heightSel) : null),
    add(el("div", {class: "ctl"}),
      ctlRow(W.ctl_view,
        has3 ? el("span", {class: "picks", id: "map-kind"}, ...[[false, W.map_flat], [true, W.map_3d]].map(([k, name]) => el("button", {class: "pick" + (!!three === k ? " on" : ""), "data-three": k ? 1 : 0, onclick: () => { S.map3d = k; redo.map(); }}, name))) : null,
        el("span", {class: "picks"}, press("map-in", W.map_zoom_in, "+", () => (three ? three.zoom(1.6) : zoom(1.6))), press("map-out", W.map_zoom_out, "−", () => (three ? three.zoom(1 / 1.6) : zoom(1 / 1.6))),
          el("button", {id: "map-whole", onclick: () => { G.focus = -1; goto.value = -1; openBtn.disabled = true; closeCard(); if (three) return three.whole(); G.view = null; redraw(true); }}, W.map_whole)),
        three ? el("span", {class: "picks", id: "map-turn"}, press("map-left", W.map_turn_left, "↺", () => three.turn(-0.26, 0)), press("map-right", W.map_turn_right, "↻", () => three.turn(0.26, 0)), press("map-up", W.map_tilt_up, "⤒", () => three.turn(0, 0.15)), press("map-down", W.map_tilt_down, "⤓", () => three.turn(0, -0.15))) : null,
        three ? el("label", {class: "slide"}, W.map3d_taller, taller) : null,
        el("span", {class: "picks"}, three ? el("button", {class: "pick" + (S.dots3 ? " on" : ""), id: "map-dots", "aria-pressed": S.dots3 ? "true" : "false", onclick: () => { S.dots3 = !S.dots3; redo.map(); }}, W.map_dots) : null,
        el("button", {class: "pick" + (S.mapBig ? " on" : ""), id: "map-big", "aria-pressed": S.mapBig ? "true" : "false", onclick: () => bigMap(!S.mapBig)}, document.fullscreenEnabled ? W.map_full : W.map_big))),
      marked.length || off.length ? ctlRow(W.ctl_goto, el("span", {class: "gorow"}, goto, openBtn)) : null),
    keyBox,
    el("p", {class: "onscreen mapsave"}, el("button", {class: "small", id: "map-save", onclick: () => inLight(["map"], savePicture)}, W.map_save)),
    hint,
    el("p", {class: "note", id: "map-left"}, leftLine(), " ", W.map_area_note),
    sd,
    three ? el("p", {class: "note", id: "map3d-note"}, W.key3_note) : null);
  for (const b of keyBox.querySelectorAll(".sw.sand")) b.style.background = mix(Map3d.heightNow() === "pile-first" ? 7 / 8 : 1 / 8);
  for (const b of keyBox.querySelectorAll(".sw.scale:not(.check), .sw.ramp")) b.style.background = rampCss();
  hint.textContent = three ? W.map3d_hint : W.map_hint;
  if (G.focus >= 0 && (marked.includes(G.focus) || off.includes(G.focus))) { goto.value = G.focus; openBtn.disabled = false; } else G.focus = -1;
  let rings = [], waiting = false, cv = null, g = null;
  const paintNow = () => {
    waiting = false;
    if (!G.view) G.view = {cx: mid[0], cy: mid[1], k: fit};
    const v = G.view; v.k = Math.max(fit * 0.6, Math.min(maxK, v.k));
    v.cx = Math.max(map.flatBox[0], Math.min(map.flatBox[2], v.cx)); v.cy = Math.max(map.flatBox[1], Math.min(map.flatBox[3], v.cy));
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    rings = paint(g, w, h, v);
    if (S.pin >= 0 && G.shapesT[S.pin]) {               // the poll whose card is up: its outline, and its name beside it
      const L = Geo.levels(map), level = L.find((l) => l.cell * v.k <= 0.8) || L[L.length - 1], X = (x) => w / 2 + (x - v.cx) * v.k, Y = (y) => h / 2 - (y - v.cy) * v.k;
      g.beginPath();
      for (let f = 0; f < map.F; f++) if (G.pollT[f] === S.pin) for (let r = level.featRing[f]; r < level.featRing[f + 1]; r++) {
        const a = level.ringStart[r], e = level.ringStart[r + 1];
        g.moveTo(X(level.flat[a * 2]), Y(level.flat[a * 2 + 1])); for (let i = a + 1; i < e; i++) g.lineTo(X(level.flat[i * 2]), Y(level.flat[i * 2 + 1])); g.closePath();
      }
      g.lineJoin = "round"; g.strokeStyle = paperA(0.9); g.lineWidth = 5.5; g.stroke(); g.strokeStyle = INK; g.lineWidth = 3; g.stroke();
      const f0 = mainShape(S.pin); g.font = "600 12.5px Inter, system-ui, sans-serif"; g.textBaseline = "middle"; g.textAlign = "left";
      g.strokeStyle = paperA(0.92); g.lineWidth = 3.5; g.strokeText(S.T.names[S.pin], X(map.at[f0 * 2]) + 10, Y(map.at[f0 * 2 + 1])); g.fillStyle = INK; g.fillText(S.T.names[S.pin], X(map.at[f0 * 2]) + 10, Y(map.at[f0 * 2 + 1]));
    }
    cv._pin = S.pin >= 0 ? S.pin : -1;
    cv._view = {k: v.k, fit, rings: rings.reduce((n, m) => n + m.list.length, 0), badges: rings.filter((m) => m.list.length > 1).length, w, h};
  };
  function redraw(atOnce) { if (three) return three.redraw(atOnce); if (atOnce) return paintNow(); if (waiting) return; waiting = true; requestAnimationFrame(paintNow); }
  function zoom(by, px, py) {
    const v = G.view, k = Math.max(fit * 0.6, Math.min(maxK, v.k * by));
    if (px != null) { v.cx += (px - w / 2) * (1 / v.k - 1 / k); v.cy -= (py - h / 2) * (1 / v.k - 1 / k); }
    v.k = k; tipAt(); redraw(true);                    // the card is for what was under the pointer before the map moved
  }
  if (!three) flat();
  repin = () => redraw(true);
  function flat() {
  cv = el("canvas", {class: "map", id: "map", tabindex: 0, role: "img", "aria-label": label}); add(wrap, cv);
  cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cv.style.aspectRatio = `${w} / ${h}`;
  g = cv.getContext("2d");
  paintNow();
  const at = (ev) => { const r = cv.getBoundingClientRect(); return [(ev.clientX - r.left) * w / r.width, (ev.clientY - r.top) * h / r.height]; };
  const tip = (ev) => {
    const [px, py] = at(ev), hit = under(px, py, w, h, G.view, rings);
    if (!hit) return tipAt(ev);
    if (hit.several) return severalTip(ev, hit, G.view.k >= maxK * 0.999);
    if (hit.u >= 0) return cardUp() ? tipAt(ev) : pollTip(ev, hit.u);
    const i = G.unitOfShape[hit.f], x = i >= 0 ? S.reading.units[i] : null;
    tipAt(ev, x ? (!namedBy(x.name, x.id) ? x.name + " · " + x.id : x.name || x.id) : shapeLabel(hit.f), hit.u === NO_POLL ? W.key_no_poll : W.tip_no_numbers);
  };
  // one finger or the mouse drags the map; two fingers pinch it; a press that does not move is a click
  const down = new Map(); let moved = 0, pinch = 0;
  cv.addEventListener("pointerdown", (ev) => { cv.setPointerCapture(ev.pointerId); down.set(ev.pointerId, at(ev)); moved = 0; pinch = 0; tipAt(ev); });
  cv.addEventListener("pointermove", (ev) => {
    if (!down.has(ev.pointerId)) return tip(ev);
    const p = at(ev), q = down.get(ev.pointerId), v = G.view;
    if (down.size === 1) { v.cx -= (p[0] - q[0]) / v.k; v.cy += (p[1] - q[1]) / v.k; moved += Math.abs(p[0] - q[0]) + Math.abs(p[1] - q[1]); down.set(ev.pointerId, p); if (moved > 4) { cv.classList.add("dragging"); redraw(); } return; }
    down.set(ev.pointerId, p);
    const [a, b2] = [...down.values()], d = Math.hypot(a[0] - b2[0], a[1] - b2[1]);
    if (pinch && d > 0) zoom(d / pinch, (a[0] + b2[0]) / 2, (a[1] + b2[1]) / 2);
    pinch = d; moved = 99;
  });
  const up = (ev) => {
    if (!down.has(ev.pointerId)) return;
    const p = down.get(ev.pointerId); down.delete(ev.pointerId); cv.classList.remove("dragging"); pinch = 0;
    if (moved > 4 || ev.type !== "pointerup") return;
    const hit = under(p[0], p[1], w, h, G.view, rings);
    if (hit && hit.several) { closeCard(); return hit.same || G.view.k >= maxK * 0.999 ? openPoll(hit.several[0], S.mode === "check" && S.worst[hit.several[0]] >= 0 ? S.worst[hit.several[0]] : S.mapQ) : zoom(3, hit.x, hit.y); }
    pickPoll(hit && hit.u >= 0 ? hit.u : -1, ev, hit && hit.u >= 0 ? (S.mode === "check" && S.worst[hit.u] >= 0 ? S.worst[hit.u] : S.mapQ) : null);
  };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  cv.addEventListener("pointerleave", (ev) => { if (!down.size) tipAt(ev); });
  cv.addEventListener("wheel", (ev) => {
    if (!(ev.ctrlKey || ev.metaKey)) { $("map-hint").classList.add("loud"); return; }       // a plain scroll moves the page, as it does everywhere else
    ev.preventDefault(); const [px, py] = at(ev); zoom(Math.exp(-ev.deltaY * 0.01), px, py);
  }, {passive: false});
  cv.addEventListener("keydown", (ev) => {
    const v = G.view, step = 60 / v.k, move = {ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step]}[ev.key];
    if (move) { v.cx += move[0]; v.cy += move[1]; tipAt(); redraw(true); }
    else if (ev.key === "+" || ev.key === "=") zoom(1.6);
    else if (ev.key === "-" || ev.key === "_") zoom(1 / 1.6);
    else if (ev.key === "0") { G.view = null; redraw(true); }
    else if (ev.key === "Enter" && G.focus >= 0) openBtn.click();
    else return;
    ev.preventDefault();
  });
  }
  // the polls the map file has no area for: the same tiles as a file with no map. Beside a tall map, under a wide one.
  if (G.left.length) {
    const m = new Map(); for (const u of G.left) { const k = S.T.nTypes > 1 ? S.T.typeNames[S.T.type[u]] : ""; if (!m.has(k)) m.set(k, []); m.get(k).push(u); }
    const into = tall && row.clientWidth - w > 300 ? side : host;
    add(into, el(into === side ? "h3" : "h2", {id: "map-left-h"}, t("map_left_h", {n: fmt(G.left.length)})), el("p", {class: "note"}, W.map_left_note, markedOff ? " " + tn("map_left_marked", markedOff) : null));
    tileStrip(into, [...m].map(([label, polls]) => ({label, polls})));
  }
}
/* The size the map is drawn at, in a room `avail` wide: as large as one window allows with its heading, and narrow enough to
   leave a column beside it for its words, controls and key (where the window is wide enough for the two). -> [w, h] */
function mapSize(avail, ratio) {
  const by = avail >= 700, maxW = by ? avail - 316 : avail;
  if (S.mapBig) return [Math.max(320, maxW), Math.max(420, window.innerHeight - 90)];
  const roomH = Math.max(340, Math.min(660, window.innerHeight - barHeight() - 92));
  const h = Math.round(Math.max(300, Math.min(roomH, maxW * ratio + 24))), w = Math.round(Math.max(Math.min(320, maxW), Math.min(maxW, 1100, h / ratio + 30)));
  return [w, h];
}

// ---------- a picture to keep: the map as it is on screen, with its key, the file it came from and the reminder, all inside the image
/* The map over the whole screen where the browser allows it, and over the whole page where it does not. Escape leaves it. */
function bigMap(on) {
  S.mapBig = on;
  const d = document, done = () => { d.body.classList.toggle("bigmap", !!S.mapBig); if (S.view === "page") { redo.map(); if (!S.mapBig) Page.go("map"); } };
  if (on && d.fullscreenEnabled && !d.fullscreenElement) d.documentElement.requestFullscreen().then(done, done);
  else if (!on && d.fullscreenElement) d.exitFullscreen().then(done, done);
  else done();
}
if (typeof document !== "undefined") {
  document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement && S.mapBig) { S.mapBig = false; document.body.classList.remove("bigmap"); } if (S.view === "page") { redo.map(); if (!S.mapBig) Page.go("map"); } });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && S.mapBig && !document.fullscreenElement && !cardUp() && !$("poll-dialog").open) bigMap(false); });
}
function savePicture() {
  const G = S.geo, src = $("map")._view, PW = 1600, M = 40, mw = PW - 2 * M, mh = Math.round(mw * src.h / src.w), HEAD = 96, check = S.mode === "check";
  const three = ctl3 && src.three ? ctl3 : null;
  const lines = [coverLine() + " " + leftLine(), W.map_area_note, ...(check ? [W.key_sd_note] : []), W.mark_means];
  if (three) lines.unshift(Map3d.heightWords() + ". " + (Map3d.shareHeight() ? W.key3_sides_ramp + " " + W.key3_level + "." : Map3d.isPile(Map3d.heightNow()) ? "" : W.key3_sides));
  const c = document.createElement("canvas"), g = c.getContext("2d");
  g.font = "22px Inter, system-ui, sans-serif";
  const wrapText = (text) => { const out = []; let line = ""; for (const word of text.split(/\s+/).filter(Boolean)) { const next = line ? line + " " + word : word; if (g.measureText(next).width > mw && line) { out.push(line); line = word; } else line = next; } if (line) out.push(line); return out; };
  const body = lines.flatMap(wrapText);
  // the key's entries are measured first, so that the picture is made tall enough for all of them
  g.font = "20px Inter, system-ui, sans-serif";
  const KEYROW = 34, swatch = (w, draw) => ({w, draw});
  const bar = (stops) => swatch(192, (x, y) => { const gr = g.createLinearGradient(x, 0, x + 180, 0); stops.forEach((s, i) => gr.addColorStop(i / (stops.length - 1), s)); g.fillStyle = gr; g.fillRect(x, y - 11, 180, 22); });
  const square = (fill) => swatch(30, (x, y) => { g.fillStyle = fill(); g.fillRect(x, y - 10, 20, 20); g.strokeStyle = FAINT; g.lineWidth = 1; g.strokeRect(x + 0.5, y - 9.5, 19, 19); });
  const entries = [
    check ? {name: "scale", parts: [W.key_check_scale, bar(Array.from({length: 9}, (_, i) => grey(FAR * i / 8))), t("key_check_scale_far", {far: FAR})]}
      : {name: "scale", parts: [t("key_vote_b", {first: optName(S.mapQ, 0)}), bar(rampStops()), t("key_vote_a", {second: optName(S.mapQ, 1)})]},
    {name: "marked", parts: [swatch(28, (x, y) => { g.strokeStyle = INK; g.lineWidth = 2.5; g.beginPath(); g.arc(x + 9, y, 8, 0, 2 * Math.PI); g.stroke(); }), W.key_marked]},
    src.badges ? {name: "several", parts: [swatch(30, (x, y) => { g.fillStyle = INK; g.beginPath(); g.arc(x + 10, y, 10, 0, 2 * Math.PI); g.fill(); }), W.key_several]} : null,
    {name: "hatch", parts: [square(() => hatchOf(g)), check ? W.key_unchecked : W.key_no_result]},
    G.join.shapesLeft.length ? {name: "no_poll", parts: [square(() => PAPER), W.key_no_poll]} : null,
  ].filter(Boolean);
  const keyRows = [[]]; let used = 0;
  for (const e of entries) {
    e.w = e.parts.reduce((n, p) => n + (typeof p === "string" ? g.measureText(p).width + 12 : p.w), 0) + 12;
    if (used && used + e.w > mw) { keyRows.push([]); used = 0; }
    keyRows[keyRows.length - 1].push(e); used += e.w;
  }
  const FOOT = 52 + keyRows.length * KEYROW + body.length * 30 + 20;
  c.width = PW; c.height = HEAD + mh + FOOT;
  g.fillStyle = PAPER; g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = INK; g.textBaseline = "top"; g.font = "600 30px Inter, system-ui, sans-serif";
  g.fillText(W.app + " · " + (check ? W.pic_check : t("pic_vote", {q: qname(S.mapQ), first: optName(S.mapQ, 0)})), M, 22);
  g.font = "20px Inter, system-ui, sans-serif"; g.fillStyle = INK2;
  g.fillText(stampText(), M, 62);
  g.save(); g.translate(M, HEAD);
  let drawn;
  if (three) { const shot = three.picture(mw, mh); g.drawImage(shot.canvas, 0, 0); drawn = drawMarks(g, shot.points, shot.focus, shot.scale); }
  else drawn = paint(g, mw, mh, {cx: G.view.cx, cy: G.view.cy, k: G.view.k * mw / src.w}, mw / src.w);
  g.restore();
  g.strokeStyle = FAINT; g.lineWidth = 1; g.strokeRect(M + 0.5, HEAD + 0.5, mw - 1, mh - 1);
  // the key: every entry the screen's key has, on as many rows as they need
  g.font = "20px Inter, system-ui, sans-serif"; g.textBaseline = "middle";
  keyRows.forEach((row, r) => {
    let x = M; const y = HEAD + mh + 26 + r * KEYROW;
    for (const entry of row) { for (const part of entry.parts) { if (typeof part === "string") { g.fillStyle = INK2; g.fillText(part, x, y); x += g.measureText(part).width + 12; } else { part.draw(x, y); x += part.w; } } x += 12; }
  });
  cv_picture = {w: c.width, h: c.height, keyRows: keyRows.map((row) => row.map((e) => e.name)), marks: drawn.length, rings: drawn.reduce((n, m) => n + m.list.length, 0), badges: drawn.filter((m) => m.list.length > 1).map((m) => m.list.length).sort((a, b) => b - a)};
  g.textBaseline = "top"; g.font = "22px Inter, system-ui, sans-serif"; g.fillStyle = INK;
  body.forEach((line, i) => g.fillText(line, M, HEAD + mh + 28 + keyRows.length * KEYROW + i * 30));
  c.toBlob((blob) => saveFile(baseName() + (three ? "_map_3d.png" : "_map.png"), blob, "image/png"), "image/png");
}

return {take, rejoin, settle, draw, joinScreen, focus: () => { if (repin) repin(); }, mapSize, coverWords: () => coverLine(), leftWords: () => leftLine(), inDoubt, paint, drawMarks, markAt, mainShape, shapeLabel, severalTip, sameSpot, savePicture, lastPicture: () => cv_picture, NO_POLL, NO_NUMBERS};
})();
VIEWS.join = Map2d.joinScreen;
