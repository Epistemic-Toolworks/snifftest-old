"""Germany, Bremen (Land Bremen: the two electoral areas Bremen and Bremerhaven), Buergerschaft (Landtag) elections of 14 May 2023 and 26 May 2019,
party votes by Ortsteil (district) and by kind of vote (Urnenwahl = ballot box, Briefwahl = postal), from the statistics office's booklets
(Statistische Mitteilungen 126 and 123, PDF). arg: "de-hb-2023-05-14" (default) or "de-hb-2019-05-26".
Files: Heft126.pdf / Heft123.pdf in the vote's folder. The booklets give NO results by polling district (Wahlbezirk): the lowest level is the Ortsteil, each split
into Urnenwahl and Briefwahl (postal votes counted by the voter's own Ortsteil). The reader runs `pdftotext -bbox` (poppler) on the file and rebuilds the rows from word positions:
  Tabelle 10 (Wahlbereich Bremen) and Tabelle 14 (Wahlbereich Bremerhaven): "Gueltige Stimmen" per party, per Ortsteil, for Urnenwahl / Briefwahl / Zusammen / Listenstimmen / Personenstimmen.
  Tabelle 9 and 13: Wahlberechtigte (registered) and Waehler/-innen (voters) per Ortsteil and kind of vote (same rows).
Kind: lists. One contest "lists", ref None. Every voter has FIVE votes, cumulated on candidates or given to a party list, so the counts are whole VOTES, not voters. Options = the parties, each
the party's "Zusammen" figure (list votes + personal votes) in the booklet's order (Bremen's parties, then those Bremerhaven's ballot had that Bremen's did not). A party not on one area's
ballot is NaN there (never 0). "-" in a printed cell (a party on the ballot with no votes) is 0. The Listenstimmen / Personenstimmen lines are parts of Zusammen, not options.
Poll = one row = one Ortsteil x Urnenwahl or Briefwahl, where the booklet prints that line (a few Ortsteile have no Briefwahl line of their own: their postal votes are counted under a neighbouring one,
as the booklet's row heading says). Stadtteil, Stadtbezirk and Wahlbereich subtotal lines and the Ortsteile "see OT ..." (no line of their own) are dropped. Id = area code (HB/BHV), Ortsteil number, U or B.
Municipality: the Stadtteil (first two digits of the Ortsteil number). Type of poll: Urnenwahl or Briefwahl. Ballot style: the area (HB or BHV).
Turnout: NOT handed over. The booklet does give registered and voters (Tabelle 9/13) on the same rows, and the reader reads them (kept in facts), but with five votes a voter the valid votes are about 4.8 times the
voters at every row, so turnout.py columns prints LOOKS WRONG (middle ratio 4.81 in 2023, 4.86 in 2019); the column is not handed over. In the 2023 booklet the PDF's page 58 (printed page 55 of Tabelle 9) is blank: the Wahlberechtigte/Waehler lines of the Ortsteile 423 to 445
are not in the file; those rows get NaN (not guessed).
Totals: facts compares the sum of the rows with Tabelle 3 (Wahlbereich Bremen, Bremerhaven, Land Bremen: "Zusammen" per party, Urnenwahl / Briefwahl, in the same booklet) and with the Stadtteil and Stadtbezirk lines of Tabelle 10/14."""
import re
import subprocess
from pathlib import Path

import numpy as np

NAME = "de-hb-2023-05-14"
FILES = {
    "de-hb-2023-05-14": dict(pdf="Heft126.pdf", hb=(list(range(62, 83, 2)), list(range(63, 84, 2))), bhv=[105, 106, 107], t9=list(range(53, 61)), t13=[102, 103, 104],
                             hbp=["CDU", "SPD", "GRÜNE", "DIE LINKE", "FDP", "BIW", "Die PARTEI", "dieBasis", "GFA", "MLPD", "MERA25", "ÖDP",
                                  "Partei für schulmedizinische Verjüngungsforschung", "Tierschutzpartei", "Volt"],
                             bhvp=["CDU", "SPD", "GRÜNE", "DIE LINKE", "FDP", "BIW", "PIRATEN", "ÖDP"], t3=(1732, 2000)),
    "de-hb-2019-05-26": dict(pdf="Heft123.pdf", hb=(list(range(80, 101, 2)), list(range(81, 102, 2))), bhv=[125, 126, 127], t9=list(range(71, 79)), t13=[122, 123, 124],
                             hbp=["SPD", "CDU", "GRÜNE", "DIE LINKE", "FDP", "AfD", "BIW", "Die PARTEI", "PIRATEN", "BGE", "FREIE WÄHLER", "MENSCHLICHE WELT", "Die Humanisten", "V-Partei³"],
                             bhvp=["SPD", "CDU", "GRÜNE", "DIE LINKE", "FDP", "AfD", "BIW", "PIRATEN", "DIE RECHTE", "FREIE WÄHLER", "WIR"], t3=(3964, 4192)),
}
LABELS = ("Urnenwahl", "Briefwahl", "Zusammen", "Listenstimmen", "Personenstimmen")
HEAD = ("Ortsteil", "Stadtteil", "Stadtbezirk", "Wahlbereich", "Land")


def _pages(pdf):
    t = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8")
    out = []
    for pg in t.split("<page ")[1:]:
        out.append([(float(a), float(b), float(c), float(d), w) for a, b, c, d, w in
                    re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', pg)])
    return out


def _rows(ws, tol=2.0):
    ws = sorted(ws, key=lambda w: (w[1], w[0]))
    R = []
    for w in ws:
        if R and abs(R[-1][0] - w[1]) < tol:
            R[-1][1].append(w)
        else:
            R.append([w[1], [w]])
    return [(y, sorted(r)) for y, r in R]


def _numbers(words):
    """thousands groups ("5 237") are separate words a space apart; '-' is 0, 'x' is not applicable."""
    out = []; prev = None
    for w in words:
        t = w[4]
        if re.fullmatch(r"\d+", t):
            if prev is not None and len(t) == 3 and re.fullmatch(r"\d{1,3}", out[-1]) and w[0] - prev[2] < 3.6:
                out[-1] += t; prev = w; continue
            out.append(t); prev = w
        elif t == "-":
            out.append("0"); prev = None
        elif t == "x" or re.fullmatch(r"\d+,\d", t):
            out.append(t); prev = None
        else:
            prev = None
    return out


def _page_rows(ws, side):
    res = []
    lab_x = min(w[0] for w in ws if w[4] in ("Urnenwahl", "Briefwahl", "Zusammen")) if side == "B" else 100
    for y, r in _rows(ws):
        if y < 170:
            continue
        if r[0][4] in HEAD and (len(r) < 3 or r[1][4].isdigit()):
            res.append((" ".join(w[4] for w in r), [])); continue
        if side == "A":
            lab = [w for w in r if w[0] < 100]; val = [w for w in r if w[0] >= 100]
        else:
            lab = [w for w in r if w[0] >= lab_x - 0.5]; val = [w for w in r if w[0] < lab_x - 0.5]
        t = " ".join(w[4] for w in lab)
        if t in LABELS:
            res.append((t, _numbers(sorted(val))))
    return res


def _table(P, pagesA, pagesB=None):
    out = []
    for k, na in enumerate(pagesA):
        a = _page_rows(P[na - 1], "A")
        if pagesB:
            b = _page_rows(P[pagesB[k] - 1], "B")
            assert len(a) == len(b), (na, len(a), len(b))
            for x, y in zip(a, b):
                assert x[0] == y[0] or (x[0].split()[0] in HEAD and x[0].split()[:2] == y[0].split()[:2]), (na, x[0], y[0])
            rows = [(x[0], x[1] + y[1]) for x, y in zip(a, b)]
        else:
            rows = a
        for t, v in rows:
            if t.split()[0] in HEAD:
                out.append([t, {}])
            else:
                out[-1][1][t] = v
    return out


def _num(s):
    return int(s.replace(" ", ""))


def _t3(L, start, end):
    """Tabelle 3 (same booklet): per area, the 'Zusammen' lines (Urnenwahl, Briefwahl, Insgesamt) of each party in order, and valid votes in total."""
    sec = None; res = {}
    for l in L[start - 1:end]:
        m = re.search(r"Tabelle 3\.\d\s+(Wahlbereich \w+|Land Bremen)", l)
        if m:
            sec = m.group(1); res[sec] = {"zus": [], "ins": None}; continue
        s = l.strip()
        if sec and s.startswith("Zusammen"):
            n = re.findall(r"\d{1,3}(?: \d{3})*(?:,\d+)?", s[8:])
            if len(n) >= 5:
                res[sec]["zus"].append([_num(n[0]), _num(n[2]), _num(n[4])])
        if sec and re.match(r"Insgesamt\s+Personenstimmen", s) is None and re.match(r"^Insgesamt\s+\d", s):
            n = re.findall(r"\d{1,3}(?: \d{3})*(?:,\d+)?", s[9:])
            res[sec]["ins"] = [_num(n[0]), _num(n[2]), _num(n[4])]
    return res


def read(root, arg=NAME):
    arg = arg or NAME
    cfg = FILES[arg]
    d = Path(root) / arg
    P = _pages(d / cfg["pdf"])
    hb = _table(P, *cfg["hb"]); bhv = _table(P, cfg["bhv"])
    t9 = _table(P, cfg["t9"]); t13 = _table(P, cfg["t13"])
    opts = list(cfg["hbp"]) + [p for p in cfg["bhvp"] if p not in cfg["hbp"]]
    areas = [("HB", hb, cfg["hbp"], t9), ("BHV", bhv, cfg["bhvp"], t13)]
    ids, muni, grp, style, rows, reg, vot = [], [], [], [], [], [], []
    dropped = {"Stadtteil / Stadtbezirk subtotal headings": 0, "Ortsteil headings with no line of their own": 0, "Zusammen / Listenstimmen / Personenstimmen lines (not rows)": 0}
    row_sum_bad = []; zus_bad = []; stt_bad = []; lone_all = []
    for ar, tab, plist, tt in areas:
        reg_vot = {}
        for h, dd in tt:
            p = h.split()
            if p[0] in ("Ortsteil", "Stadtteil") and dd and "Urnenwahl" in dd:
                for k in ("Urnenwahl", "Briefwahl"):
                    if k in dd:
                        n = dd[k]
                        reg_vot[(p[1], k)] = (float(_num(n[0])), float(_num(n[1])))
        has_ot = {h.split()[1][:2] for h, dd in tab if h.split()[0] == "Ortsteil" and dd}
        lone = {h.split()[1] for h, dd in tab if h.split()[0] == "Stadtteil" and dd and h.split()[1] not in has_ot}
        lone_all += [(ar, c) for c in sorted(lone)]
        parts = {}                                   # Stadtteil sums to compare with the Stadtteil lines
        stt_lines = {}
        for h, dd in tab:
            p = h.split()
            if p[0] == "Stadtteil" and dd:
                stt_lines[p[1]] = dd
                if p[1] in lone:                      # a Stadtteil with no Ortsteil line of its own: its own line is the lowest level
                    dd = dd; code = p[1]
                else:
                    continue
            elif p[0] != "Ortsteil":
                dropped["Stadtteil / Stadtbezirk subtotal headings"] += 1; continue
            if not dd:
                dropped["Ortsteil headings with no line of their own"] += 1; continue
            if p[0] == "Ortsteil":
                code = p[1]
            assert all(len(dd[k]) == len(plist) + 1 for k in ("Urnenwahl", "Zusammen")), (h, {k: len(v) for k, v in dd.items()})
            kinds = [k for k in ("Urnenwahl", "Briefwahl") if k in dd]
            for k in kinds:
                v = [_num(x) for x in dd[k]]
                if sum(v[1:]) != v[0]:
                    row_sum_bad.append((ar, code, k))
                dropped["Zusammen / Listenstimmen / Personenstimmen lines (not rows)"] += 0
                row = [np.nan] * len(opts)
                for pn, x in zip(plist, v[1:]):
                    row[opts.index(pn)] = float(x)
                ids.append(f"{ar}-{code}-{k[0]}"); muni.append(f"{ar}-{code[:2]}"); grp.append(k); style.append(ar); rows.append(row)
                rv = reg_vot.get((code, k), (np.nan, np.nan))
                reg.append(rv[0]); vot.append(rv[1])
            z = [_num(x) for x in dd["Zusammen"]]
            sm = [sum(_num(dd[k][i]) for k in kinds) for i in range(len(plist) + 1)]
            if sm != z:
                zus_bad.append((ar, code))
            parts.setdefault(code[:2], np.zeros(len(plist) + 1, int))
            parts[code[:2]] += np.array(z)
        for s, dd in stt_lines.items():
            z = np.array([_num(x) for x in dd["Zusammen"]])
            if s in lone:
                continue
            if s not in parts or not np.array_equal(parts[s], z):
                stt_bad.append((ar, s))
    V = np.array(rows, float)
    n = len(ids)
    assert len(set(ids)) == n
    # Tabelle 3 of the same booklet (text layout of the same PDF)
    L = subprocess.run(["pdftotext", "-layout", str(d / cfg["pdf"]), "-"], capture_output=True, check=True).stdout.decode("utf-8").split("\n")
    t3 = _t3(L, *cfg["t3"])
    cmp3 = {}
    for ar, name, plist in (("HB", "Wahlbereich Bremen", cfg["hbp"]), ("BHV", "Wahlbereich Bremerhaven", cfg["bhvp"])):
        m = np.array([s == ar for s in style])
        U = np.array([g == "Urnenwahl" for g in grp]) & m
        B = np.array([g == "Briefwahl" for g in grp]) & m
        z = t3[name]["zus"]
        mism = {}
        for i, pn in enumerate(plist):
            j = opts.index(pn)
            got = [int(np.nansum(V[U, j])), int(np.nansum(V[B, j])), int(np.nansum(V[m, j]))]
            if got != z[i]:
                mism[pn] = (got, z[i])
        cmp3[name] = {"parties_compared": len(plist), "booklet_parties_found": len(z), "differences_(rows_sum, Tabelle_3: urn, postal, all)": mism}
    facts = {"rows_in_file": n, "polls": n, "polls_by_type": {t: grp.count(t) for t in ("Urnenwahl", "Briefwahl")}, "polls_by_area": {a: style.count(a) for a in ("HB", "BHV")},
             "parties": len(opts), "valid_votes": float(np.nansum(V)), "rows_dropped": dropped, "stadtteile_used_as_a_row_because_no_Ortsteil_line_of_their_own": [f"{a}-{c}" for a, c in lone_all],
             "rows_where_parties_do_not_add_to_Gueltige_Stimmen": row_sum_bad, "Ortsteile_where_Urnen_plus_Brief_differ_from_Zusammen": zus_bad,
             "Stadtteile_where_Ortsteile_differ_from_the_Stadtteil_line": stt_bad, "compared_with_Tabelle_3_of_the_same_booklet": cmp3,
             "registered_voters_rows_missing": int(np.isnan(np.array(reg)).sum()),
             "registered_voters_read_not_handed_over": {"registered_sum": float(np.nansum(reg)), "voters_sum": float(np.nansum(vot))}}
    return {"name": arg, "tested_on": "Germany, Land Bremen, Buergerschaft (Landtag) " + ("14 May 2023" if "2023" in arg else "26 May 2019") +
            ", party votes by Ortsteil and Urnenwahl/Briefwahl (booklet tables, not polling districts)", "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}

