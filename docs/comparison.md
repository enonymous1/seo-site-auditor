# Comparison benchmark — 2026-12-16

How seo-site-auditor stacks up against the actively maintained
open-source SEO tools, measured where possible and labelled where not.

## Which tools count as active/well-maintained

Verified via the GitHub API on 2026-12-16 (last push, stars, license):

| Tool | Repo | Last push | Stars | License | Included |
| --- | --- | --- | --- | --- | --- |
| Lighthouse | GoogleChrome/lighthouse | 2026-12-17 | 31,381 | Apache-2.0 | Yes — ran |
| OpenSEO | every-app/open-seo | 2026-12-15 | 30,788 | MIT | Yes — docs only |
| LibreCrawl | PhialsBasement/LibreCrawl | 2026-12-05 | 1,177 | MIT | Yes — ran |
| SerpBear | towfiqi/serpbear | 2026-10-30 | 2,218 | MIT | No — rank tracking only, needs a paid SERP API |
| SEOnaut | StJudeWasHere/seonaut | 2026-10-08 | 891 | MIT | Yes — docs only (slower cadence, still active) |
| SiteOne Crawler | janreges/siteone-crawler | 2026-09-27 | 1,054 | MIT | Yes — ran (v2.5.1 binary) |
| Screaming Frog | — | — | — | Proprietary | No — closed source, $279/yr past 500 URLs |
| seo-auditor (robbiecalvin) | — | not found | — | — | No — repo no longer exists |

## Method

Ground-truth fixture: `benchmark/fixture_site.py` serves a small site
with 29 documented planted issues (28 applicable over plain HTTP;
mixed-content needs HTTPS). Every runnable tool crawled the identical
fixture on `http://127.0.0.1:8971/` on 2026-12-16/17 UTC:

- **seo-site-auditor** (this repo): CLI, `--allow-local --delay 0.05`.
- **LibreCrawl**: cloned, `pip install -r requirements.txt`,
  `python main.py --local`, crawl started via its API.
- **SiteOne Crawler v2.5.1**: official Linux x64 release binary,
  `--output=json --no-cache`.
- **Lighthouse 13.8.0**: `npx lighthouse` against the fixture home and
  the planted-issue page (it audits single URLs; it does not crawl).
- **SEOnaut**: not run — documented deployment is Docker Compose with
  MySQL 8.4, and the benchmark VM has no Docker. Doc-based only.
- **OpenSEO**: not run — documented self-host paths are Docker/
  Cloudflare, and its data features require a paid DataForSEO API key.
  Doc-based only.

Caveat that matters: we wrote both the fixture and our checker, so our
28/28 is a regression guarantee, not independent proof of superiority.
The comparator misses below are the informative part.

## Ground-truth results (28 planted issues, HTTP fixture)

| Planted issue class | seo-site-auditor | LibreCrawl | SiteOne | Lighthouse |
| --- | --- | --- | --- | --- |
| Missing title / meta / H1 | ✓ | ✓ | ✓ | per-URL only |
| Duplicate title / meta / content | ✓ | ✓ (+ duplicate H1) | title/meta ✓, content ✗ | ✗ (no crawl) |
| Thin content | ✓ | ✓ (also flags <300 words site-wide) | ✗ | ✗ |
| Noindex page | ✓ | ✓ | ✓ (notice) | per-URL (`is-crawlable`) |
| Heading-order skip | ✓ | ✗ | ✓ | ✗ |
| Missing alt / lang / viewport | ✓ | ✓ | alt/lang ✓, viewport ✗ | alt per-URL |
| Missing canonical / OG / Twitter | ✓ | ✓ | canonical ✓, OG/Twitter data only, no finding | canonical per-URL, no OG |
| Canonical to other host | ✓ | ✓ | ✓ | per-URL |
| Invalid JSON-LD | ✓ | ✗ (reports "no structured data" instead) | ✗ | manual/unscored |
| og:image size mismatch | ✓ | ✗ | ✗ | ✗ |
| Broken internal link + 404 | ✓ | ✓ | ✓ | ✗ |
| Broken external link | ✓ | ✓ | listed, status unchecked | ✗ |
| Redirect chain / loop | ✓ / ✓ | ✓ / ✓ | redirects listed, chain vs loop not distinguished | ✗ |
| Orphan in sitemap / linked not in sitemap | ✓ / ✓ | ✓ / ✓ (+ non-indexable-in-sitemap) | ✗ / ✗ | ✗ |

Scores: **seo-site-auditor 28/28, no false positives** on the fixture
(13 pages, 28 findings). **LibreCrawl ≈25/28** (missed heading-order,
invalid JSON-LD, og:image mismatch) but reported 98 issues total — its
stricter thresholds (thin <300 words, title <30 chars, structured data
expected everywhere) and extra checks (duplicate H1, non-indexable URLs
in sitemap, broken images) are genuinely useful signal, at the cost of
more noise to triage. **SiteOne** caught the core metadata/link issues
and adds quality scores (SEO 7.2/10, overall 7.8/10 on the fixture) plus
security/accessibility/best-practice analyzers we do not have; it does
not report sitemap orphans, thin/duplicate content, or broken-external
status. **Lighthouse** scored the fixture home SEO 100 and the
planted-issue page SEO 92 (only image-alt failed; structured data is a
manual check) — excellent per-page lab tool, not a site crawler.

Two fixture bugs Lighthouse caught that we initially accepted — a
relative `Sitemap:` line in robots.txt and relative canonicals — became
new checks (`invalid-robots-txt`, `relative-canonical`) before release.

## Real sites (owner's own, polite caps, 2026-12-17 UTC)

| Site | seo-site-auditor | Lighthouse (home) |
| --- | --- | --- |
| justinlyons.dev | 50 pages (cap), 0 critical / 0 high / 11 medium / 75 low — title-too-long ×11, heading-order-skip ×36, meta-description length ×39 | SEO 100, Performance 51, Accessibility 94, Best Practices 100 |
| whenwhere.biz | 2 pages, 0 / 0 / 2 / 2 — title and meta description too long on both pages | SEO 100, Performance 72, Accessibility 92, Best Practices 100 |

No critical/high findings on either live site; the remaining items are
length/heading-order polish. Lighthouse performance is the axis this
tool does not measure at all.

## Feature matrix (doc-based where marked)

| Dimension | seo-site-auditor | LibreCrawl | SiteOne | Lighthouse | SEOnaut* | OpenSEO* |
| --- | --- | --- | --- | --- | --- | --- |
| Form | Flask web UI + CLI + Docker | Flask web app, multi-tenant | Rust CLI binary (+GUI) | Node CLI/DevTools | Go web app + MySQL | Web app + MCP |
| JS rendering | ✗ | ✓ Playwright | ✓ opt-in browser | ✓ inherent | ✗ (docs) | ✓ optional |
| Crawl history/trends | SQLite run history | ✓ + WARC archive | CI baseline diff | ✗ | ✓ projects/history | ✓ previous audits |
| Exports | CSV, JSON | CSV, XLSX, JSON, XML, WARC | HTML, JSON, text, JUnit | HTML, JSON, CSV | CSV/sitemap/WARC | CSV, JSON, Sheets |
| Auth/multi-user | ✗ (localhost/proxy) | ✓ tiers/admin | ✗ (CLI) | ✗ | ✓ accounts | ✓ accounts/invites |
| PageSpeed / Core Web Vitals | ✗ | ✓ PSI integration | own timing budgets | ✓ core purpose | ✗ | ✓ via paid key |
| Security headers / a11y suite | partial (alt/lang/viewport) | partial | ✓ both | ✓ a11y category | alt-focused | partial |
| Backlinks/keywords/rank | ✗ by design | ✗ | ✗ | ✗ | ✗ | ✓ paid DataForSEO key |
| Self-host cost | free (MIT) | free (MIT) | free (MIT) | free (Apache-2.0) | free self-host (MIT) | app free, data paid |

\* SEOnaut/OpenSEO columns are from their official README/docs fetched
2026-12-16, **unverified by running**.

## Where we win / lose, honestly

Win: smallest operational footprint of the web-UI tools (one container,
SQLite, no MySQL, no account system to secure); CI gate built into the
CLI; a few checks the bigger tools do not report as findings
(og:image dimension mismatch, invalid JSON-LD as distinct from absent,
canonical chains, sitemap orphan/linked-not-in-sitemap pairing);
ground-truth-tested precision on its own fixture.

Lose: no JavaScript rendering (SPA sites will look empty), no
performance/Core Web Vitals measurement, no scheduling or trend diffs
yet, no auth/multi-user, no XLSX/WARC, shallower accessibility and
security analysis than SiteOne/Lighthouse, and no off-page data at all
(OpenSEO's whole surface, at DataForSEO prices).

## Next-step options, ranked

1. **Run diff/trend view** over stored SQLite history (new/fixed
   findings between runs) — cheap, uses data already kept.
2. **Lighthouse/PageSpeed import** per template page (visitor's own
   free API key) to cover performance without rendering JS ourselves.
3. **Optional JS rendering** via Playwright for SPA sites — biggest
   capability gap, biggest dependency/operational cost.
4. **Scheduled audits** (cron-friendly CLI already exists; add a
   compose sidecar example + webhook summary).
5. **hreflang + structured-data validation** beyond JSON parse errors.
