---
title: For IT
audience: IT and security staff who must approve, deploy or rebuild the page
summary: How to check a copy against its fingerprint, the security rule and what it does not cover, where data goes, what office settings can block, and how to rebuild the page from its sources.
order: 7
---

# For IT

This document is for IT and security staff who must approve, deploy or rebuild SNIFFTEST. It answers: is this copy genuine, what can it reach, what does it write, and how is it rebuilt?

## In one table

| | |
|---|---|
| What it is | One HTML file, opened from a folder in a browser. No installer, no server, no account. A quick look at a results file before results go out, not part of a system for managing results. |
| What it reads | Only files the user chooses or drops on it. |
| What it sends | Nothing. The page's code makes no connection, and the page carries a rule that tells the browser to block connections. |
| What it keeps | Nothing. No cookies, no browser storage. |
| What it writes | Only files the user asks to save, through the browser's ordinary download. |
| Updates | None. The page never looks for a newer version. |
| Outside code | `snifftest-core.html`: none. `snifftest.html`: one small library, named below. |
| Licence | MIT. No warranty. |
| Tested on | By script, in Chromium, Firefox and WebKit on a Mac. By script on a hosted Windows server too, in Edge and the same three, but not since the page was rebuilt as one page. Never on a locked-down office computer. [Limits](LIMITS.md#what-has-been-tested) says what the tests cover. |
| Release | Version 0.10.0. Publisher: Epistemic Toolworks. There is no signed release and no support contact yet. |

## The two pages

| File | Size | What it has |
|---|---|---|
| `snifftest-core.html` | about 0.8 MB | Everything but the map. No outside code. |
| `snifftest.html` | about 0.9 MB | The same, plus the flat map and the 3D height map. |

An office that wants the least to review can approve the small page alone.

## Check a copy

`SHA256SUMS.txt` holds the fingerprint of each page as built from the sources beside it. To check a copy on Windows:

```
certutil -hashfile snifftest.html SHA256
```

Or in PowerShell:

```
Get-FileHash snifftest.html -Algorithm SHA256
```

On a Mac or Linux:

```
shasum -a 256 -c SHA256SUMS.txt
```

The fingerprint must match the line for that file. A page that has been changed in any way will not match.

`SHA256SUMS.txt` lists both pages, so with only one of them in the folder the last command reports the other as missing. That is expected.

The fingerprints are not signed. They show that a copy of the page is the one that goes with this copy of `SHA256SUMS.txt`. They do not show who made either. Until there is a signed release, the surest course is to read the sources, rebuild the page from them (below) and use the page you built.

The build code is eight characters. It is shown in the box that **About this page** opens, and at the end of **How the check works, in numbers**. The version is in that box too, and, once a file is open, at the foot of the page and on every printed sheet. The build code is worked out at build time from the page's frame, scripts, style and data, so two builds from different sources show different codes. It is a label for telling builds apart on paper. It is not a seal: a page edited by hand after it was built would still show the old code. Use the fingerprint to check a file.

## What the page can reach

Each page carries its rule as a `<meta http-equiv="Content-Security-Policy">` tag in its head, not as a server header. So the rule cannot set `frame-ancestors`, `sandbox` or reporting, and a server that sends its own header adds to it. The page also sets `<meta name="referrer" content="no-referrer">`. In the page, each fingerprint is written as `'sha256-'` and the base64 of the hash. This is the rule:

<!-- the rule -->
```text
default-src 'none'
script-src <the sha256 fingerprint of each script in the page>
style-src <the sha256 fingerprint of the page's one style sheet>
img-src data: blob:
font-src data:
worker-src blob:
base-uri 'none'
form-action 'none'
```

What that means:

| | |
|---|---|
| Connections | The browser is told to allow none: no fetch, no web socket, no beacon. There is no `connect-src`, so `default-src 'none'` applies. |
| Scripts | Only the scripts inside the file run, each matched by its fingerprint. No script can be loaded from anywhere, and `eval` and its like are refused. |
| Styles | Only the one style sheet inside the file. |
| Pictures | Only ones the page makes itself (`data:` and `blob:`), for the saved pictures of the map. |
| Typefaces | Only the two carried inside the file as data (Inter and Source Serif 4). None is fetched. |
| Background work | Workers made inside the page, for long sums. See the exception below. |
| Forms | None can be sent anywhere. |

One exception, by design. A background worker is started from a `blob:` of text. That is text turned into running code, which the script rule otherwise forbids, and `worker-src blob:` is what permits it. It does this in three places. The page starts a worker from one line of its own when it opens, to see whether workers are allowed (`app/probe.js`). The planted-swap test starts one from the text of four of the page's own script blocks, with a few lines of its own added (`app/ui.js`). No text from a file the user loads goes into either. For the four other kinds of vote, a large file is checked in a worker made the same way, and its planted-swap test runs in that worker.

### What the rule does not cover

- **Leaving the page.** A rule of this kind cannot forbid going to another address. The page holds no links to other sites and no code that goes to one. That rests on the page's own code.
- **Kinds of connection the rule does not govern in every browser,** such as WebRTC. The page's code uses none.
- **Browser extensions.** One that is allowed to read pages can read this one like any other. That is for the office's own policy on extensions.
- **The browser itself.** A rule inside a page cannot stop the browser doing what it does for every page: checking for its own updates, syncing, sending crash reports, or passing page content to a built-in assistant or translation service if one is switched on.

### What the tests show, and what they do not

The tests search each built page for a list of things that reach out: a script, picture, frame or style from elsewhere, a web address, `fetch`, `XMLHttpRequest`, `WebSocket`, `RTCPeerConnection`, `eval`, a dynamic `import`, browser storage, cookies, a service worker, and others. They fail if any is found.

This is a safety net, not a proof. It is a search of text for known patterns, and code can be written that a text search does not catch. The control is the rule above, enforced by the browser. The assurance is that the sources are short enough to read.

The search leaves out the block that holds the outside library, because that file is held to its own fingerprint instead. That block contains two web addresses, both in comments that say where the code came from. Nothing in it is a connection.

**About this page**, at the foot of the page, shows whether the rule is present in the copy that is open. It reads the rule from the page's own first lines and checks that it is the rule above, with nothing added and nothing loosened. It does not test whether the browser enforces the rule.

## Where the data goes

The results file, and the map file if the user gives one, are read into the memory of that browser tab, on that computer. They are gone when the tab is closed. Nothing is sent anywhere, so nothing is stored in another country or with another company by the page.

Two things outside the page decide where saved files end up, and both are the office's own settings:

- The browser's download folder may be one that syncs to a cloud service.
- "Save as PDF" in the print box writes wherever the user points it.

## What it writes

Only what the user asks to save, through the browser's download: the marked counts, the list of problems in the file itself and the table of how the map was matched, as CSV, and pictures of the map, as PNG. [Your files](FILES.md#what-the-page-saves) lists each by name. Printing goes through the browser's own print box.

All of these hold results by poll. Treat them as the office treats the results themselves.

## Files from other people

A results file and a map file are both someone else's input.

- Every value is shown as text. The page never builds its screen from text as markup. The sources use none of `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `srcdoc` or `document.write`, and the tests search the built pages for those words.
- Results are read only as the CSV of [The results file](INPUT.md). A workbook, a JSON or dBase table, a zip of results, or a CSV that breaks a rule is turned away with the rule it breaks; nothing in it is run or guessed at.
- Size is checked before a file is read: 400 MB for one file or for all the files dropped together. A zipped map that unpacks to more than 400 MB in all is stopped as it unpacks. A map may hold a million areas.
- A name taken from a file is cleaned before it is used in the name of a saved file.
- In the CSV files the page saves, a cell that begins with =, +, - or @, and is not simply a number, is written with an apostrophe in front, so that a spreadsheet program shows it and does not run it as a formula.

## Getting it onto the computer

The page is an `.html` file with scripts inside it, and several ordinary protections treat that as something to stop.

| What can happen | What to do |
|---|---|
| The mail system removes or blocks an `.html` attachment | Send it in a zip file, or put it on a shared drive. |
| SharePoint, OneDrive or Teams shows the file as text, or opens it in its own viewer where nothing works | Download it and open it from a folder on the computer. |
| Windows marks a downloaded file as coming from the internet and warns before opening it | Expected. Check the fingerprint, then unblock the file in its Properties, or deploy it by the office's usual means. |
| Policy stops the browser opening pages from a folder, or stops scripts in them | The page will not open, or shows one line saying it needs JavaScript. Allow it for the folder the page is kept in. |

The tests open the page from a folder. Served from an intranet address it should behave the same, but that is not what the tests run.

## What office settings can switch off

| If this is switched off | What happens |
|---|---|
| 3D drawing (WebGL), by policy or because the computer has no graphics chip | The page says so and shows the flat map, which has the same polls, colours and marks. Only the heights are missing. |
| Background workers | The planted-swap test pauses the page while it runs. A large file of one of the four other kinds of vote is checked in the page, not in the background, and the page does not answer for a minute or more. Nothing else changes. |
| Downloads | Nothing can be saved. The page cannot see this setting: open the practice file and press **Download CSV** to find out. |
| Opening local files in the browser | The page will not open at all. |
| JavaScript | The page shows one line saying it needs it. |

**About this page** shows the first two, and whether the browser can save and print. That is what the browser can do, not what policy allows: save one file and print one sheet to be sure.

In the same box, **Run the practice file** should find 7 of 7 planted mistakes with 0 other counts marked. If it does not, do not use the page on that computer. If the rule is not **Present in this copy of the page**, get a fresh copy and check its fingerprint.

## On Windows

A script runs the page on a hosted Windows server, in Edge, Chromium, Firefox and WebKit: `.github/workflows/windows.yml`. Its last run was of the page before it was rebuilt as one page, so the one page has not been run on Windows. No version has been tried on an office's own locked-down computer. These are the things to try first:

- Opening the page in Edge and in Chrome from a local folder and from a network drive.
- The warning for a downloaded file, and what the office's policy does with it.
- Saving the CSV and a picture, and where they land.
- Printing the report from Edge, to paper and to PDF.
- 3D over remote desktop or on a virtual desktop, where there is often no graphics chip.

## Outside code

The small page has none. The full page carries one library:

| | |
|---|---|
| What | earcut 3.0.2, by Mapbox. It cuts a shape into triangles. The 3D map uses it for the top of each block. |
| Licence | ISC |
| What it can reach | Nothing. It is arithmetic on a list of numbers. |

`vendor/README.md` gives its source, the two changes made to it, and its fingerprint. The tests fail if the file in `vendor/` does not match that fingerprint, or if the page carries any outside code that is not listed there.

Everything else is written in this repository: the CSV reader, the unzipping, the shapefile and GeoJSON readers, the drawing.

There is no formal list of components for procurement. `vendor/README.md` and `package-lock.json` hold what one would be made from.

## Rebuild it

Building needs only Python 3. It uses only what comes with Python, and was last run with Python 3.14.

```
python3 build.py
```

It writes both pages and `SHA256SUMS.txt`. It reads no clock and no network, so the same sources give the same bytes on any computer. To confirm that the pages in the repository are the ones the sources build:

```
python3 -m unittest discover tests
```

The Python tests need numpy and pandas at the exact versions in `requirements.txt`, for the command-line version of the check. The versions are pinned because pandas 3 cuts polls into size groups a hair differently from pandas 2, and a poll whose size falls exactly on a cut can then be scored a little differently; the page follows the pinned versions to the last digit. The parts that need Node or Playwright are skipped, with a note, where those are missing. The Playwright part, `tests/browser.mjs`, opens the built page in real browsers and takes a few minutes: set `SNIFFTEST_SKIP_BROWSERS=1` to leave it out. `package.json` lists the developer tools, with exact versions, and `package-lock.json` lists everything they bring with them. None of it ends up in the pages.

## Where to read the code

| File | What it does |
|---|---|
| `build.py` | Puts the pages together and writes the security rule |
| `app/shell.html` | The page's frame |
| `app/engine.js` | The check, for a vote of several questions |
| `app/kinds.js`, `app/kinds.json` | The check for the four other kinds of vote, and the rates measured on each |
| `app/read.js` | Reading the results CSV of [The results file](INPUT.md), and turning away a file that breaks its rules |
| `app/xlsx.js` | Unzipping a zipped map, and telling what kind of file was dropped |
| `app/checks.js` | The problems in the file itself, whether the check fits the file, the planted-swap test |
| `app/report.js` | The summary, the line that goes with each mark, "How the check works, in numbers", the CSV |
| `app/print.js` | The printed report |
| `app/ui.js`, `app/probe.js` | Opening and saving files, the one page and its parts, the worker, "About this page" |
| `app/explore.js` | The pictures, the poll cards, the squares |
| `app/geo.js`, `app/map2d.js`, `app/map3d.js` | Map files, the flat map, the 3D map (full page only) |
| `app/words.js` | Every word the page shows |
| `app/reference.json`, `app/version.json` | The rates of the 116 published votes, and the version |

[Limits](LIMITS.md#what-has-not-been-tested) lists what has not been tested. To report a security problem, see [Security](../SECURITY.md).
