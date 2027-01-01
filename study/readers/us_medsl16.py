"""United States, 2016 general election (2016-11-08), statewide contests, by precinct, from the 2016 precinct-level
shapefile set filed on Harvard Dataverse (doi:10.7910/DVN/NH5S2I, "2016 Precinct-Level Election Results", licence CC BY 4.0),
one zip per state in the folder us-medsl-2016. Same shapefile layout as the 2020 and 2024 sets of that series, one
wide row per precinct and one column per candidate, coded G16<office 3><party 1><candidate 3> (see documentation.txt).
arg: "us-medsl-2016/<st>" with the state's two letters in lower case (ak al ar ... wy); or "us-medsl-2016/<st>:offices".
The ":offices" form reads the same thing; it is the form the study uses for ca and ma, whose two-answer measures are
scored from another project's tables. THESE FILES CARRY NO BALLOT MEASURES AT ALL (no measure column in any of the 48
zips), so ":offices" and the plain form give the same table; the suffix is only checked and recorded in facts.
What is read: only the .dbf inside the zip (the attribute table; the geometry is never opened). Only columns whose name
begins G16 (the general election of 8 Nov 2016) followed by six or seven characters. R16 columns (Louisiana's 10 Dec 2016 run-off) and the P16 column of Indiana
(a place name, not a vote) are not votes of this election and are not read. The states differ only in which place
columns they have (table STATES below) and which offices they carry; the code is the same for all.
Contests: the file's own grouping. documentation.txt lists each race as a block of consecutive candidate lines (a blank line between races); the block
is the contest (a block's candidates and its write-in column(s) belong together; several races sharing one office code,
e.g. the three Alabama Supreme Court seats, are therefore separate contests). A column the documentation does not list is matched to the one documentation line
of its office that has no column (same candidate letters, or the office's only unmatched line: Idaho's Stein, Oregon's
Treasurer candidate) and joins that office's race; facts lists each such column. Statewide = every office except U.S. House districts (H01, H02 ... and
HOR), state legislature (HOD, SOV) and the District of Columbia's council (not read: dc is not read, see below); the
at-large House seats (HAL, DEL) are statewide and are taken. Options = the named candidates, in the file's column order.
Write-in columns are not options (rule 2): a column the documentation labels a write-in ("Write-In Votes", "Other
Write-In Votes", "<name> (Write-In)"; Kansas's nine-character G16PREOTH and G16USSOTH are labelled so too), and facts
counts their votes. The candidate letters WRI alone do not make a write-in: Idaho's G16USSCWRI is Ray J. Writz
(Constitution Party, 41,677 votes), an option. The "Other Candidates" column (OOTH: Colorado President and Senate,
Louisiana President) holds valid votes for candidates on the ballot whom the file does not name one by one (checked
against the Clerk of the House's official statistics of the 2016 election: Louisiana's "Other" 18,231 = McMullin 8,547
+ Castle 3,129 + this column's 6,555; Colorado's other parties on the ballot sum to 27,391 of this column's 27,418):
it is an option named "Other Candidates", listed in facts (other_candidates_columns_read_as_an_option).
(These three points were corrected by the checker on 19 Dec 2026; before that Writz and "Other Candidates" were left
out as write-ins and Kansas's two write-in columns were not read.)
A race with only one named candidate (unopposed, or a "yes/no" style seat without a second name) is not a contest of
options: it is left out and listed in facts under unopposed_races_left_out. Nothing else is dropped.
There are no two-answer measures in these files (checked: no column code outside the office codes of documentation.txt).
Names: contests are named as the office ("President", "U.S. Senate", "Governor", ...), with the first candidate's code
added in brackets where one office has several races in the state. Options carry the documentation's own name
("Donald Trump (Republican Party)"); a candidate with no documentation line is named by the column code.
Poll = one row of the dbf = one precinct (or, where the state's file is town-level, the town: Maine; Connecticut, Rhode
Island and New Hampshire carry town districts, wards or towns; see the per-state table STATES: poll columns). Id = the state's poll
columns joined with "|". Rows are not merged, split or dropped (rule 7), with one exception: where the same id repeats
(Florida 74 further rows, New York 4, Maryland, Missouri and Montana 1 each: fragments of areas with no precinct, e.g.
"PAL|0000", "BRO|998", every one of them with zero votes in every column) the further rows are added into the first,
and facts counts them and their votes (0). A row with zero votes everywhere is otherwise kept and counted in facts
(polls_with_no_votes). No totals rows exist in these files.
Type of poll: the files do not publish one: "all". Ballot style: "all" (one statewide ballot). Municipality: the smallest
area the file names above the precinct (county, or town/city/township where it gives one); for Delaware, Hawaii (not
read) and Alaska there is no such name in the file except Alaska's state house district (the first part of its district
code); Delaware's municipality is "Delaware". Counties are the file's county name or, where the file has only a code,
the code.
NOT THE PUBLISHERS' OWN COUNTS. These files are edited re-publications of the states' precinct returns, and the
documentation says so state by state: absentee, early, provisional or federal-only ballots reported countywide were
distributed to precincts by each candidate's share of the precinct-level vote (e.g. all of Alabama's absentee and
provisional ballots, Alaska's early, absentee and questioned ballots, Arkansas 6 counties, Illinois 5 county-wide
president-only counts, Indiana 7 counties, Delaware's three UOCAVA units, Miami-Dade federal ballots); precincts were
merged or split to match boundaries; Georgia's Fort Benning votes were estimated. A cell can therefore hold a share
rounded to a whole number rather than a count the election office published. The reader does not undo any of this;
documentation.txt (in the folder) is the record, and facts["documentation_notes_on_state"] carries the state's
paragraph so the user of a state's table can see which counties were apportioned.
Louisiana: the file's 8 Nov columns (a top-two Senate primary of 24 candidates) are read; the FEC's Louisiana Senate figure
is not that count (it differs by about 884,000), so that one comparison is meaningless and facts says so as numbers only.
Totals: facts compare the sums with the U.S. Federal Election Commission's own state totals for 2016
(federalelections2016.xlsx in the folder, "Table 2" total presidential vote and Trump and Clinton votes, "Table 3" U.S.
Senate vote), against the sum of ALL columns of the office, write-ins included. Where a state has no Senate race
there is no Senate figure. The FEC totals are the states' certified figures; the precinct file is compared with them
as it is."""
import re
import warnings
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pyogrio

SKIP = "documentation.txt"

# poll columns (joined with "|") and municipality (a column, or a tuple of columns joined with "|", or a function)
def _town(s):
    return s.str.replace(r"\s+\d[\d-]*$", "", regex=True)


STATES = {
    "ak": (["DISTRICT", "NAME"], lambda t: t["DISTRICT"].str.split("-").str[0]),
    "al": (["COUNTYFP20", "VTDST16", "NAME16"], "COUNTYFP20"),
    "ar": (["COUNTY_FIP", "PRECINCT"], "COUNTY_NAM"),
    "az": (["PCTNUM"], "CDE_COUNTY"),
    "co": (["COUNTYFP", "VTDST", "PRECINCT"], "COUNTYFP"),
    "ct": (["COUNTYFP20", "NAME20"], lambda t: _town(t["NAME20"])),
    "de": (["PRECINCT"], lambda t: pd.Series("Delaware", index=t.index)),
    "fl": (["COUNTY", "PRECINCT", "PCT_STD"], "COUNTY"),
    "ga": (["FIPS2", "DISTRICT", "PRECINCT_N"], "COUNTY"),
    "ia": (["COUNTY", "DISTRICT", "NAME"], "COUNTY"),
    "id": (["COUNTYFP", "VTDST", "NAME"], "COUNTYFP"),
    "il": (["COUNTYFP", "VTDST", "NAME"], "COUNTYFP"),
    "in": (["COUNTY", "P16", "C", "S", "H"], "COUNTY"),
    "ks": (["COUNTYFP", "NAMELSAD"], "COUNTYFP"),
    "ky": (["COUNTYFP16", "VTDST16", "NAME16"], "COUNTYFP16"),
    "la": (["COUNTYFP10", "VTDST10", "NAME10"], "COUNTYFP10"),
    "ma": (["WP_NAME"], "TOWN"),
    "md": (["JURSCODE", "NUMBER"], "JURSCODE"),
    "me": (["COUNTYFP", "NAME"], "COUNTYFP"),
    "mi": (["PRECINCTID"], ("COUNTYFIPS", "MCD")),
    "mn": (["VTDID"], "COUNTYNAME"),
    "mo": (["COUNTYFP", "NAME"], "COUNTYFP"),
    "ms": (["COUNTYFP16", "VTDST16", "NAME16"], "COUNTYFP16"),
    "mt": (["COUNTYFP10", "NAME", "SOSPRECINC"], "COUNTY"),
    "nc": (["COUNTY_ID", "PREC_ID", "ENR_DESC"], "COUNTY_NAM"),
    "nd": (["COUNTYFP", "PRECINCT"], "COUNTYFP"),
    "ne": (["COUNTYFP", "NAMELSAD"], "COUNTYFP"),
    "nh": (["GEOID20"], "COUNTYFP20"),
    "nj": (["ED_KEY"], ("COUNTY", "MUNINAME")),
    "nm": (["COUNTYFP", "VTDST", "NAME"], "COUNTYNAME"),
    "nv": (["COUNTYFP", "VTDST"], "COUNTY"),
    "ny": (["COUNTYFP", "PRECINCT"], "COUNTY"),
    "oh": (["GEOID"], "COUNTYFP"),
    "ok": (["COUNTY", "PRECINCT"], "COUNTY"),
    "or": (["COUNTY", "PRECINCT", "NAME"], "COUNTY"),
    "pa": (["COUNTYFP", "MCD", "PRECINCT"], ("COUNTYFP", "MCD")),
    "ri": (["GEOID20"], lambda t: _town(t["NAME20"])),
    "sc": (["COUNTY", "PCODE"], "COUNTYNAME"),
    "sd": (["COUNTYFP", "VTDST", "NAME"], "COUNTYFP"),
    "tn": (["COUNTYFP", "VTD", "NAME"], "COUNTYFP"),
    "ut": (["COUNTYID", "PRECINCT"], "COUNTY"),
    "va": (["COUNTYFP", "VTDST", "PRECINCT"], "LOCALITY"),
    "wi": (["CNTY_FIPS", "MCD_FIPS", "CTV", "WARDID", "LABEL"], "MCD_FIPS"),
    "wv": (["COUNTYFP", "VTDST"], "COUNTYFP"),
    "wy": (["COUNTYFP20", "VTDST20", "NAME20"], "COUNTYFP20"),
}
# states with fewer than about 300 units in the file are not read (study rule): vt (278 towns), dc (143 precincts), hi (264)
NOT_READ = {"vt": "278 towns", "dc": "143 precincts", "hi": "264 precincts"}
FILES = {"ia": "ia.zip", "il": "il.zip", "md": "md.zip", "nj": "nj.zip", "oh": "oh.zip", "pa": "pa.zip", "wi": "wi.zip",
         "fl": "fl.zip", "tx": "tx.zip", "vt": "vt.zip"}
NAMES = {
    "al": "Alabama", "ak": "Alaska", "az": "Arizona", "ar": "Arkansas", "ca": "California", "co": "Colorado", "ct": "Connecticut",
    "de": "Delaware", "dc": "District of Columbia", "fl": "Florida", "ga": "Georgia", "hi": "Hawaii", "id": "Idaho", "il": "Illinois",
    "in": "Indiana", "ia": "Iowa", "ks": "Kansas", "ky": "Kentucky", "la": "Louisiana", "me": "Maine", "md": "Maryland",
    "ma": "Massachusetts", "mi": "Michigan", "mn": "Minnesota", "ms": "Mississippi", "mo": "Missouri", "mt": "Montana",
    "ne": "Nebraska", "nv": "Nevada", "nh": "New Hampshire", "nj": "New Jersey", "nm": "New Mexico", "ny": "New York",
    "nc": "North Carolina", "nd": "North Dakota", "oh": "Ohio", "ok": "Oklahoma", "or": "Oregon", "pa": "Pennsylvania",
    "ri": "Rhode Island", "sc": "South Carolina", "sd": "South Dakota", "tn": "Tennessee", "tx": "Texas", "ut": "Utah",
    "vt": "Vermont", "va": "Virginia", "wa": "Washington", "wv": "West Virginia", "wi": "Wisconsin", "wy": "Wyoming"}
OFFICE = {
    "PRE": "President", "USS": "U.S. Senate", "GOV": "Governor", "LTG": "Lieutenant Governor", "ATG": "Attorney General",
    "SOS": "Secretary of State", "TRE": "Treasurer", "AUD": "Auditor", "COM": "Comptroller", "INS": "Insurance Commissioner",
    "AGR": "Agriculture Commissioner", "LAB": "Labor Commissioner", "SPI": "Superintendent of Public Instruction",
    "PSC": "Public Service Commissioner", "PUC": "Public Utilities Commissioner", "RRC": "Railroad Commissioner",
    "SSC": "State Supreme Court", "SAC": "State Court of Appeals", "SCC": "State Criminal Appeals Court",
    "SBE": "State Board of Education", "UBR": "University Board", "RGT": "State University Regent", "HAL": "U.S. House (at large)",
    "DEL": "Delegate to the U.S. House", "LND": "Land Commissioner", "COU": "Council Member"}
NOT_STATEWIDE = re.compile(r"^(H\d\d|HOR|HOD|SOV)$")
CODE = re.compile(r"^(G16\w{6,7})\s+-\s+(.*)$")   # 6: Kansas's write-in columns G16PREOTH and G16USSOTH have nine characters
VOTECOL = re.compile(r"^G16\w{6,7}$")


def _doc_block(root_dir, st, stem):
    lines = (root_dir / SKIP).read_text(encoding="utf-8").splitlines()
    heads = [i for i in range(len(lines) - 1) if lines[i].strip() and re.fullmatch(r"-{3,}", lines[i + 1].strip())]
    start = next(i for i in heads if lines[i].strip() == NAMES[st])
    nxt = [i for i in heads if i > start]
    block = lines[start + 2:(nxt[0] if nxt else len(lines))]
    marks = [i for i, l in enumerate(block) if re.match(r"^\*\w+ file\*", l)]
    if marks:
        pick = [i for i in marks if re.match(rf"^\*{re.escape(stem)} file\*", block[i])]
        if pick:
            i = pick[0]; later = [m for m in marks if m > i]
            block = block[i + 1:(later[0] if later else len(block))]
    return block


def _groups(block):
    """Blocks of consecutive candidate lines -> [[(code, name), ...], ...] and the state's note paragraphs."""
    groups, cur, notes = [], [], []
    for l in block:
        m = CODE.match(l.strip())
        if m:
            cur.append((m.group(1), m.group(2).strip()))
        else:
            if cur:
                groups.append(cur); cur = []
            if l.strip() and not re.match(r"^\d+/\d+/\d+ Update", l.strip()):
                notes.append(l.strip())
    if cur:
        groups.append(cur)
    return groups, notes


def _is_writein(code, name):
    """A write-in column is one the documentation labels so ("Write-In Votes", "Other Write-In Votes", "<name> (Write-In)").
    Only a column with no documentation line (name == code) is judged by its code (party O, candidate WRI / WR2 ...).
    The candidate letters alone do not decide: Idaho's G16USSCWRI is Ray J. Writz (Constitution Party), a candidate on the
    ballot. "Other Candidates" (Colorado, Louisiana) are valid votes for candidates on the ballot whom the file does not
    name one by one: an option (rule 2), not a write-in total."""
    if name != code:
        return "write-in" in name.lower()
    return bool(re.fullmatch(r"OWR[I\d]", code[6:10]))


def _fec(path):
    out = {}
    if not path.exists():
        return out
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        t2 = pd.read_excel(path, sheet_name="Table 2. Electoral &  Pop Vote", header=None)
        t3 = pd.read_excel(path, sheet_name="Table 3. GEVotes for Pres, H, S", header=None)
    for _, r in t2.iterrows():
        s = str(r[0]).strip()
        if re.fullmatch(r"[A-Z]{2}", s) and pd.notna(r[6]):
            out.setdefault(s.lower(), {}).update(trump=r[3], clinton=r[4], pres_total=r[6])
    for _, r in t3.iterrows():
        s = str(r[0]).strip()
        if re.fullmatch(r"[A-Z]{2}", s) and pd.notna(r[2]):
            out.setdefault(s.lower(), {}).update(senate_total=r[2])
    return out


def _num(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else int(x)


def read(root, arg):
    root = Path(root)
    spec = arg.split(":")
    offices_only = len(spec) > 1
    if offices_only:
        assert spec[1] == "offices", arg
    folder, st = spec[0].split("/")
    d = root / folder
    assert st in NAMES, st
    if st in NOT_READ:
        raise ValueError(f"{st} has {NOT_READ[st]} in its file: fewer than about 300 units, not read")
    zp = d / FILES.get(st, f"{st}_2016.zip")
    with zipfile.ZipFile(zp) as z:
        (member,) = [n for n in z.namelist() if n.lower().endswith(".dbf")]
    stem = Path(member).stem
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        t = pyogrio.read_dataframe(f"/vsizip/{zp}/{member}", read_geometry=False)
    rows = len(t)
    cols = [c for c in t.columns if VOTECOL.match(c)]
    meta = [c for c in t.columns if c not in cols]
    pcols, mspec = STATES[st]
    for c in meta:   # a blank place-name cell is an empty string, never "nan"
        t[c] = t[c].astype(object).where(t[c].notna(), "").astype(str).str.strip()
    ids = t[pcols[0]].str.cat([t[c] for c in pcols[1:]], sep="|").tolist() if len(pcols) > 1 else t[pcols[0]].tolist()
    if callable(mspec):
        muni = mspec(t).astype(str)
    elif isinstance(mspec, tuple):
        muni = t[mspec[0]].astype(str).str.cat([t[c].astype(str) for c in mspec[1:]], sep="|")
    else:
        muni = t[mspec].astype(str)
    t = t.assign(_id=ids, _muni=muni.values)
    rep_rows = np.flatnonzero(t["_id"].duplicated().to_numpy())
    repeats = len(rep_rows)
    rep_votes = int(t.iloc[rep_rows][cols].to_numpy(dtype=float).sum()) if repeats else 0
    if repeats:
        summed = t.groupby("_id", sort=False)[cols].sum()
        t = t.drop_duplicates("_id").drop(columns=cols).join(summed, on="_id")
    ids = t["_id"].tolist()
    muni = t["_muni"].tolist()
    n = len(ids)

    block = _doc_block(d, st, stem)
    groups, notes = _groups(block)
    byup = {c.upper(): c for c in cols}
    doc_name = {}
    placed, glist = set(), []
    for g in groups:
        gg = [(byup[c.upper()], nm) for c, nm in g if c.upper() in byup]
        for c, nm in gg:
            doc_name[c] = nm
        if gg:
            glist.append(gg); placed.update(c for c, _ in gg)
    not_doc = [c for c in cols if c not in placed]
    unmatched = [(c, nm) for g in groups for c, nm in g if c.upper() not in byup]
    doc_not_in_file = [c for c, _ in unmatched]
    aliased, extra = {}, {}
    for c in not_doc:
        al = [(dc, nm) for dc, nm in unmatched if dc[3:6] == c[3:6] and dc[7:10] == c[7:10]]
        if not al:   # a transposed code (Oregon's RDUG for RGUD): the one documentation line of the office with no column
            one = [(dc, nm) for dc, nm in unmatched if dc[3:6] == c[3:6]]
            if len(one) == 1 and len([x for x in not_doc if x[3:6] == c[3:6]]) == 1:
                al = one
        if len(al) == 1:   # same office and same candidate letters, only the party letter differs: the documentation's line
            doc_name[c] = al[0][1]; aliased[c] = al[0][0]
            extra.setdefault(("alias", c[3:6]), []).append((c, al[0][1]))
        else:
            extra.setdefault(("own", c[3:6]), []).append((c, c))
    for (kind, off), lst in extra.items():
        same = [g for g in glist if g[0][0][3:6] == off]
        if len(same) == 1:
            same[0].extend(lst)       # its race is the one documented race of the office
        else:
            glist.append(lst)

    contests, sums, unopposed, left_out, writein_votes, whole = {}, {}, [], [], {}, {}
    by_office = {}
    for g in glist:
        by_office.setdefault(g[0][0][3:6], []).append(g)
    for off, gs in by_office.items():
        if NOT_STATEWIDE.match(off):
            left_out.append(off); continue
        for g in gs:
            opts = [(c, doc_name.get(c, c)) for c, _ in g if not _is_writein(c, doc_name.get(c, c))]
            wi = [c for c, _ in g if _is_writein(c, doc_name.get(c, c))]
            label = OFFICE.get(off, off)
            if len(gs) > 1:
                label = f"{label} [{g[0][0][6:]}]"
            if len(opts) < 2:
                unopposed.append(label); continue
            M = t[[c for c, _ in opts]].to_numpy(dtype=float)
            assert np.isfinite(M).all() and (M >= 0).all() and (M == np.round(M)).all()
            contests[label] = {"opts": [nm for _, nm in opts], "V": M, "ref": None}
            sums[label] = int(M.sum())
            whole[label] = int(M.sum() + (t[wi].to_numpy(dtype=float).sum() if wi else 0))
            writein_votes[label] = int(t[wi].to_numpy(dtype=float).sum()) if wi else 0
    assert contests, f"{st}: no contests"
    order = sorted(sums, key=lambda k: -sums[k])
    for k in contests:
        contests[k]["ref"] = order[1] if k == order[0] and len(order) > 1 else (order[0] if k != order[0] else None)

    fec = _fec(d / "federalelections2016.xlsx").get(st, {})
    check = {}
    for code, key in (("PRE", "pres_total"), ("USS", "senate_total")):
        allc = [c for c in cols if c[3:6] == code]
        if allc and key in fec:
            tot = int(t[allc].to_numpy(dtype=float).sum())
            check[key] = {"file_all_columns_incl_write_ins": tot, "fec": _num(fec[key]), "difference": tot - _num(fec[key])}
    for who, key in (("Trump", "trump"), ("Clinton", "clinton")):
        c = [c for c in cols if c[3:6] == "PRE" and who.lower() in doc_name.get(c, "").lower()]
        if c and key in fec:
            v = int(t[c].to_numpy(dtype=float).sum())
            check[key] = {"file": v, "fec": _num(fec[key]), "difference": v - _num(fec[key])}
    zero = int((t[cols].to_numpy(dtype=float).sum(axis=1) == 0).sum())
    facts = {
        "file": f"{zp.name}/{member}", "rows_in_file": int(rows), "polls": n, "state": NAMES[st], "measures_in_file": 0,
        "arg_suffix_offices": offices_only, "vote_columns_g16": len(cols), "columns_not_votes_of_this_election": [c for c in meta],
        "total_rows_dropped": 0, "polls_with_no_votes": zero, "further_rows_of_a_repeated_precinct_added_into_it": repeats, "votes_in_those_further_rows": rep_votes, "contests_taken": len(contests),
        "contests_left_out_not_statewide": sorted(set(left_out)), "unopposed_races_left_out": unopposed,
        "write_in_and_remainder_votes_not_options": writein_votes, "sums_of_options": sums, "sums_with_write_ins": whole,
        "other_candidates_columns_read_as_an_option": [c for c in cols if doc_name.get(c, "").lower() == "other candidates"],
        "columns_not_in_documentation": not_doc, "columns_matched_to_a_documentation_line_by_candidate_letters": aliased, "documentation_codes_not_in_file": doc_not_in_file,
        "documentation_notes_on_state": notes,
        "official": "federalelections2016.xlsx (FEC, Table 2 and Table 3) in the folder: state totals of the 2016 presidential and U.S. Senate votes"
                    if fec else "no FEC figure for this state's offices in federalelections2016.xlsx",
        "sums_against_fec": check,
        "sums_equal_official": (all(v["difference"] == 0 for v in check.values()) if check else None),
    }
    return {"name": f"us-{st}-2016-11-08", "tested_on": f"United States, {NAMES[st]}, statewide contests, 2016-11-08, by precinct (2016 precinct shapefile set, dbf only)",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n, "contests": contests, "facts": facts}
