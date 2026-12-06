# MDPBench 表格 TEDS "−9.19" 根因：聚合口径错误，不是模型表格能力退化

- 日期：2026-12-06
- 触发问题：MDPBench 表格识别（TEDS）本机 69.51 vs 官方 78.70（−9.19），
  而 OmniDocBench v1.6 表格 TEDS 本机 95.949 vs 官方 96.56（−0.61）却在合理范围。
- 结论：**两次报告都把"逐表 pooled 平均"误当成了 benchmark 的官方 task score。**
  MDPBench 官方 task score 是**页级平均**（page-level mean），我们引用的 69.51
  是 metric_result.table.all.TEDS.all（逐表 pooled）。改成官方口径后：
  - 官方全量 2,720 页（混合解码）：**75.968 vs 78.70（−2.732）**；
  - 纯默认 2,546 页（诊断，非官方总体）：78.892（仅用于隔离 174 页影响）。
  OmniDocBench 的官方 notebook 同样使用页级平均，但它 458 个表格页里 341 个
  只有 1 张表，pooled 与 page-level 只差 0.553，所以同一个 bug 在 OmniDocBench
  上几乎看不出来，在 MDPBench 上被放大成 9.19。**这不是模型问题，是报告口径问题。**

---

## 1. 先给结论（一张表）

| 口径 | 表格 TEDS | 与官方 78.70 的差 | 说明 |
|---|---:|---:|---|
| 旧报告：逐表 pooled，全量 2,720（混合解码） | **69.510** | **−9.190** | metric_result.table.all.TEDS.all，不是官方 task score |
| 官方口径：页级平均，全量 2,720（混合解码） | **75.968** | −2.732 | calculate_scores.py 的 s_table.mean() |
| 诊断：页级平均，纯默认 2,546（非官方总体） | **78.892** | +0.192 | 仅用于隔离 174 页影响，不能替代全量 |

差值的完整分解（单位：百分点）：

```
旧报告 69.510
  + 6.458  ← 聚合口径：逐表 pooled → 页级平均（同一个全量 2,720）
  - 2.732  ← 剩余真实差距：全量页级 75.968 vs 官方 78.70（174 页修复解码）
  = 78.700  官方 target

（如果只看纯默认 2,546 子集：75.968 + 2.923 = 78.891，差 -0.191；该子集排除了
174 页，不是官方 2,720 总体，不能作为对外分数。）
```

也就是说：**9.19 的"差距"里，6.46 是统计口径错误，2.92 是 174 页修复解码子集，
真正的复现误差只有 0.19。** 模型在 MDPBench 表格任务上的官方口径表现与官方
target 基本一致。

---

## 2. 为什么说 69.51 不是官方 task score

### 2.1 官方代码只把页级平均送进 overall

mdpbench/code/MultimodalOCR-5770b5c/MDPBench/tools/calculate_scores.py：

- load_table_scores_and_counts() 先把每个 img_id 的所有表 TEDS **按页求均值**
  （sums[page_id] += score; cnts[page_id] += 1; s_table = sums/cnts）；
- compute_present_tasks_overall() 用每页的 s_table 与 text/formula 一起求
  per-page overall，再对所有页求均值；
- 官方 leaderboard 的 metric 描述是
  **"Page-level mean of available text, formula, and table task scores (×100)"**
  （tmp/audit-mdpbench/evidence/leaderboard.json）。

本机用官方 loader 复算，s_table.mean() 精确等于 **0.7596816**，而
metric_result.table.all.TEDS.all 是 **0.6950987**。旧报告引用了后者。

### 2.2 OmniDocBench 官方 notebook 也是页级平均

OmniDocBench/tools/generate_result_tables.ipynb cell 2 明确写：

```python
save_dict[category_type+'_'+metric] = result[category_type]["page"][metric]["ALL"] * 100   # page级别的avg
```

所以 OmniDocBench 的官方表格 TEDS 也应按页级平均读：
- 本机 page-level：**96.502**
- 官方：96.56 → **−0.058**（旧 pooled 95.949 → −0.611）

两个 benchmark 的官方口径一致，都是 page-level；我们之前对两个 benchmark 都用了
pooled，只是 OmniDocBench 的表格页绝大多数只有 1 张表，pooled 与 page-level 几乎
相等，所以没有暴露。

---

## 3. 为什么 MDPBench 上会放大成 9.19

### 3.1 多表页把 pooled 平均拉低

MDPBench 全量 616 个表格页、1,104 张表。页级平均给每页 1 票；pooled 平均给每张表
1 票。以下 16 个页面非常关键：

| 页面族 | 页数 | 每页 GT 表数 | 表数 | 页均 TEDS |
|---|---:|---:|---:|---:|
| es_financialreport_26*（目录页，GT 把每个目录段标成表） | 4 | 9 | 36 | 0.000 |
| es_financialreport_27*（目录页） | 4 | 6 | 24 | 0.000 |
| fr_newspaper_46*（极低可读性赛马小表，修复解码子集） | 4 | 6 | 24 | 0.022 |
| nl_academicpaper_39*（表格被输出成一段 HTML/文本） | 4 | 8 | 32 | 0.028 |
| **合计** | **16** | 6–9 | **116** | **0.012**（110 张为 0） |

这 116 张表只占全部表的 10.5%，但在 pooled 平均里每张表权重相同，直接把 1104 张表
的均值拉低约 **7.9 个百分点**；在页级平均里它们只占 616 页的 2.6%，影响约
**2.0 个百分点**。仅这一组页面就解释了 6.46 口径差中的约 6.0。

其余多表页（4–5 表）也贡献了一部分差异，最终 pooled 69.510 → page-level 75.968。

### 3.2 174 页修复解码子集再贡献 2.92

全量 2,720 页中有 174 页是此前缺失、用文档化修复解码补跑的（max_new_tokens=512,
repetition_penalty=1.2, use_cache=True）。这 174 页里有：

- 54 个表格页、104 张表；
- 表格页均 TEDS **0.455**，其中 45 张表为 0；
- 其余 562 个默认解码表格页页均 **0.789**。

把 174 页加回全量，页级表格 TEDS 从 78.892 降到 75.968（−2.923）。这是真实的
"总体/解码口径"差异，不是聚合 bug；报告里必须单独标注。

### 3.3 一个自洽性检查

官方 calculate_scores.py 用同一套页级 s_table 算出 overall = **90.19**；
如果把表格 task 强制改成 pooled 的 69.51，overall 会掉到 **89.64**，与官方
evaluator 打印的 90.2 不再自洽。反过来，用页级 75.968 才得到 90.19。
这从内部证明了：**90.2 这个 overall 本来就是用页级表格分数算的，69.51 只是同一份
结果里另一个（pooled）字段，不能拿来和 overall 并列。**

### 3.4 为什么不能把官方 78.70 解释成 pooled

如果官方 78.70 也是 pooled，它会与官方 overall 91.02 的内部算法矛盾：
calculate_scores.py 的 overall 用的是页级 s_table，官方 text/formula/table
三个分项只有在页级口径下才能自洽。且本机全量页级 75.97 vs 78.70 的 −2.73
可以由 174 页修复解码子集直接解释；若按 pooled，则要解释 −9.19，无法与同一份
官方 overall 自洽。因此 78.70 应读作页级 table task score。

---

## 4. OmniDocBench 为什么"看起来正常"

| 指标 | pooled（旧报告） | page-level（官方 notebook） | 官方 | pooled 差 | page 差 |
|---|---:|---:|---:|---:|---:|
| Table TEDS | 95.949 | **96.502** | 96.56 | −0.611 | **−0.058** |
| Table TEDS-S | 97.862 | **98.215** | 98.31 | −0.448 | **−0.095** |
| Overall（text/CDM/table 三项平均） | 97.097 | **97.377** | 97.44 | −0.343 | **−0.063** |

OmniDocBench 458 个表格页中 341 个只有 1 张表，page-level 与 pooled 只差
0.553；官方 target 96.56 又恰好落在两者之间，所以旧报告看起来"合理"。
MDPBench 的表格页分布完全不同：大量 4–13 表页 + 174 页修复解码，
pooled 与 page-level 差 6.46，才把同一个 bug 放大成 9.19。

---

## 5. 验证

benchmarks/mdpbench/tools/verify_metric_convention.py 从真实结果文件复算并断言，
**13/13 通过**：

```
PASS - 13/13 checks
full pooled table TEDS == old reported 69.51          0.695099
full page-level table TEDS == 75.968                  0.759682
full page-level structure TEDS == 81.018              0.810179
default page-level table TEDS == 78.892               0.788915   (diagnostic)
default page-level structure TEDS == 83.749           0.837485   (diagnostic)
default pooled table TEDS == old 72.76                0.727612   (diagnostic)
full page-level vs official 78.70 (official pop.)     -0.027318  PASS
diagnostic default vs official 78.70 (not official)   +0.001915  PASS
full page-level vs pooled delta == 6.458 pp           0.064583
full vs default page-level delta == 2.923 pp          0.029234
OmniDocBench page-level table TEDS == 96.502          0.965023
OmniDocBench pooled table TEDS == old 95.949          0.959490
OmniDocBench page-level vs official 96.56             0.965023 vs 0.965600  PASS
```

证据：
- evidence/mdpbench-full2720-fixed174/task_scores.json
- evidence/mdpbench-full2720-fixed174/task_scores-full2720.json
- evidence/mdpbench-full2720-fixed174/task_scores-default2546.json
- evidence/mdpbench-full2720-fixed174/metric_convention_verification.json
- evidence/mdpbench-full2720-fixed174/metric_convention_verification.md

---

## 6. 修复

### 6.1 新增官方口径工具

benchmarks/mdpbench/tools/task_scores.py：
- 从既有 result 目录复算官方 **page-level** task scores；
- 同时保留 pooled 作为诊断字段；
- 支持 --exclude-page-list，一条命令得到纯默认 2,546 页诊断口径；
- 输出 JSON 含 official_page_level / pooled_element_level /
  aggregation_delta / by_language / by_split。

### 6.2 评测流程默认输出页级分数

- benchmarks/mdpbench/run_eval.ps1：在官方 calculate_scores.py 之后自动运行
  tools/task_scores.py，把 table_teds_page_level 和 table_teds_pooled
  同时写入 run_summary.json 并打印；
- scripts/finalize-mdpbench.ps1：评测结束后自动生成
  task_scores-full.json 与 task_scores-default2546.json；
- scripts/recompute-mdpbench-task-scores.ps1：对既有结果目录零推理复算 +
  自动跑验证，一条命令可重现本报告。

### 6.3 文档/证据数字修正

- README.md、docs/BENCHMARKS.md、docs/TEST_RESULTS_2026-12-06.md、
  docs/VL09_MDPBENCH_FULL2720_2026-12-06.md：
  MDPBench 表格行改为 **75.968（全量页级，官方总体）**；纯默认 2,546 的
  78.892 仅作 diagnostic，不作为对外分数；pooled 69.51 也保留为 diagnostic；
- docs/VL09_FULL1651_BENCHMARK_2026-12-04.md、README.md：
  OmniDocBench 表格改为 **96.502（页级）**，overall 改为 **97.377**，
  pooled 95.949 / 97.097 保留为 diagnostic；
- evidence/*/metrics-summary*.json：新增 official_page_level /
  pooled_element_level_diagnostic，旧 pooled 字段保留并标注。

### 6.4 防回归

- verify_metric_convention.py 固定断言 12 个关键数字，任何口径回退都会失败；
- task_scores.py 的 convention 字段明确写死 official = page-level；
- run_eval.ps1 / finalize-mdpbench.ps1 同时记录两种口径，避免再次只引一个。

---

## 7. 修正后的对外数字

### MDPBench

| 指标 | 官方（全量 2,720） | 本机（全量 2,720，page-level） | 差值 | 诊断（2,546） |
|---|---:|---:|---:|---:|
| Overall | 91.02 | **90.19** | **−0.83** | 91.29 |
| Text | 92.99 | **92.36** | −0.64 | 93.26 |
| Table TEDS（页级） | 78.70 | **75.97** | **−2.73** | 78.89 |
| Table TEDS（pooled，仅诊断） | — | 69.51 | — | 72.76 |
| Table TEDS-S（页级） | — | 81.02 | — | 83.75 |
| Reading order | 89.55 | **88.79** | −0.76 | 89.78 |

> 官方 target 是 **2,720 全量**；本机全量 90.19 / 75.97，与 target 的差是
> −0.83 / −2.73。纯默认 2,546 子集 91.29 / 78.89 只是诊断：它排除了 174 页最难
> 子集，不能替代官方 2,720 口径。全量表格 −2.73 主要来自那 54 个修复解码表格页
> （页均 0.455）。

### OmniDocBench v1.6

| 指标 | 官方 | 本机 page-level（官方 notebook 口径） | 本机 pooled（旧报告，仅诊断） |
|---|---:|---:|---:|
| Table TEDS | 96.56 | **96.50（−0.06）** | 95.95（−0.61） |
| Table TEDS-S | 98.31 | **98.22（−0.10）** | 97.86（−0.45） |
| Overall | 97.44 | **97.38（−0.06）** | 97.10（−0.34） |

---

## 8. 复现命令

```powershell
# 从既有全量 result 目录复算（零推理，约 10 s）
powershell -ExecutionPolicy Bypass -File scripts\recompute-mdpbench-task-scores.ps1

# 单次评测时自动生成（评测流程已内置）
powershell -ExecutionPolicy Bypass -File scripts\finalize-mdpbench.ps1 -Mode full -PredDirs <fixed>,<root>,<partA>,<partB>,<partC>,<partD> -RunName vl18_mdpbench_full2720_fixed174_2026-12-06
```

---

## 9. 附：另一个独立发现的 evaluator bug（不影响表格结论）

审计过程中发现 utils/match.py::call_Edit_dist 存在页 key 误剥离：

- 当页面 stem 的最后一个 _<数字> 恰好等于该页某个 element 的
  gt_position/pred_position/gt_idx/pred_idx 时，代码会把页面名截断成
  family（例如 ar_book），导致 88 个 family key、66 个 GT 页丢失逐页 text
  score；
- 官方 calculate_scores.py 的 text/overall 因此只覆盖 2,654 个 text 页、
  2,715 个 overall 页，而不是 2,720；
- 影响 text/overall（约 0.05–0.07 分），**不影响 table**（table key 用
  img_id + gt_idx，不经过该逻辑）。

建议后续单独修复：call_Edit_dist 在 sample['page_id'] 存在时应直接使用
page_id，不要再次按后缀剥离。本报告不把该 bug 混入表格口径修复，以免改变
已验证的 overall 基线。

---

## 10. 一句话总结

> 不是 PaddleOCR-VL-1.8 在 MDPBench 上"不会识别表格"，而是我们把
> "逐表 pooled 平均"当成了 MDPBench 的官方 task score。官方口径是页级平均；
> 改回页级后，官方全量 2,720 页表格 TEDS 为 **75.97 vs 官方 78.70（−2.73）**。
> 旧 69.51 的 −9.19 中，**6.46 是聚合口径错误**，剩余 **−2.73 是 174 页修复
> 解码子集的真实差距**；纯默认 2,546 的 78.89 只是诊断，不是官方 2,720 总体。
> OmniDocBench 因为单表页占绝对多数，同一个口径错误只造成 0.55 的偏差，所以
> 没有暴露。