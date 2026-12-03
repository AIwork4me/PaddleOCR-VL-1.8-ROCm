#!/usr/bin/env python3
"""Build a tiny, fully reproducible CDM validation set from the official public GT.

The set contains 4 real MDPBench equations (annotation copied verbatim from
data/MDPBench_public.json):

  case            image                                              expectation
  en_same         en_paper_11.jpg                                    pred == GT           -> F1 ~ 1
  en_near         en_paper_11_indoor_light_down.JPEG                 one token changed    -> F1 < 1
  zh_cjk_same     zh_textbook_30_indoor_light_oblique.JPEG           CJK formula, == GT   -> F1 ~ 1
  zh_near         zh_exampaper_33.jpg                                2022 -> 2023         -> F1 < 1

Each GT page keeps only the equation_isolated element (extra.relation = []), so
the official quick-match pipeline pairs "1 GT formula <-> 1 predicted formula"
without text/table elements interfering.  Two cases are 'digit' pages and two
are 'photo' pages (is_digit is inferred from the file name, as in the official
code), so the All / digit / photo CDM groups are all exercised.

Outputs (under logs/eval_ready/cdm/):
  gt_cdm_mini.json        mini ground-truth JSON (official MDPBench schema)
  preds_cdm/<stem>.md     one Markdown prediction per case ($$formula$$)
  case_metadata.json      expected outcome per case

Usage:
  python tools/build_cdm_validation_set.py [--root <mdpbench root>]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CASES = [
    {
        "case_id": "en_same",
        "image_path": "en_paper_11.jpg",
        "match": r"K}_{1}=\frac{1} {8}",
        "expect": "same",
        "replace": None,
        "note": "English equation rendered twice from identical LaTeX (digit page).",
    },
    {
        "case_id": "en_near",
        "image_path": "en_paper_11_indoor_light_down.JPEG",
        "match": r"K}_{1}=\frac{1} {8}",
        "expect": "near",
        "replace": (r"\mathrm{K}_{1}", r"\mathrm{K}_{2}"),
        "note": "Same equation family, subscript changed K_1 -> K_2 (photo page).",
    },
    {
        "case_id": "zh_cjk_same",
        "image_path": "zh_textbook_30_indoor_light_oblique.JPEG",
        "match": "化学电池",
        "expect": "same",
        "replace": None,
        "note": "Real CJK formula (underset/chemical battery); identical LaTeX (photo page).",
    },
    {
        "case_id": "zh_near",
        "image_path": "zh_exampaper_33.jpg",
        "match": r"2022\div4",
        "expect": "near",
        "replace": ("2022", "2023"),
        "note": "Chinese exercise 2022 -> 2023, one numeric token changed (digit page).",
    },
]


def strip_latex_wrapping(latex: str) -> str:
    text = str(latex or "").strip()
    text = re.sub(r"^\$\$?", "", text)
    text = re.sub(r"\$\$?$", "", text)
    return text.strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args()
    root: Path = args.root.resolve()

    public = json.loads((root / "data" / "MDPBench_public.json").read_text(encoding="utf-8"))
    by_image = {page["page_info"]["image_path"]: page for page in public}

    out_dir = root / "logs" / "eval_ready" / "cdm"
    pred_dir = out_dir / "preds_cdm"
    pred_dir.mkdir(parents=True, exist_ok=True)
    for stale in pred_dir.glob("*.md"):
        stale.unlink()

    gt_pages = []
    metadata = []
    for case in CASES:
        page = by_image.get(case["image_path"])
        if page is None:
            print(f"ERROR: {case['image_path']} not found in MDPBench_public.json")
            return 1
        equations = [
            item
            for item in page["layout_dets"]
            if item["category_type"] == "equation_isolated" and case["match"] in str(item.get("latex") or "")
        ]
        if len(equations) != 1:
            print(
                f"ERROR: {case['image_path']} has {len(equations)} equation_isolated elements matching "
                f"{case['match']!r} (expected 1)"
            )
            return 1
        gt_item = dict(equations[0])
        gt_latex = strip_latex_wrapping(gt_item["latex"])
        if not gt_latex:
            print(f"ERROR: empty GT latex for {case['image_path']}")
            return 1

        pred_latex = gt_latex
        if case["replace"]:
            old, new = case["replace"]
            if old not in pred_latex:
                print(f"ERROR: mutation anchor {old!r} not found in GT latex of {case['image_path']}: {gt_latex!r}")
                return 1
            pred_latex = pred_latex.replace(old, new, 1)
            if pred_latex == gt_latex:
                print(f"ERROR: mutation did not change the LaTeX of {case['image_path']}")
                return 1

        gt_page = {
            "page_info": page["page_info"],
            "layout_dets": [gt_item],
            "extra": {"relation": []},
        }
        gt_pages.append(gt_page)

        stem = Path(case["image_path"]).stem
        md_path = pred_dir / f"{stem}.md"
        md_path.write_text("$$\n" + pred_latex + "\n$$\n", encoding="utf-8", newline="\n")
        metadata.append(
            {
                "case_id": case["case_id"],
                "image_path": case["image_path"],
                "prediction_file": md_path.name,
                "page_stem": stem,
                "is_digit_page": len([p for p in stem.split("_") if p]) == 3,
                "expect": case["expect"],
                "note": case["note"],
                "gt_latex": gt_latex,
                "pred_latex": pred_latex,
                "identical": pred_latex == gt_latex,
            }
        )

    (out_dir / "gt_cdm_mini.json").write_text(
        json.dumps(gt_pages, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "case_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(gt_pages)} GT pages -> {out_dir / 'gt_cdm_mini.json'}")
    print(f"wrote {len(metadata)} predictions -> {pred_dir}")
    for item in metadata:
        print(f"  {item['case_id']:<12} {item['image_path']:<52} expect={item['expect']:<5} is_digit={item['is_digit_page']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
