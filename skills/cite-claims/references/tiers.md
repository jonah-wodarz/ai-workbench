# Source tiers and venue checks

`screen.py` gives a first hint from the DOI prefix. A hint is not a verdict: a large publisher also hosts weak conferences, and a small one can run a respected journal. Check before recommending.

## Tiers

| Tier | What | Use for |
|---|---|---|
| 1 peer-reviewed | Journal article or conference paper with documented peer review | Default for every claim |
| 2 preprint | arXiv, SSRN, working papers | Only if nothing reviewed exists. Search the title again: many preprints were published later, cite that version |
| 3 grey | Company reports and filings, market studies, statistics offices, industry associations, press, blogs | Figures, company facts, very recent events. Prefer the primary publisher of a figure (annual report, statistics office) over a site that quotes it. Many examiners want grey sources agreed in advance |

## Venue check (tier 1 candidates)

Do at least the first two for anything that is not a well-known journal or conference.

1. **dblp** (`paper-search search "<title>" -s dblp`): computer science venues listed in dblp are an established baseline.
2. **Venue name**: core venues in the field (ACM, IEEE flagship conferences, AIS journals and conferences such as ICIS, ECIS, HICSS, WI; journals like BISE, MISQ, ISR) count as strong. A small "International Conference on Advanced …" under a large publisher counts as weak: say so.
3. **Journal warning signs**: very broad scope, publication within days, title that imitates a known journal, publisher outside the list in `screen.py` with no dblp, DOAJ or Scopus listing. Report as "venue doubtful", never recommend silently.

## Dates and cutoff

- OpenAlex stores many dates as `YYYY-01-01` when only the year is known. `screen.py` flags these when the year equals the cutoff year: look up the real date (publisher page, arXiv ID `YYMM.xxxxx`).
- A source published after the cutoff can still be found and shown; it is flagged and never recommended without saying so.

## Citation counts

Useful to spot central papers, but young papers have few citations by nature. Never rank a 2025 paper below a 2019 paper only by count.
