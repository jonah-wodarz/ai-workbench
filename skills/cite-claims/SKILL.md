---
name: cite-claims
description: Find candidate sources for each claim in a paper outline, let the user pick, file picks in Zotero, and verify citations against full texts.
disable-model-invocation: true
argument-hint: "<outline.md> [section] | verify <file.md>"
---

Source finding for a paper the user writes. The user decides what to cite; this skill finds, screens and checks. It never writes prose for the paper.

Tools: `paper-search` (literature search), `zotero-cli` (library), `scripts/screen.py` and `scripts/venue.py` (this folder). Tiers, venue checks and version pitfalls: [references/tiers.md](references/tiers.md).

Settings come from `paper.toml` next to the outline, if it exists:

| Setting | Use |
|---|---|
| `[sources] cutoff` | `screen.py --cutoff`: hard upper date |
| `[sources] prefer_from` | `screen.py --prefer-from`: soft lower date. Older sources stay in the list, flagged; propose one only when it is foundational and say why |
| `[sources] databases` | Databases the method section names |
| `[zotero] group_id`, `library` | Shared group library. When `group_id` is not 0, run **every** `zotero-cli` call with `ZOTERO_LIBRARY_TYPE=group ZOTERO_LIBRARY_ID=<group_id>` set for that command; never use `zotero-cli library switch` (it persists) |
| `[zotero] collection` | Where picks are filed |

Set `PYTHONUTF8=1` for `zotero-cli` and `paper-search`, or non-ASCII author names come out garbled on Windows.

## Find: `/cite-claims <outline.md> [section]`

1. **List the claims.** Read the outline (or the named section). Pick out every statement that needs a source: facts, figures, definitions, "source"/"evidence" placeholders. Show them as a numbered list with the line number and a one-line search intent. Ask the user to confirm, drop or add claims before searching. Do one section at a time if there are more than ~10.
2. **Check the library first.** `zotero-cli --json search "<terms>" --limit 5` for each claim; a fitting item already in Zotero beats a new one. With a group library, also search My Library (without the group variables): an item found only there must be copied to the group before the user cites it.
3. **Search.** Per claim, 1-2 English queries (translate German terms precisely, see tiers.md). **At most 3 searches at a time**: more trigger HTTP 429 at Crossref and silently shrink the results. After a 429, wait a minute and retry once. Save the output, then screen it:

   ```bash
   paper-search search "<query>" -n 5 -s fast > results-<n>.json
   python <skill-dir>/scripts/screen.py results-<n>.json [--cutoff YYYY-MM-DD] [--prefer-from YYYY-MM-DD]
   ```

   Do not use `-s dblp`: dblp blocks scripted requests, and `paper-search` reports that as "0 hits". Figures and company facts (market size, adoption rates, company examples) are rarely in these indexes: search the web for the primary publisher (annual report, statistics office, industry association) and treat them as tier 3. Never use Sci-Hub.
4. **Check venues.** For every candidate with a DOI: `python <skill-dir>/scripts/venue.py <doi> [<doi> ...]` (OpenAlex: venue, core and ranking lists, retractions, suspected hijacked journals, known versions). Run the remaining checks in tiers.md by hand.
5. **Read before proposing.** Propose only what you have read yourself, in the source itself:
   - Papers: the abstract (`paper-search` output, or `zotero-cli get fulltext` for library items).
   - Books: table of contents (`zotero-cli outline <key>`) or the publisher's description. "Checked" says `table of contents`.
   - Grey sources (reports, press releases, statistics): the document itself. A search snippet, a summary or press coverage of it is not enough: these got figures and claims wrong.
   - A source you cannot open (timeout, HTTP 403): do not propose it. List it under "could not read" so the user can open it in the browser.

   Propose at most 3 per claim:

   | Claim | # | Candidate (Author, Year, Venue) | Tier | Why it fits (quote the sentence) | Checked | Flags |

   - "Checked" says what you read: `abstract`, `table of contents`, `full text p. X`. Never imply more.
   - Carry over every flag from `screen.py` and `venue.py`.
   - If `paper.toml` lists `databases` (the ones the method section names), add: "confirm it is findable in <databases>".
   - If nothing fits, say so and suggest a narrower claim or a tier 3 source. Never stretch a source to fit a claim.
6. **File the picks.** For each candidate the user picks:

   ```bash
   zotero-cli --json add doi <doi> -c "<collection>" --create-collections --if-exists file
   zotero-cli --json add url <url> -c "<collection>" --create-collections --if-exists file --attach-mode import_file   # web sources
   ```

   With a group library, prefix each command with the two group variables: picks then land in the shared library, where co-authors see them. Then do the read-back for every new item, before you write its key anywhere.
7. **Read back.** `zotero-cli --json get metadata <item-key>`:
   - Title, creators, date, item type and publication must match the source. `add url` on a PDF or a slow page and `add isbn` often produce a URL or a shorthand as title: fix with `zotero-cli edit <item-key> --title … --creators '<json>' --date …`.
   - Citation key: when it is built from a URL (`Https…`) or bad metadata, set it with `zotero-cli edit <item-key> --field citationKey=<authorTitleYear>`. A `Citation Key:` line in Extra does not reach the field. Read `citationKey` back and report it only after you have seen it there.
   - Attachment: `zotero-cli --json get children <item-key>`. When there is none (web pages, blocked downloads), ask the user to save the page or PDF in the browser and give you the path, then `zotero-cli attach <item-key> --file <path>`. Do not suggest the Zotero Connector for an item that already exists: it creates a second item. If that happened, `zotero-cli duplicates merge` into the original keeps its key.
8. **Mark the outline.** With the user's OK, append the citation to the claim's line, followed by a status comment: `[@citekey] <!-- verify: abstract -->`. Change nothing else in the outline.

## Verify: `/cite-claims verify <file.md>`

Checks every citation that has no `verified:` comment yet against the full text in Zotero. Follow [references/verify.md](references/verify.md) step by step: it covers picking the right PDF, preprint versus published version, printed page numbers, figures and secondary data. Apply locators and status comments only after the user agrees.

## Rules

- Only sources that a search actually returned and that you have read, with DOI or URL. Never invent a title, author, page or quote.
- The user picks; you rank and explain. Disagree openly when a pick has a doubtful venue or does not support the claim.
- Deleting items or attachments is the user's job: name them and ask the user to delete them in Zotero.
- Licensed databases (Scopus, Web of Science, ACM DL, IEEE Xplore) are the user's to search; offer search strings for them when coverage matters.
