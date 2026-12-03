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

## Status (2026-12-03): data + code PROVISIONED and VERIFIED

| Item | Result |
|---|---|
| Data | **2,723/2,723 files sha256 verified** (2,720 images + GT JSON + eval.yaml + README); 7,524,743,214 B; 17 languages x 160 pages; 680 digital / 2,040 photographed |
| HF dataset revision | `252df132fe1b418dbd5830515ef4b5a06fa7164f` (Delores-Lin/MDPBench, apache-2.0) |
| Official code | Yuliang-Liu/MultimodalOCR @ `5770b5c93855027207b3d6511f11d108853a18c3` (MIT); MDPBench/ 235 files, 235/235 match GitHub tree |
| Provisioning | idempotent `provision.py data|code|verify|all` (resume + sha256; rerun 5.2 s, all skipped) |
| Evaluator smoke | non-CDM official flow (Edit_dist + TEDS + reading_order) ran on a 6-page demo subset with the existing OmniDocBench venv after `apply_code_patches.py` (exit 0) |
| Dependency gaps | CDM path needs Node.js, xeCJK, Source Han Sans SC, scikit-image; existing TeX Live 2026 + ImageMagick 7 + bundled Ghostscript are ready. Existing venv lacks `mmeval`/`scikit-image` (official imports; lazy-import patch provided) |
| Reuse decision | do NOT reuse OmniDocBench predictions (image-stem intersection = 0); MDPBench inference must be a separate run (2,720 pages). Prefer the already-working Windows-native OmniDocBench CDM modules for the formula metric after integration test; `lmms-eval` path needs a 9.5 GB TSV and is not preferred |

Full provisioning report: [`PROVISIONING.md`](PROVISIONING.md). Machine-readable evidence:
`manifests/` (HF manifest with per-file sha256, dataset stats, code commit tree,
download/verify reports). Working data/code lives outside this repository at
`C:/Users/AMD/Desktop/paddleocr/mdpbench` (7.5 GB, not committed). Nothing here
claims an MDPBench score yet; a separate 2,720-page inference run is required.