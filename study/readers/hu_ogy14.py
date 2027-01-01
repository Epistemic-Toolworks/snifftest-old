"""Hungary, National Assembly 6 April 2014, polling-station minutes from the National Election Office (NVI "Korábbi választások feldolgozható adatai", 2014_parlamenti.zip).
arg: "hu-nat-2014-04-06" (the folder name). Kind: two_votes. Contests `list_vote` (national party list) and `constituency_vote` (single-member constituency, OEVK); each is the other's `ref`.
Files read (CSV, Windows-1250, ',' separated, quoted; zip member names are in the DOS code page cp852; the .xlsx twins are not read):
  Listás-szavazás-jkv.csv   list vote   (F = station header row, T = one list's votes at the station)
  Egyéni-szavazás-jkv.csv   constituency vote (F = header, T = one candidate's votes; columns JELÖLT, SZERVEZET)
  Levélben-szavazás-jkv.csv the postal list vote, counted at one national place (one F-like row and one row per list)
A poll: one polling station, id = SZAVAZÓKÖR_AZON without its last letter (county + settlement + station numbers, 10,386 stations, the same in both files). The postal count (1 row, list vote only,
128,429 valid) is a poll of its own: id "mail-83092", type and style "mail", municipality "mail", constituency vote NaN. Rows dropped: none are totals (the files have none).
Options: the list vote's options are the 18 party lists (file order of the list file). The constituency vote's options are the party labels that also stand a list (the T row's SZERVEZET, exact text),
and `other candidates` for every other organisation and for "Független" (independents); candidates sharing a label inside one constituency are summed. A party with no candidate in a constituency has NaN there
(the file has no row), not 0. Options that exist on no ballot of a contest are left out of that contest. Some organisations spell a list differently in the two files (e.g. "ZÖLDEK" against "ZÖLDEK PÁRTJA",
"A HAZA NEM ELADÓ" against "A HAZA NEM ELADÓ MOZGALOM PÁRT"); under the exact-text rule their constituency candidates fall in `other candidates`.
The list file's own valid-ballot count (F row, ÉRVÉNYES) is higher than the 18 party lists at some stations (the gap is probably ballots for the national-minority lists, whose votes are in no file of this zip): at 3,221 stations the 18 party lists sum to
less than that count (facts gives the totals); this is a count of the publisher's, not corrected. The constituency file's valid counts equal the candidate sums at every station.
Municipality: county code + settlement number. Ballot style: the single-member constituency (county code + "-" + OEVK, 106), "mail" for the postal count. Type of poll: the files have no type column, so
under rule 5 the type is the style. (Most constituencies hold under 150 stations, but they are NOT pooled into "other types": that would put one type inside 100+ styles, which rule 5 forbids and _try.py flags; checker's fix, 19 Dec 2026.) Kind: two_votes.
Totals: no total file or row is in the zip; `facts` checks list sums against the station's own printed valid counts and constituency sums against theirs. The publisher's national totals were not found in a machine-readable file for this vote.
"""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

TITLE = {"hu-nat-2014-04-06": "Hungary, National Assembly, 6 April 2014, by polling station (list and constituency vote)"}


def _csv(z, start):
    for i in z.infolist():
        n = i.filename.encode("cp437").decode("cp852")
        if n.startswith("2014_parlamenti/" + start) and n.endswith(".csv"):
            return pd.read_csv(io.BytesIO(z.read(i)), dtype=str, keep_default_na=False, encoding="cp1250")
    raise KeyError(start)


def _split(d):
    k = d["SZAVAZÓKÖR_AZON"].str[-1]
    F = d[k == "F"].copy(); T = d[k == "T"].copy()
    assert len(F) + len(T) == len(d)
    F["id"] = F["SZAVAZÓKÖR_AZON"].str[:-1]; T["id"] = T["SZAVAZÓKÖR_AZON"].str[:-1]
    assert not F["id"].duplicated().any()
    return F.set_index("id"), T


def read(root, arg="hu-nat-2014-04-06"):
    z = zipfile.ZipFile(Path(root) / arg / "2014_parlamenti.zip")
    L = _csv(z, "List"); E = _csv(z, "Egy"); M = _csv(z, "Lev")
    fl, tl = _split(L); fe, te = _split(E)
    assert set(fl.index) == set(fe.index)
    ids = list(fl.index)
    opts_l = list(dict.fromkeys(tl["LISTA"]))
    tl["v"] = pd.to_numeric(tl["SZAVAZAT"], errors="coerce"); te["v"] = pd.to_numeric(te["SZAVAZAT"], errors="coerce")
    lw = tl.pivot_table(index="id", columns="LISTA", values="v", aggfunc="sum", dropna=False).reindex(ids)[opts_l]
    te["lab"] = np.where(te["SZERVEZET"].isin(opts_l), te["SZERVEZET"], "other candidates")
    ew = te.pivot_table(index="id", columns="lab", values="v", aggfunc="sum", dropna=False).reindex(ids)
    opts_e = [c for c in opts_l if c in ew.columns] + (["other candidates"] if "other candidates" in ew.columns else [])
    ew = ew[opts_e]
    mrow = M[M["'LEVÉLBEN'"] == "Levélben"].iloc[0]
    mv = M[M["LISTA"] != ""].set_index("LISTA")["SZAVAZAT"].astype(float)
    mail_l = np.array([float(mv[p]) if p in mv.index else np.nan for p in opts_l])
    VL = np.vstack([lw.to_numpy(float), mail_l])
    VE = np.vstack([ew.to_numpy(float), np.full(len(opts_e), np.nan)])
    h = fl.loc[ids]
    style = list((h["MEGYEKÓD"] + "-" + h["OEVK"]).values) + ["mail"]
    muni = list((h["MEGYEKÓD"] + h["TELEPÜLÉS_SORSZÁM"]).values) + ["mail"]
    cnt = pd.Series(style).value_counts()
    grp = list(style)
    ids_out = ids + ["mail-" + str(mrow["JKV_AZONOSÍTÓ"])]
    vl = pd.to_numeric(fl.loc[ids, "ÉRVÉNYES"]).to_numpy(float); ve = pd.to_numeric(fe.loc[ids, "ÉRVÉNYES"]).to_numpy(float)
    dl = np.nansum(VL[:-1], axis=1) - vl
    de = np.nansum(VE[:-1], axis=1) - ve
    facts = {"stations": len(ids), "polls": len(ids_out), "rows_in_list_file": int(len(L)), "rows_in_constituency_file": int(len(E)), "rows_dropped": 0,
             "blank_vote_cells_list": int(tl["v"].isna().sum()), "blank_vote_cells_constituency": int(te["v"].isna().sum()),
             "list_valid_ballots_F_rows_stations": float(vl.sum()), "list_party_votes_sum_stations": float(np.nansum(VL[:-1])),
             "stations_where_party_list_sum_is_below_own_valid_count": int((dl < 0).sum()), "stations_where_it_is_above": int((dl > 0).sum()),
             "shortfall_total": float(-dl[dl < 0].sum()),
             "mail_valid_F": float(mrow["ÉRVÉNYES"]), "mail_list_votes_sum": float(np.nansum(mail_l)),
             "constituency_valid_stations": float(ve.sum()), "constituency_votes_sum": float(np.nansum(VE[:-1])),
             "stations_where_constituency_sum_differs_from_own_valid_count": int((de != 0).sum()),
             "oevk_polls_over_150": int((cnt >= 150).sum()), "styles": int(cnt.shape[0]),
             "publisher_national_totals": "none in the zip (internal check only)"}
    def _tn(d, c):
        return pd.to_numeric(d.loc[ids, c], errors="coerce").to_numpy(float)
    tn = {"list_vote": {"registered": np.append(_tn(fl, "VÁLASZTÓPOLGÁR"), pd.to_numeric(mrow["VÁLASZTÓPOLGÁR"], errors="coerce")),
                        "voters": np.append(_tn(fl, "MEGJELENTEK"), pd.to_numeric(mrow["ÉRVÉNYES_SZAVAZÁSI_IRATOK"], errors="coerce"))},
          "constituency_vote": {"registered": np.append(_tn(fe, "VÁLASZTÓPOLGÁR"), np.nan), "voters": np.append(_tn(fe, "MEGJELENTEK"), np.nan)}}
    return {"turnout": tn, "name": arg, "tested_on": TITLE[arg], "kind": "two_votes", "ids": ids_out, "muni": muni, "grp": grp, "style": style,
            "contests": {"list_vote": {"opts": opts_l, "V": VL, "ref": "constituency_vote"},
                         "constituency_vote": {"opts": opts_e, "V": VE, "ref": "list_vote"}}, "facts": facts}
