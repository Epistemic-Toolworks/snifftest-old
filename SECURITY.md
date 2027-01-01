---
title: Security
audience: Security staff, and anyone who has found a security problem
summary: How the page is locked down, how it treats files from other people, what it does not protect against, and how to report a security problem privately.
order: 8
---

# Security

This document is for security staff, and for anyone who has found a security problem. It answers: how is the page locked down, and how do I report a problem?

| | |
|---|---|
| To report a problem | Privately, to Epistemic Toolworks, through "Report a vulnerability" on the repository's Security tab on GitHub. See [Reporting a problem](#reporting-a-problem). |
| For the rule itself, and how to check a copy | [For IT](docs/FOR_IT.md) |

## How the page is locked down

SNIFFTEST is one HTML file that runs in a browser tab, from a folder.

- Its code makes no connection to any other computer, and a rule inside the page tells the browser to block connections.
- It reads only the files a user chooses or drops on it.
- It keeps nothing: no cookies, no browser storage.
- It writes only the files a user asks to save.
- It runs only the scripts inside the file, each matched by its fingerprint. Nothing can be loaded from outside the file.
- It never looks for a newer version of itself.

[For IT](docs/FOR_IT.md) gives the rule itself, what the rule does not cover, how to check a copy of the page against its fingerprint, and how to rebuild it.

## Files from other people

| File | How the page treats it |
|---|---|
| A results file or a map file | Read with the page's own code. Every value is text to show, never code to run. |
| A file that is too large, a zip file that unpacks to too much, a map file with too many shapes | Refused. Size is checked before a file is read. |
| A file the page saves for Excel | A cell that begins with =, +, - or @, and is not simply a number, is written so that Excel shows it as text. |

[For IT](docs/FOR_IT.md#files-from-other-people) gives the sizes and the details.

## What this does not protect against

- A changed copy of the page. Check the fingerprint before use. The fingerprints are not signed yet, so they show that a copy matches the list beside it, and not who made it.
- A browser that does not enforce the rule, or a kind of connection the rule does not govern. The page's code uses none, and the sources are there to be read.
- A browser extension that is allowed to read pages, or a browser feature that sends page content elsewhere, such as a built-in assistant or translator.
- Someone with access to the computer, or to the files the user saved.
- A download folder that syncs to a cloud service. Where saved files go is the office's own setting.
- Mistakes in the check itself. A mark is a place to look, not a finding. See [Limits](docs/LIMITS.md).

## Reporting a problem

SNIFFTEST is published by Epistemic Toolworks. Report a security problem privately, through "Report a vulnerability" on the repository's Security tab on GitHub. Please do not open a public issue for it. There is no other contact route yet.

Say which page (`snifftest.html` or `snifftest-core.html`), its version, build code and fingerprint, the browser, and the steps. Please do not send real results files.

## Support

This is open-source software under the MIT licence, with no warranty and no promise of support. Any fix goes into the newest version only.
