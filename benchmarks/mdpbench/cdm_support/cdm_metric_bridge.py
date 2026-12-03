# [mdpbench-eval] CDM backend bridge for MDPBench (Windows-native, no Node.js).
#
# This file REPLACES MDPBench/metrics/cdm_metric.py when
# mdpbench/apply_cdm_patch.py is run. It keeps the public interface expected by
# metrics/cal_metric.py:
#
#     from .cdm_metric import CDM
#     CDM(output_root=...).evaluate(gt_latex, pred_latex, img_id) -> {"F1_score": ...}
#
# and delegates the actual work to the vendored, Windows-patched OmniDocBench
# CDM implementation (mdpbench/vendor/omnidocbench_cdm):
#   * pdflatex + CJK/gkai instead of xelatex + xeCJK + Source Han Sans SC
#   * pure-Python LaTeX tokenizer instead of the Node.js preprocess_formula.js
#   * vendored RANSAC (no scikit-image) and Windows-safe temp names
#
# The original upstream implementation is preserved in
# mdpbench/patches/backup/cdm_metric.orig.py (written by apply_cdm_patch.py).
"""MDPBench CDM bridge -> vendored OmniDocBench Windows-native CDM."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

_THIS = Path(__file__).resolve()
# <mdpbench>/code/MultimodalOCR-5770b5c/MDPBench/metrics/cdm_metric.py
# parents: [0]=metrics [1]=MDPBench [2]=MultimodalOCR-5770b5c [3]=code [4]=mdpbench
_VENDOR_DIRS = []
_env_root = os.environ.get("MDPBENCH_ROOT", "").strip()
if _env_root:
    _VENDOR_DIRS.append(Path(_env_root) / "vendor")
if len(_THIS.parents) > 4:
    _VENDOR_DIRS.append(_THIS.parents[4] / "vendor")

for _vendor in _VENDOR_DIRS:
    if (_vendor / "omnidocbench_cdm" / "__init__.py").is_file():
        if str(_vendor) not in sys.path:
            sys.path.insert(0, str(_vendor))
        break
else:
    raise ImportError(
        "mdpbench-eval: vendored OmniDocBench CDM not found. Expected "
        "<mdpbench>/vendor/omnidocbench_cdm; run mdpbench/apply_cdm_patch.py "
        "or set MDPBENCH_ROOT."
    )

from omnidocbench_cdm import cdm_metrics  # noqa: E402

_LOG = logging.getLogger("mdpbench.cdm")

# Same delimiter set as OmniDocBench's strip_formula_delimiters().
_DELIMITER_PAIRS = (("$$", "$$"), ("\\[", "\\]"), ("\\(", "\\)"), ("$", "$"))


def strip_formula_delimiters(text):
    """Strip the $$ / \\[ \\] / \\( \\) / $ delimiters around a formula repeatedly."""
    text = "" if text is None else str(text)
    text = text.strip().strip("\n")
    changed = True
    while text and changed:
        changed = False
        for left, right in _DELIMITER_PAIRS:
            if text.startswith(left) and text.endswith(right) and len(text) >= len(left) + len(right):
                text = text[len(left): len(text) - len(right)].strip()
                changed = True
                break
    return text


class CDM:
    """Drop-in replacement for the upstream MDPBench CDM metric class."""

    def __init__(self, output_root="./result"):
        self.output_root = output_root
        # cdm_metrics() creates a unique TemporaryDirectory under tmp_dir per call,
        # so concurrent workers only need a shared parent directory.
        self._tmp_dir = os.path.join(str(output_root), "_cdm_tmp")
        try:
            os.makedirs(self._tmp_dir, exist_ok=True)
        except OSError:
            self._tmp_dir = "./tmp"
            os.makedirs(self._tmp_dir, exist_ok=True)

    def evaluate(self, gt_latex, pred_latex, img_id=None):
        """Return recall / precision / F1_score for one GT/pred LaTeX pair.

        Mirrors the upstream contract: no exception escapes, failures score 0.
        """
        gt = strip_formula_delimiters(gt_latex)
        pred = strip_formula_delimiters(pred_latex)
        try:
            result = cdm_metrics(gt, pred, save_vis=False, tmp_dir=self._tmp_dir)
            return {
                "recall": float(result.get("recall") or 0.0),
                "precision": float(result.get("precision") or 0.0),
                "F1_score": float(result.get("F1_score") or 0.0),
            }
        except Exception as exc:  # keep the official "failure -> 0" behaviour
            _LOG.warning(
                "CDM failed for img_id=%s: %s: %s", img_id, type(exc).__name__, exc
            )
            return {"recall": 0.0, "precision": 0.0, "F1_score": 0.0}
