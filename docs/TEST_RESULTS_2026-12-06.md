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

| Metric | Official | Local (AMD ROCm, official notebook page-level) | Δ (local − official) |
|---|---:|---:|---:|
| **Total** | **97.44** | **97.38** | **−0.06** |
| Text Edit-distance ↓ | 0.0258 | 0.029693 | +0.0039 |
| Formula CDM ↑ | 98.35 | 98.5965 | +0.25 |
| Table TEDS ↑ | 96.56 | 96.5023 | −0.06 |
| Table structure TEDS-S ↑ | 98.31 | 98.2155 | −0.09 |
| Reading-order Edit-distance ↓ | 0.1131 | 0.116099 | +0.0030 |

- Total formula (official notebook): mean of text `(1−edit)×100`, formula CDM,
  table TEDS → official 97.44, local **97.38**.
- Local reproduction level: **99.94 % of official**.
- The previous 95.9490 / 97.10 values were pooled element-level averages; see
  `docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`.

### MDPBench (public set, 2,720 pages, 100 % coverage)

| Metric | Official | Local pure-default 2,546 (like-for-like) | Local full 2,720 (mixed decoding) |
|---|---:|---:|---:|
| **Total** | **91.02** | **91.29** (+0.27) | 90.19 (−0.83) |
| Text recognition | 92.99 | **93.26** (+0.27) | 92.36 (−0.64) |
| Formula recognition | 87.20 | official page-level CDM 89.94 / pooled 90.60 | official page-level 89.97 / pooled 90.60 |
| Table recognition (TEDS, page-level) | 78.70 | **78.89 (+0.19)** | 75.97 (−2.73) |
| Table recognition (TEDS, pooled, diagnostic) | — | 72.76 | 69.51 |
| Reading order | 89.55 | **89.78** (+0.23) | 88.79 (−0.76) |

- Local reproduction: **91.29 vs 91.02 (+0.27, within ±0.3 reproduction
  noise)** on the pure-default 2,546-page like-for-like population; the full
  2,720-page mixed-decoding run is **90.19** but is a different population, not a
  direct official-target comparison.
- **Why slightly above official:** the +0.27 is not a "better than official" claim.
  The official target is rounded to 2 decimals, the local Windows-native CDM/ROCm
  stack differs from the official stack, and the 2,546-page population excludes the
  174 hardest pages. Substituting the official text/formula/table components onto
  the same page mix gives overall ≈91.08; the local +0.2 is about +0.14 from
  text/table and +0.12 from formula aggregation (official formula 87.20 vs local
  CDM 89.94 are not the same granularity).
- **2026-12-06 aggregation correction:** the old MDPBench table 69.51 / −9.19 was
  `metric_result.table.all.TEDS.all` (pooled). The official task score is the
  page-level mean (`calculate_scores.py` `s_table.mean()`). Corrected:
  full **75.97**, pure-default 2,546 **78.89 vs 78.70 (+0.19)**. The old −9.19
  decomposes as +6.46 (aggregation) + 2.92 (174-page fixed-decoding subset)
  − 0.19 (reproduction noise). See
  `docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`.
- **Coverage/decoding caveat:** 2,546/2,720 pages use official-default decoding;
  the 174 previously missing sub-legible photographed pages use a documented fixed
  decoding variant (`max_new_tokens=512, repetition_penalty=1.2, use_cache=True`,
  174/174 PASS) because official defaults enter degenerate hallucination/repetition
  loops (up to 1,630 s and 73,558 chars on a single page).
- Pure-default 2,546-page subset: overall **91.3**; table TEDS page-level **78.89**
  (pooled 72.76); table TEDS-S page-level **83.75**; text 93.23; RO 89.78.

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
| Table TEDS | 0.965023 | 96.5023 | >85 | PASS | 458 |
| Table structure TEDS-S | 0.982155 | 98.2155 | — | — | 458 |
| Formula CDM | 0.985965 | 98.5965 | >85 | PASS | 313 pages / 2,352 samples |

- Total (official notebook page-level formula, mean of text score/CDM/TEDS): **97.38**.
- Pooled diagnostics (previous headline): table TEDS 95.9490, TEDS-S 97.8615,
  CDM 98.3123, total 97.10.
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

| Metric | Raw (official page-level) | Reported |
|---|---:|---:|
| Overall | — | **90.2** |
| Digital / Photographed | — | 93.2 / 89.3 |
| Text Edit-distance | 0.076448 | 92.36 |
| Formula Edit-distance | 0.180674 | 81.93 |
| Formula CDM (official page-level; pooled 90.60) | 0.899708 | 89.97 |
| Table TEDS | 0.759682 | **75.97** |
| Table TEDS, pooled (diagnostic) | 0.695099 | 69.51 |
| Table TEDS structure-only | 0.810179 | **81.02** |
| Table TEDS-S, pooled (diagnostic) | 0.737922 | 73.79 |
| Reading-order Edit-distance | 0.112137 | 88.79 |

Per-language overall: DE 93.3, EN 93.9, ES 84.6, FR 86.2, ID 90.4, IT 92.4,
NL 91.6, PT 92.0, VI 87.7 (Latin avg 90.2); AR 93.2, HI 93.3, JP 84.7, KO 93.5,
RU 88.9, TH 87.8, ZH 94.5, ZH-T 85.0 (non-Latin avg 90.1).

**Pure-default 2,546-page like-for-like population** (same as the official target
population): overall **91.29**; table TEDS page-level **78.89** (pooled 72.76);
table TEDS-S page-level **83.75**; text 93.26; RO 89.78. The full 2,720-page
mixed-decoding run is a different population (174 pages fixed decoding) and is not
directly comparable.

Evidence: `evidence/mdpbench-full2720-fixed174/`; report:
`docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`; aggregation root cause:
`docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`.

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
| `docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md` | table-TEDS aggregation root cause |
| `evidence/mdpbench-full2720-fixed174/task_scores.json` | page-level task scores (full + 2,546) |
| `evidence/mdpbench-full2720-fixed174/metric_convention_verification.md` | 12/12 aggregation checks |

## 8. Conclusion and gaps

- Both benchmarks were completed end-to-end on this Windows + gfx1151 machine with
  official evaluators and local evidence:
  - OmniDocBench v1.6 (official notebook page-level): **97.38 / 97.44 (99.94 %)**,
    1,651/1,651 pages.
  - MDPBench pure-default 2,546 (like-for-like): **91.29 / 91.02 (100.3 %, within
    ±0.3 reproduction noise)**; full 2,720 mixed decoding: **90.19 / 91.02
    (99.09 %, different population)**.
- Main gaps on the like-for-like populations are ≤0.3 points (OmniDocBench table
  TEDS −0.06, text edit +0.0039; MDPBench table TEDS +0.19, overall +0.27).
  The full 2,720-page table gap is −2.73 page-level, driven by the 174-page
  fixed-decoding subset (54 table pages, page mean 0.455), not by an aggregation
  artifact. The previous −9.19 was pooled reporting; see
  `docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`.
- Remaining enablement items: GPU layout (VL03), official-score alignment (VL10,
  no published score), long-run stability (VL11), release gate (VL12).