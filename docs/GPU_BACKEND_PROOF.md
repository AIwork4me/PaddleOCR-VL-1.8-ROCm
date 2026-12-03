# GPU backend proof

The adapter refuses to run pages until it has proven where each core model
actually lives (`adapters/paddleocr-vl-1.8/backend_proof.py`, called before
page 1 and every `--proof-every` pages). Declared mode must equal observed mode
or the run aborts.

## Observed placement (evidence/vl05/backend_proof.vl05-hybrid-demo.json)

```json
{
  "layout": {
    "class": "paddlex.inference.models.layout_analysis.predictor.LayoutAnalysisRunnerPredictor",
    "model_name": "PP-DocLayoutV4",
    "device": "cpu",
    "runner_class": "PaddleStaticRunner"
  },
  "vlm": {
    "class": "paddlex.inference.models.doc_vlm.predictor.DocVLMTransformersPredictor",
    "model_name": "PaddleOCR-VL-1.8-0.9B",
    "device": "gpu:0",
    "engine_config": { "dtype": "bfloat16", "device_type": "gpu", "device_id": 0, "attn_implementation": "sdpa" },
    "infer_class": "transformers.models.paddleocr_vl.modeling_paddleocr_vl.PaddleOCRVLForConditionalGeneration",
    "param_device_dtype_counts": { "cuda:0|torch.bfloat16": 608 },
    "torch_hip": "7.2.53211-158bd99533",
    "gpu_name": "AMD Radeon(TM) 8060S Graphics",
    "gpu_arch": "gfx1151"
  },
  "doc_postprocess_device": "cpu",
  "observed_mode": "GPU_HYBRID"
}
```

Interpretation:

- All 608 VLM parameters are on `cuda:0` in bfloat16; generation outputs and
  pixel tensors are also on `cuda:0` (see `evidence/vl04/*.json`).
- `torch.version.hip` is set and `torch.version.cuda` is null, so the CUDA API
  is the HIP backend - not an NVIDIA GPU.
- Layout uses the official Paddle static predictor on CPU. This is a hardware
  constraint, not a silent fallback: the declared mode is `GPU_HYBRID` and the
  proof would fail closed for `GPU_FULL_CORE`.
- `PADDLE_PDX_MODEL_SOURCE=local`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`
  are set by `pipeline_factory.py`; model directories are locked and verified
  before loading.

## Reproduce

```powershell
.\.venv-vl18-rocm\Scripts\python.exe adapters\paddleocr-vl-1.8\pipeline_probe.py `
  --template PaddleOCR-VL-1.8.gpu_hybrid.yaml `
  --models-root C:/path/to/vl18-models `
  --inputs <sample.png> --out tmp/probe --mode GPU_HYBRID
```

Expected: `observed_mode = GPU_HYBRID`, `init_s` about 12 s, md output non-empty.

## Additional machine-level evidence (collected 2026-12-03)

- DXGI adapter LUID 0x154E4; DedicatedVideoMemory 34,172,461,056 B;
  SharedSystemMemory 82,270,751,948 B (typical UMA split).
- ROCm DLL file paths/versions recorded in the runtime audit report
  (`docs/audits/runtime-2026-12-03.md`).
- HSA_OVERRIDE_GFX_VERSION / HIP_VISIBLE_DEVICES / ROCR_VISIBLE_DEVICES are
  empty at Process/User/Machine scope, so gfx1151 is genuine.