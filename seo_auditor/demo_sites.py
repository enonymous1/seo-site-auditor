"""Fictional fixture sites for the seeded demo audits.

Four small sites on .test domains, served in-process through an httpx
MockTransport at seed time. The real crawler and checks engine run
against them, so every seeded finding is genuine tool output, never a
hand-written row. No network is touched: unknown hosts (the planted
broken external links) get a 404 from the transport itself.

Profiles:
- clean-bakery.test: a healthy small business site, a couple of lows.
- messy-legacy.test: a neglected legacy site, findings at every level.
- thin-js-app.test: a JS-heavy app shell, thin text and dead anchors.
- robots-blocked.test: robots.txt disallows the whole crawl.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

import httpx

# path -> (status, content_type, body, headers)
PageTable = dict[str, tuple[int, str, bytes, dict[str, str]]]


@dataclass(frozen=True)
class DemoSite:
    host: str
    label: str
    created_at: str
    finished_at: str
    pages: PageTable


def _png(width: int, height: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x20\x80\x80" * width for _ in range(min(height, 4)))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def _filler(topic: str, sentences: int = 14) -> str:
    """Unique, comfortably over-thin-threshold body text for a page."""
    lines = [
        f"Our {topic} page explains the details in plain language for visitors.",
        f"People comparing {topic} options usually ask about price and timing first.",
        f"We keep the {topic} information current and check it every season.",
        f"A short {topic} summary helps new visitors decide where to start.",
        f"Long time customers return for the {topic} quality and friendly service.",
        f"Questions about {topic} are welcome by phone, email, or in person.",
        f"The {topic} section links to related pages for anyone who wants more.",
    ]
    return " ".join(lines[i % len(lines)] for i in range(sentences))


def _page(
    host: str,
    path: str,
    title: str | None,
    description: str | None,
    body: str,
    *,
    canonical: str | None = "self",
    lang: bool = True,
    viewport: bool = True,
    og: bool = True,
    og_declared: tuple[int, int] = (1200, 630),
    twitter: bool = True,
    extra_head: str = "",
) -> str:
    head = ['<meta charset="utf-8">']
    if title is not None:
        head.append(f"<title>{title}</title>")
    if description is not None:
        head.append(f'<meta name="description" content="{description}">')
    if viewport:
        head.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    if canonical == "self":
        head.append(f'<link rel="canonical" href="https://{host}{path}">')
    elif canonical:
        head.append(f'<link rel="canonical" href="{canonical}">')
    if og:
        head += [
            f'<meta property="og:title" content="{title or host}">',
            '<meta property="og:description" content="A fictional demo page.">',
            f'<meta property="og:image" content="https://{host}/og.png">',
            f'<meta property="og:image:width" content="{og_declared[0]}">',
            f'<meta property="og:image:height" content="{og_declared[1]}">',
            f'<meta property="og:url" content="https://{host}{path}">',
        ]
    if twitter:
        head.append('<meta name="twitter:card" content="summary_large_image">')
    head.append(extra_head)
    return (
        f"<!doctype html><html{' lang=en' if lang else ''}><head>"
        + "".join(head)
        + f"</head><body>{body}</body></html>"
    )


def _table(entries: dict[str, object]) -> PageTable:
    table: PageTable = {}
    for path, entry in entries.items():
        if isinstance(entry, tuple):
            status, content_type, body, headers = entry
        else:
            status, content_type, body, headers = 200, "text/html; charset=utf-8", entry, {}
        if isinstance(body, str):
            body = body.encode()
        table[path] = (status, content_type, body, headers)
    return table


def _robots(host: str, body: str = "User-agent: *\nAllow: /\n") -> tuple:
    text = body + f"Sitemap: https://{host}/sitemap.xml\n"
    return (200, "text/plain", text, {})


def _sitemap(host: str, paths: list[str]) -> tuple:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(f"<url><loc>https://{host}{path}</loc></url>" for path in paths)
        + "</urlset>"
    )
    return (200, "application/xml", xml, {})


def _nav(paths: list[str]) -> str:
    links = "".join(f'<a href="{path}">{path.strip("/") or "home"} page</a> ' for path in paths)
    return f"<nav>{links}</nav>"


# ---------------------------------------------------------------- clean site

CLEAN_HOST = "clean-bakery.test"
CLEAN_PATHS = ["/", "/menu", "/about", "/team", "/pricing", "/faq", "/contact", "/blog"]


def _clean_site() -> DemoSite:
    host = CLEAN_HOST
    nav = _nav(CLEAN_PATHS)
    pages: dict[str, object] = {
        "/": _page(
            host,
            "/",
            "Clean Bakery: Fresh Bread Daily",
            "A fictional neighbourhood bakery with fresh bread, cakes, and coffee every morning.",
            f"<h1>Clean Bakery</h1><h2>Fresh today</h2><p>{_filler('bakery')}</p>{nav}"
            '<img src="/og.png" alt="Bakery counter with fresh loaves">'
            '<script type="application/ld+json">'
            '{"@context": "https://schema.org", "@type": "Bakery", "name": "Clean Bakery"}'
            "</script>",
        ),
        "/menu": _page(
            host,
            "/menu",
            "Menu and Seasonal Specials",
            "The full fictional bakery menu: sourdough, pastries, celebration cakes, and drinks.",
            f"<h1>Menu</h1><h2>Breads</h2><p>{_filler('menu')}</p>{nav}",
        ),
        "/about": _page(
            host,
            "/about",
            "About Our Family Bakery",
            "How the fictional Clean Bakery started, who bakes, and what we care about most.",
            f"<h1>About us</h1><h2>Our story</h2><p>{_filler('bakery history')}</p>{nav}",
        ),
        "/team": _page(
            host,
            "/team",
            "Meet the Baking Team",
            "Meet the fictional bakers, baristas, and cake decorators behind Clean Bakery.",
            f"<h1>Our team</h1><h2>Bakers</h2><p>{_filler('team')}</p>{nav}"
            '<img src="/og.png" alt="The baking team at work">',
        ),
        "/pricing": _page(
            host,
            "/pricing",
            "Cake Pricing and Orders",
            "Fictional pricing for custom cakes, wedding orders, and wholesale bread accounts.",
            f"<h1>Pricing</h1><h2>Custom cakes</h2><p>{_filler('pricing')}</p>{nav}",
        ),
        "/faq": _page(
            host,
            "/faq",
            "Bakery Questions Answered",
            # Deliberately long: the clean site's one meta-length low.
            "Answers to common fictional bakery questions about ordering ahead, "
            "allergen information, delivery areas, opening hours, gift cards, "
            "wholesale accounts, and how far in advance to book a wedding cake.",
            f"<h1>Questions</h1><h2>Ordering</h2><p>{_filler('questions')}</p>{nav}",
        ),
        "/contact": _page(
            host,
            "/contact",
            "Contact and Opening Hours",
            "Find the fictional Clean Bakery, check opening hours, or send an order enquiry.",
            f"<h1>Contact</h1><h2>Visit us</h2><p>{_filler('contact')}</p>{nav}",
        ),
        "/blog": _page(
            host,
            "/blog",
            "Bakery Notes and Recipes",
            "Fictional bakery notes: seasonal recipes, sourdough tips, and behind the counter.",
            f"<h1>Bakery notes</h1><h2>Latest post</h2><p>{_filler('recipes')}</p>{nav}"
            # Deliberate generic anchor text: a low, not a crisis.
            '<p>Seasonal specials are listed on the menu page. <a href="/menu">read more</a></p>',
        ),
        "/og.png": (200, "image/png", _png(1200, 630), {}),
        "/robots.txt": _robots(host),
        # /blog deliberately absent: one linked-not-in-sitemap low.
        "/sitemap.xml": _sitemap(host, [p for p in CLEAN_PATHS if p != "/blog"]),
    }
    return DemoSite(
        host=host,
        label="clean small business site",
        created_at="2026-12-15T14:05:00+00:00",
        finished_at="2026-12-15T14:05:09+00:00",
        pages=_table(pages),
    )


# ---------------------------------------------------------------- messy site

MESSY_HOST = "messy-legacy.test"
MESSY_PATHS = [
    "/",
    "/products",
    "/products/widgets",
    "/products/gadgets",
    "/about",
    "/about/history",
    "/dup-a",
    "/dup-b",
    "/no-title",
    "/no-meta",
    "/no-h1",
    "/two-h1",
    "/heading-skip",
    "/thin",
    "/noindex",
    "/canonical-other",
    "/canonical-relative",
    "/canonical-chain",
    "/no-canonical",
    "/bad-jsonld",
    "/mixed",
    "/legacy",
    "/gone",
    "/old",
    "/loop",
]


def _messy_site() -> DemoSite:
    host = MESSY_HOST
    # Nav links the content pages; /gone, /old, and /loop are linked from
    # the home page only, so their findings are not repeated per page.
    nav = _nav([p for p in MESSY_PATHS if p not in ("/gone", "/old", "/loop")])
    good_desc = "A fictional legacy page with a properly sized meta description for the demo."
    dup_body = f"<h1>Same heading</h1><p>{_filler('duplicated')}</p>{nav}"
    pages: dict[str, object] = {
        "/": _page(
            host,
            "/",
            "Messy Legacy Co: Home Page",
            "The fictional legacy home page, linking to years of accumulated pages and problems.",
            f"<h1>Messy Legacy Co</h1><p>{_filler('legacy')}</p>{nav}"
            '<a href="/gone">removed page</a> <a href="/old">old landing page</a> '
            '<a href="/loop">looping page</a> '
            '<a href="https://dead-supplier.example.test/catalog">old supplier catalog</a> '
            '<a href="https://partners.example.test/">partner portal</a>',
        ),
        "/products": _page(
            host,
            "/products",
            "Products Overview and Range",
            good_desc,
            f"<h1>Products</h1><p>{_filler('products')}</p>{nav}",
        ),
        "/products/widgets": _page(
            host,
            "/products/widgets",
            "Widgets: The Full Range",
            good_desc,  # duplicate meta description with /products
            f"<h1>Widgets</h1><p>{_filler('widgets')}</p>{nav}",
        ),
        "/products/gadgets": _page(
            host,
            "/products/gadgets",
            "Gadgets: The Full Range",
            "Fictional gadget listings with sizes, colours, and ordering information for buyers.",
            f"<h1>Gadgets</h1><h3>Skipped a heading level</h3><p>{_filler('gadgets')}</p>{nav}"
            '<img src="/og.png">',
            og_declared=(2200, 2933),
        ),
        "/about": _page(
            host,
            "/about",
            "About Messy Legacy Co",
            "About the fictional company, its history, and the team behind the legacy website.",
            f"<h1>About</h1><p>{_filler('company')}</p>{nav}",
            lang=False,
            viewport=False,
            og=False,
            twitter=False,
        ),
        "/about/history": _page(
            host,
            "/about/history",
            "History",
            "Short.",
            f"<h1>History</h1><p>{_filler('history')}</p>{nav}",
        ),
        "/dup-a": _page(host, "/dup-a", "Duplicated Legacy Title Here", good_desc, dup_body),
        "/dup-b": _page(host, "/dup-b", "Duplicated Legacy Title Here", good_desc, dup_body),
        "/no-title": _page(
            host,
            "/no-title",
            None,
            "A fictional page that lost its title tag in some long forgotten template edit.",
            f"<h1>No title here</h1><p>{_filler('untitled')}</p>{nav}",
        ),
        "/no-meta": _page(
            host,
            "/no-meta",
            "Page Without a Meta Description",
            None,
            f"<h1>No meta description</h1><p>{_filler('description')}</p>{nav}",
        ),
        "/no-h1": _page(
            host,
            "/no-h1",
            "Page Without Any H1 Heading",
            "A fictional page whose main heading was demoted to a styled paragraph years ago.",
            f"<h2>Styled like a heading</h2><p>{_filler('headings')}</p>{nav}",
        ),
        "/two-h1": _page(
            host,
            "/two-h1",
            "Page With Two H1 Headings",
            "A fictional page where two templates each added their own top level heading tag.",
            f"<h1>First heading</h1><h1>Second heading</h1><p>{_filler('headings')}</p>{nav}",
        ),
        "/heading-skip": _page(
            host,
            "/heading-skip",
            "Heading Order Problems Page",
            "A fictional page that jumps from H1 straight to H4 for visual sizing reasons.",
            f"<h1>Top</h1><h4>Way too deep</h4><p>{_filler('outline')}</p>{nav}",
        ),
        "/thin": _page(
            host,
            "/thin",
            "Thin Legacy Landing Page",
            "A fictional landing page with almost no copy, built for a campaign long finished.",
            f"<h1>Thin</h1><p>Almost no content lives here.</p>{nav}",
        ),
        "/noindex": _page(
            host,
            "/noindex",
            "Accidentally Noindexed Page",
            "A fictional page still carrying a staging noindex tag nobody remembered to remove.",
            f"<h1>Noindex</h1><p>{_filler('staging')}</p>{nav}",
            extra_head='<meta name="robots" content="noindex">',
        ),
        "/canonical-other": _page(
            host,
            "/canonical-other",
            "Canonical Points Elsewhere",
            "A fictional page canonicalising to a different host after a botched migration.",
            f"<h1>Canonical other</h1><p>{_filler('migration')}</p>{nav}",
            canonical="https://old-host.example.test/canonical-other",
        ),
        "/canonical-relative": _page(
            host,
            "/canonical-relative",
            "Relative Canonical URL Page",
            "A fictional page whose canonical is a relative path instead of an absolute URL.",
            f"<h1>Relative canonical</h1><p>{_filler('canonical')}</p>{nav}",
            canonical="/canonical-relative",
        ),
        "/canonical-chain": _page(
            host,
            "/canonical-chain",
            "Canonical to a Redirect Page",
            "A fictional page whose canonical target itself redirects somewhere else entirely.",
            f"<h1>Canonical chain</h1><p>{_filler('redirects')}</p>{nav}",
            canonical=f"https://{host}/old",
        ),
        "/no-canonical": _page(
            host,
            "/no-canonical",
            "Page Missing Its Canonical",
            "A fictional page with no canonical link at all, one of several template variants.",
            f"<h1>No canonical</h1><p>{_filler('templates')}</p>{nav}",
            canonical=None,
        ),
        "/bad-jsonld": _page(
            host,
            "/bad-jsonld",
            "Broken Structured Data Page",
            "A fictional page whose JSON-LD block has a syntax error and never parses at all.",
            f"<h1>Broken JSON-LD</h1><p>{_filler('structured data')}</p>{nav}"
            '<script type="application/ld+json">{"@type": "Organization",}</script>',
        ),
        "/mixed": _page(
            host,
            "/mixed",
            "Mixed Content Legacy Page",
            "A fictional HTTPS page still loading an image over plain HTTP from the old host.",
            f"<h1>Mixed content</h1><p>{_filler('assets')}</p>{nav}"
            '<img src="http://messy-legacy.test/pixel.png" alt="tracking pixel">',
        ),
        "/legacy": _page(
            host,
            "/legacy",
            "Legacy Landing Page, Still Live",
            "The fictional final destination of the old redirect chain, still indexed by search.",
            f"<h1>Legacy</h1><p>{_filler('landing')}</p>{nav}",
        ),
        "/gone": (404, "text/html; charset=utf-8", "<h1>Gone</h1>", {}),
        "/old": (301, "text/html", "", {"Location": "/older"}),
        "/older": (301, "text/html", "", {"Location": "/legacy"}),
        "/loop": (302, "text/html", "", {"Location": "/loop-2"}),
        "/loop-2": (302, "text/html", "", {"Location": "/loop"}),
        "/hidden-orphan": _page(
            host,
            "/hidden-orphan",
            "Orphan Page in the Sitemap",
            "A fictional page listed in the sitemap but linked from nowhere on the whole site.",
            f"<h1>Orphan</h1><p>{_filler('orphan')}</p>",
        ),
        "/og.png": (200, "image/png", _png(1200, 630), {}),
        "/robots.txt": _robots(host),
        # Most pages listed; a few linked pages omitted (lows), plus the
        # orphan that nothing links to.
        "/sitemap.xml": _sitemap(
            host,
            [p for p in MESSY_PATHS if p not in ("/thin", "/bad-jsonld", "/gone", "/old", "/loop")]
            + ["/hidden-orphan"],
        ),
    }
    return DemoSite(
        host=host,
        label="messy legacy site",
        created_at="2026-12-14T09:12:00+00:00",
        finished_at="2026-12-14T09:12:21+00:00",
        pages=_table(pages),
    )


# ------------------------------------------------------------- thin JS site

THIN_HOST = "thin-js-app.test"
THIN_PATHS = ["/", "/app", "/dashboard", "/settings", "/reports", "/help"]


def _thin_site() -> DemoSite:
    host = THIN_HOST
    pages: dict[str, object] = {}
    for path in THIN_PATHS:
        name = path.strip("/") or "home"
        pages[path] = _page(
            host,
            path,
            f"ThinApp {name.title()} Screen",
            f"The fictional ThinApp {name} screen, rendered entirely in the browser by script.",
            f"<h1>ThinApp {name}</h1>"
            "<p>Loading your workspace. Enable JavaScript to continue.</p>"
            '<div id="root"></div>'
            '<script src="/bundle.js"></script>'
            '<a href="javascript:void(0)">Open panel</a> '
            "<a>Settings</a> "
            '<a href="/app">click here</a> '
            + "".join(f'<a href="{p}">{p.strip("/") or "home"} screen</a> ' for p in THIN_PATHS),
            twitter=False,
        )
    pages["/og.png"] = (200, "image/png", _png(1200, 630), {})
    pages["/robots.txt"] = _robots(host)
    pages["/sitemap.xml"] = _sitemap(host, THIN_PATHS)
    return DemoSite(
        host=host,
        label="thin JS-heavy site",
        created_at="2026-12-13T16:40:00+00:00",
        finished_at="2026-12-13T16:40:06+00:00",
        pages=_table(pages),
    )


# ------------------------------------------------------------ blocked site

BLOCKED_HOST = "robots-blocked.test"


def _blocked_site() -> DemoSite:
    host = BLOCKED_HOST
    pages: dict[str, object] = {
        "/": _page(
            host,
            "/",
            "Robots Blocked Demo Site",
            "A fictional site whose robots.txt disallows every crawler, including this one.",
            f"<h1>Blocked</h1><p>{_filler('blocked')}</p>",
        ),
        "/og.png": (200, "image/png", _png(1200, 630), {}),
        "/robots.txt": _robots(host, "User-agent: *\nDisallow: /\n"),
        "/sitemap.xml": _sitemap(host, ["/"]),
    }
    return DemoSite(
        host=host,
        label="robots-blocked site",
        created_at="2026-12-12T11:02:00+00:00",
        finished_at="2026-12-12T11:02:01+00:00",
        pages=_table(pages),
    )


# Chronological order: run ids increase with the seeded dates, and the
# run list sorts newest first, so history reads like history.
DEMO_SITES: list[DemoSite] = [_blocked_site(), _thin_site(), _messy_site(), _clean_site()]

_BY_HOST = {site.host: site for site in DEMO_SITES}
# The one reachable external link in the messy fixture.
_EXTERNAL_OK = {"partners.example.test"}


def demo_transport() -> httpx.MockTransport:
    """In-process transport serving the demo sites; never touches a network."""

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host in _EXTERNAL_OK:
            return httpx.Response(200, text="partner portal", headers={"content-type": "text/html"})
        site = _BY_HOST.get(host)
        if site is None:
            return httpx.Response(404, text="external dead")
        path = request.url.path or "/"
        status, content_type, body, headers = site.pages.get(
            path, (404, "text/html", b"<h1>Not found</h1>", {})
        )
        return httpx.Response(
            status, content=body, headers={"content-type": content_type, **headers}
        )

    return httpx.MockTransport(handler)
