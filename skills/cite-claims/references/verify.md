# Verify a file's citations

Used by `/cite-claims verify <file.md>`.

Checks every citation that has no `verified:` comment yet: `verify:`, `partly:` and `unread` comments, and citations without any comment.

1. **Pick the file.** `zotero-cli --json get children <item-key>`. With several PDFs, choose the published version and read it by its attachment key; `read <item-key>` takes the first one.
2. **Check that the file is the item.** Compare title, authors, year and edition on the first pages with the Zotero item. Slides, another edition or a chapter excerpt is not the item: report it and stop for this citation.
3. **Check the version.** A preprint or accepted manuscript has other page numbers than the published version. Signs: no journal header, "Vol. 1, No. 1", a placeholder DOI, a manuscript cover page, pages starting at 1 where the article runs 29-52 (`venue.py` lists the versions OpenAlex knows). Not the published version: give no page number; use a section (`Abschn. 3.2`) or paragraph locator and mark `<!-- verified: Abschn. 3.2; preprint -->`. Tell the user which items need the published PDF.
4. **Find the passage.** `zotero-cli read <key> --find "<phrase>"`, then `read <key> --start-page N --end-page M`. `get fulltext` stops after 10 pages.
5. **Use printed page numbers.** `read` counts PDF pages; books and reports have front matter. Find the printed number on the page (header or footer). If the text layer has none, render the page (`zotero-cli read <key> --start-page N --format image`, needs PyMuPDF) and read it there; only if that fails, ask the user. Apply the offset to every page of that item. Never use a PDF page index as locator.
6. **Copy figures from the file.** Number, unit, base (adjusted or not, region, period, sample) exactly as printed. When the passage quotes another source (a report citing a survey), say so: cite the original if the user can get it, otherwise as a secondary citation (APA: "as cited in").
7. **Report** per citation: claim, page, short quote, verdict `supports` / `partly` / `does not support`. On `supports`, propose the locator (`[@key, S. 12]`) and `<!-- verified: S. 12 -->`; on `partly`, `<!-- partly: <what is missing> -->`. Apply only after the user agrees.
8. **No full text in Zotero:** say so, mark `<!-- unread -->` and ask the user to attach the PDF; do not verify from the abstract.
