"""Deterministic stratified sample of OmniDocBench v1.6 for PaddleOCR-VL-1.8.

Selects a fixed page set BEFORE inference. Strata:
  * hard subsets: equation_hard / layout_hard / table_hard
  * v1.5 main set split by data_source
Within a stratum pages are ranked by sha256(seed + stem) and taken in that
order, so the sample is reproducible and independent of file order.

Outputs (all written under --out-dir):
  pages.txt        one image file name per line (UTF-8, no BOM)
  gt-subset.json   exact OmniDocBench manifest subset (same schema)
  selection.json   per-stratum allocations, page attributes, sha256s
  rationale.md     human-readable selection rationale
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

HARD_BUDGET = {"equation_hard": 14, "layout_hard": 13, "table_hard": 13}
V15_BUDGET = 90


def h(seed: str, stem: str) -> str:
    return hashlib.sha256((seed + "\x00" + stem).encode("utf-8")).hexdigest()


def pick(ranked, n):
    return list(ranked[:n])


def allocate(groups, budget):
    keys = sorted(groups)
    quotas = {g: 1 for g in keys}
    left = budget - len(keys)
    total = sum(len(groups[g]) for g in keys)
    for g in sorted(keys, key=lambda g: -len(groups[g])):
        extra = min(len(groups[g]) - 1, max(0, int(round(left * len(groups[g]) / max(total - len(keys), 1)))))
        quotas[g] += extra
    while sum(quotas.values()) > budget:
        g = max(quotas, key=lambda g: quotas[g] - 1)
        quotas[g] -= 1
    while sum(quotas.values()) < budget:
        g = max(keys, key=lambda g: len(groups[g]) - quotas[g])
        if quotas[g] >= len(groups[g]):
            break
        quotas[g] += 1
    return quotas


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt-manifest", required=True)
    ap.add_argument("--images-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--seed", default="vl18-strat130-2026-12-03")
    ap.add_argument("--size", type=int, default=130)
    args = ap.parse_args()

    manifest = json.loads(Path(args.gt_manifest).read_text(encoding="utf-8"))
    img_dir = Path(args.images_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    pages = []
    for page in manifest:
        stem = Path(page["page_info"]["image_path"]).stem
        attr = page["page_info"].get("page_attribute") or {}
        subset = attr.get("subset") or "v1.5"
        pages.append({
            "stem": stem,
            "image": Path(page["page_info"]["image_path"]).name,
            "subset": subset,
            "language": attr.get("language") or "unknown",
            "layout": attr.get("layout") or "unknown",
            "data_source": attr.get("data_source") or "unknown",
            "special_issue": attr.get("special_issue") or [],
            "page": page,
        })
    by_stem = {p["stem"]: p for p in pages}

    selected: list[dict] = []
    allocation: dict[str, int] = {}

    for subset, budget in HARD_BUDGET.items():
        pool = [p for p in pages if p["subset"] == subset]
        groups = defaultdict(list)
        for p in pool:
            groups[p["language"]].append(p)
        for g in groups:
            groups[g].sort(key=lambda p: h(args.seed, p["stem"]))
        quotas = allocate(groups, budget)
        for g in sorted(quotas):
            chosen = pick(groups[g], quotas[g])
            allocation[f"{subset}/{g}"] = len(chosen)
            selected.extend(chosen)

    v15 = [p for p in pages if p["subset"] == "v1.5"]
    groups = defaultdict(list)
    for p in v15:
        groups[p["data_source"]].append(p)
    for g in groups:
        groups[g].sort(key=lambda p: h(args.seed, p["stem"]))
    quotas = allocate(groups, V15_BUDGET)
    for g in sorted(quotas):
        chosen = pick(groups[g], quotas[g])
        allocation[f"v1.5/{g}"] = len(chosen)
        selected.extend(chosen)

    selected_stems = {p["stem"] for p in selected}
    if len(selected) < args.size:
        rest = [p for p in pages if p["stem"] not in selected_stems]
        rest.sort(key=lambda p: h(args.seed, p["stem"]))
        for p in rest[: args.size - len(selected)]:
            selected.append(p)
            allocation["fill/" + p["subset"]] = allocation.get("fill/" + p["subset"], 0) + 1
    elif len(selected) > args.size:
        selected = sorted(selected, key=lambda p: h(args.seed, p["stem"]))[: args.size]

    selected.sort(key=lambda p: p["stem"])
    missing = [p["image"] for p in selected if not (img_dir / p["image"]).is_file()]
    if missing:
        raise SystemExit(f"missing images: {missing[:5]}")

    page_names = [p["image"] for p in selected]
    (out_dir / "pages.txt").write_text("\n".join(page_names) + "\n", encoding="utf-8")
    gt_subset = [by_stem[p["stem"]]["page"] for p in selected]
    (out_dir / "gt-subset.json").write_text(json.dumps(gt_subset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    stats = defaultdict(int)
    for p in selected:
        stats["subset:" + p["subset"]] += 1
        stats["language:" + p["language"]] += 1
        stats["layout:" + p["layout"]] += 1
        stats["source:" + p["data_source"]] += 1
    sel_json = {
        "schema": "vl18-strat130-selection/1",
        "seed": args.seed,
        "size": len(selected),
        "allocation": dict(sorted(allocation.items())),
        "stats": dict(sorted(stats.items())),
        "pages_sha256": hashlib.sha256("\n".join(page_names).encode()).hexdigest(),
        "gt_subset_sha256": hashlib.sha256((json.dumps(gt_subset, ensure_ascii=False, indent=2) + "\n").encode()).hexdigest(),
        "pages": [
            {k: p[k] for k in ("image", "stem", "subset", "language", "layout", "data_source", "special_issue")}
            for p in selected
        ],
    }
    (out_dir / "selection.json").write_text(json.dumps(sel_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_lines = ["# Stratified 130-page sample rationale", ""]
    out_lines.append(f"- seed: `{args.seed}`")
    out_lines.append(f"- pages: **{len(selected)}**")
    out_lines.append(f"- pages.txt sha256: `{sel_json['pages_sha256']}`")
    out_lines.append("")
    out_lines.append("## Allocation")
    for k, v in sorted(allocation.items()):
        out_lines.append(f"- {k}: {v}")
    out_lines.append("")
    out_lines.append("## Actual composition")
    for k, v in sorted(stats.items()):
        out_lines.append(f"- {k}: {v}")
    (out_dir / "rationale.md").write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    print(json.dumps({"selected": len(selected), "allocation": allocation, "stats": dict(stats)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())