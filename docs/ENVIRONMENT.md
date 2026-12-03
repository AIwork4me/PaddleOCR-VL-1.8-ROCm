# Environment (verified 2026-12-03)

## Hardware

| Item | Value |
|---|---|
| Machine | HP ZBook Ultra G1a 14 inch Mobile Workstation |
| CPU | AMD Ryzen AI MAX+ PRO 395 (16 cores / 32 threads) |
| GPU | AMD Radeon(TM) 8060S Graphics, **gfx1151**, 20 CU |
| Memory | 128 GiB LPDDR5-8000 (UMA); HIP sees 96,062,799,872 B total |
| DXGI LUID | 0x154E4 (adapter 0) |
| OS | Windows 11 Pro 25H2, 10.0.26200.9974, x64 |
| GPU driver | 32.0.22018.5 |

## Runtime (`.venv-vl18-rocm`)

| Component | Version | Notes |
|---|---|---|
| Python | 3.12.10 | isolated uv venv, no pip module |
| torch | **2.9.1+rocm7.2.1** | TheRock ROCm 7.2.1 Windows wheel |
| torch.version.hip | 7.2.53211-158bd99533 | torch.version.cuda = null |
| torchvision | 0.24.1+rocm7.2.1 | matches torch ABI |
| rocm-sdk | 7.2.1 | core + custom libraries wheels |
| paddlepaddle | 3.3.1 | CPU-only build; used by PP-DocLayoutV4 on CPU |
| paddlex | 3.8.0+gd45362897 | editable -> PaddleX `develop_zjy` @ d4536289 (+2 local patches) |
| paddleocr | 3.8.0+g6d014128f | editable -> PaddleOCR `feat/paddleocr-vl-1.8` @ 6d014128fa |
| transformers | 5.21.1 | official VL-1.8 transformers engine |

Full frozen package sets: `locks/requirements-vl18-rocm.lock.txt`,
`locks/requirements-vl18-cpu.lock.txt`,
`locks/requirements-omnidocbench-eval.lock.txt`.

## Verification commands

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup-rocm.ps1 `
  -Wheelhouse C:\path\to\wheelhouse-rocm-7.2.1 -Vl18SrcRoot C:\path\to\vl18-src
powershell -ExecutionPolicy Bypass -File scripts\verify-rocm.ps1
powershell -ExecutionPolicy Bypass -File scripts\collect-hardware-evidence.ps1
```

`verify-rocm.ps1` runs `scripts/check_runtime.py`, which asserts: torch is a
ROCm build (`torch.version.hip` set, `torch.version.cuda` null),
`torch.cuda.is_available()`, device name/arch contains gfx1151, a real bf16
matmul on `cuda:0` matches the CPU reference, HSA_OVERRIDE_GFX_VERSION is empty,
and paddle/paddlex/paddleocr/transformers import from the expected locations.

## Operator verdict (evidence: evidence/vl01/torch-ops.json)

`verify_torch_ops.py` -> 32 recorded ops, 28 required ops, **0 failures**,
verdict `GFX1151_PHYSICAL_ROCM_GO`; 8 ROCm DLLs loaded in-process
(`amdhip64_7.dll`, `hiprtc0702.dll`, `hipblas.dll`, `rocblas.dll`, `MIOpen.dll`,
`amd_comgr0702.dll`, `libhipblaslt.dll`, `rocm-openblas.dll`).

Historical note: an early 2026-12-02 run reported `NO_GO` with three failures.
Re-investigation (2026-12-03) showed all three were artifacts, not operator
defects:
1. `interpolate_bilinear[float32]` error 1.63e-5 exceeded a too-tight 1e-5
   tolerance (now 1e-4, justified by accumulation-order differences);
2. `torchvision_nms[float32]` numerically matched CPU exactly but the output
   tensor was on CPU in that run; 20+10 repeat runs are all `cuda:0` and
   bit-identical to CPU decisions;
3. `no HIP/ROCm runtime DLL loaded` was a psapi-enumeration false negative —
   the same process had 28 numerically-correct GPU ops and a 544 MiB GPU
   allocation.

## Verified gates (2026-12-03)

```
powershell -ExecutionPolicy Bypass -File scripts\verify-rocm.ps1 -VenvPath <venv>
  -> VERIFY OK: GFX1151_PHYSICAL_ROCM runtime is available.
     (torch ROCm + gfx1151 + bf16 GPU op + uv pip check + HSA empty at 3 scopes)

powershell -ExecutionPolicy Bypass -File eval-infra\02-cdm-environment\verify-windows.ps1
  -> VERIFY OK: Windows native CDM environment functional.
     (kpsewhich/magick on PATH, TeX Live bundled Ghostscript found, identical-formula CDM F1=1.0)
```

Evidence: `evidence/vl01/verify-rocm-2026-12-03.json`,
`evidence/cdm/verify-windows-2026-12-03.log`.

The CDM tool directories were added to the **User PATH** with
`scripts/enable-cdm-path.ps1` (reversible; new processes inherit it, so a
long-lived parent shell may need the script's `-SessionOnly` mode).

## Known limitations

- SDPA: only the MATH backend is available on this Windows ROCm build;
  FLASH/EFFICIENT attention kernels are not (PyTorch warnings confirm).
- PP-DocLayoutV4 runs on Paddle CPU (no Paddle ROCm build for Windows), so the
  official pipeline mode is `GPU_HYBRID`, not `GPU_FULL_CORE`.
- PaddleX forces VLM local batch size to 1 (`PADDLEOCR_VL_LOCAL_BATCH_SIZE`).