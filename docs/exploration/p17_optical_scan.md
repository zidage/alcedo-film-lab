# P17: optical dye separation and a shared spectral scan decoder

Date: 2026-11-08 local; source retrieval and measurements on 2026-11-09 UTC.

## 1. Question and result

After P16, the user asked for a method based on optics and a common additional
model, and asked whether better data for each film could address the remaining
colour response. AP1 remains the input and output coordinate system.

P17 implements an optical scan prototype. It separates the contribution of the
three dyes, inverts their optical densities with one set of slopes per medium,
and uses a common spectral response model to form a positive image. A positive
spectrum is integrated against the CIE observer before conversion to AP1.
No hue targets, colour chart, or per-stock colour correction is fitted.

In the D55 hue sweep, Ektar's orange-yellow mean change at the middle exposure
moves from -10.36 degrees to -1.87 degrees relative to the same OpenDRT digital
reference. At -3 stops it moves from -11.80 to +1.97 degrees. At +3 stops it
remains about -17.25 degrees. This is a partial improvement with an explicit
model, not a complete repair of response through exposure.

The separated-density linear comparison and the spectral decoder are close on
the moderate-chroma sweep. The new spectral solve is not, by itself, the main
source of the improvement. Much of the change comes from assigning the colour
axes a shared optical meaning. The photo review is recorded below.

## 2. Sources and data audit

Sources are downloaded by `scripts/poc/p17_optical_scan/fetch_sources.py`.
The local manifest in `build/tmp/p17_optical_scan/sources/sources.json` records
URLs, retrieval times, editions, pages, licences, and SHA-256 hashes. PDFs stay
local. No external code or new stock curves are imported in P17.

| Source | Use and limit |
| --- | --- |
| [Sharma, Targetless Scanner Color Calibration, JIST 44(4), 301--307, 2000](https://hajim.rochester.edu/ece/sites/gsharma/papers/ntargcaljist00.pdf), pp. 301--303 | Beer--Bouger material model and the nonlinear relation between scanner readings and material colour. This supports the forward/inverse optical structure. P17 does not copy its PCA model or calibration code. |
| [Sutter et al., Generalized Maximum Entropy Estimation, JMLR 20(138), 2019](https://www.jmlr.org/papers/v20/17-486.html), pp. 1--3 | Relative entropy as a selection rule for underdetermined moment constraints. P17 derives its own finite-grid exponential representation and Newton solver. It does not use the paper's approximation algorithm. |
| [Kodak E-4046, Revised 1/25](https://www.kodakprofessional.com/sites/default/files/2025-07/e4046.pdf), p. 4 | Ektar characteristic curves, criterion spectral sensitivities, and one midscale neutral and D-min spectrum. There are no three isolated dye spectra in this sheet. The existing profile is not redigitized. |
| [Kodak ECN-2 Module 7, copyright 2020](https://www.kodak.com/content/products-brochures/Film/Processing-KODAK-Motion-Picture-Films-Module-7.pdf), printed p. 7-3 | Describes residual coloured couplers and their masks. This is mechanism evidence for Kodak negatives, not Ektar parameter data. |

The SHA-256 values are:

- Sharma: `1e59b76f583d7bf0d54115b992c3c0909490f4bbe9c6caa5f36d4494d81d1aec`.
- Sutter et al.: `789dc6795fd1b5953a96d4924c97aae7fba8a6ba9a849f1e271d6af28447d851`.
- Kodak E-4046: `38a41d47ad006cd563793033f83c8f9ef6cdd3c8300695c31facfc71d368f8db`.
- Kodak ECN-2 Module 7: `c69859190bb3c87fd7ce8534a3fead21dab4c0d2ff0e43a89615d2d848f0e857`.

The catalogue has 30 negatives. Eleven profiles contain three isolated-dye
curve fields; 19 do not. Field availability does not establish absolute dye
calibration or a complete stock model. Ektar has only `midscale_neutral` and
`minimum_density` in this part of its profile. Its current three dyes are the
inferred band split already used by P6. The profile audit records the source
document, curve fields, and profile hash for every catalogue negative.

The earlier source measurements do not identify all model terms. A neutral
spectral density constrains a sum of dyes; neutral Status M curves constrain
three instrument readings as exposure changes. Neither is a direct reading of
the amount of one isolated dye. A sensitivity curve at one criterion density
does not specify all exposure-dependent layer response or development coupling.

There is also a material-model limit. Kodak's ECN-2 description explains that
residual coloured couplers compensate unwanted absorption as image dyes form.
Their remaining concentration changes with development. An effective
incremental density basis can therefore include a loss of coupler absorption,
as well as a gain of image-dye absorption. A fixed D-min plus three positive
band-split dyes does not explicitly represent that process. This is a reason
to measure spectral change with separate exposures; it is not a demonstrated
cause or measured magnitude of the Ektar response in P17.

## 3. Model

### 3.1 Read material amounts, rather than name scanner channels AP1

The unchanged negative model produces dye amounts `a_j` and spectral density:

```text
D(lambda) = D_base(lambda) + sum_j a_j d_j(lambda)
I_i = sum_lambda W_i(lambda) 10^(-D(lambda)) / sum_lambda W_i(lambda)
```

Scanner weights `W_i` include the scanner light and Gaussian sensor band.
Their integral is nonlinear in dye amounts. Density channels cannot in general
be separated by one fixed matrix after exponentiation.

In a real scan, known dye spectra and scanner responses can be used to solve
for `a`. In this simulator `a` is already available, so P17 reads that record.
The study independently solves the nonlinear scanner inverse for 24 random
amount triplets per tested stock and checks that it recovers the same amounts.
This is ideal material decoding. Scanner noise, stray light, and scanner styles
are not included. A known forward model does not make its inferred dyes true
measurements of the commercial stock.

### 3.2 Use optical density coordinates and one inversion per medium

For each dye, compute its mean optical density under its own scanner band:

```text
s_j = sum_lambda W_j(lambda) d_j(lambda) / sum_lambda W_j(lambda)
U_j = a_j s_j
gamma_j = mean_stock [U_j(grey .36) - U_j(grey .09)] / [2 log10(2)]
p_j = .18 * 10^[(U_j - U_j,aim) / gamma_j]
p_j,black = .18 * 10^[-U_j,aim / gamma_j]
p'_j = .18 * (p_j - p_j,black) / (.18 - p_j,black)
```

`U` is an additive isolated-dye optical-density coordinate. It is not a Status M
reading or the density of band-integrated transmission. Its definition is
invariant to a reciprocal rescaling of a dye basis and its amount. The scanner
bands are the existing inferred 650/545/450 nm bands, FWHM 40 nm, halogen light.

The pools are the existing P14 photo and cine pools. Gamma and the receiver
response are common to every stock of a medium. Only the stock's material
spectra and balance-grey aim enter its own values. The stock's characteristic
curve, crossover, sensitivities, and development remain in the negative. There
is no inverse of the individual stock's characteristic curve. The black and
the balance-grey are fixed material anchors, with no frame statistic.

### 3.3 Infer a positive spectrum from the common layer responses

Let `Wbar_i(lambda)` be the average normalised sensitivity-weighted balance
light of the medium pool, as in P14. It is a virtual common optical receiver,
not a measurement of a commercial scanner. Separate intensity from shape:

```text
ell = mean_i p'_i
t_i = p'_i / ell
min_r sum_lambda w(lambda) [r log(r) - r + 1]
subject to sum_lambda Wbar_i(lambda) r(lambda) = t_i, r >= 0
L_positive(lambda) = ell * D55(lambda) * r(lambda)
```

`w` is D55 normalised by its node sum. The finite-grid dual has
`r = exp(sum_j theta_j b_j(lambda))`, where `b_j` is proportional to
`Wbar_j / w`. Newton iterations with an Armijo line search solve the three
moment equations. At wavelengths where D55 and all responses are exactly zero,
the unused basis value is defined as zero. All 481 wavelength nodes remain.
The all-zero input has the exact zero-radiance solution.

This is an inferred positive emission stimulus, with no reflectance upper
bound of one. It does not claim to recover the original scene spectrum.
Its intensity scaling is homogeneous: doubling all three positive responses
doubles the positive radiance and XYZ before display.

Some positive channel ratios have no spectrum under the virtual receiver.
The method defines its response domain before solving: in the normalised
sensor simplex, compress rays from the neutral toward the convex hull of the
spectral response. Compression starts at 80% of the radial boundary and tends
to a 0.1% inset. Counts and largest relative response changes are returned.
This is an inferred domain rule, not hidden solver recovery or stock data.

Finally, integrate with the existing CIE 1931 observer weights, adapt the D55
white to the AP1 white, and convert XYZ to AP1. The same OpenDRT follows. AP1
does not enter the spectral inverse as a guessed set of scanner primaries.

## 4. Measurement method and limits set before the run

Run the commands in [the script README](../../scripts/poc/p17_optical_scan/README.md).
The study uses the same Oklab sweep as P16: L 0.62, C 0.02/0.05/0.08,
360 hues at 1 degree intervals, scene exposure offsets -3/0/+3, and one neutral
per row. Default product grade remains +1.5 stops, contrast 15, saturation 1.
The synthetic scene light is D55. Stocks are Ektar 100, Portra 400, Gold 200,
and 5207. As in P16, rows have no image-plane effects. The film's point
development still runs. The photo run uses the image-plane negative model.

Comparisons:

1. `current`: current P14 channel interpretation.
2. `shared_matrix`: P16's existing common-medium primaries comparison.
3. `separated_linear`: separated optical-density inversion, then that matrix.
4. `optical_spectral`: separated inversion and the new positive spectral solve.

The diagnostic matrices keep the existing counted AP1-negative clamp. The
spectral candidate passes its integrated AP1 values to OpenDRT and records
negative AP1 counts. These are coordinate values; a non-negative physical
spectrum need not be inside an RGB primary triangle.

| Numerical behaviour | Comparison | Limit |
| --- | --- | --- |
| Scanner inverse | Largest density residual | 1e-8 density |
| Scanner inverse | Largest recovered amount difference | 1e-6 amount units |
| Balance grey | Largest AP1 difference from .18 | 1e-9 |
| Clear base | Largest absolute AP1 | 1e-12 |
| Exposure homogeneity | Relative error after doubling all responses | 1e-8 |
| Spectral moments | Largest relative response residual | 2e-7 |
| Batch independence | Largest sRGB code difference, one versus three samples per solve | 1e-6 |
| Positive spectrum | Negative radiance | None allowed |

Solves use float64 on the full 360--840 nm grid at 1 nm. XYZ uses the existing
projected CIE integration weights. Optical band means and entropy use their
stated node-weighted sums. Densities are dimensionless base-10 logs, dye
amounts have the existing relative basis units, and positive radiance is in
relative energy units. No photon-count interpretation or new absolute exposure
calibration is added. The product grade, P6 image kernels, and OCIO OpenDRT
retain their existing precision. A non-finite value or failed solve stops.

Angles below output/reference Oklab C 0.005 are omitted from the sector means
and angle plot. They remain in the saved display arrays. Zero hue change from
digital is an explanatory reference, not a look acceptance target.
At high exposure, different methods can retain different valid hue subsets;
their sector means must be read with that limitation and the colour sweep.

## 5. Measured sweeps and numerical checks

The four-stock sweep and checks are in `results/p17_optical_scan/study.json`.
The following sector means refer to Ektar at input C 0.08:

| Method | Orange-yellow -3 / 0 / +3 stops | Blue-violet -3 / 0 / +3 stops |
| --- | --- | --- |
| Current | -11.80 / -10.36 / -17.17 degrees | -14.81 / -15.68 / -1.67 degrees |
| Shared matrix | +0.75 / +2.40 / -7.72 | -3.19 / +1.30 / +13.76 |
| Separated linear | +2.77 / -0.65 / -15.85 | -5.21 / +2.39 / +16.23 |
| Optical spectral | +1.97 / -1.87 / -17.25 | -5.35 / +2.08 / +16.38 |

The shared spectral receiver substantially changes the problematic middle
exposure response, but residual changes remain and high exposure is not fixed.
The close linear/spectral results show that a more elaborate spectral solve
must be justified by its behaviour at stronger colours and response boundaries,
not by calling it more physical.

The same equations also change the other stocks. At the middle exposure,
Portra's orange-yellow mean changes from -9.71 to +0.86 degrees, Gold's from
-6.03 to +7.35, and 5207's from -5.96 to +8.22. This is a shared interpretation,
not a universal reduction of every stock's distance from digital. These stock
changes need visual judgement; they are not automatically faults or costs.

Across the four synthetic stocks, all numerical checks pass. The largest
recovered-amount error is below 4.65e-13 and the largest scanner-density
residual is below 4.20e-13. Grey error is below 1.4e-16 AP1, black is exactly
zero, and the tested exposure-homogeneity error is zero. The largest sweep
moment residual is below 2e-7. Ektar needs at most seven Newton iterations;
the other three need at most six. There is no negative AP1 in these sweeps.

Only seven of Ektar's 3,249 sweep points enter the defined sensor compression,
with maximum relative response change about 0.000224. The other stocks have
zero points in that region. Thus boundary compression does not explain the
large middle-exposure change. Positive spectral shapes remain non-negative.

An initial implementation stopped on a `0/0` basis division where D55 has
zero energy outside its support. The correction explicitly defines the
unused basis there as zero after checking that all sensor responses are zero.
This changes no grid, precision, material, or solver. No failed run is counted
as a numerical pass.

## 6. Photo review and cost

The photo command selects four private RAWs: `P1031513.RW2` (people at an
outdoor market), `se357.cr2`, `se274.dng`, and `P1031516.RW2` (night).
Ektar and Portra run with current and optical spectral rendering, As Shot
scene light, auto colour off, the same product grade, and 2048 pixels on the
long edge. The settings, negative-stage counts, solver residuals, compression
counts, time, and decode details stay in the local photo record. Photographs
and derivatives are not committed.

The actual third photo, `se274`, is a coloured-light studio portrait, not a
foliage scene. Foliage is not covered by this four-photo set.

The first inspected Ektar pair, `P1031513`, shows less red skin and a shift of
the denim from cyan toward blue. Lamps and brick retain a warm appearance.
This is a reviewer observation, not user acceptance or a match to real film.
In `se357`, the sky moves from cyan toward blue and the sand from red-orange
toward yellow-brown. This gives a more restrained relation between the sky,
sand, and wood in this comparison. The Portra and Ektar portrait results still
differ, but the change is shared rather than specific to Ektar.
All four photo groups complete: 16 individual photo outputs, comprising two
stocks and two methods per photo, plus four labelled comparison sheets. There
are no non-finite outputs or characteristic-curve endpoint overruns in this
photo run. Every spectral moment solve stays below the predeclared relative
error limit of 2e-7. The full local record is
`build/tmp/p17_optical_scan/photo_records.json`.

In the Ektar `P1031516` pair, warm tent lighting remains, while the red weight
of the pavement and supports is lower and the sky moves from cyan toward blue.
Deep silhouettes remain deep. This supports the direction for these selected
images, but it does not establish a generally better night rendering.

In `se274`, the cyan-lit face and magenta side light remain separated, while
the backdrop has a stronger blue-purple separation. No measured light spectra
or film reference establish which interpretation is more accurate. The
defined sensor-domain compression affects 383,871 of 2,801,664 Ektar pixels
(about 13.70%) and 347,197 Portra pixels (about 12.39%). It is therefore an
active modelling choice on this image. At most 17 Newton iterations are used;
the relative moment residual remains below 2e-7 for both stocks.

The relative response-change statistic uses a denominator floor of 1e-30.
If a requested layer response is zero, this statistic can be extremely large;
it is not a useful perceptual distance. The compression count and rendered
image remain the relevant evidence for those boundary samples. Some spectral
shapes reach numerical zero, and a small number of integrated colours are
outside the AP1 primary triangle. These counts are retained in the photo record.

| Photo | As Shot light | Group time | Ektar / Portra compressed pixels |
| --- | --- | ---: | ---: |
| P1031513 | CCT5655 | 354.98 s | 25,834 / 16,942 of 2,795,520 |
| se357 | CCT5979 | 375.39 s | 1,243 / 1,091 of 2,793,472 |
| se274 | CCT6967 | 550.24 s | 383,871 / 347,197 of 2,801,664 |
| P1031516 | CCT6588 | 350.92 s | 127,494 / 102,907 of 2,795,520 |

Machine: Intel Core i7-12700H, Windows 11, 31.8 GB RAM, one CPU thread and no
GPU use. The combined checks, sweeps, photo run, and output take 1,646.65 s
(27.44 minutes). Process peak working set is 1,749,684,224 bytes (1,668.63 MiB).
These are CPU reference costs, not a product performance claim. The largest
sample batch has 1024 by 481 float64 spectral values, 3,940,352 bytes per
spectral array. A complete 2,795,520-pixel spectral array would be
10,757,160,960 bytes and is not allocated.

The run's numerical code hashes match the final `optical_scan.py` and
`run_optical_study.py`. `results/p17_optical_scan/source_versions.json` also
records the repository revision and source hashes. The revision is
`a3356a83fd83689aafc14240402e2f50d98d4e7b`, with local P16/P17 additions.

## 7. What additional film data would resolve

The separate audit command constructs two non-negative Ektar dye sets on the
common published 401--684 nm domain. It transfers
`0.4*C*M/(C+M)` from one inferred dye to the other, with no source extrapolation.
Both sets have the same middle-neutral spectral sum within 2.23e-16 density.
At unequal amounts `[1.5, .5, 1]`, their spectral densities differ by up to
0.05295 and their transmittances by up to 0.01569. The command and values are
in `audit_dye_ambiguity.py` and `results/p17_optical_scan/dye_ambiguity.json`.
This holds the one middle-neutral spectrum; it does not claim to hold every
Status M curve. It directly demonstrates the information missing from that
single spectral measurement.

Useful per-stock additions, in order of what they identify:

| Additional measurement | What it constrains |
| --- | --- |
| Base plus several neutral spectral-density steps, with processing conditions | Spectral base, exposure dependence, and whether one fixed three-dye basis is adequate |
| Calibrated R/G/B separate exposures and two-colour mixtures, measured spectrally | Individual dye contributions, side absorption, and combinations not identified by a neutral sum |
| Spectral change of coloured couplers as each layer develops | Distinguishes fixed film base from image-dependent mask absorption; tests whether effective dye increments need negative side lobes |
| Independent small RGB exposure changes on several neutral and coloured backgrounds | The local layer-response Jacobian and development interaction as exposure changes |
| Layer sensitivity at several density criteria and exposure durations | Whether the single-criterion spectral curves describe the operating range |
| Scanner lamp and sensor spectra, dark/flare response, and known processing of the scan | Which changes belong to the film and which belong to scan acquisition/rendering |

A denser digitization of the existing neutral chart does not supply those
independent measurements. A manufacturer's neutral curves also include its
standard development; a new interaction model must preserve those curves
instead of adding the standard-process effect twice. Published patent or
related-stock values can be tested only with their actual provenance.

## 8. Recommendation and open items

The shared optical decoder is an implemented way to fill a modelling gap
without changing AP1 or fitting Ektar-specific hue offsets. Its shared response,
entropy prior, density slopes, and response-domain rule are explicit inferred
model choices. This is consistent with the user's goal of perceptual coherence
within one framework.

The evidence does not isolate every remaining colour change to missing film
data. The high-exposure results still include stock curves, inferred dye
separation, development, and display response. More data can constrain those
parts, but a source-faithful negative alone does not define a pleasing scan.

Only four stocks receive hue/numerical measurements and two receive the photo
review. The 30-stock audit is data availability, not renderer validation for
all 30. GPU execution, product performance, noisy real-scanner inversion,
grain, and matching actual Ektar scans are not measured. No viewer default,
profile, production resource, or Alcedo Studio code is changed by P17.
