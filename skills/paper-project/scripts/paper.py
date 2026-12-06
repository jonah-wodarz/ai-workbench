#!/usr/bin/env python3
"""Set up, check and build a paper written in Markdown with Zotero citations.

Usage:
  python paper.py init [DIR]                 write paper.toml and a CLAUDE.md block
  python paper.py check FILE.md [--offline]  report AI-draft markers, placeholders, unknown
                                             citation keys, locators the build would drop
  python paper.py build FILE.md [--draft] [--keep] [-o OUT.docx]
                                             Markdown -> .docx with live Zotero Word fields,
                                             then inspect the .docx for citations that did not convert

Exit code 1 when check finds an error or build refuses. Stdlib only (Python 3.11+ for tomllib).
Needs a running Zotero with Better BibTeX for citation-key lookups and builds.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.error
import urllib.request
import zipfile
from collections import Counter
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
DRAFT_NOTICE = "AI DRAFT: do not submit"  # default; [paper] draft_notice overrides it
# Gap markers: an upper-case label and a colon in brackets, in the paper's language,
# e.g. [SOURCE MISSING: ...] or [OPEN: ...]. \u00c4 etc. are the upper-case umlauts.
_UPPER = "A-Z\u00c4\u00d6\u00dc"
PLACEHOLDER_RE = re.compile(r"\[([%s][%s \-]{1,40}):[^\[\]]*\]" % (_UPPER, _UPPER))
COMMENT_RE = re.compile(r"[ \t]*<!--.*?-->", re.S)
# Status comments written by cite-claims: <!-- verify: ... -->, <!-- partly: ... --> etc.
STATUS_RE = re.compile(r"<!--\s*(verify|partly|does not support|unread)\b", re.I)
DASH_RANGE_RE = re.compile(r"(\d)\s*[\u2013\u2014]\s*(\d)")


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


def strip_comments(text):
    """Remove HTML comments and the blanks before them, so `[@k] <!-- x -->.` becomes `[@k].`"""
    return COMMENT_RE.sub("", text)


def find_placeholders(text):
    """(line, marker) for gap markers like [SOURCE MISSING: ...], outside comments."""
    text = COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    return [(line_of(text, m.start()), m.group(0)) for m in PLACEHOLDER_RE.finditer(text)]


def find_status_comments(text):
    """(line, status) for cite-claims comments that still need work."""
    return [(line_of(text, m.start()), m.group(1).lower()) for m in STATUS_RE.finditer(text)]


def find_citekeys(text):
    """Citation keys in order of first use. Keys inside HTML comments are ignored."""
    seen = []
    for m in CITE_KEY_RE.finditer(strip_comments(text)):
        if m.group(1) not in seen:
            seen.append(m.group(1))
    return seen


# ---------- locators ----------

def _normalize_suffix(suffix):
    """Translate a German locator label at the start of a citation suffix and write
    page ranges with a hyphen (the filter drops the end of `17\u201318`)."""
    suffix = DASH_RANGE_RE.sub(r"\1-\2", suffix)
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


STATUS_HINT = {
    "verify": "citation not verified against the full text yet",
    "unread": "source not read yet",
    "partly": "source supports the claim only partly",
    "does not support": "source does not support the claim",
}


def run_check(text, style="apa", offline=False, post=None, library=None):
    """Returns (errors, warnings, info), each a list of strings."""
    errors, warnings, info = [], [], []
    for line in find_ai_drafts(text):
        errors.append("line %d: AI draft marker (.ai-draft): rewrite in your own words, then remove the marker" % line)
    for line, marker in find_placeholders(text):
        errors.append("line %d: gap marker %s: fill the gap or delete the marker" % (line, marker))
    for line, status in find_status_comments(text):
        warnings.append("line %d: %s (<!-- %s -->)" % (line, STATUS_HINT[status], status))
    normalized = normalize_locators(strip_comments(text))
    for line, msg in locator_problems(normalized):
        warnings.append("line %d: %s" % (line, msg))
    keys = find_citekeys(text)
    if offline:
        warnings.append("offline: %d citation keys not checked against Zotero" % len(keys))
        return errors, warnings, info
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
        info.append("%d citation keys looked up in %s, %d found" % (
            len(keys), "My Library" if not library else where, len(keys) - len(unknown) - len(duplicates)))
    return errors, warnings, info


def mark_drafts(text, notice=DRAFT_NOTICE):
    """Insert a visible notice at the start of every AI-draft div (for --draft builds)."""
    return DRAFT_DIV_RE.sub(lambda m: m.group(0) + "\n\n**[" + notice + "]**\n", text)


# ---------- inspecting the built .docx ----------

FIELD_RE = re.compile(r'<w:fldChar w:fldCharType="begin"/>(.*?)<w:fldChar w:fldCharType="end"/>', re.S)
INSTR_RE = re.compile(r"<w:instrText[^>]*>(.*?)</w:instrText>", re.S)
WTEXT_RE = re.compile(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", re.S)
PARA_RE = re.compile(r"<w:p[ >].*?</w:p>", re.S)
_RANGE = r"\d+(?:\s*[-\u2013\u2014]\s*\d+)?"
LOCATOR_NUM_RE = re.compile(r"^\s*,?\s*(?:[A-Za-z]+\.?|\u00b6+|\u00a7+)\s*(%s(?:\s*,\s*%s)*)" % (_RANGE, _RANGE))
FIELD_MARK = "\x00"


def expected_locators(markdown):
    """Counter of (key, locator) for every labelled numeric locator in normalized Markdown."""
    pairs = []
    for m in BRACKET_RE.finditer(markdown):
        for part in m.group(1).split(";"):
            km = CITE_KEY_RE.search(part)
            if km:
                pairs.append((km.group(1), part[km.end():]))
    for m in IN_TEXT_SUFFIX_RE.finditer(markdown):
        pairs.append((m.group(1).lstrip("@"), m.group(3)))
    out = Counter()
    for key, suffix in pairs:
        lm = LOCATOR_NUM_RE.match(suffix)
        if lm:
            out[(key, re.sub(r"\s+", "", DASH_RANGE_RE.sub(r"\1-\2", lm.group(1))))] += 1
    return out


def inspect_docx(path, markdown):
    """Look for what the Zotero filter got wrong. Returns (errors, warnings)."""
    errors, warnings = [], []
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8")
    except (zipfile.BadZipFile, KeyError, OSError) as e:
        return [], ["could not inspect %s: %s" % (Path(path).name, e)]
    found, unconverted, spaced = Counter(), [], 0
    for para in PARA_RE.findall(xml):
        for field in FIELD_RE.findall(para):
            instr = html.unescape("".join(INSTR_RE.findall(field)))
            if "CSL_CITATION" not in instr:
                continue
            try:
                data = json.loads(instr.split("CSL_CITATION", 1)[1].strip())
            except ValueError:
                warnings.append("docx: a Zotero field holds unreadable JSON")
                continue
            for item in data.get("citationItems", []):
                key = item.get("itemData", {}).get("citation-key", "")
                found[(key, re.sub(r"\s+", "", str(item.get("locator", ""))))] += 1
        plain = "".join(html.unescape(t) for t in WTEXT_RE.findall(FIELD_RE.sub(
            "<w:t>%s</w:t>" % FIELD_MARK, para)))
        unconverted += ["@" + k for k in find_citekeys(plain.replace(FIELD_MARK, " "))]
        spaced += len(re.findall(FIELD_MARK + r"\s+[.,;:]", plain))
    for key in unconverted:
        errors.append("docx: %s is plain text, not a Zotero field" % key)
    for (key, loc), n in (expected_locators(markdown) - found).items():
        got = sorted(l for k, l in found if k == key and l) or ["none"]
        warnings.append("docx: @%s locator %s did not arrive (docx has: %s)" % (key, loc, ", ".join(got)))
    if spaced:
        warnings.append("docx: %d citations followed by a space before punctuation" % spaced)
    return errors, warnings


def pandoc_command(pandoc, source, output, config):
    paper = config.get("paper", {})
    cmd = [pandoc, str(source), "--lua-filter=%s" % FILTER,
           "-M", "zotero_csl_style=%s" % paper.get("csl_style", "apa"),
           "-M", "zotero_author_in_text=true",  # else @key [p. 3] stays plain text
           "-o", str(output)]
    if paper.get("lang"):
        cmd[2:2] = ["-M", "lang=%s" % paper["lang"]]
    library = config.get("zotero", {}).get("library")
    if library:
        cmd[2:2] = ["-M", "zotero_library=%s" % library]
    return cmd


def cmd_build(md_path, draft=False, output=None, run=subprocess.run, post=None, keep=False):
    """Returns (code, errors, warnings, info, out)."""
    md_path = Path(md_path)
    config = load_config(md_path.parent)
    paper = config.get("paper", {})
    style = paper.get("csl_style", "apa")
    text = md_path.read_text(encoding="utf-8")
    errors, warnings, info = run_check(text, style, post=post, library=config.get("zotero", {}).get("library"))
    drafts = find_ai_drafts(text)
    if draft:  # build anyway, but say what was overridden
        overridable = [e for e in errors if "AI draft marker" in e or "gap marker" in e]
        errors = [e for e in errors if e not in overridable]
        warnings = ["overridden by --draft: " + e for e in overridable] + warnings
    if errors:
        return 1, errors, warnings, info, None
    pandoc = config.get("tools", {}).get("pandoc") or shutil.which("pandoc")
    if not pandoc:
        return 1, ["pandoc not found: install it or set [tools] pandoc in paper.toml"], warnings, info, None
    build_dir = md_path.parent / "build"
    build_dir.mkdir(exist_ok=True)
    prepared = normalize_locators(strip_comments(text))
    if draft and drafts:
        prepared = mark_drafts(prepared, paper.get("draft_notice") or DRAFT_NOTICE)
    suffix = ".DRAFT.docx" if draft and drafts else ".docx"
    out = Path(output) if output else build_dir / (md_path.stem + suffix)
    with tempfile.TemporaryDirectory() as tmp:
        source = (build_dir if keep else Path(tmp)) / (md_path.stem + ".normalized.md")
        source.write_text(prepared, encoding="utf-8")
        proc = run(pandoc_command(pandoc, source, out, config), capture_output=True, text=True)
    noise = [l for l in (proc.stdout + proc.stderr).splitlines()
             if l.strip() and not l.startswith("zotero-live-citations")]
    if proc.returncode != 0:
        return 1, ["pandoc failed:"] + noise, warnings, info, None
    warnings += noise  # e.g. "@key not in Zotero" from the filter
    docx_errors, docx_warnings = inspect_docx(out, prepared)
    warnings += docx_warnings
    if not docx_errors:
        info.append("docx: every citation is a Zotero field")
    return (1 if docx_errors else 0), docx_errors, warnings, info, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("dir", nargs="?", default=".")
    p = sub.add_parser("check"); p.add_argument("file"); p.add_argument("--offline", action="store_true")
    p = sub.add_parser("build"); p.add_argument("file"); p.add_argument("--draft", action="store_true")
    p.add_argument("-o", "--output")
    p.add_argument("--keep", action="store_true", help="keep build/<name>.normalized.md for debugging")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # python -I ignores PYTHONUTF8; cp1252 consoles choke on names
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    if args.cmd == "init":
        for msg in cmd_init(args.dir):
            print(msg)
        return 0
    if args.cmd == "check":
        path = Path(args.file)
        config = load_config(path.parent)
        style = config.get("paper", {}).get("csl_style", "apa")
        errors, warnings, info = run_check(path.read_text(encoding="utf-8"), style, args.offline,
                                           library=config.get("zotero", {}).get("library"))
        report(errors, warnings, info)
        print("check: %d errors, %d warnings" % (len(errors), len(warnings)))
        return 1 if errors else 0
    code, errors, warnings, info, out = cmd_build(args.file, args.draft, args.output, keep=args.keep)
    report(errors, warnings, info)
    if out is None:
        print("build refused")
    else:
        print("built %s%s" % (out, " (with errors, see above)" if code else ""))
    return code


def report(errors, warnings, info):
    for e in errors:
        print("ERROR  " + e)
    for w in warnings:
        print("WARN   " + w)
    for i in info:
        print("OK     " + i)


if __name__ == "__main__":
    sys.exit(main())
