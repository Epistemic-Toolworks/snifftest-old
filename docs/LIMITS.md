---
title: Limits
audience: Anyone relying on a mark, or deciding whether to
summary: What a mark means, what the check cannot see, the rates measured on each kind of vote, and what has and has not been tested, for version 0.10.0.
order: 6
---

# Limits

This document is for anyone relying on a mark, or deciding whether to. It answers: what does a mark mean, what can the check not see, and what rates were measured? It is for version 0.10.0.

SNIFFTEST is a sniff test: a quick look at what to check before results go out. It is not an audit, a recount or a certification of results, and it is not certified or endorsed by any electoral authority. The official record is the paper.

| You want to know | Go to |
|---|---|
| What a mark is, and what each kind of mark says | [What a mark means](#what-a-mark-means) |
| What can slip past | [What the check cannot see](#what-the-check-cannot-see) |
| Whether your file is big enough | [What a file needs](#what-a-file-needs) |
| What the page says about your own file | [What the page says about your file](#what-the-page-says-about-your-file) |
| Which kinds of vote are checked | [Kinds of vote](#kinds-of-vote) |
| What the "More checks" section checks, and its rates | [The other checks](#the-other-checks) |
| The rates for run-offs, several contests, party lists and two votes | [The four other kinds of vote](#the-four-other-kinds-of-vote) |
| What the numbers on the page are, and are not | [The yardsticks, and what they are not](#the-yardsticks-and-what-they-are-not) |
| What was tested, and what was not | [What has been tested](#what-has-been-tested), [What has not been tested](#what-has-not-been-tested) |

## What a mark means

A mark means "check this against paper". It does not mean the count is wrong: only the paper record can show that. A mark is not a finding.

How a count gets marked:

1. A count is the two numbers for one question at one poll.
2. The page works out what is expected for each count from the same poll's results on the other questions.
3. A count is marked when it sits 6 or more standard deviations from expected.

A standard deviation here is how far counts usually sit from expected in this file, for a poll of that size. It is measured from the file itself. It is a distance, not a chance. The page attaches no probability to a mark, because no bell curve is assumed.

The 6 is the marking line. A slider under "Pictures" moves it, and "Back to 6" beside it puts it back. When it is not 6, the page, every printed sheet and the CSV say so. Every rate in this document was measured at 6.

How it is measured, for a reviewer: for each question the page groups polls of the same kind by size. In each group it takes each count's distance from expected, finds the middle one, and then the middle one of the distances from that (the MAD), times 1.4826, the usual constant that puts such a figure on the scale of a standard deviation. One smooth rule is fitted through the groups, so the allowance shrinks steadily as polls get larger, and a few wild counts do not stretch it.

### The kinds of mark

For each marked count the page tries the usual slips, in a set order, and names the first that fits. The order is: same numbers, mixed with another poll, swapped, one digit, ballot total.

| It says | What that means |
|---|---|
| Looks swapped | With the two numbers in each other's place, the count would sit within 3 standard deviations of expected, and the question's number of ballots is usual for the poll. |
| One digit off | With one digit changed, it would, and the question's ballots would agree with the poll's other questions to within 3 ballots or 4%, whichever is larger. |
| Mixed with another poll | Other polls counted at the same place are off the other way by about as much, and at least one of them is itself 4 or more standard deviations off the other way. |
| Ballot total differs | This question has more or fewer ballots than is usual for the poll's other questions, by more than 8 ballots or 12%, whichever is larger. |
| Same numbers twice | The same two numbers appear at this poll on another question, one that is not itself marked. |
| Far off | None of the usual slips explains it. |
| Whole poll far off | The questions that are far out, together with those that could not be checked, are more than half of the poll's questions. The check cannot say which are wrong. |

These say what to look for on the paper. They are not findings.

All of this is for a vote of several questions. The four other kinds of vote are checked in a different way: see [The four other kinds of vote](#the-four-other-kinds-of-vote).

## What the check cannot see

- A mistake that leaves a count close to expected.
- A swap where the two numbers are close to each other. It can be missed. How many counts this covers differs a great deal from one vote to the next, and the page gives the number for your file. In a test that planted swaps in 18 published votes, as few as 3 of every 100 planted swaps stood out clearly in one vote, and all of them in another.
- Anything that moved all of a poll's questions alike.
- A count with fewer than 25 ballots. Those are not checked.
- A poll with zero votes on every question, or with no numbers yet.
- Anything about the ballots. The page sees the results file and nothing else.

Nothing marked does not mean the file is right. It means this check saw nothing to mark.

## What a file needs

- At least 2 questions that are each a choice between two answers. With exactly two, each is set against the other, and a mark is the whole poll: the check cannot say which question holds the mistake.
- At least 100 polls that have three or more such questions with 25 or more ballots (both questions, where the file has two).
- Numbers of votes, not percentages.
- No more than 400 MB, and 6 million filled cells in one sheet. [Preparing your map](PREPARING_YOUR_MAP.md#size) has the limits for a map file.

A file of one of the four other kinds of vote needs 100 polls with a count of 25 or more ballots.

While results are still coming in, the page says "Not checked" and "Too early" until enough polls have numbers, and stamps everything "PART RESULTS" until all have.

A file that falls short is still read. The page says "Not checked" with the reason, marks nothing, and still lists the problems in the file itself.

[Your files](FILES.md) says how each kind of file is laid out.

## What the page says about your file

At the foot of the page, closed, is "How the check works, in numbers". Under "What the check can and cannot see here" it says what holds for the open file.

| The page says | What it means |
|---|---|
| "A swap would stand out clearly in 1,812 of 3,600 counts." (the practice file) | "Clearly" means the swap would sit 9 or more standard deviations from expected, at a poll whose number of ballots is not itself unusual. In the other counts a swap can be missed. |
| "In this file one question says little about the others" | Where nearly every poll answered alike, what is expected is rough. The page says this when the results on a question differ from poll to poll by less than 3 times how far counts usually sit from expected. Counts that look swapped are still worth checking. Treat the other marks with caution. |
| "This kind of vote has been tested on a few files only." | Said of the four other kinds of vote. The page gives no verdict there: it shows the rates measured on the one or two elections that kind was tried on. |

One of these is also said under the headline, in fewer words, when it holds:

| Under the headline | When |
|---|---|
| "In this file a swap would stand out in only 9,300 of 41,000 counts." (with the file's own numbers) | A swap would stand out clearly in fewer than a quarter of the file's counts. Most swaps in such a file would not be marked. |

## Kinds of vote

The page obeys a table of what has been tried, `app/kinds.json`.

| Kind of vote | Tried on |
|---|---|
| Several questions that share the same two answers, such as a referendum | 116 published votes with three or more questions; planted swaps on 18 of them |
| Two rounds, several contests at one poll, party lists, two votes on one ballot | One or two elections each. The page shows the [rates measured](#the-four-other-kinds-of-vote). |
| Several contests that each have two named candidates or parties, and nothing else | Not tried: nothing is marked |

A `kind` column in the file says which it is. Without one, the page tells these apart by the names of the answers and by how many contests the file has. It says how it read the file, and "This vote is" under "How it was read" changes it.

Someone who chooses "a referendum" for a file of contests between candidates will get marks from a check that has not been tried on such a file. Those marks should not be used.

## The other checks

Below the first summary the page has a section called "More checks". It runs four more checks on the same file and one comparison of two files. Each one has a card on the page that says which number it looks at and why. Like the first check, a mark means "check this against the paper", nothing more.

| Check | The number it looks at | Needs |
|---|---|---|
| Each row against its neighbours | How many votes an option got at a poll, against how many it would have got if the poll had voted like the polls in its area. | A contest with three or more options, or a vote on one or two questions (there it looks only for two numbers that look as if they were put in each other's place). A district, town or ward for each poll helps; without one, each poll is set against the 8 polls listed next to it in the file. |
| A contest's total against the other contest | The valid votes in one contest at a poll, against the same poll's other round, other vote, or biggest other contest. | A second contest at the same polls. |
| Runs | Three or more polls in a row, in one area, where the same option is far below what the area gives it. | A contest with three or more options. Without an area column, the polls are taken in the file's order. |
| Votes against the people who voted | The valid votes at a station, the people who voted, and the people registered. | Columns for the people who voted, or for the people registered, or both. |
| Two versions side by side | A poll's row of figures in one file against the same poll's row in a second file. | A second copy of the same results, with the same poll numbers and question names. |

Planted-slip catch rates of the tool, measured by writing the study's planted files out as results files (with their district and town columns), reading them with the tool's own reader, and running its checks:

| What was planted | Shipped check alone | With the other checks |
|---|---|---|
| A swap of two numbers | 48 in 100 | 53 |
| A wrong row | 48 | 82 |
| A number left at zero | 47 | 83 |
| A digit slip | 32 | 44 |
| A column shifted over | 60 | 92 |
| A sheet counted twice | 2 | 58 |
| Half a sheet missing | 0 | 58 |
| One number of a part moved | 14 | 15 |
| **All of these together** | **30** | **59** |

The table covers 19 files and 6,755 planted slips. It leaves out the voters column, because the planted files carry no voters or registered columns. The voters column catches 89 in 100 sheets counted twice, 76 in 100 with half a sheet missing, 55 digit slips and 56 zeros, on the 11 files that have those columns. It does not see swaps, wrong rows, shifts or part moves. The runs check is built for a different slip, several polls in a row; on planted runs of three polls it catches 96 in 100 zeros and 85 in 100 pasted columns, and more as the run gets longer.

What these checks cannot see, and where the page does worse than the study:

- Without a district, town or ward column, each poll is set against the 8 polls listed next to it in the file. Files list their polls area by area, so these are mostly its own area. On the sample files, with their real areas taken away, this caught 48 in 100 planted slips against 49 with the real areas, but marked more: 37 rows in every 10,000 against 27.
- A file can name two areas, such as a constituency and the towns inside it. The page reads both: the smaller one gives each poll its neighbours, and the larger one tells where the names on the ballot change. A town split between constituencies (Paris has 18) is split the same way: a poll's neighbours are the polls of its town that have the same ballot. Before 21 Dec 2026 the whole town was used, and a candidate who stood in one part counted against polls in another; on the 37 files where this happens, marks fell from 2,628 polls to 2,030 and planted catches rose from 2,619 to 2,749 of 11,658.
- When the file names districts, the main check fits each district apart (since 21 Dec 2026 also for files of party lists, and of one race per district, which it reads as lists). Before, those were fitted against one curve for the whole country, and a party's strongholds were marked: on Canada 2025, 4,185 polls marked; fitted by riding, 657. On 244 study files: marks 5,589 to 5,156, planted catches 2,130 to 2,194 of 12,496.
- For a race between candidates, a poll that is alone in its area is not marked, because in such races the neighbour check mostly marks places that vote differently from their neighbours. A second filter, which needs the same stations' results from an earlier election, is not in the page.
- The voters column reads a registered figure of 0 as "not given" (a station with no list of its own: abroad, special, postal), so a register lost as 0 is not seen.
- A poll marked by these checks is a place to look. A place that really votes differently looks the same inside one contest.

## The four other kinds of vote

These kinds have no "other questions". A count is the votes of two candidates or two parties at one poll. What is expected for it is worked out from the rest of that poll's results.

### What a mark means for each kind

| Kind of vote | What is expected comes from | What a mark means |
|---|---|---|
| Two rounds | The same poll's first round | It points at the poll, not at the round: a slip in the first round marks the run-off count too. Check both rounds on paper. |
| Several contests at one poll | The poll's other contests | It points at the count. A local candidate who did well for honest reasons is marked too, so there are more marks. |
| Party lists | The other parties at the same poll | It points at the count, but what is expected is loose: only about one count in five can be tested. |
| Two votes on one ballot | The same pair of parties in the other vote | It points at the poll and the pair. The mark can land on the wrong vote of the two. Check both on paper. |

### Two ways of working out what is expected

For every count the page works out what is expected in two ways, both from the rest of the poll. In the page's words: "the average of its other numbers, and an average that weighs them to fit this file". This document calls them the plain average and the average with weights. A count is marked if either way marks it, because a missed mistake costs more than an extra mark. The page says how many counts were marked both ways, how many only with the weights, and how many only with the plain average.

### Measured rates for the four other kinds of vote

The page gives no verdict on these kinds. It shows rates. They were measured by running the page's check on published results, with swaps planted at random.

A swap "would stand out clearly" where the two numbers are far enough apart, at a poll large enough, that the swap would sit 9 or more standard deviations out.

Planted swaps that came back marked:

| Kind and file | Polls | Where a swap would stand out clearly | Over every count | Counts where a swap would stand out clearly |
|---|---|---|---|---|
| Two rounds: France, president, 2022 | 69,682 | 1,099 of 1,100 (99.9 in 100) | 1,540 of 3,000 (51 in 100) | 37 in 100 |
| Two rounds: Poland, president, 2025 | 32,143 | 929 of 929 (100 in 100) | 1,142 of 1,570 (73 in 100) | 60 in 100 |
| Several contests: Poland, 2023 (Sejm, party lists) | 31,497 | 1,342 of 1,351 (99.3 in 100) | 1,770 of 3,000 (59 in 100) | 46 in 100 |
| Several contests: Poland, 2023 (Senate, one seat a district) | 31,497 | 1,946 of 1,953 (99.6 in 100) | 2,199 of 3,000 (73 in 100) | 65 in 100 |
| Party lists: the Netherlands, lower house, 2023 | 10,046 | 598 of 600 (99.7 in 100) | 1,122 of 3,000 (37 in 100) | 20 in 100 |
| Two votes: Germany, Bundestag, 2025 (first vote, for a candidate) | 95,111 | 1,896 of 1,929 (98.3 in 100) | 2,175 of 3,000 (72 in 100) | 63 in 100 |
| Two votes: Germany, Bundestag, 2025 (second vote, for a party) | 95,111 | 1,712 of 1,787 (95.8 in 100) | 1,939 of 3,000 (65 in 100) | 56 in 100 |

Marks on the same files as published, with nothing planted:

| Kind and file | Marks | Counts checked | Marks in every 10,000 counts | Polls with a mark, in every 10,000 polls |
|---|---|---|---|---|
| Two rounds: France, president, 2022 | 112 | 68,886 | 16 | 16 |
| Two rounds: Poland, president, 2025 | 38 | 31,495 | 12 | 12 |
| Several contests: Poland, 2023 (Sejm, party lists) | 311 | 277,476 | 11 | 70 |
| Several contests: Poland, 2023 (Senate, one seat a district) | 1,369 | 135,909 | 101 | 238 |
| Party lists: the Netherlands, lower house, 2023 | 202 | 99,828 | 20 | 185 |
| Two votes: Germany, Bundestag, 2025 (first vote, for a candidate) | 735 | 869,936 | 8.4 | 52 |
| Two votes: Germany, Bundestag, 2025 (second vote, for a party) | 501 | 1,069,509 | 4.7 | 41 |

How the marks landed, where a planted swap would stand out clearly:

| Kind and file | Marked and named "Looks swapped", in 100 | Another contest at the same poll marked too, in 100 |
|---|---|---|
| Two rounds: France, president, 2022 | 99.6 | 0 |
| Two rounds: Poland, president, 2025 | 99.8 | 0 |
| Several contests: Poland, 2023 (Sejm, party lists) | 95.9 | 30 |
| Several contests: Poland, 2023 (Senate, one seat a district) | 96.9 | 14 |
| Party lists: the Netherlands, lower house, 2023 | 95.5 | 0 |
| Two votes: Germany, Bundestag, 2025 (first vote, for a candidate) | 97.5 | 8 |
| Two votes: Germany, Bundestag, 2025 (second vote, for a party) | 94.7 | 15 |

How to read these tables:

- **The first rate is the generous one.** It counts a planted swap as caught when its count comes back marked at all, whatever the mark says, and only where a swap would stand out clearly. Nearly all of those come back marked.
- **Over every count the rates are lower: 37 to 73 in 100.** That figure includes swaps of two numbers that are close to each other, which the check mostly cannot see.
- **Marks on the file as published are how many there are to check, and nothing more.** Nobody knows how many of those counts are wrong. Only paper can show.

`app/kinds.json` holds every number in these tables. `study/RESULTS.md` has the study's own numbers.

### What is weaker than it sounds

- **One or two elections for each kind is thin evidence.** Another country's results may behave differently.
- **The page marks counts that were not planted.** On the four small made-up files in `tests/corpus/`, only the planted swaps are wrong. The page marked counts at other polls too:

  | Made-up file | Counts marked at polls with no planted swap, of all counts on the file | Of those marks, only with the plain average |
  |---|---|---|
  | Two rounds | 4 of 900 | 4 |
  | Two votes | 16 of 10,491 | 16 |
  | Party lists | 100 of 11,189 | 80 |
  | Several contests | 0 of 10,268 | 0 |

  The made-up votes in the party-lists file follow two hidden leanings. The plain average cannot see them, so it marks ordinary polls. On the real Dutch file the page marked 202 counts of 99,828, and 132 of those were only with the plain average.
- **Some marks on real files are ordinary scatter too.** On files redrawn with no mistakes in them, the study's plain average alone gave between 2 and 12 marks in every 10,000 counts for several contests and for two votes. The two ways together have not been run on such files.
- **The real cases are from one election.** In Poland 2025, 12 of the 12 confirmed swaps that stood out clearly were marked, and 30 of the 31 marked commissions that inspectors opened had something wrong. That was the average with weights alone.
- **The page has read one national file of each kind, on one Mac.** Each was written out as the CSV of [The results file](INPUT.md) first, and the page read that file. It marked the same counts as the check run outside the page.

  | File | Counts | Marked | To read | To check |
  |---|---|---|---|---|
  | France 2022, two rounds | 68,886 | 112 | 1 second | 3 seconds |
  | Poland 2025, two rounds | 31,495 | 38 | 1 second | 1 second |
  | Netherlands 2023, party lists | 99,828 | 202 | 1 second | 7 seconds |
  | Poland 2023, several contests | 514,277 | 2,493 | 3 seconds | 39 seconds |
  | Germany 2025, two votes | 1,939,441 | 1,236 | 3 seconds | 78 seconds |

  The page has not read these offices' own export files as published.
- **A file with questions and contests opens as questions.** The Polish file has four referendum questions beside the Sejm and Senate. The page reads the four questions first. To check the rest, open **How it was read** and pick **several contests at one poll** beside **This vote is**.
- **A very large file takes a minute or more.** It is checked in the background, and the page counts the seconds. Where a browser does not allow background work, the page does not answer until the check is done.
- **Who has the most votes is votes, not seats.** To say whether the marks could change who wins, the page swaps back the counts that look swapped and adds up again, over the whole file and in each district the file names. It does not work out seats.
- **The pictures, the cards and the map were made for questions.** On these kinds they show each pair of names as if it were a question. Under **More pictures**, **One line of the results against another** sets any one line of the results against any other.

## The yardsticks, and what they are not

| The page gives | What it is | What it is not |
|---|---|---|
| Marked counts in every 10,000, and where that sits among 116 published votes (they run from 0 to 103; half of them 2.4 or fewer) | How many there are to check, beside other votes. | A score. Votes are counted and written down in different ways, so compare with care. |
| How far out the counts sit, at 3, 4, 5 and 6 standard deviations | This file's own numbers. | An "expected by chance" figure. None is given. |
| How often a planted swap is caught | The page swaps some counts at random, checks again, and sees which come back marked. | How many of the marked counts are real mistakes. Only paper can say. |
| What would change if every count that looks swapped were swapped | The most those counts could add up to. | A statement about the other marked counts, about mistakes the check cannot see, or about ballots that are not in the file. |

These are under "How the check works, in numbers", at the foot of the page. That part is on screen only: it is not in the printed report.

For the four other kinds of vote, the page gives the marked counts in every 10,000 as "how long the list is, not a score", and compares it with no other vote.

About the 116 published votes:

- They are 75 Swiss national vote days, 32 statewide ballots in the United States from 2008 to 2024, and 9 others: Alberta 2026, Calgary 2021, Hungary 2022, Poland 2015 and 2023, Slovakia 2015, Slovenia 2026, and Taiwan 2018 and 2021.
- Most of them are Swiss, and Swiss vote days mark few counts.
- Alberta 2026 is one of the 116, so an office that loads that file is comparing it with a list that holds it.
- Marks named "Whole poll far off" are left out of the rate, for the 116 votes and for your file alike. Those polls' counts stay in the total the rate is divided by. The marks are still on the page, under **Polls to check**.
- `app/reference.json` holds the rate for each of the 116.

## What has been tested

| What | How |
|---|---|
| The made-up vote | All 7 planted mistakes are found, each as the right kind, and nothing else is marked. |
| Two versions of the check | The check in the page and a separate version in Python must mark the same counts, with the same kind for each. On 14 published results files, of between 8,438 and 306,648 counts each, they did every time. The files and the run's output are kept outside this repository, in `snifftest-samples/` beside it. In that run, on December 4, 2026, the check itself took under two seconds on each file on one Mac. An office computer may be slower. |
| Planted swaps | On 18 published votes the check was run again three times, each time after swapping up to 200 counts picked at random from those that were not marked, in the Python version. Of the swaps that stood out clearly, between 99 and 100 in every 100 came back marked. Many swaps did not stand out: see [What the check cannot see](#what-the-check-cannot-see). The list of the 18 and that run's output are not in this repository. |
| The four other kinds of vote | See [The four other kinds of vote](#the-four-other-kinds-of-vote). The page's check and the study's Python must mark the same counts on the made-up files. |
| Files that break the layout | Each rule of [The results file](INPUT.md) has a file that breaks it, and the page must turn each away with the sentence for that rule. A file in the layout must be read exactly: quotes, a byte-order mark and Windows line ends included. |
| Map files | Shapefiles and GeoJSON in several coordinate systems, and files that are damaged, incomplete or not maps. |
| The one page in real browsers, by script | `tests/browser.mjs` opens the built page from a folder in three browser engines (Chromium, Firefox and WebKit) on a Mac and works it as a user would: a file dropped, the summary, the pictures, the map, the cards, the CSV and the printed report, and again with 3D and background work each refused. In Chromium and Firefox the network is cut off for these runs. In WebKit it is not, because the test tool cannot cut it off there for a page opened from a folder. |
| The two built pages | Each matches its sources byte for byte, and a search of each finds nothing on a list of ways a page can reach another computer. [For IT](FOR_IT.md#what-the-tests-show-and-what-they-do-not) says what that search does and does not prove. |

Real published results are kept outside this repository. Where they sit beside it, the tests run on them too.

## What has not been tested

| What | Where it stands |
|---|---|
| Windows | By script only, on a hosted Windows server, in Edge, Chromium, Firefox and WebKit (`.github/workflows/windows.yml`). The last run was of the page before it was rebuilt as one page, and one check of the 3D map did not pass there in Edge and Chromium. The one page has not been run on Windows. |
| A locked-down office computer | Never. Every run was on a developer's Mac or a hosted server. [For IT](FOR_IT.md#on-windows) lists what to try first. |
| Edge and Safari themselves | On the Mac the script runs Chromium and WebKit, the engines inside them, which are not the same programs. Edge itself was in the Windows run above, and nowhere else. Safari itself has not been run. |
| Screen readers | The map and the squares can be worked from the keyboard, and every marked poll on the map is also a card under **Polls to check**. Nobody has yet used the page with NVDA, JAWS or VoiceOver. |
| Phones and tablets | Not tried. |
| Paper | The printed report was checked as PDFs from one browser (Chromium), on Letter and A4. It has not been sent to a printer. The script does not print: it reads the copy the page builds for paper. |
| An election office | No office has used it on live results. |
| Other languages | The page is in English only. Its words are in one file, so a translation is possible, but none has been made or checked by someone who knows the legal terms. |

## How the page is meant to be used

| Rule | Why |
|---|---|
| One version for one vote | The page does not look for updates, and cannot. A newer version can mark a slightly different set of counts, so do not change versions between one look at a vote and the next. The version is on every printed sheet. The build code is in the box that **About this page** opens. |
| Records | The page keeps nothing. What is printed or saved, how long it is kept, who may see it, and the record of what was checked against paper are for the office to decide. |
