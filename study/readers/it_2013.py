"""Italy, 24-25 February 2013 general election, list votes by comune (Eligendo open data, Ministero dell'Interno), same rules as it.py and it_2018.py.
arg: it-nat-2013-02-24 (Camera dei Deputati, camera-20130224.zip / camera_italia-20130224.txt) or it-sen-2013-02-24 (Senato della Repubblica,
senato-20130224.zip / senato_italia-20130224.txt). ';' separated, quoted, latin-1. One row per comune x list: CIRCOSCRIZIONE (Senato: REGIONE), PROVINCIA, COMUNE,
ELETTORI, ELETTORI_MASCHI, VOTANTI, VOTANTI_MASCHI, SCHEDE_BIANCHE, LISTA, VOTI_LISTA.
Poll = CIRCOSCRIZIONE(or REGIONE) | PROVINCIA | COMUNE (a comune; sections not published; checked unique). No total rows exist; none dropped. Not read:
the Valle d'Aosta file (and for the Senate the Valle d'Aosta/Trentino file: separate files, uninominal/other layout) and the Estero xlsx (by nation, Camera only).
Options = the lists (LISTA) in order of first appearance; a list not on the ballot in a circoscrizione/region is NaN there. Style = the circoscrizione (Camera) /
region (Senato). Type of poll: no column; several styles, so the type is the style (README rule 5; the pool "other types" of types under 150 polls is made by sweep.py, so that every type lies inside one style).
Municipality = PROVINCIA. Kind: lists, ref None.
facts: rows, polls, list votes, and an internal check (list votes against voters minus blank ballots per comune). The zips hold NO publisher totals for
Italy (the national and circoscrizione totals are on the Eligendo result pages, which answered HTTP 403 earlier), so there is no comparison with the publisher's totals."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {
    "it-nat-2013-02-24": {"zip": "camera-20130224.zip", "main": "camera_italia-20130224.txt", "reg": "CIRCOSCRIZIONE", "what": "Italy, Camera dei Deputati, 24-25 February 2013, list votes by comune"},
    "it-sen-2013-02-24": {"zip": "senato-20130224.zip", "main": "senato_italia-20130224.txt", "reg": "REGIONE", "what": "Italy, Senato della Repubblica, 24-25 February 2013, list votes by comune"},
}


def read(root, arg="it-nat-2013-02-24"):
    cfg = CFG[arg]
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        t = pd.read_csv(io.BytesIO(z.read(cfg["main"])), sep=";", encoding="latin-1", dtype=str)
    nrows = len(t)
    key = [cfg["reg"], "PROVINCIA", "COMUNE"]
    t["v"] = pd.to_numeric(t.VOTI_LISTA, errors="coerce")
    rep = int(t.duplicated(key + ["LISTA"]).sum())
    opts = list(pd.unique(t.LISTA))
    t["pk"] = t[cfg["reg"]] + "|" + t.PROVINCIA + "|" + t.COMUNE
    codes, uniq = pd.factorize(t.pk)
    V = np.full((len(uniq), len(opts)), np.nan)
    V[codes, t.LISTA.map({o: i for i, o in enumerate(opts)}).values] = t.v.values
    idx = t.drop_duplicates("pk").reset_index(drop=True)
    st = idx[cfg["reg"]].astype(str)
    grp = st.tolist()  # README rule 5: the type is the style; the pool of types under 150 polls is made by sweep.py (St.types) for every file alike
    vot = pd.to_numeric(idx.VOTANTI, errors="coerce").values; bi = pd.to_numeric(idx.SCHEDE_BIANCHE, errors="coerce").values
    tot = np.nansum(V, axis=1)
    facts = {"rows_in_file": nrows, "rows_dropped": 0, "polls": int(len(uniq)), "repeated_poll_x_list": rep, "list_votes": float(np.nansum(V)),
             "voters_total_summed_over_polls": float(np.nansum(vot)), "blank_ballots_summed": float(np.nansum(bi)),
             "polls_where_list_votes_exceed_voters_minus_blank": int((tot > vot - bi).sum()),
             "publisher_totals": "none in the zip (Eligendo result pages refused earlier, HTTP 403); sums only"}
    turnout = {"registered": pd.to_numeric(idx.ELETTORI, errors="coerce").values.astype(float), "voters": vot.astype(float)}
    return {"name": arg, "turnout": turnout, "tested_on": cfg["what"], "kind": "lists", "ids": list(uniq), "muni": idx.PROVINCIA.astype(str).tolist(), "grp": grp,
            "style": st.tolist(), "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
