# Changelog

## 0.3.1 (2026-12-17)

- Easy local startup: `start.bat` (Windows, double-click) and
  `start.sh` (macOS/Linux) create `.venv` and install the package on
  first run only, then start the web UI. New `seo-auditor serve
  --open` flag opens the default browser at the actual bound URL
  after port probing; a browser launch failure never stops the
  server. README quick start now leads with the start scripts and
  gives the Windows PowerShell commands. No crawler, check, or UI
  behavior changes.

## 0.3.0 (2026-12-17)

- Seeded demo variety: the single 3-page demo audit is replaced by
  four fictional audits (clean small business site, messy legacy
  site, thin JS-heavy site, robots-blocked site), each generated at
  seed time by running the real crawler and checks engine against
  in-repo fixture sites on `.test` domains through an in-process
  transport. Findings, page rows, and CSV/JSON exports are genuine
  tool output. Dates are fixed and staggered; the run list sorts
  newest first. The blocked run shows status `blocked` with the
  robots refusal reason and zero pages fetched. Existing databases
  are not reseeded.

## 0.2.1 (2026-12-17)

- Research page visual pass: benchmark bars with the self-graded
  caveat, Lighthouse SEO weight bar, live-site severity stacks,
  maintenance recency timeline, crawl pipeline and which-to-pick
  cards, Python vs Node comparison cards, short-version and paid-data
  callouts. Inline SVG/CSS from theme variables only, no chart
  library and no external requests, live and frozen, light and dark.
  Chart figures are test-guarded against `docs/research.md` so they
  cannot drift from the prose.
- Research layout: wider container, full-width tables with nowrap
  dates and in-container scrolling on mobile, section anchor pills
  with scrollspy, check/cross/partial marks in comparison tables.

## 0.2.0 (2026-12-17)

- Research page in the UI (Audits | Research nav), rendered from
  `docs/research.md` as the single source, live and in the frozen
  demo: tool landscape with maintenance evidence, the 2026-12-16
  benchmark, Lighthouse SEO audit breakdown mapped to our checks,
  Python vs Node for SEO crawling, and a which-to-pick guide.
  `docs/comparison.md` is consolidated into it and removed.
- Two new checks (43 total) closing the Lighthouse gaps:
  `generic-link-text` and `uncrawlable-anchor`.
- Common footer on every page (version, scope, Research/GitHub/MIT
  links, self-hosted privacy note; static-demo label when frozen).
- Em dashes removed from user-facing copy throughout.

## 0.1.0 (2026-12-16)

- Initial release: polite same-origin crawler (robots.txt by default,
  crawl-delay, 429 abort, SSRF guard), 41 severity-ranked
  technical/on-page checks, Flask/Jinja2 UI with Light/Dark/Auto,
  SQLite run history, CSV/JSON export, headless CLI with CI gate
  (`--fail-on`), Docker + compose, frozen seeded-demo Pages site, and a
  ground-truth fixture benchmark against LibreCrawl, SiteOne Crawler,
  and Lighthouse (SEOnaut/OpenSEO compared from documentation).
