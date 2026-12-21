#!/usr/bin/env python3
"""
build.py: render nbtf-archive/*.md into a static site in site/.

A small, unbranded stand-in for the production renderer. It keeps the same
interface the rest of the pipeline uses (ARCHIVE, parse_issue, display_title)
so validate-incoming.yml can confirm the site builds and send_weekly.py can
build the digest. Standard library only.

  python3 build.py            # writes site/index.html, site/archive.html,
                              # site/issues/<slug>.html and site/feed.xml
"""
import datetime
import html
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "nbtf-archive"
SITE = ROOT / "site"
SITE_URL = os.environ.get("NBTF_SITE_URL", "https://example.com").rstrip("/")
PUBLICATION = os.environ.get("NBTF_PUBLICATION", "Threat Feed")

SECTOR_NAMES = {"bfsi": "BFSI", "ci": "Critical Infrastructure", "govdef": "Government and Defence",
                "health": "Healthcare", "edu": "Education"}
TYPE_LABELS = {"weekly": "Weekly Brief", "ai": "AI Threat Watch"}


def classify(filename):
    """(type, date, type_label) from a filename; mirrors scripts/validate_issue.py."""
    stem = Path(filename).stem
    m = re.match(r"ai-watch-(\d{4}-\d{2}-\d{2})$", stem)
    if m:
        return "ai", parse_date(m.group(1)), TYPE_LABELS["ai"]
    m = re.match(r"sector-([a-z]+)-(\d{4}-\d{2}-\d{2})$", stem)
    if m and m.group(1) in SECTOR_NAMES:
        return "sector", parse_date(m.group(2)), f"{SECTOR_NAMES[m.group(1)]} Sector Edition"
    m = re.match(r"(?:weekly-)?(\d{4}-\d{2}-\d{2})$", stem)
    if m:
        return "weekly", parse_date(m.group(1)), TYPE_LABELS["weekly"]
    raise ValueError(f"unrecognised issue filename: {filename}")


def parse_date(s):
    return datetime.date.fromisoformat(s)


def severity_from_text(text):
    scores = [float(x) for x in re.findall(r"(?i)CVSS(?:\s*v[34](?:\.\d)?)?\s*([0-9]{1,2}(?:\.[0-9])?)", text)]
    if not scores:
        return None
    top = max(scores)
    return "crit" if top >= 9 else "high" if top >= 7 else "med" if top >= 4 else "low"


LABEL_RE = re.compile(r"(?i)^\*\*(why it matters|what to do|action|source|exposed in india|the takeaway)")


def extract_stories(raw):
    """Each bold heading line (numbered or not) starts a story; body lines follow it."""
    stories, cur = [], None

    def close():
        if cur:
            body = " ".join(cur["body"]).strip()
            desc = re.split(r"(?i)\b(?:Action|Source)\s*:", body)[0].strip()
            stories.append({"title": cur["title"], "body": body, "card_desc": desc,
                            "severity": severity_from_text(cur["title"] + " " + body)})

    for line in raw.split("\n"):
        s = line.strip()
        if not s or s.startswith("# "):
            continue
        if s == "---" or s.startswith("## "):
            close()
            cur = None
            continue
        m = re.match(r"^\*\*(?:\d+\.\s+)?(.+?)\*\*[.:]?$", s)
        if m and not LABEL_RE.match(s):
            close()
            cur = {"title": m.group(1).rstrip("."), "body": []}
        elif cur is not None:
            cur["body"].append(s.replace("**", ""))
    close()
    return stories


def parse_issue(path):
    path = Path(path)
    raw = path.read_text(encoding="utf-8")
    itype, date, type_label = classify(path.name)
    lines = raw.split("\n")
    masthead = next((l[2:].strip() for l in lines if l.startswith("# ")), PUBLICATION)
    standfirst = next((l.strip().strip("*").strip() for l in lines
                       if re.match(r"^\s*\*[^*].+\*\s*$", l)), "")
    sub = next((l[3:].strip() for l in lines if l.startswith("## ")), "")
    return {
        "slug": path.stem, "type": itype, "type_label": type_label, "date": date,
        "date_disp": f"{date.day} {date:%B %Y}" if itype != "sector" else f"{date:%B %Y}",
        "masthead": masthead, "sub": sub, "standfirst": standfirst,
        "stories": extract_stories(raw), "raw": raw,
    }


def display_title(issue):
    if issue["type"] == "sector":
        return f"{issue['type_label']}, {issue['date_disp']}"
    return f"{issue['type_label']}, {issue['date_disp']}"


def inline(text):
    t = html.escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
    return t


def render_body(raw):
    out, para = [], []

    def flush():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    for line in raw.split("\n"):
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("# "):
            continue
        elif s.startswith("## "):
            flush()
            out.append(f"<h2>{inline(s[3:])}</h2>")
        elif s == "---":
            flush()
            out.append("<hr>")
        else:
            para.append(s)
    flush()
    return "\n".join(out)


CSS = ("body{font:17px/1.6 system-ui,sans-serif;max-width:760px;margin:0 auto;padding:24px;color:#1b1f24}"
       "a{color:#0a58ca}h1{line-height:1.15}.meta{color:#5b6470;font-size:14px}"
       "li{margin:0 0 10px}nav a{margin-right:16px}")


def page(title, body):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{CSS}</style>"
            f'<link rel="alternate" type="application/rss+xml" href="/feed.xml"></head><body>'
            f'<nav><a href="/">Latest</a><a href="/archive.html">Archive</a><a href="/feed.xml">RSS</a></nav>'
            f"{body}</body></html>")


def rss(issues):
    items = "".join(
        f"<item><title>{html.escape(display_title(i))}</title>"
        f"<link>{SITE_URL}/issues/{i['slug']}.html</link><guid>{SITE_URL}/issues/{i['slug']}.html</guid>"
        f"<pubDate>{datetime.datetime.combine(i['date'], datetime.time()).strftime('%a, %d %b %Y 00:00:00 +0000')}</pubDate>"
        f"<description>{html.escape(i['standfirst'])}</description></item>" for i in issues[:30])
    return (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
            f"<title>{html.escape(PUBLICATION)}</title><link>{SITE_URL}/</link>"
            f"<description>{html.escape(PUBLICATION)}</description>{items}</channel></rss>")


def build():
    issues = sorted((parse_issue(p) for p in ARCHIVE.glob("*.md")), key=lambda i: (i["date"], i["slug"]), reverse=True)
    (SITE / "issues").mkdir(parents=True, exist_ok=True)
    for i in issues:
        body = (f'<p class="meta">{html.escape(i["type_label"])} · {i["date_disp"]}</p>'
                f"<h1>{html.escape(i['masthead'])}</h1>{render_body(i['raw'])}")
        (SITE / "issues" / f"{i['slug']}.html").write_text(page(display_title(i), body), encoding="utf-8")
    listing = "".join(f'<li><a href="/issues/{i["slug"]}.html">{html.escape(display_title(i))}</a>'
                      f'<br><span class="meta">{html.escape(i["standfirst"][:180])}</span></li>' for i in issues)
    latest = issues[0] if issues else None
    home = (f"<h1>{html.escape(PUBLICATION)}</h1>"
            + (f'<h2><a href="/issues/{latest["slug"]}.html">{html.escape(display_title(latest))}</a></h2>'
               f"<p>{html.escape(latest['standfirst'])}</p>" if latest else "<p>No issues yet.</p>")
            + f"<h2>Recent</h2><ul>{listing}</ul>")
    (SITE / "index.html").write_text(page(PUBLICATION, home), encoding="utf-8")
    (SITE / "archive.html").write_text(page(f"Archive | {PUBLICATION}", f"<h1>Archive</h1><ul>{listing}</ul>"), encoding="utf-8")
    (SITE / "feed.xml").write_text(rss(issues), encoding="utf-8")
    print(f"built {len(issues)} issue(s) into {SITE}")
    return issues


if __name__ == "__main__":
    build()
