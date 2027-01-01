"""Show what is inside the downloaded files: zip members, encodings, headers, row counts. Reads data only.
  python -I peek.py /path/to/snifftest-study-data
"""
import io
import sys
import zipfile
from pathlib import Path


def head(raw, name, lines=2, width=700):
    for enc in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    rows = text.splitlines()
    print(f"   {name}: {len(raw):,} bytes, {len(rows):,} lines, read as {enc}")
    for r in rows[:lines]:
        print("     |", r[:width])


def main(root):
    for f in sorted(Path(root).glob("*/*")):
        if f.name.startswith("SOURCE"):
            continue
        print(f"\n== {f.parent.name}/{f.name}")
        if f.suffix == ".zip":
            with zipfile.ZipFile(f) as z:
                for i in z.infolist():
                    if i.is_dir():
                        continue
                    if i.filename.lower().endswith((".csv", ".txt")):
                        with z.open(i) as fh:
                            head(fh.read(), i.filename)
                    else:
                        print(f"   {i.filename}: {i.file_size:,} bytes (not opened)")
        elif f.suffix == ".txt":
            head(f.read_bytes(), f.name, lines=2, width=1500)
        elif f.suffix == ".xlsx":
            with zipfile.ZipFile(f) as z:
                print("   xlsx parts:", [i.filename for i in z.infolist()])


if __name__ == "__main__":
    main(sys.argv[1])
