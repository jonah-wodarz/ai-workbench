# Changelog

Changes to the skills in this repository. Versions follow [SemVer](https://semver.org/); while the version is 0.x, any release may change behaviour. doc-kit and the creative-design bundle keep their own changelogs.

## Unreleased — research skills
Skills for writing graded papers with Zotero, built for the `research` preset in claude-kit.

- **Added**
  - `skills/paper-project/` — user-invoked. `scripts/paper.py`:
    - `init` writes `paper.toml` and a rules block in `CLAUDE.md` (Claude's role, `.ai-draft` marker for any drafted prose).
    - `check` errors on draft markers and citation keys unknown to Better BibTeX; warns on unlabelled page numbers and `f.`/`ff.`.
    - `build` translates German locators (`S.` → `p.`, …) and runs Pandoc with Better BibTeX's `zotero.lua` filter, giving a `.docx` with live Zotero Word fields. Refuses while a draft marker is left; `--draft` builds a marked `*.DRAFT.docx`.
    - `vendor/zotero.lua` at revision `5904ae6`, SHA-256 pinned in `vendor/NOTICE.md` and checked by a test; `.gitattributes` keeps it byte-identical.
    - `tests/test_paper.py` — 29 tests.
  - `skills/cite-claims/` — user-invoked. Claims from an outline → `paper-search` → `scripts/screen.py` (tier hint from DOI prefix, cutoff and year-only date flags, dedupe) → user picks → `zotero-cli add` into the paper's collection → `[@key]` with a `verify` note. `verify` checks citations against the full text in Zotero.
    - `references/tiers.md` — tiers, venue checks, date pitfalls.
    - `tests/test_screen.py` — 10 tests.
- **Changed**
  - `README.md` — both skills in *Skills* and *Checks*; credit for `zotero.lua`.
- **Group libraries and soft date preference** (follow-up on `research-skills`)
  - `paper.toml`: new `[zotero]` section (`library`, `group_id`, `collection`; replaces `[sources] zotero_collection`) and `[sources] prefer_from`.
  - `paper-project`: `check` resolves keys in the configured library and hints when an item is only in My Library; unknown library names are reported; `build` passes `-M zotero_library=<name>` to the filter. 4 new tests (33 total).
  - `cite-claims`: every `zotero-cli` call uses `ZOTERO_LIBRARY_TYPE`/`ZOTERO_LIBRARY_ID` per command when a group is set (never `library switch`); `screen.py --prefer-from` flags older sources and ranks them lower within their tier, never drops them. 3 new tests (13 total).
- **Workflow playbook**
  - `playbooks/write-a-paper-with-zotero.md`: setup, the 8 steps from outline to Word, markers and comments, team papers, gotchas. Status `draft` after 1 run.
  - `playbooks/runs/write-a-paper-with-zotero.md`: run 1, the stress test.
  - Linked from `README.md` and the playbook index.
- **Fixes from the first stress test** (an 800-word draft of a seminar introduction, run end to end)
  - `paper-project` build:
    - Author-in-text citations (`@key [S. 3]`) were left as plain text. The filter now gets `-M zotero_author_in_text=true`.
    - En-dash page ranges lost their end page (`17–18` → `17`). Ranges are now written with a hyphen.
    - Status comments between a citation and the period left `(…) .`. HTML comments are now removed before Pandoc runs.
    - New: the `.docx` is inspected after the build. Citations left as plain text are errors; lost locators and spaces before punctuation are warnings. This would have caught all three defects above.
    - `--draft` lists every marker it overrode.
    - The draft notice can be set in `[paper] draft_notice`.
    - The intermediate `normalized.md` goes to a temp folder (`--keep` keeps it).
  - `paper-project` check:
    - Gap markers (`[SOURCE MISSING: …]`, `[OPEN: …]`, any upper-case label in the paper's language) are errors.
    - `verify:`, `partly:` and `unread` comments are warnings.
    - Keys inside HTML comments are ignored.
    - An `OK` line says how many keys were looked up, so a pass can be told apart from a skipped lookup.
  - `paper-project` rules block:
    - Open decisions get an `[OPEN: …]` marker and no text written around them.
    - New drafting rules: keep the outline's weighting; use several explained examples; prefer terms in the paper's language over English abbreviations; take figures only from the source file; keep status comments.
  - `paper.py` and `screen.py` force UTF-8 output: `python -I` ignores `PYTHONUTF8`, and a cp1252 console crashed on names.
  - `cite-claims`:
    - New `scripts/venue.py`: an OpenAlex lookup by DOI (venue, core and ranking lists, retracted, suspected hijacked, known versions). It replaces dblp, which now blocks scripted requests.
    - `screen.py` knows Oxford UP, Cambridge UP, Chicago, AEA, now, De Gruyter, and NBER (as preprint).
    - Find workflow changes:
      - At most 3 searches at a time.
      - Read the source itself before proposing: table of contents for books, the document for grey sources, never a snippet.
      - Read each new item back after filing: fix the metadata and set `citationKey` with `edit --field`.
      - Attach files the user saves in the browser instead of using the Connector, which duplicates items.
    - Verify workflow, now in `references/verify.md`:
      - Checks all citations not yet `verified:`.
      - Confirms that the file is the item and is the published version (otherwise a section locator instead of a page).
      - Uses printed page numbers, copies figures from the file, and flags secondary data.
    - `tiers.md`: OpenAlex venue check, secondary data, a table of versions and page numbers.
    - `verify.md`: printed page numbers missing from the text layer are read from a rendered page (`read --format image`, needs PyMuPDF) before asking the user.
  - Tests: `test_paper.py` 53 (was 33); `test_screen.py` 15 (was 13); new `test_venue.py` 7.
