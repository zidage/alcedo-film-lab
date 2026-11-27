# P20: Fuji reversal layer development

Date: 2026-11-10. User decisions: ROADMAP section 2, points 17 and 18.
Scripts: [P20 commands](../../scripts/poc/p20_fuji_layers/README.md).

## 1. Question and result

After positive feedback on P19, the user asks to extend the model to the other
Fuji films. This step covers the other existing Fuji reversal materials:
Velvia 50, Velvia 100 and Provia 100F. Astia remains a regression comparison.

P20 implements one finite-reservoir development evaluator with a separate
material structure. Each film keeps its own characteristic curves, spectral
sensitivities, dye spectra, ISO and neutral-ramp cast. Velvia 50 and Provia use
three image records with reciprocal inhibition. Velvia 100 uses three image
records and two inferred colour-extension donors. Astia retains the P19
green/red donor links. No other stock is substituted for a requested material.

The four material checks pass. Neutral-ramp differences are at most 1.56e-15
removed dye. The compiled float64 evaluator agrees with independent NumPy
interpolation to at most 1.76e-12. Astia agrees with P19 to 1.34e-15. These are
numerical comparisons, not measured film-accuracy results.

The explicit P20 path and shared P6 viewer/CLI use the model for all four
materials. The viewer exposes a Layer colour strength control, initially
0.24. Product resources do not change. The new materials and their exact
strengths remain open for user review.

## 2. Source observations and rights

The [manifest](../../scripts/poc/p20_fuji_layers/sources.json) gives source
URLs, original retrieval dates, editions, SHA-256 hashes, uses and licenses.
Existing PDF files are reused from the P9/P18/P19 local source directories;
they are hash-checked before a run. No PDF or source-page render is committed.

| Material | Source observation | Model consequence |
| --- | --- | --- |
| Velvia 50 | AF3-0221E2, page 7, section 16 shows three image-forming colour units and interlayers, with no named auxiliary correction layer | Use three own-stock image records as donors; do not invent Astia's two extra layers |
| Provia 100F | AF3-036E, page 5, section 15 shows three image-forming colour units and interlayers, with no named auxiliary correction layer | Use Provia's own three image records as donors |
| Velvia 100 | AF3-202E, page 7, sections 17-2 and 18 describe CEL and show two non-image colour-extension positions | Use a separate CEL branch, with all unknown spectra and targets identified as inferences |
| Astia 100F | AF3-149E, page 7; R&D49, printed pages 15 and 17 | Keep P19's green/red correction branch |

R&D49 section 3.2.2 states that Velvia 100 uses its fourth record to enhance
green saturation. The material sheet also shows a CEL position above the
yellow filter. P20 infers a blue response for that position and a green
response for the other CEL. The second spectral assignment is a model
hypothesis, not a manufacturer measurement. R&D49's conceptual bands do not
specify the exact Velvia 100 curves or target coefficients.

The absence of a named auxiliary layer in the Velvia 50/Provia diagrams is
not proof that every physical sublayer is shown. P20 does not infer such an
extra layer from those diagrams. The reciprocal interimage model is an
inferred model form; the data sheets do not publish its six link coefficients.

The existing Velvia 50/Provia profile points retain their spectral_film_lut
MIT provenance. Velvia 100 and Astia use the lab digitizations recorded in
P9/P18. The new code and model annotations are GPL-3.0-only. Manufacturer
documents have no stated redistribution license and remain local.

## 3. Material-specific inferred fields

[stock_layers.json](../../scripts/poc/p20_fuji_layers/stock_layers.json)
identifies each link and spectral band. The common strengths 0.12, 0.24 and
0.36 are exploratory log10-exposure coefficients, not material measurements.
No photo, colour chart, cast or hue is used as a fit target.

| Material | Active records | Directed development links | Inferred fields |
| --- | --- | --- | --- |
| Velvia 50 | 3 | Each primary image record inhibits the other two; each donor has half the recipient's total coefficient | Link topology, equal shares and response proxy |
| Provia 100F | 3 | Same model form, with Provia's own response functions and reservoir ranges | Link topology, equal shares and response proxy |
| Velvia 100 | 5 | Green CEL to red/cyan record; blue CEL to green/magenta record | Both exact donor spectra, blue assignment, targets and strengths |
| Astia 100F | 5 | Green correction donor to red/cyan; red correction donor to green/magenta and blue/yellow | P19 inferences retained |

The Velvia 100 inferred green band is Gaussian at 520 nm, sigma 22 nm. Its
blue band is Gaussian at 430 nm, sigma 22 nm. Astia keeps the P19 green band
and long-red band at 665 nm, sigma 25 nm. Thus Velvia 100 does not use the
Astia red-to-M/Y correction. Primary-only stocks allocate three exposure
records; unused auxiliary records are not inserted.

The reservoir response of a primary donor is its current developed record
divided by the maximum removed dye of that stock. For an auxiliary donor it
is the normalized same-stock curve chosen in the material definition. These
are finite-reservoir proxies, not independently measured silver populations.

## 4. Common evaluator

Let s_i(h) be the own-stock removed-dye curve, h_i the primary log exposure,
and q0 the existing 18% D55 neutral ray. A directed donor d to recipient i has
a share w_di and a coefficient k. The donor contribution already present on
the neutral ray is subtracted, as in P19:

```text
expected_d_on_i = r_d(h_i + h_d(q0) - h_i(q0))
delta_h_i = -sum_links k * w_di * (actual_d - expected_d_on_i)
new_removed_dye_i = s_i(h_i + delta_h_i)
```

For image-record donors, `actual_d` is the current iterated removed dye
divided by its own maximum. For auxiliary donors, it is the independently
exposed auxiliary reservoir fraction. Reciprocal primary links therefore
use a fixed point; Astia and Velvia 100 have independent auxiliary donors.

On q=t*q0 every donor contribution equals its neutral counterpart. The
published neutral slope, exposure placement and cast remain. No output RGB
neutralization, stock matrix, hue warp or stock-to-stock curve substitution
is introduced.

The CPU evaluator uses float64, a maximum of 64 iterations and a largest
per-pixel change limit of 1e-11 removed dye. An unconverged pixel raises an
error with its count. The script does not retry another method. The measured
maximum row-sum bounds for the primary maps are below one, which certifies
contraction at the highest tested strength. Auxiliary-only maps require no
reciprocal solve beyond repeating their constant contribution.

The added colour model replaces the earlier MTF-derived colour term in the
explicit P20 path. Retaining both would add two estimates of the same colour
interaction. The original P9 model remains the labelled comparison. Its
fitted optical spread, the scene spectral prior, halation, loupe and light-table
display remain in use. The old spatial inhibition is not part of the new local
colour model; reproduction of the full published spatial MTF remains unverified.

The spectral grid remains 360-840 nm at 1 nm, with projected integration on a
0.1 nm fine grid. Exposure is radiometric energy. Auxiliary bands are analytic
inferences, normalized to the stock's D55 exposure. Characteristic values
outside the published domain use the existing endpoint rule and are counted.
Negative and non-finite exposures are rejected. No full spectral image is made.

## 5. Numerical results

Run: `run_study.py --checks-only`. Each comparison limit is declared in the
script before the run. Evidence: the four `*_checks.json` files under
[results/p20_fuji_layers](../../results/p20_fuji_layers/).

| Material | Largest neutral difference | Compiled vs NumPy | Primary row-sum bound at k=0.36 | Largest iteration count on 10,000 random inputs |
| --- | --- | --- | --- | --- |
| Velvia 50 | 8.89e-16 | 1.76e-12 | 0.37784 | 15 |
| Velvia 100 | 1.56e-15 | 1.78e-15 | 0, auxiliary donors | 2 |
| Provia 100F | 1.34e-15 | 1.75e-12 | 0.29115 | 14 |
| Astia 100F | 1.34e-15 | 1.34e-15 | 0, auxiliary donors | 2 |

Limits: 1e-10 removed dye on the neutral ray; 2e-10 against independent NumPy
interpolation; row-sum bound strictly below one. Zero strength also matches
the uncoupled own-stock reference within 2e-5 removed dye. Donor perturbations
inhibit each declared target by more than 1e-5. All negative, NaN and infinite
exposure inputs in the rejection check are rejected.

The float32 boundary comparison has a 2e-5 removed-dye limit. Inputs,
logarithms and output use float32 in this comparison; the compiled core stays
float64. This is not a GPU result. Astia's high-strength result agrees with
P19 within the declared 2e-10 limit. The full P19 numerical script also passes
after the shared constructor and variable auxiliary-count change.

## 6. Photo review

Run: `run_study.py`. The input is the same ten-scene AP1 set used in P19, from
the user's `cc sa 4.0` RAW directory. Each stock uses each unchanged input at
2048 pixels on the long edge, with no additional grade. The cases are current
P9, P20 off, P20 low, medium and high. Input hashes, active record counts,
endpoint counts, iteration counts and timings are recorded per scene.

P20 off is checked against its own uncoupled P9 base, not against the older
coupled colour model. Its display limits are largest 1.0 and p99.9 0.25 of an
8-bit code value. This check separates the new colour calculation from the
shared spatial exposure and display stages.

All 160 new-model outputs (four materials, ten scenes and four strengths,
including off) are finite and within 0-1. Every off comparison passes. The
largest off-image difference from the uncoupled P9 base is 9.50e-7 of an
8-bit code value, below the 1.0/0.25 largest/p99.9 limits.

| Material | Average of ten medium-vs-current mean absolute differences, 8-bit code | Full material run, seconds | Largest photo iteration count at high strength |
| --- | --- | --- | --- |
| Velvia 50 | 2.150 | 92.81 | 18 |
| Velvia 100 | 1.622 | 106.92 | 2 |
| Provia 100F | 1.059 | 97.68 | 16 |
| Astia 100F | 2.207 | 103.69 | 2 |

These are differences between simulations, not film-accuracy scores. Agent
observation from the boat and ruins sheets: the three new materials keep
different appearances; the medium changes are more limited than the initial
Astia model addition. No new-stock appearance has user acceptance yet.
Numerical evidence is in the four `*_photos.json` files.

Local images are under `build/tmp/p20_fuji_layers/review/STOCK/`:
`NAME_strengths.jpg` compares current P9 and three strengths;
`NAME_comparison.jpg` shows current P9 left and P20 medium right. Each
`NAME_CASE.jpg` is the individual 2048-pixel output. No source photo, crop,
decoded array or render is committed. The README commands reproduce all images.

`make_review_overview.py` arranges the three newly added materials in rows.
Its `boats_other_fuji.jpg` and `ruins_other_fuji.jpg` have current P9 on the left
and P20 medium on the right, with a material label on each row.

The single-RAW command is also verified on `IMG_9830.CR2`, with Provia 100F
and medium strength. It writes a JPEG and a parameter JSON under
`build/tmp/p20_fuji_layers/cli_provia_boats.jpg` and `.jpg.json`.

## 7. Machine, cost and limits

Windows 11, Intel Core i7-12700H, 31.8 GB RAM, the existing P6 Python environment.
The four checks record OS and Python version. Runs are sequential on the CPU.
GPU peak memory is not applicable; no GPU job runs. Peak process working set
is not measured. Per-scene elapsed time and exposure-array bytes are recorded.

The numerical checks establish correct evaluation of this inferred model,
neutral preservation and convergence. They do not establish fidelity to real
Velvia or Provia. No matched real-film exposures were supplied. The auxiliary
spectra, donor links and strengths remain an incomplete physical description.
The original published sensitivity curves may already include interimage
effects, so neutral compensation alone cannot remove every possible instance
of spectral double counting.

The user accepted the visual direction of P19. The new materials require their
own review. A production resource update and CUDA, Metal or OpenCL
implementations are not selected or verified by this step.

## 8. Python GUI integration

The user asks to connect P20 to the GUI after the material comparison. The
shared P6 pipeline now selects P20 for the four Fuji reversal stocks under
Method "Reversal film on a light table". E100 retains P9. The global viewer
startup method remains Negative Scan. This is the Python research viewer.

Layer colour strength is visible in the Reversal group for these four stocks.
Its initial value, 0.24, is the medium review value and an implementation
choice. The old MTF-derived Development inhibition control is disabled on
this path. Strength changes reuse the spectral model and recompute development.
Optical, prior, scene-light and display changes rebuild the affected model.
Both GUI and shared CLI export the actual model and coefficient as
`reversal_rendering` in the parameter JSON.

Non-D55 scene light does not redefine the neutral ray used for donor
compensation. A D55 reference with the same stock, prior and optical controls
provides that ray. No scene-colour correction is fitted or applied. The
inferred auxiliary spectra and material curves remain those of section 3.

Run: `check_gui_integration.py` in the P20 script directory. Evidence is local
under `build/tmp/p20_gui/`: `gui_checks.json`, `gui_astia.png`,
`gui_astia.tif` and its parameter JSON. The small measurement summary is also
stored in [gui_checks.json](../../results/p20_fuji_layers/gui_checks.json).
The test uses the real Qt worker on
`IMG_9830.CR2` at 2048 pixels, with no grade. Limits are declared before the
run: largest 0.02 and p99.9 0.005 of an 8-bit code value against the standalone
P20 image; changed-control mean difference greater than 0.001 code;
D55 neutral-reference difference at most 1e-12 exposure units; exact uint16
TIFF quantization and matching export model metadata.

All eight Qt phases pass: Astia medium, Astia high using the same cached
model, Velvia 50, Velvia 100, Provia 100F, Astia tungsten, Astia As Shot and
E100. The Astia preview differs from the standalone image by at most
8.36e-5 code, with p99.9 4.18e-5 code. The strength change has mean difference
1.413 code. Tungsten and As Shot retain the D55 reference exactly. TIFF
quantization and JSON model metadata match. The snapshot shows the actual
Qt window with the new control and status text.

A 32-by-2048 synthetic colour-stripe target checks six control changes:
lens flare, loupe flare, layer spread, halation strength/length, measured
reflectance prior and display gamut compression. Each change builds a distinct
model and changes the output by more than the declared 0.001-code mean limit.
All outputs are finite and within 0-1. These spatial probes test control
operation, not photo quality or real-film accuracy. Parsing, undefined-name
checks and LF line-ending checks pass for the integration files.
