# PaddleOCR-VL-1.8 Windows/ROCm 适配与 OmniDocBench v1.6 / MDPBench 评测 — 进度审阅报告

- 审阅时间：2026-12-03 08:50–09:40 (Asia/Shanghai)
- 审阅者：DSH lead（含 3 个并行审计子任务：audit-runtime / audit-bench / audit-mdpbench）
- 仓库：C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows
- 分支：mission/paddleocr-vl18-windows-gfx1151（相对 origin/main 8f7284c：0 commit ahead，全部 VL-1.8 工作未跟踪）
- 机器：HP ZBook Ultra G1a / AMD Ryzen AI MAX+ PRO 395 / Radeon 8060S (gfx1151) / Windows 11 Pro 26200.9974 (25H2) / 96 GB UMA 可见显存

## 0. 执行摘要

一句话："GPU 跑通 + 单页/10 页 smoke + 数据/评测栈基本就绪"已经完成；"代表性验收 + 全量 1651 页预测 + 四项官方指标 + MDPBench"尚未开始。按 VL00–VL12 阶段计，约完成 35–40%；阻塞点已从"能不能跑"转为"工程化/吞吐/证据链"。

| # | 关键结论 | 证据 |
|---|---|---|
| 1 | 真机 GPU 推理已跑通：PaddleOCR-VL-1.8-0.9B 以 bf16 在 gfx1151 上执行（608 参数 cuda:0|bfloat16），PP-DocLayoutV4 在 Paddle CPU；模式 GPU_HYBRID，fail-closed 后端证明通过 | predictions/vl18_hybrid_smoke_10_bs1__evidence/backend_proof.json |
| 2 | 10 页 smoke 10/10 PASS（2026-12-02 17:30 完成，50.5–104.1 s/页，总 793 s）；本次用相同配置/页集重跑得到逐字节相同的 10 个 md 与相同 fingerprint（522d0f75cd19） | outputs/vl18/VL08/smoke10-bs1.log；本次 tmp/audit-vl18/warm10 |
| 3 | OmniDocBench v1.6 数据完整且锁校验通过（1651 图 / 1,446,322,066 B / sha 11edca7c…）；Windows 原生 CDM 实际可用（相同公式与 CJK 公式 F1=1.0，近似公式 0.875，彩色渲染），唯一阻塞是 TeX Live/ImageMagick 不在 PATH；WSL 未安装 | tmp/audit-bench/REPORT.md §2–§3 |
| 4 | 现有 10 页 smoke 可被官方 scorer 评分，但只覆盖 2/4 指标：text Edit_dist=0.000554、reading-order Edit_dist=0.0；这 10 页全为 PPT/英文/单栏，无公式/表格 GT 样本 → TEDS/CDM 为空，03-scoring verify 失败 | tmp/audit-vl18/*metric_result.json；tmp/audit-bench/evidence/09 |
| 5 | 全量 1651 页尚未预测。吞吐强烈依赖页面内容：暖缓存 PPT 7.5 s/页；复杂页 90–120 s/页；另有一页（historical_document，41 框）超过 9 分钟未返回（无硬超时，已终止）。按 GT 总量 4.36M 字符估算全量约 20–48 h | 本次 tmp/audit-vl18 的 warm10/diverse4/单页计时 |
| 6 | 上一轮中断点：2026-12-02 17:18（Copilot Chat 会话结束）；后台 smoke 17:30 正常完成。22:17 一批文件 mtime 变化经 VS Code 本地历史 SHA-256 比对内容完全一致，无代码丢失；但所有 1.8 工作仍未提交 | Copilot session-store.db、outputs/vl18/eval-setup.log、VS Code History |
| 7 | MDPBench 尚未开始（0%）；官方资产已核实（public 2720 / 总 3400 页、17 语种、指标与 OmniDocBench 同源，HF/ModelScope 可达），接入预计 2–4 人日，CDM 依赖与 7.1 GB 数据是主要成本 | tmp/audit-mdpbench/REPORT.md |

## 1. 上一轮断点与现场取证

- 上一轮由 GitHub Copilot Chat（claude-opus-5.5）在 VS Code Remote 中执行，任务书为 MISSION VL18-WIN-GFX1151-1.0（VL00–VL12）；会话转录：tmp/_turns/row3_turn1.md。
- 时间线（本地时间 2026-12-02）：15:05 开始 → 16:11 VL01 算子验核（历史 NO_GO 3 项）→ 16:50–16:55 VL04 dtype/attn 探针 → 17:07 VL02 CPU 参考/模型路由探索 → 17:12 数据集 setup 完成 → 17:15 VL04/05 收尾、17:17 启动 10 页 smoke → 17:18 会话中断 → 17:30 后台 smoke 正常结束（10/10 PASS）。
- 22:17 有 10 个文件 mtime 被改写（adapter 源码、PaddleX 补丁、texlive profile 等）。用 VS Code Local History 快照与本轮文件做 SHA-256 对比：15/15 内容一致，即无内容变化（仅为文件系统触碰/同步），无需恢复。
- 当前 git status --porcelain 仅 3 项：?? adapters/paddleocr-vl-1.8/、?? eval-infra/02-cdm-environment/windows-texlive.profile、?? locks/vl18/。全部成果零提交，存在丢失风险（P0）。

## 2. 运行时与 GPU 使能（VL01）— GO（带交付缺口）

| 项目 | 实测值 |
|---|---|
| 推理 venv | .venv-vl18-rocm（Python 3.12.10，uv 创建；无 pip） |
| torch / HIP | 2.9.1+rocm7.2.1 / torch.version.hip=7.2.53211-158bd99533，torch.version.cuda=null |
| paddlepaddle | 3.3.1（CPU-only 构建） |
| paddlex / paddleocr | 3.8.0+gd45362897 / 3.8.0+g6d014128f，均 editable 指向 vl18-src（PaddleX develop_zjy @ d4536289；PaddleOCR feat/paddleocr-vl-1.8 @ 6d014128fa，与 mission 参考 commit 一致） |
| transformers / rocm-sdk | 5.21.1 / 7.2.1 |
| GPU 身份 | AMD Radeon(TM) 8060S，gfx1151，20 CU，HIP 视角 96,062,799,872 B 显存；DXGI LUID=0x154E4；驱动 32.0.22018.5 |
| 关键环境变量 | HSA_OVERRIDE_GFX_VERSION / HIP_VISIBLE_DEVICES 等进程/用户/机器三级全为空（无伪造） |
| 算子验核 | verify_torch_ops.py 复跑 exit 0：32 项记录、28 项必需 0 失败，verdict=GFX1151_PHYSICAL_ROCM_GO；加载 8 个 ROCm DLL（amdhip64_7.dll 等）；sdpa 仅 MATH 可用（FLASH/EFFICIENT 不可用，属能力限制） |
| 历史 3 项失败判读 | interpolate fp32 是容差问题（误差 1.63e-5，旧容差 1e-5）；torchvision NMS 当时输出落在 CPU（数值 0 误差，现 20+10 次复跑全在 cuda:0 且精确一致）；no HIP DLL 为检测假阴性（同次运行 28 项算子数值正确且分配 544 MiB 显存，自相矛盾） |
| GPU_HYBRID 单页复现 | pipeline_probe.py exit 0：init 12.47 s / 页面 40.94 s / md 7657 B 非空 / 608 参数全部 cuda:0 bf16 / observed_mode=GPU_HYBRID |
| 缺口 | mission 要求的 setup-rocm.ps1、verify-rocm.ps1、collect-hardware-evidence.ps1 均不存在（仅 verify_torch_ops.py / vlm_probe.py / official_reference.py）；torch-ops 工件未记录脚本 SHA/容差表/LUID/DLL 版本 |

→ GFX1151_PHYSICAL_ROCM_GO = GO；但 VL01 工程交付（可重复安装/自检脚本）未完成。

## 3. 官方 Pipeline / 模型行为（VL02、VL04、VL05）

### 已完成
- VL02 官方 CPU 参考：outputs/vl18/VL02/cpu-paddle-demo —— PaddleOCRVL(pipeline_version=v1.8, device=cpu) 跑通 demo 图：init 60.6 s，单页 1294.7 s，导出 markdown 7656 B + JSON 63 KB + 布局裁图；导出 effective_paddlex_config.yaml。
- VL05 官方 pipeline 集成：通过官方 YAML（SubModules 分别 pin device）实现 layout=cpu + VLM=gpu:0 的 GPU_HYBRID；adapters/paddleocr-vl-1.8/pipeline_factory.py + configs/PaddleOCR-VL-1.8.gpu_hybrid.yaml；backend_proof.py 在页前/每 50 页断言模式，防止 silent CPU fallback。
- VL04 dtype/attn 探针：outputs/vl18/VL04/ 4 份 JSON（bf16-eager、bf16-sdpa、fp16-sdpa、fp32-sdpa），全部 param 落在 cuda:0；sdpa 明显快于 eager；bf16 为最终选择。transformers GPU 生成 tokens/s 约 10–16（128 token 短测试）。
- CPU vs GPU 输出一致性（demo 单页）：VL02 CPU md 与 VL05 GPU_HYBRID md 相似度 0.9998（仅 1 字符级排版差异）——单页证据，非评测结论。
- PaddleX 源码补丁 2 处（工作区未提交）：predictor.py 增加 batch>1 时左 padding（9 行）；pipelines/base.py 允许子模块自 pin device（3 行）。

### 未完成
- 六类区域任务（OCR/Table/Formula/Chart/Spotting/Seal）矩阵未跑（vlm_probe.py 支持但只有 ocr 探针证据）。
- Transformers CPU reference 未建立（CPU venv 无 torch，未做同框架 CPU/GPU 对照）。
- KV cache on/off、max_new_tokens、冷/热启动、长表/长公式、EOS/截断、多页 PDF、Word 导出、六种入口（Python API/doc_parser CLI/PaddleX API/CLI）均未验证。
- GPU_FULL_CORE 未实现：PP-DocLayoutV4 仍跑 Paddle CPU（Windows 无 Paddle ROCm）；mission VL03 的 Transformers+ROCm/ONNX AMDGPU EP 路线未开展（仅 17:07 有 AI Studio safetensors 路由探测脚本 tmp/probe_aistudio.py）。warp_params 在 layout 输出中存在，但 use_layout_deform=false，未验证矫正效果。

## 4. OmniDocBench v1.6 评测基础设施

### 4.1 数据与锁 — PASS
- images 1651 张（670 png / 981 jpg）；OmniDocBench.json 42,208,096 B，sha256=a45cd84b…（与 upstream-lock.json 一致）；dataset tree lock：1651 files / 1,446,322,066 B / sha256=11edca7c…（verify_dataset_tree.py exit 0）。
- 组成：英文 755、简中 765、繁中 13、中英混 116、其他 2；含表格页 458、含公式页 313；hard 子集 equation 100 / layout 99 / table 97。GT 文本总量 4,355,166 字符，页均 2,638（p90 6,417，p99 12,531）。
- eval-infra/01-omnidocbench/verify.ps1 exit 0（hard296 缺失仅 WARN，可按需派生）。

### 4.2 Windows 原生 CDM — 功能 PASS，门禁 FAIL（只差 PATH）
- windows-cdm.patch 完整应用（2 文件 / 7 hunk / +50−17；git apply --reverse --check exit 0；无 *.rej/*.orig）。eval-setup.log 里两行 patch does not apply 是 setup.ps1 幂等反向检查的预期输出，不是缺 hunk。
- TeX Live 2026 已安装（C:\Users\AMD\texlive\2026，0.97 GB，pdfTeX 3.141592653-2.6-1.40.29，含 CJK），不在 PATH。
- ImageMagick 7.1.2-26 Q16-HDRI 已解压到 C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick（magick.exe 31 MB，可运行），不在 PATH。
- 独立 Ghostscript 缺失，但 TeX Live 自带 tlgs 10.08.0 满足要求（patch 会注入）——无需安装 Ghostscript。
- 用仓库 patched checkout + 临时 PATH 实测真实 CDM：相同 ASCII 公式 F1=1.0、CJK 公式 F1=1.0、近似公式 F1=0.875、渲染 96/129 色（非灰度）→ 端到端可用。
- verify-windows.ps1 当前 exit 1，原因仅 3 条：kpsewhich/magick 不在 PATH、SELFAUTOPARENT 无法解析（派生）。修复 = 把两个目录加入 PATH，然后重跑 verify。
- WSL 未安装 → WSL CDM 参考路径不可用；现有 v1.6 full profile（require_wsl_cdm=true）不能直接复用，需原生 Windows CDM 版本。

### 4.3 评分链路 — 可用但缺 VL-1.8 接线
- 28 个评分配置存在，0 个 VL-1.8 配置；scripts/profiles 4 个，0 个 VL-1.8 profile；score.ps1 支持 -PredictionDir 覆盖，输入契约 = 每页 <stem>.md，save_name=预测目录名+match_method。
- 本次已对现有 10 页 smoke 做官方评分（临时渲染配置，未改仓库）：text_block.Edit_dist.ALL_page_avg=0.000554、reading_order.Edit_dist=0.0；display_formula=NaN、table.TEDS={}（样本数 0）；03-scoring/verify.ps1 exit 1（失败项即公式/表格缺失）。
- 预测集门禁：10 页子集口径可过 validate_predictions.py / verify_prediction_set.py（--expected-pages 10, coverage 1.0）；1651 formal 口径不通过（预期，覆盖率 0.6%）。
- 结论：四项官方指标链路技术上已就绪，缺的是：①代表性页集 ②VL-1.8 配置 profile ③PATH 下的 CDM 开关 ④正式全量预测。

## 5. MDPBench（新增目标）— 0% 开始

- 官方资产已核实：论文 arXiv 2603.28130（CC BY 4.0）；代码 GitHub Yuliang-Liu/MultimodalOCR/MDPBench（MIT）；数据 HF Delores-Lin/MDPBench（apache-2.0，非 gated）与 ModelScope 镜像；public 2,720 页 + private 680 页 = 总 3,400 页；17 语种 × 160 页；数字原生 680 / 拍摄 2,040；图像共 7.1 GB，GT JSON 69.6 MB。
- 指标：text Edit_dist + formula CDM（UniMERNet）+ table TEDS，聚合 = 页级可用任务等权均值的页均值 ×100，另给 digital/photo/latin/non-latin 与 17 语种分项；预测格式每图 stem.md 与仓库 adapter 契约天然兼容。
- 本机网络：huggingface.co / hf-mirror.com / modelscope.cn / github.com HEAD 均可达；直连 HF 大文件可能超时（hf-mirror 实测约 3.5 MB/s）。本地无 MDPBench 数据/缓存。
- 参考榜（2026-11-30，43 模型）：PaddleOCR-VL-1.6 Overall 78.9、1.5 78.3、base 69.6；榜单中没有 PaddleOCR-VL-1.8（模型尚未公开发布，本地 MODEL_LOCK 标 PRE_RELEASE_LOCAL_ONLY）→ 只能产出新基线，无法对标官方 1.8 分数。
- 接入工作量：预测侧零改动（复用 adapter），需新增数据 provisioning+校验、独立评测 venv、vendor 官方评测代码/配置、CDM 工具链（PATH 修复后大部分可复用，node 等需单独确认）；预计 2–4 人日，CDM 是最大风险，但 text/TEDS/RO 可先跑。

## 6. 性能与全量可行性（本次实测）

| 场景 | 实测 | 备注 |
|---|---|---|
| 原始 10 页 smoke（冷，2026-12-02） | 793 s 总 / 79.3 s/页 | 逐页 50.5–104.1 s |
| 相同 10 页重跑（暖缓存） | 75.2 s 总 / 7.5 s/页 | 10/10 md 与原始逐字节一致；fingerprint 相同 |
| 复杂页：4 框表格页 | 100.7 s | 输出 1,587 字符（表格 HTML 生成慢） |
| 复杂页：29 框公式页 | 90.7 s | 输出 2,590 字符 |
| 复杂页：75 框中文双栏 | 117.9 s | 输出 2,775 字符（约 24 字符/s） |
| 复杂页：41 框历史文档 | >9 min 未返回 | 无硬超时，已终止；疑似单 crop 生成到上限 |

根因线索（源码级）：
- PaddleX constants.py：PADDLEOCR_VL_MAX_NEW_TOKENS = 8192（每个 crop 的上限；按 ~12 tok/s 最坏约 11 分钟）、PADDLEOCR_VL_LOCAL_BATCH_SIZE = 1，且 predictor 在 PaddleOCR-VL 本地引擎上会把 batch size 强制改回 1。
- 因此：①上一轮 batch8 vs batch1 的 A/B 实际没有真正批量（两者都跑 batch=1；本次验证 5 页 md 逐字节一致，是批量未生效的佐证，而非批量正确性证明）；②单页超长/重复生成无上限保护；③adapter 的 --page-timeout 只做事后标记，不能中断，全量跑有卡死风险。
- 全量估算：按 GT 总字符 4.36M 与复杂页 ~25–40 字符/s 推 ~30–48 h；轻页面可 7.5 s/页，取区间 20–48 h（单进程串行）。对比 v1.6 llama.cpp HIP 的 10 页 45.5 s（4.5 s/页），当前 1.8 路径慢 10–25 倍，需在 VL11 做优化（限制 max_new_tokens、开启批量、attention/分辨率调优、预热门）后再跑全量。

## 7. VL00–VL12 阶段状态对照

| 阶段 | 状态 | 证据 | 主要缺口 |
|---|---|---|---|
| VL00 源/模型/评测契约冻结 | PARTIAL | 分支已建；PaddleX/PaddleOCR commit 与参考一致；数据集与三模型已下载并 MD5 校验 | MODEL_LOCK.json 的 3 个 sha256/extract_dir 仍为 null、status=PRE_RELEASE_LOCAL_ONLY；SOURCE_LOCK / BENCHMARK_CONTRACT / MISSION_STATE / EXPERIMENT_PLAN / PUBLICATION_POLICY 均不存在；upstream-lock 未纳入 1.8 |
| VL01 ROCm 环境 | GO（带缺口） | 本文 §2 | setup-rocm.ps1 / verify-rocm.ps1 / collect-hardware-evidence.ps1 缺失；证据工件字段不全 |
| VL02 官方 CPU 参考 | PARTIAL | VL02/cpu-paddle-demo（1 页 1294.7 s、md 7656 B） | 无 9 类固定样本集；无 Transformers CPU reference；未形成阶段证据 |
| VL03 Layout V4 GPU | NO_GO（未开展） | 仅 warp_params 出现在 layout 输出；无 GPU layout 证据 | Transformers+ROCm / ONNX AMDGPU EP / DirectML 全未实现；WARP 能力未结论 |
| VL04 VLM GPU | PARTIAL | VL04 4 份探针 + GPU_HYBRID | 六任务矩阵、KV cache、profiler、EOS/截断、长生成未验证；仅 sdpa MATH |
| VL05 官方 Pipeline | PARTIAL | YAML 双设备配置 + backend proof | GPU_FULL_CORE 未实现；CLI/PDF/Word/六入口未验收 |
| VL06 功能完整性 | NOT_RUN | — | 无 FEATURE 矩阵；postprocess/deform/chart/seal/spotting/跨页重组未验证 |
| VL07 Adapter & Profile | PARTIAL | run_adapter.py（333 行，含 ledger/fingerprint/atomic/resume/backend proof）；10 页预测符合契约 | 无 adapter.json / README / setup.ps1 / verify.ps1；无 profiles；未接入 reproduce.ps1；predictions 未接评分 |
| VL08 Smoke & 分层 | PARTIAL/FAIL | 10/10 PASS；本次官方评分 text/RO | 页集=文件名排序前 10（全 PPT/英文/单栏，无公式/表格）→ 不满足固定+代表性；四项指标只有 2 项；130 页分层未做；CPU/GPU 质量对照未做 |
| VL09 全量 1651 评测 | NOT_RUN | — | 预测/评分/证据链全部未开始 |
| VL10 官方分数对齐 | NOT_RUN | — | 官方 VL-1.8 分数本身未发布（待模型公开/授权） |
| VL11 性能与稳定性 | PARTIAL | 本次 warm/cold/复杂页实测 | 批量 A/B 无效（batch 被强制为 1）；无正式 baseline/稳定性 2h 压测；无优化方案 |
| VL12 Clean-room/审计/RC | NOT_RUN | — | 无 PR/CI/负向测试/交付文档 |

## 8. 风险与缺口（按优先级）

P0（不处理会阻碍后续全部工作）
1. 零提交：全部 1.8 工作 untracked，机器故障/清理即丢失；而且 formal full profile 的 clean-tree 门禁会在 dirty tree 上 fail closed。
2. 模型/源码溯源未闭环：MODEL_LOCK sha256=null；PaddleX 的两处补丁只在 vl18-src 工作区、无 patch 文件、无 SHA 记录；run_fingerprint 只 hash git HEAD（不含 dirty patch），model_weight_sha256=skipped。
3. 单页硬超时缺失：实测一页 >9 分钟未返回；全量跑可能被个别页面卡死，必须加强制超时+重试+失败隔离。
4. CDM PATH 未配置：只差这一步即可让 verify-windows.ps1 通过；当前 CDM 评分必然失败。

P1（决定能否产出正式评测结论）
5. 代表性固定 smoke 页集（含表格/公式/多栏/中文；建议 ≥2 formula、≥2 table、layout_hard 至少 1）+ VL-1.8 评分配置/profile。
6. VL-1.8 adapter 工程化（manifest/setup/verify/profiles/reproduce.ps1 接线）与仓库 lock 集成。
7. 吞吐优化（max_new_tokens 限制、真实批量、分辨率/attention、预热）与 20–50 页分层基准；否则全量 20–48 h 且含卡死风险。
8. CPU vs GPU 质量对照（同框架 Transformers CPU）、六任务/功能矩阵、layout GPU（VL03）与 warp/postprocess 能力结论。
9. 全量 1651 页预测 + 四项指标 + provenance/assert-metrics/证据包（VL09）。

P2（对最终交付/发布）
10. MDPBench 数据/评测接入与基线跑分（2–4 人日）。
11. VL00/VL12 文档、负向测试、独立审计、release gate、发布授权（预发布模型，未经授权不得公开）。

## 9. 建议的执行顺序（可在本机连续执行）

| 阶段 | 内容 | 预计 |
|---|---|---|
| P0-1 | 提交现有工作到 mission 分支；补 adapter manifest/README/setup/verify；把 PaddleX 补丁落成 patch 文件并记录 SHA；MODEL_LOCK 填入 sha256（本次 fetch 已知：d005ad7a…、77ecec9d…、ee04367b…）；生成 venv 锁 | 0.5–1 天 |
| P0-2 | 配置 PATH（texlive/2026/bin/windows + cdm-tools/imagemagick），verify-windows.ps1 通过；建立 VL-1.8 smoke CDM 配置 | 0.5–1 天 |
| P1-1 | 选定固定代表性 10 页 → 重推理（约 10–20 min）→ 四项指标评分 + verify + 证据（VL08 门禁） | 1 天 |
| P1-2 | 130 页分层样本（seed 固定）+ CPU/GPU 质量对照 + 吞吐基准（含 max_new_tokens/批量/预热实验） | 1–2 天 |
| P2 | 全量 1651 页推理（20–48 h）+ 全量 CDM/TEDS 评分 + provenance/证据链 + 与 v1.6 参考分数对比（VL09/VL10） | 2–4 天 |
| P3 | MDPBench 数据+评测接入并跑 VL-1.8 基线 | 2–4 天 |
| P4 | VL12 文档、负向测试、审计、release candidate（待发布授权） | 1–2 天 |

参考基线（仓库既有已验证 VL-1.6，用于后续差距分析）：2026-08-06 全量 text 0.035251 / RO 0.129328 / TEDS 92.9792（pooled）/ CDM 96.5605（WSL CDM）；官方引擎参考 text 0.03444 / RO 0.12949 / TEDS 94.2393 / CDM 96.5022（display）。VL-1.8 尚无官方 OmniDocBench/MDPBench 公开分数，先产出本机基线即可。

## 10. 证据与产物索引

| 路径 | 内容 |
|---|---|
| tmp/audit-runtime/REPORT.md | VL01 运行时/算子/GPU_HYBRID 单页/硬件证据（377 行） |
| tmp/audit-bench/REPORT.md | 数据锁/CDM 工具链/补丁/评分链路/页码集（495 行）+ evidence/00–15 |
| tmp/audit-mdpbench/REPORT.md | MDPBench 官方资产/榜单/接入评估（379 行）+ evidence/ |
| tmp/audit-vl18/ | 本次评分结果、warm10/diverse4/bs 实验日志与 md、pages 列表 |
| predictions/vl18_hybrid_smoke_10_bs1(_evidence)/ | 2026-12-02 的 10 页预测 + ledger/fingerprint/backend proof |
| outputs/vl18/ | VL01/02/04/05/08/11 阶段证据与日志 |
| outputs/vl18/eval-setup.log | 数据集/补丁/venv 安装记录（UTF-16LE） |