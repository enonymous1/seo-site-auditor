"""Inline SVG/CSS visuals for the Research page.

Data constants here mirror docs/research.md exactly. A test parses the
markdown and fails if the key figures drift from these constants, so the
charts can never quietly disagree with the prose. No chart library, no
external requests: bars are styled divs and the timeline is inline SVG,
all colored from the theme variables in app.css. Every visual carries
text labels for its values, not color alone.
"""

from __future__ import annotations

import html
from datetime import date

# Benchmark, ground-truth fixture, 2026-12-16 (docs/research.md).
BENCHMARK_TOTAL = 28
BENCHMARK_OURS = 28
BENCHMARK_LIBRECRAWL = 25  # "about 25/28" in the prose
SITEONE_SEO_SCORE = "7.2/10"
LIGHTHOUSE_FIXTURE_HOME_SEO = 100
LIGHTHOUSE_FIXTURE_ISSUE_SEO = 92

# Lighthouse SEO category weights: is-crawlable is weighted about 4
# (93/23 in the default config), the other nine scored audits weigh 1
# each, structured-data is manual at weight 0. Total is about 13, so
# is-crawlable is about a third of the score.
LIGHTHOUSE_IS_CRAWLABLE_WEIGHT = 4
LIGHTHOUSE_OTHER_AUDITS = [
    "document-title",
    "meta-description",
    "http-status-code",
    "link-text",
    "crawlable-anchors",
    "robots-txt",
    "image-alt",
    "hreflang",
    "canonical",
]

# Live-site findings, 2026-12-17 UTC (docs/research.md).
LIVE_SITES = [
    {
        "site": "justinlyons.dev",
        "pages": "50 pages (cap reached)",
        "critical": 0,
        "high": 0,
        "medium": 11,
        "low": 75,
    },
    {
        "site": "whenwhere.biz",
        "pages": "2 pages",
        "critical": 0,
        "high": 0,
        "medium": 2,
        "low": 2,
    },
]

# Last-push dates verified 2026-12-16 (docs/research.md landscape table).
MAINTENANCE = [
    ("SiteOne Crawler", "2026-09-27", False),
    ("SEOnaut", "2026-10-08", False),
    ("SerpBear", "2026-10-30", True),
    ("LibreCrawl", "2026-12-05", False),
    ("OpenSEO", "2026-12-15", False),
    ("Lighthouse", "2026-12-17", False),
]


def _esc(text: str) -> str:
    return html.escape(text, quote=False)


def _figure(title: str, body: str, caption: str, label: str) -> str:
    return (
        '<figure class="visual" role="img" '
        f'aria-label="{html.escape(label, quote=True)}">'
        f'<figcaption class="visual-title">{_esc(title)}</figcaption>'
        f"{body}"
        f'<p class="visual-caption">{caption}</p>'
        "</figure>"
    )


def _short_version() -> str:
    body = (
        '<div class="callout-grid">'
        '<div class="callout callout-free"><h3>Free to run yourself</h3>'
        "<p>Technical and on-page SEO: meta tags, broken links, headings, "
        "structured data, crawlability. Open-source tools cover this well, "
        "including this one.</p></div>"
        '<div class="callout callout-paid"><h3>Paid data, by design excluded</h3>'
        "<p>Off-page data: backlink indexes, live keyword search volume, "
        "automated SERP rank tracking. This generally requires a "
        "pay-as-you-go API key or a verified site account, so this tool "
        "deliberately excludes it.</p></div>"
        "</div>"
    )
    return _figure(
        "The short version",
        body,
        "The dividing line for every tool below: crawling and checking "
        "pages is free, off-page data is the paid part.",
        "Two cards: technical and on-page SEO checks are free to run "
        "yourself; off-page data such as backlinks, keyword volume, and "
        "rank tracking generally requires a paid API key and is excluded "
        "from this tool by design.",
    )


def _pipeline() -> str:
    steps = [
        ("1. Robots preflight", "robots.txt fetched first, crawl-delay honoured, 429 aborts."),
        ("2. Sitemap discovery", "Sitemap and sitemap indexes parsed for orphan checks."),
        ("3. Polite BFS crawl", "Same-origin, page and depth caps, delay between requests."),
        ("4. 43 checks", "Severity-ranked findings, each with evidence and a fix hint."),
        ("5. SQLite history", "Runs stored locally, nothing sent anywhere else."),
        ("6. Report and export", "Web UI, CSV and JSON export, CLI gate for CI."),
    ]
    cards = "".join(
        f'<div class="step-card"><h3>{_esc(title)}</h3><p>{_esc(text)}</p></div>'
        for title, text in steps
    )
    return _figure(
        "How this crawler runs",
        f'<div class="step-grid">{cards}</div>',
        "SSRF guard is on by default throughout: private and local targets "
        "are blocked unless explicitly enabled for your own sites.",
        "Crawl pipeline in six steps: robots preflight, sitemap discovery, "
        "polite breadth-first crawl with caps and delay, 43 checks, SQLite "
        "history, then report and export.",
    )


def _maintenance() -> str:
    start = date(2026, 9, 20)
    end = date(2026, 12, 20)
    span = (end - start).days
    width, row_h, pad_left, pad_right = 720, 34, 150, 96
    height = row_h * len(MAINTENANCE) + 30
    plot_w = width - pad_left - pad_right
    parts = [
        f'<svg class="timeline" viewBox="0 0 {width} {height}" '
        'preserveAspectRatio="xMidYMid meet" aria-hidden="true">'
    ]
    # Month gridlines.
    for month, label in ((10, "Oct 2026"), (11, "Nov"), (12, "Dec")):
        x = pad_left + plot_w * (date(2026, month, 1) - start).days / span
        parts.append(
            f'<line x1="{x:.0f}" y1="6" x2="{x:.0f}" y2="{height - 24}" '
            'class="timeline-grid"/>'
            f'<text x="{x:.0f}" y="{height - 8}" class="timeline-axis" '
            f'text-anchor="middle">{label}</text>'
        )
    for index, (tool, pushed, excluded) in enumerate(MAINTENANCE):
        y = 18 + index * row_h
        x = pad_left + plot_w * (date.fromisoformat(pushed) - start).days / span
        cls = "timeline-dot-excluded" if excluded else "timeline-dot"
        suffix = " (excluded)" if excluded else ""
        parts.append(
            f'<text x="{pad_left - 10}" y="{y + 4}" class="timeline-label" '
            f'text-anchor="end">{_esc(tool)}</text>'
            f'<line x1="{pad_left}" y1="{y}" x2="{pad_left + plot_w}" y2="{y}" '
            'class="timeline-track"/>'
            f'<circle cx="{x:.0f}" cy="{y}" r="6" class="{cls}"/>'
            f'<text x="{x + 11:.0f}" y="{y + 4}" class="timeline-date">'
            f"{pushed}{suffix}</text>"
        )
    parts.append("</svg>")
    label = "Last push dates: " + "; ".join(
        f"{tool} {pushed}" + (" (excluded from comparison)" if excluded else "")
        for tool, pushed, excluded in MAINTENANCE
    )
    return _figure(
        "Maintenance recency: last push per tool",
        "".join(parts),
        "Verified via the GitHub API on 2026-12-16. SerpBear is recent "
        "but excluded: rank tracking only, and it needs a paid SERP API.",
        label,
    )


def _benchmark() -> str:
    def bar(name: str, value: int, display: str, cls: str) -> str:
        pct = round(100 * value / BENCHMARK_TOTAL)
        return (
            '<div class="bar-row">'
            f'<span class="bar-name">{_esc(name)}</span>'
            f'<span class="bar-track"><span class="bar-fill {cls}" '
            f'style="width:{pct}%"></span></span>'
            f'<span class="bar-value">{_esc(display)}</span></div>'
        )

    body = (
        bar("seo-site-auditor", BENCHMARK_OURS, "28/28", "bar-ours")
        + bar("LibreCrawl", BENCHMARK_LIBRECRAWL, "about 25/28", "bar-other")
        + '<div class="callout-grid">'
        '<div class="callout"><h3>SiteOne Crawler: not the same scale</h3>'
        f"<p>SEO quality score {SITEONE_SEO_SCORE} on the fixture, with "
        "security and accessibility analyzers we do not have. No bar: a "
        "quality score is not a planted-issue count.</p></div>"
        '<div class="callout"><h3>Lighthouse: per URL, not a crawl</h3>'
        f"<p>Fixture home SEO {LIGHTHOUSE_FIXTURE_HOME_SEO}, planted-issue "
        f"page SEO {LIGHTHOUSE_FIXTURE_ISSUE_SEO}. Single-page scores, so "
        "no bar beside crawl results.</p></div>"
        "</div>"
    )
    return _figure(
        "Benchmark: planted issues caught (28 applicable over HTTP)",
        body,
        "Caveat: we wrote both the fixture and our checker, so 28/28 is a "
        "regression guarantee, not independent proof of superiority. "
        "LibreCrawl also reported 98 issues total under stricter thresholds.",
        "Bar chart of planted issues caught out of 28: seo-site-auditor "
        "28 of 28, LibreCrawl about 25 of 28. SiteOne scored SEO quality "
        "7.2 of 10 and Lighthouse scored single pages 100 and 92; those "
        "are different scales and are shown as callouts, not bars. Our "
        "score is self-graded: we wrote the fixture and the checker.",
    )


def _severity() -> str:
    rows = ""
    for site in LIVE_SITES:
        total = site["critical"] + site["high"] + site["medium"] + site["low"]
        segments = ""
        for sev in ("critical", "high", "medium", "low"):
            count = site[sev]
            if count:
                pct = 100 * count / total
                segments += (
                    f'<span class="stack-seg stack-{sev}" style="width:{pct:.1f}%" '
                    f'title="{sev}: {count}"></span>'
                )
        counts = (
            f"{site['critical']} critical, {site['high']} high, "
            f"{site['medium']} medium, {site['low']} low"
        )
        rows += (
            '<div class="bar-row bar-row-wide">'
            f'<span class="bar-name">{_esc(site["site"])}'
            f'<span class="bar-sub">{_esc(site["pages"])}</span></span>'
            f'<span class="bar-track stack-track">{segments}</span>'
            f'<span class="bar-value">{counts}</span></div>'
        )
    legend = "".join(
        f'<span class="legend-item"><span class="legend-swatch stack-{sev}"></span>{sev}</span>'
        for sev in ("critical", "high", "medium", "low")
    )
    return _figure(
        "Real sites: findings by severity (share of each run)",
        rows + f'<p class="legend">{legend}</p>',
        "Each bar is normalized to its own run total, with raw counts "
        "labelled, because the page counts differ (50-page cap vs 2 pages): "
        "bar length is share, not site size. No critical or high findings "
        "on either site.",
        "Severity share per live-site run: justinlyons.dev, 50 pages "
        "capped, 0 critical, 0 high, 11 medium, 75 low. whenwhere.biz, "
        "2 pages, 0 critical, 0 high, 2 medium, 2 low. Bars are "
        "normalized per run, not comparable as site size.",
    )


def _lighthouse_weights() -> str:
    total = LIGHTHOUSE_IS_CRAWLABLE_WEIGHT + len(LIGHTHOUSE_OTHER_AUDITS)
    first_pct = 100 * LIGHTHOUSE_IS_CRAWLABLE_WEIGHT / total
    each_pct = 100 / total
    segments = (
        f'<span class="weight-seg weight-main" style="width:{first_pct:.1f}%" '
        'title="is-crawlable: weight about 4">is-crawlable</span>'
    )
    for audit in LIGHTHOUSE_OTHER_AUDITS:
        segments += (
            f'<span class="weight-seg" style="width:{each_pct:.1f}%" '
            f'title="{audit}: weight 1"></span>'
        )
    legend_items = ", ".join(f"<code>{audit}</code>" for audit in LIGHTHOUSE_OTHER_AUDITS)
    body = (
        f'<div class="weight-bar">{segments}</div>'
        f'<p class="visual-note">Nine audits at weight 1 each: {legend_items}. '
        "<code>structured-data</code> is a manual check at weight 0, so it "
        "has no segment.</p>"
    )
    return _figure(
        "Lighthouse SEO score weights: one audit is about a third",
        body,
        "is-crawlable is weighted about 4 against 1 for each of the other "
        "nine scored audits, so a page blocked from indexing fails the "
        "category on its own. Performance and Core Web Vitals are a "
        "separate category and score.",
        "Weight bar for the Lighthouse SEO score: is-crawlable carries "
        "about a third of the weight (about 4), nine other binary audits "
        "carry weight 1 each, and structured-data is manual at weight 0.",
    )


def _python_node() -> str:
    body = (
        '<div class="callout-grid">'
        '<div class="callout callout-free"><h3>Python wins here</h3>'
        "<ul><li>Surrounding stack is Python: Flask and Jinja2 UI, SQLite "
        "history, pytest ground-truth tests.</li>"
        "<li>BeautifulSoup extraction is quick to write and review.</li>"
        "<li>Scrapy is mature if crawl scale ever matters; pandas if crawl "
        "data becomes analysis.</li></ul></div>"
        '<div class="callout"><h3>Node wins when</h3>'
        "<ul><li>JavaScript rendering is the core requirement: Crawlee plus "
        "Playwright in one idiom.</li>"
        "<li>Lighthouse must run in-process per page: it is a Node module.</li>"
        "<li>The team already ships TypeScript and wants shared types with "
        "the frontend.</li></ul></div>"
        "</div>"
    )
    return _figure(
        "Python vs Node: ecosystem fit, not speed",
        body,
        "Crawling is network-bound and politeness caps dominate: a crawler "
        "that respects robots.txt and crawl-delay spends nearly all its "
        "time waiting on other servers.",
        "Two cards: Python wins here because the stack is Flask, SQLite, "
        "and pytest, with BeautifulSoup extraction. Node wins when "
        "JavaScript rendering is core, Lighthouse must run in-process, or "
        "the team ships TypeScript. Crawling is network-bound either way.",
    )


def _which_to_pick() -> str:
    cards = [
        ("One URL, right now", "Lighthouse or PageSpeed Insights. Free, no setup."),
        (
            "Site-wide audit, no paid APIs",
            "This tool or LibreCrawl for a web UI with history, SiteOne for "
            "a no-server CLI in CI, SEOnaut for accounts if MySQL is fine.",
        ),
        (
            "A site you own",
            "Google Search Console first: indexing and query data no "
            "crawler can see from outside. Free.",
        ),
        (
            "Rank, keywords, backlinks",
            "OpenSEO, or SerpBear for rank alone, plus a pay-as-you-go "
            "data API such as DataForSEO. That data is the paid part.",
        ),
    ]
    body = (
        '<div class="step-grid step-grid-2">'
        + "".join(
            f'<div class="step-card"><h3>{_esc(title)}</h3><p>{_esc(text)}</p></div>'
            for title, text in cards
        )
        + "</div>"
    )
    return _figure(
        "Which to pick, by job",
        body,
        "Desktop crawling is the remaining shape: Screaming Frog is the "
        "industry standard, with a capped free tier and paid licenses "
        "past that (pricing not verified here).",
        "Decision cards by job: one URL goes to Lighthouse or PageSpeed "
        "Insights; site-wide audits without paid APIs go to this tool, "
        "LibreCrawl, SiteOne, or SEOnaut; a site you own starts with "
        "Google Search Console; rank, keywords, and backlinks need "
        "OpenSEO or SerpBear plus a paid data API.",
    )


VISUALS = {
    "short-version": _short_version,
    "pipeline": _pipeline,
    "maintenance": _maintenance,
    "benchmark": _benchmark,
    "severity": _severity,
    "lighthouse-weights": _lighthouse_weights,
    "python-node": _python_node,
    "which-to-pick": _which_to_pick,
}


def render_visual(name: str) -> str:
    """Return the HTML for a named visual, or a visible placeholder.

    Unknown names render as a loud note instead of vanishing, and a test
    asserts every marker in docs/research.md resolves.
    """
    builder = VISUALS.get(name)
    if builder is None:
        return f'<p class="alert">Unknown research visual: {_esc(name)}</p>'
    return builder()
