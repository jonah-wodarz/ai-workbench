---
name: paper-project
description: Set up, check and build a paper written in Markdown with live Zotero citations for Word.
disable-model-invocation: true
argument-hint: "init [dir] | check <file.md> | build <file.md> [--draft] [--keep]"
---

Writing aid for graded papers: the user writes in Markdown with Better BibTeX citation keys, and the build produces a `.docx` whose citations are live Zotero fields, so the text can be pasted into a shared Word document and keeps working with the Zotero Word plugin.

Run the script from this skill's folder: `python <skill-dir>/scripts/paper.py <command>`. It needs Python 3.11+, Pandoc, and a running Zotero with Better BibTeX.

## Commands

| Command | Does |
|---|---|
| `init [dir]` | Writes `paper.toml` (settings) and a rules block into `CLAUDE.md`; never overwrites an existing `paper.toml`, updates the block in place |
| `check <file.md>` | Errors: AI-draft markers and gap markers (`[SOURCE MISSING: …]`, `[OPEN: …]`) left, citation keys not in Zotero (or not in the configured group library, with a hint when the item is only in My Library), keys used twice. Warnings: citations not yet verified or only partly supported (`cite-claims` comments), page numbers without label, `f.`/`ff.`. The `OK` line says how many keys were looked up. `--offline` skips the Zotero lookup |
| `build <file.md>` | Runs `check`, drops HTML comments, translates German locators (`S.` → `p.`, `Abs.` → `para.`, …), writes page ranges with a hyphen, and writes `build/<name>.docx`. Then inspects the `.docx`: citations left as plain text (error), locators that did not arrive, a space before punctuation. Refuses while a draft or gap marker is left. `--draft` builds anyway, lists every marker it overrode, adds a notice to each draft (`[paper] draft_notice`), and names the file `<name>.DRAFT.docx`. `--keep` keeps the intermediate `build/<name>.normalized.md` |

## After `init`

Tell the user to fill in `paper.toml` and to read the block added to `CLAUDE.md`: it defines Claude's role and the draft-marker rule for this folder.

- `[zotero] library` (name) and `group_id`: for a paper written with others, the shared group library (`zotero-cli library list` shows both). `check` and `build` then resolve citation keys in that library only, so every citation in the Word document points at an item all co-authors have.
- `[sources]` and `[zotero] collection` are used by `cite-claims`.

## After `build`

Report the output path and every warning. Then tell the user to:

1. Copy the section from the `.docx` into the target Word document.
2. In Word: Zotero → Document Preferences → the style from `paper.toml` and the document language; then Zotero → Refresh.

If the build reports a citation as plain text, it stays plain text in Word: fix the key and rebuild. Author-in-text citations (`@key [S. 3]`) become the author names as plain text followed by a Zotero field with the year; Zotero updates only the field.

## Rules

- Never remove an `.ai-draft` marker and never use `--draft` for a file meant to be handed in. Removing markers is the user's job, after rewriting the text.
- Run `check` before saying a text is ready, and show its output.
