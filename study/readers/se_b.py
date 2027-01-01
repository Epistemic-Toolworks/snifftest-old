"""Sweden, by election district (valdistrikt), Valmyndigheten. arg: folder name. Votes read:
  se-nat-2024-06-09   European Parliament, 9 June 2024: slutligt-valresultat-europaparlamentet-2024-vallokalernas-rostrakning.xlsx, sheet rosterEU
  se-region-2022-09-11 regional councils (regionval), 11 Sept 2022: roster-per-distrikt-...-regionval-2022.xlsx, sheet roster_RF
  se-muni-2022-09-11  municipal councils (kommunval), 11 Sept 2022: roster-per-distrikt-...-kommunval-2022.xlsx, sheet roster_KF
  se-nat-2018-09-09   Riksdag, 9 Sept 2018: historik.val.se 2018_R_per_valdistrikt.xlsx, sheet "R antal" (WIDE: one row per district, one column per party)
(se.py, not edited, reads only the 2022 Riksdag file.)
The three 2022/2024 files are in the layout se.py reads: one row per district x party, columns Distrikt (poll id, e.g. E-01-14-0000 = lan 01, kommun 14, district 0000),
Valdistriktskod, Valkretskod, Parti, Röster; text values carry leading spaces (stripped). Rows labelled "Summa giltiga röster", "Valdeltagande", "blanka röster", "övriga ogiltiga",
"ej anmält deltagande" are totals or invalid ballots; "övriga anmälda partier" (write-ins for registered parties without a ballot) is a write-in total: all six dropped.
A party with no votes in a district has no row.
Poll = Distrikt (2018: lan + kommun + district number: the district number alone repeats between municipalities). District number 0000 (2018: 0) is the municipality's
uppsamlingsdistrikt (collecting district: late-arriving advance and other votes); kept as a poll.
Options = the parties as the file orders them by first appearance. European and Riksdag: one national ballot, so a missing row is 0 (as in se.py), style "all", type
"valdistrikt" or "uppsamlingsdistrikt". Regional and municipal: the lists differ by constituency (Valkretskod: regional or municipal constituency), so style = Valkretskod; a party
with no row anywhere in a style is NaN there (not on that ballot, or on it with no votes anywhere in it: the file cannot tell), a party with a row somewhere in the style is 0 at
districts without a row. Type of poll = the style (README rule 5; not pooled into "other types" here, sweep.py does that, so every type lies inside one style). Municipality = lan + kommun code from Distrikt.
2018 wide file: options = party columns M..VL-S (33 columns: M C L KD S V MP SD FI AfS ... VL-S); dropped as not options: ÖVR (övriga anmälda partier, write-ins), OGEJ (invalid, unregistered),
BLANK, OG (other invalid), and the summary columns RÖSTER GILTIGA, RÖSTANDE, RÖSTBERÄTTIGADE, VALDELTAGANDE. A blank cell in a party column is read as 0 (national ballot) and counted in facts.
Kind = lists. ref = None.
facts: sums over polls compared with the publisher's own totals: 2022/2024, the Totalsumma row of sheet PivotAntal in the same workbook (publisher's pivot of the same data, so the
check is arithmetic of the file, not a second source); 2018, the 290 municipality rows of 2018_R_per_kommun.xlsx (separate publisher file)."""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

LONG = {"se-nat-2024-06-09": ("slutligt-valresultat-europaparlamentet-2024-vallokalernas-rostrakning.xlsx", "rosterEU", "nat",
                              "Sweden, European Parliament, 9 June 2024, final count by election district (valdistrikt)"),
        "se-region-2022-09-11": ("roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-regionval-2022.xlsx", "roster_RF", "valkrets",
                                 "Sweden, regional councils, 11 September 2022, final count by election district (valdistrikt)"),
        "se-muni-2022-09-11": ("roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-kommunval-2022.xlsx", "roster_KF", "valkrets",
                               "Sweden, municipal councils, 11 September 2022, final count by election district (valdistrikt)")}
NOT_OPTIONS = {"Summa giltiga röster", "Valdeltagande", "blanka röster", "övriga ogiltiga", "ej anmält deltagande", "övriga anmälda partier"}


def read(root, arg="se-nat-2024-06-09"):
    base = Path(root) / arg
    if arg == "se-nat-2018-09-09":
        return _wide(base, arg)
    f, sheet, mode, what = LONG[arg]
    wb = openpyxl.load_workbook(base / f, read_only=True)
    rows = list(wb[sheet].iter_rows(values_only=True))
    t = pd.DataFrame(rows[1:], columns=[str(c).strip() for c in rows[0]])
    for c in ("Distrikt", "Kommun", "Parti", "Valkretskod"):
        t[c] = t[c].astype(str).str.strip()
    t["Röster"] = pd.to_numeric(t["Röster"])
    p = t.Distrikt.str.split("-", expand=True)
    t["kk"] = p[1] + p[2]
    rest = t[~t.Parti.isin(NOT_OPTIONS)]
    order = list(dict.fromkeys(rest.Parti))
    w = rest.pivot_table(index="Distrikt", columns="Parti", values="Röster", aggfunc="sum")[order]
    info = t.drop_duplicates("Distrikt").set_index("Distrikt").loc[w.index]
    ids = list(w.index)
    n = len(ids)
    V = w.values.astype(float)
    if mode == "nat":
        V = np.nan_to_num(V, nan=0.0)
        grp = ["uppsamlingsdistrikt" if i.endswith("-0000") else "valdistrikt" for i in ids]
        style = ["all"] * n
    else:
        style = list(info.Valkretskod)
        sty = np.array(style)
        for s in set(style):
            m = sty == s
            for j in range(V.shape[1]):
                if np.isnan(V[m, j]).all():
                    continue
                V[m, j] = np.nan_to_num(V[m, j], nan=0.0)
        grp = list(style)   # type = style (rule 5); sweep.py pools types under 150 polls into "other types", so every type here lies inside one style
    ex = {k: float(t[t.Parti == k].Röster.sum()) for k in NOT_OPTIONS}
    # publisher's pivot, Totalsumma row
    pv = list(wb["PivotAntal"].iter_rows(values_only=True))
    hdr = [i for i, r in enumerate(pv) if r[0] == "Radetiketter"][0]
    names = [str(c).strip() if c is not None else None for c in pv[hdr]]
    tot = [r for r in pv if r[0] == "Totalsumma"][0]
    pub = {nm: float(v) for nm, v in zip(names[1:], tot[1:]) if nm and v is not None}
    mine = dict(zip(order, np.nansum(V, axis=0)))
    skip = NOT_OPTIONS | {"Totalsumma", "Summa giltiga röster"}
    differ = {k: (mine.get(k), pub.get(k)) for k in set(mine) | set(pub) if k not in skip and mine.get(k) != pub.get(k)}
    ndist = t.Distrikt.nunique()
    facts = {"rows_in_file": int(len(t)), "polls": n, "polls_in_file": int(ndist), "rows_dropped": "labels " + "; ".join(sorted(NOT_OPTIONS)),
             "options_sum": float(np.nansum(V)), "write_in_registered_parties_dropped": ex["övriga anmälda partier"], "invalid_blank": ex["blanka röster"],
             "invalid_other": ex["övriga ogiltiga"], "invalid_unregistered": ex["ej anmält deltagande"], "file_valid_votes_rows": ex["Summa giltiga röster"],
             "publisher_pivot_totalsumma_parties": float(sum(v for k, v in pub.items() if k in mine)), "publisher_pivot_Totalsumma_column_valid_plus_invalid": pub.get("Totalsumma"),
             "parties_differing_from_pivot_Totalsumma": differ, "uppsamlingsdistrikt": int(sum(i.endswith("-0000") for i in ids)),
             "cells_not_on_ballot": int(np.isnan(V).sum()), "styles": int(len(set(style)))}
    # turnout: voters = the file's own "Valdeltagande" row of the district (all ballots cast); registered = column Röstberättigade (0 = no electors = no figure)
    tn = {"voters": pd.to_numeric(t[t.Parti == "Valdeltagande"].drop_duplicates("Distrikt").set_index("Distrikt")["Röster"]).reindex(ids).to_numpy(float)}
    if "Röstberättigade" in t.columns:
        rg = pd.to_numeric(t["Röstberättigade"]).groupby(t.Distrikt).max().reindex(ids).to_numpy(float)
        rg[rg == 0] = np.nan
        tn["registered"] = rg
    tn = {k: v for k, v in tn.items() if not np.isnan(v).all()}   # 2024 European file has no "Valdeltagande" or valid-total rows: no voters figure
    return {"turnout": tn, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": list(info.kk), "grp": grp, "style": style,
            "contests": {"lists": {"opts": order, "V": V, "ref": None}}, "facts": facts}


def _wide(base, arg):
    wb = openpyxl.load_workbook(base / "2018_R_per_valdistrikt.xlsx", read_only=True)
    rows = list(wb["R antal"].iter_rows(values_only=True))
    t = pd.DataFrame(rows[1:], columns=rows[0])
    cols = list(t.columns)
    opts = cols[cols.index("M"):cols.index("ÖVR")]
    blanks = {c: int(t[c].isna().sum()) for c in opts if t[c].isna().any()}
    V = t[opts].astype(float).fillna(0.0).values
    ids = [f"{int(a):02d}{int(b):02d}-{int(d):04d}" for a, b, d in zip(t["LÄNSKOD"], t["KOMMUNKOD"], t["VALDISTRIKTSKOD"])]
    muni = [f"{int(a):02d}{int(b):02d}" for a, b in zip(t["LÄNSKOD"], t["KOMMUNKOD"])]
    grp = ["uppsamlingsdistrikt" if int(d) == 0 else "valdistrikt" for d in t["VALDISTRIKTSKOD"]]
    n = len(ids)
    k = list(openpyxl.load_workbook(base / "2018_R_per_kommun.xlsx", read_only=True)["R antal"].iter_rows(values_only=True))
    kt = pd.DataFrame(k[1:], columns=k[0])
    bad = 0
    sm = pd.DataFrame(V, columns=opts)
    sm["m"] = muni
    g = sm.groupby("m").sum()
    for _, r in kt.iterrows():
        m = f"{int(r['LÄNSKOD']):02d}{int(r['KOMMUNKOD']):02d}"
        pubv = np.array([0.0 if pd.isna(r[c]) else float(r[c]) for c in opts])
        if m not in g.index or not np.array_equal(g.loc[m].values, pubv):
            bad += 1
    mine = V.sum(axis=0)
    pubnat = np.array([np.nansum(kt[c].astype(float)) for c in opts])
    differ = {o: (float(a), float(b)) for o, a, b in zip(opts, mine, pubnat) if a != b}
    valid_col = float(pd.to_numeric(t["RÖSTER GILTIGA"]).sum())
    ovr = float(pd.to_numeric(t["ÖVR"]).fillna(0).sum())
    facts = {"rows_in_file": int(len(t)), "polls": n, "rows_dropped": "none (no total rows in the sheet)", "options_sum": float(V.sum()),
             "ÖVR_write_ins_dropped": ovr, "file_RÖSTER_GILTIGA_sum": valid_col, "options_plus_ÖVR_minus_RÖSTER_GILTIGA": float(V.sum() + ovr - valid_col),
             "municipality_rows_in_per_kommun_file": int(len(kt)), "municipalities_not_matching_per_kommun_file": int(bad),
             "parties_differing_from_sum_of_per_kommun_file": differ, "blank_cells_read_as_0_by_column": blanks,
             "uppsamlingsdistrikt": int(sum(x == "uppsamlingsdistrikt" for x in grp))}
    tn = {}
    for k, col in (("registered", "RÖSTBERÄTTIGADE"), ("voters", "RÖSTANDE")):   # the sheet's own cells; 0 electors = no figure
        if col in t.columns:
            x = pd.to_numeric(t[col]).to_numpy(float)
            tn[k] = np.where(x == 0, np.nan, x) if k == "registered" else x
    return {"turnout": tn, "name": arg, "tested_on": "Sweden, Riksdag, 9 September 2018, final count by election district (valdistrikt)", "kind": "lists", "ids": ids, "muni": muni,
            "grp": grp, "style": ["all"] * n, "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
