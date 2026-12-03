"""Compare the pre-registered rep10 GT subset with the prediction-derived subset.

The pre-registered GT subset (selected before inference) is authoritative; the
prediction-derived subset is only a consistency check (build_prediction_subset.py).
"""
import hashlib
import json
from pathlib import Path

root = Path(r"C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows")
prereg = root / "eval-infra" / "01-omnidocbench" / "data" / "OmniDocBench_vl18_smoke_rep10.json"
derived = root / "tmp" / "audit-rep10" / "OmniDocBench_vl18_smoke_rep10_from_predictions.json"
out = root / "outputs" / "vl18" / "VL08-rep10" / "predictions" / "gt-subset-crosscheck.json"


def load(p):
    pages = json.loads(p.read_text(encoding="utf-8"))
    return pages, [Path(pg["page_info"]["image_path"]).name for pg in pages]


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


pre_pages, pre_names = load(prereg)
der_pages, der_names = load(derived)
result = {
    "pre_registered": {
        "path": "eval-infra/01-omnidocbench/data/OmniDocBench_vl18_smoke_rep10.json",
        "pages": len(pre_pages),
        "images": pre_names,
        "sha256": sha256(prereg),
    },
    "prediction_derived": {
        "path": "tmp/audit-rep10/OmniDocBench_vl18_smoke_rep10_from_predictions.json",
        "pages": len(der_pages),
        "images": der_names,
        "sha256": sha256(derived),
    },
    "same_stem_set": sorted(pre_names) == sorted(der_names),
    "only_pre_registered": sorted(set(pre_names) - set(der_names)),
    "only_prediction_derived": sorted(set(der_names) - set(pre_names)),
    "verdict": "PASS" if sorted(pre_names) == sorted(der_names) else "FAIL",
}
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["verdict"] == "PASS" else 1)
