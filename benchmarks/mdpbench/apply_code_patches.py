#!/usr/bin/env python3
"""Idempotently apply the MDPBench-preparation source patches to the vendored code.

Why these patches exist
-----------------------
The official MDPBench reference evaluator imports two optional dependencies at
module import time, even for workflows that never use them:

  * dataset/detection_dataset.py -> from mmeval import COCODetection
  * metrics/cal_metric.py        -> from .cdm_metric import CDM (needs scikit-image)

On this host the only usable Python environment is the pre-existing
OmniDocBench venv (shared; MUST NOT be modified) and it has neither mmeval
nor scikit-image.  Moving both imports to the point of use lets the whole
text-block / table / reading-order (Edit_dist + TEDS) end-to-end scoring path
run with that venv and zero installs.  CDM still requires scikit-image (plus a
LaTeX/ImageMagick/Node toolchain), so it is unaffected by this patch.

The patch is textual and idempotent: each file is guarded by a sentinel.
Running this script twice is a no-op.

Usage
-----
  python apply_code_patches.py [--code-dir <path>]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PATCHES = [
    {
        "file": "MDPBench/dataset/detection_dataset.py",
        "sentinel": "[mdpbench-prep] mmeval is only needed",
        "replacements": [
            (
                "from mmeval import COCODetection\nimport json",
                "# [mdpbench-prep] mmeval is only needed by the detection_dataset path; import\n"
                "# it lazily so the end2end scoring workflow runs without the optional mmeval\n"
                "# package installed.\n"
                "import json",
            ),
            (
                "        meta={'CLASSES':tuple(label_classes)}\n"
                "        self.coco_det_metric = COCODetection(dataset_meta=meta, metric=['bbox'], classwise=True)",
                "        from mmeval import COCODetection  # [mdpbench-prep] lazy, detection path only\n"
                "        meta={'CLASSES':tuple(label_classes)}\n"
                "        self.coco_det_metric = COCODetection(dataset_meta=meta, metric=['bbox'], classwise=True)",
            ),
        ],
    },
    {
        "file": "MDPBench/metrics/cal_metric.py",
        "sentinel": "[mdpbench-prep] CDM is imported lazily",
        "replacements": [
            (
                "import pandas as pd\nfrom .cdm_metric import CDM\nfrom concurrent.futures import ProcessPoolExecutor, as_completed",
                "import pandas as pd\n"
                "# [mdpbench-prep] CDM is imported lazily inside the CDM worker: cdm_metric pulls\n"
                "# in scikit-image, which is only required when a config enables the CDM metric.\n"
                "from concurrent.futures import ProcessPoolExecutor, as_completed",
            ),
            (
                "def _process_single_cdm_sample(args):\n"
                '    """Worker function to process a single CDM sample"""\n'
                "    idx, sample, output_root, group_info = args",
                "def _process_single_cdm_sample(args):\n"
                '    """Worker function to process a single CDM sample"""\n'
                "    from .cdm_metric import CDM  # [mdpbench-prep] lazy import: CDM needs scikit-image\n"
                "\n"
                "    idx, sample, output_root, group_info = args",
            ),
        ],
    },
]


def apply(code_dir: Path) -> int:
    failed = 0
    for spec in PATCHES:
        path = code_dir / spec["file"]
        if not path.exists():
            print("[patch] SKIP missing " + str(path))
            failed += 1
            continue
        text = path.read_text(encoding="utf-8")
        if spec["sentinel"] in text:
            print("[patch] already applied: " + spec["file"])
            continue
        for old, new in spec["replacements"]:
            if old not in text:
                print("[patch] ERROR anchor not found in " + spec["file"] + ": " + old.splitlines()[0][:80])
                failed += 1
                continue
            text = text.replace(old, new, 1)
        path.write_text(text, encoding="utf-8")
        print("[patch] applied: " + spec["file"])
    return 0 if failed == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--code-dir", type=Path,
                    default=ROOT / "code" / "MultimodalOCR-5770b5c",
                    help="Vendored MultimodalOCR checkout root (contains MDPBench/)")
    args = ap.parse_args()
    if not (args.code_dir / "MDPBench").is_dir():
        print("ERROR: " + str(args.code_dir / "MDPBench") + " not found; run 'python provision.py code' first")
        return 1
    rc = apply(args.code_dir)
    print("[patch] done" if rc == 0 else "[patch] FAILED")
    return rc


if __name__ == "__main__":
    sys.exit(main())
