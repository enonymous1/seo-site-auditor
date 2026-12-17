import re
from pathlib import Path

from seo_auditor.app import create_app
from seo_auditor.freeze import freeze

ROOT = Path(__file__).resolve().parent.parent


def test_app_seeds_demo_and_exports(tmp_path):
    app = create_app(db_path=str(tmp_path / "test.sqlite3"))
    client = app.test_client()
    home = client.get("/")
    assert home.status_code == 200
    assert b"DEMO" in home.data
    assert b"demo.example.test" in home.data

    run = client.get("/runs/1")
    assert run.status_code == 200
    assert b"Findings" in run.data

    status = client.get("/api/runs/1/status").get_json()
    assert status["status"] == "done"
    assert status["pages_crawled"] == 3

    csv_body = client.get("/runs/1/export.csv").data.decode()
    assert csv_body.startswith("severity,code,url,evidence,hint")
    assert "duplicate-title" in csv_body

    payload = client.get("/runs/1/export.json").get_json()
    assert payload["run"]["id"] == 1
    assert payload["findings"]
    assert client.get("/healthz").get_json()["status"] == "ok"


def test_static_demo_rejects_post(tmp_path):
    app = create_app(db_path=str(tmp_path / "test.sqlite3"), static_demo=True)
    client = app.test_client()
    assert client.post("/audits", data={"start_url": "https://example.com/"}).status_code == 405


def test_freeze_banner_forms_relative_links(tmp_path):
    out = tmp_path / "demo"
    written = freeze(out)
    assert written
    index = (out / "index.html").read_text()
    assert "Static demo" in index
    assert "disabled" in index  # crawl form disabled, no fake interactivity
    assert "demo.example.test" in index  # seeded fictional data present
    run_page = (out / "runs" / "1" / "index.html").read_text()
    assert "Static demo" in run_page
    assert (out / "runs" / "1" / "export.json").exists()
    assert (out / "static" / "app.css").exists()
    # Every href/src is relative (works under /seo-site-auditor/ and file://)
    for html_file in out.rglob("*.html"):
        text = html_file.read_text()
        for attr, target in re.findall(r'(href|src)="([^"]*)"', text):
            assert not target.startswith("/"), f"{html_file}: absolute {attr}={target}"
            if target.startswith(("http://", "https://", "#")):
                continue
            resolved = (html_file.parent / target.split("?")[0]).resolve()
            assert resolved.exists(), f"{html_file}: dead link {target}"


def test_freeze_takes_no_db_argument():
    import inspect

    from seo_auditor import freeze as freeze_module

    params = list(inspect.signature(freeze_module.freeze).parameters)
    assert params == ["out_dir"]


def test_templates_cache_busted_and_external_links_new_tab():
    for template in (ROOT / "seo_auditor" / "templates").glob("*.html"):
        text = template.read_text()
        for match in re.findall(r"(?:href|src)=\"([^\"]*static[^\"]*)\"", text):
            assert "?v={{ version }}" in match, f"{template.name}: un-busted asset {match}"
        for anchor in re.findall(r'<a [^>]*href="https?://[^>]*>', text):
            assert 'target="_blank"' in anchor, f"{template.name}: {anchor}"
            assert 'rel="noopener noreferrer"' in anchor, f"{template.name}: {anchor}"


def test_theme_control_contract():
    base = (ROOT / "seo_auditor" / "templates" / "base.html").read_text()
    assert 'name="color-scheme" content="light dark"' in base
    theme_js = (ROOT / "seo_auditor" / "static" / "theme.js").read_text()
    assert "prefers-color-scheme" in theme_js
    assert "seo-auditor-theme-mode" in theme_js  # stores the mode, Auto default
    css = (ROOT / "seo_auditor" / "static" / "app.css").read_text()
    assert "scrollbar-gutter: stable" in css
    assert "scrollbar-width: thin" in css


def test_screenshot_manifest_matches_files():
    import json

    manifest = json.loads((ROOT / "screenshots" / "manifest.json").read_text())
    assert len(manifest) >= 6
    for entry in manifest:
        assert (ROOT / "screenshots" / entry["file"]).exists(), entry
        assert entry["emulation"] is True and entry["real_device"] is False
        assert entry["seeded_demo_data"] is True
    modes = {(e["device_descriptor"], e["theme_mode"]) for e in manifest}
    assert ("Desktop Chrome", "light") in modes
    assert ("Desktop Chrome", "dark") in modes
    assert ("Pixel 7", "light") in modes
    assert ("Pixel 7", "dark") in modes


def test_research_page_and_nav(tmp_path):
    app = create_app(db_path=str(tmp_path / "test.sqlite3"))
    client = app.test_client()
    home = client.get("/").data.decode()
    assert ">Audits</a>" in home and ">Research</a>" in home
    assert 'href="/research/"' in home
    research = client.get("/research/")
    assert research.status_code == 200
    text = research.data.decode()
    assert "Tool landscape" in text
    assert "Lighthouse" in text and "is-crawlable" in text
    assert "Python vs Node" in text
    assert "Which to pick" in text
    # External links in rendered research open in a new tab.
    for anchor in re.findall(r'<a [^>]*href="https?://[^>]*>', text):
        assert 'target="_blank"' in anchor, anchor
        assert 'rel="noopener noreferrer"' in anchor, anchor
    # Common footer on both pages.
    for page in (home, text):
        assert "seo-site-auditor v0.2.1" in page
        assert "MIT license" in page
        assert "local" in page and "SQLite" in page


def test_freeze_includes_research_nav_footer(tmp_path):
    out = tmp_path / "demo"
    freeze(out)
    research = (out / "research" / "index.html").read_text()
    assert "Tool landscape" in research
    assert "Static demo" in research
    assert "Static demo with fictional seeded data" in research  # footer label
    index = (out / "index.html").read_text()
    assert 'href="research/index.html"' in index  # nav + footer, relative
    assert 'href="../index.html"' in research  # Audits nav back home
    assert "MIT license" in index


def test_no_em_dashes_in_user_facing_copy():
    paths = [ROOT / "README.md", ROOT / "CHANGELOG.md", ROOT / "AGENTS.md"]
    paths += sorted((ROOT / "docs").glob("*.md"))
    paths += sorted((ROOT / "seo_auditor" / "templates").glob("*.html"))
    for path in paths:
        assert "\u2014" not in path.read_text(), f"em dash in {path}"
