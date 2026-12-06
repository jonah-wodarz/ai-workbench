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
- **Gaps stay visible.** Mark a gap with an upper-case label and a colon in brackets, in the paper's language, e.g. `[SOURCE MISSING: <what>]`. Where the outline leaves a decision open (aim, research question, scope, region, method), write `[OPEN: <the decision>]` and leave the text that depends on it out: do not decide it yourself or write around the hole. `check` fails on every such marker.
- **Drafting.**
  - Follow the outline's weighting: the paper's topic gets the space, general background only as much as is needed to lead to it.
  - Illustrate a central point with several, different examples, and explain each one in a sentence; do not reuse one example across sections.
  - Use terms in the paper's language instead of English abbreviations; keep an English abbreviation only where the field has no established term in that language.
  - Take every figure from the source file read in this session, never from a search result or summary.
  - Keep the status comments (`<!-- verify: … -->`) the outline has next to each citation.
- **Citations.** Pandoc syntax with Better BibTeX keys: `[@key]`, `[@key, S. 12]`, `[vgl. @key]`, `@key [S. 12]` for author in text. Only cite items that exist in Zotero; never invent a key, page or quote.
- **Before handing in.** `/paper-project check <file>` must pass. `build` refuses while a draft marker or gap marker is left.
- Settings for this paper (style, language, source cutoff, Zotero collection) are in `paper.toml`.
