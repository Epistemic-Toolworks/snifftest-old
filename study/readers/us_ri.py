"""Rhode Island Board of Elections, general election 2020-11-03, "rigen2020l" long-format results data file (published on
RI.gov). arg: us-ri-2020-11-03.

File: rigen2020l.zip -> rigen2020l/ ... rigen2020l.asc (dated 11-24-2020, the final file; the zip also holds two earlier
versions, not read). Fixed-width text, one row per contest, candidate and precinct (layout: 20160902_data_description.pdf):
contest number, candidate number, 4-digit precinct code, 6-digit total votes, 14 groups of votes (election day, mail ballots,
...), party, district type, titles and names. "Total Votes" is used (the 14 groups add up to it on every row: checked).
Trailing spaces on a line are stripped in the file, so lines are padded before cutting.

Poll: one precinct code (504 of them: town precincts, and the "Limited", "Presidential" and "Federal Precinct" codes the
Board lists as precincts of their own; no mail or early row exists outside precincts, mail ballots are a group inside each
row). Nothing is added across rows. Rows dropped: none (the file has no total rows). Write-in rows are not options (rule 2).
Municipality: the town named in the precinct name (precinct code first two digits); "Federal Precinct" for the 90xx codes.
Type of poll: "all" (no column for it). Ballot style: "all".
Contest: only President (Presidential Electors) is held at every one of the 504 polls. US Senator is in 465 polls and
statewide Question 1 (name of the state) in 461 (the other polls carry a presidential-only or federal ballot), so they are
left out by the long-ballot rule. kind = "lists" because one contest remains; ref None. Options in the order of the file.
facts: sums of the file against the publisher's statewide.json (same day, 11/24/2020): President matches exactly for every
candidate including write-ins (517,757 in all); Senator and Question 1 sums also equal the json's. The json header says
460 precincts counted for President while the file has 504 codes with President rows (19 of them with zero votes); the
reason for the difference is not stated by the publisher, the totals agree regardless. No cell is blank."""
import re
import zipfile
import json
from pathlib import Path

import numpy as np


def read(root, arg):
    d = Path(root) / arg
    with zipfile.ZipFile(d / "rigen2020l.zip") as zf:
        raw = zf.read("rigen2020l.asc").decode("latin-1")
    rows = [l.rstrip("\r\n").ljust(264) for l in raw.split("\n") if l.strip()]
    pcode = [r[7:11] for r in rows]
    ids = list(dict.fromkeys(pcode)); pos = {p: i for i, p in enumerate(ids)}; n = len(ids)
    pname = {}
    for r in rows:
        pname.setdefault(r[7:11], r[205:235].strip())
    town = {}
    for p in ids:
        m = re.match(r"^(.*?)\s+\d{4}$", pname[p])
        if m: town.setdefault(p[:2], m.group(1))
    muni = [town.get(p[:2], "Federal Precinct") if not p.startswith("90") else "Federal Precinct" for p in ids]
    groups_bad = sum(int(r[11:17]) != sum(int(r[17 + 6 * i:23 + 6 * i]) for i in range(14)) for r in rows)
    by = {}
    for r in rows:
        by.setdefault(r[0:4], []).append(r)
    held = [c for c, rr in by.items() if len({x[7:11] for x in rr}) == n]
    contests = {}; keys = {}
    for c in held:
        rr = by[c]
        title = rr[0][111:167].strip()
        rr = [x for x in rr if "write-in" not in x[167:205].lower()]
        opts = list(dict.fromkeys(x[167:205].strip() for x in rr)); oi = {o: j for j, o in enumerate(opts)}
        M = np.full((n, len(opts)), np.nan)
        for x in rr:
            M[pos[x[7:11]], oi[x[167:205].strip()]] = int(x[11:17])
        contests[title] = {"opts": opts, "V": M, "ref": None}; keys[c] = title
    sj = json.load(open(d / "statewide.json"))
    facts = {"rows_in_file": len(rows), "polls": n, "rows_dropped_as_totals": 0,
             "rows_where_groups_do_not_sum_to_total": int(groups_bad),
             "contests_in_file": len(by), "contests_taken": list(keys.values()),
             "contests_left_out_not_at_every_poll": {"Senator in Congress": len({x[7:11] for x in by["0302"]}),
                                                      "Question 1 (state name)": len({x[7:11] for x in by["0624"]})},
             "write_in_rows_not_options": sum("write-in" in r[167:205].lower() for r in rows if r[0:4] in held),
             "json_precinct_count_president": sj["contests"][0]["precinct_count"]}
    cmp_ = {}
    for c in sj["contests"]:
        cn = {"Presidential Electors For:": "0301", "Senator in Congress": "0302", "1. CHANGING THE OFFICIAL NAME OF THE STATE": "0624"}.get(c["name"])
        if not cn: continue
        fs = {}
        for x in by[cn]:
            fs[x[167:205].strip()] = fs.get(x[167:205].strip(), 0) + int(x[11:17])
        js = {k["name"].replace("&quot;", '"'): int(k["votes"]) for k in c["candidates"]}
        cmp_[c["name"]] = {"file_total_incl_writein": sum(fs.values()), "json_total": int(c["total_votes"]),
                           "candidates_differing": {k: [fs.get(k), v] for k, v in js.items() if fs.get(k) != v}}
    facts["sums_vs_statewide_json"] = cmp_
    return {"name": arg, "tested_on": "Rhode Island general election 2020-11-03: President, by precinct (rigen2020l long-format results file)",
            "kind": "lists", "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n, "contests": contests, "facts": facts}
