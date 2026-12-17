# Workflows

Every GitHub Actions workflow and third-party action this repo uses, who
publishes it, and what it is for.

## CI — `.github/workflows/ci.yml`

Runs on pushes to `main` and on pull requests. Matrix: Python 3.11,
3.12, 3.13 on `ubuntu-latest`. Steps: install with dev extras,
`ruff check --no-cache`, `ruff format --check`, full pytest suite.

## Deploy frozen demo to GitHub Pages — `.github/workflows/pages.yml`

Runs on pushes to `main` (and manually via `workflow_dispatch`).
Split into three jobs on purpose — upload and deploy in one job hits a
known "Found 0 artifact(s)" transient; a split deploy job can simply be
re-run:

1. **validate** — lint + format + tests (same gate as CI).
2. **build** — installs the package, runs `scripts/freeze.py` to render
   the seeded fictional demo into `build/demo`, uploads it as the Pages
   artifact.
3. **deploy** — publishes the artifact to GitHub Pages
   (https://enonymous1.github.io/seo-site-auditor/).

One-time setup: repository Settings → Pages → Source: **GitHub Actions**.

## Release — `.github/workflows/release.yml`

Runs on `v*` tags. Re-runs lint + tests, builds sdist/wheel with
`python -m build`, and publishes a GitHub release with generated notes
and the distributions attached.

## Actions used

| Action | Vendor | Link | Typical usage here |
| --- | --- | --- | --- |
| `actions/checkout@v7` | GitHub | https://github.com/actions/checkout | Check out the repository in every job |
| `actions/setup-python@v7` | GitHub | https://github.com/actions/setup-python | Install the matrix Python version |
| `actions/configure-pages@v6` | GitHub | https://github.com/actions/configure-pages | Enable/configure Pages for the deployment |
| `actions/upload-pages-artifact@v5` | GitHub | https://github.com/actions/upload-pages-artifact | Package `build/demo` as the Pages artifact |
| `actions/deploy-pages@v5` | GitHub | https://github.com/actions/deploy-pages | Deploy the artifact to GitHub Pages |
| `softprops/action-gh-release@v3` | softprops (community) | https://github.com/softprops/action-gh-release | Create the GitHub release and attach `dist/*` on tags |
