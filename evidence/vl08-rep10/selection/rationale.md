# VL08 固定+代表性 10 页选择说明（推理前预注册）

本目录下的 pages.txt / selection.json / rationale.md / sha256sums.txt 均在推理开始前生成；
页面集完全由下述固定规则决定，未参考任何模型预测或分数。

## 规则

- 固定盐值：VL08-rep10/v1
- 排序键：sha256(SALT + '|' + image_stem), hex ascending; per-cell min, tiebreak stem
- 分层配额：equation_hard 2 页、table_hard 2 页、layout_hard 2 页、v1.5 4 页（覆盖简中/中英混/英文 + 多栏/复杂版式）
- 硬子集内两页要求 data_source 不同；v1.5 的 4 页按固定覆盖单元 D1-D4 各取 1 页
- 实质内容门（预注册）：硬子集页 GT 内容 >= 200 字符且布局框 >= 8；v1.5 页 GT 内容 >= 500 字符且布局框 >= 8，保证每页对四项指标都有非平凡样本
- 排除页：仅排除先前审计中实测 >9 分钟无结果的病态页（见 selection.json exclusion_reason）

## 逐页

| # | 层 | 位置 | 图像 | subset | language | layout | data_source | 框数 | GT字符 | 表区 | 公式区 | rank sha256(前12) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | equation_hard | A1 | page-9cca07f9-2e06-4da7-b4f4-496c6e305543.png | equation_hard | english | single_column | book | 24 | 4287 | 0 | 12 | 02cd681452e1 |
| 2 | equation_hard | A2 | page-8524b54d-6372-4f9e-a662-5254349cfda3.png | equation_hard | english | single_column | academic_literature | 30 | 4672 | 0 | 22 | 049310f2325c |
| 3 | table_hard | B1 | page-bf3685a0-f0ea-46a7-bb99-1526da8f8077.png | table_hard | simplified_chinese | single_column | research_report | 17 | 3008 | 2 | 0 | 02953197d6ac |
| 4 | table_hard | B2 | page-1955f827-fb35-4806-b3a4-463d9e0d6cc8.png | table_hard | english | single_column | academic_literature | 8 | 3727 | 1 | 0 | 1002be1d54e3 |
| 5 | layout_hard | C1 | page-014f6999-c15c-41e8-8d06-47d7523fe352.png | layout_hard | simplified_chinese | other_layout | colorful_textbook | 17 | 268 | 0 | 0 | 067c2f2b2302 |
| 6 | layout_hard | C2 | page-b13fef06-6ae9-4b2d-a948-0340e03f97ce.png | layout_hard | simplified_chinese | single_column | book | 17 | 757 | 0 | 2 | 070227441f30 |
| 7 | v1.5 | D1 | yanbaor2_f832cad1f46c067198e9df95ae7b150213f16805037c1a5725e72245010d3e97.pdf_3.jpg | v1.5 | en_ch_mixed | 1andmore_column | book | 18 | 1696 | 0 | 0 | 029112e23045 |
| 8 | v1.5 | D2 | jiaocaineedrop_55196913.pdf_0.jpg | v1.5 | simplified_chinese | double_column | exam_paper | 23 | 2397 | 1 | 0 | 01712e70a628 |
| 9 | v1.5 | D3 | docstructbench_llm-raw-scihub-o.O-j.1445-2197.2003.02751.x.pdf_3.jpg | v1.5 | english | double_column | academic_literature | 18 | 3825 | 0 | 0 | 0143b4b40224 |
| 10 | v1.5 | D4 | newspaper_401c73055b88a62c479edd3d490cea8a_1.jpg | v1.5 | simplified_chinese | other_layout | newspaper | 95 | 6446 | 0 | 0 | 0139131307b2 |

## 覆盖检查

- subset 计数：{"equation_hard": 2, "table_hard": 2, "layout_hard": 2, "v1.5": 4}
- 语言：en_ch_mixed, english, simplified_chinese
- 版式：1andmore_column, double_column, other_layout, single_column（多栏页 3 页）
- 数据来源（6 种）：academic_literature, book, colorful_textbook, exam_paper, newspaper, research_report
- GT 表区总数：4；GT 公式区总数：36

## 设计意图

- 2 页 equation_hard 保证 display_formula 有 GT 样本 -> Formula CDM 可评（并非全为 0）。
- 2 页 table_hard 保证 table 有 GT 样本 -> Table TEDS 可评。
- 2 页 layout_hard 覆盖复杂/缺陷版式 -> 阅读顺序与文本鲁棒性。
- 4 页 v1.5 覆盖简中、中英混、英文、多栏与复杂版式，避免旧 smoke 只含 PPT 英文单栏的偏差。
- 选择基于 sha256 排序而非人工挑页，任何人可按 salt 重算得到同一页集。

## 完整性

- pages.txt sha256：fc7efd61d274942d9456190b1139b73ace2d38404117c999189c8cd6158ebeac
- rationale.md sha256：None
- GT 子集 OmniDocBench_vl18_smoke_rep10.json sha256：641b8e5a176727c9fa154ed9d67887d3931d0b9785570357d45564193e21b68b
- 全量 manifest sha256：a45cd84b04ad8b793e775089640e6b681209abea33ead54c1828ddca35fae496
- 每页图像 sha256 见 sha256sums.txt 与 selection.json.pages[].sha256。
