"""Sweden, regional council (regionval) and municipal council (kommunval) elections of 9 September 2018, and Riksdag, regional and municipal elections of 13 September 2026,
by election district (valdistrikt), Valmyndigheten. arg: folder name:
  se-region-2018-09-09  historik.val.se 2018_L_per_valdistrikt.xlsx, sheet "L antal" (WIDE: one row per district, one column per party); totals 2018_L_per_kommun.xlsx
  se-muni-2018-09-09    historik.val.se 2018_K_per_valdistrikt.xlsx, sheet "K antal"; totals 2018_K_per_kommun.xlsx
  se-nat-2026-09-13     val.se roster-per-distrikt-riksdagsvalet-2026.xlsx, sheet Antal_distrikt (WIDE); totals: sheets Antal_kommun, Antal_valkrets, Antal_lan and, for the
                        national figures, slutligt-valresultat-riksdagen-jamforande-statistik-2022-2026.xlsx
  se-region-2026-09-13  roster-per-distrikt-regionvalen-2026.xlsx, sheet Antal_distrikt; totals: sheets Antal_kommun, Antal_valkrets, Antal_region
  se-muni-2026-09-13    roster-per-distrikt-kommunvalen-2026.xlsx, sheet Antal_distrikt; totals: sheets Antal_kommun, Antal_valkrets
(se.py reads the 2022 Riksdag file, se_b.py the 2022 regional / municipal, 2024 European and 2018 Riksdag files; neither edited.)
Poll = one row of the district sheet (2018: lan + kommun + district number, since the district number repeats between municipalities; 2026: Valdistriktskod, unique). District 0 (2018) and
the districts named "Uppsamlingsdistrikt .." (2026) are the municipality's collecting district (late-arriving advance and other votes): kept as polls. The 2026 files hold no total rows in the district
sheet; the 2018 sheets none either. Options = the party columns as the file orders them. Dropped as not options (2018): OVR (registered parties without a ballot, write-ins), OGEJ (invalid, unregistered),
BLANK, OG (other invalid) and the summary columns RÖSTER GILTIGA, RÖSTANDE, RÖSTBERÄTTIGADE, VALDELTAGANDE (the 2026 wide sheets carry party columns only; their invalid and valid-total figures sit
in the long sheet roster_*, not read for polls, used in facts).
Blank cells: Riksdag 2026 is one national ballot, so a blank is 0 (as se.py); regional / municipal: a party with no number at any district of a style is NaN there (not on that ballot, or on it with no votes
anywhere in it: the file cannot tell), a blank at a district of a style where the party has a number elsewhere is 0 (as se_b.py); counted in facts.
Style: Riksdag "all"; regional = regional constituency (2018 lan + VALKRETSKOD; 2026 Valkretskod); municipal = municipal constituency (2018 lan + kommun + VALKRETSKOD where there is one, else the municipality;
2026 Valkretskod, which is the municipality's own code where it has one constituency). Type of poll = "valdistrikt" / "uppsamlingsdistrikt" for the Riksdag; for regional and municipal the style (README rule 5; not pooled here,
sweep.py pools types under 150 polls). Municipality = lan + kommun code. Kind = lists. ref = None.
facts: sums over polls compared with the publisher's own totals: 2018, the 290 municipality rows of the per_kommun file; 2026, the municipality, constituency and county/region sheets of the same workbook (the publisher's
own aggregation of the same figures, so an arithmetic check of the file) and, for the Riksdag, the national party figures of the separate comparison workbook; also the sum of the long sheet's "Summa giltiga röster" rows."""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd


def _sheet(f, name):
    rows = list(openpyxl.load_workbook(f, read_only=True)[name].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=[str(c).strip() for c in rows[0]])


CFG = {
    "se-region-2018-09-09": dict(f="2018_L_per_valdistrikt.xlsx", sh="L antal", fk="2018_L_per_kommun.xlsx", mode="2018", kind="region",
                                 what="Sweden, regional councils, 9 September 2018, final count by election district (valdistrikt)"),
    "se-muni-2018-09-09": dict(f="2018_K_per_valdistrikt.xlsx", sh="K antal", fk="2018_K_per_kommun.xlsx", mode="2018", kind="muni",
                               what="Sweden, municipal councils, 9 September 2018, final count by election district (valdistrikt)"),
    "se-nat-2026-09-13": dict(f="roster-per-distrikt-riksdagsvalet-2026.xlsx", long="roster_RD", mode="2026", kind="nat",
                              what="Sweden, Riksdag, 13 September 2026, final count by election district (valdistrikt)"),
    "se-region-2026-09-13": dict(f="roster-per-distrikt-regionvalen-2026.xlsx", long="roster_RF", mode="2026", kind="region",
                                 what="Sweden, regional councils, 13 September 2026, final count by election district (valdistrikt)"),
    "se-muni-2026-09-13": dict(f="roster-per-distrikt-kommunvalen-2026.xlsx", long="roster_KF", mode="2026", kind="muni",
                               what="Sweden, municipal councils, 13 September 2026, final count by election district (valdistrikt)"),
}


def read(root, arg="se-nat-2026-09-13"):
    c = CFG[arg]
    base = Path(root) / arg
    t = _sheet(base / c["f"], c["sh"] if c["mode"] == "2018" else "Antal_distrikt")
    cols = list(t.columns)
    if c["mode"] == "2018":
        opts = cols[cols.index("M"):cols.index("ÖVR")]
        lan = t["LÄNSKOD"].astype(int); kom = t["KOMMUNKOD"].astype(int); dis = t["VALDISTRIKTSKOD"].astype(int)
        ids = [f"{a:02d}{b:02d}-{d:04d}" for a, b, d in zip(lan, kom, dis)]
        muni = [f"{a:02d}{b:02d}" for a, b in zip(lan, kom)]
        vk = [("" if pd.isna(v) else str(int(v))) for v in t["VALKRETSKOD"]]
        if c["kind"] == "region":
            style = [f"{a:02d}-{v}" for a, v in zip(lan, vk)]
        else:
            style = [f"{m}-{v}" if v else m for m, v in zip(muni, vk)]
        grp = ["uppsamlingsdistrikt" if d == 0 else "valdistrikt" for d in dis]
    else:
        opts = cols[cols.index("Arbetarepartiet-Socialdemokraterna"):]
        ids = [str(x) for x in t["Valdistriktskod"]]
        muni = [str(x) for x in t["Kommunkod"]]
        nm = t["Valdistriktsnamn"] if "Valdistriktsnamn" in cols else t["Valdistrikt"]
        grp = ["uppsamlingsdistrikt" if str(x).startswith("Uppsamling") else "valdistrikt" for x in nm]
        if c["kind"] == "nat":
            style = ["all"] * len(ids)
        elif c["kind"] == "muni":
            # the constituency NAME (Kommunvalkrets) is what reproduces the publisher's Antal_valkrets sums; the Valkretskod column of the district sheet disagrees with it at
            # some districts (counted in facts), so the style is municipality code + constituency name
            style = [f"{k}|{('' if pd.isna(v) else v)}" for k, v in zip(muni, t["Kommunvalkrets"])]
        else:
            style = [str(x) for x in t["Valkretskod"]]
    n = len(ids)
    assert len(set(ids)) == n, "poll ids not unique"
    W = t[opts].apply(pd.to_numeric).values.astype(float)
    blank = int(np.isnan(W).sum())
    V = W.copy()
    if c["kind"] == "nat" or c["mode"] == "2018" and False:
        V = np.nan_to_num(V, nan=0.0)
    else:
        sty = np.array(style)
        for s in set(style):
            m = sty == s
            for j in range(V.shape[1]):
                if np.isnan(V[m, j]).all():
                    continue
                V[m, j] = np.nan_to_num(V[m, j], nan=0.0)
    if c["kind"] != "nat":
        grp = list(style)   # type = style (rule 5); sweep.py pools types under 150 polls into "other types"
    filled = blank - int(np.isnan(V).sum())
    all_blank_options = [o for j, o in enumerate(opts) if np.isnan(W[:, j]).all()]
    # --- publisher's totals ---
    mm = np.array(muni)
    bad_m = 0
    miss_m = 0
    cmp_units = 0
    if c["mode"] == "2018":
        kt = _sheet(base / c["fk"], c["sh"].replace("antal", "antal"))
        kt["m"] = [f"{int(a):02d}{int(b):02d}" for a, b in zip(kt["LÄNSKOD"], kt["KOMMUNKOD"])]
        pub_cols = [o for o in opts if o in kt.columns]
        unit_tab = kt.set_index("m")[pub_cols]
        opt_ix = [opts.index(o) for o in pub_cols]
        missing_opts = [o for o in opts if o not in kt.columns]
        mine_nat = np.nansum(V, axis=0)
        pub_nat = np.array([np.nansum(pd.to_numeric(kt[o])) for o in pub_cols])
        differ = {o: (float(mine_nat[i]), float(p)) for o, i, p in zip(pub_cols, opt_ix, pub_nat) if mine_nat[i] != p}
        for m, r in unit_tab.iterrows():
            cmp_units += 1
            sel = mm == m
            if not sel.any():
                miss_m += 1
                continue
            a = np.nansum(V[sel][:, opt_ix], axis=0)
            b = np.nan_to_num(pd.to_numeric(r).values.astype(float), nan=0.0)
            if not np.array_equal(a, b):
                bad_m += 1
        extra = {"municipality_rows_in_per_kommun_file": int(len(kt)), "municipalities_not_matching_per_kommun_file": bad_m, "municipality_rows_with_no_district_rows": miss_m,
                 "parties_differing_from_sum_of_per_kommun_file": differ, "options_not_columns_of_per_kommun_file": missing_opts,
                 "ÖVR_write_ins_dropped": float(pd.to_numeric(t["ÖVR"]).fillna(0).sum()), "file_RÖSTER_GILTIGA_sum": float(pd.to_numeric(t["RÖSTER GILTIGA"]).sum())}
        extra["options_plus_ÖVR_minus_RÖSTER_GILTIGA"] = float(np.nansum(V) + extra["ÖVR_write_ins_dropped"] - extra["file_RÖSTER_GILTIGA_sum"])
    else:
        extra = {}
        sheets = {"nat": ["Antal_kommun", "Antal_valkrets", "Antal_län"], "region": ["Antal_kommun", "Antal_valkrets", "Antal_region"], "muni": ["Antal_kommun", "Antal_valkrets"]}[c["kind"]]
        keycols = {"Antal_kommun": ("Kommunkod", lambda: muni), "Antal_valkrets": ("Valkretskod" if c["kind"] != "muni" else "_k", lambda: style if c["kind"] != "nat" else [str(x) for x in t["Valkretskod"]]),
                   "Antal_län": ("Länskod", lambda: [str(x) for x in t["Länskod"]]), "Antal_region": ("Regionkod", lambda: [str(x) for x in t["Regionkod"]])}
        for sh in sheets:
            ut = _sheet(base / c["f"], sh)
            kc, kf = keycols[sh]
            keys = np.array(kf())
            nbad = nmiss = 0
            pc = [o for o in opts if o in ut.columns]
            ix = [opts.index(o) for o in pc]
            if kc == "_k":
                ut["_k"] = [f"{k}|{('' if pd.isna(v) else v)}" for k, v in zip(ut["Kommunkod"], ut["Kommunvalkrets"])]
            for _, r in ut.iterrows():
                sel = keys == str(r[kc])
                if not sel.any():
                    nmiss += 1
                    continue
                a = np.nansum(V[sel][:, ix], axis=0)
                b = np.nan_to_num(pd.to_numeric(r[pc]).values.astype(float), nan=0.0)
                if not np.array_equal(a, b):
                    nbad += 1
            extra[f"{sh}_rows"] = int(len(ut)); extra[f"{sh}_rows_not_matching"] = nbad; extra[f"{sh}_rows_with_no_district_rows"] = nmiss
            extra[f"{sh}_options_not_columns"] = [o for o in opts if o not in ut.columns]
        if c["kind"] == "muni":
            dd = pd.DataFrame({"s": style, "vk": [str(x) for x in t["Valkretskod"]]})
            mode = dd.groupby("s")["vk"].agg(lambda x: x.value_counts().index[0])
            extra["districts_whose_Valkretskod_differs_from_the_code_most_of_their_constituency_name_carries"] = int((dd.vk != dd.s.map(mode)).sum())
        lg = _sheet(base / c["f"], c["long"])
        gv = lg[lg["Parti/kategori"] == "Summa giltiga röster"]
        extra["long_sheet_Summa_giltiga_roster_total"] = float(pd.to_numeric(gv["Röster"]).sum())
        extra["long_sheet_Summa_giltiga_roster_rows"] = int(len(gv))
        extra["options_sum_minus_long_valid_total"] = float(np.nansum(V) - extra["long_sheet_Summa_giltiga_roster_total"])
        for k in ("Ogiltiga röster - blanka", "Ogiltiga röster - övriga", "Ogiltiga röster - ej anmälda partier"):
            extra["long_" + k] = float(pd.to_numeric(lg[lg["Parti/kategori"] == k]["Röster"]).sum())
        if c["kind"] == "nat":
            rk = openpyxl.load_workbook(base / "slutligt-valresultat-riksdagen-jamforande-statistik-2022-2026.xlsx", read_only=True)
            hr = list(rk["Hela riket"].iter_rows(values_only=True))
            pub = {r[0]: r[1] for r in hr[1:] if r[0]}
            mine = dict(zip(opts, np.nansum(V, axis=0)))
            named = {k: (float(mine[k]), float(v)) for k, v in pub.items() if k in mine}
            extra["comparison_workbook_Hela_riket_named_parties_differing"] = {k: v for k, v in named.items() if v[0] != v[1]}
            extra["comparison_workbook_Hela_riket_named_parties_compared"] = len(named)
            others = float(sum(v for k, v in mine.items() if k not in pub))
            extra["comparison_workbook_Ovriga_anmalda_partier_vs_sum_of_other_options"] = (others, float(pub.get("Övriga anmälda partier", np.nan)))
            extra["comparison_workbook_Giltiga_roster_vs_options_sum"] = (float(np.nansum(V)), float(pub.get("Giltiga Röster", np.nan)))
    facts = {"rows_in_file": int(len(t)), "polls": n, "rows_dropped": "none (no total rows in the district sheet)", "options": len(opts), "options_sum": float(np.nansum(V)),
             "blank_cells_in_file": blank, "blank_cells_read_as_0": filled, "cells_not_on_ballot": int(np.isnan(V).sum()), "options_blank_at_every_district": all_blank_options,
             "uppsamlingsdistrikt": int(sum(g == "uppsamlingsdistrikt" for g in grp)) if c["kind"] == "nat" else int(sum(1 for x in ids if x.endswith("-0000") or "Uppsaml" in x)),
             "styles": int(len(set(style))), "unopposed_races_left_out": []}
    facts.update(extra)
    tn = {}
    if c["mode"] == "2018":
        for k, col in (("registered", "RÖSTBERÄTTIGADE"), ("voters", "RÖSTANDE")):   # the sheet's own cells; 0 electors = no figure
            if col in t.columns:
                x = pd.to_numeric(t[col]).to_numpy(float)
                tn[k] = np.where(x == 0, np.nan, x) if k == "registered" else x
    else:   # 2026: the long sheet's "Valdeltagande" row of each district (all ballots cast) and its Röstberättigade (0 = no electors = no figure)
        vd = lg[lg["Parti/kategori"].astype(str).str.strip() == "Valdeltagande"].copy()
        vd["Valdistriktskod"] = vd["Valdistriktskod"].astype(str).str.strip()
        vd = vd.drop_duplicates("Valdistriktskod").set_index("Valdistriktskod").reindex([str(x).strip() for x in ids])
        tn["voters"] = pd.to_numeric(vd["Röster"]).to_numpy(float)
        if "Röstberättigade" in vd.columns:
            x = pd.to_numeric(vd["Röstberättigade"]).to_numpy(float)
            tn["registered"] = np.where(x == 0, np.nan, x)
    return {"turnout": tn, "name": arg, "tested_on": c["what"], "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
