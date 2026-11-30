#!/usr/bin/env python3
"""Set up, check and build a paper written in Markdown with Zotero citations.

Usage:
  python paper.py init [DIR]                 write paper.toml and a CLAUDE.md block
  python paper.py check FILE.md [--offline]  report AI-draft markers, unknown citation keys,
                                             locators the build would drop
  python paper.py build FILE.md [--draft] [-o OUT.docx]
                                             Markdown -> .docx with live Zotero Word fields

Exit code 1 when check finds an error or build refuses. Stdlib only (Python 3.11+ for tomllib).
Needs a running Zotero with Better BibTeX for citation-key lookups and builds.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
FILTER = SKILL_DIR / "vendor" / "zotero.lua"
TEMPLATE_TOML = SKILL_DIR / "assets" / "paper.toml"
TEMPLATE_BLOCK = SKILL_DIR / "assets" / "claude-block.md"
BBT_URL = os.environ.get("BBT_URL", "http://127.0.0.1:23119/better-bibtex/json-rpc")

BLOCK_START = "<!-- paper-project:start -->"
BLOCK_END = "<!-- paper-project:end -->"

# German locator label -> label the Better BibTeX filter parses. Longer labels first.
LOCATOR_MAP = [
    ("Abschn.", "sec."), ("Abschnitt", "section"),
    ("Abs.", "para."), ("Absatz", "paragraph"),
    ("Seiten", "pp."), ("Seite", "page"), ("S.", "p."),
    ("Kapitel", "chapter"), ("Kap.", "chap."),
    ("Abbildung", "figure"), ("Abb.", "fig."),
    ("Band", "volume"), ("Bd.", "vol."),
    ("Nr.", "no."), ("Sp.", "col."), ("Fn.", "n."), ("Z.", "l."), ("Teil", "part"),
]

# Pandoc citation key: starts with a word character, may contain :.#$%&-+?<>~/ inside.
KEY = r"[A-Za-z0-9_](?:[\w:.#$%&+?<>~/-]*[A-Za-z0-9_])?"
CITE_KEY_RE = re.compile(r"(?<![\w.])-?@\{?(" + KEY + r")\}?")
BRACKET_RE = re.compile(r"\[([^\[\]]*@[^\[\]]*)\]")
IN_TEXT_SUFFIX_RE = re.compile(r"(?<![\w.\[])(@" + KEY + r")(\s*)\[([^\[\]@]*)\]")
DRAFT_DIV_RE = re.compile(r"^:{3,}\s*(\{[^}]*\.ai-draft\b[^}]*\}|ai-draft\b)", re.M)
DRAFT_SPAN_RE = re.compile(r"\]\{[^}]*\.ai-draft\b[^}]*\}")
DRAFT_NOTICE = "**[AI DRAFT: do not submit]**"


# ---------- reading ----------

def load_config(project_dir):
    path = Path(project_dir) / "paper.toml"
    if not path.exists():
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


def line_of(text, index):
    return text.count("\n", 0, index) + 1


def find_ai_drafts(text):
    """Line numbers of AI-draft fenced divs and inline spans."""
    hits = [line_of(text, m.start()) for m in DRAFT_DIV_RE.finditer(text)]
    hits += [line_of(text, m.start()) for m in DRAFT_SPAN_RE.finditer(text)]
    return sorted(set(hits))


def find_citekeys(text):
    """Citation keys in order of first use."""
    seen = []
    for m in CITE_KEY_RE.finditer(text):
        if m.group(1) not in seen:
            seen.append(m.group(1))
    return seen


# ---------- locators ----------

def _normalize_suffix(suffix):
    """Translate a German locator label at the start of a citation suffix."""
    m = re.match(r"(\s*,?\s*)(.*)$", suffix, re.S)
    lead, rest = m.group(1), m.group(2)
    for de, en in LOCATOR_MAP:
        if rest.startswith(de) and (len(rest) == len(de) or not rest[len(de)].isalpha()):
            return lead + en + rest[len(de):]
    return suffix


def _normalize_cite_group(inner):
    parts = inner.split(";")
    out = []
    for part in parts:
        m = CITE_KEY_RE.search(part)
        if not m:
            out.append(part)
            continue
        out.append(part[:m.end()] + _normalize_suffix(part[m.end():]))
    return ";".join(out)


def normalize_locators(text):
    """Rewrite German locator labels in citations so the Zotero filter keeps them."""
    text = BRACKET_RE.sub(lambda m: "[" + _normalize_cite_group(m.group(1)) + "]", text)
    return IN_TEXT_SUFFIX_RE.sub(
        lambda m: m.group(1) + m.group(2) + "[" + _normalize_suffix(m.group(3)) + "]", text)


def _suffix_problem(suffix):
    s = suffix.strip().lstrip(",").strip()
    if not s:
        return None
    if re.match(r"\d", s):
        return "page number without label: write 'p. %s'" % s
    if re.search(r"\d+\s*ff?\.", s):
        return "'f.'/'ff.' is not APA: give a page range (p. 12-14)"
    return None  # labelled locator or free text: both kept


def locator_problems(text):
    """(line, message) for locators the build would drop or render oddly. Run after normalizing."""
    problems = []
    for m in BRACKET_RE.finditer(text):
        for part in m.group(1).split(";"):
            km = CITE_KEY_RE.search(part)
            if km:
                msg = _suffix_problem(part[km.end():])
                if msg:
                    problems.append((line_of(text, m.start()), "@%s: %s" % (km.group(1), msg)))
    for m in IN_TEXT_SUFFIX_RE.finditer(text):
        msg = _suffix_problem(m.group(3))
        if msg:
            problems.append((line_of(text, m.start()), "%s: %s" % (m.group(1), msg)))
    return problems


# ---------- Zotero ----------

class LibraryError(Exception):
    """Better BibTeX rejected the request, e.g. an unknown library name."""


def lookup_citekeys(keys, style="apa", post=None, library=None):
    """Ask Better BibTeX which keys exist (in `library`, or My Library).

    Returns (found, unknown, duplicates)."""
    if not keys:
        return [], [], []
    post = post or _post_json
    params = {"style": style, "asCSL": True, "citekeys": list(keys)}
    if library:
        params["libraryID"] = library
    response = post(BBT_URL, {"jsonrpc": "2.0", "method": "item.pandoc_filter", "params": params})
    if "error" in response:
        raise LibraryError(response["error"].get("message", str(response["error"])))
    result = response["result"]
    errors = result.get("errors", {})
    found = [k for k in keys if k in result.get("items", {})]
    unknown = [k for k in keys if errors.get(k) == 0]
    duplicates = [k for k in keys if errors.get(k) not in (None, 0)]
    return found, unknown, duplicates


def _post_json(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.load(resp)


# ---------- commands ----------

def cmd_init(project_dir):
    project = Path(project_dir)
    project.mkdir(parents=True, exist_ok=True)
    messages = []
    toml_path = project / "paper.toml"
    if toml_path.exists():
        messages.append("kept existing paper.toml")
    else:
        shutil.copyfile(TEMPLATE_TOML, toml_path)
        messages.append("wrote paper.toml")
    messages.append(write_claude_block(project / "CLAUDE.md"))
    return messages


def write_claude_block(path):
    block = TEMPLATE_BLOCK.read_text(encoding="utf-8").strip()
    wrapped = "%s\n%s\n%s\n" % (BLOCK_START, block, BLOCK_END)
    if not path.exists():
        path.write_text(wrapped, encoding="utf-8")
        return "wrote CLAUDE.md"
    text = path.read_text(encoding="utf-8")
    if BLOCK_START in text and BLOCK_END in text:
        start = text.index(BLOCK_START)
        end = text.index(BLOCK_END) + len(BLOCK_END)
        new = text[:start] + wrapped.rstrip("\n") + text[end:]
        if new == text:
            return "CLAUDE.md block up to date"
        path.write_text(new, encoding="utf-8")
        return "updated CLAUDE.md block"
    path.write_text(text.rstrip("\n") + "\n\n" + wrapped, encoding="utf-8")
    return "appended block to CLAUDE.md"


def run_check(text, style="apa", offline=False, post=None, library=None):
    """Returns (errors, warnings), each a list of strings."""
    errors, warnings = [], []
    for line in find_ai_drafts(text):
        errors.append("line %d: AI draft marker (.ai-draft): rewrite in your own words, then remove the marker" % line)
    normalized = normalize_locators(text)
    for line, msg in locator_problems(normalized):
        warnings.append("line %d: %s" % (line, msg))
    keys = find_citekeys(text)
    if offline:
        warnings.append("offline: %d citation keys not checked against Zotero" % len(keys))
        return errors, warnings
    where = "library '%s'" % library if library else "Zotero"
    try:
        _, unknown, duplicates = lookup_citekeys(keys, style, post, library)
        in_personal = []
        if library and unknown:
            in_personal, _, _ = lookup_citekeys(unknown, style, post)
    except LibraryError as e:
        errors.append("Better BibTeX: %s: check [zotero] library in paper.toml" % e)
    except (urllib.error.URLError, OSError) as e:
        errors.append("Zotero/Better BibTeX not reachable (%s): start Zotero or use --offline" % e)
    else:
        for k in unknown:
            hint = ": it is in My Library, copy it to the group" if k in in_personal else ""
            errors.append("@%s: not in %s%s" % (k, where, hint))
        errors += ["@%s: citation key used by several items" % k for k in duplicates]
    return errors, warnings


def mark_drafts(text):
    """Insert a visible notice at the start of every AI-draft div (for --draft builds)."""
    return DRAFT_DIV_RE.sub(lambda m: m.group(0) + "\n\n" + DRAFT_NOTICE + "\n", text)


def pandoc_command(pandoc, source, output, config):
    paper = config.get("paper", {})
    cmd = [pandoc, str(source), "--lua-filter=%s" % FILTER,
           "-M", "zotero_csl_style=%s" % paper.get("csl_style", "apa"),
           "-o", str(output)]
    if paper.get("lang"):
        cmd[2:2] = ["-M", "lang=%s" % paper["lang"]]
    library = config.get("zotero", {}).get("library")
    if library:
        cmd[2:2] = ["-M", "zotero_library=%s" % library]
    return cmd


def cmd_build(md_path, draft=False, output=None, run=subprocess.run, post=None):
    md_path = Path(md_path)
    config = load_config(md_path.parent)
    style = config.get("paper", {}).get("csl_style", "apa")
    text = md_path.read_text(encoding="utf-8")
    errors, warnings = run_check(text, style, post=post, library=config.get("zotero", {}).get("library"))
    drafts = find_ai_drafts(text)
    if draft:
        errors = [e for e in errors if "AI draft marker" not in e]
    if errors:
        return 1, errors, warnings, None
    pandoc = config.get("tools", {}).get("pandoc") or shutil.which("pandoc")
    if not pandoc:
        return 1, ["pandoc not found: install it or set [tools] pandoc in paper.toml"], warnings, None
    build_dir = md_path.parent / "build"
    build_dir.mkdir(exist_ok=True)
    source = build_dir / (md_path.stem + ".normalized.md")
    prepared = normalize_locators(text)
    if draft and drafts:
        prepared = mark_drafts(prepared)
    source.write_text(prepared, encoding="utf-8")
    suffix = ".DRAFT.docx" if draft and drafts else ".docx"
    out = Path(output) if output else build_dir / (md_path.stem + suffix)
    proc = run(pandoc_command(pandoc, source, out, config), capture_output=True, text=True)
    noise = [l for l in (proc.stdout + proc.stderr).splitlines()
             if l.strip() and not l.startswith("zotero-live-citations")]
    if proc.returncode != 0:
        return 1, ["pandoc failed:"] + noise, warnings, None
    warnings += noise  # e.g. "@key not in Zotero" from the filter
    return 0, [], warnings, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("dir", nargs="?", default=".")
    p = sub.add_parser("check"); p.add_argument("file"); p.add_argument("--offline", action="store_true")
    p = sub.add_parser("build"); p.add_argument("file"); p.add_argument("--draft", action="store_true")
    p.add_argument("-o", "--output")
    args = ap.parse_args(argv)

    if args.cmd == "init":
        for msg in cmd_init(args.dir):
            print(msg)
        return 0
    if args.cmd == "check":
        path = Path(args.file)
        config = load_config(path.parent)
        style = config.get("paper", {}).get("csl_style", "apa")
        errors, warnings = run_check(path.read_text(encoding="utf-8"), style, args.offline,
                                     library=config.get("zotero", {}).get("library"))
        for e in errors:
            print("ERROR  " + e)
        for w in warnings:
            print("WARN   " + w)
        print("check: %d errors, %d warnings" % (len(errors), len(warnings)))
        return 1 if errors else 0
    code, errors, warnings, out = cmd_build(args.file, args.draft, args.output)
    for e in errors:
        print("ERROR  " + e)
    for w in warnings:
        print("WARN   " + w)
    print("built %s" % out if out else "build refused")
    return code


if __name__ == "__main__":
    sys.exit(main())
