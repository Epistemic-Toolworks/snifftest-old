"""The documents, for people and for programs:  python -m unittest tests.test_docs_index

Every document starts with front matter (title, audience, summary, order) and then says who it is for. docs/index.json
lists every document with the same words, plus the questions it answers. llms.txt points at the documents and the data
files. These tests fail when the index names a file that is not here, when a document lacks front matter, when a document
is not in the index, or when a link points at a heading that does not exist.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = json.loads((ROOT / "docs" / "index.json").read_text(encoding="utf-8"))
FIELDS = ("title", "audience", "summary", "order")
NOT_SAID = r"\b(fraud\w*|suspicious\w*|irregular\w*|anomal\w+|flagged|exchanged|sigma|z-scores?|typical miss)\b"


def documents_here():
    """Every Markdown document a reader is meant to find: the two at the top, and those in docs/, study/ and vendor/."""
    found = [ROOT / "README.md", ROOT / "SECURITY.md"]
    for folder in ("docs", "study", "vendor"):
        found += sorted((ROOT / folder).glob("*.md"))
    return [p.relative_to(ROOT).as_posix() for p in found if p.exists()]


def front_matter(text):
    """-> ({key: value}, the rest of the document); ({}, text) where there is none."""
    m = re.match(r"---\n(.*?)\n---\n", text, flags=re.S)
    if not m:
        return {}, text
    out = {}
    for line in m.group(1).split("\n"):
        key, _, value = line.partition(":")
        value = value.strip()
        if len(value) > 1 and value[0] == value[-1] == '"':
            value = value[1:-1]
        out[key.strip()] = value
    return out, text[m.end():]


def anchors(text):
    """The address of each heading, worked out the way GitHub does it."""
    out = set()
    for h in re.findall(r"^#{1,6} +(.+?) *$", re.sub(r"```.*?```", "", text, flags=re.S), flags=re.M):
        out.add(re.sub(r"[^\w\- ]", "", re.sub(r"[`*]", "", h).lower()).replace(" ", "-"))
    return out


class DocumentsIndex(unittest.TestCase):
    def test_every_file_the_index_names_is_here(self):
        for group in ("documents", "fixed", "data"):
            for entry in INDEX[group]:
                self.assertTrue((ROOT / entry["path"]).is_file(), f"docs/index.json lists {entry['path']}, which is not there")

    def test_every_document_is_in_the_index(self):
        listed = [e["path"] for e in INDEX["documents"]] + [e["path"] for e in INDEX["fixed"]]
        self.assertEqual(len(listed), len(set(listed)), "docs/index.json lists a document twice")
        for path in documents_here():
            self.assertIn(path, listed, f"{path} is not in docs/index.json")

    def test_every_document_has_front_matter_that_matches_the_index(self):
        for entry in INDEX["documents"]:
            meta, _ = front_matter((ROOT / entry["path"]).read_text(encoding="utf-8"))
            self.assertTrue(meta, f"{entry['path']} has no front matter")
            self.assertEqual(list(meta), list(FIELDS), f"{entry['path']}: the front matter must hold title, audience, summary and order, in that order")
            for field in FIELDS:
                self.assertEqual(meta[field], str(entry[field]), f"{entry['path']} and docs/index.json do not agree on its {field}")
            self.assertTrue(entry["answers"] and all(q.endswith("?") for q in entry["answers"]), f"{entry['path']}: the index must list the questions it answers")
        orders = [e["order"] for e in INDEX["documents"]]
        self.assertEqual(sorted(orders), list(range(1, len(orders) + 1)), "the documents are numbered 1, 2, 3 and so on, with none twice")

    def test_a_document_left_as_written_is_listed_and_has_no_front_matter(self):
        for entry in INDEX["fixed"]:
            meta, _ = front_matter((ROOT / entry["path"]).read_text(encoding="utf-8"))
            self.assertFalse(meta, f"{entry['path']} is listed as left as written, but it has front matter")

    def test_every_document_opens_with_its_title_and_who_it_is_for(self):
        for entry in INDEX["documents"]:
            _, body = front_matter((ROOT / entry["path"]).read_text(encoding="utf-8"))
            lines = [line for line in body.split("\n") if line.strip()]
            self.assertTrue(lines[0].startswith("# "), f"{entry['path']} must start with its title")
            said = next(line for line in lines[1:] if not line.startswith("**S**"))          # the README spells the name out first
            self.assertTrue(said.startswith("This document is for "), f"{entry['path']} must say who it is for before anything else")

    def test_every_link_to_a_heading_finds_that_heading(self):
        for entry in INDEX["documents"]:
            doc = ROOT / entry["path"]
            text = doc.read_text(encoding="utf-8")
            for target, anchor in re.findall(r"\]\(([^)#\s]*)#([^)\s]+)\)", text):
                if re.match(r"https?://", target):
                    continue
                there = (doc.parent / target) if target else doc
                self.assertTrue(there.is_file(), f"{entry['path']} links to {target}, which is not there")
                self.assertIn(anchor, anchors(there.read_text(encoding="utf-8")), f"{entry['path']} links to #{anchor} in {there.name}, and no heading there has that address")

    def test_the_documents_keep_to_the_page_s_own_words(self):
        # a mark is "marked" and a swap is "swapped", in everything a user reads; the study's own page keeps its own record
        for entry in INDEX["documents"]:
            if entry["path"].startswith("study/"):
                continue
            text = (ROOT / entry["path"]).read_text(encoding="utf-8")
            found = re.findall(NOT_SAID, text, flags=re.I)
            self.assertFalse(found, f"{entry['path']} uses words the page does not: {sorted(set(found))}")

    def test_llms_txt_points_at_every_document_and_at_files_that_are_here(self):
        text = (ROOT / "llms.txt").read_text(encoding="utf-8")
        lines = text.split("\n")
        self.assertTrue(lines[0].startswith("# "), "llms.txt starts with the name as a heading")
        self.assertTrue(any(line.startswith("> ") for line in lines[1:4]), "llms.txt gives a one-paragraph summary as a quotation, straight after the name")
        links = re.findall(r"^- \[[^\]]+\]\(([^)]+)\): .+$", text, flags=re.M)
        for target in links:
            self.assertTrue((ROOT / target).is_file(), f"llms.txt links to {target}, which is not there")
        for group in ("documents", "fixed", "data"):
            for entry in INDEX[group]:
                self.assertIn(entry["path"], links, f"llms.txt does not point at {entry['path']}")
        self.assertIn("docs/index.json", links)

    def test_the_rates_in_the_documents_are_the_ones_in_kinds_json(self):
        kinds = json.loads((ROOT / "app" / "kinds.json").read_text(encoding="utf-8"))["kinds"]
        limits = (ROOT / "docs" / "LIMITS.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        n = lambda v: f"{v:,}"
        lows, highs = [], []
        for kind in kinds.values():
            for r in kind.get("rates", []):
                seen = f"{n(r['caught'])} of {n(r['planted_where_a_swap_can_be_seen'])}"
                every = f"{n(r['caught_over_every_count'])} of {n(r['planted_over_every_count'])} ({r['caught_in_100_over_every_count']} in 100)"
                # the table for each file is in Limits only; the README gives the two spans, checked below
                self.assertIn(seen, limits, f"docs/LIMITS.md does not give {seen} for {r['file']}")
                self.assertIn(every, limits, f"docs/LIMITS.md does not give {every} for {r['file']}")
                highs.append(r["caught_in_100"])
                self.assertIn(f"| {n(r['marks'])} | {n(r['counts_checked'])} | {r['marks_per_10000']} | {r['marked_polls_per_10000']} |", limits, f"docs/LIMITS.md: the marks on {r['file']} as published")
                lows.append(r["caught_in_100_over_every_count"])
        span = f"{min(lows)} to {max(lows)}"
        self.assertIn(span + " in 100", limits, "docs/LIMITS.md must say how much lower the rates are over every count")
        self.assertIn(span + " planted swaps in 100", readme, "README.md must say how much lower the rates are over every count")
        self.assertIn(f"{min(highs):g} to {max(highs):g} planted swaps in 100", readme, "README.md must give the rates where a swap would stand out clearly")


if __name__ == "__main__":
    unittest.main()
