# Research: SEO tooling landscape, Lighthouse, and stack choices

Background notes for seo-site-auditor: which open-source tools are
actively maintained, how this tool measured against them on 2026-12-16,
what Lighthouse actually checks, and why this crawler is Python.
This file is the single source for the in-app Research page (live and
frozen demo render the same text).

The short version: technical and on-page SEO (meta tags, broken links,
headings, structured data, crawlability) is well covered by free
open-source tools you can run yourself. Off-page data (backlink
indexes, live keyword search volume, automated SERP rank tracking) is
not: it generally requires a pay-as-you-go API key or a verified site
account, which is why this tool deliberately excludes it.

<!-- visual:short-version -->

## How this crawler runs

For reference, the shape of the tool these notes describe. The
comparison below is about the checking and reporting surface, not the
crawl mechanics, which are deliberately boring: polite, capped, and
guarded.

<!-- visual:pipeline -->

## Tool landscape: active and well-maintained only

Verified via the GitHub API on 2026-12-16 (last push, stars, license).
Only tools with recent activity were compared; the rest are listed as
excluded, with reasons.

| Tool | Repo | Last push | Stars | License | Compared |
| --- | --- | --- | --- | --- | --- |
| Lighthouse | GoogleChrome/lighthouse | 2026-12-17 | 31,381 | Apache-2.0 | Yes, ran |
| OpenSEO | every-app/open-seo | 2026-12-15 | 30,788 | MIT | Yes, docs only |
| LibreCrawl | PhialsBasement/LibreCrawl | 2026-12-05 | 1,177 | MIT | Yes, ran |
| SEOnaut | StJudeWasHere/seonaut | 2026-10-08 | 891 | MIT | Yes, docs only (slower cadence, still active) |
| SiteOne Crawler | janreges/siteone-crawler | 2026-09-27 | 1,054 | MIT | Yes, ran (v2.5.1 binary) |
| SerpBear | towfiqi/serpbear | 2026-10-30 | 2,218 | MIT | No: rank tracking only, needs a paid SERP API |
| Screaming Frog | n/a | n/a | n/a | Proprietary | No: closed source, free tier caps crawl size |
| seo-auditor (robbiecalvin) | n/a | not found | n/a | n/a | No: repo no longer exists |

<!-- visual:maintenance -->

What each one is, in one line:

- **Lighthouse** (Google): single-URL scoring for SEO, Performance,
  Accessibility, and Best Practices. Runs as a CLI, in CI, or in
  Chrome DevTools. It audits one page at a time; it does not crawl.
- **LibreCrawl**: site crawling, link analysis, and SEO data export,
  with a Flask web UI and optional Playwright rendering.
- **SEOnaut**: full technical SEO audits and crawling (a Screaming
  Frog alternative) as a self-hosted Go web app with MySQL, or hosted.
- **SiteOne Crawler**: fast Rust CLI crawler with quality scores and
  security/accessibility analyzers; strong in CI, no server needed.
- **OpenSEO**: all-in-one (keywords, rank tracking, backlinks, audits,
  AI visibility) via Docker or Cloudflare Workers. The app is free;
  the data comes from your own paid DataForSEO API key.
- **SerpBear**: rank tracking for unlimited domains/keywords with
  Google Search Console integration, Docker (Next.js + SQLite). The
  software is free; SERP data is pay-per-use.

## Benchmark: ground-truth fixture, 2026-12-16

Method: `benchmark/fixture_site.py` in this repo serves a small site
with 29 documented planted issues (28 applicable over plain HTTP;
mixed-content needs HTTPS). Every runnable tool crawled the identical
fixture on `http://127.0.0.1:8971/` on 2026-12-16/17 UTC:

- **seo-site-auditor** (this repo): CLI, `--allow-local --delay 0.05`.
- **LibreCrawl**: cloned, dependencies installed, local web app, crawl
  started via its API.
- **SiteOne Crawler v2.5.1**: official Linux x64 release binary, JSON
  output, cache disabled.
- **Lighthouse 13.8.0**: `npx lighthouse` against the fixture home and
  the planted-issue page (single URLs; it does not crawl).
- **SEOnaut**: not run. Its documented deployment is Docker Compose
  with MySQL 8.4, and the benchmark VM has no Docker. Doc-based only.
- **OpenSEO**: not run. Its self-host paths are Docker/Cloudflare,
  and its data features require a paid DataForSEO API key. Doc-based
  only.

Caveat that matters: we wrote both the fixture and our checker, so our
28/28 is a regression guarantee, not independent proof of superiority.
The comparator misses below are the informative part.

| Planted issue class | seo-site-auditor | LibreCrawl | SiteOne | Lighthouse |
| --- | --- | --- | --- | --- |
| Missing title / meta / H1 | Yes | Yes | Yes | Per-URL only |
| Duplicate title / meta / content | Yes | Yes (plus duplicate H1) | Title/meta yes, content no | No (no crawl) |
| Thin content | Yes | Yes (also flags under 300 words site-wide) | No | No |
| Noindex page | Yes | Yes | Yes (notice) | Per-URL (`is-crawlable`) |
| Heading-order skip | Yes | No | Yes | No |
| Missing alt / lang / viewport | Yes | Yes | Alt/lang yes, viewport no | Alt per-URL |
| Missing canonical / OG / Twitter | Yes | Yes | Canonical yes, OG/Twitter data only | Canonical per-URL, no OG |
| Canonical to other host | Yes | Yes | Yes | Per-URL |
| Invalid JSON-LD | Yes | No (reports "no structured data" instead) | No | Manual, unscored |
| og:image size mismatch | Yes | No | No | No |
| Broken internal link + 404 | Yes | Yes | Yes | No |
| Broken external link | Yes | Yes | Listed, status unchecked | No |
| Redirect chain / loop | Yes / Yes | Yes / Yes | Listed, chain vs loop not distinguished | No |
| Orphan in sitemap / linked not in sitemap | Yes / Yes | Yes / Yes (plus non-indexable-in-sitemap) | No / No | No |

Scores: **seo-site-auditor 28/28, no false positives** on the fixture
(13 pages, 28 findings, measured with the v0.1.0 check set of 41).
**LibreCrawl about 25/28** (missed heading-order, invalid JSON-LD,
og:image mismatch) but reported 98 issues total: its stricter
thresholds (thin under 300 words, title under 30 chars, structured
data expected everywhere) and extra checks (duplicate H1,
non-indexable URLs in sitemap, broken images) are genuinely useful
signal, at the cost of more noise to triage. **SiteOne** caught the
core metadata/link issues and adds quality scores (SEO 7.2/10, overall
7.8/10 on the fixture) plus security/accessibility/best-practice
analyzers we do not have; it does not report sitemap orphans,
thin/duplicate content, or broken-external status. **Lighthouse**
scored the fixture home SEO 100 and the planted-issue page SEO 92
(only image-alt failed; structured data is a manual check): an
excellent per-page lab tool, not a site crawler.

<!-- visual:benchmark -->

Two fixture bugs Lighthouse caught that we initially accepted, a
relative `Sitemap:` line in robots.txt and relative canonicals, became
new checks (`invalid-robots-txt`, `relative-canonical`) before release.
The v0.2.0 checks (`generic-link-text`, `uncrawlable-anchor`) close
the two Lighthouse SEO gaps described below; they were not part of
the original 28-issue run, and the comparator numbers above are
unchanged from 2026-12-16.

## Real sites (owner's own, polite caps, 2026-12-17 UTC)

| Site | seo-site-auditor | Lighthouse (home) |
| --- | --- | --- |
| justinlyons.dev | 50 pages (cap), 0 critical / 0 high / 11 medium / 75 low: title-too-long x11, heading-order-skip x36, meta-description length x39 | SEO 100, Performance 51, Accessibility 94, Best Practices 100 |
| whenwhere.biz | 2 pages, 0 / 0 / 2 / 2: title and meta description too long on both pages | SEO 100, Performance 72, Accessibility 92, Best Practices 100 |

No critical/high findings on either live site; the remaining items
are length and heading-order polish. Lighthouse performance is the
axis this tool does not measure at all.

<!-- visual:severity -->

## Feature matrix (doc-based where marked)

| Dimension | seo-site-auditor | LibreCrawl | SiteOne | Lighthouse | SEOnaut* | OpenSEO* |
| --- | --- | --- | --- | --- | --- | --- |
| Form | Flask web UI + CLI + Docker | Flask web app, multi-tenant | Rust CLI binary (+GUI) | Node CLI/DevTools | Go web app + MySQL | Web app + MCP |
| JS rendering | No | Yes, Playwright | Yes, opt-in browser | Yes, inherent | No (docs) | Yes, optional |
| Crawl history/trends | SQLite run history | Yes, plus WARC archive | CI baseline diff | No | Yes, projects/history | Yes, previous audits |
| Exports | CSV, JSON | CSV, XLSX, JSON, XML, WARC | HTML, JSON, text, JUnit | HTML, JSON, CSV | CSV/sitemap/WARC | CSV, JSON, Sheets |
| Auth/multi-user | No (localhost/proxy) | Yes, tiers/admin | No (CLI) | No | Yes, accounts | Yes, accounts/invites |
| PageSpeed / Core Web Vitals | No | Yes, PSI integration | Own timing budgets | Yes, core purpose | No | Yes, via paid key |
| Security headers / a11y suite | Partial (alt/lang/viewport) | Partial | Yes, both | Yes, a11y category | Alt-focused | Partial |
| Backlinks/keywords/rank | No, by design | No | No | No | No | Yes, paid DataForSEO key |
| Self-host cost | Free (MIT) | Free (MIT) | Free (MIT) | Free (Apache-2.0) | Free self-host (MIT) | App free, data paid |

\* SEOnaut/OpenSEO columns are from their official README/docs
fetched 2026-12-16, **unverified by running**.

## Where we win and lose, honestly

Win: smallest operational footprint of the web-UI tools (one
container, SQLite, no MySQL, no account system to secure); CI gate
built into the CLI; a few checks the bigger tools do not report as
findings (og:image dimension mismatch, invalid JSON-LD as distinct
from absent, canonical chains, sitemap orphan/linked-not-in-sitemap
pairing); ground-truth-tested precision on its own fixture.

Lose: no JavaScript rendering (SPA sites will look empty), no
performance/Core Web Vitals measurement, no scheduling or trend diffs
yet, no auth/multi-user, no XLSX/WARC, shallower accessibility and
security analysis than SiteOne/Lighthouse, no hreflang validation,
and no off-page data at all (OpenSEO's whole surface, at DataForSEO
prices).

## What Lighthouse SEO actually checks

The Lighthouse SEO category is much smaller than its reputation:
**10 scored audits, each binary pass/fail, plus 1 manual check**
(Lighthouse 13.x). `is-crawlable` is weighted about 4 against 1 for each of the other
nine scored audits, about a third of the total weight, so a page
blocked from indexing cannot score well no matter what else passes. Performance and Core Web Vitals are a separate
category with a separate score; a 100 SEO score says nothing about
speed, and PageSpeed Insights adds real-user field data on top of
the same lab audits.

<!-- visual:lighthouse-weights -->

| Lighthouse SEO audit | What it checks | seo-site-auditor equivalent |
| --- | --- | --- |
| `is-crawlable` | Page not blocked by noindex meta, `X-Robots-Tag` header, or robots.txt | `noindex` (meta only; header not checked yet) |
| `document-title` | Non-empty title element | `missing-title`, plus duplicate/length checks |
| `meta-description` | Non-empty meta description | `missing-meta-description`, plus duplicate/length checks |
| `http-status-code` | Successful HTTP status | `http-error`, `fetch-error` |
| `link-text` | No generic anchor text ("click here", "learn more", ...) | `generic-link-text` (new in v0.2.0) |
| `crawlable-anchors` | Anchors have a real, followable href | `uncrawlable-anchor` (new in v0.2.0) |
| `robots-txt` | robots.txt present and valid | `missing-robots-txt`, `invalid-robots-txt` |
| `image-alt` | Images have alt attributes | `missing-alt` |
| `hreflang` | Valid hreflang language codes and URLs, if present | Not checked (known gap) |
| `canonical` | Single valid absolute canonical, no conflicts | `missing-canonical`, `relative-canonical`, `canonical-other-host`, `canonical-chain` |
| `structured-data` (manual) | Structured data is valid; human must verify | `invalid-jsonld` (JSON parse only, not schema validity) |

Two lessons from that table. First, Lighthouse SEO 100 is a low bar:
ten basics on one page, with no crawl, no duplicates across pages, no
orphans, no broken-link sweep. Second, the mapping was still worth
doing: it exposed the two link checks above, which this tool lacked
until v0.2.0, and it names the remaining gaps honestly (hreflang,
`X-Robots-Tag`, schema-level structured-data validation).

## Python vs Node for SEO crawling

Both ecosystems can build a good crawler; the interesting question
is where each one makes the work easier.

| Dimension | Python | Node |
| --- | --- | --- |
| Concurrency | asyncio, threads, or processes; sync code with a thread pool is simple and adequate | Event loop by default; high connection counts feel natural |
| HTML parsing | BeautifulSoup, lxml, selectolax; forgiving parsers, easy extraction | cheerio (jQuery-like), jsdom, parse5; closest to browser DOM semantics |
| Crawl frameworks | Scrapy: mature, batteries included (robots, throttling, pipelines) | Crawlee: modern, Playwright/Puppeteer integrated, queue + dataset built in |
| JS rendering | Playwright for Python (same engine, sync or async API) | Playwright/Puppeteer native; the browser tooling is written here first |
| Lighthouse | No native binding; shell out to the Node CLI or call PageSpeed Insights API | Lighthouse is a Node module; embed it directly |
| Web UI + storage | Flask/Django + SQLite/Postgres; this tool's stack | Express/Fastify/Next.js + SQLite/Postgres; SerpBear's stack |
| Typing | Type hints + mypy/ruff; runtime checks still needed | TypeScript end to end, shared types with the frontend |
| Deployment | Docker image with interpreter; wheels/venvs to manage | Docker image with node_modules; single-binary options are immature |
| Data wrangling | pandas and friends if crawl data becomes analysis | Weaker; export to Python or a spreadsheet instead |

<!-- visual:python-node -->

The honest conclusion: **crawling is network-bound, and politeness
caps dominate**. A crawler that respects robots.txt, crawl-delay, and
a sane request rate spends nearly all of its time waiting on other
people's servers, so parser speed and language runtime rarely decide
anything. The real bottlenecks are rendering (a headless browser per
page dwarfs everything else) and target-site latency.

So the choice is about ecosystem fit, not speed:

- **Python wins here** because the surrounding stack is Python
  (Flask + Jinja2 UI, SQLite history, pytest ground-truth tests),
  BeautifulSoup extraction is quick to write and review, and the
  checks are string-and-DOM logic that reads clearly.
- **Node wins** when JavaScript rendering is the core requirement
  (Crawlee + Playwright in one idiom), when Lighthouse must run
  in-process per page, or when the team already ships TypeScript
  frontends and wants shared types.
- Either way, the parts that make a crawler trustworthy are the
  same: robots handling, rate limiting, SSRF guards, redirect and
  canonical logic, and a ground-truth fixture that proves the checks
  fire. None of those are language features.

## Which to pick

<!-- visual:which-to-pick -->

- **Fastest one-off URL inspection:** Lighthouse via Chrome DevTools,
  `npx lighthouse <url>`, or PageSpeed Insights (which adds real-user
  Core Web Vitals field data). Free, no setup.
- **Self-hosted site-wide audit without paid APIs:** this tool or
  LibreCrawl for a web UI with history, SiteOne for a no-server CLI
  in CI, SEOnaut if you want accounts/projects and accept MySQL.
- **Desktop crawler:** Screaming Frog SEO Spider is the
  industry-standard technical crawler; its free tier caps the crawl
  size, and paid licenses apply past that (check current pricing on
  their site; not verified here).
- **Sites you own:** Google Search Console is essential and free:
  indexing status, queries, and coverage that no crawler can see
  from outside. Verify the domain and submit the sitemap before
  buying anything.
- **Full DIY Semrush/Ahrefs replacement:** pair OpenSEO (or SerpBear
  for rank tracking alone) with a low-cost pay-as-you-go SERP/data
  API such as DataForSEO, only when you actually need live rank
  tracking, keyword volume, or backlink data. That data is the paid
  part; no open-source crawler can conjure it for free.

## Next-step options, ranked

1. **Run diff/trend view** over stored SQLite history (new/fixed
   findings between runs): cheap, uses data already kept.
2. **Lighthouse/PageSpeed import** per template page (visitor's own
   free API key) to cover performance without rendering JS ourselves.
3. **Optional JS rendering** via Playwright for SPA sites: biggest
   capability gap, biggest dependency and operational cost.
4. **Scheduled audits** (cron-friendly CLI already exists; add a
   compose sidecar example plus webhook summary).
5. **hreflang, `X-Robots-Tag`, and structured-data validation**
   beyond JSON parse errors, closing the Lighthouse mapping gaps.
