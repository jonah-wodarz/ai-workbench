# Vendored: zotero.lua

| | |
|---|---|
| What | Pandoc Lua filter that turns `[@citekey]` citations into live Zotero fields in `.docx` and `.odt` |
| From | Better BibTeX for Zotero, https://retorque.re/zotero-better-bibtex/exporting/zotero.lua |
| Revision | `5904ae6` (printed by the filter as `zotero-live-citations 5904ae6`) |
| Fetched | 2026-11-30 |
| SHA-256 | `fc439b3122155feac8d4027132e6d98e53daf6be128925309cd12535b776ab94` |
| License | MIT, Copyright (c) 2020 Emiliano Heyns (notice inside the file); bundles lunajson (MIT) |
| Tested with | Pandoc 3.14, Zotero 10.0.8, Better BibTeX 9.0.77, Word with the Zotero plugin |

Unchanged copy. At start-up the filter fetches `zotero.lua.revision` from retorque.re to announce newer versions; it otherwise talks only to Better BibTeX on `127.0.0.1:23119`.

**Updating:** download the new file, read it, replace this copy, update revision, date and hash here. `tests/test_paper.py` fails until the hash matches.
