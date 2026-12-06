# Roadmap and mission status

Mission: PaddleOCR-VL-1.8 Day-0 enablement on Windows + Radeon 8060S and full
OmniDocBench v1.6 / MDPBench evaluation. Stage IDs follow the mission's
VL00-VL12 plan.

| Stage | Status (2026-12-03) | Next action |
|---|---|---|
| VL00 source/model/benchmark contract freeze | PARTIAL | finalize SOURCE_LOCK (done here), MODEL_LOCK hashes (done here), upstream-lock integration, MISSION_STATE |
| VL01 Windows ROCm clean environment | GO (with gaps) | setup/verify/collect scripts now provided here; wire evidence SHAs |
| VL02 official CPU reference pipeline | PARTIAL | fixed sample set, Transformers CPU reference, stage evidence |
| VL03 PP-DocLayoutV4 GPU enablement | NO_GO (not started) | Transformers+ROCm / ONNX AMDGPU EP evaluation, warp capability verdict |
| VL04 VLM ROCm enablement | PARTIAL | six-task matrix, KV cache, profiler, EOS/truncation, long generation |
| VL05 official pipeline integration | PARTIAL | GPU_FULL_CORE unavailable; CLI/PDF/Word/entry points |
| VL06 feature completeness | NOT_RUN | feature qualification matrix |
| VL07 adapter & profile engineering | PARTIAL | adapter manifest/scripts done here; reproduce.ps1 native-CDM dispatch + profile integration |
| VL08 smoke & stratified qualification | **PASS (rep-10 four-metric)** | next: 130-page stratified sample + CPU-vs-GPU quality comparison |
| VL09 full 1,651-page evaluation | **PASS (local baseline, page-level)** | text 0.0297 / RO 0.1161 / TEDS **96.5023** / CDM **98.5965**; overall **97.38**; 1650/1651 valid (1 known failure); see docs/VL09_FULL1651_BENCHMARK_2026-12-04.md |
| VL09 (MDPBench) | **PASS (100% coverage, documented mixed decoding)** | 2,720/2,720 pages evaluated with the official evaluator: overall **90.19**, table TEDS **75.97 page-level** (pooled 69.51 diagnostic); 2,546 pages official-default + 174 pages fixed decoding variant. The pure-default 2,546 subset (91.29/78.89) is a diagnostic only, not the official population; docs/VL09_MDPBENCH_FULL2720_2026-12-06.md |
| VL10 official score alignment / root cause | **COMPARED, metric convention corrected** | Official target: OmniDocBench 97.44, MDPBench 91.02 (full 2,720). Local page-level: OmniDocBench **97.38** (99.94%); MDPBench **90.19/91.02** (99.09%), table TEDS **75.97/78.70 (-2.73)**. The remaining gap is the 174-page fixed-decoding subset; the old table -9.19 was pooled reporting. See docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md |
| VL11 performance & stability | PARTIAL | baseline documented in docs/PERFORMANCE.md; batching is currently inert; long-run stability pending |
| VL12 clean-room reproduction / audit / RC | NOT_RUN | docs, negative tests, evidence pack, release gate |

## In flight (2026-12-03)

- **Full 1,651-page inference** running in the background
  (`predictions/vl18_rocm_full_1651`, watchdog job `pwsh-9707aec822634326`,
  started 10:11 local, official defaults, 20-minute stall watchdog). Observed
  early throughput about 1.5 pages/min -> estimated 17-40 h. Source page list:
  `tmp/vl18-full-pages.txt`; per-attempt logs live in the run directory.
- **MDPBench provisioning**: 7.73 GB / 3,049 files downloaded into
  `C:/Users/AMD/Desktop/paddleocr/mdpbench/data` (public images + GT), official
  evaluation code and dependency audit in progress.
- **MDPBench provisioning is DONE** (2026-12-03): 2,723/2,723 files sha256
  verified (7.52 GB), official code at commit 5770b5c, non-CDM evaluator smoke
  passed; CDM dependency gaps documented. See `benchmarks/mdpbench/`.
- **130-page stratified OmniDocBench sample is fixed pre-inference** (2026-12-03):
  14 equation_hard + 13 layout_hard + 13 table_hard + 90 v1.5 pages;
  58 English / 62 Simplified Chinese / 10 mixed+trad+other; seed and per-stratum
  SHA-256 recorded in `benchmarks/omnidocbench/strat130-2026-12-03/`. Inference
  is queued behind the 1,651-page run (single GPU).
- **MDPBench evaluation environment** is being prepared in an isolated venv
  (non-CDM re-validation + CDM path decision); the 2,720-page MDPBench
  inference can be launched later with `scripts/run-mdpbench-inference.ps1`.
- Mission state is tracked in the repository root `MISSION_STATE.json`.

When the full run finishes, `scripts/finalize-full-run.ps1` performs the whole
post-processing chain (prediction-tree hash, validation, four-metric CDM
scoring, scoring verify, strict prediction-set gate) and archives the scorer
outputs under `outputs/vl18/VL09/` in the evaluation repo.

## Immediate plan

1. P0: commit everything; finalize model/source locks; add hard per-page timeout;
   CDM PATH + `verify-windows.ps1` PASS (DONE 2026-12-03); wire evidence SHAs.
2. P1: representative 10-page four-metric smoke (DONE, PASS) -> 130-page
   stratified sample (selection fixed) with CPU-vs-GPU quality comparison
   (CPU reference config + six-task probe ready) and throughput baseline.
3. P2: full 1,651-page inference (20-48 h) + full CDM/TEDS scoring + provenance
   and evidence pack; compare with PaddleOCR-VL-1.6 local reference.
4. P3: MDPBench provisioning, evaluation integration and VL-1.8 baseline.
5. P4: documentation, negative tests, independent audit, release candidate;
   publication only after model-owner authorization.