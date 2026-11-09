"""P17: download optical-model papers and the Ektar sheet, with local source manifests.

No downloaded document is committed. Output: build/tmp/p17_optical_scan/sources.
"""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
SOURCES = [
    {
        "file": "kodak_ecn2_module7.pdf",
        "url": "https://www.kodak.com/content/products-brochures/Film/Processing-KODAK-Motion-Picture-Films-Module-7.pdf",
        "edition": "Kodak Process ECN-2 Specifications, Module 7, copyright 2020",
        "pages": "Printed 7-3 (PDF page 5): Film Structure and residual coloured coupler masks",
        "license": "Copyright Eastman Kodak; local research copy only",
        "use": "Mechanism and limits of a fixed-base dye model; no Ektar-specific parameters",
    },
    {
        "file": "sharma_2000.pdf",
        "url": "https://hajim.rochester.edu/ece/sites/gsharma/papers/ntargcaljist00.pdf",
        "edition": "JIST 44(4), 301-307, 2000",
        "pages": "301-303: scanner response and Beer-Bouger medium model",
        "license": "Copyright 2000 IS&T; local research copy only",
        "use": "Physical forward/inverse scanner principles; no code or tables copied",
    },
    {
        "file": "sutter_2019.pdf",
        "url": "https://www.jmlr.org/papers/volume20/17-486/17-486.pdf",
        "edition": "JMLR 20(138), 1-29, 2019",
        "pages": "1-3: underdetermined moment constraints and relative entropy",
        "license": "CC BY 4.0; authors Tobias Sutter, David Sutter, Peyman Mohajerin Esfahani, John Lygeros",
        "use": "General variational principle; P17 derives its own finite-grid Newton solver",
    },
    {
        "file": "e4046_ektar_100.pdf",
        "url": "https://www.kodakprofessional.com/sites/default/files/2025-07/e4046.pdf",
        "edition": "E-4046, Revised 1/25",
        "pages": "4: characteristic, spectral sensitivity, spectral dye density charts",
        "license": "Copyright 2025 Kodak Alaris; manufacturer document stays local",
        "use": "Audit of available data; no new digitization",
    },
]


def main() -> None:
    out = ROOT / "build/tmp/p17_optical_scan/sources"
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    for source in SOURCES:
        data = urllib.request.urlopen(source["url"], timeout=60).read()
        (out / source["file"]).write_bytes(data)
        manifest.append(
            {
                **source,
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    (out / "sources.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print([(s["file"], s["sha256"]) for s in manifest])


if __name__ == "__main__":
    main()
