"""Backend identity and placement proof for the PaddleOCR-VL-1.8 pipeline.

Walks the live PaddleOCRVL object to the PaddleX sub-models and reports, per
core model, the predictor class, engine, requested device and (for torch
models) where every parameter actually lives. `assert_mode` fails closed when
the observed placement does not match the declared run mode.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

MODES = ("GPU_FULL_CORE", "GPU_HYBRID", "CPU_REFERENCE")


def find_inner(obj: Any, depth: int = 0):
    if hasattr(obj, "vl_rec_model") and hasattr(obj, "layout_det_model"):
        return obj
    if depth > 4:
        return None
    for name in ("paddlex_pipeline", "_pipeline", "pipeline", "_pipelines", "_multi_device_inference_pipeline"):
        child = getattr(obj, name, None)
        if child is None:
            continue
        if isinstance(child, (list, tuple)):
            for c in child:
                found = find_inner(c, depth + 1)
                if found is not None:
                    return found
        else:
            found = find_inner(child, depth + 1)
            if found is not None:
                return found
    for v in getattr(obj, "__dict__", {}).values():
        if hasattr(v, "vl_rec_model") and hasattr(v, "layout_det_model"):
            return v
    return None


def _torch_placement(model) -> dict:
    out: dict = {}
    try:
        import torch

        if isinstance(model, torch.nn.Module):
            c = Counter((str(p.device), str(p.dtype)) for p in model.parameters())
            out["param_device_dtype_counts"] = {f"{d}|{t}": n for (d, t), n in c.items()}
            out["torch_hip"] = getattr(torch.version, "hip", None)
            if torch.cuda.is_available():
                out["gpu_name"] = torch.cuda.get_device_name(0)
                out["gpu_arch"] = getattr(torch.cuda.get_device_properties(0), "gcnArchName", None)
    except Exception as exc:  # evidence only
        out["torch_error"] = repr(exc)
    return out


def describe_predictor(pred) -> dict:
    if pred is None:
        return {"present": False}
    info = {
        "present": True,
        "class": type(pred).__module__ + "." + type(pred).__name__,
        "model_name": getattr(pred, "model_name", None),
        "model_dir": str(getattr(pred, "model_dir", None)),
        "device": str(getattr(pred, "device", None)),
    }
    eng = getattr(pred, "_engine_config", None)
    if isinstance(eng, dict):
        info["engine_config"] = {k: (v if isinstance(v, (str, int, float, bool, type(None))) else str(v)) for k, v in eng.items()}
    runner = getattr(pred, "runner", None)
    if runner is not None:
        info["runner_class"] = type(runner).__name__
        for attr in ("_device", "device", "providers"):
            if hasattr(runner, attr):
                info[f"runner_{attr}"] = str(getattr(runner, attr))
        sess = getattr(runner, "_session", None) or getattr(runner, "session", None)
        if sess is not None and hasattr(sess, "get_providers"):
            info["ort_session_providers"] = sess.get_providers()
    infer = getattr(pred, "infer", None)
    if infer is not None:
        info["infer_class"] = type(infer).__module__ + "." + type(infer).__name__
        info.update(_torch_placement(infer))
    hf = getattr(pred, "model", None)
    if hf is not None and "param_device_dtype_counts" not in info:
        info.update(_torch_placement(hf))
    return info


def collect(pipeline) -> dict:
    inner = find_inner(pipeline)
    if inner is None:
        return {"error": "could not locate PaddleX PaddleOCR-VL pipeline internals"}
    return {
        "layout": describe_predictor(getattr(inner, "layout_det_model", None)),
        "vlm": describe_predictor(getattr(inner, "vl_rec_model", None)),
        "doc_postprocess_device": str(getattr(inner, "doc_postprocess_device", None)),
    }


def _on_gpu(info: dict) -> bool:
    counts = info.get("param_device_dtype_counts") or {}
    if counts:
        return all(k.startswith("cuda") for k in counts)
    provs = info.get("ort_session_providers") or []
    return bool(provs) and provs[0] in ("DmlExecutionProvider", "MIGraphXExecutionProvider", "ROCMExecutionProvider")


def classify(proof: dict) -> str:
    lay, vlm = proof.get("layout", {}), proof.get("vlm", {})
    lg, vg = _on_gpu(lay), _on_gpu(vlm)
    if lg and vg:
        return "GPU_FULL_CORE"
    if lg or vg:
        return "GPU_HYBRID"
    return "CPU_REFERENCE"


def assert_mode(proof: dict, mode: str) -> str:
    if mode not in MODES:
        raise ValueError(mode)
    observed = classify(proof)
    if observed != mode:
        raise RuntimeError(f"backend proof failed: declared {mode}, observed {observed}: {proof}")
    if mode != "CPU_REFERENCE":
        vlm = proof["vlm"]
        if mode in ("GPU_FULL_CORE", "GPU_HYBRID") and not _on_gpu(vlm) and not _on_gpu(proof["layout"]):
            raise RuntimeError("no core model on GPU")
        arch = vlm.get("gpu_arch") or ""
        if _on_gpu(vlm) and not arch.startswith("gfx1151"):
            raise RuntimeError(f"VLM GPU arch {arch!r} is not gfx1151")
    return observed
