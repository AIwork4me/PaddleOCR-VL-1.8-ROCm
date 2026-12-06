# PaddleOCR-VL-1.8-ROCm

Windows + AMD Radeon enablement and benchmark integration for **PaddleOCR-VL-1.8**
(PP-DocLayoutV4 + PaddleOCR-VL-1.8-0.9B) on AMD Radeon 8060S (gfx1151), plus
OmniDocBench v1.6 and MDPBench evaluation glue.

> **PRE-RELEASE / PRIVATE.** PaddleOCR-VL-1.8 weights and source are pre-release
> materials. This repository is private until the model owner authorizes public
> release. Model weights are not redistributed here. Benchmark numbers in this
> repository are local engineering evidence, not official scores.

## Target and current status (2026-12-03)

| Area | Status | Evidence |
|---|---|---|
| Windows native ROCm runtime (torch 2.9.1+rocm7.2.1, gfx1151) | **GO** | `scripts/verify-rocm.ps1`, `evidence/vl01/torch-ops.json` |
| Official PaddleOCR-VL-1.8 pipeline | **GO (GPU_HYBRID)** | `evidence/vl05/backend_proof.vl05-hybrid-demo.json` |
| VLM on GPU | **GO** (608 params `cuda:0` bf16) | same + `evidence/vl04/` |
| Layout model on GPU | not available (Paddle CPU only on Windows) | GPU_HYBRID declared and enforced |
| 10-page PPT smoke | **10/10 PASS**, byte-reproducible | `evidence/vl08/` |
| OmniDocBench v1.6 dataset + Windows native CDM | **READY - CDM gate PASS** | `evidence/cdm/verify-windows-2026-12-03.log` |
| Representative 10-page four-metric smoke | **PASS** - text 0.0070 / RO 0.1497 / TEDS 96.98 / CDM 99.77 | `docs/vl08-representative-smoke-2026-12-03.md` |
| Full 1,651-page OmniDocBench | **PASS** - text 0.0297 / RO 0.1161 / TEDS 95.95 / CDM 98.31 | `docs/VL09_FULL1651_BENCHMARK_2026-12-04.md` |
| MDPBench | **full-coverage official eval: overall 90.2 on 2,720/2,720 pages** (2,546 default + 174 documented fixed decoding; pure-default 2,546 subset: 91.3) | `docs/VL09_MDPBENCH_FULL2720_2026-12-06.md` |

Detailed stage-by-stage mission status: `docs/ROADMAP.md`. Latest progress review:
`docs/PROGRESS_REVIEW_2026-12-03.md`.

## Hardware / software

- AMD Ryzen AI MAX+ PRO 395, Radeon 8060S (gfx1151, 20 CU), 128 GiB UMA,
  Windows 11 26200.9974, GPU driver 32.0.22018.5.
- Python 3.12 isolated venv `.venv-vl18-rocm`: torch 2.9.1+rocm7.2.1 (HIP
  7.2.53211), transformers 5.21.1, paddlepaddle 3.3.1 (CPU), PaddleX 3.8.0
  (develop_zjy @ d4536289 + 2 patches), PaddleOCR 3.8.0
  (feat/paddleocr-vl-1.8 @ 6d014128fa).
- Exact versions: `docs/ENVIRONMENT.md`, `locks/`, `patches/paddlex/`.

## Quickstart

```powershell
# 1) Runtime environment (needs uv + TheRock ROCm 7.2.1 wheelhouse + source checkouts)
powershell -ExecutionPolicy Bypass -File scripts\setup-rocm.ps1 `
  -Wheelhouse C:\path\to\wheelhouse-rocm-7.2.1 -Vl18SrcRoot C:\path\to\vl18-src
powershell -ExecutionPolicy Bypass -File scripts\verify-rocm.ps1

# 2) Models (fetch + verify the archives in locks/MODEL_LOCK.json)
powershell -ExecutionPolicy Bypass -File adapters\paddleocr-vl-1.8\setup.ps1 `
  -ModelsRoot C:\path\to\vl18-models

# 3) Install the adapter into the evaluation repo and run
Copy-Item -Recurse .\adapters\paddleocr-vl-1.8 <omnidocbench-repo>\adapters\
# see adapters/paddleocr-vl-1.8/README.md for the exact adapter command

# 4) OmniDocBench scoring (Windows native CDM)
powershell -ExecutionPolicy Bypass -File scripts\enable-cdm-path.ps1 -SessionOnly
# see benchmarks/omnidocbench/README.md
```

## Repository layout

```
adapters/paddleocr-vl-1.8/   Official-pipeline adapter (drop-in for omnidocbench-amd-windows)
  configs/                   GPU_HYBRID PaddleX pipeline YAML
  01-models/                 locked model archive fetcher (SHA-256 verified)
  02-runtime/                torch-op verification, VLM probe, CPU reference runner
patches/paddlex/             Minimal PaddleX source patches (device pin + left padding)
configs/omnidocbench/        Scoring configs (representative smoke + full 1,651)
profiles/omnidocbench/       DRAFT reproduce.ps1 profiles (native-CDM dispatch pending)
benchmarks/omnidocbench/     End-to-end instructions (adapter + scorer + gates)
benchmarks/mdpbench/         MDPBench assets, protocol and integration plan
locks/                       MODEL_LOCK, SOURCE_LOCK, frozen requirements
scripts/                     setup-rocm, verify-rocm, collect-hardware-evidence, CDM PATH, helpers
evidence/                    Curated raw evidence (torch ops, backend proof, run stats, scoring)
docs/                        Environment, backend proof, performance, benchmarks, roadmap, audits
```

## Known limitations

- PP-DocLayoutV4 runs on Paddle CPU on Windows -> official pipeline mode is
  `GPU_HYBRID`; `GPU_FULL_CORE` is not achievable until a Windows Paddle ROCm
  (or a validated Transformers/ONNX layout route) exists.
- SDPA FLASH/EFFICIENT kernels are unavailable on this Windows ROCm build;
  MATH backend is used.
- PaddleX forces VLM local batch size to 1; batching and hard per-page
  timeouts are open performance/reliability items (docs/PERFORMANCE.md).
- WSL is not installed on this machine; CDM runs natively on Windows.
- OmniDocBench full-set evaluation is done (`docs/VL09_FULL1651_BENCHMARK_2026-12-04.md`);
  MDPBench full-coverage official evaluation is done
  (`docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`, mixed decoding documented);
  see docs/ROADMAP.md for remaining enablement items.

## License / third-party notices

Our code is Apache-2.0 (see `LICENSE`). PaddleX/PaddleOCR are Apache-2.0;
OmniDocBench is Apache-2.0; MDPBench code is MIT and data is Apache-2.0.
Model weights are not included. See `NOTICE`.

## Related repositories

- Evaluation harness: https://github.com/AIwork4me/omnidocbench-amd-windows
- OmniDocBench upstream: https://github.com/opendatalab/OmniDocBench
- MDPBench: https://github.com/Yuliang-Liu/MultimodalOCR