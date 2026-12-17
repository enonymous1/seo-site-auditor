"""SQLite storage for audit runs, pages, and findings."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from .checks import Finding, summarise
from .crawler import PageData, SiteData

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_url TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',
    progress TEXT NOT NULL DEFAULT '',
    pages_crawled INTEGER NOT NULL DEFAULT 0,
    is_demo INTEGER NOT NULL DEFAULT 0,
    summary_json TEXT NOT NULL DEFAULT '{}',
    aborted_reason TEXT,
    created_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    url TEXT NOT NULL,
    final_url TEXT NOT NULL DEFAULT '',
    status INTEGER,
    depth INTEGER NOT NULL DEFAULT 0,
    response_ms INTEGER,
    size_bytes INTEGER,
    title TEXT,
    word_count INTEGER NOT NULL DEFAULT 0,
    data_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    code TEXT NOT NULL,
    severity TEXT NOT NULL,
    url TEXT NOT NULL,
    evidence TEXT NOT NULL,
    hint TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def create_run(self, start_url: str, is_demo: bool = False) -> int:
        with self._lock:
            cursor = self._conn.execute(
                "INSERT INTO runs (start_url, is_demo, created_at) VALUES (?, ?, ?)",
                (start_url, int(is_demo), _now()),
            )
            self._conn.commit()
            return int(cursor.lastrowid)

    def update_progress(self, run_id: int, message: str, pages_crawled: int) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE runs SET progress = ?, pages_crawled = ? WHERE id = ?",
                (message, pages_crawled, run_id),
            )
            self._conn.commit()

    def finish_run(self, run_id: int, site: SiteData, findings: list[Finding]) -> None:
        with self._lock:
            for page in site.pages:
                data = asdict(page)
                data["headings"] = [list(h) for h in page.headings]
                self._conn.execute(
                    "INSERT INTO pages (run_id, url, final_url, status, depth, response_ms,"
                    " size_bytes, title, word_count, data_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (
                        run_id,
                        page.url,
                        page.final_url,
                        page.status,
                        page.depth,
                        page.response_ms,
                        page.size_bytes,
                        page.title,
                        page.word_count,
                        json.dumps(data),
                    ),
                )
            for finding in findings:
                self._conn.execute(
                    "INSERT INTO findings (run_id, code, severity, url, evidence, hint)"
                    " VALUES (?,?,?,?,?,?)",
                    (
                        run_id,
                        finding.code,
                        finding.severity,
                        finding.url,
                        finding.evidence,
                        finding.hint,
                    ),
                )
            self._conn.execute(
                "UPDATE runs SET status = 'done', progress = 'complete', pages_crawled = ?,"
                " summary_json = ?, aborted_reason = ?, finished_at = ? WHERE id = ?",
                (
                    len(site.pages),
                    json.dumps(summarise(findings)),
                    site.aborted_reason,
                    _now(),
                    run_id,
                ),
            )
            self._conn.commit()

    def fail_run(self, run_id: int, message: str) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE runs SET status = 'failed', progress = ?, finished_at = ? WHERE id = ?",
                (message, _now(), run_id),
            )
            self._conn.commit()

    def list_runs(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM runs ORDER BY id DESC").fetchall()
        return [self._run_dict(row) for row in rows]

    def get_run(self, run_id: int) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return self._run_dict(row) if row else None

    @staticmethod
    def _run_dict(row: sqlite3.Row) -> dict:
        data = dict(row)
        data["summary"] = json.loads(data.pop("summary_json") or "{}")
        data["is_demo"] = bool(data["is_demo"])
        return data

    def list_pages(self, run_id: int) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM pages WHERE run_id = ? ORDER BY depth, url", (run_id,)
            ).fetchall()
        return [dict(row) for row in rows]

    def get_page(self, run_id: int, page_id: int) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM pages WHERE run_id = ? AND id = ?", (run_id, page_id)
            ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["data"] = json.loads(data.pop("data_json") or "{}")
        return data

    def list_findings(self, run_id: int, severity: str | None = None) -> list[dict]:
        query = "SELECT * FROM findings WHERE run_id = ?"
        params: list = [run_id]
        if severity:
            query += " AND severity = ?"
            params.append(severity)
        query += " ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1"
        query += " WHEN 'medium' THEN 2 ELSE 3 END, code, url"
        with self._lock:
            rows = self._conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def run_count(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0])


def seed_demo(db: Database) -> int | None:
    """Insert one clearly-labelled fictional demo run if the DB is empty."""
    if db.run_count() > 0:
        return None
    base = "https://demo.example.test"
    filler = " ".join(["fictional demo content about widgets and gadgets"] * 30)
    pages = [
        PageData(
            url=f"{base}/",
            final_url=f"{base}/",
            status=200,
            content_type="text/html",
            title="Demo Widgets — Home",
            meta_description="Fictional demo storefront used to show the auditor UI.",
            canonical=f"{base}/",
            h1s=["Demo Widgets"],
            headings=[(1, "Demo Widgets")],
            lang="en",
            viewport="width=device-width, initial-scale=1",
            og={
                "og:title": "Demo Widgets",
                "og:description": "Fictional demo.",
                "og:image": f"{base}/og.png",
                "og:url": f"{base}/",
                "og:image:width": "1200",
                "og:image:height": "630",
            },
            twitter={"twitter:card": "summary_large_image"},
            internal_links=[f"{base}/about", f"{base}/gone"],
            word_count=240,
            content_hash="demo-home",
            response_ms=120,
            size_bytes=8200,
        ),
        PageData(
            url=f"{base}/about",
            final_url=f"{base}/about",
            status=200,
            depth=1,
            content_type="text/html",
            title="Demo Widgets — Home",
            h1s=[],
            headings=[(2, "About us"), (4, "Our story")],
            images=[{"src": f"{base}/team.png", "alt": None}],
            internal_links=[f"{base}/"],
            word_count=42,
            content_hash="demo-about",
            response_ms=3400,
            size_bytes=6100,
        ),
        PageData(
            url=f"{base}/gone",
            final_url=f"{base}/gone",
            status=404,
            depth=1,
            content_type="text/html",
            response_ms=90,
            size_bytes=900,
        ),
    ]
    site = SiteData(start_url=f"{base}/", origin=base, pages=pages)
    site.robots_present = True
    site.robots_valid = True
    site.sitemap_present = True
    site.sitemap_valid = True
    site.sitemap_urls = [f"{base}/", f"{base}/about", f"{base}/orphan"]
    site.og_image_sizes = {f"{base}/og.png": (800, 418)}
    from .checks import run_checks

    findings = run_checks(site)
    run_id = db.create_run(f"{base}/ (DEMO — fictional seeded data)", is_demo=True)
    db.finish_run(run_id, site, findings)
    _ = filler
    return run_id
