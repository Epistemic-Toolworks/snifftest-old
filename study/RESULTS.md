---
title: "Other kinds of vote: what the check measured"
audience: Reviewers of the method
summary: The study's own numbers for two rounds, several contests, party lists and two votes on one ballot, what a mark means for each, what was not measured, and how to run it again.
order: 10
---

# Other kinds of vote: what the check measured

This document is for reviewers of the method. It answers: what did the study of the four other kinds of vote measure, and how? For what the page tells its users, read [Limits](../docs/LIMITS.md#the-four-other-kinds-of-vote).

4 December 2026. The study was run to the plan in `PROTOCOL.md`, which was fixed before any file was opened. That
plan set pass marks (for one, 90 planted swaps in 100 caught). **The pass marks are retired.** This page gives no
verdict on any kind of vote. It gives the rates, and says what a mark means.

A mark means "check these counts against the paper". A missed error costs more than an extra mark. So the page
(`app/kinds.js`) now makes two predictions for every count, the study's fitted one and a plain mean, and marks a
count if either one leaves it 6 or more standard deviations out. It also marks every count that far out. The study
marked one count for each swap it thought it had found, and left the counts that swap explained unmarked.

Every number is about the files tried. One or two elections for each kind is thin evidence.

## The rates the page gives: both predictions, 6 standard deviations

The page's own check code, run on the published results, with swaps planted at random in ten rounds (3,000 for each
line; 1,570 for Poland 2025, a smaller file). A planted swap counts as marked when that count itself comes back
marked.

| Kind and file | Planted swaps marked, where a swap can be seen | Planted swaps marked, over every count | Counts where a swap can be seen | Marked in every 10,000 counts, file as published |
|---|---|---|---|---|
| Two rounds: France, president, 2022 | 1,099 of 1,100 (99.9 in 100) | 1,540 of 3,000 (51 in 100) | 37 in 100 | 16 (112 of 68,886) |
| Two rounds: Poland, president, 2025 | 929 of 929 (100 in 100) | 1,142 of 1,570 (73 in 100) | 60 in 100 | 12 (38 of 31,495) |
| Several contests: Poland, 2023 (Sejm, party lists) | 1,342 of 1,351 (99.3 in 100) | 1,770 of 3,000 (59 in 100) | 46 in 100 | 11 (311 of 277,476) |
| Several contests: Poland, 2023 (Senate, one seat a district) | 1,946 of 1,953 (99.6 in 100) | 2,199 of 3,000 (73 in 100) | 65 in 100 | 101 (1,369 of 135,909) |
| Party lists: Netherlands, lower house, 2023 | 598 of 600 (99.7 in 100) | 1,122 of 3,000 (37 in 100) | 20 in 100 | 20 (202 of 99,828) |
| Two votes: Germany, Bundestag, 2025 (first vote, for a candidate) | 1,896 of 1,929 (98.3 in 100) | 2,175 of 3,000 (72 in 100) | 63 in 100 | 8.4 (735 of 869,936) |
| Two votes: Germany, Bundestag, 2025 (second vote, for a party) | 1,712 of 1,787 (95.8 in 100) | 1,939 of 3,000 (65 in 100) | 56 in 100 | 4.7 (501 of 1,069,509) |

- **"Where a swap can be seen"** (the page says "where a swap would stand out clearly") means the two numbers are far enough apart, at a poll large enough, that the
  swap would sit 9 or more standard deviations out. Close to all of those come back marked. **"Over every count"**
  is the plainer figure: a swap planted anywhere, near-even counts included.
- **"Marked in the file as published"** is how long the list is. It says nothing about how many of those counts
  are wrong. Only the paper can.
- **The right pair.** Where a swap can be seen, the page both marked the planted count and named it "looks
  swapped" between 95 and 100 times in 100 (lowest: Germany's second vote, 94.7; Netherlands, 95.5).

## What the study measured: the fitted prediction alone

The study's own numbers, by its own way of counting (one mark for each swap found, at 6 standard deviations unless
it says otherwise). "Made-up files" are files redrawn with no errors in them: any mark there is ordinary scatter.

| Kind and file | Planted swaps caught, in 100, where a swap can be seen | Counts where a swap can be seen, in 100 | Marks in every 10,000, real file | Marks in every 10,000, made-up files |
|---|---|---|---|---|
| Two rounds, France 2022 | 98.6 | 37 | 12.5 | 0.0 |
| Two rounds, Poland 2025 | 99.3 | 60 | 11.8 | 0.0 |
| Several contests, Poland 2023, Sejm | 91.6 | 47 | 7.4 | 2.2 |
| Several contests, Poland 2023, Senate | 93.6 | 64 | 76.3 | 5.0 |
| Several contests, Poland 2023, Sejm, at 9 standard deviations | 93.7 | 36 | 0.8 | 0.4 |
| Several contests, Poland 2023, Senate, at 9 standard deviations | 95.8 | 56 | 26.1 | 0.7 |
| Party lists, Netherlands 2023 | 89.75 | 19 | 6.3 | 0.2 |
| Two votes, Germany 2025, first vote | 91.6 | 63 | 5.3 | 0.2 |
| Two votes, Germany 2025, second vote | 82.8 | 57 | 2.4 | 0.4 |

The plain mean alone, same counting: France 97.6 caught in 100, 24 in 100 testable, 9.2 marks in every 10,000.
Poland 2025: 99.4, 55, 8.3. Poland 2023: 94.2 (Sejm) and 96.4 (Senate) caught, with 7.7 and 12.3 marks in every
10,000 on made-up files. Germany: 96.9 and 95.3 caught, 1.9 on made-up files.

**Both predictions together have not been run on made-up files.** Going by the lines above, expect some of the
page's marks on several contests and on two votes to be ordinary scatter: somewhere from 2 to 12 in every 10,000
counts.

## What a mark means, kind by kind

### Two rounds

The run-off count at each poll is predicted from the same poll's first round.

- **A mark points at the poll, not at the round.** When the swap was planted in the first round instead, the
  run-off count was marked 84 times in 100 in France and 94 in Poland. Check both rounds on paper.
- **Real cases (Poland 2025).** The prosecutors opened the ballots of 252 commissions. By their numbers, 17 were
  swaps, 51 had part of one candidate's ballots counted for the other, and 185 were clean or nearly so. Of the 17
  swaps, 16 were matched to the file, and 12 of those were at commissions where a swap can be seen. The fitted
  prediction marked **12 of those 12**, and named 11 as swaps. It also marked 2 of the other 4. The 2 it
  missed were 439/490 and 637/612: too close to even for a swap to show.
- **Of the commissions the fitted prediction marked, inspectors had opened 31. 30 of the 31 had something wrong**
  (14 swaps, 16 with part of the ballots moved). It marked 37 commissions in all, so 6 were never inspected.
- **The courts' list.** 15 of my 19 press-table cases are also in the prosecutors' table, and none disagrees with
  it. The published file still holds the numbers as the commissions reported them.
- One group of French bureaux (167 to 397 ballots, the smaller side under 31 in 100) sits a little further from
  its predictions than the measured standard deviation allows for: 1.254 times, where 1 is exact.

### Several contests at one poll

Each contest at a Polish commission is predicted from the other contests there.

- **A mark points at the count, and the list is long.** The Senate has one seat a district. A local candidate
  who did well for honest reasons is marked too, because the Sejm vote cannot predict that.
- **A swap in one contest can mark another.** Where a swap planted in the Sejm vote could be seen, 30 times in
  100 the same poll had a mark in another contest as well. For the Senate it was 14 in 100.
- The study also used the share of voters who took a referendum ballot as an input. The page does not.
- With the Sejm and Senate added as inputs, the referendum questions gave 62 marks in every 10,000 in the study,
  against 45 with the questions alone. The other contests did not help the part the tool already covered.

### Party lists

How two parties split at a station is predicted from the other parties at the same station.

- **Only about one count in five can be tested.** The other parties' voters say little about how two parties
  split, so a swap shows only where the two numbers are far apart at a large station.
- **A swap between two parties moves the other pairs those parties are in.** The page marks those too, and says
  which swap would put them back in line.
- A different idea did better in the study: adding the same pair's split in the rest of the municipality gave
  96.2 caught in 100, 23 in 100 testable and 2.0 marks in every 10,000. It compares a station with its neighbours,
  not with itself. It was tried on one election and is not in the page.

### Two votes on one ballot

A pair of parties in one vote is predicted from the same pair in the other vote.

- **The check can mark the wrong one of the two votes.** With only two columns, a swap in one makes both look
  out of line. Where a swap planted in the first vote could be seen,
  the second vote at that poll was marked as well 8 times in 100. Planted in the second vote, the first was marked
  15 times in 100. Check both votes on paper.
- In the study's counting, where only the count the check blamed was marked, 82.8 in 100 swaps planted in the
  second vote were caught. The page marks every count that sits 6 or more standard deviations out, on either
  prediction, which is why its figure above is higher.

## What is not measured

- **Other elections.** One or two for each kind.
- **Made-up files with both predictions** (above).
- **The offices' own export files.** The page has read one national file of each kind, written out first as one
  wide table, and marked the same counts as the check run in Node ([Limits](../docs/LIMITS.md) has the table). It has not read the
  files as the offices publish them.
- **The same picks.** The page and the study pick their planted swaps with different random numbers, so planted
  rates are not the same swaps counted twice. On the files as published, the page's fitted prediction, counted the study's
  way, gives the same number of marks as the study on France 2022 (86), Poland 2025 (37), Netherlands 2023 (63)
  and Germany 2025 (452 and 233). On Poland 2023 the page gives 181 marks on the Sejm against the study's 205. The whole
  difference is the take-up input the page does not have: the study's own code, run without it, gives 181. `tests/test_kinds_port.py` holds the two to the same marks, count for count, on made-up files.

## Where the run departed from the plan

1. **Two-way contests are always tested.** My first run applied the "5% or more" rule to referendum questions and
   dropped most of them, because Yes was under 5%. That run was thrown away before anything was read from it
   except the count of rows.
2. **Party lists at 8**: the plan's ladder of thresholds was run (89.0 caught in 100 at 7, 90.8 at 8, 88.3 at 9, 86.9 at 10). The differences are within chance on a few hundred plants.
3. **Made-up files** redraw each count on its own, with the inputs left as published. Their marks are counted
   pair by pair, without grouping, so they are if anything overstated.
4. **Poland 2025** has no mainland, overseas and abroad. Curves were fitted by type of commission instead.
5. **"The usual total"** is checked on the whole contest's valid votes against the other contest's, not on the
   pair.
6. **Limit 2** (only the two largest options) was read off the main runs, not run apart. It changed no number much.
7. **Three commissions were not matched to the file:** Mysiadło 1, Warszawa 113 and Tarnów 10.

## To download by hand

Nothing. All twelve files came by ordinary request.

## Running it again

```
sh download.sh <data folder>
python -I study.py fr2022 <data folder>
python -I study.py pl2025 <data folder>
python -I cases.py <data folder> known_cases_pl2025.csv out/pl2025_cases.json
python -I study.py nl2023 <data folder>            # add --far=8 for another threshold
python -I study.py pl2023 <data folder> <referendum csv> --far=9
python -I study.py de2025 <data folder>            # about 40 minutes
python -I summarize.py out/*.json
```

Seeds are fixed (plants 1 to 10, made-up files 101 to 120). Results are in `out/`; per-count tables are written
beside the downloads, outside the repository.
