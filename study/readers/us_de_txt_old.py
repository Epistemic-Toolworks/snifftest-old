"""Delaware, general elections 2014-11-04, 2012-11-06 and 2010-11-02, statewide contests by election district. Same office report format
as us_de_txt (stwres.txt, data/election.txt; see its docstring for the layout and checks); this file only names the statewide contests of
those years and delegates to us_de_txt.read (not edited). Contests: 2014 and 2010: US Senator, Representative in Congress, Attorney General,
State Treasurer, Auditor of Accounts; 2012: President, US Senator, Representative in Congress, Governor, Lieutenant Governor, Insurance
Commissioner. arg: us-de-2014-11-04, us-de-2012-11-06 or us-de-2010-11-02. No registered voters or ballots cast per district: no "turnout"."""
import importlib.util
import re
from pathlib import Path

_sp = importlib.util.spec_from_file_location("reader_us_de_txt_base", Path(__file__).with_name("us_de_txt.py"))
T = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(T)

T.CONTESTS.update({
    "2014": ["UNITED STATES SENATOR", "REPRESENTATIVE IN CONGRESS", "ATTORNEY GENERAL", "STATE TREASURER", "AUDITOR OF ACCOUNTS"],
    "2010": ["UNITED STATES SENATOR", "REPRESENTATIVE IN CONGRESS", "ATTORNEY GENERAL", "STATE TREASURER", "AUDITOR OF ACCOUNTS"],
    "2012": ["PRESIDENT", "UNITED STATES SENATOR", "REPRESENTATIVE IN CONGRESS", "GOVERNOR", "LIEUTENANT GOVERNOR", "INSURANCE COMMISSIONER"]})


def _blocks(t):
    """Same blocks as us_de_txt._blocks, for a report that has carriage returns and a blank line between every row (the 2012 file):
    blank lines are dropped first; a block runs from its header line to the title line of the next block."""
    L = [x.rstrip() for x in t.replace("\r", "").split("\n") if x.strip()]
    heads = [i for i, x in enumerate(L) if x.startswith("District ") and i > 0]
    out = []
    for n, i in enumerate(heads):
        end = heads[n + 1] - 1 if n + 1 < len(heads) else len(L)
        title = L[i - 1].strip()
        names = [x.strip() for x in re.split(r"\s{2,}", L[i][len("District"):].strip())][1:]
        parties = [x.strip() for x in re.split(r"\s{2,}", L[i + 1].strip())]
        rows, rd = [], None
        for ln in L[i + 3:end]:
            f = ln.split()
            if f[0] == "RD":
                rd = [T._n(x) for x in f[2:]]
            elif re.match(r"\d\d-\d\d$", f[0]):
                rows.append((f[0], [T._n(x) for x in f[1:]]))
        out.append((title, names, parties, rows, rd))
    return out


T._blocks = _blocks


def read(root, arg=None):
    r = T.read(root, arg)
    r["name"] = r["name"].replace("us_de_txt", "us_de_txt_old")
    return r
