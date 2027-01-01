"""Hungary, National Assembly 12 April 2026, single-member constituency (OEVK) vote by polling station (NVI, "Országgyűlési képviselők
választása 2026 - letölthető és továbbfeldolgozható adatok", file "Szavazóköri eredmények - egyéni").
arg: "hu-nat-2026-04-12-oevk" (the folder name). File: Varmegye_OEVK_EGYENI_szavazokori_eredmenyek_2026.zip = 20 old Excel files (one per county and
Budapest, read with _xls.py), one sheet per constituency ("01. evk" ...: 106 in all) plus a sheet "Paraméterek" holding the legend of the minutes'
columns and the list of candidates by constituency and ballot number (name only: the file names NO organisation for any candidate).
Kind: races. One contest `oevk_vote`, ref None. Style = county-OEVK (the sheet).
A poll: one station row of a constituency sheet, id = "Szavazókör az." (county-settlement-station-check digit, unique over the 106 sheets, asserted).
Rows dropped: rows with no station id (counted in facts); there are no total rows in the sheets. The postal count (levelben_szavazas_eredmenyei_2026.xls)
is a list-vote file only: this file has no postal poll.
Options: the candidates. Because the file gives no organisation, a candidate cannot be put under a party label (README rule 6 `races`: one column per party label), so
here each candidate is its own option, named "<county> <OEVK> no.<ballot number> <NAME>" as the legend prints it, and has a value only in its own constituency (NaN in every
other style: not on that ballot). Ballot order = the file's candidate numbers. The first column group of the sheet (01, 02, ...) is the candidate's ballot number; the
number of candidate columns in each sheet equals the legend's number of candidates for that constituency (asserted). NE (valid ballots) must equal the sum of candidate columns at
each station: checked, differences listed in facts.
Municipality: county code + settlement number from the station id (first two groups). Type of poll: no column in the file, so the type is the style (README rule 5).
A blank cell where a count belongs is read NaN and counted in facts.
Totals: the page and file hold no total row and no summary file (the official totals are on vtr.valasztas.hu, script-driven). facts therefore gives (1) the row-level check above,
(2) a cross-check with the party-list file of the same election and stations (folder hu-nat-2026-04-12): the stations are compared by id, and the number of voters who
voted in the station (FE here, FL there) station by station; differences are listed. The publisher's national constituency totals were NOT compared."""
import re
import zipfile
import importlib.util
from pathlib import Path

import numpy as np

_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

ZN = "Varmegye_OEVK_EGYENI_szavazokori_eredmenyek_2026.zip"
LIST_ZIP = "hu-nat-2026-04-12/Varmegye_Listas_szavazokori_eredmenyek_2026.zip"


def _num(x):
    if x is None or (isinstance(x, str) and not x.strip()):
        return np.nan
    return float(x)


def read(root, arg="hu-nat-2026-04-12-oevk"):
    root = Path(root)
    z = zipfile.ZipFile(root / arg / ZN)
    names = [i for i in z.infolist() if i.filename.lower().endswith(".xls")]
    ids, muni, style, rows, blanks, norowid = [], [], [], [], 0, 0
    cand = {}
    reg_e, vot_e = [], []
    sheets_read = 0
    for it in names:
        sh = _xls.sheets(z.read(it))
        par = sh["Paraméterek"]
        k = next(i for i, r in enumerate(par) if r and r[0] == "VÁRMEGYE")
        fc = {}
        for r in par[k + 1:]:
            v = [x for x in r if x is not None]
            if len(v) >= 4:
                fc.setdefault(str(v[1]).strip(), []).append((int(float(v[2])), str(v[3]).strip()))
                county_name = str(v[0]).strip()  # one county per file
        for sn, v in sh.items():
            if sn == "Paraméterek":
                continue
            county = county_name
            oevk = sn.split(".")[0].strip()
            cand[(county, oevk)] = fc[oevk]
            hdr = [("" if c is None else str(c).strip()) for c in v[1]]
            ncand = len([h for h in hdr if re.fullmatch(r"\d\d", h)])
            legend = sorted(cand[(county, oevk)])
            assert [a for a, _ in legend] == list(range(1, ncand + 1)) and ncand == len(legend), (county, oevk, ncand, len(legend))
            ci = [hdr.index(f"{j:02d}") for j in range(1, ncand + 1)]
            ni, si = hdr.index("NE"), 1
            sheets_read += 1
            for r in v[2:]:
                sid = r[si] if len(r) > si else None
                if sid is None or not str(sid).strip():
                    norowid += 1
                    continue
                vals = [_num(r[j]) for j in ci]
                blanks += int(np.isnan(vals).sum())
                rows.append((str(sid).strip(), r[0], f"{county}-{oevk}", vals, _num(r[ni]), _num(r[hdr.index("FE")]),
                             [(n) for _, n in legend]))
                reg_e.append(_num(r[hdr.index("EE")])); vot_e.append(_num(r[hdr.index("JE")]))  # EE electors in all, JE voters who appeared in all (people; KE = stamped ballots = valid + invalid, not handed over)
    all_ids = [x[0] for x in rows]
    assert len(set(all_ids)) == len(all_ids), "station ids repeat across constituency sheets"
    opts, colof, struck, struck_votes = [], {}, [], 0.0
    for st in dict.fromkeys(x[2] for x in rows):
        cty, ok = st.rsplit("-", 1)
        legend = sorted(cand[(cty, ok)])
        for no, nm in legend:
            if nm.strip().upper() == "KIESETT":  # struck-off candidate: the legend keeps the number, no valid vote can go to it
                struck.append(f"{cty} {ok} no.{no}")
                continue
            colof[(st, no)] = len(opts)
            opts.append(f"{cty} {ok} no.{no} {nm}")
    V = np.full((len(rows), len(opts)), np.nan)
    rowdiff = []
    for p, (sid, town, st, vals, ne, fe, _) in enumerate(rows):
        for no, x in enumerate(vals, 1):
            if (st, no) in colof:
                V[p, colof[(st, no)]] = x
            else:
                struck_votes += x
        assert np.nansum(vals) == np.nansum(V[p]), "votes in a struck-off column"
        if np.nansum(vals) != ne:
            rowdiff.append((sid, float(np.nansum(vals)), ne))
    ids = all_ids
    muni = ["-".join(s.split("-")[:2]) for s in ids]
    style = [x[2] for x in rows]
    # cross-check with the list-vote file of the same election
    cross = {"list_file_present": False}
    lp = root / LIST_ZIP
    if lp.exists():
        zl = zipfile.ZipFile(lp)
        lf = {}
        for it in zl.infolist():
            if not it.filename.lower().endswith(".xls"):
                continue
            sh = _xls.sheets(zl.read(it))
            for sn, v in sh.items():
                if sn == "Paraméterek" or sn.endswith("nemz"):
                    continue
                hdr = [("" if c is None else str(c).strip()) for c in v[1]]
                fi = hdr.index("FL")
                for r in v[2:]:
                    if r[1] is not None and str(r[1]).strip():
                        lf[str(r[1]).strip()] = _num(r[fi])
        mine = {x[0]: x[5] for x in rows}
        only_here = sorted(set(mine) - set(lf)); only_there = sorted(set(lf) - set(mine))
        both = sorted(set(mine) & set(lf))
        dif = [(s, mine[s], lf[s]) for s in both if mine[s] != lf[s]]
        cross = {"list_file_present": True, "stations_here": len(mine), "stations_in_list_file": len(lf), "stations_in_both": len(both),
                 "only_in_this_file": only_here[:5], "n_only_in_this_file": len(only_here), "only_in_list_file": only_there[:5],
                 "n_only_in_list_file": len(only_there), "voters_in_station_FE_vs_FL_differences": len(dif), "first_differences(id, FE, FL)": dif[:6]}
    facts = {"rows_in_files": len(rows) + norowid, "dropped_rows_without_station_id": norowid, "dropped_total_rows": 0, "polls": len(rows),
             "constituency_sheets": sheets_read, "candidates": len(opts), "blank_cells_in_counts": blanks,
             "valid_ballots_NE_total": int(np.nansum([x[4] for x in rows])), "candidate_votes_total": int(np.nansum(V)),
             "stations_where_candidate_sum_differs_from_NE": len(rowdiff), "first_such_stations(id, sum, NE)": rowdiff[:6],
             "publisher_totals": "none in the file or on the download page (national totals only on the script-driven vtr.valasztas.hu); "
                                 "row-level check and a cross-check with the party-list file only",
             "cross_check_with_list_file": cross,
             "struck_off_candidates_KIESETT_not_options": len(struck), "votes_in_struck_off_columns": float(struck_votes),
             "no_organisation_in_file": True, "unopposed_races_left_out": []}
    return {"turnout": {"registered": np.array(reg_e, float), "voters": np.array(vot_e, float)},
            "name": arg, "tested_on": "Hungary, National Assembly, 12 April 2026, single-member constituency vote by polling station (candidates as options)",
            "kind": "races", "ids": ids, "muni": muni, "grp": style, "style": style,
            "contests": {"oevk_vote": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
