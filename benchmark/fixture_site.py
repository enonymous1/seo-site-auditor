"""Ground-truth fixture site with planted, documented SEO issues.

Served two ways from the same page table:
- tests inject it through an httpx MockTransport (no live web), and
- benchmark runs serve it on 127.0.0.1 for seo-site-auditor, Lighthouse,
  LibreCrawl, and SiteOne so every tool sees identical input.

GROUND_TRUTH lists (check_code, path) pairs a correct technical auditor
should report. `mixed-content` only fires when the fixture is crawled
over HTTPS (mock transport); over plain HTTP it is not applicable.
"""

from __future__ import annotations

import struct
import zlib

FILLER = " ".join(
    ["This fictional fixture page exists so SEO auditors have real text to measure."] * 18
)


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


def _page(
    title: str | None,
    description: str | None,
    body: str,
    *,
    canonical: str | None = None,
    extra_head: str = "",
    lang: bool = True,
    viewport: bool = True,
    og: bool = True,
    path: str = "/",
) -> str:
    head = []
    if title is not None:
        head.append(f"<title>{title}</title>")
    if description is not None:
        head.append(f'<meta name="description" content="{description}">')
    if viewport:
        head.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    if canonical is not None:
        head.append(f'<link rel="canonical" href="{canonical}">')
    if og:
        head += [
            f'<meta property="og:title" content="{title or "Fixture"}">',
            '<meta property="og:description" content="Fixture page.">',
            '<meta property="og:image" content="/og.png">',
            '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            f'<meta property="og:url" content="{path}">',
            '<meta name="twitter:card" content="summary_large_image">',
        ]
    head.append(extra_head)
    return (
        f'<!doctype html><html{" lang=en" if lang else ""}><head><meta charset="utf-8">'
        + "".join(head)
        + f"</head><body>{body}</body></html>"
    )


GOOD_DESC = "A fictional fixture page with a properly sized meta description for auditors."
LINKS = "".join(
    f'<a href="{path}">{path}</a> '
    for path in [
        "/no-title",
        "/dup-a",
        "/dup-b",
        "/thin",
        "/noindex",
        "/messy",
        "/canonical-other",
        "/og-mismatch",
        "/mixed",
        "/redirect-chain",
        "/loop",
        "/gone",
    ]
)

PAGES: dict[str, tuple[int, str, bytes, dict[str, str]]] = {}


def _add(path, body, status=200, content_type="text/html; charset=utf-8", headers=None):
    if isinstance(body, str):
        body = body.encode()
    PAGES[path] = (status, content_type, body, headers or {})


_add(
    "/",
    _page(
        "Fixture Home — A Properly Sized Title",
        "The fixture home page, clean except for its planted broken outbound links.",
        f"<h1>Fixture home</h1><p>{FILLER}</p><nav>{LINKS}</nav>"
        '<a href="https://example.invalid/dead">broken external</a>'
        '<img src="/og.png" alt="Fixture banner">',
        canonical="/",
        path="/",
    ),
)
_add(
    "/no-title",
    _page(
        None,
        None,
        f"<h2>No title, no H1</h2><p>{FILLER}</p>",
        canonical="/no-title",
        path="/no-title",
    ),
)
for dup in ("/dup-a", "/dup-b"):
    _add(
        dup,
        _page(
            "Duplicated Fixture Title Here",
            GOOD_DESC,
            f"<h1>Same heading</h1><p>{FILLER}</p>",
            canonical=dup,
            path=dup,
        ),
    )
_add(
    "/thin",
    _page(
        "Thin Fixture Page Title",
        "A deliberately thin fixture page with almost no body content at all.",
        "<h1>Thin</h1><p>Almost no content.</p>",
        canonical="/thin",
        path="/thin",
    ),
)
_add(
    "/noindex",
    _page(
        "Noindex Fixture Page Title",
        "A fixture page that asks search engines not to index it at all.",
        f"<h1>Noindex</h1><p>{FILLER}</p>",
        canonical="/noindex",
        extra_head='<meta name="robots" content="noindex">',
        path="/noindex",
    ),
)
_add(
    "/messy",
    _page(
        "Messy Fixture Page Title",
        "A fixture page with many planted on-page problems to detect here.",
        "<h1>Messy</h1><h3>Skipped H2</h3>"
        f"<p>{FILLER}</p>"
        '<img src="/og.png">'
        '<script type="application/ld+json">{not valid json</script>',
        canonical=None,
        lang=False,
        viewport=False,
        og=False,
        path="/messy",
    ),
)
_add(
    "/canonical-other",
    _page(
        "Canonical Elsewhere Fixture",
        "This page canonicalises to a different host entirely, on purpose.",
        f"<h1>Canonical other</h1><p>{FILLER}</p>",
        canonical="https://other.example/canonical-other",
        path="/canonical-other",
    ),
)
_add(
    "/og-mismatch",
    _page(
        "OG Mismatch Fixture Page",
        "Declared og:image dimensions deliberately disagree with the image.",
        f"<h1>OG mismatch</h1><p>{FILLER}</p>",
        canonical="/og-mismatch",
        extra_head="",
        path="/og-mismatch",
    )
    .replace('content="1200"', 'content="2200"')
    .replace('content="630"', 'content="2933"'),
)
_add(
    "/mixed",
    _page(
        "Mixed Content Fixture Page",
        "Loads an http image; only mixed content when served over https.",
        f'<h1>Mixed</h1><p>{FILLER}</p><img src="http://127.0.0.1:9/pixel.png" alt="pixel">',
        canonical="/mixed",
        path="/mixed",
    ),
)
_add(
    "/orphan",
    _page(
        "Orphan Fixture Page Title",
        "In the sitemap but linked from nowhere on the site.",
        f"<h1>Orphan</h1><p>{FILLER}</p>",
        canonical="/orphan",
        path="/orphan",
    ),
)
_add("/gone", "<h1>Gone</h1>", status=404)
_add("/redirect-chain", "", status=301, headers={"Location": "/redirect-step"})
_add("/redirect-step", "", status=301, headers={"Location": "/thin"})
_add("/loop", "", status=302, headers={"Location": "/loop-2"})
_add("/loop-2", "", status=302, headers={"Location": "/loop"})
_add("/og.png", _png(1200, 630), content_type="image/png")
_add(
    "/robots.txt",
    "User-agent: *\nAllow: /\nSitemap: /sitemap.xml\n",
    content_type="text/plain",
)
_SITEMAP_PATHS = [
    "/",
    "/no-title",
    "/dup-a",
    "/dup-b",
    "/noindex",
    "/messy",
    "/canonical-other",
    "/og-mismatch",
    "/mixed",
    "/orphan",
]  # /thin deliberately omitted
_add(
    "/sitemap.xml",
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    + "".join(f"<url><loc>{path}</loc></url>" for path in _SITEMAP_PATHS)
    + "</urlset>",
    content_type="application/xml",
)

# (check code, path) a correct auditor should find. Duplicate-class checks
# appear once per affected page, matching seo-site-auditor's reporting.
GROUND_TRUTH: list[tuple[str, str]] = [
    ("missing-title", "/no-title"),
    ("missing-meta-description", "/no-title"),
    ("missing-h1", "/no-title"),
    ("duplicate-title", "/dup-a"),
    ("duplicate-title", "/dup-b"),
    ("duplicate-meta-description", "/dup-a"),
    ("duplicate-meta-description", "/dup-b"),
    ("duplicate-content", "/dup-a"),
    ("duplicate-content", "/dup-b"),
    ("thin-content", "/thin"),
    ("noindex", "/noindex"),
    ("heading-order-skip", "/messy"),
    ("missing-alt", "/messy"),
    ("invalid-jsonld", "/messy"),
    ("missing-canonical", "/messy"),
    ("missing-lang", "/messy"),
    ("missing-viewport", "/messy"),
    ("missing-og-tags", "/messy"),
    ("missing-twitter-card", "/messy"),
    ("canonical-other-host", "/canonical-other"),
    ("og-image-size-mismatch", "/og-mismatch"),
    ("mixed-content", "/mixed"),  # HTTPS crawls only
    ("broken-internal-link", "/"),  # links to /gone (404)
    ("http-error", "/gone"),
    ("broken-external-link", "/"),  # https://example.invalid/dead
    ("redirect-chain", "/redirect-chain"),
    ("redirect-loop", "/loop"),
    ("orphan-in-sitemap", "/orphan"),
    ("linked-not-in-sitemap", "/thin"),
]


def serve(port: int = 8971) -> None:
    """Serve the fixture on 127.0.0.1 (benchmark use)."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self._handle(head=False)

        def do_HEAD(self):  # noqa: N802
            self._handle(head=True)

        def _handle(self, head: bool):
            path = self.path.split("?", 1)[0]
            status, content_type, body, headers = PAGES.get(
                path, (404, "text/html", b"<h1>Not found</h1>", {})
            )
            # robots.txt Sitemap: lines and sitemap <loc> entries must be
            # absolute URLs per spec; template in the serving host.
            host = self.headers.get("Host", "127.0.0.1")
            if path == "/robots.txt":
                body = body.replace(b"Sitemap: /", f"Sitemap: http://{host}/".encode())
            if content_type.startswith("text/html"):
                body = body.replace(
                    b'rel="canonical" href="/', f'rel="canonical" href="http://{host}/'.encode()
                ).replace(
                    b'property="og:url" content="/',
                    f'property="og:url" content="http://{host}/'.encode(),
                )
            if path == "/sitemap.xml":
                body = body.replace(b"<loc>/", f"<loc>http://{host}/".encode())
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            if not head:
                self.wfile.write(body)

        def log_message(self, *args):  # keep benchmark logs readable
            pass

    print(f"fixture site on http://127.0.0.1:{port}/", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    import sys

    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8971)
