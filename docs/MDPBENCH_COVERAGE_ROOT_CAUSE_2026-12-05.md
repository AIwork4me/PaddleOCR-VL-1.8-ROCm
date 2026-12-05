# MDPBench 93.6% coverage -- root-cause analysis (2026-12-05)

## The evaluation itself was not blocked

The official MDPBench evaluator (`full` mode incl. Windows-native CDM) completed
in **811.6 s** on the 2,546 pages that had predictions. The incompleteness is
**inference coverage**, not evaluation: 174/2,720 pages never produced
predictions, so the official GT subset covered 2,546 pages (93.60%).

## Measured facts

| Fact | Value |
|---|---|
| Pages with predictions | 2,546 / 2,720 (93.6%) |
| Pages killed by the 3-6 min no-progress watchdog (distinct) | 87 (86 of them in the missing set) |
| Missing pages never attempted before the time budget ended | 88 |
| Per-page inference time (measured, 2,546 pages) | median **28.2 s**, p90 83.5 s, p99 186.7 s, max **776.5 s** |
| Total in-page inference time | 28.59 h (mean 40.4 s/page) |
| Total layout elements on completed pages | 55,373 |
| Measured cost per layout element | **1.86 s/element** |
| Layout elements on the 174 missing pages | 11,759 (17.5% of all elements) |
| Predicted pure inference time for the missing pages | **~6.1 h** (÷ 1.86 s/element) |

## Root cause chain

1. **MDPBench's photographed subset is extremely dense.** The pages that are
   missing are photographed newspaper/report scans: median **35 layout
   elements** per page vs **14** for the completed pages (p90 176, max 298).
   Examples: `fr_newspaper_46*` 267 elements; `zh-CHT_newspaper_15*` 298
   elements (10,287 x 14,664 px).
2. **PaddleOCR-VL recognises one crop per layout element, sequentially.**
   At batch=1 on the 20-CU gfx1151 iGPU, each VLM call costs ~1.5-4 s
   (measured average 1.86 s/element), so page latency scales with element
   count: 14 elements -> ~30 s; 267 elements -> ~10-20 min.
3. **The watchdog systematically discarded exactly the densest pages.**
   The 3-6 min no-progress threshold is shorter than the natural latency of
   those pages, so they were stall-killed and blocklisted rather than run to
   completion. Direct experiment on one missing page
   (`fr_newspaper_46_indoor_light_top_blur_screen.jpg`, 267 elements):

   | Configuration | Result |
   |---|---|
   | official defaults (`max_new_tokens=0`) | still running at **14+ min** (killed) |
   | `--max-new-tokens 2048` | still running at **10+ min** (killed) |
   | `--vlm-batch 4` | still running at **11+ min** (killed) |

   -> A token cap does **not** fix the problem (call count dominates, not
   generation length), and crop batching as tested did not materialise a
   speedup on this page.
4. **Wall-clock budget.** Even at the measured 1.86 s/element the missing
   11,759 elements need ~6 h of pure inference (8-12 h with restarts and
   overhead). The session spent ~34 h on the first 2,546 pages and ended
   before a second uninterrupted pass could be scheduled; 88 missing pages
   were simply never reached.

## Consequences for the reported score

Missing pages are the hardest 17.5% of layout elements, so the partial
2,546-page result (overall 91.3) is likely **optimistic** relative to a
full 2,720-page score; it must stay labelled partial-coverage.

## How to complete (recommended)

1. **One uninterrupted pass for the 174 pages** (no short stall kill):
   page list `omnidocbench-amd-windows/tmp/mdpbench-missing-pages.txt`;
   run the adapter directly (no watchdog) or watchdog with
   `-StallMinutes 60 -MaxStallEvents 50`; resume/ledger prevents duplicates.
   Expected 6-12 h; no other workload on the GPU.
2. Re-run the official evaluation:
   `scripts\finalize-mdpbench.ps1 -Mode full` (~14 min; merges all
   prediction dirs, builds the exact GT subset, runs official evaluator).
3. Update `docs/VL09_MDPBENCH_BENCHMARK_2026-12-05.md`, README, BENCHMARKS
   with 2,720/2,720 coverage and the final full-set score.

## Alternatives if latency must be reduced

- **Reduce per-call cost**: lower the processor max-pixels for VLM crops
  (fewer vision tokens per call) -- validate accuracy impact first.
- **Reduce call count**: merge layout line blocks into paragraph blocks
  (e.g. `merge_layout_blocks` / custom grouping). Changes pipeline output
  w.r.t. official defaults; must be labelled a variant.
- Do **not** rely on: token cap alone, crop batching (tested, no gain on the
  pathological page), or 2-4 parallel processes (measured slower on this iGPU).