"""VL04: PaddleOCR-VL-1.8-0.9B through official Transformers on a chosen torch device.

Loads the locked model dir with AutoProcessor/AutoModelForImageTextToText (the
same classes PaddleX's transformers engine uses), runs the requested task
prompts on each image, and records output text, token counts, latency, the
device/dtype of every parameter and of the generated tensors. With --profile
it captures a torch.profiler trace and lists the top GPU kernels so GPU
execution of both the vision encoder and the decoder is evidenced.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

TASKS = {
    "ocr": "OCR:",
    "table": "Table Recognition:",
    "formula": "Formula Recognition:",
    "chart": "Chart Recognition:",
    "spotting": "Spotting:",
    "seal": "Seal Recognition:",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--images", nargs="+", required=True)
    ap.add_argument("--tasks", nargs="+", default=["ocr"])
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--attn", default="eager")
    ap.add_argument("--max-new-tokens", type=int, default=4096)
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--profile", action="store_true")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor

    dtype = getattr(torch, args.dtype)
    t0 = time.perf_counter()
    processor = AutoProcessor.from_pretrained(args.model_dir)
    model = AutoModelForImageTextToText.from_pretrained(
        args.model_dir, dtype=dtype, attn_implementation=args.attn
    ).to(args.device).eval()
    if args.device.startswith("cuda"):
        torch.cuda.synchronize()
    load_s = time.perf_counter() - t0

    devs = Counter((str(p.device), str(p.dtype)) for p in model.parameters())
    ev = {
        "model_dir": args.model_dir,
        "model_class": type(model).__module__ + "." + type(model).__name__,
        "torch": torch.__version__,
        "hip": getattr(torch.version, "hip", None),
        "device_arg": args.device,
        "device_name": torch.cuda.get_device_name(0) if args.device.startswith("cuda") else "cpu",
        "dtype": args.dtype,
        "attn_implementation": args.attn,
        "config_attn_implementation": getattr(model.config, "_attn_implementation", None),
        "param_device_dtype_counts": {f"{d}|{t}": n for (d, t), n in devs.items()},
        "load_s": load_s,
        "runs": [],
    }

    def one(img_path, task):
        image = Image.open(img_path).convert("RGB")
        messages = [{"role": "user", "content": [{"type": "image", "image": image}, {"type": "text", "text": TASKS[task]}]}]
        prompt = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = processor(images=[image], text=[prompt], return_tensors="pt").to(args.device)
        if "pixel_values" in inputs:
            inputs["pixel_values"] = inputs["pixel_values"].to(dtype)
        if args.device.startswith("cuda"):
            torch.cuda.synchronize()
        t = time.perf_counter()
        with torch.inference_mode():
            out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False, use_cache=not args.no_cache)
        if args.device.startswith("cuda"):
            torch.cuda.synchronize()
        dt = time.perf_counter() - t
        new = out[0, inputs["input_ids"].shape[1]:]
        text = processor.decode(new, skip_special_tokens=True)
        return {
            "image": str(img_path), "task": task, "seconds": dt,
            "prompt_tokens": int(inputs["input_ids"].shape[1]), "new_tokens": int(new.numel()),
            "tokens_per_s": new.numel() / dt if dt else None,
            "hit_max_new_tokens": int(new.numel()) >= args.max_new_tokens,
            "output_device": str(out.device), "pixel_values_device": str(inputs["pixel_values"].device),
            "text": text,
        }

    for r in range(args.repeat):
        for img in args.images:
            for task in args.tasks:
                rec = one(img, task)
                rec["repeat"] = r
                ev["runs"].append(rec)
                print(f"[{r}] {Path(img).name} {task}: {rec['new_tokens']} tok in {rec['seconds']:.2f}s -> {rec['text'][:80]!r}", flush=True)

    if args.profile and args.device.startswith("cuda"):
        from torch.profiler import ProfilerActivity, profile

        with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
            one(args.images[0], args.tasks[0])
        trace = Path(args.out).with_suffix(".trace.json")
        prof.export_chrome_trace(str(trace))
        rows = []
        for e in prof.key_averages():
            dev_t = getattr(e, "device_time_total", 0) or getattr(e, "cuda_time_total", 0)
            if dev_t > 0:
                rows.append((dev_t, e.key, e.count))
        rows.sort(reverse=True)
        ev["profile_top_device_kernels"] = [{"device_time_us": t, "name": k, "count": c} for t, k, c in rows[:40]]
        ev["profile_device_kernel_count"] = len(rows)
        ev["profile_trace"] = str(trace)
    if args.device.startswith("cuda"):
        ev["max_memory_allocated"] = torch.cuda.max_memory_allocated()
        ev["max_memory_reserved"] = torch.cuda.max_memory_reserved()

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(ev, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
