# PaddleOCR-VL-1.8 Windows/gfx1151 delivery summary (2026-12-05)

Repository: **https://github.com/AIwork4me/PaddleOCR-VL-1.8-ROCm** (public since 2026-12-06,
authorized by the model owner; weights are not redistributed).

> **2026-12-06 update.** The full MDPBench 2,720-page run is complete (overall
> 90.2, mixed documented decoding). The metric convention was corrected: official
> task scores are page-level means, not pooled per-element means. Current
> page-level numbers: OmniDocBench table TEDS **96.5023**, overall **97.38**;
> MDPBench full 2,720 table TEDS **75.97 vs official 78.70 (-2.73)**, overall
> **90.19 vs 91.02**. The pure-default 2,546 subset (78.89/91.29) is a diagnostic
> only. See `docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`
> and `docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`. The numbers below are the
> 2026-12-05 partial-run snapshot; the table rows are annotated with the
> corrected page-level values.

## 1. Environment and backend proof

- Hardware: AMD Ryzen AI MAX+ PRO 395 / Radeon 8060S (gfx1151, 20 CU), 128 GiB UMA,
  Windows 11 Pro 26200.9974, driver 32.0.22018.5.
- Runtime: `.venv-vl18-rocm` (Python 3.12.10, torch 2.9.1+rocm7.2.1 / HIP 7.2,
  transformers 5.21.1, PaddlePaddle 3.3.1 CPU, PaddleX 3.8.0 editable,
  PaddleOCR 3.8.0 editable).
- Mode: **GPU_HYBRID** -- PaddleOCR-VL-1.8-0.9B VLM on the gfx1151 GPU
  (bf16, sdpa MATH), PP-DocLayoutV4 on Paddle CPU; official pipeline defaults
  (`max_new_tokens=0`), offline locked models.
- Adapter verify with one-page GPU_HYBRID probe: **VERIFY OK** (14.0 s for one
  book page, backend proof `GPU_HYBRID`); log: `evidence/verify-probe/`.
- Backend evidence: `evidence/vl01/` (torch-ops physical ROCm GO),
  `evidence/vl04/`, `evidence/vl05/`, `docs/GPU_BACKEND_PROOF.md`.

## 2. OmniDocBench v1.6 -- full 1,651 pages (PASS)

| Metric | Result | Threshold | Verdict | Denominator |
|---|---:|---|---|---:|
| Text Edit-distance | **0.029693** | < 0.10 | PASS | 1557 |
| Reading-order Edit-distance | **0.116099** | < 0.20 | PASS | 1638 |
| Table TEDS (page-level; pooled 95.9490) | **96.5023** | > 85 | PASS | 458 |
| Formula CDM (page-level; pooled 98.3123) | **98.5965** | > 85 | PASS | 313 pages / 2352 samples |

- Inference: 1,651/1,651 pages, 19.7 h, mean 42.7 s/page, fingerprint 5f466fc15c8f.
- Strict prediction gate: valid 1650/1651, 1 known failed page
  (`notes_..._5`, model returned empty for non-empty GT), unknown 0,
  coverage 0.9994 >= 0.998 -> PASS.
- Better than the repo's validated VL-1.6 full-set baseline on all four metrics
  (text -0.0056, RO -0.0132, TEDS +2.97 pooled / +3.52 page-level, CDM +1.75).
- Report: `docs/VL09_FULL1651_BENCHMARK_2026-12-04.md`; evidence:
  `evidence/vl09-full1651/`.
- Stratified 130-page sample (hard-subset enriched): text 0.043241 / RO 0.165834
  / TEDS 97.0616 / CDM 98.7063, 130/130 valid -> PASS;
  evidence `evidence/vl08-strat130/`.

## 3. MDPBench -- official evaluation on 2,546/2,720 pages (93.6% coverage)

| Metric | Raw | Reported (0-100) |
|---|---:|---:|
| Overall official MDPBench score | -- | **91.3** (digit 93.5 / photo 90.6) |
| Text Edit-distance | 0.067651 | 93.23 |
| Formula Edit-distance | 0.181174 | 81.88 |
| Formula CDM (official page-level; pooled 90.60) | 0.899391 | 89.94 |
| Table TEDS (2,546 diagnostic; pooled 72.76) | 0.788915 | **78.89** |
| Table TEDS-S (page-level; pooled 76.89) | 0.837485 | 83.75 |
| Reading-order Edit-distance | 0.102217 | 89.78 |

- Evaluator: official MDPBench (`MultimodalOCR @ 5770b5c9`) full mode;
  Windows-native CDM bridge (TeX Live 2026 + ImageMagick 7 + Ghostscript);
  evaluation wall time 811.6 s.
- Per-language overall: DE 94.1, EN 93.9, ES 84.6, FR 93.7, ID 91.0, IT 92.4,
  NL 91.6, PT 91.9, VI 89.9 (Latin avg 91.5); AR 93.3, HI 93.6, JP 85.0,
  KO 93.7, RU 90.9, TH 90.7, ZH 94.5, ZH-T 86.7 (Non-Latin avg 91.1).
- **Coverage caveat**: 174 photographed newspaper/report pages are missing.
  They exceeded the 3-minute no-progress watchdog on this iGPU with the
  default token budget (some need 3-20+ min/page); they were skipped and
  recorded (`tmp/mdpbench-skip.json` on the eval machine). The GT subset is
  exactly the 2,546 evaluated pages, so these numbers are a documented
  partial-coverage baseline, not the full 2,720-page score.
- Report: `docs/VL09_MDPBENCH_BENCHMARK_2026-12-05.md`; evidence:
  `evidence/mdpbench-partial-2546/`; methodology:
  `benchmarks/mdpbench/INFERENCE_RUN_2026-12-04.md`.

## 4. Engineering assets delivered

- Adapter `adapters/paddleocr-vl-1.8/`: pipeline factory/configs,
  backend proof, probe, `run_adapter.py` (schema-v2 stats, evidence dirs,
  resume, fail-closed backend proof).
- PaddleX patches: per-module device pin + batched-prompt left padding.
- Scripts: ROCm setup/verify, hardware evidence collector, CDM path enabler,
  watchdog runner (resume, stall-kill, BOM-less JSON, O(n) merge), full-run
  finalize (hash -> validate -> score -> verify -> strict prediction gate),
  MDPBench inference launcher, MDPBench official-evaluation finalizer
  (merge -> GT subset -> official evaluator -> evidence).
- Benchmarks: OmniDocBench stratified sampler/selection, MDPBench provisioning
  and official evaluator integration (patched CDM bridge), manifests.
- Locks: MODEL_LOCK (sha256 weights), SOURCE_LOCK (upstream commits),
  requirements locks.
- Docs: ENVIRONMENT, GPU_BACKEND_PROOF, PERFORMANCE, BENCHMARKS, ROADMAP,
  full OmniDocBench report, MDPBench report, MDPBench inference record,
  audits.

## 5. Stage status (VL00-VL12)

| Stage | Status |
|---|---|
| VL00 contract freeze | DONE (SOURCE_LOCK, MODEL_LOCK hashes) |
| VL01 Windows ROCm environment | DONE (GO verdict, evidence) |
| VL02 official CPU reference | PARTIAL (CPU reference configs + 6-task probe script; not fully run) |
| VL03 Layout GPU enablement | NOT DONE (PP-DocLayoutV4 stays on CPU; GPU layout not qualified) |
| VL04 VLM ROCm enablement | DONE (six-task probe, long-generation settings, backend proof) |
| VL05 official pipeline | DONE for GPU_HYBRID (GPU_FULL_CORE unavailable) |
| VL06 feature matrix | PARTIAL |
| VL07 adapter & profiles | DONE (adapter + watchdog + finalize tooling) |
| VL08 smoke/stratified | PASS (rep-10 + 130-page stratified) |
| VL09 OmniDocBench full | **PASS** (1651-page four metrics) |
| VL09 MDPBench | **PARTIAL PASS** (2,546/2,720 pages; overall 91.3) |
| VL10 official score alignment | PENDING (no published VL-1.8 score; local VL-1.6 comparison done) |
| VL11 performance & stability | PARTIAL (throughput/stability documented) |
| VL12 audit/RC | PARTIAL (evidence packs, docs; release gate not run) |

## 6. Remaining gaps

1. MDPBench: 174 pathological pages (93.6% -> 100%). Options: longer wall time,
   a documented max_new_tokens cap, or per-page retry with larger stall.
2. No published PaddleOCR-VL-1.8 OmniDocBench/MDPBench official score exists;
   VL10 stays pending until one is published.
3. GPU layout (VL03) and full GPU_FULL_CORE path not available with current
   PaddlePaddle ROCm build (paddlepaddle 3.3.1 CPU wheel).
4. Repo is public since 2026-12-06 (model-owner authorization); weights are not redistributed.

## 7. Reproduction

```powershell
# environment
scripts\setup-rocm.ps1; scripts\verify-rocm.ps1
# adapter prerequisites + one-page GPU_HYBRID probe
powershell -ExecutionPolicy Bypass -File adapters\paddleocr-vl-1.8\verify.ps1 -RunProbe -SampleImage <image>
# OmniDocBench full run (watchdog)
powershell -ExecutionPolicy Bypass -File scripts\run-adapter-with-watchdog.ps1 -ImgDir <images> -PageList <pages> -OutDir <pred> -ModelsRoot <models> -VenvPython <venv>
powershell -ExecutionPolicy Bypass -File scripts\finalize-full-run.ps1 -EvalRepo <eval> -PredictionDir <pred> -EvidenceDir <evidence>
# MDPBench inference + official evaluation
powershell -ExecutionPolicy Bypass -File scripts\run-mdpbench-inference.ps1 ...
powershell -ExecutionPolicy Bypass -File scripts\finalize-mdpbench.ps1 -Mode full
```