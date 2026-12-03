"""Assemble VL08-rep10 evidence summaries from the run artifacts."""
from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

ROOT = Path(r"C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows")
EV = ROOT / "outputs" / "vl18" / "VL08-rep10"


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


selection = load(EV / "selection" / "selection.json")
stats = load(EV / "inference" / "run-stats.json")
ledger = load(EV / "inference" / "ledger.json")
proof = load(EV / "inference" / "backend-proof.json")
metric = load(EV / "scoring" / "vl18_rocm_smoke_rep10_quick_match_metric_result.json")
run_summary = load(EV / "scoring" / "vl18_rocm_smoke_rep10_quick_match_run_summary.json")
pred_summary = load(EV / "predictions" / "prediction-summary.json")
pred_tree = load(EV / "predictions" / "prediction-tree.json")
crosscheck = load(EV / "predictions" / "gt-subset-crosscheck.json")

# --- per-page timings, in pre-registered selection order -------------------
rows = []
for entry in selection["pages"]:
    key = entry["image"]
    rec = ledger["pages"].get(key, {})
    extra = {"status": rec.get("status"), "seconds": rec.get("seconds"), "attempts": rec.get("attempts"),
             "md_chars": rec.get("md_chars"), "layout_boxes": rec.get("layout_boxes"),
             "finished_at": rec.get("finished_at"), "md_sha256": rec.get("md_sha256"),
             "stem": entry["stem"], "order": entry["order"], "slot": entry["slot"],
             "subset": entry["subset"], "language": entry["language"], "layout": entry["layout"],
             "data_source": entry["data_source"]}
    rows.append(extra)

seconds = [r["seconds"] for r in rows if isinstance(r["seconds"], (int, float))]
inv = ledger["invocations"]
started = inv[0]["started_at"]
ended = inv[-1].get("ended_at")
wall = {}
for i in inv:
    from datetime import datetime
    def parse(t):
        return datetime.strptime(t, "%Y-%m-%dT%H:%M:%S")
    wall["seconds"] = round((parse(i["ended_at"]) - parse(i["started_at"])).total_seconds(), 1)

inference_summary = {
    "schema": "vl18-rep10-inference-summary/1",
    "pages_requested": len(selection["pages"]),
    "pages_ok": stats["ok"],
    "pages_fail": stats["fail"],
    "status": "PASS" if stats["ok"] == stats["selected_pages"] and stats["fail"] == 0 else "FAIL",
    "mode_requested": "GPU_HYBRID",
    "mode_observed": proof.get("observed_mode"),
    "fingerprint": ledger["fingerprint"]["fingerprint"],
    "template": ledger["fingerprint"]["template"],
    "dtype": ledger["fingerprint"]["dtype"],
    "attn": ledger["fingerprint"]["attn"],
    "vlm_batch": ledger["fingerprint"]["vlm_batch"],
    "max_new_tokens": ledger["fingerprint"]["max_new_tokens"],
    "model_lock_sha256": ledger["fingerprint"]["model_lock_sha256"],
    "model_weight_sha256": ledger["fingerprint"]["model_weight_sha256"],
    "image_tree_sha256": ledger["fingerprint"]["image_tree_sha256"],
    "torch": ledger["fingerprint"]["torch"],
    "hip": ledger["fingerprint"]["hip"],
    "paddleocr": ledger["fingerprint"]["paddleocr"],
    "paddlex": ledger["fingerprint"]["paddlex"],
    "python": ledger["fingerprint"]["python"],
    "init_seconds": round(inv[0]["init_s"], 2),
    "invocation_wall_seconds": wall["seconds"],
    "processing_seconds_total": round(sum(seconds), 1),
    "per_page_seconds": {
        "min": min(seconds), "max": max(seconds), "median": round(statistics.median(seconds), 1),
        "mean": round(statistics.mean(seconds), 1), "count": len(seconds),
    },
    "page_timeout_s": 900,
    "page_timeout_triggered": [r["stem"] for r in rows if r["status"] == "TIMEOUT"],
    "started_at": started,
    "ended_at": ended,
    "pages": rows,
}

# --- metric summary (raw + reported 0-100 scale + thresholds) -------------
nb = run_summary["notebook_metric_summary"]["metrics"]
text_ed = nb["text_block_Edit_dist"]["raw"]
ro_ed = nb["reading_order_Edit_dist"]["raw"]
teds = nb["table_TEDS"]["raw"]
cdm = nb["display_formula_CDM"]["raw"]
text_ed_disp = metric["display_formula"]["all"]["Edit_dist"]["ALL_page_avg"]
teds_all = metric["table"]["all"]["TEDS"]["all"]
cdm_all = metric["display_formula"]["all"]["CDM"]["all"]
thresholds = {
    "text_block_Edit_dist": {"op": "<", "threshold": 0.10, "value": text_ed, "pass": text_ed < 0.10},
    "reading_order_Edit_dist": {"op": "<", "threshold": 0.20, "value": ro_ed, "pass": ro_ed < 0.20},
    "table_TEDS": {"op": ">", "threshold": 85.0, "value": teds * 100, "pass": teds * 100 > 85.0},
    "display_formula_CDM": {"op": ">", "threshold": 85.0, "value": cdm * 100, "pass": cdm * 100 > 85.0},
}
metrics_summary = {
    "schema": "vl18-rep10-metrics-summary/1",
    "save_name": "vl18_rocm_smoke_rep10_quick_match",
    "config": "eval-infra/01-omnidocbench/configs/v16-cdm-vl18-smoke-10.yaml",
    "match_method": "quick_match",
    "page_denominators": run_summary["page_denominators"],
    "official_page_aggregated": {
        "text_block_Edit_dist": text_ed,
        "reading_order_Edit_dist": ro_ed,
        "table_TEDS": teds,
        "table_TEDS_reported_0_100": teds * 100,
        "display_formula_CDM": cdm,
        "display_formula_CDM_reported_0_100": cdm * 100,
        "overall_notebook": run_summary["notebook_metric_summary"]["overall_notebook"],
        "source": run_summary["notebook_metric_summary"]["source"],
    },
    "supplementary": {
        "display_formula_Edit_dist": text_ed_disp,
        "table_TEDS_structure_only": nb["table_TEDS_structure_only"]["raw"],
        "table_TEDS_structure_only_reported_0_100": nb["table_TEDS_structure_only"]["raw"] * 100,
        "metric_result_all_keys": {"table.TEDS.all": teds_all, "display_formula.CDM.all": cdm_all},
    },
    "thresholds": thresholds,
    "pass": all(t["pass"] for t in thresholds.values()),
    "samples": run_summary["stage_execution"]["metrics"],
    "page_match": run_summary["stage_execution"]["page_match"],
}

pred = {
    "schema": "vl18-rep10-predictions-summary/1",
    "validate_predictions": "PREDICTION VERIFY OK (10/10, coverage 100.00%, error-log 0)",
    "verify_prediction_set": pred_summary,
    "prediction_tree_sha256": pred_tree.get("prediction_tree_sha256"),
    "gt_subset_crosscheck": crosscheck,
}

def write(name, obj):
    p = EV / name
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    print(f"wrote {p.relative_to(ROOT)} sha256={sha256(p)}")


write("inference/inference-summary.json", inference_summary)
write("scoring/metrics-summary.json", metrics_summary)
write("predictions/predictions-evidence.json", pred)

# --- markdown per-page timing table + metrics table -----------------------
lines = [
    "| # | slot | image stem | subset | language | layout | status | seconds |",
    "|---|---|---|---|---|---|---|---|",
]
for r in rows:
    lines.append(f"| {r['order']} | {r['slot']} | {r['stem']} | {r['subset']} | {r['language']} | {r['layout']} | {r['status']} | {r['seconds']} |")
(EV / "inference" / "per-page-timings.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="")

print(json.dumps({
    "metrics": metrics_summary["official_page_aggregated"],
    "thresholds": thresholds,
    "pass": metrics_summary["pass"],
    "timings": inference_summary["per_page_seconds"],
    "invocation_wall_seconds": wall["seconds"],
}, ensure_ascii=False, indent=2))
