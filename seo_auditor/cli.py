"""CLI: headless audits for CI, plus serve/freeze helpers."""

from __future__ import annotations

import argparse
import csv
import io
import json
import socket
import sys
import threading
import webbrowser

from . import __version__
from .checks import SEVERITY_ORDER, run_checks, summarise
from .crawler import CrawlConfig, Crawler, SSRFBlocked


def _audit(args: argparse.Namespace) -> int:
    config = CrawlConfig(
        start_url=args.url,
        max_pages=args.max_pages,
        max_depth=args.max_depth,
        delay_seconds=args.delay,
        concurrency=args.concurrency,
        respect_robots=not args.ignore_robots,
        allow_local=args.allow_local,
        max_external_checks=args.max_external,
    )
    crawler = Crawler(
        config,
        progress=lambda msg, done, queued: print(f"[{done}] {msg}", file=sys.stderr, flush=True),
    )
    try:
        site = crawler.crawl()
    finally:
        crawler.close()
    findings = run_checks(site)
    summary = summarise(findings)
    if args.format == "json":
        payload = {
            "start_url": args.url,
            "pages_crawled": len(site.pages),
            "aborted_reason": site.aborted_reason,
            "summary": summary,
            "findings": [f.as_dict() for f in findings],
        }
        output = json.dumps(payload, indent=2)
    elif args.format == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["severity", "code", "url", "evidence", "hint"])
        for finding in findings:
            writer.writerow(
                [finding.severity, finding.code, finding.url, finding.evidence, finding.hint]
            )
        output = buffer.getvalue()
    else:
        lines = [
            f"Audited {args.url}: {len(site.pages)} pages, "
            + ", ".join(f"{k}={v}" for k, v in summary.items())
        ]
        if site.aborted_reason:
            lines.append(f"ABORTED: {site.aborted_reason}")
        for finding in findings:
            lines.append(f"[{finding.severity}] {finding.code} {finding.url}: {finding.evidence}")
        output = "\n".join(lines)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(output)
        print(f"Wrote {args.out}", file=sys.stderr)
    else:
        print(output)
    if args.fail_on:
        threshold = SEVERITY_ORDER[args.fail_on]
        if any(SEVERITY_ORDER[f.severity] <= threshold for f in findings):
            return 1
    return 0


def _open_browser(url: str) -> bool:
    """Open the default browser; failure is reported, never fatal."""
    try:
        return bool(webbrowser.open(url))
    except Exception as exc:  # noqa: BLE001 - browser launch must not kill serve
        print(f"Could not open a browser ({exc}); open {url} manually.", flush=True)
        return False


def _open_browser_later(url: str, delay: float = 0.75) -> threading.Timer:
    """Schedule the browser open so the server is listening first."""
    timer = threading.Timer(delay, _open_browser, args=(url,))
    timer.daemon = True
    timer.start()
    return timer


def _serve(args: argparse.Namespace) -> int:
    from .app import create_app

    port = args.port
    for candidate in range(port, port + 10):
        with socket.socket() as probe:
            try:
                probe.bind((args.host, candidate))
            except OSError:
                continue
        if candidate != port:
            print(f"Port {port} busy; using {candidate}", flush=True)
        url = f"http://{args.host}:{candidate}/"
        print(f"seo-site-auditor {__version__} at {url}", flush=True)
        if getattr(args, "open", False):
            _open_browser_later(url)
        create_app(db_path=args.db).run(host=args.host, port=candidate)
        return 0
    print(f"No free port in {port}..{port + 9}", file=sys.stderr)
    return 1


def _freeze(args: argparse.Namespace) -> int:
    from .freeze import freeze

    written = freeze(args.out)
    for path in written:
        print(f"froze {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="seo-auditor", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    audit = sub.add_parser("audit", help="Crawl a site and report findings")
    audit.add_argument("url")
    audit.add_argument("--max-pages", type=int, default=100)
    audit.add_argument("--max-depth", type=int, default=5)
    audit.add_argument("--delay", type=float, default=0.5, help="Seconds between requests")
    audit.add_argument("--concurrency", type=int, default=1)
    audit.add_argument("--max-external", type=int, default=50)
    audit.add_argument("--ignore-robots", action="store_true", help="Own-site override only")
    audit.add_argument(
        "--allow-local",
        action="store_true",
        help="Allow private/loopback targets (local fixture/demo use)",
    )
    audit.add_argument("--format", choices=["text", "json", "csv"], default="text")
    audit.add_argument("--out", help="Write report to this file instead of stdout")
    audit.add_argument(
        "--fail-on",
        choices=["critical", "high", "medium", "low"],
        help="Exit 1 if any finding at/above this severity (CI gate)",
    )
    audit.set_defaults(func=_audit)

    serve = sub.add_parser("serve", help="Run the web UI")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--db", default="seo-auditor.sqlite3")
    serve.add_argument(
        "--open",
        action="store_true",
        help="Open the web UI in the default browser once serving",
    )
    serve.set_defaults(func=_serve)

    freeze_cmd = sub.add_parser("freeze", help="Build the frozen seeded-demo static site")
    freeze_cmd.add_argument("--out", default="build/demo")
    freeze_cmd.set_defaults(func=_freeze)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (SSRFBlocked, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
