# MDPBench 2,720-page adaptation and inference run (2026-12-04)

Status: **in progress** (this file is updated as the run advances).

## Goal

Run the official PaddleOCR-VL-1.8 pipeline (GPU_HYBRID: VLM on ROCm gfx1151,
PP-DocLayoutV4 on CPU) over the full public MDPBench set (2,720 pages, 17
languages x 160 pages, 680 digital + 2,040 photographed) and score it with
the official MDPBench evaluator (text Edit-distance, formula Edit-distance,
table TEDS, formula CDM; page-level mean x 100).

## Inference setup

- Adapter: `adapters/paddleocr-vl-1.8/run_adapter.py` (same adapter as OmniDocBench).
- Models: locked `vl18-models/PaddleOCR-VL-1.8_infer` + `PP-DocLayoutV4_infer`,
  offline; `PADDLEOCR_VL_MAX_NEW_TOKENS` default (8192 per crop), `--vlm-batch -1`.
- Environment: `.venv-vl18-rocm` (torch 2.9.1+rocm7.2.1, HIP 7.2, bf16 sdpa MATH).
- Page list: `mdpbench/manifests/mdpbench-pages.txt` (2,720 pages).
- Predictions: `omnidocbench-amd-windows/predictions/vl18_rocm_mdpbench_2720*`.
- Watchdog: `scripts/run-adapter-with-watchdog.ps1` (resume by existing md,
  stall-based process-tree restart, per-page ledger/fingerprint, no BOM).

## Scheduling lessons (recorded for reproducibility)

1. Two/four parallel inference processes are **slower** than one on this
   iGPU (GPU contention outweighs latency hiding): single process wins.
2. MDPBench photographs are highly variable: median page ~27 s, but some
   15-43 MB newspaper pages exceed 6-20 minutes (long generations on dense
   repeated content). The watchdog therefore skips (stall-kills) pages that
   make no progress for 6 minutes and records them; a blocklist prevents
   retrying them on later resumes.
3. Ordering matters: **digital pages first (no photograph-condition suffix),
   then photographed pages by file size ascending**, with the blocklist
   excluded. This keeps throughput ~1.5-3 pages/minute.

## Progress record

```
ar        52/160
de       134/160
en       160/160
es       134/160
fr       119/160
hi        83/160
id        35/160
it        58/160
jp        32/160
ko        36/160
nl        30/160
pt        42/160
ru        19/160
th        54/160
vi        33/160
zh       160/160
zh-CHT    36/160
TOTAL 1217 / 2720
```

At the time of writing: 1,217/2,720 pages have predictions; en and zh are
complete (160/160 each); the remaining languages are partially complete.
Estimated remaining wall time: ~15-17 h.

## Scoring plan

When inference stops (either full coverage or the deadline), run:

```powershell
# merge prediction dirs, build the exact GT subset, run official evaluator
scripts\finalize-mdpbench.ps1 -Mode full
```

`finalize-mdpbench.ps1` merges all `vl18_rocm_mdpbench_2720*` directories,
builds the exact GT subset for the pages with predictions, applies the
Windows-native CDM bridge, and runs the official MDPBench `full` evaluation
(17-language overall + per-language metrics). Coverage is printed and stored
in `subset.json`; a partial run is explicitly labelled partial.

## Evidence locations

- Predictions + ledger: `predictions/vl18_rocm_mdpbench_2720*`
- Inference logs: `outputs/vl18/VL09/mdpbench-*.log`
- Evaluation: `outputs/vl18/MDPBench/` (created by finalize-mdpbench.ps1)
- Skip list: `omnidocbench-amd-windows/tmp/mdpbench-skip.json`