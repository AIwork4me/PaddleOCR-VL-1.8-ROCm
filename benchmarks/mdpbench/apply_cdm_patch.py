#!/usr/bin/env python3
"""Install the Windows-native CDM bridge for MDPBench (idempotent).

Background
----------
The official MDPBench evaluator (commit 5770b5c9) renders formulas with
xelatex + xeCJK + Source Han Sans SC and tokenizes them with
node metrics/cdm/modules/tokenize_latex/preprocess_formula.js.  This host has
neither Node.js, xeCJK nor Source Han Sans SC, but it does have:

  * TeX Live 2026 with pdflatex + the CJK package (gkai fonts)
  * ImageMagick 7
  * the Ghostscript bundled with TeX Live (tlgs)

The OmniDocBench fork in omnidocbench-amd-windows already solved exactly this
problem for OmniDocBench v1.6 ("windows-cdm.patch"): its patched CDM uses
pdflatex + CJK/gkai and a pure-Python tokenizer.  That package is vendored under
mdpbench/vendor/omnidocbench_cdm (Apache-2.0, see vendor/ATTRIBUTION.md).

What this script does
---------------------
1. Replaces MDPBench/metrics/cdm_metric.py with a thin bridge
   (cdm_support/cdm_metric_bridge.py) that keeps the official
   CDM(output_root=...).evaluate(gt_latex, pred_latex, img_id) interface but
   delegates to the vendored OmniDocBench CDM.
   The pristine upstream file is backed up once to
   patches/backup/cdm_metric.orig.py.
2. Makes the CDM ProcessPoolExecutor worker count configurable through the
   MDPBENCH_CDM_WORKERS environment variable (default 8).  The upstream
   default of 32 is fork-oriented; Windows uses spawn, so 32 workers means 32
   Python interpreter startups.

Both edits are guarded by sentinels and are no-ops on re-run.

Usage
-----
  python apply_cdm_patch.py            # install / idempotent re-apply
  python apply_cdm_patch.py --check    # report status, exit 0 only if installed
  python apply_cdm_patch.py --revert   # restore the pristine upstream cdm_metric.py
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODE_DIR = ROOT / "code" / "MultimodalOCR-5770b5c"
MDPBENCH_DIR = CODE_DIR / "MDPBench"
TARGET = MDPBENCH_DIR / "metrics" / "cdm_metric.py"
BRIDGE = ROOT / "cdm_support" / "cdm_metric_bridge.py"
VENDOR = ROOT / "vendor" / "omnidocbench_cdm"
BACKUP = ROOT / "patches" / "backup" / "cdm_metric.orig.py"
CAL_METRIC = MDPBENCH_DIR / "metrics" / "cal_metric.py"

BRIDGE_SENTINEL = "[mdpbench-eval] CDM backend bridge"
WORKER_SENTINEL = "[mdpbench-eval] Windows-friendly CDM worker count"

WORKER_OLD = (
    "    def evaluate(self, group_info=[], save_name='default', metric_suffix='', max_workers=32):\n"
)
WORKER_NEW = (
    "    def evaluate(self, group_info=[], save_name='default', metric_suffix='', max_workers=None):\n"
    "        # [mdpbench-eval] Windows-friendly CDM worker count: the official default\n"
    "        # is 32 workers (fork-oriented). Windows multiprocessing uses spawn, so\n"
    "        # 32 workers means 32 interpreter startups; make it configurable.\n"
    "        if max_workers is None:\n"
    "            try:\n"
    "                max_workers = int(os.environ.get(\"MDPBENCH_CDM_WORKERS\", \"8\"))\n"
    "            except ValueError:\n"
    "                max_workers = 8\n"
    "            max_workers = max(1, max_workers)\n"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _check_layout() -> list[str]:
    problems = []
    if not TARGET.is_file():
        problems.append(f"missing vendored code file: {TARGET} (run 'python provision.py code' first)")
    if not BRIDGE.is_file():
        problems.append(f"missing bridge template: {BRIDGE}")
    if not (VENDOR / "__init__.py").is_file():
        problems.append(f"missing vendored CDM package: {VENDOR}")
    if not CAL_METRIC.is_file():
        problems.append(f"missing cal_metric.py: {CAL_METRIC}")
    return problems


def _install_bridge() -> None:
    text = TARGET.read_text(encoding="utf-8")
    if BRIDGE_SENTINEL in text:
        print("[cdm-patch] already installed: MDPBench/metrics/cdm_metric.py")
        return
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print(f"[cdm-patch] backed up upstream file -> {BACKUP.relative_to(ROOT)}")
    else:
        print(f"[cdm-patch] backup already exists -> {BACKUP.relative_to(ROOT)}")
    bridge_text = BRIDGE.read_text(encoding="utf-8")
    with TARGET.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(bridge_text)
    print("[cdm-patch] installed: MDPBench/metrics/cdm_metric.py -> omnidocbench_cdm bridge")


def _install_worker_patch() -> None:
    text = CAL_METRIC.read_text(encoding="utf-8")
    if WORKER_SENTINEL in text:
        print("[cdm-patch] already installed: cal_metric.py worker-count patch")
        return
    if WORKER_OLD not in text:
        print("[cdm-patch] WARNING: worker-count anchor not found in cal_metric.py; skipped")
        return
    text = text.replace(WORKER_OLD, WORKER_NEW, 1)
    with CAL_METRIC.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("[cdm-patch] installed: cal_metric.py worker-count patch (MDPBENCH_CDM_WORKERS)")


def _revert_bridge() -> int:
    if not BACKUP.is_file():
        print("[cdm-patch] no backup to restore (upstream cdm_metric.py never patched?)")
        return 1
    shutil.copy2(BACKUP, TARGET)
    print(f"[cdm-patch] restored upstream file from {BACKUP.relative_to(ROOT)}")
    return 0


def _report() -> int:
    text = TARGET.read_text(encoding="utf-8")
    cal = CAL_METRIC.read_text(encoding="utf-8")
    installed = BRIDGE_SENTINEL in text
    worker = WORKER_SENTINEL in cal
    backup = BACKUP.exists()
    print(f"[cdm-patch] bridge installed : {installed}")
    print(f"[cdm-patch] worker patch     : {worker}")
    print(f"[cdm-patch] upstream backup  : {backup} ({BACKUP.relative_to(ROOT)})")
    print(f"[cdm-patch] target sha256    : {_sha256(TARGET)}")
    print(f"[cdm-patch] bridge sha256    : {_sha256(BRIDGE)}")
    return 0 if installed else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Install the Windows-native (no Node.js) CDM bridge into the vendored MDPBench code.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--check", action="store_true", help="report status only; exit 0 only if installed")
    ap.add_argument("--revert", action="store_true", help="restore the pristine upstream cdm_metric.py")
    args = ap.parse_args()

    problems = _check_layout()
    if problems:
        for problem in problems:
            print("[cdm-patch] ERROR: " + problem)
        return 1

    if args.check:
        return _report()
    if args.revert:
        return _revert_bridge()

    _install_bridge()
    _install_worker_patch()
    print("[cdm-patch] done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
