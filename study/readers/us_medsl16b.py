"""United States, 2016 general election (2016-11-08), statewide contests, by precinct: California, Texas and Washington,
from the 2016 precinct-level shapefile set filed on Harvard Dataverse (doi:10.7910/DVN/NH5S2I, licence CC BY 4.0), the
three state zips left out of the first download (folder us-medsl-2016-b: ca_2016.zip, tx.zip, wa_2016.zip, with the same
documentation.txt and the FEC workbook federalelections2016.xlsx copied beside them).
This is a thin reader: it loads us_medsl16.py (not edited) and adds the three states' poll and municipality columns to its
table STATES; every other rule (what is a contest, options, write-ins, unopposed races, totals check against the FEC) is
that reader's, word for word, so read its docstring. Only the .dbf inside the zip is read.
arg: "us-medsl-2016-b/<st>" with st in ca, tx, wa; or "us-medsl-2016-b/<st>:offices" (the form the study uses for ca;
these files carry no ballot measure at all, so the two forms give the same table).
Poll = one dbf row = one precinct. California: SRPREC_KEY (statewide-database precinct, 21,758 rows), municipality = the
county's FIPS code (COUNTY). Texas: PCTKEY (county code + precinct, 8,832 rows), municipality = CNTY (county code).
Washington: COUNTYCODE|PRECCODE (7,197 rows), municipality = COUNTY name. California's file carries the five
presidential columns only (no other office); Texas's and Washington's carry their statewide offices as documented.
NOT THE PUBLISHERS' OWN COUNTS: edited re-publications (see us_medsl16.py and the state's paragraph in documentation.txt,
which facts["documentation_notes_on_state"] carries: e.g. Texas counties with votes distributed to precincts).
Totals: facts["sums_against_fec"], the sums of all the office's columns against the FEC's certified state totals for President
(and U.S. Senate where the state had that race), as in us_medsl16.py."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("reader_us_medsl16_base", Path(__file__).resolve().parent / "us_medsl16.py")
_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base)

_base.STATES.update({
    "ca": (["SRPREC_KEY"], "COUNTY"),
    "tx": (["PCTKEY"], "CNTY"),
    "wa": (["COUNTYCODE", "PRECCODE"], "COUNTY"),
})


def read(root, arg):
    folder = arg.split(":")[0].split("/")[0]
    assert folder == "us-medsl-2016-b", arg
    assert arg.split(":")[0].split("/")[1] in ("ca", "tx", "wa"), arg
    return _base.read(root, arg)
