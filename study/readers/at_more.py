"""Austria, BMI final results by municipality (Gemeinde), further votes: Nationalrat 2017, European 2024 and 2019, Federal President 2022 and 2016 (first round,
second round, repeat of the second round). Same publisher and layout family as at.py (which is unchanged), but its Wahlkarten (postal-ballot) rows are NESTED in some
files, so this reader checks instead of assuming. arg: a folder name from FILES.
Layout: one sheet; columns GKZ, Gebietsname, Wahlberechtigte, Abgegebene, Ungueltige, Gueltige, then per list its votes followed by a "%" column (not an option).
A blank cell is a list not on the ballot there: NaN. GKZ = "G" + Land digit + 4 characters. Rows:
  G00000 national row (the publisher's total, used in facts) | G?0000 Land totals | G?A000 regional totals (where present) | G??a00 district totals -> dropped.
  Municipalities: every other row whose name does not start "Wahlkarten" (Vienna: one row per Bezirk).
  Wahlkarten rows (name starts "Wahlkarten", or "Briefwahl" in the EU 2019 file), at up to four levels by code: Austria G00099, Land G?0099, regional G?A099, district G??a99. Where a file carries two levels, one is
  the sum of the other. The reader tries every subset of levels and keeps the one whose municipalities + chosen Wahlkarten rows come closest, list by list, to the national row (finest levels on a tie)
  (the choice is in facts: wahlkarten_levels_kept, and all candidates tried). Municipality column: the area code of the district. Type of poll: municipality vs Wahlkarten
  inside the Land; ballot style: Land (Austria-level Wahlkarten: "Bund"). EU 2019 is published as .xls only and was converted once with LibreOffice to ew19_converted.xlsx."""
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "at-nat-2017-10-15": ("at-nat-2017-10-15/nrw17_endgueltiges_gesamtergebnis.xlsx", "Austria, National Council, 15 October 2017, by municipality (with Wahlkarten units)"),
    "at-eu-2024-06-09": ("at-eu-2024-06-09/endgueltiges_ergebnis_europawahl_26062024.xlsx", "Austria, European Parliament, 9 June 2024, by municipality (with Wahlkarten units)"),
    "at-eu-2019-05-26": ("at-eu-2019-05-26/ew19_converted.xlsx", "Austria, European Parliament, 26 May 2019, by municipality (with Wahlkarten units)"),
    "at-bp-2022-10-09": ("at-bp-2022-10-09/endgueltiges_gesamtergebnis_inkl_briefwahl_bpw22_20221028.xlsx", "Austria, Federal President, 9 October 2022, by municipality (with Wahlkarten units)"),
    "at-bp-2016-04-24": ("at-bp-2016-04-24/endgueltiges_gesamtergebnis_bpw16_1wg.xlsx", "Austria, Federal President first round, 24 April 2016, by municipality (with Wahlkarten units)"),
    "at-bp-2016-05-22": ("at-bp-2016-05-22/endgueltiges_gesamtergebnis_bpw16_2wg.xlsx", "Austria, Federal President second round, 22 May 2016 (later annulled), by municipality (with Wahlkarten units)"),
    "at-bp-2016-12-04": ("at-bp-2016-12-04/endgueltiges_gesamtergebnis_bpw16_2wg_wh.xlsx", "Austria, Federal President repeat of the second round, 4 December 2016, by municipality (with Wahlkarten units)"),
}


def read(root, arg=None):
    path, what = FILES[arg]
    raw = pd.read_excel(Path(root) / path, header=None, dtype=object)
    names = [str(x) for x in raw.iloc[0]]
    pc = [i for i in range(6, raw.shape[1]) if not names[i].startswith("%") and names[i] != "nan"]
    parties = [" ".join(names[i].split()) for i in pc]
    t = raw[raw[0].astype(str).str.match(r"^G[0-9A-Z]{5}$")].copy()
    code = t[0].astype(str).str.strip().values
    s = np.array([c[1:] for c in code]); nm = t[1].astype(str).values
    P = np.column_stack([pd.to_numeric(t[i], errors="coerce").values for i in pc]).astype(float)
    valid = pd.to_numeric(t[5], errors="coerce").values
    isw = np.array([n.startswith(("Wahlkarten", "Briefwahl")) for n in nm])
    nat = code == "G00000"
    land = np.array([x[1:] == "0000" for x in s]) & ~nat
    regl = np.array([x[1].isalpha() for x in s])
    reg_tot = regl & np.array([x[2:] == "000" for x in s])
    dist = ~regl & np.array([x[1:3] != "00" for x in s]) & ~nat
    dist_tot = dist & np.array([x[3:] == "00" for x in s]) & ~isw
    lvl = np.full(len(s), -1)
    for i, x in enumerate(s):
        if isw[i]:
            lvl[i] = 0 if x[1:3] == "00" and x[0] == "0" else 1 if x[1:3] == "00" else 2 if x[1].isalpha() else 3
    muni = ~isw & ~nat & ~land & ~reg_tot & ~dist_tot
    natrow = np.nan_to_num(P[nat][0])
    present = sorted(set(lvl[lvl >= 0]))
    base = np.nansum(P[muni], axis=0); tried = []; best = None
    for r in range(len(present) + 1):
        for sub in itertools.combinations(present, r):
            tot = base + sum((np.nansum(P[lvl == l], axis=0) for l in sub), np.zeros(len(parties)))
            err = float(np.abs(tot - natrow).sum())
            tried.append({"levels": list(map(int, sub)), "sum_abs_difference_to_national_row": err})
            key = (err, [-x for x in sorted(sub, reverse=True)])  # least difference; on a tie the finest levels
            if best is None or key < best[0]: best = (key, sub, tot)
    chosen = best[1]; diff = best[2] - natrow
    off = {parties[j]: float(diff[j]) for j in range(len(parties)) if abs(diff[j]) > 0.5}
    pk = np.isin(lvl, chosen)
    keep = muni | pk
    landname = {x[0]: n for x, n, l in zip(s, nm, land) if l}; landname["0"] = "Bund"
    lname = np.array([landname.get(x[0], "Land " + x[0]) for x in s])
    mu = []
    for c, x, l in zip(code, s, lvl):
        mu.append("G" + x[0] + "0000" if l in (0, 1) else "G" + x[:2] + "000" if l == 2 else "G" + x[:3] + "00")
    V = P[keep]
    grp = [(a + " Wahlkarten") if p else a for a, p in zip(lname[keep], pk[keep])]
    facts = {"rows_in_file": int(len(t)), "dropped_national": int(nat.sum()), "dropped_land_totals": int(land.sum()), "dropped_regional_totals": int(reg_tot.sum()),
             "dropped_district_totals": int(dist_tot.sum()), "kept_municipalities": int(muni.sum()), "wahlkarten_rows_in_file": int(isw.sum()), "wahlkarten_levels_present": list(map(int, present)),
             "wahlkarten_levels_kept": list(map(int, chosen)), "kept_wahlkarten_units": int(pk.sum()), "subsets_tried": tried,
             "valid_votes_polls": float(np.nansum(V)), "valid_votes_national_row": float(valid[nat][0]), "party_sums_equal_national_row": not off, "party_sum_minus_national_row_where_not_zero": off,
             "party_sums_equal_sum_of_land_rows": bool(np.array_equal(np.nansum(V, axis=0), np.nansum(P[land], axis=0))),
             "party_sum_minus_sum_of_land_rows_where_not_zero": {parties[j]: float(d) for j, d in enumerate(np.nansum(V, axis=0) - np.nansum(P[land], axis=0)) if d != 0},
             "source": "G00000 row of the same file"}
    reg = pd.to_numeric(t[2], errors="coerce").to_numpy(float); vot = pd.to_numeric(t[3], errors="coerce").to_numpy(float)
    reg = np.where(reg > 0, reg, np.nan)  # Wahlkarten units state 0 electors: no figure
    kk = np.asarray(keep)
    turnout = {"registered": reg[kk], "voters": vot[kk]}  # file's own Wahlberechtigte and Abgegebene cells
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "lists", "ids": list(code[keep]), "muni": [m for m, k in zip(mu, keep) if k], "grp": grp, "style": list(lname[keep]),
            "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
