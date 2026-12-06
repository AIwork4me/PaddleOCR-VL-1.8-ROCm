#!/usr/bin/env python
"""MDPBench official page-level task scores (plus pooled diagnostics).

Why this tool exists
--------------------
MDPBench's official headline is a *page-level* mean of the available task
scores (leaderboard metadata: 'Page-level mean of available text, formula, and
table task scores'; and tools/calculate_scores.py computes s_table per page and
then averages pages). The raw *_metric_result.json exposes only pooled
per-element averages (table.all.TEDS.all), which are NOT the official table
task score.

On MDPBench the two conventions differ by about 6.5 points on the full
2,720-page run because a handful of TOC/financial/newspaper pages carry 6-13 GT
tables and score near zero. On OmniDocBench the difference is only about 0.55
points because most table pages have a single table, which is why the same
reporting mistake looked harmless there and catastrophic on MDPBench.

This tool reproduces the official page-level values from the result directory
and keeps the pooled values as clearly-labelled diagnostics.

Usage
-----
    python task_scores.py --result-dir <run>/preds_result \
        --gt <MDPBench_public.json> --out task_scores.json --label full_2720

    # diagnostic pure-default 2,546-page subset (not the official population)
    python task_scores.py --result-dir <run>/preds_result \
        --gt <MDPBench_public.json> \
        --exclude-page-list manifests/fixed-decoding-pages-174.txt \
        --out task_scores_default2546.json --label default_2546
"""
from __future__ import annotations

import argparse
import collections
import datetime as _dt
import json
import os
import re
import sys
from pathlib import Path

_OFFICIAL_INDEXED_KEY_RE = re.compile(r"^(.*)_\[(\d+)\]$")
_STRICT_INDEXED_KEY_RE = re.compile(r"^(.*?)_\[[\d,\s]+\]$")
_KEY_SEMANTICS = "official"
_LANG_ALIASES = {"ZH-CHT": "ZH-T"}


def _load_json(path: Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _page_id_from_key(key: str) -> str:
    """Strip an element-index suffix.

    The official tools/calculate_scores.py only strips a single-index suffix
    (_[0]); keys such as _[14, 15, 17] are kept as page ids.  That behaviour is
    reproduced by default so this tool's overall score matches the official
    calculate_scores.py output exactly.  --strict-page-ids merges multi-index
    keys into their page, which is semantically cleaner but diverges from the
    official script by ~0.05 overall.
    """
    regex = _OFFICIAL_INDEXED_KEY_RE if _KEY_SEMANTICS == "official" else _STRICT_INDEXED_KEY_RE
    match = regex.match(key)
    return match.group(1) if match else key


def _strict_page_id_from_key(key: str) -> str:
    """Always resolve multi-index keys to their real page (for pooled samples)."""
    match = _STRICT_INDEXED_KEY_RE.match(key)
    return match.group(1) if match else _page_id_from_key(key)


def _find_one(result_dir: Path, suffix: str) -> Path:
    direct = result_dir / f"{result_dir.name}{suffix}"
    if direct.is_file():
        return direct
    matches = sorted(result_dir.glob(f"*{suffix}"))
    if not matches:
        raise FileNotFoundError(f"no {suffix} under {result_dir}")
    return matches[0]


def _load_gt_pages(gt_path: Path) -> set[str]:
    data = _load_json(gt_path)
    pages = set()
    for item in data:
        image_path = (item.get("page_info") or {}).get("image_path") or ""
        if image_path:
            pages.add(os.path.splitext(os.path.basename(image_path))[0])
    if not pages:
        raise ValueError(f"no page_info.image_path entries in {gt_path}")
    return pages


def _load_page_scores(result_dir: Path, gt_pages: set[str]):
    table_all = _load_json(_find_one(result_dir, "_table_All_per_table_TEDS.json"))
    table_page = collections.defaultdict(list)
    table_struct_page = collections.defaultdict(list)
    table_rows = []
    for key, value in table_all.items():
        page = _page_id_from_key(key)
        if page not in gt_pages:
            continue
        score = float(value["TEDS"])
        struct = value.get("TEDS_structure_only")
        table_page[page].append(score)
        if struct is not None:
            table_struct_page[page].append(float(struct))
        table_rows.append((page, score, None if struct is None else float(struct)))

    text_edit = _load_json(_find_one(result_dir, "_text_block_All_per_page_edit.json"))
    text_page = {}
    for page, edit in text_edit.items():
        if page in gt_pages:
            text_page[page] = 1.0 - float(edit)

    formula_all = _load_json(_find_one(result_dir, "_display_formula_All_per_sample_CDM.json"))
    formula_page = collections.defaultdict(list)
    formula_rows = []
    formula_rows_all = []
    for key, score in formula_all.items():
        if score is None:
            continue
        real_page = _strict_page_id_from_key(key)
        formula_rows_all.append((real_page, float(score)))
        page = _page_id_from_key(key)
        if page not in gt_pages:
            continue
        formula_page[page].append(float(score))
        formula_rows.append((page, float(score)))

    ro_edit = _load_json(_find_one(result_dir, "_reading_order_All_per_page_edit.json"))
    ro_page = {}
    for page, edit in ro_edit.items():
        if page in gt_pages:
            ro_page[page] = 1.0 - float(edit)

    table_page = {p: sum(v) / len(v) for p, v in table_page.items() if v}
    table_struct_page = {p: sum(v) / len(v) for p, v in table_struct_page.items() if v}
    formula_page = {p: sum(v) / len(v) for p, v in formula_page.items() if v}

    return {
        "table_page": table_page,
        "table_struct_page": table_struct_page,
        "table_rows": table_rows,
        "text_page": text_page,
        "formula_page": formula_page,
        "formula_rows": formula_rows,
        "formula_rows_all": formula_rows_all,
        "ro_page": ro_page,
    }


def _load_is_digit(result_dir: Path) -> dict[str, bool]:
    try:
        rows = _load_json(_find_one(result_dir, "_table_result.json"))
    except FileNotFoundError:
        return {}
    mapping = {}
    for row in rows:
        page = row.get("img_id")
        if page:
            mapping[page] = bool(row.get("is_digit", True))
    return mapping


def _subset(scores, allowed: set[str]):
    return {
        "table_page": {p: v for p, v in scores["table_page"].items() if p in allowed},
        "table_struct_page": {p: v for p, v in scores["table_struct_page"].items() if p in allowed},
        "table_rows": [r for r in scores["table_rows"] if r[0] in allowed],
        "text_page": {p: v for p, v in scores["text_page"].items() if p in allowed},
        "formula_page": {p: v for p, v in scores["formula_page"].items() if p in allowed},
        "formula_rows": [r for r in scores["formula_rows"] if r[0] in allowed],
        "formula_rows_all": [r for r in scores["formula_rows_all"] if r[0] in allowed],
        "ro_page": {p: v for p, v in scores["ro_page"].items() if p in allowed},
    }


def _mean(values):
    values = [v for v in values if v is not None]
    return (sum(values) / len(values)) if values else None


def _lang_of(page: str) -> str:
    lang = page.split("_", 1)[0].upper() if "_" in page else "UNKNOWN"
    return _LANG_ALIASES.get(lang, lang)


def _summarize(label: str, gt_pages: set[str], allowed: set[str], scores, is_digit: dict):
    sub = _subset(scores, allowed)
    overall_values = []
    for page in allowed:
        tasks = []
        if page in sub["text_page"]:
            tasks.append(sub["text_page"][page])
        if page in sub["formula_page"]:
            tasks.append(sub["formula_page"][page])
        if page in sub["table_page"]:
            tasks.append(sub["table_page"][page])
        if tasks:
            overall_values.append(sum(tasks) / len(tasks))
    overall = (sum(overall_values) / len(overall_values)) if overall_values else None

    table_page = sub["table_page"]
    table_struct_page = sub["table_struct_page"]
    text_page = sub["text_page"]
    formula_page = sub["formula_page"]
    ro_page = sub["ro_page"]
    table_rows = sub["table_rows"]
    formula_rows = sub["formula_rows"]
    formula_rows_all = sub["formula_rows_all"]

    page = {
        "label": label,
        "population": {
            "gt_pages": len(gt_pages),
            "allowed_pages": len(allowed),
            "excluded_pages": len(gt_pages - allowed),
            "pages_used_in_overall": len(overall_values),
            "text_pages": len(text_page),
            "formula_pages": len(formula_page),
            "table_pages": len(table_page),
            "table_samples": len(table_rows),
            "formula_samples": len(formula_rows),
            "reading_order_pages": len(ro_page),
            "missing_text_pages": len(allowed - set(text_page)),
            "missing_task_pages": len(allowed - (set(text_page) | set(formula_page) | set(table_page))),
        },
        "official_page_level": {
            "overall": overall,
            "text": _mean(text_page.values()),
            "formula_cdm": _mean(formula_page.values()),
            "table_teds": _mean(table_page.values()),
            "table_teds_structure_only": _mean(table_struct_page.values()),
            "reading_order": _mean(ro_page.values()),
        },
        "pooled_element_level": {
            "table_teds": _mean([r[1] for r in table_rows]),
            "table_teds_structure_only": _mean([r[2] for r in table_rows if r[2] is not None]),
            "formula_cdm": _mean([r[1] for r in formula_rows_all]),
        },
        "by_split": {},
        "by_language": {},
    }
    page["aggregation_delta"] = {
        "table_teds_page_minus_pooled": (
            page["official_page_level"]["table_teds"] - page["pooled_element_level"]["table_teds"]
            if page["official_page_level"]["table_teds"] is not None and page["pooled_element_level"]["table_teds"] is not None
            else None
        ),
        "table_teds_structure_page_minus_pooled": (
            page["official_page_level"]["table_teds_structure_only"] - page["pooled_element_level"]["table_teds_structure_only"]
            if page["official_page_level"]["table_teds_structure_only"] is not None and page["pooled_element_level"]["table_teds_structure_only"] is not None
            else None
        ),
    }

    for split_name, want in (("digit", True), ("photo", False)):
        if not is_digit:
            continue
        pages = [p for p in table_page if is_digit.get(p, True) == want]
        if pages:
            page["by_split"][split_name] = {
                "table_pages": len(pages),
                "table_teds": _mean(table_page[p] for p in pages),
                "table_teds_pooled": _mean(r[1] for r in table_rows if is_digit.get(r[0], True) == want),
            }

    by_lang = collections.defaultdict(lambda: {"table": [], "overall": []})
    for p, v in table_page.items():
        by_lang[_lang_of(p)]["table"].append(v)
    for p in allowed:
        tasks = []
        if p in text_page:
            tasks.append(text_page[p])
        if p in formula_page:
            tasks.append(formula_page[p])
        if p in table_page:
            tasks.append(table_page[p])
        if tasks:
            by_lang[_lang_of(p)]["overall"].append(sum(tasks) / len(tasks))
    page["by_language"] = {
        lang: {
            "table_teds": _mean(v["table"]),
            "overall": _mean(v["overall"]),
            "table_pages": len(v["table"]),
        }
        for lang, v in sorted(by_lang.items())
    }
    return page


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--result-dir", required=True, help="official evaluator result directory (contains *_per_table_TEDS.json)")
    ap.add_argument("--gt", required=True, help="MDPBench_public.json or the exact GT subset JSON")
    ap.add_argument("--out", required=True, help="output JSON path")
    ap.add_argument("--label", default="", help="population label, e.g. full_2720 or default_2546")
    ap.add_argument("--exclude-page-list", default="", help="text file with image names/stems to exclude (one per line)")
    ap.add_argument("--strict-page-ids", action="store_true",
                    help="merge multi-index formula keys (_[14, 15, 17]) into their page; default reproduces official calculate_scores.py behaviour")
    args = ap.parse_args(argv)

    global _KEY_SEMANTICS
    _KEY_SEMANTICS = "strict" if args.strict_page_ids else "official"

    result_dir = Path(args.result_dir).resolve()
    gt_pages = _load_gt_pages(Path(args.gt))
    excluded = set()
    if args.exclude_page_list:
        for line in Path(args.exclude_page_list).read_text(encoding="utf-8").splitlines():
            name = line.strip()
            if name:
                excluded.add(os.path.splitext(name)[0])
    allowed = gt_pages - excluded
    if not allowed:
        raise SystemExit("exclusion list removes every GT page")

    scores = _load_page_scores(result_dir, gt_pages)
    is_digit = _load_is_digit(result_dir)
    label = args.label or ("default" if excluded else "full")
    page = _summarize(label, gt_pages, allowed, scores, is_digit)

    page["schema"] = "mdpbench-task-scores/1"
    page["generated_at"] = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    page["result_dir"] = str(result_dir)
    page["gt"] = str(Path(args.gt).resolve())
    page["convention"] = {
        "official": "page-level mean of per-page task scores (matches tools/calculate_scores.py and leaderboard metadata)",
        "pooled": "element-level mean (metric_result.*.all.*); diagnostic only, NOT the official MDPBench task score",
        "formula_caveat": (
            "formula page-level here merges multi-index keys such as _[14, 15, 17] into their page; "
            "official calculate_scores.py treats them as separate pages, so its formula page mean is "
            "about 89.97 instead of 90.57. Table/TEDS is unaffected."
        ),
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(page, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def pct(v):
        return "n/a" if v is None else f"{v * 100:.3f}"

    print(f"[task-scores] {label}: pages={page['population']['pages_used_in_overall']} "
          f"table_pages={page['population']['table_pages']} tables={page['population']['table_samples']}")
    print(f"[task-scores] official page-level: overall={pct(page['official_page_level']['overall'])} "
          f"text={pct(page['official_page_level']['text'])} "
          f"formula={pct(page['official_page_level']['formula_cdm'])} "
          f"table={pct(page['official_page_level']['table_teds'])} "
          f"table_struct={pct(page['official_page_level']['table_teds_structure_only'])} "
          f"ro={pct(page['official_page_level']['reading_order'])}")
    print(f"[task-scores] pooled (diagnostic): table={pct(page['pooled_element_level']['table_teds'])} "
          f"table_struct={pct(page['pooled_element_level']['table_teds_structure_only'])} "
          f"formula={pct(page['pooled_element_level']['formula_cdm'])}")
    print(f"[task-scores] wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())