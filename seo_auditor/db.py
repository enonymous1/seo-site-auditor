"""SQLite storage for audit runs, pages, and findings."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from .checks import Finding, run_checks, summarise
from .crawler import CrawlConfig, Crawler, SiteData
from .demo_sites import DEMO_SITES, demo_transport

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

    def create_run(
        self, start_url: str, is_demo: bool = False, created_at: str | None = None
    ) -> int:
        with self._lock:
            cursor = self._conn.execute(
                "INSERT INTO runs (start_url, is_demo, created_at) VALUES (?, ?, ?)",
                (start_url, int(is_demo), created_at or _now()),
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

    def finish_run(
        self,
        run_id: int,
        site: SiteData,
        findings: list[Finding],
        *,
        status: str = "done",
        progress: str = "complete",
        finished_at: str | None = None,
    ) -> None:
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
                "UPDATE runs SET status = ?, progress = ?, pages_crawled = ?,"
                " summary_json = ?, aborted_reason = ?, finished_at = ? WHERE id = ?",
                (
                    status,
                    progress,
                    len(site.pages),
                    json.dumps(summarise(findings)),
                    site.aborted_reason,
                    finished_at or _now(),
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
            rows = self._conn.execute(
                "SELECT * FROM runs ORDER BY created_at DESC, id DESC"
            ).fetchall()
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


def seed_demo(db: Database) -> list[int] | None:
    """Seed four clearly-labelled fictional demo audits if the DB is empty.

    Each run is produced by crawling a fixture site (see demo_sites.py)
    through an in-process transport and running the real checks engine,
    so findings, page rows, and exports are genuine tool output. Dates
    are fixed and staggered so the history list is deterministic.
    """
    if db.run_count() > 0:
        return None
    run_ids: list[int] = []
    for demo in DEMO_SITES:
        start_url = f"https://{demo.host}/"
        config = CrawlConfig(start_url=start_url, max_pages=100, delay_seconds=0, concurrency=1)
        crawler = Crawler(config, transport=demo_transport())
        try:
            site = crawler.crawl()
        finally:
            crawler.close()
        status, progress = "done", "complete"
        if not site.pages and site.skipped_robots:
            site.aborted_reason = (
                "robots.txt disallows crawling this site, so no pages were fetched. "
                "The crawler respected the refusal."
            )
            status, progress = "blocked", "blocked by robots.txt"
        run_id = db.create_run(
            f"{start_url} (DEMO {demo.label}, fictional seeded data)",
            is_demo=True,
            created_at=demo.created_at,
        )
        db.finish_run(
            run_id,
            site,
            run_checks(site),
            status=status,
            progress=progress,
            finished_at=demo.finished_at,
        )
        run_ids.append(run_id)
    return run_ids
