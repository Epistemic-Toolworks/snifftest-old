"""Minimal reader for Excel 97-2003 (.xls, BIFF8 in an OLE2 container) workbooks, used by readers whose published
file is an .xls and whose environment has no xlrd. Reads cell values only (text, numbers, cached formula results);
no styles, no dates. Never runs anything from the file.
  sheets(path_or_bytes) -> {sheet name: list of rows (lists; None = empty cell)}  (order as in the workbook: dict order)"""
import struct


def _ole_stream(data, want=("Workbook", "Book")):
    if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise ValueError("not an OLE2 file")
    ssz = 1 << struct.unpack_from("<H", data, 30)[0]
    msz = 1 << struct.unpack_from("<H", data, 32)[0]
    dir_start, = struct.unpack_from("<I", data, 48)
    mini_cutoff, = struct.unpack_from("<I", data, 56)
    minifat_start, = struct.unpack_from("<I", data, 60)
    difat_start, ndifat = struct.unpack_from("<II", data, 68)
    difat = list(struct.unpack_from("<109I", data, 76))
    sec = lambda i: data[(i + 1) * ssz:(i + 2) * ssz]
    s = difat_start
    for _ in range(ndifat):
        blk = struct.unpack_from(f"<{ssz // 4}I", sec(s))
        difat += list(blk[:-1]); s = blk[-1]
    difat = [x for x in difat if x < 0xFFFFFFFA]
    fat = []
    for f in difat:
        fat += struct.unpack(f"<{ssz // 4}I", sec(f))

    def chain(start):
        out = []; s = start
        while s < 0xFFFFFFFA:
            out.append(s); s = fat[s]
            if len(out) > len(fat) + 1: raise ValueError("FAT loop")
        return out
    d = b"".join(sec(i) for i in chain(dir_start))
    ents = []
    for k in range(len(d) // 128):
        e = d[k * 128:(k + 1) * 128]
        nl, = struct.unpack_from("<H", e, 64)
        name = e[:max(nl - 2, 0)].decode("utf-16-le", "replace")
        typ = e[66]; start, = struct.unpack_from("<I", e, 116); size, = struct.unpack_from("<Q", e, 120)
        ents.append((name, typ, start, size))
    root = ents[0]
    target = next((e for e in ents if e[1] == 2 and e[0] in want), None)
    if target is None: raise ValueError("no Workbook stream")
    name, typ, start, size = target
    if size >= mini_cutoff:
        return b"".join(sec(i) for i in chain(start))[:size]
    mini_container = b"".join(sec(i) for i in chain(root[2]))
    mf = b"".join(sec(i) for i in chain(minifat_start)); minifat = struct.unpack(f"<{len(mf) // 4}I", mf)
    out = []; s = start
    while s < 0xFFFFFFFA:
        out.append(mini_container[s * msz:(s + 1) * msz]); s = minifat[s]
    return b"".join(out)[:size]


def _records(wb, pos=0):
    n = len(wb)
    while pos + 4 <= n:
        rid, ln = struct.unpack_from("<HH", wb, pos)
        yield rid, wb[pos + 4:pos + 4 + ln], pos
        pos += 4 + ln


def _rk(v):
    if v & 2:
        x = float(struct.unpack("<i", struct.pack("<I", v))[0] >> 2)
    else:
        x = struct.unpack("<d", struct.pack("<Q", (v & 0xFFFFFFFC) << 32))[0]
    return x / 100 if v & 1 else x


def _sst(chunks):
    """chunks: payloads of the SST record and its CONTINUE records."""
    buf = b"".join(chunks); bounds = []; p = 0
    for c in chunks: bounds.append(p); p += len(c)
    bset = set(bounds[1:])
    total, uniq = struct.unpack_from("<II", buf, 0); pos = 8; out = []
    for _ in range(uniq):
        if pos >= len(buf): break
        cch, = struct.unpack_from("<H", buf, pos); fl = buf[pos + 2]; pos += 3
        rich = fl & 8; ext = fl & 4; wide = fl & 1
        nr = ne = 0
        if rich: nr, = struct.unpack_from("<H", buf, pos); pos += 2
        if ext: ne, = struct.unpack_from("<I", buf, pos); pos += 4
        chars = []; left = cch
        while left > 0:
            nxt = min([b for b in bset if b > pos] or [len(buf)])
            avail = (nxt - pos) // (2 if wide else 1)
            take = min(left, avail)
            if take > 0:
                seg = buf[pos:pos + take * (2 if wide else 1)]
                chars.append(seg.decode("utf-16-le" if wide else "cp1252", "replace")); pos += len(seg); left -= take
            if left > 0:                       # string continues in the next record: it starts with a new flags byte
                wide = buf[pos] & 1; pos += 1
        pos += 4 * nr + ne
        out.append("".join(chars))
    return out


def sheets(src):
    data = src if isinstance(src, (bytes, bytearray)) else open(src, "rb").read()
    wb = _ole_stream(data)
    recs = list(_records(wb))
    sst = []; bounds = []
    i = 0
    while i < len(recs):
        rid, pl, pos = recs[i]
        if rid == 0xFC:
            chunks = [pl]; j = i + 1
            while j < len(recs) and recs[j][0] == 0x3C: chunks.append(recs[j][1]); j += 1
            sst = _sst(chunks); i = j; continue
        if rid == 0x85:
            off, = struct.unpack_from("<I", pl, 0); stype = pl[5]; nl = pl[6]; fl = pl[7]
            nm = pl[8:8 + nl * (2 if fl & 1 else 1)].decode("utf-16-le" if fl & 1 else "cp1252", "replace")
            bounds.append((nm, off, stype))
        i += 1
    posidx = {pos: k for k, (_, _, pos) in enumerate(recs)}
    res = {}
    for nm, off, stype in bounds:
        if stype != 0 or off not in posidx: continue
        k = posidx[off]; depth = 0; cells = {}; last_formula = None
        while k < len(recs):
            rid, pl, _ = recs[k]
            if rid == 0x809: depth += 1
            elif rid == 0x0A:
                depth -= 1
                if depth <= 0: break
            elif depth == 1:
                if rid == 0xFD:
                    r, c, _x, s = struct.unpack_from("<HHHI", pl, 0); cells[(r, c)] = sst[s]
                elif rid == 0x203:
                    r, c, _x = struct.unpack_from("<HHH", pl, 0); cells[(r, c)] = struct.unpack_from("<d", pl, 6)[0]
                elif rid == 0x27E:
                    r, c, _x, v = struct.unpack_from("<HHHI", pl, 0); cells[(r, c)] = _rk(v)
                elif rid == 0xBD:
                    r, c0 = struct.unpack_from("<HH", pl, 0); c1, = struct.unpack_from("<H", pl, len(pl) - 2)
                    for q, c in enumerate(range(c0, c1 + 1)):
                        v, = struct.unpack_from("<I", pl, 4 + 6 * q + 2); cells[(r, c)] = _rk(v)
                elif rid == 0x204:
                    r, c, _x, ln = struct.unpack_from("<HHHH", pl, 0); fl = pl[8]
                    cells[(r, c)] = pl[9:9 + ln * (2 if fl & 1 else 1)].decode("utf-16-le" if fl & 1 else "cp1252", "replace")
                elif rid == 0x06:
                    r, c, _x = struct.unpack_from("<HHH", pl, 0)
                    if pl[12:14] == b"\xff\xff":
                        last_formula = (r, c) if pl[6] == 0 else None      # string result follows in a STRING record
                    else:
                        cells[(r, c)] = struct.unpack_from("<d", pl, 6)[0]
                elif rid == 0x207 and last_formula:
                    ln, = struct.unpack_from("<H", pl, 0); fl = pl[2]
                    cells[last_formula] = pl[3:3 + ln * (2 if fl & 1 else 1)].decode("utf-16-le" if fl & 1 else "cp1252", "replace")
                    last_formula = None
            k += 1
        if cells:
            nr = max(r for r, _ in cells) + 1; nc = max(c for _, c in cells) + 1
            rows = [[None] * nc for _ in range(nr)]
            for (r, c), v in cells.items(): rows[r][c] = v
        else:
            rows = []
        res[nm] = rows
    return res
