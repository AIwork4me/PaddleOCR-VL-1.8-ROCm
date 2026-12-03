# Vendored OmniDocBench CDM (Windows-native variant)

## What this is

A verbatim copy (minus __pycache__) of the patched CDM package used by the
OmniDocBench v1.6 Windows-native evaluation path:

- Source working tree:
  C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows\eval-infra\01-omnidocbench\OmniDocBench\src\metrics\cdm
- Source repository: OmniDocBench (fork checkout, HEAD c3e100b386d59b4ba1497786fb99b75220947c40)
- Windows adaptation: patches/omnidocbench/windows-cdm.patch
  (sha256 E3F4B6AC5918F1400A2F7B993D94B79E19F305EFC3E0E05FE3119B558CAD1F41)
- Upstream project: https://github.com/opendatalab/OmniDocBench
- License: Apache License 2.0 (see LICENSE in this directory)

## Why it is vendored here

The official MDPBench evaluator (MultimodalOCR @ 5770b5c9) implements CDM with
xelatex + xeCJK + Source Han Sans SC + Node.js tokenization.  This host has no
Node.js, no xeCJK and no Source Han Sans SC, but it has TeX Live 2026
(pdflatex + CJK/gkai), ImageMagick 7 and the TeX Live Ghostscript.

This variant replaces those dependencies:

| Official MDPBench CDM | This vendored variant |
|---|---|
| xelatex + xeCJK + Source Han Sans SC | pdflatex + CJK/gkai (resolve_cjk_font_family, CDM_CJK_FONT) |
| node preprocess_formula.js (KaTeX) | pure-Python pylatexenc -> KaTeX-normalized tokenizer |
| scikit-image RANSAC | vendored modules/ransac.py |
| POSIX temp paths + bash redirection | Windows-safe temp prefixes, gs via TeX Live tlgs |

## Files

- cdm.py                      : cdm() / cdm_metrics() / process_single_image()
- modules/latex2bbox_color.py : LaTeX -> colored PDF -> PNG -> per-token bboxes
- modules/latex_processor.py  : tokenization/normalization/color helpers
- modules/texlive_env.py      : TeX Live / ImageMagick / tlgs Ghostscript discovery
- modules/visual_matcher.py   : Hungarian token+position matching
- modules/ransac.py           : RANSAC used for geometric inlier filtering
- modules/tokenize_latex/     : pure-Python LaTeX tokenizer (no Node.js)
- modules/latex_render_percentage.py : upstream helper (unused by the bridge)

## How MDPBench uses it

MDPBench/metrics/cdm_metric.py is replaced by
mdpbench/cdm_support/cdm_metric_bridge.py (installed by
mdpbench/apply_cdm_patch.py).  The bridge keeps the official
CDM(output_root=...).evaluate(gt_latex, pred_latex, img_id) contract and calls
omnidocbench_cdm.cdm_metrics().

No changes were made to the vendored files themselves.
