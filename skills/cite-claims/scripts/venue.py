#!/usr/bin/env python3
"""Check the venue and version of works by DOI with OpenAlex.

Usage:
  python venue.py DOI [DOI ...] [--json]

Prints one Markdown table (or JSON with --json): venue, publisher, ranking lists, and flags for
retracted works, suspected hijacked journals, venues outside every ranking list, and works that
OpenAlex only knows as a preprint or accepted manuscript. Hints only. Stdlib only; needs network.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.openalex.org/works/doi:%s?select=%s"
FIELDS = "doi,display_name,type,publication_year,is_retracted,primary_location,locations"
USER_AGENT = "cite-claims-venue/1.0"
# Prefixes of OpenAlex `listed_in` values worth showing; the rest are national lists.
SHOWN_LISTS = ("ccf-", "core-", "jufo-", "norway-", "abdc-", "cwts-core", "scielo")


def clean_doi(doi):
    doi = doi.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.lower().startswith(prefix):
            doi = doi[len(prefix):]
    return doi.lower()


def fetch_openalex(doi):
    url = API % (urllib.parse.quote(doi, safe="/"), FIELDS)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.load(resp)


def assess(doi, work):
    """One row with venue facts and flags. `work` is the OpenAlex record or None."""
    if work is None:
        return {"doi": doi, "title": "", "venue": "", "publisher": "", "lists": [],
                "versions": [], "flags": ["not in OpenAlex: check DOI"]}
    source = (work.get("primary_location") or {}).get("source") or {}
    lists = [l for l in source.get("listed_in") or [] if l.startswith(SHOWN_LISTS)]
    versions = sorted({l.get("version") for l in work.get("locations") or [] if l.get("version")})
    flags = []
    if work.get("is_retracted"):
        flags.append("RETRACTED")
    if source.get("is_suspected_hijacked"):
        flags.append("SUSPECTED HIJACKED JOURNAL")
    if not source:
        flags.append("no venue in OpenAlex: check by hand")
    elif source.get("type") == "repository":
        flags.append("only a repository copy known: look for the published version")
    elif not source.get("is_core") and not source.get("listed_in"):
        flags.append("venue in no ranking or core list: check venue")
    if versions and "publishedVersion" not in versions:
        flags.append("no published version known: preprint or manuscript")
    return {
        "doi": doi, "title": work.get("display_name") or "",
        "venue": source.get("display_name") or "", "venue_type": source.get("type") or "",
        "publisher": source.get("host_organization_name") or "",
        "core": bool(source.get("is_core")), "doaj": bool(source.get("is_in_doaj")),
        "lists": lists, "versions": versions, "flags": flags,
    }


def check(dois, fetch=fetch_openalex, pause=0.2):
    rows = []
    for i, doi in enumerate(clean_doi(d) for d in dois):
        if i and pause:
            time.sleep(pause)  # stay far below the OpenAlex rate limit
        try:
            work = fetch(doi)
        except urllib.error.HTTPError as e:
            work = None if e.code == 404 else {"_error": "HTTP %d" % e.code}
        except (urllib.error.URLError, OSError) as e:
            work = {"_error": str(e)}
        if work and "_error" in work:
            rows.append({"doi": doi, "title": "", "venue": "", "publisher": "", "lists": [],
                         "versions": [], "flags": ["lookup failed (%s): retry later" % work["_error"]]})
        else:
            rows.append(assess(doi, work))
    return rows


def to_markdown(rows):
    out = ["| DOI | Venue | Publisher | Core | Lists | Versions | Flags |",
           "|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            r["doi"], (r["venue"] or "?").replace("|", "/"), r["publisher"] or "?",
            "yes" if r.get("core") else "no", ", ".join(r["lists"]) or "-",
            ", ".join(r["versions"]) or "-", "; ".join(r["flags"]) or "-"))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dois", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    rows = check(args.dois)
    print(json.dumps(rows, ensure_ascii=False, indent=1) if args.json else to_markdown(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
