# adapters/paddleocr-vl-1.8 -- PaddleOCR-VL-1.8 official pipeline adapter

Drop-in adapter for [omnidocbench-amd-windows](https://github.com/AIwork4me/omnidocbench-amd-windows).
It runs the **official PaddleOCR-VL-1.8 pipeline** (`PaddleOCRVL`, PaddleX `paddleocr-vl`
pipeline) fully offline against locally verified model directories and writes one
UTF-8 Markdown file per page plus a schema-v2 `_run_stats.json`.

## Execution modes

| mode | layout model | VLM | command |
|---|---|---|---|
| `GPU_HYBRID` (default, tested) | PP-DocLayoutV4 on Paddle CPU | PaddleOCR-VL-1.8-0.9B on ROCm gfx1151 (torch bf16 + sdpa) | `--mode GPU_HYBRID` |
| `CPU_REFERENCE` | CPU | CPU | `--mode CPU_REFERENCE --device cpu` |
| `GPU_FULL_CORE` | not yet available on Windows (no Paddle ROCm build) | GPU | reserved |

The mode is proven from the live models before page 1 (`backend_proof.py`) and
re-checked every `--proof-every` pages; a mismatch fails closed.

## Install into the evaluation repository

```powershell
Copy-Item -Recurse .\adapters\paddleocr-vl-1.8 <omnidocbench-repo>\adapters\
cd <omnidocbench-repo>
powershell -ExecutionPolicy Bypass -File adapters\paddleocr-vl-1.8\setup.ps1 -ModelsRoot C:\path\to\vl18-models
powershell -ExecutionPolicy Bypass -File adapters\paddleocr-vl-1.8\verify.ps1
```

## Run

```powershell
.\.venv-vl18-rocm\Scripts\python.exe adapters\paddleocr-vl-1.8\run_adapter.py `
  --img-dir eval-infra\01-omnidocbench\data\images `
  --page-list <fixed-page-list.txt> `
  --out-dir predictions\vl18_rocm_smoke_rep10 `
  --models-root C:/path/to/vl18-models `
  --mode GPU_HYBRID --vlm-batch -1
```

- `--page-list` fixes the page set before inference (one image file name per line).
- `--resume` is safe only when the run fingerprint matches; predictions whose
  `md_sha256` changed are reprocessed.
- Per-page evidence (`status`, hashes, timings, layout labels, warp params) is
  written to `<out-dir>__evidence/`, outside the scorer's input tree.
- `--page-timeout` currently records `TIMEOUT` after the fact; it does not
  interrupt a running generation. A hard timeout wrapper is still TODO.

## Output contract

- `out_dir/<image-stem>.md` -- one UTF-8 Markdown per page (official
  `_to_markdown(pretty=False)` export with centered image divs normalized).
- `out_dir/_run_stats.json` -- schema v2: `selected_pages`, per-page status,
  `failed_pages`, invocations, run fingerprint.
- `<out_dir>__evidence/` -- `backend_proof.json`, `image_manifest.json`,
  `_ledger.json`, `pages/<stem>.json`, `_errors.log`.

Per-page statuses: `PASS`, `EMPTY_UNVALIDATED`, `TIMEOUT`, `FAILED`.
Empty model output is never silently accepted: only the GT-aware scorer may
accept it for genuinely empty-GT pages.

## Environment

- Python 3.12 venv `.venv-vl18-rocm` (see `scripts/setup-rocm.ps1`).
- `VL18_MODELS_ROOT` (or `--models-root`) points at the directory containing
  `PaddleOCR-VL-1.8_infer/`, `PP-DocLayoutV4_infer/`,
  `PaddleOCR-VL-1.8-doc-postprocess-models/`.
- Source: PaddleX `develop_zjy` @ d4536289 + two local patches; PaddleOCR
  `feat/paddleocr-vl-1.8` @ 6d014128fa. See `locks/SOURCE_LOCK.json`.

## Reference and qualification helpers

- `configs/PaddleOCR-VL-1.8.cpu_reference.yaml` runs the same official pipeline
  with both models on CPU (Transformers engine, float32) for GPU-vs-CPU parity
  checks: `run_adapter.py --template PaddleOCR-VL-1.8.cpu_reference.yaml --mode CPU_REFERENCE`.
- `scripts/run-six-task-probe.ps1` (repository root) runs the six region tasks
  (OCR / table / formula / chart / spotting / seal) through `vlm_probe.py` and
  records per-task text, tokens, latency and device placement (VL04 evidence).

## Status / limitations

- 10-page PPT smoke: 10/10 PASS, reproducible byte-for-byte; scored text
  Edit-distance 0.000554 / reading-order 0.0 but no table/formula samples.
- Representative 10-page and full 1651-page four-metric evaluation: in progress.
- Batch size is forced to 1 by PaddleX for the local PaddleOCR-VL model;
  `PADDLEOCR_VL_MAX_NEW_TOKENS` defaults to 8192 per crop (long-tail latency risk).
-- `--max-new-tokens N` caps tokens per crop; `--repetition-penalty P` and
  `--use-cache` pass HF generation knobs through the pipeline (PaddleX exposes
  `repetition_penalty`/`vlm_extra_args`). Any of these change the run
  fingerprint, so use a fresh `--out-dir` rather than mixing with official-default
  predictions.
- No hard per-page preemption yet; use scripts/run-adapter-with-watchdog.ps1
  from the parent repository for a stall watchdog + attempt merge.