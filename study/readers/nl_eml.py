"""Netherlands, Kiesraad EML (XML) municipal count files: votes per list per polling station, for the votes the Kiesraad
publishes only as EML. arg: folder name, one of nl-nat-2024-06-06 (European Parliament 2024) or nl-nat-2019-05-23
(European Parliament 2019). One national ballot: style and type of poll "all" (the files have no poll-type column).

What a poll is: one <ReportingUnitVotes> block inside a municipality's "Telling_EPyyyy_gemeente_<name>.eml.xml" (the
municipal counting file). Its id is "<municipality code>::SB<number>" plus the station's name; the poll key here is
municipality code | SB id | station name (two stations in one municipality can carry the same SB id, as the CSV
archives show for Schiermonnikoog in 2021; the name keeps them apart). Nothing is merged.
Rows dropped: none. The municipality-level <TotalVotes> block at the top of each file is not a poll and is not read as
one (it is read only for the check in facts). The kieskring (HSB) files and the national Totaaltelling are not polls
either and are not read as polls; they are the publisher's totals used in facts. Special stations (mail, abroad, mobile)
stay as polls with type "all" (no type column).
Options: the lists (RegisteredName of <AffiliationIdentifier>) in the file's order (list-number order of the first file
read). Candidate-level <Selection>s are not read. Blank/invalid/rejected votes are not in the per-station list blocks.
Municipality: the code before "::" (written without leading zeros, as nl.py writes GemeenteCode).
Kind of file: lists. ref None.
ref: not applicable (lists).
Parsing is a regular expression over the XML text (no lxml here); the parsed table is cached as parquet in
<root>/_derived/readers_cache/nl_eml_<arg>.parquet and rebuilt when missing.
facts: station rows, municipal files read, valid votes; the sum compared with each municipality file's own <TotalVotes>
(cells that differ) and with the national Totaaltelling (cells that differ).
"""
import html
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

VOTES = {
    "nl-nat-2024-06-06": {
        "what": "Netherlands, European Parliament, 6 June 2024, by polling station (EML municipal counting files)",
        "zips": ["ep2024_deel2.zip", "ep2024_deel3.zip"], "member": r"Telling_EP2024_(?!kieskring)",
        "total_zip": "ep2024_deel1.zip", "total_member": "Totaaltelling_EP2024.eml.xml"},
    "nl-nat-2019-05-23": {
        "what": "Netherlands, European Parliament, 23 May 2019, by polling station (EML municipal counting files)",
        "zips": ["EMLbestandenEP2019.zip"], "member": r"telling_ep2019_(?!kieskring)",
        "total_zip": "EMLbestandenEP2019.zip", "total_member": "Totaaltelling_EP2019.eml.xml"},
}
RU = re.compile(r'<ReportingUnitVotes><ReportingUnitIdentifier Id="([^"]*)">([^<]*)</ReportingUnitIdentifier>(.*?)</ReportingUnitVotes>', re.S)
AFF = re.compile(r'<AffiliationIdentifier Id="(\d+)"><RegisteredName>([^<]*)</RegisteredName></AffiliationIdentifier><ValidVotes>(\d+)</ValidVotes>')
TOP = re.compile(r'<TotalVotes>(.*?)</TotalVotes>', re.S)


TRU = re.compile(r'<ReportingUnitVotes>\s*<ReportingUnitIdentifier Id="([^"]*)">([^<]*)</ReportingUnitIdentifier>(.*?)</ReportingUnitVotes>', re.S)


def _num(body, pat):
    m = re.search(pat, body)
    return float(m.group(1)) if m else np.nan


def _turnout(root, arg, polls):
    """Per-station figures stated in each station block, aligned to `polls` (poll keys in table order).
    registered: <Cast> (the station's electorate; 0 = not given -> NaN). voters: the station's "toegelaten kiezers" (admitted voters) cell;
    if no station of the file has that cell, the stated <TotalCounted> (valid ballots counted) plus the stated <RejectedVotes> cells."""
    cfg = VOTES[arg]
    reg, adm, cnt = {}, {}, {}
    for zn in cfg["zips"]:
        with zipfile.ZipFile(Path(root) / arg / zn) as z:
            for m in z.namelist():
                if not m.endswith(".xml") or not re.search(cfg["member"], m, re.I):
                    continue
                for ru_id, ru_name, body in TRU.findall(z.read(m).decode("utf-8")):
                    g, _, sb = ru_id.partition("::")
                    k = f"{int(g)}|{sb}|{html.unescape(ru_name)}"
                    c = _num(body, r'<Cast>\s*(\d+)\s*</Cast>')
                    reg[k] = c if c > 0 else np.nan
                    adm[k] = _num(body, r'<UncountedVotes ReasonCode="toegelaten kiezers">\s*(\d+)\s*<')
                    tc = _num(body, r'<TotalCounted>\s*(\d+)\s*</TotalCounted>')
                    rj = [int(x) for x in re.findall(r'<RejectedVotes[^>]*>\s*(\d+)\s*<', body)]
                    cnt[k] = tc + sum(rj) if rj else np.nan
    out = {}   # no "registered": the station's <Cast> does not bound who may vote there (stempassen / kiezerspassen / volmachten from elsewhere)
    v = np.array([adm.get(k, np.nan) for k in polls], float)
    if np.isnan(v).all():
        v = np.array([cnt.get(k, np.nan) for k in polls], float)
    out["voters"] = v
    return {k: a for k, a in out.items() if not np.isnan(a).all()}


def _parse(root, arg):
    cfg = VOTES[arg]
    rows, tops, files = [], [], 0
    for zn in cfg["zips"]:
        with zipfile.ZipFile(Path(root) / arg / zn) as z:
            for m in z.namelist():
                if not m.endswith(".xml") or not re.search(cfg["member"], m, re.I):
                    continue
                files += 1
                t = z.read(m).decode("utf-8")
                tv = TOP.search(t)
                head = t[: tv.end()] if tv else ""
                for pid, pname, pv in AFF.findall(tv.group(1) if tv else ""):
                    # municipality's own total: first block before any ReportingUnitVotes
                    pass
                gem_tot = {}
                for pid, pname, pv in AFF.findall(head):
                    gem_tot[(int(pid), html.unescape(pname))] = int(pv)
                first = RU.search(t)
                gcode = None
                for ru_id, ru_name, body in RU.findall(t):
                    g, _, sb = ru_id.partition("::")
                    gcode = int(g)
                    for pid, pname, pv in AFF.findall(body):
                        rows.append((m, int(g), sb, html.unescape(ru_name), int(pid), html.unescape(pname), int(pv)))
                for (pid, pname), v in gem_tot.items():
                    tops.append((m, gcode, pid, pname, v))
    d = pd.DataFrame(rows, columns=["file", "gem", "sb", "station", "list_no", "list", "votes"])
    t = pd.DataFrame(tops, columns=["file", "gem", "list_no", "list", "votes"])
    return d, t, files


def _cached(root, arg):
    cdir = Path(root) / "_derived" / "readers_cache"
    cdir.mkdir(parents=True, exist_ok=True)
    p, pt = cdir / f"nl_eml_{arg}.parquet", cdir / f"nl_eml_{arg}_munitotals.parquet"
    if p.exists() and pt.exists():
        return pd.read_parquet(p), pd.read_parquet(pt)
    d, t, files = _parse(root, arg)
    d.to_parquet(p)
    t.to_parquet(pt)
    return d, t


def _national(root, arg):
    cfg = VOTES[arg]
    with zipfile.ZipFile(Path(root) / arg / cfg["total_zip"]) as z:
        t = z.read(cfg["total_member"]).decode("utf-8")
    tv = TOP.search(t).group(1)
    return {html.unescape(n): int(v) for _, n, v in AFF.findall(tv)}


def read(root, arg="nl-nat-2024-06-06"):
    cfg = VOTES[arg]
    d, t = _cached(root, arg)
    d["poll"] = d.gem.astype(str) + "|" + d.sb + "|" + d.station
    order = d.drop_duplicates("list")[["list_no", "list"]]
    w = d.pivot_table(index=["gem", "poll"], columns="list", values="votes", aggfunc="sum")
    w = w[[c for c in order.sort_values("list_no").list if c in w.columns]]
    n = len(w)
    nat = _national(root, arg)
    own = d.groupby("list").votes.sum()
    nat_diff = {k: (int(own.get(k, -1)), v) for k, v in nat.items() if int(own.get(k, -1)) != v}
    mt = t.groupby(["gem", "list"]).votes.sum()
    ms = d.groupby(["gem", "list"]).votes.sum()
    j = pd.concat([mt.rename("file_total"), ms.rename("stations")], axis=1)
    muni_diff = int((j.file_total.fillna(-1) != j.stations.fillna(-1)).sum())
    return {"turnout": _turnout(root, arg, list(w.index.get_level_values(1))), "name": arg, "tested_on": cfg["what"], "kind": "lists", "ids": list(w.index.get_level_values(1)),
            "muni": [str(g) for g in w.index.get_level_values(0)], "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"lists": {"opts": list(w.columns), "V": w.values.astype(float), "ref": None}},
            "facts": {"station_x_list_rows": int(len(d)), "polls": n, "municipal_files": int(d.file.nunique()),
                      "municipalities": int(d.gem.nunique()), "valid_votes": float(w.values[~np.isnan(w.values)].sum()),
                      "national_total_lists_differing": nat_diff, "national_official_valid": int(sum(nat.values())),
                      "municipality_x_list_cells_differing_from_file_totals": muni_diff,
                      "municipality_x_list_cells": int(len(j))}}
