"""Tests for venue.py, without network. Run: python -m unittest discover -s skills/cite-claims/tests"""
import io
import sys
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import venue  # noqa: E402


def work(source=None, versions=("publishedVersion",), retracted=False):
    return {"display_name": "A title", "is_retracted": retracted,
            "primary_location": {"source": source},
            "locations": [{"version": v} for v in versions]}


TOIS = {"display_name": "ACM Transactions on Information Systems", "type": "journal",
        "host_organization_name": "ACM", "is_core": True, "is_in_doaj": False,
        "listed_in": ["ccf-a", "jufo-3", "russia-white-list-1"]}


class Assess(unittest.TestCase):
    def test_strong_venue_has_no_flags(self):
        row = venue.assess("10.1145/1", work(TOIS))
        self.assertEqual(row["flags"], [])
        self.assertEqual(row["lists"], ["ccf-a", "jufo-3"])  # national lists hidden

    def test_unlisted_venue(self):
        src = {"display_name": "J. of Everything", "type": "journal", "is_core": False, "listed_in": []}
        self.assertIn("venue in no ranking or core list: check venue", venue.assess("x", work(src))["flags"])

    def test_hijacked_and_retracted(self):
        src = dict(TOIS, is_suspected_hijacked=True)
        flags = venue.assess("x", work(src, retracted=True))["flags"]
        self.assertEqual(flags[:2], ["RETRACTED", "SUSPECTED HIJACKED JOURNAL"])

    def test_preprint_only(self):
        src = {"display_name": "arXiv", "type": "repository"}
        flags = venue.assess("x", work(src, versions=("submittedVersion",)))["flags"]
        self.assertEqual(len(flags), 2)
        self.assertTrue(flags[1].startswith("no published version known"))

    def test_not_found(self):
        self.assertEqual(venue.assess("x", None)["flags"], ["not in OpenAlex: check DOI"])


class Check(unittest.TestCase):
    def test_doi_cleaned_and_errors_reported(self):
        seen = []

        def fetch(doi):
            seen.append(doi)
            if doi == "10.1/missing":
                raise urllib.error.HTTPError("u", 404, "nf", {}, io.BytesIO())
            if doi == "10.1/busy":
                raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO())
            return work(TOIS)

        rows = venue.check(["https://doi.org/10.1/ABC", "10.1/missing", "10.1/busy"], fetch=fetch, pause=0)
        self.assertEqual(seen, ["10.1/abc", "10.1/missing", "10.1/busy"])
        self.assertEqual(rows[0]["flags"], [])
        self.assertEqual(rows[1]["flags"], ["not in OpenAlex: check DOI"])
        self.assertIn("HTTP 429", rows[2]["flags"][0])

    def test_markdown(self):
        table = venue.to_markdown([venue.assess("10.1145/1", work(TOIS))])
        self.assertIn("| 10.1145/1 | ACM Transactions on Information Systems | ACM | yes | ccf-a, jufo-3 |", table)


if __name__ == "__main__":
    unittest.main()
