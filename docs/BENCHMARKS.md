# Benchmark status

## Official PaddleOCR-VL-1.8 reference vs local AMD ROCm reproduction (2026-12-06)

Official scores (provided by the project side) are the baseline target for this
ROCm reproduction; local numbers come from the same official evaluators.

### OmniDocBench v1.6 (full 1,651 pages)

| Metric | Official | Local | Delta |
|---|---:|---:|---:|
| **Total** | **97.44** | **97.10** | **-0.34** |
| Text Edit-distance | 0.0258 | 0.029693 | +0.0039 |
| Formula CDM | 98.35 | 98.3123 | -0.038 |
| Table TEDS | 96.56 | 95.9490 | -0.61 |
| Table structure TEDS-S | 98.31 | 97.8615 | -0.45 |
| Reading-order Edit-distance | 0.1131 | 0.116099 | +0.0030 |

### MDPBench (public set, 2,720 pages, 100% coverage)

| Metric | Official | Local | Delta |
|---|---:|---:|---:|
| **Total** | **91.02** | **90.2** | **-0.82** |
| Digital documents | 93.51 | 93.2 | -0.31 |
| Photographed documents | 90.08 | 89.3 | -0.78 |
| Text recognition | 92.99 | 92.36 | -0.63 |
| Table recognition (TEDS) | 78.70 | 69.51 | -9.19 |
| Reading order | 89.55 | 88.79 | -0.76 |
| Latin languages | 90.93 | 90.2 | -0.73 |
| Non-Latin languages | 91.80 | 90.1 | -1.70 |

Formula recognition official 87.20; local components: formula Edit accuracy 81.93 and
formula CDM 90.60 (different aggregation granularity). Local MDPBench total is the
official evaluator Overall All; 174/2,720 pages use a documented fixed decoding
variant (see docs/VL09_MDPBENCH_FULL2720_2026-12-06.md).

All-test-results summary: docs/TEST_RESULTS_2026-12-06.md.

## Earlier local records (before official comparison)

## OmniDocBench v1.6

### Infrastructure (ready)

- Dataset: 1,651 images / 1,446,322,066 B, tree SHA-256 `11edca7c...`; GT
  manifest SHA-256 `a45cd84b...`; `eval-infra/01-omnidocbench/verify.ps1` exit 0.
- Windows-native CDM: patch fully applied (2 files / 7 hunks); TeX Live 2026,
  ImageMagick 7 and the TeX Live bundled Ghostscript 10.08 are installed. A
  real CDM smoke gives F1=1.0 for identical ASCII and CJK formulas, F1=0.875
  for a near-miss formula, and color renders (96/129 colors, not grayscale).
- The former infrastructure gap (TeX Live/ImageMagick not on PATH) was
  **resolved on 2026-12-03**: `scripts/enable-cdm-path.ps1` added both
  directories to the User PATH and `verify-windows.ps1` now exits 0 with
  identical-formula CDM F1=1.0 (evidence/cdm/). WSL is not installed, so the
  native Windows CDM path is used.

### Results so far

| Run | Pages | text Edit-dist | reading-order Edit-dist | TEDS | CDM |
|---|---|---|---|---|---|
| smoke-10 (PPT-only, existing) | 10 | **0.000554** | **0.0** | n/a (0 samples) | n/a (0 samples) |
| **representative-10 (four metrics, PASS)** | 10 | **0.007012** | **0.149708** | **96.98** (0.9698 raw) | **99.77** (0.9977 raw) |
| **full 1,651 (PASS)** | 1,651 | **0.029693** | **0.116099** | **95.9490** | **98.3123** |

Representative-10 details: official default config (`max_new_tokens=0`), GPU_HYBRID
strictly proven, 10/10 PASS with zero timeouts/errors, wall clock 895 s
(per-page 20.0-188.1 s), overall notebook aggregation 98.6826. Metric page
denominators: text 9, reading-order 10, formula/CDM 3, table/TEDS 3 pages;
CDM samples 31 (0 timeout/0 error), TEDS samples 4 (0 error). This is a
`smoke` evidence level (hard-subset pages mixed with v1.5 pages), not a
full-benchmark or official score. Evidence package: `evidence/vl08-rep10/`,
report: `docs/vl08-representative-smoke-2026-12-03.md`.

The PPT-only smoke is reproducible byte-for-byte (fingerprint
`522d0f75cd19...`), but its page set is the first 10 filenames sorted
alphabetically (all PPT2PDF / English / single-column / v1.5) and therefore
contains no formula or table GT. It proves plumbing, not quality.

### Targets for the representative / full runs

Same acceptance thresholds as the repo's validated PaddleOCR-VL-1.6 baseline:
text Edit-dist < 0.10, reading-order Edit-dist < 0.20, TEDS > 0.85,
CDM > 0.85 (raw 0-1 scale). Reference PaddleOCR-VL-1.6 local results: text
0.035251, RO 0.129328, TEDS 0.929792, CDM 0.965605 (full 1,651, 2026-08-06).

## MDPBench

- Public split 2,720 pages (17 languages, 680 digital + 2,040 photographed),
  GT 69.6 MB, images 7.1 GB, official code MIT.
- Status: **data + official code provisioned and verified (2026-12-03)** -
  2,723/2,723 files sha256 OK (7.52 GB), 17 languages x 160 pages, 680 digital /
  2,040 photographed; official code at commit 5770b5c; non-CDM evaluator smoke
  passed on a demo subset with the existing OmniDocBench venv; CDM path still
  needs Node.js/xeCJK/Source Han Sans/scikit-image (or port the working
  OmniDocBench CDM modules). See `benchmarks/mdpbench/`.
- No PaddleOCR-VL-1.8 entry exists on the public leaderboard (PaddleOCR-VL-1.6
  Overall 78.9) -> this work will produce a new baseline, not a reproduction of
  a published official score.
- **Evaluation environment is READY**: isolated Python 3.11 venv (148 packages),
  non-CDM re-validation matches the official demo smoke exactly (Overall All
  86.2 / Digit. 94.1 / Photo. 84.6), and CDM is integrated by adapting the
  already-working OmniDocBench patched CDM modules (no Node.js/xeCJK needed).
  Four real-formula CDM validation: en_same 1.000 / en_near 0.833 /
  zh_cjk_same 1.000 / zh_near 0.947 (grouped All 0.9450). Caveat: formula
  scores use a Windows-native CDM backend and are not bit-comparable with the
  official leaderboard's xelatex stack; report with that qualifier.
- Metric aggregation differs from OmniDocBench (page-level mean of available
  text/formula/table task scores x100, with digital/photo/language breakdowns),
  so cross-benchmark numbers are not directly comparable.
- See `benchmarks/mdpbench/README.md`.

### Full-coverage official result -- 2,720 / 2,720 pages (2026-12-06)

| Metric | Raw | Reported (0-100) |
|---|---:|---:|
| Overall official MDPBench score | -- | **90.2** |
| -- digital | -- | 93.2 |
| -- photographed | -- | 89.3 |
| Text Edit-distance | 0.076448 | 92.36 |
| Formula Edit-distance | 0.180674 | 81.93 |
| Formula CDM | 0.906000 | 90.60 |
| Table TEDS | 0.695099 | 69.51 |
| Reading-order Edit-distance | 0.112137 | 88.79 |

Coverage: all 2,720 public pages, all 17 languages (evaluator: official
MDPBench full mode + Windows-native CDM, 1,004.6 s). **Mixed decoding
caveat:** 2,546 pages use official defaults; the 174 previously missing
sub-legible photographed pages use the documented fixed variant
(`max_new_tokens=512, repetition_penalty=1.2, use_cache=True`) to suppress
degenerate repetition. Full report:
`docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`; evidence:
`evidence/mdpbench-full2720-fixed174/`.

### Previous pure-default subset -- 2,546 / 2,720 pages (93.6% coverage), 2026-12-05

| Metric | Raw | Reported (0-100) |
|---|---:|---:|
| Overall official MDPBench score | -- | **91.3** |
| -- digital | -- | 93.5 |
| -- photographed | -- | 90.6 |
| Text Edit-distance | 0.067651 | 93.23 |
| Formula Edit-distance | 0.181174 | 81.88 |
| Formula CDM | 0.906026 | 90.60 |
| Table TEDS | 0.727612 | 72.76 |
| Reading-order Edit-distance | 0.102217 | 89.78 |

Per-language overall: DE 94.1, EN 93.9, ES 84.6, FR 93.7, ID 91.0, IT 92.4,
NL 91.6, PT 91.9, VI 89.9 (Latin avg 91.5); AR 93.3, HI 93.6, JP 85.0,
KO 93.7, RU 90.9, TH 90.7, ZH 94.5, ZH-T 86.7 (Non-Latin avg 91.1).

Inference: GPU_HYBRID, single process, digital-first/size-ordered scheduling,
3-minute stall watchdog; 2,546 pages in ~34 h. **174 photographed pages were
skipped** as pathological (newspaper/report photos with >3-20 min/page
generation at the default `max_new_tokens=0` budget). This is therefore an
**explicitly partial-coverage official evaluation**: the GT subset is the exact
set of 2,546 predictions, and the numbers must not be quoted as the full
2,720-page score. Full report: `docs/VL09_MDPBENCH_BENCHMARK_2026-12-05.md`;
evidence: `evidence/mdpbench-partial-2546/`.

### Full 1,651-page inference (2026-12-04)

- Completed: **1,651/1,651 Markdown predictions** (GPU_HYBRID, official default
  config, 19.7 h wall, mean 42.7 s/page, fingerprint 5f466fc15c8f).
- 3 empty predictions: 2 are **correct empty-GT pages** (colorful textbook
  figure pages); 1 (`notes_f7f010b78016aeebd76e56d9283eb67f_5`) is a genuine
  empty output and is pending retry / will be reported as the single failed
  page (coverage 0.99939 > 0.998 gate).
- Watchdog: attempt 1 stopped after page 1631 (process exit); attempt 2
  completed the remaining pages. The PowerShell watchdog's merge loop was
  O(n^2) and did not finish, so the two attempts were merged deterministically
  by a Python rescue merge (all 1,651 md + ledger + schema-v2 `_run_stats.json`
  rebuilt, 0 missing). The watchdog merge loop is fixed in
  `scripts/run-adapter-with-watchdog.ps1` for future runs.
- Full four-metric scoring is **done** (Windows native CDM, full denominator).

**Full OmniDocBench v1.6 result (1,651-page denominator):**

| Metric | Raw | Reported | Threshold | Verdict | Denominator |
|---|---:|---:|---|---|---:|
| Text Edit-distance | 0.029693 | 2.9693 | < 0.10 | PASS | 1557 |
| Reading-order Edit-distance | 0.116099 | 11.6099 | < 0.20 | PASS | 1638 |
| Table TEDS | 0.959490 | 95.9490 | > 85 | PASS | 458 |
| Formula CDM | 0.983123 | 98.3123 | > 85 | PASS | 313 pages / 2352 samples |

Strict prediction gate: valid 1650/1651, failed 1 (known allowed:
`notes_f7f010b78016aeebd76e56d9283eb67f_5`, model returned empty for non-empty
GT), unknown failures 0, coverage 0.9994 >= 0.998 -> PASS. Compared with the
repo's validated PaddleOCR-VL-1.6 full-set reference (text 0.035251 / RO
0.129328 / TEDS 92.9792 / CDM 96.5605), PaddleOCR-VL-1.8 improves all four
metrics on the same machine and harness. Full report:
`docs/VL09_FULL1651_BENCHMARK_2026-12-04.md`; evidence:
`evidence/vl09-full1651/`.