#!/usr/bin/env python3
"""
normalize_standfirst.py — auto-repair wrapped standfirsts before validation.

The writer agent sometimes emits the italic standfirst as a hard-wrapped multi-line
paragraph. validate_issue.py requires it to match, on a single physical line:

    ^\\s*\\*[^*].+\\*\\s*$

This collapses such a wrapped paragraph into one physical line so a formatting
drift never blocks a run. It only repairs formatting; it never invents a
standfirst. If the closing '*' is missing entirely, this makes no change and
validation still (correctly) fails.

Idempotent: running on an already-valid file changes nothing.

Usage: python3 normalize_standfirst.py <file.md> [<file.md> ...]
Exit 0 always (best-effort repair; validate_issue.py remains the gate).
"""
import sys
import re

# Mirror of validate_issue.py's standfirst check.
STANDFIRST_RE = re.compile(r"^\s*\*[^*].+\*\s*$")


def normalize(text: str) -> str:
    lines = text.split("\n")
    n = len(lines)

    # If a valid single-line standfirst already exists anywhere, do nothing.
    for line in lines:
        if STANDFIRST_RE.match(line):
            return text

    # Find the first paragraph whose first non-blank line opens with a single
    # '*' (italic), not '**' (bold). Collapse it if it spans multiple lines
    # and ends with '*'.
    i = 0
    while i < n:
        stripped = lines[i].lstrip()
        if stripped.startswith("*") and not stripped.startswith("**"):
            # Gather this paragraph up to the next blank line or EOF.
            start = i
            end = i
            while end < n and lines[end].strip() != "":
                end += 1

            para = " ".join(seg.strip() for seg in lines[start:end])
            para = re.sub(r"\s+", " ", para).strip()

            # Only rewrite if the collapsed result is a valid standfirst.
            if STANDFIRST_RE.match(para):
                new_lines = lines[:start] + [para] + lines[end:]
                return "\n".join(new_lines)
            # First italic paragraph can't be made valid; leave file untouched.
            return text
        i += 1

    return text


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: normalize_standfirst.py <file.md> [<file.md> ...]")
        return 0
    for path in sys.argv[1:]:
        if not path.endswith(".md"):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                original = f.read()
        except FileNotFoundError:
            print(f"skip (not found): {path}")
            continue
        fixed = normalize(original)
        if fixed != original:
            with open(path, "w", encoding="utf-8") as f:
                f.write(fixed)
            print(f"normalized standfirst: {path}")
        else:
            print(f"no change: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
