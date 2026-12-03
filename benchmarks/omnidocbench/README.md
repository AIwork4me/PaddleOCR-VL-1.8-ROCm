# OmniDocBench v1.6 integration

This directory holds the PaddleOCR-VL-1.8 side of the OmniDocBench v1.6
evaluation: scoring configs, draft profiles and the instructions to run the
adapter inside [omnidocbench-amd-windows](https://github.com/AIwork4me/omnidocbench-amd-windows).

## 1. Install the adapter

```powershell
Copy-Item -Recurse .\adapters\paddleocr-vl-1.8 <omnidocbench-repo>\adapters\
Copy-Item .\configs\omnidocbench\v16-cdm-vl18-smoke-10.yaml <omnidocbench-repo>\eval-infra\01-omnidocbench\configs\
Copy-Item .\configs\omnidocbench\v16-cdm-vl18-full-1651.yaml <omnidocbench-repo>\eval-infra\01-omnidocbench\configs\
```

The optional files under `profiles/omnidocbench/` are **draft** profiles for
`scripts/reproduce.ps1`; native-Windows-CDM dispatch and adapter lifecycle
integration are not yet part of the upstream orchestrator (see docs/ROADMAP.md).

## 2. Smoke: fixed representative 10 pages (four metrics)

1. Select 10 pages **before** inference with a documented, deterministic rule:
   at least 2 `equation_hard`, 2 `table_hard`, 1 `layout_hard`, plus language
   and layout coverage; record the page list, GT subset and SHA-256.
2. Run inference with `--page-list` (see `adapters/paddleocr-vl-1.8/README.md`).
3. Build the exact GT subset from the fixed page list:

```powershell
.\.venv\Scripts\python.exe scripts\build_prediction_subset.py `
  --full-manifest eval-infra\01-omnidocbench\data\OmniDocBench.json `
  --pred-dir predictions\vl18_rocm_smoke_rep10 `
  --output eval-infra\01-omnidocbench\data\OmniDocBench_vl18_smoke_rep10.json
```

4. Enable CDM toolchain, score, verify:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\enable-cdm-path.ps1 -SessionOnly
powershell -ExecutionPolicy Bypass -File eval-infra\02-cdm-environment\verify-windows.ps1
powershell -ExecutionPolicy Bypass -File eval-infra\03-scoring\score.ps1 -Config v16-cdm-vl18-smoke-10.yaml
powershell -ExecutionPolicy Bypass -File eval-infra\03-scoring\verify.ps1 -WindowsOnly -RequireCdm `
  -SaveName vl18_rocm_smoke_rep10_quick_match
.\.venv\Scripts\python.exe scripts\verify_prediction_set.py `
  --manifest eval-infra\01-omnidocbench\data\OmniDocBench_vl18_smoke_rep10.json `
  --pred-dir predictions\vl18_rocm_smoke_rep10 --expected-pages 10 `
  --min-coverage 1.0 --max-failed-pages 0 --require-selected
```

## 3. Full set (1651 pages)

Same flow with `--img-dir eval-infra\01-omnidocbench\data\images` (no page
list), output `predictions\vl18_rocm_full_1651`, config
`v16-cdm-vl18-full-1651.yaml`. See docs/PERFORMANCE.md before committing to the
long run: measured warm throughput is content-dependent (7.5 s/page for PPT
pages up to 90-120 s/page for dense/table/formula pages; one pathological page
exceeded 9 minutes without returning).

## 4. What the scorer consumes

- `predictions/<dir>/<image-stem>.md` (UTF-8, one per page)
- `_run_stats.json` (schema v2) for the strict prediction-set gate
- Prediction evidence stays in `<dir>__evidence/`, outside the scorer input.

Current status (2026-12-03): the fixed representative 10-page four-metric smoke
**PASSED**: text Edit-dist 0.007012, reading-order 0.149708, TEDS 96.98,
CDM 99.77 (overall notebook 98.68); 10/10 pages, 0 timeouts/errors;
`verify.ps1 -RequireCdm`, `validate_predictions.py` and
`verify_prediction_set.py` all exit 0. Full evidence:
`evidence/vl08-rep10/`; report: `docs/vl08-representative-smoke-2026-12-03.md`.

Current status and measured numbers: docs/BENCHMARKS.md.