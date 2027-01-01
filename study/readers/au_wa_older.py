"""Australia, Western Australia, Legislative Assembly, State general elections of 6 September 2008 and 26 February 2005, by
polling place. Same public JSON replies and file layout as au_wa (see its docstring); this reader only adds the two vote names
and reuses au_wa.read unchanged. arg: au-wa-2008-09-06 (default) or au-wa-2005-02-26.
Folders hold <CODE>.json per district (59 in 2008, 57 in 2005) plus the root reply. As in au_wa no registered voters per place
are given (only per district), so only "voters" is handed over, as au_wa_early does."""
import importlib.util
from pathlib import Path

_sp = importlib.util.spec_from_file_location("reader_au_wa_base", Path(__file__).with_name("au_wa.py"))
au_wa = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(au_wa)

au_wa.WHAT["au-wa-2008-09-06"] = "Australia, Western Australia, Legislative Assembly, State general election 6 September 2008, by polling place"
au_wa.WHAT["au-wa-2005-02-26"] = "Australia, Western Australia, Legislative Assembly, State general election 26 February 2005, by polling place"


def read(root, arg="au-wa-2008-09-06"):
    return au_wa.read(root, arg)
