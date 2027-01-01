"""United States, general election 2022-11-08, MEDSL precinct returns for one state (one zip per state from the repository
MEDSL/2022-elections-official, folder individual_states, kept in the data folder "us-medsl-2022"; one csv per zip, one row
per precinct x office x candidate x way of voting). Statewide offices and, unless the arg says otherwise, statewide
two-answer measures. kind "mixed".
arg: "us-medsl-2022/<st>"          the statewide offices AND the statewide two-answer measures of state <st> (two letters);
     "us-medsl-2022/<st>:offices"  the statewide offices only (used for the states whose 2022 measures were already scored
                                   from another project's tables). name = "us-<st>-2022-11-08". md and nc are not read here
                                   (their own files are held); asking for them raises an error.

Poll: county + precinct label (+ jurisdiction where the file's jurisdictions are not the counties: towns in New England,
Wisconsin, Alaska ...). The rows by way of voting (election day, early, absentee, provisional ...) are added (README, long
ballots). Where the same precinct label carries a row twice with every column equal but the votes (the README says these
are different precincts that cannot be told apart) the k-th repeat of each such row goes to a poll of its own, id suffixed
"#k+1" (rows are matched by their order in the file; counted in facts as "repeated_rows_made_polls_of_their_own"). A precinct called COUNTY_FLOATING / COUNTY FLOATING / STATE FLOATING is the publisher's result for
a county (or the state) that is reported above the precinct; it is a poll of its own, type "floating" (like NC's
administrative precincts), not dropped and not merged. Rows dropped as totals: a precinct named TOTAL(S), COUNTY TOTAL(S) and
the like; and, inside one poll + contest + candidate, a way of voting "TOTAL" (or blank) that sits beside rows by named way
of voting (the README warns that adding both counts twice; the TOTAL row is the subtotal and goes, counted in facts; except where the named ways add up to less than the TOTAL, then the named rows go: see the code comment).
Rows not read at all: every row whose stage is not "GEN" (recount and runoff rows: AZ GEN RECOUNT, NH GEN RECOUNT 1 and 2,
GA GEN RUNOFF 2022-12-06), counted in facts.
Type of poll: the file's way of voting when every row of the poll has the same one (and it is not TOTAL / blank), otherwise
"all"; floating polls "floating".
Municipality: jurisdiction_name (the county, or the town where MEDSL gives one). Ballot style "all" (one state ballot).

Contests: a statewide contest is an (office, district, special) whose two largest options each have a row in at least 85 %
of all the polls of the file (the README's "held at every poll" is relaxed because federal-only and zero-vote polls lack
rows for some statewide contests; a poll with no row of a contest gets NaN for it = not on the ballot there; a poll that
has the contest but no row for one option gets 0, since the option was on every statewide ballot and MEDSL drops
zero-vote rows in some states). Local, county, district and legislative contests fail this test (their candidates differ by
county or district). Offices that are not contests are not read: ballots cast, registered voters, voting statistics,
straight-party ticket tallies. Options = candidates as named, in the file's order; not options (rule 2): rows flagged
writein = TRUE, and names for write-ins, scattering, over/under votes, blank/void, none, "no candidate", ballots cast, total
votes and the like, and "public counter", and the rows New York counties report as "candidates" for a way of voting (absentee / military, affidavit,
federal). An option that has a row in fewer than half of the polls that report its contest
is not read as an option either unless it holds at least 1 % of the contest's votes (a candidate whom some counties spell
differently, such as Idaho's Attorney General): in these files such names are unflagged write-ins or count rows that some
counties report as candidates (public counter, absentee/military, affidavit, ballots cast ...). Their votes are counted in
facts ("votes_of_names_not_read_as_options"); names kept only by the 1 % rule are listed in facts ("low_presence_options_kept"). A contest with exactly two options, one a yes-type answer (YES, FOR, APPROVE,
MAINTAINED, RETAIN ...) and one a no-type answer, is a two-answer question "Q: <office>" (judge retention included); the
rest keep the office's name (+ " | <district>" when MEDSL gives a district other than STATEWIDE / 000, + " (special)").
Votes written "*" or left blank (Nevada hides low-turnout counts) are kept as rows and read as 0; facts counts them.
Statewide is not the same as complete: some files are partial (Indiana: only the counties that released precinct results;
Arkansas: Phillips County missing; California: the csv stops at 1,048,575 rows, the spreadsheet limit, and later contests
are absent; Maine and New Jersey have towns only); facts say what the file holds.
ref (README, "The reference contest"): a question against the question with the most valid votes, an office against the office
with the most valid votes, the largest of a family against the second largest, a family of one against the largest of the
other family.
Totals: MEDSL publishes no totals file. The official figures are the Federal Election Commission's "Federal Elections 2022"
workbook (federalelections2022.xlsx, compiled from the state elections offices, sheet "2022 U.S. Senate Results (by State)" and
"... House ... (by State)"), kept in the folder: facts compare, per candidate, this file's sum with FEC's general-election votes
for every US Senate contest and every at-large US House seat that is read (other offices and measures have no official
total in the folder: facts say so)."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "us-medsl-2022"
NOT_OPTION = re.compile(
    r"^(WRITE[- ]?INS?\b.*|SCATTER(ING)?|OVER ?VOTES?|UNDER ?VOTES?|BLANK(/VOID| VOTES?)?|VOID( VOTES?)?|NONE|NO CANDIDATE|"
    r"BALLOTS? CAST.*|CARDS CAST.*|PAPER BALLOTS.*|REGISTERED VOTERS.*|CONTEST TOTALS?|TOTAL( VOTES( CAST)?)?|PUBLIC COUNTER|"
    r"CAST VOTES|NOT QUALIFIED|NOT ASSIGNED|ABSENTEE ?/ ?MILITARY|AFFIDAVIT|FEDERAL|MILITARY|)$", re.I)
NOT_CONTEST = re.compile(r"BALLOTS|REGISTERED VOTERS|VOTING STATISTICS|STRAIGHT PARTY|TURNOUT|^$", re.I)
TOTAL_PRECINCT = re.compile(r"(?i)\s*((county|grand|precinct)\s+)?totals?\s*")
POS = re.compile(r"^(YES|FOR|APPROVE[D]?|MAINTAIN(ED)?|RETAIN)\b", re.I)
NEG = re.compile(r"^(NO|AGAINST|REJECT(ED)?|DISAPPROVE[D]?|REPEAL(ED)?|DO NOT RETAIN)\b", re.I)
WAYS_TOTAL = ("TOTAL", "")
HELD = ("md", "nc")


_REG_NAMES = {"REGISTERED VOTERS", "REGISTERED VOTERS - TOTAL", "REGISTERED VOTERS-TOTAL", "TOTAL REGISTERED VOTERS", "TOTAL REGISTRATION",
              "REGISTRATION", "TOTAL NUMBER OF REGISTERED VOTERS", "VOTER REGISTRATION"}
_VOT_NAMES = {"BALLOTS CAST", "BALLOTS CAST - TOTAL", "BALLOTS CAST-TOTAL", "TOTAL BALLOTS CAST", "BALLOTS COUNTED", "NUMBER OF BALLOTS CAST"}
_TURNOUT_NAMES = {"TURNOUT"}   # Texas 2018's TURNOUT line (a count: 926 voters at a precinct whose Senate votes add to 926); read only where no ballots-cast cell exists


def _stated_cells(t, ids):
    """Per-poll registered voters / ballots cast from the file's own cells (an office or a candidate line named REGISTERED VOTERS,
    BALLOTS CAST ...: tables above). A poll's cell = its TOTAL (or no-way, or UNSPECIFIED) row, else the ways added (voters only;
    registered is not added over ways). Several cells of a poll that disagree, a poll that has been split in two ("#k") and a "*" cell
    give NaN."""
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


def _split_arg(arg):
    folder, _, rest = arg.partition("/")
    st, _, flag = rest.partition(":")
    if folder != FOLDER or len(st) != 2 or flag not in ("", "offices"):
        raise ValueError(f"arg must be '{FOLDER}/<st>' or '{FOLDER}/<st>:offices', got {arg!r}")
    if st in HELD:
        raise ValueError(f"{st}: not read here (its own file is held)")
    return st, flag == "offices"


def _load(root, st):
    d = Path(root) / FOLDER
    (zp,) = sorted(d.glob(f"2022-{st}-*.zip"))
    with zipfile.ZipFile(zp) as z:
        (member,) = [m for m in z.namelist() if m.lower().endswith(".csv") and not m.startswith("__MACOSX") and "/._" not in m]
        t = pd.read_csv(io.BytesIO(z.read(member)), dtype=str, keep_default_na=False)
    return t, zp.name, member, d


def _official(d, st):
    """FEC general-election votes: {("US SENATE", seat type): (candidates, total), ("US HOUSE", "00"): ...} for state st."""
    x = d / "federalelections2022.xlsx"
    if not x.exists():
        return {"note": "federalelections2022.xlsx not in the folder"}
    try:
        import openpyxl
    except ImportError:
        return {"note": "openpyxl not installed: official comparison not run"}
    import warnings
    warnings.simplefilter("ignore")
    wb = openpyxl.load_workbook(x, read_only=True, data_only=True)
    out = {}
    for sheet_i, label in ((6, "US SENATE"), (7, "US HOUSE")):
        for r in wb[wb.sheetnames[sheet_i]].iter_rows(values_only=True):
            if r[1] != st.upper():
                continue
            kind = str(r[3]).strip()
            if label == "US HOUSE" and kind != "00":
                continue
            if label == "US SENATE" and not kind.startswith("S"):
                continue
            c, tot = out.setdefault((label, kind), ([], None))
            if r[9] in ("Total State Votes:",) and label == "US SENATE" and r[15] is not None:
                out[(label, kind)] = (c, int(r[15]))
            elif r[9] == "District Votes:" and label == "US HOUSE" and r[15] is not None:
                out[(label, kind)] = (c, int(r[15]))
            elif r[7] and r[15] is not None and r[9] is None:
                c.append((str(r[7]).strip(), int(r[15])))
    return out


def read(root, arg):
    st, offices_only = _split_arg(arg)
    t, zname, member, d = _load(root, st)
    rows_in_file = len(t)
    stages = t.stage.value_counts().to_dict()
    dates = t.date.value_counts().to_dict()
    t = t[t.stage == "GEN"].copy()
    n_total_prec = int(t.precinct.str.fullmatch(TOTAL_PRECINCT).sum())
    t = t[~t.precinct.str.fullmatch(TOTAL_PRECINCT)]
    vnum = pd.to_numeric(t.votes, errors="coerce")
    suppressed = int(vnum.isna().sum())
    t["v"] = vnum.fillna(0).astype("int64")
    town = (t.jurisdiction_name != t.county_name).any()
    floating = (t.precinct + "|" + t.county_name + "|" + t.jurisdiction_name).str.contains("FLOATING", case=False)
    t["poll"] = t.county_name + "|" + (t.jurisdiction_name + "|" if town else "") + t.precinct
    t["floating"] = floating
    n_all = t.poll.nunique()
    t["wi"] = t.writein.str.upper() == "TRUE"
    t["ck"] = t.office + "\x1f" + t.district + "\x1f" + t.special.str.upper()
    # The publisher's writein flag is wrong for some real candidates (Vermont: both Attorney General candidates and the US House
    # Liberty Union candidate are flagged TRUE on every precinct row; found 19 Dec). A name flagged writein is read as a candidate when
    # it is not a write-in label, has a row in at least half of the polls that report its contest and holds at least 1 % of the
    # contest's votes. Listed in facts ("writein_flag_overridden").
    plain = ~t.candidate.str.strip().str.match(NOT_OPTION) & ~t.office.str.contains(NOT_CONTEST)
    wflag = t[t.wi & plain & ~t.candidate.str.contains(r"WRITE|SCATTER|^OTHER", case=False)]
    overridden = []
    if len(wflag):
        cvall = t[plain].groupby("ck").v.sum(); cpall = t[plain].groupby("ck").poll.nunique()
        wg = wflag.groupby(["ck", "candidate"]).agg(vv=("v", "sum"), p=("poll", "nunique")).reset_index()
        for ck_, c_, vv_, p_ in zip(wg.ck, wg.candidate, wg.vv, wg.p):
            if p_ >= 0.5 * cpall[ck_] and vv_ >= 0.01 * cvall[ck_]:
                overridden.append((ck_, c_)); t.loc[(t.ck == ck_) & (t.candidate == c_), "wi"] = False
    cand_ok = ~t.wi & plain
    o = t[cand_ok]
    pres = o.groupby(["ck", "candidate"]).poll.nunique().rename("p").reset_index()
    cpoll = o.groupby("ck").poll.nunique()
    # statewide: the two largest options each in >= 85% of all polls of the file
    top2 = pres.sort_values("p", ascending=False).groupby("ck").head(2).groupby("ck").p.min()
    state_ck = list(top2[top2 >= 0.85 * n_all].index)
    if not state_ck:
        raise ValueError(f"{st}: no statewide contest in the file (no office or measure reaches 85 % of the polls)")
    # option kept when it has a row in at least half of the polls that report the contest
    keep = pres[pres.ck.isin(state_ck)].merge(cpoll.rename("cp"), left_on="ck", right_index=True)
    ov = o[o.ck.isin(state_ck)].groupby(["ck", "candidate"]).v.sum().rename("vv").reset_index()
    keep = keep.merge(ov, on=["ck", "candidate"]).merge(ov.groupby("ck").vv.sum().rename("cv"), left_on="ck", right_index=True)
    low = keep[(keep.p < 0.5 * keep.cp) & (keep.vv >= 0.01 * keep.cv)]
    keep = keep[(keep.p >= 0.5 * keep.cp) | (keep.vv >= 0.01 * keep.cv)]
    keepset = set(zip(keep.ck, keep.candidate))
    s = t[t.ck.isin(state_ck)].copy()
    s["opt_ok"] = [(a, b) in keepset for a, b in zip(s.ck, s.candidate)]
    wi_votes = int(s[s.wi].v.sum())
    notopt = s[~s.opt_ok & ~s.wi]
    votes_not_options = int(notopt.v.sum())
    s = s[s.opt_ok & ~s.wi].copy()
    # TOTAL beside named ways of voting, same poll + contest + candidate: the TOTAL row is a subtotal and goes
    # ... unless the named ways add up to LESS than the TOTAL row(s) (checked 19 Dec: New York, Michigan-Wayne, Arizona-Graham): then
    # the named rows are an incomplete breakdown (early votes missing) and the publisher's own TOTAL is the poll's count, so the named
    # rows go instead and the TOTAL rows stay (counted in facts). Where the named ways add up to the TOTAL or more, TOTAL goes.
    key = [s["poll"], s["ck"], s["candidate"]]
    isT = s["mode"].isin(WAYS_TOTAL)
    named_sum = s.v.where(~isT, 0).groupby(key, sort=False).transform("sum")
    total_sum = s.v.where(isT, 0).groupby(key, sort=False).transform("sum")
    has_named = (~isT).astype(int).groupby(key, sort=False).transform("max") > 0
    use_total = has_named & (total_sum > named_sum)
    sub = isT & has_named & ~use_total
    n_sub = int(sub.sum())
    named_dropped = ~isT & use_total
    n_named_dropped = int(named_dropped.sum()); v_named_dropped = int(s.v[named_dropped].sum()); v_total_kept = int(s.v[isT & use_total].sum())
    s = s[~sub & ~named_dropped]
    colsnov = [c for c in s.columns if c not in ("v", "votes", "Unnamed: 0")]
    occ = s.groupby(colsnov, sort=False).cumcount()
    rep = int((occ > 0).sum())
    s["poll"] = s["poll"] + np.where(occ > 0, "#" + (occ + 1).astype(str), "")
    first = s.drop_duplicates("poll").set_index("poll")
    ids = list(first.index); n = len(ids)
    cells = _stated_cells(t, ids)   # registered voters / ballots cast cells of the file (poll level)
    per = s.groupby("poll", sort=False)["mode"].agg(["nunique", "first"]).reindex(ids)
    fl = s.groupby("poll", sort=False)["floating"].first().reindex(ids)
    grp = np.where(fl.values, "floating", np.where((per["nunique"] == 1) & ~per["first"].isin(WAYS_TOTAL), per["first"], "all")).tolist()
    muni = first.jurisdiction_name.reindex(ids).tolist()

    contests, labels, info, multi = {}, {}, {}, set()
    sums_o = {}
    unopposed = []
    for ck, x in s.groupby("ck", sort=False):
        office, district, special = ck.split("\x1f")
        opts = list(pd.unique(x.candidate))
        isq = len(opts) == 2 and sum(bool(POS.match(a)) for a in opts) == 1 and sum(bool(NEG.match(a)) for a in opts) == 1
        if isq:
            opts = sorted(opts, key=lambda a: list(pd.unique(x.candidate)).index(a))
        if isq and offices_only:
            continue
        nm = office + ("" if district in ("", "STATEWIDE", "000") else " | " + district) + (" (special)" if special == "TRUE" else "")
        name = ("Q: " + nm) if isq else nm
        assert name not in contests, name
        if len(opts) < 2:   # a race with one option has nothing to compare and the fixed engine cannot read it: left out, listed in facts (19 Dec, PREREGISTRATION)
            unopposed.append(name); continue
        w = x.groupby(["poll", "candidate"], sort=False).v.sum().unstack("candidate").reindex(index=ids, columns=opts)
        has = w.notna().any(axis=1)
        w = w.where(~has, w.fillna(0))
        contests[name] = {"opts": opts, "V": w.values.astype(float), "ref": None}
        if pd.to_numeric(x.magnitude, errors="coerce").max() > 1:
            multi.add(name)
        labels[name] = "Q" if isq else "O"
        info[name] = {"polls_with_contest": int(has.sum()), "options": len(opts), "valid_votes": int(np.nansum(w.values)),
                      "option_sums": {a: int(w[a].sum()) for a in opts[:12]}}
        sums_o[name] = {a: int(w[a].sum()) for a in opts}
    tot = {k: np.nansum(v["V"]) for k, v in contests.items()}
    for fam in ("Q", "O"):
        mine = sorted([k for k in contests if labels[k] == fam], key=lambda k: -tot[k])
        other = sorted([k for k in contests if labels[k] != fam], key=lambda k: -tot[k])
        for i, k in enumerate(mine):
            if len(mine) > 1:
                contests[k]["ref"] = mine[1] if i == 0 else mine[0]
            elif other:
                contests[k]["ref"] = other[0]
    if not contests:
        raise ValueError(f"{st}: no statewide contest to read" + (" (offices only)" if offices_only else ""))
    turnout = _turnout_for(contests, cells, multi)
    facts = {
        "unopposed_races_left_out": unopposed,
        "file": f"{zname}/{member}", "rows_in_file": int(rows_in_file), "rows_by_stage": stages, "rows_not_read_stage_not_GEN": int(rows_in_file - sum(v for k, v in stages.items() if k == "GEN")),
        "dates_in_file": dates, "polls_in_file_GEN": int(n_all), "polls_read": n, "counties": int(t.county_name.nunique()),
        "polls_without_any_statewide_contest_row_dropped_from_table": int(n_all - n),
        "total_rows_dropped": {"recognised_by": "a precinct named TOTAL(S), COUNTY TOTAL(S) or the like", "rows": n_total_prec},
        "total_way_rows_dropped_beside_named_ways": n_sub,
        "named_way_rows_dropped_because_the_TOTAL_row_was_larger": {"rows": n_named_dropped, "votes_in_them": v_named_dropped, "votes_in_the_TOTAL_rows_kept_instead": v_total_kept},
        "repeated_rows_made_polls_of_their_own": rep, "floating_polls": int(sum(g == "floating" for g in grp)),
        "unreadable_or_suppressed_vote_cells_read_as_0": suppressed,
        "writein_flag_overridden": [[a.split("\x1f")[0], b] for a, b in overridden],
        "writein_flagged_votes_not_options": wi_votes, "votes_of_names_not_read_as_options": votes_not_options,
        "low_presence_options_kept": [[ck.split("\x1f")[0], c, int(vv), int(pp), int(cp)] for ck, c, vv, pp, cp in
                                      zip(*[keep[(keep.p < 0.5 * keep.cp)][c] for c in ("ck", "candidate", "vv", "p", "cp")])],
        "names_not_read_as_options_top": notopt.groupby("candidate").v.sum().sort_values(ascending=False).head(8).astype(int).to_dict(),
        "statewide_contests_read": len(contests), "questions": [k for k in contests if labels[k] == "Q"],
        "contest_info": info,
        "official": "no totals file from MEDSL; official = FEC Federal Elections 2022 workbook (state elections offices' figures) for US Senate and at-large US House only",
    }
    # official comparison
    off = _official(d, st)
    if "note" in off:
        facts["official_comparison"] = off
    else:
        comp = {}
        for (label, kind), (lst, total) in off.items():
            special = label == "US SENATE" and kind.startswith("S-Unexpired")
            if label == "US SENATE":
                want = "US SENATE" + (" (special)" if special else "")
                if kind == "S-Full Term":
                    want = "US SENATE"
            else:
                want = "US HOUSE"
            cand = [k for k in sums_o if k == want or k.startswith(want + " |") or (label == "US HOUSE" and k.startswith("DELEGATE"))]
            if not cand:
                comp[f"{label} {kind}"] = "not read from this file"
                continue
            offv = {}
            for last, v in lst:
                offv[last] = offv.get(last, 0) + v  # a candidate on several party lines has several official rows
            best = None
            for k in cand:
                res, miss = {}, []
                for last, v in offv.items():
                    L = re.sub(r"[^A-Z ]", "", last.upper()).strip()
                    hit = [a for a in sums_o[k] if re.search(r"\b" + re.escape(L) + r"\b", re.sub(r"[^A-Z ]", "", a.upper()))]
                    if len(hit) == 1:
                        res[last] = [sums_o[k][hit[0]], v]
                    else:
                        miss.append(last)
                if best is None or len(res) > len(best[1]):
                    best = (k, res, miss)
            k, res, miss = best
            diffs = {a: b for a, b in res.items() if b[0] != b[1]}
            comp[f"{label} {kind}"] = {"contest": k, "candidates_matched": len(res), "exact": len(res) - len(diffs),
                                       "differ_file_vs_official": diffs, "official_candidates_not_matched": miss,
                                       "file_sum_of_matched": int(sum(b[0] for b in res.values())),
                                       "official_sum_of_matched": int(sum(b[1] for b in res.values())),
                                       "official_total_state_votes": total}
        facts["official_comparison"] = comp
        facts["official_note"] = "other offices and measures: no official total in the folder (not compared)"
    return {**({"turnout": turnout} if turnout else {}), "name": f"us-{st}-2022-11-08",
            "tested_on": f"United States, {t.state.iloc[0].title()}, general election 2022-11-08, statewide {'offices' if offices_only else 'offices and two-answer measures'}, by precinct (MEDSL)",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n, "contests": contests, "facts": facts}
