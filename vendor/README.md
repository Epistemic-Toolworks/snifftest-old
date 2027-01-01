---
title: Outside code
audience: IT and security staff
summary: The one piece of code in the full page that was written by someone else, where it came from, what was changed, and how to check it.
order: 11
---

# Outside code

This document is for IT and security staff. It answers: what code in the page was written by someone else?

SNIFFTEST is written from scratch, with one exception. The full page (`snifftest.html`) carries one small piece of code
written by someone else. The small page (`snifftest-core.html`) carries none.

| File | What it is | Version | Licence | SHA-256 of the file here |
|---|---|---|---|---|
| `earcut.js` | earcut, by Mapbox. Cuts a shape into triangles. The 3D map uses it for the top of each block. | 3.0.2 | ISC | `9007fef2ee82ee36fe87c6889ce494f868401e199d9ca76b9c03dde6f7e5909d` |

## earcut.js

- Source: <https://github.com/mapbox/earcut/tree/v3.0.2>. The copy here is the one shipped inside three.js 0.187.0
  (`src/extras/lib/earcut.js`), which is that version unchanged.
- Changes made here: the `export` words are removed, and the code is wrapped so the page can call
  `Earcut(points, holes, 2)`. Nothing else. The licence text is at the top of the file.
- What it can reach: nothing. It is arithmetic on a list of numbers. It reads no files and makes no connections, and the
  page's security rule would block a connection anyway.
- It is used only by `app/map3d.js`. With 3D switched off, or refused by the browser, it is never called.

## Typefaces

Both pages carry two typefaces inside their style sheet, as data. They are not code, and nothing is fetched.

| Typeface | By | Licence |
|---|---|---|
| Inter | The Inter Project Authors | SIL Open Font License 1.1: `vendor/fonts/OFL-Inter.txt` |
| Source Serif 4 | Adobe | SIL Open Font License 1.1: `vendor/fonts/OFL-SourceSerif4.txt` |

Each is a subset (Latin letters, figures and common marks), kept in `app/fonts.css`. Text in other scripts falls back to
the computer's own typefaces.

## Checking it

`python3 -m unittest discover tests` fails if a file in this folder does not match its line in the table, if a file is here
that the table does not list, or if the built page carries outside code that is not in this folder.

To check by hand on a Mac or Linux: `shasum -a 256 vendor/earcut.js`. On Windows: `certutil -hashfile vendor\earcut.js SHA256`.
