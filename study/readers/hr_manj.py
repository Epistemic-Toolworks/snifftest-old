"""Croatia, Sabor election, the national-minority unit (XII. izborna jedinica), 5 Jul 2020 and 16-17 Apr 2024, State Electoral
Commission (izbori.hr) open data. arg: "hr-nat-2020-07-05" (file Rezultati.zip) or "hr-nat-2024-04-17" (file rezultati_sabor.zip, the
zip already read by hr.py for constituencies I-XI; this reader reads only the files 13_12 .. 63_12, which hr.py leaves out).
Layout: inside the zip, CSV/NN_12_rezultati.csv, NN_12_rezultati_posebna.csv and NN_12_rezultati_inozemstvo.csv for NN = 13, 23, 33,
43, 53, 63 (';', cp1250, one header row, one row per polling station; 15 id/count columns, then one column per candidate). Each NN is
a separate ballot for one minority group, held at the same stations: 13 Serb, 23 Hungarian, 33 Italian, 43 Czech and Slovak, 53 the
Austrian/Bulgarian/German/Polish/Roma/Romanian/Rusyn/Russian/Turkish/Ukrainian/Vlach/Jewish group, 63 the Albanian/Bosniak/
Montenegrin/Macedonian/Slovene group (names as the DIP report words them). A voter gets the ballot of the one group they are
registered in; one representative is elected per ballot (who wins is not used here). Hungarian 2020/2024 and Italian 2020 have ONE candidate (unopposed): those ballots are
LEFT OUT of the table (checker's edit, README check b) and named in facts["unopposed_races_left_out"] with their totals.
Poll = file type | Rbr IJ | county | kind | municipality-or-country | Rbr BM | Naziv BM (one row of one file type; the same key in all six
files). File types: ordinary (unit XII's own stations), posebna (special stations: hospitals, prisons, homes; listed under the
constituency I-X they lie in, in the Rbr IJ column), inozemstvo (stations abroad). The six files carry the same stations
(identical key sets, checked). Rows dropped: fully blank rows (Rbr IJ empty, every other cell empty): 2020: 1 in
13_12_rezultati_posebna and 1 in 13_12_rezultati_inozemstvo (and none elsewhere); 2024: none. The files have no total or subtotal
rows. A station with 0 electors is kept (a station with no registered voters of any of the groups). In 2024 the "Ukupno birača" column is 0
at the ordinary and posebna rows (the DIP did not publish minority electors there) and filled only at the stations abroad; kept, not used.
Options = the candidates as the file names them, in the file's order; blank/invalid ballots are not options. Check: at every row the
candidate columns sum to Vazeci listici, EXCEPT the Serb group (13_12), which has three seats: a voter marks up to three candidates,
so its candidate columns sum to more than the valid ballots (31,208 marks on 13,228 valid ballots in 2020); there the check is that no
candidate has more votes than the valid ballots at a station and the marks are at most three per valid ballot. Contests are named as the group (above), kind mixed (offices; no question). Municipality =
Grad/opcina/drzava. Ballot style = "all". Type of poll = the file type (ordinary / posebna / inozemstvo; the file's own split, one
ballot style). facts carries the sums per candidate and the valid ballots per group against the DIP's own totals: 2020 from the
"UKUPNO" boxes of the DIP report (Izvjesce_Sabor_2020.pdf, all six groups); 2024 from the DIP decision of 19 Apr 2024
(Rjesenje19042024.pdf), which gives results for four groups (Hungarian, Italian, Czech and Slovak, the Roma-led group) only; the
Serb and the Albanian/Bosniak/... group of 2024 have no official total in the folder and are compared with nothing."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

GROUPS = [("13", "Serb"), ("23", "Hungarian"), ("33", "Italian"), ("43", "Czech and Slovak"),
          ("53", "Austrian, Bulgarian, German, Polish, Roma, Romanian, Rusyn, Russian, Turkish, Ukrainian, Vlach, Jewish"),
          ("63", "Albanian, Bosniak, Montenegrin, Macedonian, Slovene")]
TYPES = [("", "ordinary"), ("_posebna", "posebna"), ("_inozemstvo", "inozemstvo")]
ZIPS = {"hr-nat-2020-07-05": "Rezultati.zip", "hr-nat-2024-04-17": "rezultati_sabor.zip"}
# official valid ballots and candidate totals per group (DIP), keyed by arg then file number
OFFICIAL = {
    "hr-nat-2020-07-05": {
        "13": {"valid": 13228, "cand": {"MILORAD PUPOVAC": 10733, "DRAGANA JECKOV": 8376, "BORIS MILOŠEVIĆ": 7715,
                                         "SRĐAN MILAKOVIĆ": 2010, "SINIŠA LJUBOJEVIĆ": 1196, "JOVICA RADMANOVIĆ": 1178}},
        "23": {"valid": 2807, "cand": {"RÓBERT JANKOVICS": 2807}},
        "33": {"valid": 890, "cand": {"FURIO RADIN": 890}},
        "43": {"valid": 1694, "cand": {"VLADIMIR BILEK": 1514, "IVAN KOMAK": 180}},
        "53": {"valid": 4772, "cand": {"VELJKO KAJTAZI": 3745, "FRANJO HORVAT": 673, "ROBERT BOSAK": 305, "BARI AHMEDI": 49}},
        "63": {"valid": 5421, "cand": {"ERMINA LEKAJ PRLJASKAJ": 1725, "BERMIN MEŠKIĆ": 1152, "IDRIS SULEJMANI": 1026,
                                        "ARMIN HODŽIĆ": 861, "NEDŽAD HODŽIĆ": 498, "MENSUR FERHATOVIĆ": 113, "HABIB TAHIRI": 46}}},
    "hr-nat-2024-04-17": {
        "23": {"valid": 2804, "cand": {"RÓBERT JANKOVICS": 2804}},
        "33": {"valid": 1907, "cand": {"FURIO RADIN": 971, "CORRADO DUSSICH": 936}},
        "43": {"valid": 1896, "cand": {"VLADIMIR BILEK": 1764, "IVAN KOMAK": 132}},
        "53": {"valid": 4857, "cand": {"VELJKO KAJTAZI": 3017, "FRANJO HORVAT": 1400, "ELVIS KRALJ": 440}}},
}
KEY = ["Rbr IJ", "Županija", "Oznaka Gr/Op/Dr", "Grad/općina/država", "Rbr BM", "Naziv BM"]


def read(root, arg=None):
    arg = arg or "hr-nat-2024-04-17"
    Z = zipfile.ZipFile(Path(root) / arg / ZIPS[arg])
    raw = {}
    dropped_blank = {}
    for num, _ in GROUPS:
        for suf, typ in TYPES:
            t = pd.read_csv(io.BytesIO(Z.read(f"CSV/{num}_12_rezultati{suf}.csv")), sep=";", encoding="cp1250", dtype=str)
            blank = t["Rbr IJ"].isna()
            assert t[blank].drop(columns=[]).isna().all().all(), (num, suf, "a dropped row is not fully blank")
            dropped_blank[f"{num}{suf}"] = int(blank.sum())
            t = t[~blank].copy()
            t["id"] = typ + "|" + t[KEY[0]] + "|" + t[KEY[1]].fillna("") + "|" + t[KEY[2]] + "|" + t[KEY[3]] + "|" + t[KEY[4]] + "|" + t[KEY[5]]
            assert t.id.is_unique, (num, suf)
            raw[(num, typ)] = t
    ids, muni, grp = [], [], []
    for _, typ in TYPES:
        base = raw[(GROUPS[0][0], typ)]
        for num, _ in GROUPS:
            assert set(raw[(num, typ)].id) == set(base.id), (num, typ, "station lists differ")
        ids += list(base.id)
        muni += list(base["Grad/općina/država"])
        grp += [typ] * len(base)
    contests, facts_c, turnout = {}, {}, {}
    for num, gname in GROUPS:
        parts = []
        for _, typ in TYPES:
            t = raw[(num, typ)].set_index("id").loc[[i for i, g in zip(ids, grp) if g == typ]]
            parts.append(t)
        T = pd.concat(parts)
        cols = [c for c in T.columns if T.columns.get_loc(c) >= 15]
        V = T[cols].astype(float).values
        valid = T["Važeći listići"].astype(float).values
        multi = num == "13"   # Serb group: three seats, a ballot carries up to three candidate marks
        if multi:
            assert (V.sum(axis=1) <= 3 * valid).all() and (V.max(axis=1) <= valid).all(), (num, "marks exceed three per valid ballot")
        else:
            assert (V.sum(axis=1) == valid).all(), (num, "candidate columns do not sum to valid ballots")
        assert not np.isnan(V).any(), (num, "blank candidate cell")
        contests[gname] = {"opts": cols, "V": V, "ref": None}
        if not multi:   # the Serb ballot has three seats (several marks a voter): no turnout pair for it
            turnout[gname] = {"voters": T["Glasovalo birača"].astype(float).values}
        off = OFFICIAL[arg].get(num)
        facts_c[gname] = {"valid": int(valid.sum()), "candidate_sums": {c: int(V[:, i].sum()) for i, c in enumerate(cols)},
                          "electors": int(T["Ukupno birača"].astype(float).sum())}
        if off:
            facts_c[gname]["official_valid"] = off["valid"]
            facts_c[gname]["official_candidates"] = off["cand"]
            facts_c[gname]["sums_equal_official"] = bool(int(valid.sum()) == off["valid"] and
                                                          all(facts_c[gname]["candidate_sums"].get(c) == v for c, v in off["cand"].items())
                                                          and set(off["cand"]) == set(cols))
        else:
            facts_c[gname]["official"] = "none in the folder (compared with nothing)"
    # a ballot with one candidate is an unopposed race: left out of the table (README check b), named in facts
    unopposed = {g: facts_c[g] for g, c in list(contests.items()) if len(c["opts"]) == 1}
    for g in unopposed:
        del contests[g]
        turnout.pop(g, None)
    n = len(ids)
    facts = {"polls": n, "polls_by_type": {t: grp.count(t) for _, t in TYPES}, "dropped_blank_rows_by_file": dropped_blank,
             "dropped_total_rows": 0, "groups": facts_c,
             "multi_mark_contests": ["Serb"], "unopposed_races_left_out": list(unopposed), "unopposed_races_left_out_totals": unopposed}
    return {"turnout": turnout, "name": arg + "-manj", "tested_on": f"Croatia, Sabor, national-minority unit XII, {'5 Jul 2020' if '2020' in arg else '17 Apr 2024'}, by polling station",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n, "contests": contests, "facts": facts}
