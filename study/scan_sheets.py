"""Puts the cut-out lines that reconcile_sov_scans.py could not settle onto a few sheets, so a person can read them.
  python -I scan_sheets.py <result json> <supplement pdf> <out folder> [--per=7] [--dpi=450] [--scan-dpi=300] [--maxw=1500]
For each line with a row "to read by eye" (or "readers disagree"): the line is cut from the page again (pdftoppm,
grey), once per line however many rows it carries, and the strips are stacked on sheets (plain PNG, written here
with zlib; no picture library needed). Beside each sheet a .json lists its line ids top to bottom, and nothing else:
a reader is given the sheet and types every number on each strip, without seeing the Statement's figures. Their
typing goes into a csv (line id, reader, numbers) for reconcile_sov_scans.py compare --lines.
A line wider than --maxw is cut into pieces at blank columns (never through a number) and the pieces are stacked:
a thin light bar between the pieces of one line, a thick dark bar between lines."""
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np


def pgm(path):
    b = Path(path).read_bytes()
    assert b[:2] == b"P5", path
    parts, i = [], 2
    while len(parts) < 3:
        while b[i:i + 1].isspace():
            i += 1
        if b[i:i + 1] == b"#":
            while b[i:i + 1] != b"\n":
                i += 1
            continue
        j = i
        while not b[j:j + 1].isspace():
            j += 1
        parts.append(int(b[i:j])); i = j
    w, h, mx = parts
    return np.frombuffer(b, dtype=np.uint8, count=w * h, offset=i + 1).reshape(h, w)


def png(path, a):
    h, w = a.shape
    raw = b"".join(b"\x00" + a[r].tobytes() for r in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def pieces(a, maxw):
    """cut a strip into pieces no wider than maxw, at columns that lie in a blank stretch at least 40 wide"""
    h, w = a.shape
    if w <= maxw:
        return [a]
    n = -(-w // maxw); ink = (a < 128).sum(axis=0); cuts = []
    for i in range(1, n):
        target = w * i // n; best = None
        for d in range(w):
            for c in (target - d, target + d):
                if 20 <= c < w - 20 and ink[c - 20:c + 20].sum() == 0:
                    best = c; break
            if best is not None:
                break
        cuts.append(best if best is not None else target)
    edges = [0] + cuts + [w]
    return [a[:, edges[i]:edges[i + 1]] for i in range(len(edges) - 1)]


def main():
    res, pdf, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
    opt = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[4:] if "=" in a}
    per, dpi, sdpi, maxw = int(opt.get("--per", 7)), int(opt.get("--dpi", 450)), int(opt.get("--scan-dpi", 300)), int(opt.get("--maxw", 1500))
    seen, rows = set(), []
    for r in json.loads(res.read_text())["rows"]:
        if r["status"] in ("to read by eye", "readers disagree") and r["line"] not in seen:
            seen.add(r["line"]); rows.append(r)
    k = dpi / sdpi; strips = []
    for n, r in enumerate(rows):
        l, t, rr, b = r["box"]
        y, h = max(0, int((t - 12) * k)), int((b - t + 24) * k)
        x = max(0, int((l - 30) * k))
        subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-f", str(r["page"]), "-l", str(r["page"]), "-x", str(x), "-y", str(y), "-W", str(int((rr - l + 140) * k)), "-H", str(h),
                        "-singlefile", pdf, str(out / "strip")], check=True)
        strips.append(pieces(pgm(out / "strip.pgm"), maxw))
    (out / "strip.pgm").unlink(missing_ok=True)
    for s in range(0, len(rows), per):
        part = strips[s:s + per]; W = max(a.shape[1] for ps in part for a in ps)
        tiles = []
        for ps in part:
            for i, a in enumerate(ps):
                pad = np.full((a.shape[0], W), 255, np.uint8); pad[:, :a.shape[1]] = a
                tiles.append(pad)
                if i < len(ps) - 1:
                    tiles.append(np.full((4, W), 205, np.uint8))                           # a thin light bar between the pieces of one line
            tiles.append(np.full((12, W), 60, np.uint8))                                   # a thick dark bar between lines
        name = out / f"{res.stem}_sheet{s // per + 1:02d}.png"
        png(name, np.vstack(tiles))
        name.with_suffix(".json").write_text(json.dumps([r["line"] for r in rows[s:s + per]]))
        print("SHEET", name, len(part), "lines")


if __name__ == "__main__":
    main()
