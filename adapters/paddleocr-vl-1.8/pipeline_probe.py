"""Run the official VL-1.8 pipeline from a config template on a few inputs, with backend proof."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import backend_proof  # noqa: E402
from pipeline_factory import build_pipeline  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--models-root", required=True)
    ap.add_argument("--inputs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", required=True, choices=backend_proof.MODES)
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--attn", default="sdpa")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--vlm-batch", type=int, default=-1)
    ap.add_argument("--warmup", action="store_true", help="run the first input once before timing")
    ap.add_argument("--predict-kw", default="{}", help="JSON kwargs for predict()")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    pipe, cfg = build_pipeline(args.template, args.models_root, {"VLM_DTYPE": args.dtype, "VLM_ATTN": args.attn, "VLM_BATCH": args.vlm_batch}, device=args.device)
    init_s = time.perf_counter() - t0
    proof = backend_proof.collect(pipe)
    proof["observed_mode"] = backend_proof.classify(proof)
    (out / "backend_proof.json").write_text(json.dumps(proof, indent=2, ensure_ascii=False), encoding="utf-8")
    backend_proof.assert_mode(proof, args.mode)
    print("backend proof:", proof["observed_mode"], flush=True)

    kw = json.loads(args.predict_kw)
    timings = {"init_s": init_s, "inputs": []}
    if args.warmup:
        t = time.perf_counter()
        pipe.predict(args.inputs[0], **kw)
        timings["warmup_s"] = time.perf_counter() - t
        print(f"warmup {timings['warmup_s']:.1f}s", flush=True)
    for inp in args.inputs:
        t = time.perf_counter()
        results = pipe.predict(inp, **kw)
        dt = time.perf_counter() - t
        stem = Path(inp).stem
        for i, res in enumerate(results):
            res.save_to_json(str(out / f"{stem}_p{i}.json"))
            page_dir = out / f"{stem}_p{i}"
            page_dir.mkdir(parents=True, exist_ok=True)
            res.save_to_markdown(str(page_dir))
        timings["inputs"].append({"input": inp, "pages": len(results), "seconds": dt})
        print(f"{inp}: {len(results)} page(s) in {dt:.1f}s", flush=True)
    (out / "timings.json").write_text(json.dumps(timings, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
