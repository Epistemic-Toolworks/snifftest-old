"""Galicia (Spain), Parliament of Galicia, 19 June 2005, results by mesa. arg: "2005" (folder es-ga-2005-06-19).
Same file layout as 2009 (semicolon CSV, Windows-1252, 14 fixed columns then 16 lists, mesas_Galicia.csv + concellos_Galicia.csv, no Total row, no dotted thousands);
so this reader loads es_ga_c.py by path (untouched), adds the 2005 folder to its table and calls its read(). Everything else (checks, turnout CENSO / TOTAL VOTOS) is as documented there."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reader_es_ga_c_for_d", HERE / "es_ga_c.py")
_c = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_c)
_c.FOLDER["2005"] = ("es-ga-2005-06-19", "Galicia (Spain), Parliament of Galicia, 19 Jun 2005, by mesa", 16)


def read(root, arg=None):
    if arg != "2005":
        raise SystemExit('arg must be "2005"')
    return _c.read(root, arg)
