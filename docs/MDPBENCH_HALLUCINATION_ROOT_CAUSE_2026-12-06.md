# MDPBench de_newspaper_20 -- runaway-output root cause (2026-12-06)

Target page: `de_newspaper_20_indoor_underexposure_flashlight_off_top_oblique.jpg`
(MDPBench public set, German GT, 40 GT layout elements).

## Answer in one paragraph

The output is larger than GT because the page is a **sub-legible photographed
newspaper**: its text crops are dark, blurred and perspective-distorted, so
PaddleOCR-VL-1.8 cannot ground them visually. Instead of returning the German
newspaper text, it falls back to its language prior and emits **memorised
English bibliographic text** (e.g. "The following are the most important of the
works: ... The History of the Church of England ..."). Greedy decoding with no
repetition control and a per-crop budget of 8,192 tokens then locks into
self-reinforcing n-gram loops ("H. H. H. ...", "Verfassungsfach- und ..."),
which run until the token ceiling. The output is therefore ~3.9x the GT size and
the page takes ~27 min instead of ~30 s.

## Measured facts

| Quantity | Value |
|---|---|
| Page GT | 18,853 chars of German text (40 elements); GT contains none of the hallucinated phrases |
| Prediction (official defaults) | **73,558 chars**, 99.5% ASCII letters |
| Ratio | **3.9x GT** |
| Lines > 1,000 chars | 10 lines = 45,462 chars (**61.8% of output**) |
| Longest line | 11,373 chars ("The History of the Church of England ..." loop) |
| Repeated phrases | "H. H. H. H." x2038; "The following are the following:" x382; "The History of the Church" x190; "Verfassungsfach-" x511 |
| Page inference time | 1,629.9 s (27.2 min) |
| Control: same document, flashlight-on capture | 21,200 chars, GT 20,756 chars -> **normal ratio 1.02**, i.e. the document class is fine |
| Control brightness | page1 mean 46.5/255, page2 51.0 (very dark); page3 144.7 (brighter) |
| Image | 1024x1822 px full newspaper page, oblique perspective, small fraktur text |

## Why the crops cannot be read

Per-block crops were extracted from the layout result (45-50 text blocks per
page). The looping blocks (e.g. ids 17, 18, 20, 33, 34) are 240-270 px wide and
27-93 px tall, mean luminance 44-51 / 255, low standard deviation and low
gradient (dark, low contrast, blurred). Visually the crops are illegible - see
`evidence/mdpbench-hallucination/loop_blocks.png` (composite of blocks 17, 18,
20, 33, 34). The block contents predicted by the model are English memorised
text, not the German text in the image.

## Decoding configuration (amplifier)

- `paddlex/inference/pipelines/paddleocr_vl/pipeline.py::predict` exposes
  `repetition_penalty`, `temperature`, `top_p` but their defaults are `None`.
- `DocVLMTransformersPredictor.process` only adds these to the HF `generate`
  kwargs when they are not `None` -> default inference is **greedy decoding
  with no repetition penalty and no no-repeat-ngram control**.
- Default per-crop token budget is `PADDLEOCR_VL_MAX_NEW_TOKENS = 8192`
  (`paddlex/inference/models/doc_vlm/constants.py`). There is no loop detector
  or early-stop heuristic; a looping crop simply runs to the ceiling.
- The pipeline only guards against *uniform* pages
  ("_is_uniform_image" -> drop layout boxes to avoid empty-crop
  hallucinations); it has no legibility guard for individual text crops.

## Intervention experiments (same page, cap 64 tokens for speed)

| Variant | predict time | output chars | looping blocks |
|---|---:|---:|---:|
| baseline (defaults) | 48.2 s | 4,615 | 2 (blocks 17: "A. A. H. H. H...", 33: "1. 1. 1...") |
| + `repetition_penalty=1.1` | 44.5 s | 4,943 | **0** (block 17 -> "From the British Museum, by permission of Messrs. Macmillan & Co., Ltd., London."; block 33 -> "1. 2. 3. 4. ...") |
| + gamma 2.5 brightening only | 44.9 s | 4,717 | 1 (block 33 still loops) |
| full budget + `repetition_penalty=1.1` | **950 s** (vs 1,630) | **42,488** (vs 73,558) | still loops (e.g. "Schubins- und ..." x210); 99.4% ASCII |

Interpretation:
- Repetition penalty confirms the loop is a **decoding/auto-regression**
  amplifier, not a markdown formatting artefact.
- Brightening alone does not remove the hallucination -> the root trigger is
  the loss of legibility (resolution + blur + perspective + exposure), and the
  model's language-prior fallback; a mild penalty cannot repair missing
  visual evidence.

## Root-cause chain

1. Capture: full newspaper page at 1024x1822 px, oblique, dark/blurred -> each
   text-line crop is only ~10 px of glyph height, low contrast.
2. Layout model still emits text blocks for these regions; the OCR prompt is
   sent to the VLM for each crop.
3. The VLM cannot read the crop, so the LM prior dominates: it emits memorised
   English bibliography/paragraph text unrelated to the German page
   (verified: GT contains no such strings).
4. Greedy decoding + no repetition penalty + 8,192-token budget ->
   self-reinforcing repetition; each looping crop adds thousands of chars.
5. Multiple looping crops per page -> 73.5k chars, 27 min/page; the 3-6 min
   stall watchdog skipped these pages, which is why 174 MDPBench pages are
   missing from the 93.6% evaluation.

## Consequences for MDPBench

- These pages are the hardest 17.5% of layout elements; the partial 91.3 score
  is optimistic relative to a full-set score.
- Completing them with **official defaults** takes 15-30 min/page
  (~40-70 h for the missing 174 pages).
- A documented decoded variant can cut this a lot: repetition_penalty
  (1.2-1.3), per-crop max_new_tokens 512-1024, and/or a legibility gate; expect
  3-8 min/page and an explicit "decoding variant" label on the resulting
  metrics.

## Evidence

- `evidence/mdpbench-hallucination/loop_blocks.png` -- darkened/illegible crops
  that trigger the loop.
- `evidence/mdpbench-hallucination/block_outputs_cap64.json` -- per-block
  baseline/penalty outputs for the same page.
- Local probe outputs (machine): `C:\Users\AMD\Desktop\paddleocr\tmp\mdpdiag\`
  (`probe-base64`, `probe-rep11`, `probe-bright`, `probe-rep11-full`).