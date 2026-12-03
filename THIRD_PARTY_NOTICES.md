# Third-party notices

Project-authored material is under the MIT license (see [LICENSE](LICENSE)). Before 2026-12-03 it
was GPL-3.0-only; copies received under that license keep it. Notes written before the change in
reports, results, and profiles (for example "GPL-3.0-only" in `profiles/fuji_astia_100f.json`) are
not edited, so that their recorded hashes stay valid; the MIT license applies to the
project-authored material in them. This file lists third-party code and data that the repository
contains or reuses, with their notices.

## spectral_film_lut

- Source: <https://github.com/JanLohse/spectral_film_lut>, commit
  `bcbcfc6861f49cc706dc5d00ea048e4853060aab`.
- Reused in `scripts/poc/p0_data_and_reference/film_spectral_reference.py`:
  - the Gaussian tail extension of spectral data (`gaussian_extrapolation`);
  - the split of a neutral density spectrum into three dye bands (`construct_spectral_density`);
  - the linear extension of log sensitivity outside the published domain.
- Reused in `profiles/`: the digitized data of KODAK VISION3 5207, 5219 and VISION 2383, through
  `scripts/poc/p2_negative_print/import_cine_profiles.py`. Through
  `scripts/poc/p4_physical_film_response/import_dyes_and_mtf.py`: the isolated dye curves of 5207
  and 5219, and the modulation transfer curves of 5207, 5219, and Portra 400. Through
  `scripts/poc/p5_film_and_print_combinations/digitize_stock_charts.py`: all digitized data of
  Fujicolor C200, and the spectral sensitivity of KODAK GOLD 200.
  Through `scripts/poc/p6_mvp_gui/import_sfl_profiles.py`: all other colour negative and print
  materials of that project in `profiles/`. Through
  `scripts/poc/p9_reversal_light_table/import_reversal_profiles.py`: the digitized data of Fujichrome
  Velvia 50 and Provia 100F (`profiles/fuji_velvia_50.json`, `profiles/fuji_provia_100f.json`).
- Use without reuse: `compare_spectral_film_lut.py` reads its digitized data and Status tables as
  comparison data only. These files are not in this repository.

```text
MIT License

Copyright (c) 2026 Jan Lohse

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## NegPy

- Source: <https://github.com/marcinz606/NegPy>, commit
  `cce849adf4d9183f3e9aad667784d7227f83833e`, GPL-3.0 (see its `LICENSE`).
- The current tree has no code or table from NegPy. Earlier commits of this repository have
  `scripts/poc/p6_mvp_gui/frontier_scan.py`, written from `docs/PIPELINE.md` and
  `negpy/features/exposure/` of NegPy. The user dropped that method (ROADMAP U64).

## ACES (aces-dev)

- Source: <https://github.com/ampas/aces-dev>, tag v1.3.1, `transforms/ctl/csc/ADX/ACEScsc.Academy.ADX10_to_ACES.ctl`.
- Reused in `scripts/poc/p3_scan_and_scene/aces_scan.py`: the constants and steps of the ADX10 to ACES transform.

```text
Copyright (c) 2015 Academy of Motion Picture Arts and Sciences (A.M.P.A.S.).
Portions contributed by others as indicated. All rights reserved.

Disclaimer of Warranty: THIS SOFTWARE IS PROVIDED BY A.M.P.A.S. AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
THE IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, AND
NON-INFRINGEMENT ARE DISCLAIMED. IN NO EVENT SHALL A.M.P.A.S., OR ANY
CONTRIBUTORS OR DISTRIBUTORS, BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, RESITUTIONARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE
OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF
ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

WITHOUT LIMITING THE GENERALITY OF THE FOREGOING, THE ACADEMY SPECIFICALLY
DISCLAIMS ANY REPRESENTATIONS OR WARRANTIES WHATSOEVER RELATED TO PATENT OR
OTHER INTELLECTUAL PROPERTY RIGHTS IN THE ACADEMY COLOR ENCODING SYSTEM, OR
APPLICATIONS THEREOF, HELD BY PARTIES OTHER THAN A.M.P.A.S.,WHETHER DISCLOSED OR
UNDISCLOSED.
```

The name A.M.P.A.S. and the names of contributors are not used to endorse this project. The complete license terms are in `LICENSE.md` of that tag.

## nanobind

nanobind (Wenzel Jakob), BSD-3-Clause, <https://github.com/wjakob/nanobind>. P7: the Python module `alcedo_film_tables` compiles against it. pip downloads it at build time. It is not in this repository, and the product library `film_tables` does not use it.

## Fotufilm film profiles

- Source: <https://github.com/DhaliwalX/fotufilm-engine>, commit
  `6b45c802567ce0dc7b9a68578f2a25ee504a6bf6`. The film profiles are licensed under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); attribution: Fotufilm
  (<https://fotufilm.com>), profiles by MUAStudio Inc. The engine code is Apache-2.0, and no code of it is in this repository.
- Before P18, adapted in `profiles/fuji_astia_100f.json` from `Sources/FotufilmCore/Stocks/astia100f.json`, by
  `scripts/poc/p9_reversal_light_table/import_reversal_profiles.py`. Changes: the exposure axis to
  log10 lux seconds (rule `fotufilm_exposure_axis`), the removal of the 12 extrapolated points at each
  end, resampling, and log10 of the sensitivity. **That file is licensed under CC BY-SA 4.0**, as the
  ShareAlike term requires; it is not under the project license. This statement applies to the earlier
  file in history. P18 replaces it with a new digitization of the manufacturer PDF, without
  Fotufilm points, constants, or transformations. Lab-authored extraction and annotations
  are MIT-licensed; manufacturer data rights remain with Fujifilm. The P18 previous-profile
  comparisons stay attributed to Fotufilm and are not an independent film measurement.
- Use without reuse: the same script reads the Fotufilm profiles of Velvia 50, Provia 100F, and
  Ektachrome E100 as comparison data only (`results/p9_reversal_light_table/source_checks.json`).
- One value (step P15): `grainStrength` 0.009 of `Sources/FotufilmCore/Stocks/portra400.json` is the absolute anchor of
  the Print Grain Index tier (rule `pgi_anchor_external` of `scripts/poc/p15_film_grain/stock_granularity.py`). It sets
  the scale of the grain values of Portra 160, 400, 800, Ektar 100, Gold 200, Ultramax 400, and Vericolor III in
  `results/p15_film_grain/stock_grain.json` and in the `grain/` group of the product resources. Attribution: Fotufilm
  (<https://fotufilm.com>), profiles by MUAStudio Inc., CC BY-SA 4.0. The 5207 value of `vision250d.json` is a
  comparison only.
- Reference only (ROADMAP U12): the light box view of a transparency in Fotufilm
  `SpectralModel.swift` (`NegativeViewing.lightBox`). The light table of step P9 is written for this
  lab and reuses no code or value from it.

## Data read at run time (not in this repository)

| Data | License | Use |
| --- | --- | --- |
| CIE colour-matching functions and illuminants | CC BY-SA 4.0 | downloaded by `fetch_sources.py` |
| FUJIFILM AF3-149E, ASTIA 100F Professional | no redistribution license stated; PDF not distributed | P18: page 8 vector charts digitized by this lab; source URL, edition and hash in `scripts/poc/p18_astia_digitization/sources.json` |
| Kuramitsu et al., Development of New Color Reversal Film FUJICHROME Velvia 100F and 100, and ASTIA 100F, FUJIFILM R&D No.49 (2004) | no redistribution license stated; document and images not distributed | P19: auxiliary-layer mechanism, effect directions and conceptual spectral regions only; no code or measured coefficient copied. Inferred model choices are identified separately in the report and parameter evidence. |
| FUJIFILM AF3-0221E2, AF3-202E and AF3-036E layer diagrams | no redistribution license stated; PDFs and renders not distributed | P20: material structure and CEL roles only. P9/P18 profile licenses remain applicable. P20 donor spectra and coefficients are separate lab inferences, not copied manufacturer measurements. |
| python-colormath `density_standards.py` (ANSI Status A and M tables) | BSD-3-Clause | downloaded by `fetch_sources.py`, read as data |
| Kodak data sheets E-4050 and E-4070 | not distributed (ROADMAP U10) | downloaded by `fetch_sources.py`; the digitized values in `profiles/` are made by this lab |
| KODAK E-4000 (Ektachrome E100) and FUJIFILM bulletins of Velvia 100, Velvia 50, and Provia 100F | not distributed | P9: downloaded by `scripts/poc/p9_reversal_light_table/fetch_sources.py`; the digitized values of E100 and Velvia 100 in `profiles/` are made by this lab |
| rawtoaces-data (Academy Software Foundation), commit `e9b8503c`: 190 training spectra, 21 camera sensitivities | Apache-2.0 | P1: downloaded by `scripts/poc/p1_spectral_input/fetch_sources.py`, read as data |
| Gutierrez, Silva, Fanchini, Morimoto, Barrionuevo, Sandoval-Salinas, *Spectral dataset of natural objects' reflectance from the Southern cone of South America*, doi:10.6084/m9.figshare.25705380 (v4) | CC BY 4.0 | P1: test and prior training data, read at run time; no derived table is committed |
| Lu et al., *The International Skin Spectra Archive (ISSA)*, doi:10.6084/m9.figshare.28228571 (v4) | CC BY 4.0 | P1: test and prior training data, read at run time; no derived table is committed |
| Clark et al., *USGS Spectral Library Version 7*, doi:10.5066/F7RR1WDJ | U.S. public domain | P1: test and prior training data, read at run time |
| CIE 015:2018 FL, LED, and HP illuminant tables | CC BY-SA 4.0 | P1: scene lights |
| SMPTE ST 2065-2:2020 tables and ST 2065-3:2020 | SMPTE copyright, all rights reserved | P3: downloaded by `scripts/poc/p3_scan_and_scene/fetch_sources.py`, read at run time; not committed |
| Film Analyzer public chart measurements (<https://filmanalyzer.talkativephotographer.com/>) | not stated | P3: read at run time as a comparison, kept in `build/tmp/`; the report quotes a few values with the source; the model is not fitted to them |
| OpenColorIO 2.6 (Academy Software Foundation) | BSD-3-Clause | P3: ACES output transforms, installed as a Python package; not redistributed |

## Methods from publications (no code reused)

P1 implements these methods from their publications: L. Mallett and C. Yuksel, *Spectral Primary
Decomposition for Rendering with sRGB Reflectance* (EGSR 2019); W. Jakob and J. Hanika, *A
Low-Dimensional Function Space for Efficient Spectral Upsampling* (Eurographics 2019); the
primal active-set method of J. Nocedal and S. Wright, *Numerical Optimization* (2nd ed.,
algorithm 16.3). The brightness normalization 2 max(rgb) of the sigmoid follows pbrt-v4
`RGBIlluminantSpectrum` (rule only; no pbrt-v4 code is used). The P1 dataset selection follows
the Fotufilm third-party notices (reference, ROADMAP U12).

P5 reuses, with a label, the method of the uncalibrated Auto Invert of [NexFilm](https://github.com/BillyDu-TJ/NexFilm)
(commit `fbd7113f4b0d34c0fa84fc8601b6c5a13a742df1`, GPL-3.0-only) in
`scripts/poc/p5_film_and_print_combinations/render_density_window.py`: the order of the steps, the
endpoints from the same pixels, and the tail of 2% on a grid of 512. The code is written for this
lab, and the repository contains no NexFilm source file or translation of one; only the method is shared. The user also ran NexFilm as an external
program on local files.

P2 runs spektrafilm (`3bb2c2d2`, GPLv3; profiles CC BY-SA 4.0) and the Fotufilm engine (v1.14.1,
Apache-2.0; profiles CC BY-SA 4.0) as external programs to compare appearance (ROADMAP U18). This
repository contains no code, table, or profile from them. The P2 exposure target, display white
choice, and interlayer gain were selected by comparison with spektrafilm output, so that appearance is
not an independent result. Of these, only the display white still acts in P6. Also not independent of
spektrafilm in P6: `CINE_GREY_STATUS_A` and the default `print_contrast`, selected by comparison with its
output; and rule `development_inhibition`, whose first step is the method of spektrafilm
`model/couplers.py`, written for this lab with values fitted here. See the P6 report, section 5.2. P2 test portraits come from the free RAW collection of
[Signature Edits](https://www.signatureedits.com/free-raw-photos/) under its
[license](https://www.signatureedits.com/free-raw-license-terms/). The RAW files stay local and are not
redistributed here; each photo stays the work of its photographer. The figures in `docs/images/` are
processed versions of four of these photos and of two photos of the project owner and are not under the MIT license; see `docs/images/CREDITS.md`. They also
show the output of spektrafilm on those photos as an external comparison.

## Oklab equations (P16)

`scripts/poc/p16_hue_response/hue_response.py` uses the linear sRGB-to-Oklab
equation constants published by Bjorn Ottosson, revision 2021-01-25, at
https://bottosson.github.io/posts/oklab/. The source offers the implementation
in the public domain. The diagnostic transcribes those equations and computes
their inverse with NumPy. The source page is kept local; it is not redistributed.

## Optical scan principles (P17)

`scripts/poc/p17_optical_scan/` implements a new finite-grid optical scan
prototype. Gaurav Sharma, "Targetless Scanner Color Calibration," JIST 44(4),
301--307 (2000), is a source for the Beer--Bouger medium model and nonlinear
scanner inversion. The paper is copyright IS&T; no code, tables, or paper text
are copied into this repository.

Tobias Sutter, David Sutter, Peyman Mohajerin Esfahani, and John Lygeros,
"Generalized Maximum Entropy Estimation," JMLR 20(138), 1--29 (2019), CC BY 4.0,
https://www.jmlr.org/papers/v20/17-486.html, is a reference for relative entropy
under moment constraints. P17 derives its own exponential basis and Newton
solver; it does not copy the paper's algorithm or code. The source PDFs and
the Kodak E-4046 sheet stay local. The existing spectral_film_lut band split
is reused through the lab's existing helper in the dye-ambiguity audit; its
original notice continues to apply. P16's Oklab helper supplies the hue measure.
