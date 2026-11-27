# P18: Astia 100F source digitization

Read the [report](../../../docs/exploration/p18_astia_digitization.md) before use.
The manufacturer PDF and all pictures stay in `build/tmp/p18_astia/`.
The profile comes only from the manufacturer paths. The previous Fotufilm
adaptation is used as comparison data and retains its CC BY-SA 4.0 attribution.

## Commands

Use a prototype environment with the P9 requirements. The run recorded in the
report uses `build/tmp/p6/venv/Scripts/python.exe`. To make a separate environment:

```powershell
uv venv build/tmp/p18_astia/venv
uv pip install --python build/tmp/p18_astia/venv/Scripts/python.exe -r scripts/poc/p9_reversal_light_table/requirements.txt
$P = 'build/tmp/p18_astia/venv/Scripts/python.exe'
& $P -I scripts/poc/p18_astia_digitization/digitize_astia.py --fetch
& $P -I scripts/poc/p9_reversal_light_table/fit_reversal_physics.py --film fuji_astia_100f
```

`digitize_astia.py` writes the profile, the Astia catalog entry, and
`results/p18_astia_digitization/digitization.json`. A changed PDF hash, a missing
axis grid line, an unexpected path, or a numerical error above the stated limit
stops the script. It does not substitute another source.

For the historical comparison, save the earlier profile as UTF-8 with LF. This
command avoids PowerShell output redirection changing the JSON encoding:

```powershell
& $P -I -c "import subprocess; from pathlib import Path; data=subprocess.check_output(['git','show','34415812978f70d3fccfbe8e911b659d1dcabeb4:profiles/fuji_astia_100f.json']); Path('build/tmp/p18_astia/previous_profile.json').write_bytes(data)"
& $P -I scripts/poc/p18_astia_digitization/check_astia.py --previous-profile build/tmp/p18_astia/previous_profile.json
& $P -I scripts/poc/p18_astia_digitization/render_astia_review.py --previous-profile build/tmp/p18_astia/previous_profile.json
```

The first check reproduces the original four-photo diagnostic and P9 numerical
checks. `render_astia_review.py` uses eight RAW files from the user's specified
`cc sa 4.0` directory, at 2048 pixels on the long edge. Its `--raw-dir` option
changes only the input directory. It writes full-size before/after JPEGs and
comparison sheets to `build/tmp/p18_astia/requested_review/`. It records the
source names, hashes, dimensions, decode settings and differences in
`results/p18_astia_digitization/requested_photos.json`.

The model reads the profile on a new process start. Existing product resources
and an already open viewer are not rebuilt by these commands.
