"""Company filings, the larger answer key: each company's own "do not rely on our earlier statements" notices
(Form 8-K, Item 4.02), set beside the first-report warning score and the changed years of filings_annual.py.
Study only; exploratory; plan in <data root>/us-sec-fsds/PLAN_changed_years.md (dated line of 19 Dec, written first).
  python -I filings_402.py fetch <data root> <user agent for sec.gov> [--limit=N]
  python -I filings_402.py key   <data root>
fetch: for every company with a 10-K family annual report in the cut-down data sets, one request to the SEC's
       documented service https://data.sec.gov/submissions/CIK##########.json (and its older pages where the company
       has more than 1,000 filings), at most 5 requests a second in all. Nothing is stored but: one line per company
       (bytes and sha256 of what was received, how many filings were listed) and one line per 8-K or 8-K/A whose
       items include 4.02. Stops at once if the SEC answers 403 or 429. Picks up where it stopped.
key:   the two questions of the plan. Rates and counts only on screen; lists with names stay outside the repository.
Nothing here says a company did anything wrong: a notice is the company's own statement, and a mark is a score."""
import csv
import glob
import hashlib
import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

URL = "https://data.sec.gov/submissions/"
DOMESTIC = ("10-K", "10-KT", "10-K405", "10-KSB", "10-K/A", "10-KT/A", "10-K405/A", "10-KSB/A")
CUT = -1.78
WINDOW = 1096
_lock = threading.Lock(); _last = [0.0]; _stop = [None]


def get(name, agent):
    with _lock:                                                      # one request start every 0.2 s at most, across all threads
        w = _last[0] + 0.2 - time.time()
        if w > 0:
            time.sleep(w)
        _last[0] = time.time()
    r = subprocess.run(["curl", "-s", "-m", "90", "--compressed", "-A", agent, "-w", "\n%{http_code}", URL + name], capture_output=True)
    body, _, code = r.stdout.rpartition(b"\n")
    return code.decode().strip(), body


def one(cik, agent):
    if _stop[0]:
        return None
    code, body = get(f"CIK{cik:010d}.json", agent)
    if code in ("403", "429"):
        _stop[0] = code; return None
    if code != "200":
        return {"cik": cik, "http": code, "bytes": len(body), "sha256": "", "filings": 0, "earliest": "", "n_8k": 0, "n_402": 0, "pages": 0, "name": ""}, []
    j = json.loads(body); pages = [j["filings"]["recent"]]; nbytes = len(body); h = hashlib.sha256(body)
    for f in j["filings"].get("files", []):
        c2, b2 = get(f["name"], agent)
        if c2 in ("403", "429"):
            _stop[0] = c2; return None
        if c2 == "200":
            pages.append(json.loads(b2)); nbytes += len(b2); h.update(b2)
    ev, n, n8, early = [], 0, 0, "9999"
    for p in pages:
        for form, filed, items, acc in zip(p["form"], p["filingDate"], p["items"], p["accessionNumber"]):
            n += 1; early = min(early, filed)
            if form in ("8-K", "8-K/A"):
                n8 += 1
                if "4.02" in [x.strip() for x in items.split(",")]:
                    ev.append({"cik": cik, "form": form, "filed": filed, "items": items, "accession": acc})
    return {"cik": cik, "http": code, "bytes": nbytes, "sha256": h.hexdigest(), "filings": n, "earliest": early, "n_8k": n8, "n_402": len(ev), "pages": len(pages),
            "name": j.get("name", "")}, ev


def fetch(root, agent, limit=None):
    der = root / "_derived" / "filings_annual"
    sub = pd.concat([pd.read_parquet(f, columns=["cik", "form"]) for f in sorted(glob.glob(str(der / "sub_*.parquet")))])
    ciks = sorted({int(c) for c in sub[sub.form.isin(DOMESTIC)].cik.unique()})
    cf, ef = der / "item402_companies.csv", der / "item402_events.csv"
    CC = ["cik", "http", "bytes", "sha256", "filings", "earliest", "n_8k", "n_402", "pages", "name"]; EC = ["cik", "form", "filed", "items", "accession"]
    done = set()
    if cf.exists():
        done = {int(r["cik"]) for r in csv.DictReader(open(cf, newline=""))}
    else:
        csv.DictWriter(open(cf, "w", newline=""), CC).writeheader(); csv.DictWriter(open(ef, "w", newline=""), EC).writeheader()
    todo = [c for c in ciks if c not in done][:limit]
    print(len(ciks), "companies with a 10-K family report;", len(done), "already asked;", len(todo), "to ask", flush=True)
    t0 = time.time(); k = 0
    with open(cf, "a", newline="") as fc, open(ef, "a", newline="") as fe, ThreadPoolExecutor(3) as ex:
        wc, we = csv.DictWriter(fc, CC), csv.DictWriter(fe, EC)
        for res in ex.map(lambda c: one(c, agent), todo):
            if res is None:
                continue
            row, ev = res; wc.writerow(row); we.writerows(ev); k += 1
            if k % 500 == 0:
                fc.flush(); fe.flush(); print(k, "asked,", round(time.time() - t0), "s", flush=True)
    if _stop[0]:
        print("STOPPED: the SEC answered", _stop[0], "after", k, "companies. Not retried.", flush=True)
    with open(root / "us-sec-fsds" / "SOURCE_submissions.txt", "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M')}  {URL}CIK##########.json  {k} companies asked in this run; per-company bytes and sha256 in _derived/filings_annual/item402_companies.csv; "
                "the answers were not kept. Licence: SEC public data (sec.gov/privacy: information on the site is in the public domain unless marked otherwise).\n")
    print("done:", k, "asked in", round(time.time() - t0), "s", flush=True)


def key(root):
    der = root / "_derived" / "filings_annual"
    S = pd.read_parquet(der / "scores.parquet"); C = pd.read_csv(der / "item402_companies.csv"); E = pd.read_csv(der / "item402_events.csv")
    low = pd.read_csv(der / "years_lowered_a_lot_with_names.csv"); ch = pd.read_csv(der / "changed_years_with_names.csv")
    C = C[C.http == 200]; asked = set(C.cik)
    E["d"] = pd.to_datetime(E.filed); ev = E.groupby("cik").d.apply(lambda x: np.sort(x.values)).to_dict()
    S = S[S.cik.isin(asked) & S.form.isin(DOMESTIC[:4])].copy()
    S["fd"] = pd.to_datetime(S.filed.astype(str), format="%Y%m%d")

    def in_window(cik, fd):
        d = ev.get(cik)
        if d is None:
            return False
        i = np.searchsorted(d, np.datetime64(fd), side="right")
        return bool(i < len(d) and (d[i] - np.datetime64(fd)) <= np.timedelta64(WINDOW, "D"))
    S["notice_company"] = S.cik.isin(ev); S["window"] = [in_window(c, f) for c, f in zip(S.cik, S.fd)]
    S["grp"] = np.where(S.window, "in the window", np.where(S.notice_company, "notice company, outside the window", "never filed a notice"))
    sc = S[S.m_filled.notna()].copy(); sc["marked"] = sc.m_filled > CUT; sc["year"] = sc.period // 10000
    sc["top10"] = sc.groupby("year").m_filled.transform(lambda x: x >= x.quantile(.9))
    R = {"companies_asked": int(len(C)), "companies_with_a_notice": int(C.n_402.gt(0).sum()), "notices": int(len(E)),
         "notices_by_year": E.d.dt.year.value_counts().sort_index().to_dict(),
         "first_annual_reports_of_those_companies": int(len(S)), "of_them_in_the_window": int(S.window.sum()), "of_them_with_a_score": int(len(sc)),
         "question_1": {}, "question_1_by_era": {}, "question_1_strict_score": {}}
    for g, d in sc.groupby("grp"):
        R["question_1"][g] = {"scored_reports": int(len(d)), "marked_in_100": round(100 * float(d.marked.mean()), 1), "in_top_tenth_of_their_year_in_100": round(100 * float(d.top10.mean()), 1),
                              "middle_score": round(float(d.m_filled.median()), 2)}
    for era, (a, b) in {"2009-2014": (2009, 2014), "2015-2020": (2015, 2020), "2021-2026": (2021, 2026)}.items():
        d = sc[(sc.year >= a) & (sc.year <= b)]
        R["question_1_by_era"][era] = {g: {"scored_reports": int(len(x)), "marked_in_100": round(100 * float(x.marked.mean()), 1)} for g, x in d.groupby("grp")}
    st = S[S.m_strict.notna()]
    for g, d in st.groupby("grp"):
        R["question_1_strict_score"][g] = {"scored_reports": int(len(d)), "marked_in_100": round(100 * float((d.m_strict > CUT).mean()), 1)}
    a, b = R["question_1"].get("in the window"), R["question_1"].get("never filed a notice")
    if a and b and b["marked_in_100"]:
        R["marked_share_in_the_window_over_never"] = round(a["marked_in_100"] / b["marked_in_100"], 2)
    # question 2: the side-by-side comparison against the notices
    low = low[low.cik.isin(asked)].copy(); firsts = S.set_index(["cik", "period"]).fd.to_dict()
    def noticed(cik, period, later_filed):
        d = ev.get(cik); f = firsts.get((cik, period))
        if d is None or f is None:
            return False
        end = pd.to_datetime(str(int(later_filed)), format="%Y%m%d") + pd.Timedelta(days=365) if pd.notna(later_filed) else f + pd.Timedelta(days=WINDOW)
        return bool(((d > np.datetime64(f)) & (d <= np.datetime64(end))).any())
    lf = "later_filed" if "later_filed" in low.columns else None
    low["in_scores"] = [(c, p) in firsts for c, p in zip(low.cik, low.period)]
    lowd = low[low.in_scores]
    lowd = lowd.assign(noticed=[noticed(c, p, (r if lf else np.nan)) for c, p, r in zip(lowd.cik, lowd.period, lowd[lf] if lf else [np.nan] * len(lowd))])
    chg = set(zip(ch.cik, ch.period)); lows = set(zip(low.cik, low.period)); W = S[S.window]
    R["question_2"] = {"company_years_lowered_a_lot_10K_filers": int(len(lowd)), "of_them_company_filed_a_notice_after_the_first_report": int(lowd.noticed.sum()),
                       "in_100": round(100 * float(lowd.noticed.mean()), 1) if len(lowd) else None,
                       "reports_in_the_window": int(len(W)), "of_them_a_later_report_changed_a_headline_figure": int(sum((c, p) in chg for c, p in zip(W.cik, W.period))),
                       "of_them_lowered_a_lot": int(sum((c, p) in lows for c, p in zip(W.cik, W.period))),
                       "all_other_reports": int((~S.window).sum()), "of_them_changed": int(sum((c, p) in chg for c, p in zip(S[~S.window].cik, S[~S.window].period))),
                       "of_the_others_lowered_a_lot": int(sum((c, p) in lows for c, p in zip(S[~S.window].cik, S[~S.window].period)))}
    # the list a person would read: marked reports of the last two years with no later report yet, highest score first (names; outside the repository)
    last = sc[(sc.fd >= sc.fd.max() - pd.Timedelta(days=550)) & sc.marked].sort_values("m_filled", ascending=False)
    last.merge(C[["cik", "name", "n_402"]], on="cik", how="left").to_csv(der / "marked_recent_reports_with_names.csv", index=False)
    sc.to_parquet(der / "scores_with_notice_groups.parquet")
    R["recent_marked_reports_listed"] = int(len(last))
    (der / "item402_result.json").write_text(json.dumps(R, indent=1, default=str)); print(json.dumps(R, indent=1, default=str))


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        lim = [int(a.split("=")[1]) for a in sys.argv[4:] if a.startswith("--limit=")]
        fetch(Path(sys.argv[2]), sys.argv[3], lim[0] if lim else None)
    else:
        key(Path(sys.argv[2]))
