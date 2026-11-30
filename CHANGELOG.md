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
