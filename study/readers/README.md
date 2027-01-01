# Readers: one published results file -> one table

A reader is `study/readers/<name>.py` with `def read(root, arg=None) -> dict`. `root` is the data folder
(`snifftest-study-data`, outside the repository); `arg` is optional (a file name, a date, a path).
A reader only reads. It scores nothing, corrects nothing and drops nothing but total rows.
Try one with `python -I study/readers/_try.py <name> <data root> [arg]`: it prints the table's shape and sums.

## What `read` returns

| key | what |
|---|---|
| `name` | short id used for output file names, e.g. `cz2025` |
| `tested_on` | one line: country, contest, date, unit |
| `kind` | `questions`, `rounds`, `lists`, `two_votes`, `races` or `mixed` (below) |
| `ids` | one unique string per poll |
| `muni` | per poll, the municipality (rule 3) |
| `grp` | per poll, the type of poll (rule 5) |
| `style` | per poll, the ballot style (rule 4) |
| `contests` | `{name: {"opts": [names], "V": numpy array polls x options, "ref": name or None}}` |
| `facts` | dict: rows in the file, rows dropped and why, anything odd |
| `place` | optional, `questions` only: per poll, the building it was counted in |

`V` holds the published whole numbers as floats; `NaN` where an option was not on the ballot at that poll.

## The rules (fixed before any unseen file is scored; the same for every file)

1. **A poll** is the lowest unit the file publishes. Rows that are totals or subtotals of other rows are dropped,
   and `facts` says how they were recognised and how many. Rows the publisher marks as void, not held or merged
   into another poll are dropped the same way. Every other row stays, special polls included (advance, mail,
   abroad, hospital): they are polls with their own type.
2. **Options** are the candidates, lists or answers a valid vote can go to. Blank, invalid, rejected, spoiled,
   declined and write-in totals are not options. Order: as the file (or the ballot) orders them.
3. **Municipality**: the smallest published area above the poll (commune, municipality, town, city district).
   If the file has no area between the poll and the electoral district, the electoral district. It is only used
   by the rows check, which reads contests with three or more options.
4. **Ballot style**: the area inside which the same options are on the ballot (the electoral district where
   candidates differ by district; `"all"` for one national ballot). A party with no candidate or list in a
   style has `NaN` there, not 0.
5. **Type of poll**: the file's own column for it, as published (ordinary, advance, mail, abroad, ...). No such
   column: `"all"`. For `rounds`, `lists` and `two_votes` a type must lie inside one ballot style: where there
   are several styles, the type is the style (as study.py does for Germany and Poland 2023), and a type with
   under 150 polls is written `"other types"` (study.py `types`).
6. **Kind of file**
   - `questions`: every contest is a two-answer question. Contests are named `Q1`, `Q2`, ... in the file's
     order; `opts` are the two answers, first-listed first. `ref`: whatever the reader gives is not used
     (see "The reference contest" below).
   - `rounds`: one office, two rounds, polls matched by id (unmatched polls dropped, counted in `facts`).
     Contests `round2` (the two finalists, `ref` `round1`) and `round1` (all candidates, `ref` None). The two
     finalists carry the same names in both.
   - `lists`: one contest with the same options (nearly) everywhere: party lists, or one national round with
     more than two candidates. `ref` None.
   - `two_votes`: two contests at the same polls with the same parties (two votes on one ballot). Each is the
     other's `ref`. The parties carry the same names in both.
   - `races`: one contest, one seat per district, candidates differ by district. One column per party label;
     candidates with no party, or sharing a label inside one district, are summed in `other candidates`.
     Style = district. `ref` None.
   - `mixed`: several contests of different kinds at the same polls. Questions are named `Q...`. `ref`:
     whatever the reader gives is not used (see "The reference contest" below).
7. Polls are never merged, split or re-keyed beyond what is needed to join two files on the publisher's own ids.
8. A reader must be able to say that its sums equal the publisher's own totals (or say why not) in `facts`.

## More on `mixed` and long ballots

A file with many contests on one ballot (a United States precinct file) is read as `mixed`, and only the contests
held at every poll in the file are taken (statewide offices and statewide measures). Options are the candidates
as named; a statewide measure is a `Q...` contest with its two answers. Style `"all"`. Where one precinct has
several rows by way of voting (election day, early, mail), the precinct is the poll and the rows are added, unless
the publisher counts those ballots at a separate place (a county-wide absentee or early-voting row is its own poll,
with its own type).

## Names

`<country or state>_<what>.py`, e.g. `cz.py`, `ca_fed.py`, `us_nc.py`. One reader may cover several votes of the
same layout; `arg` picks the vote (the data folder's name). `name` in the table is then that folder's name.

## The reference contest (set by `sweep.py`, not by the reader)

The total check sets a contest's ballot total against one other contest at the same poll.
- `rounds`: the run-off against the first round. `two_votes`: each vote against the other.
- `questions` and `mixed`: a question is set against the question with the most valid votes in the file; a contest
  for an office against the office contest with the most valid votes; the largest of its family against the second
  largest. A contest alone in its family is set against the largest contest of the other family.
- `lists` and `races` (one contest): nothing to set it against, so the total check does not read the file.
This was fixed on the Polish 2023 development file (Sejm, Senate and four questions): setting a question against
the Sejm total, which has far more ballots, marked a sheet counted twice 64 times in 100; against another
question, 100 in 100.
