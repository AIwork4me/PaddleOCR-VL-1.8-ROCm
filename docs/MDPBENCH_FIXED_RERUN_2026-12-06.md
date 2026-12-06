# MDPBench missing pages -- fixed-decoding rerun (2026-12-06)

Root cause: `docs/MDPBENCH_HALLUCINATION_ROOT_CAUSE_2026-12-06.md`.
Because the 174 missing MDPBench pages are sub-legible photographed
newspapers, official-default inference enters long repetition loops
(hallucinated memorised English text) and takes 15-30 min/page.

## Fix

Adapter/CLI additions (fingerprint-covered; use a fresh out dir):

- `--repetition-penalty P` -> forwarded through PaddleX `pipeline.predict`
  (`repetition_penalty`) into HF `generate`; breaks self-reinforcing loops.
- `--max-new-tokens N` -> per-crop token cap; bounds the remaining long tail.
- `--use-cache` -> forces HF `generate(use_cache=True)` via
  `vlm_extra_args` (model generation_config ships `use_cache=false`, which
  makes decoding recompute the prefix every token).

Chosen configuration for the rerun:

```
--max-new-tokens 512 --repetition-penalty 1.2 --use-cache
```

## Measured effect (same machine, same page)

| Page / config | seconds | output chars | loops |
|---|---:|---:|---|
| de_newspaper_20_...oblique, official defaults | 1,629.9 | 73,558 | runaway (H. x2038, English hallucination) |
| same page, fixed config | **101.5** | **14,232** | none (residual 8-gram x13) |
| fr_newspaper_46.jpg (previously killed) | 257.0 | 33,009 vs GT 35,570 (ratio 0.93) | none (8-gram x1), real French transcription |
| zh-CHT_newspaper_15.jpg (42.8 MB, previously killed) | 513.6 | 9,981 | bounded |
| th_report_7_indoor_light_top_hold.png (bright loop page) | 33.6 | 922 | none |
| nl_newspaper_46...png | 116.4 | 14,723 | none |

## Rerun

- Page list: `omnidocbench-amd-windows/tmp/mdpbench-missing-pages2.txt` (174 pages)
- Command:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run-adapter-with-watchdog.ps1 `
  -ImgDir C:\Users\AMD\Desktop\paddleocr\mdpbench\data\MDPBench_img_public `
  -PageList ...\tmp\mdpbench-missing-pages2.txt `
  -OutDir  ...\predictions\vl18_rocm_mdpbench_missing_fixed `
  -ModelsRoot C:/Users/AMD/Desktop/paddleocr/vl18-models `
  -VenvPython ...\.venv-vl18-rocm\Scripts\python.exe `
  -MaxNewTokens 512 -RepetitionPenalty 1.2 -UseCache `
  -StallMinutes 45 -PollSeconds 30 -MaxStallEvents 100
```

- First pages: 101.5 s / 126.0 s / 142.4 s (about 2-3 min/page vs 15-30 min).
  Projected wall time for 174 pages: roughly 7-10 h.

## Evaluation plan

After the rerun completes:

1. Merge prediction dirs with **fixed dir first** (so fixed predictions for
   the 174 pages win over any older default-config leftovers):
   `finalize-mdpbench.ps1 -PredDirs <fixed>, <root>, <partA>..<partD>` —
   it builds the exact 2,720-page GT subset and runs the official evaluator.
2. Report the full 2,720-page official metrics, clearly labelled:
   **2,546 pages official-default decoding + 174 pages documented fixed
   decoding variant** (not a pure official-default full-set score). Also keep
   the previous 2,546-page pure-default subset numbers for comparison.
3. Update `docs/VL09_MDPBENCH_BENCHMARK_2026-12-05.md`, README, BENCHMARKS.
## Result (2026-12-06 15:38)

- Fixed run completed: **174/174 pages PASS, 0 failed, 0 watchdog kills**;
  wall time ~4.2 h; watchdog attempts: 1.
- Output quality: 174/174 predictions; output/GT char ratio median 0.97
  (min 0.20, max 2.84); 7 pages retain bounded residual repetition (no
  runaway; the 512-token cap bounds them).
- Full-set merge: 2,546 default + 174 fixed = **2,720/2,720 pages**.
- Official MDPBench `full` evaluation over 2,720 pages (1,004.6 s).
  Results: overall **90.19** (digital 93.2 / photo 89.3), text 92.36,
  formula Edit 81.93, formula CDM 89.97 official page-level (pooled 90.60),
  table TEDS **75.97 page-level** (pooled 69.51), RO 88.79.
  The pooled table value is not the official MDPBench task score; see
  `docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`.
- Report: `docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`; evidence:
  `evidence/mdpbench-full2720-fixed174/`.