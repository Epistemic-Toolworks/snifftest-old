---
title: SNIFFTEST
audience: Anyone deciding whether to use SNIFFTEST
summary: What SNIFFTEST is, how to run it in three steps, what kinds of vote it works on, its limits in five lines, and where everything else is written down.
order: 1
---

# SNIFFTEST

**S**tatistical **N**otice of **I**nconsistent **F**igures **F**rom **T**allies: **E**xchanges, **S**lips, **T**ypos. A swap is a swap: two numbers in each other's place.

This document is for anyone deciding whether to use SNIFFTEST. It says what it is, how to run it, what it works on and where the rest is written down.

SNIFFTEST is a sniff test for election results. Take 30 seconds before you report official results: drop the results file on one web page, and the page marks counts that look swapped or mistyped, so someone can check them against paper.

It is a quick way to see what to check, in pictures. It is not part of an office's system for managing results, and it does not stand in for the office's own tracking. It keeps no record.

A mark means "check this against paper". It does not mean the count is wrong: only the paper record can show that. Nothing marked does not mean the file is right. It is not an audit, a recount or a certification of the results.

![The page with the practice file open: the bar across the top, the line that says what was read, and the headline with the number of polls to check](docs/pictures/report.png)

## Use it in three steps

1. Put `snifftest.html` in a folder on the computer and double-click it. It opens in your browser. Nothing is installed.
2. Drop your results file on the page: one CSV, laid out as [docs/INPUT.md](docs/INPUT.md) says. Add the map file too, if you have one. To try it first, press **Try the practice file**: a made-up vote with 7 planted mistakes (swaps, a wrong digit, a repeated pair of numbers).
3. Look at the page. Then press **Print report** or **Download CSV**.

The page sends nothing to any other computer. It works offline and saves only what you ask it to save.

Everything is on one page: a summary, pictures, a map, and a card for each marked poll. The [quick start](docs/QUICK_START.md) says how to read each part.

## What it works on

| Kind of vote | What the page does | Tried on |
|---|---|---|
| Several questions with the same two answers, such as a referendum. At least 2 questions, and 100 polls with 25 or more ballots on 3 or more of them (on both, where there are two). | Checks it. Each count is compared with what the same poll's other questions point to. | 116 published votes |
| Two rounds: a first round and a run-off | Checks it, with limits, and shows the rates measured. | 2 elections |
| Several contests at one poll | The same. | 1 election |
| Party lists: one contest, many parties | The same. | 1 election |
| Two votes on one ballot: a candidate vote and a party vote | The same. | 1 election |
| Contests between two named candidates or parties, and nothing else | Marks nothing, and says so. Not tested. | |
| Any other results file | Marks nothing, and says why in one line. It still lists problems in the file itself: polls that appear twice, missing numbers, numbers that do not add up. | |

Where the file does not name the answers at all, the page asks what kind of vote it is and goes by what you say.

For the four other kinds the page gives rates, not verdicts. Swaps were planted at random in published results and the check was run on them. Where a swap would stand out clearly, 95.8 to 100 planted swaps in 100 came back marked. Over every count, 37 to 73 planted swaps in 100 did. One or two elections for each kind is thin evidence: [Limits](docs/LIMITS.md#measured-rates-for-the-four-other-kinds-of-vote) has the table for each file and every caveat.

## Limits in five lines

1. A mark is a place to look, not a finding. Only paper shows whether a count is wrong.
2. The check cannot see a mistake that leaves a count close to what was expected, a swap of two numbers that are nearly equal, or anything that moved all of a poll's results alike.
3. A count with fewer than 25 ballots is not checked.
4. The four other kinds of vote were each tried on one or two elections.
5. This is version 0.10.0. A script runs it in Chromium, Firefox and WebKit on a Mac, and in Edge and those three on Windows. The last Windows run was before the page was rebuilt as one page. It has never been run on a locked-down office computer, with a screen reader, or by an election office on live results.

Also:

- It is not certified, approved or endorsed by any electoral authority. The office that uses it decides what to do with what it shows, and the official record stays the paper.
- The page is in English only.
- It comes with no warranty and no promise of support. See `LICENSE`.

Read [Limits](docs/LIMITS.md) before relying on it.

## The two pages

| File | What it has |
|---|---|
| `snifftest.html` | Everything, with the map. It carries one small piece of code written by someone else, copied into the file, which the 3D map uses. Nothing is loaded from the internet. |
| `snifftest-core.html` | Everything but the map. No code written by anyone else. Smaller, for an office that wants less to review. |

Both are single files built from the sources in `app/`. `SHA256SUMS.txt` holds the fingerprint of each: a long code worked out from the file (its SHA-256), which comes out different if the file is changed in any way. [For IT](docs/FOR_IT.md#check-a-copy) shows how to check it.

## The documents

| Document | For | Answers |
|---|---|---|
| [Quick start](docs/QUICK_START.md) | Anyone using the page for the first time | How do I run a sniff test on a results file? |
| [Your files](docs/FILES.md) | Whoever prepares the results file | What must a results file look like? What does the page save? |
| [Preparing your map](docs/PREPARING_YOUR_MAP.md) | Whoever has the boundary file | How do I get a map to match the results, and how do I read it? |
| [Limits](docs/LIMITS.md) | Anyone relying on a mark | What does a mark mean? What can the check not see? What rates were measured? |
| [For IT](docs/FOR_IT.md) | IT and security staff | Is this copy genuine? What can it reach and write? How is it rebuilt? |
| [Security](SECURITY.md) | Security staff | How is the page locked down? How do I report a problem? |
| [Real results to try](docs/REAL_FILES.md) | Anyone testing with published results | Where can real results be downloaded? |
| [Study results](study/RESULTS.md) | Reviewers of the method | What did the study of other kinds of vote measure? |
| [Outside code](vendor/README.md) | IT and security staff | What code in the page was written by someone else? |

For programs and language models:

| File | What it holds |
|---|---|
| `llms.txt` | A short map of the documents and the data files |
| `docs/index.json` | One entry for each document: path, title, audience, summary, and the questions it answers |
| `app/kinds.json` | The kinds of vote, what a mark means for each, and the measured rates |
| `app/reference.json` | Marked counts in every 10,000 for each of the 116 published votes |
| `SHA256SUMS.txt` | The fingerprint of each built page |
| `app/version.json`, `app/words.js` | The version and build date; every word the page shows |

Every document except the study plan (`study/PROTOCOL.md`), which is left as it was written, starts with the same four fields: title, audience, summary and order.

## For programmers

The pages are built by one script. Building needs only Python 3:

```
python3 build.py
```

The same sources always give the same bytes. The tests also need numpy and pandas (`pip install -r requirements.txt`). To run them:

```
python3 -m unittest discover tests
node --test --test-reporter=tap tests/node/*.test.js
node tests/browser.mjs chromium firefox webkit
```

The first command runs the other two as well, where Node and Playwright are installed (`npm install`, then `npx playwright install`). The third opens the built page in real browsers and works it as a user would. It takes a few minutes: name one browser to run only that one, or set `SNIFFTEST_SKIP_BROWSERS=1` to leave it out of the first command.

The tests check that:

- every planted mistake in the made-up vote is found and nothing else is marked;
- both pages match their sources and hold nothing the tests know of that reaches outside;
- the documents name things that exist, call each button and part of the page by the words the page shows, and are all listed in `docs/index.json`.

`tools/pictures.mjs` takes the pictures in `docs/pictures/` again from the built page, with the made-up vote and the made-up map.

Every word the page shows is in `app/words.js`, so an office can change the wording, or translate it, and rebuild. A rebuilt page has its own fingerprint and its own build code.

`check.py` and `lint_results.py` are an older command-line version of the same check, for scripts and large batches. It needs numpy and pandas (`requirements.txt`). The tests hold the page's check and this one to the same marks. `examples/example_results_report.html` and `examples/example_results_marked.csv` are what it writes for the made-up vote.

`.scratch/` is a working folder. It is not part of the repository and is never shipped.

## Licence

Open source under the MIT licence: anyone may use, change and share it, as long as the copyright notice stays with it. See `LICENSE`.

Copyright © 2026 Curtis Forbes.
