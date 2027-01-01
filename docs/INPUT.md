---
title: The results file
audience: Whoever prepares the results file, or writes a bridge that makes one
summary: The one kind of file SNIFFTEST reads: a CSV with one row for each answer at each poll, its columns, its rules, and what the page says when a file breaks one.
order: 3
---

# The results file

This document is for whoever prepares the results file, or writes a bridge that makes one. It answers: what file does SNIFFTEST read, and why was mine turned away?

SNIFFTEST reads one kind of file: the CSV described here. It reads nothing else.

An office's own export, in any other layout, is first turned into this file by a **bridge**: a small program written for that one layout. The bridges for the files the study read are in [`bridges/`](../bridges/README.md).

## One row for each answer at each poll

```text
poll,contest,answer,votes
0001,Question 1,Yes,143
0001,Question 1,No,406
0001,Question 2,Yes,112
0001,Question 2,No,433
0002,Question 1,Yes,92
0002,Question 1,No,214
```

An answer is a candidate, a party, or Yes or No. A contest is a question, a race or a party vote.

## The columns

The first row names the columns, in any order. Names are matched without regard to capitals or spaces at either end.

Four columns are needed:

| Column | What it holds |
|---|---|
| `poll` | The poll's number or code. The same text on every row of that poll. |
| `contest` | The contest's name. |
| `answer` | The candidate, party or answer. |
| `votes` | Votes for that answer at that poll: a whole number, 0 or more. Blank means the answer was not on the ballot at that poll. |

The rest can be left out:

| Column | What it holds | Same on every row of |
|---|---|---|
| `poll_name` | The poll's name, shown on its card. | the poll |
| `type` | The kind of poll: election day, advance, mobile, special. Each kind with 150 or more polls gets its own line of best fit. | the poll |
| `place` | The building. Two polls at one place can be compared for counts entered against the wrong poll. | the poll |
| `area` | The poll's neighbourhood: a ward, a town, a district. A poll is compared with the other polls in its area. | the poll |
| `district` | A larger area the poll is in, such as an electoral district. Shown on the cards. A file of party lists or races is fitted district by district. | the poll |
| `ballot` | The area inside which every poll has the same names on the ballot, such as the constituency where a candidate stands. Needed when the names differ from place to place. | the poll |
| `registered` | People on the list of electors at the poll: a whole number. | the poll |
| `voters` | Ballots cast at the poll in this contest: a whole number. | the poll and contest |
| `valid` | Valid votes at the poll in this contest, as the office states them: a whole number. The page checks that the answers add up to it. | the poll and contest |
| `rejected` | Ballots rejected at the poll in this contest: a whole number. | the poll and contest |
| `lat`, `lon` | Where the poll is, in decimal degrees. | the poll |
| `kind` | The kind of vote, one word for the whole file (below). | the file |

### The kind of vote

| `kind` | What the file holds |
|---|---|
| `questions` | Questions with the same two answers, such as a referendum. |
| `lists` | One contest with three or more parties. |
| `races` | One contest for each district, with a few names in each (`ballot` says which names stand where). |
| `rounds` | A first round and a run-off at the same polls. |
| `two_votes` | Two contests at the same polls with the same party names: a candidate vote and a party vote. |
| `contests` | Two or more contests at the same polls, of any kind. |

Without a `kind` column the page works the kind out where it can, from the contests and answers, and asks where it cannot.

## Rules

| Rule | Detail |
|---|---|
| Encoding | UTF-8. A byte-order mark at the start is allowed. |
| Separator | A comma. A cell holding a comma or a quotation mark is put in quotation marks, with each quotation mark inside doubled. |
| Numbers | Digits only: no spaces, thousands separators, percentages or decimals. Decimal degrees in `lat` and `lon` use a full stop. |
| Blank | Not given. A blank `votes` means not on the ballot there; a `0` means on the ballot, no votes. |
| One row for each answer | Each poll, contest and answer once. A poll may leave out a contest or an answer: a left-out row is the same as a blank. |
| Polls still to report | Give a poll that has not reported its rows, with `votes` blank. A poll with no rows is not in the results at all. |
| Order | Polls in the file's order are polls in order on the ground: three low polls in a row are checked in this order. Contests and answers are taken in the order they first appear. |
| No totals | No rows for a district's total or the grand total. |
| Size | At least 100 polls with 25 or more ballots in a contest. At most 400 MB. |

## What the page turns away

The page reads the whole file before it checks anything. A file that breaks a rule is turned away with one sentence that names the problem, the column, and the first rows where it happens (up to five). Nothing is checked.

| The file | What the page says |
|---|---|
| Not a CSV (Excel, PDF, JSON, a zip) | It reads only this CSV; a bridge makes one. |
| A needed column missing | The missing columns, by name. |
| A column the page does not know | The column, by name. A misspelt `registerd` is turned away, not ignored. |
| Not UTF-8, or split by semicolons or tabs | Which, and how to save it. |
| A number that is not a whole number of 0 or more | The column, the rows and what is in them. |
| A poll, contest and answer given twice | The rows. |
| A per-poll column that differs between rows of one poll | The column, the poll and the rows. |
| More than one `kind`, or one the page does not know | The values found. |

## A made-up file

`examples/example_results.csv` is a made-up referendum of 600 polls and six questions in this layout, with mistakes planted in it (`examples/planted.csv` says where).
