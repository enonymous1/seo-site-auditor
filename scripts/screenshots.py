#!/usr/bin/env python3
"""Capture the README screenshot set from seeded fictional demo data.

Desktop shots use Playwright's Desktop Chrome descriptor; mobile shots use
the Pixel 7 descriptor (device metrics, touch, mobile UA), emulation,
labelled as such in screenshots/manifest.json, not a real device.
"""

import json
import os
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from seo_auditor.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"


def main() -> int:
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        app = create_app(db_path=str(Path(scratch) / "demo.sqlite3"), static_demo=True)
        server = make_server("127.0.0.1", 0, app)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{port}"
        manifest = []
        try:
            with sync_playwright() as playwright:
                launch_kwargs = {"args": ["--no-sandbox", "--ignore-certificate-errors"]}
                # Allow reusing an already-installed Chromium build.
                if os.environ.get("SEO_SCREENSHOT_CHROME"):
                    launch_kwargs["executable_path"] = os.environ["SEO_SCREENSHOT_CHROME"]
                browser = playwright.chromium.launch(**launch_kwargs)
                # filename, device, theme, path, open theme menu, scroll to Past audits
                shots = [
                    ("desktop-light.png", "Desktop Chrome", "light", "/", False, True),
                    ("desktop-dark.png", "Desktop Chrome", "dark", "/", False, True),
                    ("run-detail-dark.png", "Desktop Chrome", "dark", "/runs/3", False, False),
                    ("theme-menu-dark.png", "Desktop Chrome", "dark", "/", True, False),
                    ("mobile-light.png", "Pixel 7", "light", "/", False, True),
                    ("mobile-dark.png", "Pixel 7", "dark", "/runs/3", False, False),
                    ("research-dark.png", "Desktop Chrome", "dark", "/research/", False, False),
                    ("research-light.png", "Desktop Chrome", "light", "/research/", False, False),
                    ("research-mobile-dark.png", "Pixel 7", "dark", "/research/", False, False),
                ]
                for filename, device_name, mode, path, open_theme, scroll_runs in shots:
                    device = dict(playwright.devices[device_name])
                    context = browser.new_context(**device, color_scheme=mode)
                    page = context.new_page()
                    page.goto(base + path)
                    page.evaluate(
                        "mode => localStorage.setItem('seo-auditor-theme-mode', mode)", mode
                    )
                    page.reload()
                    page.wait_for_timeout(400)
                    if open_theme:
                        page.click("#theme-button")
                        page.wait_for_timeout(300)
                    if scroll_runs:
                        page.evaluate(
                            "document.querySelectorAll('h2')[1].scrollIntoView({block: 'start'})"
                        )
                        page.wait_for_timeout(300)
                    page.screenshot(path=str(OUT / filename))
                    viewport = device.get("viewport", {})
                    manifest.append(
                        {
                            "file": filename,
                            "device_descriptor": device_name,
                            "emulation": True,
                            "real_device": False,
                            "theme_mode": mode,
                            "path": path,
                            "viewport": viewport,
                            "device_scale_factor": device.get("device_scale_factor"),
                            "is_mobile": device.get("is_mobile", False),
                            "has_touch": device.get("has_touch", False),
                            "user_agent": device.get("user_agent"),
                            "seeded_demo_data": True,
                        }
                    )
                    print(f"shot {filename} ({device_name}, {mode}, {path})", flush=True)
                    context.close()
                browser.close()
        finally:
            server.shutdown()
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"wrote {OUT / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
