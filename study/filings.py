"""Company filings: a first look at units slips with a known right answer. Study only; not in the page; not part
of the fixed vote test.
  python -I filings.py cache <data root> <quarter> [<quarter> ...]     e.g. 2024q1 2024q2
  python -I filings.py run   <data root> <quarter> [<quarter> ...]
  python -I filings.py extra <data root>                               the added look (exploratory), after run
The data are the SEC's Financial Statement Data Sets, kept zipped in <data root>/us-sec-fsds/ and read in memory.
Every definition used here was fixed in <data root>/us-sec-fsds/PLAN.md before any result was computed:
  a figure = company + tag + period end + duration + unit (no segment, standard tags, value not 0);
  a pair   = the same figure in two filings of the company; a units slip = the two differ by 10^3, 10^6 or 10^9;
  the check = this figure against the same tag one period earlier, set beside the filing's other figures, plus
              total assets against total liabilities and equity.
A mark means "check this". Lists with company names are written only under <data root>/_derived/filings/."""
import csv
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A")
KS = (3, 6, 9, -3, -6, -9)          # units slips
KT = (1, 2, -1, -2)                 # ten- and hundred-fold: reported apart
SLIP_TOL = np.log10(1.02)           # "within 2 in 100"
FINE_TOL = 0.005                    # "within 5 in 1,000"
MARK_TOL = 0.05                     # the check: d within 0.05 of k
MIN_OTHERS = 5                      # the filing's other figures needed for a median
KEY = ["cik", "tag", "ddate", "qtrs", "uom"]


def cache(root, q):
    zp = root / "us-sec-fsds" / f"{q}.zip"
    der = root / "_derived" / "filings"; der.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        with z.open("sub.txt") as f:
            sub = pd.read_csv(f, sep="\t", dtype=str, quoting=csv.QUOTE_NONE, encoding="utf-8", encoding_errors="replace",
                              usecols=["adsh", "cik", "name", "sic", "form", "period", "fy", "fp", "filed"])
        sub = sub[sub.form.isin(FORMS)].copy()
        sub.to_parquet(der / f"sub_{q}.parquet", index=False)
        s = sub.set_index("adsh")
        parts, rows, kept = [], 0, 0
        with z.open("num.txt") as f:
            for ch in pd.read_csv(f, sep="\t", dtype=str, quoting=csv.QUOTE_NONE, encoding="utf-8", encoding_errors="replace",
                                  usecols=["adsh", "tag", "version", "ddate", "qtrs", "uom", "segments", "coreg", "value"], chunksize=400_000):
                rows += len(ch)
                ch = ch[ch.segments.isna() & ch.coreg.isna() & ch.adsh.isin(s.index) & ch.value.notna()]
                o = pd.DataFrame({"cik": s.cik.reindex(ch.adsh).astype("int64").values, "adsh": ch.adsh.values, "form": s.form.reindex(ch.adsh).values,
                                  "filed": s.filed.reindex(ch.adsh).astype("int32").values, "fy": s.fy.reindex(ch.adsh).values, "fp": s.fp.reindex(ch.adsh).values,
                                  "tag": ch.tag.values, "version": ch.version.values, "ddate": ch.ddate.astype("int32").values,
                                  "qtrs": ch.qtrs.astype("int16").values, "uom": ch.uom.values, "value": ch.value.astype("float64").values})
                kept += len(o); parts.append(o)
    out = pd.concat(parts, ignore_index=True)
    for c in ("adsh", "form", "fy", "fp", "tag", "version", "uom"):
        out[c] = out[c].astype("category")
    out.to_parquet(der / f"slim_{q}.parquet", index=False)
    print(q, "filings", len(sub), "| rows in num", rows, "| kept (no segment, no co-registrant, these forms)", kept, flush=True)


def kind_of(uom):
    u = str(uom)
    if "/" in u:
        return "per-share" if "shares" in u.lower() else "other"
    if u.lower() == "shares":
        return "shares"
    return "money" if (len(u) == 3 and u.isalpha() and u.isupper()) else "other"


def near_k(x, ks, tol):
    """x: log10 ratios. Returns the k in ks that x is within tol of, else 0."""
    k = np.zeros(len(x), dtype=np.int8)
    for kk in ks:
        k[np.abs(x - kk) <= tol] = kk
    return k


def loo_median(d, grp):
    """For each element, the median of the other elements of its group (NaN where the others are fewer than MIN_OTHERS)."""
    order = np.lexsort((d, grp)); g = grp[order]; x = d[order]
    start = np.r_[0, np.flatnonzero(g[1:] != g[:-1]) + 1]; n = np.diff(np.r_[start, len(g)])
    s = np.repeat(start, n); nn = np.repeat(n, n); p = np.arange(len(g)) - s; m = nn - 1

    def at(t):                       # element t of the group with element p taken out
        return x[np.clip(s + np.where(p > t, t, t + 1), 0, len(x) - 1)]
    odd = (m % 2 == 1); t1 = np.where(odd, (m - 1) // 2, m // 2 - 1); t2 = np.where(odd, (m - 1) // 2, m // 2)
    med = np.where(m >= MIN_OTHERS, (at(np.maximum(t1, 0)) + at(np.maximum(t2, 0))) / 2, np.nan)
    out = np.empty(len(d)); out[order] = med
    return out


def run(root, quarters):
    der = root / "_derived" / "filings"
    N = pd.concat([pd.read_parquet(der / f"slim_{q}.parquet") for q in quarters], ignore_index=True)
    for c in ("adsh", "tag", "version", "uom", "form"):
        N[c] = N[c].astype(str)
    R = {"quarters": list(quarters), "rows_read": int(len(N)), "filings": int(N.adsh.nunique()), "companies": int(N.cik.nunique())}
    custom = N.version == N.adsh
    R["rows_custom_tags_left_out"] = int(custom.sum()); R["rows_value_0_left_out"] = int(((N.value == 0) & ~custom).sum())
    N = N[~custom & (N.value != 0)].drop(columns=["version", "fy", "fp"])
    N["amend"] = N.form.str.endswith("/A")
    N = N.sort_values(["adsh", "tag", "ddate", "qtrs", "uom"], kind="stable").reset_index(drop=True)
    dup = N.duplicated(["adsh", "tag", "ddate", "qtrs", "uom"], keep="first")      # the same tag in two taxonomy versions in one filing
    R["rows_repeated_in_one_filing_dropped"] = int(dup.sum())
    N = N[~dup].reset_index(drop=True)
    R["figures_rows_used"] = int(len(N))

    # ---- the check, on every row of every filing that is not an amendment (PLAN 3) ----
    N = N.sort_values(["adsh", "tag", "qtrs", "uom", "ddate"], kind="stable").reset_index(drop=True)
    same = (N.adsh.values[1:] == N.adsh.values[:-1]) & (N.tag.values[1:] == N.tag.values[:-1]) & (N.qtrs.values[1:] == N.qtrs.values[:-1]) & (N.uom.values[1:] == N.uom.values[:-1])
    earlier = np.full(len(N), np.nan); earlier[1:][same] = N.value.values[:-1][same]
    N["earlier"] = earlier; N["earlier_from"] = np.where(np.isnan(earlier), "", "same filing")
    need = N.index[np.isnan(earlier) & ~N.amend.values]
    A = N[["cik", "tag", "qtrs", "uom", "ddate", "filed", "value"]].rename(columns={"ddate": "e_ddate", "filed": "e_filed", "value": "e_value"})
    got = []
    for part in range(8):                                   # in parts, to keep the join small
        r = N.loc[need, ["cik", "tag", "qtrs", "uom", "ddate", "filed"]]; r = r[r.cik % 8 == part]
        if not len(r):
            continue
        j = r.reset_index().merge(A[A.cik % 8 == part], on=["cik", "tag", "qtrs", "uom"])
        j = j[(j.e_filed < j.filed) & (j.e_ddate < j.ddate)]
        j = j.sort_values(["index", "e_ddate", "e_filed"]).groupby("index").tail(1)   # nearest earlier period, then the most recent earlier filing
        got.append(j[["index", "e_value"]])
    if got:
        got = pd.concat(got)
        N.loc[got["index"].values, "earlier"] = got.e_value.values; N.loc[got["index"].values, "earlier_from"] = "earlier filing"
    ok = N.earlier.notna().values & ~N.amend.values
    draw = np.full(len(N), np.nan); draw[ok] = np.log10(np.abs(N.value.values[ok]) / np.abs(N.earlier.values[ok]))
    gid = pd.factorize(N.adsh.values)[0]
    med = np.full(len(N), np.nan); med[ok] = loo_median(draw[ok], gid[ok])
    N["few_others"] = np.isnan(med) & ok
    d = draw - np.where(np.isnan(med), 0.0, med)
    N["d"] = d
    N["mark_tag"] = near_k(np.where(ok, d, 0.0), KS, MARK_TOL)
    # second opinion two: total assets against total liabilities and equity
    a = N[(N.tag == "Assets") & (N.qtrs == 0) & ~N.amend][["adsh", "ddate", "uom", "value"]].reset_index()
    l = N[(N.tag == "LiabilitiesAndStockholdersEquity") & (N.qtrs == 0) & ~N.amend][["adsh", "ddate", "uom", "value"]].reset_index()
    al = a.merge(l, on=["adsh", "ddate", "uom"], suffixes=("_a", "_l"))
    al["k"] = near_k(np.log10(np.abs(al.value_a.values) / np.abs(al.value_l.values)), KS, MARK_TOL)
    N["mark_bs"] = 0
    hit = al[al.k != 0]
    N.loc[hit.index_a.values, "mark_bs"] = hit.k.values; N.loc[hit.index_l.values, "mark_bs"] = hit.k.values
    N["marked"] = (N.mark_tag != 0) | (N.mark_bs != 0)
    N["checkable"] = ok | N.index.isin(al.index_a.values) | N.index.isin(al.index_l.values)
    R["balance_pairs_assets_vs_liabilities_and_equity"] = int(len(al)); R["balance_pairs_marked"] = int(len(hit))

    # ---- pairs (PLAN 1, 2) ----
    N["fig"] = N.groupby(KEY, sort=False).ngroup()
    N = N.sort_values(["fig", "filed", "amend", "adsh"], kind="stable").reset_index(drop=True)
    g = N.groupby("fig", sort=False)
    nfil = g.adsh.transform("size").values
    first = N[~N.duplicated("fig", keep="first")].set_index("fig"); last = N[~N.duplicated("fig", keep="last")].set_index("fig")
    F = pd.DataFrame({"n_filings": first.index.map(pd.Series(nfil, index=N.fig.values).groupby(level=0).first()),
                      "first_amend": first.amend, "v1": first.value, "v2": last.value.reindex(first.index), "filed1": first.filed,
                      "filed2": last.filed.reindex(first.index), "adsh1": first.adsh, "adsh2": last.adsh.reindex(first.index),
                      "amend2": last.amend.reindex(first.index), "cik": first.cik, "tag": first.tag, "ddate": first.ddate, "qtrs": first.qtrs, "uom": first.uom,
                      "checkable1": first.checkable, "marked1": first.marked, "mark_tag1": first.mark_tag, "mark_bs1": first.mark_bs, "from1": first.earlier_from,
                      "few1": first.few_others, "d1": first.d,
                      "checkable2": last.checkable.reindex(first.index), "marked2": last.marked.reindex(first.index), "d2": last.d.reindex(first.index)})
    F["kind"] = F.uom.map(kind_of)
    R["figures"] = int(len(F)); R["figures_whose_earliest_filing_is_an_amendment_dropped"] = int(F.first_amend.sum())
    F = F[~F.first_amend]
    one = F.n_filings == 1
    P = F[~one].copy()
    lr = np.log10(np.abs(P.v1.values) / np.abs(P.v2.values)); same_sign = np.sign(P.v1.values) == np.sign(P.v2.values)
    fine = np.abs(P.v1.values - P.v2.values) <= FINE_TOL * np.abs(P.v2.values)
    ks = np.where(same_sign & ~fine, near_k(lr, KS, SLIP_TOL), 0); kt = np.where(same_sign & ~fine & (ks == 0), near_k(lr, KT, SLIP_TOL), 0)
    P["truth"] = np.where(fine, "confirmed fine", np.where(ks != 0, "units slip", np.where(kt != 0, "ten- or hundred-fold", "restated or reclassified")))
    P["k"] = ks + kt
    P["opposite_sign_same_size"] = ~same_sign & (np.abs(np.abs(P.v1.values) - np.abs(P.v2.values)) <= FINE_TOL * np.abs(P.v2.values))
    F["truth"] = "never reported again"; F.loc[P.index, "truth"] = P.truth
    R["figures_reported_once_only"] = int(one.sum()); R["pairs"] = int(len(P))
    R["pairs_by_truth"] = {k: int(v) for k, v in P.truth.value_counts().items()}
    R["pairs_restated_that_are_only_a_change_of_sign"] = int(P.opposite_sign_same_size.sum())

    # ---- slips: which side, how long, did the check mark it ----
    S = P[P.truth == "units slip"].copy()
    rows = N[N.fig.isin(S.index)]
    side, days, n3 = {}, {}, {}
    for fig, t in rows.groupby("fig", sort=False):
        v1, v2 = t.value.iloc[0], t.value.iloc[-1]
        like1 = int((np.abs(t.value.values - v1) <= FINE_TOL * abs(v1)).sum()); like2 = int((np.abs(t.value.values - v2) <= FINE_TOL * abs(v2)).sum())
        n3[fig] = len(t)
        side[fig] = "not known" if len(t) < 3 or like1 == like2 else ("first" if like2 > like1 else "later")
        agree = t[np.abs(t.value.values - v2) <= FINE_TOL * abs(v2)]
        days[fig] = int((pd.to_datetime(str(agree.filed.iloc[0]), format="%Y%m%d") - pd.to_datetime(str(t.filed.iloc[0]), format="%Y%m%d")).days)
    S["wrong_side"] = pd.Series(side); S["filings_with_the_figure"] = pd.Series(n3); S["days_to_the_other_value"] = pd.Series(days)

    def tab(col):
        return {str(k): int(v) for k, v in S[col].value_counts().sort_index().items()}
    R["slips"] = {"n": int(len(S)), "companies": int(S.cik.nunique()), "filings_first": int(S.adsh1.nunique()), "by_k": tab("k"), "by_kind": tab("kind"),
                  "wrong_side": tab("wrong_side"),
                  "first_value_checkable": int(S.checkable1.sum()), "first_value_marked": int(S.marked1.sum()),
                  "first_value_not_marked_no_earlier_value": int((~S.checkable1).sum()), "first_value_compared_not_marked": int((S.checkable1 & ~S.marked1).sum()),
                  "later_value_in_an_amendment(check not run)": int(S.amend2.sum()),
                  "later_value_checkable": int((S.checkable2 & ~S.amend2).sum()), "later_value_marked": int((S.marked2 & ~S.amend2).sum()),
                  "either_marked": int((S.marked1 | (S.marked2 & ~S.amend2)).sum()),
                  "days_to_the_other_value": {"median": float(S.days_to_the_other_value.median()) if len(S) else None,
                                              "min": int(S.days_to_the_other_value.min()) if len(S) else None, "max": int(S.days_to_the_other_value.max()) if len(S) else None}}
    for sd in ("first", "later", "not known"):
        s = S[S.wrong_side == sd]
        R["slips"][f"side_{sd}"] = {"n": int(len(s)), "first_value_marked": int(s.marked1.sum()), "later_value_marked": int((s.marked2 & ~s.amend2).sum())}
    # a slip in one filing usually touches many figures at once: count by filing pair too
    R["slips"]["by_pair_of_filings"] = {"pairs_of_filings": int(S.groupby(["adsh1", "adsh2"]).ngroups),
                                         "with_any_figure_marked_in_first": int(S.groupby(["adsh1", "adsh2"]).marked1.any().sum()),
                                         "with_any_figure_marked_either": int((S.assign(e=S.marked1 | (S.marked2 & ~S.amend2)).groupby(["adsh1", "adsh2"]).e.any()).sum()),
                                         "figures_per_pair_median": float(S.groupby(["adsh1", "adsh2"]).size().median()) if len(S) else None}
    T = P[P.truth == "ten- or hundred-fold"]
    R["ten_or_hundred_fold"] = {"n": int(len(T)), "by_k": {str(k): int(v) for k, v in T.k.value_counts().sort_index().items()},
                                "by_kind": {str(k): int(v) for k, v in T.kind.value_counts().items()}}

    # ---- marks: on every figure in its first held filing ----
    C = F[F.checkable1]
    R["first_held_figures"] = {"n": int(len(F)), "check_could_run": int(len(C)), "marked": int(C.marked1.sum()),
                               "marks_per_10000": round(1e4 * C.marked1.mean(), 2),
                               "marked_by_truth": {k: int(v) for k, v in C[C.marked1].truth.value_counts().items()},
                               "marked_by_which_opinion": {"earlier period": int(((C.mark_tag1 != 0) & (C.mark_bs1 == 0)).sum()),
                                                           "assets against liabilities and equity": int(((C.mark_bs1 != 0) & (C.mark_tag1 == 0)).sum()), "both": int(((C.mark_bs1 != 0) & (C.mark_tag1 != 0)).sum())},
                               "marked_by_kind": {k: int(v) for k, v in C[C.marked1].kind.value_counts().items()},
                               "marked_filings": int(C[C.marked1].adsh1.nunique()), "filings_checked": int(C.adsh1.nunique()),
                               "checked_by_truth": {k: int(v) for k, v in C.truth.value_counts().items()},
                               "earlier_value_from": {k: int(v) for k, v in C.from1.value_counts().items()},
                               "fewer_than_five_other_figures(median taken as 0)": int(C.few1.sum())}
    cf = C[C.truth == "confirmed fine"]
    R["confirmed_fine_marked"] = {"n": int(len(cf)), "marked": int(cf.marked1.sum()), "per_10000": round(1e4 * cf.marked1.mean(), 2) if len(cf) else None}
    # every row of every filing that is not an amendment (first held or not)
    allrows = N[~N.amend & N.checkable]
    R["all_rows_checked"] = {"n": int(len(allrows)), "marked": int(allrows.marked.sum()), "marks_per_10000": round(1e4 * allrows.marked.mean(), 2)}

    (der / "result.json").write_text(json.dumps(R, indent=1))
    N[["fig", "cik", "adsh", "tag", "ddate", "qtrs", "uom", "value", "amend", "filed", "marked"]].to_parquet(der / "rows.parquet", index=False)
    F[["n_filings", "adsh1", "adsh2", "amend2", "v1", "v2", "cik", "tag", "ddate", "qtrs", "uom", "kind", "truth", "marked1", "marked2", "checkable1"]].to_parquet(der / "figures.parquet")
    names = pd.concat([pd.read_parquet(der / f"sub_{q}.parquet")[["cik", "name", "sic"]] for q in quarters]).drop_duplicates("cik")
    names["cik"] = names.cik.astype("int64")
    S.reset_index().merge(names, on="cik", how="left").to_csv(der / "slips_with_names.csv", index=False)
    C[C.marked1].reset_index().merge(names, on="cik", how="left").to_csv(der / "marked_first_held_with_names.csv", index=False)
    T.reset_index().merge(names, on="cik", how="left").to_csv(der / "tenfold_with_names.csv", index=False)
    print(json.dumps(R, indent=1))


ID_TOL = 0.15


def extra(root):
    """The added look (PLAN.md, dated line): other figures in the same filing as a second opinion. Exploratory: chosen
    after the first result. Reads what `run` wrote; changes nothing of it."""
    der = root / "_derived" / "filings"
    N = pd.read_parquet(der / "rows.parquet").reset_index(drop=True); F = pd.read_parquet(der / "figures.parquet")
    N["row"] = N.index; Nn = N[~N.amend]

    def pick(tag, instant):
        t = Nn[(Nn.tag == tag) & ((Nn.qtrs == 0) if instant else (Nn.qtrs > 0))]
        return t[["adsh", "ddate", "qtrs", "uom", "value", "row"]]
    iss, out = pick("CommonStockSharesIssued", True), pick("CommonStockSharesOutstanding", True)
    w = pick("WeightedAverageNumberOfSharesOutstandingBasic", False)
    wmax = w.sort_values(["adsh", "ddate", "qtrs"]).drop_duplicates(["adsh", "ddate"], keep="last")        # the longest period ending on the date
    par, csv_ = pick("CommonStockParOrStatedValuePerShare", True), pick("CommonStockValue", True)
    ni, eps = pick("NetIncomeLoss", False), pick("EarningsPerShareBasic", False)
    mark = np.zeros(len(N), bool); part = np.zeros(len(N), bool); which = {}

    def note(name, j, lr, cols):
        k = near_k(lr, KS, ID_TOL)
        for c in cols:
            part[j[c].values] = True; mark[j[c].values[k != 0]] = True
        which[name] = {"comparisons": int(len(j)), "marked": int((k != 0).sum()), "filings_marked": int(j.adsh[k != 0].nunique())}

    j = iss.merge(out, on=["adsh", "ddate", "uom"], suffixes=("_a", "_b")); note("A1 issued against outstanding", j, np.log10(np.abs(j.value_a / j.value_b)), ["row_a", "row_b"])
    for nm, t in (("A2 issued against weighted average", iss), ("A2 outstanding against weighted average", out)):
        j = t.merge(wmax, on=["adsh", "ddate", "uom"], suffixes=("_a", "_b")); note(nm, j, np.log10(np.abs(j.value_a / j.value_b)), ["row_a", "row_b"])
    j = csv_.merge(par, on=["adsh", "ddate"], suffixes=("_v", "_p")).merge(iss[["adsh", "ddate", "value", "row"]].rename(columns={"value": "value_i", "row": "row_i"}), on=["adsh", "ddate"])
    j = j[[str(p).startswith(str(v)) for v, p in zip(j.uom_v, j.uom_p)]]
    note("B common stock value against par times issued", j, np.log10(np.abs(j.value_v / (j.value_p * j.value_i))), ["row_v", "row_p", "row_i"])
    j = ni.merge(w, on=["adsh", "ddate", "qtrs"], suffixes=("_n", "_w")).merge(eps[["adsh", "ddate", "qtrs", "value", "row"]].rename(columns={"value": "value_e", "row": "row_e"}), on=["adsh", "ddate", "qtrs"])
    note("C net income over shares against earnings per share", j, np.log10(np.abs((j.value_n / j.value_w) / j.value_e)), ["row_n", "row_w", "row_e"])
    N["idmark"] = mark; N["idpart"] = part
    f1 = F.reset_index()[["fig", "adsh1"]].merge(N[["fig", "adsh", "idmark", "idpart"]], left_on=["fig", "adsh1"], right_on=["fig", "adsh"], how="left").set_index("fig")
    f2 = F.reset_index()[["fig", "adsh2"]].merge(N[["fig", "adsh", "idmark", "idpart", "amend"]], left_on=["fig", "adsh2"], right_on=["fig", "adsh"], how="left").set_index("fig")
    F["id1"] = f1.idmark.reindex(F.index).fillna(False).astype(bool); F["part1"] = f1.idpart.reindex(F.index).fillna(False).astype(bool)
    later_ok = (F.n_filings > 1) & ~F.amend2.astype(bool)
    F["id2"] = f2.idmark.reindex(F.index).fillna(False).astype(bool) & later_ok; F["part2"] = f2.idpart.reindex(F.index).fillna(False).astype(bool) & later_ok
    S = F[F.truth == "units slip"]; fine = F[F.truth == "confirmed fine"]
    X = {"exploratory": "chosen after the first result (PLAN.md, dated line 19 December 2026)", "tolerance": ID_TOL, "comparisons": which,
         "filings_not_amendments": int(Nn.adsh.nunique()), "filings_with_any_comparison": int(N[N.idpart].adsh.nunique()), "filings_with_any_mark": int(N[N.idmark].adsh.nunique()),
         "figures_marked": int(mark.sum()),
         "slips": {"n": int(len(S)), "first_value_in_a_comparison": int(S.part1.sum()), "first_value_marked": int(S.id1.sum()),
                   "later_value_in_a_comparison": int(S.part2.sum()), "later_value_marked": int(S.id2.sum()), "either_marked": int((S.id1 | S.id2).sum()),
                   "marked_in_first_only (first looks wrong)": int((S.id1 & ~S.id2).sum()), "marked_in_later_only (later looks wrong)": int((S.id2 & ~S.id1).sum()), "both": int((S.id1 & S.id2).sum()),
                   "by_kind_first_marked": {k: int(v) for k, v in S[S.id1].kind.value_counts().items()},
                   "pairs_of_filings": int(S.groupby(["adsh1", "adsh2"]).ngroups),
                   "pairs_with_any_figure_marked_in_first": int(S.groupby(["adsh1", "adsh2"]).id1.any().sum()),
                   "pairs_with_any_figure_marked_in_later": int(S.groupby(["adsh1", "adsh2"]).id2.any().sum()),
                   "with_first_check_too: marked on the first filing day by either check": int((S.id1 | S.marked1.astype(bool)).sum()),
                   "with_first_check_too: marked on either filing day by either check": int((S.id1 | S.id2 | S.marked1.astype(bool) | (S.marked2.astype(bool) & ~S.amend2.astype(bool))).sum())},
         "confirmed_fine": {"n": int(len(fine)), "in_a_comparison": int(fine.part1.sum()), "marked": int(fine.id1.sum()),
                            "per_10000_in_a_comparison": round(1e4 * fine.id1.sum() / max(1, fine.part1.sum()), 2)},
         "first_held_marked_by_truth": {k: int(v) for k, v in F[F.id1].truth.value_counts().items()}}
    (der / "result_extra.json").write_text(json.dumps(X, indent=1))
    names = pd.concat([pd.read_parquet(p)[["cik", "name", "sic"]] for p in sorted(der.glob("sub_*.parquet"))]).drop_duplicates("cik"); names["cik"] = names.cik.astype("int64")
    F[F.id1 | F.id2].reset_index().merge(names, on="cik", how="left").to_csv(der / "identity_marked_with_names.csv", index=False)
    print(json.dumps(X, indent=1))


if __name__ == "__main__":
    mode, root, quarters = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
    if mode == "cache":
        for q in quarters:
            cache(root, q)
    elif mode == "run":
        run(root, quarters)
    elif mode == "extra":
        extra(root)
    else:
        sys.exit(__doc__)
