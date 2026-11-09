# P17: optical scan colour interpretation

This prototype applies one optical scan rule to every stock of a medium.
It separates dye absorption, applies a common-medium density inversion, and
reconstructs a positive spectrum constrained by the medium's layer responses.
It integrates that spectrum to XYZ and converts XYZ to AP1 before OpenDRT.
See [the report](../../../docs/exploration/p17_optical_scan.md).

The prototype uses the P6 environment and existing tables. Its requirements file
includes the P16 requirements. Run from the repository root:

```powershell
& build/tmp/p6/venv/Scripts/python.exe -I scripts/poc/p17_optical_scan/fetch_sources.py
& build/tmp/p6/venv/Scripts/python.exe -I scripts/poc/p17_optical_scan/run_optical_study.py
& build/tmp/p6/venv/Scripts/python.exe -I scripts/poc/p17_optical_scan/run_optical_study.py --photos
& build/tmp/p6/venv/Scripts/python.exe -I scripts/poc/p17_optical_scan/audit_dye_ambiguity.py
```

Render a private RAW at the P6 size of 2048 pixels on its long edge:

```powershell
& build/tmp/p6/venv/Scripts/python.exe -I scripts/poc/p17_optical_scan/render_optical_scan.py INPUT.RAW build/tmp/p17_optical_scan/out/optical.jpg --negative kodak_ektar_100 --compare
```

The optional comparison writes the current Negative Scan next to the candidate.
Scene light defaults to As Shot. There is no frame-based automatic colour.
The scripts do not change the viewer or production resources.

## Files

- `optical_scan.py`: material density coordinates and shared spectral decoder.
- `run_optical_study.py`: numerical checks, four-stock hue sweeps, optional
  Ektar/Portra comparisons on four private RAWs, and a negative-profile data audit.
- `render_optical_scan.py`: one-RAW command line.
- `fetch_sources.py`: local papers, manufacturer PDF, and source manifest.
- `results/p17_optical_scan/study.json`: numerical limits, results, model values,
  hashes, run time, and peak working set.
- `results/p17_optical_scan/profile_data_audit.json`: source fields and dye-data
  availability for each negative in the catalogue.
- `results/p17_optical_scan/dye_ambiguity.json`: two non-negative dye sets with
  the same middle-neutral sum and different colour-patch transmission.
- `results/p17_optical_scan/source_versions.json`: repository revision and
  hashes of the source files used for the local study.
- `build/tmp/p17_optical_scan/sweeps.npz`: full hue-sweep display arrays.
- `build/tmp/p17_optical_scan/{hue_sweep,hue_change}.png`: labelled figures.
- `build/tmp/p17_optical_scan/photos/`: private images and labelled comparisons.
- `build/tmp/p17_optical_scan/photo_records.json`: photo settings, numerical
  residuals, sensor-domain compression counts, and negative-stage statistics.

## Execution

One CPU thread, float64 spectral reconstruction, full 360--840 nm grid at 1 nm,
and 1024-pixel batches. The product grade, existing image-plane negative, and
OpenDRT keep their current execution precision. The method does not allocate a
complete spectral photo. A solver failure raises its error and stops the run.

The decoder reports its response-domain compression. It smoothly moves a
response toward the spectral locus from 80% of the radial boundary, with a
0.1% inset. This is a declared inferred rendering rule. It is not additional
stock measurement. A reconstructed positive spectrum can exceed a reflectance
of one: it is an emission stimulus for the display pipeline.

The simulator already has the developed dye amounts. The prototype uses these
amounts directly. The study separately inverts the nonlinear virtual scanner
integral and checks that it recovers the same amounts. This removes ideal
scanner cross-absorption; it does not simulate scanner noise or a vendor look.
