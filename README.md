# TRACE Research Calculator

A static research calculator with no backend dependency. Height is always entered manually. Tracheal length, mean tracheal radius, and total lung volume can either be entered manually or loaded from a local feature file. The webpage calculates:

- Raw TLTI, TLHI, and TCDI phenotypes;
- Reference Z-scores based on fixed parameters from the full Wenling Discovery cohort;
- Approximate percentiles within the Discovery reference distribution;
- Tail10 phenotype groups, a 0–6 TRACE score, and low-, intermediate-, or high-risk groups.

## Input Methods

- Manual entry accepts tracheal length in mm, mean tracheal radius in mm, and total lung volume in mL or mm³.
- Feature-file entry accepts a CSV, TSV, or JSON file containing exactly one subject record. Required fields are `trachea_length` in mm, `trachea_radius_avg` in mm, and either `total_lung_volume_ml` in mL or `total_lung_volume_mm3` in mm³. If both volume fields are supplied, both must be positive and agree after conversion (tolerance: max of 0.000001 mL and one billionth of the larger converted value). Disagreement is rejected.
- Height in cm is required for both input methods and is not read from the feature file.
- All inputs and files are processed locally in the browser; they are not uploaded or stored.

## Definitions and Interpretation

- Fixed reference population: all participants in the current Wenling Discovery phenotype dataset, n=44,598. This is the population used to estimate the phenotype parameters, rather than the population of any subsequent outcome analysis.
- Natural-log formulas: `TLTI = ln(length_mm / radius_mm)`, `TLHI = ln(length_mm / (height_cm * 10))`, and `TCDI = ln(lung_volume_ml / radius_mm)`. TLTI uses radius, matching the executable TRACE code; a diameter-based docstring in that source does not describe its calculation.
- Discovery parameters use P1/P99 winsorization and sample SD (`ddof=1`). For a new subject, `Z = (raw - Discovery winsorized mean) / Discovery winsorized SD`, with no clipping of the new value. This follows `step0_data_preprocess/compute_phenotype_tailgroup_Test.py`. Stored Discovery Z-scores are based on clipped values and can therefore differ at the extremes; tail10 labels and scores agree under both rules.
- Tail10 boundaries use the full-precision Discovery Z thresholds: `Z <= P10` is Low, `P10 < Z < P90` is Intermediate, and `Z >= P90` is High. Parameters displayed on the webpage are rounded for readability only.
- The TRACE score uses tail10 groups: Low=0, Intermediate=1, and High=2. Total scores of 0–2 indicate low risk, 3–4 intermediate risk, and 5–6 high risk.
- Percentiles indicate relative position within the reference population, not the probability of developing lung cancer.
- This calculator is for research use only and cannot replace clinical diagnosis or treatment decisions.

## Rebuild and validation

Requires Python 3 with NumPy and pandas. The source project defaults to the sibling `../TRACE` directory; override it with `TRACE_SOURCE_PROJECT_DIR` if needed.

```bash
python3 scripts/build_reference_data.py
```

The builder reads the following local files without changing them:

- `datasets/input_data/wenling_all_with_subgroup_tail.csv`
- `datasets/input_data/wenling_standardization_tail_threshold_summary_Discovery.xlsx` (CSV text despite the suffix)
- `datasets/input_data/NBKC_all_with_subgroup_tail.csv`

It publishes only fixed reference parameters and a 1,001-point quantile grid per phenotype to `assets/reference-data.js`. It validates Discovery raw values, stored clipped Z-scores, application-rule tail labels and scores, plus NBKC raw values, unmodified-input Z-scores, labels and scores. Aggregate errors, mismatch counts and input hashes are written to `validation/reference-build-report.json`. No participant records, identifiers or outcomes are exported to the repository.

For browser verification on all source rows, generate a private temporary test page:

```bash
python3 scripts/build_browser_validation.py
google-chrome --headless --no-sandbox --disable-gpu --allow-file-access-from-files --dump-dom file:///tmp/trace-web-validation/full-cohort.html
```

The page emits aggregate results only. Private fixtures remain under `/tmp/trace-web-validation`, outside this repository. `validation/browser-validation-report.json` records the browser checks for the source hashes it names. The separate `tests/browser-test.html` covers manual entry, unit conversion, file import and error handling; `node tests/calculator.test.js` runs the unit checks when Node.js is available.

## GitHub Pages

Pushes to `main` trigger `.github/workflows/deploy-pages.yml`. The published artifact contains only `index.html`, `assets/` and `.nojekyll`. The TRACE source datasets are never included in the deployment.
