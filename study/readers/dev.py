"""The five development files as tables, to show sweep.py's general path gives slips.py's numbers, and to try the
questions and mixed paths on a file that is not held out.
  arg: fr2022 | pl2025 | nl2023 | de2025                      the same tables slips.py reads
       pl2023q:<referendum csv>   the four referendum questions alone (kind questions: runs check.py)
       pl2023m:<referendum csv>   Sejm, Senate and the four questions (kind mixed: no shipped check)
(pl2023 with its own source recipe runs only under --compat.)"""
import sys

import numpy as np
import pandas as pd

KIND = {"fr2022": "rounds", "pl2025": "rounds", "nl2023": "lists", "de2025": "two_votes"}


def read(root, arg):
    St = sys.modules["slips"].St
    which, _, extra = arg.partition(":")
    if which in ("pl2023q", "pl2023m"):
        K, V, facts = St.LOAD["pl2023"](root, extra)
        muni = pd.Series(K.ids).str.rsplit("|", n=1).str[0].tolist()
        if which == "pl2023q":
            cs = {c: {"opts": K.contests[c]["opts"], "V": V[c], "ref": K.contests[c].get("ref")} for c in K.contests if c.startswith("Q")}
            return {"name": "dev_pl2023q", "tested_on": "Poland, referendum of 15 October 2023, four questions, by commission", "kind": "questions", "ids": K.ids,
                    "muni": muni, "grp": ["all"] * K.n, "style": ["all"] * K.n, "contests": cs, "facts": facts}
        tot = {c: float(np.nansum(V[c])) for c in V}; order = sorted(tot, key=tot.get, reverse=True)
        cs = {c: {"opts": K.contests[c]["opts"], "V": V[c], "ref": order[1] if c == order[0] else order[0]} for c in K.contests}
        return {"name": "dev_pl2023m", "tested_on": K.tested_on, "kind": "mixed", "ids": K.ids, "muni": muni, "grp": list(K.grp), "style": list(K.style),
                "contests": cs, "facts": facts}
    K, V, facts = St.LOAD[which](root, None)
    # study.py's ids repeat in Germany 2025 (two places of one name in a constituency). An id is only a label here, so a
    # repeat gets "#2", "#3"; the municipality is taken from the ids as study.py wrote them, before that.
    seen = pd.Series(K.ids).groupby(pd.Series(K.ids)).cumcount().to_numpy()
    ids = [i if k == 0 else f"{i}#{k + 1}" for i, k in zip(K.ids, seen)]
    return {"name": f"dev_{which}", "tested_on": K.tested_on, "kind": KIND[which], "ids": ids,
            "muni": pd.Series(K.ids).str.rsplit("|", n=1).str[0].tolist(), "grp": list(K.grp), "style": list(K.style),
            "contests": {c: {"opts": C["opts"], "V": V[c], "ref": C.get("ref")} for c, C in K.contests.items()}, "facts": facts}
