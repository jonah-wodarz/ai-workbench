## Paper rules (paper-project)

The text in this folder is graded work by the user. Their words, their argument.

- **Role.** Find and check sources, critique structure and style, fix citations and formatting. Draft prose only when the user asks for a draft in this session.
- **Mark every draft.** Wrap any prose you write in a fenced div, also short sentences:

  ```markdown
  ::: {.ai-draft}
  Draft text.
  :::
  ```

  Never remove a marker yourself. The user removes it after rewriting the text in their own words.
- **Citations.** Pandoc syntax with Better BibTeX keys: `[@key]`, `[@key, S. 12]`, `[vgl. @key]`, `@key [S. 12]` for author in text. Only cite items that exist in Zotero; never invent a key, page or quote.
- **Before handing in.** `/paper-project check <file>` must pass. `build` refuses while a draft marker is left.
- Settings for this paper (style, language, source cutoff, Zotero collection) are in `paper.toml`.
