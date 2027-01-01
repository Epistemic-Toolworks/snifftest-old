"""Canada, federal general election, Elections Canada poll-by-poll results, "Format 2": one CSV per riding in
pollresults_resultatsbureauCanada.zip, one row per candidate and poll. arg: the data folder's name.
Poll = riding number + polling division number. Style = riding.
Dropped (rule 1): rows the file flags as void, "no poll held" or "combined with No." (merged into another poll).
  Nothing else is dropped: the file has no total rows.
Options (kind races): one column per party label (Political Affiliation Name_English). Candidates labelled
  Independent or No Affiliation, and any label two candidates share in one riding, are summed in "other candidates".
  NaN where the riding had no such candidate.
Type of poll: the file has no column for it. It is read from the polling division number and name:
  number "S/R 1" / "S/R 2" (name "SVR Group 1" / "SVR Group 2") -> special ballot group 1 / group 2;
  number 600 to 699 -> advance; name "Mobile poll/Bureau itinérant" -> mobile; every other row -> ordinary.
Municipality: riding + Polling Division Name, which is a town or locality name that neighbouring polls share.
  Mobile and special-ballot rows carry no place name: their municipality is the riding.
The columns are read by position (the header words differ a little between elections)."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"ca-nat-2025-04-28": ("pollresults_resultatsbureauCanada.zip", "Canada, federal general election, 28 April 2025, by poll"),
         "ca-nat-2021-09-20": ("pollresults_resultatsbureauCanada.zip", "Canada, federal general election, 20 September 2021, by poll"),
         "ca-nat-2019-10-21": ("pollresults_resultatsbureauCanada.zip", "Canada, federal general election, 21 October 2019, by poll"),
         "ca-nat-2015-10-19": ("pollresults_resultatsbureauCanada.zip", "Canada, federal general election, 19 October 2015, by poll")}
COLS = ["ed", "ed_en", "ed_fr", "pd", "pdname", "void", "nopoll", "comb", "rej", "electors", "family", "middle", "first", "party", "party_fr",
        "incumbent", "elected", "votes"]
NO_PARTY = ("Independent", "No Affiliation")
OTHER = "other candidates"


def read(root, arg="ca-nat-2025-04-28"):
    arg = arg or "ca-nat-2025-04-28"
    zname, what = FILES[arg]; folder = Path(root) / arg
    with zipfile.ZipFile(folder / zname) as z:
        members = [m for m in z.namelist() if m.lower().endswith(".csv") and "pollresults" in m.lower()]   # the 2015 zip also holds the summary tables
        t = pd.concat([pd.read_csv(io.BytesIO(z.read(m)), encoding="utf-8-sig", header=None, skiprows=1, dtype=str, keep_default_na=False)
                       for m in members], ignore_index=True)
    assert t.shape[1] == len(COLS), f"{t.shape[1]} columns, not {len(COLS)}"
    t.columns = COLS
    t["pd"] = t.pd.str.strip(); votes = t.votes.astype(np.int64).to_numpy()

    # one row per poll, in the file's order
    pi, ids = pd.factorize(t.ed + "|" + t.pd)                       # the poll of every candidate row
    p = t.iloc[np.unique(pi, return_index=True)[1]].reset_index(drop=True)
    n = len(p)

    # one column per party label
    shared = pd.DataFrame({"i": pi, "party": t.party}).duplicated(keep=False).to_numpy()   # two candidates, one label, one riding
    col = t.party.where(~t.party.isin(NO_PARTY) & ~shared, OTHER)
    opts = [c for c in pd.unique(col) if c != OTHER] + [OTHER]
    ci = pd.Categorical(col, categories=opts).codes.astype(np.int64)
    m = len(opts)
    V = np.bincount(pi * m + ci, weights=votes, minlength=n * m).reshape(n, m)
    on = np.zeros((n, m), bool); on[pi, ci] = True
    V[~on] = np.nan

    # rule 1: the rows the publisher marks as void, not held or merged
    assert set(p.void) | set(p.nopoll) <= {"Y", "N"}, "the void and no-poll-held columns are not where they are expected"
    void, nopoll = (p.void == "Y").to_numpy(), (p.nopoll == "Y").to_numpy()
    comb = ((p.comb.str.strip() != "") & (p.comb.str.strip() != p.pd)).to_numpy()   # a row "merged" with itself is not merged (one row, 2021)
    keep = ~(void | nopoll | comb)
    target = pd.Index(ids).get_indexer(p.ed[comb] + "|" + p.comb[comb].str.strip())                # the row a merged row points at

    # type of poll and municipality
    sr = p.pd.str.startswith("S/R").to_numpy()
    num = pd.to_numeric(p.pd.str.extract(r"^(\d+)")[0]).to_numpy()
    advance = (num >= 600) & (num <= 699)
    name = p.pdname.str.strip()
    mobile = name.str.startswith("Mobile poll").to_numpy() & ~sr & ~advance
    grp = np.select([sr, advance, mobile], ["special ballot group " + p.pd.str[3:].str.strip(), "advance", "mobile"], "ordinary")
    place = ~(sr | mobile)
    muni = np.where(place, p.ed + "|" + name, p.ed)

    kr = keep[pi]
    cand = t[np.isin(pi, p.drop_duplicates("ed").index)]             # the candidates: the rows of each riding's first poll
    facts = {"rows_in_file": int(len(t)), "poll_rows_in_file": n, "ridings": int(p.ed.nunique()),
             "dropped": {"void poll (Void Poll Indicator Y)": int(void.sum()), "no poll held (No Poll Held Indicator Y)": int(nopoll.sum()),
                         "merged (Combined with No. filled in)": int(comb.sum()), "rows dropped in all": int((~keep).sum()),
                         "rows with two of the three flags": int((void.astype(int) + nopoll + comb > 1).sum()),
                         "valid votes on dropped rows": int(votes[~kr].sum()), "rejected ballots on dropped rows": int(p.rej[~keep].astype(int).sum()),
                         "merged rows that point at a row that is itself dropped": int((~keep)[target[target >= 0]].sum()),
                         "merged rows that point at a number not in the riding": int((target < 0).sum())},
             "polls": int(keep.sum()), "valid_votes": int(votes[kr].sum()), "rejected_ballots": int(p.rej[keep].astype(int).sum()),
             "polls_kept_with_no_valid_votes": int((np.nansum(V[keep], axis=1) == 0).sum()),
             "type_of_poll": "read from the polling division number (S/R, 600-699) and name (Mobile poll); the file has no column for it",
             "kept_rows_numbered_500_to_599_not_named_mobile (typed ordinary)": int((keep & (num >= 500) & (num <= 599) & ~mobile).sum()),
             "kept_rows_named_mobile_outside_500_to_599 (typed mobile)": int((keep & mobile & ~((num >= 500) & (num <= 599))).sum()),
             "municipality": "riding + Polling Division Name; the riding for mobile and special-ballot rows",
             "kept_rows_with_a_place_name": int((keep & place).sum()),
             "candidates": int(len(cand)),
             "other_candidates": f"{int(cand.party.isin(NO_PARTY).sum())} candidates labelled {' or '.join(NO_PARTY)}; "
                                 f"party labels shared inside a riding: {sorted(set(t.party[shared & ~t.party.isin(NO_PARTY)]))}"}
    f8 = folder / "table_tableau08.csv"                              # official valid votes by party (rows) and province (columns)
    if f8.exists():
        off = pd.read_csv(f8, encoding="utf-8-sig").iloc[:, 1:].to_numpy()
        mine = pd.Series(votes[kr]).groupby([t.party.to_numpy()[kr], t.ed.str[:2].to_numpy()[kr]]).sum().unstack(fill_value=0).to_numpy()
        offset = {tuple(int(x) for x in r) for r in off}
        same = sum(tuple(int(x) for x in r) in offset for r in mine)
        facts["official"] = (f"valid votes by party label and province: {same} of {len(mine)} labels equal a row of official table 8 ({len(off)} rows, "
                             f"table_tableau08.csv); official national valid votes {int(off.sum()):,}, this table {int(np.nansum(V[keep])):,}")
    else:
        facts["official"] = "table_tableau08.csv is not in the folder: sums not compared with the official table"
    # registered: the file's own "Electors for Polling Station" cell of each kept row (no stated voters or valid-total cell exists, so no voters)
    # a merged row's electors belong to the row it was merged into (checked: the merged-away rows carry 0 votes); a total of 0 means no figure (advance, special ballot rows)
    e = pd.to_numeric(p.electors.str.strip(), errors="coerce").fillna(0).to_numpy(float)
    good = target >= 0
    add = np.zeros(n); np.add.at(add, target[good], e[comb][good])
    reg = e + add; reg[reg == 0] = np.nan
    # special-ballot and mobile rows: the electors cell is not the list of the people who vote there (21 Dec 2026: riding 10001, special
    # ballot group 1, 87 electors and 792 valid votes; mobile poll 85B, 21 electors and 81 valid votes), so no figure
    reg[sr | mobile] = np.nan; reg = reg[keep]
    return {"turnout": {"registered": reg}, "name": arg, "tested_on": what, "kind": "races", "ids": list(ids[keep]), "muni": list(muni[keep]), "grp": list(grp[keep]),
            "style": p.ed[keep].tolist(), "contests": {"races": {"opts": opts, "V": V[keep], "ref": None}}, "facts": facts}
