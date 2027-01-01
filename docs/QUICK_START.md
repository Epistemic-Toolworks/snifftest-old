---
title: Quick start
audience: Anyone using the page for the first time
summary: Drop a results file, look at the one page, then print the report or download the CSV. It takes about 30 seconds.
order: 2
---

# Quick start

This document is for anyone using SNIFFTEST for the first time. It answers: how do I run a sniff test on a results file?

Take 30 seconds before you report official results and run a sniff test. Drop the file, look, print.

It is a quick way to see what to check. It is not part of an office's system for managing results, and it keeps no record of what you did. A name in bold is something you will see on screen.

## 1. Open the page

Put `snifftest.html` in a folder on the computer and double-click it. It opens in your browser. Nothing is installed, and the first screen says so: **Nothing leaves this computer.**

If it will not open, or opens as a page of text, your office's settings may block pages opened from a folder. Ask IT, and give them [For IT](FOR_IT.md).

![The first screen: a place to drop a results file, a button to choose files, and a button to try the practice file](pictures/start.png)

## 2. Drop your results file

Drop it on **Drop your results file here**, or press **Choose files**. It is a CSV laid out as [The results file](INPUT.md) says. If you have the map file of poll boundaries, drop it at the same time.

The page reads the file, checks it and draws the pictures. It asks nothing first. A very large file can take a minute or more.

To try it first, press **Try the practice file**: a made-up vote of 600 polls and six Yes/No questions, with 7 planted mistakes. The page should find 7 **polls to check**.

## 3. Look

Everything is on one page. A bar stays at the top.

| In the bar | What it does |
|---|---|
| **Summary**, **Pictures**, **Map**, **Polls to check** | Jumps to that part of the page. On the small page, `snifftest-core.html`, **Map** is there only when the results file names districts. |
| **Previous** and **Next** | Step through the marked polls, furthest from expected first. The pictures and the map all show the same poll in focus, and the bar names it. A click on a ring, a map area or a row of **Marked counts, furthest first** brings that poll into focus. |
| **Print report**, **Download CSV** | See [step 4](#4-print-or-download). |
| **Open another file** | Starts again with another file. |

Under the bar, one line says what was read: how many polls and questions. **How it was read** beside it shows the columns and first rows as the file has them. Open it when the line says "1 thing to look at", or more.

Start with the headline. It is one of three.

| The headline | What it means |
|---|---|
| A number of **polls to check** | Counts are marked. **A mark means: check this against paper.** It does not mean the count is wrong. |
| 0 **polls to check** | **Nothing stood out. That is not proof the file is right.** |
| **Not checked** | The check does not fit this file, and one line says why: too few questions, too few polls, too early, or a kind of vote not yet tested. Nothing is marked. |

Then the rest, top to bottom.

| Look at | To see |
|---|---|
| The small grid of numbers | The marks, by what they look like and by question. Click a number to show only those marks on the whole page. The bar says what is showing, and **Show every mark** beside it shows everything again. |
| **Expected against in the file** | Every checked count as one dot. Across: what the poll's other answers lead you to expect. Up: what is in the file. A count that is as expected sits on the solid line. A swapped count lands along the dotted line. A marked count is a larger dot: filled for **Looks swapped**, open for any other mark, and larger with more ballots. The buttons above the picture show one question or all of them. The slider moves the marking line: see [Limits](LIMITS.md#what-a-mark-means). |
| **Swap pile-up** | The same counts on one line, from **As expected** on the left to **Swapped** on the right, as bars. Only counts where a swap would be past the marking line are placed, since for the others the two ends of the line are too close to tell apart; the line under the picture says how many are not. The bars are drawn for the whole file, so a few dozen swapped counts cannot be seen in them. The zoom box shows the part of the line under the pointer, enlarged, with each count as a square where they fit. Move the pointer to the arrow, **Swaps would show up here**, to see whether counts pile up there. A dark square is a marked count; click it to bring its poll up. |
| **Map** | The polls on a map, with marked polls ringed. With no map file, **Add a map file** takes one. See [Preparing your map](PREPARING_YOUR_MAP.md). |
| **Polls to check** | One numbered card for each marked poll, furthest from expected first. The number is the same in the bar, on the printed report and in the CSV. **Find a poll** finds any poll, marked or not. |
| **The file**: **Totals as read** | One bar for each question. Do they match your own totals? If not, the file was not read as you meant: open **How it was read**. |
| **The file**: **Problems in the file itself** | Numbers that do not add up, such as answers that come to more than the ballots cast. Left out when there are none. |

![The pictures for the practice file: every checked count as a dot, the marked counts as larger dots, and beside them the card of the poll in focus and the list of marked counts](pictures/pictures.png)

How to read a card:

- The first answer is always on the left and the second on the right.
- The tick on a bar is what was expected, going by the poll's other questions.
- A black line along the top of the bar runs from the tick to where the two colours meet. A long line is a count far from expected. That line is the mark.
- Under a marked row, a paler bar shows the same count if swapped, or with one digit changed.
- The small grey hill above a marked row is all polls on that question.
- A click on a card opens that poll on its own, larger.

![The cards for the practice file: one for each marked poll, each with a bar for every question](pictures/cards.png)

![One poll opened: its card, larger, with every question](pictures/poll.png)

[Limits](LIMITS.md#the-kinds-of-mark) says what each kind of mark means.

The page follows the computer's light or dark setting. Printed sheets and saved pictures are always light.

## 4. Print, or download

| Button | What you get |
|---|---|
| **Print report** | The page on paper: the summary, the pictures, the map, and a card for each marked poll. Past 500 marked polls, only the 500 furthest are printed as cards, and one line says how many more are in the CSV. The button says about how many sheets first; in a narrow window, point at the button to see the number. Printed from Edge or Chrome, every sheet carries the file's name, the time and the version. Firefox and Safari put all of these on the first sheet only. For a PDF, pick "Save as PDF" in the browser's print box. |
| **Download CSV** | One row for every marked count, furthest first. It opens in Excel. The button is off when nothing is marked. |

Showing only some of the marks on the page changes neither of these.

That is all. The page keeps nothing, so close it when you are done. What was checked against paper, and what was found, goes in your office's own records.

## If the page stops

| You see | What to do |
|---|---|
| **This file could not be used** | The sentence beside it says what is wrong and what to do. [The results file](INPUT.md#what-the-page-turns-away) lists these. |
| **The page needs your help to read this file** | The page could not tell which column is which, or what kind of vote this is. The control to change is outlined. Set it, then press **Check with this reading**. |
| **How the map was matched** | The map file matched few polls, or none. See [Preparing your map](PREPARING_YOUR_MAP.md#when-the-page-is-not-sure). |

## Once on each computer

Press **About this page**, at the foot of the page, then **Run the practice file**. It should say that 7 of 7 planted mistakes were found and 0 other counts were marked.

The same box lists what this browser allows. Each line should say **Works**, and the line about the rule should say **Present in this copy of the page**. On the small page, `snifftest-core.html`, the two lines about the map say **Not in this small version of the page.** That is as it should be. If a line says anything else, tell IT: [For IT](FOR_IT.md#what-office-settings-can-switch-off) says what each one means.

## While results are still coming in

Drop the file as it stands. Until every poll has numbers, the page, the printed report and the CSV all say **PART RESULTS**, with how many polls are still to come. If too few polls have numbers, the headline says **Not checked**, and that it is too early.
