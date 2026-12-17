"""Flask app factory, routes, and background crawl runner."""

from __future__ import annotations

import csv
import io
import json
import os
import threading
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from . import __version__
from .checks import CHECKS, run_checks
from .crawler import CrawlConfig, Crawler, SSRFBlocked
from .db import Database, seed_demo
from .markdown import render_markdown


def create_app(db_path: str | None = None, static_demo: bool = False) -> Flask:
    app = Flask(__name__)
    db_path = db_path or os.environ.get("SEO_AUDITOR_DB", "seo-auditor.sqlite3")
    db = Database(db_path)
    seed_demo(db)
    app.config["DB"] = db
    app.config["STATIC_DEMO"] = static_demo
    allow_local = os.environ.get("SEO_AUDITOR_ALLOW_LOCAL", "") == "1"
    app.config["ALLOW_LOCAL"] = allow_local

    @app.context_processor
    def inject_globals():
        return {"version": __version__, "static_demo": app.config["STATIC_DEMO"]}

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", version=__version__)

    @app.get("/")
    def index():
        return render_template("index.html", runs=db.list_runs())

    @app.post("/audits")
    def start_audit():
        if app.config["STATIC_DEMO"]:
            abort(405)
        start_url = request.form.get("start_url", "").strip()
        if not start_url.startswith(("http://", "https://")):
            abort(400, "Start URL must begin with http:// or https://")
        config = CrawlConfig(
            start_url=start_url,
            max_pages=_form_int("max_pages", 100),
            max_depth=_form_int("max_depth", 5),
            delay_seconds=_form_float("delay_seconds", 0.5),
            concurrency=_form_int("concurrency", 1),
            respect_robots=request.form.get("ignore_robots") != "1",
            allow_local=allow_local,
        )
        run_id = db.create_run(start_url)

        def worker():
            crawler = None
            try:
                crawler = Crawler(
                    config,
                    progress=lambda msg, done, queued: db.update_progress(run_id, msg, done),
                )
                site = crawler.crawl()
                db.finish_run(run_id, site, run_checks(site))
            except (SSRFBlocked, ValueError) as exc:
                db.fail_run(run_id, str(exc))
            except Exception as exc:  # surface, never swallow silently
                db.fail_run(run_id, f"{type(exc).__name__}: {exc}")
            finally:
                if crawler is not None:
                    crawler.close()

        threading.Thread(target=worker, daemon=True).start()
        return redirect(url_for("run_detail", run_id=run_id))

    @app.get("/research/")
    def research():
        return render_template("research.html", research_html=render_markdown(_research_text()))

    @app.get("/runs/<int:run_id>")
    def run_detail(run_id: int):
        run = db.get_run(run_id)
        if run is None:
            abort(404)
        severity = request.args.get("severity") or None
        if severity not in (None, "critical", "high", "medium", "low"):
            severity = None
        return render_template(
            "run.html",
            run=run,
            pages=db.list_pages(run_id),
            findings=db.list_findings(run_id, severity),
            severity=severity,
            check_titles={code: spec[1] for code, spec in CHECKS.items()},
        )

    @app.get("/runs/<int:run_id>/pages/<int:page_id>")
    def page_detail(run_id: int, page_id: int):
        run = db.get_run(run_id)
        page = db.get_page(run_id, page_id)
        if run is None or page is None:
            abort(404)
        findings = [
            f for f in db.list_findings(run_id) if f["url"] in (page["url"], page["final_url"])
        ]
        return render_template("page.html", run=run, page=page, findings=findings)

    @app.get("/api/runs/<int:run_id>/status")
    def run_status(run_id: int):
        run = db.get_run(run_id)
        if run is None:
            abort(404)
        return jsonify(
            status=run["status"],
            progress=run["progress"],
            pages_crawled=run["pages_crawled"],
            summary=run["summary"],
        )

    @app.get("/runs/<int:run_id>/export.json")
    def export_json(run_id: int):
        run = db.get_run(run_id)
        if run is None:
            abort(404)
        payload = {
            "run": {k: run[k] for k in ("id", "start_url", "status", "created_at", "summary")},
            "pages": [
                {k: p[k] for k in ("url", "final_url", "status", "depth", "title", "word_count")}
                for p in db.list_pages(run_id)
            ],
            "findings": [
                {k: f[k] for k in ("code", "severity", "url", "evidence", "hint")}
                for f in db.list_findings(run_id)
            ],
        }
        return Response(
            json.dumps(payload, indent=2),
            mimetype="application/json",
            headers={"Content-Disposition": f"attachment; filename=audit-{run_id}.json"},
        )

    @app.get("/runs/<int:run_id>/export.csv")
    def export_csv(run_id: int):
        if db.get_run(run_id) is None:
            abort(404)
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["severity", "code", "url", "evidence", "hint"])
        for finding in db.list_findings(run_id):
            writer.writerow(
                [
                    finding["severity"],
                    finding["code"],
                    finding["url"],
                    finding["evidence"],
                    finding["hint"],
                ]
            )
        return Response(
            buffer.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename=audit-{run_id}.csv"},
        )

    return app


def _form_int(name: str, default: int) -> int:
    try:
        return int(request.form.get(name, default))
    except (TypeError, ValueError):
        return default


def _form_float(name: str, default: float) -> float:
    try:
        return float(request.form.get(name, default))
    except (TypeError, ValueError):
        return default


def _research_text() -> str:
    """Load docs/research.md, the single source for the research page.

    Looked up relative to the repo checkout (and the Docker image, which
    copies docs/), with an env override. A bare wheel install has no
    docs/, so it gets a short pointer instead of a 500.
    """
    candidates = []
    override = os.environ.get("SEO_AUDITOR_RESEARCH_MD")
    if override:
        candidates.append(Path(override))
    candidates.append(Path(__file__).resolve().parent.parent / "docs" / "research.md")
    candidates.append(Path.cwd() / "docs" / "research.md")
    for candidate in candidates:
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8")
    return (
        "# Research\n\n"
        "The research notes live in `docs/research.md` in the repository: "
        "[github.com/enonymous1/seo-site-auditor]"
        "(https://github.com/enonymous1/seo-site-auditor).\n"
    )
