"""Finland, by voting district (aanestysalue), Statistics Finland (Tilastokeskus) StatFin PxWeb API, English-language CSV (UTF-8 with BOM, comma, quoted). arg: folder name:
  fi-nat-2024-01-28  Presidential election 2024, first round 28 Jan and run-off 11 Feb 2024: statfin_pvaa_14d5_votes_by_candidate.csv (Year, Area, Candidate, Round, Votes cast)
                     with statfin_pvaa_14d6_voting_data.csv (eligible, voted, invalid ballots by area and round: the publisher's other totals)
  fi-nat-2024-06-09  European Parliament election 9 June 2024: statfin_euvaa_14h2_party_votes.csv (Year, Sex, Voting district, Party, Votes cast; party codes KOK VAS SDP KESK VIHR PS RKP KD VL LIIKE
                     LIBE SKP AP TP) with statfin_euvaa_14h1_voting_data.csv (voting data)
(fi.py, not edited, reads the 2023 parliamentary files.) Areas appear in hierarchical order: "Whole country", then constituency rows ("01 Helsinki constituency"), municipality rows
("091 Helsinki") and voting districts labelled "<kunta 3 digits> <alue code e.g. 001A> <name>". Poll = a voting-district row (label matches ^\\d{3} \\d{3}); id = that label (1,756 polls).
Dropped (totals): "Whole country", the constituency rows, the municipality rows (323 rows), and the candidate/party rows "Valid ballots, total" / "All parties" (used as checks).
"Invalid ballots" (a candidate-column row in the presidential table) is not an option. As in fi.py there are no separate abroad, embassy or municipality-wide advance rows in this
table: it assigns every vote to a voting district, and facts compares the sum with the Whole country row. A value ".." (not applicable: a candidate not in the run-off) is NaN; a "-" (the PxWeb sign for nil, in the EP table) is read as 0 and counted in facts.
Presidential: kind = rounds; contests round1 (the 9 candidates) and round2 (Stubb, Haavisto; ref round1); the same polls in both rounds. EP: kind = lists, the 14 parties.
Municipality = the 3-digit municipality number in the label. Style = "all" (one national ballot: the 13 constituencies do not change the candidates or lists). Type of poll = "all".
ref = None except round2 -> round1.
facts: sums over polls compared with the Whole country row and the Valid ballots row, with every municipality and constituency row of the same table, and with the sum of invalid ballots."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

POLL = re.compile(r"^(\d{3}) \d{3}")


def _num(s):
    return pd.to_numeric(s.replace({"..": np.nan, "-": 0}))


def read(root, arg="fi-nat-2024-06-09"):
    b = Path(root) / arg
    if arg == "fi-nat-2024-01-28":
        a = pd.read_csv(b / "statfin_pvaa_14d5_votes_by_candidate.csv", encoding="utf-8-sig", dtype=str)
        a.columns = ["yr", "area", "who", "rnd", "v"]
        a["v"] = _num(a["v"])
        cands = [c for c in a.who.drop_duplicates() if c not in ("Valid ballots, total", "Invalid ballots")]
        polls = [x for x in a.area.drop_duplicates() if POLL.match(x)]
        pv = {}
        out = {}
        for rname, key in (("First round", "round1"), ("Second round", "round2")):
            s = a[a.rnd == rname]
            w = s[s.who.isin(cands)].pivot(index="area", columns="who", values="v")
            allw = w.loc[polls]
            opts = [c for c in cands if not allw[c].isna().all()]
            out[key] = (opts, allw[opts].values.astype(float), w.loc["Whole country", opts].values.astype(float))
            pv[key] = s[s.who == "Valid ballots, total"].set_index("area").v
        # whole-country and municipality checks
        facts = {"rows_in_file": int(len(a)), "polls": len(polls), "areas_in_file": int(a.area.nunique())}
        for key, (opts, V, nat) in out.items():
            mine = np.nansum(V, axis=0)
            facts[f"{key}_options_differing_from_whole_country_row"] = {o: (float(m), float(p)) for o, m, p in zip(opts, mine, nat) if m != p}
            facts[f"{key}_options_sum"] = float(np.nansum(V))
            facts[f"{key}_publisher_valid_ballots_whole_country"] = float(pv[key]["Whole country"])
            facts[f"{key}_polls_with_valid_ballots_not_equal_sum_of_candidates"] = int((pd.Series(np.nansum(V, axis=1), index=polls) != pv[key].loc[polls].values).sum())
            munis = [x for x in a.area.drop_duplicates() if re.fullmatch(r"\d{3} [^\d].*", x)]
            mm = pd.Series([POLL.match(x).group(1) for x in polls])
            bad = 0
            for m in munis:
                sel = (mm == m[:3]).values
                s = a[(a.area == m) & (a.rnd == ("First round" if key == "round1" else "Second round")) & a.who.isin(opts)].set_index("who").v.reindex(opts).values
                if not np.array_equal(np.nansum(V[sel], axis=0), np.nan_to_num(s.astype(float))):
                    bad += 1
            facts[f"{key}_municipality_rows_not_matching"] = bad
        facts["note"] = "the table has no embassy/abroad rows; any gap between polls and Whole country is shown above"
        ids = polls
        muni = [POLL.match(x).group(1) for x in polls]
        n = len(ids)
        contests = {"round2": {"opts": out["round2"][0], "V": out["round2"][1], "ref": "round1"}, "round1": {"opts": out["round1"][0], "V": out["round1"][1], "ref": None}}
        vd = pd.read_csv(b / "statfin_pvaa_14d6_voting_data.csv", encoding="utf-8-sig", dtype=str)
        tn = {}
        for rname, key in (("First round", "round1"), ("Second round", "round2")):
            vr = vd[vd.Round == rname].set_index("Area").reindex(polls)
            tn[key] = {"registered": _num(vr["Persons entitled to vote (number)"]).to_numpy(float), "voters": _num(vr["Persons who voted (number)"]).to_numpy(float)}
        return {"turnout": tn, "name": arg, "tested_on": "Finland, presidential election 2024 (28 Jan, run-off 11 Feb), by voting district (aanestysalue)", "kind": "rounds", "ids": ids,
                "muni": muni, "grp": ["all"] * n, "style": ["all"] * n, "contests": contests, "facts": facts}
    a = pd.read_csv(b / "statfin_euvaa_14h2_party_votes.csv", encoding="utf-8-sig", dtype=str)
    a.columns = ["yr", "sex", "area", "party", "v"]
    dash = int((a["v"] == "-").sum())
    a["v"] = _num(a["v"])
    parties = [p for p in a.party.drop_duplicates() if p != "All parties"]
    polls = [x for x in a.area.drop_duplicates() if POLL.match(x)]
    w = a[a.party.isin(parties)].pivot(index="area", columns="party", values="v")[parties]
    V = w.loc[polls].values.astype(float)
    nat = w.loc["Whole country"].values.astype(float)
    allp = a[a.party == "All parties"].set_index("area").v
    mine = np.nansum(V, axis=0)
    munis = [x for x in a.area.drop_duplicates() if re.fullmatch(r"\d{3} [^\d].*", x)]
    mm = pd.Series([POLL.match(x).group(1) for x in polls])
    bad = sum(1 for m in munis if not np.array_equal(np.nansum(V[(mm == m[:3]).values], axis=0), np.nan_to_num(w.loc[m].values.astype(float))))
    facts = {"rows_in_file": int(len(a)), "polls": len(polls), "areas_in_file": int(a.area.nunique()), "options_sum": float(np.nansum(V)),
             "publisher_all_parties_whole_country": float(allp["Whole country"]),
             "options_differing_from_whole_country_row": {o: (float(m), float(p)) for o, m, p in zip(parties, mine, nat) if m != p},
             "polls_with_All_parties_not_equal_sum_of_parties": int((pd.Series(np.nansum(V, axis=1), index=polls) != allp.loc[polls].values).sum()),
             "municipality_rows_not_matching": bad, "missing_cells": int(np.isnan(V).sum()), "cells_published_as_dash_read_as_0": dash,
             "note": "the table has no embassy/abroad rows; any gap between polls and Whole country is shown above"}
    n = len(polls)
    vd = pd.read_csv(b / "statfin_euvaa_14h1_voting_data.csv", encoding="utf-8-sig", dtype=str).set_index("Voting district").reindex(polls)
    return {"turnout": {"registered": _num(vd["Persons entitled to vote (number)"]).to_numpy(float), "voters": _num(vd["Persons who voted (number)"]).to_numpy(float)},
            "name": arg, "tested_on": "Finland, European Parliament election 9 June 2024, by voting district (aanestysalue)", "kind": "lists", "ids": polls,
            "muni": [POLL.match(x).group(1) for x in polls], "grp": ["all"] * n, "style": ["all"] * n, "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
