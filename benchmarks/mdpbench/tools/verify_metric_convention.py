#!/usr/bin/env python
"""Verify the MDPBench/OmniDocBench table-TEDS aggregation root cause.

Reads the page-level task-score evidence produced by task_scores.py and the
OmniDocBench metrics summary, then asserts the numbers that establish the root
cause:

  * the old MDPBench 69.51 is the pooled per-table mean;
  * the official MDPBench table task score is the page-level mean on the full
    2,720 population: 75.97 vs official 78.70 (-2.73). The 2,546 subset (78.89)
    is diagnostic only and is not the official population;
  * the same reporting mistake changes OmniDocBench table TEDS by only ~0.55
    points (95.95 pooled vs 96.50 page-level), which is why the bug was
    invisible there.

Exit code 0 = all checks pass.  Writes a JSON + Markdown report next to the
evidence.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FULL = REPO_ROOT / "evidence" / "mdpbench-full2720-fixed174" / "task_scores-full2720.json"
DEFAULT_DEFAULT = REPO_ROOT / "evidence" / "mdpbench-full2720-fixed174" / "task_scores-default2546.json"
DEFAULT_OMNI = REPO_ROOT / "evidence" / "vl09-full1651" / "metrics-summary.json"
DEFAULT_OUT = REPO_ROOT / "evidence" / "mdpbench-full2720-fixed174" / "metric_convention_verification.json"

OFFICIAL_MDPBENCH_TABLE = 0.7870
OFFICIAL_OMNI_TABLE = 0.9656
TOL = 5e-4


def _load(path: Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _check(name, actual, expected, tol=TOL):
    ok = actual is not None and abs(float(actual) - float(expected)) <= tol
    return {"name": name, "actual": actual, "expected": expected, "tolerance": tol, "pass": bool(ok)}


def _pct(value):
    return None if value is None else round(value * 100, 3)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", default=str(DEFAULT_FULL))
    ap.add_argument("--default", dest="default_path", default=str(DEFAULT_DEFAULT))
    ap.add_argument("--omni", default=str(DEFAULT_OMNI))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)

    full = _load(Path(args.full))
    default = _load(Path(args.default_path))
    omni = _load(Path(args.omni))

    fp = full["official_page_level"]
    fpool = full["pooled_element_level"]
    dp = default["official_page_level"]
    dpool = default["pooled_element_level"]
    omni_table = omni["notebook_metric_summary"]["metrics"]["table_TEDS"]
    omni_pooled = float(omni["raw_metrics"]["table_teds"])
    omni_page = float(omni_table["raw"])

    checks = [
        _check("full pooled table TEDS == old reported 69.51", fpool["table_teds"], 0.6950987, 1e-4),
        _check("full page-level table TEDS == 75.968", fp["table_teds"], 0.7596816, 1e-4),
        _check("full page-level structure TEDS == 81.018", fp["table_teds_structure_only"], 0.8101790, 1e-4),
        _check("default page-level table TEDS == 78.892", dp["table_teds"], 0.7889151, 1e-4),
        _check("default page-level structure TEDS == 83.749", dp["table_teds_structure_only"], 0.8374850, 1e-4),
        _check("default pooled table TEDS == old 72.76", dpool["table_teds"], 0.7276119, 1e-4),
        _check("full page-level vs official 78.70 (official population)", fp["table_teds"] - OFFICIAL_MDPBENCH_TABLE, -0.0273184, 1e-4),
        _check("diagnostic default vs official 78.70 (not official population)", dp["table_teds"] - OFFICIAL_MDPBENCH_TABLE, 0.0019151, 1e-4),
        _check("full page-level vs pooled delta == 6.458 pp", fp["table_teds"] - fpool["table_teds"], 0.0645829, 1e-4),
        _check("full vs default page-level delta == 2.923 pp", dp["table_teds"] - fp["table_teds"], 0.0292333, 1e-4),
        _check("OmniDocBench page-level table TEDS == 96.502", omni_page, 0.9650234, 1e-4),
        _check("OmniDocBench pooled table TEDS == old 95.949", omni_pooled, 0.9594898, 1e-4),
        _check("OmniDocBench page-level vs official 96.56", omni_page, OFFICIAL_OMNI_TABLE, 2e-3),
    ]
    all_pass = all(c["pass"] for c in checks)

    decomposition = {
        "official_target_population": "full_2720",
        "old_reported_pooled_full": _pct(fpool["table_teds"]),
        "aggregation_correction_pooled_to_page_full": _pct(fp["table_teds"] - fpool["table_teds"]),
        "full_page_level_vs_official": _pct(fp["table_teds"] - OFFICIAL_MDPBENCH_TABLE),
        "remaining_full_gap_vs_official": _pct(fp["table_teds"] - OFFICIAL_MDPBENCH_TABLE),
        "diagnostic_default2546_page_level": _pct(dp["table_teds"]),
        "diagnostic_default2546_vs_official": _pct(dp["table_teds"] - OFFICIAL_MDPBENCH_TABLE),
        "diagnostic_population_correction_full_to_default": _pct(dp["table_teds"] - fp["table_teds"]),
    }

    report = {
        "schema": "mdpbench-metric-convention-verification/1",
        "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "all_pass": all_pass,
        "checks": checks,
        "mdpbench": {
            "official_target_population": "full_2720",
            "full_2720_mixed_decoding": {
                "table_pages": full["population"]["table_pages"],
                "table_samples": full["population"]["table_samples"],
                "page_level_table_teds": _pct(fp["table_teds"]),
                "pooled_table_teds": _pct(fpool["table_teds"]),
                "page_level_structure_teds": _pct(fp["table_teds_structure_only"]),
                "page_level_overall": _pct(fp["overall"]),
                "delta_vs_official_table_teds": _pct(fp["table_teds"] - OFFICIAL_MDPBENCH_TABLE),
                "delta_vs_official_overall": _pct(fp["overall"] - 0.9102),
                "pooled_overall_note": "official overall is page-level; see calculate_scores.py",
            },
            "diagnostic_default_2546": {
                "table_pages": default["population"]["table_pages"],
                "table_samples": default["population"]["table_samples"],
                "page_level_table_teds": _pct(dp["table_teds"]),
                "pooled_table_teds": _pct(dpool["table_teds"]),
                "page_level_structure_teds": _pct(dp["table_teds_structure_only"]),
                "page_level_overall": _pct(dp["overall"]),
                "note": "excludes the 174 hardest pages; diagnostic only, not the official population",
            },
            "official_target_table_teds": OFFICIAL_MDPBENCH_TABLE * 100,
            "decomposition_pp": decomposition,
        },
        "omnidocbench": {
            "page_level_table_teds": _pct(omni_page),
            "pooled_table_teds": _pct(omni_pooled),
            "official_target_table_teds": OFFICIAL_OMNI_TABLE * 100,
            "page_level_delta_vs_official": _pct(omni_page - OFFICIAL_OMNI_TABLE),
            "pooled_delta_vs_official": _pct(omni_pooled - OFFICIAL_OMNI_TABLE),
            "page_level_overall": omni["notebook_metric_summary"].get("overall_notebook"),
        },
        "inputs": {"full": args.full, "default": args.default_path, "omni": args.omni},
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md = []
    md.append("# MDPBench / OmniDocBench table-TEDS aggregation verification\n")
    md.append(f"Generated: {report['generated_at']}\n")
    md.append("## Result\n")
    md.append(f"**{'PASS' if all_pass else 'FAIL'}** - {sum(1 for c in checks if c['pass'])}/{len(checks)} checks\n")
    md.append("## MDPBench\n")
    md.append("| Population | Table pages | Tables | Page-level TEDS | Pooled TEDS | Page-level vs official |")
    md.append("|---|---:|---:|---:|---:|---:|")
    md.append(f"| Official target (full 2,720) | - | - | {OFFICIAL_MDPBENCH_TABLE * 100:.3f} | - | 0.000 |")
    md.append(
        "| Local full 2,720 (official population) | {tp} | {ts} | {pg:.3f} | {po:.3f} | {d:+.3f} |".format(
            tp=full["population"]["table_pages"], ts=full["population"]["table_samples"],
            pg=fp["table_teds"] * 100, po=fpool["table_teds"] * 100,
            d=(fp["table_teds"] - OFFICIAL_MDPBENCH_TABLE) * 100,
        )
    )
    md.append(
        "| Diagnostic: pure-default 2,546 (not official) | {tp} | {ts} | {pg:.3f} | {po:.3f} | {d:+.3f} |".format(
            tp=default["population"]["table_pages"], ts=default["population"]["table_samples"],
            pg=dp["table_teds"] * 100, po=dpool["table_teds"] * 100,
            d=(dp["table_teds"] - OFFICIAL_MDPBENCH_TABLE) * 100,
        )
    )
    md.append("")
    md.append("The official MDPBench population is the full 2,720 pages. The 2,546 subset is a")
    md.append("diagnostic only: it excludes the 174 hardest pages and must not replace the full-set score.")
    md.append("")
    md.append("Decomposition (pp): " + json.dumps(decomposition, ensure_ascii=False))
    md.append("")
    md.append("## OmniDocBench v1.6\n")
    md.append("| Convention | Table TEDS | Delta vs official 96.56 |")
    md.append("|---|---:|---:|")
    md.append(f"| Page-level (official notebook) | {omni_page * 100:.3f} | {(omni_page - OFFICIAL_OMNI_TABLE) * 100:+.3f} |")
    md.append(f"| Pooled (old report) | {omni_pooled * 100:.3f} | {(omni_pooled - OFFICIAL_OMNI_TABLE) * 100:+.3f} |")
    md.append("")
    md.append("## Checks\n")
    md.append("| Check | Actual | Expected | Pass |")
    md.append("|---|---:|---:|---|")
    for c in checks:
        actual = "n/a" if c["actual"] is None else f"{c['actual']:.6f}"
        md.append(f"| {c['name']} | {actual} | {c['expected']:.6f} | {'PASS' if c['pass'] else 'FAIL'} |")
    md_path = out.with_suffix(".md")
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n".join(md))
    print(f"\nWrote {out}")
    print(f"Wrote {md_path}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())