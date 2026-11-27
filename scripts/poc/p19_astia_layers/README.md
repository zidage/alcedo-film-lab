# P19: Astia auxiliary colour layers

The [report](../../../docs/exploration/p19_astia_layers.md) separates source
observations, inferred parameters, calculations and user review. This prototype
adds two non-image spectral records to the three image records. It uses the
P18 Astia profile and the existing P9 light table. It does not select a new
default or modify the other reversal films.

## Commands

The recorded run uses the existing P6 environment and the P18 photo inputs:

```powershell
$P = 'build/tmp/p6/venv/Scripts/python.exe'
& $P -I scripts/poc/p19_astia_layers/fetch_sources.py
& $P -I scripts/poc/p19_astia_layers/run_study.py --checks-only
& $P -I scripts/poc/p19_astia_layers/run_study.py
```

For a new environment, put it under `build/tmp/p19_astia_layers/venv/` and
install `requirements.txt`. First reproduce the [P18 data and photo inputs](../p18_astia_digitization/README.md).
The main script reads eight AP1 arrays from P18 and decodes two further files
from the exact `cc sa 4.0` RAW folder selected by the user. Missing input data
raises an error; another source is not substituted.

| File | Operation |
| --- | --- |
| `astia_layers.py` | Two spectral integrals, finite-reservoir auxiliary responses, neutral-curve compensation, three directed development effects, P9 display |
| `fetch_sources.py` | Download only missing source files and verify both SHA-256 hashes |
| `run_study.py` | Numerical comparisons and ten-scene, six-case photo review |
| `sources.json` | Source URL, retrieval date, edition, hash, use and license |

The cases are `baseline`, `green_only`, `red_only`, `both_low`, `both_medium`
and `both_high`. Strengths 0.12, 0.24 and 0.36 are log10-exposure coefficients,
not manufacturer measurements. The bands centred at 520 and 665 nm and the
auxiliary response curves are also inferred. No appearance fit chooses them.

`results/p19_astia_layers/` holds the numerical evidence. Local output:

- `build/tmp/p19_astia_layers/review/NAME_all_cases.jpg`: all six cases.
- `NAME_comparison.jpg`: baseline left, medium candidate right.
- `NAME_CASE.jpg`: each 2048-pixel render for inspection.
- `build/tmp/p19_astia_layers/rd049_page_19.png` and `rd049_page_21.png`:
  the local manufacturer report pages inspected in this run. Reproduce them:

```powershell
& $P -I -c "import pymupdf; d=pymupdf.open('build/tmp/p19_astia_layers/sources/rd049_2004.pdf'); [d[i].get_pixmap(matrix=pymupdf.Matrix(2,2)).save(f'build/tmp/p19_astia_layers/rd049_page_{i+1}.png') for i in (18,20)]"
```

All numerical limits are in `run_study.py` before the checks run. The added
development evaluator uses float64. The earlier P9 exposure/display kernels
retain their existing precision. The float32 boundary comparison is not a GPU
implementation. No GPU or full spectral image allocation is used.
