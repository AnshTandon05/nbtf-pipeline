"""
email_gen.py: the weekly digest email (unbranded).

Public API, used by send_weekly.py:
  pick_this_week(issues, now=None, window_days=7) -> (weekly|None, ai|None, sector|None)
  render_digest(weekly, ai, sector=None, *, site_url, date_disp) -> html str
  issue_url(issue, site_url=SITE_URL) -> str

Table-based with inline styles so it survives email clients. Each section leads
with one story summarised, followed by headline links for the rest.
"""
import datetime
import html as _html
import os

SITE_URL = os.environ.get("NBTF_SITE_URL", "https://example.com").rstrip("/")
PUBLICATION = os.environ.get("NBTF_PUBLICATION", "Threat Feed")
# Commercial email needs a physical postal address in every message. Set it as an env var / secret.
ADDRESS_LINE = os.environ.get("NBTF_POSTAL_ADDRESS", "YOUR_POSTAL_ADDRESS")
SEV = {"crit": ("CRITICAL", "#C62828"), "high": ("HIGH", "#B45309"), "med": ("MEDIUM", "#1D4ED8"), "low": ("LOW", "#4B5563")}


def _dedash(s):
    """House rule: no em or en dashes in the email."""
    for d in ("\u2014", "\u2013"):
        s = (s or "").replace(" " + d + " ", " - ").replace(d, "-")
    return s


def _esc(s):
    return _html.escape(_dedash(s or ""))


def _summary(story, n=170):
    t = (story.get("card_desc") or "").strip().replace("\n", " ")
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(".,;") + "\u2026"


def pick_this_week(issues, now=None, window_days=7):
    now = now or datetime.date.today()
    cutoff = now - datetime.timedelta(days=window_days)

    def latest(t):
        cand = [i for i in issues if i.get("type") == t and cutoff <= i["date"] <= now]
        return max(cand, key=lambda x: x["date"]) if cand else None

    return latest("weekly"), latest("ai"), latest("sector")


def issue_url(issue, site_url=SITE_URL):
    return f"{site_url}/issues/{issue['slug']}.html"


def _section(issue, kicker, site_url):
    stories = issue.get("stories", [])
    lead = stories[0] if stories else None
    rows = []
    if lead:
        sev = SEV.get(lead.get("severity"))
        badge = (f'<span style="font:700 11px sans-serif;color:{sev[1]}">{sev[0]}</span><br>' if sev else "")
        rows.append(f'<tr><td style="padding:0 0 12px">{badge}<b style="font:600 17px sans-serif">{_esc(lead["title"])}</b>'
                    f'<p style="margin:6px 0 0;font:15px/1.5 sans-serif;color:#374151">{_esc(_summary(lead))}</p></td></tr>')
    for st in stories[1:4]:
        rows.append(f'<tr><td style="padding:4px 0;font:15px sans-serif">&bull; {_esc(st["title"])}</td></tr>')
    url = issue_url(issue, site_url)
    return (f'<tr><td style="padding:24px 28px;border-top:1px solid #E5E7EB">'
            f'<p style="margin:0 0 8px;font:700 12px sans-serif;letter-spacing:.08em;color:#6B7280">{_esc(kicker)}</p>'
            f'<table width="100%" cellpadding="0" cellspacing="0">{"".join(rows)}</table>'
            f'<a href="{url}" style="display:inline-block;margin-top:14px;padding:10px 18px;background:#111827;color:#fff;'
            f'border-radius:6px;font:600 14px sans-serif;text-decoration:none">Read the issue</a></td></tr>')


def render_digest(weekly, ai, sector=None, *, site_url=SITE_URL, date_disp=None):
    parts = [_section(weekly, "WEEKLY BRIEF", site_url), _section(ai, "AI THREAT WATCH", site_url)]
    if sector:
        parts.append(_section(sector, sector.get("type_label", "SECTOR EDITION").upper(), site_url))
    return (f'<!doctype html><html><body style="margin:0;background:#F3F4F6">'
            f'<table width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px">'
            f'<table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;background:#fff;border-radius:8px">'
            f'<tr><td style="padding:24px 28px;background:#111827;color:#fff;border-radius:8px 8px 0 0">'
            f'<b style="font:700 20px sans-serif">{_esc(PUBLICATION)}</b><br>'
            f'<span style="font:14px sans-serif;color:#D1D5DB">{_esc(date_disp or "")}</span></td></tr>'
            f'{"".join(parts)}'
            f'<tr><td style="padding:20px 28px;font:12px/1.5 sans-serif;color:#6B7280;border-top:1px solid #E5E7EB">'
            f'{_esc(ADDRESS_LINE)}<br><a href="{{$unsubscribe}}" style="color:#6B7280">Unsubscribe</a></td></tr>'
            f"</table></td></tr></table></body></html>")
