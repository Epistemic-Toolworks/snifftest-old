"""Manitoba, provincial general elections of 21 September 1999 (37th), 3 June 2003 (38th) and 22 May 2007 (39th), Elections Manitoba "Results by poll" zipped Excel files, from
https://www.electionsmanitoba.ca/en/Results/PreviousElections/<year>. arg: the data folder's name: ca-mb-1999-09-21, ca-mb-2003-06-03, ca-mb-2007-05-22.
Three layouts, all one row per candidate per voting area ("long" form):
  1999: 37GE.zip holds "37th General Election Results By Poll.xlsx", one sheet (v_VotesbyPoll_GM): ElectoralDivision, PollID, PollName, CandidateName, PartyAbbrev, TotalVotes,
        Declined, Rejected (no registered voters).
  2003: 38GE.zip holds "38th General Election Results By Poll.xls" (Excel 97-2003, read with the repository's _xls.py; no library is installed), the same columns plus RegisteredVote.
  2007: 39GE.zip holds 57 workbooks "<Division>_Candidate_by_VA.xlsx" (one per electoral division): Electoral Division, Voting Area, Voting Place, Candidate Last Name, Candidate First
        Name, Political Affiliation ("NDP / NPD"), Ballots Cast for Candidate, Rejected, Declined, Total Ballots Cast, Registered Voters; a party legend follows the data rows
        (rows whose first cell is not the workbook's division name, or with no voting area or no candidate name: dropped, counted in facts).
Kind races: one contest, one seat per division, candidates differ by division. Style = municipality = the electoral division (the file has no area between the voting area and the division).
Poll (rule 1) = one voting area (division + poll id [+ place name in 2007]) with all its candidate rows; rows are never merged or split. There are no total rows in the long files;
nothing is dropped except the 2007 legend rows. A poll key that repeats a candidate (should not happen) would start a second poll: counted in facts (0).
Poll id = division | poll id | place name.
Options: one column per party label = the party text before "/" ("NDP / NPD" -> NDP; labels as published otherwise); "Ind."/"IND" and any label two candidates of one division share are
summed in "other candidates"; NaN where the division had no candidate with that label. Rejected and Declined are not options.
Type of poll (no column; from the poll id, as in ca_mb.py / ca_mb11.py): a number, with or without a letter (21A) or a pair (2/3) -> "voting area"; Adv- -> "advance"; IMVS / IMP / IVS / IP ->
"institutional moving" / "institutional"; NR -> "non-resident advance"; Abs, Hmbd (and 1999 Z-polls named Absentee / Homebound) -> "absentee / homebound"; WIB, SBB (and Z-polls named Special
Blank) -> "write-in"; anything else -> "other special".
Totals: the publisher's "Summary_of_Results_GE<year>.xls" (an xlsx file despite its name: per division registered voters, votes cast, party votes, rejected, declined, and a "Totals / Totaux"
row) and "<nn>GE Summary of Votes Received.xls" (2007 only used: candidate votes by division) are in the folder; the reader adds the polls up per division and party against the
summary (facts list every difference and the provincial totals row). Blank cells: a vote cell left empty is read as 0 and counted in facts. NaN means only "not on the ballot"."""
import io
import re
import sys
import warnings
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _xls  # noqa: E402

OTHER = "other candidates"
IND = ("IND", "IND.", "")
FILES = {"ca-mb-1999-09-21": ("37GE.zip", 1999, "Manitoba, provincial general election, 21 September 1999, by voting area"),
         "ca-mb-2003-06-03": ("38GE.zip", 2003, "Manitoba, provincial general election, 3 June 2003, by voting area"),
         "ca-mb-2007-05-22": ("39GE.zip", 2007, "Manitoba, provincial general election, 22 May 2007, by voting area")}


def _t(x):
    return "" if x is None else re.sub(r"\s+", " ", str(x)).strip()


def _num(x):
    if x is None or (isinstance(x, str) and x.strip() == ""):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(",", "")
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s) else None


def _dkey(s):
    return re.sub(r"[^a-z]", "", _t(s).split(" / ")[0].lower())


def _type(pid, name):
    u = _t(pid).upper()
    n = _t(name).upper()
    if re.fullmatch(r"\d+(\.0)?[A-Z]?(/\d+[A-Z]?)?", u) or re.fullmatch(r"\d+-\d+[A-Z]?(/\d+[A-Z]?)?", u):
        return "voting area"
    if re.fullmatch(r"\d+-\d+/\d+[A-Z]?", u):
        return "voting area"
    if re.search(r"(^|-)ADV", u):
        return "advance"
    if re.search(r"(^|-)(IMVS|IMP)", u):
        return "institutional moving"
    if re.search(r"(^|-)(IVS|IP)-?\d", u):
        return "institutional"
    if re.search(r"(^|-)NR$", u):
        return "non-resident advance"
    if re.search(r"(^|-)(X?ABS|Y?HMBD)$", u):
        return "absentee / homebound"
    if re.search(r"(^|-)(WIB|ZSBB)$", u):
        return "write-in"
    if re.fullmatch(r"Z\d+", u):
        return "absentee / homebound" if ("ABSENTEE" in n or "HOMEBOUND" in n) else "write-in" if "BLANK" in n else "other special"
    return "other special"


def _load(root, arg):
    zname, year, _ = FILES[arg]
    zf = zipfile.ZipFile(Path(root) / arg / zname)
    out = []   # rows: (division, pollid, place, candidate, party, votes, rejected, declined, registered, total_cast)
    legend = 0; files = 0; split_rows = 0
    if year == 2007:
        import openpyxl
        for n in sorted(zf.namelist()):
            if not n.endswith(".xlsx"): continue
            files += 1
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                wb = openpyxl.load_workbook(io.BytesIO(zf.read(n)), data_only=True)
            ws = wb.worksheets[0]
            allr = [list(r) + [None] * 11 for i, r in enumerate(ws.iter_rows(values_only=True)) if i > 0]
            divname = Counter(_t(r[0]) for r in allr if r[1] not in (None, "")).most_common(1)[0][0]
            for r in allr:
                if r[11] not in (None, "") and r[1] not in (None, ""):
                    # the voting place name held a comma and was split over two cells: merge them, shift the rest left
                    r[2] = f"{_t(r[2])}, {_t(r[3])}"; r[3:11] = r[4:12]; r[11] = None; split_rows += 1
                if _t(r[0]) != divname or r[1] in (None, "") or r[3] in (None, ""):
                    if any(c not in (None, "") for c in r): legend += 1
                    continue
                out.append((_t(r[0]), _t(r[1]), _t(r[2]), f"{_t(r[3])}, {_t(r[4])}", _t(r[5]).split("/")[0].strip(), r[6], r[7], r[8], r[10], r[9]))
    else:
        inner = [n for n in zf.namelist() if n.lower().endswith((".xls", ".xlsx"))]
        assert len(inner) == 1, inner
        files = 1
        if inner[0].lower().endswith(".xls"):
            rows = list(_xls.sheets(zf.read(inner[0])).values())[0]
        else:
            import openpyxl
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                wb = openpyxl.load_workbook(io.BytesIO(zf.read(inner[0])), data_only=True)
            rows = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
        for r in rows[1:]:
            r = list(r) + [None] * 9
            if r[0] in (None, "") and r[3] in (None, ""): continue
            out.append((_t(r[0]), _t(r[1]), _t(r[2]), _t(r[3]), _t(r[4]), r[5], r[7], r[6], r[8], None))
    return out, legend, files, split_rows


def _summary(root, arg, year):
    import openpyxl
    p = Path(root) / arg / f"Summary_of_Results_GE{year}.xls"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ws = openpyxl.load_workbook(io.BytesIO(p.read_bytes()), data_only=True).worksheets[0]
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    h = R[0]
    cols = {}
    for j, x in enumerate(h):
        t = _t(x)
        if j >= 5 and t:
            cols[j] = t.split("/")[0].strip()
    return R, cols


def read(root, arg="ca-mb-2007-05-22"):
    arg = arg or "ca-mb-2007-05-22"
    zname, year, what = FILES[arg]
    L, legend, nfiles, split_rows = _load(root, arg)
    # group rows into polls, in file order
    polls = []          # each: dict(div, pid, place, cands list [(name, party, votes)], rej, dec, reg, cast)
    cur = {}
    dup = 0; blank = 0
    for (div, pid, place, cand, party, v, rej, dec, reg, cast) in L:
        key = (div, pid, place)
        p = cur.get(key)
        if p is None or any(c[0] == cand for c in p["c"]):
            if p is not None: dup += 1
            p = {"div": div, "pid": pid, "place": place, "c": [], "rej": _num(rej), "dec": _num(dec), "reg": _num(reg), "cast": _num(cast)}
            polls.append(p); cur[key] = p
        x = _num(v)
        if x is None: blank += 1; x = 0.0
        p["c"].append((cand, party, x))
    # per-division party labels
    divs = list(dict.fromkeys(p["div"] for p in polls))
    shared = set(); n_ind = 0
    div_labels = {}
    for d in divs:
        cl = {}
        for p in polls:
            if p["div"] == d:
                for cand, party, _ in p["c"]: cl[cand] = party
        cnt = Counter(cl.values())
        m = {}
        for cand, party in cl.items():
            if party.upper() in IND: m[cand] = OTHER; n_ind += 1
            elif cnt[party] > 1: m[cand] = OTHER; shared.add((d, party))
            else: m[cand] = party
        div_labels[d] = m
    order = []
    for d in divs:
        for lab in div_labels[d].values():
            if lab not in order: order.append(lab)
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(polls)
    V = np.full((n, len(opts)), np.nan)
    ids, muni, grp, style = [], [], [], []
    seen = set(); rej_blank = 0; cast_bad = 0; cast_checked = 0; reg_by = defaultdict(float)
    by_div = defaultdict(lambda: defaultdict(float)); rej_by = defaultdict(float); dec_by = defaultdict(float)
    for i, p in enumerate(polls):
        d = p["div"]
        pid = f"{d}|{p['pid']}|{p['place']}"
        k = 2
        base = pid
        while pid in seen:
            pid = f"{base}|{k}"; k += 1
        seen.add(pid)
        for cand, party, x in p["c"]:
            lab = div_labels[d][cand]
            j = opts.index(lab)
            V[i, j] = (0 if np.isnan(V[i, j]) else V[i, j]) + x
            by_div[_dkey(d)][party if lab != OTHER else (party if party.upper() in IND else party)] += x
        rej = p["rej"] if p["rej"] is not None else 0.0
        dec = p["dec"] if p["dec"] is not None else 0.0
        if p["rej"] is None: rej_blank += 1
        rej_by[_dkey(d)] += rej; dec_by[_dkey(d)] += dec
        if p["cast"] is not None:
            cast_checked += 1
            if sum(c[2] for c in p["c"]) + rej + dec != p["cast"]: cast_bad += 1
        if p["reg"] is not None: reg_by[_dkey(d)] += p["reg"]
        ids.append(pid); muni.append(d.split(" / ")[0].strip()); style.append(d.split(" / ")[0].strip()); grp.append(_type(p["pid"], p["place"]))
    # Rule 4: NaN only where the division has no candidate with that label. A poll the file lists without a row for a candidate of its own division (an all-zero poll with
    # no candidate rows, or a poll whose rows repeat one candidate and omit another) has that candidate on the ballot: the cell is 0 there, not NaN. No vote count changes.
    cells_nan_to_0 = 0
    for d in set(style):
        ix = np.array([i for i, s_ in enumerate(style) if s_ == d])
        for k in np.where(~np.isnan(V[ix]).all(axis=0))[0]:
            m = np.isnan(V[ix, k]); V[ix[m], k] = 0.0; cells_nan_to_0 += int(m.sum())
    # compare with the publisher's Summary_of_Results workbook
    R, cols = _summary(root, arg, year)
    diffs = []; prov = {}; rows_ok = 0
    def pnorm(s):
        s = s.strip().rstrip(".").upper()
        return "IND" if s in ("IND", "") else s
    for r in R[1:]:
        lab = _t(r[0])
        if not lab or lab.startswith("0.") : continue
        if lab.lower().startswith("totals"):
            prov = {cols[j]: _num(r[j]) for j in cols if _num(r[j]) is not None}
            continue
        dk = _dkey(lab)
        if dk not in by_div: diffs.append((lab, "division not in the long file")); continue
        ours = defaultdict(float)
        for party, x in by_div[dk].items(): ours[pnorm(party)] += x
        bad = []
        for j, name in cols.items():
            nm = pnorm(name)
            if nm.startswith("REJECT"):
                pub = _num(r[j]) or 0.0; mine = rej_by[dk]
            elif nm.startswith("DECLIN"):
                pub = _num(r[j]) or 0.0; mine = dec_by[dk]
            elif nm.startswith(("REGIST", "VOTES CAST", "TURNOUT", "MEMBER", "ELECT", "TOTAL", "PLURALITY")):
                continue
            else:
                pub = _num(r[j]) or 0.0; mine = ours.get(nm, 0.0)
            if pub != mine: bad.append((name, int(mine), int(pub)))
        if bad: diffs.append((lab, bad))
        else: rows_ok += 1
    pol_party = defaultdict(float)
    for dk in by_div:
        for party, x in by_div[dk].items(): pol_party[pnorm(party)] += x
    prov_diff = {}
    for name, pub in prov.items():
        nm = pnorm(name)
        if nm.startswith(("REGIST", "VOTES CAST", "TURNOUT", "PLURALITY")): continue
        mine = sum(rej_by.values()) if nm.startswith("REJECT") else sum(dec_by.values()) if nm.startswith("DECLIN") else pol_party.get(nm, 0.0)
        if mine != pub: prov_diff[name] = (int(mine), int(pub))
    tc = Counter(grp)
    facts = {"divisions": len(divs), "polls": n, "candidate_rows": len(L), "workbooks": nfiles, "candidates": sum(len(m) for m in div_labels.values()),
             "dropped": f"{legend} non-data rows (party legend / blank-name rows)" if year == 2007 else "none (no total rows in the long file)",
             "polls_started_by_a_repeated_candidate": dup, "rows_whose_voting_place_name_was_split_over_two_cells_and_merged (2007)": split_rows, "blank_vote_cells_read_as_0": blank, "polls_with_blank_Rejected_cell_read_as_0": rej_blank,
             "polls_with_a_filled_Total_Ballots_Cast_cell": cast_checked, "of_which_candidates+rejected+declined_differ_from_it": cast_bad,
             "Summary_of_Results_rows_(divisions)_equal_to_this_table_in_every_party_column_rejected_declined": f"{rows_ok} of {len(R) - 3}",
             "differences (division, [(column, ours, theirs)])": diffs[:12], "n_differences": len(diffs),
             "publisher_provincial_Totals_row": prov, "provincial_columns_differing (column: ours, theirs)": prov_diff,
             "cells_set_to_0_not_NaN_because_the_poll_has_no_row_for_a_candidate_of_its_own_division (all of them in polls with no vote for that candidate)": cells_nan_to_0, "valid_votes": int(np.nansum(V)), "rejected": int(sum(rej_by.values())), "declined": int(sum(dec_by.values())),
             "types_of_poll": dict(tc), "other_candidates": f"{n_ind} candidates labelled Ind.; party labels shared by two candidates of a division: {sorted(shared)}"}
    # turnout: the poll's own Registered Voters cell (2003, 2007) and Total Ballots Cast cell (2007); the 1999 / 2003 files have no stated ballots-cast cell. 0 = no figure.
    tn = {}
    for key, name in (("reg", "registered"), ("cast", "voters")):
        a = np.array([float(p[key]) if p[key] else np.nan for p in polls], float)
        if np.isfinite(a).any():
            tn[name] = a
    out_t = {"turnout": tn} if tn else {}
    return {**out_t, "name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
