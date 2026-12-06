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
> 注意：MDPBench 官方 target 只能与本机**纯默认 2,546 页**按同口径比较（整体/文本/
> 表格/RO 四项均在 ±0.3 内）；全量 2,720 页是 100% 覆盖 + 174 页文档化修复解码的
> 另一种总体，表格差异见 §2.2 与根因报告。

### 2.1 OmniDocBench v1.6（全量 1,651 页）

| 指标 | 官方成绩 | 本机（AMD ROCm，官方 notebook 页级口径） | 差值（本机−官方） |
|---|---:|---:|---:|
| **综合总分** | **97.44** | **97.38** | **−0.06** |
| 文本编辑距离 ↓ | 0.0258 | **0.029693** | +0.0039 |
| 公式 CDM ↑ | 98.35 | **98.5965** | +0.25 |
| 表格 TEDS ↑ | 96.56 | **96.5023** | −0.06 |
| 表格结构 TEDS-S ↑ | 98.31 | **98.2155** | −0.09 |
| 阅读顺序编辑距离 ↓ | 0.1131 | **0.116099** | +0.0030 |

- 官方总分 97.44 = 文本（1−编辑距离）、公式 CDM、表格 TEDS 三项平均；本机按
  OmniDocBench 官方 notebook 的**页级平均**口径计算为 **97.38**。
- **口径修正（2026-12-06）**：旧报告引用的 95.9490 / 97.10 是逐表 pooled
  （`metric_result.*.all.*`）；官方 notebook 使用页级平均。本表已改为页级；
  pooled 值保留作诊断。详见
  [`docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`](docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md)。
- 本机 1,651/1,651 页全部完成；严格预测门禁 PASS（1,650/1,651 有效，1 个已知空输出页，
  覆盖率 0.9994）。
- 报告：[`docs/VL09_FULL1651_BENCHMARK_2026-12-04.md`](docs/VL09_FULL1651_BENCHMARK_2026-12-04.md)；
  证据：[`evidence/vl09-full1651/`](evidence/vl09-full1651/)。

### 2.2 MDPBench（公开集 2,720 页，100% 覆盖）

| 指标 | 官方成绩 | 本机（纯默认 2,546，同口径） | 本机（全量 2,720，混合解码） |
|---|---:|---:|---:|
| **综合总分** | **91.02** | **91.29**（+0.27） | 90.19（−0.83） |
| 文本识别 | 92.99 | **93.26**（+0.27） | 92.36（−0.64） |
| 公式识别 | 87.20 | 组件：官方页级 CDM 89.94 / pooled 90.60 | 官方页级 89.97 / pooled 90.60（官方分项口径未公布） |
| 表格识别（TEDS，官方页级口径） | 78.70 | **78.89（+0.19）** | 75.97（−2.73） |
| 表格识别（TEDS，pooled，仅诊断） | — | 72.76 | 69.51 |
| 阅读顺序 | 89.55 | **89.78**（+0.23） | 88.79（−0.76） |

- 本机 2,720/2,720 页全部完成（官方 MDPBench `full` evaluator + Windows 原生 CDM，
  1,004.6 s）。
- **表格口径修正（2026-12-06，重要）**：旧报告把
  `metric_result.table.all.TEDS.all`（逐表 pooled）当成官方表格分数，得到 69.51 /
  −9.19。MDPBench 官方 task score 是**页级平均**（`calculate_scores.py` 的
  `s_table.mean()`，leaderboard metric 也明确写 page-level mean）。改成页级后：
  全量 2,720 为 **75.97**；纯默认 2,546 为 **78.89 vs 官方 78.70（+0.19）**。
  9.19 的分解为 +6.46（pooled→页级）+ 2.92（全量含 174 页修复解码）− 0.19（复现噪声）。
  根因报告：[`docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`](docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md)；
  验证：[`evidence/mdpbench-full2720-fixed174/metric_convention_verification.md`](evidence/mdpbench-full2720-fixed174/metric_convention_verification.md)。
- **解码口径说明**：2,546 页使用官方默认解码；此前缺失的 174 页（不可读拍摄页，
  默认解码会陷入英文幻觉循环，单页可达 27 分钟/7.3 万字符）使用文档化的修复解码
  （`max_new_tokens=512, repetition_penalty=1.2, use_cache=True`）补跑，174/174 PASS。
  **全量 2,720 是 100% 覆盖的官方评测，但不是纯官方默认解码的全量分数；官方 target
  与本机纯默认 2,546 页同口径。**
- 根因与修复：[`docs/MDPBENCH_HALLUCINATION_ROOT_CAUSE_2026-12-06.md`](docs/MDPBENCH_HALLUCINATION_ROOT_CAUSE_2026-12-06.md)、
  [`docs/MDPBENCH_FIXED_RERUN_2026-12-06.md`](docs/MDPBENCH_FIXED_RERUN_2026-12-06.md)；
  报告：[`docs/VL09_MDPBENCH_FULL2720_2026-12-06.md`](docs/VL09_MDPBENCH_FULL2720_2026-12-06.md)；
  证据：[`evidence/mdpbench-full2720-fixed174/`](evidence/mdpbench-full2720-fixed174/)。

### 2.3 复现结论

| 结论 | 数值 |
|---|---:|
| OmniDocBench v1.6（官方 notebook 页级口径） | **97.38 / 97.44 = 99.94%** |
| MDPBench 纯默认 2,546（与官方 target 同口径） | **91.29（+0.27，±0.3 复现噪声）** |
| MDPBench 全量 2,720（100% 覆盖，含 174 页修复解码） | **90.19 / 91.02 = 99.09%（不同总体，仅参考）** |
| 两项 Benchmark 总页数完成率 | **1,651/1,651（100%）、2,720/2,720（100%）** |
| GPU 后端证据 | `GPU_HYBRID` 验证通过（608 个参数张量位于 gfx1151，bf16） |

同口径下四项指标均在 ±0.3 内：OmniDocBench 为表格 TEDS −0.06、CDM +0.25、
text edit +0.0039；MDPBench 2,546 页为 overall +0.27、table TEDS +0.19、
text +0.27、RO +0.23。全量 2,720 的 −0.83 overall / −2.73 table 来自 174 页
修复解码子集（54 个表格页页均 0.455），不是模型表格能力退化；旧报告的 −9.19
是 pooled 聚合口径错误。根因报告：
[`docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md`](docs/MDPBENCH_TABLE_TEDS_AGGREGATION_ROOT_CAUSE_2026-12-06.md)。

**为什么 MDPBench Overall 会略高于官方？** +0.27 不是"超过官方"的结论：
官方 target 仅保留两位小数，本机 Windows-native CDM / ROCm 栈与官方栈不完全相同，
2,546 页又是排除 174 页最难子集的纯默认口径。把官方 text/formula/table 三个分项
代回同一 2,546 页集，overall ≈ 91.08；本机 91.29 的 +0.2 约为 text/table 小幅
差异 +0.14 与 formula 聚合口径差异 +0.12（官方公式分项 87.20 与本地 CDM 89.94
不是同一口径）。因此按"在 ±0.3 内复现平价"读，不按"超越官方"读。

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
| OmniDocBench v1.6 full 1,651 pages | **PASS — 97.38 vs 官方 97.44（页级口径）** | `docs/VL09_FULL1651_BENCHMARK_2026-12-04.md` |
| OmniDocBench stratified 130 pages | **PASS** - text 0.0432 / RO 0.1658 / TEDS 97.06 / CDM 98.71 | `evidence/vl08-strat130/` |
| MDPBench public 2,720 pages | **PASS — 91.29/91.02（2,546 默认同口径）；90.19 全量混合解码** | `docs/VL09_MDPBENCH_FULL2720_2026-12-06.md` |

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
benchmarks/mdpbench/         MDPBench assets, protocol, run records, page-level task-score tooling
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