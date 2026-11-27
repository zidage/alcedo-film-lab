# P20: Fuji reversal layer development

The [report](../../../docs/exploration/p20_fuji_layers.md) states the stock
structures, model inferences and measured results. Supported stocks:
Velvia 50, Velvia 100, Provia 100F and Astia 100F.

Each material uses its own characteristic curves, sensitivities and dyes.
Velvia 50 and Provia use three image records. Velvia 100 uses two inferred
CEL responses in addition to its image records. Astia retains the P19 form.
No Astia profile is used in place of another stock.

## Commands

Use the existing P6 environment, with P18/P19 inputs present:

```powershell
$P = 'build/tmp/p6/venv/Scripts/python.exe'
& $P -I scripts/poc/p20_fuji_layers/run_study.py --checks-only
& $P -I scripts/poc/p20_fuji_layers/run_study.py
& $P -I scripts/poc/p20_fuji_layers/make_review_overview.py
```

Add `--stock fuji_velvia_50` to check or render one stock. To set up a separate
environment, put it under `build/tmp/p20_fuji_layers/venv/` and install
`requirements.txt`. Source PDFs are fetched by the P9, P18 and P19 source
commands and are hash-checked by this study. No document is published.

To render another RAW through the explicit P20 model:

```powershell
& $P -I scripts/poc/p20_fuji_layers/render_raw.py INPUT.RAW build/tmp/p20_fuji_layers/example.jpg --stock fuji_provia_100f --strength medium
```

The render writes a parameter JSON next to the image. `off`, `low`, `medium`
and `high` set coefficients 0, 0.12, 0.24 and 0.36 log10 exposure. They are
exploratory controls, not measured material coefficients. `off` means the new
model with no colour coupling. It is not the old P9 colour-interaction model.

The explicit P20 path replaces the earlier MTF-derived colour coefficient;
the original P9 path is retained as a labelled photo comparison. MTF-derived
optical spread stays in both paths.

## Python viewer and shared CLI

Restart the P6 viewer after a code update. Select Method **Reversal film on a
light table**, then one of the four Fuji stocks. It uses P20 automatically.
The **Reversal** group contains **Layer colour strength**, initially 0.24.
Use 0, 0.12, 0.24 or 0.36 for the review cases. The earlier Development
inhibition control is disabled for these stocks; it controls the older P9
colour term. E100 continues to use P9.

The scene light, spectral prior, optical spread, halation, lens flare, loupe
flare and display gamut compression controls remain active. Neutral
compensation stays referenced to D55 when the scene light changes. Export
JSON records the applied model, stock and strength in `reversal_rendering`.

```powershell
& $P -I scripts/poc/p6_mvp_gui/p6_mvp_gui.py
& $P -I scripts/poc/p6_mvp_gui/p6_mvp_cli.py INPUT.RAW build/tmp/p20_fuji_layers/gui_path.tif --method light_table --reversal fuji_astia_100f --fuji-layer-strength 0.24
& $P -I scripts/poc/p20_fuji_layers/check_gui_integration.py
```

The GUI check uses the real Qt worker at 2048 pixels. It compares the Astia
preview with the standalone model, checks all four stocks, strength changes,
scene light, E100 and TIFF/JSON export. A separate synthetic spatial target
checks the optical, prior and display controls. Local evidence is written
under `build/tmp/p20_gui/`; the small summary is also written to
`results/p20_fuji_layers/gui_checks.json`.

## Product form of Alcedo Studio

`product_form.py` defines the form that the Alcedo Studio kernels evaluate
(report section 9). `step_study.py` measures its step count and its band
support against the converged float64 evaluator; the P7 resource builder
stores its values in schema 12 and checks it against this viewer.

```powershell
& $P -I scripts/poc/p20_fuji_layers/step_study.py
& $P -I scripts/poc/p7_spectral_acceleration/build_product_resources.py
```

The step study writes `results/p20_fuji_layers/product_steps.json` and fails
when a limit is not met. Use `--support-sigma` to measure another band support.
The resource build takes about 31 minutes on the CPU.

Outputs:

- `results/p20_fuji_layers/STOCK_checks.json`: numerical evidence and source hashes.
- `STOCK_photos.json`: ten scenes, endpoint counts, iteration counts and times.
- `build/tmp/p20_fuji_layers/review/STOCK/NAME_strengths.jpg`: current P9 and three strengths.
- `NAME_comparison.jpg`: current P9 left, P20 medium right.
- `NAME_CASE.jpg`: individual 2048-pixel renders, local only.

`stock_layers.json` states each structure and labels every band assignment,
link, reservoir response and strength that is inferred. `development_kernel.py`
uses a float64 fixed-point evaluator, with a separate NumPy reference check.
Failure to converge is reported as an error. No other algorithm is substituted.
