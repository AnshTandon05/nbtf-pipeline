# nbtf-pipeline

The publishing pipeline behind [an India-first threat intelligence publication](https://threatfeed.niradnetworks.com). Issues are written by an AI agent, checked, gated, approved by one person, and then deployed and emailed automatically.

**Results:** 520 subscribers and 60+ issues across three editions in the first 13 weeks.

This repo is a clean, public version of the pipeline. It has the validation, gating, deploy and digest layers, three sample issues and an unbranded build script. It doesn't include the writer agent or any real issue content.

## Credit

The writer agent, **Prahari**, is Ajay's work and isn't included here. It researches the week's disclosures and drafts each issue. I built everything after the draft: validation, the pull-request gate, the deploy and the weekly digest.

## How a draft gets to readers

```mermaid
flowchart LR
  A[Writer agent drafts issue] --> B[Review against the checklist]
  B -->|fails| A
  B --> C[Commit to incoming]
  C --> D[Action: normalise + validate_issue.py + test build]
  D -->|fails| X[Blocked: no PR]
  D --> E[PR incoming → main<br/>Cloudflare preview link]
  E --> F{One human approval}
  F -->|merge| G[main deploys to Cloudflare Pages<br/>RSS updates]
  G --> H[Monday: strict-AND digest email]
```

### 1. Review before commit

Every draft is reviewed against a fixed checklist before it is committed, and goes back to the writer when a check fails:

- every claim has a cited source;
- CVE IDs, version numbers and dates are correct;
- the story is relevant to Indian organisations;
- the issue follows the publication's fixed format (what happened, why it matters for India, the action to take, sources).

### 2. The gate on `incoming` (this repo)

Drafts land on the `incoming` branch, never on `main`. [`validate-incoming.yml`](.github/workflows/validate-incoming.yml) runs on every push to `incoming`:

1. [`scripts/normalize_standfirst.py`](scripts/normalize_standfirst.py) rejoins a standfirst the agent hard-wrapped over several lines. It only fixes formatting and never writes content.
2. [`scripts/validate_issue.py`](scripts/validate_issue.py) blocks the issue if any check fails:
   - the filename matches an issue type (weekly, AI Threat Watch, or a sector key);
   - no internal codename appears in public content;
   - there is a standfirst;
   - every threat item names a source;
   - CVSS scores are numbers between 0.0 and 10.0;
   - no placeholders (`TODO`, `[CVE HERE]` and similar);
   - no banned marketing phrases.
3. `build.py` must build the site with the new file in place.
4. Only then does the Action open (or update) a pull request from `incoming` to `main`.

### 3. One human approval

Cloudflare Pages posts a preview link on the pull request. A person reads the rendered issue and merges. Nothing reaches `main`, the site, RSS or email without that merge.

### 4. Deploy

Merging to `main` deploys to Cloudflare Pages. See [docs/cloudflare-pages.md](docs/cloudflare-pages.md).

### 5. The weekly digest

[`send_weekly.py`](send_weekly.py) runs every Monday from [`weekly-email.yml`](.github/workflows/weekly-email.yml):

- **Strict-AND gate.** It sends only if both this week's Weekly Brief and this week's AI Threat Watch exist. If either is missing it logs why and exits cleanly. A skipped week is a valid outcome, not a failure.
- **Link check.** Every button must point at an issue that exists in `nbtf-archive/`, or nothing is sent.
- **Dry run by default.** Scheduled runs only build the email and upload it as an artifact. Real sends need the repo variable `NBTF_SEND=true`, and manual runs also need `dry_run` unticked.

## Branch model

| Branch | Who writes to it | What happens |
|---|---|---|
| `incoming` | the writer agent | validation runs, and a PR to `main` opens if it passes |
| `main` | merge only, after one approval | deploys the site and feeds the digest |

## Run it locally

```sh
python scripts/validate_issue.py          # checks every file in nbtf-archive/
python build.py                           # writes site/
python send_weekly.py                     # dry run: writes digest_out.html
python -m unittest discover tests -v
```

Standard library only, Python 3.12. Copy `.env.example` for the variables. MailerLite keys go in GitHub Actions secrets, never in the repo.

## Issue format

Filenames set the type and date: `2026-12-11.md` (weekly), `ai-watch-2026-12-10.md`, `sector-bfsi-2026-12-01.md` (keys `bfsi ci govdef health edu`). The three files in `nbtf-archive/` are fictional samples that pass the validator.

## Licence

MIT. See [LICENSE](LICENSE).
