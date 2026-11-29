# Smart Info Encyclopedia

A bilingual Arabic/English knowledge website built with plain HTML, CSS, and JavaScript.

## Deployment

- Hosting: Cloudflare Pages
- Primary custom domain: https://smartinfo.muntasiron.com/
- Cloudflare Pages fallback URL: https://smartinfo-mtg.pages.dev/
- Main entry: `index.html`

## Project files

- `index.html` — homepage, categories, article content, live search suggestions, language switch, and persistent light/dark theme.
- `favicon.svg` — site icon.
- `404.html` — not-found page.
- `privacy.html` — privacy policy.
- `terms.html` — terms of use.
- `robots.txt` — crawler rules and sitemap location.
- `sitemap.xml` — canonical public pages for search engines.
- `_redirects` — clean routes for legal pages.

## Automated bilingual publishing

Publishing is scheduled daily; content updates can trigger Cloudflare Pages redeployment.


- Workflow: `.github/workflows/auto-publish.yml` (daily at 06:00 UTC / 09:00 Saudi time, plus manual dispatch).
- Generator: `scripts/generate_articles.py`.
- Article store: `content/articles.json`; duplicate registry: `content/seen.json`.
- Sources currently monitored: NASA, World Health Organization, and Google AI RSS feeds.
- The generator creates Arabic and English versions, checks required fields and minimum article length, retains the original source link, and stops safely when the source or generated draft fails validation.
- The website loads generated articles that pass the automated validation checks from `content/articles.json`; this is an automated quality gate, not a human editorial review. The site remains readable if the publishing workflow is unavailable.
- Required GitHub Actions repository secret: `GEMINI_API_KEY`. Optional repository variable: `GEMINI_MODEL` (defaults to `gemini-3.8-flash` when available).
- Without `GEMINI_API_KEY`, scheduled runs intentionally skip publishing; no key is embedded in the repository. API free-tier quotas and model availability are controlled by Google and may change.
- The workflow commits content to `main`, which can trigger the connected Cloudflare Pages deployment.

## Local preview

Open `index.html` in a modern browser. The site currently has no build step or package installation requirement.

## Publishing

Cloudflare Pages is connected to the `main` branch. Updates committed to that branch can trigger a new deployment according to the Pages project settings.

