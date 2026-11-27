# P19: Astia auxiliary colour layers

Date: 2026-11-10. User decision: ROADMAP section 2, point 16.
Scripts: [P19](../../scripts/poc/p19_astia_layers/README.md).

## 1. Question and result

The user asks to continue modelling Astia 100F from the extra information in
its manufacturer sheet. Can two non-image colour-correction records produce
the described colour-dependent development effects while retaining the P18
characteristic curves?

P19 implements two additional spectral responses, a green correction record
and a long-red correction record. They form no image dye. Three directed
development effects act before the existing dye-transmission calculation.
Their strengths are independent of the MTF fit. This is a mechanism prototype
with inferred parameters, not measured Astia chemistry.

The implementation retains the existing neutral exposure ramp, including its
cast, to a largest removed-dye difference of 6.67e-16. With zero strengths the
point evaluator equals P18. The synthetic warm-exposure check gives remaining
dye changes of -0.02184 cyan, +0.03183 magenta and +0.10128 yellow, in the
direction described by the manufacturer. These values are prototype results,
not values measured from the film.

Photo comparisons use the user's RAW directory, with separate green-only and
red-only cases and three strengths for both effects. On 2026-11-10 the user
reports that the changed version looks much better. The shown before/after
panels use the medium candidate; no exact strength or default is selected.
The ordinary viewer and the stock profile are not replaced by this experiment.

## 2. Sources and observations

The [source manifest](../../scripts/poc/p19_astia_layers/sources.json) gives the
URL, retrieval date, edition, SHA-256, use and rights of each source. PDFs and
their rendered pages remain under `build/tmp/`.

1. FUJIFILM AF3-149E, page 7: the Astia diagram has three image-forming colour
   records and green/red correction layers that leave no image dye. Page 8
   supplies the curves digitized in P18. It gives no independent spectra,
   characteristic curves or development coefficients for the auxiliary layers.
2. Kuramitsu et al., *Development of New Color Reversal Film FUJICHROME Velvia
   100F and 100, and ASTIA 100F*, FUJIFILM Research & Development No.49 (2004),
   printed pages 11-18 (PDF pages 15-22).
   - Printed page 15, section 3.2.1 and Fig.10: auxiliary layers respond to
     spectral regions that need a negative effective contribution. They form no
     colour image and affect target layers through development inhibition.
   - Printed page 17, section 3.2.3 and Fig.14: in low-density skin reproduction,
     the red correction layer increases magenta/yellow density and the green
     correction layer decreases cyan density.
   - Fig.10 is a conceptual diagram, not a set of measured Astia layer curves.
     The general discussion includes a sixth blue correction layer. P19 uses
     only the two auxiliary layers explicitly shown for Astia in AF3-149E.

The two PDFs have no stated redistribution license. Only the source facts and
the lab-authored model are published. No source photograph is used as a fit
target. Source statements about changes of colour are observations of the
manufacturer, not instructions to remove a cast from this simulation.

## 3. Inferred fields

Every field below is an inferred model choice. No manufacturer coefficient is
implied by the numbers.

| Field | Choice and unit | Rule and expected effect |
| --- | --- | --- |
| Green auxiliary spectral band | Gaussian, centre 520 nm, sigma 22 nm | Broad short-green response, suggested by the conceptual band in Fig.10; exact spectrum is unknown |
| Red auxiliary spectral band | Gaussian, centre 665 nm, sigma 25 nm | Long-red response, suggested by Fig.10; exact spectrum is unknown |
| Auxiliary sensitometry | Same-stock normalized removed-dye curve: green for the green donor, red for the red donor | Finite-reservoir proxy for developed first-stage silver; no auxiliary silver measurement exists |
| Green donor to cyan record | Positive coefficient k, applied with inhibition sign | More green donor response reduces red-record dye removal; the compensated warm-colour response can reduce remaining cyan |
| Red donor to magenta/yellow records | Two positive coefficients k, applied with inhibition sign | More red donor response reduces green/blue dye removal, increasing remaining M/Y |
| Strengths | 0.12, 0.24, 0.36 log10 H | Three exploratory sizes; no colour-chart or photo fit selects them |
| Spatial colour action | Local | No unmeasured chemical diffusion distance is inferred from an optical MTF |

Both Gaussian bands are defined analytically on 360-840 nm. They are not
extrapolations of a measured auxiliary curve. Their common scale is fixed by
the 18% D55 reference exposure. The band shape, layer sensitivity and action
strength remain separate unknowns in a physical emulsion.

The new code reuses the lab's spectral prior, P18 primary responses and dyes,
and the P9 light-table display. It does not introduce a fitted RGB matrix or
a hue-dependent display correction. The physical layer count of a commercial
emulsion can exceed these five lumped spectral records.

## 4. Calculation

The scene prior supplies the same spectrum to all five records. Let Q_i be the
three primary layer exposures and Q_G/Q_R the two auxiliary exposures. The
auxiliary integrals use radiometric energy, on the existing 360-840 nm working
grid at 1 nm with the projected linear basis and a 0.1 nm fine-grid trapezoid.
Their normalized exposures are dimensionless. The earlier primary units and
J-to-erg conversion remain as recorded in P18.

The P9 dye solve gives each layer's removed dye s_i(h) on the neutral ramp.
Define r_i(h) = s_i(h) / max(s_i), used as an inferred silver-reservoir proxy.
The primary exposure coordinates are h_i = h_criterion,i + log10(Q_i).
The auxiliary coordinates are a_G = h_grey + log10(Q_G) and similarly a_R.

The five exposures q0 of the existing 18% grey give fixed offsets c. For example,
c_GR = a_G(q0) - h_R(q0). These offsets retain the actual spectrum of the
existing neutral prior; they do not make the output RGB channels equal.

```text
delta_h_R = -k_G  [r_G(a_G) - r_G(h_R + c_GR)]
delta_h_G = -k_RM [r_R(a_R) - r_R(h_G + c_RG)]
delta_h_B = -k_RY [r_R(a_R) - r_R(h_B + c_RB)]

new_removed_dye_i = s_i(h_i + delta_h_i)
remaining_dye_i = maximum_removed_dye_i - new_removed_dye_i
spectral_density = base + sum_i remaining_dye_i * published_dye_i(lambda)
```

On q = t*q0 the brackets vanish. This compensates the response already present
in the published neutral curves. It retains their exposure placement, slope
and cast. It is not automatic colour balance or a target-white correction.

The added donor fraction is bounded and nonlinear. Thus its colour action
depends on spectral content and exposure, with no skin or object detector.
Warm-colour rays can have less green donor response than the neutral counterpart
of their red record, and more red donor response than the counterparts of their
green/blue records. The signs then give less C and more M/Y, as in the source.

The model retains the existing characteristic endpoint rule. Zero light uses
the lower endpoint. Counts below and above the published domain are recorded
for each photo case. Non-finite or negative exposures raise an error.

## 5. Numerical checks

Run: `run_study.py --checks-only`. All limits are declared in the script before
the comparisons. Full evidence: [checks.json](../../results/p19_astia_layers/checks.json).

| Behaviour | Measured result | Limit |
| --- | --- | --- |
| Neutral ramp, 1,001 exposures over -12 to +12 stops, all strengths | Largest removed-dye difference 6.67e-16 | 1e-10 |
| Zero-strength point calculation against existing P9 | Largest difference 0 | 2e-5 removed dye |
| Float32 boundary against float64 added development, 10,000 five-record exposures | Largest difference 4.79e-7 | 2e-5 removed dye |
| Warm-colour mechanism direction | C decreases, M/Y increase | Each magnitude greater than 1e-5 |
| Donor inhibition direction | Increasing one auxiliary donor reduces target dye removal | Each target magnitude greater than 1e-5 |
| Two projected auxiliary integrals against an independent fine-grid trapezoid calculation | Largest relative difference 1.22e-15 | 1e-10 |
| Zero-light calculation | Finite output and five zero inputs reported | Required |
| Invalid negative, NaN and infinite exposures | All rejected | Required |

The float32 comparison checks float32 input, logarithms and output around the
added calculation. NumPy interpolation evaluates in float64. It is not a
float32 GPU evaluator. The added host evaluator is float64; the earlier P9
image exposure/display kernels retain their existing precision.

Synthetic 8 nm sigma bands at 500/520/540/620/650/680 nm, each with Y=0.18,
give different dye changes. The values are recorded as spectral-discrimination
evidence, not an accuracy target or a fit to these colours.

## 6. Photo review

Run: `run_study.py`. It processes scenes sequentially, at a 2048-pixel long
edge, from the exact `cc sa 4.0` directory selected by the user. The first eight
inputs are the P18 AP1 arrays. Two more inputs are decoded with the same P6 RAW
decoder: `aka - pixls.us.CR3` (station and people) and
`IMG_2026-08-24_20-59_0195.CR3` (night light painting).

The six cases are baseline, green donor only, red donor only, and both donors
at low/medium/high strength. All use the same input and P9 spectral dyes,
optical spread, halation, loupe and display. No extra exposure, contrast or
saturation adjustment is added. The zero-strength image is checked against
the existing P9 renderer before any candidate is compared.

All 60 renders complete with finite values within 0-1. Across the ten scenes,
the zero-strength renderer differs from P9 by at most 9.50e-7 of an 8-bit code
value, below the declared largest/p99.9 limits of 1.0/0.25. Numerical evidence:
[photos.json](../../results/p19_astia_layers/photos.json).

| Scene | Medium vs baseline mean absolute difference, 8-bit code |
| --- | --- |
| Ruins | 2.43 |
| Aircraft | 2.41 |
| Boats | 2.78 |
| Cat and foliage | 1.82 |
| Mountains | 4.50 |
| Shop | 2.73 |
| Red rock | 3.32 |
| Forest | 0.75 |
| Station | 0.66 |
| Night | 0.66 |

These differences describe the candidate response, not errors against real
film. Agent observation from the displayed sheets: the medium candidate gives
stronger blue separation in the boat and mountain scenes and stronger orange-red
separation in the rock scene. Changes also affect colours outside skin. The
station change is small. No matched real Astia exposure establishes which
strength, if any, is correct. This is not user acceptance.

Local evidence is under `build/tmp/p19_astia_layers/review/`:
`NAME_all_cases.jpg` shows the six cases; `NAME_comparison.jpg` shows baseline
left and medium right. Full-size individual renders are `NAME_CASE.jpg`.
The [script commands](../../scripts/poc/p19_astia_layers/README.md) reproduce
all images. No photograph or decoded array is committed.

## 7. Machine and cost

Windows 11, Intel Core i7-12700H, 31.8 GB RAM; Python version and input hashes
are in checks.json. The existing P6 environment runs the prototype on the CPU.
There is no GPU run, no GPU memory measurement and no full spectral image.
The exposure image stores five records, not hundreds of wavelength samples.
Execution times and exposure array byte counts are recorded per photo.
The full run takes 191.70 seconds, including model setup, checks, two RAW
decodes and local JPEG writes. Per-photo stages after decode take 16.74-19.44
seconds. The five-record float64 exposure image uses 111.74-125.83 MB, depending
on aspect ratio. Peak process working set was not measured.

## 8. Recommendation and open items

The model makes the source's additional-layer mechanism executable and gives
labelled candidates for review. It separates colour action from the MTF fit,
and its neutral compensation keeps the existing characteristic ramp intact.
User review, 2026-11-10: after the medium-candidate panels and strength comparison
were shown, the user reports that the changed version looks much better. This
supports the visual direction. It does not select an exact strength, establish
a match to real Astia, or request a change to the viewer default.

The published three sensitivity curves may already contain effects of the
auxiliary layers. Treating them as intrinsic primary responses can count some
spectral colour action twice. Neutral compensation prevents double counting
on the neutral ramp only; it does not solve that spectral identification problem.
Independent auxiliary spectra or spectral sensitometry of the finished film
would constrain the missing terms. The present strengths and band shapes are
not uniquely determined by the manufacturer sheet or conceptual figures.

The source's skin claim still needs a suitable portrait review. The requested
folder has people in a station and a shop, but no controlled close portrait
with a matched Astia exposure. No manufacturer portrait is used as a fitting
target. No colour-chart score selects the candidate strength.

CUDA, Metal and OpenCL implementations are not measured in this prototype.
The added per-pixel operations are two spectral table reads, response-curve
reads, three scalar development links and the existing three-dye display.
Production resource and viewer integration require a separate selected form.
