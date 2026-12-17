#!/usr/bin/env python3
"""Build the frozen seeded-demo static site (see seo_auditor/freeze.py).

Takes no DB/path argument by design: only fictional demo data is frozen.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from seo_auditor.freeze import freeze  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="build/demo")
    args = parser.parse_args()
    for path in freeze(args.out):
        print(f"froze {path}")
