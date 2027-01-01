"""Italy, European Parliament election, list votes by SECTION (Eligendo open data, Ministero dell'Interno). arg: it-eu-2024-06-09 (europee-20240609.zip).
Poll file: Europee-20240609/Europee_Liste_SEZIONI_20240609.csv (';' separated, utf-8): one row per section x list (CIRCOSCRIZIONE, REGIONE, PROVINCIA, COMUNE,
SEZIONE, NUM_LISTA, DESCR_LISTA, VOTI_LISTA). Poll = CIRCOSCRIZIONE | REGIONE | PROVINCIA | COMUNE | SEZIONE (the label as published; checked unique).
Also read, as polls of their own: Europee_Liste_FUORISEDE_SEZIONI.csv (the special sections where voters temporarily away from their comune voted, same layout,
SEZIONE "999 SEZIONE SPECIALE" per comune; id prefix "FUORISEDE|") and Europee_Liste_Estero_Liv_CircNaz.csv (votes of Italians abroad, one row per nation x
list; id "ESTERO|CIRC|NAZ"; only these list votes are published for abroad). The section file covers only 4,134 of the 7,896 comuni (15.8M of 23.3M list votes of the publisher's comune file; in those 4,134 comuni the sections add up
exactly to the comune row, list by list). For the 3,762 comuni with no section rows the publisher's comune row (EUROPEE_SCRUTINI&LISTE_ITALIA_LivComune.csv, one
row per comune x list) is the lowest unit published and is kept as a poll of its own (id "COMUNE|<circ>|<region>|<province>|<comune>", type "<circoscrizione> comune"),
so the polls add up to the publisher's comune totals. No total rows exist in these files; none dropped. Not read: the preference-vote
files (Europee_Preferenze_*), different contest layout (candidates), and the electors/voters file (Europee_ElettoriVotanti_ITALIA_LivSez.csv) which carries
no list votes.
Options = the lists (DESCR_LISTA, the NAME is the key) in order of first appearance; NaN where a list is not on the ballot in that circoscrizione. Style = the
circoscrizione (5 of them; lists differ a little by circoscrizione). Type of poll: no column in the files; with several styles the type is the style
(README rule 5), a type with under 150 polls is "other types" (ordinary sections: the circoscrizione; comune polls: "<circoscrizione> comune"; fuori sede: "<circoscrizione> fuori sede"; abroad: "<circoscrizione> abroad"; sweep.py pools the small ones).
Municipality = PROVINCIA (abroad: the nation). Kind: lists, ref None.
facts: sums per list against the publisher's own comune-level file EUROPEE_SCRUTINI&LISTE_ITALIA_LivComune.csv (list votes, one row per comune x list;
ordinary sections summed to comune, with and without the fuori sede sections) and, for abroad, the publisher's summary of the nation file."""
import io
import unicodedata
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

P = "Europee-20240609/"


def _rd(z, name):
    b = z.read(P + name)
    for enc in ("utf-8-sig", "latin-1"):  # some of these files are latin-1, not utf-8
        try:
            return pd.read_csv(io.BytesIO(b), sep=";", encoding=enc, dtype=str)
        except UnicodeDecodeError:
            pass
    raise ValueError(name)


def read(root, arg="it-eu-2024-06-09"):
    z = zipfile.ZipFile(Path(root) / arg / "europee-20240609.zip")
    s = _rd(z, "Europee_Liste_SEZIONI_20240609.csv")
    f = _rd(z, "Europee_Liste_FUORISEDE_SEZIONI.csv")
    e = _rd(z, "Europee_Liste_Estero_Liv_CircNaz.csv")
    cm = _rd(z, "EUROPEE_SCRUTINI&LISTE_ITALIA_LivComune.csv")
    s["id"] = s.CIRCOSCRIZIONE + "|" + s.REGIONE + "|" + s.PROVINCIA + "|" + s.COMUNE + "|" + s.SEZIONE; s["m"] = s.PROVINCIA; s["kind"] = "ord"
    f["id"] = "FUORISEDE|" + f.CIRCOSCRIZIONE + "|" + f.REGIONE + "|" + f.PROVINCIA + "|" + f.COMUNE + "|" + f.SEZIONE; f["m"] = f.PROVINCIA; f["kind"] = "fuori"
    e["id"] = "ESTERO|" + e.CIRC + "|" + e.NAZ; e["m"] = e.NAZ; e["kind"] = "estero"
    e = e.rename(columns={"LISTA": "DESCR_LISTA", "TOTVOTI": "VOTI_LISTA", "CIRC": "CIRCOSCRIZIONE"})
    # comuni with no section rows: the publisher's comune row (the lowest unit published for them) is a poll of its own
    cm["c"] = cm.DESCCIRCEUROPEA + "|" + cm.DESCREGIONE + "|" + cm.DESCPROVINCIA + "|" + cm.DESCCOMUNE
    s["c"] = s.CIRCOSCRIZIONE + "|" + s.REGIONE + "|" + s.PROVINCIA + "|" + s.COMUNE
    cc = cm[~cm.c.isin(set(s.c))].copy()
    cc["id"] = "COMUNE|" + cc.c; cc["m"] = cc.DESCPROVINCIA; cc["kind"] = "comune"
    cc = cc.rename(columns={"DESCCIRCEUROPEA": "CIRCOSCRIZIONE", "DESCLISTA": "DESCR_LISTA", "NUMVOTI": "VOTI_LISTA"})
    a = pd.concat([x[["id", "m", "kind", "CIRCOSCRIZIONE", "DESCR_LISTA", "VOTI_LISTA"]] for x in (s, f, e, cc)], ignore_index=True)
    a["v"] = pd.to_numeric(a.VOTI_LISTA, errors="coerce")
    # Checker's correction, 19 Dec 2026: the publisher spells two lists differently in different files (the section file "SÜDTIROLER VOLKSPARTEI (SVP)" and
    # "RASSEMBLEMENT VALDÔTAIN"; the comune, fuori sede and abroad files "SUDTIROLER ..." and "RASSEMBLEMENT VALDOTAIN"). Keyed by NAME they were two options,
    # one list split in two columns (SVP 120,077 + 802 votes). Names that differ only by accents (or case) are one list, written as in the section file.
    fold = lambda x: unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().upper().strip()
    canon = {}
    for nm in pd.unique(a.DESCR_LISTA):
        canon.setdefault(fold(nm), nm)
    renamed = {nm: canon[fold(nm)] for nm in pd.unique(a.DESCR_LISTA) if canon[fold(nm)] != nm}
    a["DESCR_LISTA"] = a.DESCR_LISTA.map(lambda nm: canon[fold(nm)])
    cm["DESCLISTA"] = cm.DESCLISTA.map(lambda nm: canon.get(fold(nm), nm))  # the publisher comune file named the same way, for the checks below
    rep = int(a.duplicated(["id", "DESCR_LISTA"]).sum())
    opts = list(pd.unique(a.DESCR_LISTA))
    codes, uniq = pd.factorize(a.id)
    V = np.full((len(uniq), len(opts)), np.nan)
    V[codes, a.DESCR_LISTA.map({o: i for i, o in enumerate(opts)}).values] = a.v.values
    idx = a.drop_duplicates("id").set_index("id").reindex(uniq)
    circ = idx.CIRCOSCRIZIONE.astype(str)
    kind = idx.kind.values
    style = circ.tolist()
    # the type is the style or a kind of poll inside one style (README rule 5); every type lies inside one circoscrizione. The pool "other types" of types under
    # 150 polls is made by sweep.py (checker's correction, 19 Dec 2026: written here it lay across styles and _try.py's one-style check failed)
    grp = [c if k == "ord" else (c + " comune" if k == "comune" else (c + " fuori sede" if k == "fuori" else c + " abroad")) for c, k in zip(circ, kind)]
    # checks
    o = a[a.kind == "ord"]; fo = a[a.kind == "fuori"]
    cm["v"] = pd.to_numeric(cm.NUMVOTI, errors="coerce")
    o = a[a.kind == "ord"]
    pub = cm.groupby("DESCLISTA").v.sum()
    def per_list(d):
        return d.groupby("DESCR_LISTA").v.sum()
    ord_s, fo_s = per_list(o), per_list(fo)
    diff_ord = {k: (float(ord_s.get(k, np.nan)), float(v)) for k, v in pub.items() if ord_s.get(k, np.nan) != v}
    diff_both = {k: (float(ord_s.get(k, 0) + fo_s.get(k, 0)), float(v)) for k, v in pub.items() if ord_s.get(k, 0) + fo_s.get(k, 0) != v}
    # per comune x list
    secs_comuni = int(s.c.nunique()); eq = None
    kcomm = o.assign(c=o.id.str.split("|").str[:4].str.join("|")).groupby(["c", "DESCR_LISTA"]).v.sum()
    pc = cm.groupby(["c", "DESCLISTA"]).v.sum(); pc.index.names = ["c", "DESCR_LISTA"]
    j = pd.concat([kcomm.rename("sections"), pc.rename("publisher")], axis=1)
    facts = {"section_list_rows": int(len(s)), "fuori_sede_list_rows": int(len(f)), "abroad_list_rows": int(len(e)), "rows_dropped": 0, "repeated_poll_x_list": rep,
             "option_names_unified_by_accent_or_case": renamed, "polls": int(len(uniq)), "ordinary_sections": int((kind == "ord").sum()), "fuori_sede_polls": int((kind == "fuori").sum()), "abroad_polls": int((kind == "estero").sum()),
             "list_votes_in_table": float(np.nansum(V)), "list_votes_ordinary_sections": float(o.v.sum()), "list_votes_fuori_sede": float(fo.v.sum()), "list_votes_abroad_file": float(a[a.kind == "estero"].v.sum()),
             "publisher_comune_file_list_votes": float(cm.v.sum()), "lists_whose_ordinary_section_sum_differs_from_the_publisher_comune_file": diff_ord,
             "lists_whose_ordinary_plus_fuori_sede_sum_differs": diff_both,
             "comuni_with_section_rows": secs_comuni, "comuni_in_publisher_file": int(cm.c.nunique()), "comuni_without_section_rows_kept_as_comune_polls": int(cc.c.nunique()),
             "list_votes_in_those_comune_polls": float(pd.to_numeric(cc.VOTI_LISTA, errors="coerce").sum()),
             "comune_x_list_cells_where_sections_exist": int(j.sections.notna().sum()), "of_those_differing_from_publisher_comune_file": int((j.dropna(subset=["sections"]).sections != j.dropna(subset=["sections"]).publisher).sum()),
             "list_votes_in_table_minus_publisher_comune_file_plus_fuori_sede_and_abroad": float(np.nansum(V)) - float(cm.v.sum())}
    n = len(uniq)
    # electors and voters, the files' own cells: ordinary sections from Europee_ElettoriVotanti_ITALIA_LivSez.csv (ELETTORI; VOTANTI_QUARTA = the last of its four
    # voter counts, the final one), joined on the section label (text "SEZIONE" and spaces ignored); comune polls from the comune file's ELETTORI and VOTANTI.
    # Fuori sede and abroad polls: no electors or voters cell exists, NaN.
    evt = _rd(z, "Europee_ElettoriVotanti_ITALIA_LivSez.csv")
    sk = ["CIRCOSCRIZIONE", "REGIONE", "PROVINCIA", "COMUNE"]
    norm = lambda x: x.str.upper().str.replace("SEZIONE", "", regex=False).str.replace(r"\s+", "", regex=True)
    evt["sn"] = norm(evt.SEZIONE); evt["el"] = pd.to_numeric(evt.ELETTORI, errors="coerce"); evt["vo"] = pd.to_numeric(evt.VOTANTI_QUARTA, errors="coerce")
    sid = s.drop_duplicates("id").copy(); sid["sn"] = norm(sid.SEZIONE)
    sid = sid.merge(evt[sk + ["sn", "el", "vo"]].drop_duplicates(sk + ["sn"]), on=sk + ["sn"], how="left")
    cid = cc.drop_duplicates("id").copy(); cid["el"] = pd.to_numeric(cid.ELETTORI, errors="coerce"); cid["vo"] = pd.to_numeric(cid.VOTANTI, errors="coerce")
    tt = pd.concat([sid[["id", "el", "vo"]], cid[["id", "el", "vo"]]]).drop_duplicates("id").set_index("id").reindex(uniq)
    turnout = {"registered": tt.el.values.astype(float), "voters": tt.vo.values.astype(float)}
    return {"name": arg, "turnout": turnout, "tested_on": "Italy, European Parliament, 8-9 June 2024, list votes by section (plus fuori sede sections and abroad by nation)", "kind": "lists",
            "ids": list(uniq), "muni": idx.m.astype(str).tolist(), "grp": grp, "style": style, "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
