"use strict";
/* "About this page" (a link in the foot): the version and build code, and what this browser allows, found out by trying it.
   Every feature asks here before it starts. */
const Probe = {
  run() {
    const cap = {worker: false, webgl: false, save: false, print: typeof window.print === "function", csp: (() => { const m = document.querySelector('meta[http-equiv="Content-Security-Policy"]'), rule = m ? m.getAttribute("content") || "" : ""; const d = new Map(rule.split(";").map((x) => x.trim().split(/\s+/)).filter((x) => x[0]).map((x) => [x[0], x.slice(1)])), only = (k, ok) => d.has(k) && d.get(k).length > 0 && d.get(k).every(ok), hash = (v) => /^'sha256-[A-Za-z0-9+/=]+'$/.test(v);
      return [...d.keys()].every((k) => ["default-src", "script-src", "style-src", "img-src", "font-src", "worker-src", "base-uri", "form-action"].includes(k)) && only("default-src", (v) => v === "'none'") && only("script-src", hash) && only("style-src", hash)
        && only("img-src", (v) => v === "data:" || v === "blob:") && only("font-src", (v) => v === "data:") && only("worker-src", (v) => v === "blob:") && only("base-uri", (v) => v === "'none'") && only("form-action", (v) => v === "'none'"); })(), full: FLAVOUR === "full"};
    try { cap.save = typeof Blob === "function" && typeof URL.createObjectURL === "function" && "download" in document.createElement("a"); } catch (e) { cap.save = false; }
    try { const c = document.createElement("canvas"); cap.webgl = !!(c.getContext("webgl2") || c.getContext("webgl")); } catch (e) { cap.webgl = false; }
    try {
      if (typeof Worker === "function") {
        const url = URL.createObjectURL(new Blob(["postMessage(1)"], {type: "text/javascript"})), w = new Worker(url);
        cap.worker = true;   // until the browser says otherwise
        w.onmessage = () => { w.terminate(); URL.revokeObjectURL(url); };
        w.onerror = () => { cap.worker = false; w.terminate(); Probe.refresh(); };
      }
    } catch (e) { cap.worker = false; }
    return cap;
  },
  /* Run the practice file from start to finish and count the planted mistakes that come back. */
  practice() {
    const text = $("data-practice").textContent.replace(/^\n/, ""), planted = data("data-planted");
    const rd = Read.read(text, "practice"), T = Checks.prepare(rd), R = Sniff.run(T, {far: FAR});
    const marked = new Set(R.marked.map((r) => T.units[r.u] + "\u0000" + T.questions[r.j])), want = planted.map(([p, q]) => p + "\u0000" + q);
    const found = want.filter((k) => marked.has(k)).length;
    return {found, of: want.length, extra: marked.size - found};
  },
  refresh() { if ($("computer-dialog").open) Probe.open(); },
  open() {
    const d = $("computer-dialog"), c = S.cap, line = (ok, what, no) => el("tr", {class: ok ? "ok" : "no"}, el("td", {class: "mark"}, ok ? "✓" : "–"), el("td", {}, what), el("td", {}, ok ? W.pc_ok : no || W.pc_no));
    const result = el("p", {id: "practice-result"});
    d.replaceChildren();       // add() leaves out what is not there; the browser's own replaceChildren would print the word "null"
    add(d, el("button", {class: "close", onclick: () => d.close()}, W.btn_close), el("h2", {}, W.pc_h), el("p", {class: "note"}, W.pc_intro),
      el("table", {class: "caps", id: "caps"},
        line(true, W.pc_file), line(c.save, W.pc_save), line(c.print, W.pc_print), line(c.worker, W.pc_worker, W.pc_worker_no),
        line(c.full, W.pc_map, W.pc_map_core), line(c.full && c.webgl, W.pc_webgl, c.full ? W.pc_webgl_no : W.pc_webgl_core),
        el("tr", {class: c.csp ? "ok" : "no"}, el("td", {class: "mark"}, c.csp ? "✓" : "–"), el("td", {}, W.pc_net), el("td", {}, c.csp ? W.pc_net_blocked : W.pc_net_open))),
      el("div", {class: "actions"}, el("button", {class: "primary", id: "run-practice", onclick: () => {
        try { const r = Probe.practice(), good = r.found === r.of && r.extra === 0; result.className = good ? "good" : "bad"; result.replaceChildren(el("b", {}, t("pc_practice_result", {found: r.found, of: r.of, extra: r.extra})), " ", good ? W.pc_practice_good : W.pc_practice_bad); }
        catch (e) { result.className = "bad"; result.textContent = W.pc_practice_bad + " (" + e.message + ")"; }
      }}, W.pc_practice)), result,
      el("p", {class: "note", id: "about-version"}, t("pc_version", {version: VERSION, built: BUILT, build: BUILD, flavour: c.full ? W.pc_flavour_full : W.pc_flavour_core})),
      S.src && !S.practice ? el("p", {class: "note mono", id: "about-file"}, t("rev_file", {file: S.src.name, when: S.src.readAt, print: S.src.fingerprint, rows: fmt(S.src.rows)})) : null);
    if (!d.open) d.showModal();
  },
};
