---
title: Your files
audience: Whoever prepares the results file or keeps what the page saves
summary: Where the layout of a results file is set out, what the page saves, and how to check a fingerprint.
order: 4
---

# Your files

This document is for whoever prepares the results file or keeps what the page saves. It answers: what must a results file look like, and what does the page save?

A name in bold is something you will see on screen.

| You want to know | Go to |
|---|---|
| What the page can read | [The results file](#the-results-file) |
| Why the page asked what kind of vote this is | [When the file does not say the kind of vote](#when-the-file-does-not-say-the-kind-of-vote) |
| What the page saves, and what is in the CSV | [What the page saves](#what-the-page-saves) |
| How to prove which file a printed report came from | [The fingerprint](#the-fingerprint) |

## The results file

The page reads one kind of file: a CSV with one row for each answer at each poll. [The results file](INPUT.md) sets out its columns and rules. Any other file, or a CSV that breaks a rule, is turned away with one sentence that names what is wrong and the first rows where it is. Nothing is checked until the file is right.

An office's own export, in its own layout, is turned into this CSV by a bridge: a small program written for that one layout, outside the page.

The check needs at least 2 questions and at least 100 polls. [Limits](LIMITS.md#what-a-file-needs) has the exact rule.

### Check the reading

A wrong reading spoils everything after it. The line under the bar says how many polls and questions were read. Further down, **The file** shows each question's totals as bars, under **Totals as read**. Compare those totals with your own.

**How it was read**, beside the line under the bar, shows the columns and first rows as the file has them, and the same totals under **What each question adds up to**.

### When the file does not say the kind of vote

A file with a `kind` column says what kind of vote it is. Without one, the page works it out from the contests and answers where it can, and otherwise stops and asks, beside **This vote is**:

| Choice | What the page does |
|---|---|
| **questions with the same two answers (a referendum)** | Runs the check. |
| **contests between two candidates or parties** | Marks nothing, and says **Not checked**. The check has not been tested on these. Problems in the file itself are still listed. |
| A kind with more names: two rounds, several contests, party lists, two votes on one ballot | Runs the check for that kind. [Limits](LIMITS.md#the-four-other-kinds-of-vote) says what a mark means for each. |

Marks from the wrong choice should not be used.

## What the page saves

The page keeps nothing by itself. These are saved only when you ask, into your browser's download folder. Each takes its name from the results file. When several files were dropped together, the name is made from all of theirs.

| File | Saved by | What it is |
|---|---|---|
| `results_marked.csv` | **Download CSV**, in the bar | One row for each marked count. Opens in Excel. |
| `results_file_problems.csv` | **Download this list**, under **Problems in the file itself** | One row for each problem the page lists there: which poll and question, what the numbers add up to, and what the file states. |
| `results_map_match.csv` | **Save the match as a table**, on the map's matching screen | Each poll, whether it is on the map, and the area or areas it was tied to. Areas with no poll are listed too. |
| `results_map.png`, `results_map_3d.png` | **Save this picture**, on the map | The map as shown, flat or in 3D, with its key and the file's name. The other pictures have no such button: they are in the printed report. |
| Paper, or a PDF | **Print report**, in the bar | The summary, the pictures, the flat map and a card for each marked poll, through the browser's own print box. See [Quick start](QUICK_START.md#4-print-or-download). |

These hold results by poll. Keep them, share them and dispose of them as your office does the results themselves. How long they are kept, and whether they can be asked for under access-to-information law, is for your office to settle.

### The CSV

One row for every marked count, furthest from expected first. The button is off when nothing is marked.

| Columns | What they hold |
|---|---|
| **Card number** | The number on the poll's card, in the bar, on the pictures and in the printed report. It is the first column. |
| District, poll, poll name, question | Which count this is. |
| What it looks like | The kind of mark, such as **Looks swapped**. |
| The two answers, each with its number in the file and the number expected | The count itself. |
| Standard deviations from expected | How far the count sits from what was expected. A distance, not a chance. |
| **What to check** | One line, in numbers, such as the count if swapped. |
| **Marking line**, part results, results file, fingerprint, version | What the row was made from. |

A cell that begins with =, +, - or @, and is not simply a number, is written with an apostrophe in front, so that Excel shows it as text and does not run it as a formula.

Columns are split by commas.

## The fingerprint

The foot of the page, every printed sheet and every saved map picture carry the results file's name, the time it was read, the version of the page, and the first 12 characters of the file's fingerprint (its SHA-256). The whole fingerprint is in the CSV, and in the box that **About this page** opens.

To check that a file is the one a printed report was made from, on Windows:

```
certutil -hashfile results.csv SHA256
```

On a Mac or Linux:

```
shasum -a 256 results.csv
```

When several files were dropped together as parts of one set of results, the fingerprint is of the set and will not match any one of them.
