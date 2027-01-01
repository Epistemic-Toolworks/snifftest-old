"""Makes four small MADE-UP results files, one for each of the other kinds of vote, each with swaps planted in it.

    python3 tools/make_kinds.py

Writes tests/corpus/kind_rounds.csv, kind_two_votes.csv, kind_lists.csv, kind_contests.csv and kind_planted.json
(which counts were swapped). No real election is in these files: every poll, candidate and party is invented, and the
numbers are drawn from a fixed seed, so the same files come out every time.
"""
import csv
import json
import math
import random
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "tests" / "corpus"


def draw(rng, n, weights):
    """n ballots shared out among the options. -> a list of counts"""
    got = Counter(rng.choices(range(len(weights)), weights=weights, k=n))
    return [got.get(j, 0) for j in range(len(weights))]


def shares(rng, lean, second, table, noise=0.12):
    """Each option's share at a poll: it leans with the poll's two leanings, plus a little noise of its own."""
    w = [math.exp(a + b * lean + c * second + rng.gauss(0, noise)) for a, b, c in table]
    t = sum(w)
    return [x / t for x in w]


def polls(rng, n):
    return [{"id": f"{i + 1:04d}", "lean": rng.gauss(0, 1), "second": rng.gauss(0, 1), "n": max(60, min(1500, int(math.exp(rng.gauss(5.7, 0.5)))))} for i in range(n)]


def plant(rng, rows, pick, how_many, apart=0.4, least=200):
    """Swap two numbers at polls where the two are far apart, so the swap can be seen. pick(row) -> (key a, key b) or None."""
    done = []
    order = list(range(len(rows)))
    rng.shuffle(order)
    for i in order:
        if len(done) == how_many:
            break
        pair = pick(rows[i])
        if not pair:
            continue
        a, b = pair
        x, y = rows[i][a], rows[i][b]
        if x + y >= least and min(x, y) >= 10 and abs(x - y) >= apart * (x + y):
            rows[i][a], rows[i][b] = y, x
            done.append([rows[i]["poll"], a, b])
    return done


def write(name, rows):
    """The polls as the results file of docs/INPUT.md: one row for each answer at each poll. A row here holds a poll's own
    columns and one "Contest - Answer" column for each count."""
    own = {"poll": "poll", "name": "poll_name", "type": "type", "district": "district"}
    head = [own[k] for k in rows[0] if k in own] + ["contest", "answer", "votes"]
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        for r in rows:
            mine = [r[k] for k in r if k in own]
            for k, v in r.items():
                if k not in own:
                    contest, _, answer = k.partition(" - ")
                    w.writerow(mine + [contest, answer, v])


def rounds(rng):
    names = ["Avery", "Brook", "Chen", "Diaz", "Evans"]
    table = [(0.3, 1.0, 0.0), (0.2, -1.0, 0.0), (-0.6, 0.4, 0.8), (-0.8, -0.5, 0.7), (-1.2, 0.0, -0.9)]
    keep = [0.97, 0.03, 0.70, 0.33, 0.50]            # of each first-round candidate's voters, the share that goes to Avery in the run-off
    rows = []
    for k, p in enumerate(polls(rng, 900)):
        r1 = draw(rng, p["n"], shares(rng, p["lean"], p["second"], table))
        a = b = 0
        for j, v in enumerate(r1):
            back = sum(1 for _ in range(v) if rng.random() < 0.93)
            go = sum(1 for _ in range(back) if rng.random() < min(0.99, max(0.01, keep[j] + 0.04 * p["second"] + rng.gauss(0, 0.02))))
            a += go
            b += back - go
        row = {"poll": p["id"], "name": f"Poll {p['id']}", "type": "Advance" if k % 5 == 0 else "Election day"}
        row.update({f"Round 1 - {nm}": v for nm, v in zip(names, r1)})
        row.update({"Round 2 - Avery": a, "Round 2 - Brook": b})
        rows.append(row)
    planted = plant(rng, rows, lambda r: ("Round 2 - Avery", "Round 2 - Brook"), 8)
    write("kind_rounds.csv", rows)
    return planted


def two_votes(rng):
    parties = ["Red", "Blue", "Green", "Gold", "Grey"]
    table = [(0.4, 0.9, 0.0), (0.3, -0.9, 0.1), (-0.5, 0.2, 0.9), (-0.9, -0.3, -0.7), (-1.4, 0.0, 0.2)]
    rows = []
    for d in range(6):
        pull = [rng.gauss(0, 0.3) for _ in parties]      # each district's own candidates pull the first vote their way
        for p in polls(rng, 150):
            second = draw(rng, p["n"], shares(rng, p["lean"], p["second"], table))
            first = draw(rng, p["n"], shares(rng, p["lean"], p["second"], [(a + pull[j], b, c) for j, (a, b, c) in enumerate(table)], 0.10))
            row = {"poll": f"{d + 1}-{p['id']}", "district": f"District {d + 1}"}
            row.update({f"Candidate vote - {nm}": v for nm, v in zip(parties, first)})
            row.update({f"Party vote - {nm}": v for nm, v in zip(parties, second)})
            rows.append(row)

    def pick(vote):
        return lambda r: tuple(f"{vote} - {nm}" for nm in sorted(parties[:3], key=lambda nm: -r[f"{vote} - {nm}"])[:2])

    planted = plant(rng, rows, pick("Candidate vote"), 4) + plant(rng, rows, pick("Party vote"), 4)
    write("kind_two_votes.csv", rows)
    return planted


def lists(rng):
    parties = ["Red", "Blue", "Green", "Gold", "Grey", "Teal", "Plum"]
    table = [(0.5, 1.0, 0.1), (0.4, -1.0, 0.1), (-0.3, 0.5, 0.9), (-0.5, -0.5, 0.8), (-0.7, 0.3, -0.9), (-1.0, -0.4, -0.8), (-2.6, 0.0, 0.0)]
    rows = []
    for p in polls(rng, 900):
        row = {"poll": p["id"], "name": f"Poll {p['id']}"}
        row.update({f"Council - {nm}": v for nm, v in zip(parties, draw(rng, p["n"], shares(rng, p["lean"], p["second"], table, 0.05)))})
        rows.append(row)
    # other parties say little about how two parties split, so only a lopsided swap at a large poll can be seen
    planted = plant(rng, rows, lambda r: ("Council - Red", "Council - Blue"), 8, apart=0.7, least=300)
    write("kind_lists.csv", rows)
    return planted


def contests(rng):
    races = {"Council": (["Red", "Blue", "Green", "Gold"], [(0.4, 0.9, 0.0), (0.3, -0.9, 0.1), (-0.5, 0.2, 0.9), (-0.8, -0.3, -0.8)]),
             "Mayor": (["Okafor", "Lindqvist", "Marsh"], [(0.3, 0.8, 0.2), (0.2, -0.8, 0.3), (-0.6, 0.0, -0.9)]),
             "Board": (["Unity", "Forward", "Open"], [(0.2, 0.7, -0.3), (0.2, -0.7, -0.2), (-0.5, 0.1, 0.9)])}
    rows = []
    for p in polls(rng, 900):
        row = {"poll": p["id"], "name": f"Poll {p['id']}"}
        for race, (names, table) in races.items():
            row.update({f"{race} - {nm}": v for nm, v in zip(names, draw(rng, int(p["n"] * rng.uniform(0.93, 1.0)), shares(rng, p["lean"], p["second"], table, 0.10)))})
        rows.append(row)
    planted = []
    for race, (names, _) in races.items():
        planted += plant(rng, rows, lambda r: (f"{race} - {names[0]}", f"{race} - {names[1]}"), 3)
    write("kind_contests.csv", rows)
    return planted


if __name__ == "__main__":
    rng = random.Random(20261204)
    key = {"kind_rounds.csv": rounds(rng), "kind_two_votes.csv": two_votes(rng), "kind_lists.csv": lists(rng), "kind_contests.csv": contests(rng)}
    (OUT / "kind_planted.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    for name, planted in key.items():
        print(name, len(planted), "planted")
