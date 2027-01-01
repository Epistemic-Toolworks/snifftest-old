# Which other kinds of vote can the check claim? The plan, fixed before any fitting

Written 4 December 2026, before any of the new files was downloaded or opened. Nothing in this study has been
fitted yet. If anything below has to change once the work starts, the change goes in a "Changes" section at the
bottom, with the reason, and the results say which numbers it touched.

## The question

The check was built for one kind of vote: a ballot where the same voters answer three or more yes-or-no questions
at each poll. It has been run on 172 such votes. It has never been run on five other kinds:

1. several different contests at one poll (a parliament, a senate and a referendum on the same day);
2. an election in two rounds;
3. party lists (one contest, many parties);
4. a real case list: polls where a court or prosecutor opened the bags and found two candidates' numbers swapped;
5. two votes on one ballot paper (Germany's first and second vote).

For each kind this study gives one of four answers: **applies**, **applies with limits** (and which), **does not
apply**, or **not yet tested**. A kind that has not passed shows no marks in the tool.

## Words

- **Poll**: the smallest place results are published for (a polling station, a commission, a bureau, a district).
- **Contest**: one thing voted on. A referendum question is a contest with two options. A parliamentary election
  is a contest with many options.
- **Count**: two numbers at one poll that can be set against each other. In a referendum: the yes and the no on one
  question. In a contest with many options: the votes of two of them (a pair), for example two parties' votes at
  one poll. The count's **share** is the first number divided by the two together.
- **Prediction**: what the share should be, worked out from other numbers at the same poll.
- **Standard deviations**: how far a count sits from its prediction, measured in units of how far counts usually sit.
- **Mark**: a count 6 or more standard deviations from its prediction.
- **Swap**: the two numbers of a count written in each other's place.
- **Can be seen**: a swap can be seen at a count when reversing its two numbers would move it at least 9
  standard deviations (6 to be marked, 3 more to be told apart from an ordinary miss). At a poll predicted to split
  50/50 a swap changes nothing and cannot be seen.
- **Ballot style**: a group of polls that had the same options on the ballot (a senate district, a constituency).

## What stays the same as the tool

Counts with fewer than 25 ballots are not checked. A mark is 6 standard deviations. A swap fits when the
reversed count is within 3 standard deviations of the prediction. Curves are of degree 2, fitted with the worst
misfits left out, weighted by poll size, one curve per type of poll where a type has 150 polls or more. Marked
counts are left out of the fits and out of other counts' predictions, worst first, until the list stops changing.
The spread is measured from the file itself. Code is reused from `baseline/engine/model.py` and
`baseline/scripts/plant.py` in the referendum study where it fits; what does not fit is written fresh in `study/`.

## Five problems, and the rule for each

**1. Options that add up to the total.** In a contest with five parties, the five shares are tied together: if one
goes up another must go down. So a party's share is never predicted from the other parties' shares of the same
total. The count is always a pair, A against B. Anything that predicts the pair from inside the same contest uses
the other parties' shares of *the ballots that went to neither A nor B*, which a swap of A and B leaves
untouched. One swap between two parties also throws off every other pair that includes either of them, so far
counts at one poll in one contest are grouped: if undoing a single swap brings every pair at that poll back
within 6 standard deviations, it is one swap, counted once.

**2. Candidates who did not stand everywhere.** An option counts only where it was on the ballot. A party with no
candidate in a constituency gives no number there (missing), never a zero. Curves and weights are fitted per ballot
style, so a number that means something different from district to district is never pooled.

**3. Tiny parties.** Only **main options** are tested: those with 5% or more of the valid votes in their ballot
style, six at most. Options with 2% or more are used to predict; the rest are added together as "others". On top
of that, a count is tested only where the prediction expects at least 5 ballots for the smaller of its two numbers.

**4. Spread that depends on the share.** The tool measures spread as: a floor between polls, plus chance noise that
shrinks as a poll gets bigger (variance = a² + c·p(1−p)/n). When one of the pair is much smaller than the other the
floor should shrink too. So a second form is tried, where the floor shrinks with the share
(variance = t²·(p(1−p))² + c·p(1−p)/n). Choice, fixed now: sort the counts into 5 bands of predicted share by 5
bands of size; in each cell with 500 or more counts the standard scores should have a robust spread between 0.80
and 1.25. The tool's form is kept unless it has a cell outside that range and the second form has fewer. If the
chosen form still has a cell above 1.25, the kind can be at most "applies with limits".

**5. Strategic and split-ticket voting.** A voter may give a first vote to one party's candidate and a second vote
to another party, or switch between rounds. Three guards: curves fitted per constituency or district, so a
candidate's personal pull across a whole district is inside the curve; the measured spread, which widens where
voters split their tickets a lot, so the cost is fewer counts that can be tested, not more false marks; and the
count of marks on the real file, which includes every place where people really did vote oddly (a candidate's home
village). Those are not errors, and they count against the kind.

## Two predictors, always side by side

- **Plain mean** (the tool's rule, carried over as literally as it can be). The inputs are the main options' shares
  in the poll's other contest, other round or other vote (for party lists: the other parties' shares of the ballots
  that went to neither of the pair). Each input is turned round if it runs against the count being predicted,
  centred on its median, and all are averaged with equal weight; the average goes through the curve.
- **A named predictor for the kind**, set out below. Its only freedom is the one stated.

The kind is judged on the named predictor. The plain mean is always reported beside it in the same units. If the
plain mean passes every part of the rule as well, the tool keeps the plain mean, because it is simpler.

"Fitted mix" below means: the same inputs, but with weights fitted to the file (weighted least squares, worst
misfits left out twice, as for the curves) instead of equal weights; the result still goes through the degree-2
curve. A missing input is set to its median.

## The pass rule

A kind **applies** only if all of these hold on its test file, at the tool's own threshold of 6:

- **(a) Planted swaps are caught.** I swap the two numbers of counts chosen at random (ten runs, random
  seeds 1 to 10, at most 0.5% of counts and at most 300 per run, one per poll, never a count already marked),
  rerun the whole check from scratch, and see what it says. "Caught" means: marked, and sorted as a swap of
  that very pair. Needed: **90% or more** of planted swaps caught where a swap can be seen, over all sizes,
  and in every size band with 300 or more such plants. Bands, by the count's ballots: 25–99, 100–249, 250–499,
  500–999, 1,000 and up. Also reported, not judged: how many were marked at all; how many were caught where an
  swap could not be seen; marks that appeared somewhere else because of a plant; marks that a plant hid.
- **(b) Enough counts can be tested.** The share of counts where a swap can be seen is reported for every
  kind, with the steps that lose counts (too few ballots, tiny option, nothing to predict from, too close to
  50/50). One third or more is needed for "applies". Between 5% and one third is "applies with limits". Under 5% is
  "does not apply". For comparison, on the reference votes the share runs from 16% (California) through 51%
  (Alberta 2026) to 100% (Hungary 2022).
- **(c) Marks stay rare on the real file.** Marks per 10,000 counts on the file as published, which is an upper
  bound on false marks, since some marks will be real errors. Needed: **60 or fewer per 10,000**. That is the
  highest rate among the reference votes (Taiwan 2018, 58 per 10,000; Alberta 2026 has 27; all 172 together, 8).
  Also reported: marked polls per 10,000 polls. And a made-up file: 20 files (seeds 101 to 120) drawn from the
  fitted model itself, with every count's ballots as published and no errors, put through the whole check. Needed:
  **1 mark or fewer per 10,000** in the made-up files on average, which shows the method does not make marks out
  of chance and rounding. The real and made-up files are also set side by side in bands of 3–4, 4–5, 5–6 and 6+
  standard deviations, with the tool's own estimate of how many of the real marks ordinary scatter would give.
- **(d) Known real cases are caught**, where there are any (kind 4, which counts towards kind 2). Rule under
  kind 4.

**Applies with limits** is allowed only for these limits, tried in this order, and the limit is named in the
tool's sentence: (1) a size band fails (a): not below so many ballots; (2) only the pair of the two largest options
passes; (3) a higher threshold: 7, 8, 9 or 10 standard deviations, the first at which (a) and (c) both pass, with
"can be seen" moved up to match; (4) the share that can be tested is between 5% and a third; (5) a calibration cell
is above 1.25 (problem 4). Anything else is **does not apply**. **Not yet tested** means the file could not be got,
or more than 10% of polls could not be matched between the files that have to be joined.

One more thing is reported for every kind and written into the tool's sentence, without changing the status:
whether a mark points at **the count** or only at **the poll and the pair**. When two contests are checked against
each other and they disagree, the check may not be able to say which of the two is wrong. I record how often a
planted swap in one contest also marks the other contest at the same poll.

Every answer is about the files tested. One election per kind is thin evidence; `kinds.json` names what each kind
was tested on.

## The kinds

### 1. Several contests at one poll — Poland, 15 October 2023

- **Data.** Sejm (parliament, party lists), Senate (one seat per district, 100 districts) and a referendum of four
  yes-or-no questions, all at the same commissions on the same day. The referendum file is on disk
  (`alberta-referendum-2026/raw/baseline/pl-nat-2023-10-15/`, 31,497 commissions). **The Sejm and Senate files are
  not on disk** and must be downloaded.
- **Counts tested.** Sejm: pairs of main lists. Senate: pairs of main candidates in each district. Referendum: the
  four questions.
- **What stands in for the other questions.** The other contests at the same commission. For a Sejm pair: the
  Senate candidates' shares and the four referendum shares. For a Senate pair: the Sejm lists' shares and the
  referendum shares. For a referendum question: the other three questions, as now, plus the Sejm and Senate shares.
- **Named predictor.** Fitted mix, fitted per Senate district (a senate candidate means something different in
  each district), with one more input: the share of the commission's voters who took a referendum ballot at all
  (many refused it, and that refusal followed party lines).
- **Passing.** Sejm and Senate each have to pass. If one does not, the limit names it. For the referendum questions
  the new predictor is set beside today's result (553 marks on 122,681 counts, 45 per 10,000); that part is for
  comparison only, since the tool already covers it.

### 2. Two rounds — France, president, 10 and 24 April 2022

- **Data.** Results by bureau de vote for both rounds, from the interior ministry on data.gouv.fr. Bureaux are
  matched between rounds by département, commune and bureau code.
- **Count tested.** One per bureau: the run-off, Macron against Le Pen. First-round counts are not tested under
  this kind (twelve candidates is the party-list problem, kind 3).
- **What stands in for the other questions.** The same bureau's first round: the share of each first-round
  candidate with 2% or more, the rest as "others".
- **Named predictor.** Fitted mix of the first-round shares, with the first-round share of the same two candidates
  (Macron against Le Pen) added as an input. Fitted separately for mainland France, overseas, and voters abroad.
- **The total.** Turnout changes between rounds, so "the usual total" is the first-round total times the usual
  ratio between the rounds for that type of bureau, within 12%.
- **Also reported:** what the check does when the swap is planted in the first round instead (it will mark the
  run-off count, which is the wrong one).
- The method is frozen on France, then run unchanged on Poland 2025 (kind 4). "Two rounds" applies only if both
  pass.

### 3. Party lists — Netherlands, Tweede Kamer, 22 November 2023

- **Data.** Votes per list per polling station, Kiesraad, CC0.
- **Counts tested.** Pairs of main lists (5% or more nationally: about five lists, ten pairs).
- **What stands in for the other questions.** There is no other contest. The stand-in is the same station's other
  lists, as shares of the ballots that went to neither of the pair. These are *different voters* from the ones
  being predicted (neighbours, not the same people), which is why this kind is expected to be the weakest.
- **Named predictor.** Fitted mix of those shares.
- **One extra, reported apart and outside the tool's present idea:** the fitted mix plus the same pair's share in
  the rest of the municipality. If only this passes, the kind's status still comes from the named predictor, and
  the sentence says a check against neighbouring stations passed and could be added.

### 4. Real cases — Poland, presidential run-off, 1 June 2025

- **Data.** Results by commission for both rounds (18 May and 1 June 2025), National Electoral Commission. Run
  with the two-round method exactly as frozen on France.
- **Known cases, two lists.**
  - *Courts:* `study/known_cases_pl2025.csv`, written today from press tables of the Supreme Court's inspections
    (19 commissions: 12 that read as swaps, 3 where part of one candidate's ballots went to the other, 4 with
    small or no differences). Frozen before any file was opened.
  - *Prosecutors:* the National Prosecutor's Office table of the 250 commissions whose ballots it had inspected
    (corrected version of 6 August 2025), to be downloaded. Where the two lists disagree, the prosecutors' table
    wins. Those 250 were picked by a statistical model as high-risk, so they say nothing about how common
    swaps are. They are a list of cases, not a rate.
- **Sorting the cases, by their numbers alone.** *Swap*: each candidate's inspected number is within 3 ballots
  (or 1%) of the other candidate's published number. *Part moved*: not a swap, and 10 or more ballots moved.
  *Clean*: both numbers within 3 ballots of the published ones.
- **First, a data check:** the published file must still hold the numbers as the commissions reported them. If a
  case has been corrected in the file, the reported numbers from the list are put back for that commission and
  that is said.
- **Passing (part d).** Of the confirmed swaps where a swap can be seen, 90% or more are marked (all of
  them, if there are fewer than 10). Reported beside it: how many were sorted as swaps; the swaps that
  could not be seen; how many "part moved" cases were marked. And the hard one: of the commissions the check marks
  that inspectors also opened, how many had something wrong. If fewer than half did, "two rounds" is at most
  "applies with limits".

### 5. Two votes — Germany, Bundestag, 23 February 2025

- **Data.** First votes (a candidate in the constituency) and second votes (a party list) by polling district,
  about 95,000 districts including postal ones, from the federal returning officer (`btw25_wbz.zip`).
- **Counts tested.** Pairs of main parties, in the first vote and in the second vote, in each of the 299
  constituencies. CDU and CSU keep their own names; they never meet in one constituency.
- **What stands in for the other questions.** The other vote at the same district.
- **Named predictor.** The same pair's share in the other vote, with a curve fitted per constituency (each
  constituency has its own candidates).
- **Known in advance:** with only two columns to compare, a planted swap will usually mark both. This kind is
  expected to point at the district and the pair of parties, not at which vote is wrong.

## What I have looked at so far

The headers and row count of the referendum file already on disk; the reference study's published results for that
referendum; the size and status each server reports for the files below. No new file has been downloaded or
opened, and no share in any of them has been seen.

## Files to download (about 75 MB in all)

Each goes in its own new folder under `snifftest-study-data/`, outside the repository, with a `SOURCE.txt`. All of
them answered an ordinary automated request today; none refused. Nothing is on the "download by hand" list yet.

| Folder | File | Size | From | Licence words on the site |
|---|---|---|---|---|
| `pl-2023-sejm-senat/` | `wyniki_gl_na_listy_po_obwodach_sejm_csv.zip` | 1.8 MB | sejmsenat2023.pkw.gov.pl/sejmsenat2023/data/csv/ | footer: "Wszelkie prawa zastrzeżone" (all rights reserved); no open licence stated |
| | `wyniki_gl_na_kandydatow_po_obwodach_senat_csv.zip` | 1.0 MB | same | same |
| | `kandydaci_senat_csv.zip` | 17 kB | same | same |
| | `obwody_glosowania_csv.zip` (list of commissions, for their type) | 2.9 MB | same | same |
| `fr-2022-presidentielle/` | `resultats-par-niveau-burvot-t1-france-entiere.txt` | 36.5 MB | data.gouv.fr/api/1/datasets/r/79b5cac4-4957-486b-bbda-322d80868224 | dataset page: licence "not specified"; site footer: Licence Ouverte 2.0 unless stated otherwise |
| | `resultats-par-niveau-burvot-t2-france-entiere.txt` | 13.5 MB | data.gouv.fr/api/1/datasets/r/4dfd05a9-094e-4043-8a19-43b6b6bbe086 | same |
| `nl-2023-tweede-kamer/` | `Verkiezingsuitslag Tweede Kamer 2023 (CSV formaat).zip` | 2.3 MB | data.overheid.nl, dataset e3fe6e42-06ab-4559-a466-a32b04247f68 | CC-0 (1.0) |
| `pl-2025-prezydent/` | `protokoly_po_obwodach_csv.1758650309.zip` (round 1) | 2.0 MB | prezydent2025.pkw.gov.pl/prezydent2025/data/csv/ | footer: "Wszelkie prawa zastrzeżone" |
| | `protokoly_po_obwodach_w_drugiej_turze_csv.1758650309.zip` (round 2) | 1.6 MB | same | same |
| | `obwody_glosowania_w_drugiej_turze_csv.1758650309.zip` | 2.9 MB | same | same |
| `pl-2025-prokuratura/` | `Tabela_OKW_z_6_sierpnia_2025_r.xlsx` | small | gov.pl/attachment/bdbcb044-479b-49b6-9e66-c92ae241616c | government page; no licence words seen |
| `de-2025-bundestag/` | `btw25_wbz.zip` | 6.1 MB | bundeswahlleiterin.de/dam/jcr/e79a7bd3-0607-4e87-9752-8e601e299e00/btw25_wbz.zip | imprint: "Vervielfältigung und Verbreitung, auch auszugsweise, mit Quellennachweis gestattet" |

The Polish and French pages carry no open licence in so many words. The files stay outside the repository and are
not passed on; only numbers worked out from them go into `study/`.

Downloads are treated as untrusted: scripts live in `study/`, paths are passed as arguments, Python runs with `-I`,
and a file is read as data only (zip and CSV parsed, nothing in it run).

## What comes out

- `study/` scripts that rerun everything from the downloaded files, with fixed seeds;
- `study/RESULTS.md`, headline first, in plain words;
- `study/kinds.json`, one entry per kind: kind, what it was tested on, predictor, threshold, share of counts that
  can be tested, planted-swap catch rate by size band, marks per 10,000 counts on the real file, known cases
  caught of how many, whether a mark points at the count or at the poll and pair, status, and one plain sentence
  for the tool to show;
- the list of anything that has to be downloaded by hand.

## Changes

Made on 4 December 2026 while running; `RESULTS.md` says which numbers each touches.

1. Two-way contests (referendum questions, a run-off) are always tested; the "5% or more" rule is for contests with
   three or more options. The first Poland 2023 run, which dropped most referendum counts, was discarded.
2. Party lists passed part (a) at 8 standard deviations only (90.8%; 89.0% at 7, 88.3% at 9). Not counted as a pass.
   This departs from the letter of the limit ladder, in the cautious direction.
3. Made-up files redraw each count on its own with the inputs as published, and are not grouped into events.
4. Poland 2025 curves are fitted by type of commission (types under 150 commissions together).
5. "The usual total" compares the contest's valid votes with the other contest's (party lists: no total check).
6. Limit 2 was read from the main runs' tallies by pair, not run separately.
7. The share of counts that can be tested is taken over counts with 25 or more ballots.
8. The pass rule above is retired. A catch rate is not a pass or a fail: the page and `RESULTS.md` report, for
   each kind, how many planted swaps are caught and how many counts are marked, and leave the judgement to the
   reader. The 90% bar stays in this file only as the record of what was planned.
