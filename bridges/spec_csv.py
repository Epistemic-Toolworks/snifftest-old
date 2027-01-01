"""Write one source's table as the SNIFFTEST results file (docs/INPUT.md). Byte rules are in bridges/README.md.
  write(t, K, V0, muni, path) -> {"polls", "contests", "rows", "columns"}
t is a reader's table, (K, V0, muni) = sweep.build(t). Nothing here checks anything."""
import math

import numpy as np

REQUIRED = ["poll", "type", "area", "contest", "answer", "votes", "kind"]


def num(x):
    """NaN/None/inf -> ''; a whole float -> int text; other floats -> repr(float); ints -> int text."""
    if x is None:
        return ""
    if isinstance(x, (bool, np.bool_)):
        return str(int(x))
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        f = float(x)
        if not math.isfinite(f):
            return ""
        return str(int(f)) if f.is_integer() else repr(f)
    return str(x)


def q(s):
    """Quote a cell only if it holds , \" \\n or \\r."""
    s = str(s)
    if any(ch in s for ch in ',"\n\r'):
        return '"' + s.replace('"', '""') + '"'
    return s


def _col(arr):
    return [num(v) for v in np.asarray(arr, float).tolist()]


def _vec(x, n):
    """A per-poll vector as a list of cells (strings); None -> None."""
    if x is None:
        return None
    return [num(v) for v in (x.tolist() if hasattr(x, "tolist") else list(x))][:n]


def write(t, K, V0, muni, path):
    n = K.n
    kind = {"mixed": "contests"}.get(t["kind"], t["kind"])
    turnout = t.get("turnout") or {}
    district = t.get("district")
    has_district = district is not None and len({str(x) for x in district}) >= 2
    has_ballot = len({str(x) for x in K.style}) >= 2
    reg = _vec(turnout["registered"], n) if turnout.get("registered") is not None else None
    tvot = _vec(turnout["voters"], n) if turnout.get("voters") is not None else None
    cast = {c: _vec(t["contests"][c].get("cast"), n) for c in V0}
    has_voters = tvot is not None or any(v is not None for v in cast.values())
    cols = ["poll", "type", "area"] + (["district"] if has_district else []) + (["ballot"] if has_ballot else []) \
        + (["registered"] if reg is not None else []) + (["voters"] if has_voters else []) + ["contest", "answer", "votes", "kind"]
    # votes as text, blank where the office left the answer off the ballot (the reader filled 0)
    nob = t.get("not_on_ballot") or {}
    cells, names, opts = {}, {}, {}
    for c in V0:
        o = [str(x) for x in t["contests"][c]["opts"]]
        A = np.asarray(V0[c], float)
        if A.ndim != 2 or A.shape[1] != len(o):
            raise ValueError(f"contest {c!r}: {A.shape} cells for {len(o)} options")
        cols_txt = [_col(A[:, k]) for k in range(A.shape[1])]
        for i, k in nob.get(c, []):
            if A[int(i), int(k)] == 0:
                cols_txt[int(k)][int(i)] = ""
        cells[c], opts[c], names[c] = cols_txt, [q(x) for x in o], q(str(c))
    kq = q(kind)
    rows = 0
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(cols) + "\n")
        for i in range(n):
            head = [q(K.ids[i]), q(K.grp[i]), q(str(t["muni"][i]))]
            if has_district:
                head.append(q(district[i]))
            if has_ballot:
                head.append(q(K.style[i]))
            if reg is not None:
                head.append(reg[i])
            lines = []
            for c in V0:
                if has_voters:
                    v = cast[c][i] if cast[c] is not None else (tvot[i] if tvot is not None else "")
                    vot = [v]
                else:
                    vot = []
                for k, cl in enumerate(cells[c]):
                    if i > 0 and cl[i] == "":
                        continue
                    lines.append(",".join(head + vot + [names[c], opts[c][k], cl[i], kq]))
            f.write("\n".join(lines) + ("\n" if lines else ""))
            rows += len(lines)
    return {"polls": n, "contests": len(V0), "rows": rows, "columns": cols}
