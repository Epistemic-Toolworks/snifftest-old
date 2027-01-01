"""Italy, older and further votes from Eligendo open data (Ministero dell'Interno), by COMUNE (sections are not published for these votes).
Same rules as it_2013.py (lists) and it_ref_b.py (questions). arg is the data folder:
  lists (one row per comune x list; ';' separated, quoted, latin-1 or utf-8; columns ELETTORI, VOTANTI, SCHEDE_BIANCHE (or SKBIANCHE), LISTA, VOTI_LISTA / VOTILISTA):
    it-eu-2019-05-26  European Parliament 26 May 2019, europee-20190526.txt  (style = circoscrizione)
    it-eu-2014-05-25  European Parliament 25 May 2014, europee-20140525.txt  (style = circoscrizione)
    it-eu-2009-06-07  European Parliament 6-7 June 2009, europee-20090607.txt (style = circoscrizione)
    it-nat-2008-04-13 Camera 13-14 Apr 2008, camera_italia-20080413.txt      (style = circoscrizione, e.g. "LOMBARDIA 3")
    it-sen-2008-04-13 Senato 13-14 Apr 2008, senato_italia-20080413.txt      (style = region)
    it-nat-2006-04-09 Camera 9-10 Apr 2006, camera_italia-20060409.txt
    it-sen-2006-04-09 Senato 9-10 Apr 2006, senato_italia-20060409.txt
    it-nat-2001-05-13 Camera 13 May 2001, proportional part, camera-20010513_Proporzionale.txt (poll = circoscrizione | collegio | comune)
  races (candidates differ by district):
    it-sen-2001-05-13 Senato 13 May 2001, senato-20010513.txt: one row per comune x candidate (the LISTA column names the candidate's list or coalition,
                      e.g. L'ULIVO, CASA DELLE LIBERTA'), 232 uninominal collegi; poll = region | collegio | comune; style = collegio; one column per label.
  questions (one row per comune x referendum question; NUMVOTISI / NUMVOTINO; ';' separated, latin-1):
    it-nat-2011-06-12 four abrogative referendums; it-nat-2009-06-21 three; it-nat-1985-06-09 one (scala mobile, the file has NO header line; columns are
    REGIONE, PROVINCIA, COMUNE, NUM, QUESITO, ELETTORI, ELETTORI_MASCHI, VOTANTI, VOTANTI_MASCHI, NUMVOTISI, NUMVOTINO, SCHEDE_BIANCHE as in the other years);
    it-nat-1981-05-17 five (numbers are written "2057,00": the ",00" is stripped); it-nat-1978-06-11 two; it-nat-1974-05-12 one (divorce);
    it-nat-1946-06-02 one (institutional referendum, Republic or Monarchy; the file has CIRCOSCRIZIONE instead of REGIONE).
    Options "Si" first, "No" second (as the file's NUMVOTISI, NUMVOTINO). Type of poll "all", style "all". Municipality = province.
Poll = the comune (with its region/circoscrizione and province or collegio in the key; checked unique). Rows dropped: none: the files hold no total rows.
Not read: Valle d'Aosta and (Senato) Trentino files and the Estero xlsx (separate layouts, by nation or uninominal), the preference-vote files of the European
zips (335 MB, candidate level), the uninominal candidate files of Camera 2001 (475 collegi, constituency level), the *_candidatilista files.
Options (lists) = LISTA in order of first appearance; a list not on the ballot in a circoscrizione/region is NaN there, not 0. Type of poll: no column; with
several styles the type is the style and a style under 150 polls is "other types" (README rule 5). Municipality = PROVINCIA (2001: the collegio; referendums:
PROVINCIA). Kind: lists / races / questions. ref None for lists and races.
Blank cells: counted at run time in facts (blank_vote_cells). Polls present in only some questions of a referendum (1978: comuni that appear for one
question only, as published) have NaN for the other questions.
facts: rows, polls, repeated poll x list/question keys, vote sums, and an internal check (list votes, or Si + No + blank ballots, against voters per comune).
The zips hold NO publisher totals for Italy; the national totals are on the Eligendo result pages, which answered HTTP 403 to an earlier session, and were
not requested again here. So there is no comparison with the publisher's own totals; sums only."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

L = "Italy, %s, list votes by comune"
CFG = {
    "it-eu-2019-05-26": {"zip": "europee-20190526.zip", "main": "europee-20190526.txt", "kind": "lists", "key": ["CIRCOSCRIZIONE", "REGIONE", "PROVINCIA", "COMUNE"], "style": "CIRCOSCRIZIONE", "muni": "PROVINCIA", "what": L % "European Parliament, 26 May 2019"},
    "it-eu-2014-05-25": {"zip": "europee-20140525.zip", "main": "europee-20140525.txt", "kind": "lists", "key": ["CIRCOSCRIZIONE", "REGIONE", "PROVINCIA", "COMUNE"], "style": "CIRCOSCRIZIONE", "muni": "PROVINCIA", "what": L % "European Parliament, 25 May 2014"},
    "it-eu-2009-06-07": {"zip": "europee-20090607.zip", "main": "europee-20090607.txt", "kind": "lists", "key": ["CIRCOSCRIZIONE", "REGIONE", "PROVINCIA", "COMUNE"], "style": "CIRCOSCRIZIONE", "muni": "PROVINCIA", "what": L % "European Parliament, 6-7 June 2009"},
    "it-nat-2008-04-13": {"zip": "camera-20080413.zip", "main": "camera_italia-20080413.txt", "kind": "lists", "key": ["CIRCOSCRIZIONE", "PROVINCIA", "COMUNE"], "style": "CIRCOSCRIZIONE", "muni": "PROVINCIA", "what": L % "Camera dei Deputati, 13-14 April 2008"},
    "it-sen-2008-04-13": {"zip": "senato-20080413.zip", "main": "senato_italia-20080413.txt", "kind": "lists", "key": ["REGIONE", "PROVINCIA", "COMUNE"], "style": "REGIONE", "muni": "PROVINCIA", "what": L % "Senato della Repubblica, 13-14 April 2008"},
    "it-nat-2006-04-09": {"zip": "camera-20060409.zip", "main": "camera_italia-20060409.txt", "kind": "lists", "key": ["CIRCOSCRIZIONE", "PROVINCIA", "COMUNE"], "style": "CIRCOSCRIZIONE", "muni": "PROVINCIA", "what": L % "Camera dei Deputati, 9-10 April 2006"},
    "it-sen-2006-04-09": {"zip": "senato-20060409.zip", "main": "senato_italia-20060409.txt", "kind": "lists", "key": ["REGIONE", "PROVINCIA", "COMUNE"], "style": "REGIONE", "muni": "PROVINCIA", "what": L % "Senato della Repubblica, 9-10 April 2006"},
    "it-nat-2001-05-13": {"zip": "camera-20010513.zip", "main": "camera-20010513_Proporzionale.txt", "kind": "lists", "key": ["CIRCOSCRIZIONE", "COLLEGIO", "COMUNE"], "style": "CIRCOSCRIZIONE", "muni": "COLLEGIO", "what": L % "Camera dei Deputati, 13 May 2001, proportional part"},
    "it-sen-2001-05-13": {"zip": "senato-20010513.zip", "main": "senato-20010513.txt", "kind": "races", "key": ["REGIONE", "COLLEGIO", "COMUNE"], "style": "COLLEGIO", "muni": "COLLEGIO", "what": "Italy, Senato della Repubblica, 13 May 2001, candidate votes (by list label) by comune within the uninominal collegio"},
}
REF = {
    "it-nat-2011-06-12": ("referendum-20110612", "four abrogative referendums, 12-13 June 2011"),
    "it-nat-2009-06-21": ("referendum-20090621", "three abrogative referendums on the electoral law, 21-22 June 2009"),
    "it-nat-1985-06-09": ("referendum-19850609", "abrogative referendum on the scala mobile, 9-10 June 1985"),
    "it-nat-1981-05-17": ("referendum-19810517", "five abrogative referendums, 17-18 May 1981"),
    "it-nat-1978-06-11": ("referendum-19780611", "two abrogative referendums (public party funding, public order law), 11-12 June 1978"),
    "it-nat-1974-05-12": ("referendum-19740512", "referendum on repealing the divorce law, 12-13 May 1974"),
    "it-nat-1946-06-02": ("referendum-19460602", "institutional referendum, Republic or Monarchy, 2-3 June 1946"),
}
HEAD85 = ["REGIONE", "PROVINCIA", "COMUNE", "NUM_REFERENDUM", "QUESITO", "ELETTORI", "ELETTORI_MASCHI", "VOTANTI", "VOTANTI_MASCHI", "NUMVOTISI", "NUMVOTINO", "SCHEDE_BIANCHE"]


def _text(b):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    raise ValueError("encoding")


def _num(s):
    return pd.to_numeric(s.astype("string").str.replace(",00", "", regex=False).str.strip(), errors="coerce")


def _read_ref(root, arg):
    stem, what = REF[arg]
    with zipfile.ZipFile(Path(root) / arg / (stem + ".zip")) as z:
        txt = _text(z.read(stem + ".txt"))
    t = pd.read_csv(io.StringIO(txt), sep=";", dtype=str, header=None if arg == "it-nat-1985-06-09" else 0)
    if arg == "it-nat-1985-06-09":
        t.columns = HEAD85
    t.columns = [c.strip('"') for c in t.columns]
    k = list(t.columns[:3])
    t["id"] = t[k[0]] + "|" + t[k[1]] + "|" + t[k[2]]
    t["m"] = t["PROVINCIA"]
    t["q"] = t.NUM_REFERENDUM.astype(str).str.replace(",00", "", regex=False).str.strip()
    t["si"] = _num(t.NUMVOTISI); t["no"] = _num(t.NUMVOTINO)
    t["bl"] = _num(t.SCHEDE_BIANCHE); t["vt"] = _num(t.VOTANTI)
    qs = sorted(t.q.unique(), key=int)
    ids = list(pd.unique(t.id)); pos = {x: i for i, x in enumerate(ids)}
    muni = dict(zip(t.id, t.m))
    contests = {}
    for j, q in enumerate(qs):
        f = t[t.q == q]
        M = np.full((len(ids), 2), np.nan)
        r = f.id.map(pos).values
        M[r, 0] = f.si.values; M[r, 1] = f.no.values
        contests[f"Q{j + 1}"] = {"opts": ["Si", "No"], "V": M, "ref": (None if len(qs) == 1 else ("Q2" if j == 0 else "Q1"))}
    per_q = {f"Q{j + 1}": {"polls": int((t.q == q).sum()), "si": float(t.si[t.q == q].sum()), "no": float(t.no[t.q == q].sum()),
                           "blank_ballots": float(t.bl[t.q == q].sum()), "voters": float(t.vt[t.q == q].sum()),
                           "polls_where_si_no_blank_exceed_voters": int(((t.si + t.no + t.bl) > t.vt)[t.q == q].sum())} for j, q in enumerate(qs)}
    have = np.sum([~np.isnan(c["V"][:, 0]) for c in contests.values()], axis=0)
    facts = {"rows_in_file": int(len(t)), "rows_dropped": 0, "polls": len(ids), "questions": len(qs),
             "repeated_poll_x_question": int(t.duplicated(["id", "q"]).sum()),
             "blank_vote_cells": int(t[["NUMVOTISI", "NUMVOTINO"]].isna().sum().sum()),
             "non_numeric_vote_cells": int(((t.NUMVOTISI.notna() & t.si.isna()) | (t.NUMVOTINO.notna() & t.no.isna())).sum()),
             "polls_missing_from_some_question": int((have < len(qs)).sum()),
             "per_question": per_q, "publisher_totals": "none in the zip; Eligendo result pages refused earlier (HTTP 403) and not requested again; sums only"}
    n = len(ids)
    return {"name": arg, "tested_on": "Italy, " + what + ", by comune", "kind": "questions", "ids": ids, "muni": [str(muni[i]) for i in ids],
            "grp": ["all"] * n, "style": ["all"] * n, "contests": contests, "facts": facts}


def read(root, arg="it-eu-2019-05-26"):
    if arg in REF:
        return _read_ref(root, arg)
    cfg = CFG[arg]
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        t = pd.read_csv(io.StringIO(_text(z.read(cfg["main"]))), sep=";", dtype=str)
    t.columns = [c.strip('"') for c in t.columns]
    nrows = len(t)
    vcol = "VOTI_LISTA" if "VOTI_LISTA" in t.columns else "VOTILISTA"
    bcol = [c for c in t.columns if c in ("SCHEDE_BIANCHE", "SCHEDEBIANCHE", "SKBIANCHE")][0]
    vtcol = [c for c in t.columns if c.startswith("VOTANTI") and "MASCHI" not in c][0]
    t["v"] = pd.to_numeric(t[vcol], errors="coerce")
    blank = int(t[vcol].isna().sum()); nonnum = int((t[vcol].notna() & t.v.isna()).sum())
    key = cfg["key"]
    t["pk"] = t[key].agg("|".join, axis=1)
    rep = int(t.duplicated(["pk", "LISTA"]).sum())
    opts = list(pd.unique(t.LISTA))
    codes, uniq = pd.factorize(t.pk)
    V = np.full((len(uniq), len(opts)), np.nan)
    V[codes, t.LISTA.map({o: i for i, o in enumerate(opts)}).values] = t.v.values
    idx = t.drop_duplicates("pk").reset_index(drop=True)
    st = idx[cfg["style"]].astype(str)
    if cfg["kind"] == "races":
        grp = ["all"] * len(uniq)   # one type of poll (no column); the style is the collegio
    else:
        grp = st.where(st.map(st.value_counts()) >= 150, "other types").tolist()
    vot = pd.to_numeric(idx[vtcol], errors="coerce").values; bi = pd.to_numeric(idx[bcol], errors="coerce").values
    tot = np.nansum(V, axis=1)
    facts = {"rows_in_file": nrows, "rows_dropped": 0, "polls": int(len(uniq)), "repeated_poll_x_list": rep, "list_votes": float(np.nansum(V)),
             "blank_vote_cells": blank, "non_numeric_vote_cells": nonnum,
             "voters_total_summed_over_polls": float(np.nansum(vot)), "blank_ballots_summed": float(np.nansum(bi)),
             "polls_where_list_votes_exceed_voters_minus_blank": int((tot > vot - bi).sum()),
             "styles": int(st.nunique()),
             "publisher_totals": "none in the zip (Eligendo result pages refused earlier, HTTP 403, not requested again); sums only"}
    if cfg["kind"] == "races":
        facts["note"] = "one column per list/coalition label; no label repeats inside a poll (repeated_poll_x_list), so no 'other candidates' column was needed"
    return {"name": arg, "tested_on": cfg["what"], "kind": cfg["kind"], "ids": list(uniq), "muni": idx[cfg["muni"]].astype(str).tolist(), "grp": grp,
            "style": st.tolist(), "contests": {("senato" if cfg["kind"] == "races" else "lists"): {"opts": opts, "V": V, "ref": None}}, "facts": facts}
