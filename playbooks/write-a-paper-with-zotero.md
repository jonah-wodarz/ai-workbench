---
title: Write a paper with Zotero citations
type: playbook
status: draft
updated: 2026-12-06
runs: 1
last_run: 2026-12-06
---
# Write a paper with Zotero citations
> From outline to a Word section with live Zotero citations, using [`cite-claims`](../skills/cite-claims/SKILL.md) and [`paper-project`](../skills/paper-project/SKILL.md). Claude finds and checks sources; the user writes the text.

## When to use
- A graded paper, or one section of it, cited from Zotero and delivered as Word, alone or pasted into a shared document.
- Not for LaTeX: the build produces Word fields.

## Prerequisites
One-time setup per computer, about 20 minutes. Versions are the tested ones.

| Piece | Install | Check |
|---|---|---|
| Python 3.11+, Pandoc 3, uv | Package manager, e.g. `winget install JohnMacFarlane.Pandoc` and `astral-sh.uv` | `pandoc --version` |
| Zotero 7+ with Better BibTeX | Better BibTeX `.xpi`: Tools → Plugins → Install Plugin From File. The Word plugin comes with Zotero | Items show a *Citation Key* |
| Zotero local API | Settings → Advanced → *Allow other applications on this computer to communicate with Zotero* | Zotero running |
| `zotero-cli` | `uv tool install "zotero-mcp-server==0.17.4" --with pymupdf`; set `ZOTERO_LOCAL=true`; run `zotero-mcp authorize-local` and choose *Always Allow* | `zotero-cli --json get recent --limit 1` |
| `paper-search` | `uv tool install "git+https://github.com/openags/paper-search-mcp@cab1b5cc276a0cd004a0044003926a6440088049"` | `paper-search search "test" -n 1` |
| The two skills | Copy both folders from `skills/` to `.claude/skills/` in the paper folder, or to `~/.claude/skills/` | `/paper-project` is offered |

On Windows, also set `PYTHONUTF8=1` as a user variable, or author names come out garbled.

## Steps
1. **Set up the paper folder.** Run `/paper-project init` in it. Fill `paper.toml`: language, citation style, `draft_notice` in the paper's language, source dates (`cutoff`, `prefer_from`), the `databases` the method section names, and the Zotero `collection`. Add course rules (citation form, banned constructions) and language rules to `CLAUDE.md`, in a section of their own outside the managed block. Done when `paper.toml` is filled and `CLAUDE.md` holds both.
2. **Write the outline.** Markdown bullets, one claim per bullet. Mark every decision still out (aim, research question, scope) as `[OPEN: …]`. From Word: `pandoc outline.docx -t gfm -o outline.md`. Done when every statement that needs a source is its own bullet.
3. **Find sources.** Run `/cite-claims outline.md <section>`, one section at a time, and confirm the claim list. Claude searches the library first, then the open indexes, and shows up to 3 read candidates per claim with tier and flags. Pick; Claude files each pick, reads its metadata back and appends `[@key] <!-- verify: … -->`. A blocked download: save the PDF in the browser and give Claude the path. Licensed databases (Scopus, Web of Science) are searched by hand, with the search strings Claude offers. Done when each claim has a citation or a `[SOURCE MISSING: …]`.
4. **Verify.** Run `/cite-claims verify outline.md`. Claude reads each unverified citation in the full text: right file, published version, printed page, exact figure. Agree to the locators. Attach the published PDF where Claude reports a preprint, then verify again. Done when no `verify:` comment is left.
5. **Write the text.** Write the prose in a separate file (`chapter1.md`), carrying over citations with locators and their comments. A draft from Claude, on request only, arrives inside `::: {.ai-draft}` and is material, not text: rewrite it in your own words, then delete the marker. Done when no draft marker is left.
6. **Check.** Run `/paper-project check chapter1.md` after every editing round. Done when it reports 0 errors and the `OK … found` line shows that Zotero was asked.
7. **Build.** Run `/paper-project build chapter1.md`. Done when the output ends with `OK docx: every citation is a Zotero field` and shows no `docx:` warning.
8. **Into Word.** Copy the section from `build/chapter1.docx` into the target document. Set Zotero → Document Preferences to the style and language in `paper.toml`, then Zotero → Refresh. Add the bibliography once per document (Zotero → Add/Edit Bibliography). Done when no `<Do Zotero Refresh…>` placeholder is left.

## Markers and comments
| In the text | Means | Cleared by |
|---|---|---|
| `::: {.ai-draft}` | Prose Claude wrote | The user, after rewriting |
| `[SOURCE MISSING: …]` | Claim without a source. Any upper-case label in the paper's language works | Step 3, or dropping the claim |
| `[OPEN: …]` | Decision not taken; the text that depends on it is left out | The user |
| `<!-- verify: abstract -->` | Cited, not yet checked in the full text | Step 4 |
| `<!-- partly: … -->`, `<!-- unread -->` | Only partly supported, or no full text | Rewording the claim, or attaching the file |
| `<!-- verified: S. 12 -->` | Checked; the locator is in the citation | Stays |

`check` fails on the first three and warns on the next two. The build removes all comments.

## Team papers
- Set `library` (the group's name) and `group_id` in `paper.toml`. Picks then land in the group library, and `check` accepts only keys found there, with a hint when an item is only in the personal library (`My Library`).
- Each author builds their own section and pastes it into the shared document. All fields point at group items, so every co-author's Word plugin can refresh them.
- Claude writes to the group only after it is asked to; co-authors see every new item.

## Gotchas
- **Zotero must run** for steps 3 to 8. `check --offline` skips the key lookup.
- **German locators are fine.** Write `S. 12`, `Abs. 3`, `S. 17–18`; the build translates them for the filter. APA has no `f.`/`ff.`: give a range.
- **Author in text** (`@key [S. 3]`): the names are plain text, only the year part is a live field. After changing authors in Zotero, rebuild.
- **Figures come from the file.** In testing, search snippets and summaries got figures wrong.
- **Book pages.** The locator is the printed page, not the PDF page number.
- **Connector duplicates.** The Zotero Connector saves a new item even when one exists. Attach files to existing items through Claude, or merge with `zotero-cli duplicates merge`.
- **Rate limits.** At most 3 searches at a time; Crossref answers more with HTTP 429.

## Verify
- `check` reports 0 errors. `build` without `--draft` reports no errors and no `docx:` warnings.
- In Word after Refresh, citations and bibliography render in the chosen style, e.g. "(Author & Author, 2025, S. 12)".

## See also
- Run log: [`runs/write-a-paper-with-zotero.md`](runs/write-a-paper-with-zotero.md)
- Source tiers and venue checks: [`tiers.md`](../skills/cite-claims/references/tiers.md); verification steps: [`verify.md`](../skills/cite-claims/references/verify.md)
