# PaddleOCR-VL-1.8 on AMD ROCm — all test results (2026-12-06)

Single document that collects **every test conclusion** of this repository:
platform, backend validation, OmniDocBench v1.6, MDPBench, official-score comparison,
root-cause experiments, reproduction steps and evidence.

Official PaddleOCR-VL-1.8 benchmark scores (provided by the project side) are the
**baseline target** for this AMD ROCm reproduction.

---

## 1. Platform and software

| Item | Value |
|---|---|
| CPU | AMD Ryzen AI MAX+ PRO 395 |
| GPU | **AMD Radeon 8060S (gfx1151)**, 20 CU, 128 GiB UMA |
| OS | Windows 11 Pro 26200.9974 |
| GPU driver | AMD 32.0.22018.5 |
| Acceleration | **ROCm 7.2 / HIP 7.2.53211**, torch 2.9.1+rocm7.2.1 |
| Mode | **GPU_HYBRID** — VLM on GPU (bf16, SDPA MATH, batch=1); PP-DocLayoutV4 on Paddle CPU |
| Python | 3.12.10 (isolated `.venv-vl18-rocm`) |
| transformers | 5.21.1 |
| PaddlePaddle / PaddleX / PaddleOCR | 3.3.1 CPU / 3.8.0+gd45362897 (+2 patches) / 3.8.0+g6d014128f |
| Models | PaddleOCR-VL-1.8-0.9B + PP-DocLayoutV4 + doc-postprocess, SHA-256 locked, offline |
| CDM | Windows-native TeX Live 2026 + ImageMagick 7 + Ghostscript |

## 2. Executive summary: official vs local

### OmniDocBench v1.6 (full 1,651 pages)

| Metric | Official | Local (AMD ROCm) | Δ (local − official) |
|---|---:|---:|---:|
| **Total** | **97.44** | **97.10** | **−0.34** |
| Text Edit-distance ↓ | 0.0258 | 0.029693 | +0.0039 |
| Formula CDM ↑ | 98.35 | 98.3123 | −0.038 |
| Table TEDS ↑ | 96.56 | 95.9490 | −0.61 |
| Table structure TEDS-S ↑ | 98.31 | 97.8615 | −0.45 |
| Reading-order Edit-distance ↓ | 0.1131 | 0.116099 | +0.0030 |

- Total formula (verified against the official numbers): mean of text
  `(1−edit)×100`, formula CDM, table TEDS → official 97.44, local **97.10**.
- Local reproduction level: **99.65 % of official**.

### MDPBench (public set, 2,720 pages, 100 % coverage)

| Metric | Official | Local (AMD ROCm) | Δ |
|---|---:|---:|---:|
| **Total** | **91.02** | **90.2** | **−0.82** |
| Digital documents | 93.51 | 93.2 | −0.31 |
| Photographed documents | 90.08 | 89.3 | −0.78 |
| Text recognition | 92.99 | 92.36 | −0.63 |
| Formula recognition | 87.20 | components: Edit 81.93 / CDM 90.60 | — (different aggregation granularity) |
| Table recognition (TEDS) | 78.70 | 69.51 | −9.19 |
| Reading order | 89.55 | 88.79 | −0.76 |
| Latin languages | 90.93 | 90.2 | −0.73 |
| Non-Latin languages | 91.80 | 90.1 | −1.70 |

- Local reproduction level: **99.10 % of official**.
- **Coverage/decoding caveat:** 2,546/2,720 pages use official-default decoding;
  the 174 previously missing sub-legible photographed pages use a documented fixed
  decoding variant (`max_new_tokens=512, repetition_penalty=1.2, use_cache=True`,
  174/174 PASS) because official defaults enter degenerate hallucination/repetition
  loops (up to 1,630 s and 73,558 chars on a single page).
- Pure-default 2,546-page subset (different denominator, reference only): total **91.3**
  (digital 93.5 / photo 90.6; text 93.23; formula Edit 81.88 / CDM 90.60;
  TEDS 72.76; RO 89.78; Latin 91.5 / non-Latin 91.1).

## 3. Backend / adaptation validation

| Test | Result | Evidence |
|---|---|---|
| ROCm/HIP runtime verification | **GO** | `scripts/verify-rocm.ps1` |
| Torch ops physical-ROCm probe | **GFX1151_PHYSICAL_ROCM_GO** (0 failures) | `evidence/vl01/torch-ops.json` |
| Official pipeline backend proof | **GPU_HYBRID**; VLM 608 param tensors on `cuda:0` bf16; gfx1151; HIP 7.2.53211 | `evidence/vl05/backend_proof.vl05-hybrid-demo.json` |
| Adapter prerequisites + one-page probe | **VERIFY OK**; 1 page in 14.0 s; backend proof GPU_HYBRID | `evidence/verify-probe/` |
| Windows-native CDM gate | PASS (identical-formula F1 = 1.0; CJK formula) | `evidence/cdm/` |
| GPU_FULL_CORE | not achievable (PP-DocLayoutV4 has no Windows Paddle ROCm backend) | `docs/GPU_BACKEND_PROOF.md` |

## 4. OmniDocBench v1.6 results

### 4.1 Full set (1,651 pages)

- Inference: 1,651/1,651 Markdown predictions, 19.7 h, mean 42.7 s/page,
  fingerprint `5f466fc15c8f`.
- Strict prediction gate: valid 1,650/1,651, 1 known failure
  (`notes_f7f010b78016aeebd76e56d9283eb67f_5`, empty output for non-empty GT),
  unknown failures 0, coverage 0.9994 → PASS.
- Four-metric result (official evaluator, Windows-native CDM, full denominator):

| Metric | Raw | Reported | Threshold | Verdict | Denominator |
|---|---:|---:|---|---|---:|
| Text Edit-distance | 0.029693 | 97.03 (1−edit) | <0.10 | PASS | 1,557 |
| Reading-order Edit-distance | 0.116099 | 88.39 (1−edit) | <0.20 | PASS | 1,638 |
| Table TEDS | 0.959490 | 95.9490 | >85 | PASS | 458 |
| Table structure TEDS-S | 0.978615 | 97.8615 | — | — | 458 |
| Formula CDM | 0.983123 | 98.3123 | >85 | PASS | 313 pages / 2,352 samples |

- Total (official formula, mean of text score/CDM/TEDS): **97.10**.
- Evidence: `evidence/vl09-full1651/` (metric result, run summary, prediction summary/tree,
  verification logs, metrics summary).
- Report: `docs/VL09_FULL1651_BENCHMARK_2026-12-04.md`.

### 4.2 Stratified 130-page sample (hard-subset enriched)

| Metric | Result |
|---|---:|
| Text Edit-distance | 0.043241 |
| Reading-order Edit-distance | 0.165834 |
| Table TEDS | 97.0616 |
| Formula CDM | 98.7063 |
| Validity | 130/130 valid, 0 failed, coverage 1.0 |

Report/evidence: `docs/BENCHMARKS.md`, `evidence/vl08-strat130/`.

### 4.3 Representative 10-page four-metric smoke

text 0.00701166 / RO 0.14970760 / TEDS 96.978648 / CDM 99.770370;
10/10 PASS, 0 timeout/error, 895 s. `docs/vl08-representative-smoke-2026-12-03.md`.

## 5. MDPBench results

### 5.1 Full public set (2,720 pages, mixed documented decoding)

Official MDPBench `full` evaluator (includes Windows-native CDM), 1,004.6 s:

| Metric | Raw | Reported |
|---|---:|---:|
| Overall | — | **90.2** |
| Digital / Photographed | — | 93.2 / 89.3 |
| Text Edit-distance | 0.076448 | 92.36 |
| Formula Edit-distance | 0.180674 | 81.93 |
| Formula CDM | 0.906000 | 90.60 |
| Table TEDS | 0.695099 | 69.51 |
| Table TEDS structure-only | 0.737922 | 73.79 |
| Reading-order Edit-distance | 0.112137 | 88.79 |

Per-language overall: DE 93.3, EN 93.9, ES 84.6, FR 86.2, ID 90.4, IT 92.4,
NL 91.6, PT 92.0, VI 87.7 (Latin avg 90.2); AR 93.2, HI 93.3, JP 84.7, KO 93.5,
RU 88.9, TH 87.8, ZH 94.5, ZH-T 85.0 (non-Latin avg 90.1).

Evidence: `evidence/mdpbench-full2720-fixed174/`; report:
`docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`.

### 5.2 Missing-page fix (root cause + rerun)

- Root cause: sub-legible photographed newspaper crops → VLM language-prior
  hallucination (memorised English bibliography) → greedy decoding without
  repetition penalty loops until the 8,192-token/crop ceiling → 15–30 min/page,
  output up to 3.9× GT. Evidence: page 1 output 73,558 chars vs 18,853 GT
  (99.5 % ASCII/English, GT German; GT contains none of the hallucinated strings);
  10 lines >1,000 chars account for 61.8 % of output.
- Experiment: same page with `repetition_penalty=1.2 + max_new_tokens=512 + use_cache`
  → **101.5 s, 14,232 chars, no runaway loop**; 4 hard sample pages (incl. 42.8 MB
  zh-CHT_newspaper_15) completed in 34–514 s with real transcriptions.
- Rerun: **174/174 PASS, 0 failed, 0 watchdog kills, ~4.2 h**; output/GT char ratio
  median 0.97; 7 pages retain bounded residual repetition (512-token cap).
- Report: `docs/MDPBENCH_HALLUCINATION_ROOT_CAUSE_2026-12-06.md`,
  `docs/MDPBENCH_FIXED_RERUN_2026-12-06.md`.

## 6. Reproduction

```powershell
# OmniDocBench full 1,651 (watchdog + finalize: hash→validate→score→verify→strict gate)
powershell -ExecutionPolicy Bypass -File scripts\run-adapter-with-watchdog.ps1 `
  -ImgDir <images> -PageList <pages> -OutDir <pred> -ModelsRoot <models> -VenvPython <venv>
powershell -ExecutionPolicy Bypass -File scripts\finalize-full-run.ps1 `
  -EvalRepo <eval> -PredictionDir <pred> -EvidenceDir <evidence>

# MDPBench full 2,720 (official evaluator, mixed decoding documented)
powershell -ExecutionPolicy Bypass -File scripts\finalize-mdpbench.ps1 -Mode full `
  -PredDirs <fixed>,<root>,<partA>,<partB>,<partC>,<partD>
```

## 7. Evidence index

| Path | Content |
|---|---|
| `evidence/vl01/` | torch-op / physical ROCm evidence |
| `evidence/vl04/, vl05/` | VLM GPU evidence, backend proof GPU_HYBRID |
| `evidence/verify-probe/` | adapter verify + one-page probe (VERIFY OK, 14.0 s) |
| `evidence/cdm/` | Windows-native CDM gate |
| `evidence/vl09-full1651/` | OmniDocBench full-set metric/run/prediction evidence |
| `evidence/vl08-strat130/` | stratified 130-page evidence |
| `evidence/mdpbench-full2720-fixed174/` | MDPBench full-set official evidence |
| `evidence/mdpbench-hallucination/` | runaway-loop crops and block outputs |
| `docs/VL09_FULL1651_BENCHMARK_2026-12-04.md` | OmniDocBench full report |
| `docs/VL09_MDPBENCH_FULL2720_2026-12-06.md` | MDPBench full report |
| `docs/MDPBENCH_HALLUCINATION_ROOT_CAUSE_2026-12-06.md` | MDPBench root cause |
| `docs/MDPBENCH_FIXED_RERUN_2026-12-06.md` | fixed-decoding rerun record |

## 8. Conclusion and gaps

- Both benchmarks were completed end-to-end on this Windows + gfx1151 machine with
  official evaluators and local evidence:
  - OmniDocBench v1.6: **97.10 / 97.44 (99.65 % of official)**, 1,651/1,651 pages.
  - MDPBench: **90.2 / 91.02 (99.10 % of official)**, 2,720/2,720 pages
    (documented mixed decoding; pure-default subset 91.3).
- Main gaps vs official: MDPBench table TEDS (−9.19), MDPBench non-Latin (−1.70),
  OmniDocBench table TEDS (−0.61) and text edit (+0.0039). Candidate causes: CPU layout,
  no FLASH/EFFICIENT SDPA, batch=1, and the documented MDPBench decoding variant.
- Remaining enablement items: GPU layout (VL03), official-score alignment (VL10,
  no published score), long-run stability (VL11), release gate (VL12).
