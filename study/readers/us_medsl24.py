"""United States, general election 2024-11-05, one state at a time: MEDSL precinct returns (the state's zip from
MEDSL/2024-elections-official, folder individual_states: one csv per state, one row per precinct x office x candidate x
way of voting, same columns in all 51 files). The statewide offices and, unless asked not to, the statewide
two-answer measures.
arg: "us-medsl-2024/<st>"          offices AND statewide two-answer measures (st = two letters, lower case, e.g. "ne")
     "us-medsl-2024/<st>:offices"  offices only (for the states whose measures are scored from another table or held)
The table's name is "us-<st>-2024-11-05". kind = mixed. Files: DATA/us-medsl-2024/<st>24.zip (+ the publisher's own
2024-president-state.csv and 2024-senate-state.csv in the same folder, used only for the totals check).

Poll: county_name + (jurisdiction_name where it is not the county) + precinct, as us_medsl.py. A poll is the lowest unit the
file publishes. Rows dropped as totals: a precinct named TOTAL(S), COUNTY TOTAL(S), GRAND TOTAL(S), PRECINCT TOTAL(S)
(the rows are counted in facts) -- but only where the same county / jurisdiction has other precincts, so that the row is a
total OF other rows; where it is the county's only label (Oregon's Harney County is one line named TOTAL, 4,234 votes for
President) it is the lowest unit published and stays as a poll (checker's fix, 19 Dec: it was dropped). Where a poll has rows by way of voting (ELECTION DAY, EARLY, ABSENTEE, ...), the ways are
added (README, long ballots), but where the file also carries a TOTAL row for the same poll, office and candidate, that
TOTAL row is the value (the file's own total; adding it to the ways would count twice; facts count the cells where both
exist and whether they agree). A poll whose rows all carry one way of voting other than TOTAL is a separate place of
counting (a county-wide absentee or provisional row, Alaska's district absentee / overseas rows) and takes that way as its
type; every other poll has type "all", and so has every poll in a state where all polls carry the same single way.
Rows of one candidate under several party lines (Connecticut's cross-endorsements, New York's fusion lines) are added.
Two rows with the same poll, office, candidate, party and way of voting where both carry votes cannot be one poll counted
twice: the later is read as a second poll of the same label, id suffixed "#2" (South Dakota, one case; counted in facts).
A duplicate of which one copy is zero is added.

Statewide = the file's own district value STATEWIDE (President, US Senate, Governor, other statewide offices, at-large US
House, statewide judges, statewide measures). Poll universe = every poll that has at least one statewide OPTION row (see
options below); polls with no statewide row (local-only polls, polls with district offices only) and polls whose statewide
rows are all write-in or blank counts (Georgia's "STATE FLOATING") are not polls of these contests and are counted in facts.
Subtotals (rule 1): a poll whose label L has two or more polls under it in the same county / jurisdiction (labels "L ..."),
and whose votes equal, for every candidate of every statewide contest, the sum of those polls, is a subtotal and is dropped
(New Jersey's Bergen County lists "Allendale" beside "Allendale 1" ... "Allendale Provisional"; counted in facts, with the
number of polls that have polls under them but did not add up and so were kept). A poll is under the NEAREST label above it
only ("Englewood Cliffs 1" is under "Englewood Cliffs", not also under "Englewood"; checker's fix, 19 Dec: with every label
above counted, the municipality lines "Englewood" and "Ridgefield" did not add up and stayed in the table as polls, 10,042
votes for Harris counted twice). Where every poll of a county is such a label or a poll under one, and at least 10 of those
labels are exact subtotals and at most one in ten is not, the county lists a subtotal line for every group, and a label
there that does not add up exactly is a subtotal too (Bergen's "Rockleigh", 68 for Harris against 66 in its two polls:
dropped, listed in facts with both figures).
Several questions under one office name: where every option of an office is "<name> - YES" or "<name> - NO" and there are two
or more names (Colorado: COLORADO SUPREME COURT JUSTICE RETENTION holds three judges, COLORADO COURT OF APPEALS JUDGE RETENTION
five), each name is its own two-answer question, office "<office> - <name>" (checker's fix, 19 Dec: they were read as one
race with 6 and 10 options). Several races under one office name that the file does not tell apart: a contest whose rows
all carry magnitude 1 and whose valid votes are more than 1.5 times those of the largest other contest at these polls cannot
be one race (Texas: STATE SUPREME COURT JUSTICE holds places 2, 4 and 6, seven candidates, 32.8 million votes against 11.4
million for President); it is left out and listed in facts (checker's fix, 19 Dec: it was read as one race).
One candidate named in two word orders inside one contest (Oregon, Secretary of State: DENNIS LINTHICUM in 35 counties,
LINTHICUM DENNIS in Umatilla) is one option, under the form with more rows (checker's fix, 19 Dec; listed in facts).
A contest is taken only if it has option rows at EVERY poll of the universe (README, long ballots); the contests that are not
are listed in facts. A state with no statewide contest at every poll of its universe is not read: the reader raises, naming
the polls that miss the best contest (read in this table: 44 states; not read: az in me mi ny; md and nc are not read here
because their own files are held in other folders).
Options: candidates as named, in the order of first appearance in the file. Not options (rule 2, counted in facts): a candidate
the file flags writein at every row of the contest (named write-ins) -- but a name flagged writein at some polls and not at
others is on the ballot and the flagged rows are kept (the flag is wrong at those polls: New Jersey's Franklin Township gives
Harris and Trump as write-ins); and candidates named OVERVOTES / UNDERVOTES (also "X - UNDERVOTES"), BLANKS, BLANK BALLOTS,
SPOILED, VOID, INVALID, TOTAL VOTES CAST, CAST VOTES, TOTAL BALLOTS CAST, CONTEST TOTAL, WRITE-IN, WRITEIN, "... W-IN"
(Illinois: "WEST/ABDULLAH W-IN", 3 votes, unflagged), ALL OTHERS, SCATTER, and an empty name. "NONE OF THESE CANDIDATES" (Nevada's ballot line) is an option. A candidate with no row at a poll is NaN
there (not on the ballot there). A statewide measure is a contest whose options are exactly two answers (FOR / AGAINST,
YES / NO, APPROVE / REJECT, "YES FOR APPROVAL", "FOR THE PROPOSAL - YES", ...): named "Q: <measure>", opts in file order.
A contest with one option (an unopposed seat) is kept and listed in facts. Contests are named as the file names the office, in
order of first appearance; ref as us_nc.py (the contest with the most valid votes, and for it the second).
Votes "*" (a count withheld for privacy: California, Kansas, Nevada, New Mexico) or blank: the row is kept, read as 0 for
the sums, and counted in facts (suppressed_or_blank_vote_cells_read_as_0). Votes that are negative are kept as the file has them (counted in facts).
Municipality = jurisdiction_name. Ballot style "all" (one state ballot).

Totals: MEDSL's own 2024-president-state.csv / 2024-senate-state.csv (state totals by candidate, mode TOTAL) in the folder.
facts["president"] / ["senate"] compare, candidate by candidate (names matched after swapping "LAST, FIRST" and ignoring
punctuation and suffixes), this table's sums with that file. No such file covers any other office or measure: those sums are
the file's own (no official totals in the folder)."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

TOTAL_NAME = r"(?i)\s*((county|grand|precinct)\s+)?totals?\s*"
NOT_OPTION = re.compile(
    r"(?i)^\s*$|(^|\s-\s|\s)(over\s?votes?|under\s?votes?|blanks?|blank ballots|spoiled|void|invalid( votes)?|scatter|"
    r"write-?\s?ins?|w-in|all others|cast votes|total votes cast|total ballots cast|contest total|undervotes-voids)\s*$")
PAIRED_ANSWER = r"(?i)^(?P<who>.*\S)\s+-\s+(?P<ans>YES|NO)\s*$"
# rule 8, "or say why not": what the publisher's own README (in the folder) says about a state whose precinct sums cannot equal the state totals
PUBLISHER_README = {
    "la": "MEDSL README, Louisiana: 'Louisiana reports early voting only at the parish level, as such early votes are NOT included in the "
          "precinct data.' The table holds election-day votes only (about half of the state's votes).",
    "nj": "MEDSL README, New Jersey: 'In 2024 NJ reported its data at the election district level but also included totals at the municipal "
          "level.' (those lines are dropped as subtotals where found, see subtotal_polls_dropped). Set against the State's official list by "
          "county (19 Dec check), 14 of 21 counties are exact; Mercer has no early-voting rows and is about 26,000 short for Harris, Union about "
          "4,500 short, Atlantic about 440 short.",
    "ca": "MEDSL README: in some small jurisdictions in California, Kansas, Nevada and New Mexico vote counts are not published (votes = '*').",
    "ks": "MEDSL README: in some small jurisdictions in California, Kansas, Nevada and New Mexico vote counts are not published (votes = '*').",
    "nv": "MEDSL README: in some small jurisdictions in California, Kansas, Nevada and New Mexico vote counts are not published (votes = '*').",
    "nm": "MEDSL README: in some small jurisdictions in California, Kansas, Nevada and New Mexico vote counts are not published (votes = '*'). "
          "In New Mexico that is most cells of the five smaller candidates (9,941 of 15,183 President cells), at nearly every poll.",
}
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


ANSWER_WORDS = {"YES", "NO", "FOR", "AGAINST", "APPROVE", "REJECT", "APPROVED", "REJECTED"}
SUFFIX = {"JR", "SR", "II", "III", "IV"}


def _key(name):
    s = re.sub(r"[.\"'/]", " ", name.upper())
    if "," in s:
        a, b = s.split(",", 1)
        s = b + " " + a
    return tuple(sorted(w for w in s.replace(",", " ").split() if w not in SUFFIX))


def _is_answer(c):
    w = re.split(r"[\s-]+", c.upper().strip())
    return bool(w) and w[0] in ANSWER_WORDS


def _load(root, folder, st):
    zp = Path(root) / folder / f"{st}24.zip"
    with zipfile.ZipFile(zp) as z:
        (member,) = [m for m in z.namelist() if m.lower().endswith(".csv")]
        t = pd.read_csv(io.BytesIO(z.read(member)), dtype=str, keep_default_na=False,
                        usecols=["precinct", "office", "party_detailed", "mode", "votes", "county_name", "jurisdiction_name",
                                 "candidate", "district", "writein", "state", "date", "magnitude"])
    return t, zp.name, member


def _compare(root, folder, st, office_file, contests):
    p = Path(root) / folder / office_file
    if not p.exists():
        return None
    pres = office_file.startswith("2024-president")
    f = pd.read_csv(p, dtype=str, keep_default_na=False)
    f = f[(f.state_po.str.upper() == st.upper()) & (f["mode"].str.upper() == "TOTAL")]
    f = f[f.office.str.upper().str.startswith("US PRESIDENT" if pres else "US SENATE")].assign(v=lambda d: pd.to_numeric(d.votes))
    out = {"file": office_file, "unofficial_flag_values": sorted(f["unofficial"].unique().tolist()), "contests": {}}
    groups = {sp: g.groupby("candidate", sort=False).v.sum() for sp, g in f.groupby("special", sort=False)}
    fkeys = {}
    for sp, fs in groups.items():
        fk = {}
        for nme, v in fs.items():
            fk.setdefault(_key(nme), []).append((nme, float(v)))
        fkeys[sp] = fk
    todo = {}
    for cname, c in contests.items():
        base = cname.replace("Q: ", "")
        if (pres and base != "US PRESIDENT") or (not pres and not base.startswith("US SENATE")):
            continue
        mine = {}
        for j, o in enumerate(c["opts"]):
            mine.setdefault(_key(o), []).append((o, float(np.nansum(c["V"][:, j]))))
        scored = []
        for sp, fk in fkeys.items():
            pair = {k: k for k in mine if k in fk}
            left_f = [k for k in fk if k not in pair.values()]
            for k in [k for k in mine if k not in pair]:  # a surname-only name matches a fuller name if exactly one is left that contains it
                hit = [g for g in left_f if set(k) <= set(g)]
                if len(hit) == 1:
                    pair[k] = hit[0]; left_f.remove(hit[0])
            eq = sum(sum(x[1] for x in mine[k]) == sum(x[1] for x in fk[g]) for k, g in pair.items())
            ad = sum(abs(sum(x[1] for x in mine[k]) - sum(x[1] for x in fk[g])) for k, g in pair.items())
            scored.append((len(pair), eq, -ad, sp, pair))
        todo[cname] = (mine, sorted(scored, key=lambda z: z[:3], reverse=True))
    used = set()
    for cname in sorted(todo, key=lambda k: -(todo[k][1][0][0] * 1e12 + todo[k][1][0][2]) if todo[k][1] else 0):
        mine, scored = todo[cname]
        pick = next((z for z in scored if z[3] not in used), None)
        if pick is None:
            out["contests"][cname] = {"note": "no contest of this office left in the state file to set it against (the state file has one)"}
            continue
        nm, eq, _, sp, pair = pick
        used.add(sp); fk = fkeys[sp]
        diff = {mine[k][0][0]: [int(sum(x[1] for x in mine[k])), int(sum(x[1] for x in fk[g]))]
                for k, g in pair.items() if sum(x[1] for x in mine[k]) != sum(x[1] for x in fk[g])}
        out["contests"][cname] = {"options_in_table": len(contests[cname]["opts"]), "state_file_special_flag": sp, "matched_by_name": nm,
                                  "equal_to_state_file": eq, "differ_[table, state file]": diff,
                                  "in_table_not_in_state_file": [mine[k][0][0] for k in mine if k not in pair],
                                  "in_state_file_not_in_table": [fk[g][0][0] for g in fk if g not in pair.values()]}
    return out if out["contests"] else None


def read(root, arg):
    a, _, flag = arg.partition(":")
    assert flag in ("", "offices"), arg
    folder, st = a.split("/")
    offices_only = flag == "offices"
    t, zname, member = _load(root, folder, st)
    rows = len(t)
    tot_name = t.precinct.str.fullmatch(TOTAL_NAME)
    # a row named TOTAL is a total of other rows only where its county / jurisdiction has other precincts; where it is the only
    # label there (Oregon's Harney County is one line, "TOTAL") it is the lowest unit the file publishes and stays as a poll
    cj = t.county_name + "|" + t.jurisdiction_name
    tot = tot_name & cj.isin(set(cj[~tot_name]))
    total_named_kept = sorted(set((cj + "|" + t.precinct)[tot_name & ~tot]))
    t = t[~tot]
    town = bool((t.jurisdiction_name != t.county_name).any())
    t = t.assign(poll=t.county_name + "|" + (t.jurisdiction_name + "|" if town else "") + t.precinct)
    all_polls = int(t.poll.nunique())
    raw = t.votes
    num = pd.to_numeric(raw.where(~raw.isin(["*", ""]), None), errors="raise")
    suppressed = (raw == "*") | (raw == "")
    t = t.assign(v=num.fillna(0.0))
    assert (t.v == t.v.round()).all(), "votes are not whole numbers"
    sw = t[t.district.str.upper() == "STATEWIDE"].copy()
    sw["supp"] = suppressed.reindex(sw.index)
    sw_polls0 = int(sw.poll.nunique())

    # several two-answer questions under one office name ("BERKENKOTTER - YES", "BERKENKOTTER - NO", "BOATRIGHT - YES", ... under
    # COLORADO SUPREME COURT JUSTICE RETENTION): each "<name> - YES / NO" pair is its own question, office "<office> - <name>"
    pair = sw.candidate.str.extract(PAIRED_ANSWER)
    isopt0 = ~sw.candidate.map(lambda c: bool(NOT_OPTION.search(c)))
    split_from, split_q = {}, set()
    for o, g in sw.assign(who=pair.who, ans=pair.ans.str.upper())[isopt0].groupby("office", sort=False):
        whos = list(pd.unique(g.who.dropna()))
        # every name must carry both answers (Oklahoma's "FOR THE PROPOSAL - YES" / "AGAINST THE PROPOSAL - NO" is one question, not two)
        if len(whos) >= 2 and g.who.notna().all() and all(set(a) == {"YES", "NO"} for a in g.groupby("who", sort=False).ans.unique()):
            split_from[o] = whos
    if split_from:
        m_ = sw.office.isin(split_from) & pair.who.notna()
        sw.loc[m_, "office"] = sw.loc[m_, "office"] + " - " + pair.who[m_]
        split_q = set(sw.loc[m_, "office"])

    # one candidate named in two word orders inside one contest (Oregon, Secretary of State: "DENNIS LINTHICUM" in 35 counties,
    # "LINTHICUM DENNIS" in Umatilla) is one option: every form takes the name of the form with the most rows
    wkey = sw.candidate.map(lambda c: " ".join(sorted(c.upper().split())))
    forms = sw.assign(wkey=wkey).groupby(["office", "wkey", "candidate"], sort=False).size().reset_index(name="n")
    names_merged = {}
    for (o, k), g in forms.groupby(["office", "wkey"], sort=False):
        if len(g) > 1:
            best = g.sort_values("n", ascending=False, kind="stable").candidate.iloc[0]
            for c in g.candidate:
                if c != best:
                    names_merged[(o, c)] = best
    if names_merged:
        new = [names_merged.get((o, c), c) for o, c in zip(sw.office, sw.candidate)]
        sw["candidate"] = new

    # two rows of one label, both with votes: a second poll of the same label (not one poll counted twice)
    keyc = ["poll", "office", "candidate", "party_detailed", "mode", "writein"]
    sw["occ"] = sw.groupby(keyc, sort=False).cumcount()
    grpmax = sw.assign(nz=(sw.v != 0).astype(int)).groupby(keyc, sort=False).nz.transform("sum")
    split_polls = set(sw.loc[(sw.occ > 0) & (grpmax >= 2), "poll"])
    n_added_zero_dups = int(((sw.occ > 0) & ~sw.poll.isin(split_polls)).sum())
    if split_polls:
        m = sw.poll.isin(split_polls) & (sw.occ > 0)
        sw.loc[m, "poll"] = sw.loc[m, "poll"] + "#" + (sw.loc[m, "occ"] + 1).astype(str)

    wi = sw.writein.str.upper() == "TRUE"
    nonopt = sw.candidate.map(lambda c: bool(NOT_OPTION.search(c)))
    # a candidate the file flags writein only is a write-in (not an option); one flagged writein at some polls and not at others
    # is on the ballot (the flag is wrong at those polls: New Jersey's Franklin Township gives Harris and Trump as write-ins)
    listed = set(map(tuple, sw.loc[~wi & ~nonopt, ["office", "candidate"]].drop_duplicates().itertuples(index=False, name=None)))
    onlist = pd.Series([(o, c) in listed for o, c in zip(sw.office, sw.candidate)], index=sw.index)
    keep = ~nonopt & onlist
    opt = sw[keep]
    flag_kept = int((wi & keep).sum())
    sw_option_polls = int(opt.poll.nunique())

    # value of each candidate at each poll: the file's TOTAL row where it has one, else the ways of voting added
    x = opt.assign(tot=(opt["mode"] == "TOTAL"))
    sc = x.groupby(["poll", "office", "candidate", "tot"], sort=False).v.sum().unstack("tot").reindex(columns=[False, True])
    both = sc[False].notna() & sc[True].notna()
    val = sc[True].where(sc[True].notna(), sc[False])

    # subtotal polls: a poll whose label L has two or more polls under it in the same county / jurisdiction (labels "L ...") and
    # whose votes equal, for every candidate of every statewide contest, the sum of those polls (those without polls under them
    # themselves). New Jersey's Bergen County lists "Allendale" beside "Allendale 1" ... "Allendale Provisional".
    info = opt.drop_duplicates("poll").set_index("poll")[["county_name", "jurisdiction_name", "precinct"]]
    info = info[~info.index.str.contains("#", regex=False)]
    gkey = info.county_name + "|" + (info.jurisdiction_name if town else "")
    byg = {}
    for pl, g, lab in zip(info.index, gkey, info.precinct):
        byg.setdefault(g, {})[lab] = pl
    parent_of = {}
    for pl, g, lab in zip(info.index, gkey, info.precinct):
        w = lab.split(" ")
        for k in range(len(w) - 1, 0, -1):
            par = " ".join(w[:k])
            if par in byg[g]:
                parent_of.setdefault(byg[g][par], []).append(pl)
                break   # the nearest label above only: "Englewood Cliffs 1" is under "Englewood Cliffs", not also under "Englewood"
    subtotal_polls, unverified, by_layout = [], [], {}
    if parent_of:
        wide = val.unstack(["office", "candidate"]).fillna(0.0)
        has_kids = set(parent_of)
        leaves_of = {}

        def below(p_):   # every poll under p_, at any depth, that has no polls under it
            out = []
            for k in parent_of.get(p_, []):
                out += below(k) if k in has_kids else [k]
            return out
        for par, kids in parent_of.items():
            # the polls directly under the label; and (a line above other subtotal lines) every poll beneath it at any depth
            tries = [s for s in ([k for k in kids if k not in has_kids], below(par)) if len(s) >= 2]
            if not tries:
                continue
            leaves_of[par] = tries[0]
            if wide.loc[par].values.sum() > 0 and any(np.array_equal(wide.loc[par].values, wide.loc[s].values.sum(axis=0)) for s in tries):
                subtotal_polls.append(par)
            else:
                unverified.append(par)
        # layout: a county / jurisdiction where every poll is a label with polls under it or a poll under such a label, with at
        # least 10 exact subtotals and at most one label in ten that is not exact, lists a subtotal line for every group: the
        # labels there that do not add up exactly are subtotals too (Bergen, New Jersey: "Rockleigh")
        under = {k for kids in parent_of.values() for k in kids}
        g_of = dict(zip(info.index, gkey))
        polls_in = {}
        for pl, g in g_of.items():
            polls_in.setdefault(g, []).append(pl)
        exact_in, unv_in = {}, {}
        for p_ in subtotal_polls:
            exact_in[g_of[p_]] = exact_in.get(g_of[p_], 0) + 1
        for p_ in unverified:
            unv_in.setdefault(g_of[p_], []).append(p_)
        for g, us in unv_in.items():
            if exact_in.get(g, 0) >= 10 and 10 * len(us) <= exact_in[g] and all(pl in has_kids or pl in under for pl in polls_in[g]):
                for p_ in us:
                    by_layout[p_] = {"votes_on_the_line": float(wide.loc[p_].values.sum()), "votes_in_the_polls_under_it": float(wide.loc[leaves_of[p_]].values.sum())}
        unverified = [p_ for p_ in unverified if p_ not in by_layout]
        subtotal_polls += list(by_layout)
    if subtotal_polls:
        sp = set(subtotal_polls)
        opt = opt[~opt.poll.isin(sp)]
        val = val[~val.index.get_level_values("poll").isin(sp)]
        both = both[~both.index.get_level_values("poll").isin(sp)]
    ids = list(pd.unique(opt.poll)); n = len(ids)
    first = sw.drop_duplicates("poll").set_index("poll")
    polls_statewide_no_option = int(sw.poll.nunique() - sw_option_polls)
    cov = opt.groupby("office", sort=False).poll.nunique()
    full = [o for o in cov.index if cov[o] == n]
    if not full:
        best = cov.idxmax()
        miss = sorted(set(ids) - set(opt[opt.office == best].poll))
        raise ValueError(f"{st}: not read: no statewide contest has option rows at every one of the {n} polls with a statewide option row; "
                         f"best is {best} at {int(cov.max())}, missing at e.g. {miss[:3]}")

    # classify: a measure has exactly two options, both answers
    cands = opt.groupby("office", sort=False).candidate.agg(lambda s: list(pd.unique(s)))
    isq = {o: len(cands[o]) == 2 and (o in split_q or (all(_is_answer(c) for c in cands[o]) and len({c.split()[0].upper() for c in cands[o]}) == 2)) for o in full}
    # several races under one office name that the file does not tell apart: every row has magnitude 1 (one vote per voter), yet the
    # valid votes are more than 1.5 times those of the largest other contest at these polls. Not one race: left out, listed in facts
    office_votes = val.groupby(level="office", sort=False).sum()
    mag1 = opt.assign(m=pd.to_numeric(opt.magnitude, errors="coerce")).groupby("office", sort=False).m.max()
    several = {}
    pool = list(full)
    while len(pool) > 1:   # the largest offender first, so that one such office cannot hide behind another
        tv = {o: float(office_votes[o]) for o in pool}
        hit = [o for o in pool if mag1[o] <= 1 and tv[o] > 1.5 * max(v for x, v in tv.items() if x != o)]
        if not hit:
            break
        o = max(hit, key=tv.get)
        several[o] = {"options": list(cands[o]), "valid_votes": int(tv[o]), "largest_other_contest_valid_votes": int(max(v for x, v in tv.items() if x != o))}
        pool.remove(o)
    full = [o for o in full if o not in several]
    taken = [o for o in full if not (offices_only and isq[o])]
    assert taken, f"{st}: nothing left after leaving out the measures"
    unopposed = [o for o in taken if len(cands[o]) < 2]   # a race with one option has nothing to compare and the fixed engine cannot read it: left out, listed in facts (19 Dec, PREREGISTRATION)
    taken = [o for o in taken if len(cands[o]) >= 2]
    assert taken, f"{st}: nothing left after leaving out races with one option"

    contests, sums, names = {}, {}, {}
    for o in taken:
        w = val.xs(o, level="office").unstack("candidate").reindex(ids)[cands[o]]
        q = isq[o]
        name = ("Q: " + o) if q else o
        names[o] = name
        contests[name] = {"opts": list(cands[o]), "V": w.values.astype(float), "ref": None}
        sums[name] = {c: int(w[c].sum()) for c in cands[o]}
    totals = {k: float(np.nansum(c["V"])) for k, c in contests.items()}
    order = sorted(totals, key=lambda k: -totals[k])
    for k in contests:
        if len(order) > 1:
            contests[k]["ref"] = order[1] if k == order[0] else order[0]

    modes_per = opt.groupby("poll", sort=False)["mode"].agg(["nunique", "first"]).reindex(ids)
    one_way = (modes_per["nunique"] == 1) & ~modes_per["first"].isin(["TOTAL", ""])
    if one_way.all() and modes_per["first"].nunique() == 1:
        one_way[:] = False
    grp = np.where(one_way, modes_per["first"], "all").tolist()
    muni = first.jurisdiction_name.reindex(ids).tolist()

    cells = _stated_cells(t, ids)   # registered voters / ballots cast cells of the file (poll level); one figure for every contest with one vote a voter
    turnout = _turnout_for(contests, cells, {names[o] for o in taken if mag1[o] > 1})
    if "voters" not in cells and {"CAST VOTES", "OVERVOTES", "UNDERVOTES"} <= set(sw.candidate):
        # Oregon: no ballots-cast line, but each contest states its valid total (CAST VOTES), OVERVOTES, UNDERVOTES and WRITE-IN (the total
        # leaves the write-ins out): voters of the contest = the four cells, the TOTAL rows (checked on Clackamas precinct 100: 87 in every contest)
        cv = sw[sw.candidate.isin(["CAST VOTES", "OVERVOTES", "UNDERVOTES", "WRITE-IN"]) & (sw["mode"] == "TOTAL")]
        px = cv.pivot_table(index=["office", "poll"], columns="candidate", values="v", aggfunc="sum")
        if {"CAST VOTES", "OVERVOTES", "UNDERVOTES"} <= set(px.columns):
            vt = px[["CAST VOTES", "OVERVOTES", "UNDERVOTES"]].sum(axis=1, min_count=3) + (px["WRITE-IN"].fillna(0) if "WRITE-IN" in px else 0)
            dup = {i for i in ids if re.search(r"#\d+$", i)} | {re.sub(r"#\d+$", "", i) for i in ids if re.search(r"#\d+$", i)}
            for o in taken:
                if o in vt.index.get_level_values("office"):
                    arr = np.array(vt.xs(o, level="office").reindex(ids), float)
                    arr[[i in dup for i in ids]] = np.nan
                    if np.isfinite(arr).any():
                        turnout.update(_turnout_for({names[o]: contests[names[o]]}, {"voters": arr}, {names[o]} if mag1[o] > 1 else ()))
    neg = int((sw.v < 0).sum())
    taken_rows = sw[sw.office.isin(taken)]
    facts = {
        "file": f"{zname}/{member}", "rows_in_file": int(rows),
        "total_rows_dropped": {"recognised_by": "a precinct named TOTAL(S), COUNTY / GRAND / PRECINCT TOTAL(S) in a county / jurisdiction that has other precincts", "rows": int(tot.sum())},
        "polls_named_TOTAL_kept_because_their_county_has_no_other_poll": total_named_kept,
        "questions_split_out_of_one_office_name": split_from,
        "office_names_holding_several_races_left_out": several,
        "candidate_names_in_two_word_orders_read_as_one_option": [{"office": o, "form": c, "read_as": b} for (o, c), b in names_merged.items()],
        "polls_in_file_after_dropping_totals": all_polls, "polls_with_a_statewide_option_row": n,
        "polls_without_a_statewide_row_not_in_table": all_polls - sw_polls0,
        "polls_with_statewide_rows_but_only_write_in_or_blank_rows_not_in_table": polls_statewide_no_option,
        "rows_flagged_writein_kept_as_options_because_the_name_is_unflagged_elsewhere_in_the_contest": flag_kept,
        "counties": int(first.county_name.nunique()),
        "polls_split_in_two_by_label": sorted(split_polls), "zero_duplicates_added": n_added_zero_dups,
        "cells_where_a_TOTAL_row_and_way_rows_both_exist": int(both.sum()),
        "subtotal_polls_dropped": {"recognised_by": "label L has 2+ polls under it (labels starting L + space) in the same county / jurisdiction and equals their sum for every statewide candidate", "polls": len(subtotal_polls), "first_five": subtotal_polls[:5], "polls_with_polls_under_them_that_did_not_add_up_kept": len(unverified),
                                   "of_the_dropped_not_exact_but_dropped_by_the_county_layout (every poll of the county is such a label or under one; 10+ exact subtotals; at most 1 in 10 not exact)": by_layout},
        "...of_which_they_differ(TOTAL_used)": int((both & (sc[True] != sc[False])).sum()),
        "ways_of_voting_in_statewide_option_rows": sorted(opt["mode"].unique().tolist()),
        "polls_of_a_separate_type": int(one_way.sum()), "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()},
        "unopposed_races_left_out": unopposed,
        "contests_taken": len(contests), "questions_taken": [k for k in contests if k.startswith("Q: ")],
        "measures_left_out_by_arg": [o for o in full if isq[o]] if offices_only else [],
        "statewide_contests_not_at_every_poll_left_out": {o: int(cov[o]) for o in cov.index if o not in full and o not in several},
        "contests_with_one_option": [k for k, c in contests.items() if len(c["opts"]) == 1],
        "rows_flagged_writein_not_options": int((wi & ~keep).sum()),
        "rows_named_overvotes_undervotes_etc_not_options": int(nonopt.sum()),
        "non_option_names": sorted(sw.loc[nonopt, "candidate"].unique().tolist())[:30],
        "suppressed_or_blank_vote_cells_read_as_0": int(opt.loc[opt.office.isin(taken), "supp"].sum()),
        "negative_vote_rows_in_statewide_rows": neg,
        "rows_of_taken_contests_with_magnitude_over_1": int((pd.to_numeric(taken_rows.magnitude, errors="coerce") > 1).sum()),
        "cells_NaN_candidate_has_no_row_at_poll": {k: int(np.isnan(c["V"]).sum()) for k, c in contests.items()},
        "sums": sums,
        "official": "MEDSL state totals file for President and Senate (see president / senate); no official totals for other contests",
        "why_sums_cannot_equal_the_state_totals_per_publisher_readme": PUBLISHER_README.get(st),
    }
    for key, fn in (("president", "2024-president-state.csv"), ("senate", "2024-senate-state.csv")):
        cmpd = _compare(root, folder, st, fn, contests)
        if cmpd is not None:
            facts[key] = cmpd
    return {**({"turnout": turnout} if turnout else {}), "name": f"us-{st}-2024-11-05",
            "tested_on": f"United States, {t.state.iloc[0].title()}, statewide contests{' (offices only)' if offices_only else ' and measures'}, {t.date.iloc[0]}, by precinct (MEDSL)",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n, "contests": contests, "facts": facts}
