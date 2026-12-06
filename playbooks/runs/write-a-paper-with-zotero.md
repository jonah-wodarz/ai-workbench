---
title: Write a paper with Zotero citations — run log
type: runlog
updated: 2026-12-06
---
# Write a paper with Zotero citations — run log
Playbook: [`../write-a-paper-with-zotero.md`](../write-a-paper-with-zotero.md). One entry per run, newest at the bottom.

### Run 1 — 2026-12-06 — stress test on a seminar introduction
German seminar paper, APA, chapter 1 outline of 17 claims, My Library. Claude picked the sources and wrote an ~800-word draft on purpose, to find the limits. The draft was test material only.

| # | Tried | Result | Why / lesson |
|---|---|---|---|
| 1 | 15 `paper-search` runs in parallel | Crossref answered 9 with HTTP 429; results thinned out silently | At most 3 at a time |
| 2 | Venue check with `paper-search -s dblp` | 0 hits for every title, also ACM journals | dblp blocks scripted requests; `venue.py` (OpenAlex) replaces it |
| 3 | `add url` and `add isbn` for reports and books | URL or shorthand as title, keys built from URLs | Read every item back after filing; set `citationKey` with `edit --field` |
| 4 | Filing from search snippets and press coverage | Two figures wrong, one claim stretched | Read the source itself before proposing |
| 5 | Zotero Connector to add PDFs to existing items | 8 duplicate items | Save in the browser, attach with `zotero-cli attach` |
| 6 | Draft from an outline with open decisions | Claude invented the region; reworking it cost 4 sources and 3 sections | `[OPEN: …]` marker, dependent text left out |
| 7 | `verify` on the draft | 24 citations checked: 18 support, 5 partly, 1 not | Partly and not-supported claims were reworded; verify checks all unverified citations now |
| 8 | Page locators from open-access PDFs | 4 preprints, 1 accepted manuscript, 1 early publisher layout | Check the version; section locator unless it is the published version |
| 9 | Book locators from PDF page numbers | Offsets of 11 and 27 pages | Printed page; render the page when the text layer lacks it |
| 10 | `build --draft` and inspection of the `.docx` | 30 of 32 citations right; author-in-text left as text, a range cut, 32 spaces before periods | Fixed in the build; the build now inspects its own `.docx` |
| 11 | `check` with 2 gap markers left | Passed | Gap markers are errors now |
| 12 | Word: Zotero → Refresh | Citations rendered in APA, German | The Word end works |

**Outcome:** done. The workflow holds end to end; all build and check defects are fixed in both skills (see `CHANGELOG.md`). A style check for sentence length and course rules is still missing.
