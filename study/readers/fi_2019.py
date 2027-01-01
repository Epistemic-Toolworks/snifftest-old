"""Finland, parliamentary election (eduskuntavaalit) of 14 April 2019, by voting district (aanestysalue). arg: "fi-nat-2019-04-14".
Source: Statistics Finland StatFin_Passiivi/evaa tables 170, 172..182 (PxWeb API, one table per electoral district: "ehdokkaiden
aanimaarat kunnittain ja aanestysalueittain", candidate votes by municipality and voting district; files
statfin_passiivi_evaa_NNN_2019_tau_NNN.csv, windows-1252, comma, quoted, columns candidate, area, votes). Table 171 (Uusimaa
electoral district, the largest) could NOT be fetched (HTTP 403 from the server), so ONLY 12 OF THE 13 ELECTORAL DISTRICTS ARE HERE:
every district but Uusimaa. Nothing in this table stands for the whole country.
A candidate is labelled "Name / PARTY / <district>"; votes for a candidate in an area. Candidate votes are added up by party (the
2023 reader fi.py reads party votes directly; this 2019 source has candidates only) so that options are parties, as in fi.py.
Value "-" is the table's nil and is read as 0; no cell is blank.
Areas, in hierarchical order per table: a district row "NN <name> vaalipiiri", then each municipality as a row "NNN <name>" followed
by its voting districts "NNN DDD[X] <name>" (the code is 3 digits, a space, 3 digits and often a letter; two spaces when there is no
letter). Poll = a voting-district row (label starts with 3 digits, a space, 3 digits); id = that label. Dropped (totals): the 12
district rows and the municipality rows, used only to check. There is no row for advance, abroad or ship votes: the table has
every vote in a voting district (as the 2023 table). Municipality = the municipality row above the poll (its 3-digit number).
Style = electoral district (candidates differ by district). Type of poll = the style (README rule 5; districts with under 150 polls are
not merged into "other types" here, so that every type lies inside one style). Options = the parties as the candidate labels name them, in first-seen order; a party with no
candidate in a district is NaN there (not 0). Kind: lists, ref None.
Publisher's totals: the file's own district and municipality rows (the publisher's subtotals). facts compares, per candidate, the sum
of the polls with the district row and with each municipality row, and the same at party level."""
import glob
import re
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg=None):
    arg = arg or "fi-nat-2019-04-14"
    b = Path(root) / arg
    files = sorted(glob.glob(str(b / "statfin_passiivi_evaa_*_2019_tau_*.csv")))
    polls, parties, rows = [], [], []
    muni_of, style_of = {}, {}
    bad_muni = bad_vp = 0
    cand_checked = 0
    dropped = {"district_rows": 0, "municipality_rows": 0}
    polls_by_file = {}
    pv = {}  # (district, party) -> {poll: votes}
    for f in files:
        t = pd.read_csv(f, header=0, names=["c", "a", "v"], dtype=str, encoding="cp1252")
        t["v"] = t["v"].replace("-", "0").astype(float)
        areas = t["a"].drop_duplicates().tolist()
        kind, mu = {}, {}
        vp = None
        cur = None
        for x in areas:
            if re.match(r"^\d{3} \d{3}", x):
                kind[x] = "poll"; mu[x] = cur
            elif re.match(r"^\d{3} ", x):
                kind[x] = "mu"; cur = x[:3]
            elif re.match(r"^\d{2} ", x):
                kind[x] = "vp"; vp = x
            else:
                raise ValueError(("unclassified area", x))
        assert vp is not None
        style = re.sub(r"^\d{2} ", "", [x for x in areas if kind[x] == "vp"][0])
        pl = [x for x in areas if kind[x] == "poll"]
        polls_by_file[style] = len(pl)
        dropped["district_rows"] += 1
        dropped["municipality_rows"] += sum(1 for x in areas if kind[x] == "mu")
        w = t.pivot(index="c", columns="a", values="v")
        cands = t["c"].drop_duplicates().tolist()
        party = {c: c.rsplit(" / ", 2)[1] for c in cands}
        ps = []
        for c in cands:
            if party[c] not in ps:
                ps.append(party[c])
        for p in ps:
            if p not in parties:
                parties.append(p)
        # candidate-level check against the district row and the municipality rows
        vrow = [x for x in areas if kind[x] == "vp"][0]
        P = w[pl]
        cand_checked += len(cands)
        bad_vp += int((P.sum(axis=1) != w[vrow]).sum())
        mus = [x for x in areas if kind[x] == "mu"]
        for m in mus:
            mem = [x for x in pl if mu[x] == m[:3]]
            bad_muni += int((P[mem].sum(axis=1) != w[m]).sum())
        byp = P.groupby(party).sum()
        for x in pl:
            polls.append(x)
            muni_of[x] = mu[x]
            style_of[x] = style
        rows.append((pl, ps, byp, style))
    V = np.full((len(polls), len(parties)), np.nan)
    pos = 0
    ix = {p: i for i, p in enumerate(parties)}
    for pl, ps, byp, style in rows:
        for p in ps:
            V[pos:pos + len(pl), ix[p]] = byp.loc[p, pl].to_numpy(float)
        pos += len(pl)
    assert len(set(polls)) == len(polls)
    sty = [style_of[x] for x in polls]
    grp = list(sty)  # the type is the style, small districts NOT merged into "other types", so each type lies inside one style
    facts = {"files_read": len(files), "districts_read": polls_by_file, "district_missing": "Uusimaa (table 171, HTTP 403)",
             "polls": len(polls), "dropped_rows": dropped,
             "candidate_cells_checked_against_district_row": cand_checked,
             "candidates_whose_polls_do_not_add_to_their_district_row": bad_vp,
             "candidate_municipality_pairs_whose_polls_do_not_add_to_the_municipality_row": bad_muni,
             "party_votes_polls_sum_12_districts": float(np.nansum(V)),
             "blank_cells_in_counts": 0, "nan_cells_are": "parties with no candidate in that district",
             "publisher_national_total": "not available: the Uusimaa table is missing, so no national figure can be formed; the "
                                         "district and municipality rows inside each table are the publisher's subtotals used above"}
    return {"name": arg, "tested_on": "Finland, parliamentary election, 14 April 2019, by voting district, 12 of 13 electoral districts (not Uusimaa)",
            "kind": "lists", "ids": polls, "muni": [muni_of[x] for x in polls], "grp": grp, "style": sty,
            "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
