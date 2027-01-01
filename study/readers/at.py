"""Austria, National Council (Nationalratswahl), final result by municipality (BMI xlsx, one sheet).
arg: folder name, "at-nat-2024-09-29" (default) or "at-nat-2019-09-29".
File: one row per area, code GKZ = "G" + 5 characters (Land digit; 2 characters; 2 characters). Recognised by code:
  G00000                              Austria total                                  -> dropped (the publisher's national total, used in facts)
  G?0000                              Land total                                     -> dropped
  G?A000, G?B000 ... (letter at 3rd)  regional constituency (Regionalwahlkreis) total -> dropped
  G??a00 (Bezirk / Stimmbezirk, digits) district total                                -> dropped
  Wahlkarten rows (code ending 99; the name starts "Wahlkarten"): postal-ballot units counted at the
      district (G??a99), regional constituency (G?A099) or Land (G?0099) level. These are SEPARATE units with
      their own votes (each total row above = its municipalities + its Wahlkarten row), so they STAY as polls,
      with their own type "<Land> Wahlkarten".
  everything else (codes ending 01..98)                                               -> the polls: the municipalities (Gemeinden;
      in Vienna the one row per Bezirk).
Options: the parties in the file's column order (the "%" columns are not options). Blank/invalid are not options.
Style: the Land (parties differ by Land: a party with no list in the Land is empty in the file and is NaN here).
Type of poll: the Land name for municipalities, "<Land> Wahlkarten" for postal units (type kept inside one style).
Municipality: the district (Bezirk) for municipality rows and district Wahlkarten rows; the regional constituency for
regional Wahlkarten rows; the Land for Land Wahlkarten rows. Kind: lists. ref: None.
facts: rows dropped by level, publisher's G00000 totals vs the sum of polls, and vs the sum of the Land rows."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "at-nat-2024-09-29": ("at-nat-2024-09-29/endgueltiges_ergebnis_beschluss_bundeswahlbehoerde_16102024.xlsx", "Austria, National Council, 29 September 2024, by municipality (with Wahlkarten units)"),
    "at-nat-2019-09-29": ("at-nat-2019-09-29/endgultiges_gesamtergebnis_nrw19_16102019.xlsx", "Austria, National Council, 29 September 2019, by municipality (with Wahlkarten units)"),
}


def read(root, arg=None):
    arg = arg or "at-nat-2024-09-29"
    path, what = FILES[arg]
    raw = pd.read_excel(Path(root) / path, header=None, dtype=object)
    names = [str(x) for x in raw.iloc[0]]
    pc = [i for i in range(6, raw.shape[1]) if not names[i].startswith("%") and names[i] != "nan"]
    parties = [names[i] for i in pc]
    t = raw[raw[0].astype(str).str.match(r"^G[0-9A-Z]{5}$")].copy()
    code = t[0].astype(str).str.strip()
    s = code.str[1:]
    nm = t[1].astype(str)
    num = lambda c: pd.to_numeric(t[c], errors="coerce")
    valid = num(5).values
    P = np.column_stack([pd.to_numeric(t[i], errors="coerce").values for i in pc]).astype(float)
    nat = (code == "G00000").values
    land = (s.str[1:] == "0000").values & ~nat
    land_pk = (s.str[1:3] == "00").values & (s.str[3:] == "99").values
    reg = s.str[1].str.match(r"[A-Z]").values
    reg_tot = reg & (s.str[2:] == "000").values
    reg_pk = reg & (s.str[2:] == "099").values
    dist = ~reg & ~(s.str[1:3] == "00").values & ~nat
    dist_tot = dist & (s.str[3:] == "00").values
    dist_pk = dist & (s.str[3:] == "99").values
    muni = dist & ~dist_tot & ~dist_pk
    pk = land_pk | reg_pk | dist_pk
    assert (nm[pk].str.startswith("Wahlkarten")).all() and not nm[~pk].str.startswith("Wahlkarten").any()
    keep = muni | pk
    landname = {c[0]: n for c, n in zip(s[land], nm[land])}
    lname = s.str[0].map(landname).values
    areaname = {c: n for c, n in zip(code[land | reg_tot | dist_tot], nm[land | reg_tot | dist_tot])}
    ids = code[keep].tolist()
    grp = [(l + " Wahlkarten") if p else l for l, p in zip(lname[keep], pk[keep])]
    mu = []
    for c, p, r, lp in zip(code[keep], pk[keep], reg_pk[keep], land_pk[keep]):
        ss = c[1:]
        mu.append("G" + ss[0] + "0000" if lp else ("G" + ss[:2] + "000" if r else "G" + ss[:3] + "00"))
    V = P[keep.values if hasattr(keep, "values") else keep]
    natrow = P[nat][0]
    summ = np.nansum(V, axis=0)
    landsum = np.nansum(P[land], axis=0)
    facts = {"rows_in_file": int(len(t)), "dropped_national": int(nat.sum()), "dropped_land_totals": int(land.sum()),
             "dropped_regional_totals": int(reg_tot.sum()), "dropped_district_totals": int(dist_tot.sum()),
             "kept_municipalities": int(muni.sum()), "kept_wahlkarten_units": int(pk.sum()),
             "valid_votes_polls": float(np.nansum(V)), "valid_votes_national_row": float(valid[nat][0]),
             "party_sums_equal_national_row": bool(np.allclose(summ, np.nan_to_num(natrow))),
             "party_sums_equal_sum_of_land_rows": bool(np.allclose(summ, landsum)),
             "valid_column_sum_polls": float(np.nansum(valid[keep])), "source": "G00000 row of the same file"}
    reg = pd.to_numeric(t[2], errors="coerce").to_numpy(float); vot = pd.to_numeric(t[3], errors="coerce").to_numpy(float)
    reg = np.where(reg > 0, reg, np.nan)  # Wahlkarten units state 0 electors: no figure
    kk = np.asarray(keep)
    turnout = {"registered": reg[kk], "voters": vot[kk]}  # file's own Wahlberechtigte and Abgegebene cells
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": mu, "grp": grp, "style": [x for x in lname[keep]],
            "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
