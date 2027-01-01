"""Hungary, National Assembly 12 April 2026, party-list and national-minority-list votes by polling station (NVI "Országgyűlési képviselők választása 2026 - letölthető és továbbfeldolgozható adatok").
arg: "hu-nat-2026-04-12" (the folder name). Kind: lists, one contest `list_vote`, ref None. The constituency (OEVK) file of the same page is not read: it names the candidates but not their organisations (see below).
Files read:
  Varmegye_Listas_szavazokori_eredmenyek_2026.zip  20 old Excel files, one per county or Budapest (member names in the DOS code page cp852, read with _xls.py). Each has three sheets:
      "Paraméterek" (the legend of the column codes and the party-list numbers and names), "<COUNTY>" (one row per station: Település, Szavazókör azonosító, the minutes' columns AL..NL, then the party-list votes 01..05)
      and "<COUNTY> nemz" (the same stations; blocks of 7 columns A F O K L M N for the party-list voters, for all nationality voters together, and for each nationality: N is the valid ballots, i.e. the votes for that nationality's list).
  levelben_szavazas_eredmenyei_2026.xls  the postal list vote, one national row (columns DL SZI GL KL ML NL then lists 01..05), the legend naming the five lists.
A poll: one station row of a county sheet, id = "Szavazókör azonosító" (county-settlement-station-check digit, e.g. 02-086-001-5; unique over the 20 files). The postal count is a poll of its own: id "mail", type "other types" (README rule 5; 1 poll), municipality "mail".
Rows dropped: rows with no station id (none found; counted in facts). There are no total rows in the station sheets.
Options: the five party lists (MKKP, TISZA, Mi Hazánk, DK, FIDESZ-KDNP; names from the legend, short form, in list-number order) and each nationality's list (the nationality name as printed in the "nemz" sheet's header, in order of first appearance over
the counties; its vote = that block's N). A cell the file leaves empty is NaN: for a nationality it means nobody is registered for it at that station (the minutes have no block there), and the postal poll has NaN for every nationality list.
A party list is on every station's ballot. At a station the party-list votes (01..05) plus the nationality-list votes (sum of the nationality N cells) equal the minutes' valid ballots (NL), checked at every station (facts).
Municipality: "Település" as printed (Budapest districts are separate). Ballot style: "all" (the party lists are national; the list file does not give the constituency of a station). Type of poll: the files have no type column: "station"; the postal poll "other types".
Constituency vote: the OEVK file gives, per constituency, candidate names with their numbers but no organisation, so a candidate cannot be put under a party label (README: options are party labels; the rest is "other candidates", which here would be everything). Not read.
Totals: no publisher total row or file is on that page; vtr.valasztas.hu shows national totals only through script. `facts` therefore checks the internal sums above and the postal row's list sum against its own valid-ballot figure. The publisher's national totals were not compared.
"""
import io
import zipfile
import importlib.util
from pathlib import Path

import numpy as np

_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

TITLE = {"hu-nat-2026-04-12": "Hungary, National Assembly, 12 April 2026, list votes by polling station (party and nationality lists)"}
ZL = "Varmegye_Listas_szavazokori_eredmenyek_2026.zip"
XM = "levelben_szavazas_eredmenyei_2026.xls"


def _legend(rows):
    """party lists: {number: short name} from the rows after the 'SORSZÁM' header."""
    for k, r in enumerate(rows):
        cells = [str(x).strip().upper() for x in r if x is not None]
        if cells and cells[0] in ("SORSZÁM", "SORSZÁM:", "SORSZAM"):
            out = {}
            for q in rows[k + 1:]:
                v = [x for x in q if x is not None]
                if len(v) < 2 or not str(v[0]).strip().isdigit():
                    break
                out[int(str(v[0]).strip())] = str(v[1]).strip()
            return out
    raise KeyError("party legend")


def read(root, arg="hu-nat-2026-04-12"):
    f = Path(root) / arg
    z = zipfile.ZipFile(f / ZL)
    ids, muni, rows_out = [], [], []
    reg_l, vot_l = [], []
    nat_order = []
    parties = None
    dropped = 0; rows_n = 0; bad_sum = 0; bad_nat = 0; blank_party = 0
    for info in z.infolist():
        sh = _xls.sheets(z.read(info))
        leg = _legend(sh["Paraméterek"])
        if parties is None:
            parties = leg
        assert leg == parties, (info.filename, leg)
        main = [k for k in sh if k not in ("Paraméterek",) and not k.endswith(" nemz")][0]
        nem = main + " nemz"
        # main sheet
        mrows = sh[main]
        h = [k for k, r in enumerate(mrows) if r and r[0] == "Település"][0]
        hdr = mrows[h]
        assert list(hdr[:14]) == ["Település", "Szavazókör azonosító", "AL", "B", "C", "EL", "FL", "IL", "JL", "OL", "KL", "L", "M", "NL"], hdr[:14]
        cols = [str(c) for c in hdr[14:] if c is not None]
        assert cols == [f"{i:02d}" for i in sorted(parties)], (info.filename, cols)
        # nationality sheet: header block names
        nrows = sh[nem]
        hn = [k for k, r in enumerate(nrows) if r and r[0] == "Település"][0]
        top = nrows[hn - 1]
        blocks = [(c, str(top[c]).strip()) for c in range(2, len(top)) if top[c] is not None]
        assert blocks[0][1] == "Pártlistás" and blocks[1][1] == "Nemzetiségi összesen", blocks[:2]
        nat_blocks = [(c, nm) for c, nm in blocks[2:]]
        for _, nm in nat_blocks:
            if nm not in nat_order:
                nat_order.append(nm)
        nmap = {r[1]: r for r in nrows[hn + 1:] if r and r[1]}
        for r in mrows[h + 1:]:
            rows_n += 1
            if not r or r[1] in (None, ""):
                dropped += 1
                continue
            party = [r[14 + j] for j in range(len(cols))]
            blank_party += sum(x is None for x in party)
            nr = nmap.get(r[1])
            nat = {}
            if nr is not None:
                for c, nm in nat_blocks:
                    v = nr[c + 6] if c + 6 < len(nr) else None
                    nat[nm] = None if v is None else float(v)
                tot_nat = nr[9 + 6] if 9 + 6 < len(nr) else None
                if tot_nat is not None and sum(v for v in nat.values() if v is not None) != float(tot_nat):
                    bad_nat += 1
            ids.append(str(r[1])); muni.append(str(r[0]))
            rows_out.append((party, nat, float(r[13]) if r[13] is not None else np.nan))
            reg_l.append(float(r[5]) if r[5] is not None else np.nan); vot_l.append(float(r[8]) if r[8] is not None else np.nan)  # EL electors in all, JL voters in all (people who voted; KL, the stamped ballots, equals M + NL at every station)
    assert len(set(ids)) == len(ids), "poll ids repeat"
    opts = [parties[i] for i in sorted(parties)] + nat_order
    n = len(ids)
    V = np.full((n + 1, len(opts)), np.nan)
    for k, (party, nat, nl) in enumerate(rows_out):
        for j, x in enumerate(party):
            V[k, j] = np.nan if x is None else float(x)
        for nm, x in nat.items():
            if x is not None:
                V[k, len(parties) + nat_order.index(nm)] = x
        if (np.nansum(V[k]) != nl):
            bad_sum += 1
    # postal row
    ml = _xls.sheets((f / XM).read_bytes())
    leg_m = _legend(ml["Paraméterek"])
    mh = ml["Levélben szavazás jegyzőkönyve"]
    assert [str(x) for x in mh[1][2:8]] == ["DL", "SZI", "GL", "KL", "ML", "NL"], mh[1]
    mrow = mh[2]
    pc = [str(x) for x in mh[1][8:] if x is not None]
    for c, v in zip(pc, mrow[8:8 + len(pc)]):
        V[n, sorted(parties).index(int(c))] = float(v)
    assert leg_m == parties, (leg_m, parties)
    mail_valid = float(mrow[7])
    ids.append("mail"); muni.append("mail")
    grp = ["station"] * n + ["other types"]
    facts = {"rows_in_station_sheets": int(rows_n), "rows_dropped_no_station_id": int(dropped), "stations": n, "polls": n + 1, "blank_party_cells": int(blank_party),
             "stations_where_party_plus_nationality_votes_differ_from_valid_ballots_NL": int(bad_sum), "stations_where_nationality_blocks_differ_from_their_total_block": int(bad_nat),
             "party_votes_sum_stations": float(np.nansum(V[:n, :len(parties)])), "nationality_votes_sum_stations": float(np.nansum(V[:n, len(parties):])),
             "mail_valid_NL": mail_valid, "mail_list_votes_sum": float(np.nansum(V[n])), "mail_legend_names": list(leg_m.values()),
             "nationalities": nat_order, "publisher_national_totals": "not compared (no total in the files)"}
    tn = {"registered": np.array(reg_l + [float(mrow[2]) if mrow[2] is not None else np.nan], float),  # postal DL, GL (valid voting documents, one per voter; KL, the ballots inside them, equals ML + NL)
          "voters": np.array(vot_l + [float(mrow[4]) if mrow[4] is not None else np.nan], float)}
    return {"turnout": tn, "name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * (n + 1),
            "contests": {"list_vote": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
