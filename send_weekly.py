#!/usr/bin/env python3
"""
NBTF weekly digest sender — run by GitHub Actions every Monday 09:00 IST.

Gate: strict AND. Sends ONLY if BOTH this week's Weekly Brief AND this week's
AI Threat Watch exist in nbtf-archive/ within the lookback window. If either is
missing, logs the reason and EXITS 0 (a skip is a valid outcome, not a failure).

Requires env:
  MAILERLITE_API_KEY   - API token (GitHub secret)
  MAILERLITE_GROUP_ID  - subscriber group to send to
  NBTF_FROM_EMAIL      - verified sender address
Optional env:
  NBTF_DRY_RUN          - dry run unless set to 0: build + log, do NOT create/send the campaign
  NBTF_WINDOW_DAYS=7    - lookback window
  NBTF_FROM_NAME        - sender name (default: the publication name)
"""
import os, sys, json, datetime, urllib.request, urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build
from email_gen import render_digest, pick_this_week, issue_url, SITE_URL, PUBLICATION

ML_API = "https://connect.mailerlite.com/api"

def log(msg): print(f"[nbtf-weekly] {msg}", flush=True)

def load_issues():
    files = sorted(build.ARCHIVE.glob("*.md"))
    issues = [build.parse_issue(f) for f in files]
    for i in issues:
        i["display_title"] = build.display_title(i)
    return issues

def ml_request(method, path, api_key, payload=None):
    url = f"{ML_API}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {api_key}")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode()
            return r.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()}

def verify_issue_urls(issues_to_link):
    """Verify each linked issue corresponds to a real file in nbtf-archive/.
    The site is built from that archive, so a slug that exists there is
    guaranteed to publish at /issues/<slug>.html. This is more reliable than an
    HTTP check (Cloudflare bot-protection 403s automated requests). Returns a
    list of (label, url, reason) for any broken link; empty = all good."""
    bad = []
    for label, issue in issues_to_link:
        if not issue:
            continue
        slug = (issue.get("slug") or "").strip()
        if not slug:
            bad.append((label, "(no url)", "empty slug"))
            continue
        src = build.ARCHIVE / f"{slug}.md"
        url = issue_url(issue)
        if not src.exists():
            bad.append((label, url, f"no source file {src.name} in nbtf-archive/"))
    return bad

def main():
    window = int(os.environ.get("NBTF_WINDOW_DAYS", "7"))
    dry = os.environ.get("NBTF_DRY_RUN", "1") != "0"  # dry run unless explicitly switched off
    today = datetime.date.today()
    log(f"run date {today} (window {window}d, dry_run={dry})")

    issues = load_issues()
    weekly, ai, sector = pick_this_week(issues, now=today, window_days=window)

    # --- strict AND gate (Weekly + AI Watch only; Sector never gates) ---
    missing = []
    if not weekly: missing.append("Weekly Brief")
    if not ai:     missing.append("AI Threat Watch")
    if missing:
        log(f"SKIP - not sending. Missing this week: {', '.join(missing)}.")
        log("This is a valid skip (strict-AND gate). No email sent.")
        return 0  # green run, not a failure

    log(f"both live: weekly={weekly['slug']} ({weekly['date']}), ai={ai['slug']} ({ai['date']})")
    if sector:
        log(f"sector also live, including: {sector['slug']} ({sector['date']})")
    else:
        log("no sector edition in window - sending 2-section digest")

    # verify every button link resolves before we mail dead links to subscribers
    to_link = [("Weekly Brief", weekly), ("AI Threat Watch", ai), ("Sector Edition", sector)]
    bad = verify_issue_urls(to_link)
    if bad:
        for label, url, status in bad:
            log(f"BROKEN LINK - {label}: {url} -> {status}")
        log("ABORT - one or more issue links do not resolve. No email sent.")
        return 1  # real failure: we will NOT mail dead buttons

    log("all issue links verified against nbtf-archive/")
    date_disp = weekly.get("date_disp", "")
    html = render_digest(weekly, ai, sector, site_url=SITE_URL, date_disp=date_disp)
    subject = f"{PUBLICATION} - {date_disp}"
    log(f"digest built: {len(html)} bytes, subject: {subject!r}")

    if dry:
        open("digest_out.html", "w", encoding="utf-8").write(html)
        log("DRY RUN — wrote digest_out.html, no campaign created/sent.")
        return 0

    api_key = os.environ.get("MAILERLITE_API_KEY")
    group_id = os.environ.get("MAILERLITE_GROUP_ID")
    if not api_key or not group_id:
        log("ERROR — MAILERLITE_API_KEY / MAILERLITE_GROUP_ID not set.")
        return 1

    # create campaign (payload verified against connect.mailerlite.com/api/campaigns)
    from_email = os.environ.get("NBTF_FROM_EMAIL")
    if not from_email:
        log("ERROR — NBTF_FROM_EMAIL not set.")
        return 1
    status, resp = ml_request("POST", "/campaigns", api_key, {
        "name": f"NBTF Weekly Digest {date_disp}",
        "type": "regular",
        "emails": [{
            "subject": subject,
            "from_name": os.environ.get("NBTF_FROM_NAME", PUBLICATION),
            "from": from_email,
            "reply_to": from_email,
            "content": html,
        }],
        "groups": [str(group_id)],
    })
    if status not in (200, 201):
        log(f"ERROR creating campaign: {status} {resp}")
        return 1
    campaign_id = resp.get("data", {}).get("id")
    log(f"campaign created: {campaign_id}")

    # schedule/send immediately
    status, resp = ml_request("POST", f"/campaigns/{campaign_id}/schedule", api_key,
                              {"delivery": "instant"})
    if status not in (200, 201):
        log(f"ERROR sending campaign: {status} {resp}")
        return 1
    log(f"campaign sent: {campaign_id}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
