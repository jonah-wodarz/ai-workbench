#!/usr/bin/env python3
"""Screen `paper-search` results: tier hint, date against a cutoff, flags.

Usage:
  python screen.py RESULTS.json [RESULTS2.json ...] [--cutoff YYYY-MM-DD] [--prefer-from YYYY-MM-DD] [--json]

Reads the JSON that `paper-search search` prints, merges files, drops duplicates (same DOI or
title), and prints one Markdown table (or JSON with --json), best candidates first.
Hints only: tier comes from the DOI prefix, dates from metadata. Both can be wrong. Stdlib only.
"""
import argparse
import json
import re
import sys
from datetime import date

# DOI prefix -> (publisher, tier hint). "check" = publisher with mixed review standards.
PUBLISHERS = {
    "10.1145": ("ACM", "publisher"), "10.1109": ("IEEE", "publisher"),
    "10.1007": ("Springer", "publisher"), "10.1016": ("Elsevier", "publisher"),
    "10.18653": ("ACL Anthology", "publisher"), "10.1162": ("MIT Press", "publisher"),
    "10.1002": ("Wiley", "publisher"), "10.1111": ("Wiley", "publisher"),
    "10.1287": ("INFORMS", "publisher"), "10.25300": ("MIS Quarterly", "publisher"),
    "10.17705": ("AIS", "publisher"), "10.24251": ("HICSS", "publisher"),
    "10.1080": ("Taylor & Francis", "publisher"), "10.1177": ("SAGE", "publisher"),
    "10.1057": ("Palgrave", "publisher"), "10.1108": ("Emerald", "publisher"),
    "10.14778": ("VLDB", "publisher"), "10.1038": ("Nature", "publisher"),
    "10.1126": ("Science", "publisher"), "10.1609": ("AAAI", "publisher"),
    "10.5220": ("SciTePress", "publisher"), "10.1093": ("Oxford UP", "publisher"),
    "10.1017": ("Cambridge UP", "publisher"), "10.1086": ("U Chicago Press", "publisher"),
    "10.1257": ("AEA", "publisher"), "10.1561": ("now publishers", "publisher"),
    "10.1515": ("De Gruyter", "publisher"), "10.3386": ("NBER", "preprint"),
    "10.3390": ("MDPI", "check"), "10.3389": ("Frontiers", "check"),
    "10.48550": ("arXiv", "preprint"), "10.2139": ("SSRN", "preprint"),
}
TIER_ORDER = {"publisher": 0, "check": 1, "unknown": 2, "preprint": 3}


def first_author(authors):
    names = [a.strip() for a in re.split(r";", authors or "") if a.strip()]
    if not names:
        return ""
    last = names[0].split()[-1]
    return last + (" et al." if len(names) > 2 else " & " + names[1].split()[-1] if len(names) == 2 else "")


def parse_date(value):
    """(date or None, year_only). OpenAlex gives year-only dates as YYYY-01-01."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", value or "")
    if not m:
        m = re.match(r"(\d{4})", value or "")
        return (date(int(m.group(1)), 1, 1), True) if m else (None, True)
    d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return d, (d.month == 1 and d.day == 1)


def tier_of(paper):
    doi = (paper.get("doi") or "").lower()
    if paper.get("source") == "arxiv" or "arxiv.org" in (paper.get("url") or ""):
        return "arXiv", "preprint"
    prefix = doi.split("/")[0] if "/" in doi else ""
    return PUBLISHERS.get(prefix, ("", "unknown"))


def screen(papers, cutoff=None, prefer_from=None):
    """Merge, flag and rank. `cutoff` is a hard upper date (flagged, ranked last);
    `prefer_from` a soft lower date (flagged, ranked lower within its tier, never dropped)."""
    rows, seen = [], set()
    for p in papers:
        doi = (p.get("doi") or "").lower()
        title_key = re.sub(r"\W+", " ", (p.get("title") or "").lower()).strip()
        ident = doi or title_key
        if not ident or ident in seen or title_key in seen:
            continue
        seen.update({ident, title_key})
        published, year_only = parse_date(p.get("published_date"))
        publisher, tier = tier_of(p)
        flags = []
        if tier == "preprint":
            flags.append("preprint: look for the published version")
        if tier == "check":
            flags.append("check venue")
        if tier == "unknown":
            flags.append("unknown publisher: check venue")
        if not doi:
            flags.append("no DOI")
        if cutoff and published:
            if published > cutoff and not (year_only and published.year == cutoff.year):
                flags.append("AFTER CUTOFF")
            elif year_only and published.year == cutoff.year:
                flags.append("date year-only: check against cutoff")
        older = False
        if prefer_from and published:
            # A year-only date is only "older" when the whole year lies before prefer_from.
            older = published.year < prefer_from.year if year_only else published < prefer_from
        if older:
            flags.append("older than preferred: keep if foundational")
        if not published:
            flags.append("no date")
        rows.append({
            "title": p.get("title", ""), "authors": first_author(p.get("authors")),
            "year": published.year if published else None, "doi": doi, "url": p.get("url", ""),
            "publisher": publisher, "tier": tier, "citations": p.get("citations") or 0,
            "source": p.get("source", ""), "flags": flags, "older": older,
        })
    rows.sort(key=lambda r: ("AFTER CUTOFF" in r["flags"], TIER_ORDER[r["tier"]], r["older"], -r["citations"]))
    return rows


def to_markdown(rows):
    out = ["| # | Tier | Year | Authors | Title | Publisher | Cites | DOI | Flags |",
           "|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        title = r["title"].replace("|", "/")
        out.append("| %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            i, r["tier"], r["year"] or "?", r["authors"], title, r["publisher"] or "?",
            r["citations"], r["doi"] or "-", "; ".join(r["flags"]) or "-"))
    return "\n".join(out)


def load(paths):
    papers = []
    for path in paths:
        with open(path, encoding="utf-8-sig") as f:  # -sig: PowerShell 5.1 writes a BOM
            data = json.load(f)
        papers += data.get("papers", data if isinstance(data, list) else [])
    return papers


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--cutoff", type=date.fromisoformat, help="hard upper date (YYYY-MM-DD)")
    ap.add_argument("--prefer-from", type=date.fromisoformat, help="soft lower date (YYYY-MM-DD)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # python -I ignores PYTHONUTF8; cp1252 consoles choke on names
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    rows = screen(load(args.files), args.cutoff, args.prefer_from)
    print(json.dumps(rows, ensure_ascii=False, indent=1) if args.json else to_markdown(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
