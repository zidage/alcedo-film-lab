"""Read the public Oklab equations page and record its source details for P16.

Output: the source page and SHA-256 manifest under build/tmp/p16_hue_response/sources.
The page stays local; only its public-domain equation constants are used in P16.
"""

from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "build/tmp/p16_hue_response/sources"
URL = "https://bottosson.github.io/posts/oklab/"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = urllib.request.urlopen(URL, timeout=60).read()
    (OUT / "oklab.html").write_bytes(data)
    manifest = {
        "url": URL,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "edition": "Live page; linear sRGB matrices revised 2021-01-25",
        "section": "Converting from linear sRGB to Oklab",
        "license": "Implementation constants: public domain, as stated on the page. Page text not redistributed.",
        "quantity": "Unitless linear sRGB and Oklab; D65 white, Y=1",
        "method": "Equation transcription; no chart digitization or curve extrapolation",
    }
    (OUT / "source.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(manifest["sha256"])


if __name__ == "__main__":
    main()
