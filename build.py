"""Puts the app together. Writes two single files, each of which carries everything it needs:

    snifftest-core.html   reads CSV and Excel; one page with the summary, the pictures and the cards; print and a CSV. No map. No outside code.
    snifftest.html        the same, plus the map (and the one piece of outside code the 3D map needs, from vendor/).

    python build.py

It also writes SHA256SUMS.txt, the fingerprint of each page, so that a copy can be checked against it (docs/FOR_IT.md).
Run it after changing anything in app/, examples/ or vendor/. The same sources always give the same bytes: nothing here
reads the clock. tests/test_linter.py fails if either file is out of date.

Each page carries a security rule (a Content-Security-Policy) that lists the fingerprint of every script and style in it and
allows nothing else: no connection to any other computer, no script from anywhere, no form sent anywhere.
"""
import base64
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent
APP = ROOT / "app"
CORE = ["words", "engine", "read", "xlsx", "kinds", "checks", "study", "rows", "totals", "turnout", "runs", "reconcile", "others", "ui", "probe", "explore", "morepage", "report", "print"]
MAP = ["geo", "map2d", "map3d"]                       # added to the full page when they exist
VENDOR = ["earcut"]                                   # outside code, full page only: vendor/<name>.js (see vendor/README.md)
BUDGET = {"core": 950_000, "full": 1_100_000}         # bytes; the build stops if a page grows past this (each has under a tenth of room to grow)


def sha(text):
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()


def page(flavour="core"):
    v = json.loads((APP / "version.json").read_text())
    scripts = []
    if flavour == "full":
        for name in VENDOR:
            f = ROOT / "vendor" / f"{name}.js"
            if f.exists():
                scripts.append((f"vendor-{name}", f.read_text(encoding="utf-8")))
    for name in CORE + (MAP if flavour == "full" else []):
        f = APP / f"{name}.js"
        if f.exists():
            scripts.append((f"src-{name}", f.read_text(encoding="utf-8")))
    scripts.append(("src-boot", "boot();"))
    scripts = [(i, s.replace("/*__VERSION__*/", v["version"]).replace("/*__BUILT__*/", v["built"]).replace("/*__FLAVOUR__*/", flavour)) for i, s in scripts]
    # the two typefaces ride inside the style sheet as data: nothing is fetched (vendor/README.md says where they came from)
    style = (APP / "fonts.css").read_text(encoding="utf-8") + (APP / "style.css").read_text(encoding="utf-8")
    practice = (ROOT / "examples" / "example_results.csv").read_text(encoding="utf-8")
    planted = [[r["poll"], r["question"], r["mistake"]] for r in csv.DictReader((ROOT / "examples" / "planted.csv").read_text(encoding="utf-8").splitlines())]
    data = [("data-practice", "text/plain", "\n" + practice),
            ("data-planted", "application/json", json.dumps(planted)),
            ("data-kinds", "application/json", json.dumps(json.loads((APP / "kinds.json").read_text()), separators=(",", ":"))),
            ("data-reference", "application/json", json.dumps(json.loads((APP / "reference.json").read_text()), separators=(",", ":")))]
    for i, _, text in data:
        assert "</" not in text, i
    for i, text in scripts:
        assert "</script" not in text.lower(), i
    assert "</style" not in style.lower()
    # a short code for this build, printed on every page it makes: two builds of the same version on the same day show different codes
    code = hashlib.sha256("\x00".join([s for _, s in scripts] + [style] + [text for _, _, text in data] + [(APP / "shell.html").read_text(encoding="utf-8")]).encode("utf-8")).hexdigest()[:8]
    scripts = [(i, s.replace("/*__BUILD__*/", code)) for i, s in scripts]
    csp = "; ".join(["default-src 'none'", "script-src " + " ".join(f"'{sha(s)}'" for _, s in scripts), f"style-src '{sha(style)}'",
                     "img-src data: blob:", "font-src data:", "worker-src blob:", "base-uri 'none'", "form-action 'none'"])
    out = (APP / "shell.html").read_text(encoding="utf-8")
    for mark, text in (("/*__CSP__*/", csp), ("/*__STYLE__*/", style),
                       ("/*__DATA__*/", "\n".join(f'<script type="{kind}" id="{i}">{text}</script>' for i, kind, text in data)),
                       ("/*__SCRIPTS__*/", "\n".join(f'<script id="{i}">{s}</script>' for i, s in scripts))):
        assert mark in out, mark
        out = out.replace(mark, text)
    size = len(out.encode("utf-8"))
    assert size <= BUDGET[flavour], f"the {flavour} page is {size:,} bytes, over its budget of {BUDGET[flavour]:,}"
    return out


FILES = {"core": "snifftest-core.html", "full": "snifftest.html"}
SUMS = "SHA256SUMS.txt"


def sums(pages):
    """The fingerprint of each page, one to a line, in the layout shasum and sha256sum read."""
    return "".join(f"{hashlib.sha256(pages[flavour].encode('utf-8')).hexdigest()}  {name}\n" for flavour, name in FILES.items())


if __name__ == "__main__":
    pages = {flavour: page(flavour) for flavour in FILES}
    for flavour, name in FILES.items():
        (ROOT / name).write_bytes(pages[flavour].encode("utf-8"))
        print(f"wrote {name}  {len(pages[flavour].encode('utf-8')) / 1e6:.2f} MB  sha256 {hashlib.sha256(pages[flavour].encode('utf-8')).hexdigest()}")
    (ROOT / SUMS).write_bytes(sums(pages).encode("utf-8"))
    print(f"wrote {SUMS}")
