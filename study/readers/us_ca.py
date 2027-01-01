"""California, general election 2020-11-03, president, by precinct: the Statewide Database's (UC Berkeley)
"state_g20_sov_data_by_g20_svprec" table, its rebuild of the 58 counties' Statements of Vote. arg: the data folder's
name (us-ca-2020-11-03). The folder holds one zip; the .csv inside is read in memory. (The Statewide Database file is
used because California's own office publishes only county totals; the counties publish the precinct figures.)

Poll = one precinct, id = the precinct row's SVPREC_KEY as published (county FIPS + precinct name); a repeated key would get
"#2" (none repeats). Municipality = county (FIPS). Ballot style "all". Type of poll "all": the file has no column for it.
Rows by way of voting (README, long ballots: "the precinct is the poll and the rows are added"). In 51 of the 58 counties
the file gives each precinct twice: a row for the ballots cast at the polls, which carries the precinct's registered voters
(TOTREG), and a second row for the same precinct's mail ballots, named after the precinct with a trailing A (020 and 020A;
0050005A and 0050005AA in Los Angeles, whose precinct names end in a letter; "_A" in Humboldt 06023 and San Luis Obispo
06079: 1CS-1 and 1CS-1_A) and carrying no registered voters. A row is read as a precinct's mail row when all three hold:
its name is another row's name in the same county plus that suffix ("_A" in a county that writes any mail row so, "A" in
the others), that other row exists, and its own TOTREG is 0. It is added to that precinct's row: 20,832 rows, holding
14,677,778 of the 17,497,299 votes for president. (Checked on the file: every row named so has TOTREG 0; no precinct has two
mail rows; no mail row's precinct is itself a mail row. As published, 16,828 rows have votes and no registered voters, and
among rows with 50 or more registered voters the median has 10 votes for president per 100 registered; after adding, 182
polls and 82 per 100.) A row with a trailing A whose
precinct has no row of its own (mail-ballot precincts such as Inyo 104A, with their own registered voters) stays a poll.
The seven counties that publish one row per precinct (06003, 06043, 06047, 06063, 06091, 06099, 06101) are untouched.
Nothing else is merged.
Rows dropped (rule 1), recognised by the precinct name SVPREC, upper-cased, the same rules as us_ca_swdb.py:
  ends with TOT       county totals (CNTYTOT, SOVTOT) and district totals (AD.._TOT, CD.._TOT, SD.._TOT, BE.._TOT)
  contains SOV_       district subtotals (SOV_AD.., SOV_CD.., SOV_SD.., SOV_BE..)
  is NULL / starts with NO_DATA   (none occur in this file; the rule is kept so the readers agree)
Every other row stays. 43,506 rows, 1,246 dropped as totals, 42,260 precinct rows, 21,428 polls.
(us_ca_swdb.py and us_ca_swdb_offices.py read the same publisher's files and leave the mail rows as polls of their own.)
Contest: the one statewide office on the 2020 ballot, "President" (columns PRS*, options in the file's column order: De La
Fuente PRSAIP01, Biden PRSDEM01, Hawkins PRSGRN01, Jorgensen PRSLIB01, La Riva PRSPAF01, Trump PRSREP01), named by candidate and party. The statewide
propositions (PR_14 to PR_25) are two-answer questions already scored from another project's tables and are not read here;
nor are the district contests (CNG, ASS, SEN). Kind: lists (one contest, the same six options at every precinct), so ref None.
No cell is blank in the six columns.
facts: the polls' sums for each candidate against the file's own SOVTOT rows, which hold the counties' official Statement of
Vote totals (their statewide sum equals the Secretary of State's certified candidate totals: Biden 11,110,250, Trump
6,006,429), per county. All counties agree to the vote except Butte (06007): its precinct rows sum above its SOVTOT by
389 Biden, 89 Trump, 15 Jorgensen, 3 Hawkins, 1 La Riva, 2 De La Fuente. The Statewide Database's own problems file
(g20_problems.txt, in the folder) says Butte certified its Statement of Vote on 2020-12-01 and re-certified it on
2020-12-21 with a larger one (104,151 against 103,635 voters), and that counts for individual races are off against the
Secretary of State's report; the precinct rows follow the county's amended results. Nothing is adjusted here."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CAND = [("PRSAIP01", "Roque De La Fuente (American Independent)"), ("PRSDEM01", "Joseph R. Biden (Democratic)"),      # the file's column order (rule 2)
        ("PRSGRN01", "Howie Hawkins (Green)"), ("PRSLIB01", "Jo Jorgensen (Libertarian)"),
        ("PRSPAF01", "Gloria La Riva (Peace and Freedom)"), ("PRSREP01", "Donald J. Trump (Republican)")]


def read(root, arg):
    d = Path(root) / arg
    zp = sorted(d.glob("state_g20_sov_data_by_g20_svprec.zip"))[0]
    with zipfile.ZipFile(zp) as z:
        m = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        df = pd.read_csv(io.BytesIO(z.read(m)), dtype=str, keep_default_na=False, encoding="latin-1")
    df.columns = [c.strip() for c in df.columns]
    for c in df.columns:
        df[c] = df[c].str.strip()
    k = df["SVPREC"].str.upper()
    tot = k.str.endswith("TOT"); sub = k.str.contains("SOV_", regex=False)
    other = (k == "NULL") | k.str.startswith("NO_DATA")
    drop = tot | sub | other
    R = df[~drop].copy()                                                 # the precinct rows as published
    assert [c for c in df.columns if c.startswith("PRS")] == [c for c, _ in CAND], "president columns are not the six expected, in this order"
    Vr = np.column_stack([pd.to_numeric(R[c], errors="coerce").to_numpy(float) for c, _ in CAND])
    blank = int(np.isnan(Vr).sum())
    # rows by way of voting: a precinct's mail row (see the note at the top) is added to the precinct's own row
    fp, nm = R["FIPS"].to_numpy(), R["SVPREC"].to_numpy()
    reg = pd.to_numeric(R["TOTREG"], errors="coerce").to_numpy(float)
    have = set(zip(fp, nm))
    assert len(have) == len(R), "a precinct name repeats inside a county"
    under = {f for f, n in have if n.endswith("_A") and (f, n[:-2]) in have}    # counties that write the mail row X_A
    home = []; named_with_voters = 0
    for f, n, r in zip(fp, nm, reg):
        suf = "_A" if f in under else "A"
        h = n[:-len(suf)] if n.endswith(suf) and (f, n[:-len(suf)]) in have else None
        if h is not None and r != 0:
            named_with_voters += 1; h = None
        home.append(h)
    mail = np.array([h is not None for h in home])
    P = R[~mail].copy()
    pos = {(f, n): i for i, (f, n) in enumerate(zip(P["FIPS"], P["SVPREC"]))}
    V = Vr[~mail].copy()
    tv = pd.to_numeric(R["TOTVOTE"], errors="coerce").to_numpy(float)       # the file's own ballots-cast cell (TOTVOTE), brought through the same mail-row adding as V
    T = tv[~mail].copy()
    rows_in_poll = np.ones(len(P), int)
    for i in np.flatnonzero(mail):
        j = pos[(fp[i], home[i])]                                           # KeyError if a mail row's precinct were itself a mail row
        V[j] += Vr[i]; T[j] += tv[i]; rows_in_poll[j] += 1
    assert rows_in_poll.max() <= 2, "a precinct with more than one mail row"
    key = P["SVPREC_KEY"].copy()
    seen = key.groupby(key).cumcount()
    ids = [x if n == 0 else f"{x}#{n + 1}" for x, n in zip(key, seen)]
    S = df[k == "SOVTOT"].copy()
    gp = pd.DataFrame(V, columns=[c for c, _ in CAND]); gp["FIPS"] = P["FIPS"].values
    gs = pd.DataFrame({c: pd.to_numeric(S[c]).values for c, _ in CAND}); gs["FIPS"] = S["FIPS"].values
    diff = gp.groupby("FIPS").sum().sub(gs.set_index("FIPS")[[c for c, _ in CAND]])
    bad = diff[(diff != 0).any(axis=1)]
    facts = {"rows_in_file": int(len(df)), "rows_dropped_as_totals": int(drop.sum()),
             "dropped_end_with_TOT": int(tot.sum()), "dropped_contain_SOV_": int((sub & ~tot).sum()), "dropped_null_or_no_data": int((other & ~tot & ~sub).sum()),
             "precinct_rows_published": int(len(R)),
             "rows_by_way_of_voting": {"mail_rows_added_to_their_precinct_row": int(mail.sum()), "votes_for_president_in_them": int(np.nansum(Vr[mail])),
                                       "recognised_by": "name = another row's name in the county + A (_A where the county writes it so), that row exists, own TOTREG is 0",
                                       "counties_writing_the_mail_row_with_an_underscore": sorted(under),
                                       "rows_named_so_but_with_registered_voters_left_as_polls": int(named_with_voters),
                                       "polls_of_two_rows": int((rows_in_poll == 2).sum()), "polls_of_one_row": int((rows_in_poll == 1).sum()),
                                       "rows_with_votes_and_no_registered_voters_as_published": int(((reg == 0) & (np.nansum(Vr, axis=1) > 0)).sum()),
                                       "polls_with_votes_and_no_registered_voters_after_adding": int(((reg[~mail] == 0) & (np.nansum(V, axis=1) > 0)).sum())},
             "polls": int(len(P)), "counties": int(P["FIPS"].nunique()), "blank_cells_in_president_columns": blank,
             "president_sums": {n: int(np.nansum(V[:, j])) for j, (c, n) in enumerate(CAND)},
             "SOVTOT_rows": int(len(S)), "SOVTOT_sums": {n: int(gs[c].sum()) for c, n in CAND},
             "counties_where_poll_sums_differ_from_SOVTOT": {f: {n: int(bad.loc[f, c]) for c, n in CAND} for f in bad.index}}
    return {"name": arg, "tested_on": "California general election 2020-11-03: president, Statewide Database sov data by svprec (counties' Statements of Vote)",
            "kind": "lists", "ids": ids, "muni": P["FIPS"].tolist(), "grp": ["all"] * len(P), "style": ["all"] * len(P),
            "contests": {"President": {"opts": [n for _, n in CAND], "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": reg[~mail], "voters": T}}      # TOTREG (mail rows carry 0, so the home row's figure stands) and TOTVOTE summed over the poll's rows
