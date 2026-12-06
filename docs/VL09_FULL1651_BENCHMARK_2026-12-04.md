# VL09 -- PaddleOCR-VL-1.8 full OmniDocBench v1.6 benchmark (local baseline)

- Date: 2026-12-03 10:11 -> 2026-12-04 08:33 (Asia/Shanghai)
- Machine: AMD Ryzen AI MAX+ PRO 395 / Radeon 8060S (gfx1151), Windows 11 26200.9974
- Backend: **GPU_HYBRID** (PaddleOCR-VL-1.8-0.9B on ROCm gfx1151, bf16 + sdpa MATH;
  PP-DocLayoutV4 on Paddle CPU), official pipeline defaults (`max_new_tokens=0`),
  `--vlm-batch -1`, offline locked models.
- Evaluation: Windows-native CDM (patched OmniDocBench CDM modules), quick_match,
  full manifest denominator (1,651 pages), config `v16-cdm-vl18-full-1651.yaml`.

## Official metrics (full set)

| Metric | Raw (0-1, official notebook page-level) | Reported | Threshold | Verdict | Page denominator |
|---|---:|---:|---|---|---:|
| Text Edit-distance | **0.029693** | 2.9693 | < 0.10 | PASS | 1557 |
| Reading-order Edit-distance | **0.116099** | 11.6099 | < 0.20 | PASS | 1638 |
| Table TEDS | **0.965023** | 96.5023 | > 85 | PASS | 458 |
| Table TEDS-S | **0.982155** | 98.2155 | — | — | 458 |
| Formula CDM | **0.985965** | 98.5965 | > 85 | PASS | 313 (2352 samples) |

Supplementary: display_formula Edit-distance 0.080988 (313 pages).

Aggregation note (2026-12-06): these are page-level means from
`tools/generate_result_tables.ipynb` cell 2. Pooled element-level diagnostics:
table TEDS 0.959490, TEDS-S 0.978615, CDM 0.983123. The previous report quoted
the pooled values.

## Inference run

- 1,651/1,651 pages produced Markdown; 19.7 h wall; mean **42.7 s/page**.
- 2 empty predictions are genuine empty-GT pages (validated); 1 genuine empty
  prediction on non-empty GT (`notes_f7f010b78016aeebd76e56d9283eb67f_5.jpg`) is
  the single failed page (within budget; coverage 0.9994 >= 0.998).
- Watchdog: attempt 1 stopped after page 1631; attempt 2 completed the rest.
  The watchdog merge loop was O(n^2) and did not finish, so a deterministic
  Python rescue merge rebuilt predictions/ledger/stats (0 missing). The merge
  loop was fixed afterwards for future runs.

## Gates

| Gate | Result |
|---|---|
| Prediction tree hash | 1,651 expected / 1,651 files / 0 missing / 0 unexpected |
| Scoring verify (`verify.ps1 -RequireCdm`) | PASS (all five metric lines OK) |
| Strict prediction-set verify | PASS -- valid 1650/1651, failed 1 (known allowed), unknown 0, coverage 0.9994 |
| Threshold gates | all four PASS |

Note: the generic `validate_predictions.py` step exits 1 because it has no
GT-empty allowance and counts the 1 genuine empty prediction as invalid; the
GT-aware strict gate is authoritative and passes.

## Official PaddleOCR-VL-1.8 reference (target)

Official PaddleOCR-VL-1.8 scores (provided by the project side, used as the
reproduction target): **total 97.44**; text Edit-distance 0.0258; formula CDM
98.35; table TEDS 96.56; table structure TEDS-S 98.31; reading-order Edit-distance
0.1131. The official total equals the mean of text accuracy `(1-edit)*100`,
formula CDM and table TEDS.

| Metric | Official | Local (official notebook page-level) | Delta |
|---|---:|---:|---:|
| Total | 97.44 | **97.38** | -0.06 |
| Text Edit-distance | 0.0258 | 0.029693 | +0.0039 |
| Formula CDM | 98.35 | 98.5965 | +0.25 |
| Table TEDS | 96.56 | 96.5023 | -0.06 |
| Table structure TEDS-S | 98.31 | 98.2155 | -0.09 |
| Reading-order Edit-distance | 0.1131 | 0.116099 | +0.0030 |

Local reproduction level: **99.94% of the official total**.

The previous 95.9490 / 97.10 values were pooled element-level averages; see
`docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`.

## Comparison (same machine, same harness)

| Metric | PaddleOCR-VL-1.6 (llama.cpp HIP, 2026-08-06) | PaddleOCR-VL-1.8 (this run) | Delta |
|---|---:|---:|---:|
| Text Edit-distance | 0.035251 | **0.029693** | -0.005558 (better) |
| Reading-order Edit-distance | 0.129328 | **0.116099** | -0.013229 (better) |
| Table TEDS (pooled; page-level 96.5023) | 92.9792 | **95.9490** | +2.9698 |
| Formula CDM (pooled; page-level 98.5965) | 96.5605 | **98.3123** | +1.7518 |

Both runs use the same OmniDocBench v1.6 1,651-page set and Windows-native
scoring; VL-1.6 values are the repo's validated 2026-08-06 full-set evidence.
These are **local engineering baselines**, not official PaddleOCR-VL-1.8
leaderboard numbers (none have been published).

## Evidence

- `evidence/vl09-full1651/` -- metric result, run summary, stage execution,
  prediction summary/tree, verify logs, metrics summary, finalize status.
- Full evidence directory on the machine:
  `omnidocbench-amd-windows/outputs/vl18/VL09/`.