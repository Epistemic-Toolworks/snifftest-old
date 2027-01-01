"""Writes the made-up test files in tests/corpus/ from the practice vote, in the layout of docs/INPUT.md.

    python tools/make_corpus.py

Every file holds polls of examples/example_results.csv (and so its planted mistakes):
  one_question.csv, two_questions.csv, two_questions_few.csv, sixty_polls.csv   too little for the check: the page must say why
  tall_precinct.csv     each question with the under-votes as ballots rejected in it, and a mayor's race of three beside them
  partial.csv           election night: four polls in ten have not reported, so their votes are blank
The four other kinds of vote are written by tools/make_kinds.py.
"""
import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "corpus"
polls = {}
for r in csv.DictReader(open(ROOT / "examples" / "example_results.csv", encoding="utf-8")):
    polls.setdefault(r["poll"], {}).setdefault(int(r["contest"]), {})[r["answer"]] = int(r["votes"])
ids = list(polls)
QS = sorted(polls[ids[0]])
name = {p: f"Made-up poll {int(p[1:])}" for p in ids}
random.seed(7)
electors = {p: int(max(sum(polls[p][q].values()) for q in QS) * random.uniform(1.25, 1.9)) for p in ids}     # drawn only so that the
rejected = {p: random.randint(0, 5) for p in ids}                                                           # under-votes come out as before


def write(file, head, rows):
    with open(OUT / file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def yes_no(some, qs):
    return [[p, q, a, polls[p][q][a]] for p in some for q in qs for a in ("Yes", "No")]


write("one_question.csv", ["poll", "contest", "answer", "votes"], yes_no(ids, QS[:1]))
write("two_questions.csv", ["poll", "contest", "answer", "votes"], yes_no(ids, QS[:2]))
write("two_questions_few.csv", ["poll", "contest", "answer", "votes"], yes_no(ids[:80], QS[:2]))
write("sixty_polls.csv", ["poll", "contest", "answer", "votes"], yes_no(ids[:60], QS))

rows = []
for p in ids:
    for q in QS:
        under = random.randint(0, 4)
        rows += [[p, name[p], under, q, a, polls[p][q][a]] for a in ("Yes", "No")]
    y, n = polls[p][1]["Yes"], polls[p][1]["No"]
    rows += [[p, name[p], "", "Mayor", "Ada Lin", y // 2], [p, name[p], "", "Mayor", "Ben Okoye", n // 2], [p, name[p], "", "Mayor", "Cy Dupont", (y + n) // 4]]
write("tall_precinct.csv", ["poll", "poll_name", "rejected", "contest", "answer", "votes"], rows)

write("partial.csv", ["poll", "poll_name", "contest", "answer", "votes"],
      [[p, name[p], q, a, polls[p][q][a] if i % 10 < 6 else ""] for i, p in enumerate(ids) for q in QS for a in ("Yes", "No")])
print("wrote 6 files to", OUT)
