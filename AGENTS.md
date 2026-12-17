# AGENTS.md

Self-hosted technical/on-page SEO crawler: Flask + Jinja2 + SQLite,
Docker, CLI. Defining constraints: polite crawling (robots by default,
429 aborts), SSRF guard on by default, and no backlink/keyword/rank data
(paid-data surface, deliberately excluded).

## Commands

- Install: `python -m venv .venv && .venv/bin/pip install -e ".[dev]"` (Python >= 3.11)
- Dev/run: `.venv/bin/seo-auditor serve` · Docker: `docker compose up --build`
- Audit: `.venv/bin/seo-auditor audit <url> --format json`
- Freeze demo: `python scripts/freeze.py --out build/demo`
- Test: `.venv/bin/python -m pytest -q` · Single test: `.venv/bin/python -m pytest -q tests/test_crawler_checks.py -k robots`
- Lint/format: `.venv/bin/ruff check --no-cache .` · `.venv/bin/ruff format --check .`
- Screenshots: `python scripts/screenshots.py` (Playwright; `SEO_SCREENSHOT_CHROME` reuses an installed Chromium)

Done means: ruff check, ruff format check, and the full pytest suite pass
on the exact tree being delivered, reported with real numbers. Never
claim a gate passed without running it.

## Boundaries

Always:
- Keep the crawler polite: robots.txt respected unless the explicit
  own-site override is set, identifying User-Agent, crawl-delay honoured,
  HTTP 429 aborts the crawl.
- Keep the SSRF guard on by default; `--allow-local` /
  `SEO_AUDITOR_ALLOW_LOCAL=1` is the only bypass.
- Tests crawl the fixture site via injected transport only, never the
  live web. Ground truth lives in `benchmark/fixture_site.py`; a new
  check needs a planted fixture issue or a focused unit test.
- The frozen demo is seeded fictional data only. `freeze()` takes no
  DB/path argument on purpose; keep it that way.
- Light/Dark/Auto theme control, one palette (signal teal on slate),
  cache-busted static assets (`?v={{ version }}`), external links in a
  new tab, all guard-tested.

Ask first:
- Adding a dependency, changing the SQLite schema, or adding any
  paid-API data source (backlinks/keywords/rank).
- Anything that exposes the UI beyond localhost (it has no auth).

Never:
- Commit secrets, `.env` files, real crawl databases, or freeze output
  (`build/` is gitignored).
- Weaken the ground-truth recall/precision test or the SSRF/robots
  tests to go green.
- Present seeded demo data as a real audit.

## Further context

- `README.md`: scope, checks, safety notes; keep truthful when
  behavior changes.
- `docs/research.md`: tool landscape, benchmark method/results,
  Lighthouse breakdown, Python vs Node; read before updating any
  comparison claim. It is also rendered as the in-app Research page.
- `docs/workflows.md`: each workflow/action, vendor, and usage.
- `.github/workflows/`: CI, split validate/build/deploy Pages freeze,
  tag release; preserve the split.
