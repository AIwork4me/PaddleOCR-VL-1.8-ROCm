# VL09 -- PaddleOCR-VL-1.8 MDPBench official evaluation (partial coverage run)

> **Follow-up (2026-12-06):** the missing 174 pages were rerun with a documented
> fixed decoding configuration, and the full **2,720/2,720** official evaluation is
> complete: overall **90.19** (digital 93.2 / photo 89.3), table TEDS
> **75.97 vs official 78.70 (-2.73)**. See
> `docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`. This file remains the pure-default
> 2,546-page subset record (overall 91.29); it is a diagnostic only, not the
> official full 2,720 score.
>
> **2026-12-06 aggregation correction:** the table rows below now use the
> official page-level mean; the old 72.76 / 76.89 were pooled per-table values.
> The 2,546-subset page-level table TEDS is 78.89; the official full 2,720 is
> **75.97 vs 78.70 (-2.73)**. Pooled 72.76 is retained as a diagnostic. See
> `docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`.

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
| Formula CDM (official page-level; pooled 90.60) | 0.899391 | **89.94** | higher is better |
| Table TEDS (page-level; pooled 72.76) | 0.788915 | **78.89** | higher is better |
| Table TEDS structure-only (page-level; pooled 76.89) | 0.837485 | **83.75** | higher is better |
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