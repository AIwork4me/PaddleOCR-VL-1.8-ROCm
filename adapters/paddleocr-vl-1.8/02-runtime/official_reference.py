"""VL02: official PaddleOCR-VL-1.8 pipeline on CPU (Paddle engine), fully offline.

Runs the unmodified PaddleOCRVL(pipeline_version="v1.8", device="cpu") API with
locally verified model directories, records per-stage timings and saves JSON,
Markdown, layout outputs and the effective config. Never used as a GPU score.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--models-root", required=True)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--engine", default=None)
    ap.add_argument("--use-layout-deform", action="store_true")
    ap.add_argument("--use-doc-postprocess", choices=["true", "false", "default"], default="default")
    args = ap.parse_args()

    # Offline: refuse any hoster lookup; all models come from verified local dirs.
    os.environ["PADDLE_PDX_MODEL_SOURCE"] = "local"
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    root = Path(args.models_root)
    os.environ["PADDLEX_DOC_POSTPROCESS_MODELS"] = str(root / "PaddleOCR-VL-1.8-doc-postprocess-models")

    from paddleocr import PaddleOCRVL

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    kw = dict(
        pipeline_version="v1.8",
        device=args.device,
        layout_detection_model_dir=str(root / "PP-DocLayoutV4_infer"),
        vl_rec_model_dir=str(root / "PaddleOCR-VL-1.8_infer"),
        use_layout_deform=args.use_layout_deform or None,
    )
    if args.engine:
        kw["engine"] = args.engine
    t0 = time.perf_counter()
    pipe = PaddleOCRVL(**kw)
    t_init = time.perf_counter() - t0
    try:
        pipe.export_paddlex_config_to_yaml(str(out / "effective_paddlex_config.yaml"))
    except Exception as exc:
        print("config export failed:", repr(exc))

    timings = {"init_s": t_init, "pages": []}
    for inp in args.inputs:
        t1 = time.perf_counter()
        results = pipe.predict(inp)
        dt = time.perf_counter() - t1
        stem = Path(inp).stem
        for i, res in enumerate(results):
            tag = f"{stem}_p{i}"
            res.save_to_json(str(out / f"{tag}.json"))
            res.save_to_markdown(str(out / tag))
        timings["pages"].append({"input": inp, "pages": len(results), "seconds": dt})
        print(f"{inp}: {len(results)} page(s) in {dt:.1f}s", flush=True)
    (out / "timings.json").write_text(json.dumps(timings, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
