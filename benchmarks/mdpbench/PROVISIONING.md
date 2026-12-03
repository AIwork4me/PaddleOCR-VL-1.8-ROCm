# MDPBench 公开集 + 官方评测代码接入准备

> 状态：**已完成数据与代码 provisioning（2026-12-03）**，未运行任何模型推理。
> 工作根：`C:\Users\AMD\Desktop\paddleocr\mdpbench`（下称 `$ROOT`）
> 约束遵守：未安装/升级任何 Python 包，未改动 `omnidocbench-amd-windows` 内任何文件，
> 未下载 VLMEvalKit 的 9.5GB TSV，未下载私测集。

---

## 1. 目录结构

```
mdpbench/
├── provision.py                     # 幂等 provisioning 脚本（data / code / verify / all）
├── apply_code_patches.py            # 幂等源码补丁（让现有 venv 免安装即可跑非 CDM 评测）
├── patches/
│   └── 0001-lazy-imports-for-existing-venv.patch
├── README.md                       # 本文件
├── data/                           # HF 公开集快照（7.525 GB，2723 文件）
│   ├── MDPBench_public.json        # 72,958,585 B，2720 条 GT
│   ├── eval.yaml                   # split 定义（23 个 task id）
│   ├── README.md                   # 数据集卡（apache-2.0）
│   └── MDPBench_img_public/        # 2720 张图（7.452 GB）
├── code/
│   └── MultimodalOCR-5770b5c/      # GitHub 官方代码快照 @ 5770b5c9
│       ├── MDPBench/               # 官方评测代码（98 文件 / 2.05 MB，不含 demo_data）
│       │   ├── configs/end2end.yaml
│       │   ├── pdf_validation.py   # 评测入口
│       │   ├── dataset/ task/ metrics/ utils/ registry/
│       │   ├── metrics/cdm/        # CDM 公式评测（LaTeX 渲染 + 字符匹配）
│       │   ├── tools/calculate_scores.py
│       │   └── demo_data/          # 官方 demo（118 MB，仅示例，评测不需要）
│       ├── LICENSE.txt             # MIT
│       └── README_repo_root.md     # 仓库根 README
├── logs/                           # 下载/评测证据日志
│   ├── provision_data.log, provision_data_rerun.log
│   ├── smoke/                      # 6 页冒烟评测（GT 子集 + Gemini3 demo 预测 + 结果）
│   ├── cdm_smoke/                  # 复用 OmniDocBench CDM 模块的渲染验证产物
│   └── MultimodalOCR-5770b5c.tar.gz  # 代码归档（123,975,678 B）
└── manifests/
    ├── mdpbench_public_manifest.json  # HF 权威清单：2723 文件 path/size/sha256 + commit
    ├── code_commit.json               # 代码 commit + 235 文件清单
    ├── dataset_stats.json             # 语种/数字-拍摄/版面类别统计
    ├── data_download_report.json      # files_expected=2723, files_ok=2723, failed=[]
    └── verify_report.json             # full_hash_verified=true, problems=[]
```

---

## 2. 数据完整性结论（全部通过）

| 项目 | 期望 | 实测 | 结论 |
|---|---|---|---|
| 图片文件数 | 2720 | **2720** | ✅ |
| JSON 记录数 | 2720 | **2720** | ✅ |
| 根文件 | README.md + eval.yaml + MDPBench_public.json | 3 个全部存在 | ✅ |
| 文件总数 | 2723（2720 图 + 3 根文件） | **2723** | ✅ |
| 总字节 | — | **7,524,743,214 B（7.525 GB）**；图片 7,451,755,082 B（7.452 GB） | ✅ |
| 每文件 sha256 | manifest 内 2720 图 + JSON 全覆盖 | **2723/2723 全通过**（`verify --full-hash`，problems=[]） | ✅ |
| 语种 | 17 语种 × 160 页 | **17 × 160 = 2720** | ✅ |
| 数字/拍摄 | 680 / 2040 | **680 / 2040**（每语种 40 数字 + 120 拍摄） | ✅ |
| 目录干净 | 无 .part/临时文件 | `.part`=0，无 `.cache` 残留 | ✅ |

数据源与版本：

- HuggingFace dataset **Delores-Lin/MDPBench**（dataset，apache-2.0，非 gated），
  镜像 `HF_ENDPOINT=https://hf-mirror.com`；repo commit **`252df132fe1b418dbd5830515ef4b5a06fa7164f`**。
- 本机直连 `huggingface.co` 超时；`hf-mirror.com` 实测下载 **~8.4 MB/s**，7.45 GB 图片约 15 分钟完成。
- 根文件 sha256：

| 文件 | 字节 | sha256 |
|---|---|---|
| MDPBench_public.json | 72,958,585 | `9b5f0f233917f5ab6c83c55dd526f66c930414254079097477d2ec5572e450f3` |
| eval.yaml | 1,314 | `539139db6e7953b7cb3e09b5d211430b1131da71b20cb5421e506b4672c482ab` |
| README.md | 28,233 | `924e8feb729fea7ecce8296ad5502345dd44dc2868a4c944efcbfdda8075af5` |

> 验证复跑：`python provision.py verify --full-hash`（离线，只读，7.5GB 约 10–20s 完成）。
> 数据 stage 幂等复跑的 `data_download_report.json` 记录 files_ok=2723 / failed=[]，
> 复跑耗时 5.2s（全部命中 skip 分支，skip 分支同样逐文件校验 sha256）。

### 2.1 JSON 标注结构

`MDPBench_public.json` 是长度 2720 的 list，每页：

```json
{
  "page_info": {
    "image_path": "ar_newspaper_21_indoor_light_top_wrinkle.JPEG",
    "page_attribute": {"language": "Arabic"}
  },
  "layout_dets": [
    {"category_type": "text_block", "poly": [x0,y0,...], "order": 1,
     "attribute": {"text_language": "Arabic"}, "text": "...", "line_with_spans": []}
  ],
  "extra": {"relation": [{"source_anno_id": 77, "target_anno_id": 53, "relation_type": "truncated"}]}
}
```

- `page_attribute.language` 2720 页全有；`data_source / layout / special_issue` 仅 **320 页**
  （OmniDocBench 风格附加属性，其余页只有 language）。
- `layout_dets` 共 **67,132** 个元素，类别计数（元素数 / 出现页数）：
  text_block 40880/2604、title 9064/1968、figure 5740/1504、header 3312/1720、footer 2848/1724、
  figure_caption 1640/736、table 1104/616、equation_isolated 820/204、table_caption 616/328、
  text_mask 312/64、page_number 240/236、abandon 180/108、equation_caption 128/44、
  table_footnote 124/56、figure_footnote 64/40、page_footnote 44/40、
  equation_explanation 12/8、table_mask 4/4。
- `extra.relation` 给出跨块合并（truncated）关系，官方评测会据此合并被切断的文本块。

### 2.2 eval.yaml 的 split

`overall / digital / photographed / latin / de / en / es / fr / id / it / nl / pt / vi /
non_latin / ar / hi / jp / ko / ru / th / zh / zh_t / private`（共 23 个 task id；private 集不公开）。

### 2.3 数字/拍摄的判定规则（重要）

官方代码**不读 JSON 里的 is_digit 字段**，而是在 `dataset/end2end_dataset.py:195` 用文件名推断：

```python
is_digit = len([p for p in current_img_id.split("_") if p]) == 3
```

即 `ar_newspaper_21`（3 段）= 数字页；`ar_newspaper_21_indoor_light_top_wrinkle`（多段）= 拍摄页。
**因此预测文件名必须与 GT 图片主干名完全一致**，否则 digit/photo 分组与按页匹配都会错位。
实测文件名统计与 680/2040 完全吻合。

---

## 3. 官方代码（已获取并校验）

- 仓库：**Yuliang-Liu/MultimodalOCR**（MIT，GitHub），只取 `MDPBench/` 子目录。
- commit：**`5770b5c93855027207b3d6511f11d108853a18c3`**（2026-11-17T03:45:24Z，"Update README.md"）。
- 归档：`logs/MultimodalOCR-5770b5c.tar.gz`，123,975,678 B，
  sha256 `570012483e176487fdaf887c793ccab0e0fc6553e95367f5cd4da57dad538062`。
- 归档内容与 pinned commit 的 GitHub tree **逐文件（235/235）size 一致**（已用 GitHub API tree 校验）。
- 本地：`code/MultimodalOCR-5770b5c/MDPBench`：98 文件 / 2.05 MB（不含 demo_data）；
  `demo_data/` 另 118 MB（官方示例图 + 5 个 Gemini3 示例输出），评测不需要，但保留完整。
- 清单：`manifests/code_commit.json`（commit / 日期 / 本地路径 / 235 文件明细）。

关键文件：

| 文件 | 作用 |
|---|---|
| `pdf_validation.py` | 评测入口：读 YAML → 构建 dataset → 按 element 跑 metric → 写 `result/<save>_result/` |
| `configs/end2end.yaml` | 唯一官方配置模板（GT/预测路径、match_method、启用 metric） |
| `dataset/end2end_dataset.py` | GT 元素展开（含 truncated 合并）、预测 Markdown 解析、逐页 matched-element 构造 |
| `task/end2end_run_eval.py` | 按 All/digit/photo 分组跑 metric，写 per-page/per-group/per-attribute 结果 |
| `metrics/cal_metric.py` | Edit_dist / TEDS / CDM / BLEU / METEOR 注册与聚合 |
| `metrics/table_metric.py` | TEDS（apted + lxml） |
| `metrics/cdm_metric.py` + `metrics/cdm/` | CDM（LaTeX→PDF→彩色 PNG→bbox 匹配，需要 Node/LaTeX/ImageMagick） |
| `utils/extract.py` | `md_tex_filter`：Markdown → 文本块/公式/表格元素 |
| `utils/match_quick.py` | 默认匹配器（匈牙利匹配 + Levenshtein，含截断合并） |
| `tools/calculate_scores.py` | 汇总语言 / digit / photo / overall 分数表 |
| `scripts/batch_process_*.py` | 各模型推理适配脚本（本轮不跑） |

---

## 4. 评测流程（官方 standalone 路径）

1. **推理输出**：每张图一个 Markdown，文件名 = 图片主干名 + `.md`（如 `en_book_0.jpeg` → `en_book_0.md`），
   目录如 `$ROOT/predictions/<model>/`。内容为普通 Markdown：文本、`$$...$$` 公式、
   `<table>...</table>` HTML 表或 `\begin{tabular}` LaTeX 表均可。
2. **改配置**：复制 `code/MultimodalOCR-5770b5c/MDPBench/configs/end2end.yaml` 为本地配置，改：
   - `ground_truth.data_path` → `$ROOT/data/MDPBench_public.json`（绝对路径/正斜杠）
   - `prediction.data_path` → 预测目录绝对路径
   - 先跑非 CDM：把 `display_formula.metric` 里的 `CDM` 删掉；`match_method: quick_match` 保持默认。
3. **逐文件指标**（必须在 `MDPBench/` 目录下执行，代码是顶层包导入）：
   ```powershell
   $env:PYTHONUTF8='1'   # 必须；否则 CJK/JSON 会 UnicodeDecodeError
   Push-Location $ROOT\code\MultimodalOCR-5770b5c\MDPBench
   & $PY pdf_validation.py --config <本地配置.yaml>
   Pop-Location
   ```
   输出到 `MDPBench/result/<预测目录名>_result/`，含
   `*_metric_result.json`、`*_text_block_result.json`、`*_per_page_edit.json`、`*_per_table_TEDS.json` 等。
4. **汇总分数**：
   ```powershell
   & $PY MDPBench\tools\calculate_scores.py --result_folder MDPBench\result\<预测目录名>_result
   ```
   打印 Latin 9 语种、Non-Latin 8 语种（zh + zh_t）、All/Digit./Photo. 总表（0–100）。

### 指标口径（从源码核实）

- **Text / Reading order Edit_dist**：逐样本 Levenshtein `distance/max(len(gt),len(pred))`；
  页级为 `sum(edit)/sum(max(len))`，再对页取平均。Reading order 只对 order 序列算。
- **Table TEDS**：把 HTML 表规范化为树（apted），`1 - edit_distance / n_nodes`；逐表求分后页内平均。
- **Formula CDM**：GT/预测 LaTeX 分别渲染成彩色字符图，Hungarian + RANSAC 匹配字符 bbox，
  `F1 = 2*matched/(len(gt_boxes)+len(pred_boxes))`；页内多样本平均。
- **Overall（scheme2）**：每页在"该页实际出现的任务"（text/formula/table）上等权平均，
  再对所有页取平均；`calculate_scores.py` 再按语言前缀、digit/photo 分组。
- 原始 metric 值为 0–1；`calculate_scores.py` 打印时 ×100 保留 1 位。

### 冒烟验证（已做，6 页）

用 `MDPBench_public.json` 中 6 页 GT + 官方 demo 里的 Gemini3 预测 Markdown 跑通：
`pdf_validation.py` exit 0，生成 `result/preds_result/`；`calculate_scores.py` 输出
`Overall All 86.2 / Digit. 94.1 / Photo. 84.6` 等（仅证明管线可跑，**不是正式分数**）。
证据：`logs/smoke/`（配置、GT 子集、预测、`score_nostub.log`；官方 `result/preds_result/` 产物已移出代码目录存到 `logs/smoke/result/`，保持 vendored 代码树干净）。

---

## 5. 依赖缺口与使用建议

### 5.1 Python

官方 `MDPBench/requirements.txt` vs 现有共享 venv
（`C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows\.venv`，Python 3.11.18）：
**该 venv 禁止改动**，下表仅用于评估缺口，未安装任何包。

| 包 | 官方 pin | 现有 venv | 评测是否必需 |
|---|---|---|---|
| PyYAML | 6.0.3 | 6.0.3 ✅ | 是（读配置） |
| numpy | <2.0.0 | 2.4.6 ⚠️版本超前 | 是（smoke 正常） |
| pandas | 2.0.3 | 3.0.5 ⚠️ | 是（Edit_dist 聚合，smoke 正常） |
| Pillow | 12.1.1 | 12.3.0 ✅ | 是（CDM/图处理） |
| lxml | 6.0.2 | 6.1.1 ✅ | 是（TEDS） |
| python_Levenshtein | 0.27.3 | 0.27.3 ✅ | 是 |
| apted | 未 pin | 已装 ✅ | 是（TEDS） |
| evaluate | 0.4.6 | 0.4.6 ✅ | 是（BLEU/METEOR，默认不用） |
| scipy | 未 pin | 1.17.1 ✅ | 是（匹配） |
| matplotlib / tabulate / tqdm / loguru / func_timeout / pylatexenc | 各 pin | 版本接近 ✅ | 是 |
| **mmeval** | 列出（无版本） | **缺失** | 否（仅 detection 路径）→ 已惰性化 |
| **scikit-image** | 列出 | **缺失** | 仅 CDM → 已惰性化 |
| opencv-python-headless | <4.10 | 缺失 | 否（推理脚本用，评测不用） |
| notebook | 列表 | 缺失 | 否（只用于生成表格 notebook） |
| **beautifulsoup4** | **未列出** | 已装 ✅ | 是（`utils/extract.py` 隐式依赖！官方 requirements 漏写） |

结论（已实测）：**不装任何包即可用现有 venv 跑 Edit_dist + TEDS + reading_order** ——
只需 `python apply_code_patches.py` 把两个"import 即触发"的可选依赖改为惰性导入
（`mmeval`、`scikit-image`），见第 6 节。smoke 在无 stub、无安装条件下 exit 0。

若要跑 **CDM**（公式分）或使用官方完整 requirements 的可复现环境，建议后续新建独立
`$ROOT/.venv`（Python 3.11）装官方 requirements（必要时放宽 numpy/pandas pin），
**不要**装进共享 OmniDocBench venv。

### 5.2 系统依赖（CDM 才有）

| 工具 | 现状 | 说明 |
|---|---|---|
| TeX Live（`pdflatex`/`xelatex`） | ✅ 已装 `C:\Users\AMD\texlive\2026` | OmniDocBench 原生 Windows CDM 用的就是它 |
| Ghostscript | ✅ TeX Live 自带 `tlpkg\tlgs\bin\gswin64c.exe` | 与 ODB windows-cdm 补丁配套 |
| ImageMagick 7（`magick`） | ✅ 便携版 `cdm-tools\imagemagick\magick.exe`（未入 PATH） | 彩图渲染必需（IM6 会把彩色公式压成灰度） |
| Node.js ≥16 | ❌ 缺失 | 官方 MDPBench CDM 的 `tokenize_latex` 走 `node preprocess_formula.js` |
| xeCJK 宏包 | ❌ 未装（`kpsewhich xeCJK.sty` 失败；TeX Live 有 Fandol CJK OTF 字体） | 官方模板 `\usepackage{xeCJK}` + `Source Han Sans SC` |
| Source Han Sans SC 字体 | ❌ 缺失 | 官方 CDM 模板写死该字体 |
| 共享 venv scikit-image | ❌ 缺失 | CDM 的 RANSAC 匹配需要 |

### 5.3 下载层已知坑（provision.py 已内置处理）

1. 直连 huggingface.co 超时 → 必须 `HF_ENDPOINT=https://hf-mirror.com`。
2. 该数据集是 **Xet 存储**：`hf_hub`/snapshot_download 因 hf-mirror 302 到
   `cas-bridge.xethub.hf.co`（跨域）而报 `Distant resource does not seem to be on huggingface.co`。
   → provision.py 用 HfApi 取权威清单（path/size/sha256），**用 curl 拉文件**（跟随 302、支持 Range 断点续传）。
3. hf-mirror 对非 LFS 小文件（README.md / eval.yaml）的 `/resolve/` 偶发 **503** → 改用 `/raw/main/`（已验证 200）。
4. 个别大文件（`zh-CHT_newspaper_15.jpg` 42.8 MB）在 pinned
   `/resolve/<commit-sha>/` 上**卡死**（90s 只下 28MB），`/resolve/main/` 12.7s 完成
   → provision.py 优先 main + `--speed-limit 100K --speed-time 60` 主动掐断停滞重试。
5. 未下载：ModelScope 镜像、`MDPBench-VLMEvalKit`（lmms-eval 用 9.5GB TSV）、私测集。

---

## 6. 与现有 eval-infra 的复用点 / 冲突点

现有基础设施：`omnidocbench-amd-windows/eval-infra/`
（OmniDocBench 代码 + 数据集、原生 Windows CDM 工具链 + `windows-cdm.patch`、`03-scoring/score.ps1`）。
**未改动其中任何文件**，以下为可复用资产与差异分析。

### 复用点

| 资产 | 用法 |
|---|---|
| 共享 venv（Python 3.11） | 打 2 处惰性导入补丁后，直接跑非 CDM 全流程（已 smoke 验证） |
| TeX Live 2026 + ImageMagick 7 + TL tlgs Ghostscript | 可支撑 MDPBench 的公式渲染；把 `texlive\2026\bin\windows`、`cdm-tools\imagemagick` 前置到 PATH 即可 |
| ODB `windows-cdm.patch` 思路 | 已实测：**OmniDocBench 新版 CDM 模块**（pdflatex + CJK 宏包 + python 版 tokenize，无 Node 依赖）在本机原生 Windows 上成功渲染 ASCII 与 CJK 公式（生成 bbox jsonl + PNG，见 `logs/cdm_smoke/`）。MDPBench 的 `metrics/cdm/modules/*` 与 ODB 新版接口一致（`latex2bbox_color(input_arg)`、`visual_matcher`），可**换用 ODB 已打补丁的 CDM modules** 来跑 MDPBench 公式分，从而绕开 Node/xeCJK/SourceHanSans/长路径问题（待正式联调） |
| `03-scoring/score.ps1` 模式 | "渲染配置模板 → 设 PYTHONUTF8=1 → cwd 到代码目录 → 跑 pdf_validation.py → 校验 metric_result.json" 的包装模式可直接照搬为 MDPBench 的 `score_mdpbench.ps1` |

### 冲突/风险点（接入时必须处理）

1. **导入即触发可选依赖**：`dataset/detection_dataset.py` 顶层 import mmeval；
   `metrics/cal_metric.py` 顶层 import cdm_metric（→ scikit-image）。共享 venv 两个都没有，
   `import dataset` 直接失败。→ 已提供 `apply_code_patches.py`（惰性化，幂等）修复。
2. **数据集/GT schema 完全不同**：MDPBench 是 2720 页、`page_info.image_path + page_attribute.language`、
   `layout_dets[].category_type`；OmniDocBench v1.6 是 1651 页、`page_attribute.language/subset`。
   两者**页面主干名 0 重叠**（已实测 2720 vs 1651，交集 0），因此**不能复用 OmniDocBench 已有的
   VL18/PaddleOCR 预测**，MDPBench 必须单独推理（后续任务）。
3. **工作目录/相对路径**：官方代码用顶层包导入（`import dataset`），必须 `cd MDPBench` 再运行；
   `configs/end2end.yaml` 默认 GT 路径 `MDPBench_dataset/MDPBench_public.json`，与本地 `data/` 不一致，需改；
   `result/` 输出在代码目录下（可接受）且 `save_name` 由预测目录 basename 决定。
4. **默认配置启用了 CDM**：`display_formula.metric` 含 CDM，CDM 环境未就绪时必须先移除，否则整页公式样本会因 ImportError/渲染失败而崩。
5. **CDM 工具链差异**：官方 MDPBench CDM = xelatex + xeCJK + Source Han Sans SC + Node；
   本机已有的是 pdflatex + CJK/gkai（ODB 方案）。两条路径不可混用；建议走第 6 节"换 ODB CDM modules"方案，
   或后续安装 Node 便携版 + Source Han Sans SC（OSFONTDIR 指向字体目录）+ `tlmgr install xecjk`。
6. **Windows 细节**：`PYTHONUTF8=1` 必须；官方 CDM 的临时文件名由完整输出路径拼接，
   在 Windows 易超 `MAX_PATH`（ODB 版已用 `_safe_temp_prefix` 修复，又一个换用 ODB modules 的理由）；
   CDM 的 `ProcessPoolExecutor(max_workers=32)` 在 Windows spawn 模式下需留意可 pickle 性。
7. **版本 pin 冲突**：requirements 的 numpy<2/pandas==2.0.3/matplotlib==3.7.5 与共享 venv（numpy 2.4.6/pandas 3.0.5/matplotlib 3.11.1）不符。
   非 CDM 路径 smoke 实测兼容；若后续建独立 venv 再按官方 pin 安装，二者不要互相污染。

---

## 7. 复现命令（幂等）

```powershell
$PY = 'C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows\.venv\Scripts\python.exe'
Set-Location 'C:\Users\AMD\Desktop\paddleocr\mdpbench'
$env:HF_ENDPOINT = 'https://hf-mirror.com'

# 1) 数据 + 代码 + 校验（断点续传；已完成的文件按 size+sha256 跳过）
& $PY provision.py all --workers 16

# 2) 应用源码补丁（仅首次生效，重复运行是 no-op；让现有 venv 免安装跑非 CDM 评测）
& $PY apply_code_patches.py

# 3) 全量 sha256 校验（离线只读，输出 manifests/verify_report.json）
& $PY provision.py verify --full-hash

# 4) 单独重跑某阶段
& $PY provision.py data --workers 16
& $PY provision.py code
& $PY provision.py verify
```

- 幂等性：所有下载先写 `<file>.part`、校验 size+sha256 后原子改名为正式文件；复跑时命中
  skip 分支并重新校验 sha256（实测 2723 文件 5.2s 全部跳过）。
- 产物清单：`manifests/` 下 5 个 JSON 即本轮验收证据。
- 下一步（未做，留给接入任务）：用 MDPBench 图片跑模型推理 → 按第 4 节流程评分；
  先跑 Edit_dist/TEDS/reading_order，CDM 走第 6 节复用方案。

---

## 8. 本轮产出清单

| 产物 | 位置 |
|---|---|
| 公开数据集（2720 图 + JSON + eval.yaml + README） | `data/`（7.525 GB，2723 文件，全 sha256 校验） |
| 官方代码快照 @5770b5c9（MIT） | `code/MultimodalOCR-5770b5c/`（含 demo_data） |
| 幂等 provisioning 脚本 | `provision.py`（data/code/verify/all） |
| 源码补丁 + 幂等应用脚本 | `patches/0001-*.patch`、`apply_code_patches.py` |
| 数据/代码/校验清单 | `manifests/*.json` |
| 冒烟评测与 CDM 渲染证据 | `logs/smoke/`、`logs/cdm_smoke/` |
| 下载/复跑日志 | `logs/provision_data*.log` |
