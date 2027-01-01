# What gets marked when the mistake is not a swap

19 December 2026. A study note: rates only. Lists of real polls stay outside the repository, in
`snifftest-study-data/_derived/slips/`. The tables come from `slips.py` at the hash recorded in
`PREREGISTRATION.md`; a rerun from that file matched the earlier development run in every number.

## The short version

- Eight kinds of counting mistake were planted in five real files, 20 runs each, about 26,000 mistakes in all.
- The page as it stands marks most **zeros, wrong rows and shifted sheets**, about half to three-quarters of
  **swaps**, and few **part-piles**. It marks almost nothing when a **whole sheet is counted twice or half the
  ballots are missing**, because every share stays the same.
- Two new checks close most of that last gap wherever the file holds a second contest: a doubled or halved
  sheet goes from about 0 in 100 marked to 92 to 100 in 100. They also lift zeros to 81 to 99 in 100 and wrong
  rows to 71 to 87 in 100.
- **Part of a pile counted for the other side stays hard.** When under 5% of a poll's valid votes moved, at
  most 7 in 100 were marked. No statistical check will do much better: a move that small looks like an
  ordinary poll.
- **One contest alone can be checked**, if the last election's file is to hand. On the Polish 2025 run-off,
  scored without its first round, the last election at the same commission marks 12 of the 17 swaps that
  prosecutors later confirmed. Neighbouring commissions alone mark 1 of the 17. The first round, which is what
  the page uses, marks 14 of the 17.
- The new checks cost a longer list, and most of what they add on real files is honest: student quarters,
  postal districts, strongholds. Numbers below.

## What was planted

One mistake per poll, in 1% of a file's polls per run (300 at most), only in polls that carried no mark to
begin with. `slips.py`, seeds 1 to 20.

| Mistake | What it is |
|---|---|
| Swap | Two main options' numbers in each other's place |
| Part of a pile | Part of one option's pile counted for another. The part is drawn from the 51 real cases in the Polish prosecutors' table (half of them moved under 18% of the pile) |
| Wrong row | A main option's number and the nearest small row's, exchanged |
| Zero | A main option entered as nothing |
| Digit | One keying slip in one number: a digit left out, keyed twice, two digits the wrong way round, or one wrong digit |
| Shifted sheet | Every number one row down |
| Counted twice | The whole sheet doubled |
| Half missing | Half the ballots never counted |

## What did the marking

- **The page's check**, as the study runs it (`engine.py`, untouched; both ways of predicting; 6 standard
  deviations).
- **Rows** (new, `slips.py`). Every row of the sheet, small parties included, against the same row at the
  municipality's other polls. It marks two things: two rows that look exchanged, and a row far below what is
  usual there. Cut-offs: 6 standard deviations and 25 votes.
- **Ballot total** (new, `slips.py`). A contest's valid total against the other contest at the same poll (the
  other round, the other vote, the other chamber). Cut-offs: 6 standard deviations and a third more or fewer
  ballots than usual.

## Rates

Each cell: of 100 planted mistakes, how many polls got a mark from **the page today → the page plus the two new
checks**. Each cell rests on 200 to 540 planted mistakes (the Senate's wrong-row cell on 52).

Contests the page tests:

| Mistake | France 2022 run-off | Poland 2025 run-off | Poland 2023 Senate | Poland 2023 Sejm | Poland 2023 referendum | Netherlands 2023 | Germany 2025, first vote | Germany 2025, second vote |
|---|---|---|---|---|---|---|---|---|
| Swap | 51 → 51 | 74 → 74 | 77 → 77 | 53 → 53 | 94 → 94 | 42 → 42 | 75 → 75 | 69 → 69 |
| Part of a pile | 21 → 21 | 34 → 34 | 19 → 19 | 12 → 12 | 71 → 71 | 7 → 7 | 24 → 24 | 19 → 19 |
| Wrong row | two options only | two options only | 67 → 77 | 47 → 71 | two options only | 71 → 84 | 84 → 87 | 83 → 87 |
| Zero | 93 → 99 | 91 → 98 | 81 → 95 | 73 → 96 | 9 → 97 | 75 → 81 | 96 → 99 | 94 → 98 |
| Digit | 59 → 64 | 60 → 62 | 58 → 62 | 42 → 49 | 31 → 52 | 38 → 39 | 62 → 63 | 64 → 64 |
| Shifted sheet | two options only | two options only | 94 → 94 | 98 → 99 | two options only | 93 → 100 | 98 → 98 | 99 → 99 |
| Counted twice | 0 → 98 | 0 → 97 | 2 → 100 | 1 → 100 | 1 → 100 | 0 → 0 | 3 → 100 | 3 → 100 |
| Half missing | 0 → 92 | 0 → 95 | 0 → 99 | 0 → 99 | 1 → 97 | 1 → 1 | 1 → 99 | 1 → 100 |

First rounds. In the study's set-up the page does not test these counts themselves; a mistake shows only if it
throws off the prediction for the run-off.

| Mistake | France 2022 round 1 | Poland 2025 round 1 |
|---|---|---|
| Swap | 35 → 36 | 37 → 43 |
| Part of a pile | 3 → 4 | 5 → 5 |
| Wrong row | 38 → 72 | 66 → 85 |
| Zero | 57 → 89 | 49 → 95 |
| Digit | 35 → 44 | 41 → 48 |
| Shifted sheet | 46 → 84 | 97 → 98 |
| Counted twice | 0 → 99 | 0 → 96 |
| Half missing | 0 → 94 | 0 → 96 |

Three things to read off:

1. **The Netherlands column does not move for doubled and halved sheets.** That file holds one contest, so there
   is no second total to compare. The voters' list would do it (see the next section); the Dutch file we hold
   does not carry it.
2. **The Polish referendum zero, 9 → 97.** A main answer entered as nothing takes the question under the page's
   25-ballot floor, so the page skips it. The ballot total gives it away.
3. **Size decides for part-piles and digits.** By how much of the poll's valid votes the mistake moved, all
   files together:

| Moved | Part of a pile, marked | Digit, marked |
|---|---|---|
| under 5% of the valid votes | 0 to 7 in 100 | 0 to 14 in 100 |
| 5 to 10% | 4 to 42 in 100 | 5 to 61 in 100 |
| 10 to 20% | 34 to 77 in 100 | 25 to 80 in 100 |
| over 20% | 82 to 100 in 100 | 79 to 97 in 100 |

## One contest alone

The Polish presidential run-off of 1 June 2025, scored as if there had been no first round (`single.py`). This
is the case of an ordinary one-seat election: nothing else on the ballot.

| | Neighbours only | Last election at the same commission (Sejm, October 2023) | For comparison: the first round (what the page uses) |
|---|---|---|---|
| Swaps confirmed by prosecutors (17) | 1 | 12 | 14 |
| Part-piles confirmed by prosecutors (51) | 0 | 2 | 16 (of the 50 scored there) |
| Counts marked in the real file | 2 | 43 | 37 |
| Planted swaps marked | 23 in 100 | 55 in 100 | 74 in 100 |
| Planted part-piles marked | 2 in 100 | 14 in 100 | 34 in 100 |
| Planted doubled sheets marked | 98 in 100 | 98 in 100 | |
| Planted half-missing sheets marked | 70 in 100 | 82 in 100 | |

- 28,103 of the 32,143 commissions could be matched to 2023 (same municipality and number, voters' list within
  15% of the usual change). The rest get no check this way.
- Doubled sheets are caught almost entirely by plain arithmetic: more votes than voters on the list. Turnout
  was about 72%, so doubling overshoots. Where turnout is under half it would not, and the catch would fall to
  the turnout comparison, which is the 70 to 82 row.
- Half-missing sheets are caught by turnout against the neighbours' or against last time's.
- Tried on one country. Whether poll numbers hold from one election to the next in Canada or Alberta is not
  known.

## What it costs

**A longer list on the real files.** Polls with at least one mark:

| File | Polls | The page today | With the two new checks |
|---|---|---|---|
| France 2022, both rounds | 69,682 | 112 | 314 |
| Poland 2025, both rounds | 32,143 | 38 | 166 |
| Netherlands 2023 | 10,046 | 186 | 230 |
| Poland 2023, three contests | 31,497 | 1,352 | 1,404 |
| Germany 2025, both votes | 95,111 | 871 | 895 |

**Most of what the new checks add on real files is honest.**

- Rows far below what is usual there: 338 across the five files, of which 23 are a plain zero. The rest are
  places that really do vote unlike the rest of their town (a party's weak quarter, a postal district, a
  student hall).
  **A stricter rule shortens this** (`slips.py --low-max=0.1`: mark a low row only when it holds at most a
  tenth of what is usual). Run on all five files, 20 runs each. Polls with a mark: France 314 → 217, Poland
  2025 166 → 153, Netherlands 230 → 229, Poland 2023 1,404 → 1,370, Germany 895 → 883. Of the 74 cells in
  the tables above, 65 stay within 3 points. Five rise by 4 to 7 points, which a stricter rule cannot cause:
  that is the size of the noise from one set of runs to the next. Four fall by 5 to 8 points: swaps in the
  Polish first round (43 → 36), digits in the Polish Senate (62 → 54), digits and swaps in the German first
  vote (63 → 58, 75 → 70). Both rules are in the fixed test and will be reported side by side. The tables
  in this note use the looser rule.
- Rows that look exchanged: 75. Many are strongholds of a small party (a candidate's home valley, student
  halls). A few look like the real thing: see below.
- Ballot totals: France 89, of which 46 are bureaux with no run-off votes at all in the final file (France
  cancels whole bureaux; probably those). Poland 2025: 76, of which 72 have more ballots in the run-off than
  usual (18 abroad; most of the rest ordinary commissions, probably places people travel to; not checked).

**A planted mistake can pull marks onto its neighbours.** Untouched polls newly marked, per run:

| File (mistakes per run) | Page, named | Page, plain | Rows | Ballot total |
|---|---|---|---|---|
| France 2022 (300) | 0.6 | 0 | 2.5 | 0 |
| Poland 2025 (300) | 0.2 | 0 | 18.4 | 0 |
| Netherlands 2023 (100) | 1.7 | 47.1 | 0.3 | 0 |
| Poland 2023 (300) | 51.5 | 14.3 | 3.1 | 0 |
| Germany 2025 (300) | 4.5 | 9.2 | 0.6 | 0.0 |

The row check's extra marks sit next door to the mistake. In a three-run check on Poland 2025, all 58 of 58
were in the same municipality as a planted mistake, 47 of them beside a shifted sheet. They send a reader to
the right town.

The Dutch 47 is a weakness in the page's second way of predicting, not in the new checks: with 1% of polls
wrong, it marks about 47 polls that were fine. Swaps, zeros and shifted sheets cause it. The cause inside the
engine was not found, and the engine is frozen by the fixed test.

## What the row check marks in real, final files

Counts only here. A mark means "check this", nothing more.

- **Germany 2025, final result.** Three polling districts where BÜNDNIS DEUTSCHLAND has about 30 votes and
  the BSW almost none, where the rest of the town would give the reverse. Two of the three are second votes.
  The page as it stands marks one of the three. Two more districts have the FDP's first votes far above, and
  another party's far below, what the second votes at the same district say.

  What the sources say about this pattern (checked 19 December 2026 by a researcher):
  - A BSW politician said after the election that the BSW stood at 0 in some districts where BÜNDNIS
    DEUTSCHLAND, the row above it, had more (Correctiv fact-check, 12 March 2025, **read**).
  - The same fact-check says no official confirmed a general mix-up, and that the federal returning officer
    called differences between the first and the final result normal.
  - A news site reports three corrected cases with this very pattern, in Aachen, Delmenhorst and the
    Lahn-Dill district (Apollo News, 1 March 2025, **read**; it names no source). In Lahn-Dill, 7 votes had
    gone to BÜNDNIS DEUTSCHLAND.
  - None of our three districts is named in either page.
  - The Bundestag rejected the objections to the election on 18 December 2025 and the Constitutional Court
    dismissed a BSW complaint (**reported**: search summaries only).
  - Scale: the BSW ended 9,529 votes short of 5% (**read**). Three districts of about 30 votes are nowhere
    near that. This is a list of three places to look at, not a finding about the election.
- **France 2022, round 1.** One bureau with 367 votes for a candidate who would be expected to have 18, and 6
  for a candidate who would be expected to have 323, out of 576.
- These are final, certified files. Nobody here has checked a single one of these against a source.

## What this does not show

- The files are the corrected finals (Poland 2025 apart). Real slips that were already fixed are not in them.
- Mistakes were planted one at a time and at random. Real ones cluster: one tired commission, one bad form.
- The two new checks were tuned on these five files, so these rates flatter them. Their cut-offs were fixed
  on 19 December by a dated entry in `PREREGISTRATION.md` (the owner's decision), before any unseen file was
  scored. They have not been run on the first batch of unseen files or on the blind test.
- Against the 17 swaps and 51 part-piles that Polish prosecutors confirmed, the two new checks mark none.
  Those mistakes sit between the two run-off candidates and leave the total alone; the page's own check is
  what marks them (14 of the 17 swaps).
- The three documented errors the page misses (Prince Edward Island 2019, Grande Prairie 2021, Balsthal) were
  not retried with the new checks.
- Not built: candidates against their own list, the split by channel, the form's inner sums, and a first
  count against a final count.
