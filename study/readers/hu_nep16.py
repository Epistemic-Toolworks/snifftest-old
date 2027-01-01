"""Hungary, national referendum 2 October 2016 (one question: the EU's compulsory settlement of non-Hungarian citizens), results by polling station (NVI "Korábbi választások feldolgozható adatai", 2016_nepszavazas.zip).
arg: "hu-nat-2016-10-02" (the folder name). Reads, inside 2016_nepszavazas.zip (member names in the DOS code page cp852), 2016_nepszavazas/on20161002_pivot-tal_es_nelkule.xls (old Excel, read with _xls.py) and these sheets:
  "Belf. szavkörök jkv."        10,331 domestic polling stations, one row each (the polls); columns Igen szavazat (I) and Nem szavazat (N), valid ballots (L)
  "Levélben szavazás jkv."      the postal count, one row (counted at one national place)
  "Külképviseleti jkv."         the embassy and consulate count, one row
  "Belf.településszintre összesen"  the domestic settlement totals, with a grand-total row (the publisher's domestic total; used for the check only)
  "Országos eredmény"           the publisher's national result (domestic + postal + abroad); used for the check only
A poll: a domestic station row, id "<Megye kód>|<Település kód>|<Szavazókör>" (unique); the postal row "mail" and the abroad row "abroad" are polls of their own (types "mail" and "abroad"; domestic type "station").
Rows dropped: none are totals in the polls sheet; the settlement totals, the pivot and the control sheets are not read as polls. Every domestic row has status "Jó" and "Nincs jogorvoslat" (no appeal pending).
A blank cell where a count belongs: the abroad row has no Yes, No or valid-ballot figure in the file (only electors 11,231, envelopes 9,360 and stamped ballots 9,207). It is kept as a poll with NaN in both answers (NaN here means
"not published", not "not on the ballot"); the publisher's national result minus the domestic and postal counts gives the abroad Yes and No (facts).
Options: Q1 has the two answers, Igen (Yes) first, Nem (No). Municipality: settlement code with county code ("<Megye kód>-<Település kód>"; "mail", "abroad" for the two). Ballot style "all". Kind: questions.
`facts` compares the domestic station sums with the publisher's domestic settlement-total row, and the stations plus postal plus the abroad figure with the national result.
"""
import zipfile
import importlib.util
from pathlib import Path

import numpy as np

_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

TITLE = {"hu-nat-2016-10-02": "Hungary, national referendum, 2 October 2016, by polling station (one question)"}


def read(root, arg="hu-nat-2016-10-02"):
    z = zipfile.ZipFile(Path(root) / arg / "2016_nepszavazas.zip")
    sh = _xls.sheets(z.read(z.infolist()[0]))
    b = sh["Belf. szavkörök jkv."]
    hdr = b[0]
    assert hdr[13] == "Igen szavazat (I)" and hdr[14] == "Nem szavazat (N)" and hdr[12] == "Érvényes szavazólap (L)", hdr
    ids, muni, grp, V = [], [], [], []
    reg, vot = [], []
    for r in b[1:]:
        ids.append(f"{r[0]}|{r[2]}|{r[4]}"); muni.append(f"{r[0]}-{r[2]}"); grp.append("station"); V.append([r[13], r[14]]); reg.append(r[6]); vot.append(r[9])
    nstat = len(ids)
    assert len(set(ids)) == nstat
    ml = sh["Levélben szavazás jkv."][1]
    ab = sh["Külképviseleti jkv."][1]
    nat = sh["Országos eredmény"][1]
    tot = sh["Belf.településszintre összesen"][-1]
    ids += ["mail", "abroad"]; muni += ["mail", "abroad"]; grp += ["mail", "abroad"]
    V.append([ml[7], ml[8]]); V.append([ab[8], ab[9]])
    reg += [ml[1], ab[1]]; vot += [ml[3], ab[4]]  # stamped ballots in the box: station J, postal "valid ballots in valid papers" J, abroad J
    V = np.array([[np.nan if x is None else float(x) for x in row] for row in V], float)
    st = np.nansum(V[:nstat], axis=0)
    pub_dom = [float(tot[12]), float(tot[13])]
    nat_yes, nat_no = float(nat[13]), float(nat[14])
    facts = {"stations": nstat, "polls": len(ids), "rows_dropped": 0, "blank_vote_cells_in_stations": int(np.isnan(V[:nstat]).sum()),
             "abroad_row_yes_no_blank": bool(np.isnan(V[-1]).all()), "stations_yes": float(st[0]), "stations_no": float(st[1]),
             "publisher_domestic_total_yes_no": pub_dom, "stations_equal_publisher_domestic_total": bool(st[0] == pub_dom[0] and st[1] == pub_dom[1]),
             "postal_yes_no": [float(V[nstat, 0]), float(V[nstat, 1])], "publisher_national_yes_no": [nat_yes, nat_no],
             "national_minus_stations_minus_postal_(abroad_by_difference)": [nat_yes - float(st[0]) - float(V[nstat, 0]), nat_no - float(st[1]) - float(V[nstat, 1])],
             "abroad_valid_ballots_not_in_file": "blank in the abroad row"}
    tn = {"Q1": {"registered": np.array([np.nan if x is None or x == "" else float(x) for x in reg], float),
                 "voters": np.array([np.nan if x is None or x == "" else float(x) for x in vot], float)}}
    return {"turnout": tn, "name": arg, "tested_on": TITLE[arg], "kind": "questions", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * len(ids),
            "contests": {"Q1": {"opts": ["Igen", "Nem"], "V": V, "ref": None}}, "facts": facts}
