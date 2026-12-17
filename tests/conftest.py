import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "benchmark"))

import fixture_site  # noqa: E402

from seo_auditor.crawler import CrawlConfig, Crawler  # noqa: E402


def fixture_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host != "fixture.test":
            return httpx.Response(404, text="external dead")
        path = request.url.path or "/"
        status, content_type, body, headers = fixture_site.PAGES.get(
            path, (404, "text/html", b"<h1>Not found</h1>", {})
        )
        if content_type.startswith("text/html"):
            body = body.replace(
                b'rel="canonical" href="/',
                b'rel="canonical" href="https://fixture.test/',
            ).replace(
                b'property="og:url" content="/',
                b'property="og:url" content="https://fixture.test/',
            )
        if path == "/robots.txt":
            body = body.replace(b"Sitemap: /", b"Sitemap: https://fixture.test/")
        if path == "/sitemap.xml":
            body = body.replace(b"<loc>/", b"<loc>https://fixture.test/")
        return httpx.Response(
            status, content=body, headers={"content-type": content_type, **headers}
        )

    return httpx.MockTransport(handler)


@pytest.fixture()
def fixture_crawl():
    config = CrawlConfig(
        start_url="https://fixture.test/", max_pages=50, delay_seconds=0, concurrency=1
    )
    crawler = Crawler(config, transport=fixture_transport())
    site = crawler.crawl()
    crawler.close()
    return site
