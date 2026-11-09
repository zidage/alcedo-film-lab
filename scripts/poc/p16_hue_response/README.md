# P16: Negative Scan hue response

Measure the reported red tendency of Ektar 100 with the current Negative Scan defaults.
See [the report](../../../docs/exploration/p16_hue_response.md).

Use the P6 environment and its existing source tables. P16 also needs `psutil`
to read the peak working set. The requirements file lists these dependencies.
Run from the repository root:

```powershell
& build/tmp/p6/venv/Scripts/python.exe -I scripts/poc/p16_hue_response/fetch_sources.py
& build/tmp/p6/venv/Scripts/python.exe -I scripts/poc/p16_hue_response/hue_response.py
```

The run uses one CPU thread and no GPU. It does not change a profile or a viewer default.
It tests Oklab hue at 1 degree intervals, three input chromas, three scene exposure
offsets, four photo stocks, and two input grades. Every row also has one neutral patch.
The float64 point evaluator reads the scanner by direct spectral integration.
It is compared with the current viewer evaluator before the results are used.
OpenDRT and the product grade keep their existing float32 implementations.

Files:

- `results/p16_hue_response/summary.json`: controls, input profile hashes,
  numerical checks, sector measurements, run time, and peak working set.
- `results/p16_hue_response/hue_response.csv`: output Oklab values and hue changes
  at 10 degree intervals. Raw angles are retained, including low-chroma cases.
- `build/tmp/p16_hue_response/stages.npz`: full 1 degree stage measurements.
- `build/tmp/p16_hue_response/display.npz`: full display colours.
- `build/tmp/p16_hue_response/{sweep,hue_response,cause_comparison,review}.png`:
  labelled figures. The command above makes them again.
- `build/tmp/p16_hue_response/sources/`: the Oklab source page and its manifest.

The black subtraction, inhibition, and shared medium primaries comparisons are
diagnostic changes. The shared matrix is the existing P14 comparison; it is
derived from the sensitivity curves of the photo-stock pool, not fitted to Ektar
or to these patches. No comparison is installed as a new default.

Output hue is compared with the same input through the same OpenDRT. A value
near zero is not an appearance target. Angles at output chroma below 0.005
Oklab are omitted from the stock plot and sector averages; the full raw values
stay in the arrays. Other stage and chroma plots retain their raw angles.
