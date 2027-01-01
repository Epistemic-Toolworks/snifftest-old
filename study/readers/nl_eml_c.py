"""Netherlands, Kiesraad EML (XML) counting files, four more votes read with nl_eml_b.py unchanged (that reader is loaded by file path,
its table of votes gets four more entries in memory, and its read() is called; nothing in nl_eml_b.py is edited). Everything in
nl_eml_b.py's docstring applies: poll = one <ReportingUnitVotes> block (a polling station) of a municipality's "Telling_..._<name>.eml.xml";
poll key = municipality code | SB id | station name; nothing merged, no rows dropped; the municipality-level <TotalVotes> block, the
kieskring files, the Totaaltelling and Resultaat files are not polls (read only for the checks); options = lists (RegisteredName); a list not run in
a municipality is NaN there, not 0; candidate-level data is not read; blank and invalid votes are not options; kind lists, ref None.
arg (the data folder):
  nl-muni-2018-03-21     municipal councils (gemeenteraad) 21 March 2018, GR2018.zip (data.overheid.nl, Kiesraad), 332 counting files; every municipality has its own
                         ballot, so style = municipality and the type of poll is the style (sweep.py pools types under 150 polls). Note: the Kiesraad's CSV
                         processing says Gooise Meren and Olst-Wijhe did not deliver per-station counts; the EML zip has no station block for them
                         either (nl_eml_b lists such municipalities in facts).
  nl-muni-2026-03-18     municipal councils 18 March 2026, GR2026_2026_07_03T10.45.zip, 340 municipalities. The zip's own "Opmerkingen bestanden.txt" says:
                         Doetinchem (counted ballots 3 taken over as 0) and Zoeterwoude (invalid 6 taken over as 7) differ between the polling-station file and the
                         municipal file; the Gorinchem files hold the re-vote of 29 April 2026 (the Kiesraad edited their ElectionDate), not the vote of 18 March.
  nl-muni-2026-herindeling  the 2026 merger election in Hilversum (GRh2026 zip, one municipality, 60 polling stations).
  nl-nat-2009-06-04      European Parliament 4 June 2009 (EML_bestanden_EP2009.zip, one national ballot, style "all", 441 municipal files).
Whitespace: 14 of the 340 files of 2026 and the Hilversum file are pretty-printed (line breaks and indentation between the tags), which the
compact-XML patterns of nl_eml_b.py do not match (it would silently read no stations from them). Here its three patterns are replaced, in
memory, by the same patterns with optional whitespace between tags; on compact files they match exactly what the originals matched.
Totals: nl_eml_b.py compares the stations' sums with each municipality file's own <TotalVotes> and, where a Totaaltelling is configured, with the publisher's
national total (EP 2009 only here); the facts say by how much they differ."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("reader_nl_eml_b", Path(__file__).resolve().parent / "nl_eml_b.py")
_m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m)

import re
_m.RU = re.compile(r'<ReportingUnitVotes>\s*<ReportingUnitIdentifier Id="([^"]*)">([^<]*)</ReportingUnitIdentifier>(.*?)</ReportingUnitVotes>', re.S)
# checker's fix (19 Dec 2026): a list with no registered name is written <RegisteredName/> (self-closed) in the pretty-printed files of Utrecht and Tynaarlo (2026);
# the first version of this pattern needed <RegisteredName>...</RegisteredName> and silently dropped those selections (2,578 votes of 18 March 2026). Both forms match now.
_m.AFF = re.compile(r'<AffiliationIdentifier Id="(\d+)">\s*(?:<RegisteredName>([^<]*)</RegisteredName>|<RegisteredName\s*/>)\s*</AffiliationIdentifier>\s*<ValidVotes>(\d+)</ValidVotes>')
_m.VOTES["nl-muni-2018-03-21"] = {"what": "Netherlands, municipal council elections (gemeenteraad), 21 March 2018, by polling station (EML counting files)",
                                  "zip": "GR2018.zip", "member": r"(^|/)Telling_GR2018_", "total": None, "kind": "lists", "style_muni": True}
_m.VOTES["nl-muni-2026-03-18"] = {"what": "Netherlands, municipal council elections (gemeenteraad), 18 March 2026, by polling station (EML counting files)",
                                  "zip": "GR2026_2026_07_03T10.45.zip", "member": r"(^|/)Telling_GR2026_", "total": None, "kind": "lists", "style_muni": True}
_m.VOTES["nl-muni-2026-herindeling"] = {"what": "Netherlands, 2026 municipal merger election (Hilversum), by polling station (EML counting file)",
                                        "zip": "EML bestanden GRh2026.zip", "member": r"(^|/)Telling_GR2026_", "total": None, "kind": "lists", "style_muni": True}
_m.VOTES["nl-nat-2009-06-04"] = {"what": "Netherlands, European Parliament, 4 June 2009, by polling station (EML municipal counting files)",
                                 "zip": "EML_bestanden_EP2009.zip", "member": r"(^|/)Telling_EP2009_gemeente_", "total": r"(^|/)Totaaltelling_EP2009\.eml\.xml$", "kind": "lists"}


def read(root, arg="nl-muni-2018-03-21"):
    t = _m.read(root, arg)
    # checker's addition: the election date written in each counting file, so that a file of another date is visible (not removed)
    import zipfile
    cfg = _m.VOTES[arg]
    dates = {}
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        for m in z.namelist():
            if m.endswith(".xml") and re.search(cfg["member"], m, re.I) and "kieskring" not in m:
                d = re.search(r"<(?:\w+:)?ElectionDate>([^<]*)</(?:\w+:)?ElectionDate>", z.read(m).decode("utf-8"))
                dates.setdefault(d.group(1) if d else "none", []).append(m.split("/")[-1])
    main = max(dates, key=lambda k: len(dates[k]))
    t["facts"]["election_date_in_files"] = {k: (len(v) if k == main else v) for k, v in dates.items()}
    return t
