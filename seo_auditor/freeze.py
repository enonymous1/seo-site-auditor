"""Frozen seeded-demo static site builder.

Renders the real Flask app via its test client from a scratch database
seeded ONLY with fictional demo data. It deliberately takes no DB/path
argument, so real crawl data can never be frozen or published.
"""

from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path

from .app import create_app
from .db import Database, seed_demo

_ATTR_RE = re.compile(r'(href|src|action)="/([^"]*)"')


def _relativize(html: str, depth: int) -> str:
    prefix = "../" * depth

    def replace(match: re.Match) -> str:
        attr, target = match.group(1), match.group(2)
        if target == "":
            return f'{attr}="{prefix}index.html"'
        # /runs/1 -> runs/1/index.html ; /runs/1/export.json stays a file
        if "." not in target.rsplit("/", 1)[-1]:
            target = target.rstrip("/") + "/index.html"
        return f'{attr}="{prefix}{target}"'

    return _ATTR_RE.sub(replace, html)


def freeze(out_dir: str | Path = "build/demo") -> list[Path]:
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    with tempfile.TemporaryDirectory() as scratch:
        db_path = str(Path(scratch) / "demo.sqlite3")
        db = Database(db_path)
        seed_demo(db)
        runs = db.list_runs()
        assert runs and all(run["is_demo"] for run in runs), "freeze must contain demo data only"
        app = create_app(db_path=db_path, static_demo=True)
        client = app.test_client()

        written: list[Path] = []

        def write_page(url: str, relative: str) -> None:
            response = client.get(url)
            if response.status_code != 200:
                raise RuntimeError(f"freeze: GET {url} -> {response.status_code}")
            depth = relative.count("/")
            target = out / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(_relativize(response.get_data(as_text=True), depth), encoding="utf-8")
            written.append(target)

        def write_file(url: str, relative: str) -> None:
            response = client.get(url)
            if response.status_code != 200:
                raise RuntimeError(f"freeze: GET {url} -> {response.status_code}")
            target = out / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(response.data)
            written.append(target)

        write_page("/", "index.html")
        write_page("/research/", "research/index.html")
        for run in runs:
            run_id = run["id"]
            write_page(f"/runs/{run_id}", f"runs/{run_id}/index.html")
            write_file(f"/runs/{run_id}/export.json", f"runs/{run_id}/export.json")
            write_file(f"/runs/{run_id}/export.csv", f"runs/{run_id}/export.csv")
            for page in db.list_pages(run_id):
                write_page(
                    f"/runs/{run_id}/pages/{page['id']}",
                    f"runs/{run_id}/pages/{page['id']}/index.html",
                )

        static_src = Path(__file__).parent / "static"
        for asset in sorted(static_src.iterdir()):
            target = out / "static" / asset.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(asset, target)
            written.append(target)
    return written
