# Performance measurements (Windows + Radeon 8060S, GPU_HYBRID)

All numbers are wall-clock for `run_adapter.py` on this machine (single process,
VLM bf16 + sdpa MATH, layout on CPU, `--vlm-batch -1`).

## Measured

| Scenario | Page time | Notes |
|---|---|---|
| First 10-page PPT smoke (cold process, 2026-12-02) | 50.5-104.1 s, 793 s total | MIOPEN/kernel caches cold |
| Same 10 pages re-run (warm caches) | 5.0-14.8 s, **75.2 s total (7.5 s/page)** | outputs byte-identical to the first run |
| Table page (4 layout boxes, 1587 output chars) | 100.7 s | table HTML generation dominates |
| Formula page (29 boxes, 2590 chars) | 90.7 s | |
| Dense Chinese double-column page (75 boxes, 2775 chars) | 117.9 s | about 24 chars/s |
| Historical document page (41 boxes, 631 chars) | **> 9 min, did not return** | terminated; suspected long/repetitive generation to the token cap |

Dataset context: 1,651 GT pages, 4,355,166 total GT characters (mean 2,638,
p90 6,417, p99 12,531); 458 table pages, 313 formula pages.

## Root causes found in PaddleX

1. `PADDLEOCR_VL_MAX_NEW_TOKENS = 8192` in
   `paddlex/inference/models/doc_vlm/constants.py`: every crop may generate up
   to 8192 new tokens. At the measured ~12-16 tok/s this is ~9-11 minutes for a
   single pathological crop, matching the observed non-returning page.
2. `PADDLEOCR_VL_LOCAL_BATCH_SIZE = 1`, and the predictor forces the batch
   size back to 1 for PaddleOCR-VL local inference. Therefore earlier
   'batch8 vs batch1' A/B tests never actually batched (both ran batch=1);
   the markdown being byte-identical across the two runs confirms this.
3. The adapter's `--page-timeout` only labels a page TIMEOUT after it returns;
   it cannot interrupt a running generation, so a full run can stall.

## Hard-stall protection (watchdog)

`scripts/run-adapter-with-watchdog.ps1` wraps the adapter and enforces a hard
wall-clock stall limit: it polls the run ledger, and if no page completes for
`-StallMinutes` it kills the process tree, records that page as failed, and
restarts the adapter on the remaining pages in a fresh attempt directory. All
completed predictions are merged into `-OutDir` with a schema-v2 `_run_stats.json`
and an evidence summary (`<out>__evidence/watchdog-summary.json`). Example:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run-adapter-with-watchdog.ps1 `
  -ImgDir  <omnidocbench-repo>\eval-infra\01-omnidocbench\data\images `
  -PageList <fixed-page-list.txt> `
  -OutDir   <omnidocbench-repo>\predictions\vl18_rocm_smoke_rep10 `
  -ModelsRoot C:\path\to\vl18-models `
  -StallMinutes 8 -MaxNewTokens 0
```

Caption: `-MaxNewTokens 0` keeps the official per-crop default (8192). For a
latency-bounded smoke experiment set a smaller cap and state it in the evidence.

## Full-set estimate

- At dense-page throughput (~25-40 chars/s) the 4.36M-character set implies
  roughly **30-48 h**; light PPT-like pages run at 7.5 s/page. Planning range:
  **20-48 h** single process, highly content-dependent.
- For comparison, the repo's validated PaddleOCR-VL-1.6 llama.cpp HIP smoke
  ran 10 pages in 45.5 s (about 4.5 s/page) - the current VL-1.8 torch path is
  10-25x slower and needs optimization before a full run.

## Optimization plan (quality-preserving, must re-run full set if outputs change)

1. Add a hard per-page/pregeneration timeout wrapper in the adapter and
   classify+retry; never let one page stall a 1,651-page run.
2. Evaluate per-task `max_new_tokens` caps (text/table/formula) against a
   fixed stratified sample; freezing caps that provably do not truncate output.
3. Test whether raising `PADDLEOCR_VL_LOCAL_BATCH_SIZE` + the existing
   left-padding patch is numerically safe on ROCm; only then use batching.
4. Tune image resolution bounds (`min_pixels`/`max_pixels`) within the official
   processor semantics; measure quality impact on the stratified sample.
5. Warm the process (first pages) and record MIOPEN cache effects; publish
   cold/warm P50/P95 separately.
6. Memory: bf16 model allocates about 5.5-5.8 GB; UMA has ~96 GB visible, so
   memory is not the bottleneck - latency is.