# MDPBench 评测环境（已就绪）

> 状态：**2026-12-03 完成**。独立 venv、non-CDM 端到端复核、Windows 原生 CDM（路线 a）均已实测通过。
> 工作根：C:\Users\AMD\Desktop\paddleocr\mdpbench（下称 $ROOT）。本任务**未跑任何 VL-1.8 推理**，GPU 未被占用。
> 所有改动只在 $ROOT 内；未修改 omnidocbench-amd-windows 与 PaddleOCR-VL-1.8-ROCm 仓库文件
> （只读取了 OmniDocBench 的 CDM 源码作 vendoring；详见第 5 节）。
>
> 证据索引：manifests/eval_ready_manifest.json（含所有路径 + sha256 + 期望/实测分数）。
> 旧的 provisioning 说明见 README.md；本文件是评测执行手册。

---

## 0. 一句话结论

用 $ROOT\.venv-mdpbench（Python 3.11.18，148 包，pip check 全兼容）即可跑官方 MDPBench 评测：

1. **non-CDM**（Text/Reading-order Edit_dist + Table TEDS）：6 页官方 demo 预测复核结果与旧 smoke **完全一致**
   （Overall All 86.2 / Digit. 94.1 / Photo. 84.6）。
2. **CDM**（公式）：走路线 a —— 把 OmniDocBench 已打 Windows 补丁的 CDM 模块 vendoring 进 $ROOT\vendor，
   通过桥接文件替换 MDPBench 的 metrics/cdm_metric.py。**不需要 Node.js / xeCJK / Source Han Sans**，
   沿用本机 pdflatex + CJK(gkai) + ImageMagick 7 + TeX Live 自带 Ghostscript。
   4 个真实公式样本：相同公式 F1=1.000（含中文公式），改动一 token 后 F1=0.833/0.947（均 <1）。
3. 一条命令入口：run_eval.ps1（模式 nocdm / cdm / full），配置模板在 configs/。

---

## 1. 目录与新增产物

~~~
mdpbench/
├── .venv-mdpbench/                  # 独立 Python 3.11 venv（本任务新建，勿装进 ODB venv）
├── run_eval.ps1                     # 评测驱动（nocdm / cdm / full 三种模式）
├── configs/
│   ├── eval_nocdm.yaml.template     # 非 CDM 四项中的三项（Edit_dist×3 + TEDS）
│   ├── eval_cdm.yaml.template       # 仅公式 CDM（用于 CDM 验证）
│   └── eval_full.yaml.template      # 官方四项全量（含 CDM）
├── apply_cdm_patch.py               # 幂等安装/检查/回滚 CDM 桥接（--check / --revert）
├── cdm_support/cdm_metric_bridge.py # 替换 MDPBench metrics/cdm_metric.py 的桥接实现
├── vendor/
│   ├── omnidocbench_cdm/            # vendored OmniDocBench Windows 版 CDM（Apache-2.0）
│   ├── ATTRIBUTION.md               # 来源、commit、patch sha256、改动说明
│   └── LICENSE                      # Apache-2.0
├── tools/
│   ├── build_cdm_validation_set.py  # 从官方 public GT 生成 4 样本 CDM 验证集
│   ├── check_cdm_validation.py      # 校验 CDM 管线结果（same F1>=0.99 / near 0<F1<1）
│   ├── collect_venv_manifest.py     # 生成 freeze + 关键版本 + pip check 清单
│   └── collect_eval_ready_manifest.py # 汇总 eval_ready_manifest.json
├── manifests/
│   ├── venv_mdpbench_freeze.txt     # pip freeze（148 包，sha256 28b176fe…）
│   ├── venv_mdpbench_key_versions.json
│   └── eval_ready_manifest.json     # 本任务证据总索引
└── logs/eval_ready/
    ├── venv_summary.txt             # venv 版本 / pip check 汇总
    ├── nocdm/                       # 6 页复核输入集（gt_mini.json + preds/）
    ├── cdm/                         # 4 样本 CDM 验证集 + 直接模块测试日志
    └── runs/
        ├── nocdm_6page_final/       # non-CDM 复核证据（run_summary/logs/result）
        ├── cdm_4sample_final/       # CDM 管线验证证据
        └── full_4sample_final/      # full 模式冒烟证据
~~~

官方代码未改逻辑，只做了两类**已文档化、可回滚**的文本补丁：
- 0001（已有）：mmeval / scikit-image 惰性导入——新 venv 已装这两个包，补丁保留但不再必要；
- 0002（本任务）：metrics/cdm_metric.py 换成 CDM 桥接 + cal_metric.py 的 CDM worker 数可配置。
  原始 cdm_metric.py 备份在 patches/backup/cdm_metric.orig.py，可 apply_cdm_patch.py --revert 还原。

---

## 2. Python 环境（venv）

### 2.1 事实

| 项目 | 值 |
|---|---|
| 路径 | $ROOT\.venv-mdpbench |
| Python | 3.11.18（uv 管理的 cpython-3.11.18-windows-x86_64-none） |
| uv | 0.13.12（C:\Users\AMD\AppData\Local\Microsoft\WinGet\Links\uv.exe） |
| 包数 | 148（官方 requirements + beautifulsoup4 + scikit-image，再放宽 3 个 pin） |
| pip check | 通过：All installed packages are compatible |
| freeze | manifests/venv_mdpbench_freeze.txt（sha256 28b176fe4888abd46f6782333874b08eac9504010d6896c0fa047a30dc181287） |
| 关键版本 | numpy 2.4.6 / pandas 3.0.5 / scipy 1.17.1 / scikit-image 0.26.0 / Pillow 12.1.1 / lxml 6.0.2 / matplotlib 3.11.1 / PyYAML 6.0.3 / python-Levenshtein 0.27.3 / apted 1.0.3 / beautifulsoup4 4.15.0 / evaluate 0.4.6 / datasets 5.2.0 / pyarrow 26.0.1 / mmeval 0.2.1 / pylatexenc 2.10 / opencv-python-headless 4.9.0.80 |

### 2.2 精确重建命令

~~~powershell
$ROOT = 'C:\Users\AMD\Desktop\paddleocr\mdpbench'
$UV   = 'C:\Users\AMD\AppData\Local\Microsoft\WinGet\Links\uv.exe'
Set-Location $ROOT

& $UV venv --python 3.11.18 .venv-mdpbench
& $UV pip install --python "$ROOT\.venv-mdpbench\Scripts\python.exe" -r "$ROOT\code\MultimodalOCR-5770b5c\MDPBench\requirements.txt" beautifulsoup4 scikit-image
& $UV pip install --python "$ROOT\.venv-mdpbench\Scripts\python.exe" "numpy==2.4.6" "pandas==3.0.5" "matplotlib==3.11.1" "pyarrow>=20"
& "$ROOT\.venv-mdpbench\Scripts\python.exe" "$ROOT\tools\collect_venv_manifest.py"
~~~

### 2.3 与官方 requirements 的偏差（重要）

官方 requirements 写 numpy<2.0.0、pandas==2.0.3、matplotlib==3.7.5，但**这套 pin 在当前依赖链下无解**：

- evaluate 0.4.6 -> datasets 5.2.0 -> pyarrow 26.0.1；pyarrow 26 在 import 时硬性要求 NumPy >= 2
  （报错 "pyarrow requires NumPy 2.0 or newer, found 1.26.4"），而 datasets 5.2 又无法用 pyarrow 16。
- 因此按任务允许的"必要时放宽 numpy<2/pandas pin"，把 numpy/pandas/matplotlib 放宽为
  **numpy 2.4.6 / pandas 3.0.5 / matplotlib 3.11.1**。注意：这正是旧 6 页 smoke 所用
  OmniDocBench venv 的版本组合，复核结果逐位一致（见第 6 节），可放心使用。
- opencv-python-headless 仍保留官方 pin 4.9.0.80。它在 NumPy 2 下 import cv2 会失败，但**评测链路不 import cv2**
  （只有推理适配脚本用），不影响评分；如需 cv2 可自行升级到 >=4.10。
- 未安装/升级任何东西到 omnidocbench-amd-windows\.venv。

---

## 3. 系统依赖（仅 CDM 需要；本机均已存在，本任务未新装）

| 依赖 | 路径 | 用途 |
|---|---|---|
| TeX Live 2026 | C:\Users\AMD\texlive\2026\bin\windows（pdflatex.exe / kpsewhich.exe） | 公式编译；CJK.sty 与 c70gkai.fd 已随 TeX Live 安装 |
| CJK 宏包 + gkai 字体 | TeX Live 自带（kpsewhich CJK.sty 返回 texmf-dist\tex\latex\cjk\texinput\CJK.sty） | 中文公式渲染（环境变量 CDM_CJK_FONT=gkai） |
| Ghostscript（TeX Live tlgs） | C:\Users\AMD\texlive\2026\tlpkg\tlgs\bin\gswin64c.exe | ImageMagick 读 PDF 时调用；texlive_env.build_tex_env 会自动把它加入 PATH 并设置 GS_LIB |
| ImageMagick 7 | C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick\magick.exe | PDF -> 彩色 PNG（IM6 会丢色，必须 IM7） |

**不需要**：Node.js、xeCJK 宏包、Source Han Sans SC 字体（走路线 a 后全部绕开）。

run_eval.ps1 在 CDM 模式下会自动设置：
- PATH 前置 magick 目录与 texlive\2026\bin\windows
- CDM_TEXLIVE_ROOT=C:\Users\AMD\texlive\2026
- CDM_TEXLIVE_BIN=C:\Users\AMD\texlive\2026\bin\windows
- CDM_CJK_FONT=gkai
- MDPBENCH_CDM_WORKERS=8（CDM 进程数，Windows spawn 友好；官方默认 32 在 Windows 上会启动 32 个解释器）
- PYTHONUTF8=1（必须）

---

## 4. 官方代码与配置模板

- 官方代码：$ROOT\code\MultimodalOCR-5770b5c\MDPBench（commit 5770b5c93855027207b3d6511f11d108853a18c3，MIT）。
- 入口：pdf_validation.py（必须 **cd 到 MDPBench 目录** 运行，代码使用顶层包 import）。
- 汇总：tools\calculate_scores.py；它按 **result 文件夹名** 反推文件前缀，所以 result 目录名必须保持
  <预测目录名>_result（run_eval.ps1 已自动处理）。
- 配置模板（由 run_eval.ps1 替换 __GT_PATH__ / __PRED_DIR__ 占位符）：
  - configs/eval_nocdm.yaml.template —— 不含 CDM
  - configs/eval_cdm.yaml.template —— 只算公式 CDM（验证用）
  - configs/eval_full.yaml.template —— 官方四项全量（含 CDM；生产用这个）
  - 模板里的 GT 占位默认指向 data/MDPBench_public.json（2720 页）；prediction 为占位。
  - 语言/分组过滤可用模板中注释掉的 filter 段（按 page_attribute 精确匹配）。

---

## 5. CDM 路线 a：复用 OmniDocBench Windows 原生 CDM

### 5.1 为什么

官方 MDPBench CDM 依赖 xelatex + xeCJK + Source Han Sans SC + Node.js（preprocess_formula.js），
本机缺 Node/xeCJK/SourceHan。而 OmniDocBench fork（omnidocbench-amd-windows）已用 windows-cdm.patch
把 CDM 改造成 pdflatex + CJK/gkai + 纯 Python tokenizer，并在本机实测 F1=1.0。
本任务把这套已打补丁的 CDM 包 vendoring 到 $ROOT\vendor\omnidocbench_cdm（Apache-2.0），
通过桥接适配回 MDPBench 的 metrics 接口，从而"零系统新装"跑通公式评分。

### 5.2 接入方式（全部在 mdpbench/ 内）

1. vendor：从 ODB 工作树 src\metrics\cdm 原样复制 19 个源文件（去掉 __pycache__）。
   来源 commit c3e100b386d59b4ba1497786fb99b75220947c40，配套 patch sha256
   E3F4B6AC5918F1400A2F7B993D94B79E19F305EFC3E0E05FE3119B558CAD1F41（见 vendor/ATTRIBUTION.md）。
2. 桥接：cdm_support/cdm_metric_bridge.py 保持官方接口
   CDM(output_root).evaluate(gt_latex, pred_latex, img_id) -> {recall, precision, F1_score}，
   内部调用 omnidocbench_cdm.cdm_metrics()；会剥离 $$…$$ / \[…\] / \(…\) / $…$ 定界符；
   异常按官方语义返回 0。
3. 安装：apply_cdm_patch.py 幂等执行：
   - 备份原始 metrics/cdm_metric.py 到 patches/backup/cdm_metric.orig.py，写入桥接；
   - 把 cal_metric.py 的 CDM ProcessPoolExecutor 默认 worker 数 32 改为读 MDPBENCH_CDM_WORKERS（默认 8）；
   - 状态检查：apply_cdm_patch.py --check（未安装时 exit 1；run_eval.ps1 在 cdm/full 模式会先检查）；
   - 回滚：apply_cdm_patch.py --revert。
4. 验证后未修改 vendor 文件本身。

### 5.3 与官方 CDM 的差异（报告口径需注明）

| 官方 MDPBench CDM | 本实现（路线 a） |
|---|---|
| xelatex + xeCJK + Source Han Sans SC | pdflatex + CJK 宏包 + gkai |
| Node.js preprocess_formula.js（KaTeX） | 纯 Python pylatexenc -> KaTeX 归一化 tokenizer |
| scikit-image RANSAC | vendored modules/ransac.py |
| POSIX 临时路径/bash 重定向 | Windows 安全临时前缀 + TeX Live tlgs Ghostscript |

因此 CDM 的绝对分数与官方 leaderboard（Node/xelatex 渲染）**可能有细微差异**；本机口径应写成
"MDPBench public split，官方 evaluator，Windows-native CDM backend（OmniDocBench v1.6 CDM）"。
另外 ODB 管线中的 sanitize_formula_for_cdm（矩阵/array 公式修补）未应用，复杂矩阵公式可能偏低，
属于已知残余风险（见第 9 节）。

---

## 6. 验证结果（全部可复跑）

### 6.1 non-CDM 6 页复核（与旧 smoke 完全一致）

预测：官方 demo 的 Gemini3-pro-preview 6 页（4×ar_newspaper_21 + 2×fr_magazine_25）；
GT：用同样的 6 个 image_path 从 data/MDPBench_public.json 重新抽取（与 demo GT 逐字段一致）。
运行：run_eval.ps1 -Mode nocdm（新 venv）。日志/结果：logs/eval_ready/runs/nocdm_6page_final。

| 指标 | 旧 smoke（共享 ODB venv） | 新 venv 复核 | 结论 |
|---|---|---|---|
| Overall All | 86.2 | **86.2** | 一致 |
| Overall Digit. | 94.1 | **94.1** | 一致 |
| Overall Photo. | 84.6 | **84.6** | 一致 |
| FR | 91.7 | 91.7 | 一致 |
| AR | 83.4 | 83.4 | 一致 |

（6 页只是管线冒烟，不是正式分数；duration 8.1 s。）

### 6.2 CDM 直接模块测试（桥接 + 渲染环境自检）

日志：logs/eval_ready/cdm/direct_module_cdm_test.log

| case | 说明 | F1 |
|---|---|---|
| same_ascii | x^{2}+y^{2}=1 相同 | **1.000** |
| near_ascii | x^{2} 改 x^{3} | **0.857**（<1） |
| same_frac_delims | 同一分式，GT 用 $…$、pred 用 \[…\]（不同定界符） | **1.000** |
| same_cjk | \text{中文}+\frac{1}{2}=x 相同 | **1.000**（CJK 渲染可用） |

### 6.3 CDM 管线验证（走官方 pdf_validation.py 的 CDM metric）

验证集由 tools/build_cdm_validation_set.py 从官方 public GT 生成（4 个真实公式；2 个 digit 页 + 2 个 photo 页）：
logs/eval_ready/cdm/gt_cdm_mini.json、case_metadata.json、preds_cdm/。
运行：run_eval.ps1 -Mode cdm；校验：tools/check_cdm_validation.py。
日志/结果：logs/eval_ready/runs/cdm_4sample_final（另有 full 模式同结果：runs/full_4sample_final）。

| case | 页面 | 预期 | 实测 F1 | 判定 |
|---|---|---|---|---|
| en_same | en_paper_11.jpg | 相同 -> F1≈1 | **1.000** | PASS |
| en_near | en_paper_11_indoor_light_down.JPEG | 改下标 K1->K2 -> F1<1 | **0.833** | PASS |
| zh_cjk_same | zh_textbook_30_indoor_light_oblique.JPEG | 真实中文公式相同 -> F1≈1 | **1.000** | PASS |
| zh_near | zh_exampaper_33.jpg | 2022->2023 -> F1<1 | **0.947** | PASS |

分组 CDM（官方 metric_result.json 口径，原始 0–1）：
All 0.9450、Digit. 0.9735、Photo. 0.9165。
（这是 4 个样本的验证值，仅证明 CDM 管线/渲染/匹配正确，不是模型分数。）

### 6.4 venv 自检

manifests/venv_mdpbench_key_versions.json：Python 3.11.18、148 包、pip check 通过、freeze sha256 28b176fe…。

---

## 7. 使用方法（生产路径）

### 7.1 预测格式（先决条件）

每页一个 Markdown 文件，文件名 = **GT 图片主干名**（去掉扩展名），目录任意：

~~~
predictions\vl18_mdpbench\ar_newspaper_21.md
predictions\vl18_mdpbench\en_paper_13.md
...
~~~

- 全量 public 集应有 2720 个 .md（或 .mmd）；缺页会被官方代码静默跳过（只打 WARNING），
  所以务必看 run_eval.ps1 的 coverage 输出，或加 -RequireFullCoverage。
- 内容：普通 Markdown；公式用 $$...$$；表格用 HTML <table> 或 LaTeX tabular。
- 命名规则很重要：官方用文件名下划线分段数推断 digit/photo——3 段（如 ar_newspaper_21）= 数字页，
  >3 段 = 拍摄页。文件名必须与 GT image_path 主干逐字符一致，否则匹配/分组都会错。

### 7.2 三种模式（推荐用包装脚本）

~~~powershell
$ROOT = 'C:\Users\AMD\Desktop\paddleocr\mdpbench'
Set-Location $ROOT

# A) 非 CDM（Edit_dist + TEDS；最快，适合先确认预测可读）
powershell -ExecutionPolicy Bypass -File run_eval.ps1 -PredDir predictions\vl18_mdpbench -Mode nocdm

# B) 官方四项全量（含公式 CDM；正式报告用）
powershell -ExecutionPolicy Bypass -File run_eval.ps1 -PredDir predictions\vl18_mdpbench -Mode full -RequireFullCoverage -CdmWorkers 8

# C) 只算 CDM（调试/验证用；可指定 mini GT）
powershell -ExecutionPolicy Bypass -File run_eval.ps1 -PredDir logs\eval_ready\cdm\preds_cdm -GtPath logs\eval_ready\cdm\gt_cdm_mini.json -Mode cdm
~~~

常用参数：-GtPath（默认 data\MDPBench_public.json）、-RunName、-OutRoot（默认 logs\eval_ready\runs）、
-CdmWorkers、-RequireFullCoverage、-KeepResultInCodeTree（默认把 MDPBench/result/<name>_result 复制到 run 目录后从代码树删除）、
-TexliveRoot / -MagickDir（换机器时覆盖）。

输出（每次运行一个独立目录 logs\eval_ready\runs\<RunName>\）：
~~~
config.yaml                     # 实际使用的配置（含 sha256 记录）
pdf_validation.log              # 官方逐页/逐 metric 输出（UTF-8）
calculate_scores.log            # 语言/Overall 汇总表
run_summary.json                # 机器可读：模式/覆盖/耗时/Overall/CDM/env 等
<preddir>_result\               # 官方 result 目录（文件名前缀与目录名一致）
~~~

run_eval.ps1 退出码：0 = 成功；1 = 预检/官方代码/结果校验失败（日志在 run 目录）。
CDM 模式下若公式分全为 0 会直接报错退出（官方会把 CDM 异常吞成 0，这个检查避免"静默 0 分"）。

### 7.3 不用包装脚本的官方命令（等价）

~~~powershell
$env:PYTHONUTF8='1'
$env:PATH='C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick;C:\Users\AMD\texlive\2026\bin\windows;'+$env:PATH
$env:CDM_TEXLIVE_ROOT='C:\Users\AMD\texlive\2026'
$env:CDM_TEXLIVE_BIN='C:\Users\AMD\texlive\2026\bin\windows'
$env:CDM_CJK_FONT='gkai'
$env:MDPBENCH_CDM_WORKERS='8'

Set-Location 'C:\Users\AMD\Desktop\paddleocr\mdpbench\code\MultimodalOCR-5770b5c\MDPBench'
$Py='C:\Users\AMD\Desktop\paddleocr\mdpbench\.venv-mdpbench\Scripts\python.exe'
& $Py pdf_validation.py --config <配置.yaml>
& $Py tools\calculate_scores.py --result_folder result\<预测目录名>_result
~~~

---

## 8. 指标口径（从官方源码核实）

- Text Edit_dist：逐匹配元素 Levenshtein / max(len)；页级 = sum(edit)/sum(max len)，再对页平均。
- Reading order Edit_dist：对匹配元素的 order 序列做编辑距离。
- Table TEDS：HTML/LaTeX 表 -> 树，1 - 树编辑距离/节点数；页内多样本平均。
- Formula CDM：GT/预测 LaTeX 分别渲染为彩色字符图 -> 逐字符 bbox -> Hungarian（token+位置+顺序代价）
  -> RANSAC 几何过滤 -> F1 = 2*匹配数/(n_gt+n_pred)；页内多样本平均。
- Overall（scheme2）：每页在该页实际出现的任务（text/formula/table）上等权平均，再对所有页平均；
  calculate_scores.py 再按语言前缀、digit/photo 分组，×100 保留 1 位。
- 0–1 为原始口径；calculate_scores.py 打印的是 0–100。
- Overall 只在"有匹配样本"的任务上算；CDM-only 验证时 Overall 就等于 CDM 均值（属预期行为）。

---

## 9. 已知坑与残余风险

坑（都已处理，复跑时注意）：

1. **PYTHONUTF8=1 必须**，否则中文 JSON/LaTeX 会 UnicodeDecodeError。
2. 必须在 **MDPBench 目录**下运行（顶层包 import），run_eval.ps1 已处理。
3. **预测文件名 = GT 图片主干名**；digit/photo 由文件名下划线段数推断（3 段=digit），错了分组就错。
4. **result 目录名必须是 <预测目录名>_result**；calculate_scores.py 靠目录名反推文件前缀。
5. 官方 configs/end2end.yaml 默认 GT 路径是 MDPBench_dataset/...，本地必须改成 data/MDPBench_public.json
   （用 configs/*.template 即可，不要直接改官方 yaml）。
6. CDM 依赖 PATH/环境变量；漏设会 F1=0 或 ImportError。run_eval.ps1 已自动设置并做预检
   （apply_cdm_patch.py --check、pdflatex、magick、kpsewhich CJK.sty）。
7. CDM 的公式渲染错误会被官方代码吞成 F1=0（不抛异常）；看 pdf_validation.log 里 CDM 段/逐样本
   per_sample_CDM.json 判断，或跑 check 脚本。
8. Windows spawn：官方 CDM 默认 32 进程在 Windows 上代价高，已改为 MDPBENCH_CDM_WORKERS（默认 8）。
9. numpy/pandas pin 冲突（见 2.3）；不要试图把 opencv 4.9 与 numpy2 一起 import cv2。
10. 缺预测页被静默跳过；正式评测务必 -RequireFullCoverage。
11. 旧 README 的 6 页 smoke 数字来自共享 ODB venv；本文件第 6 节是在独立 venv 下的复核结果。

残余风险 / 缺口：

- **CDM 绝对分与官方 leaderboard 可能不完全可比**（渲染引擎/分词器不同，见 5.3）；正式报告需注明口径。
- 未应用 ODB 的 sanitize_formula_for_cdm（矩阵/array 公式修补）；含复杂矩阵环境的公式可能比官方 CDM 偏低。
  如需逐位对齐官方 CDM，需走路线 b（便携 Node.js + tlmgr install xecjk + 用户级 Source Han Sans SC），本任务未做。
- 全量 2720 页评测尚未跑（需等 GPU 推理产出预测；本任务禁止跑 VL-1.8 推理）。
  时间预估（本机 CPU，仅供参考）：non-CDM 全量约 20–40 分钟；CDM 公式约 820 个元素（204 页），8 workers 约 5–10 分钟。
- 全量 CDM 若发现大量渲染失败（F1=0），先抽查 per_sample_CDM.json 与日志，再考虑公式预处理增强。

---

## 10. 全量评测执行清单（等预测就绪后）

1. 把 VL-1.8 的 2720 页 Markdown 预测放到 $ROOT\predictions\vl18_mdpbench（文件名=GT 主干名）。
2. 冒烟 10 页：先用 -Mode nocdm 确认能读出预测、无大面积缺页。
3. 全量 non-CDM：-Mode nocdm -RequireFullCoverage，记录 Overall/language 表。
4. 全量 full（含 CDM）：-Mode full -RequireFullCoverage -CdmWorkers 8；检查 run_summary.json 的 cdm_all>0 且 pdf_validation.log 无大面积 CDM 异常。
5. 证据：run_summary.json + calculate_scores.log + metric_result.json 一起归档；如需与旧 smoke 对照，跑第 11 节命令。

---

## 11. 一键复跑验证（本任务证据再生）

~~~powershell
$ROOT = 'C:\Users\AMD\Desktop\paddleocr\mdpbench'
$PY = "$ROOT\.venv-mdpbench\Scripts\python.exe"
Set-Location $ROOT
$env:PYTHONUTF8='1'

# 0) CDM 补丁状态（应为 True）
& $PY apply_cdm_patch.py --check

# 1) non-CDM 6 页复核：期望 Overall All 86.2 / Digit. 94.1 / Photo. 84.6
powershell -ExecutionPolicy Bypass -File run_eval.ps1 -PredDir logs\eval_ready\nocdm\preds -GtPath logs\eval_ready\nocdm\gt_mini.json -Mode nocdm -RunName nocdm_6page_final

# 2) 重建 CDM 4 样本验证集
& $PY tools\build_cdm_validation_set.py

# 3) CDM 管线验证：期望 4/4 PASS（1.000 / 0.833 / 1.000 / 0.947）
powershell -ExecutionPolicy Bypass -File run_eval.ps1 -PredDir logs\eval_ready\cdm\preds_cdm -GtPath logs\eval_ready\cdm\gt_cdm_mini.json -Mode cdm -RunName cdm_4sample_final
& $PY tools\check_cdm_validation.py --result-folder logs\eval_ready\runs\cdm_4sample_final\preds_cdm_result

# 4) venv / 证据清单
& $PY tools\collect_venv_manifest.py
& $PY tools\collect_eval_ready_manifest.py
~~~

---

## 12. 证据索引

| 证据 | 位置 |
|---|---|
| venv freeze / 关键版本 / pip check | manifests/venv_mdpbench_freeze.txt、manifests/venv_mdpbench_key_versions.json |
| 证据总索引（路径+sha256+期望/实测） | manifests/eval_ready_manifest.json |
| non-CDM 复核运行 | logs/eval_ready/runs/nocdm_6page_final（run_summary.json + 两份日志 + result） |
| CDM 管线验证运行 | logs/eval_ready/runs/cdm_4sample_final |
| full 模式冒烟 | logs/eval_ready/runs/full_4sample_final |
| CDM 直接模块测试 | logs/eval_ready/cdm/direct_module_cdm_test.log |
| CDM 验证集与元数据 | logs/eval_ready/cdm/gt_cdm_mini.json、case_metadata.json、preds_cdm/ |
| vendored CDM 来源与改动 | vendor/ATTRIBUTION.md、vendor/LICENSE |
| 安装/检查/回滚 | apply_cdm_patch.py（--check / --revert） |
