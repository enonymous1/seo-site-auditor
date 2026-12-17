# seo-site-auditor

Self-hosted technical and on-page SEO crawler: Flask + Jinja2 UI, SQLite
history, Docker deployment, and a headless CLI for CI. It crawls a site you
own (or have permission to audit) politely: robots.txt respected by
default, identifying User-Agent, crawl-delay honoured, HTTP 429 aborts the
crawl, and reports 43 severity-ranked checks with evidence and a
plain-language fix hint for each finding.

**Live demo (frozen, fictional seeded data, view-only):**
https://enonymous1.github.io/seo-site-auditor/

> Scope, honestly: this is a technical/on-page auditor. It has **no
> backlink index, no keyword search volume, and no SERP rank tracking**:
> that data requires a paid API (e.g. DataForSEO) and is deliberately out
> of scope. It does not render JavaScript and does not measure Core Web
> Vitals; pair it with Lighthouse for per-page lab performance.

## Screenshots

Captured from the same seeded fictional demo data as the frozen Pages site
(Playwright device-descriptor emulation, not real devices; see
`screenshots/manifest.json`).

| Desktop light | Desktop dark |
| --- | --- |
| ![Desktop light](screenshots/desktop-light.png) | ![Desktop dark](screenshots/desktop-dark.png) |

| Run detail (dark) | Theme menu (dark) |
| --- | --- |
| ![Run detail dark](screenshots/run-detail-dark.png) | ![Theme menu dark](screenshots/theme-menu-dark.png) |

| Mobile light (Pixel 7 emulation) | Mobile dark (Pixel 7 emulation) |
| --- | --- |
| ![Mobile light](screenshots/mobile-light.png) | ![Mobile dark](screenshots/mobile-dark.png) |

| Research page (dark) | Research page (light) |
| --- | --- |
| ![Research page dark](screenshots/research-dark.png) | ![Research page light](screenshots/research-light.png) |

| Research page mobile (Pixel 7 emulation, dark) | |
| --- | --- |
| ![Research page mobile dark](screenshots/research-mobile-dark.png) | |

## Quick start (local, easiest)

Windows: double-click `start.bat` in the repo folder. macOS/Linux:
run `./start.sh`. On first run the script creates `.venv` and
installs the package (progress shown in the window); after that it
just starts the server and opens your browser at the bound URL
(http://127.0.0.1:8765/ unless that port is busy, in which case it
probes upward and opens the port it actually got). Close the window
or press Ctrl+C to stop. Audit history persists in
`seo-auditor.sqlite3` in the repo folder, and first run seeds four
clearly-labelled fictional demo audits so the UI is not empty (see
the Docker section below for what they are). An existing database is
never reseeded or modified. Python 3.11 or newer must be installed;
the script says so and pauses if it cannot find it.

Manual equivalent, Windows PowerShell (first two lines one-time):

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\seo-auditor serve --open
```

Manual equivalent, macOS/Linux:

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/seo-auditor serve --open
```

## Quick start (Docker)

```bash
docker compose up --build
# open http://127.0.0.1:8765/
```

Compose binds to localhost only: the UI has no login. Put it behind an
authenticated reverse proxy before exposing it anywhere else. Audit
history persists in the `auditor-data` volume. First run seeds four
clearly-labelled fictional demo audits so the UI is not empty: a clean
small business site, a messy legacy site, a thin JS-heavy site, and a
robots-blocked site. Each is generated at seed time by running the real
crawler and checks against in-repo fixture sites on `.test` domains, so
the findings and exports are genuine tool output. An existing database
is never reseeded or modified.

## CLI (headless / CI)

```bash
seo-auditor audit https://example.com/ --max-pages 200 --format json --out report.json
seo-auditor audit https://example.com/ --fail-on high   # exit 1 on high+ findings
seo-auditor freeze --out build/demo                     # frozen seeded-demo site
```

Useful flags: `--max-depth`, `--delay` (seconds between requests,
default 0.5), `--concurrency` (1–4, default 1), `--max-external`,
`--ignore-robots` (own-site override only), `--allow-local` (permit
private/loopback targets for local fixture/demo use; blocked by default
as an SSRF guard).

## What it checks (43)

- **Status/links:** HTTP errors, fetch errors, broken internal links,
  broken external links (capped, HEAD with GET fallback), redirect
  chains, redirect loops, generic anchor text ("click here"),
  anchors crawlers cannot follow (missing/empty/`javascript:` href).
- **Titles/meta:** missing/duplicate/too-long/too-short title and meta
  description.
- **Headings/content:** missing/multiple H1, heading-order skips, thin
  content, duplicate content hashes.
- **Indexability:** noindex on crawled pages, missing canonical,
  relative canonical, canonical to another host, canonical pointing at a
  redirecting URL, orphan pages (in sitemap, not linked), linked pages
  missing from the sitemap.
- **Social/structured data:** missing Open Graph tags, missing Twitter
  card, og:image unfetchable, declared og:image dimensions mismatching
  the actual image size, invalid JSON-LD.
- **Page basics:** missing image alt text, missing `lang`, missing
  viewport, mixed content on HTTPS, slow response, very large HTML.
- **Site files:** missing/invalid robots.txt (including non-absolute
  `Sitemap:` lines), missing/invalid sitemap.xml (sitemap indexes
  followed, capped).

Every finding carries severity (critical/high/medium/low), the page URL,
concrete evidence, and a fix hint. Runs export as CSV or JSON; findings
filter by severity and text in the UI (including on the frozen demo,
where filtering runs client-side over the rendered rows).

## How it compares

Benchmarked 2026-12-16 against the actively maintained open-source
options on a ground-truth fixture site with planted issues
(`benchmark/fixture_site.py`): seo-site-auditor found 28/28 applicable
planted issues with no false positives on that fixture. LibreCrawl,
SiteOne Crawler, and Lighthouse were also run against the same fixture;
SEOnaut and OpenSEO were compared from documentation only (Docker/MySQL
and paid-API requirements respectively). Full method, scores, feature
matrix, honest gaps, the Lighthouse SEO audit breakdown, and a
Python vs Node crawling comparison: [docs/research.md](docs/research.md),
also rendered in the app under Research (and on the frozen demo),
with charts and diagrams drawn from the same figures.

Short version: LibreCrawl is broader (JS rendering, PageSpeed,
multi-user, XLSX/WARC), SiteOne is a stronger no-server CLI/CI tool,
Lighthouse owns per-page performance, and OpenSEO covers the paid-data
surface this tool excludes. This tool's niche is a small, tested,
self-hosted auditor with SQLite run history, a CI-friendly CLI, and
checks (og:image dimension mismatch, canonical chains, sitemap orphans)
that several larger tools do not report as findings.

## Safety notes

- Crawl only sites you own or have permission to audit. Robots.txt is
  respected by default; `--ignore-robots` is an explicit own-site
  override.
- Private/loopback/link-local targets are blocked by default (SSRF
  guard). `--allow-local` / `SEO_AUDITOR_ALLOW_LOCAL=1` disables that for
  local fixtures. The guard resolves DNS before fetching; a hostile DNS
  record could rebind between check and connect (TOCTOU), and when an
  egress proxy resolves DNS the proxy is the SSRF boundary, so do not
  expose an unproxied instance to untrusted users.
- The web UI has no authentication. Keep it on localhost or behind an
  authenticated reverse proxy.

## Development

```bash
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check --no-cache .
.venv/bin/ruff format --check .
.venv/bin/python -m pytest -q
```

Tests crawl only a local fixture site through an injected transport,
never the live web. Screenshots regenerate with
`python scripts/screenshots.py` (needs Playwright + Chromium; set
`SEO_SCREENSHOT_CHROME` to reuse an installed Chromium build).

## License

MIT: see [LICENSE](LICENSE).
