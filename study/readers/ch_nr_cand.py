"""Switzerland, National Council 2023 (Nationalratswahlen, 22 October 2023): CANDIDATE votes (Kandidierendenstimmen) by municipality, Bundesamt fuer Statistik (BFS) asset 28845350
"Nationalratswahlen 2023: Kandidierende, erhaltene Stimmen und Status (Kantone, Gemeinden)" (JSON, 266,431,280 bytes as downloaded, stored here gzip-compressed as candidates_2023.json.gz; this reader reads the .gz).
arg: folder name "ch-nat-2023-10-22-candidates" (default). This is a second, different table of the same vote that ch_nr.py reads (party votes, ch-nat-2023-10-22): a candidate's votes are the votes written
on or counted for that person, not the list's party votes (they lack the unmodified-list votes), so the numbers are not the same counts.
File: level_gemeinden (941,108 rows: one row per municipality and candidate: kanton_nummer, gemeinde_nummer, gemeinde_bezeichnung, liste_nummer_bfs, liste_nummer_kanton, kandidat_nummer, name, vorname, stimmen_kandidat)
and level_kantone (5,929 rows: one per candidate, the canton's own total stimmen_kandidat, the list name and the person's data). Column used: stimmen_kandidat.
Kind: races (README rule 6: a different race in each canton, one contest, candidates differ by canton). Departure from the sentence "one column per party label": here every candidate is its own option, because the
file's point is the candidate's votes and a list label shared by a canton's candidates would just add them back into a list total. Options: the 5,929 candidates, named "<canton>: <list>: <name> <first name> (<candidate no.>)",
ordered by canton, list (as the file orders the canton rows) and candidate number; a candidate has NaN at the polls of other cantons (not on that ballot). A candidate is keyed by canton, cantonal list number and candidate number
(unique in the file; checked).
Poll: a municipality (gemeinde_nummer, unique across cantons in this file; 2,143 of them), plus the 12 stand-alone units "<canton>-Ausland-CH" / "<canton>-CH de l'etranger" (Swiss voters abroad, one per canton, in 12 cantons), which the file
lists as municipalities with their own numbers and which are kept as polls (ch_nr.py keeps its equivalents too). Dropped: nothing (the file has no total rows at the municipality level; the canton totals are a separate list).
Style: the canton (kanton_bezeichnung). Type of poll: no column, so the canton for municipalities and "<canton> <unit name>" for the abroad units (so that a type lies inside one style, as ch_nr.py does).
Municipality: the file has no district between municipality and canton, so the canton name.
Blank cells: none (no null in stimmen_kandidat; checked). Zero is a published zero (a candidate with no vote in that municipality).
Totals: the publisher's own canton total of every candidate (level_kantone.stimmen_kandidat) against the sum of that candidate's municipality rows: all 5,929 candidates, compared in facts, differ by 0 (sum 38,731,696 votes).
Notes: the file's header says the election is complete (wahl_abgeschlossen true) but gemeinden_abgeschlossen is 0 in 'stand' and in every canton's 'stand_kantone' (the BFS leaves that counter unfilled in the final file); the file is the final count, dated 2023-11-16."""
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

FILE = "candidates_2023.json.gz"


def read(root, arg=None):
    arg = arg or "ch-nat-2023-10-22-candidates"
    with gzip.open(Path(root) / arg / FILE, "rt", encoding="utf-8") as fh:
        d = json.load(fh)
    g = pd.DataFrame(d["level_gemeinden"])
    k = pd.DataFrame(d["level_kantone"])
    n_rows, n_cant = len(g), len(k)
    ckey = ["kanton_nummer", "liste_nummer_kanton", "kandidat_nummer"]
    assert not k.duplicated(ckey).any() and not g.duplicated(["gemeinde_nummer"] + ckey).any()
    cname = k.drop_duplicates("kanton_nummer").set_index("kanton_nummer")["kanton_bezeichnung"].to_dict()
    # options in the order of the canton rows: canton, then the file's order
    k = k.sort_values("kanton_nummer", kind="stable").reset_index(drop=True)
    opts = [f"{r.kanton_bezeichnung}: {r.liste_bezeichnung}: {r.name} {r.vorname} ({r.kandidat_nummer})" for r in k.itertuples()]
    assert len(set(opts)) == len(opts)
    cid = {(r.kanton_nummer, r.liste_nummer_kanton, r.kandidat_nummer): j for j, r in enumerate(k.itertuples())}
    # polls in the order of first appearance
    first = g.drop_duplicates("gemeinde_nummer")[["gemeinde_nummer", "gemeinde_bezeichnung", "kanton_nummer"]].reset_index(drop=True)
    assert not first.gemeinde_nummer.duplicated().any()
    pos = {m: i for i, m in enumerate(first.gemeinde_nummer)}
    V = np.full((len(first), len(opts)), np.nan)
    cols = np.fromiter((cid[t] for t in zip(g.kanton_nummer, g.liste_nummer_kanton, g.kandidat_nummer)), dtype=np.int64, count=len(g))
    rows = g.gemeinde_nummer.map(pos).values
    assert not g.stimmen_kandidat.isna().any()
    V[rows, cols] = g.stimmen_kandidat.values.astype(float)
    ids = [str(m) for m in first.gemeinde_nummer]
    canton = [cname[c] for c in first.kanton_nummer]
    abroad = first.gemeinde_bezeichnung.str.contains("Ausland|tranger", regex=True).values
    grp = [f"{c} {nm}" if a else c for c, nm, a in zip(canton, first.gemeinde_bezeichnung, abroad)]
    # the publisher's canton totals against the municipality sums
    pub = k.stimmen_kandidat.values.astype(float)
    got = np.nansum(V, axis=0)
    diff = pub - got
    facts = {"file": FILE, "stream_bytes_as_downloaded": 266431280, "rows_in_level_gemeinden": n_rows, "rows_in_level_kantone": n_cant, "rows_dropped": 0,
             "polls": len(ids), "abroad_units_kept_as_polls": int(abroad.sum()), "options": len(opts), "cantons": len(cname), "candidate_votes_sum_of_polls": float(np.nansum(V)),
             "blank_cells": 0, "cells_not_on_ballot": int(np.isnan(V).sum()),
             "publisher_canton_totals_candidates_compared": int(len(pub)), "candidates_where_municipality_sum_differs_from_canton_total": int((diff != 0).sum()),
             "largest_difference": float(np.abs(diff).max()), "publisher_total_of_candidate_votes": float(pub.sum()),
             "unopposed_races_left_out": [], "smallest_races_candidates": {cname[c]: int(n) for c, n in k.groupby("kanton_nummer").size().items() if n <= 5},
             "file_timestamp": d.get("timestamp"), "stand_gemeinden_abgeschlossen": d["stand"]["gemeinden_abgeschlossen"], "wahl_abgeschlossen": d["stand"]["wahl_abgeschlossen"],
             "relation_to_party_votes_table": "ch_nr.py reads party votes (Parteistimmen) of the same vote; candidate votes are a different count, so both tables are registered"}
    return {"name": arg, "tested_on": "Switzerland, National Council 22 Oct 2023, candidate votes by municipality (one race per canton)", "kind": "races", "ids": ids,
            "muni": canton, "grp": grp, "style": canton, "contests": {"candidates": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
