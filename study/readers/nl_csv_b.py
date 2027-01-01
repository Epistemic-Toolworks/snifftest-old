"""Netherlands, Kiesraad CSV archives (votes per list per polling station), the same layout and rules as nl_csv.py, for two more votes:
arg: nl-nat-2012-09-12 (Tweede Kamer 2012) or nl-nat-2010-06-09 (Tweede Kamer 2010).
nl_csv.py holds a fixed table of its three votes, so this reader loads nl_csv.py unchanged (by file path), adds these two votes to
its in-memory table and calls its read(); nothing in nl_csv.py is edited. Everything in nl_csv.py's docstring applies:
Poll = GemeenteCode | StembureauCode | StembureauNaam (nothing merged); no total rows in the station file (none dropped); municipality =
GemeenteCode; options = lists (PartijNaam) in order of first appearance; one national ballot, style "all", type of poll "all"
(no type column); kind lists, ref None.
Files in the folder: tkYYYY_csv.zip (the Kiesraad's "Verkiezingsuitslagen Tweede Kamer YYYY (CSV formaat)": the station file and the
per-municipality file; README in the zip: "dit is onderzoeksdata, en dus geen officiele verkiezingsuitslag", a processing of the
municipal EML files) and EML_bestanden_TKYYYY.zip (the publisher's EML files; only its national Totaaltelling_TKYYYY.eml.xml is read,
for the check).
facts: rows, polls, valid votes; the stations' list sums against the publisher's national Totaaltelling (EML) and the station file's
municipality sums against the publisher's per-municipality CSV. The national Totaaltelling is read here by list number (two lists of
2010 have no name; nl_csv.py's name-keyed reading lost one of them), and facts splits the gap between it and the table into the
municipal files with no station blocks and the municipalities with no municipal file at all (2010: Veldhoven, as the publisher's own
note in the EML zip says)."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("reader_nl_csv", Path(__file__).resolve().parent / "nl_csv.py")
_m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m)

_m.VOTES["nl-nat-2012-09-12"] = {"zip": "tk2012_csv.zip", "member": "TK2012_Stemmen_Per_Lijst_Per_Stembureau.csv", "muni": "TK2012_Stemmen_Per_Lijst_Per_Gemeente.csv",
                                  "what": "Netherlands, Tweede Kamer, 12 September 2012, by polling station", "eml": ("EML_bestanden_TK2012.zip", "Totaaltelling_TK2012.eml.xml")}
_m.VOTES["nl-nat-2010-06-09"] = {"zip": "tk2010_csv.zip", "member": "TK2010_Stemmen_Per_Lijst_Per_Stembureau.csv", "muni": "TK2010_Stemmen_Per_Lijst_Per_Gemeente.csv",
                                  "what": "Netherlands, Tweede Kamer, 9 June 2010, by polling station", "eml": ("EML_bestanden_TK2010.zip", "Totaaltelling_TK2010.eml.xml")}


def read(root, arg="nl-nat-2012-09-12"):
    t = _m.read(root, arg)
    # municipal EML files that carry only a municipal total (no station blocks): not in the station CSV, so not polls here
    import re
    import zipfile
    aff = re.compile(r'<AffiliationIdentifier Id="\d+"><RegisteredName>[^<]*</RegisteredName></AffiliationIdentifier><ValidVotes>(\d+)</ValidVotes>')
    miss = {}
    with zipfile.ZipFile(Path(root) / arg / _m.VOTES[arg]["eml"][0]) as z:
        for x in z.namelist():
            if x.startswith("Gemeente tellingen") and x.endswith(".xml"):
                b = z.read(x).decode("utf-8")
                if "<ReportingUnitVotes>" not in b:
                    top = b[b.index("<TotalVotes>"):b.index("</TotalVotes>")]
                    miss[x.split("_gemeente_")[-1][:-8]] = sum(int(v) for v in aff.findall(top))
    t["facts"]["municipal_EML_files_with_no_station_blocks_not_in_the_table(name: valid votes)"] = miss
    t["facts"]["valid_votes_in_those_files"] = sum(miss.values())
    # Checker's correction, 19 Dec 2026 (facts only; the table is untouched). nl_csv.py reads the national Totaaltelling into a dict keyed by list
    # NAME. In 2010 two lists have no registered name (lists 17 and 19), so one overwrote the other and the "official" total came out 7,456 short
    # (9,408,545 for 9,416,001), with a false difference for a list named ''. Here the Totaaltelling is read by list NUMBER, and a nameless list is
    # named as the Kiesraad's CSV names it, "Blanco (lijst N)".
    import html
    import numpy as np
    affn = re.compile(r'<AffiliationIdentifier Id="(\d+)"><RegisteredName>([^<]*)</RegisteredName></AffiliationIdentifier><ValidVotes>(\d+)</ValidVotes>')
    ru = re.compile(r'<ReportingUnitVotes><ReportingUnitIdentifier Id="([^"]*)">([^<]*)</ReportingUnitIdentifier>(.*?)</ReportingUnitVotes>', re.S)
    off, in_kieskring, have_file = {}, {}, set()
    with zipfile.ZipFile(Path(root) / arg / _m.VOTES[arg]["eml"][0]) as z:
        b = z.read(_m.VOTES[arg]["eml"][1]).decode("utf-8")
        for i, n, v in affn.findall(b[b.index("<TotalVotes>"):b.index("</TotalVotes>")]):
            name = html.unescape(n) if n.strip() else f"Blanco (lijst {i})"
            assert name not in off, name
            off[name] = int(v)
        for x in z.namelist():
            if x.endswith(".xml") and "_kieskring_" in x:  # the kieskring files list every municipality with its total
                for rid, rname, body in ru.findall(z.read(x).decode("utf-8")):
                    in_kieskring[rid.split("::")[-1]] = (html.unescape(rname), sum(int(v) for _, _, v in affn.findall(body)))
            elif x.endswith(".xml") and "_gemeente_" in x:
                with z.open(x) as fh:
                    mm = re.search(r'<AuthorityIdentifier Id="(\d+)"', fh.read(20000).decode("utf-8", "replace"))
                if mm:
                    have_file.add(mm.group(1))
    c = t["contests"]["lists"]
    own = dict(zip(c["opts"], np.nansum(np.asarray(c["V"], float), axis=0)))
    t["facts"]["national_official_valid_Totaaltelling"] = int(sum(off.values()))
    t["facts"]["national_list_totals_differing_from_Totaaltelling"] = {k: (int(own.get(k, -1)), v) for k, v in off.items() if int(own.get(k, -1)) != v}
    nofile = {name: v for code, (name, v) in in_kieskring.items() if code not in have_file}
    t["facts"]["municipalities_in_the_kieskring_files_with_no_municipal_file_in_the_zip(name: valid votes)"] = nofile
    t["facts"]["Totaaltelling_minus_table"] = int(sum(off.values()) - np.nansum(np.asarray(c["V"], float)))
    t["facts"]["of_which_files_with_no_station_blocks"] = int(sum(miss.values()))
    t["facts"]["of_which_municipalities_with_no_file"] = int(sum(nofile.values()))
    return t
