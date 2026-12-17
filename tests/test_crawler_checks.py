from urllib.parse import urlparse

import fixture_site
import httpx
import pytest

from seo_auditor.checks import CHECKS, run_checks, summarise
from seo_auditor.crawler import (
    CrawlConfig,
    Crawler,
    SSRFBlocked,
    assert_public_target,
    image_dimensions,
)


def test_ground_truth_recall(fixture_crawl):
    findings = run_checks(fixture_crawl)
    found = {(f.code, urlparse(f.url).path or "/") for f in findings}
    missing = [item for item in fixture_site.GROUND_TRUTH if item not in found]
    assert missing == [], f"planted issues not detected: {missing}"
    extra = sorted(found - set(fixture_site.GROUND_TRUTH))
    assert extra == [], f"false positives on fixture: {extra}"


def test_no_false_positives_on_clean_home(fixture_crawl):
    findings = run_checks(fixture_crawl)
    home_codes = {f.code for f in findings if urlparse(f.url).path == "/"}
    # Home itself is clean; only its outbound broken links are findings.
    assert home_codes == {"broken-internal-link", "broken-external-link"}


def test_check_registry_size_and_severities(fixture_crawl):
    assert len(CHECKS) >= 30
    findings = run_checks(fixture_crawl)
    assert all(f.severity in {"critical", "high", "medium", "low"} for f in findings)
    assert all(f.hint and f.evidence for f in findings)
    summary = summarise(findings)
    assert sum(summary.values()) == len(findings)


def test_robots_respected_and_override():
    pages = {
        "/robots.txt": (200, "text/plain", b"User-agent: *\nDisallow: /private\n", {}),
        "/": (
            200,
            "text/html",
            b'<html lang="en"><head><title>Home Page Title</title></head>'
            b'<body><h1>Home</h1><a href="/private">p</a><a href="/ok">ok</a></body></html>',
            {},
        ),
        "/private": (200, "text/html", b"<title>Private</title>", {}),
        "/ok": (200, "text/html", b"<title>OK Page Title</title>", {}),
        "/sitemap.xml": (404, "text/plain", b"", {}),
    }

    def handler(request):
        status, ctype, body, headers = pages.get(request.url.path, (404, "text/html", b"", {}))
        return httpx.Response(status, content=body, headers={"content-type": ctype, **headers})

    config = CrawlConfig(start_url="https://fixture.test/", delay_seconds=0)
    site = Crawler(config, transport=httpx.MockTransport(handler)).crawl()
    crawled = {p.url for p in site.pages}
    assert "https://fixture.test/private" not in crawled
    assert site.skipped_robots == ["https://fixture.test/private"]

    config2 = CrawlConfig(start_url="https://fixture.test/", delay_seconds=0, respect_robots=False)
    site2 = Crawler(config2, transport=httpx.MockTransport(handler)).crawl()
    assert "https://fixture.test/private" in {p.url for p in site2.pages}


def test_page_cap_and_depth_cap(fixture_crawl):
    assert len(fixture_crawl.pages) <= 50
    config = CrawlConfig(start_url="https://fixture.test/", delay_seconds=0, max_pages=3)
    from conftest import fixture_transport

    site = Crawler(config, transport=fixture_transport()).crawl()
    assert len(site.pages) == 3


def test_429_aborts_crawl():
    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404, text="")
        return httpx.Response(429, text="slow down")

    config = CrawlConfig(start_url="https://fixture.test/", delay_seconds=0)
    site = Crawler(config, transport=httpx.MockTransport(handler)).crawl()
    assert site.aborted_reason is not None
    assert "429" in site.aborted_reason


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://10.0.0.5/",
        "http://192.168.1.1/",
        "http://[::1]/",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost:8765/",
        "http://printer.local/",
    ],
)
def test_ssrf_guard_blocks_private(url):
    with pytest.raises(SSRFBlocked):
        assert_public_target(url, allow_local=False)


def test_ssrf_guard_allow_local_flag():
    assert_public_target("http://127.0.0.1:8971/", allow_local=True)  # no raise


def test_image_dimensions_png():
    assert image_dimensions(fixture_site.PAGES["/og.png"][2]) == (1200, 630)
    assert image_dimensions(b"not an image") is None


def test_relative_canonical_and_invalid_robots_line():
    pages = {
        "/robots.txt": (200, "text/plain", b"User-agent: *\nSitemap: /sitemap.xml\n", {}),
        "/": (
            200,
            "text/html",
            b'<html lang="en"><head><title>Home Page Title</title>'
            b'<link rel="canonical" href="/"></head>'
            b"<body><h1>Home</h1></body></html>",
            {},
        ),
        "/sitemap.xml": (404, "text/plain", b"", {}),
    }

    def handler(request):
        status, ctype, body, headers = pages.get(request.url.path, (404, "text/html", b"", {}))
        return httpx.Response(status, content=body, headers={"content-type": ctype, **headers})

    config = CrawlConfig(start_url="https://fixture.test/", delay_seconds=0)
    site = Crawler(config, transport=httpx.MockTransport(handler)).crawl()
    codes = {f.code for f in run_checks(site)}
    assert "relative-canonical" in codes
    assert "invalid-robots-txt" in codes


def test_generic_link_text_and_uncrawlable_anchors():
    body = (
        b'<html lang="en"><head><title>Anchor Fixture Page</title></head><body>'
        b"<h1>Anchors</h1>"
        b'<a href="/target">click here</a>'
        b'<a href="/other">Read more</a>'
        b'<a href="/good">Descriptive destination label</a>'
        b'<a href="javascript:void(0)">Do a thing</a>'
        b'<a href="">Empty href</a>'
        b"<a>No href at all</a>"
        b"</body></html>"
    )
    pages = {
        "/robots.txt": (404, "text/plain", b"", {}),
        "/": (200, "text/html", body, {}),
        "/sitemap.xml": (404, "text/plain", b"", {}),
    }

    def handler(request):
        status, ctype, content, headers = pages.get(request.url.path, (404, "text/html", b"", {}))
        return httpx.Response(status, content=content, headers={"content-type": ctype, **headers})

    config = CrawlConfig(start_url="https://fixture.test/", delay_seconds=0, max_depth=0)
    site = Crawler(config, transport=httpx.MockTransport(handler)).crawl()
    findings = run_checks(site)
    by_code = {f.code: f for f in findings}
    assert "generic-link-text" in by_code
    assert "2 generic link(s)" in by_code["generic-link-text"].evidence
    assert "click here" in by_code["generic-link-text"].evidence
    assert by_code["generic-link-text"].severity == "low"
    assert "uncrawlable-anchor" in by_code
    assert "3 anchor(s)" in by_code["uncrawlable-anchor"].evidence
    assert "javascript:void(0)" in by_code["uncrawlable-anchor"].evidence
    assert by_code["uncrawlable-anchor"].severity == "medium"
    assert len(CHECKS) == 43
