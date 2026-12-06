"""Tests for screen.py. Run: python -m unittest discover -s skills/cite-claims/tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import screen  # noqa: E402

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "screen.py"


def paper(title, doi="", date_="2024-05-03T00:00:00", source="openalex", authors="Ann Lee; Bo Kim", cites=0, url=""):
    return {"title": title, "doi": doi, "published_date": date_, "source": source,
            "authors": authors, "citations": cites, "url": url}


class Tier(unittest.TestCase):
    def test_known_publisher(self):
        self.assertEqual(screen.tier_of(paper("a", doi="10.1145/123")), ("ACM", "publisher"))

    def test_arxiv_by_source_and_by_doi(self):
        self.assertEqual(screen.tier_of(paper("a", source="arxiv"))[1], "preprint")
        self.assertEqual(screen.tier_of(paper("a", doi="10.48550/arXiv.1"))[1], "preprint")

    def test_unknown_and_check(self):
        self.assertEqual(screen.tier_of(paper("a", doi="10.63345/jqst.v2i1.187"))[1], "unknown")
        self.assertEqual(screen.tier_of(paper("a", doi="10.3390/x"))[1], "check")

    def test_oxford_up(self):
        self.assertEqual(screen.tier_of(paper("a", doi="10.1093/qje/qjae044")), ("Oxford UP", "publisher"))


class Dates(unittest.TestCase):
    def test_exact_and_year_only(self):
        self.assertEqual(screen.parse_date("2025-06-01T00:00:00"), (date(2025, 6, 1), False))
        self.assertEqual(screen.parse_date("2024-01-01T00:00:00"), (date(2024, 1, 1), True))
        self.assertEqual(screen.parse_date("2023"), (date(2023, 1, 1), True))
        self.assertEqual(screen.parse_date(""), (None, True))

    def test_cutoff_flags(self):
        cutoff = date(2025, 10, 31)
        rows = screen.screen([
            paper("after", doi="10.1145/1", date_="2025-11-20"),
            paper("before", doi="10.1145/2", date_="2025-03-01"),
            paper("same year, year only", doi="10.1145/3", date_="2025-01-01"),
            paper("next year, year only", doi="10.1145/4", date_="2026-01-01"),
        ], cutoff)
        flags = {r["title"]: r["flags"] for r in rows}
        self.assertIn("AFTER CUTOFF", flags["after"])
        self.assertEqual(flags["before"], [])
        self.assertIn("date year-only: check against cutoff", flags["same year, year only"])
        self.assertIn("AFTER CUTOFF", flags["next year, year only"])


class PreferFrom(unittest.TestCase):
    def test_flagged_not_dropped(self):
        rows = screen.screen([paper("old", doi="10.1145/1", date_="2020-05-22")], prefer_from=date(2023, 1, 1))
        self.assertEqual(len(rows), 1)
        self.assertIn("older than preferred: keep if foundational", rows[0]["flags"])

    def test_year_only_same_year_not_older(self):
        rows = screen.screen([paper("y", doi="10.1145/1", date_="2023-01-01")], prefer_from=date(2023, 6, 1))
        self.assertEqual(rows[0]["flags"], [])

    def test_ranked_lower_within_tier_only(self):
        rows = screen.screen([
            paper("old acm", doi="10.1145/1", date_="2020-05-22", cites=5000),
            paper("new acm", doi="10.1145/2", date_="2024-03-03", cites=3),
            paper("new unknown", doi="10.99999/3", date_="2024-03-03", cites=900),
        ], prefer_from=date(2023, 1, 1))
        self.assertEqual([r["title"] for r in rows], ["new acm", "old acm", "new unknown"])


class Screen(unittest.TestCase):
    def test_dedupe_by_doi_and_title(self):
        rows = screen.screen([
            paper("RAG for Shops", doi="10.1145/1"), paper("RAG for shops!", doi=""),
            paper("Other", doi="10.1145/1"), paper("Third", doi="10.1109/9"),
        ])
        self.assertEqual([r["title"] for r in rows], ["RAG for Shops", "Third"])

    def test_order_publisher_before_unknown_before_preprint_and_cutoff_last(self):
        rows = screen.screen([
            paper("pre", source="arxiv", cites=500),
            paper("unk", doi="10.99999/x", cites=50),
            paper("acm", doi="10.1145/1", cites=1),
            paper("late", doi="10.1145/2", date_="2026-02-02", cites=900),
        ], date(2025, 12, 31))
        self.assertEqual([r["title"] for r in rows], ["acm", "unk", "pre", "late"])

    def test_authors(self):
        self.assertEqual(screen.first_author("Ann Lee"), "Lee")
        self.assertEqual(screen.first_author("Ann Lee; Bo Kim"), "Lee & Kim")
        self.assertEqual(screen.first_author("Ann Lee; Bo Kim; Cy Wu"), "Lee et al.")

    def test_markdown_escapes_pipes(self):
        table = screen.to_markdown(screen.screen([paper("A | B", doi="10.1145/1")]))
        self.assertIn("A / B", table)

    def test_main_reads_paper_search_output(self):
        data = {"query": "q", "papers": [paper("x", doi="10.1145/1")]}
        for encoding in ("utf-8", "utf-8-sig"):  # utf-8-sig: file saved by PowerShell 5.1
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding=encoding) as f:
                json.dump(data, f)
            try:
                rows = screen.screen(screen.load([f.name]))
                self.assertEqual(rows[0]["publisher"], "ACM")
            finally:
                Path(f.name).unlink()

    def test_non_ascii_output_under_isolated_mode(self):
        """python -I ignores PYTHONUTF8; output must not crash on a cp1252 console."""
        data = {"papers": [paper("Społeczne ‐ AI 😀", doi="10.1145/1")]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(data, f)
        try:
            env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
            proc = subprocess.run([sys.executable, "-I", str(SCRIPT), f.name], capture_output=True, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            self.assertIn("Społeczne", proc.stdout.decode("utf-8"))
        finally:
            Path(f.name).unlink()


if __name__ == "__main__":
    unittest.main()
