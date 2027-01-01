"""Company filings, second look: the years a company later changed, and a published warning score beside them.
Study only; exploratory; not in the page; not part of the fixed vote test. Every definition is in
<data root>/us-sec-fsds/PLAN_changed_years.md, written before any result.
  python -I filings_annual.py fetch <data root> <user agent for sec.gov> [<first quarter> <last quarter>]
  python -I filings_annual.py run   <data root>
  python -I filings_annual.py cases <data root> <csv: case name,cik>      the known cases, after run
fetch: for each quarter, the SEC's zip is fetched (one request at a time; skipped if the quarter is already cut
       down), the annual reports' headline figures are cut out into <data root>/_derived/filings_annual/, the zip's
       size and sha256 are written to us-sec-fsds/SOURCE_annual.txt, and the zip is deleted (2024q1 and 2024q2,
       held from the first look, are kept).
run:   the comparison and the score. Lists with company names are written only under _derived/filings_annual/.
A mark means "worth a look". Nothing here says why a number moved or that anyone did anything wrong."""
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{q}.zip"
FORMS = ("10-K", "10-KT", "20-F", "40-F", "10-K/A", "10-KT/A", "20-F/A", "40-F/A", "10-K405", "10-KSB")
REV = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax"]
COGS = ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"]
DEP = ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet", "Depreciation"]
TAGS = REV + COGS + DEP + [
    "Assets", "Liabilities", "LiabilitiesAndStockholdersEquity", "StockholdersEquity",
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "NetIncomeLoss", "ProfitLoss",
    "NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    "OperatingIncomeLoss", "RetainedEarningsAccumulatedDeficit", "CashAndCashEquivalentsAtCarryingValue",
    "AccountsReceivableNetCurrent", "AssetsCurrent", "LiabilitiesCurrent", "PropertyPlantAndEquipmentNet", "GrossProfit",
    "SellingGeneralAndAdministrativeExpense", "LongTermDebtNoncurrent", "LongTermDebt", "InventoryNet",
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    # the same headline figures as foreign filers tag them (ifrs-full)
    "Equity", "Revenue", "CashFlowsFromUsedInOperatingActivities", "CurrentAssets", "CurrentLiabilities"]


def quarters(a, b):
    y, q = int(a[:4]), int(a[5]); out = []
    while (y, q) <= (int(b[:4]), int(b[5])):
        out.append(f"{y}q{q}"); q += 1
        if q == 5:
            y, q = y + 1, 1
    return out


def cut(zp, der, q):
    with zipfile.ZipFile(zp) as z:
        with z.open("sub.txt") as f:
            sub = pd.read_csv(f, sep="\t", dtype=str, quoting=csv.QUOTE_NONE, encoding="utf-8", encoding_errors="replace",
                              usecols=["adsh", "cik", "name", "sic", "countryba", "form", "period", "fy", "fp", "filed", "prevrpt"])
        sub = sub[sub.form.isin(FORMS)].copy()
        ok = set(sub.adsh); tags = set(TAGS); parts, rows = [], 0
        with z.open("num.txt") as f:
            for ch in pd.read_csv(f, sep="\t", dtype=str, quoting=csv.QUOTE_NONE, encoding="utf-8", encoding_errors="replace",
                                  usecols=["adsh", "tag", "version", "ddate", "qtrs", "uom", "segments", "coreg", "value"], chunksize=400_000):
                rows += len(ch)
                ch = ch[ch.segments.isna() & ch.coreg.isna() & ch.value.notna() & ch.tag.isin(tags) & ch.adsh.isin(ok) & ch.qtrs.isin(["0", "4"]) & (ch.version != ch.adsh)]
                parts.append(pd.DataFrame({"adsh": ch.adsh.values, "tag": ch.tag.values, "ddate": ch.ddate.astype("int32").values, "qtrs": ch.qtrs.astype("int8").values,
                                           "uom": ch.uom.values, "value": ch.value.astype("float64").values}))
    num = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["adsh", "tag", "ddate", "qtrs", "uom", "value"])
    sub.to_parquet(der / f"sub_{q}.parquet", index=False); num.to_parquet(der / f"num_{q}.parquet", index=False)
    return len(sub), rows, len(num)


def fetch(root, agent, first, last):
    src = root / "us-sec-fsds"; der = root / "_derived" / "filings_annual"; der.mkdir(parents=True, exist_ok=True)
    for q in quarters(first, last):
        if (der / f"num_{q}.parquet").exists():
            continue
        zp = src / f"{q}.zip"; fetched = False; t0 = time.time()
        try:
            if not zp.exists():
                if shutil.disk_usage(root).free < 1.0e9:
                    print("under 1 GB free: stopped", flush=True); break
                r = subprocess.run(["curl", "-s", "-m", "900", "-A", agent, "-o", str(zp), "-w", "%{http_code}", URL.format(q=q)], capture_output=True, text=True)
                if r.stdout.strip() != "200":
                    zp.unlink(missing_ok=True); raise RuntimeError(f"the SEC answered {r.stdout.strip()}")
                fetched = True
                h = hashlib.sha256(zp.read_bytes()).hexdigest()
                with open(src / "SOURCE_annual.txt", "a") as f:
                    f.write(f"{q}.zip  {URL.format(q=q)}  {zp.stat().st_size:,} bytes  sha256 {h}  fetched {time.strftime('%Y-%m-%d %H:%M')}, cut down, then deleted\n")
                time.sleep(1.0)
            a, b, c = cut(zp, der, q)
            print(q, "annual filings", a, "| rows in num", b, "| kept", c, "|", round(time.time() - t0), "s", flush=True)
        except Exception as e:                                                           # say it and go on to the next quarter
            print(q, "FAILED", repr(e)[:200], flush=True)
        finally:
            if fetched:
                zp.unlink(missing_ok=True)
    print("quarters cut down:", len(list(der.glob("num_*.parquet"))), flush=True)


SLIP_TOL = np.log10(1.02)
BANDS = (0.01, 0.05, 0.10, 0.20, 0.50)
CUT = -1.78
NI = ["NetIncomeLoss", "ProfitLoss"]
EQ = ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "Equity"]
CFO = ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations", "CashFlowsFromUsedInOperatingActivities"]
LTD = ["LongTermDebtNoncurrent", "LongTermDebt"]
HEAD = {"net income": NI, "equity": EQ, "total assets": ["Assets"], "revenue": REV + ["Revenue"], "cash from operations": CFO}


def load(root):
    der = root / "_derived" / "filings_annual"
    sub = pd.concat([pd.read_parquet(f) for f in sorted(der.glob("sub_*.parquet"))], ignore_index=True)
    num = pd.concat([pd.read_parquet(f) for f in sorted(der.glob("num_*.parquet"))], ignore_index=True)
    sub = sub[sub.period.notna()].drop_duplicates("adsh").copy()
    sub["cik"] = sub.cik.astype("int64"); sub["period"] = sub.period.astype("int32"); sub["filed"] = sub.filed.astype("int32")
    sub["amend"] = sub.form.str.endswith("/A")
    num = num.drop_duplicates(["adsh", "tag", "ddate", "qtrs", "uom"])
    return sub, num


def months(d):
    d = np.asarray(d, dtype="int64"); return (d // 10000) * 12 + (d // 100) % 100


def first_of(wide, tags):
    """the first of these tags that is present, column by column"""
    out = pd.Series(np.nan, index=wide.index)
    for t in tags:
        if t in wide:
            out = out.fillna(wide[t])
    return out


def run(root):
    der = root / "_derived" / "filings_annual"; sub, num = load(root)
    quarters_read = len(list(der.glob("num_*.parquet")))
    # the report for each year: the earliest-filed annual report with that year end, amendments left out
    orig = sub[~sub.amend].sort_values(["cik", "period", "filed", "adsh"]).drop_duplicates(["cik", "period"]).copy()
    orig["next_adsh"] = orig.groupby("cik").adsh.shift(-1); orig["next_period"] = orig.groupby("cik").period.shift(-1)
    amend = sub[sub.amend].sort_values(["cik", "period", "filed"]).drop_duplicates(["cik", "period"])[["cik", "period", "adsh"]].rename(columns={"adsh": "amend_adsh"})
    orig = orig.merge(amend, on=["cik", "period"], how="left")
    res = {"quarters_read": quarters_read, "annual_filings": int(len(sub)), "amendments": int(sub.amend.sum()), "companies": int(sub.cik.nunique()),
           "company_years_with_a_report": int(len(orig)), "company_years_with_a_next_report": int(orig.next_adsh.notna().sum())}
    key = ["tag", "ddate", "qtrs", "uom"]
    n1 = num.merge(orig[["adsh", "cik", "period", "next_adsh", "amend_adsh", "name", "sic", "form", "filed"]], on="adsh")
    # --- part 1: the year's figures, first value and later value
    f = n1[n1.ddate == n1.period].rename(columns={"value": "first"})
    l = num.rename(columns={"adsh": "next_adsh", "value": "later"})
    pairs = f.merge(l, on=["next_adsh"] + key)
    am = num.rename(columns={"adsh": "amend_adsh", "value": "amended"})
    pairs = pairs.merge(am, on=["amend_adsh"] + key, how="left")
    res["figures_with_a_first_and_a_later_value"] = int(len(pairs))
    with np.errstate(divide="ignore", invalid="ignore"):
        lr = np.log10(np.abs(pairs.later.values) / np.abs(pairs["first"].values))
    slip = np.zeros(len(pairs), bool)
    for k in (3, 6, 9, -3, -6, -9):
        slip |= np.abs(lr - k) <= SLIP_TOL
    res["units_slips_set_aside"] = int(slip.sum()); pairs = pairs[~slip].copy()
    big = np.maximum(pairs["first"].abs(), pairs.later.abs()).replace(0, np.nan)
    pairs["size"] = ((pairs.later - pairs["first"]) / big).fillna(0.0)
    pairs["changed"] = pairs.later != pairs["first"]
    res["figures_changed"] = int(pairs.changed.sum())
    tab = {}
    for label, tags in HEAD.items():
        p = pairs[pairs.tag.isin(tags)].copy(); p["rank"] = p.tag.map({t: i for i, t in enumerate(tags)})
        p = p.sort_values("rank").drop_duplicates(["cik", "period"])                       # one tag per company-year, in the order given
        row = {"company_years": int(len(p)), "changed": int(p.changed.sum()), "lower": int((p["size"] < 0).sum()), "higher": int((p["size"] > 0).sum())}
        for b in BANDS:
            row[f"lower_by_{int(b * 100)}_in_100_or_more"] = int((p["size"] <= -b).sum()); row[f"higher_by_{int(b * 100)}_in_100_or_more"] = int((p["size"] >= b).sum())
        tab[label] = row; HEAD_P[label] = p
    res["headline_figures"] = tab
    # --- a year lowered a lot (PLAN): net income lower by 10 in 100 of its first size and a million, or equity by 5 in 100 and a million
    def low(p, share):
        d = p["first"] - p.later
        return p[(p.uom == "USD") & (d >= share * p["first"].abs()) & (d >= 1e6)][["cik", "period"]]
    lowered = pd.concat([low(HEAD_P["net income"], 0.10).assign(why="net income"), low(HEAD_P["equity"], 0.05).assign(why="equity")])
    lowered = lowered.groupby(["cik", "period"]).why.agg(" and ".join).reset_index()
    seen = pd.concat([HEAD_P["net income"][["cik", "period"]], HEAD_P["equity"][["cik", "period"]]]).drop_duplicates()
    res["company_years_with_net_income_or_equity_in_both_reports"] = int(len(seen)); res["years_lowered_a_lot"] = int(len(lowered))
    res["years_lowered_a_lot_by_year_end"] = {str(k): int(v) for k, v in (lowered.period // 10000).value_counts().sort_index().items()}
    # --- part 2: the score, from the first report's own two columns
    n1["m"] = months(n1.ddate); n1["pm"] = months(n1.period)
    cur = n1[n1.ddate == n1.period].pivot_table(index="adsh", columns="tag", values="value", aggfunc="first")
    prv = n1[(n1.pm - n1.m).between(11, 13)].copy(); prv["off"] = (prv.pm - prv.m - 12).abs()
    prv = prv.sort_values("off").drop_duplicates(["adsh", "tag", "qtrs", "uom"]).pivot_table(index="adsh", columns="tag", values="value", aggfunc="first")
    idx = cur.index.intersection(prv.index); cur, prv = cur.loc[idx], prv.loc[idx]

    def inputs(w):
        sales = first_of(w, REV + ["Revenue"]); cogs = first_of(w, COGS)
        if "GrossProfit" in w:
            cogs = cogs.fillna(sales - w["GrossProfit"])
        return {"rec": first_of(w, ["AccountsReceivableNetCurrent"]), "sales": sales, "cogs": cogs, "ca": first_of(w, ["AssetsCurrent", "CurrentAssets"]),
                "ppe": first_of(w, ["PropertyPlantAndEquipmentNet"]), "ta": first_of(w, ["Assets"]), "dep": first_of(w, DEP), "sga": first_of(w, ["SellingGeneralAndAdministrativeExpense"]),
                "cl": first_of(w, ["LiabilitiesCurrent", "CurrentLiabilities"]), "ltd": first_of(w, LTD), "ni": first_of(w, NI), "cfo": first_of(w, CFO)}
    t, p = inputs(cur), inputs(prv)
    with np.errstate(divide="ignore", invalid="ignore"):
        R = pd.DataFrame({
            "DSRI": (t["rec"] / t["sales"]) / (p["rec"] / p["sales"]),
            "GMI": ((p["sales"] - p["cogs"]) / p["sales"]) / ((t["sales"] - t["cogs"]) / t["sales"]),
            "AQI": (1 - (t["ca"] + t["ppe"]) / t["ta"]) / (1 - (p["ca"] + p["ppe"]) / p["ta"]),
            "SGI": t["sales"] / p["sales"],
            "DEPI": (p["dep"] / (p["dep"] + p["ppe"])) / (t["dep"] / (t["dep"] + t["ppe"])),
            "SGAI": (t["sga"] / t["sales"]) / (p["sga"] / p["sales"]),
            "TATA": (t["ni"] - t["cfo"]) / t["ta"],
            "LVGI": ((t["ltd"].fillna(0) + t["cl"]) / t["ta"]) / ((p["ltd"].fillna(0) + p["cl"]) / p["ta"])}).replace([np.inf, -np.inf], np.nan)

    def mscore(R):
        return -4.84 + 0.92 * R.DSRI + 0.528 * R.GMI + 0.404 * R.AQI + 0.892 * R.SGI + 0.115 * R.DEPI - 0.172 * R.SGAI + 4.679 * R.TATA - 0.327 * R.LVGI
    S = pd.DataFrame({"m_strict": mscore(R), "m_filled": mscore(R.assign(SGAI=R.SGAI.fillna(1.0), DEPI=R.DEPI.fillna(1.0)))})
    S = S.join(R).join(orig.set_index("adsh")[["cik", "period", "name", "sic", "form", "filed"]])
    sic = pd.to_numeric(S.sic, errors="coerce"); S = S[~sic.between(6000, 6999)]
    res["score"] = {"company_years_not_financial_with_two_columns": int(len(S)), "with_a_strict_score": int(S.m_strict.notna().sum()), "with_a_filled_score": int(S.m_filled.notna().sum()),
                    "marked_strict": int((S.m_strict > CUT).sum()), "marked_filled": int((S.m_filled > CUT).sum())}
    S = S.merge(lowered.assign(lowered=True), on=["cik", "period"], how="left").merge(seen.assign(seen=True), on=["cik", "period"], how="left")
    S["lowered"] = S.lowered.fillna(False).astype(bool); S["seen"] = S.seen.fillna(False).astype(bool)
    nxt = S[["cik", "period", "lowered"]].rename(columns={"lowered": "next_lowered", "period": "next_p"})
    S = S.sort_values(["cik", "period"]); S["next_p"] = S.groupby("cik").period.shift(-1)
    S = S.merge(nxt, on=["cik", "next_p"], how="left"); S["next_lowered"] = S.next_lowered.fillna(False).astype(bool)
    out = {}
    for v in ("m_strict", "m_filled"):
        s = S[S[v].notna() & S.seen]
        row = {"company_years_scored_and_seen_twice": int(len(s))}
        for name, col in (("the_year_itself", "lowered"), ("the_year_before", "next_lowered")):
            a, b = s[s[col]], s[~s[col]]
            row[name] = {"years_lowered_a_lot": int(len(a)), "of_them_marked": int((a[v] > CUT).sum()), "marked_in_100": round(100 * float((a[v] > CUT).mean()), 1) if len(a) else None,
                         "other_years": int(len(b)),
                         "others_marked": int((b[v] > CUT).sum()), "others_marked_in_100": round(100 * float((b[v] > CUT).mean()), 1) if len(b) else None,
                         "median_score_lowered": round(float(a[v].median()), 2) if len(a) else None, "median_score_others": round(float(b[v].median()), 2) if len(b) else None}
        out[v] = row
    res["score_against_years_lowered_a_lot"] = out
    (der / "result.json").write_text(json.dumps(res, indent=1))
    # lists with names (outside the repository)
    names = orig.set_index(["cik", "period"])[["name", "form", "adsh", "next_adsh", "amend_adsh", "filed"]]
    big_list = []
    for label, p in HEAD_P.items():
        q = p[p.changed][["cik", "period", "tag", "uom", "first", "later", "amended", "size"]].assign(figure=label); big_list.append(q)
    L = pd.concat(big_list).merge(names.reset_index(), on=["cik", "period"]).merge(S[["cik", "period", "m_strict", "m_filled"]], on=["cik", "period"], how="left")
    L.sort_values(["cik", "period", "figure"]).to_csv(der / "changed_years_with_names.csv", index=False)
    lowered.merge(names.reset_index(), on=["cik", "period"]).merge(S[["cik", "period", "m_strict", "m_filled"]], on=["cik", "period"], how="left").to_csv(der / "years_lowered_a_lot_with_names.csv", index=False)
    S.drop(columns=["seen"]).to_parquet(der / "scores.parquet", index=False)
    print(json.dumps(res, indent=1))


def cases(root, mapping):
    """The answer key: for each known case (compiled from public write-ups; <data root>/_derived/filings_annual/known_cases.json)
    and each of its years, what the first report's score said and whether a later report changed the year.
    mapping: a csv "case name,cik" made by hand from the candidates this mode prints when the csv is missing a case."""
    der = root / "_derived" / "filings_annual"; sub, num = load(root)
    known = json.loads((der / "known_cases.json").read_text())
    S = pd.read_parquet(der / "scores.parquet"); low = pd.read_csv(der / "years_lowered_a_lot_with_names.csv"); ch = pd.read_csv(der / "changed_years_with_names.csv")
    m = {}
    if Path(mapping).exists():
        for r in csv.reader(open(Path(mapping))):
            if r and not r[0].startswith("#"):
                m[r[0]] = [int(x) for x in r[1].split()] if r[1].strip() else []
    names = sub.groupby("cik").name.agg(lambda x: " / ".join(sorted(set(x))[:3]))
    out = []; base = S[S.m_filled.notna()]
    for k in known:
        if k["name"] not in m:
            key = k["name"].split(" (")[0].upper().replace(" INC", "").replace(" CORP", "").split()[0:2]
            cand = names[names.str.contains(" ".join(key)[:14], regex=False)]
            print("NO CIK for", k["name"], "| candidates:", dict(list(cand.items())[:6])); continue
        for cik in m[k["name"]]:
            pub = int(k["public_date"].replace("-", "")) if k.get("public_date") else None
            sc = S[S.cik == cik].sort_values("period")
            reports = sub[(sub.cik == cik) & ~sub.amend].sort_values("period")
            for y in k["misstated_years"]:
                r = sc[(sc.period // 10000 == y)]; rep = reports[reports.period // 10000 == y]
                row = {"case": k["name"], "kind": k["kind"], "cik": cik, "year": y, "public_date": k.get("public_date"),
                       "report_in_the_data": bool(len(rep)), "report_filed": int(rep.filed.iloc[0]) if len(rep) else None,
                       "filed_before_public": bool(len(rep) and pub and int(rep.filed.iloc[0]) < pub),
                       "m_strict": round(float(r.m_strict.iloc[0]), 2) if len(r) and pd.notna(r.m_strict.iloc[0]) else None,
                       "m_filled": round(float(r.m_filled.iloc[0]), 2) if len(r) and pd.notna(r.m_filled.iloc[0]) else None}
                row["marked"] = None if row["m_filled"] is None else bool(row["m_filled"] > CUT)
                yr = base[base.period // 10000 == y].m_filled
                row["score_higher_than_this_share_of_companies_that_year"] = round(float((yr < row["m_filled"]).mean()), 3) if row["m_filled"] is not None and len(yr) else None
                c = ch[(ch.cik == cik) & (ch.period // 10000 == y)]
                row["later_report_changed"] = {f: round(float(v), 3) for f, v in zip(c.figure, c["size"])}
                row["year_lowered_a_lot"] = bool(((low.cik == cik) & (low.period // 10000 == y)).any())
                amend = sub[(sub.cik == cik) & sub.amend & (sub.period // 10000 == y)]
                row["amended_report_for_the_year"] = int(len(amend))
                out.append(row)
    T = pd.DataFrame(out)
    if len(T):
        T.to_csv(der / "known_cases_scored_with_names.csv", index=False)
        pre = T[T.filed_before_public & T.m_filled.notna()]
        res = {"cases_in_the_list": len(known), "cases_matched_to_a_company_in_the_data": int(T.case.nunique()), "case_years": int(len(T)),
               "case_years_with_a_report_in_the_data": int(T.report_in_the_data.sum()), "of_them_filed_before_the_problem_was_public": int(T.filed_before_public.sum()),
               "of_them_with_a_score": int(len(pre)), "of_them_marked": int(pre.marked.sum()),
               "cases_with_a_scored_year_before_public": int(pre.case.nunique()), "cases_marked_in_at_least_one_such_year": int(pre[pre.marked].case.nunique()),
               "false_alarm_rate_all_scored_company_years_in_100": round(100 * float((base.m_filled > CUT).mean()), 1),
               "median_share_of_companies_scored_below_the_case_year": round(float(pre.score_higher_than_this_share_of_companies_that_year.median()), 3) if len(pre) else None,
               "case_years_with_a_later_report_that_changed_net_income_or_equity": int(T.later_report_changed.map(lambda d: any(f in d for f in ("net income", "equity"))).sum()),
               "case_years_lowered_a_lot": int(T.year_lowered_a_lot.sum()), "case_years_with_an_amended_report": int((T.amended_report_for_the_year > 0).sum())}
        (der / "known_cases_result.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))


HEAD_P = {}

if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch(Path(sys.argv[2]), sys.argv[3], *((sys.argv[4], sys.argv[5]) if len(sys.argv) > 5 else ("2009q1", "2026q3")))
    elif sys.argv[1] == "cases":
        cases(Path(sys.argv[2]), sys.argv[3])
    else:
        run(Path(sys.argv[2]))
