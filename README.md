# PaddleOCR-VL-1.8-ROCm

Windows + AMD Radeon 8060S (gfx1151) enablement and **official-benchmark reproduction**
for PaddleOCR-VL-1.8 (PP-DocLayoutV4 + PaddleOCR-VL-1.8-0.9B): OmniDocBench v1.6 and
MDPBench evaluation with evidence.

> **PUBLIC RELEASE (2026-12-06).** The model owner has authorized public release of
> this repository. PaddleOCR-VL-1.8 model weights/source are **not** redistributed
> here; they remain available only from the model owner. Benchmark numbers in this
> repository are local reproduction results measured with the official evaluators
> against the official reference scores documented in §2.

---

## 1. 测试平台（软硬件）

| 项目 | 配置 |
|---|---|
| CPU | AMD Ryzen AI MAX+ PRO 395 |
| GPU | **AMD Radeon 8060S (gfx1151)**，20 CU，128 GiB UMA（HIP 可见 96,062,799,872 B） |
| 操作系统 | Windows 11 Pro 26200.9974 |
| 显卡驱动 | AMD 32.0.22018.5 |
| 加速后端 | **ROCm 7.2 / HIP 7.2.53211**（torch 2.9.1+rocm7.2.1） |
| 运行模式 | **GPU_HYBRID**：PaddleOCR-VL-1.8-0.9B 在 GPU（bf16 + SDPA MATH，batch=1）；PP-DocLayoutV4 在 Paddle CPU |
| Python | 3.12.10（隔离 venv `.venv-vl18-rocm`） |
| transformers | 5.21.1 |
| PaddlePaddle | 3.3.1（CPU；Windows 无 ROCm wheel） |
| PaddleX | 3.8.0+gd45362897（develop_zjy，含 2 个本仓库补丁） |
| PaddleOCR | 3.8.0+g6d014128f（feat/paddleocr-vl-1.8） |
| 模型 | PaddleOCR-VL-1.8-0.9B + PP-DocLayoutV4 + doc-postprocess（SHA-256 锁定，离线加载） |
| 推理设置 | 官方 pipeline 默认（`max_new_tokens=0` → 8192/crop，贪心解码）；MDPBench 中 174 页使用下方文档化的修复解码变体 |
| CDM 工具链 | Windows 原生 TeX Live 2026 + ImageMagick 7 + Ghostscript（无 WSL） |

精确版本见 [`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md)、[`locks/`](locks/)、[`patches/paddlex/`](patches/paddlex/)。

---

## 2. 官方成绩 vs 本机复现（结论先行）

> 官方成绩为 PaddleOCR-VL-1.8 官方对比评测公布值（由项目方提供），作为本仓库在
> AMD ROCm 平台开展**精度复现与验证的基准目标**。本机成绩由同一 Benchmark 官方
> evaluator 在本机实测（OmniDocBench v1.6 全量 1,651 页；MDPBench 公开集 2,720 页）。

### 2.1 OmniDocBench v1.6（全量 1,651 页）

| 指标 | 官方成绩 | 本机（AMD ROCm） | 差值（本机−官方） |
|---|---:|---:|---:|
| **综合总分** | **97.44** | **97.10** | **−0.34** |
| 文本编辑距离 ↓ | 0.0258 | **0.029693** | +0.0039 |
| 公式 CDM ↑ | 98.35 | **98.3123** | −0.038 |
| 表格 TEDS ↑ | 96.56 | **95.9490** | −0.61 |
| 表格结构 TEDS-S ↑ | 98.31 | **97.8615** | −0.45 |
| 阅读顺序编辑距离 ↓ | 0.1131 | **0.116099** | +0.0030 |

- 官方总分 97.44 = 文本（1−编辑距离）、公式 CDM、表格 TEDS 三项平均；本机按同一口径
  计算为 **97.10**。
- 本机 1,651/1,651 页全部完成；严格预测门禁 PASS（1,650/1,651 有效，1 个已知空输出页，
  覆盖率 0.9994）。
- 报告：[`docs/VL09_FULL1651_BENCHMARK_2026-12-04.md`](docs/VL09_FULL1651_BENCHMARK_2026-12-04.md)；
  证据：[`evidence/vl09-full1651/`](evidence/vl09-full1651/)。

### 2.2 MDPBench（公开集 2,720 页，100% 覆盖）

| 指标 | 官方成绩 | 本机（AMD ROCm） | 差值（本机−官方） |
|---|---:|---:|---:|
| **综合总分** | **91.02** | **90.2** | **−0.82** |
| 数字文档 | 93.51 | **93.2** | −0.31 |
| 拍摄文档 | 90.08 | **89.3** | −0.78 |
| 文本识别 | 92.99 | **92.36** | −0.63 |
| 公式识别 | 87.20 | 组件：Edit 81.93 / CDM 90.60 | —（官方口径未含分项，仅参考） |
| 表格识别（TEDS） | 78.70 | **69.51** | −9.19 |
| 阅读顺序 | 89.55 | **88.79** | −0.76 |
| 拉丁文字 | 90.93 | **90.2** | −0.73 |
| 非拉丁文字 | 91.80 | **90.1** | −1.70 |

- 本机 2,720/2,720 页全部完成（官方 MDPBench `full` evaluator + Windows 原生 CDM，
  1,004.6 s）。
- **口径说明（重要）**：2,546 页使用官方默认解码；此前缺失的 174 页（不可读拍摄页，
  默认解码会陷入英文幻觉循环，单页可达 27 分钟/7.3 万字符）使用文档化的修复解码
  （`max_new_tokens=512, repetition_penalty=1.2, use_cache=True`）补跑，174/174 PASS。
  **这是 100% 覆盖的官方评测，但不是纯官方默认解码的全量分数。**
- 供参考：2,546 页纯默认子集总分 **91.3**（非全量口径，不可直接对比）。
- 根因与修复：[`docs/MDPBENCH_HALLUCINATION_ROOT_CAUSE_2026-12-06.md`](docs/MDPBENCH_HALLUCINATION_ROOT_CAUSE_2026-12-06.md)、
  [`docs/MDPBENCH_FIXED_RERUN_2026-12-06.md`](docs/MDPBENCH_FIXED_RERUN_2026-12-06.md)；
  报告：[`docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`](docs/VL09_MDPBENCH_FULL2720_2026-12-06.md)；
  证据：[`evidence/mdpbench-full2720-fixed174/`](evidence/mdpbench-full2720-fixed174/)。

### 2.3 复现结论

| 结论 | 数值 |
|---|---:|
| OmniDocBench v1.6 达到官方水平 | **97.10 / 97.44 = 99.65%** |
| MDPBench 达到官方水平（100% 覆盖，含文档化解码变体） | **90.2 / 91.02 = 99.10%** |
| 两项 Benchmark 总页数完成率 | **1,651/1,651（100%）、2,720/2,720（100%）** |
| GPU 后端证据 | `GPU_HYBRID` 验证通过（608 个参数张量位于 gfx1151，bf16） |

差距主要来源：MDPBench 表格 TEDS（拍摄类密集表格，−9.19）与非拉丁文字（−1.70）；
OmniDocBench 表格 TEDS（−0.61）与文本编辑距离（+0.0039）。整体在官方基线的
**99% 以上**，且全部评测链路（数据、官方 evaluator、CDM）在本机可复现。

**全部测试结论汇总：[`docs/TEST_RESULTS_2026-12-06.md`](docs/TEST_RESULTS_2026-12-06.md)。**

---

## 3. 目标与当前状态

| Area | Status | Evidence |
|---|---|---|
| Windows native ROCm runtime (torch 2.9.1+rocm7.2.1, gfx1151) | **GO** | `scripts/verify-rocm.ps1`, `evidence/vl01/torch-ops.json` |
| Official PaddleOCR-VL-1.8 pipeline | **GO (GPU_HYBRID)** | `evidence/vl05/backend_proof.vl05-hybrid-demo.json` |
| VLM on GPU | **GO** (608 params `cuda:0` bf16) | same + `evidence/vl04/` |
| Layout model on GPU | not available (Paddle CPU only on Windows) | GPU_HYBRID declared and enforced |
| Adapter verify + one-page probe | **VERIFY OK**（单页 14.0 s） | `evidence/verify-probe/` |
| OmniDocBench v1.6 full 1,651 pages | **PASS — 97.10 vs 官方 97.44** | `docs/VL09_FULL1651_BENCHMARK_2026-12-04.md` |
| OmniDocBench stratified 130 pages | **PASS** - text 0.0432 / RO 0.1658 / TEDS 97.06 / CDM 98.71 | `evidence/vl08-strat130/` |
| MDPBench public 2,720 pages | **PASS — 90.2 vs 官方 91.02（100% 覆盖，混合解码口径）** | `docs/VL09_MDPBENCH_FULL2720_2026-12-06.md` |

详细阶段状态（VL00–VL12）见 [`docs/ROADMAP.md`](docs/ROADMAP.md)。

---

## 4. 快速开始

```powershell
# 1) Runtime environment (needs uv + TheRock ROCm 7.2.1 wheelhouse + source checkouts)
powershell -ExecutionPolicy Bypass -File scripts\setup-rocm.ps1 `
  -Wheelhouse C:\path\to\wheelhouse-rocm-7.2.1 -Vl18SrcRoot C:\path\to\vl18-src
powershell -ExecutionPolicy Bypass -File scripts\verify-rocm.ps1

# 2) Models (fetch + verify the archives in locks/MODEL_LOCK.json)
powershell -ExecutionPolicy Bypass -File adapters\paddleocr-vl-1.8\setup.ps1 `
  -ModelsRoot C:\path\to\vl18-models

# 3) Adapter verify (optional one-page GPU_HYBRID probe)
powershell -ExecutionPolicy Bypass -File adapters\paddleocr-vl-1.8\verify.ps1 `
  -ModelsRoot C:\path\to\vl18-models -RunProbe -SampleImage <page image>

# 4) OmniDocBench / MDPBench evaluation — see docs/TEST_RESULTS_2026-12-06.md
```

## 5. 仓库结构

```
adapters/paddleocr-vl-1.8/   Official-pipeline adapter (drop-in for omnidocbench-amd-windows)
  configs/                   GPU_HYBRID PaddleX pipeline YAML
  01-models/                 locked model archive fetcher (SHA-256 verified)
  02-runtime/                torch-op verification, VLM probe, CPU reference runner
patches/paddlex/             Minimal PaddleX source patches (device pin + left padding)
configs/omnidocbench/        Scoring configs (smoke + full 1,651)
benchmarks/omnidocbench/     End-to-end instructions (adapter + scorer + gates)
benchmarks/mdpbench/         MDPBench assets, protocol, run records
scripts/                     setup-rocm, verify-rocm, watchdog runner, OmniDocBench/MDPBench finalizers
locks/                       MODEL_LOCK, SOURCE_LOCK, frozen requirements
evidence/                    Curated raw evidence (backend, OmniDocBench, MDPBench, root cause)
docs/                        Environment, benchmark reports, test results, roadmap, audits
```

## 6. 已知限制

- PP-DocLayoutV4 在 Windows 上只能跑 Paddle CPU → 官方 pipeline 模式为 `GPU_HYBRID`；
  `GPU_FULL_CORE` 需等待 Windows Paddle ROCm（或经验证的 Transformers/ONNX layout 路径）。
- 当前 Windows ROCm 构建无 SDPA FLASH/EFFICIENT kernel，使用 MATH 后端。
- PaddleX 强制 VLM local batch=1；批处理无收益（实测更慢）。
- MDPBench 全量结果含 174 页（6.4%）文档化修复解码，不是纯官方默认全量分数；
  纯默认复跑这 174 页预计需 40–70 h。
- WSL 未安装；CDM 在 Windows 原生运行。
- 官方成绩对比使用官方成绩（项目方提供）与本机官方 evaluator 实测，二者评测器同源。

## 7. License / third-party notices

Our code is Apache-2.0 (see `LICENSE`). PaddleX/PaddleOCR are Apache-2.0;
OmniDocBench is Apache-2.0; MDPBench code is MIT and data is Apache-2.0.
Model weights are not included. See `NOTICE`.

## 8. Related repositories

- Evaluation harness: https://github.com/AIwork4me/omnidocbench-amd-windows
- OmniDocBench upstream: https://github.com/opendatalab/OmniDocBench
- MDPBench: https://github.com/Yuliang-Liu/MultimodalOCR