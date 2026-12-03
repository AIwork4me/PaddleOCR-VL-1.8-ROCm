# -*- coding: utf-8 -*-
"""Collect and verify the PaddleOCR-VL-1.8 Windows ROCm runtime (read-only).

Checks: python/torch/ROCm identity, gfx1151 device identity, HSA override
absence, package versions + editable install paths, and a real bf16 GPU matmul
with numerical comparison against CPU. Exit 0 = all required checks pass.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from importlib import metadata


def _dist_info(name: str) -> dict:
    try:
        dist = metadata.distribution(name)
        info = {
            "version": dist.version,
            "editable": False,
            "direct_url": None,
        }
        text = dist.read_text("direct_url.json")
        if text:
            url = json.loads(text)
            info["direct_url"] = url.get("url")
            info["editable"] = bool(url.get("dir_info", {}).get("editable"))
        return info
    except Exception as exc:  # noqa: BLE001 - evidence only
        return {"error": repr(exc)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--skip-ops", action="store_true")
    args = ap.parse_args()

    checks = []
    result: dict = {
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "env": {k: os.environ.get(k) for k in (
            "HSA_OVERRIDE_GFX_VERSION", "HIP_VISIBLE_DEVICES",
            "ROCR_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES",
            "HIP_PATH", "ROCM_PATH", "HIP_PLATFORM",
            "TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL",
        )},
        "distributions": {
            name: _dist_info(name)
            for name in ("torch", "torchvision", "transformers", "paddlepaddle",
                         "paddlex", "paddleocr", "rocm-sdk-core",
                         "rocm-sdk-libraries-custom")
        },
    }

    def check(name: str, ok: bool, detail=None) -> None:
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    try:
        import torch

        result["torch_version"] = torch.__version__
        result["torch_hip"] = getattr(torch.version, "hip", None)
        result["torch_cuda"] = getattr(torch.version, "cuda", None)
        result["cuda_is_available"] = torch.cuda.is_available()
        check("torch_import", True)
        check("torch_is_rocm", bool(getattr(torch.version, "hip", None)) and not getattr(torch.version, "cuda", None))
        check("cuda_api_available", bool(torch.cuda.is_available()))
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            result["device"] = {
                "name": torch.cuda.get_device_name(0),
                "gcn_arch": getattr(props, "gcnArchName", None),
                "total_memory": props.total_memory,
                "multi_processor_count": props.multi_processor_count,
                "major": props.major,
                "minor": props.minor,
            }
            check("gfx1151", str(getattr(props, "gcnArchName", "")).startswith("gfx1151"))
        check("hsa_override_empty", not os.environ.get("HSA_OVERRIDE_GFX_VERSION"))

        if not args.skip_ops and torch.cuda.is_available():
            torch.manual_seed(0)
            a = torch.randn(512, 512, dtype=torch.bfloat16)
            b = torch.randn(512, 512, dtype=torch.bfloat16)
            cpu = (a.float() @ b.float())
            gpu = (a.to("cuda:0") @ b.to("cuda:0")).float().cpu()
            torch.cuda.synchronize()
            err = (cpu - gpu).abs().max().item()
            result["bf16_matmul"] = {
                "max_abs_err": err,
                "finite": bool(torch.isfinite(gpu).all().item()),
                "out_device": "cuda:0",
            }
            check("bf16_matmul_gpu", err < 1.0 and bool(torch.isfinite(gpu).all().item()), {"max_abs_err": err})
            result["max_memory_allocated"] = torch.cuda.max_memory_allocated()
    except Exception as exc:  # noqa: BLE001 - report and fail
        result["torch_error"] = repr(exc)
        check("torch_import", False, repr(exc))

    for name in ("paddle", "paddlex", "paddleocr", "transformers"):
        try:
            module = __import__(name)
            result.setdefault("imports", {})[name] = getattr(module, "__file__", None)
            check(f"import_{name}", True)
        except Exception as exc:  # noqa: BLE001
            result.setdefault("imports", {})[name] = None
            check(f"import_{name}", False, repr(exc))

    result["checks"] = checks
    result["verdict"] = "PASS" if all(c["pass"] for c in checks) else "FAIL"
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(text)
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())