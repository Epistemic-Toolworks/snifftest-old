"""Tests anyone can run:  python -m unittest discover tests

They use the made-up vote in examples/ and the awkward files in tests/corpus/. They check that the planted mistakes are
found, that the two built pages match their sources and can reach nothing outside themselves, and that the page's own code
reads every file the same way. Two parts need extra tools and are skipped, with a note, where those are missing:

  Node (any recent version)        the page's reader and check, run outside a browser (tests/node/)
  Playwright (see package.json)    the page itself in Chromium, Firefox and WebKit (tests/browser.mjs)

Real published results are not kept in this repository. Where they sit beside it (../snifftest-samples/) they are checked too.
Set SNIFFTEST_SKIP_BROWSERS=1 to leave the browser run out.
"""
import base64
import csv
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import lint_results  # noqa: E402

EXAMPLE = ROOT / "examples" / "example_results.csv"
PLANTED = ROOT / "examples" / "planted.csv"


def table(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class Linter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.data, cls.page, cls.table = lint_results.lint(EXAMPLE, cls.dir.name)
        cls.marked = {(i["unit"], i["q"]): i for i in cls.data["items"]}
        cls.planted = [(r["poll"], r["question"], r["mistake"]) for r in table(PLANTED)]

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_every_planted_mistake_is_marked(self):
        for poll, q, _ in self.planted:
            self.assertIn((poll, q), self.marked, f"planted mistake at {poll} question {q} was not marked")

    def test_planted_mistakes_are_sorted_into_the_right_type(self):
        want = {"swapped": "swapped", "one digit dropped": "one_digit", "same numbers as question 6": "same_numbers"}
        for poll, q, mistake in self.planted:
            self.assertEqual(self.marked[(poll, q)]["found"], want[mistake], f"{poll} question {q}")

    def test_nothing_else_is_marked(self):
        extra = set(self.marked) - {(p, q) for p, q, _ in self.planted}
        self.assertEqual(extra, set(), f"marked without a planted mistake: {sorted(extra)}")

    def test_counts_by_type_add_up(self):
        d = self.data
        self.assertEqual(sum(d["kinds"].values()), d["anomalies"])
        self.assertEqual(len(d["items"]), d["anomalies"])
        rows = table(self.table)
        self.assertEqual(len(rows), d["anomalies"])
        self.assertEqual([r["standard_deviations"] for r in rows], sorted((r["standard_deviations"] for r in rows), key=float, reverse=True))

    def test_report_loads_nothing_from_the_internet(self):
        page = self.page.read_text(encoding="utf-8")
        for pattern in (r"<script[^>]+src=", r"<link\b", r"<img\b", r"<iframe\b", r"@import", r"url\(", r"\bfetch\(", r"XMLHttpRequest", r"WebSocket", r"https?://"):
            self.assertIsNone(re.search(pattern, page), f"the report contains {pattern}")

    def test_program_uses_no_network_code(self):
        for name in ("lint_results.py", "check.py", "report.py"):
            src = (ROOT / name).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"^\s*(import|from)\s+(socket|urllib|http|requests|ftplib|smtplib|ssl|webbrowser|subprocess)\b", src, re.M), name)

    def test_program_and_app_flag_the_same_counts(self):
        if not shutil.which("node"):
            self.skipTest("Node is not installed; it is needed only to run the app's check outside a browser")
        sys.path.insert(0, str(ROOT / "tests"))
        import compare_engines
        self.assertTrue(compare_engines.compare(EXAMPLE))
        real = ROOT.parent / "snifftest-samples" / "alberta-2026" / "alberta_2026.spec.csv"
        if real.exists():
            self.assertTrue(compare_engines.compare(real))

    def test_a_run_with_the_network_blocked_still_works(self):
        def refuse(*a, **k):
            raise AssertionError("the program tried to open a network connection")
        with mock.patch.object(socket, "socket", refuse), mock.patch.object(socket, "create_connection", refuse), \
                mock.patch.object(socket, "getaddrinfo", refuse), tempfile.TemporaryDirectory() as d:
            data, page, _ = lint_results.lint(EXAMPLE, d)
            self.assertTrue(page.exists())
            self.assertEqual(data["anomalies"], self.data["anomalies"])

    def test_a_file_in_another_layout_is_turned_away_by_name(self):
        polls = {}
        for r in table(EXAMPLE):
            polls.setdefault(r["poll"], {"poll": r["poll"]})[f"Q{r['contest']} {r['answer']}"] = r["votes"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wide.csv"
            with open(p, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(next(iter(polls.values())))); w.writeheader(); w.writerows(polls.values())
            with self.assertRaises(lint_results.Problem) as e:
                lint_results.lint(p, d)
            self.assertIn("not ones the results file has: Q1 Yes", str(e.exception))

    def test_a_file_with_one_question_is_refused_in_plain_words_and_two_are_checked(self):
        with tempfile.TemporaryDirectory() as d:
            for name, keep in (("one.csv", ("1",)), ("two.csv", ("1", "2"))):
                p = Path(d) / name
                rows = [r for r in table(EXAMPLE) if r["contest"] in keep]
                with open(p, "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
                if len(keep) == 1:
                    with self.assertRaises(lint_results.Problem) as e:
                        lint_results.lint(p, d)
                    self.assertIn("two or more questions", str(e.exception))
                else:
                    data, _, _ = lint_results.lint(p, d)      # each question set against the other
                    self.assertEqual(len(data["questions"]), 2)

    def test_a_file_saved_by_excel_as_csv_utf8_is_read_and_an_older_encoding_is_turned_away(self):
        rows = table(EXAMPLE)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "windows.csv"
            lines = ["poll,poll_name,contest,answer,votes"] + [f"{r['poll']},{'Café poll 1' if r['poll'] == 'P001' else 'Poll ' + r['poll']},{r['contest']},{r['answer']},{r['votes']}" for r in rows]
            p.write_bytes(b"\xef\xbb\xbf" + "\r\n".join(lines).encode("utf-8") + b"\r\n")       # Excel's "CSV UTF-8": a byte-order mark and Windows line ends
            data, _, _ = lint_results.lint(p, d)
            self.assertEqual(data["anomalies"], self.data["anomalies"])
            self.assertIn("Café poll 1", {i["name"] for i in data["items"]})
            p.write_bytes("\r\n".join(lines).encode("cp1252"))
            with self.assertRaises(lint_results.Problem) as e:
                lint_results.lint(p, d)
            self.assertIn("not saved as UTF-8", str(e.exception))


REACHES_OUT = (r"<script[^>]+src=", r"<link\b", r"<img\b", r"<iframe\b", r"<object\b", r"<embed\b", r"<form\b", r"@import", r"url\(", r"\bfetch\(", r"XMLHttpRequest", r"WebSocket",
               r"EventSource", r"sendBeacon", r"importScripts", r"https?://", r"\beval\(", r"new Function\(", r"\.innerHTML", r"document\.write", r"localStorage", r"sessionStorage",
               r"indexedDB", r"document\.cookie", r"serviceWorker", r"window\.open", r"RTCPeerConnection", r"\bimport\s*\(", r"new Image\(", r"location\.(?:href|assign|replace)", r"outerHTML", r"insertAdjacentHTML", r"srcdoc")


class Pages(unittest.TestCase):
    """The two built pages: snifftest-core.html and snifftest.html."""

    @classmethod
    def setUpClass(cls):
        import build
        cls.build = build
        cls.pages = {flavour: (ROOT / name).read_text(encoding="utf-8") for flavour, name in build.FILES.items()}

    def test_each_page_is_built_from_its_parts(self):
        for flavour, text in self.pages.items():
            self.assertEqual(text, self.build.page(flavour), f"{self.build.FILES[flavour]} is out of date: run python build.py")

    def test_the_build_gives_the_same_bytes_every_time(self):
        self.assertEqual(self.build.page("core"), self.build.page("core"))

    FONT = r'url\("data:font/woff2;base64,[A-Za-z0-9+/=]+"\)'

    def without_fonts(self, page, name):
        # the two typefaces ride in the style sheet as data: the only url() in the page, and it points at nothing outside it
        self.assertEqual(len(re.findall(self.FONT, page)), 2, f"{name}: the two typefaces, carried as data")
        return re.sub(self.FONT, "", page)

    def test_the_typefaces_are_carried_with_their_licences(self):
        for name in ("OFL-Inter.txt", "OFL-SourceSerif4.txt"):
            self.assertIn("SIL Open Font License", (ROOT / "vendor" / "fonts" / name).read_text(encoding="utf-8"))
        readme = (ROOT / "vendor" / "README.md").read_text(encoding="utf-8")
        self.assertIn("Inter", readme); self.assertIn("Source Serif 4", readme)
        for flavour, page in self.pages.items():
            self.assertIn("font-src data:", page, flavour)

    def test_the_small_page_has_no_outside_code_and_nothing_that_reaches_out(self):
        page = self.without_fonts(self.pages["core"], "snifftest-core.html")
        for pattern in REACHES_OUT:
            self.assertIsNone(re.search(pattern, page), f"snifftest-core.html contains {pattern}")
        self.assertNotIn('id="vendor-', page)

    def test_the_full_page_own_code_reaches_for_nothing(self):
        # the outside libraries it carries are listed by name and fingerprint in vendor/; everything else is ours
        own = self.without_fonts(re.sub(r'<script id="vendor-[^"]+">.*?</script>', "", self.pages["full"], flags=re.S), "snifftest.html")
        for pattern in REACHES_OUT:
            self.assertIsNone(re.search(pattern, own), f"snifftest.html contains {pattern}")

    def test_the_outside_code_is_exactly_what_vendor_readme_lists(self):
        listed = dict(re.findall(r"^\| `([^`]+\.js)` \|.*\| `([0-9a-f]{64})` \|$", (ROOT / "vendor" / "README.md").read_text(encoding="utf-8"), flags=re.M))
        here = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (ROOT / "vendor").glob("*.js")}
        self.assertEqual(listed, here, "vendor/README.md and the files in vendor/ do not agree")
        self.assertEqual(sorted(name + ".js" for name in self.build.VENDOR), sorted(here), "build.py's list of outside code is not what is in vendor/")
        carried = re.findall(r'<script id="vendor-([^"]+)">(.*?)</script>', self.pages["full"], flags=re.S)
        self.assertEqual(sorted(name + ".js" for name, _ in carried), sorted(here), "the full page carries outside code that is not in vendor/")
        for name, body in carried:
            self.assertEqual(body, (ROOT / "vendor" / (name + ".js")).read_text(encoding="utf-8"), name + " in the page is not the file in vendor/")

    def test_the_security_rule_allows_exactly_what_is_in_the_page(self):
        for flavour, page in self.pages.items():
            rule = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', page).group(1)
            parts = dict(p.strip().split(" ", 1) for p in rule.split(";"))
            self.assertEqual(parts["default-src"], "'none'")
            self.assertEqual(parts["base-uri"], "'none'")
            self.assertEqual(parts["form-action"], "'none'")
            self.assertNotIn("connect-src", parts)
            self.assertNotRegex(rule, r"unsafe-inline|unsafe-eval|https?:|\*")
            sha = lambda t: "'sha256-" + base64.b64encode(hashlib.sha256(t.encode("utf-8")).digest()).decode() + "'"
            scripts = re.findall(r'<script id="((?:src|vendor)-[^"]+)">(.*?)</script>', page, flags=re.S)
            self.assertEqual(sorted(parts["script-src"].split()), sorted(sha(body) for _, body in scripts), flavour)
            style = re.search(r"<style>(.*?)</style>", page, flags=re.S).group(1)
            self.assertEqual(parts["style-src"], sha(style))
            self.assertIsNone(re.search(r'\sstyle="|\son[a-z]+="', re.sub(r"<script.*?</script>", "", page, flags=re.S)), "an inline style or handler the rule would block")

    def test_the_fingerprints_file_is_the_fingerprint_of_each_page(self):
        self.assertEqual((ROOT / self.build.SUMS).read_text(encoding="utf-8"), self.build.sums(self.pages), "SHA256SUMS.txt is out of date: run python build.py")
        for line in (ROOT / self.build.SUMS).read_text(encoding="utf-8").splitlines():
            digest, name = line.split("  ")
            self.assertEqual(digest, hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), name)

    def test_the_real_results_are_not_in_this_repository(self):
        tracked = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
        for name in tracked:
            self.assertNotRegex(name, r"alberta|taiwan|poland|voting_areas", "a real results file or map is inside the repository")


class Instructions(unittest.TestCase):
    """README.md, SECURITY.md and docs/: they must point at things that exist and use the page's own words."""

    DOCS = [ROOT / "README.md", ROOT / "SECURITY.md", *sorted((ROOT / "docs").glob("*.md"))]

    def test_every_link_leads_to_a_file_that_is_here(self):
        for doc in self.DOCS:
            for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", doc.read_text(encoding="utf-8")):
                if re.match(r"https?://", target):
                    continue
                self.assertTrue((doc.parent / target).exists(), f"{doc.name} links to {target}, which is not there")

    def test_every_file_named_in_the_instructions_is_here(self):
        for doc in self.DOCS:
            for name in re.findall(r"`((?:app|docs|examples|tests|tools|vendor|study)/[\w./-]+|[\w-]+\.(?:html|py|md|txt|json))`", doc.read_text(encoding="utf-8")):
                if name.startswith("docs/pictures/") or (ROOT / name).exists():
                    continue
                self.fail(f"{doc.name} names {name}, which is not in the repository")

    # Names a document may show in bold before the page has them: {"QUICK_START.md": {"A name"}}. Empty, because the one page
    # shows every name the instructions use. A name is let through only in the document listed, and only while app/words.js
    # holds no string that is exactly that name.
    NOT_ON_THE_PAGE_YET = {}

    def test_button_and_screen_names_are_the_ones_the_page_shows(self):
        # in the instructions a name in bold is something to look for on screen, so it has to be there, letter for letter
        words = (ROOT / "app" / "words.js").read_text(encoding="utf-8")
        for doc in self.DOCS:
            if doc.name in ("README.md", "QUICK_START.md", "FILES.md", "PREPARING_YOUR_MAP.md"):
                for name in re.findall(r"\*\*([^*]+)\*\*", doc.read_text(encoding="utf-8")):
                    if doc.name == "README.md" and name in "SNIFFTEST":
                        continue          # the letters of the name, spelled out
                    if name in self.NOT_ON_THE_PAGE_YET.get(doc.name, ()) and f'"{name}"' not in words:
                        continue
                    self.assertIn(name, words, f"{doc.name} shows **{name}** as something on screen, and the page has no such words")
                    if " " not in name:
                        # one word is easily inside some longer string by accident ("Next" is in "Next question"),
                        # so a one-word name has to be a whole string of the page's
                        self.assertIn(f'"{name}"', words, f"{doc.name} shows **{name}** as something on screen, and the page has those letters only inside other words")

    def test_the_security_rule_printed_for_it_is_the_rule_in_the_pages(self):
        import build
        text = (ROOT / "docs" / "FOR_IT.md").read_text(encoding="utf-8")
        printed = [line.split(" ", 1) for line in re.search(r"<!-- the rule -->\n```text\n(.*?)```", text, flags=re.S).group(1).strip().split("\n")]
        for flavour, name in build.FILES.items():
            rule = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', (ROOT / name).read_text(encoding="utf-8")).group(1)
            real = [p.strip().split(" ", 1) for p in rule.split(";")]
            self.assertEqual([k for k, _ in printed], [k for k, _ in real], name)
            for (key, said), (_, value) in zip(printed, real):
                if key in ("script-src", "style-src"):
                    self.assertRegex(value, r"^'sha256-[A-Za-z0-9+/=]+'( 'sha256-[A-Za-z0-9+/=]+')*$", f"{name}: {key}")
                else:
                    self.assertEqual(said, value, f"{name}: {key}")

    def test_the_limits_in_the_instructions_are_the_ones_in_the_code(self):
        limits = (ROOT / "docs" / "LIMITS.md").read_text(encoding="utf-8")
        checks = (ROOT / "app" / "checks.js").read_text(encoding="utf-8") + (ROOT / "app" / "engine.js").read_text(encoding="utf-8")
        for name, said in (("FAR", r"(\d+) or more standard deviations"), ("MIN_Q", r"at least (\d+) questions"), ("MIN_POLLS", r"at least (\d+) polls")):
            real = re.search(rf"\b{name} *[=:] *(\d+)", checks).group(1)
            self.assertEqual(re.search(said, limits, flags=re.I).group(1), real, f"docs/LIMITS.md and the code do not agree on {name}")
        events = str(json.loads((ROOT / "app" / "reference.json").read_text())["events"])
        self.assertIn(f"{events} published votes", limits)
        version = json.loads((ROOT / "app" / "version.json").read_text())["version"]
        self.assertIn(version, limits)

    def test_the_made_up_map_fits_the_made_up_vote(self):
        areas = [f["properties"]["POLL"] for f in json.loads((ROOT / "examples" / "example_map.geojson").read_text(encoding="utf-8"))["features"]]
        polls = {r["poll"] for r in table(EXAMPLE)}
        self.assertEqual(len(areas), len(set(areas)), "two areas carry the same poll number")
        self.assertTrue(set(areas) <= polls, "an area names a poll that is not in the made-up vote")
        self.assertEqual(len(polls) - len(areas), 10, "ten polls are meant to have no area")
        self.assertTrue({r["poll"] for r in table(PLANTED)} <= set(areas), "a poll with a planted mistake is not on the made-up map")


class PageCode(unittest.TestCase):
    """The page's own reader and check, run by Node; then the page itself, in real browsers."""

    def test_reader_checks_and_words(self):
        if not shutil.which("node"):
            self.skipTest("Node is not installed")
        files = sorted(str(p) for p in (ROOT / "tests" / "node").glob("*.test.js"))
        run = subprocess.run(["node", "--test", "--test-reporter=tap", *files], cwd=ROOT, capture_output=True, text=True)
        failed = [line for line in run.stdout.split("\n") if line.startswith("not ok")]
        self.assertEqual(run.returncode, 0, "\n".join(failed) or run.stdout[-3000:] + run.stderr[-2000:])

    def test_the_page_in_real_browsers(self):
        if os.environ.get("SNIFFTEST_SKIP_BROWSERS"):
            self.skipTest("left out by SNIFFTEST_SKIP_BROWSERS")
        if not shutil.which("node") or not (ROOT / "node_modules" / "playwright").exists():
            self.skipTest("Playwright is not installed (npm install; npx playwright install)")
        run = subprocess.run(["node", "tests/browser.mjs"], cwd=ROOT, capture_output=True, text=True)
        tail = run.stdout.strip().split("\n")
        if tail[-1].startswith("0 passed, 0 failed"):
            self.skipTest("no browser engine is installed for Playwright")
        self.assertEqual(run.returncode, 0, "\n".join(line for line in tail if not line.startswith("ok")))


if __name__ == "__main__":
    unittest.main()
