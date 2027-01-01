#!/usr/bin/env python3
"""Rebuild the folder of real results files for trying SNIFFTEST.

    python -I tools/make_samples.py --project "<...>/alberta-referendum-2026" --out "<...>/snifftest-samples"

The published results belong to their publishers and stay outside this repository. This script only converts copies
that are already on disk (under <project>/raw/) into the layout the page reads: one row for each poll, two columns for
each question. Nothing is corrected; every number is the published one. Each event gets its own folder with the CSV and
a SOURCE.txt saying what it is, where it was published and how it was checked against the publisher's own totals.

Options
    --only a,b     build only these folders (names as in EVENTS below, or "ugly"); README.md is written on full runs only
    --libs DIR     a folder holding the xlrd package (needed for the .xls files of Taiwan and Poland 2015 when the
                   Python in use does not have it): uv pip install --target DIR xlrd
    --download     fetch the two boundary files that are not on disk (Swiss communes, Maricopa precincts). Without it
                   the script only says where to get them.
    --lint         run the command-line check (lint_results.py) on every file and put the marked counts in README.md

The raw files are someone else's input: run Python with -I and give the paths as arguments.
"""
import argparse
import csv
import datetime
import io
import json
import re
import shutil
import sys
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd

EXTRAS = ["electors", "cast", "rejected", "declined", "blank"]   # facts some publishers give beside the two counts
UA = "results-samples-builder/1.0"


def latest(base):
    return sorted(p for p in Path(base).iterdir() if p.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.name))[-1]


def manifest(folder):
    """{file name: (url, date fetched)} from a raw folder's MANIFEST.csv."""
    f = Path(folder) / "MANIFEST.csv"
    if not f.exists():
        return {}
    return {r["path"]: (r["url"], r["fetched_at"][:10]) for r in csv.DictReader(open(f, encoding="utf-8"))}


def slug(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def to_wide(d, labels=None, words=("yes", "no"), prefix="q"):
    """Long rows (unit, name, q, opt1, opt2 [, place, type, lat, lon, valid, EXTRAS]) -> one row for each poll.
    A fact that is the same on every question at a poll becomes one column (electors); otherwise one for each question
    (q1_rejected). q<N>_valid is written only where the publisher's valid count is not simply first + second."""
    d = d.copy()
    for c in ("opt1", "opt2"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    assert not d.duplicated(["unit", "q"]).any(), "a poll appears twice on one question"
    units = pd.unique(d.unit)
    qs = list(pd.unique(d.q))
    lab = labels or {q: f"{prefix}{q}" for q in qs}
    first = d.drop_duplicates("unit").set_index("unit")
    out = pd.DataFrame({"poll": units}, index=units)
    out["name"] = first.name.reindex(units).values if "name" in d else ""
    for c in ("place", "type", "lat", "lon"):
        if c in d:
            out[c] = first[c].reindex(units).values
    per_q = {}
    for c in EXTRAS:
        if c not in d or d[c].isna().all():
            continue
        P = d.pivot(index="unit", columns="q", values=c).reindex(units)
        if (P.nunique(axis=1, dropna=True) <= 1).all():
            out[c] = P.bfill(axis=1).iloc[:, 0].astype("Int64").values
        else:
            per_q[c] = P
    has_valid = "valid" in d and (pd.to_numeric(d.valid, errors="coerce").fillna(d.opt1 + d.opt2) != d.opt1 + d.opt2).any()
    A, B = (d.pivot(index="unit", columns="q", values=c).reindex(units) for c in ("opt1", "opt2"))
    V = d.pivot(index="unit", columns="q", values="valid").reindex(units) if has_valid else None
    for q in qs:
        out[f"{lab[q]}_{words[0]}"] = A[q].astype("Int64").values
        out[f"{lab[q]}_{words[1]}"] = B[q].astype("Int64").values
        if has_valid:
            out[f"{lab[q]}_valid"] = pd.to_numeric(V[q], errors="coerce").astype("Int64").values
        for c, P in per_q.items():
            out[f"{lab[q]}_{c}"] = pd.to_numeric(P[q], errors="coerce").astype("Int64").values
    assert out.poll.is_unique
    return out.reset_index(drop=True)


def sums(d):
    """{q: (first, second)} over the long rows."""
    g = d.groupby("q", sort=False)[["opt1", "opt2"]].sum()
    return {q: (int(r.opt1), int(r.opt2)) for q, r in g.iterrows()}


class Event:
    """What one sample folder holds. `make(ctx)` returns the long rows and fills the description."""
    def __init__(self, folder, file, title, make):
        self.folder, self.file, self.title, self.make = folder, file, title, make


def write_event(out, ev, d, info, wide_kw=None, long_layout=False):
    folder = out / ev.folder
    folder.mkdir(parents=True, exist_ok=True)
    if long_layout:
        w = d.rename(columns={"unit": "poll", "q": "question", "opt1": "yes", "opt2": "no"})
        w = w[[c for c in ["poll", "name", "place", "type", "question", "yes", "no"] + EXTRAS if c in w]]
    else:
        w = to_wide(d, **(wide_kw or {}))
    w.to_csv(folder / ev.file, index=False, encoding="utf-8", lineterminator="\n")
    nq = d.q.nunique()
    lines = [ev.title, "=" * len(ev.title), ""]
    for k in ("What it is", "Publisher", "Published at", "Date fetched", "Terms"):
        lines.append(f"{k}: {info[k]}")
    lines.append(f"File: {ev.file}: {len(w):,} polls ({info['A poll is']}), {nq} question{'s' if nq != 1 else ''}.")
    if info.get("Questions"):
        lines += ["", "Questions (the first number in each pair of columns is the first option named):"] + [f"  {x}" for x in info["Questions"]]
    if info.get("Columns"):
        lines += ["", "Other columns: " + info["Columns"]]
    lines += ["", "Totals: " + info["Totals"]]
    if info.get("Notes"):
        lines += ["", "Notes: " + info["Notes"]]
    lines += ["", "Made by tools/make_samples.py (SNIFFTEST) from the publisher's file. The numbers are the published ones; nothing was corrected.",
              "This file belongs to its publisher. It is not part of the open-source tool."]
    (folder / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"folder": ev.folder, "file": ev.file, "title": ev.title, "polls": len(w), "questions": nq, "totals": sums(d)}


# ---------------------------------------------------------------------------------------------------- Alberta 2026

def alberta_2026(ctx):
    """Every voting area, advance poll and mobile poll (mail-in "Special Ballot" totals are published per division
    and are left out, as on the referendum site). Map points are the voting areas' own points from the site's table."""
    import duckdb
    P = ctx.project
    c = duckdb.connect(str(P / "data/ref.duckdb"), read_only=True)
    u = c.sql("select q, ed, ed_name, seq, unit_type, va_id, unit_name, electors, opt1, opt2, valid, spoiled, declined, rejected from units order by ed, case unit_type when 'Election Day' then 0 when 'Advance' then 1 when 'Mobile' then 2 else 3 end, seq, q").df()
    sp = u[u.unit_type == "Special Ballot"]
    u = u[u.unit_type != "Special Ballot"].copy()
    ed_day = u.unit_type == "Election Day"
    u["unit"] = (u.ed + "-" + u.va_id.fillna("")).where(ed_day, u.ed + " " + u.unit_type + ": " + u.unit_name)
    u["name"], u["type"] = u.unit_name, u.unit_type
    u["place"] = u.ed + "|" + u.unit_name.str.strip().str.upper()
    pts = pd.read_parquet(P / "app/src/data/polls.parquet", columns=["ed", "va_id", "unit_type", "lat", "lon"])
    pts = pts[pts.unit_type == "Election Day"].drop(columns="unit_type")
    u = u.merge(pts, on=["ed", "va_id"], how="left")
    u.loc[u.type != "Election Day", ["lat", "lon"]] = None
    prov = c.sql("select q, sum(opt1) a, sum(opt2) b from units group by q order by q").df()
    got, mail = sums(u), sums(sp)
    for r in prov.itertuples():
        assert (got[r.q][0] + mail[r.q][0], got[r.q][1] + mail[r.q][1]) == (int(r.a), int(r.b))
    ctx.alberta = u           # the ugly versions use the rejected ballots and the division names too
    u = u[["unit", "name", "place", "type", "lat", "lon", "q", "opt1", "opt2"]]
    m = manifest(P / "raw/2026-11-13")
    return u, {
        "What it is": "Alberta's referendum of October 19, 2026: ten questions, results by voting area.",
        "Publisher": "Elections Alberta",
        "Published at": "https://officialresults.elections.ab.ca (one spreadsheet for each question and electoral division, e.g. " + m.get("q01/ed01.xlsx", ("",))[0] + ")",
        "Date fetched": "2026-11-13 (official results as posted November 3, 2026)",
        "Terms": "Elections Alberta's terms and conditions, https://www.elections.ab.ca/terms-conditions/. The referendum project's sources page records them as allowing non-commercial use with Elections Alberta named as the source. The publisher's exact wording is not recorded here.",
        "A poll is": "a voting area on election day, or an advance or mobile poll",
        "Questions": [f"q{q}: Yes / No" for q in range(1, 11)],
        "Columns": "name (the voting place), place (division|building, so polls counted in one building can be compared), type (Election Day, Advance, Mobile), lat and lon (a point inside the voting area; advance and mobile polls and 39 voting areas merged into a neighbour have none).",
        "Totals": "For every question, these polls plus the mail-in (Special Ballot) totals, which Elections Alberta publishes by division and which are not in this file, add up to the provincial Yes and No. " + "; ".join(f"q{q} {a:,} Yes {b:,} No in this file" for q, (a, b) in got.items()) + ".",
    }


def alberta_extras(out, ctx):
    """The boundary file exactly as published, beside the results."""
    src = ctx.project / "raw/2026-11-13/geo/voting_areas_2026.zip"
    dst = out / "alberta-2026" / "voting_areas_2026.zip"
    shutil.copyfile(src, dst)
    m = manifest(ctx.project / "raw/2026-11-13")
    url = m.get("geo/voting_areas_2026.zip", ("https://www.elections.ab.ca (Voting Area Boundaries 2026)", "2026-11-13"))
    with open(out / "alberta-2026" / "SOURCE.txt", "a", encoding="utf-8") as f:
        f.write("\nMap: voting_areas_2026.zip is Elections Alberta's own boundary file, byte for byte as published (" + url[0] + ", fetched " + url[1]
                + "). It is a zipped shapefile of 4,904 voting areas in the Alberta 10-TM projection (EPSG:3400). Its fields ED_NUM and VA_NUMBER make the poll id: "
                  "ED_NUM 1 and VA_NUMBER 001 is poll 01-001. All 4,904 shapes match a row of the results; the 543 advance and mobile polls have no shape.\n")


# ---------------------------------------------------------------------------------------------------------- Taiwan

def _taiwan(ctx, vote_id, year, cases, pdf):
    import xlrd
    base = latest(ctx.raw / vote_id)
    rows, problems, county_tot = [], [], {}
    for f in sorted((base / "per_station").glob("*.xls")):
        if "地方性" in f.name:      # a city's own local referendum held the same day
            continue
        m = re.search(r"\(([^()]+?[市縣])\)", f.name) or re.search(r"表\d+-([^-]+?[市縣])-", f.name)
        county = m.group(1)
        for sh in xlrd.open_workbook(str(f)).sheets():
            q = int(re.search(r"第(\d+)案", unicodedata.normalize("NFKC", sh.name)).group(1))
            district, here = None, [0, 0]
            for i in range(5, sh.nrows):
                r = sh.row(i)
                a, b, c = (str(r[k].value).replace("　", "").strip() for k in range(3))
                if not isinstance(r[3].value, float):
                    continue
                if a.startswith("總"):
                    county_tot[(county, q)] = (int(r[3].value), int(r[4].value))
                    continue
                if a and not c:
                    district = a
                elif c:
                    here[0] += int(r[3].value); here[1] += int(r[4].value)
                    rows.append((f"{county}|{district}|{c}", f"{county} {district} {b} {c}", q, int(r[3].value), int(r[4].value), int(r[5].value),
                                 int(r[6].value), int(r[7].value), int(r[11].value)))
            if tuple(here) != county_tot.get((county, q)):
                problems.append(f"{county} case {q}")
    assert not problems, f"{vote_id}: stations do not add up to the county total row: {problems[:5]}"
    d = pd.DataFrame(rows, columns=["unit", "name", "q", "opt1", "opt2", "valid", "rejected", "cast", "electors"])
    m = manifest(base)
    got = sums(d)
    return d, {
        "What it is": f"Taiwan's national referendums of {year}: {len(cases)} questions (cases {min(cases)} to {max(cases)}), results by polling station.",
        "Publisher": "Central Election Commission, Taiwan (中央選舉委員會)",
        "Published at": m["per_station_excel.zip"][0] + " (one workbook for each county or city, one sheet for each case)",
        "Date fetched": m["per_station_excel.zip"][1],
        "Terms": "terms not stated",
        "A poll is": "a polling station (投開票所)",
        "Questions": [f"q{q}: case {q} (第{q}案), {cases[q]}: 同意 (agree) / 不同意 (disagree)" for q in sorted(cases)],
        "Columns": "q<N>_rejected (invalid ballots, 無效票數), q<N>_cast (ballots cast, 投票數) and q<N>_electors (eligible voters, 投票權人數) for each case. "
                   "A voter could take the ballot for one case and not another, so these differ a little from case to case. The poll id is county|district|station number.",
        "Totals": "In every workbook and for every case, the stations add up exactly to the publisher's own total row (總計) for the county or city. National sums: "
                  + "; ".join(f"q{q} {a:,} / {b:,}" for q, (a, b) in sorted(got.items())) + ". " + pdf,
    }


def taiwan_2018(ctx):
    cases = {7: "reduce thermal power output", 8: "no new coal plants", 9: "keep the ban on food from Fukushima-area prefectures", 10: "marriage in the Civil Code as man and woman",
             11: "no homosexuality education in primary and junior high school", 12: "same-sex unions outside the Civil Code", 13: "compete as 'Taiwan' at international sports events",
             14: "same-sex marriage in the Civil Code", 15: "gender equity education including LGBT", 16: "repeal the nuclear phase-out clause"}
    return _taiwan(ctx, "tw-nat-2018-11-24", "November 24, 2018", cases, "The referendum project also checked the national sums against the Commission's results PDF for cases 7 to 16: equal on every number.")


def taiwan_2021(ctx):
    cases = {17: "restart the Fourth Nuclear Power Plant", 18: "ban pork imports containing ractopamine", 19: "hold referendums on the same day as national elections", 20: "relocate the LNG terminal away from the Datan algal reef"}
    return _taiwan(ctx, "tw-nat-2021-12-18", "December 18, 2021", cases, "The referendum project also checked the national sums against the Commission's results PDF: equal for all four cases (case 17: 3,804,689 agree, 4,262,517 disagree).")


# ---------------------------------------------------------------------------------------------------------- Poland

def poland_2023(ctx):
    base = latest(ctx.raw / "pl-nat-2023-10-15")
    x = pd.read_csv(base / "x" / "wyniki_referendum_po_obwodach_utf8.csv", sep=";", low_memory=False)
    town = x["Gmina"].fillna(x["Powiat"]).fillna("?").astype(str)      # ships have no gmina: the file puts "statki" under powiat
    gm = town + "|" + x["TERYT Gminy"].fillna(0).astype(int).astype(str)
    facts = pd.DataFrame({"unit": gm + "|" + x["Nr komisji"].astype(str), "name": town + " nr " + x["Nr komisji"].astype(str),
                          "place": gm + "|" + x["Siedziba"].fillna("?").astype(str).str.strip().str.upper(),
                          "type": x["Województwo"].isna().map({True: "abroad", False: "domestic"}),
                          "electors": x["Liczba osób uprawnionych do głosowania"], "cast": x["Liczba kart wyjętych z urny"]})
    parts = []
    for q in range(1, 5):
        p = f"Sprawa {q} - Liczba głosów "
        parts.append(facts.assign(q=q, opt1=x[p + "tak"], opt2=x[p + "nie"], valid=x[p + "ważnych"], rejected=x[p + "nieważnych"]))
    d = pd.concat(parts, ignore_index=True)
    empty = d.opt1.isna() | d.opt2.isna()
    d = d[~empty]
    m = manifest(base)
    url, when = next(iter(m.values())) if m else ("https://referendum2023.pkw.gov.pl/referendum2023/data/csv/wyniki_referendum_po_obwodach_csv.zip", "2026-12-02")
    got = sums(d)
    return d, {
        "What it is": "Poland's national referendum of October 15, 2023: four questions on one card, results by precinct commission. Held with the parliamentary election.",
        "Publisher": "National Electoral Commission, Poland (Państwowa Komisja Wyborcza)",
        "Published at": "https://referendum2023.pkw.gov.pl/referendum2023/data/csv/wyniki_referendum_po_obwodach_csv.zip",
        "Date fetched": when,
        "Terms": "terms not stated",
        "A poll is": "a precinct commission (obwodowa komisja), including those abroad and on ships",
        "Questions": [f"q{q}: tak (yes) / nie (no)" for q in range(1, 5)],
        "Columns": "place (commune|address, so commissions in one building can be compared), type (domestic or abroad), electors (entitled to vote), cast (cards taken from the ballot box), q<N>_rejected (invalid votes on that question).",
        "Totals": "The publisher's file has no total row. Sums of this file: " + "; ".join(f"q{q} {a:,} tak / {b:,} nie" for q, (a, b) in got.items())
                  + ". The referendum project compared these with the Commission's national totals: each question is 215 votes short, which is the size of two commissions "
                    "(the military contingents at At Tiri and Al Asad) whose rows in the published file carry no counts. Those two empty rows are left out here.",
    }


def poland_2015(ctx):
    import xlrd
    base = latest(ctx.raw / "pl-nat-2015-09-06")
    z = zipfile.ZipFile(base / "wyniki_referendum.zip")
    inner = zipfile.ZipFile(io.BytesIO(z.read("ref2015obw.zip")))
    sh = xlrd.open_workbook(file_contents=inner.read("ref2015obw.xls")).sheet_by_index(0)
    assert [sh.cell_value(1, j) for j in (29, 30, 31, 32)] == ["gł. niew.", "ważne", '"tak"', '"nie"'], "ref2015obw.xls: columns moved"
    rows = []
    for i in range(2, sh.nrows):
        r = sh.row_values(i)
        teryt, gmina, nr, adres, kraj = str(r[0]).strip(), str(r[1]).strip(), str(r[4]).split(".")[0], str(r[5]).strip(), str(r[10]).strip()
        for q, c in ((1, 29), (2, 33), (3, 37)):
            rows.append((f"{teryt}|{gmina}|{nr}", f"{gmina} nr {nr}", f"{teryt}|{gmina}|{adres.upper()}", "domestic" if kraj == "Polska" else "abroad",
                         q, r[c + 2], r[c + 3], r[c + 1], r[c], r[25], r[12]))
    d = pd.DataFrame(rows, columns=["unit", "name", "place", "type", "q", "opt1", "opt2", "valid", "rejected", "cast", "electors"])
    for c in ("opt1", "opt2", "valid", "rejected", "cast", "electors"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    w = xlrd.open_workbook(file_contents=z.read("ref2015woj.xls")).sheet_by_index(0)
    got = sums(d)
    for q, c in ((1, 20), (2, 24), (3, 28)):
        want = tuple(int(sum(w.cell_value(i, c + k) for i in range(2, w.nrows) if isinstance(w.cell_value(i, c + k), float))) for k in (2, 3))
        assert got[q] == want, f"pl-nat-2015 q{q}: commissions {got[q]} vs voivodeship table {want}"
    m = manifest(base)
    return d, {
        "What it is": "Poland's national referendum of September 6, 2015: three questions, results by precinct commission.",
        "Publisher": "National Electoral Commission, Poland (Państwowa Komisja Wyborcza)",
        "Published at": m["wyniki_referendum.zip"][0] + " (ref2015obw.xls inside)",
        "Date fetched": m["wyniki_referendum.zip"][1],
        "Terms": "terms not stated",
        "A poll is": "a precinct commission (obwodowa komisja), including those abroad",
        "Questions": ["q1: single-member constituencies for the Sejm: tak (yes) / nie (no)", "q2: keep financing parties from the state budget: tak / nie", "q3: resolve doubts in tax law in the taxpayer's favour: tak / nie"],
        "Columns": "place (commune|address), type (domestic or abroad), electors, cast (cards taken from the ballot box), q<N>_rejected (invalid votes on that question).",
        "Totals": "For every question the commissions add up exactly to the publisher's own table by voivodeship (ref2015woj.xls in the same zip): "
                  + "; ".join(f"q{q} {a:,} tak / {b:,} nie" for q, (a, b) in got.items()) + ".",
    }


# --------------------------------------------------------------------------------------------------------- Hungary

def hungary_2022(ctx):
    base = latest(ctx.raw / "hu-nat-2022-04-03")
    S = pd.read_excel(next((base / "x").glob("ONEPSZ_Szavaz*")))
    head = S[S.KÉRDÉS_SORSZÁM.isna()].assign(key=lambda x: x.SZAVAZÓKÖR_AZON.str[:-1]).set_index("key")
    q = S[S.KÉRDÉS_SORSZÁM.notna()].copy()
    q["unit"] = q.SZAVAZÓKÖR_AZON.str[:-1]
    d = pd.DataFrame({"unit": q.unit.values, "q": q.KÉRDÉS_SORSZÁM.astype(int).values, "opt1": q.IGEN_SZAVAZAT.values, "opt2": q.NEM_SZAVAZAT.values,
                      "valid": q.ÉRVÉNYES_SZAVAZATOK.values, "rejected": q.ÉRVÉNYES_SZAVAZATOT_NEM_TARTALMAZÓ_SZAVAZÓLAPOK.values})
    name = lambda s: str(int(s)) if pd.notna(s) and float(s) == int(s) else str(s)
    d["name"] = d.unit.map((head.TELEPÜLÉS.astype(str) + " " + head.SZAVAZÓKÖR.map(name)).to_dict())
    d["electors"] = d.unit.map(head.VÁLASZTÓPOLGÁR.to_dict())
    d["cast"] = d.unit.map(head.URNÁBAN_LEVŐ.to_dict())
    m = manifest(base)
    got = sums(d)
    # the same publisher's national result and its count of votes sent by post, in two more files of the same zip
    nat = pd.read_excel(next((base / "x").glob("ONEPSZ_Eredm*"))).set_index("KÉRDÉS_SORSZÁM")
    post = pd.read_excel(next((base / "x").glob("ONEPSZ_Lev*"))).dropna(subset=["KÉRDÉS_SORSZÁM"]).set_index("KÉRDÉS_SORSZÁM")
    for q in range(1, 5):
        want = (int(nat.IGEN_SZAVAZAT[q]), int(nat.NEM_SZAVAZAT[q]))
        have = (got[q][0] + int(post.IGEN_SZAVAZAT[q]), got[q][1] + int(post.NEM_SZAVAZAT[q]))
        assert have == want, f"hu-nat-2022 q{q}: stations + post {have} vs national {want}"
    return d, {
        "What it is": "Hungary's referendum of April 3, 2022: four questions, results by polling station. Held with the parliamentary election.",
        "Publisher": "National Election Office, Hungary (Nemzeti Választási Iroda)",
        "Published at": m["final_results.zip"][0] + " (ONEPSZ_Szavazóköri_jkv_20220502.xlsx inside)",
        "Date fetched": m["final_results.zip"][1],
        "Terms": "terms not stated",
        "A poll is": "a polling station (szavazókör)",
        "Questions": [f"q{q}: igen (yes) / nem (no)" for q in range(1, 5)],
        "Columns": "electors (választópolgár), cast (ballot papers found in the box, urnában lévő), q<N>_rejected (ballot papers with no valid vote on that question; most of this referendum's ballots were spoiled on purpose).",
        "Totals": "For all four questions, the stations plus the votes sent by post (counted centrally and published in a separate file of the same zip; not in this file) "
                  "add up exactly to the publisher's national Yes and No. This file holds " + "; ".join(f"q{q} {a:,} igen / {b:,} nem" for q, (a, b) in got.items()) + ".",
    }


# -------------------------------------------------------------------------------------------------------- Slovakia

def slovakia_2015(ctx):
    base = latest(ctx.raw / "sk-nat-2015-02-07")
    n = lambda v: int(str(v).replace("\xa0", "").replace(" ", "") or 0)
    rows = []
    for f in sorted((base / "b").glob("*.json")):
        for r in json.load(open(f, encoding="utf-8"))["data"]:
            rows.append((f.name[:-6], r["id"], int(r["c01"]), n(r["c02"]), n(r["c04"]), n(r["c06"])))
    d = pd.DataFrame(rows, columns=["unit", "name", "q", "opt1", "opt2", "rejected"])
    want = {1: (892719, 39088), 2: (873224, 52389), 3: (853241, 69349)}
    got = sums(d)
    assert got == want, f"sk-nat-2015: wards {got} vs national {want}"
    return d, {
        "What it is": "Slovakia's referendum of February 7, 2015: three questions on marriage, adoption and sex education, results by electoral ward.",
        "Publisher": "Statistical Office of the Slovak Republic",
        "Published at": "https://volby.statistics.sk/ref/ref2015/en/tab05.html (one data file for each ward, e.g. https://volby.statistics.sk/ref/ref2015/json/tab05b/529435.1b.json)",
        "Date fetched": "2026-12-02",
        "Terms": "terms not stated",
        "A poll is": "an electoral ward (okrsok); the poll id is commune code.ward number, the name is the publisher's district|commune|ward key",
        "Questions": ["q1: marriage only between one man and one woman: yes / no", "q2: no adoption by same-sex couples: yes / no", "q3: schools cannot require classes on sexual behaviour or euthanasia: yes / no"],
        "Columns": "q<N>_rejected (ballots with no valid answer to that question, published beside Yes and No).",
        "Totals": "The wards add up exactly to the national Yes and No for all three questions (" + "; ".join(f"q{q} {a:,} / {b:,}" for q, (a, b) in got.items())
                  + "), as given on Wikipedia's article for the vote, which cites the Statistical Office.",
    }


# -------------------------------------------------------------------------------------------------------- Slovenia

def slovenia_2026(ctx):
    base = latest(ctx.raw / "si-nat-2026-10-11")
    rows, cover, names = [], {}, {}
    for q, folder in enumerate(sorted(p for p in base.iterdir() if p.is_dir()), 1):
        names[q] = folder.name.split("_", 1)[1]
        R = json.load(open(folder / "rezultati.json", encoding="utf-8"))
        nat = {r["st"]: r["gl"] for r in R["slovenija"]}
        dist = {(e["st"], o["st"]): {x["st"]: x["gl"] for x in o["rez"]} for e in R["enote"] for o in e["okraji"]}
        got = {0: 0, 1: 0}
        for f in sorted(folder.glob("volisca_*.json")):
            j = json.load(open(f, encoding="utf-8"))
            here = {0: 0, 1: 0}
            for v in j["vol"]:
                r = {x["st"]: x["gl"] for x in v["rez"]["rez"]}
                here[0] += r.get(0, 0); here[1] += r.get(1, 0)
                rows.append((f'{j["en_st"]:02d}|{j["st"]:02d}|{v["rpeid"]}', f'{v["naz"]} ({j["naz"]})', "polling place" if int(v["st"]) < 900 else "early or special",
                             q, r.get(1), r.get(0), v["rez"]["velj"], v["rez"].get("nev"), v["rez"].get("glas"), v["udel"]["upr"]))
            tot = dist[(j["en_st"], j["st"])]
            assert here[0] <= tot[0] and here[1] <= tot[1], f"si-nat-2026 question {q} district {j['naz']}: polling places exceed the district total"
            got[0] += here[0]; got[1] += here[1]
        cover[q] = (got[1], got[0], nat[1], nat[0])
    d = pd.DataFrame(rows, columns=["unit", "name", "type", "q", "opt1", "opt2", "valid", "rejected", "cast", "electors"])
    d = d[d.opt1.notna() & d.opt2.notna()]
    gloss = {"preiskava": "inquiry", "socialna_pomoc": "social assistance", "volilna_pravica_tujcev": "voting rights of foreigners", "rtv_prispevek": "broadcasting fee"}
    return d, {
        "What it is": "Slovenia's four referendums of October 11, 2026 (one legislative, three advisory), held on one day, results by polling place.",
        "Publisher": "State Election Commission, Slovenia (Državna volilna komisija)",
        "Published at": "https://volitve.dvk-rs.si (one site for each referendum, e.g. https://volitve.dvk-rs.si/referendum-preiskava/data/volisca_01_01.json)",
        "Date fetched": "2026-12-02",
        "Terms": "terms not stated",
        "A poll is": "a polling place, or a district's early-voting or other special entry (numbered 900 and up, type \"early or special\")",
        "Questions": [f"q{q}: the referendum the publisher files under \"{names[q].replace('_', ' ')}\" ({gloss.get(names[q], '?')}): za (for) / proti (against)" for q in sorted(names)],
        "Columns": "type, electors (entitled to vote), q<N>_cast (ballots handed in) and q<N>_rejected (invalid ballots) for each referendum.",
        "Totals": "Votes by post, from abroad and at special polling places are published only inside district and national totals, so the polling places cannot add up to the national result. "
                  "Checked instead: in every district and referendum the polling places add up to no more than the publisher's district total. This file holds "
                  + "; ".join(f"q{q} {a:,} for / {b:,} against of the national {na:,} / {nb:,}" for q, (a, b, na, nb) in cover.items()) + ".",
    }


# ------------------------------------------------------------------------------------------------ Massachusetts 2024

def massachusetts_2024(ctx):
    vote_id = "us-ma-2024-11-05"
    base = latest(ctx.raw / vote_id)
    rows = []
    for f in sorted(base.glob("q*_precincts.csv")):
        q = int(f.name[1:].split("_")[0])
        x = pd.read_csv(f, thousands=",", dtype={"Ward": str, "Pct": str})
        x = x[~x.Locality.astype(str).str.upper().str.startswith("TOTAL")]
        rows.append(pd.DataFrame({"unit": x.Locality.astype(str) + "|" + x.Ward.astype(str) + "|" + x.Pct.astype(str),
                                  "name": x.Locality.astype(str) + " " + x.Ward.astype(str) + " " + x.Pct.astype(str), "q": q,
                                  "opt1": pd.to_numeric(x.Yes, errors="coerce"), "opt2": pd.to_numeric(x.No, errors="coerce"),
                                  "blank": pd.to_numeric(x.Blanks, errors="coerce"), "cast": pd.to_numeric(x["Total Votes Cast"], errors="coerce")}))
    d = pd.concat(rows, ignore_index=True)
    want = json.load(open(ctx.project / "baseline/out/verify/ma_totals.json"))[vote_id]
    got = sums(d)
    for q, w in want.items():
        assert got[int(q)] == (w["yes"], w["no"]), f"{vote_id} q{q}: precincts {got[int(q)]} vs statewide {(w['yes'], w['no'])}"
    m = manifest(base)
    titles = {1: "let the State Auditor audit the Legislature", 2: "drop the MCAS test as a graduation requirement", 3: "let ride-share drivers form unions",
              4: "legalise some natural psychedelic substances", 5: "raise the minimum wage for tipped workers"}
    return d, {
        "What it is": "Massachusetts' five statewide ballot questions of November 5, 2024, results by precinct. Held with the presidential election.",
        "Publisher": "Secretary of the Commonwealth of Massachusetts (PD43+ election statistics)",
        "Published at": "https://electionstats.state.ma.us/ballot_questions/search/year_from:2024/year_to:2024 (one download for each question, e.g. " + m["q1_precincts.csv"][0] + ")",
        "Date fetched": m["q1_precincts.csv"][1],
        "Terms": "terms not stated",
        "A poll is": "a precinct (town|ward|precinct)",
        "Questions": [f"q{q}: {titles[q]}: Yes / No" for q in sorted(titles)],
        "Columns": "cast (total votes cast in the precinct), q<N>_blank (ballots left blank on that question).",
        "Totals": "For all five questions the precincts add up exactly to the statewide Yes and No shown by the same database: " + "; ".join(f"q{q} {a:,} / {b:,}" for q, (a, b) in sorted(got.items())) + ".",
    }


# ------------------------------------------------------------------------------- MEDSL precinct files (US states)

_YES = re.compile(r"^(?:YES|FOR|APPROVE|APPROVED|ACCEPT|ACCEPTED|FAVOR|IN FAVOR|RETAIN|BONDS[ -]+YES|LEVY[ -]+YES)\b|[-:] ?YES$")
_NO = re.compile(r"^(?:NO|AGAINST|REJECT|REJECTED|OPPOSE|OPPOSED|BONDS[ -]+NO|LEVY[ -]+NO)\b|[-:] ?NO$")


def medsl_statewide(ctx, vote_id, offices=None):
    """The statewide contests of one MEDSL precinct file as (poll, office, d, r, y, n): Democrat, Republican, Yes-type and
    No-type votes, vote modes added up within a precinct (the TOTAL row where the state gives one). Read in pieces: the
    California file is 400 MB. `offices` keeps only those contests."""
    if vote_id in ctx.medsl:
        return ctx.medsl[vote_id]
    z = zipfile.ZipFile(latest(ctx.raw / vote_id) / "medsl.zip")
    name = [n for n in z.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX")][0]
    parts = []
    with z.open(name) as f:
        for ch in pd.read_csv(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), dtype=str, keep_default_na=False, chunksize=400_000):
            ch.columns = [c.lower() for c in ch.columns]
            if "stage" in ch:
                ch = ch[ch.stage.str.upper().isin(["GEN", ""])]
            sw = ch.district.str.upper().isin(["STATEWIDE", ""])
            if "dataverse" in ch:
                sw &= ~ch.dataverse.str.upper().eq("LOCAL")
            ch = ch[sw]
            if offices is not None:
                ch = ch[ch.office.isin(offices)]
            c = ch.candidate.str.strip().str.upper()
            p = ch.party_simplified.str.upper() if "party_simplified" in ch else pd.Series("", index=ch.index)
            side = pd.Series("", index=ch.index)
            side[p == "DEMOCRAT"] = "d"; side[p == "REPUBLICAN"] = "r"
            side[c.str.contains(_YES)] = "y"; side[c.str.contains(_NO)] = "n"
            ch = ch.assign(side=side)[side != ""]
            if "magnitude" not in ch:
                ch = ch.assign(magnitude="1")
            parts.append(ch[["county_name", "jurisdiction_name", "precinct", "office", "mode", "votes", "side", "candidate", "magnitude"]])
    sw = pd.concat(parts, ignore_index=True)
    sw["votes"] = pd.to_numeric(sw.votes, errors="coerce").fillna(0)
    sw["unit"] = sw.county_name.str.strip() + " | " + sw.jurisdiction_name.str.strip() + " | " + sw.precinct.str.strip()
    sw["mode"] = sw["mode"].str.upper()
    has_total = sw.groupby(["unit", "office"])["mode"].transform(lambda m: (m == "TOTAL").any())
    sw = sw[(~has_total) | (sw["mode"] == "TOTAL")]
    who = sw[sw.side.isin(["d", "r"])].groupby(["office", "side"]).candidate.agg(lambda s: s.value_counts().index[0]).unstack().reindex(columns=["d", "r"])
    who["seats"] = pd.to_numeric(sw.magnitude, errors="coerce").fillna(1).groupby(sw.office).max().reindex(who.index)
    t = sw.groupby(["unit", "office", "side"]).votes.sum().unstack(fill_value=0).reset_index()
    for k in "drny":
        if k not in t:
            t[k] = 0
    ctx.medsl[vote_id] = (t, who)
    return t, who


def _medsl_long(t, a, b, min_polls=100):
    rows = t[(t[a] + t[b]) > 0]
    rows = rows[rows.groupby("office")[a].transform("size") >= min_polls]
    return _medsl_rows(rows, a, b)


def _medsl_races(t, who):
    """The statewide two-party races: one seat, a Democrat and a Republican, on the ballot at nine polls in ten or more
    (a county's own race can cover half a state's precincts)."""
    rows = t[(t.y == 0) & (t.n == 0) & ((t.d + t.r) > 0)]
    two = who[who.d.notna() & who.r.notna() & (who.seats == 1)].index
    rows = rows[rows.office.isin(two)]
    rows = rows[rows.groupby("office").d.transform("size") >= 0.9 * rows.unit.nunique()]
    return _medsl_rows(rows, "d", "r")


def _medsl_rows(rows, a, b):
    d = pd.DataFrame({"unit": rows.unit, "name": rows.unit.str.split(" | ", regex=False).str[-1] + " (" + rows.unit.str.split(" | ", regex=False).str[0].str.title() + ")",
                      "q": rows.office, "opt1": rows[a].astype(int), "opt2": rows[b].astype(int)})
    return d.sort_values(["unit", "q"]).reset_index(drop=True)


def _medsl_info(ctx, vote_id, what, poll, questions, got, extra=""):
    m = manifest(latest(ctx.raw / vote_id))
    return {
        "What it is": what,
        "Publisher": "MIT Election Data and Science Lab (MEDSL), which compiles the precinct returns published by the state's counties. The counts are the counties'; the file is MEDSL's.",
        "Published at": m["medsl.zip"][0],
        "Date fetched": m["medsl.zip"][1],
        "Terms": "terms not stated",
        "A poll is": poll,
        "Questions": questions,
        "Totals": "MEDSL's file has no total rows. Every vote in it for these contests is in this file: " + "; ".join(f"{q} {a:,} / {b:,}" for q, (a, b) in got.items()) + "." + extra,
    }


def arizona_races(ctx):
    t, who = medsl_statewide(ctx, "us-az-2022-11-08")
    d = _medsl_races(t, who)
    labels = {q: slug(q) for q in pd.unique(d.q)}
    got = sums(d)
    qs = [f"{labels[q]}: {q.title()}: {who.d[q].title()} (Democrat) first / {who.r[q].title()} (Republican) second" for q in labels]
    info = _medsl_info(ctx, "us-az-2022-11-08", "Arizona's general election of November 8, 2022: the six statewide two-party races, results by precinct, all counties.",
                       "a precinct (county | county | precinct)", qs, got,
                       " The Democrat's votes are in the _first column and the Republican's in the _second column; other candidates and write-ins are left out.")
    return d, info, {"labels": labels, "words": ("first", "second")}


def georgia_races(ctx):
    t, who = medsl_statewide(ctx, "us-ga-2022-11-08")
    d = _medsl_races(t, who)
    labels = {q: slug(q) for q in pd.unique(d.q)}
    got = sums(d)
    qs = [f"{labels[q]}: {q.title()}: {who.d[q].title()} (Democrat) first / {who.r[q].title()} (Republican) second" for q in labels]
    info = _medsl_info(ctx, "us-ga-2022-11-08", "Georgia's general election of November 8, 2022: the nine statewide two-party races, results by precinct.",
                       "a precinct (county | county | precinct)", qs, got,
                       " The Democrat's votes are in the _first column and the Republican's in the _second column; other candidates and write-ins are left out.")
    return d, info, {"labels": labels, "words": ("first", "second")}


def maricopa_ballot(ctx):
    t, _ = medsl_statewide(ctx, "us-az-2022-11-08")
    d = _medsl_long(t[(t.y > 0) | (t.n > 0)], "y", "n")
    assert d.unit.str.startswith("MARICOPA | ").all(), "Yes/No contests outside Maricopa County: check the file"
    d["unit"] = d.unit.str.split(" | ", regex=False).str[-1]
    d["name"] = d.unit.str.split(" ", n=1).str[-1].str.title()
    labels = {q: slug(q) for q in pd.unique(d.q)}
    got = sums(d)
    qs = [f"{labels[q]}: {q.title()}: Yes / No" for q in labels]
    info = _medsl_info(ctx, "us-az-2022-11-08", "Maricopa County, Arizona, general election of November 8, 2022: the 63 Yes/No contests on the county's ballot "
                       "(ten state propositions and 53 judges to retain or not), results by precinct. MEDSL's Arizona file carries Yes/No contests for Maricopa County only.",
                       "a Maricopa County precinct (number and name, e.g. 0001 ACACIA)", qs, got)
    return d, info, {"labels": labels}


def california_2024(ctx):
    vote_id = "us-ca-2024-11-05"
    M = json.load(open(ctx.project / "baseline/medsl_measures.json"))[vote_id]
    assert M["status"] == "kept" and M["variant"] == "all"
    offices = [m["office"] for m in M["measures"]]
    t, _ = medsl_statewide(ctx, vote_id, offices=set(offices))
    t = t[t.office.isin(offices)]
    rows = t[(t.y + t.n) > 0]
    d = pd.DataFrame({"unit": rows.unit.str.replace(" | ", "|", regex=False), "name": rows.unit.str.split(" | ", regex=False).str[0] + " " + rows.unit.str.split(" | ", regex=False).str[-1],
                      "q": rows.office.str.replace("PROPOSITION ", "").astype(int), "opt1": rows.y.astype(int), "opt2": rows.n.astype(int)})
    d = d.sort_values(["unit", "q"]).reset_index(drop=True)
    got = sums(d)
    notes = []
    for m in M["measures"]:
        q = int(m["office"].replace("PROPOSITION ", ""))
        y, n = got[q]
        assert abs(y - m["official_yes"]) <= 0.005 * m["official_yes"] and abs(n - m["official_no"]) <= 0.005 * m["official_no"], f"{vote_id} {m['office']}"
        notes.append(f"prop {q} {y:,} / {n:,} (official {m['official_yes']:,} / {m['official_no']:,})")
    info = _medsl_info(ctx, vote_id, "California's ten statewide propositions of November 5, 2024, results by precinct. Held with the presidential election.",
                       "a precinct (county|county|precinct)", [f"prop{q}: Proposition {q}: Yes / No" for q in sorted(got)], {})
    info["Totals"] = ("MEDSL's file has no total rows. The precinct sums are within half a percent of the official statewide Yes and No for every proposition, not equal to them "
                      "(a compilation of 58 counties' files): " + "; ".join(notes) + ".")
    return d, info, {"prefix": "prop"}


# ------------------------------------------------------------------------------------------------------- refused

def alberta_2021(ctx):
    import openpyxl
    base = latest(ctx.project / "raw/elections/ab2021")
    m = manifest(base)
    parts, want, text = [], {}, {}
    for q, f in ((1, "equalization.xlsx"), (2, "daylight_saving.xlsx")):
        rows = list(openpyxl.load_workbook(base / f, read_only=True).active.iter_rows(values_only=True))
        text[q] = str(rows[1][0]).strip()
        assert list(rows[2][:7]) == ["Jurisdiction", "Includes results from", "Number of Electors Who Voted", "Yes", "No", "Rejected as Blank (Declined)", "Rejected for Other Reasons"], f
        for r in rows[3:]:
            if r[0] is None:
                if r[1] == "Provincial Total":
                    want[q] = (int(r[3]), int(r[4]))
                continue
            parts.append((str(r[0]).strip(), str(r[0]).strip().title(), q, int(r[3]), int(r[4]), int(r[2]), int(r[5]), int(r[6])))
    d = pd.DataFrame(parts, columns=["unit", "name", "q", "opt1", "opt2", "cast", "declined", "rejected"])
    got = sums(d)
    assert got == want, f"ca-ab-2021: jurisdictions {got} vs provincial total {want}"
    return d, {
        "What it is": "Alberta's referendum of October 18, 2021: two questions, held with the municipal elections, results by municipality. SNIFFTEST should turn this file away: it has two questions and the check needs three.",
        "Publisher": "Elections Alberta",
        "Published at": m["equalization.xlsx"][0] + " and " + m["daylight_saving.xlsx"][0],
        "Date fetched": m["equalization.xlsx"][1],
        "Terms": "Elections Alberta's terms and conditions, https://www.elections.ab.ca/terms-conditions/. The referendum project's sources page records them as allowing non-commercial use with Elections Alberta named as the source. The publisher's exact wording is not recorded here.",
        "A poll is": "a municipality (results were counted by the municipalities, not by voting area)",
        "Questions": [f"q{q}: {text[q]} Yes / No" for q in (1, 2)],
        "Columns": "q<N>_cast (electors who voted), q<N>_declined (rejected as blank) and q<N>_rejected (rejected for other reasons).",
        "Totals": "The municipalities add up exactly to the publisher's own Provincial Total row on both questions: " + "; ".join(f"q{q} {a:,} Yes / {b:,} No" for q, (a, b) in got.items()) + ".",
    }


def calgary_2021(ctx):
    base = latest(ctx.raw / "ca-ab-calgary-2021-10-18")
    x = pd.read_csv(base / "by_station.csv")
    qn = {"Referendum Vote 1": 1, "Referendum Vote 2": 2, "Vote of the Electors": 3}
    x["q"] = x.questiontype.map(qn)
    x["yes"] = x.choice.str.endswith("YES")       # PRO-YES / PRO-NO (provincial questions), NON-YES / NON-NO (the city's)
    x["unit"] = x.ward.astype(str) + "|" + x.votingstationcode.astype(str) + "|" + x.votingstationtype
    w = x.pivot_table(index=["unit", "votingstation", "votingstationtype", "q"], columns="yes", values="votes", aggfunc="sum").reset_index()
    d = pd.DataFrame({"unit": w.unit, "name": w.votingstation, "type": w.votingstationtype, "q": w.q, "opt1": w[True], "opt2": w[False]})
    m = manifest(base)
    got = sums(d)
    prov = alberta_2021(ctx)[0]                 # Elections Alberta's own row for Calgary on the two provincial questions
    for q in (1, 2):
        r = prov[(prov.unit == "CALGARY") & (prov.q == q)].iloc[0]
        assert got[q] == (int(r.opt1), int(r.opt2)), f"calgary-2021 q{q}: stations {got[q]} vs Elections Alberta's Calgary row {(int(r.opt1), int(r.opt2))}"
    return d, {
        "What it is": "City of Calgary, October 18, 2021: the two provincial referendum questions and the city's own fluoride question, results by voting station.",
        "Publisher": "City of Calgary (Open Calgary)",
        "Published at": m["by_station.csv"][0],
        "Date fetched": m["by_station.csv"][1],
        "Terms": "terms not stated",
        "A poll is": "a voting station (ward|station code|station type)",
        "Questions": ["q1: remove equalization from the constitution (provincial): Yes / No", "q2: year-round daylight saving time (provincial): Yes / No", "q3: put fluoride back in the city's water (municipal): Yes / No"],
        "Columns": "type (the kind of voting station).",
        "Totals": "The publisher's file has no total row. On the two provincial questions the stations add up exactly to Elections Alberta's own figures for Calgary. Sums of this file: "
                  + "; ".join(f"q{q} {a:,} Yes / {b:,} No" for q, (a, b) in sorted(got.items())) + ".",
    }


def pei_2019(ctx):
    f = ctx.raw / "_lanes/canada/ca-pe-2019-04-23/summ_20190601132338.html"
    t = f.read_text(encoding="utf-8", errors="replace")
    import html as H
    rows = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S | re.I):
        c = [H.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, flags=re.S | re.I)]
        if len(c) == 4 and c[0].isdigit():
            rows.append((f"{int(c[0]):02d}", f"District {int(c[0])}", 1, int(c[2]), int(c[1]), int(c[3])))
    d = pd.DataFrame(rows, columns=["unit", "name", "q", "opt1", "opt2", "total"])
    assert len(d) == 27 and (d.opt1 + d.opt2 == d.total).all(), "PEI summary page: 27 districts expected, Yes + No = Total Votes"
    d = d.drop(columns="total")
    got = sums(d)
    return d, {
        "What it is": "Prince Edward Island's referendum on electoral reform of April 23, 2019: one question, held with the provincial election, results by district. SNIFFTEST should turn this file away: it has one question (and 27 polls).",
        "Publisher": "Elections Prince Edward Island",
        "Published at": "http://results.electionspei.ca/provincial/results_2019/ (the referendum summary page, as kept by the Internet Archive on June 1, 2019: https://web.archive.org/web/20190601132338/http://results.electionspei.ca/provincial/results_2019/)",
        "Date fetched": "2026-12-02",
        "Terms": "terms not stated",
        "A poll is": "an electoral district (poll-by-poll pages were kept by the archive for one district only, so this file is by district)",
        "Questions": ["1: Should Prince Edward Island change its voting system to a mixed member proportional voting system? Yes / No"],
        "Totals": f"Yes + No equals the page's own Total Votes in every district. Sums: {got[1][0]:,} Yes / {got[1][1]:,} No.",
        "Notes": "Laid out with one row for each question at each poll (poll, question, yes, no), because a one-question file has nothing to put side by side.",
    }


# ---------------------------------------------------------------------------------------------- Switzerland (map)

SWISS_DAY = "2026-11-29"
SWISS_MAP = ("https://dam-api.bfs.admin.ch/hub/api/dam/assets/34367751/master", "swiss_commune_boundaries_2025.zip", "https://statistik.admin.ch/en/asset/34367751")


def switzerland(ctx):
    vote_id = "ch-nat-" + SWISS_DAY
    base = latest(ctx.raw / vote_id)
    j = json.load(open(base / "communes.json", encoding="utf-8"))
    rows, titles, nat = [], {}, {}
    for q, v in enumerate(sorted(j["schweiz"]["vorlagen"], key=lambda v: v["reihenfolgeAnzeige"]), 1):
        titles[q] = next((t["text"] for t in v["vorlagenTitel"] if t.get("langKey") == "en"), v["vorlagenTitel"][0]["text"])
        nat[q] = (v["resultat"]["jaStimmenAbsolut"], v["resultat"]["neinStimmenAbsolut"])
        for k in v["kantone"]:
            for g in k["gemeinden"]:
                x = g["resultat"]
                if x.get("jaStimmenAbsolut") is None or x.get("neinStimmenAbsolut") is None:
                    continue
                rows.append((str(g["geoLevelnummer"]), f'{g["geoLevelname"]} ({k["geoLevelname"]})', k["geoLevelname"], q, x["jaStimmenAbsolut"], x["neinStimmenAbsolut"],
                             x.get("gueltigeStimmen"), x.get("eingelegteStimmzettel"), x.get("anzahlStimmberechtigte")))
    d = pd.DataFrame(rows, columns=["unit", "name", "canton", "q", "opt1", "opt2", "valid", "cast", "electors"])
    d["valid"] = pd.to_numeric(d.valid, errors="coerce").fillna(d.opt1 + d.opt2)
    got = sums(d)
    assert got == nat, f"{vote_id}: communes {got} vs national {nat}"
    ctx.swiss = d
    m = manifest(base)
    ref = {s["spatial_unit"]: s["spatial_date"] for s in j.get("spatial_reference", [])}
    return d.drop(columns="canton"), {
        "What it is": f"Switzerland's federal vote of {datetime.date.fromisoformat(SWISS_DAY).strftime('%B %-d, %Y')}: {len(titles)} proposals, results by commune.",
        "Publisher": "Federal Statistical Office, Switzerland (BFS/OFS), the voteinfo open-data file",
        "Published at": m["communes.json"][0],
        "Date fetched": m["communes.json"][1],
        "Terms": "terms not stated in the file. The Federal Statistical Office's open data is generally published as \"OPEN-BY\" (free use, the source must be given); that was not checked for this file.",
        "A poll is": "a commune; the poll id is the federal commune number (BFS-Nummer). A few entries are a canton's Swiss abroad or postal voters, numbered outside the commune list",
        "Questions": [f"q{q}: {titles[q]}: Ja (yes) / Nein (no)" for q in sorted(titles)],
        "Columns": "electors (Stimmberechtigte), q<N>_cast (ballot papers handed in). The file says its communes are those of " + ref.get("voge", "?") + ".",
        "Totals": "The communes add up exactly to the publisher's own national Yes and No for every proposal: " + "; ".join(f"q{q} {a:,} / {b:,}" for q, (a, b) in got.items()) + ".",
    }


def fetch(url, dest, ctx):
    """Download one boundary file, only when asked to. -> True when the file is there."""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 0:
        return True
    if not ctx.download:
        ctx.by_hand.append((url, dest))
        return False
    import urllib.request
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return True
    except Exception as e:                      # the site said no: leave it for a person
        ctx.by_hand.append((url, dest))
        print(f"   could not fetch {url}: {e}")
        return False


def swiss_map(out, ctx):
    """The Federal Statistical Office's generalised commune boundaries beside the results, and how many commune numbers match.
    The zip is kept as published; its WGS84 commune layer is also copied out beside it, unchanged, ready to drop on the page."""
    url, name, page = SWISS_MAP
    folder = out / f"switzerland-{SWISS_DAY}"
    if not fetch(url, folder / name, ctx):
        return None
    z = zipfile.ZipFile(folder / name)
    layer = [n for n in z.namelist() if re.search(r"Communes_K4_\d{8}_4326\.geojson$", n)]
    assert layer, "no commune layer (Communes_K4_<date>_4326.geojson) in the boundary zip: " + ", ".join(z.namelist()[:20])
    raw = z.read(layer[0])
    (folder / "swiss_communes_2025.geojson").write_bytes(raw)
    feats = json.loads(raw)["features"]
    shapes = {str(f["properties"]["GDENR"]): f["properties"]["GDENAME"] for f in feats}
    names = ctx.swiss.drop_duplicates("unit").set_index("unit").name
    polls = list(names.index)
    hit = [p for p in polls if p in shapes]
    stat = {"layer": layer[0], "field": "GDENR", "shapes": len(shapes), "polls": len(polls), "matched": len(hit),
            "polls_without_shape": [(p, names[p]) for p in polls if p not in shapes], "shapes_without_poll": [(k, v) for k, v in shapes.items() if k not in set(polls)]}
    with open(folder / "SOURCE.txt", "a", encoding="utf-8") as f:
        f.write(f"\nMap: {name} is the Federal Statistical Office's generalised commune boundaries (\"Generalisierte Gemeindegrenzen: Geodaten\"), edition 2025, communes as of January 1, 2025, "
                f"exactly as published ({page}, file {url}, fetched {datetime.date.today().isoformat()}). Terms, in the publisher's words: \"OPEN-BY — Open use - Must provide the source\"; "
                f"\"Eine Quellenangabe ist Pflicht (Autor, Titel und Link zum Datensatz)\" (https://www.bfs.admin.ch/de/nutzungsbedingungen). Source: Federal Statistical Office (BFS), ThemaKart.\n"
                f"swiss_communes_2025.geojson is one layer copied out of that zip, unchanged ({layer[0].split('/', 1)[1]}: longitude and latitude, {len(shapes):,} communes). "
                f"Its field GDENR holds the commune number, which is the poll id.\n"
                f"Match: {len(hit):,} of the {len(polls):,} polls ({len(hit) / len(polls):.1%}) have a shape, and {len(hit):,} of the {len(shapes):,} shapes have a poll. "
                f"The results use the communes of January 1, 2026; the newest boundary edition found is 2025, so communes that merged on January 1, 2026 do not match, "
                f"and a canton's Swiss abroad have no shape.\n"
                f"Polls without a shape: {'; '.join(f'{p} {n}' for p, n in stat['polls_without_shape']) or 'none'}.\n"
                f"Shapes without a poll: {'; '.join(f'{p} {n}' for p, n in stat['shapes_without_poll']) or 'none'}.\n")
    return stat


# ----------------------------------------------------------------------------------------------- Maricopa (map)

MARICOPA_MAP = ("https://services.arcgis.com/ykpntM6e3tHvzKRJ/arcgis/rest/services/Maricopa_County_Voting_Precincts_(2022-)/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson",
                "maricopa_voting_precincts_2022.geojson", "https://www.arcgis.com/home/item.html?id=7d09ef3de321489cbd8d47a416fca54b")


def maricopa_map(out, ctx, polls):
    url, name, page = MARICOPA_MAP
    folder = out / "arizona-2022-maricopa-ballot"
    if not fetch(url, folder / name, ctx):
        return None
    g = json.load(open(folder / name, encoding="utf-8"))
    feats = g["features"]
    ids = {f["properties"]["BdVal"]: f["properties"]["BdName"] for f in feats}
    num = {p: p.split(" ", 1)[0] for p in polls}
    hit = [p for p in polls if num[p] in ids]
    same_name = [p for p in hit if p.split(" ", 1)[1].strip().upper() == str(ids[num[p]]).strip().upper()]
    stat = {"shapes": len(ids), "polls": len(polls), "matched": len(hit), "same_name": len(same_name),
            "polls_without_shape": [p for p in polls if num[p] not in ids], "shapes_without_poll": sorted(set(ids) - set(num.values()))}
    with open(folder / "SOURCE.txt", "a", encoding="utf-8") as f:
        f.write(f"\nMap: {name} is Maricopa County's own \"Maricopa County Voting Precincts (2022-2025)\" layer as GeoJSON ({page}, fetched {datetime.date.today().isoformat()} from {url}). "
                f"The county describes it as the 935 precincts approved on March 9, 2022 for the 2022 elections. Terms: no licence is stated; the item carries a disclaimer "
                f"(\"Maricopa County does not guarantee that any information contained within this dataset is accurate, complete or current\") and the credit line \"Maricopa County Elections GIS www.maricopa.vote\".\n"
                f"Its field BdVal holds the four-digit precinct number, which is the first word of the poll id (BdVal 0001 and BdName ACACIA is poll \"0001 ACACIA\"). "
                f"{len(hit):,} of the {len(polls):,} polls ({len(hit) / len(polls):.1%}) have a shape by number, and {len(same_name):,} of those carry the same name. "
                f"{len(stat['shapes_without_poll'])} shapes have no poll (precincts with no votes on these contests in the results file).\n")
    return stat


# ------------------------------------------------------------------------------------------------------------ ugly

FR = {"poll": "Bureau de vote", "name": "Lieu de vote", "type": "Type", "yes": "Oui", "no": "Non", "rejected": "Bulletins rejetés", "pct": "% Oui"}


def ugly(out, ctx):
    """Four hard-to-read versions of Alberta 2026, to try the page's reader on."""
    import numpy as np
    import openpyxl
    from openpyxl.styles import Alignment, Font
    folder = out / "ugly"
    folder.mkdir(parents=True, exist_ok=True)
    u = ctx.alberta
    made = []

    # (a) a workbook shaped like a database export
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for q in range(1, 11):
        ws = wb.create_sheet(f"Question {q}")
        ws.append([f"Results by voting area - Question {q}"])
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=9)
        ws["A1"].font = Font(bold=True, size=14)
        ws.append([])
        ws.append(["Electoral Division", None, "Poll", None, None, "Votes", None, None, "Names on List"])
        ws.append(["No.", "Name", "No.", "Voting Place", "Type", "Yes", "No", "Rejected", None])
        for a, b in (("A3", "B3"), ("C3", "E3"), ("F3", "H3"), ("I3", "I4")):
            ws.merge_cells(f"{a}:{b}")
            ws[a].alignment = Alignment(horizontal="center")
            ws[a].font = Font(bold=True)
        g = u[u.q == q]
        for ed, e in g.groupby("ed", sort=True):
            for r in e.itertuples():
                ws.append([ed, r.ed_name, r.unit, r.unit_name, r.unit_type, int(r.opt1), int(r.opt2), int(r.rejected), None if pd.isna(r.electors) else int(r.electors)])
            ws.append([None, None, None, f"Total {e.ed_name.iloc[0]}", None, int(e.opt1.sum()), int(e.opt2.sum()), int(e.rejected.sum()), int(e.electors.sum())])
            ws.cell(row=ws.max_row, column=4).font = Font(bold=True)
        ws.append([None, None, None, "Provincial Total (voting areas, advance and mobile polls)", None, int(g.opt1.sum()), int(g.opt2.sum()), int(g.rejected.sum()), None])
    wb.save(folder / "alberta_2026_export.xlsx")
    made.append(("alberta_2026_export.xlsx", "A workbook shaped like a database export: a title row, a blank row, a two-row header with merged cells, one sheet for each question, "
                 "a Total row after each of the 87 electoral divisions and a Provincial Total row at the foot of each sheet. 5,449 polls on each sheet."))

    # (b) semicolons, Windows-1252, French headings, spaces in thousands, decimal commas
    polls = u.drop_duplicates("unit")[["unit", "unit_name", "unit_type"]].rename(columns={"unit": FR["poll"], "unit_name": FR["name"], "unit_type": FR["type"]}).reset_index(drop=True)
    sp = lambda v: f"{int(v):,}".replace(",", " ")
    for q in range(1, 11):
        g = u[u.q == q].set_index("unit").reindex(polls[FR["poll"]])
        polls[f"Q{q} {FR['yes']}"] = g.opt1.map(sp).values
        polls[f"Q{q} {FR['no']}"] = g.opt2.map(sp).values
        polls[f"Q{q} {FR['rejected']}"] = g.rejected.map(sp).values
        pct = (100 * g.opt1 / (g.opt1 + g.opt2).where((g.opt1 + g.opt2) > 0))
        polls[f"Q{q} {FR['pct']}"] = pct.map(lambda v: "" if pd.isna(v) else f"{v:.1f}".replace(".", ",")).values
    polls.to_csv(folder / "alberta_2026_fr_cp1252.csv", sep=";", index=False, encoding="cp1252", lineterminator="\r\n")
    made.append(("alberta_2026_fr_cp1252.csv", "Semicolons between columns, Windows-1252 letters, Windows line ends, French headings (\"Bureau de vote\", \"Q1 Oui\", \"Q1 Non\", "
                 "\"Q1 Bulletins rejetés\", \"Q1 % Oui\"), a space as the thousands separator (\"2 566\") and percentages with a decimal comma (\"49,7\")."))

    # (c) long layout
    L = pd.DataFrame({"poll": u.unit, "name": u.unit_name, "place": u.place, "type": u.unit_type, "question": u.q, "yes": u.opt1, "no": u.opt2, "rejected": u.rejected})
    L.to_csv(folder / "alberta_2026_long.csv", index=False, encoding="utf-8", lineterminator="\n")
    made.append(("alberta_2026_long.csv", "One row for each question at each poll (poll, name, place, type, question, yes, no, rejected): 54,490 rows. Should give the same 145 marked counts as the standard file."))

    # (d) election night: 60% of polls not in yet
    w = to_wide(u[["unit", "name", "place", "type", "lat", "lon", "q", "opt1", "opt2"]])
    rng = np.random.default_rng(20261019)
    blank = np.zeros(len(w), dtype=bool)
    blank[rng.permutation(len(w))[:round(0.60 * len(w))]] = True
    counts = [c for c in w.columns if re.fullmatch(r"q\d+_(yes|no)", c)]
    w.loc[blank, counts] = pd.NA
    w.to_csv(folder / "alberta_2026_election_night.csv", index=False, encoding="utf-8", lineterminator="\n")
    made.append(("alberta_2026_election_night.csv", f"The standard file with the counts of {int(blank.sum()):,} of the 5,449 polls ({blank.mean():.0%}) left blank, as on election night while polls are still reporting. "
                 f"{int((~blank).sum()):,} polls have counts. Picked at random with a fixed seed, so the file is the same every time."))

    text = ["Ugly versions of Alberta 2026", "=============================", "",
            "The same published results as ../alberta-2026/alberta_2026.csv (Elections Alberta, October 19, 2026 referendum; see that folder's SOURCE.txt for the source and terms),",
            "written the way real offices' files often arrive. They are for trying the page's reader. Only the layout differs; no count was changed.", ""]
    for name, what in made:
        text += [f"{name}", f"  {what}", ""]
    text += ["Rejected ballots are Elections Alberta's own \"rejected\" count for each question at each poll.",
             "Made by tools/make_samples.py (SNIFFTEST). These files belong to their publisher. They are not part of the open-source tool."]
    (folder / "SOURCE.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    return made


# ------------------------------------------------------------------------------------------------------------ main

EVENTS = [
    Event("alberta-2026", "alberta_2026.csv", "Alberta referendum, October 19, 2026", alberta_2026),
    Event(f"switzerland-{SWISS_DAY}", f"switzerland_{SWISS_DAY}.csv", "Switzerland, federal vote of " + datetime.date.fromisoformat(SWISS_DAY).strftime("%B %-d, %Y"), switzerland),
    Event("taiwan-2018", "taiwan_2018.csv", "Taiwan referendums, November 24, 2018", taiwan_2018),
    Event("taiwan-2021", "taiwan_2021.csv", "Taiwan referendums, December 18, 2021", taiwan_2021),
    Event("poland-2015", "poland_2015.csv", "Poland referendum, September 6, 2015", poland_2015),
    Event("poland-2023", "poland_2023.csv", "Poland referendum, October 15, 2023", poland_2023),
    Event("hungary-2022", "hungary_2022.csv", "Hungary referendum, April 3, 2022", hungary_2022),
    Event("slovakia-2015", "slovakia_2015.csv", "Slovakia referendum, February 7, 2015", slovakia_2015),
    Event("slovenia-2026", "slovenia_2026.csv", "Slovenia referendums, October 11, 2026", slovenia_2026),
    Event("massachusetts-2024", "massachusetts_2024.csv", "Massachusetts ballot questions, November 5, 2024", massachusetts_2024),
    Event("california-2024", "california_2024.csv", "California propositions, November 5, 2024", california_2024),
    Event("arizona-2022-maricopa-ballot", "maricopa_2022_ballot.csv", "Maricopa County, Arizona, Yes/No contests, November 8, 2022", maricopa_ballot),
    Event("arizona-2022-races", "arizona_2022_races.csv", "Arizona statewide races, November 8, 2022", arizona_races),
    Event("georgia-2022-races", "georgia_2022_races.csv", "Georgia statewide races, November 8, 2022", georgia_races),
    Event("should-be-refused/alberta-2021", "alberta_2021.csv", "Alberta referendum, October 18, 2021", alberta_2021),
    Event("should-be-refused/calgary-2021", "calgary_2021.csv", "Calgary, October 18, 2021", calgary_2021),
    Event("should-be-refused/pei-2019", "pei_2019.csv", "Prince Edward Island referendum, April 23, 2019", pei_2019),
]


EXPECT = {     # why each file is worth trying; what the check found is added from its own output
    "alberta-2026": "The case the tool was built on.",
    "switzerland": "Large units (communes), four proposals.",
    "taiwan-2018": "The largest ballot here: ten questions at almost 16,000 stations. A test of speed.",
    "taiwan-2021": "Four questions, held on a day of their own.",
    "poland-2015": "Three questions, turnout under 8%, so many small polls.",
    "poland-2023": "Four questions on one card, held with a general election.",
    "hungary-2022": "Four questions answered almost alike everywhere, so one answer says little about another.",
    "slovakia-2015": "Nearly everyone who voted said Yes to all three.",
    "slovenia-2026": "Four referendums on one day, each counted on its own.",
    "massachusetts-2024": "Five ballot questions, by precinct.",
    "california-2024": "Ten propositions at 33,523 precincts, compiled from 58 counties' files. A test of speed.",
    "arizona-2022-maricopa-ballot": "The widest file: 63 contests on one ballot, 53 of them judges to keep or not.",
    "arizona-2022-races": "Six two-party races instead of questions. The first number is the Democrat's, the second the Republican's.",
    "georgia-2022-races": "Nine two-party races instead of questions. The first number is the Democrat's, the second the Republican's.",
    "alberta-2021": "Should be turned away: two questions, and the check needs three.",
    "calgary-2021": "Three questions at 259 voting stations: a small file. The command-line check does not turn it away.",
    "pei-2019": "Should be turned away: one question, at 27 districts.",
}


def run_lint(csv_path, repo):
    """Run the command-line check on one file. -> ("marked", n, counts checked) or ("refused", the message)."""
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, "lint_results.py", str(csv_path), "--out", tmp], cwd=repo, capture_output=True, text=True)
    m = re.search(r"([\d,]+) marked", r.stdout)
    if r.returncode == 0 and m:
        c = re.search(r"([\d,]+) counts checked at ([\d,]+) polls", r.stdout)
        kinds = [(k.strip(), int(v.replace(",", ""))) for v, k in re.findall(r"^\s+([\d,]+)  (.+)$", r.stdout, re.M)]
        f = re.search(r"Polls differ from one another by ([\d.]+) points; the prediction misses by ([\d.]+) points", r.stdout)
        return {"result": "marked", "marked": int(m.group(1).replace(",", "")), "counts": int(c.group(1).replace(",", "")), "polls_checked": int(c.group(2).replace(",", "")),
                "kinds": kinds, "spread": float(f.group(1)) if f else None, "miss": float(f.group(2)) if f else None}
    said = (re.search(r"Stopped: (.*)", r.stderr, re.S) or re.search(r"(\S.*)", r.stderr[-400:], re.S))
    return {"result": "refused", "message": " ".join((said.group(1) if said else "no message").replace(str(csv_path), Path(csv_path).name).split())}


def write_readme(out, done, failed, maps, lints, ugly_made, by_hand):
    n = lambda v: f"{v:,}"
    L = ["# Real results files for trying SNIFFTEST", "",
         "Published results of real votes, converted to the layout SNIFFTEST reads: one row for each poll, two columns for each question.",
         "",
         "**These files belong to their publishers. They are not part of the open-source tool**, and they are kept outside its repository. "
         "Each folder has a `SOURCE.txt` that says who published the file, where, when it was fetched, on what terms, and how its totals were checked.",
         "",
         "Only the layout was changed. Every number is the published one.",
         "",
         "## Files that should run", "",
         "\"Marked\" is the number of counts the command-line check (`python lint_results.py <file>`) marks as 6 or more standard deviations from their prediction. "
         "The last column says why the file is worth trying and how the check sorted what it marked.",
         "",
         "| Event | File | Polls | Questions | Map | Marked | What to expect |", "|---|---|---:|---:|---|---:|---|"]
    def row(r):
        key = r["folder"].split("/")[-1]
        lint = lints.get(r["folder"], {})
        marked = n(lint["marked"]) if lint.get("result") == "marked" else "refused" if lint else "not run"
        exp = EXPECT.get("switzerland" if key.startswith("switzerland") else key, "")
        if lint.get("result") == "refused":
            exp += f" The check says: \"{lint['message']}\""
        elif lint.get("result") == "marked":
            if lint["kinds"]:
                exp += " By type: " + ", ".join(f"{k[0].lower() + k[1:]} {v:,}" for k, v in lint["kinds"]) + "."
            if lint["spread"] is not None:
                exp += f" Polls differ from one another by {lint['spread']} points."
        mp = f"`{r['map']}`" if r.get("map") else "no"
        return f"| {r['title']} | `{r['folder']}/{r['file']}` | {n(r['polls'])} | {r['questions']} | {mp} | {marked} | {exp} |"
    L += [row(r) for r in done if not r["folder"].startswith("should-be-refused")]
    L += ["", "## Files the tool should turn away", "",
          "| Event | File | Polls | Questions | Map | Marked | What to expect |", "|---|---|---:|---:|---|---:|---|"]
    L += [row(r) for r in done if r["folder"].startswith("should-be-refused")]
    if ugly_made:
        L += ["", "## Ugly versions of Alberta 2026", "",
              "The same results as `alberta-2026/alberta_2026.csv`, written the way real offices' files often arrive. They test the page's reader. No count was changed.",
              "", "| File | What is hard about it | Command-line check |", "|---|---|---|"]
        for name, what in ugly_made:
            lint = lints.get("ugly/" + name)
            said = "not a CSV; for the page only" if lint is None else f"{n(lint['marked'])} marked at {n(lint['polls_checked'])} polls" if lint["result"] == "marked" else f"refused: \"{lint['message'][:220]}\""
            L.append(f"| `ugly/{name}` | {what} | {said} |")
    L += ["", "## Maps", ""]
    L.append("- `alberta-2026/voting_areas_2026.zip`: Elections Alberta's boundary file exactly as published. Its fields `ED_NUM` and `VA_NUMBER` make the poll id (`01-001`). All 4,904 shapes match a poll.")
    sw = maps.get("switzerland")
    if sw:
        L.append(f"- `switzerland-{SWISS_DAY}/swiss_communes_2025.geojson`: the Federal Statistical Office's generalised commune boundaries, one layer copied unchanged out of `{SWISS_MAP[1]}`, which is beside it exactly as published. "
                 f"Field `GDENR` is the poll id. {n(sw['matched'])} of {n(sw['polls'])} polls ({sw['matched'] / sw['polls']:.1%}) have a shape: the boundaries are the 2025 edition and the results use the communes of 2026.")
    mc = maps.get("maricopa")
    if mc:
        L.append(f"- `arizona-2022-maricopa-ballot/{MARICOPA_MAP[1]}`: Maricopa County's own precinct boundaries for 2022. Field `BdVal` (the four-digit precinct number) is the first word of the poll id. "
                 f"{n(mc['matched'])} of {n(mc['polls'])} polls ({mc['matched'] / mc['polls']:.1%}) have a shape.")
    if by_hand:
        L += ["", "## To download by hand", ""] + [f"- {u} → `{Path(p).relative_to(out)}`" for u, p in by_hand]
    if failed:
        L += ["", "## Could not be made", ""] + [f"- `{f}`: {why}" for f, why in failed]
    L += ["", "## How this folder was made", "",
          "One command rebuilds all of it from the publishers' files kept in the referendum project's `raw/` folder:", "",
          "```", "python -I tools/make_samples.py --project <alberta-referendum-2026> --out <this folder> --libs <folder holding xlrd> --download --lint", "```", "",
          "`--download` fetches the Swiss and Maricopa boundary files if they are not here yet. `--lint` runs the command-line check on each file and fills the Marked column.",
          "`_built.json` holds the same facts as this page (polls, questions, each question's totals, the check's results) for programs to read.",
          "", f"Last built {datetime.date.today().strftime('%B %-d, %Y')}."]
    (out / "README.md").write_text("\n".join(L) + "\n", encoding="utf-8")


class Ctx:
    pass


def main(argv=None):
    ap = argparse.ArgumentParser(description="Rebuild the folder of real results files for trying SNIFFTEST.")
    ap.add_argument("--project", required=True, help="the alberta-referendum-2026 folder (its raw/ holds the publishers' files)")
    ap.add_argument("--out", required=True, help="the samples folder to write")
    ap.add_argument("--libs", help="a folder holding the xlrd package, when this Python lacks it")
    ap.add_argument("--only", help="comma-separated folder names to build (plus 'ugly'); default: everything")
    ap.add_argument("--download", action="store_true", help="fetch the boundary files that are not on disk")
    ap.add_argument("--lint", action="store_true", help="run the command-line check on every file and record the marked counts in README.md")
    a = ap.parse_args(argv)
    if a.libs:
        sys.path.append(a.libs)
    ctx = Ctx()
    ctx.project, ctx.download, ctx.by_hand, ctx.medsl = Path(a.project).resolve(), a.download, [], {}
    ctx.raw = ctx.project / "raw" / "baseline"
    out = Path(a.out).resolve()
    assert ctx.project not in out.parents and out != ctx.project, "write the samples outside the project folder"
    only = set(a.only.split(",")) if a.only else None
    done, failed, maps = [], [], {}
    for ev in EVENTS:
        key = ev.folder.split("/")[-1]
        if only and key not in only and not (key == "alberta-2026" and "ugly" in only):
            continue
        print(f"{ev.folder} ...", flush=True)
        try:
            got = ev.make(ctx)
            d, info, kw = got if len(got) == 3 else (*got, None)
            rec = write_event(out, ev, d, info, kw, long_layout=key == "pei-2019")
            if key == "alberta-2026":
                alberta_extras(out, ctx)
                rec["map"] = "voting_areas_2026.zip"
            if key.startswith("switzerland"):
                maps["switzerland"] = swiss_map(out, ctx)
                rec["map"] = "swiss_communes_2025.geojson" if maps["switzerland"] else None
            if key == "arizona-2022-maricopa-ballot":
                maps["maricopa"] = maricopa_map(out, ctx, list(pd.unique(d.unit)))
                rec["map"] = MARICOPA_MAP[1] if maps["maricopa"] else None
            done.append(rec)
            print(f"   {rec['polls']:,} polls, {rec['questions']} questions", flush=True)
        except Exception as e:
            failed.append((ev.folder, f"{type(e).__name__}: {e}"))
            print(f"   COULD NOT BE MADE: {type(e).__name__}: {e}", flush=True)
    ugly_made = []
    if (not only or "ugly" in only) and hasattr(ctx, "alberta"):
        print("ugly ...", flush=True)
        ugly_made = ugly(out, ctx)
        for name, _ in ugly_made:
            print("  ", name)
    lints = {}
    if a.lint:
        repo = Path(__file__).resolve().parents[1]
        for r in done:
            lints[r["folder"]] = run_lint(out / r["folder"] / r["file"], repo)
            print(f"lint {r['folder']}: {lints[r['folder']]}", flush=True)
        for name, _ in ugly_made:
            if name.endswith(".csv"):
                lints["ugly/" + name] = run_lint(out / "ugly" / name, repo)
                print(f"lint ugly/{name}: {lints['ugly/' + name]}", flush=True)
    if not only:        # a partial run leaves the page and the record of the last full run alone
        write_readme(out, done, failed, maps, lints, ugly_made, ctx.by_hand)
        (out / "_built.json").write_text(json.dumps({"built": datetime.date.today().isoformat(), "events": done, "failed": failed, "maps": maps, "lint": lints,
                                                     "download_by_hand": [(u, str(p)) for u, p in ctx.by_hand]}, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    if ctx.by_hand:
        print("\nDownload by hand:")
        for u, p in ctx.by_hand:
            print(f"  {u}\n    -> {p}")
    if failed:
        print("\nCould not be made:")
        for f, why in failed:
            print(f"  {f}: {why}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
