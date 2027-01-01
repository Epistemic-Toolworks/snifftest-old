"""Colombia, Congress election of 11 March 2018, by mesa (polling table), from the Registraduria's open data on datos.gov.co.
arg: "co-nat-2018-03-11-camara" (Chamber of Representatives, dataset vkjr-c6fe, 4,135,369 rows) or "co-nat-2018-03-11-senado" (Senate,
dataset 75f2-fe2s, 5,191,659 rows). Reads <folder>/<dataset>.csv.gz (the portal's plain CSV export, stored gzip-compressed here; columns
ncircunscripcion, ndepto, nmpio, zz, pp, npuesto, mesa, partido, candidato, votos). Kind: lists (one contest per ballot, preferential-vote
party lists), as many ballots as circunscripciones.
Layout: one row per mesa x party x candidate (the vote for a list alone is the candidate "SOLO POR EL PARTIDO"; rows with an empty partido are
the three categories VOTOS EN BLANCO, VOTOS NULOS, VOTOS NO MARCADOS). No row is a total; none is dropped. The file holds NO row with 0 votes
(no cell has 0), so a party with no row at a mesa has 0 votes there if the party is on the ballot of that style, and NaN (not on the ballot) if it
has no row anywhere in the style: a party on a ballot that got 0 votes in every mesa of its style would be read as NaN (cannot be told apart;
facts do not count it). A mesa where every row is blank/null/unmarked is a poll with 0 for every option (kept). A mesa with no row at all
(everyone 0) is not in the file and so not here.
Poll = one mesa on one ballot: key circunscripcion|ndepto|nmpio|zz|pp|npuesto|mesa. The Chamber's TERRITORIAL DEPARTAMENTAL, AFRO-DESCENDIENTES and
INDIGENAS ballots (Senate: NACIONAL and INDIGENAS) are counted at the same mesas but are different ballots, so the same mesa appears once per
ballot, as separate polls. A row repeating the same poll, party and candidate (counted in facts; in the Chamber they are rows of the AFRO and INDIGENAS ballots where candidato
is empty and the same community-council label appears twice at a mesa with different counts): added up into the one cell, as the party's candidates are.
Options = the partido labels (a party, or for the special ballots a community council), summed over its candidates and the "SOLO POR EL PARTIDO"
votes; order of first appearance in the file. BLANCO, NULOS and NO MARCADOS are not options (rule 2).
Municipality: ndepto + " / " + nmpio. Ballot style: Chamber "<circunscripcion> / <ndepto>" (the territorial lists differ by department; the
special ballots are kept by department too, since the file's own lists differ), Senate: the circunscripcion (NACIONAL is one national ballot).
Type of poll: no column; per rule 5 for lists with several styles the type is the style, written in full (the reader does not pool small types
into "other types": that would put one type inside several styles; the runner pools a type under 150 polls).
Totals (rule 8): the dataset has no totals row and the portal publishes no totals file for it; the Registraduria's own results site refused a
plain request (HTTP 403, registraduria.gov.co), so it was not used. facts give: the row count against the 4,135,369 / 5,191,659 rows the portal
states (SODA count), the sums by circunscripcion of each option class, and the number of polls. Nothing is compared with a publisher's national total.
The CSV is read in chunks of 1,000,000 rows and cached as parquet in <root>/_derived/readers_cache/."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"co-nat-2018-03-11-camara": ("vkjr-c6fe.csv.gz", 4135369, "CAMARA"), "co-nat-2018-03-11-senado": ("75f2-fe2s.csv.gz", 5191659, "SENADO")}
SPECIAL = {"VOTOS EN BLANCO": "blanco", "VOTOS NULOS": "nulos", "VOTOS NO MARCADOS": "no_marcados"}
POLLKEY = ["ncircunscripcion", "ndepto", "nmpio", "zz", "pp", "npuesto", "mesa"]


def _load(root, arg):
    fn, nrows, _ = FILES[arg]
    cache = Path(root) / "_derived" / "readers_cache" / f"{arg}_agg.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    parts, rows, hashes = [], 0, []
    for ch in pd.read_csv(Path(root) / arg / fn, dtype=str, keep_default_na=False, chunksize=1_000_000):
        rows += len(ch)
        hashes.append(pd.util.hash_pandas_object(ch[POLLKEY + ["partido", "candidato"]], index=False).to_numpy())
        ch["votos"] = ch.votos.astype("int64")
        ch["label"] = ch.partido.where(ch.partido != "", "~" + ch.candidato)
        parts.append(ch.groupby(POLLKEY + ["label"], sort=False).agg(votos=("votos", "sum"), nrows=("votos", "size")).reset_index())
    d = pd.concat(parts, ignore_index=True).groupby(POLLKEY + ["label"], sort=False).agg(votos=("votos", "sum"), nrows=("nrows", "sum")).reset_index()
    d["rows_in_file"] = rows
    h = np.concatenate(hashes)
    d["rows_repeating_poll_label_candidate"] = int(len(h) - len(np.unique(h)))
    cache.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(cache)
    return d


def read(root, arg=None):
    arg = arg or "co-nat-2018-03-11-camara"
    fn, nrows, kind = FILES[arg]
    d = _load(root, arg)
    facts = {"rows_in_file": int(d.rows_in_file.iloc[0]), "rows_the_portal_states": nrows, "rows_equal_portal_count": int(d.rows_in_file.iloc[0]) == nrows,
             "rows_repeating_the_same_poll_party_and_candidate_(added_into_one_cell)": int(d.rows_repeating_poll_label_candidate.iloc[0])}
    d["id"] = d[POLLKEY].astype(str).agg("|".join, axis=1)
    is_special = d.label.str.startswith("~")
    sp = d[is_special]
    opt = d[~is_special]
    assert set(sp.label.str[1:]) <= set(SPECIAL), set(sp.label.str[1:]) - set(SPECIAL)
    ids = pd.unique(d.id)
    facts["polls"] = int(len(ids))
    info = d.drop_duplicates("id").set_index("id").loc[ids]
    circ = info.ncircunscripcion.to_numpy()
    style = (circ + " / " + info.ndepto.to_numpy()) if kind == "CAMARA" else circ
    style = np.asarray(style, dtype=object)
    opts = list(pd.unique(opt.label))
    ri = pd.Index(ids).get_indexer(opt.id)
    ci = pd.Index(opts).get_indexer(opt.label)
    V = np.zeros((len(ids), len(opts)))
    np.add.at(V, (ri, ci), opt.votos.to_numpy(float))
    # NaN where the party has no row anywhere in the poll's style
    st_codes, st_names = pd.factorize(style)
    present = np.zeros((len(st_names), len(opts)), bool)
    present[st_codes[ri], ci] = True
    V[~present[st_codes]] = np.nan
    facts["options"] = len(opts)
    facts["polls_with_no_party_vote_at_all_(only_blank_null_unmarked)"] = int((np.nansum(V, axis=1) == 0).sum())
    sums = {}
    for c in pd.unique(circ):
        m = d.ncircunscripcion == c
        s = {k: int(sp[(sp.ncircunscripcion == c) & (sp.label == "~" + n)].votos.sum()) for n, k in SPECIAL.items()}
        s["party_and_candidate_votes"] = int(opt[opt.ncircunscripcion == c].votos.sum())
        s["polls"] = int((circ == c).sum())
        sums[c] = s
    facts["sums_by_circunscripcion"] = sums
    facts["total_votos_all_rows"] = int(d.votos.sum())
    facts["totals_check"] = "no publisher totals available: see docstring"
    muni = (info.ndepto + " / " + info.nmpio).to_numpy(object)
    grp = style.copy()    # type = style, written in full: pooling a type under 150 polls into "other types" is left to the runner
    return {"name": arg, "tested_on": f"Colombia, {'Chamber of Representatives' if kind == 'CAMARA' else 'Senate'} 11 Mar 2018, party-list votes by mesa (Registraduria open data)",
            "kind": "lists", "ids": np.array(ids, dtype=object), "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
