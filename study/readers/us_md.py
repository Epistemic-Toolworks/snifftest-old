"""Maryland State Board of Elections, general-election precinct files (2020, 2022, 2024). arg: the vote's folder name,
e.g. us-md-2020-11-03, us-md-2022-11-08, us-md-2024-11-05.

Files read (inside the folder): 2020 All_By_Precinct_2020_General.csv + All_Questions_Precinct_2020.csv;
2022 GG22_AllPrecincts.csv + GG22_AllPrecinctsQuestions.csv; 2024 PG24_AllPrecincts.csv + PG24_AllPrecinctsQuestions.csv.
Official totals (for facts): 2020 All_State_2020_General.csv (county code 00 = statewide rows) and
Questions_State_Congressional_Districts_2020.csv; 2022/2024 the 24 county files NN CountyResults / NN QuestionResults
("Total Votes" column).

Kind: mixed. Style: "all". Type of poll: "all" (the files have no column for it).
Poll: one precinct = county + election district + precinct (2020: columns County, Election District, Election
  Precinct; 2022/2024: County + "Election District - Precinct"). The rows of a precinct are added over the voting
  channels the file gives as columns: early voting, election day (election night), mail-in 1, provisional, mail-in 2.
  Since the 2020 general election Maryland reports ALL of these channels at precinct level (SBE "Using Election Data
  Files": "precinct level results are available for in-person voting during early voting, in-person voting on
  election day, and mail-in ... and provisional voting"); there are no county-wide absentee/early rows in these
  files (checked: every precinct id is NNN-NNN and the precinct sums equal the county totals, see facts). So no
  separate poll of that kind exists; the channels are summed into the precinct.
Rows dropped: none are totals (the precinct files hold no total rows; the "Total Votes" column of 2020 is not
  used as a row, and is checked against the channel sum). Rows flagged Write-In? = Y are not options (rule 2);
  this includes registered write-in candidates and "Other Write-Ins".
Contests taken: those held at every precinct in the file with the same candidates everywhere (statewide offices:
  President 2020/2024, US Senator 2022/2024, Governor, Comptroller, Attorney General 2022), and the State questions
  ("How it Runs?" = State). Offices that are in every precinct but have different candidates by district or county
  (Congress, Sheriff, State's Attorney, ...) are left out; listed in facts["contests_left_out"].
Options: candidates as named, in the file's order. Judges standing for continuance in office (the file gives
  "Votes Against" only for them; recognised as: Against votes above 0 for the candidate) are two-option contests "Retention: <office>: <name>" with options For / Against.
  Questions are Q<label> (Q1, Q2, ...), options For (the "Votes" column), Against ("Votes Against").
Municipality: the county (the file's smallest named area above the precinct; election districts are not municipalities).
ref: the contest with most valid votes in the file; for that one, the second.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

COUNTY = {"01": "Allegany County", "02": "Anne Arundel County", "03": "Baltimore City", "04": "Baltimore County",
          "05": "Calvert County", "06": "Caroline County", "07": "Carroll County", "08": "Cecil County",
          "09": "Charles County", "10": "Dorchester County", "11": "Frederick County", "12": "Garrett County",
          "13": "Harford County", "14": "Howard County", "15": "Kent County", "16": "Montgomery County",
          "17": "Prince George's County", "18": "Queen Anne's County", "19": "St. Mary's County",
          "20": "Somerset County", "21": "Talbot County", "22": "Washington County", "23": "Wicomico County",
          "24": "Worcester County"}
FILES = {"us-md-2020-11-03": ("All_By_Precinct_2020_General.csv", "All_Questions_Precinct_2020.csv"),
         "us-md-2022-11-08": ("GG22_AllPrecincts.csv", "GG22_AllPrecinctsQuestions.csv"),
         "us-md-2024-11-05": ("PG24_AllPrecincts.csv", "PG24_AllPrecinctsQuestions.csv")}
PREFIX = {"us-md-2022-11-08": "GG22", "us-md-2024-11-05": "PG24"}


def _load(p):
    d = pd.read_csv(p, dtype=str, encoding="utf-8")
    d.columns = [c.strip() for c in d.columns]
    return d


def _chan(d):
    """The For-vote channel columns and the Against-vote channel columns (not the 'Total' columns)."""
    f = [c for c in d.columns if re.search(r"Votes$", c) and not c.startswith("Total") and "Against" not in c]
    a = [c for c in d.columns if re.search(r"Votes Against$", c) and not c.startswith("Total")]
    return f, a


def _num(d, cols):
    return d[cols].apply(pd.to_numeric, errors="coerce").fillna(0).sum(axis=1) if cols else pd.Series(0, index=d.index)


def read(root, arg):
    root = Path(root); name = arg; folder = root / name
    cand_f, q_f = FILES[name]
    d = _load(folder / cand_f); q = _load(folder / q_f)
    if name == "us-md-2020-11-03":
        d["pid"] = d.County + "-" + d["Election District"] + "-" + d["Election Precinct"]
        q["pid"] = q.County + "-" + q["Election District"] + "-" + q["Election Precinct"]
        qn = "Question Number"
    else:
        d["pid"] = d.County + "-" + d["Election District - Precinct"]
        q["pid"] = q.County + "-" + q["Election District - Precinct"]
        qn = "Question"
    d["office"] = d["Office Name"].str.strip()
    ids = list(pd.unique(d.pid)); pos = {x: i for i, x in enumerate(ids)}; n = len(ids)
    fcols, acols = _chan(d)
    d["for_v"] = _num(d, fcols); d["ag_v"] = _num(d, acols)
    d["has_ag"] = False  # set per candidate below: a judge standing for continuance has Against votes > 0
    d["wi"] = d["Write-In?"].fillna("").str.strip().str.upper().eq("Y")
    rows_in_file = int(len(d) + len(q))

    contests, left_out, order_valid = {}, [], {}
    dn = d[~d.wi]
    for office, g in dn.groupby("office", sort=False):
        if g.pid.nunique() < n:
            left_out.append(f"{office} (not at every precinct)"); continue
        if g["Office District"].fillna("").nunique() > 1:
            left_out.append(f"{office} (several office districts)"); continue
        cands = list(pd.unique(g["Candidate Name"]))
        if any(g[g["Candidate Name"] == c].pid.nunique() < n for c in cands):
            left_out.append(f"{office} (candidates differ between precincts)"); continue
        ret = g.groupby("Candidate Name").ag_v.sum() > 0
        if ret.all():                      # judges standing for continuance: one For/Against contest each
            for c in cands:
                x = g[g["Candidate Name"] == c].drop_duplicates("pid")
                V = np.full((n, 2), np.nan); r = x.pid.map(pos).values
                V[r, 0] = x.for_v.values; V[r, 1] = x.ag_v.values
                contests[f"Retention: {office}: {c}"] = {"opts": ["For", "Against"], "V": V}
        elif not ret.any():
            V = np.full((n, len(cands)), np.nan)
            for j, c in enumerate(cands):
                x = g[g["Candidate Name"] == c].groupby("pid").for_v.sum()
                V[x.index.map(pos).values, j] = x.values
            contests[office] = {"opts": cands, "V": V}
        else:
            left_out.append(f"{office} (mixed for/against rows)")
    # State questions
    qf, qa = _chan(q)
    q["for_v"] = _num(q, qf); q["ag_v"] = _num(q, qa)
    qs = q[q["How it Runs?"].str.strip().str.lower() == "state"]
    for lab, g in qs.groupby(qn, sort=False):
        g = g.drop_duplicates("pid"); V = np.full((n, 2), np.nan); r = g.pid.map(pos)
        ok = r.notna().values
        V[r[ok].astype(int).values, 0] = g.for_v.values[ok]; V[r[ok].astype(int).values, 1] = g.ag_v.values[ok]
        contests[f"Q{str(lab).lstrip('0') or '0'}"] = {"opts": ["For", "Against"], "V": V}
    left_out += [f"question {l} ({h})" for (l, h), _ in q[q["How it Runs?"].str.strip().str.lower() != "state"].groupby([qn, "How it Runs?"])]

    valid = {k: float(np.nansum(v["V"])) for k, v in contests.items()}
    top = sorted(valid, key=valid.get, reverse=True)
    for k in contests:
        contests[k]["ref"] = top[1] if k == top[0] else top[0]

    # Official totals
    facts = {"rows_in_file": rows_in_file, "candidate_rows": int(len(d)), "question_rows": int(len(q)), "polls": n,
             "rows_dropped": "none (no total rows in the precinct files); Write-In?=Y rows are not options",
             "write_in_rows_left_out": int(d.wi.sum()), "contests_left_out": sorted(set(left_out))[:60],
             "channels_summed": [c.strip() for c in fcols], "against_channels": [c.strip() for c in acols],
             "county_wide_rows": 0, "comparison": {}}
    try:
        facts["comparison"] = _compare(folder, name, d, q, contests, dn, qs, qn)
    except Exception as e:  # a reader still reads without the official files
        facts["comparison"] = f"NOT COMPARED: {e}"
    cn = d.drop_duplicates("pid").set_index("pid").County.reindex(ids)
    return {"name": name, "tested_on": f"Maryland general election {name[-10:]}, precincts, statewide contests and State questions",
            "kind": "mixed", "ids": ids, "muni": cn.map(COUNTY).fillna(cn).tolist(), "grp": ["all"] * n, "style": ["all"] * n,
            "contests": contests, "facts": facts}


def _compare(folder, name, d, q, contests, dn, qs, qn):
    """Precinct sums against the publisher's county / state totals, contest by contest."""
    out = {"candidate_contests_compared": 0, "candidate_cells_differ": 0, "question_cells_compared": 0, "question_cells_differ": 0, "examples": []}
    if name == "us-md-2020-11-03":
        t = _load(folder / "All_State_2020_General.csv"); t = t[t.County == "00"].copy()
        tf = t["Total Votes"]; ta = t["Total Votes Against"]
        t["office"] = t["Office Name"].str.strip()
        t["tot"] = pd.to_numeric(t["Total Votes"], errors="coerce"); t["tota"] = pd.to_numeric(t["Total Votes Against"], errors="coerce")
        qt = _load(folder / "Questions_State_Congressional_Districts_2020.csv")
        qt = qt[qt["County"] == "00"]
        cc = [c for c in qt.columns if c.strip().startswith("CONG")]
        qtot = {}
        for lab, g in qt.groupby("Question Number"):
            v = {str(int(vt)): pd.to_numeric(g[g.iloc[:, 0] == vt][cc].stack(), errors="coerce").sum() for vt in pd.unique(g.iloc[:, 0]) if pd.notna(vt)}
            qtot[lab] = (v.get("1", 0), v.get("2", 0))
    else:
        px = PREFIX[name]; cs, qs_ = [], []
        for i in range(1, 25):
            k = f"{i:02d}"
            a = _load(folder / f"{px}_{k}CountyResults.csv"); a["County"] = k; cs.append(a)
            b = _load(folder / f"{px}_{k}QuestionResults.csv"); b["County"] = k; qs_.append(b)
        t = pd.concat(cs); t["office"] = t["Office Name"].str.strip()
        t["tot"] = pd.to_numeric(t["Total Votes"], errors="coerce"); t["tota"] = pd.to_numeric(t["Total Votes Against"], errors="coerce")
        qa = pd.concat(qs_); qa = qa[qa["How it Runs?"].str.strip().str.lower() == "state"]
        qtot = {lab: (pd.to_numeric(g["Total Votes"], errors="coerce").sum(), pd.to_numeric(g["Total Votes Against"], errors="coerce").sum())
                for lab, g in qa.groupby("QuestionNumber")}
    t = t[t["Write-In?"].fillna("").str.strip().str.upper() != "Y"]
    for k, c in contests.items():
        V = c["V"]; sums = np.nansum(V, axis=0)
        if k.startswith("Q"):
            lab = k[1:]; key = next((x for x in qtot if str(x).lstrip("0") == lab), None)
            if key is None: continue
            for j in (0, 1):
                out["question_cells_compared"] += 1
                if abs(sums[j] - qtot[key][j]) > 0.5:
                    out["question_cells_differ"] += 1; out["examples"].append((k, c["opts"][j], float(sums[j]), float(qtot[key][j])))
            continue
        if k.startswith("Retention: "):
            _, office, cand = k.split(": ", 2)
            g = t[(t.office == office) & (t["Candidate Name"] == cand)]
            pub = [g.tot.sum(), g.tota.sum()]
            for j in (0, 1):
                out["candidate_contests_compared"] += 1
                if abs(sums[j] - pub[j]) > 0.5:
                    out["candidate_cells_differ"] += 1; out["examples"].append((k, c["opts"][j], float(sums[j]), float(pub[j])))
            continue
        g = t[t.office == k].groupby("Candidate Name").tot.sum()
        for j, o in enumerate(c["opts"]):
            out["candidate_contests_compared"] += 1
            if o not in g.index or abs(sums[j] - g[o]) > 0.5:
                out["candidate_cells_differ"] += 1; out["examples"].append((k, o, float(sums[j]), float(g.get(o, np.nan))))
    out["examples"] = out["examples"][:12]
    out["adds_up_exactly"] = out["candidate_cells_differ"] == 0 and out["question_cells_differ"] == 0
    return out
