# Smart Info Encyclopedia

A bilingual Arabic/English knowledge website built with plain HTML, CSS, and JavaScript.

## Deployment

- Hosting: Cloudflare Pages
- Production project URL: https://smartinfo-mtg.pages.dev/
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

## Local preview

Open `index.html` in a modern browser. The site currently has no build step or package installation requirement.

## Publishing

Cloudflare Pages is connected to the `main` branch. Updates committed to that branch can trigger a new deployment according to the Pages project settings.
