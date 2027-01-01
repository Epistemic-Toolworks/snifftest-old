"""The voters-column check: the tables turnout.py's summary does not print. Study only; exploratory.
  python -I turnout_extra.py <data root> [--variant=noreg0]
Reads <data root>/_derived/turnout/ (or turnout_noreg0/), the frozen sweep's files.csv, and turnout_readers.csv beside
this script: one line per reader with the class of its voters figure, as read from the raw files on 19 December 2026:
  A     a count of people or of ballots handed out (signatures, voters who appeared, cards issued)
  B     a count or total of ballots equal to the file's valid plus invalid cells (it would rise with a sheet counted twice)
  C     something else
  none  the reader hands over no voters figure; the votes are set against registered
Prints: planted mistakes caught by class; the whole-run figure three ways (every file; class B left as it was before;
class B, C and registered-only left as before); what the marks cost, by mark and by what the reference cell holds; a
table by country. No polling station is named."""
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SLIPS = ["swap", "wrong row", "shift", "zero", "digit", "part", "half missing", "twice"]
COLS = ["planted", "pairs_at_poll", "any_at_poll", "after", "any_strict_at_poll", "after_strict"]
TESTED, REG = ["cannot_votes", "votes_far"], ["cannot_voters", "voters_far"]


def pool(js, kinds=None):
    a = dict.fromkeys(COLS, 0)
    for j in js:
        for kd, d in j["planted"].items():
            if kinds is None or kd in kinds:
                for k in COLS:
                    a[k] += d[k]
    return a


def line(title, js):
    if not js:
        print(f"{title}: no files"); return
    a, tw, hm = pool(js), pool(js, ["twice"]), pool(js, ["half missing"]); n = a["planted"]
    print(f"{title}: {len(js)} files, {sum(j['polls'] for j in js):,} rows, {n:,} planted | all eight: today's check {100 * a['pairs_at_poll'] / n:.0f}, before {100 * a['any_at_poll'] / n:.0f}, "
          f"after {100 * a['after'] / n:.0f} | twice {100 * tw['any_at_poll'] / tw['planted']:.0f} -> {100 * tw['after'] / tw['planted']:.0f} | "
          f"half missing {100 * hm['any_at_poll'] / hm['planted']:.0f} -> {100 * hm['after'] / hm['planted']:.0f}")


def main():
    root = Path(sys.argv[1]); out = root / "_derived" / ("turnout_noreg0" if "--variant=noreg0" in sys.argv else "turnout")
    cls = {r["reader"]: r["voters_class"] for r in csv.DictReader(open(HERE / "turnout_readers.csv", newline=""))}
    J = {}
    for f in sorted(out.glob("*/*.json")):
        j = json.loads(f.read_text()); j["class"] = f.parent.name; j["path"] = f
        j["vclass"] = "registered only" if j["reference"] != ["voters"] else cls.get(j["reader"], "not classed"); J[(j["class"], j["name"])] = j
    js = list(J.values())
    print(f"{out.name}: {len(js)} files, {len({j['reader'] for j in js})} readers, {len({j['name'].split('-')[0] for j in js})} countries; rows {sum(j['polls'] for j in js):,}, read {sum(j['polls_read'] for j in js):,}")
    print("\n-- planted mistakes caught in 100, by what the voters figure is")
    for c, words in (("A", "A: a count of people or of ballots handed out"), ("B", "B: a total of ballots equal to valid plus invalid"), ("C", "C: something else"),
                     ("not classed", "not classed"), ("registered only", "no voters figure: votes set against registered")):
        line(words, [j for j in js if j["vclass"] == c])
    line("every file with the columns", js)

    F = pd.read_csv(root / "_derived" / "sweep" / "summary" / "files.csv"); U = F[F.group.str.startswith("unseen")]

    def whole(d, skip, strict=False):
        n = b = a = 0.0
        for _, f in d.iterrows():
            j = J.get((f["class"], f["name"]))
            for s in SLIPS:
                k = f.get(f"n_{s}"); k = 0 if pd.isna(k) else float(k)
                if not k:
                    continue
                got = float(f[("any_strict_at_poll|" if strict else "any_at_poll|") + s]) * k; n += k; b += got
                a += j["planted"].get(s, {}).get("after_strict" if strict else "after", 0) if (j and not skip(j)) else got
        return f"{100 * b / n:.1f} -> {100 * a / n:.1f}"
    print("\n-- the whole run: every unseen file, files without the columns counted as before")
    for g, d in list(U.groupby("group")) + [("all four unseen groups", U)]:
        have = sum(1 for c, n in zip(d["class"], d["name"]) if (c, n) in J)
        print(f"{g}: {len(d)} files, {have} with the columns | every file {whole(d, lambda j: False)} | class B as before {whole(d, lambda j: j['vclass'] == 'B')} | "
              f"only class A gains {whole(d, lambda j: j['vclass'] != 'A')} | stricter rows rule, every file {whole(d, lambda j: False, True)}")
    print("by planted mistake, all four groups, every file / only class A gains:")
    for s in SLIPS:
        n = b = a = a2 = 0.0
        for _, f in U.iterrows():
            j = J.get((f["class"], f["name"])); k = f.get(f"n_{s}"); k = 0 if pd.isna(k) else float(k)
            if not k:
                continue
            got = float(f[f"any_at_poll|{s}"]) * k; n += k; b += got
            a += j["planted"].get(s, {}).get("after", 0) if j else got; a2 += j["planted"].get(s, {}).get("after", 0) if (j and j["vclass"] == "A") else got
        print(f"  {s}: {100 * b / n:.0f} -> {100 * a / n:.0f} / {100 * a2 / n:.0f}")

    print("\n-- what it costs in the files as published")
    read = sum(j["polls_read"] for j in js); rows = []; M = []
    for j in js:
        m = pd.read_csv(j["path"].with_name(j["name"] + "_marks.csv"))
        if not len(m):
            rows.append(dict(name=j["name"], vclass=j["vclass"], read=j["polls_read"], tested=0, reg=0, anym=0, tested_new=0, any_new=0)); continue
        new = ~m.earlier_check_marks_it.astype(bool).values
        te, rg = m[m.mark.isin(TESTED)], m[m.mark.isin(REG)]
        rows.append(dict(name=j["name"], vclass=j["vclass"], read=j["polls_read"], tested=te.i.nunique(), reg=len(set(rg.i) - set(te.i)), anym=m[m.mark.isin(TESTED + REG)].i.nunique(),
                         tested_new=m[m.mark.isin(TESTED) & new].i.nunique(), any_new=m[m.mark.isin(TESTED + REG) & new].i.nunique()))
        m["file"] = j["name"]; m["vclass"] = j["vclass"]; m["ref"] = np.where(j["reference"] == ["voters"], m.voters, m.registered); M.append(m)
    R = pd.DataFrame(rows); M = pd.concat(M); M["country"] = M.file.str.split("-").str[0]; R["country"] = R.name.str.split("-").str[0]
    st = lambda d: d.drop_duplicates(["file", "i"]).shape[0]
    print(f"read {read:,} | any of the four marks {R.anym.sum():,} = {1e4 * R.anym.sum() / read:.1f} in 10,000 (not marked by an earlier check {R.any_new.sum():,} = {1e4 * R.any_new.sum() / read:.1f}) | "
          f"the two marks the planted test uses {R.tested.sum():,} = {1e4 * R.tested.sum() / read:.1f} (new {R.tested_new.sum():,} = {1e4 * R.tested_new.sum() / read:.1f}) | the two registered marks add {R.reg.sum():,} = {1e4 * R.reg.sum() / read:.1f}")
    for mk in TESTED + REG:
        print(f"  {mk}: {st(M[M.mark == mk]):,} stations")
    for c, d in R.groupby("vclass"):
        print(f"  {c}: {len(d)} files, read {d.read.sum():,}, tested marks {1e4 * d.tested.sum() / max(d.read.sum(), 1):.1f} in 10,000, all four {1e4 * d.anym.sum() / max(d.read.sum(), 1):.1f}")
    R["t"] = 1e4 * R.tested / R.read.clip(lower=1); R["a"] = 1e4 * R.anym / R.read.clip(lower=1)
    print(f"by file, the two tested marks: middle {R.t.median():.1f}, three in four at or below {R.t.quantile(.75):.1f}, files above 100: {int((R.t > 100).sum())}, files with none: {int((R.tested == 0).sum())} | "
          f"all four: middle {R.a.median():.1f}, three in four at or below {R.a.quantile(.75):.1f}, files above 100: {int((R.a > 100).sum())}, files with none: {int((R.anym == 0).sum())}")
    cv = M[M.mark == "cannot_votes"].copy(); cv["ex"] = cv.valid_votes - cv.ref; top = cv.groupby(["file", "i"]).agg(ex=("ex", "max"), ref=("ref", "min")).reset_index()
    z = top[top.ref == 0]; nz = top[top.ref > 0]
    print(f"more votes than the reference: {len(top):,} stations in {top.file.nunique()} files; the reference cell is 0 at {len(z):,}; else the largest excess is 1 or 2 at {int((nz.ex <= 2).sum()):,}, "
          f"3 to 24 at {int(((nz.ex > 2) & (nz.ex < 25)).sum()):,}, 25 or more at {int((nz.ex >= 25).sum()):,}")
    cr = M[M.mark == "cannot_voters"].drop_duplicates(["file", "i"]); ex = cr.voters - cr.registered
    print(f"more voters than registered: {len(cr):,} stations in {cr.file.nunique()} files; registered is 0 at {int((cr.registered == 0).sum()):,}; else the excess is 1 or 2 at {int(((cr.registered > 0) & (ex <= 2)).sum()):,}, "
          f"3 to 24 at {int(((cr.registered > 0) & (ex > 2) & (ex < 25)).sum()):,}, 25 or more at {int(((cr.registered > 0) & (ex >= 25)).sum()):,}")
    g = R.groupby("country").agg(files=("name", "size"), read=("read", "sum"), tested=("tested", "sum"), all_four=("anym", "sum"))
    for mk in TESTED + REG:
        g[mk] = M[M.mark == mk].drop_duplicates(["file", "i"]).groupby("country").size()
    g = g.fillna(0).astype(int); g["tested_in_10000"] = (1e4 * g.tested / g["read"].clip(lower=1)).round(1); g["all_four_in_10000"] = (1e4 * g.all_four / g["read"].clip(lower=1)).round(1)
    pd.set_option("display.width", 250); print("\nby country:\n" + g.sort_values("read", ascending=False).to_string())
    R.drop(columns=["t", "a"]).to_csv(out / "files_by_mark.csv", index=False)


if __name__ == "__main__":
    main()
