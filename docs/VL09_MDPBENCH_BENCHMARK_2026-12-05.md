# VL09 -- PaddleOCR-VL-1.8 MDPBench official evaluation (partial coverage run)

- Date: 2026-12-04 07:25 -> 2026-12-05 17:15 (inference); evaluation 2026-12-05 17:34 -> 17:48
- Machine: AMD Ryzen AI MAX+ PRO 395 / Radeon 8060S (gfx1151), Windows 11 26200.9974
- Backend: **GPU_HYBRID** (PaddleOCR-VL-1.8-0.9B on ROCm gfx1151 bf16 + sdpa MATH;
  PP-DocLayoutV4 on Paddle CPU), official pipeline defaults (`max_new_tokens=0`),
  `--vlm-batch -1`, offline locked models.
- Evaluator: **official MDPBench** (`MultimodalOCR @ 5770b5c9`) end-to-end
  `full` mode: text/formula Edit-distance, table TEDS, formula CDM;
  Windows-native CDM bridge (TeX Live 2026 + ImageMagick 7 + Ghostscript).

## Coverage (important)

| Item | Value |
|---|---:|
| Public MDPBench pages | 2,720 |
| Pages with predictions / evaluated | **2,546** |
| Coverage | **93.60 %** |
| Languages | all 17 (min 102 VI pages, max 160 EN/ZH pages) |
| Missing pages | 174 (164 = watchdog-stalled pathological photographed pages >3 min with no progress, recorded in `tmp/mdpbench-skip.json`; 10 = remaining long-tail at stop) |
| Evaluation duration | 811.6 s |

This is an explicitly **partial-coverage** official evaluation: the GT subset
is the exact set of 2,546 page predictions, so the four metrics are computed
only over those pages and must not be presented as the full 2,720-page score.

## Official scores (2,546-page subset)

| Metric | Raw | Reported (0-100) | Direction |
|---|---:|---:|---|
| Overall (official MDPBench score) | -- | **91.3** | higher is better |
| -- digital | -- | 93.5 | |
| -- photographed | -- | 90.6 | |
| Text Edit-distance | 0.067651 | **93.23** (1 - edit) | higher is better |
| Formula Edit-distance | 0.181174 | **81.88** (1 - edit) | higher is better |
| Formula CDM | 0.906026 | **90.60** | higher is better |
| Table TEDS | 0.727612 | **72.76** | higher is better |
| Table TEDS structure-only | 0.768934 | 76.89 | higher is better |
| Reading-order Edit-distance | 0.102217 | **89.78** (1 - edit) | higher is better |

(Reading-order Edit-distance raw value is stored in `metrics-summary.json`;
it is a supplementary metric in MDPBench -- the official overall score uses
text, formula (Edit + CDM) and table TEDS.)

## Per-language overall scores (official calculator output)

| Latin | Score | Non-Latin | Score |
|---|---:|---|---:|
| DE | 94.1 | AR | 93.3 |
| EN | 93.9 | HI | 93.6 |
| ES | 84.6 | JP | 85.0 |
| FR | 93.7 | KO | 93.7 |
| ID | 91.0 | RU | 90.9 |
| IT | 92.4 | TH | 90.7 |
| NL | 91.6 | ZH | 94.5 |
| PT | 91.9 | ZH-T | 86.7 |
| VI | 89.9 | | |
| **Latin Avg** | **91.5** | **Non-Latin Avg** | **91.1** |

## Inference methodology (reproducible)

- Adapter: `adapters/paddleocr-vl-1.8/run_adapter.py`, page list
  `mdpbench/manifests/mdpbench-pages.txt` (2,720 pages), four parallel
  prediction directories merged by the finalize helper.
- Watchdog: `scripts/run-adapter-with-watchdog.ps1` with resume-by-md,
  per-page ledger, 3-minute no-progress stall kill (pathological pages are
  skipped and recorded), no BOM in JSON.
- Ordering: digital pages first, then photographed pages by file size,
  blocklist excluded; single inference process (parallel GPU processes were
  measured slower on this iGPU).
- Total inference wall time: ~34 h for 2,546 pages (~48 s/page mean incl.
  6-minute stalls and restarts).

## Scoring

```powershell
scripts\finalize-mdpbench.ps1 -Mode full   # merge + GT subset + official eval + evidence
```

## Evidence

- `evidence/mdpbench-partial-2546/` -- metrics summary, subset stats,
  run summary, config, official per-page/per-table/per-sample results,
  calculate_scores and pdf_validation logs.
- Full local evidence: `omnidocbench-amd-windows/outputs/vl18/MDPBench/`.
- Prediction dirs: `predictions/vl18_rocm_mdpbench_2720*` (merged into
  `mdpbench/logs/eval_ready/partial/preds` during evaluation).

## Limitations

1. Coverage is 93.6 % of the public set; 174 photographed newspaper/report
   pages were pathologically slow (>3-20 min/page) with the default
   `max_new_tokens=0` (8192 per crop) configuration and were skipped by the
   watchdog. A full-coverage run needs either more wall-clock time or a
   documented token cap.
2. Windows-native CDM bridge was validated earlier (4-sample F1 validation
   plus OmniDocBench full-set CDM 98.31); this run reuses it.
3. No official PaddleOCR-VL-1.8 MDPBench score has been published, so this
   is a local engineering baseline, not a leaderboard comparison.