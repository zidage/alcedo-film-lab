"""Fetch and verify the two P19 source PDFs; manufacturer files remain local.

Input: sources.json. Output: each declared path under build/tmp/. A changed
hash raises an error. No document or downloaded image is published.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[2]


def main() -> int:
    for row in json.loads((SCRIPT_DIR / "sources.json").read_text(encoding="utf-8")):
        path = ROOT / row["path"]
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            request = urllib.request.Request(row["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=120) as response:
                path.write_bytes(response.read())
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != row["sha256"]:
            raise ValueError(f"{path.name}: SHA-256 {digest}, expected {row['sha256']}")
        print(path, digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
