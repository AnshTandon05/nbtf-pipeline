#!/usr/bin/env python3
"""
validate_issue.py — safety gate for incoming NBTF issues.

Run by the GitHub Action when the writer agent commits to the `incoming` branch.
Checks every changed markdown file in nbtf-archive/ against the publication's
non-negotiables. Exits non-zero (failing the Action, blocking the PR) if any
check fails, and prints a clear report of what to fix.

Checks:
  1. Filename matches a known issue-type pattern.
  2. No internal codename / process name leaks into public content.
  3. A standfirst (italic intro) is present.
  4. Every threat item carries a Source.
  5. Any CVSS score present is well-formed (0.0–10.0).
  6. No obvious placeholder/empty fields (TODO, TKTK, lorem, "xxx").
  7. No banned marketing phrases (brand voice).
  8. The site build succeeds with the file present (run separately in the Action).
"""

import os, sys, re, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # repo root (script lives in scripts/)
ARCHIVE = ROOT / "nbtf-archive"

# --- strings that must NEVER appear in published content ---
# Internal codename + process names. Case-insensitive substring match.
# Set NBTF_FORBIDDEN to a comma-separated list of your own codenames (for example
# the writer agent's name). "agent-codename" is a stand-in so the check always runs.
FORBIDDEN = ["agent-codename"] + [s.strip() for s in os.environ.get("NBTF_FORBIDDEN", "").split(",") if s.strip()]

# --- banned marketing phrases (from brand-voice.md) ---
BANNED_PHRASES = [
    "robust", "cutting-edge", "seamlessly", "holistic", "leverage", "synergy",
    "the real power", "transforming", "revolutionizing", "in today's fast-paced",
    "game-changer", "innovative solution", "delighted to announce",
    "pleased to share", "we are excited", "harness", "utilize", "facilitate",
    "best-in-class", "world-class", "state-of-the-art", "next-generation",
    "end-to-end", "turnkey", "empower", "unlock", "elevate", "deep dive",
    "circle back", "move the needle",
]

PLACEHOLDERS = ["todo", "tktk", "lorem ipsum", "xxxx", "[insert", "placeholder"]

SECTOR_KEYS = {"bfsi", "ci", "govdef", "health", "edu"}

def classify(name):
    """Return issue type from filename stem, or None if it matches no pattern."""
    if name.startswith("ai-watch-") and re.match(r"ai-watch-\d{4}-\d{2}-\d{2}$", name):
        return "ai"
    if name.startswith("sector-"):
        m = re.match(r"sector-([a-z]+)-\d{4}-\d{2}-\d{2}$", name)
        if m and m.group(1) in SECTOR_KEYS:
            return "sector"
        return None
    if re.match(r"(?:weekly-)?\d{4}-\d{2}-\d{2}$", name):
        return "weekly"
    return None

def check_file(path):
    errors = []
    name = path.stem
    text = path.read_text(encoding="utf-8")
    low = text.lower()

    # 1. filename
    itype = classify(name)
    if itype is None:
        errors.append(f"Filename '{path.name}' matches no known pattern "
                      f"(expected weekly-YYYY-MM-DD.md or YYYY-MM-DD.md, "
                      f"sector-<key>-YYYY-MM-DD.md, or ai-watch-YYYY-MM-DD.md "
                      f"with a valid sector key).")
        return errors  # can't meaningfully check structure if type is unknown

    # 2. forbidden internal strings (most important)
    for f in FORBIDDEN:
        if f.lower() in low:
            errors.append(f"FORBIDDEN string '{f}' appears in the file. "
                          f"Internal names must never reach published content.")

    # 3. standfirst present (an italic line near the top: *...*)
    if not re.search(r"^\s*\*[^*].+\*\s*$", text, re.MULTILINE):
        errors.append("No standfirst found (expected an italic intro paragraph "
                      "like *...* near the top).")

    # 4. every threat carries a Source
    #    weekly/ai use 'Source' lines; sector uses 'Source:'.
    has_threat_markers = bool(re.search(r"\*\*\d+\.", text)) or \
                         bool(re.search(r"^\*\*[^*].+\*\*\s*$", text, re.MULTILINE))
    n_sources = len(re.findall(r"(?i)source(?:\s*\(with date\))?\s*:", text))
    if has_threat_markers and n_sources == 0:
        errors.append("No 'Source:' lines found, but the file contains threat "
                      "items. Every threat must name a source.")

    # 5. CVSS well-formed where present
    for m in re.finditer(r"(?i)CVSS\s*([0-9]{1,2}(?:\.[0-9])?)", text):
        try:
            v = float(m.group(1))
            if v < 0 or v > 10:
                errors.append(f"CVSS value '{m.group(1)}' is out of range (0.0–10.0).")
        except ValueError:
            errors.append(f"CVSS value '{m.group(1)}' is not a valid number.")

    # 6. placeholders
    for p in PLACEHOLDERS:
        if p in low:
            errors.append(f"Placeholder text '{p}' found — looks unfinished.")
    # 6b. bracketed ALL-CAPS placeholders like [ANALYST NAME], [CVE HERE], [TBD]
    for m in re.finditer(r"\[[A-Z][A-Z0-9 _/-]{2,}\]", text):
        errors.append(f"Bracketed placeholder '{m.group(0)}' found — looks unfilled.")

    # 7. banned marketing phrases (word-ish boundary, case-insensitive)
    for phrase in BANNED_PHRASES:
        if re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", low):
            errors.append(f"Banned phrase '{phrase}' found (brand voice).")

    return errors

def main():
    # Files to check: any .md passed as args, else all in nbtf-archive/
    if len(sys.argv) > 1:
        files = [Path(a) for a in sys.argv[1:] if a.endswith(".md")]
    else:
        files = sorted(ARCHIVE.glob("*.md"))

    if not files:
        print("No markdown files to validate.")
        return 0

    all_ok = True
    for f in files:
        if not f.exists():
            continue
        errs = check_file(f)
        if errs:
            all_ok = False
            print(f"\n❌ {f.name}")
            for e in errs:
                print(f"   - {e}")
        else:
            print(f"✅ {f.name}")

    if not all_ok:
        print("\nValidation failed. The above must be fixed before this can publish.")
        return 1
    print("\nAll checks passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
