"""Peru, Referéndum Nacional of 9 December 2018 (four questions), ONPE results by mesa. arg: the data folder's
name (default "pe-nat-2018-12-09").
Poll = MESA (six digits, unique in the country). Municipality = UBIGEO (the district; for a mesa abroad, the city).
Type of poll: "abroad" where UBIGEO starts with 9 (DEPARTAMENTO is then a continent), "national" otherwise. The file
has no column for it; ESTADO_MESA is the state of the acta, not a type of poll.
Mesas marked "MESA NO INSTALADA" (no vote held; every count is zero) are dropped (rule 1). No total rows in the file.
Options = SI, NO (VOTOS_SI, VOTOS_NO); blank, null and impugned votes are not options.
Questions in the file's order of first appearance (UBICACION_EN_CEDULA is empty in every row); it is the order the
JNE proclamation gives for the ballot. Official totals: that proclamation, saved in the folder as an HTML page."""
import html
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

COUNTS = {"SI": "VOTOS_SI", "NO": "VOTOS_NO", "blank": "VOTOS_BLANCOS", "null": "VOTOS_NULOS"}
PAGE = {"SI": "OPCIÓN “SÍ”", "NO": "OPCIÓN “NO”", "blank": "VOTOS EN BLANCO", "null": "VOTOS NULOS", "electors": "TOTAL DE ELECTORES HÁBILES"}


def _flat(s):
    return re.sub(r"\s+", " ", s).strip()


def _official(page, qs):
    """One dict of totals per question from the JNE proclamation, or None if the page does not read as expected."""
    if not page.exists():
        return None
    s = _flat(html.unescape(re.sub(r"<[^>]+>", " ", page.read_text(encoding="utf-8"))))
    hits = {k: [(m.start(), int(m.group(1).replace(" ", ""))) for m in re.finditer(re.escape(lab) + r"\s*(\d{1,3}(?: \d{3})*)(?!\d)", s)]
            for k, lab in PAGE.items()}
    if any(len(h) != len(qs) for h in hits.values()):
        return None
    out = []
    for i, q in enumerate(qs):
        at = hits["SI"][i][0]
        if max(qs, key=lambda x: s.rfind(_flat(x), 0, at)) != q:      # the question printed last before this table of totals
            return None
        out.append({k: hits[k][i][1] for k in PAGE})
    return out


def read(root, arg=None):
    arg = arg or "pe-nat-2018-12-09"; d = Path(root) / arg
    (zp,) = sorted(d.glob("*.zip"))
    with zipfile.ZipFile(zp) as z:
        (member,) = [m for m in z.namelist() if m.lower().endswith(".csv")]
        t = pd.read_csv(io.BytesIO(z.read(member)), sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    num = list(COUNTS.values()) + ["VOTOS_IMPUG", "ELECTORES_HABILES"]
    t[num] = t[num].astype("int64")
    assert not t.duplicated(["MESA", "PREGUNTA"]).any(), "a mesa has a question twice"
    qs = list(pd.unique(t.PREGUNTA))
    off = t.ESTADO_MESA.str.strip() == "MESA NO INSTALADA"
    u = t[~off]
    first = u.drop_duplicates("MESA").set_index("MESA")
    ids = list(first.index); n = len(ids); pos = pd.Series(np.arange(n), index=ids)
    abroad = first.UBIGEO.str.startswith("9")
    names = [f"Q{k}" for k in range(1, len(qs) + 1)]
    contests, sums = {}, []
    for k, q in enumerate(qs):
        dq = u[u.PREGUNTA == q]; r = pos.reindex(dq.MESA).values
        M = np.full((n, 2), np.nan)
        M[r, 0], M[r, 1] = dq.VOTOS_SI.values, dq.VOTOS_NO.values
        contests[names[k]] = {"opts": ["SI", "NO"], "V": M, "ref": (names[1] if k == 0 else names[0]) if len(qs) > 1 else None}
        sums.append({**{a: int(dq[c].sum()) for a, c in COUNTS.items()}, "electors": int(t[t.PREGUNTA == q].ELECTORES_HABILES.sum())})
    official = _official(d / "JNE_proclamacion_elperuano.html", qs)
    facts = {
        "rows_in_file": int(len(t)), "mesas_in_file": int(t.MESA.nunique()),
        "total_rows": {"dropped": 0, "every_row_is_one_mesa_and_one_question": bool(len(t) == t.MESA.nunique() * len(qs))},
        "dropped_not_held": {"recognised_by": "ESTADO_MESA = MESA NO INSTALADA", "mesas": int(t[off].MESA.nunique()), "rows": int(off.sum()),
                             "votes_in_them": int(t.loc[off, list(COUNTS.values()) + ["VOTOS_IMPUG"]].values.sum()),
                             "electors_in_them": int(t[off].drop_duplicates("MESA").ELECTORES_HABILES.sum())},
        "polls": n, "polls_abroad": int(abroad.sum()), "abroad_departamentos": sorted(first[abroad].DEPARTAMENTO.unique()),
        "acta_state_of_polls": {str(a).strip(): int(c) for a, c in first.ESTADO_MESA.value_counts().items()},
        "impugned_votes_in_file": int(t.VOTOS_IMPUG.sum()),
        "question_labels": qs,
        "sums": dict(zip(names, sums)),
        "sums_note": "SI, NO, blank and null over the polls kept; electors over every mesa in the file, the not-installed ones included, as the proclamation counts them",
        "official": dict(zip(names, official)) if official else "not read from JNE_proclamacion_elperuano.html",
        "sums_equal_official": (sums == official) if official else None,
    }
    return {"name": arg, "tested_on": "Peru, national referendum (four questions), 9 December 2018, by mesa", "kind": "questions",
            "ids": [str(x) for x in ids], "muni": first.UBIGEO.tolist(), "grp": np.where(abroad, "abroad", "national").tolist(),
            "style": ["all"] * n, "contests": contests, "facts": facts,
            "turnout": {"registered": first.ELECTORES_HABILES.to_numpy(float)}}
