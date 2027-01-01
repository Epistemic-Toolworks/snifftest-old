"""Czechia, Chamber of Deputies 2002 and regional councils 2000 and 2004, Czech Statistical Office open data (volby.cz, now volby.gov.cz), by precinct (okrsek).
arg: the data folder's name (FILES): cz-nat-2002-06-14, cz-reg-2004-11-05, cz-reg-2000-11-12.
Files: <vote>_data_*_csv.zip (csv/pst4.csv or csv/kzt6.csv one row per precinct; csv/pst4p.csv or csv/kzt6p.csv one row per precinct and list: POC_HLASU = votes
for the list, HLASY_nn = preference votes for candidate nn), <vote>_cisel_*_csv.zip (code tables, Windows-1250: psvolkr = the 14 voting regions and their KRAJ code;
kzcoco = municipality -> KRZAST, the region; kzciskr = region names), <vote>_reg_*_csv.zip (the publisher's own results by region: psrk / kzrk one row per
candidate with its preference votes POCHLASU, PLATNOST A/N; psrkl / kzrkl the lists, KSTRANA = the list's drawn number, the same in every region).
Layout is the one of cz_ps_old.py (2006-2013 Chamber) and cz_kz.py (2008-2024 regions) but there is no vysledky_*.xml of results here, so those readers
cannot be used; the totals come from the files named under "Totals". Written as a new reader for that reason.
Poll = precinct, id "<OBEC>|<OKRSEK>". Rows dropped: none (no summary rows exist in the files; no TYP_FORM / OPRAVA / CHYBA columns).
Options = the lists by KSTRANA in ballot order (named from psrkl / kzrkl). Style = the voting region (2002: psvolkr via KRAJ; 2000, 2004: kzcoco via OBEC).
A list that has candidates in a region (a (region, list) pair in psrk / kzrk) is on that region's ballot; elsewhere NaN. A list on the ballot with no row at a
precinct has 0 there. Type = the style (README rule 5), regions with under 150 polls "other types". Municipality = OBEC (the city district in big cities); in
2002 the abroad precincts (OBEC 999997, KRAJ 9900, embassies and consulates) stay as polls, municipality "999997|<region>".
Abroad 2002: the file gives KRAJ 9900 and no voting region. The publisher's candidate totals include them, in one region only (found by trying every region:
exactly one makes every region x list x candidate sum equal psrk, see facts); they get that region as style and type.
Totals: 2002: the publisher's own results page (ps2002_celkove_vysledky_page.html in the folder, saved today from volby.gov.cz/pls/ps2002/ps2?xjazyk=CZ) gives
precincts, valid votes and the votes of each list nationally; facts compares them with the sums. For every vote the regional results file gives the preference
votes of every candidate in every region: facts compares each candidate's sum of HLASY_nn over precincts with POCHLASU. The publisher's regional file has no
list totals and (for 2000 and 2004) no results page is linked on volby.gov.cz, so list totals by region are NOT proven against a publisher figure for the
regional votes; the check there is the candidate sums and valid votes (precinct PL_HL_CELK against the sum of list votes). Candidates the publisher marks
PLATNOST = N (struck off) have POCHLASU 0 in the results file but preference votes in the precinct file: facts counts them; nothing is adjusted."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# folder: (kind, data zip, code zip, reg zip, what)
FILES = {"cz-nat-2002-06-14": ("ps", "PS2002_data_20230224_csv.zip", "PS2002_cisel_20230224_csv.zip", "PS2002_reg_20230428_csv.zip", "Czechia, Chamber of Deputies, 14-15 June 2002, by precinct (okrsek)"),
         "cz-reg-2004-11-05": ("kz", "KZ2004_data_20230223_csv.zip", "KZ2004_cisel_20230223_csv.zip", "KZ2004_reg_20230223_csv.zip", "Czechia, regional councils, 5-6 November 2004, by precinct (okrsek)"),
         "cz-reg-2000-11-12": ("kz", "KZ2000_data_20230223_csv.zip", "KZ2000_cisel_20230223_csv.zip", "KZ2000_reg_20230223_csv.zip", "Czechia, regional councils, 12-13 November 2000, by precinct (okrsek)")}


def table(zp, member, enc="utf-8-sig"):
    with zipfile.ZipFile(zp) as z:
        return pd.read_csv(io.BytesIO(z.read(member)), sep=";", encoding=enc, low_memory=False)


def page(path):
    t = Path(path).read_text(encoding="utf-8").replace("&nbsp;", " ").replace("\xa0", " ")
    t = re.sub(r"<[^>]*>", " ", t)
    t = re.sub(r"\s+", " ", t)
    i, j = t.index("celk. zpr. v %") + len("celk. zpr. v %"), t.index("Kandidující")
    nums, cur = [], None
    for tok in t[i:j].split():       # "14 868 14 868 100.00 8 264 484 ..." : a token not of exactly three digits starts a new number
        if "." in tok:
            cur = None
            continue
        if cur is not None and len(tok) == 3:
            nums[-1] = nums[-1] * 1000 + int(tok)
        else:
            nums.append(int(tok)); cur = True
    num = lambda s: int(s.replace(" ", ""))
    head = nums    # polls in all, polls reported, voters in the lists, ballots issued, ballots returned, valid votes
    lists = {int(k): num(v) for k, nm, v in re.findall(r"(?<![\d.])(\d{1,2}) ([^\d][^|]*?) (\d{1,3}(?: \d{3})*) \d+\.\d\d(?= |$)", t[t.index("Kandidující"):])}
    return head, lists, num


def read(root, arg="cz-nat-2002-06-14"):
    arg = arg or "cz-nat-2002-06-14"
    kind, data, codes, regz, what = FILES[arg]
    d = Path(root) / arg
    ps = kind == "ps"
    a = table(d / data, "csv/pst4.csv" if ps else "csv/kzt6.csv")
    p0 = table(d / data, "csv/pst4p.csv" if ps else "csv/kzt6p.csv")
    hl = [c for c in p0.columns if c.startswith("HLASY_")]
    p = p0[["ID_OKRSKY", "KSTRANA", "POC_HLASU"]]
    rows = {"precincts": int(len(a)), "precinct_x_list": int(len(p))}
    assert a.ID_OKRSKY.is_unique and not p.duplicated(["ID_OKRSKY", "KSTRANA"]).any()
    n = len(a)
    if ps:
        vk = table(d / codes, "csv/psvolkr.csv", "cp1250").set_index("KRAJ")
        nm = dict(zip(vk.VOLKRAJ, vk.NAZVOLKRAJ))
        abroad = (a.OBEC == 999997).values
        reg0 = a.KRAJ.map(vk.VOLKRAJ)
        assert reg0[~abroad].notna().all() and reg0[abroad].isna().all()
        cand = table(d / regz, "csv/psrk.csv", "cp1250").rename(columns={"VOLKRAJ": "R"})
        lst = table(d / regz, "csv/psrkl.csv", "cp1250")
    else:
        co = table(d / codes, "csv/kzcoco.csv", "cp1250")
        assert co.OBEC.is_unique and a.OBEC.isin(co.OBEC).all()
        kr = table(d / codes, "csv/kzciskr.csv", "cp1250").set_index("KRZAST").NAZEVKRZ
        nm = dict(kr)
        abroad = np.zeros(n, bool)
        reg0 = a.OBEC.map(co.set_index("OBEC").KRZAST)
        cand = table(d / regz, "csv/kzrk.csv", "cp1250").rename(columns={"KRZAST": "R"})
        lst = table(d / regz, "csv/kzrkl.csv", "cp1250")
    ncand = cand.copy()
    # candidate preference sums by (region, list, candidate number) from the precinct file
    pr = p0.set_index("ID_OKRSKY")[["KSTRANA"] + hl]

    def cand_check(reg):
        r = pd.Series(np.asarray(reg), index=a.ID_OKRSKY.values)
        S = pr.groupby([pr.index.map(r).values, pr.KSTRANA.values])[hl].sum()
        got = np.array([S.loc[(rr, ss), "HLASY_%02d" % cc] if (rr, ss) in S.index else 0 for rr, ss, cc in zip(cand.R, cand.KSTRANA, cand.PORCISLO)])
        return got
    abroad_region = None
    if ps and abroad.any():
        best = None
        for r in sorted(nm):
            got = cand_check(reg0.fillna(r).astype(int))
            ok = int(((got == cand.POCHLASU.values) | (cand.PLATNOST.values == "N")).sum())
            if best is None or ok > best[0]:
                best = (ok, r)
        abroad_region = best[1]
    reg = reg0.fillna(abroad_region).astype(int) if ps else reg0.astype(int)
    got = cand_check(reg)
    valid = (cand.PLATNOST == "A").values
    blank = cand.POCHLASU.isna().values
    cand_ok = bool((got[valid & ~blank] == cand.POCHLASU.values[valid & ~blank]).all())
    struck = cand.PLATNOST.values == "N"
    style = np.array([f"{r} {nm[r]}" for r in reg], dtype=object)
    per = pd.Series(style).value_counts()
    grp = [s if per[s] >= 150 else "other types" for s in style]
    muni = [f"{o}|{r}" if ab else str(o) for o, r, ab in zip(a.OBEC, reg, abroad)]

    names = lst.drop_duplicates("KSTRANA").set_index("KSTRANA").NAZEV_STRK.to_dict()
    ballot = set(zip(cand.R.astype(int), cand.KSTRANA.astype(int)))
    w = p.pivot(index="ID_OKRSKY", columns="KSTRANA", values="POC_HLASU").reindex(a.ID_OKRSKY)
    ks = [int(k) for k in w.columns]
    M = w.fillna(0).values.astype(float)
    off = np.array([[(int(r), k) not in ballot for k in ks] for r in reg])
    votes_off = float(M[off].sum())
    M[off] = np.nan
    cells = pd.DataFrame(M, columns=ks).groupby(reg.values).sum(min_count=1).stack().dropna()
    by_list = {k: int(v) for k, v in zip(ks, np.nansum(M, axis=0))}
    facts = {"rows_in_file": rows, "total_rows_dropped": {"how": "none: no summary rows and no TYP_FORM column in these files", "count": 0},
             "polls": n, "polls_abroad": int(abroad.sum()), "regions": int(reg.nunique()), "lists_with_votes": len(ks),
             "region_list_pairs_on_the_ballot": len(ballot), "votes_of_lists_off_the_regional_ballot": votes_off,
             "polls_with_no_list_rows": int((~a.ID_OKRSKY.isin(p.ID_OKRSKY)).sum()), "list_rows_with_no_precinct_row": int((~p.ID_OKRSKY.isin(a.ID_OKRSKY)).sum()),
             "valid_votes": int(np.nansum(M)), "valid_votes_precinct_totals": int(a.PL_HL_CELK.sum()),
             "valid_votes_equal_precinct_totals_at_every_poll": bool(np.array_equal(np.nan_to_num(M).sum(axis=1), a.PL_HL_CELK.values)),
             "candidate_check": {"source": "psrk.csv" if ps else "kzrk.csv", "candidates": int(len(cand)), "marked_struck_off_PLATNOST_N": int(struck.sum()),
                                 "struck_off_with_preference_votes_in_precinct_file": int((got[struck] > 0).sum()),
                                 "preference_votes_of_struck_off_in_precinct_file": int(got[struck].sum()),
                                 "every_valid_candidate_sum_equals_POCHLASU_where_published": cand_ok,
                                 "candidates_with_a_blank_POCHLASU_not_compared": int((valid & blank).sum()),
                                 "precinct_file_preference_votes_of_those": [int(x) for x in got[valid & blank]]},
             "list_totals_by_region": "no publisher figure for these in the files" if not ps else "no publisher figure by region; national list totals from the results page below"}
    if ps:
        facts["abroad_region_used"] = f"{abroad_region} {nm[abroad_region]} (the one region for which every region x list x candidate preference sum equals psrk)"
        head, o_lists, num = page(d / "ps2002_celkove_vysledky_page.html")
        o_polls, o_valid = head[0], head[5]
        facts["official"] = {"source": "ps2002_celkove_vysledky_page.html (volby.gov.cz results page, saved 2026-12-19)", "polls": o_polls, "valid_votes": o_valid, "lists": len(o_lists)}
        facts["equals_official"] = {"polls": n == o_polls, "valid_votes": int(np.nansum(M)) == o_valid, "votes_of_every_list": by_list == o_lists}
    else:
        facts["official"] = {"source": "kzrk.csv candidate preference votes only; no results page is linked for this vote on volby.gov.cz (the pages exist only as an empty menu)"}
        facts["equals_official"] = {"preference_votes_of_every_valid_candidate_with_a_published_figure": cand_ok}
    tn = {}
    if {"VOL_SEZNAM", "ODEVZ_OBAL"} <= set(a.columns):   # the file's own electors-on-the-list and envelopes-in-the-box cells, per precinct
        tn = {"turnout": {"registered": a.VOL_SEZNAM.to_numpy(float), "voters": a.ODEVZ_OBAL.to_numpy(float)}}
    return {**tn, "name": arg, "tested_on": what, "kind": "lists", "ids": [f"{o}|{k}" for o, k in zip(a.OBEC, a.OKRSEK)], "muni": muni, "grp": grp,
            "style": list(style), "contests": {"lists": {"opts": [f"{k:02d} {names.get(k, 'list ' + str(k))}" for k in ks], "V": M, "ref": None}}, "facts": facts}
