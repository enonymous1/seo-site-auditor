"""Severity-ranked technical/on-page SEO checks over crawled SiteData."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from urllib.parse import urljoin, urlparse

from .crawler import PageData, SiteData, normalize_url

# code -> (severity, title, plain-language fix hint)
CHECKS: dict[str, tuple[str, str, str]] = {
    "http-error": (
        "critical",
        "Page returns an error status",
        "Fix the page or remove links to it.",
    ),
    "fetch-error": (
        "critical",
        "Page could not be fetched",
        "Check the server, DNS, and TLS for this URL.",
    ),
    "broken-internal-link": (
        "critical",
        "Broken internal link",
        "Update or remove the link target.",
    ),
    "redirect-loop": (
        "critical",
        "Redirect loop",
        "Break the loop so the URL resolves to a real page.",
    ),
    "missing-title": ("high", "Missing <title>", "Add a unique, descriptive title tag."),
    "duplicate-title": ("high", "Duplicate title", "Give each page its own title."),
    "missing-meta-description": (
        "high",
        "Missing meta description",
        "Add a meta description that summarises the page.",
    ),
    "duplicate-meta-description": (
        "medium",
        "Duplicate meta description",
        "Write a page-specific description.",
    ),
    "missing-h1": ("high", "Missing H1", "Add one H1 that states the page topic."),
    "multiple-h1": ("medium", "Multiple H1s", "Keep a single H1; demote the rest to H2."),
    "noindex": ("high", "Page is noindex", "Remove noindex if this page should appear in search."),
    "canonical-other-host": (
        "high",
        "Canonical points to another host",
        "Point the canonical at this site, or confirm the move is intended.",
    ),
    "broken-external-link": (
        "medium",
        "Broken external link",
        "Update or remove the outbound link.",
    ),
    "invalid-jsonld": ("high", "Invalid JSON-LD", "Fix the JSON syntax so structured data parses."),
    "missing-robots-txt": (
        "medium",
        "No robots.txt",
        "Add a robots.txt (even allow-all) naming the sitemap.",
    ),
    "missing-sitemap": (
        "medium",
        "No sitemap.xml found",
        "Publish a sitemap and reference it from robots.txt.",
    ),
    "invalid-sitemap": (
        "high",
        "Sitemap is not valid XML",
        "Fix the sitemap XML so crawlers can parse it.",
    ),
    "title-too-long": (
        "medium",
        "Title likely truncated in results",
        "Shorten the title to about 60 characters.",
    ),
    "title-too-short": ("low", "Very short title", "Expand the title to describe the page."),
    "meta-description-too-long": (
        "low",
        "Meta description likely truncated",
        "Shorten to about 160 characters.",
    ),
    "meta-description-too-short": (
        "low",
        "Very short meta description",
        "Expand to a useful one-to-two sentence summary.",
    ),
    "heading-order-skip": (
        "low",
        "Heading levels skip",
        "Use headings in order (H2 before H3, etc.).",
    ),
    "missing-canonical": ("medium", "Missing canonical", "Add a self-referencing canonical link."),
    "canonical-chain": (
        "medium",
        "Canonical points at a redirecting URL",
        "Point the canonical directly at the final URL.",
    ),
    "missing-og-tags": (
        "medium",
        "Missing Open Graph tags",
        "Add og:title, og:description, og:image, og:url.",
    ),
    "missing-twitter-card": (
        "low",
        "Missing Twitter card tags",
        "Add twitter:card (and title/description/image).",
    ),
    "og-image-unfetchable": (
        "medium",
        "og:image could not be fetched/parsed",
        "Use a reachable PNG/JPEG/WebP og:image.",
    ),
    "og-image-size-mismatch": (
        "medium",
        "Declared og:image size does not match the image",
        "Set og:image:width/height to the actual pixel size.",
    ),
    "missing-alt": (
        "medium",
        "Images missing alt text",
        'Add alt text, or alt="" for purely decorative images.',
    ),
    "redirect-chain": ("medium", "Redirect chain (2+ hops)", "Link directly to the final URL."),
    "orphan-in-sitemap": (
        "medium",
        "In sitemap but not linked internally",
        "Link to it from a relevant page, or drop it from the sitemap.",
    ),
    "linked-not-in-sitemap": (
        "low",
        "Linked page missing from sitemap",
        "Add it to the sitemap if it should be indexed.",
    ),
    "thin-content": ("medium", "Thin content", "Expand the page or merge it into a stronger page."),
    "missing-lang": (
        "medium",
        "Missing html lang attribute",
        'Add lang="en" (or the page language) to <html>.',
    ),
    "missing-viewport": ("medium", "Missing viewport meta", "Add a responsive viewport meta tag."),
    "mixed-content": ("high", "Mixed content on HTTPS page", "Load every asset over HTTPS."),
    "duplicate-content": (
        "medium",
        "Duplicate page content",
        "Differentiate the pages or canonicalise to one.",
    ),
    "slow-response": ("low", "Slow server response", "Investigate server/TTFB; aim under ~800 ms."),
    "relative-canonical": ("low", "Canonical is a relative URL", "Use an absolute canonical URL."),
    "invalid-robots-txt": (
        "medium",
        "robots.txt has invalid lines",
        "Fix robots.txt; Sitemap: lines must be absolute URLs.",
    ),
    "large-page": (
        "low",
        "Very large HTML page",
        "Trim inline data/scripts; aim under ~500 KB of HTML.",
    ),
    "generic-link-text": (
        "low",
        "Links with generic anchor text",
        "Use descriptive link text that says where the link goes.",
    ),
    "uncrawlable-anchor": (
        "medium",
        "Anchors crawlers cannot follow",
        "Give links a real href destination; use a button for click actions.",
    ),
}

# Generic anchor phrases, following Lighthouse's link-text audit list
# (plus "read more" / "more info", which say as little out of context).
GENERIC_LINK_TEXT = {
    "click here",
    "click this",
    "go",
    "here",
    "this",
    "start",
    "right here",
    "more",
    "learn more",
    "read more",
    "more info",
}

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@dataclass
class Finding:
    code: str
    severity: str
    url: str
    evidence: str
    hint: str

    def as_dict(self) -> dict:
        return asdict(self)


def _finding(code: str, url: str, evidence: str) -> Finding:
    severity, _title, hint = CHECKS[code]
    return Finding(code=code, severity=severity, url=url, evidence=evidence, hint=hint)


def run_checks(site: SiteData) -> list[Finding]:
    findings: list[Finding] = []
    pages = site.pages
    by_url = {normalize_url(p.url): p for p in pages}
    by_final = {normalize_url(p.final_url): p for p in pages if p.final_url}
    # Pages reached via redirects carry the target's content; counting them
    # as their own page would fabricate duplicate title/content findings.
    html_pages = [
        p for p in pages if p.status == 200 and "html" in p.content_type and not p.redirect_chain
    ]

    for error in site.robots_errors:
        findings.append(_finding("invalid-robots-txt", site.origin + "/robots.txt", error))
    if not site.robots_present:
        findings.append(
            _finding(
                "missing-robots-txt", site.origin + "/robots.txt", "robots.txt not found (non-200)"
            )
        )
    if not site.sitemap_present:
        findings.append(
            _finding(
                "missing-sitemap",
                site.origin + "/sitemap.xml",
                "No sitemap found via robots.txt or /sitemap.xml",
            )
        )
    elif not site.sitemap_valid:
        findings.append(
            _finding("invalid-sitemap", site.origin + "/sitemap.xml", "Sitemap XML failed to parse")
        )

    titles = Counter(p.title for p in html_pages if p.title)
    descriptions = Counter(p.meta_description for p in html_pages if p.meta_description)
    hashes: dict[str, list[PageData]] = defaultdict(list)
    for page in html_pages:
        if page.content_hash:
            hashes[page.content_hash].append(page)

    linked_internal: set[str] = set()
    for page in html_pages:
        linked_internal.update(normalize_url(link) for link in page.internal_links)

    for page in pages:
        url = page.final_url or page.url
        if page.error and page.error != "Redirect loop":
            findings.append(_finding("fetch-error", page.url, page.error))
        if page.error == "Redirect loop":
            findings.append(_finding("redirect-loop", page.url, " -> ".join(page.redirect_chain)))
        if page.status and page.status >= 400 and page.status != 429:
            findings.append(_finding("http-error", page.url, f"HTTP {page.status}"))
        if len(page.redirect_chain) >= 2 and page.error != "Redirect loop":
            findings.append(
                _finding(
                    "redirect-chain",
                    page.url,
                    f"{len(page.redirect_chain)} hops to {page.final_url}",
                )
            )
        if page.response_ms is not None and page.response_ms > 3000:
            findings.append(_finding("slow-response", url, f"{page.response_ms} ms"))
        if page.size_bytes is not None and page.size_bytes > 500_000:
            findings.append(_finding("large-page", url, f"{page.size_bytes} bytes"))
        if page not in html_pages:
            continue

        if not page.title:
            findings.append(_finding("missing-title", url, "No <title> text"))
        else:
            if titles[page.title] > 1:
                findings.append(
                    _finding(
                        "duplicate-title",
                        url,
                        f"Title shared by {titles[page.title]} pages: {page.title!r}",
                    )
                )
            if len(page.title) > 60:
                findings.append(
                    _finding("title-too-long", url, f"{len(page.title)} chars: {page.title!r}")
                )
            if len(page.title) < 10:
                findings.append(
                    _finding("title-too-short", url, f"{len(page.title)} chars: {page.title!r}")
                )
        if not page.meta_description:
            findings.append(_finding("missing-meta-description", url, "No meta description"))
        else:
            if descriptions[page.meta_description] > 1:
                findings.append(
                    _finding(
                        "duplicate-meta-description",
                        url,
                        f"Shared by {descriptions[page.meta_description]} pages",
                    )
                )
            if len(page.meta_description) > 160:
                findings.append(
                    _finding(
                        "meta-description-too-long", url, f"{len(page.meta_description)} chars"
                    )
                )
            if len(page.meta_description) < 50:
                findings.append(
                    _finding(
                        "meta-description-too-short", url, f"{len(page.meta_description)} chars"
                    )
                )
        if not page.h1s:
            findings.append(_finding("missing-h1", url, "No H1 heading"))
        elif len(page.h1s) > 1:
            findings.append(_finding("multiple-h1", url, f"{len(page.h1s)} H1s: {page.h1s}"))
        previous = 0
        for level, _text in page.headings:
            if previous and level > previous + 1:
                findings.append(
                    _finding("heading-order-skip", url, f"H{previous} followed by H{level}")
                )
                break
            previous = level
        if page.robots_meta and "noindex" in page.robots_meta.lower():
            findings.append(_finding("noindex", url, f"robots meta: {page.robots_meta}"))
        if page.canonical_raw and not page.canonical_raw.startswith(("http://", "https://")):
            findings.append(
                _finding("relative-canonical", url, f"Canonical href: {page.canonical_raw}")
            )
        if not page.canonical:
            findings.append(_finding("missing-canonical", url, "No canonical link"))
        else:
            if urlparse(page.canonical).hostname != urlparse(url).hostname:
                findings.append(
                    _finding("canonical-other-host", url, f"Canonical: {page.canonical}")
                )
            target = by_url.get(normalize_url(page.canonical))
            if target is not None and target.redirect_chain:
                findings.append(
                    _finding(
                        "canonical-chain",
                        url,
                        f"Canonical {page.canonical} redirects to {target.final_url}",
                    )
                )
        missing_og = [
            k for k in ("og:title", "og:description", "og:image", "og:url") if k not in page.og
        ]
        if missing_og:
            findings.append(_finding("missing-og-tags", url, f"Missing: {', '.join(missing_og)}"))
        if "twitter:card" not in page.twitter:
            findings.append(_finding("missing-twitter-card", url, "No twitter:card meta"))
        og_image = page.og.get("og:image")
        if og_image:
            absolute = normalize_url(urljoin(url, og_image))
            actual = site.og_image_sizes.get(absolute)
            if absolute in site.og_image_sizes and actual is None:
                findings.append(_finding("og-image-unfetchable", url, absolute))
            elif actual is not None:
                declared_w = page.og.get("og:image:width")
                declared_h = page.og.get("og:image:height")
                if declared_w and declared_h:
                    try:
                        declared = (int(declared_w), int(declared_h))
                    except ValueError:
                        declared = None
                    if declared is not None and declared != actual:
                        findings.append(
                            _finding(
                                "og-image-size-mismatch",
                                url,
                                f"Declared {declared[0]}x{declared[1]}, "
                                f"actual {actual[0]}x{actual[1]}",
                            )
                        )
        for block in page.jsonld_blocks:
            try:
                json.loads(block)
            except json.JSONDecodeError as exc:
                findings.append(_finding("invalid-jsonld", url, f"JSON-LD parse error: {exc.msg}"))
        missing_alt = [img for img in page.images if img.get("alt") is None]
        if missing_alt:
            findings.append(
                _finding(
                    "missing-alt",
                    url,
                    f"{len(missing_alt)} image(s) without alt, e.g. {missing_alt[0].get('src')}",
                )
            )
        if page.word_count < 100:
            findings.append(_finding("thin-content", url, f"{page.word_count} words"))
        if not page.lang:
            findings.append(_finding("missing-lang", url, "No lang attribute on <html>"))
        if not page.viewport:
            findings.append(_finding("missing-viewport", url, "No viewport meta"))
        if page.mixed_content:
            findings.append(
                _finding("mixed-content", url, f"http asset(s): {page.mixed_content[:3]}")
            )
        for link in page.internal_links:
            target = by_url.get(normalize_url(link)) or by_final.get(normalize_url(link))
            if target is not None and target.status and target.status >= 400:
                findings.append(
                    _finding("broken-internal-link", url, f"Links to {link} (HTTP {target.status})")
                )
        generic = [
            anchor
            for anchor in page.anchors
            if anchor.get("text", "").strip().lower().strip(".!") in GENERIC_LINK_TEXT
        ]
        if generic:
            examples = ", ".join(
                f"{anchor['text']!r} -> {anchor.get('href') or '(no href)'}"
                for anchor in generic[:3]
            )
            findings.append(
                _finding(
                    "generic-link-text",
                    url,
                    f"{len(generic)} generic link(s): {examples}",
                )
            )
        uncrawlable = [
            anchor
            for anchor in page.anchors
            if not (anchor.get("href") or "").strip()
            or (anchor.get("href") or "").strip().lower().startswith("javascript:")
        ]
        if uncrawlable:
            examples = ", ".join(
                f"{anchor.get('text') or '(no text)'!r} href={anchor.get('href')!r}"
                for anchor in uncrawlable[:3]
            )
            findings.append(
                _finding(
                    "uncrawlable-anchor",
                    url,
                    f"{len(uncrawlable)} anchor(s) with missing, empty, or "
                    f"javascript: href: {examples}",
                )
            )
        for link in page.external_links:
            if link in site.external_status:
                status = site.external_status[link]
                if status is None or status >= 400:
                    findings.append(
                        _finding(
                            "broken-external-link",
                            url,
                            f"Links to {link} (HTTP {status or 'unreachable'})",
                        )
                    )

    for digest, group in hashes.items():
        if len(group) > 1:
            for page in group:
                findings.append(
                    _finding(
                        "duplicate-content",
                        page.final_url or page.url,
                        f"Identical body text on {len(group)} pages (hash {digest[:12]})",
                    )
                )

    sitemap_set = {normalize_url(u) for u in site.sitemap_urls}
    if sitemap_set:
        start = normalize_url(site.start_url)
        for sitemap_url in sorted(sitemap_set):
            if sitemap_url != start and sitemap_url not in linked_internal:
                findings.append(
                    _finding(
                        "orphan-in-sitemap",
                        sitemap_url,
                        "Listed in sitemap, no internal links found",
                    )
                )
        for page in html_pages:
            page_url = normalize_url(page.final_url or page.url)
            if page_url not in sitemap_set and not (
                page.robots_meta and "noindex" in page.robots_meta.lower()
            ):
                findings.append(
                    _finding("linked-not-in-sitemap", page_url, "Crawled page absent from sitemap")
                )

    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.code, f.url))
    return findings


def summarise(findings: list[Finding]) -> dict[str, int]:
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for finding in findings:
        counts[finding.severity] += 1
    return counts
