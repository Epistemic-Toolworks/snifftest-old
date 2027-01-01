"""Germany, Baden-Wuerttemberg Landtag, 2021 (one vote) and 2026 (two votes), results by Wahlbezirk, Statistisches Landesamt BW.
args: "de-bw-2021-03-14" (LTW21_Bezirke.csv, latin-1 or utf-8, ';'), "de-bw-2026-03-08" (ltw26-ergebnisse.csv, utf-8, ';', Gebietsart rows).
2021: kind lists, one contest "lists" (a candidate per party in each of 70 Wahlkreise). Poll = row of LTW21_Bezirke.csv; id = Gemeindeschluessel + Bezirk text (+ "#n" if repeated).
  A blank cell is a party with no candidate: NaN. Ballot style = Wahlkreis-Nummer; type = the same Wahlkreis (a type must lie inside one style). Totals: row "Land Baden-Württemberg" of LTW21_Kreise.csv.
2026: kind two_votes; contests first_vote (columns D1..D22) and second_vote (F1..F21), named by the PDF Datensatzbeschreibung (copied in the folder).
  Polls = rows of Gebietsart URNENWAHLBEZIRK and BRIEFWAHLBEZIRK; LAND, WAHLKREIS and GEMEINDE rows are totals and are dropped (counted in facts). D22 (other
  Kreiswahlvorschlag: Buendnis Deutschland, PIRATEN or Einzelbewerber by Wahlkreis) is one option "D22 Anderer Kreiswahlvorschlag". Blank cell: NaN.
  Style = Wahlkreisnummer, type = Wahlkreisnummer|Gebietsart. Id = Gebietsart + AGS + Gebietsnummer (+ "#n"). Totals: the LAND row of the same file."""
import csv
from pathlib import Path

import numpy as np
import pandas as pd

F21, F26 = "de-bw-2021-03-14", "de-bw-2026-03-08"
P26 = {"D1": "GRÜNE", "D2": "CDU", "D3": "SPD", "D4": "FDP", "D5": "AfD", "D6": "Die Linke", "D7": "FREIE WÄHLER", "D8": "Die PARTEI", "D9": "dieBasis", "D11": "ÖDP",
       "D12": "Volt", "D13": "Bündnis C", "D16": "BSW", "D17": "Die Gerechtigkeitspartei", "D20": "Tierschutzpartei", "D21": "Werteunion", "D22": "D22 Anderer Kreiswahlvorschlag"}
Q26 = {"F1": "GRÜNE", "F2": "CDU", "F3": "SPD", "F4": "FDP", "F5": "AfD", "F6": "Die Linke", "F7": "FREIE WÄHLER", "F8": "Die PARTEI", "F9": "dieBasis", "F10": "KlimalisteBW",
       "F11": "ÖDP", "F12": "Volt", "F13": "Bündnis C", "F14": "PDH", "F15": "Verjüngungsforschung", "F16": "BSW", "F17": "Die Gerechtigkeitspartei", "F18": "PDR", "F19": "PdF",
       "F20": "Tierschutzpartei", "F21": "Werteunion"}


def _csv(p):
    b = Path(p).read_bytes()
    try: t = b.decode("utf-8")
    except UnicodeDecodeError: t = b.decode("latin-1")
    return pd.read_csv(pd.io.common.StringIO(t), sep=";", dtype=str, keep_default_na=False)


def _suffix(keys):
    s = pd.Series(list(keys)); occ = s.groupby(s, sort=False).cumcount().values
    return [k + (f"#{o + 1}" if o else "") for k, o in zip(s, occ)], int((occ > 0).sum())


def _num(df, cols):
    return df[cols].replace("", np.nan).apply(pd.to_numeric, errors="raise").values.astype(float)


def read(root, arg=F21):
    d = Path(root) / arg
    if arg == F21:
        t = _csv(d / "LTW21_Bezirke.csv"); k = _csv(d / "LTW21_Kreise.csv")
        cols = list(t.columns); a = cols.index("Gültige Stimmen") + 1
        parties = cols[a:]
        V = _num(t, parties)
        assert (V[~np.isnan(V)] >= 0).all()
        gv = _num(t, ["Gültige Stimmen"])[:, 0]
        ids, rep = _suffix(t["Gemeindeschlüssel"] + "|" + t[cols[4]])
        wk = t["Wahlkreis-Nummer"].values
        o = k[k.iloc[:, 0].str.strip() == "Land Baden-Württemberg"].iloc[0]
        diff = {p: float(np.nansum(V[:, j]) - float(o[p] or 0)) for j, p in enumerate(parties) if np.nansum(V[:, j]) != float(o[p] or 0)}
        facts = {"rows": len(t), "repeated_keys_suffixed": rep, "rows_where_party_cells_differ_from_Gueltige": int((np.nansum(V, axis=1) != gv).sum()),
                 "valid_sum": float(gv.sum()), "official_land_valid": float(o["Gültige Stimmen"]), "official_land_differ": diff,
                 "official_source": "LTW21_Kreise.csv row Land Baden-Württemberg", "columns_compared": len(parties)}
        reg = _num(t, ["Wahlberechtigte"])[:, 0]  # the file's own cells "Wahlberechtigte" and "Wähler(innen)"; 0 electors = none of its own: NaN
        turnout = {"registered": np.where(reg == 0, np.nan, reg), "voters": _num(t, ["Wähler(innen)"])[:, 0]}
        return {"turnout": turnout, "name": arg, "tested_on": "Germany, Baden-Wuerttemberg Landtag, 14 March 2021, by polling district", "kind": "lists", "ids": ids,
                "muni": list(t["Gemeindeschlüssel"]), "grp": list(wk), "style": list(wk), "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
    t = _csv(d / "ltw26-ergebnisse.csv")
    land = t[t["Gebietsart"] == "LAND"].iloc[0]
    p = t[t["Gebietsart"].isin(["URNENWAHLBEZIRK", "BRIEFWAHLBEZIRK"])].reset_index(drop=True)
    E = _num(p, list(P26)); Z = _num(p, list(Q26))
    ev = _num(p, ["Erststimmen gueltige (D)"])[:, 0]; zv = _num(p, ["Zweitstimmen gueltige (F)"])[:, 0]
    assert (E[~np.isnan(E)] >= 0).all() and (Z[~np.isnan(Z)] >= 0).all()
    ids, rep = _suffix(p["Gebietsart"] + "|" + p["AGS"] + "|" + p["Gebietsnummer"])
    n = len(p)
    opts = list(dict.fromkeys(list(P26.values()) + list(Q26.values())))
    V1 = np.full((n, len(opts)), np.nan); V2 = V1.copy()
    for j, c in enumerate(P26): V1[:, opts.index(P26[c])] = E[:, j]
    for j, c in enumerate(Q26): V2[:, opts.index(Q26[c])] = Z[:, j]
    cmp = {}
    for nm, M, m in (("first", E, P26), ("second", Z, Q26)):
        for j, c in enumerate(m):
            dv = float(np.nansum(M[:, j])) - float(land[c] or 0)
            if dv: cmp[f"{nm}:{c}"] = dv
    facts = {"rows_in_file": len(t), "total_rows_dropped": int(len(t) - n), "polls": n, "repeated_keys_suffixed": rep, "types": p["Gebietsart"].value_counts().to_dict(),
             "cells_party_vs_Gueltige_differ": {"first": int((np.nansum(E, axis=1) != ev).sum()), "second": int((np.nansum(Z, axis=1) != zv).sum())},
             "valid_first_sum": float(ev.sum()), "valid_second_sum": float(zv.sum()), "official_land_valid": [float(land["Erststimmen gueltige (D)"]), float(land["Zweitstimmen gueltige (F)"])],
             "official_land_differ": cmp, "note_D22_not_summed_into_LAND_by_publisher": True, "official_source": "row LAND of ltw26-ergebnisse.csv"}
    reg = _num(p, ["Wahlberechtigte gesamt (A)"])[:, 0]  # the file's own cells A and B; 0 electors at a postal poll = none of its own: NaN
    turnout = {"registered": np.where(reg == 0, np.nan, reg), "voters": _num(p, ["Waehler gesamt (B)"])[:, 0]}
    return {"turnout": turnout, "name": arg, "tested_on": "Germany, Baden-Wuerttemberg Landtag, 8 March 2026, by polling district", "kind": "two_votes", "ids": ids, "muni": list(p["AGS"]),
            "grp": list(p["Wahlkreisnummer"] + "|" + p["Gebietsart"]), "style": list(p["Wahlkreisnummer"]),
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts}
