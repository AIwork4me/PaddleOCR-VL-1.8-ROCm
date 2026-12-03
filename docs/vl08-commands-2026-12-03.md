# VL08-rep10 实际执行命令与关键输出（2026-12-03）

工作目录：C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows
分支：mission/paddleocr-vl18-windows-gfx1151（HEAD 8f7284c）

## 0. 预注册选页（推理前）

    .venv\Scripts\python.exe -X utf8 tmp\audit-rep10\select_rep10.py
    # -> 10 pages, GT subset eval-infra/01-omnidocbench/data/OmniDocBench_vl18_smoke_rep10.json
    #    sha256 641b8e5a176727c9fa154ed9d67887d3931d0b9785570357d45564193e21b68b
    #    selection outputs/vl18/VL08-rep10/selection/{pages.txt,selection.json,rationale.md,sha256sums.txt}

## 1. 单次推理（后台 pwsh 作业，GPU 串行；官方默认配置）

    .\.venv-vl18-rocm\Scripts\python.exe adapters\paddleocr-vl-1.8\run_adapter.py ^
        --img-dir eval-infra\01-omnidocbench\data\images ^
        --page-list outputs\vl18\VL08-rep10\selection\pages.txt ^
        --out-dir predictions\vl18_rocm_smoke_rep10 ^
        --models-root C:/Users/AMD/Desktop/paddleocr/vl18-models ^
        --vlm-batch -1 --mode GPU_HYBRID --page-timeout 900
    # 09:56:27 start -> 10:11:24 end (invocation wall 895.0 s), init 6.97 s
    # mode=GPU_HYBRID, fingerprint c0b1120cace149df86134b643265f4dff66ede89020cc949e28756771b0e4550
    # 10/10 PASS; page seconds: 99.222, 47.59, 113.6, 110.8, 19.973, 188.111, 26.4, 100.4, 44.6, 143.4
    # log: outputs/vl18/VL08-rep10/inference/rep10-run.log

## 2. 预测派生子集 + 交叉校验 + 门禁

    .venv\Scripts\python.exe scripts\build_prediction_subset.py ^
        --full-manifest eval-infra\01-omnidocbench\data\OmniDocBench.json ^
        --pred-dir predictions\vl18_rocm_smoke_rep10 ^
        --output tmp\audit-rep10\OmniDocBench_vl18_smoke_rep10_from_predictions.json
    .venv\Scripts\python.exe -X utf8 tmp\audit-rep10\compare_subsets.py
    # -> same_stem_set=true
    .venv\Scripts\python.exe scripts\validate_predictions.py ^
        --manifest eval-infra\01-omnidocbench\data\OmniDocBench_vl18_smoke_rep10.json ^
        --pred-dir predictions\vl18_rocm_smoke_rep10 --min-coverage 1.0
    # -> PREDICTION VERIFY OK (10/10, 100.00%, error-log 0)
    .venv\Scripts\python.exe scripts\hash_prediction_tree.py ^
        --manifest eval-infra\01-omnidocbench\data\OmniDocBench_vl18_smoke_rep10.json ^
        --pred-dir predictions\vl18_rocm_smoke_rep10 ^
        --out outputs\vl18\VL08-rep10\predictions\prediction-tree.json
    # -> tree_sha256=0116177d0bd8af48...
    .venv\Scripts\python.exe scripts\verify_prediction_set.py ^
        --manifest eval-infra\01-omnidocbench\data\OmniDocBench_vl18_smoke_rep10.json ^
        --pred-dir predictions\vl18_rocm_smoke_rep10 ^
        --expected-pages 10 --min-coverage 1.0 --max-failed-pages 0 --require-selected ^
        --prediction-tree-json outputs\vl18\VL08-rep10\predictions\prediction-tree.json ^
        --summary-out outputs\vl18\VL08-rep10\predictions\prediction-summary.json
    # -> PREDICTION SET VERIFY OK (valid=10/10, selected_pages=10, coverage=1.0)

## 3. Windows 原生 CDM 环境（会话内 PATH）

    $env:PATH = "C:\Users\AMD\texlive\2026\bin\windows;C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick;" + $env:PATH
    powershell -ExecutionPolicy Bypass -File eval-infra\02-cdm-environment\verify-windows.ps1
    # -> VERIFY OK: Windows native CDM environment functional. exit 0, identical formula F1=1.0

## 4. 四项评分 + verify -RequireCdm（同一 PATH 会话）

    powershell -ExecutionPolicy Bypass -File eval-infra\03-scoring\score.ps1 -Config v16-cdm-vl18-smoke-10.yaml
    # -> exit 0, 222.8 s, save_name vl18_rocm_smoke_rep10_quick_match
    # raw: text_block.Edit_dist=0.00701166, reading_order.Edit_dist=0.14970760,
    #      table.TEDS=0.96978648 (96.98), display_formula.CDM=0.99770370 (99.77)
    powershell -ExecutionPolicy Bypass -File eval-infra\03-scoring\verify.ps1 -WindowsOnly -RequireCdm -SaveName vl18_rocm_smoke_rep10_quick_match
    # -> VERIFY OK (exit 0)

## 5. 证据汇总

    .venv\Scripts\python.exe -X utf8 tmp\audit-rep10\make_evidence.py
    # -> inference/inference-summary.json, scoring/metrics-summary.json, predictions/predictions-evidence.json

注：
- 所有 Python 评分/门禁调用均在 PYTHONUTF8=1 下执行（score.ps1 内部自带；其余命令外层设置）。
- 推理后台作业由 DSH pwsh run_in_background 驱动（job id pwsh-2a5f78eb079b485c），日志同时 Tee 到 outputs/vl18/VL08-rep10/inference/rep10-run.log。
- 后台作业最终 exit code 1 是 PowerShell 将 native stderr 提升为 error record 的包装假象；适配器已打印成功 JSON（ok=10）且 _errors.log 不存在。
