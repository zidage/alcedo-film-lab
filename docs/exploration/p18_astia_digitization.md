# P18: Astia 100F source digitization

Date: 2026-11-10. User decision: ROADMAP section 2, point 15.

## 1. Question and result

The user reports that the current Astia 100F rendering differs greatly from real
film. Can a new digitization of the supplied manufacturer sheet improve the data?

The lab now uses the four vector charts on page 8 of FUJIFILM AF3-149E. The new
profile does not read Fotufilm values. It includes the missing MTF and records
the published curve domains, conditions, units and inferred fields.

The main curves of the earlier Fotufilm adaptation were already close to the
sheet. On their common domains, characteristic RMS differences are 0.0076 to
0.0088 density, and dye RMS differences are 0.0007 to 0.0009 density. The larger
source differences concern tails outside the published curves. A new digitization
does not establish why the rendering differs from real Astia.

All five numerical checks pass. Eight RAW files from the directory specified by
the user give finite output. Their mean absolute before/after differences are
0.82 to 1.37 of an 8-bit display code value. These are differences between two
simulations, not errors against real film. User review remains open.

## 2. Inputs and source rights

- Manufacturer sheet: [FUJICHROME ASTIA 100F Professional RAP100F](https://125px.com/docs/film/fuji/astia_100f_datasheet.pdf),
  Ref. No. AF3-149E, edition code EIGI-03.11-HB, retrieved 2026-11-10.
  SHA-256: `a3ed5826d934743b91d750a7ce6c79041c8b3ba0b1afc05ff3cf0b8d175e0809`.
  The publisher states no redistribution license. The PDF and page renders stay
  in `build/tmp/p18_astia/`. The [source manifest](../../scripts/poc/p18_astia_digitization/sources.json)
  records the edition and use.
- Earlier profile: `profiles/fuji_astia_100f.json` at
  `34415812978f70d3fccfbe8e911b659d1dcabeb4`, from Fotufilm at
  `6b45c802567ce0dc7b9a68578f2a25ee504a6bf6`. Attribution: Fotufilm,
  <https://fotufilm.com>, profiles by MUAStudio Inc., CC BY-SA 4.0.
  It is comparison data only in P18. Its license remains applicable in history.
- Existing P0 CIE and Status A data and P1/P2 spectral input tables. Their source
  notices remain applicable. P18 does not replace the spectral reconstruction.
- Photo review: eight RAW files in
  `D:/Projects/pu-erh_lab/alcedo_studio/tests/resources/sample_images/raw/cc sa 4.0`.
  The user selected this directory after rejecting the first examples as
  unrepresentative. The folder name is not an independent license audit.
  No photograph, decoded array, thumbnail or rendered image is committed.

The new extraction code and lab annotations are GPL-3.0-only. Manufacturer data
rights remain with Fujifilm. This is a new digitization, not a change of license
for the earlier Fotufilm file.

## 3. Extraction and quantities

`digitize_astia.py` checks the PDF hash, then reads the page's stroked cubic
Bezier paths with PyMuPDF. Labels follow the printed strokes and legends. The
script evaluates each segment at 256 subdivisions in float64. It also evaluates
128 subdivisions to check convergence, with a maximum difference of 0.001 in
the chart's output unit. It does not use image tracing or fit a colour chart.

Each axis uses piecewise interpolation through the actual printed grid lines.
The single affine fit of the MTF grid differs from the drawn grid by up to about
0.652 PDF points. Piecewise calibration follows the drawn coordinates instead.
Each fixed axis knot must match a line in the hash-checked PDF within 0.002 pt.
These are coordinate checks, not a measure of manufacturer measurement accuracy.

| Chart, page 8 | Conditions and units | Profile samples |
| --- | --- | --- |
| 20: characteristic | Daylight, 1/50 s; E-6/CR-56; Fuji FAD-30S Status A; log10 H in lux-seconds, instrument density | R/G/B, -3.39 to 1.00, step 0.01 |
| 21: spectral sensitivity | E-6/CR-56; Fuji FAD-30S Status A; criterion 1.0 above D-min; log sensitivity, reciprocal exposure in J/cm^2 as printed | R layer 550-683 nm; G 480-599 nm; B 396-519 nm; step 1 nm |
| 22: MTF | Daylight; E-6/CR-56; cycles/mm and response, percent divided by 100 | One curve, 1-100 cycles/mm, step 1 |
| 23: spectral dye density | Separated light; E-6/CR-56; spectral diffuse density | Cyan 395-710 nm; magenta 395-711 nm; yellow 397-711 nm; step 1 nm |

The profile grid stays inside each drawn path. Axis coordinates can extend
beyond a labeled tick using its edge interval; this does not extend a film curve.
Published dye peaks remain at their drawn amplitudes, approximately 1. They are
not renormalized. An instrument density is not an isolated dye amount.

The sheet defines reciprocal J/cm^2. The profile retains its printed log values;
the reference evaluator multiplies linear sensitivity by 1e-7 for cm^2/erg.
This common scale does not change the existing D55 layer anchor. Its conversion
is checked with the same profile expressed directly in cm^2/erg. The unanchored
grey placement is about -24.3 stops in this literal unit interpretation. The
printed level therefore does not validate an absolute box-speed calibration;
the existing D55 anchor is still required. No new neutralization is fitted.

## 4. Inferred fields and curve ends

- The existing reversal running-minimum rule removes a rise of at most 0.0044
  density near the drawn minimum. Extraction itself has no smoothing; this
  later monotonic adjustment is stated separately in the profile.
- The sheet has no D-min spectrum. The existing zero spectral base remains an
  inference. Status A D-min comes from the characteristic curves.
- The midscale neutral spectrum is the sum of the three published dye curves,
  an existing inferred field. It is not a measured neutral spectrum.
- Sensitivity is zero outside its published domain in the existing evaluator.
  This is a model boundary rule, not a claim that real sensitivity becomes zero.
- The viewer retains its existing `gaussian_tail` extension for dye densities.
  It uses the spectral_film_lut method already attributed in the code and
  notices: endpoint value and slope over 10 nm, constants 30 and 0.75. The
  reference evaluator's separate explicit `hold` option is unchanged.
- The reversal characteristic evaluator holds each curve's endpoint beyond its
  domain. Removing old extrapolated points from the file does not remove this
  existing execution rule.
- One published MTF is used for all three layers by the existing P9 fit. This
  does not measure layer-specific optics or colour interimage effects.

No stock correction matrix, hue warp, new cast control or other stock's values
are added.

## 5. Source comparison

Run: `check_astia.py --previous-profile build/tmp/p18_astia/previous_profile.json`.
Results: [checks.json](../../results/p18_astia_digitization/checks.json).
The RMS values below use 401 positions on the common domain, without scaling.
Sensitivity comparisons use the printed log coordinates, before unit conversion.

| Quantity | Red / cyan | Green / magenta | Blue / yellow |
| --- | --- | --- | --- |
| Characteristic RMS, density | 0.0076 | 0.0086 | 0.0088 |
| Sensitivity RMS, log10 | 0.0072 | 0.0140 | 0.0270 |
| Dye RMS, spectral density | 0.0007 | 0.0009 | 0.0009 |

The largest blue-layer sensitivity difference on common support is 0.2104 log10,
near its short-wavelength edge. The old sensitivity domains were 525-705,
455-625 and 380-545 nm. They contain tails below the drawn endpoints. Old dye
curves cover 380-780 nm, including a held cyan tail past the drawn endpoint.
The old characteristic domain is -9.87 to 8.62 log H. The P9 import removed a
fixed count of endpoint samples, which did not restrict it to the source domain.
The new file separates published points from the runtime extension rules.

Local figure: `build/tmp/p18_astia/curve_comparison.png`. Solid curves are P18;
dashed curves are the earlier Fotufilm adaptation. The source page image and
raw path nodes remain next to it. The [commands](../../scripts/poc/p18_astia_digitization/README.md)
reproduce these files.

## 6. Optical fit and numerical verification

Run: `fit_reversal_physics.py --film fuji_astia_100f`. The other four films are
preserved. The existing fit gives 3.98 micrometres of spread for each layer,
boost 1.0, and image inhibition 0.0 at the existing fixed diffusion length.
The largest MTF RMS residual is 0.0454 response. No fit-accuracy acceptance
threshold was set for this descriptive fit. It is not a recovered HTILE model.

Run: `check_astia.py`, with the P9 numerical limits set before comparison.

| Behaviour | Result | Acceptance limit |
| --- | --- | --- |
| Neutral ramp reproduces published Status A curves | Largest difference 0.00053 density | 0.01 |
| Clear film maps to display white | Largest linear RGB difference 5.92e-8 | 1e-6 |
| 65^3 table vs float64 spectral integral, 20,000 random records | Largest 0.9221; p99.9 0.2374 of an 8-bit code value | 1.0; 0.25 |
| Extreme AP1 inputs and hue sweeps | Finite output, within 0-1 | Both required |
| J-to-erg sensitivity conversion, projected integration in both cases | Relative difference 1.01e-15 | 1e-12 |

Maximum extraction/resampling differences: characteristic 0.000110 density,
sensitivity 0.002174 log10, dye density 0.000210, MTF 0.001225 response. Their
limits were 0.002, 0.01, 0.002 and 0.002 respectively. The 128/256 cubic
sampling comparison is at most 0.000136, below 0.001. Full evidence is in
[digitization.json](../../results/p18_astia_digitization/digitization.json).

The host works on radiometric energy, with the existing 360-840 nm, 1 nm
projected integration grid and a 0.1 nm fine grid. The spectral reference is
float64; image input and the existing accelerated image path are float32.
No GPU job runs. Machine: Windows, Intel Core i7-12700H, 31.8 GB RAM; Python
version and OS are recorded in checks.json. GPU memory was not measured because
no GPU was used. There is no full spectral image allocation.

## 7. Requested photo review

Run: `render_astia_review.py --previous-profile build/tmp/p18_astia/previous_profile.json`.
Results: [requested_photos.json](../../results/p18_astia_digitization/requested_photos.json).
The eight scenes were selected from embedded previews in the exact directory
specified by the user. The comparison images are rendered from decoded RAW,
not from those previews. The P6 decoder uses camera white balance, linear XYZ,
no auto brightness, then AP1. Its existing half-size decode is used only where
the result still exceeds the chosen 2048-pixel long edge; actual dimensions and
the decode rule are recorded for each file.

Both sides use the same AP1 input, the P9 light table, D55 reference scene light,
and no extra exposure, contrast or saturation adjustment. The old side uses the
old profile with its original absence of fitted spread. The new side uses P18
and its MTF fit. The comparison therefore measures the combined data and optical
fit update, not digitization alone.

| Local name | Source RAW | Content | Mean absolute difference, 8-bit code |
| --- | --- | --- | --- |
| ruins | `2026-06-02_16-20-20_-_Z6P_3536.NEF` | Ruins, green foliage, flowers, blue sky | 1.24 |
| aircraft | `bazdesh - pixls.us.RAF` | Red, yellow and blue aircraft, grass, sky | 1.20 |
| boats | `IMG_9830.CR2` | Red/blue boats, white hulls, cyan water | 0.82 |
| cat | `mino - pixls.us - 1.ARW` | Fur and sunlit foliage | 1.13 |
| mountains | `mino - pixls.us - 3.ARW` | Snow, mountains, lake and blue sky | 1.30 |
| shop | `streetfighter - pixls.us.ARW` | Flowers, many colours and window reflections | 1.18 |
| red_rock | `LaurentFromSF - pixls.us.CR2` | Orange-red rock, pale sky and deep shadows | 1.23 |
| forest | `bestman8 - pixls.us.ARW` | Forest, backlight and deep shadows | 1.37 |

All eight renders are finite and within 0-1. The largest pixel difference is
21.42 code values on the forest image. This includes the added spatial spread;
it is not a colour-accuracy score. The earlier four-photo diagnostic remains in
checks.json as numerical evidence, but it is superseded for visual review.

Local outputs: `build/tmp/p18_astia/requested_review/all_p18.jpg`, eight
`*_comparison.jpg` sheets (left old, right new), and full-size `*_previous.jpg`
and `*_p18.jpg` images. No real Astia exposure of these scenes was supplied.
An agent observation from the displayed sheets: the broad appearance is similar
before and after; changes are small. This is not user acceptance.

## 8. Recommendation and open items

Use the new profile as the lab source data: its origin, domains, units and MTF
are explicit and reproducible. The P9 importer now calls this extraction, so a
later profile import does not restore the Fotufilm adaptation.

The sheet describes MCCL green/red colour-correction layers and HTILE on page 7.
It gives no numerical spectral responses or exposure-dependent cross-layer
coefficients for those mechanisms. Three sensitivity curves, three dye curves
and a neutral characteristic ramp do not identify that full behaviour. This is
a concrete model-data limit; the descriptions are not converted into invented
coefficients. The MTF fit does not supply the missing colour interaction data.

Remaining work: user review of these new scenes; matched real-film evidence or
additional physical data to constrain the source of the reported appearance
gap; and a separate production resource update if selected. No Alcedo Studio
resource build, GPU backend check, commit or push is part of this run.
