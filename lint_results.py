#!/usr/bin/env python3
"""Check a file of published vote counts for results that do not fit their own poll.

    python lint_results.py results.csv

The results file is the one the page reads, laid out as docs/INPUT.md says: a CSV with one row for each answer at each
poll, with the columns poll, contest, answer and votes, and, if you have them, poll_name, type, place, valid and the
other columns docs/INPUT.md lists. Here the check is the one for questions with the same two answers (a referendum):
each contest with exactly two answers is a question. A file that breaks a rule of docs/INPUT.md is turned away with
the rule it breaks.

It writes two files beside the results file (or in --out):

    <name>_report.html      the report: marked counts by type, the chart, and a card for each marked count
    <name>_marked.csv       the marked counts as a table

Nothing is sent anywhere. The program opens no network connection, and the report loads nothing from the internet.
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

import pandas as pd

import check
import report

NEEDED = ["poll", "contest", "answer", "votes"]
COLUMNS = NEEDED + ["poll_name", "type", "place", "area", "district", "ballot", "registered", "lat", "lon", "voters", "valid", "rejected", "kind"]
WHOLE = re.compile(r"\d+")


class Problem(Exception):
    """Something about the results file that stops the check, said in plain words."""


def read_results(path):
    """The results file of docs/INPUT.md -> (the table the check reads: one row for each question at each poll, the two option labels)."""
    import csv
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f, strict=True))
    except UnicodeDecodeError:
        raise Problem(f"{path} is not saved as UTF-8. Save it as CSV UTF-8 and try again (docs/INPUT.md).")
    except csv.Error as e:
        raise Problem(f"{path} has a quote out of place: {e} (docs/INPUT.md).")
    if not rows or not any(c.strip() for c in rows[0]):
        raise Problem(f"{path} is empty.")
    head = [c.strip().lower() for c in rows[0]]
    if len(head) == 1 and (";" in rows[0][0] or "\t" in rows[0][0]):
        raise Problem("The columns are not split by commas. The results file is a CSV with commas between columns (docs/INPUT.md).")
    if "" in head:
        raise Problem(f"Column {head.index('') + 1} has no name.")
    twice = sorted({c for c in head if head.count(c) > 1})
    if twice:
        raise Problem("These columns are there twice: " + ", ".join(twice) + ".")
    unknown = [rows[0][i].strip() for i, c in enumerate(head) if c not in COLUMNS]
    if unknown:
        raise Problem("These columns are not ones the results file has: " + ", ".join(unknown) + ". docs/INPUT.md lists the columns; a bridge turns an office's own layout into them.")
    missing = [c for c in NEEDED if c not in head]
    if missing:
        raise Problem("The results file needs the columns " + ", ".join(NEEDED) + ". Missing: " + ", ".join(missing) + ".")
    at = {c: head.index(c) for c in head}
    counts, polls, order, seen = {}, {}, {}, set()
    for r, line in enumerate(rows[1:], start=2):
        if not any(x.strip() for x in line):
            continue
        if len(line) != len(head):
            raise Problem(f"Row {r} has {len(line)} cells; the header has {len(head)}.")
        cell = {c: line[i].strip() for c, i in at.items()}
        for c in ("poll", "contest", "answer"):
            if not cell[c]:
                raise Problem(f"Row {r} has no {c}.")
        for c in ("votes", "registered", "voters", "valid", "rejected"):
            if c in cell and cell[c] and not WHOLE.fullmatch(cell[c]):
                raise Problem(f"Row {r}: {c} is \"{cell[c]}\", not a whole number of 0 or more (digits only).")
        key = (cell["poll"], cell["contest"], cell["answer"])
        if key in seen:
            raise Problem(f"Row {r} repeats poll {key[0]}, contest {key[1]}, answer {key[2]}.")
        seen.add(key)
        p = polls.setdefault(cell["poll"], {"unit_name": cell.get("poll_name", ""), "place": cell.get("place", ""), "unit_type": cell.get("type", "")})
        order.setdefault(cell["contest"], [])
        if cell["answer"] not in order[cell["contest"]]:
            order[cell["contest"]].append(cell["answer"])
        q = counts.setdefault((cell["poll"], cell["contest"]), {})
        q[cell["answer"]] = int(cell["votes"]) if cell["votes"] else None
        if cell.get("valid"):
            q[None] = int(cell["valid"])
    questions = [c for c, a in order.items() if len(a) == 2]
    if not questions:
        raise Problem("No contest in this file has exactly two answers, so there is no question to check.")
    out = []
    for (poll, c), q in counts.items():
        if c not in questions:
            continue
        a, b = (q.get(x) for x in order[c])
        if a is None or b is None:
            continue                                   # a poll still to report, or an answer left off its ballot
        v = q.get(None)
        out.append({"unit": poll, "q": c, "opt1": a, "opt2": b, "valid": a + b if v is None else v, **polls[poll]})
    u = pd.DataFrame(out, columns=["unit", "q", "opt1", "opt2", "valid", "unit_name", "place", "unit_type"])
    u["unit_name"] = u.unit_name.where(u.unit_name != "", u.unit)
    u["unit_type"] = u.unit_type.replace("", "all")
    u["place"] = u.place.where(u.place != "", u.unit)
    if u.q.str.fullmatch(r"\d+").all():
        u["q"] = u.q.astype(int)
    nq = u.q.nunique()
    if nq < 2:
        raise Problem(f"This file has {nq} question. The check compares each answer with the same poll's other answers, so it needs two or more questions.")
    least = min(3, nq)      # two questions: each is set against the other, and a mark is the whole poll
    big = u[u.valid >= check.MIN_N].groupby("unit").size()
    if (big >= least).sum() < 100:
        raise Problem(f"Only {(big >= least).sum()} polls have {least} or more questions with {check.MIN_N}+ valid ballots. The check needs at least 100 to draw its lines of best fit.")
    return u.reset_index(drop=True), tuple(order[questions[0]])


def marked_table(data):
    words = data["kind_words"]
    detail = lambda i: (f"{i['fix']['from']} to {i['fix']['to']} in the {i['fix']['which']} number" if i["found"] == "one_digit"
                        else f"same as question {i['fix']['same_as']}" if i["found"] == "same_numbers" else "")
    return pd.DataFrame([{"poll": i["unit"], "name": i["name"], "question": i["q"], "first": i["a"], "second": i["b"],
                          "published_share": i["share"], "predicted_share": i["pred"], "standard_deviations": i["z"],
                          "type": words[i["kind"]][0], "pattern": words[i["found"]][0], "detail": detail(i)} for i in data["items"]],
                        columns=["poll", "name", "question", "first", "second", "published_share", "predicted_share", "standard_deviations", "type", "pattern", "detail"])


def lint(path, out_dir=None, title=None, labels=None):
    """Run the check on one results file and write the report and the table. -> (data, report path, table path)."""
    path = Path(path)
    u, found_labels = read_results(path)
    L, far, facts = check.run(u)
    data = report.build(u, L, far, facts, title or f"Plausibility check: {path.name}", path.name, labels or found_labels,
                        datetime.date.today().strftime("%B %-d, %Y") if sys.platform != "win32" else datetime.date.today().strftime("%B %d, %Y"))
    out = Path(out_dir) if out_dir else path.parent
    out.mkdir(parents=True, exist_ok=True)
    page, table = out / f"{path.stem}_report.html", out / f"{path.stem}_marked.csv"
    report.write(data, page)
    marked_table(data).to_csv(table, index=False, encoding="utf-8-sig")   # the mark at the start lets Excel read accents
    return data, page, table


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check a file of published vote counts for results that do not fit their own poll.")
    ap.add_argument("results", help="the results file (CSV): one row for each question at each poll")
    ap.add_argument("--out", help="folder for the report and the table (default: beside the results file)")
    ap.add_argument("--title", help="title for the report")
    ap.add_argument("--labels", help='the two options, for example "Yes,No"')
    a = ap.parse_args(argv)
    labels = None
    if a.labels:
        labels = tuple(x.strip() for x in a.labels.split(","))
        if len(labels) != 2:
            ap.error('--labels takes two names with a comma between them, for example "Yes,No"')
    try:
        data, page, table = lint(a.results, a.out, a.title, labels)
    except Problem as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    k = data["kinds"]
    print(f"{data['counts']:,} counts checked at {data['polls']:,} polls.")
    print(f"{data['anomalies']:,} marked (6 or more standard deviations from their prediction).")
    for key, (label, _) in data["kind_words"].items():
        if k[key]:
            print(f"  {k[key]:>6,}  {label}")
    f = data["fit"]
    print(f"Polls differ from one another by {f['spread']} points; the prediction misses by {f['miss']} points.")
    print(f"Report: {page}")
    print(f"Table:  {table}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
