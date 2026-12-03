# MDPBench integration (planned)

MDPBench is a multilingual document-parsing benchmark (17 languages, digital +
photographed pages). This repository will host the PaddleOCR-VL-1.8 adapter,
provisioning script and evaluation glue for it.

## Official assets

| Item | Location | License |
|---|---|---|
| Paper | https://arxiv.org/abs/2603.28130 | CC BY 4.0 |
| Code | https://github.com/Yuliang-Liu/MultimodalOCR/tree/main/MDPBench | MIT |
| Data (public) | https://huggingface.co/datasets/Delores-Lin/MDPBench | Apache-2.0, not gated |
| Data mirror | https://www.modelscope.cn/datasets/DeloresLin/MDPBench | Apache-2.0 |
| Leaderboard | https://huggingface.co/spaces/Delores-Lin/MDPBench-leaderboard | - |

## Dataset facts (verified 2026-12-03)

- Public split: **2,720 pages** (private split 680 pages; total 3,400).
- 17 languages x 160 pages each; 680 digital-born + 2,040 photographed.
- `MDPBench_public.json` 69.6 MB; images 7.1 GB; annotation schema is
  OmniDocBench-compatible (`page_info` / `layout_dets` / `extra`).
- Metrics: text Edit-distance, formula CDM (UniMERNet), table TEDS; aggregate
  is the page-level mean of the available per-task scores (x100), with
  digital/photo/latin/non-latin and per-language breakdowns.

## Evaluation design

1. Prediction format is compatible with the OmniDocBench adapter: one
   `<image-stem>.md` per page. The same `adapters/paddleocr-vl-1.8` adapter can
   be reused with `--img-dir <mdpbench images>`.
2. Use the official MDPBench code (`pdf_validation.py` +
   `tools/calculate_scores.py`) in an isolated evaluation venv; do not modify
   the scorer.
3. CDM depends on the same LaTeX/ImageMagick/Ghostscript stack used by
   OmniDocBench; after `scripts/enable-cdm-path.ps1` most dependencies are
   already present. Node-based helpers (if required by the official code) must
   be confirmed during provisioning.
4. Reference numbers: the public leaderboard lists PaddleOCR-VL-1.6 Overall
   78.9, 1.5 78.3, base 69.6; **no PaddleOCR-VL-1.8 entry exists yet**, so this
   work produces a new baseline, not an official-score reproduction.

## Status

Data/code provisioning is in progress (subagent `mdpbench-prep`): download from
hf-mirror, verify 2,720 images + GT, sparse-clone the official code, and produce
`mdpbench/README.md` with exact commands and dependency gaps. Nothing in this
directory claims a score yet.