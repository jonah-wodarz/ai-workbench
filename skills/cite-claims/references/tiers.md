# Source tiers and venue checks

`screen.py` gives a first hint from the DOI prefix. A hint is not a verdict: a large publisher also hosts weak conferences, and a small one can run a respected journal. Check before recommending.

## Tiers

| Tier | What | Use for |
|---|---|---|
| 1 peer-reviewed | Journal article or conference paper with documented peer review | Default for every claim |
| 2 preprint | arXiv, SSRN, working papers | Only if nothing reviewed exists. Search the title again: many preprints were published later, cite that version |
| 3 grey | Company reports and filings, market studies, statistics offices, industry associations, press, blogs | Figures, company facts, very recent events. Prefer the primary publisher of a figure (annual report, statistics office) over a site that quotes it. Many examiners want grey sources agreed in advance |

Dictionaries and encyclopedias are weak sources for a term central to the paper: prefer a scholarly definition.

**Secondary data.** Reports often quote other sources (an AI index citing a consulting firm's survey). Read the footnote of every figure: if it comes from elsewhere, flag "secondary" and look for the original. Cite the original when the user can get it, otherwise as a secondary citation.

## Venue check (tier 1 candidates)

Do at least the first two for anything that is not a well-known journal or conference.

1. **`venue.py <doi>`** (OpenAlex): `core` = in the CWTS core list of international journals; `Lists` shows rankings such as CCF (A-C), CORE, JUFO (1-3) and the Norwegian list (1-2). Flags for retractions and suspected hijacked journals. dblp would be the CS baseline, but blocks scripted requests: check it in the browser when it matters. Business informatics venues: the user can check the VHB rating.
2. **Venue name**: core venues in the field (ACM, IEEE flagship conferences, AIS journals and conferences such as ICIS, ECIS, HICSS, WI; journals like BISE, MISQ, ISR) count as strong. A small "International Conference on Advanced …" under a large publisher counts as weak: say so.
3. **Journal warning signs**: very broad scope, publication within days, title that imitates a known journal, publisher outside the list in `screen.py` and no core or ranking list in `venue.py`. Report as "venue doubtful", never recommend silently.

## Dates and cutoff

- OpenAlex stores many dates as `YYYY-01-01` when only the year is known. `screen.py` flags these when the year equals the cutoff year: look up the real date (publisher page, arXiv ID `YYMM.xxxxx`).
- A source published after the cutoff can still be found and shown; it is flagged and never recommended without saying so.

## Versions and page numbers

| Case | How to spot it | Locator |
|---|---|---|
| Preprint (arXiv, SSRN, working paper) | Repository header, no journal name | Section, not page |
| Accepted manuscript | Cover page, template DOI, pages start at 1 | Section, not page |
| Publisher layout of an early version | Final layout, but "Vol. 1, No. 1" or a year other than the issue | Treat as preprint until the volume and pages match |
| Book or report | PDF page number differs from the printed one (front matter) | Printed page; work out the offset per item |

Unpaywall and OpenAlex often attach the open version, not the published one. Search results and AI summaries of a document are not the document: copy figures only from the file.

## Citation counts

Useful to spot central papers, but young papers have few citations by nature. Never rank a 2025 paper below a 2019 paper only by count.
