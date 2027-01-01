"""Valencian Community (Comunitat Valenciana), the OLDER votes of the same portal and the same long csv layout as es_va_b.py (Generalitat Valenciana open-data portal dadesobertes.gva.es,
CKAN datasets "pre-result-elec-*", licence Creative Commons Attribution, "desglosado hasta nivel de Mesa Electoral"). arg: folder name. This reader changes nothing in es_va_b.py: it loads that file
and calls its csv reader with a longer table of files, so every rule there holds here (poll = a mesa: municipality code | district | section | mesa letter; options = candidacies by the publisher's
candidacy code, named by the initials; blank/null/abstention counts are not options; no total rows exist, so nothing is dropped; kind lists, ref None; type of poll = style).
Votes (same columns as es_va_b plus COD_COMARCA and COMARCA, which are not used):
 - Les Corts 1995, 1991, 1987 (es-va-1995-05-28, es-va-1991-05-26, es-va-1987-06-10): style = province.
 - Spanish Congress (Valencian part) 2008, 2004, 2000, 1996, 1993, 1989, 1986 (es-va-2008-03-09, es-va-2004-03-14, es-va-2000-03-12, es-va-1996-03-03, es-va-1993-06-06, es-va-1989-10-29, es-va-1986-06-22): style = province.
 - European Parliament (Valencian part) 2019, 2014, 2009, 2004, 1999, 1994, 1989, 1987 (es-va-eu-YYYY-MM-DD): one Spanish-wide ballot, so style "all" (es_va_b's own rule for European votes);
   the province, which es_va_b would use as style for a csv file, is not used.
 - Municipal 2003, 1999, 1995, 1991, 1987 (es-va-local-YYYY-MM-DD): options by initials, style = municipality, as es_va_b does for municipal csv files.
Where the Generalitat's file covers only the Valencian Community, the polls are the Valencian mesas only (the file is not the whole Spanish vote).
Totals: the csv files hold no totals row or file. facts (made by es_va_b) compares at every mesa the publisher's own counts (voters, null, blank, valid, candidacy votes) with the mesa's candidacy rows
and lists the mesas where they differ; nothing is adjusted. No official regional summary was fetched.
facts also give the publisher's per-mesa CANDIDATURAS column summed over all mesas against the sum of the candidacy rows. Known: in the 1987 European file the candidacy "CV" (8,946 votes, a row at every mesa)
is the whole excess of the rows over CANDIDATURAS (rows 2,004,127 = CANDIDATURAS 1,995,181 + 8,946): the file's own count is the sum of its other candidacies, so CV looks like a part of another line
counted twice; it is kept as an option and reported, not removed.
Checker's fix: same-initials code columns that were split inside one ballot style are joined (see the comment in read; only es-va-1993-06-06 is affected: PP, CDS, POR, LV)."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reader_es_va_b_for_c", HERE / "es_va_b.py")
_b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_b)

_G = "resultados-elecciones-generales-1-"
NEW = {
    "es-va-1995-05-28": ("resultados-elecciones-autonomicas-1-1995.csv", "prov", "Les Corts election 1995"),
    "es-va-1991-05-26": ("resultados-elecciones-autonomicas-1-1991.csv", "prov", "Les Corts election 1991"),
    "es-va-1987-06-10": ("resultados-elecciones-autonomicas-1-1987.csv", "prov", "Les Corts election 1987"),
    "es-va-2008-03-09": (_G + "2008.csv", "prov", "Spanish Congress election 9 Mar 2008, Valencian part"),
    "es-va-2004-03-14": (_G + "2004.csv", "prov", "Spanish Congress election 14 Mar 2004, Valencian part"),
    "es-va-2000-03-12": (_G + "2000.csv", "prov", "Spanish Congress election 12 Mar 2000, Valencian part"),
    "es-va-1996-03-03": (_G + "1996.csv", "prov", "Spanish Congress election 3 Mar 1996, Valencian part"),
    "es-va-1993-06-06": (_G + "1993.csv", "prov", "Spanish Congress election 6 Jun 1993, Valencian part"),
    "es-va-1989-10-29": (_G + "1989.csv", "prov", "Spanish Congress election 29 Oct 1989, Valencian part"),
    "es-va-1986-06-22": (_G + "1986.csv", "prov", "Spanish Congress election 22 Jun 1986, Valencian part"),
    "es-va-local-2003-05-25": ("resultados-elecciones-locales-1-2003.csv", "muni", "municipal elections 2003"),
    "es-va-local-1999-06-13": ("resultados-elecciones-locales-1-1999.csv", "muni", "municipal elections 1999"),
    "es-va-local-1995-05-28": ("resultados-elecciones-locales-1-1995.csv", "muni", "municipal elections 1995"),
    "es-va-local-1991-05-26": ("resultados-elecciones-locales-1-1991.csv", "muni", "municipal elections 1991"),
    "es-va-local-1987-06-10": ("resultados-elecciones-locales-1-1987.csv", "muni", "municipal elections 1987"),
}
for _a, _y in (("es-va-eu-2019-05-26", "2019"), ("es-va-eu-2014-05-25", "2014"), ("es-va-eu-2009-06-07", "2009"), ("es-va-eu-2004-06-13", "2004"),
               ("es-va-eu-1999-06-13", "1999"), ("es-va-eu-1994-06-12", "1994"), ("es-va-eu-1989-06-15", "1989"), ("es-va-eu-1987-06-10", "1987")):
    NEW[_a] = (f"resultados-elecciones-europeas-1-{_y}.csv", "all", f"European Parliament election {_y}, Valencian part")


def read(root, arg=None):
    arg = arg or "es-va-1995-05-28"
    _b.CSV.update(NEW)
    t = _b._read_csv(root, arg)
    if NEW[arg][1] == "all":
        # one Spanish-wide ballot: es_va_b's csv path uses the province as style; the European ballot is the same everywhere
        t["style"] = ["all"] * len(t["ids"])
        t["grp"] = ["all"] * len(t["ids"])
    # Checker's fix (19 Dec 2026): the publisher's candidacy codes differ by province, and one mesa of Valencia province (46902 Gatova in the 1993 Congress file) carries the codes of the other provinces.
    # es_va_b then makes two columns for the same initials INSIDE ONE ballot style (e.g. PP [code 140] for 2,222 Valencia mesas and PP [code 2] for Gatova), so the Gatova poll has NaN for PP although PP stood there.
    # Where one set of initials has several code columns, more than one of them holds cells inside the same style, and no poll has a value in two of them, they are one candidacy: the columns are joined
    # (each cell kept as published; nothing added to anything), named by the initials alone. Columns split cleanly by style (PP [code 167] / [code 168] by province) are left as es_va_b made them.
    import numpy as np
    c0 = t["contests"]["lists"]
    if NEW[arg][1] != "muni":
        V0, o0 = c0["V"], c0["opts"]
        st0 = np.array(t["style"])
        base = {}
        for j, o in enumerate(o0):
            base.setdefault(o.split(" [code ")[0], []).append(j)
        joined, drop = [], set()
        for b, js in base.items():
            if len(js) < 2:
                continue
            split = any(sum(1 for j in js if np.isfinite(V0[st0 == s, j]).any()) > 1 for s in set(st0))
            if not split:
                continue
            fin = np.isfinite(V0[:, js])
            assert (fin.sum(axis=1) <= 1).all(), f"{b}: a poll has values in two code columns"
            first = js[0]
            for j in js[1:]:
                m = np.isfinite(V0[:, j])
                V0[m, first] = V0[m, j]
                drop.add(j)
            o0[first] = b
            joined.append({"initials": b, "codes_joined": len(js), "polls_per_code_column": [int(fin[:, k].sum()) for k in range(len(js))]})
        if drop:
            keep = [j for j in range(len(o0)) if j not in drop]
            c0["V"] = V0[:, keep]
            c0["opts"] = [o0[j] for j in keep]
        t["facts"]["options"] = len(c0["opts"])
        t["facts"]["cells_not_on_ballot"] = int(np.isnan(c0["V"]).sum())
        t["facts"]["same_initials_code_columns_joined_because_split_inside_one_style"] = joined
    # the publisher's own per-mesa count of candidacy votes (column CANDIDATURAS) summed over mesas, against the sum of the candidacy rows
    import pandas as pd
    raw = pd.read_csv(Path(root) / arg / NEW[arg][0], sep=";", encoding="utf-8", dtype=str, keep_default_na=False,
                      usecols=["COD_MUNICIPIO", "DISTRITO", "SECCION", "MESA", "CANDIDATURAS", "VOTANTES", "NULOS", "BLANCOS"]).drop_duplicates(["COD_MUNICIPIO", "DISTRITO", "SECCION", "MESA"])
    f = t["facts"]
    f["publisher_per_mesa_CANDIDATURAS_summed"] = int(pd.to_numeric(raw["CANDIDATURAS"]).sum())
    f["candidacy_rows_summed"] = f["party_votes_sum_of_polls"]
    f["publisher_per_mesa_VOTANTES_summed"] = int(pd.to_numeric(raw["VOTANTES"]).sum())
    f["publisher_per_mesa_NULOS_summed"] = int(pd.to_numeric(raw["NULOS"]).sum())
    f["publisher_per_mesa_BLANCOS_summed"] = int(pd.to_numeric(raw["BLANCOS"]).sum())
    f["candidacy_rows_minus_publisher_CANDIDATURAS"] = f["candidacy_rows_summed"] - f["publisher_per_mesa_CANDIDATURAS_summed"]
    if arg == "es-va-eu-1987-06-10":
        # the file's candidacy "CV" is counted twice (see docstring), so the candidacy rows exceed the stated voters at 6 in 100 mesas; without CV none does: no turnout key for this vote
        t.pop("turnout", None)
    t["facts"]["reader_note"] = "es_va_c.py: es_va_b.py's csv reader with a longer file table; European votes get style 'all'"
    return t
