"""Australia, Western Australia, Legislative Assembly, State general elections of 11 March 2017 and 9 March 2013, by polling
place. Same public JSON replies and same file layout as au_wa (see its docstring); this reader only adds the two vote names
and reuses au_wa.read unchanged. arg: au-wa-2017-03-11 (default) or au-wa-2013-03-09.
Checked on the files: both carry the same keys (resultsPollingPlace, resultsCandidates, toptotals), the same two
BREAKDOWN_GROUP values ("Polling Places", "Count Centre"), and "Total Votes" per row; as in au_wa no registered voters per
place are given (only per district), so only "voters" is handed over."""
import importlib.util
from pathlib import Path

_sp = importlib.util.spec_from_file_location("reader_au_wa_base", Path(__file__).with_name("au_wa.py"))
au_wa = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(au_wa)

au_wa.WHAT["au-wa-2017-03-11"] = "Australia, Western Australia, Legislative Assembly, State general election 11 March 2017, by polling place"
au_wa.WHAT["au-wa-2013-03-09"] = "Australia, Western Australia, Legislative Assembly, State general election 9 March 2013, by polling place"


def read(root, arg="au-wa-2017-03-11"):
    return au_wa.read(root, arg)
