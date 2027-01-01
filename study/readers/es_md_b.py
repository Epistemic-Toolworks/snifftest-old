"""Madrid region (Comunidad de Madrid), Assembly election of 25 MAY 2003 (the Assembly could not be formed and the vote was repeated on 26 October 2003, which is es-md-2003-10-26), results by polling table (mesa).
arg: folder name "es-md-2003-05-25" (default). Source: Comunidad de Madrid open-data portal datos.comunidad.madrid (CKAN), dataset "Datos electorales elecciones autonomicas Comunidad de Madrid mayo 2003" (licence CC BY 4.0 as
the portal states "cc-by"), file datos_electorales_elecciones_autonomicas_comunidad_de_madrid_mayo_2003.csv (one row per mesa, ';' separated, Latin-1), same layout as the files es_md.py reads.
This reader changes nothing in es_md.py: it loads that file and calls its read() with the vote added to its table of years, so every rule there holds (poll = a mesa: cod_muni | distrito | seccion | mesa letter;
options = the party columns as published, in file order; null and blank-ballot counts are not options; municipality = the name column, or the municipality code where the name column is unreliable; one regional ballot: style "all", type "all"; kind lists, ref None;
a blank cell where a count belongs is kept as NaN and counted in facts; "residentes ausentes" mesas, codes 990 and above, are kept as polls).
Why a separate reader: es_md.py checks its sums against the portal's totals file (elecciones.-asamblea.-votos-por-candidaturas.-municipios.csv) by year, and that file holds only ONE vote for 2003, the October one
(PP 1,346,588, PSOE 1,083,205, IU 236,013 for the region; the May mesa file sums to PP 1,429,890, PSOE 1,225,390, IU-CM 235,428). So the totals comparison es_md.py would make for this file is against a different vote and is DROPPED here
(its keys are removed from facts). Totals check for the May vote: the file carries no total row and the portal's other summary series (municipal measures and Madrid-city districts, saved in the folder) also hold one 2003 vote only, the October one (region: votes to candidacies 2,729,189 against the May mesa file's 3,003,138); no official summary of the May 2003 result was reachable on the portal, so none was used.
What facts gives instead: (a) the mesa file's own columns, at every mesa: valid votes (votos_validos) equal the sum of the party columns plus blank ballots (votos_blanco) at every mesa, and total votes equal valid plus null at the other mesas
(counts and the examples of the mesas where they differ are in facts); (b) the regional sums of the mesa file set beside the October values in the totals file, to show they are a different vote."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reader_es_md_for_b", HERE / "es_md.py")
_m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m)

ARG = "es-md-2003-05-25"
FILE = "datos_electorales_elecciones_autonomicas_comunidad_de_madrid_mayo_2003.csv"
DROP = ("publisher_region_total_candidacies", "options_with_same_name_differing_from_regional_total", "options_matched_by_name_to_regional_total", "unmatched_options_pooled_sum",
        "publisher_unmatched_candidacies_sum_incl_resto", "municipalities_in_publisher_file", "municipalities_in_mesa_file", "municipalities_compared",
        "municipalities_where_total_party_votes_differ", "municipalities_not_in_both", "municipalities_differing", "publisher_sin_municipio_asignado_votes", "mesa_votes_in_codes_990_plus")


def read(root, arg=None):
    arg = arg or ARG
    assert arg == ARG
    _m.YEARS[ARG] = "2003"
    t = _m.read(root, arg)
    b = Path(root) / arg
    f = {k: v for k, v in t["facts"].items() if k not in DROP}
    raw = pd.read_csv(b / FILE, sep=";", dtype=str, encoding="latin-1", keep_default_na=False)
    n = lambda c: pd.to_numeric(raw[c].str.strip().replace("", np.nan))
    S = np.nansum(t["contests"]["lists"]["V"], axis=1)
    val, bl, nul, tot = n("votos_validos").values, n("votos_blanco").values, n("votos_nulos").values, n("votos_total").values
    ok1 = S + bl == val
    ok2 = val + nul == tot
    f["file"] = FILE
    f["mesas_where_valid_equals_party_votes_plus_blank"] = int(ok1.sum())
    f["mesas_where_valid_differs_from_party_votes_plus_blank"] = int((~ok1).sum())
    f["mesas_where_total_equals_valid_plus_null"] = int(ok2.sum())
    f["mesas_where_total_differs_from_valid_plus_null"] = int((~ok2).sum())
    f["largest_difference_total_minus_valid_plus_null"] = float(np.nanmax(np.abs(tot - val - nul)))
    f["examples_of_mesas_where_total_differs"] = [t["ids"][i] for i in np.where(~ok2)[0][:8]]
    opts = t["contests"]["lists"]["opts"]
    V = t["contests"]["lists"]["V"]
    f["regional_sums_of_mesa_file_main_parties"] = {o: float(np.nansum(V[:, k])) for k, o in enumerate(opts) if o in ("PP", "PSOE", "IU-CM")}
    a = pd.read_csv(b / "elecciones.-asamblea.-votos-por-candidaturas.-municipios.csv", sep=";", dtype=str, encoding="utf-8-sig")
    r = a[(a["Año"] == "2003") & (a["Tipo territorio"] == "Comunidad de Madrid")]
    f["totals_file_region_2003_is_the_OCTOBER_vote_so_not_used"] = {c: float(v) for c, v in zip(r["Candidatura"], r["Valor"])}
    f["totals_check"] = "no totals for the May vote exist in the folder: internal checks only (see docstring); nothing adjusted"
    t["facts"] = f
    t["tested_on"] = "Madrid region, Assembly election 25 May 2003, by mesa"
    return t
