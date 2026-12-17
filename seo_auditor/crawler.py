"""Polite same-origin crawl engine.

Patterns carried over from crawling-toolkit: robots-first, crawl-delay,
429 abort, identifying User-Agent, tests never crawl the live web
(a transport can be injected for fixture tests).
"""

from __future__ import annotations

import hashlib
import ipaddress
import re
import socket
import struct
import time
import xml.etree.ElementTree as ET
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from . import USER_AGENT

REDIRECT_STATUSES = {301, 302, 303, 307, 308}
SKIP_SCHEMES = {"mailto", "tel", "javascript", "data", "sms", "ftp"}


@dataclass
class CrawlConfig:
    start_url: str
    max_pages: int = 100
    max_depth: int = 5
    delay_seconds: float = 0.5
    concurrency: int = 1
    timeout_seconds: float = 15.0
    respect_robots: bool = True
    allow_local: bool = False
    max_external_checks: int = 50
    user_agent: str = USER_AGENT

    def clamped(self) -> CrawlConfig:
        self.max_pages = max(1, min(self.max_pages, 5000))
        self.max_depth = max(0, min(self.max_depth, 20))
        self.delay_seconds = max(0.0, min(self.delay_seconds, 30.0))
        self.concurrency = max(1, min(self.concurrency, 4))
        self.max_external_checks = max(0, min(self.max_external_checks, 500))
        return self


@dataclass
class PageData:
    url: str
    final_url: str = ""
    status: int | None = None
    redirect_chain: list[str] = field(default_factory=list)
    depth: int = 0
    response_ms: int | None = None
    size_bytes: int | None = None
    content_type: str = ""
    title: str | None = None
    meta_description: str | None = None
    canonical: str | None = None
    canonical_raw: str | None = None
    robots_meta: str | None = None
    h1s: list[str] = field(default_factory=list)
    headings: list[tuple[int, str]] = field(default_factory=list)
    lang: str | None = None
    viewport: str | None = None
    og: dict[str, str] = field(default_factory=dict)
    twitter: dict[str, str] = field(default_factory=dict)
    jsonld_blocks: list[str] = field(default_factory=list)
    images: list[dict] = field(default_factory=list)
    internal_links: list[str] = field(default_factory=list)
    anchors: list[dict] = field(default_factory=list)
    external_links: list[str] = field(default_factory=list)
    word_count: int = 0
    content_hash: str = ""
    mixed_content: list[str] = field(default_factory=list)
    error: str | None = None

    @property
    def is_html(self) -> bool:
        return "html" in self.content_type or (self.status == 200 and bool(self.title is not None))


@dataclass
class SiteData:
    start_url: str
    origin: str
    pages: list[PageData] = field(default_factory=list)
    robots_present: bool = False
    robots_valid: bool = False
    robots_sitemaps: list[str] = field(default_factory=list)
    robots_errors: list[str] = field(default_factory=list)
    sitemap_present: bool = False
    sitemap_valid: bool = False
    sitemap_urls: list[str] = field(default_factory=list)
    external_status: dict[str, int | None] = field(default_factory=dict)
    og_image_sizes: dict[str, tuple[int, int] | None] = field(default_factory=dict)
    aborted_reason: str | None = None
    skipped_robots: list[str] = field(default_factory=list)


class SSRFBlocked(ValueError):
    pass


def assert_public_target(url: str, allow_local: bool, resolve_dns: bool = True) -> None:
    """Block private/loopback/link-local/reserved targets unless allow_local.

    Note: this resolves DNS before fetching; a hostile DNS record could
    rebind between check and connect (TOCTOU). Documented in README.
    When an egress proxy resolves DNS instead (resolve_dns=False), local
    resolution results are meaningless (fake-IP proxies return reserved
    ranges for public hosts), so only literal IPs and local hostnames
    are blocked; the proxy is then the SSRF boundary.
    """
    if allow_local:
        return
    host = urlparse(url).hostname
    if not host:
        raise SSRFBlocked(f"No host in URL: {url}")
    if host in {"localhost"} or host.endswith(".local") or host.endswith(".internal"):
        raise SSRFBlocked(f"Blocked local hostname: {host}")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        if not literal.is_global:
            raise SSRFBlocked(f"Blocked non-public address: {host}")
        return
    if not resolve_dns:
        return
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise SSRFBlocked(f"Cannot resolve host: {host}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise SSRFBlocked(f"Blocked non-public address for {host}: {ip}")


def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path or "/"
    return parsed._replace(fragment="", path=path).geturl()


def image_dimensions(data: bytes) -> tuple[int, int] | None:
    """Parse PNG/JPEG/GIF/WebP dimensions from header bytes (stdlib only)."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
            width, height = struct.unpack(">II", data[16:24])
            return width, height
        if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
            width, height = struct.unpack("<HH", data[6:10])
            return width, height
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
            if data[12:16] == b"VP8X":
                width = int.from_bytes(data[24:27], "little") + 1
                height = int.from_bytes(data[27:30], "little") + 1
                return width, height
            return None
        if data[:2] == b"\xff\xd8":  # JPEG: scan for SOF0/SOF2
            idx = 2
            while idx + 9 < len(data):
                if data[idx] != 0xFF:
                    idx += 1
                    continue
                marker = data[idx + 1]
                if marker in (0xC0, 0xC2):
                    height, width = struct.unpack(">HH", data[idx + 5 : idx + 9])
                    return width, height
                length = struct.unpack(">H", data[idx + 2 : idx + 4])[0]
                idx += 2 + length
    except (struct.error, IndexError):
        return None
    return None


class Crawler:
    def __init__(
        self,
        config: CrawlConfig,
        transport: httpx.BaseTransport | None = None,
        progress=None,
    ):
        self.config = config.clamped()
        self.transport = transport
        self.progress = progress or (lambda msg, done, queued: None)
        parsed = urlparse(self.config.start_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Start URL must be an http(s) URL with a host")
        self.origin = f"{parsed.scheme}://{parsed.netloc}"
        self.host = parsed.hostname
        self._proxy_active = False
        kwargs: dict = {
            "timeout": self.config.timeout_seconds,
            "headers": {"User-Agent": self.config.user_agent},
            "follow_redirects": False,
        }
        if transport is not None:
            kwargs["transport"] = transport
        else:
            # VM/self-host egress: explicit proxy/verify, never trust_env
            # (NO_PROXY IPv6 entries crash httpx env parsing).
            import os

            kwargs["trust_env"] = False
            proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
            # An explicit proxy would also intercept loopback fixture
            # traffic (httpx proxy= ignores NO_PROXY); local audits go direct.
            if proxy and not self.config.allow_local:
                kwargs["proxy"] = proxy
                self._proxy_active = True
            verify = os.environ.get("SSL_CERT_FILE")
            if verify:
                kwargs["verify"] = verify
        self.client = httpx.Client(**kwargs)
        self.robots: RobotFileParser | None = None
        self._last_request = 0.0

    def close(self) -> None:
        self.client.close()

    def _throttle(self) -> None:
        if self.config.delay_seconds <= 0:
            return
        wait = self._last_request + self.config.delay_seconds - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()

    def _guard(self, url: str) -> None:
        if self.transport is None:  # injected transport = fixture tests
            assert_public_target(url, self.config.allow_local, resolve_dns=not self._proxy_active)

    def _get(self, url: str, method: str = "GET") -> httpx.Response:
        self._guard(url)
        self._throttle()
        return self.client.request(method, url)

    # -- robots / sitemap -------------------------------------------------
    def fetch_robots_and_sitemap(self, site: SiteData) -> None:
        robots_url = f"{self.origin}/robots.txt"
        parser = RobotFileParser()
        try:
            resp = self._get(robots_url)
            if resp.status_code == 200:
                site.robots_present = True
                text = resp.text
                parser.parse(text.splitlines())
                site.robots_valid = True
                raw_sitemaps = [
                    line.split(":", 1)[1].strip()
                    for line in text.splitlines()
                    if line.lower().startswith("sitemap:")
                ]
                for raw in raw_sitemaps:
                    if not raw.startswith(("http://", "https://")):
                        site.robots_errors.append(f"Sitemap line is not an absolute URL: {raw}")
                site.robots_sitemaps = [
                    normalize_url(urljoin(robots_url, raw)) for raw in raw_sitemaps
                ]
                delay = parser.crawl_delay(self.config.user_agent)
                if delay:
                    self.config.delay_seconds = max(self.config.delay_seconds, float(delay))
            else:
                parser.parse([])
        except (httpx.HTTPError, SSRFBlocked):
            parser.parse([])
        self.robots = parser

        candidates = list(site.robots_sitemaps) or [f"{self.origin}/sitemap.xml"]
        seen_sitemaps: set[str] = set()
        queue = deque(candidates)
        while queue and len(seen_sitemaps) < 10:
            sm_url = queue.popleft()
            if sm_url in seen_sitemaps:
                continue
            seen_sitemaps.add(sm_url)
            try:
                resp = self._get(sm_url)
            except (httpx.HTTPError, SSRFBlocked):
                continue
            if resp.status_code != 200:
                continue
            site.sitemap_present = True
            try:
                root = ET.fromstring(resp.content)
            except ET.ParseError:
                site.sitemap_valid = False
                continue
            site.sitemap_valid = True
            for elem in root.iter():
                tag = elem.tag.rsplit("}", 1)[-1]
                if tag == "loc" and elem.text:
                    loc = normalize_url(urljoin(sm_url, elem.text.strip()))
                    if root.tag.rsplit("}", 1)[-1] == "sitemapindex":
                        queue.append(loc)
                    else:
                        site.sitemap_urls.append(normalize_url(loc))

    def robots_allows(self, url: str) -> bool:
        if not self.config.respect_robots or self.robots is None:
            return True
        return self.robots.can_fetch(self.config.user_agent, url)

    # -- page fetch -------------------------------------------------------
    def fetch_page(self, url: str, depth: int) -> PageData:
        page = PageData(url=url, depth=depth)
        current = url
        chain: list[str] = []
        started = time.monotonic()
        for _ in range(11):
            try:
                resp = self._get(current)
            except SSRFBlocked as exc:
                page.error = str(exc)
                page.final_url = current
                return page
            except httpx.HTTPError as exc:
                page.error = f"{type(exc).__name__}: {exc}"
                page.final_url = current
                return page
            if resp.status_code == 429:
                page.status = 429
                page.final_url = current
                page.error = "HTTP 429 (rate limited): crawl aborted"
                return page
            if resp.status_code in REDIRECT_STATUSES and resp.headers.get("location"):
                target = normalize_url(urljoin(current, resp.headers["location"]))
                chain.append(current)
                if target in chain or target == current:
                    page.status = resp.status_code
                    page.final_url = target
                    page.redirect_chain = chain + [target]
                    page.error = "Redirect loop"
                    return page
                current = target
                continue
            page.status = resp.status_code
            page.final_url = current
            page.redirect_chain = chain
            page.response_ms = int((time.monotonic() - started) * 1000)
            page.size_bytes = len(resp.content)
            page.content_type = resp.headers.get("content-type", "")
            if resp.status_code == 200 and "html" in page.content_type:
                self._parse_html(page, resp.text)
            return page
        page.error = "Too many redirects (>10)"
        page.final_url = current
        page.redirect_chain = chain
        return page

    def _parse_html(self, page: PageData, html: str) -> None:
        soup = BeautifulSoup(html, "html.parser")
        page.title = soup.title.get_text(strip=True) if soup.title else None
        if page.title == "":
            page.title = None

        def meta(name=None, prop=None):
            tag = soup.find("meta", attrs={"name": name} if name else {"property": prop})
            return tag.get("content", "").strip() if tag and tag.get("content") else None

        page.meta_description = meta(name="description")
        page.robots_meta = meta(name="robots")
        page.viewport = meta(name="viewport")
        canonical = soup.find("link", attrs={"rel": "canonical"})
        page.canonical_raw = canonical.get("href") if canonical else None
        page.canonical = (
            normalize_url(urljoin(page.final_url, canonical["href"]))
            if canonical and canonical.get("href")
            else None
        )
        html_tag = soup.find("html")
        page.lang = html_tag.get("lang") if html_tag else None
        for tag in soup.find_all("meta"):
            prop = tag.get("property", "")
            name = tag.get("name", "")
            if prop.startswith("og:") and tag.get("content"):
                page.og[prop] = tag["content"].strip()
            if name.startswith("twitter:") and tag.get("content"):
                page.twitter[name] = tag["content"].strip()
        page.headings = [
            (int(tag.name[1]), tag.get_text(" ", strip=True))
            for tag in soup.find_all(re.compile(r"^h[1-6]$"))
        ]
        page.h1s = [text for level, text in page.headings if level == 1]
        page.jsonld_blocks = [
            tag.get_text() for tag in soup.find_all("script", attrs={"type": "application/ld+json"})
        ]
        for img in soup.find_all("img"):
            src = img.get("src")
            page.images.append(
                {
                    "src": normalize_url(urljoin(page.final_url, src)) if src else None,
                    "alt": img.get("alt"),
                }
            )
        page.anchors = [
            {
                "text": anchor.get_text(" ", strip=True),
                "href": anchor.get("href"),
            }
            for anchor in soup.find_all("a")
        ]
        internal: list[str] = []
        external: list[str] = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            scheme = urlparse(href).scheme.lower()
            if scheme in SKIP_SCHEMES or href.startswith("#"):
                continue
            absolute = normalize_url(urljoin(page.final_url, href))
            if urlparse(absolute).scheme not in {"http", "https"}:
                continue
            if urlparse(absolute).hostname == self.host:
                if absolute not in internal:
                    internal.append(absolute)
            elif absolute not in external:
                external.append(absolute)
        page.internal_links = internal
        page.external_links = external
        if urlparse(page.final_url).scheme == "https":
            for tag, attr in (("img", "src"), ("script", "src"), ("link", "href")):
                for el in soup.find_all(tag):
                    value = el.get(attr) or ""
                    if value.startswith("http://"):
                        page.mixed_content.append(value)
        text = soup.get_text(" ", strip=True)
        page.word_count = len(text.split())
        page.content_hash = hashlib.sha256(text.encode("utf-8", "ignore")).hexdigest()

    # -- external + og image checks --------------------------------------
    def check_external(self, site: SiteData) -> None:
        urls: list[str] = []
        for page in site.pages:
            for link in page.external_links:
                if link not in urls:
                    urls.append(link)
        for url in urls[: self.config.max_external_checks]:
            status: int | None = None
            try:
                resp = self._get(url, method="HEAD")
                if resp.status_code in (405, 501):
                    resp = self._get(url)
                status = resp.status_code
            except (httpx.HTTPError, SSRFBlocked):
                status = None
            site.external_status[url] = status
            self.progress(f"external check {url}", len(site.external_status), len(urls))

    def check_og_images(self, site: SiteData) -> None:
        for page in site.pages:
            image = page.og.get("og:image")
            if not image:
                continue
            absolute = normalize_url(urljoin(page.final_url, image))
            if absolute in site.og_image_sizes:
                continue
            try:
                resp = self._get(absolute)
                site.og_image_sizes[absolute] = (
                    image_dimensions(resp.content[:65536]) if resp.status_code == 200 else None
                )
            except (httpx.HTTPError, SSRFBlocked):
                site.og_image_sizes[absolute] = None

    # -- main -------------------------------------------------------------
    def crawl(self) -> SiteData:
        site = SiteData(start_url=self.config.start_url, origin=self.origin)
        self._guard(self.config.start_url)
        self.progress("fetching robots.txt and sitemap", 0, 1)
        self.fetch_robots_and_sitemap(site)
        start = normalize_url(self.config.start_url)
        seen: set[str] = {start}
        frontier: list[tuple[str, int]] = [(start, 0)]
        while frontier and len(site.pages) < self.config.max_pages:
            batch = frontier[: self.config.concurrency]
            frontier = frontier[self.config.concurrency :]
            allowed = []
            for url, depth in batch:
                if self.robots_allows(url):
                    allowed.append((url, depth))
                else:
                    site.skipped_robots.append(url)
            if not allowed:
                continue
            if self.config.concurrency == 1:
                results = [self.fetch_page(url, depth) for url, depth in allowed]
            else:
                with ThreadPoolExecutor(max_workers=self.config.concurrency) as pool:
                    results = list(pool.map(lambda item: self.fetch_page(*item), allowed))
            for page in results:
                site.pages.append(page)
                self.progress(f"crawled {page.url}", len(site.pages), len(frontier))
                if page.status == 429:
                    site.aborted_reason = "HTTP 429 received; crawl aborted to stay polite"
                    frontier = []
                    break
                if page.depth < self.config.max_depth and page.status == 200:
                    for link in page.internal_links:
                        if link not in seen:
                            seen.add(link)
                            frontier.append((link, page.depth + 1))
            if site.aborted_reason:
                break
        if not site.aborted_reason:
            self.check_external(site)
            self.check_og_images(site)
        self.progress("crawl complete", len(site.pages), 0)
        return site
