"""Build the report site into docs/. Run from the repo root, after findings/build.py.

    python report/build.py

To see it, run `python -m http.server -d docs` and open http://localhost:8000.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cycling import site  # noqa: E402

if __name__ == "__main__":
    print(f"wrote {site.write()} files into docs/")
