"""Merge MDPBench prediction directories and build the exact GT subset.

Used when the full 2,720-page inference could not finish: the official
evaluator is then run against only the pages that actually have predictions,
and the report must state the resulting coverage explicitly.

Usage:
  python build_prediction_subset.py --gt data/MDPBench_public.json \
      --pred-dirs predictions/a predictions/b --out-pred-dir predictions/merged \
      --out-gt logs/eval_ready/gt_subset.json --out-stats logs/eval_ready/subset.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", required=True)
    ap.add_argument("--pred-dirs", nargs="+", required=True)
    ap.add_argument("--out-pred-dir", required=True)
    ap.add_argument("--out-gt", required=True)
    ap.add_argument("--out-stats", default="")
    args = ap.parse_args()

    gt_path = Path(args.gt)
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    out_pred = Path(args.out_pred_dir)
    out_pred.mkdir(parents=True, exist_ok=True)

    merged: dict[str, Path] = {}
    for d in args.pred_dirs:
        p = Path(d)
        if not p.is_dir():
            continue
        for f in p.rglob("*.md"):
            merged.setdefault(f.stem, f)
    copied = 0
    for stem, src in merged.items():
        dst = out_pred / (stem + ".md")
        if not dst.exists() or dst.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dst)
        copied += 1

    subset = []
    for page in gt:
        stem = Path(page["page_info"]["image_path"]).stem
        if stem in merged:
            subset.append(page)

    out_gt = Path(args.out_gt)
    out_gt.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(subset, ensure_ascii=False, indent=2) + "\n"
    out_gt.write_text(text, encoding="utf-8")

    langs = Counter()
    for page in subset:
        a = page["page_info"].get("page_attribute") or {}
        langs[a.get("language", "unknown")] += 1
    total = len(gt)
    stats = {
        "gt_total_pages": total,
        "prediction_files": len(merged),
        "subset_pages": len(subset),
        "coverage": round(len(subset) / total, 6) if total else 0.0,
        "subset_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "languages": dict(sorted(langs.items())),
        "prediction_dirs": [str(Path(d)) for d in args.pred_dirs],
        "merged_prediction_dir": str(out_pred),
        "gt_subset_path": str(out_gt),
    }
    if args.out_stats:
        sp = Path(args.out_stats)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())