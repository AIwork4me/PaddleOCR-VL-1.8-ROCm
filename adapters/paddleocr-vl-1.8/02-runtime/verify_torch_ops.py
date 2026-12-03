"""Physical gfx1151 ROCm operator qualification for the VL-1.8 runtime.

Every GPU op is synchronized and compared against a CPU FP32 reference. The
script refuses to pass unless torch is a HIP build and the device reports the
expected gfx architecture. Writes a JSON evidence file; exit 0 only on GO.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path


def _loaded_hip_dlls() -> list[dict]:
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    psapi = ctypes.WinDLL("psapi")
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.EnumProcessModules.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    psapi.GetModuleFileNameExW.argtypes = [wintypes.HANDLE, wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
    hproc = kernel32.GetCurrentProcess()
    arr = (wintypes.HMODULE * 4096)()
    needed = wintypes.DWORD()
    psapi.EnumProcessModules(hproc, arr, ctypes.sizeof(arr), ctypes.byref(needed))
    out = []
    buf = ctypes.create_unicode_buffer(1024)
    for i in range(needed.value // ctypes.sizeof(wintypes.HMODULE)):
        if not arr[i]:
            continue
        psapi.GetModuleFileNameExW(hproc, arr[i], buf, 1024)
        name = buf.value
        low = os.path.basename(name).lower()
        if any(k in low for k in ("amdhip", "hiprt", "rocblas", "hipblas", "miopen", "rocm", "amd_comgr", "hsa")):
            entry = {"path": name}
            try:
                entry["bytes"] = os.path.getsize(name)
            except OSError:
                pass
            out.append(entry)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--expected-arch", default="gfx1151")
    args = ap.parse_args()

    import torch
    import torch.nn.functional as F

    ev: dict = {
        "python": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "torch_version": torch.__version__,
        "torch_file": torch.__file__,
        "torch_version_hip": getattr(torch.version, "hip", None),
        "torch_version_cuda": torch.version.cuda,
        "cuda_is_available": torch.cuda.is_available(),
        "device_count": torch.cuda.device_count() if torch.cuda.is_available() else 0,
        "env_HSA_OVERRIDE_GFX_VERSION": os.environ.get("HSA_OVERRIDE_GFX_VERSION"),
        "ops": [],
    }
    fails: list[str] = []
    if ev["env_HSA_OVERRIDE_GFX_VERSION"]:
        fails.append("HSA_OVERRIDE_GFX_VERSION is set; refusing synthetic arch override")
    if not ev["torch_version_hip"]:
        fails.append("torch is not a HIP build (torch.version.hip is empty)")
    if ev["torch_version_cuda"]:
        fails.append("torch reports a CUDA (NVIDIA) build")
    if not ev["cuda_is_available"]:
        fails.append("torch.cuda.is_available() is False")

    if not fails:
        props = torch.cuda.get_device_properties(0)
        ev["device"] = {
            "name": props.name,
            "gcnArchName": getattr(props, "gcnArchName", None),
            "total_memory": props.total_memory,
            "multi_processor_count": props.multi_processor_count,
            "major": props.major,
            "minor": props.minor,
            "uuid": str(getattr(props, "uuid", "")),
        }
        arch = (ev["device"]["gcnArchName"] or "").split(":")[0]
        if arch != args.expected_arch:
            fails.append(f"device arch {arch!r} != expected {args.expected_arch!r}")
        free, total = torch.cuda.mem_get_info(0)
        ev["mem_get_info"] = {"free": free, "total": total}
        try:
            import torchvision

            ev["torchvision_version"] = torchvision.__version__
            ev["torchvision_file"] = torchvision.__file__
        except Exception as exc:  # recorded, failure gate below
            ev["torchvision_error"] = repr(exc)
            fails.append("torchvision import failed")

        dev = torch.device("cuda:0")
        torch.manual_seed(0)

        def run(name, fn, dtype, atol, rtol):
            rec = {"op": name, "dtype": str(dtype), "device": str(dev)}
            try:
                torch.cuda.synchronize()
                t0 = time.perf_counter()
                gpu_out, cpu_ref = fn(dtype)
                torch.cuda.synchronize()
                rec["seconds"] = round(time.perf_counter() - t0, 6)
                if isinstance(gpu_out, torch.Tensor):
                    rec["out_device"] = str(gpu_out.device)
                    g = gpu_out.detach().float().cpu()
                    c = cpu_ref.detach().float().cpu()
                    finite = bool(torch.isfinite(g).all())
                    err = float((g - c).abs().max()) if g.numel() else 0.0
                    ok = finite and gpu_out.device.type == "cuda" and torch.allclose(g, c, atol=atol, rtol=rtol)
                    rec.update(max_abs_err=err, finite=finite)
                else:
                    ok = bool(gpu_out == cpu_ref)
                    rec["value"] = [str(gpu_out), str(cpu_ref)]
                rec["pass"] = ok
            except Exception as exc:
                rec["pass"] = False
                rec["error"] = repr(exc)[:500]
            ev["ops"].append(rec)
            return rec["pass"]

        def matmul(dt):
            a, b = torch.randn(512, 384), torch.randn(384, 256)
            return (a.to(dev, dt) @ b.to(dev, dt)), a @ b

        def conv(dt):
            x, w = torch.randn(2, 16, 64, 64), torch.randn(32, 16, 3, 3)
            return F.conv2d(x.to(dev, dt), w.to(dev, dt), padding=1), F.conv2d(x, w, padding=1)

        def softmax(dt):
            x = torch.randn(8, 1024)
            return torch.softmax(x.to(dev, dt), -1), torch.softmax(x, -1)

        def layernorm(dt):
            x, w, b = torch.randn(4, 77, 768), torch.randn(768), torch.randn(768)
            return F.layer_norm(x.to(dev, dt), (768,), w.to(dev, dt), b.to(dev, dt)), F.layer_norm(x, (768,), w, b)

        def rmsnorm(dt):
            x, w = torch.randn(4, 77, 1024), torch.randn(1024)
            def f(t, ww):
                tf = t.float()
                return (tf * torch.rsqrt(tf.pow(2).mean(-1, keepdim=True) + 1e-6)).to(t.dtype) * ww
            return f(x.to(dev, dt), w.to(dev, dt)), f(x, w)

        def attention_manual(dt):
            q, k, v = (torch.randn(1, 8, 128, 64) for _ in range(3))
            def f(q, k, v):
                s = (q @ k.transpose(-1, -2)) / 8.0
                return torch.softmax(s.float(), -1).to(q.dtype) @ v
            return f(q.to(dev, dt), k.to(dev, dt), v.to(dev, dt)), f(q, k, v)

        def sdpa_backend(backend):
            from torch.nn.attention import sdpa_kernel

            def inner(dt):
                q, k, v = (torch.randn(1, 8, 128, 64) for _ in range(3))
                with sdpa_kernel(backend):
                    g = F.scaled_dot_product_attention(q.to(dev, dt), k.to(dev, dt), v.to(dev, dt), is_causal=True)
                return g, F.scaled_dot_product_attention(q, k, v, is_causal=True)
            return inner

        def gather_scatter(dt):
            x = torch.randn(64, 128)
            idx = torch.randint(0, 128, (64, 32))
            g = torch.gather(x.to(dev, dt), 1, idx.to(dev))
            s = torch.zeros(64, 128, device=dev, dtype=dt).scatter_add(1, idx.to(dev), g)
            c = torch.zeros(64, 128).scatter_add(1, idx, torch.gather(x, 1, idx))
            return s, c

        def interpolate(dt):
            x = torch.randn(1, 3, 57, 91)
            return F.interpolate(x.to(dev, dt), size=(224, 336), mode="bilinear", align_corners=False), F.interpolate(x, size=(224, 336), mode="bilinear", align_corners=False)

        def grid_sample(dt):
            x = torch.randn(1, 3, 64, 64)
            th = torch.tensor([[[0.9, 0.1, 0.0], [-0.1, 0.9, 0.05]]])
            grid = F.affine_grid(th, (1, 3, 48, 48), align_corners=False)
            return F.grid_sample(x.to(dev, dt), grid.to(dev, dt), align_corners=False), F.grid_sample(x, grid, align_corners=False)

        def dynamic_shapes(dt):
            outs_g, outs_c = [], []
            for h, w in [(17, 333), (512, 64), (91, 91), (1, 1024)]:
                a = torch.randn(h, w)
                outs_g.append((a.to(dev, dt) @ a.to(dev, dt).T).float().sum().reshape(1))
                outs_c.append((a @ a.T).sum().reshape(1))
            return torch.cat(outs_g), torch.cat(outs_c)

        def nms(dt):
            import torchvision.ops as tvo

            boxes = torch.rand(300, 4) * 500
            boxes[:, 2:] += boxes[:, :2]
            scores = torch.rand(300)
            g = tvo.nms(boxes.to(dev, dt), scores.to(dev, dt), 0.5)
            c = tvo.nms(boxes, scores, 0.5)
            return g.sort().values, c.sort().values

        def alloc(dt):
            n = 512 * 1024 * 1024 // torch.tensor([], dtype=dt).element_size()
            t = torch.ones(n, device=dev, dtype=dt)
            s = t.float().sum()
            del t
            return s, torch.tensor(float(n))

        fp = torch.float32
        for name, fn, dts in [
            ("matmul", matmul, [(fp, 1e-3, 1e-3), (torch.float16, 0.25, 2e-2), (torch.bfloat16, 1.0, 5e-2)]),
            ("conv2d", conv, [(fp, 1e-3, 1e-3), (torch.float16, 0.1, 2e-2), (torch.bfloat16, 0.5, 5e-2)]),
            ("softmax", softmax, [(fp, 1e-5, 1e-4), (torch.float16, 1e-3, 1e-2), (torch.bfloat16, 5e-3, 5e-2)]),
            ("layer_norm", layernorm, [(fp, 1e-4, 1e-4), (torch.float16, 5e-2, 2e-2), (torch.bfloat16, 0.2, 5e-2)]),
            ("rms_norm", rmsnorm, [(fp, 1e-4, 1e-4), (torch.float16, 5e-2, 2e-2), (torch.bfloat16, 0.2, 5e-2)]),
            ("attention_manual", attention_manual, [(fp, 1e-4, 1e-4), (torch.float16, 1e-2, 1e-2), (torch.bfloat16, 5e-2, 5e-2)]),
            ("gather_scatter_add", gather_scatter, [(fp, 1e-5, 1e-5)]),
            # fp32 bilinear differs from CPU by ~1.6e-5 (accumulation order), so 1e-4 abs.
            ("interpolate_bilinear", interpolate, [(fp, 1e-4, 1e-5), (torch.float16, 1e-2, 1e-2)]),
            ("grid_sample", grid_sample, [(fp, 1e-5, 1e-5)]),
            ("dynamic_shapes_matmul", dynamic_shapes, [(fp, 1e-1, 1e-4)]),
            ("torchvision_nms", nms, [(fp, 0, 0)]),
            ("alloc_512MiB", alloc, [(fp, 0, 0)]),
        ]:
            for dt, atol, rtol in dts:
                if not run(name, fn, dt, atol, rtol):
                    fails.append(f"{name}[{dt}]")

        from torch.nn.attention import SDPBackend

        sdpa = {}
        for be in (SDPBackend.MATH, SDPBackend.EFFICIENT_ATTENTION, SDPBackend.FLASH_ATTENTION):
            for dt, atol in ((fp, 1e-4), (torch.float16, 1e-2), (torch.bfloat16, 5e-2)):
                if be == SDPBackend.MATH or dt != fp:
                    ok = run(f"sdpa_{be.name}", sdpa_backend(be), dt, atol, 5e-2)
                    sdpa[f"{be.name}[{dt}]"] = ok
                    # Only MATH is required for correctness; others are capability data.
                    if be == SDPBackend.MATH and not ok:
                        fails.append(f"sdpa_MATH[{dt}]")
        ev["sdpa_backends"] = sdpa
        ev["loaded_hip_modules"] = _loaded_hip_dlls()
        if not ev["loaded_hip_modules"]:
            fails.append("no HIP/ROCm runtime DLL loaded in process")
        ev["max_memory_allocated"] = torch.cuda.max_memory_allocated(0)

    ev["failures"] = fails
    ev["verdict"] = "GFX1151_PHYSICAL_ROCM_GO" if not fails else "GFX1151_PHYSICAL_ROCM_NO_GO"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(ev, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    print(json.dumps({"verdict": ev["verdict"], "failures": fails, "device": ev.get("device"), "sdpa": ev.get("sdpa_backends")}, indent=1))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
