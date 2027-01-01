"""Netherlands, Kiesraad EML (XML) municipal counting files, second set of votes (same layout and rules as nl_eml.py, which
holds a fixed table of two votes and so could not be reused unchanged). arg: folder name, one of
  nl-nat-2014-05-22   European Parliament 2014 (lists; one national ballot)
  nl-prov-2019-03-20  Provinciale Staten 2019 (lists; lists differ by province, so style = province)
  nl-nat-2018-03-21   advisory referendum on the Wet op de inlichtingen- en veiligheidsdiensten 2017 (one two-answer question)
  nl-nat-2016-04-06   advisory referendum on the EU-Ukraine Association Agreement (one two-answer question)
  nl-nat-2022-03-16   municipal councils (gemeenteraad) 2022, 333 municipalities, one counting file each (lists; every municipality has its own
                      ballot, so style = municipality, and the type of poll is the style, a municipality code (the pool "other types" of types under 150 polls is
                      made by sweep.py); the same party name in two
                      municipalities is one column; local lists are columns of their own)
Files: the publisher's EML zip in the folder (data.overheid.nl, Kiesraad): EML_bestanden_EP2014.zip, EMLbestandenPS2019.zip,
emlbestandennr20180321.zip, EML_bestanden_NR2016.zip.

What a poll is: one <ReportingUnitVotes> block (a polling station) inside a municipality's "Telling_<vote>_gemeente_<name>.eml.xml".
Poll key = municipality code | SB id | station name (two stations of one municipality can share an SB id; the name keeps them apart).
Nothing is merged. Rows dropped: none. The municipality-level <TotalVotes> block at the top of each file, the kieskring (HSB) files,
the provincial and national Totaaltelling files and the Resultaat (seat) files are not polls; the first, third and national ones are
read only for the checks in facts. Special stations (mail, abroad, mobile) stay as polls (no type column: type "all").
Municipalities whose file has no station block (2016: Montferland, Oost Gelre, Putten, Rheden, Lopik, Stichtse Vecht, Steenbergen; the
publisher's own note "ontbrekende stembureau tellingen.txt" in the zip names them) publish only a municipal total; that total is
not a station, so these municipalities are not in the table; facts says how many votes that leaves out and which municipalities.
Options: lists (RegisteredName of <AffiliationIdentifier>) in the order of first appearance across the files read in file-name order
(list numbers are reused across provinces in 2019, so the NAME is the key); a list not run in a province is NaN there, not 0.
A list with no registered name (a "blanco lijst"; 2022 only) is named "Blanco (lijst <its number>)", the Kiesraad's own wording in its
CSV archives: in Enschede, Zevenaar and 's-Gravenhage two such lists stand on one ballot, and keyed by their (empty) name they would be
added into one option (checker's correction, 19 Dec 2026; facts.lists_with_no_registered_name).
Candidate-level <Selection>s are not read. Blank/invalid votes are not in the per-station list blocks. For the referendums the two
answers are the <AffiliationIdentifier Id=1/2> ("Antwoord 1/2" in the counting files), named from the publisher's
Referendumvraag file: "Voor" (for) first, "Tegen" (against) second. Kind: lists for the elections, questions (contest Q1) for the
referendums; ref None for lists, for questions the sweep sets it (the reader gives "Q1" nothing to be set against).
Style / type of poll: EP 2014 and the referendums: "all" / "all". PS 2019: style = province (the zip folder of the file); type = the
style, "other types" where a province has under 150 polls (README rule 5). Municipality: the code of the counting file's own
<AuthorityIdentifier> (the municipality the file belongs to). It equals the CBS code before "::" in the station ids in every file but one:
the 2019 file of Vijfheerenlanden (authority 1961) writes its 27 stations as "0344::SBn", Utrecht's code, and read from the station id
they were filed under Utrecht (checker's correction, 19 Dec 2026; facts.files_whose_station_ids_carry_another_municipality_code).
Parsing is a regular expression over the XML text; the parsed tables are cached as parquet in
<root>/_derived/readers_cache/nl_eml_b2_<arg>*.parquet and rebuilt when missing (the nl_eml_b_<arg>* files of the first version, which
hold the station-id code as the municipality, are no longer read).
facts: station rows, municipal files read, valid votes; the sums compared with each municipality file's own <TotalVotes> (cells that
differ), with the publisher's national Totaaltelling (EP 2014, referendums) or each province's Totaaltelling (PS 2019)."""
import html
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

VOTES = {
    "nl-nat-2014-05-22": {"what": "Netherlands, European Parliament, 22 May 2014, by polling station (EML municipal counting files)", "zip": "EML_bestanden_EP2014.zip",
                          "member": r"(^|/)Telling_EP2014_gemeente_", "total": r"(^|/)Totaaltelling_EP2014\.eml\.xml$", "kind": "lists"},
    "nl-prov-2019-03-20": {"what": "Netherlands, Provinciale Staten, 20 March 2019, by polling station (EML municipal counting files)", "zip": "EMLbestandenPS2019.zip",
                           "member": r"Telling_PS2019_.*_gemeente_", "total": r"Totaaltelling_PS2019_provincie_", "kind": "lists", "prov": True},
    "nl-nat-2018-03-21": {"what": "Netherlands, advisory referendum on the Wet op de inlichtingen- en veiligheidsdiensten 2017, 21 March 2018, by polling station",
                          "zip": "emlbestandennr20180321.zip", "member": r"(^|/)Telling_NR20180321_gemeente_", "total": r"(^|/)Totaaltelling_NR20180321\.eml\.xml$",
                          "question": r"(^|/)Referendumvraag_NR20180321\.eml\.xml$", "kind": "questions"},
    "nl-nat-2022-03-16": {"what": "Netherlands, municipal council elections (gemeenteraad), 16 March 2022, 333 municipalities, by polling station (EML counting files)",
                          "zip": "gr2022_eml.zip", "member": r"(^|/)Telling_GR2022_", "total": None, "kind": "lists", "style_muni": True},
    "nl-nat-2016-04-06": {"what": "Netherlands, advisory referendum on the EU-Ukraine Association Agreement, 6 April 2016, by polling station",
                          "zip": "EML_bestanden_NR2016.zip", "member": r"(^|/)Telling_NR20160406_gemeente_", "total": None,
                          "question": r"(^|/)Referendumvraag_NR20160406\.eml\.xml$", "kind": "questions"},
}
RU = re.compile(r'<ReportingUnitVotes><ReportingUnitIdentifier Id="([^"]*)">([^<]*)</ReportingUnitIdentifier>(.*?)</ReportingUnitVotes>', re.S)
AFF = re.compile(r'<AffiliationIdentifier Id="(\d+)"><RegisteredName>([^<]*)</RegisteredName></AffiliationIdentifier><ValidVotes>(\d+)</ValidVotes>')
TOP = re.compile(r'<TotalVotes>(.*?)</TotalVotes>', re.S)


TRU = re.compile(r'<ReportingUnitVotes>\s*<ReportingUnitIdentifier Id="([^"]*)">([^<]*)</ReportingUnitIdentifier>(.*?)</ReportingUnitVotes>', re.S)


def _num(body, pat):
    m = re.search(pat, body)
    return float(m.group(1)) if m else np.nan


def _turnout(root, arg, polls):
    """Per-station figures stated in each station block, aligned to `polls` (the poll keys in table order).
    registered: <Cast> (the station's electorate; 0 = not given -> NaN). voters: the station's "toegelaten kiezers" (admitted voters) cell;
    if no station of the file has that cell, the stated <TotalCounted> (valid ballots counted) plus the stated <RejectedVotes> cells."""
    cfg = VOTES[arg]
    reg, adm, cnt = {}, {}, {}
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        names = sorted(m for m in z.namelist() if m.endswith(".xml") and re.search(cfg["member"], m, re.I) and "kieskring" not in m)
        for m in names:
            t = z.read(m).decode("utf-8")
            mm = re.search(r'<AuthorityIdentifier Id="(\d+)"', t)
            gcode = int(mm.group(1)) if mm else None
            for ru_id, ru_name, body in TRU.findall(t):
                g, _, sb = ru_id.partition("::")
                if gcode is None:
                    gcode = int(g)
                k = f"{gcode}|{sb}|{html.unescape(ru_name)}"
                c = _num(body, r'<Cast>\s*(\d+)\s*</Cast>')
                reg[k] = c if c > 0 else np.nan
                adm[k] = _num(body, r'<UncountedVotes ReasonCode="toegelaten kiezers">\s*(\d+)\s*<')
                tc = _num(body, r'<TotalCounted>\s*(\d+)\s*</TotalCounted>')
                rj = [int(x) for x in re.findall(r'<RejectedVotes[^>]*>\s*(\d+)\s*<', body)]
                cnt[k] = tc + sum(rj) if rj else np.nan
    out = {}   # <Cast> is not handed over as registered: it does not bound who may vote at a station (voters exceed it at 84 stations in 2016)
    v = np.array([adm.get(k, np.nan) for k in polls], float)
    if np.isnan(v).all():
        v = np.array([cnt.get(k, np.nan) for k in polls], float)
    out["voters"] = v
    return {k: a for k, a in out.items() if not np.isnan(a).all()}


def _parse(root, arg):
    cfg = VOTES[arg]
    rows, tops, nostation = [], [], []
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        names = sorted(m for m in z.namelist() if m.endswith(".xml") and re.search(cfg["member"], m, re.I) and "kieskring" not in m)
        for m in names:
            t = z.read(m).decode("utf-8")
            tv = TOP.search(t)
            prov = re.sub(r"^\d+\s*", "", m.split("/")[0]) if cfg.get("prov") else "all"
            mm = re.search(r'<AuthorityIdentifier Id="(\d+)"', t)  # the municipality the counting file belongs to
            gcode, n_ru = (int(mm.group(1)) if mm else None), 0
            for ru_id, ru_name, body in RU.findall(t):
                g, _, sb = ru_id.partition("::")
                if gcode is None:
                    gcode = int(g)
                n_ru += 1
                for pid, pname, pv in AFF.findall(body):
                    rows.append((m, prov, gcode, sb, html.unescape(ru_name), int(pid), html.unescape(pname), int(pv), int(g)))
            if gcode is None:
                gcode = -1
            if n_ru == 0:
                nostation.append(m)
            for pid, pname, pv in AFF.findall(tv.group(1) if tv else ""):
                tops.append((m, prov, gcode, int(pid), html.unescape(pname), int(pv), n_ru))
    d = pd.DataFrame(rows, columns=["file", "prov", "gem", "sb", "station", "list_no", "list", "votes", "id_code"])
    t = pd.DataFrame(tops, columns=["file", "prov", "gem", "list_no", "list", "votes", "n_stations"])
    return d, t


def _cached(root, arg):
    cdir = Path(root) / "_derived" / "readers_cache"
    cdir.mkdir(parents=True, exist_ok=True)
    p, pt = cdir / f"nl_eml_b2_{arg}.parquet", cdir / f"nl_eml_b2_{arg}_munitotals.parquet"
    if p.exists() and pt.exists():
        return pd.read_parquet(p), pd.read_parquet(pt)
    d, t = _parse(root, arg)
    d.to_parquet(p)
    t.to_parquet(pt)
    return d, t


def _official(root, arg):
    """publisher's own totals: {province or 'all': {list name or option id: votes}}"""
    cfg = VOTES[arg]
    out = {}
    if not cfg.get("total"):
        return out
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        for m in z.namelist():
            if m.endswith(".xml") and re.search(cfg["total"], m, re.I):
                t = z.read(m).decode("utf-8")
                tv = TOP.search(t).group(1)
                prov = re.sub(r"^\d+\s*", "", m.split("/")[0]) if cfg.get("prov") else "all"
                out[prov] = {(int(i) if cfg["kind"] == "questions" else html.unescape(n)): int(v) for i, n, v in AFF.findall(tv)}
    return out


def read(root, arg="nl-nat-2014-05-22"):
    cfg = VOTES[arg]
    d, t = _cached(root, arg)
    d["poll"] = d.gem.astype(str) + "|" + d.sb + "|" + d.station
    key = "list_no" if cfg["kind"] == "questions" else "list"
    noname = {}
    if cfg["kind"] != "questions":  # a list with no registered name is its own option, named by its number (never added to another nameless list)
        for x in (d, t):
            blank = x["list"].fillna("").str.strip() == ""
            x.loc[blank, "list"] = "Blanco (lijst " + x.loc[blank, "list_no"].astype(str) + ")"
        b = t[t["list"].str.startswith("Blanco (lijst ")]
        noname = {"lists": int(len(b)), "municipal_files": int(b.file.nunique()), "valid_votes": int(b.votes.sum()),
                  "files_with_two_or_more_on_one_ballot": {f.split("/")[-1]: int(n) for f, n in b.groupby("file").size().items() if n > 1}}
    assert not d.duplicated(["poll", key]).any(), "two lists of one poll share a name"
    first = d.drop_duplicates("poll")  # one row per poll for style / municipality
    order = list(dict.fromkeys(d[key]))
    w = d.pivot_table(index=["gem", "poll"], columns=key, values="votes", aggfunc="sum")[order]
    n = len(w)
    pv = d.drop_duplicates("poll").set_index("poll").prov.reindex(w.index.get_level_values(1))
    if cfg.get("style_muni"):
        style = [str(g) for g in w.index.get_level_values(0)]
        grp = list(style)  # README rule 5: the type is the style. The pool of types under 150 polls ("other types") is made by sweep.py for every file alike;
        # written here it would lie across 300+ municipalities and _try.py's "every type of poll inside one style" check would fail (checker's correction, 19 Dec 2026)
    elif cfg.get("prov"):
        cnt = pv.value_counts()
        style = list(pv)
        grp = [p if cnt[p] >= 150 else "other types" for p in pv]
    else:
        style, grp = ["all"] * n, ["all"] * n
    off = _official(root, arg)
    facts = {"station_x_option_rows": int(len(d)), "polls": n, "municipal_files_read": int(t.file.nunique()), "municipalities_with_polls": int(d.gem.nunique()),
             "valid_votes_in_polls": float(np.nansum(w.values))}
    if noname:
        facts["lists_with_no_registered_name"] = noname
    odd = d[d.gem != d.id_code].drop_duplicates("file")
    facts["files_whose_station_ids_carry_another_municipality_code"] = {r.file.split("/")[-1]: {"file_authority": int(r.gem), "code_in_station_ids": int(r.id_code),
                                                                                                    "stations": int(d[d.file == r.file].poll.nunique())} for r in odd.itertuples()}
    if cfg.get("style_muni"):
        facts["municipalities_with_150_or_more_polls_keeping_their_own_type"] = {str(k): int(v) for k, v in pd.Series(style).value_counts().items() if v >= 150}
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        notes = {m.split("/")[-1]: " ".join(z.read(m).decode("utf-8", "replace").split()) for m in z.namelist() if m.lower().endswith(".txt")}
    if notes:
        facts["publisher_notes_in_zip"] = notes
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        for m in z.namelist():
            if m.endswith(".xml") and "kieskring_Bonaire" in m:  # Caribbean Netherlands: counted in a kieskring file, no municipal file in the zip
                tv = TOP.search(z.read(m).decode("utf-8"))
                facts["Bonaire_kieskring_file_valid_votes_not_in_any_municipal_file"] = int(sum(int(v) for _, _, v in AFF.findall(tv.group(1)))) if tv else None
    # municipal files whose stations are missing
    ns = t.drop_duplicates("file")
    ns = ns[ns.n_stations == 0]
    facts["municipal_files_without_station_blocks"] = {r.file.split("_gemeente_")[-1][:-8]: int(t[(t.file == r.file)].votes.sum()) for r in ns.itertuples()}
    # municipality-level check
    key_t = "list_no" if cfg["kind"] == "questions" else "list"
    mt = t.groupby(["prov", "gem", key_t]).votes.sum()
    ms = d.groupby(["prov", "gem", key_t]).votes.sum()
    j = pd.concat([mt.rename("file_total"), ms.rename("stations")], axis=1)
    j = j[~j.index.get_level_values(1).isin(set(t[t.n_stations == 0].gem))]
    facts["municipality_x_option_cells"] = int(len(j))
    facts["municipality_x_option_cells_differing_from_file_totals"] = int((j.file_total.fillna(-1) != j.stations.fillna(-1)).sum())
    # official totals
    if cfg["kind"] == "questions":
        valid = {}
        own = d.groupby("list_no").votes.sum()
        o = off.get("all", {})
        facts["national_official_valid"] = int(sum(o.values())) if o else None
        facts["national_answers_differing_from_Totaaltelling"] = {int(k): (int(own.get(k, -1)), v) for k, v in o.items() if int(own.get(k, -1)) != v} if o else "no national Totaaltelling file in the zip"
        if not o:  # 2016: no national file; compare with the sum of the municipal files' own totals
            tot_all = t.groupby("list_no").votes.sum()
            facts["sum_of_all_municipal_file_totals"] = {int(k): int(v) for k, v in tot_all.items()}
            facts["stations_sum"] = {int(k): int(v) for k, v in own.items()}
            facts["difference_municipal_file_totals_minus_stations"] = {int(k): int(tot_all[k] - own.get(k, 0)) for k in tot_all.index}
    elif cfg.get("prov"):
        diffs = {}
        for p, tot in off.items():
            s = d[d.prov == p].groupby("list").votes.sum()
            for k, v in tot.items():
                if int(s.get(k, -1)) != v:
                    diffs[f"{p}: {k}"] = (int(s.get(k, -1)), v)
        facts["provinces_with_Totaaltelling"] = len(off)
        facts["province_x_list_cells"] = int(sum(len(v) for v in off.values()))
        facts["province_x_list_cells_differing_from_Totaaltelling"] = diffs
        facts["polls_per_province"] = {k: int(v) for k, v in pv.value_counts().items()}
    elif cfg.get("style_muni"):
        facts["publisher_totals"] = "no national or provincial total file in the zip; the check is each municipality's own <TotalVotes> block (above)"
        facts["municipal_files_in_zip"] = int(t.file.nunique())
    else:
        own = d.groupby("list").votes.sum()
        o = off.get("all", {})
        facts["national_official_valid_Totaaltelling"] = int(sum(o.values()))
        facts["national_list_totals_differing_from_Totaaltelling"] = {k: (int(own.get(k, -1)), v) for k, v in o.items() if int(own.get(k, -1)) != v}
    if cfg["kind"] == "questions":
        opts = ["Voor", "Tegen"]
        assert order == [1, 2], order
        return {"turnout": _turnout(root, arg, list(w.index.get_level_values(1))), "name": arg, "tested_on": cfg["what"], "kind": "questions", "ids": list(w.index.get_level_values(1)),
                "muni": [str(g) for g in w.index.get_level_values(0)], "grp": grp, "style": style,
                "contests": {"Q1": {"opts": opts, "V": w.values.astype(float), "ref": None}}, "facts": facts}
    return {"turnout": _turnout(root, arg, list(w.index.get_level_values(1))), "name": arg, "tested_on": cfg["what"], "kind": "lists", "ids": list(w.index.get_level_values(1)),
            "muni": [str(g) for g in w.index.get_level_values(0)], "grp": grp, "style": style,
            "contests": {"lists": {"opts": order, "V": w.values.astype(float), "ref": None}}, "facts": facts}
