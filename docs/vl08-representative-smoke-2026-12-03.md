# VL08 — PaddleOCR-VL-1.8 固定+代表性 10 页 smoke 四项官方指标验收（Windows / GPU_HYBRID）

- 日期：2026-12-03（Asia/Shanghai）
- 仓库：C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows（分支 mission/paddleocr-vl18-windows-gfx1151，HEAD 8f7284c）
- 机器：AMD Ryzen AI MAX+ 395 / Radeon 8060S (gfx1151)，Windows 11 26200
- 结论：**PASS**。固定预注册页集 10/10 推理成功；text Edit / RO Edit / Table TEDS / Formula CDM 四项指标全部产出且非零，按 AGENTS.md 全量参考阈值（text<0.10、RO<0.20、TEDS>85、CDM>85）四项均 PASS；verify-windows.ps1 PASS、score 后 verify.ps1 -WindowsOnly -RequireCdm PASS；validate_predictions / verify_prediction_set 均 PASS。
- 说明：本结果等级为 **smoke（10 页验收证据）**，页集按 equation_hard/table_hard/layout_hard 分层（hard 子集偏难），不可当作全量 1651 页 benchmark 分数引用。

## 1. 四项指标（官方 page-level 聚合口径）

| 指标 | 原始值 | 报告值（0–100） | 方向 | 全量参考阈值 | PASS/FAIL |
|---|---:|---:|---|---|---|
| Text block Edit-distance | 0.00701166 | 0.7012 | ↓ | < 0.10 | **PASS** |
| Reading-order Edit-distance | 0.14970760 | 14.9708 | ↓ | < 0.20 | **PASS** |
| Table TEDS | 0.96978648 | 96.9786 | ↑ | > 85.0 | **PASS** |
| Formula CDM | 0.99770370 | 99.7704 | ↑ | > 85.0 | **PASS** |

- 汇总（OmniDocBench notebook 口径，overall_notebook）：98.6826。
- 补充指标：display_formula Edit_dist = 0.06869866；table Edit_dist = 0.01354429；TEDS_structure_only = 98.4649。
- 样本量（见 scoring/..._stage_execution.json）：CDM 31 samples / 0 timeout / 0 error / 0 exception；TEDS 4 tables / 0 timeout / 0 error；page denominators：text_block 9 页、reading_order 10 页、display_formula 3 页、table 3 页。
- verify.ps1 -WindowsOnly -RequireCdm 读取的 raw 值：text 0.00701165591140118、display_formula.Edit_dist 0.0686986559155676、table.TEDS 0.964032440114473（all-key）、reading_order 0.149707602339181、CDM 0.996（all-key）→ VERIFY OK，exit 0。
- 原始结果文件：scoring/vl18_rocm_smoke_rep10_quick_match_metric_result.json、..._run_summary.json；结构化摘要：scoring/metrics-summary.json。

## 2. 固定+代表性页集（推理前预注册）

- 选择规则（完整定义见 selection/selection.json 与 selection/rationale.md）：固定盐值 VL08-rep10/v1，rank(page)=sha256(salt|image_stem) 十六进制升序，分层配额 equation_hard 2 + table_hard 2 + layout_hard 2 + v1.5 4（v1.5 四页按固定覆盖单元 D1–D4 各取 1 页）；硬子集内两页要求 data_source 不同。
- 预注册门（仍为固定规则）：硬子集页 GT 内容 >=200 字符且布局框 >=8；v1.5 页 >=500 字符且布局框 >=8；全 10 页布局框 >=8。仅排除 1 页先前审计实测 >9 分钟无结果的病态页（page-dad79c54…，见 exclusion_reason）。
- GT 子集由该选择直接生成（非由预测反推），生成于推理开始前：data/OmniDocBench_vl18_smoke_rep10.json，sha256 641b8e5a176727c9fa154ed9d67887d3931d0b9785570357d45564193e21b68b；推理后用 scripts/build_prediction_subset.py 从预测反推的子集与预注册子集页面集合完全一致（same_stem_set=true，见 predictions/gt-subset-crosscheck.json）。
- 覆盖：subset {equation_hard 2, table_hard 2, layout_hard 2, v1.5 4}；语言 {english, simplified_chinese, en_ch_mixed}；版式 {single_column, other_layout, 1andmore_column, double_column}（多栏 3 页）；数据来源 6 种 {book, academic_literature, research_report, colorful_textbook, exam_paper, newspaper}；GT 表区 4、GT 公式区 36。

| # | 层 | 位置 | 图像文件 | subset | language | layout | data_source | GT字符 | 表区 | 公式区 |
|---|---|---|---|---|---|---|---|---|---|---:|---:|
| 1 | equation_hard | A1 | page-9cca07f9-2e06-4da7-b4f4-496c6e305543.png | equation_hard | english | single_column | book | 4287 | 0 | 12 |
| 2 | equation_hard | A2 | page-8524b54d-6372-4f9e-a662-5254349cfda3.png | equation_hard | english | single_column | academic_literature | 4672 | 0 | 22 |
| 3 | table_hard | B1 | page-bf3685a0-f0ea-46a7-bb99-1526da8f8077.png | table_hard | simplified_chinese | single_column | research_report | 3008 | 2 | 0 |
| 4 | table_hard | B2 | page-1955f827-fb35-4806-b3a4-463d9e0d6cc8.png | table_hard | english | single_column | academic_literature | 3727 | 1 | 0 |
| 5 | layout_hard | C1 | page-014f6999-c15c-41e8-8d06-47d7523fe352.png | layout_hard | simplified_chinese | other_layout | colorful_textbook | 268 | 0 | 0 |
| 6 | layout_hard | C2 | page-b13fef06-6ae9-4b2d-a948-0340e03f97ce.png | layout_hard | simplified_chinese | single_column | book | 757 | 0 | 2 |
| 7 | v1.5 | D1 | yanbaor2_f832cad1f46c067198e9df95ae7b150213f16805037c1a5725e72245010d3e97.pdf_3.jpg | v1.5 | en_ch_mixed | 1andmore_column | book | 1696 | 0 | 0 |
| 8 | v1.5 | D2 | jiaocaineedrop_55196913.pdf_0.jpg | v1.5 | simplified_chinese | double_column | exam_paper | 2397 | 1 | 0 |
| 9 | v1.5 | D3 | docstructbench_llm-raw-scihub-o.O-j.1445-2197.2003.02751.x.pdf_3.jpg | v1.5 | english | double_column | academic_literature | 3825 | 0 | 0 |
| 10 | v1.5 | D4 | newspaper_401c73055b88a62c479edd3d490cea8a_1.jpg | v1.5 | simplified_chinese | other_layout | newspaper | 6446 | 0 | 0 |

- 选择/GT/图像 sha256：selection/sha256sums.txt；逐页图像 sha256：selection/selection.json pages[].sha256。人工抽查第 5、10 页图像内容与标注一致（真实教材插图页、中文多栏报纸页）。

## 3. 推理（单次，官方默认配置）

- 命令（后台 pwsh 作业，GPU 串行）：
     .\.venv-vl18-rocm\Scripts\python.exe adapters\paddleocr-vl-1.8\run_adapter.py --img-dir eval-infra\01-omnidocbench\data\images --page-list outputs\vl18\VL08-rep10\selection\pages.txt --out-dir predictions\vl18_rocm_smoke_rep10 --models-root C:/Users/AMD/Desktop/paddleocr/vl18-models --vlm-batch -1 --mode GPU_HYBRID --page-timeout 900
- 配置：模板 PaddleOCR-VL-1.8.gpu_hybrid.yaml；dtype bfloat16；attn sdpa；vlm_batch -1；**max_new_tokens = 0（官方默认，未做任何截断/降额）**；observed_mode GPU_HYBRID（fail-closed 后端证明通过）；fingerprint c0b1120cace149df86134b643265f4dff66ede89020cc949e28756771b0e4550；model lock sha256 47e6e6db…。
- 结果：10/10 PASS，0 FAIL，无 _errors.log，无 TIMEOUT；init 6.97 s；invocation 墙钟 895.0 s（约 14.9 分钟）；10 页处理耗时合计 894.1 s。
- 逐页耗时（selection 顺序，秒）：

| # | 页 | subset | status | seconds | 备注 |
|---|---|---|---:|---|---|
| 1 | page-9cca07f9…png | equation_hard | PASS | 99.222 | 41 预测布局框 |
| 2 | page-8524b54d…png | equation_hard | PASS | 47.59 | 26 框 |
| 3 | page-bf3685a0…png | table_hard | PASS | 113.6 | 2 表 |
| 4 | page-1955f827…png | table_hard | PASS | 110.8 | 1 表 |
| 5 | page-014f6999…png | layout_hard | PASS | 19.973 | 最短 |
| 6 | page-b13fef06…png | layout_hard | PASS | 188.111 | 最长（1.9 MB 书页） |
| 7 | yanbaor2_f832…pdf_3.jpg | v1.5 | PASS | 26.4 | |
| 8 | jiaocaineedrop…pdf_0.jpg | v1.5 | PASS | 100.4 | |
| 9 | docstructbench…pdf_3.jpg | v1.5 | PASS | 44.6 | |
| 10 | newspaper_401c…_1.jpg | v1.5 | PASS | 143.4 | 95 GT 框报纸页 |

- 区间：min 19.973 s / median 99.8 s / mean 89.4 s / max 188.111 s；总墙钟 895 s。
- 证据：inference/rep10-run.log、inference/run-stats.json、inference/ledger.json、inference/backend-proof.json、inference/image-manifest.json、inference/inference-summary.json、inference/per-page-timings.md。
- 说明：后台 pwsh 包装管道最终报告 exit code 1，这是 PowerShell 把 native stderr 转成 error record 的包装层假象；适配器自身已打印成功 JSON（{selected_pages:10, ok:10, fail:0}）且 _run_stats.json ok=10，无 _errors.log，故推理进程判定为成功（exit 0 语义）。

## 4. Windows 原生 CDM 环境（verify-windows.ps1 PASS）

- 会话内 PATH 前置（不落盘、不装软件）：
     C:\Users\AMD\texlive\2026\bin\windows;C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick
- 命令：powershell -ExecutionPolicy Bypass -File eval-infra\02-cdm-environment\verify-windows.ps1 → **VERIFY OK: Windows native CDM environment functional. exit 0**，相同公式 CDM F1 = 1.0。
- 工具：pdfTeX 3.141592653-2.6-1.40.29 (TeX Live 2026)；ImageMagick 7.1.2-26 Q16-HDRI；TeX Live 自带 Ghostscript 10.08.0；CJK gkai 可用；windows-cdm.patch 已应用。
- 证据：cdm/verify-windows.log（sha256 c3f2d8e8…；原 PowerShell Tee 输出为 UTF-16LE，运行后已原位归一化为 UTF-8，文本内容不变，见 verification/evidence-normalization.json）、cdm/verify-windows.json。

## 5. 评分（四项 + verify -RequireCdm）

- 新建配置：eval-infra/01-omnidocbench/configs/v16-cdm-vl18-smoke-10.yaml（GT=上述预注册子集；prediction=predictions/vl18_rocm_smoke_rep10；text Edit_dist、display_formula Edit_dist+CDM、table TEDS+Edit_dist、reading_order Edit_dist；quick_match）。
- 命令（同一 PATH 会话内）：
     powershell -ExecutionPolicy Bypass -File eval-infra\03-scoring\score.ps1 -Config v16-cdm-vl18-smoke-10.yaml
     powershell -ExecutionPolicy Bypass -File eval-infra\03-scoring\verify.ps1 -WindowsOnly -RequireCdm -SaveName vl18_rocm_smoke_rep10_quick_match
- score.ps1 exit 0，耗时 222.8 s（10:11:46–10:15:29）；save_name = vl18_rocm_smoke_rep10_quick_match。
- verify.ps1 exit 0：四项 mandatory 指标 present/non-negative，CDM 为正 → VERIFY OK。
- 证据：scoring/score.log、scoring/rendered-run-config.yaml、scoring/vl18_rocm_smoke_rep10_quick_match_*（metric_result / run_summary / runtime_environment / stage_execution / per-page / per-sample 等 16 个文件）、scoring/metrics-summary.json、verification/verify-require-cdm.log、verification/verify-summary.json。

## 6. 预测集门禁

| 检查 | 结果 |
|---|---|
| scripts/validate_predictions.py --manifest <子集> --pred-dir predictions/vl18_rocm_smoke_rep10 --min-coverage 1.0 | **PREDICTION VERIFY OK**（Expected 10 / Markdown 10 / coverage 10/10 = 100.00% / error-log entries 0），exit 0 |
| scripts/verify_prediction_set.py --manifest <子集> --expected-pages 10 --min-coverage 1.0 --max-failed-pages 0 --require-selected --prediction-tree-json … | **PREDICTION SET VERIFY OK**（expected=10 valid=10/10 failed=0 unknown=0 coverage=1.0 selected_pages=10，verdict=pass），exit 0 |
| prediction tree sha256 | 0116177d0bd8af48191d8d323aae68a14ce640657c8ecaab9899b460175229d9 |
| 预注册 GT vs 预测反推 GT | same_stem_set=true（PASS） |

证据：predictions/validate_predictions.log、predictions/verify_prediction_set.log、predictions/prediction-summary.json、predictions/prediction-tree.json、predictions/gt-subset-crosscheck.json、predictions/predictions-evidence.json、predictions/build_prediction_subset.log。

## 7. 结论与局限

- 验收结论：**PASS**（四项指标齐全且非零，四项均满足全量参考阈值；全部守门脚本 exit 0；预测 10/10 覆盖）。这是 VL-1.8 在 Windows/ROCm gfx1151 GPU_HYBRID 上的首个“固定+代表性 10 页 + 四项官方指标 + 原生 CDM”证据。
- 局限 1（必须标注）：页集是 10 页 smoke，6/10 来自 hard 子集，样本量小（TEDS 仅 3 页/4 表，CDM 3 页/31 样本，text 9 页），结果不能代表全量 1651 页 benchmark 分数，也不构成 VL-1.8 官方分数；引用须遵守 docs/benchmark-evidence-policy.md 的 smoke 等级。
- 局限 2：Windows CDM 依赖会话内 PATH 前置（TeX Live 2026 + ImageMagick 7），仓库默认环境变量未持久化修改（任务约束“不装软件/不改现有文件”）；复现命令见第 8 节。
- 局限 3：推理使用官方默认 max_new_tokens=0（未截断）；单页最长 188.1 s，本次未触发 --page-timeout 900 s，无病态页；先前审计中实测 >9 分钟的 page-dad79c54… 已在选择阶段确定性排除并记录原因。
- 局限 4：先前 lead 侧时钟误读（10:12）导致短暂“>15 分钟无完成”误判；按 lead 更正保持官方默认配置继续，未重启、未降额。备份事实：09:56:27 启动，09:58:06 第 1 页完成，10:11:24 第 10 页完成。

## 8. 复现命令（完整顺序）

    # 1) 选择（推理前；确定性、可重算）
    .venv\Scripts\python.exe -X utf8 <选择脚本>                    # 见 selection/；或按 selection.json 规则重算
    # 2) 推理（单次，官方默认）
    .\.venv-vl18-rocm\Scripts\python.exe adapters\paddleocr-vl-1.8\run_adapter.py ^
        --img-dir eval-infra\01-omnidocbench\data\images ^
        --page-list outputs\vl18\VL08-rep10\selection\pages.txt ^
        --out-dir predictions\vl18_rocm_smoke_rep10 ^
        --models-root C:/Users/AMD/Desktop/paddleocr/vl18-models ^
        --vlm-batch -1 --mode GPU_HYBRID --page-timeout 900
    # 3) 预测门禁
    .venv\Scripts\python.exe scripts\validate_predictions.py --manifest eval-infra\01-omnidocbench\data\OmniDocBench_vl18_smoke_rep10.json --pred-dir predictions\vl18_rocm_smoke_rep10 --min-coverage 1.0
    .venv\Scripts\python.exe scripts\verify_prediction_set.py --manifest eval-infra\01-omnidocbench\data\OmniDocBench_vl18_smoke_rep10.json --pred-dir predictions\vl18_rocm_smoke_rep10 --expected-pages 10 --min-coverage 1.0 --max-failed-pages 0 --require-selected
    # 4) CDM 环境（会话内 PATH）
    set PATH=C:\Users\AMD\texlive\2026\bin\windows;C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick;%PATH%
    powershell -ExecutionPolicy Bypass -File eval-infra\02-cdm-environment\verify-windows.ps1
    # 5) 四项评分 + verify
    powershell -ExecutionPolicy Bypass -File eval-infra\03-scoring\score.ps1 -Config v16-cdm-vl18-smoke-10.yaml
    powershell -ExecutionPolicy Bypass -File eval-infra\03-scoring\verify.ps1 -WindowsOnly -RequireCdm -SaveName vl18_rocm_smoke_rep10_quick_match

## 9. 证据目录

    outputs/vl18/VL08-rep10/
      report.md                     # 本文件
      commands.md                   # 实际执行命令与输出摘要
      artifact-manifest.json        # 本证据包全部文件 sha256 + 关键外部工件 sha256
      selection/                    # 预注册选择：pages.txt, selection.json, rationale.md, sha256sums.txt, gt-subset/
      inference/                    # 推理日志、run-stats、ledger、backend proof、耗时汇总
      predictions/                  # 预测 md 副本、门禁日志/摘要/prediction-tree、GT 交叉校验
      cdm/                          # verify-windows.ps1 日志与工具版本
      scoring/                      # 评分配置渲染、score.log、16 个 metric 结果文件、metrics-summary.json
      verification/                 # verify.ps1 -RequireCdm 日志与汇总
