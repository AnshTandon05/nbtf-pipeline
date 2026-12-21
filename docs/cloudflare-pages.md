# Cloudflare Pages setup

The site is a static build, so Pages only needs a build command and an output folder.

| Setting | Value |
|---|---|
| Production branch | `main` |
| Build command | `python3 build.py` |
| Build output directory | `site` |
| Environment variables | `NBTF_SITE_URL` (your domain), `NBTF_PUBLICATION` (the name shown on the site), `PYTHON_VERSION=3.12` |
| Preview deployments | On for all non-production branches |

Pages builds a preview for every pull request and posts the link on it. That preview is what gets reviewed before merging `incoming` into `main`. Merging to `main` deploys the live site.

To add a custom domain, use Pages → Custom domains, then point a CNAME at `<project>.pages.dev`.
