"""Writes example_results.csv: a made-up vote for trying the linter. No real poll, place or result is in it.

600 polls answer six Yes/No questions. Each poll leans one way on the whole ballot, as real polls do. Then seven
mistakes are planted, and planted.csv lists them, so you can see whether the linter finds each one:

  five counts with the two numbers swapped, one count with a digit dropped, and one count that repeats the numbers
  of another question at the same poll.

Run it again and it writes the same files: the random numbers start from a fixed seed.
"""
import csv
import math
import random
from pathlib import Path

HERE = Path(__file__).parent
random.seed(20261208)
POLLS, LEVEL = 600, [0.35, 0.10, -0.90, 0.25, -0.05, 1.30]   # each question's own level, in log-odds

polls = {}
for p in range(1, POLLS + 1):
    lean = random.gauss(0, 0.9)                              # the poll's lean on the whole ballot
    size = int(random.lognormvariate(5.5, 0.5)) + 40
    counts = {}
    for q, level in enumerate(LEVEL, 1):
        share = 1 / (1 + math.exp(-(level + lean * (0.9 + 0.05 * q) + random.gauss(0, 0.12))))
        n = size - random.randint(0, 6)
        yes = sum(random.random() < share for _ in range(n))
        counts[q] = [yes, n - yes]
    polls[f"P{p:03d}"] = counts

planted = []
lopsided = [k for k, c in polls.items() if c[3][0] / sum(c[3]) < 0.25 and sum(c[3]) > 150]
for k in lopsided[:5]:                                       # the two numbers written in each other's place
    polls[k][3].reverse()
    planted.append([k, 3, "swapped"])
k = next(k for k, c in polls.items() if c[1][0] >= 300 and str(c[1][0])[1] != "0" and k not in lopsided[:5])
polls[k][1][0] = int(str(polls[k][1][0])[1:])                # three hundred and something typed without its first digit
planted.append([k, 1, "one digit dropped"])
k = next(k for k, c in polls.items() if c[6][0] / sum(c[6]) - c[3][0] / sum(c[3]) > 0.35 and sum(c[3]) > 200 and k not in {p[0] for p in planted})
polls[k][3] = list(polls[k][6])                              # question 6's numbers typed again on question 3
planted.append([k, 3, "same numbers as question 6"])

with open(HERE / "example_results.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["poll", "contest", "answer", "votes"])     # the layout of docs/INPUT.md: one row for each answer at each poll
    for k, c in polls.items():
        for q in sorted(c):
            for answer, votes in zip(("Yes", "No"), c[q]):
                w.writerow([k, q, answer, votes])
with open(HERE / "planted.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["poll", "question", "mistake"])
    w.writerows(planted)
print(f"wrote example_results.csv ({POLLS} polls, {len(LEVEL)} questions) and planted.csv ({len(planted)} planted mistakes)")
