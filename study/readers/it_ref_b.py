"""Italy, referendums (Eligendo open data, Ministero dell'Interno), same rules as it_ref.py, for more votes. arg (the data folder):
  it-nat-2026-03-22  constitutional referendum on the judiciary ("ordinamento giurisdizionale e istituzione della Corte disciplinare"), 22-23 Mar 2026
  it-nat-2022-06-12  five abrogative referendums on justice, 12 Jun 2022
  it-nat-2020-09-20  constitutional referendum on cutting the number of parliamentarians, 20-21 Sep 2020
  it-nat-2016-12-04  constitutional referendum on the Renzi-Boschi reform, 4 Dec 2016
  it-nat-2016-04-17  abrogative referendum on the duration of offshore drilling permits, 17 Apr 2016
Files: referendum-<date>.zip in each folder.
2026: Referendum2026_OpenData_LivSez.csv (SECTIONS; ';' separated, a title line first, then the header) is the poll file: one row per section,
poll = REG|PROV|COM|SEZ (61,421 sections in 7,874 comuni; no repeated key). 21 comuni of the 7,895 in Referendum2026_OpenData_LivComune.csv have no
section rows; their comune row is the lowest unit published for them and stays as a poll of its own (id "COMUNE|REG|PROV|COM"), so the polls add up to the
publisher's comune rows. The 181 rows of Referendum2026_OpenData_EsteroNazione.csv (one per nation abroad, id "ESTERO|RIPARTIZIONE|NAZIONE", including
rows with 0 electors and 0 votes) are polls of their own. Second answer = VOTIVALIDI - VOTISI ("No"); blanks (SKBIANCHE) are not an answer.
2022: the comune CSVs "12062022_ReferendumItalia_ Scrutini_quesitoN.csv" (latin-1, ';'): one row per comune per question (7,903 comuni, no repeated key),
poll = REGIONE|PROVINCIA|COMUNE; votes VOTI_SI / VOTI_NO; plus 177 abroad polls (nation or circoscrizione) of 12062022_ReferendumEstero_Scrutini.xlsx
(id "ESTERO|RIPARTIZIONE|NAZIONE"; VOTIVALIDISI / VOTIVALIDINO). Questions Q1..Q5 = the five NUM_REFERENDUM.
2020 and 2016: one text file referendum-<date>.txt (';' separated, quoted), one row per comune and question; poll = REGIONE|PROVINCIA|COMUNE; votes
NUMVOTISI / NUMVOTINO. No abroad file is in these zips (so abroad voters are not in the table); Q1 only.
Options: "Si" first, "No" second. Contests Q1.. in the file's question order; ref: Q1 -> Q2 and every other question -> Q1 where there are several
questions, None for a single question. Type of poll: no column in any file: "all"; style "all". Municipality = province (PROV; abroad: RIPARTIZIONE; a
comune-only row of 2026: its province). Kind: questions. No total rows exist in the files; none dropped.
facts: sums, repeated keys, and the comparison with the publisher's totals where the zip has them: 2022 = 12062022_ReferendumItaliaPiuEstero_Scrutini.xlsx
(Italy plus abroad, per question: valid votes, Si, No); 2026 = the sections' sums against the publisher's own comune rows (and the 21 comuni without
sections); 2020 and 2016 = the zips hold no totals and the Eligendo result pages were refused earlier (HTTP 403), so facts holds sums only."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

WHAT = {
    "it-nat-2026-03-22": "Italy, constitutional referendum on the judiciary, 22-23 March 2026, by section (plus comuni without sections, plus abroad by nation)",
    "it-nat-2022-06-12": "Italy, five abrogative referendums, 12 June 2022, by comune (plus abroad by nation)",
    "it-nat-2020-09-20": "Italy, constitutional referendum on the number of parliamentarians, 20-21 September 2020, by comune",
    "it-nat-2016-12-04": "Italy, constitutional referendum, 4 December 2016, by comune (Italy only)",
    "it-nat-2016-04-17": "Italy, referendum on offshore drilling permits, 17 April 2016, by comune",
}


def _csv(b, **k):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(b), encoding=enc, dtype=str, **k)
        except UnicodeDecodeError:
            pass
    raise ValueError("encoding")


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def _assemble(arg, frames, facts):
    """frames: list of (question label, DataFrame id, muni, si, no)"""
    ids = list(pd.unique(pd.concat([f[1].id for f in frames])))
    pos = {x: i for i, x in enumerate(ids)}
    muni = {}
    for _, f in frames:
        muni.update(dict(zip(f.id, f.m)))
    contests = {}; turnout = {}
    for k, (q, f) in enumerate(frames):
        M = np.full((len(ids), 2), np.nan)
        r = f.id.map(pos).values
        M[r, 0] = f.si.values; M[r, 1] = f.no.values
        if "reg" in f.columns and "vot" in f.columns:  # the file's own electors and voters cells for this question, per poll
            tr = {"registered": np.full(len(ids), np.nan), "voters": np.full(len(ids), np.nan)}
            tr["registered"][r] = f.reg.values; tr["voters"][r] = f.vot.values
            turnout[f"Q{k + 1}"] = tr
        contests[f"Q{k + 1}"] = {"opts": ["Si", "No"], "V": M, "ref": (None if len(frames) == 1 else ("Q2" if k == 0 else "Q1"))}
    n = len(ids)
    if len(turnout) == len(frames) == 1:
        turnout = next(iter(turnout.values()))
    out = {"turnout": turnout} if turnout else {}
    return {**out, "name": arg, "tested_on": WHAT[arg], "kind": "questions", "ids": ids, "muni": [str(muni[i]) for i in ids], "grp": ["all"] * n, "style": ["all"] * n,
            "contests": contests, "facts": facts}


def read(root, arg="it-nat-2026-03-22"):
    d = Path(root) / arg
    zname = "referendum-" + arg[-10:].replace("-", "") + ".zip"
    z = zipfile.ZipFile(d / zname)
    facts = {"rows_dropped": 0}
    if arg == "it-nat-2026-03-22":
        P = "referendum-20260322/"
        s = _csv(z.read(P + "Referendum2026_OpenData_LivSez.csv"), sep=";", skiprows=1).iloc[:, :10]
        c = _csv(z.read(P + "Referendum2026_OpenData_LivComune.csv"), sep=";", skiprows=1)
        e = _csv(z.read(P + "Referendum2026_OpenData_EsteroNazione.csv"), sep=";", skiprows=1).iloc[:, :8]
        for df in (s, c, e):
            for k in ("VOTIVALIDI", "VOTISI", "ELETTORITOTALI", "NUMVOTANTITOTALI"):
                df[k] = _num(df[k])
        s["id"] = s.REG + "|" + s.PROV + "|" + s.COM + "|" + s.SEZ; s["m"] = s.PROV
        sec_comuni = set(zip(s.REG, s.PROV, s.COM))
        c["has"] = [(a, b, x) in sec_comuni for a, b, x in zip(c.REG, c.PROV, c.COM)]
        co = c[~c.has].copy(); co["id"] = "COMUNE|" + co.REG + "|" + co.PROV + "|" + co.COM; co["m"] = co.PROV
        e["id"] = "ESTERO|" + e.RIPARTIZIONE + "|" + e.NAZIONE; e["m"] = e.RIPARTIZIONE
        a = pd.concat([x[["id", "m", "VOTIVALIDI", "VOTISI", "ELETTORITOTALI", "NUMVOTANTITOTALI"]] for x in (s, co, e)], ignore_index=True)
        a["si"] = a.VOTISI; a["reg"] = a.ELETTORITOTALI; a["vot"] = a.NUMVOTANTITOTALI; a["no"] = a.VOTIVALIDI - a.VOTISI
        g = s.groupby(["REG", "PROV", "COM"])[["VOTIVALIDI", "VOTISI"]].sum().reset_index().merge(c, on=["REG", "PROV", "COM"], suffixes=("_sec", "_com"))
        facts.update({"section_rows": int(len(s)), "repeated_section_keys": int(s.id.duplicated().sum()), "comuni_with_sections": int(len(g)), "comuni_in_comune_file": int(len(c)),
                      "comuni_without_sections_kept_as_comune_polls": int(len(co)), "comune_polls_valid_votes": float(co.VOTIVALIDI.sum()), "abroad_polls": int(len(e)),
                      "comuni_whose_section_sums_differ_from_the_publishers_comune_row": int(((g.VOTIVALIDI_sec != g.VOTIVALIDI_com) | (g.VOTISI_sec != g.VOTISI_com)).sum()),
                      "valid_votes_sections": float(s.VOTIVALIDI.sum()), "valid_votes_publisher_comune_file": float(c.VOTIVALIDI.sum()),
                      "valid_votes_in_table": float(a.VOTIVALIDI.sum()), "si_in_table": float(a.si.sum()), "no_in_table": float(a.no.sum()),
                      "publisher_comune_rows_Si": float(c.VOTISI.sum()), "publisher_abroad_rows_Si": float(e.VOTISI.sum()),
                      "abroad_rows_with_zero_valid_votes": int((e.VOTIVALIDI == 0).sum())})
        return _assemble(arg, [("Q1", a[["id", "m", "si", "no", "reg", "vot"]])], facts)
    if arg == "it-nat-2022-06-12":
        frames = []; tot = {}
        ab = pd.read_excel(io.BytesIO(z.read("12062022_ReferendumEstero_Scrutini.xlsx")), dtype=object)
        for q in range(1, 6):
            c = _csv(z.read(f"12062022_ReferendumItalia_ Scrutini_quesito{q}.csv"), sep=";")
            c["id"] = c.REGIONE + "|" + c.PROVINCIA + "|" + c.COMUNE; c["m"] = c.PROVINCIA
            c["si"] = _num(c.VOTI_SI); c["no"] = _num(c.VOTI_NO)
            x = ab[ab.NUMREFERENDUM.astype(int) == q].copy()
            x["id"] = "ESTERO|" + x.RIPARTIZIONE.astype(str) + "|" + x.NAZIONE.astype(str); x["m"] = x.RIPARTIZIONE.astype(str)
            x["si"] = _num(x.VOTIVALIDISI); x["no"] = _num(x.VOTIVALIDINO)
            c["reg"] = _num(c.ELETTORI); c["vot"] = _num(c.VOTANTI); x["reg"] = _num(x.ELETTORITOTALI); x["vot"] = _num(x.NUMVOTANTITOTALI)
            f = pd.concat([c[["id", "m", "si", "no", "reg", "vot"]], x[["id", "m", "si", "no", "reg", "vot"]]], ignore_index=True)
            frames.append((f"Q{q}", f))
            tot[q] = (float(f.si.sum()), float(f.no.sum()), int(c.id.duplicated().sum()), int(x.id.duplicated().sum()))
        off = pd.read_excel(io.BytesIO(z.read("12062022_ReferendumItaliaPiùEstero_Scrutini.xlsx")))
        diffs = {}
        for _, r in off.iterrows():
            q = int(r.NUMREFERENDUM)
            diffs[f"Q{q}"] = {"table_Si_No": (tot[q][0], tot[q][1]), "publisher_Si_No": (float(r.VOTIVALIDISI), float(r.VOTIVALIDINO)),
                              "differs": bool(tot[q][0] != float(r.VOTIVALIDISI) or tot[q][1] != float(r.VOTIVALIDINO))}
        facts.update({"comuni": int(frames[0][1].id.str.startswith("ESTERO").eq(False).sum()), "abroad_polls": int(frames[0][1].id.str.startswith("ESTERO").sum()),
                      "repeated_keys_per_question(domestic,abroad)": {q: (v[2], v[3]) for q, v in tot.items()},
                      "against_publisher_totals_file_ItaliaPiuEstero": diffs})
        return _assemble(arg, frames, facts)
    # 2020 and 2016: one txt file
    n = "referendum-" + arg[-10:].replace("-", "") + ".txt"
    c = _csv(z.read(n), sep=";")
    c.columns = [x.strip('"') for x in c.columns]
    c["id"] = c.REGIONE + "|" + c.PROVINCIA + "|" + c.COMUNE; c["m"] = c.PROVINCIA
    c["si"] = _num(c.NUMVOTISI); c["no"] = _num(c.NUMVOTINO); c["reg"] = _num(c.ELETTORI); c["vot"] = _num(c.VOTANTI)
    qs = sorted(c.NUM_REFERENDUM.unique(), key=int)
    frames = [(f"Q{i + 1}", c[c.NUM_REFERENDUM == q][["id", "m", "si", "no", "reg", "vot"]]) for i, q in enumerate(qs)]
    facts.update({"rows": int(len(c)), "comuni": int(c.id.nunique()), "repeated_keys": int(c.duplicated(["id", "NUM_REFERENDUM"]).sum()), "si": float(c.si.sum()), "no": float(c.no.sum()),
                  "blank_ballots_not_an_answer": float(_num(c.SCHEDE_BIANCHE).sum()), "rows_where_si_no_blank_exceed_voters": int((c.si + c.no + _num(c.SCHEDE_BIANCHE) > _num(c.VOTANTI)).sum()),
                  "publisher_totals": "none in the zip; Eligendo result pages refused earlier (HTTP 403); sums only"})
    return _assemble(arg, frames, facts)
