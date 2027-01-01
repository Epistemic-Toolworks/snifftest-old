"""Finland, parliamentary election (eduskuntavaalit) of 2 April 2023, by voting district (aanestysalue). arg: folder name (fi-nat-2023-04-02).
Source: Statistics Finland (Tilastokeskus) StatFin database, PxWeb API, table 13t2 "Puolueiden kannatus ... aanestysalueen mukaan" (the Ministry of Justice
service tulospalvelu.vaalit.fi offers no download file; vaalit.fi/avoin-data sits behind a Cloudflare challenge). Files:
statfin_evaa_13t2_evaa_aanet.csv (UTF-8 with BOM, comma, quoted; columns Vuosi, Alue/Aanestysalue, Ehdokkaan sukupuoli, Puolue, Aanet (lkm.)),
statfin_evaa_13t2_evaa_enn_aanet.csv (same, advance votes only: facts only), statfin_evaa_13sm_ehdokkaat.csv (candidates per party and electoral district),
statfin_evaa_13sx_aanestystiedot.csv (eligible, voted, rejected, approved ballots per area: the publisher's totals).
Rows: each area appears 24 times (one per party code + "Yhteensa"). Areas are in hierarchical order: "Koko maa" (country), then per electoral district
(vaalipiiri) a row "VPnn <name>", then for each municipality a row "KUnnn <name>" followed by its voting districts, labelled "<kunta 3 digits> <alue>
<name>" (e.g. "091 001A Kruununhaka A"). Poll = a voting-district row (label matches ^\\d{3} \\d{3}); id = that label. Dropped (totals): "Koko maa", the 13 "VP" rows,
the 309 "KU" rows, and the party "Yhteensa" (total of parties, used only to check). 1,808 polls remain. There is no separate row for advance votes, abroad or
municipality-wide advance voting: the table assigns every vote (advance included, from the voter's home district) to a voting district, so no
"municipality as one unit" poll exists in this source; the type of poll is therefore the electoral district under README rule 5 (type = style where there
are several styles; one under 150 polls is "other types").
Options = the 23 parties/lists in the table's order (KOK, PS, SDP, ... Muut), "Yhteensa" excluded; 'Muut' (code 99) is the table's pooled other lists. Blank/rejected
votes are not in the table. Municipality = the KU row above the poll (its 3-digit number). Style = electoral district (vaalipiiri, 13; lists differ by district).
The vote table gives 0 for a party with no list in a district, so 'on the ballot' is taken from 13sm: a party with 0 candidates in a district is NaN there
(facts counts votes found in such cells, expected 0). Kind = lists. ref = None.
facts: sums of polls compared with the publisher's country row, its VP and KU rows, and the approved ballots (13sx 'Hyvaksytyt aanestysliput')."""
import re
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg=None):
    arg = arg or "fi-nat-2023-04-02"
    b = Path(root) / arg
    a = pd.read_csv(b / "statfin_evaa_13t2_evaa_aanet.csv", encoding="utf-8-sig")
    a.columns = ["yr", "area", "sex", "party", "v"]
    e = pd.read_csv(b / "statfin_evaa_13t2_evaa_enn_aanet.csv", encoding="utf-8-sig")
    e.columns = a.columns
    cand = pd.read_csv(b / "statfin_evaa_13sm_ehdokkaat.csv", encoding="utf-8-sig")
    cand.columns = ["yr", "party", "sex", "age", "vp", "n"]
    sx = pd.read_csv(b / "statfin_evaa_13sx_aanestystiedot.csv", encoding="utf-8-sig")
    areas = a["area"].drop_duplicates().tolist()
    parties = [p for p in a["party"].drop_duplicates().tolist() if p != "Yhteensä"]
    wide = a.pivot(index="area", columns="party", values="v").reindex(areas)
    wide_adv = e.pivot(index="area", columns="party", values="v").reindex(areas)
    vp = ku = None
    kind, vpof, kuof = {}, {}, {}
    for x in areas:
        if x == "Koko maa":
            kind[x] = "country"
        elif x.startswith("VP"):
            kind[x] = "vp"; vp = x
        elif x.startswith("KU"):
            kind[x] = "ku"; ku = x
        elif re.match(r"^\d{3} \d{3}", x):
            kind[x] = "poll"; vpof[x] = vp; kuof[x] = ku
        else:
            kind[x] = "other"
    polls = [x for x in areas if kind[x] == "poll"]
    V = wide.loc[polls, parties].to_numpy(float).copy()
    style = [vpof[x][5:] for x in polls]  # name after "VPnn "
    vps = sorted({vpof[x] for x in polls})
    nc = cand[(cand["sex"] == "Yhteensä")].pivot_table(index="vp", columns="party", values="n", aggfunc="sum")
    nvotes_in_nolist = 0.0
    nolist_cells = 0
    for v in vps:
        idx = np.array([vpof[x] == v for x in polls])
        for j, p in enumerate(parties):
            n = nc.loc[v, p] if (v in nc.index and p in nc.columns) else 0
            if not n > 0:
                nolist_cells += 1
                nvotes_in_nolist += np.nansum(V[idx, j])
                V[idx, j] = np.nan
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    tot = wide.loc["Koko maa", parties].to_numpy(float)
    mine = np.nansum(V, axis=0)
    own = wide.loc[polls, parties].to_numpy(float).sum(axis=0)
    differ_country = {p: (float(m), float(t)) for p, m, t in zip(parties, own, tot) if m != t}
    sumsq = wide.loc[[x for x in areas if kind[x] in ("vp", "ku")], parties]
    bad_vp = bad_ku = 0
    for lvl, key, of in (("vp", None, vpof), ("ku", None, kuof)):
        g = pd.DataFrame(wide.loc[polls, parties].to_numpy(float), index=[of[x] for x in polls], columns=parties).groupby(level=0).sum()
        pub = wide.loc[g.index, parties]
        nb = int((g.to_numpy() != pub.to_numpy()).any(axis=1).sum())
        if lvl == "vp": bad_vp = nb
        else: bad_ku = nb
    appr = float(sx.loc[sx["Alue"] == "Koko maa", "Hyväksytyt äänestysliput (lkm.)"].iloc[0])
    facts = {"areas_in_file": len(areas), "polls": len(polls), "dropped_country_vp_ku_rows": len(areas) - len(polls),
             "party_votes_polls_sum": float(own.sum()), "publisher_country_party_total": float(tot.sum()),
             "parties_differing_from_country_row": differ_country,
             "publisher_yhteensa_row_country": float(wide.loc["Koko maa", "Yhteensä"]), "publisher_approved_ballots_13sx": appr,
             "vp_rows_whose_polls_do_not_add_to_them": bad_vp, "ku_rows_whose_polls_do_not_add_to_them": bad_ku,
             "no_list_cells_set_nan": nolist_cells, "votes_found_in_no_list_cells": float(nvotes_in_nolist),
             "advance_votes_total_polls": float(wide_adv.loc[polls, parties].to_numpy(float).sum())}
    sxa = sx.set_index("Alue").reindex(polls)
    return {"turnout": {"registered": sxa["Äänioikeutetut (lkm.)"].to_numpy(float), "voters": sxa["Äänestäneet (lkm.)"].to_numpy(float)},
            "name": arg, "tested_on": "Finland, parliamentary election, 2 April 2023, by voting district (aanestysalue)", "kind": "lists",
            "ids": polls, "muni": [kuof[x][2:5] for x in polls], "grp": grp, "style": style,
            "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
