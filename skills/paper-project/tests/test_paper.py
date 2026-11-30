"""Tests for paper.py. Run: python -m unittest discover -s skills/paper-project/tests"""
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import paper  # noqa: E402


def fake_bbt(known, duplicates=(), groups=None):
    """A stand-in for Better BibTeX's item.pandoc_filter.

    `known` are the keys in My Library; `groups` maps a library name to its keys."""
    groups = groups or {}

    def post(url, body):
        keys = body["params"]["citekeys"]
        library = body["params"].get("libraryID")
        if library is not None:
            if library not in groups:
                return {"error": {"code": -32603, "message": "could not find library %s" % library}}
            known_here = groups[library]
        else:
            known_here = known
        items = {k: {"id": k} for k in keys if k in known_here}
        errors = {k: 0 for k in keys if k not in known_here and k not in duplicates}
        errors.update({k: 2 for k in keys if k in duplicates})
        return {"result": {"items": items, "errors": errors}}
    return post


class DraftMarkers(unittest.TestCase):
    def test_fenced_div_attribute(self):
        self.assertEqual(paper.find_ai_drafts("Text\n\n::: {.ai-draft}\nx\n:::\n"), [3])

    def test_fenced_div_shorthand_and_longer_fence(self):
        self.assertEqual(paper.find_ai_drafts(":::: ai-draft\nx\n::::\n"), [1])

    def test_inline_span(self):
        self.assertEqual(paper.find_ai_drafts("Ein [Satz]{.ai-draft} hier."), [1])

    def test_other_divs_ignored(self):
        self.assertEqual(paper.find_ai_drafts("::: {.note}\nx\n:::\n::: ai-drafting\n:::\n"), [])

    def test_mark_drafts_adds_notice(self):
        out = paper.mark_drafts("::: {.ai-draft}\nText\n:::\n")
        self.assertIn(paper.DRAFT_NOTICE, out)


class Citekeys(unittest.TestCase):
    def test_keys_in_order_without_duplicates(self):
        text = "A [@b2020; @a2019, S. 3]. @b2020 [S. 4] sagt. [-@c2021]"
        self.assertEqual(paper.find_citekeys(text), ["b2020", "a2019", "c2021"])

    def test_email_is_not_a_key(self):
        self.assertEqual(paper.find_citekeys("Mail an name@host."), [])

    def test_trailing_punctuation_not_in_key(self):
        self.assertEqual(paper.find_citekeys("laut @smith2020."), ["smith2020"])


class Locators(unittest.TestCase):
    def test_page(self):
        self.assertEqual(paper.normalize_locators("[@k, S. 552]"), "[@k, p. 552]")

    def test_prefix_and_multiple_cites(self):
        self.assertEqual(paper.normalize_locators("[vgl. @a, S. 1; @b, Kap. 2]"),
                         "[vgl. @a, p. 1; @b, chap. 2]")

    def test_longer_label_wins(self):
        self.assertEqual(paper.normalize_locators("[@k, Abschn. 3]"), "[@k, sec. 3]")
        self.assertEqual(paper.normalize_locators("[@k, Abs. 3]"), "[@k, para. 3]")

    def test_author_in_text(self):
        self.assertEqual(paper.normalize_locators("@k [S. 12] zeigt"), "@k [p. 12] zeigt")

    def test_free_text_suffix_untouched(self):
        self.assertEqual(paper.normalize_locators("[@k, Hervorhebung im Original]"),
                         "[@k, Hervorhebung im Original]")

    def test_word_starting_like_label_untouched(self):
        self.assertEqual(paper.normalize_locators("[@k, Seitenzahl fehlt]"), "[@k, Seitenzahl fehlt]")

    def test_prose_untouched(self):
        text = "S. 5 der Studie [ohne Zitat] bleibt."
        self.assertEqual(paper.normalize_locators(text), text)

    def test_problems(self):
        probs = paper.locator_problems("[@a, 12]\n[@b, p. 12 f.]\n[@c, p. 12]")
        self.assertEqual([p[0] for p in probs], [1, 2])


class Check(unittest.TestCase):
    def test_clean_text(self):
        errors, warnings = paper.run_check("Text [@a, S. 3].", post=fake_bbt({"a"}))
        self.assertEqual((errors, warnings), ([], []))

    def test_unknown_and_duplicate_keys(self):
        errors, _ = paper.run_check("[@a; @x; @d]", post=fake_bbt({"a"}, duplicates={"d"}))
        self.assertIn("@x: not in Zotero", errors)
        self.assertIn("@d: citation key used by several items", errors)

    def test_draft_is_error(self):
        errors, _ = paper.run_check("::: {.ai-draft}\nx\n:::\n", post=fake_bbt(set()))
        self.assertTrue(any("AI draft" in e for e in errors))

    def test_offline_skips_lookup(self):
        def fail(url, body):
            raise AssertionError("should not call Zotero")
        errors, warnings = paper.run_check("[@a]", offline=True, post=fail)
        self.assertEqual(errors, [])
        self.assertIn("offline", warnings[0])

    def test_group_library(self):
        bbt = fake_bbt({"mine"}, groups={"Team": {"shared"}})
        errors, _ = paper.run_check("[@shared]", post=bbt, library="Team")
        self.assertEqual(errors, [])

    def test_key_only_in_personal_library_gets_hint(self):
        bbt = fake_bbt({"mine"}, groups={"Team": {"shared"}})
        errors, _ = paper.run_check("[@shared; @mine; @nowhere]", post=bbt, library="Team")
        self.assertEqual(errors, [
            "@mine: not in library 'Team': it is in My Library, copy it to the group",
            "@nowhere: not in library 'Team'",
        ])

    def test_unknown_library_name(self):
        errors, _ = paper.run_check("[@a]", post=fake_bbt({"a"}, groups={"Team": set()}), library="Taem")
        self.assertEqual(len(errors), 1)
        self.assertIn("could not find library Taem", errors[0])
        self.assertIn("[zotero] library", errors[0])

    def test_zotero_down(self):
        def down(url, body):
            raise OSError("connection refused")
        errors, _ = paper.run_check("[@a]", post=down)
        self.assertIn("not reachable", errors[0])


class Init(unittest.TestCase):
    def test_init_writes_and_keeps(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(paper.cmd_init(d), ["wrote paper.toml", "wrote CLAUDE.md"])
            (Path(d) / "paper.toml").write_text("# mine\n", encoding="utf-8")
            self.assertEqual(paper.cmd_init(d), ["kept existing paper.toml", "CLAUDE.md block up to date"])
            self.assertEqual((Path(d) / "paper.toml").read_text(encoding="utf-8"), "# mine\n")

    def test_block_appended_once_and_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            md = Path(d) / "CLAUDE.md"
            md.write_text("# Projekt\n\nEigene Regeln.\n", encoding="utf-8")
            self.assertEqual(paper.write_claude_block(md), "appended block to CLAUDE.md")
            text = md.read_text(encoding="utf-8")
            md.write_text(text.replace("Their words", "OLD"), encoding="utf-8")
            self.assertEqual(paper.write_claude_block(md), "updated CLAUDE.md block")
            text = md.read_text(encoding="utf-8")
            self.assertEqual(text.count(paper.BLOCK_START), 1)
            self.assertTrue(text.startswith("# Projekt\n\nEigene Regeln.\n"))

    def test_template_parses(self):
        import tomllib
        cfg = tomllib.loads(paper.TEMPLATE_TOML.read_text(encoding="utf-8"))
        self.assertEqual(cfg["paper"]["csl_style"], "apa")
        self.assertIn("cutoff", cfg["sources"])
        self.assertIn("prefer_from", cfg["sources"])
        self.assertEqual(cfg["zotero"]["group_id"], 0)


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "paper.toml").write_text(
            '[paper]\nlang = "de-DE"\ncsl_style = "apa"\n[tools]\npandoc = "pandoc-test"\n', encoding="utf-8")
        self.calls = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_fake(self, cmd, **kw):
        self.calls.append(cmd)
        Path(cmd[cmd.index("-o") + 1]).write_bytes(b"docx")
        return subprocess.CompletedProcess(cmd, 0, "zotero-live-citations 5904ae6\n", "")

    def write(self, text):
        md = self.dir / "kapitel1.md"
        md.write_text(text, encoding="utf-8")
        return md

    def test_build_normalizes_and_calls_pandoc(self):
        md = self.write("Text [@a, S. 552].")
        code, errors, warnings, out = paper.cmd_build(md, run=self.run_fake, post=fake_bbt({"a"}))
        self.assertEqual((code, errors, warnings), (0, [], []))
        self.assertEqual(out, self.dir / "build" / "kapitel1.docx")
        cmd = self.calls[0]
        self.assertEqual(cmd[0], "pandoc-test")
        self.assertIn("--lua-filter=%s" % paper.FILTER, cmd)
        self.assertIn("zotero_csl_style=apa", cmd)
        self.assertIn("lang=de-DE", cmd)
        self.assertIn("p. 552", (self.dir / "build" / "kapitel1.normalized.md").read_text(encoding="utf-8"))

    def test_build_uses_group_library(self):
        with open(self.dir / "paper.toml", "a", encoding="utf-8") as f:
            f.write('[zotero]\nlibrary = "Team"\ngroup_id = 42\n')
        md = self.write("Text [@shared].")
        code, errors, _, _ = paper.cmd_build(md, run=self.run_fake, post=fake_bbt(set(), groups={"Team": {"shared"}}))
        self.assertEqual((code, errors), (0, []))
        self.assertIn("zotero_library=Team", self.calls[0])

    def test_build_refuses_draft(self):
        md = self.write("::: {.ai-draft}\nText [@a].\n:::\n")
        code, errors, _, out = paper.cmd_build(md, run=self.run_fake, post=fake_bbt({"a"}))
        self.assertEqual((code, out, self.calls), (1, None, []))
        self.assertIn("AI draft", errors[0])

    def test_draft_build_is_marked(self):
        md = self.write("::: {.ai-draft}\nText [@a].\n:::\n")
        code, _, _, out = paper.cmd_build(md, draft=True, run=self.run_fake, post=fake_bbt({"a"}))
        self.assertEqual((code, out.name), (0, "kapitel1.DRAFT.docx"))
        source = (self.dir / "build" / "kapitel1.normalized.md").read_text(encoding="utf-8")
        self.assertIn(paper.DRAFT_NOTICE, source)

    def test_build_refuses_unknown_key(self):
        md = self.write("Text [@x].")
        code, errors, _, _ = paper.cmd_build(md, run=self.run_fake, post=fake_bbt(set()))
        self.assertEqual(code, 1)
        self.assertIn("@x: not in Zotero", errors)


class Vendor(unittest.TestCase):
    def test_filter_matches_notice(self):
        notice = (SKILL / "vendor" / "NOTICE.md").read_text(encoding="utf-8")
        expected = re.search(r"SHA-256 \| `([0-9a-f]{64})`", notice).group(1)
        actual = hashlib.sha256(paper.FILTER.read_bytes()).hexdigest()
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
