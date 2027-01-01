"""Poland, president 2015, two rounds (10 and 24 May 2015), results by polling commission (PKW archive site prezydent2015.pkw.gov.pl).
arg: "pl-nat-2015-05-10" (the vote's folder name; both rounds are in it).
Files read: prezydent_2015_tura1.zip (member prezydent_2015_tura1.csv, ';' separated, Windows-1250; the .xls in the same zip is not read) and
wyniki_tura2.zip (member wyniki_tura2.xls, old Excel, read with _xls.py). For the check against the publisher's totals the two official results
pages saved in the folder are read: 319_Polska.html (round 1) and 325_Wyniki_Polska.html (round 2).
Layout: the same 27,817 commissions in the same order in both rounds. The round-1 CSV has the gmina TERYT (without its leading zero, e.g. 20101)
and the commission number; the round-2 xls has gmina name and number but a TERYT column that is 0 on every row (as is the round-1 xls). A poll is
one commission: id "<TERYT as 6 digits>|<Numer obwodu>". For round 2 the TERYT is taken from the round-1 row in the same position, only after the
check that voivodeship, gmina name and commission number are identical in the two files row by row (facts: round_order_identical). The publisher's own
key "voivodeship|gmina name|number" is not unique (44 repeats: two gminas of one name), which is why the TERYT is needed.
Rows dropped: none; there are no total rows. The files hold only commissions in Poland (16 voivodeships); the commissions abroad and on ships
are published on separate HTML pages only (320_Zagranica.html, 326_Wyniki_zagranica.html) and are not in these files.
Options: round 1 has the 11 candidates in the file's order (alphabetical by surname; names as printed, given names first), `round1`, ref None.
Round 2 holds the two finalists (Duda, Komorowski), `round2`, ref "round1". A blank candidate cell would be NaN (none in this file).
Municipality: gmina TERYT as 6 digits. Ballot style: "all". Type of poll: the files have no type column: "all".
Kind: rounds. `facts` compares the sums over every file row with the publisher's results pages: the national candidate totals (Poland, without
abroad), the national valid votes and the 16 voivodeship valid-vote figures.
"""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

import importlib.util
_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

VOTES = {"pl-nat-2015-05-10": "President of Poland, 10 and 24 May 2015, by polling commission (in Poland)"}
W = {"02": "DOLNOŚLĄSKIE", "04": "KUJAWSKO-POMORSKIE", "06": "LUBELSKIE", "08": "LUBUSKIE", "10": "ŁÓDZKIE", "12": "MAŁOPOLSKIE", "14": "MAZOWIECKIE",
     "16": "OPOLSKIE", "18": "PODKARPACKIE", "20": "PODLASKIE", "22": "POMORSKIE", "24": "ŚLĄSKIE", "26": "ŚWIĘTOKRZYSKIE", "28": "WARMIŃSKO-MAZURSKIE",
     "30": "WIELKOPOLSKIE", "32": "ZACHODNIOPOMORSKIE"}


def _page_text(path):
    t = Path(path).read_text(encoding="utf-8", errors="replace")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))


def _page(path, cands, rnd):
    """-> (national candidate votes by name, {voivodeship code: valid votes}, national valid votes)."""
    t = _page_text(path)
    nat = {}
    for c in cands:
        parts = c.split()
        sur = parts[-1]  # surname last in the file's name; the page prints "Surname Given names"
        pat = re.escape(sur) + r" " + re.escape(" ".join(parts[:-1])) + r" (\d+) \d+\.\d+%"
        m = re.search(pat, t)
        if m is None:  # hyphenated or compound surnames: match on the set of words
            m = re.search(r"(?:^| )" + r" ".join(re.escape(x) for x in [parts[-1]] + parts[:-1]) + r" (\d+) \d+\.\d+%", t)
        nat[c] = float(m.group(1)) if m else float("nan")
    wv = {}
    for code, name in W.items():
        if rnd == 1:  # electors, cards, valid votes, invalid votes
            m = re.search(r" " + code + " " + re.escape(name) + r" (\d+) (\d+) (\d+) (\d+)", t); wv[code] = float(m.group(3))
        else:  # valid votes first
            m = re.search(r" " + code + " " + re.escape(name) + r" (\d+) ", t); wv[code] = float(m.group(1))
    nv = float(re.search(r"Liczba głosów ważnych (\d+)", t).group(1))
    return nat, wv, nv


def _tn(d, reg, vot):
    """turnout pair from the file's own cells (NaN where absent); None when neither column exists."""
    o = {}
    for k, c in (("registered", reg), ("voters", vot)):
        if c in d.columns:
            o[k] = _num(d[c]).to_numpy(float)
    return o or None


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def read(root, arg="pl-nat-2015-05-10"):
    f = Path(root) / arg
    with zipfile.ZipFile(f / "prezydent_2015_tura1.zip") as z:
        c1 = pd.read_csv(io.BytesIO(z.read("prezydent_2015_tura1.csv")), sep=";", encoding="cp1250", dtype=str)
    with zipfile.ZipFile(f / "wyniki_tura2.zip") as z:
        rows = list(_xls.sheets(z.read("wyniki_tura2.xls")).values())[0]
    c2 = pd.DataFrame(rows[1:], columns=rows[0])
    assert len(c1) == len(c2)
    c1 = c1.rename(columns={c1.columns[0]: "woj", c1.columns[1]: "gmina", c1.columns[2]: "teryt", c1.columns[3]: "nr"})
    c2 = c2.rename(columns={c2.columns[0]: "woj", c2.columns[1]: "gmina", c2.columns[2]: "teryt", c2.columns[3]: "nr"})
    same = bool(((c1["woj"] == c2["woj"]) & (c1["gmina"] == c2["gmina"]) & (_num(c1["nr"]) == _num(c2["nr"]))).all())
    assert same, "the two rounds do not list the same commissions in the same order"
    teryt = c1["teryt"].astype(str).str.zfill(6)
    nr = _num(c1["nr"]).astype(int).astype(str)
    ids = (teryt + "|" + nr).tolist()
    assert len(set(ids)) == len(ids), "poll ids repeat"
    cols1 = list(c1.columns)
    i1 = cols1.index("RAZEM")
    o1 = cols1[i1 + 1:]
    valid1 = "Liczba głosów ważnych"
    V1 = np.column_stack([_num(c1[c]).to_numpy(float) for c in o1])
    cols2 = list(c2.columns)
    o2 = cols2[cols2.index("Liczba głosów ważnych") + 1:]
    valid2 = "Liczba głosów ważnych"
    V2 = np.column_stack([_num(c2[c]).to_numpy(float) for c in o2])
    # the two finalists carry the same names in both rounds
    assert o2 == [c for c in o1 if c in o2] or set(o2) <= set(o1), (o1, o2)
    n = len(ids)
    p1, wv1, nv1 = _page(f / "319_Polska.html", o1, 1)
    p2, wv2, nv2 = _page(f / "325_Wyniki_Polska.html", o2, 2)
    code = teryt.str[:2]

    def check(V, opts, pub, wv, nv, vcol, df):
        ours = dict(zip(opts, np.nansum(V, axis=0)))
        dn = {c: float(ours[c] - pub[c]) for c in opts if ours[c] != pub[c]}
        vs = _num(df[vcol]).groupby(code.values).sum()
        dw = {k: float(vs[k] - wv[k]) for k in wv if vs[k] != wv[k]}
        return {"candidate_sums_equal_publisher_page": not dn, "candidate_differences": dn, "valid_votes_file": float(np.nansum(_num(df[vcol]))),
                "valid_votes_publisher_page": nv, "voivodeships_valid_votes_equal_publisher_page": not dw, "voivodeship_differences": dw,
                "candidate_sum_equals_valid_votes_column": bool(abs(np.nansum(V) - np.nansum(_num(df[vcol]))) == 0)}
    facts = {"rows_in_file_round1": int(len(c1)), "rows_in_file_round2": int(len(c2)), "rows_dropped": 0, "round_order_identical": same,
             "commissions_abroad_and_ships": "not in these files (separate HTML pages only)",
             "round1": check(V1, o1, p1, wv1, nv1, valid1, c1), "round2": check(V2, o2, p2, wv2, nv2, valid2, c2),
             "blank_candidate_cells": int(np.isnan(V1).sum() + np.isnan(V2).sum())}
    return {"name": arg, "tested_on": VOTES[arg], "kind": "rounds", "ids": ids, "muni": teryt.tolist(), "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"round2": {"opts": o2, "V": V2, "ref": "round1"}, "round1": {"opts": o1, "V": V1, "ref": None}}, "facts": facts,
            **({"turnout": tn} if (tn := {k: p for k, p in (("round1", _tn(c1, "Liczba wyborców uprawnionych do głosowania", "Liczba kart wyjętych z urny")),
                                                           ("round2", _tn(c2, "Liczba wyborców uprawnionych do głosowania", "Liczba kart wyjętych z urny"))) if p}) else {})}
