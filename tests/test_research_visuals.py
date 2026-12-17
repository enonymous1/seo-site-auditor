"""Research visuals must match docs/research.md figures exactly."""

import re
from pathlib import Path

from seo_auditor import research_visuals as visuals
from seo_auditor.app import create_app
from seo_auditor.markdown import render_markdown

ROOT = Path(__file__).resolve().parent.parent
RESEARCH_MD = (ROOT / "docs" / "research.md").read_text(encoding="utf-8")


def test_visual_figures_match_research_markdown():
    # Benchmark bars.
    assert f"{visuals.BENCHMARK_OURS}/{visuals.BENCHMARK_TOTAL}" in RESEARCH_MD
    assert f"about {visuals.BENCHMARK_LIBRECRAWL}/{visuals.BENCHMARK_TOTAL}" in RESEARCH_MD
    assert visuals.SITEONE_SEO_SCORE in RESEARCH_MD
    assert f"SEO {visuals.LIGHTHOUSE_FIXTURE_HOME_SEO}" in RESEARCH_MD
    assert f"SEO {visuals.LIGHTHOUSE_FIXTURE_ISSUE_SEO}" in RESEARCH_MD
    # Lighthouse weights: about 4 vs 1 each, about a third of the total.
    assert "weighted about 4 against 1" in RESEARCH_MD
    assert "about a third of the total weight" in RESEARCH_MD
    total = visuals.LIGHTHOUSE_IS_CRAWLABLE_WEIGHT + len(visuals.LIGHTHOUSE_OTHER_AUDITS)
    assert abs(visuals.LIGHTHOUSE_IS_CRAWLABLE_WEIGHT / total - 1 / 3) < 0.03
    for audit in visuals.LIGHTHOUSE_OTHER_AUDITS:
        assert f"`{audit}`" in RESEARCH_MD
    # Live-site severity counts.
    for site in visuals.LIVE_SITES:
        assert site["site"] in RESEARCH_MD
        counts = (
            f"{site['critical']} critical / {site['high']} high / "
            f"{site['medium']} medium / {site['low']} low"
        )
        short = f"{site['critical']} / {site['high']} / {site['medium']} / {site['low']}"
        assert counts in RESEARCH_MD or short in RESEARCH_MD, site
    # Maintenance dates.
    for tool, pushed, _excluded in visuals.MAINTENANCE:
        assert tool in RESEARCH_MD
        assert pushed in RESEARCH_MD, (tool, pushed)


def test_every_visual_marker_resolves():
    markers = re.findall(r"<!--\s*visual:([a-z0-9-]+)\s*-->", RESEARCH_MD)
    assert markers, "research.md should carry visual markers"
    for name in markers:
        assert name in visuals.VISUALS, name
    html = render_markdown(RESEARCH_MD)
    assert "Unknown research visual" not in html
    assert html.count('class="visual"') == len(markers)


def test_visuals_are_accessible_and_self_contained():
    for name, builder in visuals.VISUALS.items():
        html = builder()
        assert 'role="img"' in html and "aria-label=" in html, name
        assert "http://" not in html and "https://" not in html, name
        assert "\u2014" not in html, name


def test_research_page_pills_anchors_and_charts(tmp_path):
    app = create_app(db_path=str(tmp_path / "test.sqlite3"))
    text = app.test_client().get("/research/").data.decode()
    for anchor in (
        "tool-landscape-active-and-well-maintained-only",
        "benchmark-ground-truth-fixture-2026-12-16",
        "what-lighthouse-seo-actually-checks",
        "python-vs-node-for-seo-crawling",
        "which-to-pick",
    ):
        assert f'href="#{anchor}"' in text, anchor
        assert f'id="{anchor}"' in text, anchor
    # Key chart labels present as text, not color alone.
    for label in ("28/28", "about 25/28", "is-crawlable", "11 medium, 75 low"):
        assert label in text, label
    assert "self-graded" in text or "regression guarantee" in text
