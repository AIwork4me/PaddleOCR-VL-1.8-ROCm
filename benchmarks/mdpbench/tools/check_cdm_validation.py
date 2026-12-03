#!/usr/bin/env python3
"""Check the CDM pipeline validation result produced by pdf_validation.py.

Reads:
  logs/eval_ready/cdm/case_metadata.json           (expected outcome per case)
  <result_folder>/<prefix>_display_formula_All_per_sample_CDM.json
  <result_folder>/<prefix>_metric_result.json       (optional, group averages)

The official CDM metric writes per-sample keys of the form "<page>_[<gt_idx>]".
PASS criteria:
  * every "same" case has F1 >= 0.99   (identical LaTeX must render identically)
  * every "near" case has 0 < F1 < 1   (one changed token must lose partial credit)

Usage:
  python tools/check_cdm_validation.py --result-folder logs/eval_ready/cdm/preds_cdm_result
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_RE = re.compile(r"^(?P<page>.*)_\[(?P<idx>\d+)\]$")


def _page_id(key: str) -> str:
    match = KEY_RE.match(str(key))
    return match.group("page") if match else str(key)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--result-folder", type=Path, required=True)
    ap.add_argument("--meta", type=Path, default=ROOT / "logs" / "eval_ready" / "cdm" / "case_metadata.json")
    args = ap.parse_args()

    result_folder = args.result_folder.resolve()
    if not result_folder.is_dir():
        print(f"ERROR: result folder not found: {result_folder}")
        return 1
    meta = json.loads(args.meta.read_text(encoding="utf-8"))

    prefix = result_folder.name
    per_sample_path = result_folder / f"{prefix}_display_formula_All_per_sample_CDM.json"
    if not per_sample_path.is_file():
        print(f"ERROR: missing per-sample CDM file: {per_sample_path}")
        return 1
    per_sample = json.loads(per_sample_path.read_text(encoding="utf-8"))

    by_page = {}
    for key, value in per_sample.items():
        by_page.setdefault(_page_id(key), []).append(value)

    failures = []
    print(f"{'case':<12} {'page':<52} {'expect':<5} {'F1':>6}  verdict")
    print("-" * 96)
    for item in meta:
        stem = item["page_stem"]
        scores = by_page.get(stem)
        if not scores:
            failures.append(item["case_id"])
            print(f"{item['case_id']:<12} {stem:<52} {item['expect']:<5} {'MISS':>6}  FAIL (no sample scored)")
            continue
        f1 = float(scores[0])
        if item["expect"] == "same":
            ok = f1 >= 0.99
            expected_text = "F1>=0.99"
        else:
            ok = 0.0 < f1 < 1.0
            expected_text = "0<F1<1"
        if not ok:
            failures.append(item["case_id"])
        print(f"{item['case_id']:<12} {stem:<52} {item['expect']:<5} {f1:>6.3f}  {'PASS' if ok else 'FAIL'} ({expected_text})")
        item["observed_f1"] = f1

    metric_path = result_folder / f"{prefix}_metric_result.json"
    group_scores = {}
    if metric_path.is_file():
        metric_result = json.loads(metric_path.read_text(encoding="utf-8"))
        try:
            group_scores = metric_result["display_formula"]
            print()
            print("group averages (display_formula -> CDM):")
            for group_key in ("all", "all_digit", "all_photo"):
                group = group_scores.get(group_key) or {}
                score = (group.get("CDM") or {}).get("all")
                if score is not None:
                    print(f"  {group_key:<10} {score}")
        except KeyError:
            pass

    summary = {
        "result_folder": str(result_folder),
        "per_sample_file": str(per_sample_path),
        "cases": meta,
        "group_scores": group_scores.get("all") if isinstance(group_scores, dict) else None,
        "failures": failures,
        "passed": not failures,
    }
    summary_path = result_folder / "cdm_validation_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print()
    print(("PASS" if not failures else "FAIL") + f" - {len(meta) - len(failures)}/{len(meta)} cases; summary -> {summary_path}")
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
