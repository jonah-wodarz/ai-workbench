---
name: cite-claims
description: Find candidate sources for each claim in a paper outline, let the user pick, file picks in Zotero, and verify citations against full texts.
disable-model-invocation: true
argument-hint: "<outline.md> [section] | verify <file.md>"
---

Source finding for a paper the user writes. The user decides what to cite; this skill finds, screens and checks. It never writes prose for the paper.

Tools: `paper-search` (literature search), `zotero-cli` (library), `scripts/screen.py` (this folder). Settings come from `paper.toml` next to the outline, if it exists: `[sources] cutoff`, `databases`, `zotero_collection`. Tiers and venue checks: [references/tiers.md](references/tiers.md).

## Find: `/cite-claims <outline.md> [section]`

1. **List the claims.** Read the outline (or the named section). Pick out every statement that needs a source: facts, figures, definitions, "Quelle"/"Beleg" placeholders. Show them as a numbered list with the line number and a one-line search intent. Ask the user to confirm, drop or add claims before searching. Do one section at a time if there are more than ~10.
2. **Check the library first.** `zotero-cli --json search "<terms>" --limit 5` for each claim; a fitting item already in Zotero beats a new one.
3. **Search.** Per claim, 1-2 English queries (translate German terms precisely, see tiers.md). Save the output, then screen it:

   ```bash
   paper-search search "<query>" -n 5 -s fast > results-<n>.json
   python <skill-dir>/scripts/screen.py results-<n>.json [--cutoff YYYY-MM-DD]
   ```

   Use `-s dblp` to confirm CS venues. Figures and company facts (market size, adoption rates, company examples) are rarely in these indexes: search the web for the primary publisher (annual report, statistics office, industry association) and treat them as tier 3. Never use Sci-Hub.
4. **Read before proposing.** Read the abstract of every candidate you propose (`paper-search` output, or `zotero-cli get fulltext` for library items). Propose at most 3 per claim:

   | Claim | # | Candidate (Author, Year, Venue) | Tier | Why it fits (quote the sentence) | Checked | Flags |

   - "Checked" says what you read: `abstract` or `full text p. X`. Never imply more.
   - Carry over every flag from `screen.py` and your venue check (tiers.md).
   - If `paper.toml` lists `databases` (the ones the method section names), add: "confirm it is findable in <databases>".
   - If nothing fits, say so and suggest a narrower claim or a tier 3 source. Never stretch a source.
5. **File the picks.** For each candidate the user picks:

   ```bash
   zotero-cli --json add doi <doi> -c "<zotero_collection>" --create-collections --if-exists file
   ```

   Use `add url` for web sources (Zotero saves a snapshot and the access date). Read the citation key back (`zotero-cli --json get metadata <key>` → `citationKey`).
6. **Mark the outline.** With the user's OK, append the citation to the claim's line, followed by a status comment: `[@citekey] <!-- verify: abstract -->`. Change nothing else in the outline.

## Verify: `/cite-claims verify <file.md>`

For every citation with a `verify` comment (or all, if the user asks):

1. Get the full text: `zotero-cli --json get fulltext <item-key>` (or `read <item-key> --start-page N --end-page M`).
2. Find the passage that supports the claim. Report: claim, page, short quote, verdict `supports` / `partly` / `does not support`.
3. On `supports`, propose the locator (`[@key, S. 12]`) and replacing the comment with `<!-- verified: S. 12 -->`. Apply only after the user agrees.
4. No full text in Zotero: say so and ask the user to attach the PDF; do not verify from the abstract.

## Rules

- Only sources that a search actually returned, with DOI or URL. Never invent a title, author, page or quote.
- The user picks; you rank and explain. Disagree openly when a pick has a doubtful venue or does not support the claim.
- Licensed databases (Scopus, Web of Science, ACM DL, IEEE Xplore) are the user's to search; offer search strings for them when coverage matters.
