"""Italy, 4 March 2018 general election, list votes by comune (Eligendo open data, Ministero dell'Interno), same rules as it.py (2022), whose file
names are written into it. arg: it-nat-2018-03-04 (Camera dei Deputati, camera-20180304.zip / Camera2018_livComune.txt) or it-sen-2018-03-04
(Senato della Repubblica, senato-20180304.zip / Senato2018_livComune.txt). Files are ';' separated, quoted, utf-8, decimal comma in the totals files.
One row per poll x uninominal candidate; the list votes (VOTI_LISTA, LISTA) repeat the list's comune total on each of its candidates' rows, so rows are
de-duplicated to one per poll x list (facts.list_conflicts counts any list that repeats with a different number).
Poll = CIRCOSCRIZIONE(or REGIONE) | COLLEGIOPLURINOMINALE | COLLEGIOUNINOMINALE | COMUNE (a comune, or the part of a big comune inside one uninominal
college; sections are not published). No total rows exist in the file; none dropped. Not read (different contest, no list votes by poll): the Valle d'Aosta
rows inside this file (666 rows: candidate votes only, VOTI_LISTA and the colleges are empty; counted in facts) and its separate files and the Estero (Camera2018_*Estero* files, by nation/ripartizione, lists by ripartizione).
Options = the lists (LISTA) in order of first appearance; NaN where a list is not on the ballot in that plurinominal college. Style = COLLEGIOPLURINOMINALE
(lists differ by plurinominal college). Type of poll: no column; there are many styles, so by README rule 5 the type is the style (the pool "other types" of types under
150 polls is made by sweep.py, so that every type lies inside one style). Municipality = the uninominal college (the smallest published area above a comune; no province column exists in these files).
Kind: lists, ref None.
facts: rows, polls, valid list votes; the sums per list against the publisher's own national list totals (Camera2018_Liste_Italia_Liv_Naz.txt /
Senato2018_Liste_Italia_Liv_Naz.txt, 'VOTILISTA' for Italy) and the circoscrizione/region totals file where it carries the same lists."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {
    "it-nat-2018-03-04": {"zip": "camera-20180304.zip", "main": "Camera2018_livComune.txt", "reg": "CIRCOSCRIZIONE", "naz": "Camera2018_Liste_Italia_Liv_Naz.txt",
                          "what": "Italy, Camera dei Deputati, 4 March 2018, list votes by comune (sections not published)"},
    "it-sen-2018-03-04": {"zip": "senato-20180304.zip", "main": "Senato2018_livComune.txt", "reg": "REGIONE", "naz": "Senato2018_Liste_Italia_Liv_Naz.txt",
                          "what": "Italy, Senato della Repubblica, 4 March 2018, list votes by comune (sections not published)"},
}


def _rd(b, **k):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(b), sep=";", encoding=enc, dtype=str, **k)
        except UnicodeDecodeError:
            pass
    raise ValueError("encoding")


def read(root, arg="it-nat-2018-03-04"):
    cfg = CFG[arg]
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        t = _rd(z.read(cfg["main"]))
        naz = _rd(z.read(cfg["naz"]))
    nrows = len(t)
    aosta = t.VOTI_LISTA.isna() & t.COLLEGIOPLURINOMINALE.isna()
    n_aosta = int(aosta.sum()); aosta_comuni = int(t[aosta].COMUNE.nunique())
    t = t[~aosta].copy()  # the Valle d'Aosta rows (one uninominal seat, candidate votes only, no list votes, no plurinominal college) are in this file but are not list-vote polls
    key = [cfg["reg"], "COLLEGIOPLURINOMINALE", "COLLEGIOUNINOMINALE", "COMUNE"]
    t["v"] = pd.to_numeric(t.VOTI_LISTA.str.replace(",", ".", regex=False), errors="coerce")
    conflicts = int(t.groupby(key + ["LISTA"]).v.nunique().gt(1).sum())
    u = t.drop_duplicates(key + ["LISTA"]).copy()
    opts = list(pd.unique(u.LISTA))
    u["pk"] = u[cfg["reg"]] + "|" + u.COLLEGIOPLURINOMINALE + "|" + u.COLLEGIOUNINOMINALE + "|" + u.COMUNE
    codes, uniq = pd.factorize(u.pk)
    V = np.full((len(uniq), len(opts)), np.nan)
    V[codes, u.LISTA.map({o: i for i, o in enumerate(opts)}).values] = u.v.values
    idx = u.drop_duplicates("pk").reset_index(drop=True)
    st = idx.COLLEGIOPLURINOMINALE.astype(str)
    grp = st.tolist()  # README rule 5: the type is the style; the pool of types under 150 polls is made by sweep.py (St.types) for every file alike
    # publisher's national list totals
    nz = naz.assign(v=pd.to_numeric(naz.VOTILISTA.str.replace(",", ".", regex=False), errors="coerce"))
    nz = nz[nz.DENOMINAZIONE.str.upper() == "ITALIA"].groupby("LISTA").v.sum()
    own = pd.Series(np.nansum(V, axis=0), index=opts)
    miss = {k: (float(own.get(k, np.nan)), float(v)) for k, v in nz.items() if not (k in own.index and own[k] == v)}
    facts = {"rows_in_file": nrows, "rows_not_read_valle_d_aosta_no_list_votes": n_aosta, "valle_d_aosta_comuni_not_read": aosta_comuni, "rows_dropped": 0, "dedup_rows_poll_x_list": int(len(u)), "polls": int(len(uniq)), "list_conflicts": conflicts, "list_votes": float(np.nansum(V)),
             "publisher_national_lists": int(len(nz)), "publisher_national_list_votes": float(nz.sum()), "national_lists_whose_sum_differs_from_publisher": miss,
             "lists_in_table_not_in_publisher_national_file": [o for o in opts if o not in nz.index]}
    # candidate votes (one per poll x candidate) against the publisher's own national candidate total
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        sc = _rd(z.read(cfg["naz"].replace("Liste_", "Scrutini_")))
    cand = t.drop_duplicates(key + ["COGNOME", "NOME"])
    cv = float(pd.to_numeric(cand.VOTI_CANDIDATO.str.replace(",", ".", regex=False), errors="coerce").sum())
    pc = float(sc.VOTIVALIDICANDIDATI.str.replace(",", ".", regex=False).astype(float).iloc[0]); pl = float(sc.VOTIVALIDILISTE.str.replace(",", ".", regex=False).astype(float).iloc[0])
    facts.update({"candidate_votes_in_file_summed_over_polls_x_candidate": cv, "publisher_VOTIVALIDICANDIDATI_Italia": pc, "candidate_votes_differ_from_publisher_by": cv - pc,
                  "publisher_VOTIVALIDILISTE_Italia": pl, "list_votes_in_table": float(np.nansum(V)), "gap_publisher_list_total_minus_table": pl - float(np.nansum(V)),
                  "why_the_list_sums_are_lower_than_the_publishers_list_totals": "the file's VOTI_LISTA are the votes marked on the list; the publisher's national and circoscrizione list totals also include the votes given only to a uninominal candidate and shared out among his coalition's lists (the file's candidate votes exceed the sum of its list marks in every college, and the candidate total equals the publisher's)"})
    turnout = {"registered": pd.to_numeric(idx.ELETTORI, errors="coerce").values.astype(float), "voters": pd.to_numeric(idx.VOTANTI, errors="coerce").values.astype(float)}
    return {"name": arg, "turnout": turnout, "tested_on": cfg["what"], "kind": "lists", "ids": list(uniq), "muni": idx.COLLEGIOUNINOMINALE.astype(str).tolist(), "grp": grp,
            "style": st.tolist(), "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
