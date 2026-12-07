#!/usr/bin/env python3
"""Create private full-cohort browser fixtures outside the public repository."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from build_reference_data import (
    INPUT_CSV, PHENOTYPES, SCORE_MAP, VALIDATION_CSV, WEB_DIR, sha256,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("/tmp/trace-web-validation"))
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    if output_dir == WEB_DIR or WEB_DIR in output_dir.parents:
        raise ValueError("Private fixtures must be outside the public repository.")
    output_dir.mkdir(parents=True, exist_ok=True)

    cohorts = []
    for name, path in [("Wenling", INPUT_CSV), ("NBKC", VALIDATION_CSV)]:
        df = pd.read_csv(path, low_memory=False)
        volume = df["total_lung_volume_ml"] if "total_lung_volume_ml" in df else df["total_lung_volume_mm3"] / 1000
        columns = [df["trachea_length"], df["trachea_radius_avg"], volume, df["身高"]]
        columns += [df[f"{p}_raw"] for p in PHENOTYPES]
        columns += [df[f"{p}_z"] for p in PHENOTYPES]
        columns += [df[f"{p}_tail10"].map(SCORE_MAP) for p in PHENOTYPES]
        columns += [df["tail10_sum"]]
        cohorts.append({
            "name": name,
            "sourceHash": sha256(path),
            "rows": pd.concat(columns, axis=1).to_numpy().tolist(),
        })

    test_source = (WEB_DIR / "tests/calculator.test.js").read_text()
    payload = json.dumps(cohorts, allow_nan=False, separators=(",", ":"))
    unit_source = json.dumps(test_source).replace("<", "\\u003c")
    html = f'''<!doctype html><html lang="en"><meta charset="utf-8">
<title>Private TRACE validation</title><body data-status="RUNNING">
<pre id="report">RUNNING</pre>
<script src="{(WEB_DIR / 'assets/reference-data.js').as_uri()}"></script>
<script src="{(WEB_DIR / 'assets/calculator.js').as_uri()}"></script>
<script>
try {{
  const assert = {{
    ok(value, message) {{ if (!value) throw new Error(message || "Assertion failed"); }},
    equal(a, b) {{ this.ok(Object.is(a, b), "Equality assertion failed"); }},
    deepEqual(a, b) {{ this.ok(JSON.stringify(a) === JSON.stringify(b), "Deep equality assertion failed"); }},
    throws(fn, pattern) {{
      let error;
      try {{ fn(); }} catch (caught) {{ error = caught; }}
      this.ok(error && pattern.test(error.message), "Expected error assertion failed");
    }},
  }};
  const require = (name) => {{
    if (name === "node:assert/strict") return assert;
    if (name.endsWith("reference-data.js")) return TRACE_REFERENCE;
    if (name.endsWith("calculator.js")) return TRACECalculator;
    throw new Error("Unsupported test dependency");
  }};
  new Function("require", {unit_source})(require);
  const fixtures = {payload};
  const report = {{ unitTestsPassed: true, cohorts: {{}} }};
  for (const cohort of fixtures) {{
    const summary = {{n: cohort.rows.length, sourceHash: cohort.sourceHash,
      rawMaxAbsoluteError: 0, applicationZMaxAbsoluteError: 0,
      storedZMaxAbsoluteError: 0, phenotypeGroupMismatches: 0,
      scoreMismatches: 0, riskGroupMismatches: 0}};
    for (const row of cohort.rows) {{
      const result = TRACECalculator.calculate({{
        tracheaLengthMm: row[0], tracheaRadiusMm: row[1],
        lungVolumeMl: row[2], heightCm: row[3],
      }}, TRACE_REFERENCE);
      ["TLTI", "TLHI", "TCDI"].forEach((name, index) => {{
        const p = TRACE_REFERENCE.phenotypes[name];
        const actual = result.phenotypes[name];
        const expectedZ = cohort.name === "NBKC" ? row[7 + index]
          : (row[4 + index] - p.winsorMean) / p.winsorSd;
        const storedZ = cohort.name === "NBKC" ? actual.z
          : (Math.max(p.winsorLowerRaw, Math.min(p.winsorUpperRaw, actual.raw)) - p.winsorMean) / p.winsorSd;
        summary.rawMaxAbsoluteError = Math.max(summary.rawMaxAbsoluteError, Math.abs(actual.raw - row[4 + index]));
        summary.applicationZMaxAbsoluteError = Math.max(summary.applicationZMaxAbsoluteError, Math.abs(actual.z - expectedZ));
        summary.storedZMaxAbsoluteError = Math.max(summary.storedZMaxAbsoluteError, Math.abs(storedZ - row[7 + index]));
        summary.phenotypeGroupMismatches += Number(actual.score !== row[10 + index]);
      }});
      summary.scoreMismatches += Number(result.score !== row[13]);
      const expectedGroup = row[13] <= 2 ? "Low" : row[13] <= 4 ? "Intermediate" : "High";
      summary.riskGroupMismatches += Number(result.riskGroup !== expectedGroup);
    }}
    assert.ok(summary.rawMaxAbsoluteError < 1e-12 && summary.applicationZMaxAbsoluteError < 1e-12
      && summary.storedZMaxAbsoluteError < 1e-12 && summary.phenotypeGroupMismatches === 0
      && summary.scoreMismatches === 0 && summary.riskGroupMismatches === 0,
      "Full-cohort browser validation failed for " + cohort.name);
    report.cohorts[cohort.name] = summary;
  }}
  report.validationPassed = true;
  document.body.dataset.status = "PASS";
  document.getElementById("report").textContent = JSON.stringify(report, null, 2);
}} catch (error) {{
  document.body.dataset.status = "FAIL";
  document.getElementById("report").textContent = error.message;
}}
</script></body></html>'''
    output = output_dir / "full-cohort.html"
    output.write_text(html)
    print(f"Private browser test page: {output}")
    print("Contains measurement fixtures; do not upload this temporary file.")


if __name__ == "__main__":
    main()
