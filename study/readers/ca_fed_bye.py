"""Canada, federal by-elections from December 2022 to August 2026, Elections Canada poll-by-poll results, "Format 2": one CSV per riding,
pollresults_resultatsbureauNNNNN.csv (NNNNN = riding number), one row per candidate and poll, as in ca_fed.py (same 18 columns read by
position, same rules). A folder holds one by-election day: one riding, or several held the same day. arg: the data folder's name
(ca-nat-2022-12-12, 2023-06-19, 2023-07-24, 2024-03-04, 2024-06-24, 2024-09-16, 2024-12-16, 2025-08-18, 2026-04-13, 2026-08-31).
Kind races, one option column per party label, Independent / No Affiliation and any label two candidates share in a riding summed in
"other candidates", NaN where the riding had no such candidate. Style = riding. Poll = riding + polling division (station) number.
Dropped (rule 1): void polls, "no poll held" polls, and polls whose "combined with" cell names another poll (their votes are in that one).
Type of poll: no column. From the number and name: "S/R n" -> special ballot group n; 600-699 -> advance; name starting "Mobile poll" -> mobile;
  every other row -> ordinary. Municipality: riding + polling division name; the riding for mobile and special-ballot rows.
Totals: the publisher's Table 3 (valid and rejected ballots by province, table_tableau03.csv) and Table 12 (votes obtained by each candidate,
  table_tableau12.csv, in the folder) are compared in facts: per province, and per candidate (the multiset of candidate totals in a riding).
Note: a by-election is one to four ridings, so each folder holds only a few hundred polls (one 2025 vote has 91 candidates)."""
import io
import re
from pathlib import Path

import numpy as np
import pandas as pd

EVENTS = {"ca-nat-2022-12-12": "Canada, federal by-election, 12 December 2022 (Mississauga--Lakeshore), by poll",
          "ca-nat-2023-06-19": "Canada, federal by-elections, 19 June 2023 (4 ridings), by poll",
          "ca-nat-2023-07-24": "Canada, federal by-election, 24 July 2023 (Calgary Heritage), by poll",
          "ca-nat-2024-03-04": "Canada, federal by-election, 4 March 2024 (Durham), by poll",
          "ca-nat-2024-06-24": "Canada, federal by-election, 24 June 2024 (Toronto--St. Paul's), by poll",
          "ca-nat-2024-09-16": "Canada, federal by-elections, 16 September 2024 (2 ridings), by poll",
          "ca-nat-2024-12-16": "Canada, federal by-election, 16 December 2024 (Cloverdale--Langley City), by poll",
          "ca-nat-2025-08-18": "Canada, federal by-election, 18 August 2025 (Battle River--Crowfoot), by poll",
          "ca-nat-2026-04-13": "Canada, federal by-elections, 13 April 2026 (3 ridings), by poll",
          "ca-nat-2026-08-31": "Canada, federal by-elections, 31 August 2026 (3 ridings), by poll"}
COLS = ["ed", "ed_en", "ed_fr", "pd", "pdname", "void", "nopoll", "comb", "rej", "electors", "family", "middle", "first", "party", "party_fr",
        "incumbent", "elected", "votes"]
NO_PARTY = ("Independent", "No Affiliation")
OTHER = "other candidates"


def _dec(b):
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252")


def read(root, arg="ca-nat-2025-08-18"):
    arg = arg or "ca-nat-2025-08-18"
    what = EVENTS[arg]; folder = Path(root) / arg
    files = sorted(folder.glob("pollresults_resultatsbureau*.csv"))
    t = pd.concat([pd.read_csv(io.StringIO(_dec(f.read_bytes())), header=None, skiprows=1, dtype=str, keep_default_na=False) for f in files],
                  ignore_index=True)
    assert t.shape[1] == len(COLS), t.shape
    t.columns = COLS
    t["pd"] = t.pd.str.strip(); votes = t.votes.astype(np.int64).to_numpy()
    pi, ids = pd.factorize(t.ed + "|" + t.pd)
    p = t.iloc[np.unique(pi, return_index=True)[1]].reset_index(drop=True)
    n = len(p)
    shared = pd.DataFrame({"i": pi, "party": t.party}).duplicated(keep=False).to_numpy()
    col = t.party.where(~t.party.isin(NO_PARTY) & ~shared, OTHER)
    opts = [c for c in pd.unique(col) if c != OTHER] + ([OTHER] if (col == OTHER).any() else [])   # no empty "other candidates" column when no candidate belongs in it
    ci = pd.Categorical(col, categories=opts).codes.astype(np.int64)
    m = len(opts)
    V = np.bincount(pi * m + ci, weights=votes, minlength=n * m).reshape(n, m)
    on = np.zeros((n, m), bool); on[pi, ci] = True
    V[~on] = np.nan
    assert set(p.void) | set(p.nopoll) <= {"Y", "N"}
    void, nopoll = (p.void == "Y").to_numpy(), (p.nopoll == "Y").to_numpy()
    comb = ((p.comb.str.strip() != "") & (p.comb.str.strip() != p.pd)).to_numpy()
    keep = ~(void | nopoll | comb)
    sr = p.pd.str.startswith("S/R").to_numpy()
    num = pd.to_numeric(p.pd.str.extract(r"^(\d+)")[0]).to_numpy()
    advance = (num >= 600) & (num <= 699)
    name = p.pdname.str.strip()
    mobile = name.str.startswith("Mobile poll").to_numpy() & ~sr & ~advance
    grp = np.select([sr, advance, mobile], ["special ballot group " + p.pd.str[3:].str.strip(), "advance", "mobile"], "ordinary")
    place = ~(sr | mobile)
    muni = np.where(place, p.ed + "|" + name, p.ed)
    kr = keep[pi]
    cand = t[np.isin(pi, p.drop_duplicates("ed").index)]
    facts = {"riding_files": [f.name for f in files], "rows_in_file": int(len(t)), "poll_rows_in_file": n, "ridings": int(p.ed.nunique()),
             "dropped": {"void poll": int(void.sum()), "no poll held": int(nopoll.sum()), "merged (combined with another number)": int(comb.sum()),
                         "rows dropped in all": int((~keep).sum()), "valid votes on dropped rows": int(votes[~kr].sum()),
                         "rejected ballots on dropped rows": int(p.rej[~keep].astype(int).sum())},
             "polls": int(keep.sum()), "valid_votes": int(votes[kr].sum()), "rejected_ballots": int(p.rej[keep].astype(int).sum()),
             "polls_kept_with_no_valid_votes": int((np.nansum(V[keep], axis=1) == 0).sum()),
             "candidates": int(len(cand)),
             "other_candidates": f"{int(cand.party.isin(NO_PARTY).sum())} candidates labelled {' or '.join(NO_PARTY)}; party labels shared inside a riding: {sorted(set(t.party[shared & ~t.party.isin(NO_PARTY)]))}"}
    f3, f12 = folder / "table_tableau03.csv", folder / "table_tableau12.csv"
    if f3.exists():
        t3 = pd.read_csv(io.StringIO(_dec(f3.read_bytes())))
        prov_names = {"10": "Newfoundland", "11": "Prince Edward", "12": "Nova Scotia", "13": "New Brunswick", "24": "Quebec", "35": "Ontario", "46": "Manitoba", "47": "Saskatchewan", "48": "Alberta", "59": "British Columbia", "60": "Yukon", "61": "Northwest", "62": "Nunavut"}
        pv = t.ed.str[:2]
        res = []
        for _, r in t3.iterrows():
            code = [c for c, nm in prov_names.items() if nm in r.iloc[0]]
            mine = int(votes[kr & (pv == code[0]).to_numpy()].sum()); res.append((r.iloc[0].split("/")[0], int(r.iloc[3]), mine))
        facts["official_table3_valid_ballots"] = "; ".join(f"{a}: official {b:,}, this table {c:,}" + (" (equal)" if b == c else " (DIFFERENT)") for a, b, c in res)
        facts["official_table3_rejected_ballots"] = f"official {int(t3.iloc[:, 5].sum()):,}, this table {int(p.rej[keep].astype(int).sum()):,}"
    if f12.exists():
        t12 = pd.read_csv(io.StringIO(_dec(f12.read_bytes())), dtype=str, keep_default_na=False)
        vc = [c for c in t12.columns if c.startswith('Votes Obtained')][0]      # the column's place differs between by-elections
        off = t12[vc].str.strip().astype(np.int64)
        offr = t12.iloc[:, 2].str.strip()
        eq = 0
        for ed in sorted(set(t.ed)):
            o = sorted(off[offr == ed]); mm = sorted(pd.Series(votes[kr & (t.ed == ed).to_numpy()]).groupby(t.index[kr & (t.ed == ed).to_numpy()].map(lambda i: (t.family[i], t.first[i], t.party[i]))).sum())
            eq += (o == mm)
        facts["official_table12_candidate_totals"] = f"{int(eq)} of {t.ed.nunique()} ridings: the candidates' totals here equal Table 12's votes obtained, candidate by candidate (as sorted lists)"
    # registered: the file's own "Electors" cell of each kept row (no stated voters or valid-total cell exists, so no voters). A merged row's electors belong to the
    # row it was merged into (merged-away rows carry 0 votes); a total of 0 means no figure (advance and special ballot rows)
    e = pd.to_numeric(p.electors.str.strip(), errors="coerce").fillna(0).to_numpy(float)
    tg = pd.Index(ids).get_indexer(p.ed[comb] + "|" + p.comb[comb].str.strip()); good = tg >= 0
    add = np.zeros(n); np.add.at(add, tg[good], e[comb][good])
    reg = e + add; reg[reg == 0] = np.nan; reg = reg[keep]
    return {"turnout": {"registered": reg}, "name": arg, "tested_on": what, "kind": "races", "ids": list(ids[keep]), "muni": list(muni[keep]), "grp": list(grp[keep]),
            "style": p.ed[keep].tolist(), "contests": {"races": {"opts": opts, "V": V[keep], "ref": None}}, "facts": facts}
