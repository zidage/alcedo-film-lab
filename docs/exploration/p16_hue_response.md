# P16: Ektar 100 hue response in Negative Scan

Date: 2026-11-08 (local). Source retrieval and run took place on 2026-11-09 UTC.

## 1. Question and result

The user reports that Ektar 100 is too red in some images with the default
Negative Scan controls. Does a hue sweep show a negative hue rotation, and
which part of the model causes the response?

The sweep reproduces a redward change in the orange-yellow region. Its size
depends on hue, exposure, and chroma. The response also has positive hue changes
in other regions. A fixed rotation does not describe the result.

The strongest controlled comparison is the interpretation of the positive scan
channels as colour. The current default treats those channels as linear AP1.
The existing P14 shared medium primaries comparison removes much of the
orange-yellow change at the middle exposure. Removing development inhibition
or black subtraction has a much smaller effect there. The colour change is
already present before OpenDRT. These measurements support work on the scan
colour interpretation, but do not select a finished rendering model.

The other photo stocks share much of this response. This is evidence of a
common model issue to investigate, rather than evidence for a correction fitted
only to Ektar. No viewer default or stock profile is changed in P16.

## 2. Inputs and sources

- Current local P6/P14 implementation, stock character 1, scanner bands at
  650/545/450 nm, FWHM 40 nm, halogen scanner light, generic photo-medium gamma,
  automatic colour off, black share 1, and channel primaries.
- The default input grade: exposure +1.5 stops, contrast 15, saturation 1.
  A second run sets the grade to exposure 0, contrast 0, saturation 1.
- Four stocks: Ektar 100, Portra 400, Gold 200, and C200. Input profile SHA-256
  values and all controls are in the result JSON. The original profile sources
  and licences remain those stated in the profiles and third-party notices.
- The scene light is D55 (`daylight`). The viewer default is As Shot; a synthetic
  input has no camera white. D55 is an explicit test condition, not an estimate
  of the light of a particular user photo.
- Oklab equations and linear sRGB constants: [Bjorn Ottosson's original
  description](https://bottosson.github.io/posts/oklab/), implementation revised
  2021-01-25. The implementation is public domain as stated on that page.
  The page stays local under `build/tmp/p16_hue_response/sources/`. Its manifest
  records URL, retrieval time, edition, method, licence, and SHA-256
  `763738fd931b6d3feea3d91b61db5d40028758c3e228d11748f6b00ad1df7cf7`.

## 3. Method and numerical criteria

The input has Oklab L = 0.62, C = 0.02/0.05/0.08, and hue 0 to 359 degrees
in 1 degree steps. All base ring colours are inside linear sRGB without a clamp.
They are converted to linear AP1 with Bradford adaptation from D65 to the AP1
white. Scene exposure offsets -3, 0, and +3 stops are applied before the product
grade. Each of the nine rows includes a neutral of the same input lightness.
Each stock and grade thus has 3,249 input points.

Rows are point tests. They have no image-plane spread, halation, adjacency, or
enlarger flare; the existing ramp rule disables these when a dimension is less
than 16 pixels. Development inhibition remains active in its point form. This
does not measure colour at photo edges or the spatial two-step approximation.

The host layer exposure, development, dye density, and direct scanner integral
use float64. Reconstruction uses the existing model tables. The scanner sums
relative radiometric energy on the current 360--840 nm, 1 nm grid, restricted to
the support of its bands, with the same quadrature weights as P14. Layer exposure
is relative to the model's criterion exposure; scanner density is a dimensionless
base-10 log ratio. Oklab, RGB, and dye-record coordinates are unitless. No absolute
lux-second calibration or photon-count experiment is added. The product grade
and OCIO OpenDRT retain their existing float32 execution.

Before the run, numerical limits were set to:

| Check | Comparison rule | Limit |
| --- | --- | --- |
| Oklab round trip | Largest absolute coordinate error | 1e-12 |
| Scanner table | Largest density difference from the direct 1 nm integral | 0.002 |
| Current viewer | Largest sRGB code difference from the host point result | 0.002 |
| Finite values | Every saved stage has finite values | Required |

Display hue change means the signed Oklab angle difference from the same graded
input through the same OpenDRT. This keeps OpenDRT's own input response in the
comparison. The before-display plot instead uses the graded AP1 input converted
to linear sRGB as its reference. A discontinuity at +/-180 degrees is an angle
wrap, not a colour discontinuity.

An additional analysis rule excludes angles when either display colour has
Oklab C below 0.005 from stock plots and sector means. This rule was set before
the final run. Full raw angles remain in the saved arrays and CSV. Stage plots
and the chroma plot retain raw angles. Low-chroma highlights must not be judged
from an angle alone.

The comparisons change one operation at a time: inhibition scale 0, black
share 0, or the existing P14 shared photo-medium primaries matrix. They are
specified diagnostic interventions, not alternate execution after a failure.
The matrix comes from the pool sensitivities with row sums constrained to 1;
it is the same for every photo stock and is not fitted to this sweep. It is
still an approximate interpretation: it uses film layer sensitivities, not a
complete inverse of film development and scanner response.

## 4. Measured results

Run command:

```powershell
& build/tmp/p6/venv/Scripts/python.exe -I scripts/poc/p16_hue_response/hue_response.py
```

Results: `results/p16_hue_response/summary.json`,
`results/p16_hue_response/hue_response.csv`, and the full local stage arrays.

At scene exposure offset 0 and input C = 0.08, the sector means are:

| Ektar comparison | Orange-yellow input h 20--100 | Blue-violet input h 220--290 |
| --- | ---: | ---: |
| Current defaults | -10.36 degrees | -15.68 degrees |
| Inhibition off | -8.77 degrees | -13.78 degrees |
| Black subtraction off | -11.08 degrees | -15.06 degrees |
| Shared medium primaries | +2.40 degrees | +1.30 degrees |

For individual samples at this exposure and chroma, current Ektar changes hue
by about -12.2 degrees at input h 60, -22.7 degrees at h 280, and +12.8 degrees
at h 320, relative to the same OpenDRT reference. Yellow moves toward orange;
part of the purple-magenta range moves toward red. The blue-violet change has
another direction in colour appearance. Calling the whole ring a negative
rotation hides these differences.

The neutral at scene exposure offset 0 displays at Oklab
`[0.77177, -0.00097, -0.00369]` (C about 0.00382). Subtracting the neutral a,b
vector for analysis leaves the signed mean change over the full C = 0.08 ring
near -3.27 degrees, compared with -3.29 degrees for raw display angles. This
is not a render correction. It shows that a common red offset of the neutral
is not a sufficient explanation of the colour response at this exposure.

The default Ektar orange-yellow sector means at -3/0/+3 scene stops are
-11.80/-10.36/-17.17 degrees. With the neutral input grade they are
-14.94/-13.23/-13.22 degrees. The default input grade changes the operating
region of the film; it is not sufficient to explain the response.

At the middle exposure, the current orange-yellow sector means of Portra 400,
Gold 200, and C200 are -9.71, -6.03, and -0.83 degrees. The same shared primaries
comparison moves them to +3.35, +7.60, and +11.72 degrees. This is useful causal
evidence, but also shows why that matrix is not selected as the final rendering:
it can overcorrect some regions or stocks. Ektar's orange-yellow sector at +3
stops still averages -7.72 degrees with it, and its blue-violet sector averages
+13.76 degrees over samples that meet the chroma rule. A shared matrix alone
does not establish consistent response across exposures.

Numerical results: Oklab round-trip error is below 1e-12; largest scanner-table
difference is 1.63e-5 density or less; largest host-to-viewer difference is
5.99e-5 sRGB code or less. All saved stages are finite. There is no sample
above a characteristic-curve endpoint for Ektar, Portra, or Gold. C200 has 2,650
channel exposures above curve endpoints in the +3-stop rows with the default input grade; the
existing evaluator holds the last curve value. These samples must not be used
to infer unconstrained C200 highlight colour. No positive-channel value is below
zero after the black operation in these runs. HDR values outside display sRGB occur
before OpenDRT; they are not silently clipped by this diagnostic.

## 5. Figures, machine, and cost

The run makes these local figures again:

- `build/tmp/p16_hue_response/sweep.png`: labelled colour sweeps, three scene
  exposures at input C = 0.08, stocks and Ektar diagnostic comparisons.
- `build/tmp/p16_hue_response/hue_response.png`: stock and stage hue changes
  at three scene exposures.
- `build/tmp/p16_hue_response/cause_comparison.png`: controlled comparisons
  and chroma dependence at scene exposure offset 0.
- `build/tmp/p16_hue_response/review.png`: the focused sweep and comparison
  plot shown in the conversation.

Machine: Intel Core i7-12700H, Windows, 31.8 GB installed RAM. One CPU thread;
no GPU run. Python, package versions, platform, script hash, elapsed time,
and process peak working set are in `summary.json`. The final run took
14.54 seconds with peak working set 723,816,448 bytes (about 690.3 MiB), read
with `psutil.Process().memory_info().peak_wset`. This includes model preparation,
all comparisons, numerical checks, data writes, and figures. It does not measure
GPU memory, product latency, or full-resolution photo rendering.

## 6. Interpretation and recommendation

Observed in code: the scanner's positive channels have no derived AP1
colourimetric meaning, but the default uses them as AP1 before OpenDRT.
Measured: changing that interpretation has a much larger effect on the tested
orange-yellow response than removing inhibition or black subtraction.
Inference: colour-axis interpretation is the main demonstrated contributor in
that region under these test conditions. The result does not uniquely separate
layer sensitivities, inferred dye spectra, and scanner bands within that response.

Work on one scan rendering framework shared by stocks. Give the positive scan
channels an explicit colour interpretation and handle their luminance and
opponent-colour response consistently through exposure. The target is perceptual
coherence with useful stock differences, as the user requested. A numerical
match to digital input is a diagnostic reference, not the desired film look.

Do not install the existing shared matrix on the strength of the sector means.
Its residual changes and stock dependence remain visible. A finished design
needs labelled day, portrait, foliage, sky, and night photos, plus hue/chroma
sweeps through exposure. The user has not reviewed a new look in P16.

## 7. Open items

No user photo or its As Shot white was measured. Lights other than D55, the
measured-reflectance input option, high-chroma gamut edges, spatial effects,
and CUDA/OpenCL/Metal execution were not measured. P16 does not establish a
match to real Ektar scans or the appearance of the current Alcedo Studio build.
The product port would need its own evaluator comparison after a model is
selected. No product code or default is changed by this experiment.
