#!/usr/bin/env bash
# seo-site-auditor: start the local web UI.
# First run creates .venv and installs the package; later runs just
# start the server and open your browser. Ctrl+C stops it.
set -e
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
    echo "First run: creating .venv ..."
    if command -v python3 >/dev/null 2>&1; then
        python3 -m venv .venv
    elif command -v python >/dev/null 2>&1; then
        python -m venv .venv
    else
        echo "Python 3.11 or newer was not found on PATH." >&2
        echo "Install it from https://www.python.org/downloads/ and run ./start.sh again." >&2
        exit 1
    fi
fi

if [ ! -x ".venv/bin/seo-auditor" ]; then
    echo "Installing seo-site-auditor into .venv (first run only) ..."
    .venv/bin/python -m pip install -e .
fi

echo "Starting seo-site-auditor; your browser will open in a moment."
echo "Leave this terminal open while you use it. Ctrl+C stops the server."
exec .venv/bin/seo-auditor serve --open
