"""United States, 2018 general election (2018-11-06), MEDSL precinct returns for one state: the statewide offices and the
statewide two-answer measures. File: MEDSL/2018-elections-official, folder individual_states, "2018-<st>-precinct-general.zip"
(one csv per state, one row per precinct x office x district x candidate x way of voting; a few states carry a county or a
"jurisdiction" column under another name, and Wisconsin writes its values in lower case: the reader maps both).
arg: "us-medsl-2018/<st>" with <st> the two-letter lower-case postal code (the zips sit together in the folder
us-medsl-2018). name = "us-<st>-2018-11-06". kind = "mixed". 51 files: the 50 states and DC.

Poll: county_name + (jurisdiction_name where it is not the county, as in us_medsl.py) + precinct, exactly the file's strings.
Rows of one poll by way of voting (election day, early, absentee, provisional, machine, mail ...) are the same poll and
are added (README, long ballots). A poll whose rows all carry one way of voting, and not TOTAL or blank, takes that way
as its type (a county-wide absentee or early-voting row is such a poll: a place where ballots are counted apart); every
other poll has type "all". Municipality = jurisdiction_name, or the county where there is none.

Rows dropped (rule 1, and rule 2 for non-options):
 - total rows: a precinct named TOTAL(S), COUNTY TOTAL(S), GRAND TOTAL(S) (counted in facts; most files have none).
 - rows of a poll that are the sum of its other rows: where a poll's contest carries a mode "TOTAL" row beside rows by
   way of voting (Arizona, Connecticut, Delaware, Florida and a few others), the "TOTAL" row is the poll's number and the
   rows by way of voting are its parts and are dropped; facts compares them (rows compared, rows equal, difference).
   Where there is no "TOTAL" row the rows by way of voting are added.
 - rows that are not options: write-ins (the writein column TRUE, or a candidate called WRITEIN / WRITE-IN / SCATTERING),
   over-votes, under-votes, blank / void / spoiled / rejected ballots, "NONE", "NO CANDIDATE (FILED)", "CAST VOTES" and
   the other counts a few files carry in the candidate column ("<name> - OVERVOTES", "TIMES BLANK VOTED", NY "TOTAL",
   "FEDERAL VOTES" ...). Counted in facts by kind. "NONE OF THESE CANDIDATES" (Nevada) is a valid choice and stays.
 - rows of offices that are not contests: registered voters, ballots cast, turnout, straight-ticket counts, UOCAVA counts,
   "TOTAL VOTES"/"TOTAL REG" and the like (names in facts).
 A negative count (a few rows in Iowa, Indiana, Michigan, North Carolina, New York, Utah) is not a count: the row stays,
   the poll's cell for that option is NaN, and facts count the cells per contest.

Contests (statewide): the README's "held at every poll" is read through the file's own columns, because 2018 files have no
contest-type column. A contest is an (office, district, special) triple; special = the file's "special" column TRUE (Minnesota
and Mississippi each hold a regular and a special US Senate race). It is statewide when (a) at least one of its candidates
appears in 75 % or more of the file's counties (a county or district office has candidates in one county or a few), and
(b) it is on at least 60 % of the file's polls (90 % in a file with a single county value: Alaska, DC). A poll that lacks a
kept contest (federal-only overseas ballots, absentee-only polls, polls a county left a race out of, North Dakota's 207
polls that carry only the attorney general's race) has NaN for it; every poll is style "all" (README; a "partial"
style would put one type of poll in two styles, fixed 19 Dec by the checker) and facts count the polls lacking k contests. Polls that carry no kept contest are dropped (counted in facts).
The strict "every poll" is relaxed because it would drop the governor's race of Alaska for one poll.
Virginia's file keeps the Senate race and the two amendment questions on two sets of polls with no precinct in common (the
questions only in "TOTAL" rows under another spelling of the precinct); with no contest on 60 % of the polls the reader
keeps the contests sharing polls with the contest with the most votes (the Senate) and facts lists the rest as left out:
the polls are never re-keyed (README rule 7).
Options = candidates as named, in order of first appearance. A candidate who appears under two party lines at one poll
(fusion: Connecticut, New York) is one option per line, "NAME (PARTY)"; rows repeating poll, candidate, party and way (New York
lists some lines twice) are added and counted. A candidate named in the file but present in under half the counties (a
registered or hand-written write-in: Indiana's, Illinois', New Jersey's) is dropped as a write-in (rule 2); facts name each with
its votes. Contests whose only row text is "NONE OF THESE CANDIDATES" (Nevada's six state questions: the file carries no YES/NO
rows) are dropped, named in facts. A candidate missing from a poll that carries the contest has NaN there (counted).
Two-answer contests: YES/NO, FOR/AGAINST, APPROVE/REJECT pairs are questions "Q: <title>". Judicial retention, which the file
writes as "<judge> - YES" / "<judge> - NO" in one contest of several judges, is split into one question per judge,
"Q: <title> - <judge>", opts YES, NO as the file orders them. All other contests are named as the file names them (title, plus
the district where it is not STATEWIDE or blank, plus " (special)").
California and Massachusetts: their 2018-11-06 statewide questions were scored from another project's tables, so the
reader leaves the questions of those two states out (offices only), as the coordinator's list says; facts name them.
ref (README): the contest of its family with the most valid votes in the file; for that contest the second most; a contest
alone in its family refers to the largest of the other family.

Totals: MEDSL publishes no totals file. The folder holds the FEC's "Federal Elections 2018" workbook (official certified US Senate
totals, 34 races in 33 states); VERIFY.txt sets this reader's US Senate sums against its "Total State Votes". facts holds the
file's own sums per option, the write-in votes dropped per contest, and the rows-by-way against TOTAL-row comparison;
"sums_equal_official" is None because the other offices have no official total in the folder."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ANSWERS = {"FOR", "AGAINST", "YES", "NO", "APPROVE", "REJECT", "APPROVED", "REJECTED", "RETAIN", "NOT RETAIN", "DO NOT RETAIN",
           "REMOVE", "RETAINED", "NOT RETAINED", "MAINTAINED", "REPEALED", "ADOPT", "OPPOSE", "SUPPORT"}
TOTAL_NAME = r"(?i)\s*((county|grand|precinct)\s+)?totals?\s*"
NONOPT = re.compile(
    r"^(|WRITE.?INS?|SCATTER\w*( VOTES)?|(UNDER|OVER)[ /]?(UNDER|OVER)?[ /]?VOTES?|BLANK(/VOID| BALLOTS)?|VOID|SPOILED|REJECTED"
    r"|NONE|NO CANDIDATE( FILED)?|CAST VOTES|TOTAL|FEDERAL VOTES|STATE VOTES|SPECIAL VOTES|TIMES BLANK VOTED"
    r"|.* - (OVERVOTES|UNDERVOTES|BLANK BALLOTS|TIMES BLANK VOTED)|BALLOTS CAST.*|REGISTERED VOTERS.*)$")
NONCONTEST = re.compile(
    r"(?i)registered voters|ballots cast|turnout|straight|total reg|total votes|^total$|uocava|election day registration|"
    r"voters? - total|ballots? counted|eligible|precincts? (?:reporting|counted)|^ballots$|^voters$|^registration$")
_REG_NAMES = {"REGISTERED VOTERS", "REGISTERED VOTERS - TOTAL", "REGISTERED VOTERS-TOTAL", "TOTAL REGISTERED VOTERS", "TOTAL REGISTRATION",
              "REGISTRATION", "TOTAL NUMBER OF REGISTERED VOTERS", "VOTER REGISTRATION"}
_VOT_NAMES = {"BALLOTS CAST", "BALLOTS CAST - TOTAL", "BALLOTS CAST-TOTAL", "TOTAL BALLOTS CAST", "BALLOTS COUNTED", "NUMBER OF BALLOTS CAST"}
_TURNOUT_NAMES = {"TURNOUT"}   # Texas 2018's TURNOUT line (a count: 926 voters at a precinct whose Senate votes add to 926); read only where no ballots-cast cell exists


def _stated_cells(t, ids, vm=None):
    """Per-poll registered voters / ballots cast from the file's own cells (an office or a candidate line named REGISTERED VOTERS,
    BALLOTS CAST ...: tables above). A poll's cell = its TOTAL (or no-way, or UNSPECIFIED) row, else the ways added (voters only;
    registered is not added over ways). Several cells of a poll that disagree, a poll that has been split in two ("#k") and a "*" cell
    give NaN. vm = the ways of voting of the vote rows the reader adds, by poll: a cell made of way rows (no TOTAL row) that lacks one of
    those ways does not cover the same ballots as the votes and gives NaN."""
    num = pd.to_numeric(t.votes, errors="coerce")
    on = t.office.str.upper().str.replace(r"\s+", " ", regex=True).str.strip()
    nc = t.candidate.str.upper().str.replace(r"\s+", " ", regex=True).str.strip()
    isT = t["mode"].str.upper().isin(["TOTAL", "", "UNSPECIFIED"])
    split = set()
    for i in ids:
        if re.search(r"#\d+$", i):
            split.update((i, re.sub(r"#\d+$", "", i)))
    out = {}
    for kind, tiers in (("registered", (_REG_NAMES,)), ("voters", (_VOT_NAMES, _TURNOUT_NAMES))):
        per = None
        for names in tiers:
            for m in (on.isin(names) & (nc.isin(names) | (nc == "")), nc.isin(names) & ~on.isin(names)):   # office-level cells first, then lines inside a contest
                if not m.any():
                    continue
                k = [t.poll[m], on[m], nc[m]]
                s_t = num[m].where(isT[m]).groupby(k).sum(min_count=1)
                s_w = num[m].where(~isT[m]).groupby(k).sum(min_count=1)
                n_w = (~isT[m] & num[m].notna()).groupby(k).sum()
                val = s_t.where(s_t.notna(), s_w if kind == "voters" else s_w.where(n_w == 1))
                if vm is not None:
                    fm = t["mode"][m].where(~isT[m] & num[m].notna()).groupby(k).agg(lambda x: frozenset(x.dropna()))
                    ok = [bool(s_t.get(i, np.nan) == s_t.get(i, np.nan)) or vm.get(i[0], frozenset()) <= fm.get(i, frozenset()) for i in val.index]
                    val = val.where(ok)
                g = val.groupby(level=0)
                p = g.min().where(g.min() == g.max())
                per = p if per is None else per.combine_first(p)
        if per is None:
            continue
        arr = np.array([np.nan if i in split else per.get(i, np.nan) for i in ids], float)
        if np.isfinite(arr).any():
            out[kind] = arr
    if len(out) == 2:   # a registered figure of 0 beside ballots cast (Alabama's ABSENTEE and PROVISIONAL lines) is no electors' list: left blank
        out["registered"] = np.where((out["registered"] == 0) & (out["voters"] > 0), np.nan, out["registered"])
    return out


def _turnout_for(contests, cells, multi=()):
    """The per-contest form: the poll's figures for every contest in which a voter gives at most one valid vote. Left out: a contest the
    file gives a magnitude over 1, and one whose valid votes outnumber the voters at the middle poll (the file's magnitude says 1 for
    DC's two at-large seats; a voter marks two), or at more than 1 poll in 20 (the figure is not that contest's electorate: Oregon 2022's
    Governor, Lane and Klamath counties' ballots-cast cells are a little below the valid votes)."""
    out = {}
    for k, c in contests.items():
        if not cells or k in multi:
            continue
        if "voters" in cells:
            on = ~np.isnan(c["V"]).all(axis=1) & (cells["voters"] > 0)
            r = np.nansum(c["V"], axis=1)[on] / cells["voters"][on]
            if on.any() and (np.median(r) > 1 or np.mean(r > 1) > 0.05):
                continue
        out[k] = dict(cells)
    return out


COVER = 0.6          # share of the file's polls a statewide contest must be on (0.9 in a file with one county value)
COUNTIES = 0.75      # share of the counties in which at least one candidate of a statewide contest appears


def _load(root, arg):
    folder, st = arg.split("/")
    zp = Path(root) / folder / f"2018-{st}-precinct-general.zip"
    with zipfile.ZipFile(zp) as z:
        (member,) = [m for m in z.namelist() if m.lower().endswith(".csv")]
        t = pd.read_csv(io.BytesIO(z.read(member)), dtype=str, keep_default_na=False)
    t.columns = [c.strip().lower() for c in t.columns]
    t = t.rename(columns={"jurisdiction": "jurisdiction_name", "county": "county_name", "party": "party_detailed"})
    for c in ("office", "district", "candidate", "mode", "party_detailed", "writein", "precinct", "county_name", "jurisdiction_name"):
        t[c] = t[c].str.strip()
    for c in ("office", "district", "candidate", "mode", "party_detailed", "writein"):
        t[c] = t[c].str.upper()
    return t, zp.name, member, st


def read(root, arg):
    t, zname, member, st = _load(root, arg)
    rows = len(t)
    t["votes"] = pd.to_numeric(t.votes)
    assert t.votes.notna().all() and (t.votes % 1 == 0).all()
    t["votes"] = t.votes.astype("int64")
    facts = {"file": f"{zname}/{member}", "rows_in_file": int(rows), "negative_vote_rows_in_file": int((t.votes < 0).sum())}
    # Late addition (19 Dec 2026): West Virginia's file has no zero-vote row at all, so it writes nothing for a zero: a missing option at a poll that
    # carries the contest is 0, as in us_medsl22.py. Applied to this one state only, so that the stored tables of the other 47 files stay as they were
    # (Ohio's file is also free of zero rows and has the same kind of blank; its stored table is left unchanged).
    zero_free = st == "wv" and not (t.votes == 0).any()
    facts["file_has_no_zero_vote_rows_so_a_missing_option_is_0"] = bool(zero_free)

    tot = t.precinct.str.fullmatch(TOTAL_NAME)
    facts["total_rows_dropped"] = {"recognised_by": "a precinct named TOTAL(S), COUNTY TOTAL(S) or GRAND TOTAL(S)", "rows": int(tot.sum())}
    t = t[~tot]

    t["muni"] = np.where(t.jurisdiction_name == "", t.county_name, t.jurisdiction_name)
    town = (t.jurisdiction_name != t.county_name).any()
    t["poll"] = t.county_name + "|" + (t.jurisdiction_name + "|" if town else "") + t.precinct
    all_polls = t.poll.nunique()
    t_cells = t   # registered voters / ballots cast cells are read from these rows (the offices that are not contests are dropped below)
    facts["polls_in_file"] = int(all_polls); facts["counties"] = int(t.county_name.nunique())

    nonc = t.office.str.contains(NONCONTEST)
    facts["offices_not_contests_dropped"] = {"names": sorted(t[nonc].office.unique()), "rows": int(nonc.sum())}
    t = t[~nonc]
    nonopt = (t.writein == "TRUE") | t.candidate.str.fullmatch(NONOPT)
    kinds = {}
    for c, k in t[nonopt & (t.writein != "TRUE")].groupby("candidate").size().items():
        kinds[c if not re.search(r" - ", c) else re.sub(r"^.* - ", "<name> - ", c)] = kinds.get(c if not re.search(r" - ", c) else re.sub(r"^.* - ", "<name> - ", c), 0) + int(k)
    facts["non_option_rows_dropped"] = {"rows": int(nonopt.sum()), "writein_column_true": int((t.writein == "TRUE").sum()), "other_text_rows": dict(sorted(kinds.items()))}
    wi = nonopt & ((t.writein == "TRUE") | t.candidate.str.fullmatch(r"WRITE.?INS?|SCATTER\w*( VOTES)?"))
    wi_votes = t[wi].assign(key=t[wi].office + "|" + t[wi].district + "|" + np.where(t[wi].special == "TRUE", "SPECIAL", "")).groupby("key").votes.sum()
    t = t[~nonopt].copy()

    t["key"] = t.office + "|" + t.district + "|" + np.where(t.special == "TRUE", "SPECIAL", "")
    t["cn"] = t.county_name.where(t.county_name != "", np.nan)
    ncounty = t.cn.nunique()
    if ncounty == 0:      # no county column filled (Alaska): one area
        t["cn"] = "-"; ncounty = 1
    # ---- which contests are statewide
    cand, anchor_pool = {}, []
    for k, d in t.groupby("key", sort=False):
        cover = d.poll.nunique() / all_polls
        if cover < 0.3:
            continue
        best = d.groupby("candidate").cn.nunique().max() / ncounty
        cand[k] = (cover, best, d.poll.nunique())
    need = COVER if ncounty > 1 else 0.9
    kept, rejected = [], []
    for k, (cover, best, _) in cand.items():
        if cover >= need and best >= COUNTIES:
            kept.append((k, cover))
        elif cover >= 0.5:
            rejected.append({"contest": k, "polls_share": round(cover, 4), "why": "; ".join(
                ([f"held at {cover:.1%} of polls"] if cover < need else []) + (["no candidate in 75 % of the counties (a county or district office)"] if best < COUNTIES else []))})
    fallback = None
    if not kept:
        # the file's contests sit on poll sets that hardly meet (Virginia: the Senate race and the two amendment questions
        # are keyed on different precinct strings, no precinct in common): keep the statewide contests that share polls with
        # the one with the most votes, and say what was left out
        rejected = []
        pool = [k for k, (c, b, _) in cand.items() if b >= COUNTIES]
        tv0 = {k: t[t.key == k].votes.sum() for k in pool}
        anchor = max(pool, key=tv0.get)
        ap = set(t[t.key == anchor].poll)
        for k in pool:
            pk = set(t[t.key == k].poll)
            if len(pk & ap) >= 0.95 * len(pk):
                kept.append((k, cand[k][0]))
            else:
                rejected.append({"contest": k, "polls_share": round(cand[k][0], 4), "why": f"on a different set of polls from the anchor contest {anchor} (shares {len(pk & ap)} of its {len(pk)} polls)"})
        fallback = anchor
    facts["poll_set_fallback_anchor"] = fallback
    keys = [k for k, _ in kept]
    cover_of = dict(kept)
    t = t[t.key.isin(keys)]
    named = {}
    if ncounty > 1:
        cn = t.groupby(["key", "candidate"]).cn.nunique()
        rare = cn[cn < 0.5 * ncounty]
        if len(rare):
            idx = pd.MultiIndex.from_frame(t[["key", "candidate"]])
            drop = idx.isin(rare.index)
            for (k, c), g in t[drop].groupby(["key", "candidate"]):
                named.setdefault(k, {})[c] = {"counties": int(rare[(k, c)]), "votes": int(g.votes.sum())}
            t = t[~drop]
    facts["named_candidates_in_under_half_the_counties_dropped_as_write_ins"] = named
    nv = [k for k in keys if set(t[t.key == k].candidate) <= {"NONE OF THESE CANDIDATES"}]
    facts["contests_whose_rows_carry_no_answer_dropped"] = nv
    keys = [k for k in keys if k not in nv]; t = t[t.key.isin(keys)]
    facts["contests_held_50_to_100pct_not_kept"] = rejected

    # ---- one number per poll x contest x candidate line: a TOTAL row, else the rows by way of voting added
    has_tot = t.assign(_t=(t["mode"] == "TOTAL")).groupby(["poll", "key"])._t.transform("any")
    mt = t[has_tot]
    cmp_rows = {"contest_x_poll_groups_with_TOTAL_and_ways": int(mt[mt["mode"] == "TOTAL"].groupby(["poll", "key"]).ngroups)}
    if len(mt):
        a = mt[mt["mode"] == "TOTAL"].groupby(["poll", "key", "candidate", "party_detailed"]).votes.sum()
        b = mt[mt["mode"] != "TOTAL"].groupby(["poll", "key", "candidate", "party_detailed"]).votes.sum()
        j = pd.concat([a.rename("total"), b.rename("ways")], axis=1)
        both = j.dropna()
        cmp_rows.update(candidate_lines_with_both=int(len(both)), equal=int((both.total == both.ways).sum()),
                        unequal=int((both.total != both.ways).sum()), sum_total_rows=int(both.total.sum()), sum_way_rows=int(both.ways.sum()),
                        total_row_without_ways=int(j.ways.isna().sum()), ways_without_total_row=int(j.total.isna().sum()))
    facts["ways_rows_against_TOTAL_rows"] = cmp_rows
    ways_rows_dropped = int((has_tot & (t["mode"] != "TOTAL")).sum())
    facts["way_rows_dropped_beside_TOTAL"] = ways_rows_dropped
    base_t = t
    t = t[~(has_tot & (t["mode"] != "TOTAL"))]
    ways = sorted(base_t["mode"].unique()); facts["ways_of_voting"] = ways
    facts["rows_read"] = int(len(t))

    # ---- polls and their type
    first = t.drop_duplicates("poll").set_index("poll")
    ids = list(first.index); n = len(ids)
    facts["polls"] = n; facts["polls_without_any_kept_contest_dropped"] = int(all_polls - n)
    cells = _stated_cells(t_cells, ids, t.groupby("poll")["mode"].agg(frozenset))
    per = t.groupby("poll", sort=False)["mode"].agg(["nunique", "first"]).reindex(ids)
    grp = np.where((per["nunique"] == 1) & ~per["first"].isin(["TOTAL", ""]), per["first"], "all").tolist()
    facts["polls_by_number_of_ways"] = {int(a): int(c) for a, c in per["nunique"].value_counts().sort_index().items()}

    # ---- contests
    multi = set()
    pl = t.groupby(["poll", "key", "candidate"]).party_detailed.nunique()
    for (p, k, c), v in pl[pl > 1].items():
        multi.add((k, c))
    contests, sums, at, nan_cells, titles, fam, rep, kname = {}, {}, {}, {}, {}, {}, 0, {}
    multi_seat = set()   # contests with more than one seat (turnout)
    negs = {}
    for k in keys:
        d = t[t.key == k].copy()
        office, dist = k.split("|", 1)
        dist, sp = dist.split("|")
        title = (office if dist in ("", "STATEWIDE") else f"{office} - {dist}") + (" (special)" if sp else "")
        d["opt"] = [f"{c} ({p})" if (k, c) in multi else c for c, p in zip(d.candidate, d.party_detailed)]
        rep += int(d.duplicated(["poll", "opt", "mode"]).sum())
        opts = list(pd.unique(d.opt))
        W = d.groupby(["poll", "opt"], sort=False).votes.sum().unstack("opt").reindex(index=ids, columns=opts)
        N = d.assign(_n=d.votes < 0).groupby(["poll", "opt"], sort=False)._n.any().unstack("opt").reindex(index=ids, columns=opts).fillna(False).astype(bool)
        if zero_free:   # the option was on every statewide ballot and the file writes no zero: 0 where the poll carries the contest (a poll with no row of the contest stays blank)
            W = W.where(~W.notna().any(axis=1), W.fillna(0))
        if N.values.any():   # a negative count is no count: the cell is blank (NaN), the row stays in the file
            negs[k] = int(N.values.sum()); W = W.mask(N)
        units = []
        mm = [re.fullmatch(r"(.+) - (YES|NO)", o) for o in opts]
        if opts and all(mm):
            # judicial retention: the file names the answers "<judge> - YES" and "<judge> - NO"; one question per judge
            for j in dict.fromkeys(m.group(1) for m in mm):
                oo = [o for o, m in zip(opts, mm) if m.group(1) == j]
                units.append((f"Q: {title} - {j}", oo, True))
        else:
            q = len(opts) == 2 and all(o.upper() in ANSWERS for o in opts)
            units.append((("Q: " if q else "") + title, opts, q))
        for name, oo, q in units:
            if len(oo) < 2:   # a race with one option has nothing to compare and the fixed engine cannot read it: left out, listed in facts (19 Dec, PREREGISTRATION)
                facts.setdefault("unopposed_races_left_out", []).append(name); continue
            kname[name] = k
            if q and st in ("ca", "ma"):
                facts.setdefault("questions_left_out_scored_elsewhere", []).append(name); continue
            assert name not in contests, name
            Wu = W[oo]
            contests[name] = {"opts": list(oo), "V": Wu.values.astype(float), "ref": None}
            if "magnitude" in d and pd.to_numeric(d.magnitude, errors="coerce").max() > 1:
                multi_seat.add(name)
            fam[name] = "Q" if q else "O"
            sums[name] = {o: int(Wu[o].sum()) for o in oo}
            at[name] = {"polls_with_contest": int(Wu.notna().any(axis=1).sum()), "share_of_polls_in_file": round(cover_of[k], 4)}
            nan_cells[name] = int(Wu.isna().all(axis=1).sum()), int(Wu.isna().any(axis=1).sum() - Wu.isna().all(axis=1).sum())
    names = list(contests)
    turnout = _turnout_for(contests, cells, multi_seat)
    # style: "all" when the poll carries every kept contest
    carry = np.column_stack([~np.isnan(contests[c]["V"]).all(axis=1) for c in names]) if names else np.zeros((n, 0), bool)
    lack = (~carry).sum(axis=1)
    # README (long ballots): style "all". The earlier "partial: lacks k of n contests" styles broke the rule that every type of
    # poll lies inside one style (an ABSENTEE type then sat in two styles); a poll lacking a contest keeps NaN for it and is counted in facts.
    style = ["all"] * n
    facts["polls_by_number_of_kept_contests_lacked"] = {int(a): int(c) for a, c in pd.Series(lack).value_counts().sort_index().items()}
    # drop polls that carry nothing (cannot happen after the filter above, kept as a check)
    facts["polls_with_every_cell_blank"] = int((~carry.any(axis=1)).sum())
    tv = {c: float(np.nansum(contests[c]["V"])) for c in names}
    for fm in ("O", "Q"):
        mine = sorted([c for c in names if fam[c] == fm], key=lambda c: -tv[c])
        other = sorted([c for c in names if fam[c] != fm], key=lambda c: -tv[c])
        for i, c in enumerate(mine):
            contests[c]["ref"] = (mine[1] if i == 0 else mine[0]) if len(mine) > 1 else (other[0] if other else None)
    facts["write_in_votes_dropped_by_contest"] = {c: int(wi_votes.get(k, 0)) for c, k in kname.items()}
    facts["negative_counts_made_blank_cells_by_contest"] = {c: negs[k] for c, k in kname.items() if k in negs}
    facts["rows_repeating_poll_candidate_party_way_summed"] = rep
    facts.update({
        "contests_kept": names, "contests": at,
        "polls_blank_contest_cells": {c: {"polls_lacking_the_contest": a, "polls_with_a_candidate_cell_blank": b} for c, (a, b) in nan_cells.items() if a or b},
        
        "sums": sums, "ballot_total_all_contests": {c: int(tv[c]) for c in names},
        "official": "no totals file in the folder (MEDSL publishes none); the checks are the file's own: rows by way of voting against TOTAL rows",
        "sums_equal_official": None,
    })
    return {**({"turnout": turnout} if turnout else {}), "name": f"us-{st}-2018-11-06", "tested_on": f"United States, {first.state.iloc[0].title() if 'state' in first else st.upper()}, statewide offices and measures, 2018-11-06, by precinct (MEDSL)",
            "kind": "mixed", "ids": ids, "muni": first.muni.tolist(), "grp": grp, "style": style,
            "contests": contests, "facts": facts}
