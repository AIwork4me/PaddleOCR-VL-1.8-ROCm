# OmniDocBench v1.6 数据 / Windows CDM / 评分链路审计报告

- 审计者：audit-bench（共享任务 task-2）
- 审计时间：2026-12-03 08:56 ~ 09:10（Asia/Shanghai）
- 主机：Windows 11（Windows-10-10.0.26200），AMD Ryzen AI MAX+ / Radeon 8060S gfx1151
- 仓库：C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows
- 分支 / HEAD：mission/paddleocr-vl18-windows-gfx1151 / 8f7284c "docs: latest full-set evidence references point to 2026-08-06"
- 写入范围：仅 tmp\audit-bench\（本报告、证据、探针脚本、CDM 探针输出）；未修改/删除/移动仓库其他文件，未改动 predictions 与 models，未安装/升级任何软件，未运行全量推理或长时评分。
- 审批策略 never、文件策略 danger-full-access；本审计命令以只读为主。

---

## 0. 结论速览

| # | 审计项 | 结论 | 关键证据 |
|---|---|---|---|
| 1 | eval-infra\01-omnidocbench\verify.ps1 | **PASS**（exit 0） | 1651 张图齐全 + 短路径可读 + GT manifest 存在（hard296 仅 WARN）→ evidence\01-omnidocbench-verify.txt |
| 2 | 数据集完整性 / dataset tree lock | **PASS** | DATASET TREE LOCK OK: 1651 files, 1446322066 bytes, 11edca7c05b5e87cba3ac2b2a32765f944d79bb876924d3098104be44d70f0a6 → evidence\03-dataset-tree-lock.txt、evidence\15-eval-setup-log-excerpts.txt |
| 3 | verify-windows.ps1（Windows 原生 CDM 门禁） | **FAIL**（exit 1） | 5 项 OK；3 项 FAIL 全部是工具不在 PATH：kpsewhich、magick、SELFAUTOPARENT→tlgs 发现 → evidence\04-verify-windows.txt |
| 4 | windows-cdm patch 是否完整应用 | **PASS：完整**（2 文件 / 7 hunk / +50 −17；reverse-check exit 0；无 *.rej/*.orig；sentinel 全部命中） | evidence\07-patch-audit.txt |
| 5 | TeX Live 2026（原生 CDM 依赖） | **PASS（已安装可用）**，但**不在 PATH** | pdfTeX 3.141592653-2.6-1.40.29 (TeX Live 2026)；C:\Users\AMD\texlive\2026；0.97 GB；scheme-custom（41 collections，含 langcjk/langchinese）；instopt_adjustpath 0 → evidence\05-toolchain-probe.txt |
| 6 | ImageMagick 7（原生 CDM 依赖） | **PASS（已解压可用）**，但**不在 PATH**；cdm-tools\imagemagick **并非空目录** | 7.1.2-26 Q16-HDRI x64（2026-06-21），magick.exe 30,998,704 B，magick -version exit 0 → evidence\05-toolchain-probe.txt |
| 7 | Ghostscript | 独立安装 **缺失**（C:\Program Files\gs、gswin64c 均无），但 **TeX Live 自带 tlgs 10.08.0 满足 verify 与真实 CDM 渲染**，无需单独安装 | tlpkg\tlgs\bin\gswin64c.exe -version = GPL Ghostscript 10.08.0；patch 已注入 tlgs→PATH 与 GS_LIB → evidence\05、evidence\13/14 |
| 8 | 原生 Windows CDM 功能（真实评测） | **PASS（仅差 PATH 配置）** | 相同公式 CDM F1=1.0（eval 1.2s）；CJK 公式 F1=1.0；近似公式 F1=0.875；渲染 PNG 96/129 色（非灰度） → evidence\13-native-cdm-smoke.txt、evidence\14-native-cdm-probe2.txt |
| 9 | WSL 兼容/参考 CDM 路径 | **不可用（WSL 未安装）** | wsl -l -v exit 1；wsl --status exit 50；"未安装适用于 Linux 的 Windows 子系统" → evidence\06-wsl.txt |
| 10 | eval-infra\03-scoring\verify.ps1（当前 smoke 评分结果） | **FAIL**（exit 1） | text_block OK 0.000554；display_formula.Edit_dist 非数值（"NaN"）；table.TEDS 缺 all；CDM 缺失 → evidence\09-scoring-verify.txt |
| 11 | 10 页 smoke 预测集能否过仓库级 verify | **条件 PASS**：10 页子集 manifest + --expected-pages 10 时 PASS；用全量 1651 页门禁时 FAIL | evidence\10-validate-predictions.txt、evidence\11-verify-prediction-set.txt |
| 12 | VL-1.8 专用评分配置 / profile | **不存在**（configs 28 个中 0 个；profiles 4 个中 0 个；adapter 目录未提交） | evidence\08-scoring-contract.txt |
| 13 | 四项官方指标（text/RO/TEDS/CDM）现状 | 仅 text_block、reading_order 有值；**TEDS/CDM 因 10 页全为 PPT、无公式/表格样本而为空/NaN** | evidence\09-scoring-verify.txt、evidence\12-predictions-facts.txt |

**一句话结论**：数据与 lock 完全 OK；windows-cdm patch 已完整应用；TeX Live/IM7/TeX Live 自带 Ghostscript 实际可用且原生 CDM 端到端跑通（F1=1.0），当前唯一阻塞是"TeX Live bin + ImageMagick 目录不在 PATH"；WSL 路径不可用；当前 10 页 smoke 预测集只覆盖 text/RO 两项，且页选为"文件名排序前 10 页"（全 PPT/英文/单栏/v1.5），无法产出四项官方指标。

---

## 1. 审计环境与命令约定

- 所有 PowerShell 命令以 pwsh（Windows PowerShell 5.1 兼容语法）执行，workdir 固定为仓库根 C:\Users\AMD\Desktop\paddleocr\omnidocbench-amd-windows。
- 按任务要求，01 verify 使用 powershell -ExecutionPolicy Bypass -File eval-infra\01-omnidocbench\verify.ps1。
- 证据文件统一在 tmp\audit-bench\evidence\（见第 8 节索引）；可复现脚本在 tmp\audit-bench\ 下。
- 复现环境：.venv\Scripts\python.exe = Python 3.11.18（OmniDocBench 要求 3.10/3.11）。

---

## 2. OmniDocBench v1.6 数据与 01 模块

### 2.1 运行 verify.ps1（任务指定命令）

    powershell -ExecutionPolicy Bypass -File eval-infra\01-omnidocbench\verify.ps1

输出（evidence\01-omnidocbench-verify.txt）：

    OK: OmniDocBench code present (...\eval-infra\01-omnidocbench\OmniDocBench\pdf_validation.py)
    OK: GT manifest present (...\eval-infra\01-omnidocbench\data\OmniDocBench.json)
    OK: all 1651 manifest-referenced page images are present.
    OK: all images are consumable through short path C:\Users\AMD\AppData\Local\OmniDocBenchAMD\f56bc14ec4e4\repo\eval-infra\01-omnidocbench\data\images
    WARN: hard-subset manifest missing (...\data\OmniDocBench_hard296.json).
          Not required for the full run; v16-hard.yaml needs it.
          It is auto-derived by score.ps1 -Config v16-hard.yaml on first use.
    VERIFY OK: OmniDocBench code + dataset ready.
    EXITCODE=0

**退出码 = 0，PASS**。

### 2.2 数据事实

| 项 | 实测值 |
|---|---|
| data\images 文件数 | **1651**（.png 670 + .jpg 981） |
| data\OmniDocBench.json | 存在，**42,208,096 B**，mtime 2026/12/2 17:01:07，sha256 a45cd84b04ad8b793e775089640e6b681209abea33ead54c1828ddca35fae496（与 upstream-lock 一致） |
| data\OmniDocBench_hard296.json | 不存在（verify 只 WARN；首次跑 v16-hard.yaml 时自动派生） |
| 短路径 junction | C:\Users\AMD\AppData\Local\OmniDocBenchAMD\f56bc14ec4e4\repo → 仓库根（MAX_PATH 兼容） |
| data\OmniDocBench_vl18_smoke_10.json | 存在（**lead 本轮生成**，51,332 B，10 页；data/ 被 gitignore，不入库） |

### 2.3 dataset tree lock 值

verify.ps1 本身不校验图像树（只校验引用齐全），树锁在 setup.ps1 / reproduce.ps1 的 dataset.upstream_locks 阶段。用仓库脚本实测当前状态（evidence\03-dataset-tree-lock.txt）：

    .venv\Scripts\python.exe scripts\verify_dataset_tree.py ^
      --manifest eval-infra\01-omnidocbench\data\OmniDocBench.json ^
      --image-dir eval-infra\01-omnidocbench\data\images ^
      --lock upstream-lock.json

    DATASET TREE LOCK OK: 1651 files, 1446322066 bytes, 11edca7c05b5e87cba3ac2b2a32765f944d79bb876924d3098104be44d70f0a6
    EXITCODE=0

upstream-lock.json → huggingface.dataset.revision = aa1ee96d106dbe53d0ae59474d75c6e6d9b53fec；referenced_image_tree_sha256 = 11edca7c05b5e87cba3ac2b2a32765f944d79bb876924d3098104be44d70f0a6，与实测一致。outputs\vl18\eval-setup.log 里的 DATASET TREE LOCK OK 行也一致（evidence\15-eval-setup-log-excerpts.txt）。

### 2.4 README 判定项（eval-infra\01-omnidocbench\README.md）

- 判定 = 代码 pdf_validation.py 存在 + GT manifest 存在 + manifest 引用图片全部存在 + 短路径可读；hard296 缺失只 WARN。
- 文档小不一致：README 写 "Windows CDM patch：patches/omnidocbench/windows-cdm.patch"，实际相对仓库根是 patches\omnidocbench\windows-cdm.patch（不在 eval-infra\01-omnidocbench\patches\ 下；该目录只有 0001/0002 两个补丁）。

---

## 3. Windows 原生 CDM 环境缺口（重点）

### 3.1 verify-windows.ps1 的判定项与逐项核对

eval-infra\02-cdm-environment\verify-windows.ps1 要求（源码逐条）：

| # | 判定项 | 现状 | 结论 |
|---|---|---|---|
| 1 | patches\omnidocbench\windows-cdm.patch 存在 | 存在，6,691 B | PASS |
| 2 | git apply --reverse --check 为 0（补丁已应用） | exit 0 | PASS |
| 3 | latex2bbox_color.py sentinel：_safe_temp_prefix、stdout=subprocess.DEVNULL | 均存在 | PASS |
| 4 | texlive_env.py sentinel：tlpkg", "tlgs", "bin"、GS_LIB | 均存在 | PASS |
| 5 | .venv\Scripts\python.exe 存在 | Python 3.11.18 | PASS |
| 6 | kpsewhich 在 PATH，且能查 upgreek.sty | **不在 PATH**（二进制存在） | **FAIL** |
| 7 | magick 在 PATH 且 -version 可运行 | **不在 PATH**（二进制存在） | **FAIL** |
| 8 | kpsewhich -var-value=SELFAUTOPARENT → TeX root 下 tlpkg\tlgs\bin 与 tlpkg\tlgs\Resource 存在 | 无法解析 root（因 kpsewhich 不在 PATH） | **FAIL**（派生） |
| 9 | 真实 CDM 相同公式 smoke：F1 > 0.5 | 未在该脚本内执行（因 ok=false 跳过）；人工等价 smoke = 1.0 | **人工已证明可过** |

实测（evidence\04-verify-windows.txt）：

    === Windows native CDM verify ===
    OK: tracked Windows CDM patch present
    OK: tracked Windows CDM patch is applied
    OK: Windows CDM latex2bbox_color.py patch sentinels present
    OK: Windows CDM texlive_env.py patch sentinels present
    OK: .venv Python present
    FAIL: kpsewhich not found on PATH; add TeX Live bin directory to PATH
    FAIL: magick not found on PATH
    FAIL: could not resolve TeX Live root via kpsewhich SELFAUTOPARENT for bundled Ghostscript discovery
    VERIFY FAILED: Windows native CDM environment is not ready.
    EXITCODE=1

**根因只有一条：工具目录没进 PATH。** 脚本第 99 行起要求 $ok 且 .venv Python 才跑 CDM smoke；前 3 项 FAIL 使 smoke 被跳过。

### 3.2 TeX Live

| 检查 | 结果 |
|---|---|
| C:\Users\AMD\texlive\2026\bin\windows\pdflatex.exe | 存在 |
| pdflatex -version | pdfTeX 3.141592653-2.6-1.40.29 (TeX Live 2026) / kpathsea 6.4.2 |
| 是否在 PATH | **否**（process/User/Machine PATH 均无 TeX Live；PATH 里连 uv 都没有） |
| kpsewhich.exe | 存在；-var-value=SELFAUTOPARENT = C:/Users/AMD/texlive/2026；upgreek.sty 可查 |
| SELFAUTOPARENT\tlpkg\tlgs\bin 与 Resource | 均存在（自带 Ghostscript 就绪） |
| 安装形态 | scheme-custom，41 collections（含 collection-langcjk、collection-langchinese、latexextra、mathscience、wintools），0.97 GB，fmtutil 已生成 formats |
| 安装 profile | 仓库内 eval-infra\02-cdm-environment\windows-texlive.profile 与之一致，但该文件**未提交**（git status untracked）；profile 内 instopt_adjustpath 0 解释了为何不在 PATH |
| CJK 支持 | describe_tex_runtime() 显示 CJK.sty、c70gkai.fd 均能被 kpsewhich 找到 |

### 3.3 ImageMagick

- cdm-tools 实际目录：C:\Users\AMD\Desktop\paddleocr\cdm-tools（在仓库外/上级目录）。
- ImageMagick-7.1.2-26-portable-Q16-HDRI-x64.7z 存在（22,103,432 B）。
- **cdm-tools\imagemagick\ 不是空目录**（与任务书"疑似为空"的初始判断相反）：已解压 23 项，含 magick.exe（30,998,704 B）、identify.exe、mogrify.exe、delegates.xml、policy.xml 等。
- magick -version：ImageMagick 7.1.2-26 Q16-HDRI x64 38ba210:20260621，exit 0；built-in delegates 含 gslib（可调用 Ghostscript 处理 PDF）。
- **不在 PATH**（Get-Command magick 为空；PATH 只有 C:\Windows\system32\convert.exe 这个同名陷阱）。
- 报告结论：**无需解压/安装，只需把该目录加入 PATH**（本次未解压、未安装）。

### 3.4 Ghostscript

- 常见独立安装路径均缺失：C:\Program Files\gs、C:\Program Files (x86)\gs、C:\Program Files\GPLGS、C:\gs 全部 False；where gs / gswin64c 为空。
- 但 **TeX Live 自带 Ghostscript 10.08.0**：C:\Users\AMD\texlive\2026\tlpkg\tlgs\bin\gswin64c.exe -version = GPL Ghostscript 10.08.0 (2026-09-08)，exit 0；gsdll64.dll、Resource、kanji 齐全。
- verify-windows.ps1 **不直接检查 gs**，只检查 tlpkg\tlgs\bin / Resource；windows-cdm patch 会在子进程 env 中把 tlgs\bin 前置到 PATH 并设置 GS_LIB（texlive_env.py 第 293-315 行附近）。
- 实测 magick 能把 pdflatex 生成的 PDF 栅格化为彩色 PNG（见 3.6），说明 tlgs 路径实际工作。
- 结论：**"安装独立 Ghostscript"不是本机通过 verify-windows 的必要步骤**；若更换 TeX 发行版才可能需要。

### 3.5 WSL

- wsl -l -v → **exit 1**；wsl --status → **exit 50**；stderr："未安装适用于 Linux 的 Windows 子系统。可通过运行 wsl.exe --install 进行安装。"（evidence\06-wsl.txt）
- 因此 WSL CDM 路径（02-cdm-environment\setup.sh / verify.sh、03-scoring\score-cdm.sh、verify.ps1 的 WSL UNC 搜索、scripts\preflight.ps1 默认 -CdmPath Wsl）**全部不可用**。
- 任何 require_wsl_cdm: true 的 formal profile（现有 paddleocr-vl-hip-full-1651 即是）在本机无法通过；必须改走原生 Windows CDM 的 profile/配置。

### 3.6 原生 CDM 功能实测（关键）

验证"如果 PATH 配好，CDM 是否真的可用"。在只读前提下，把两个工具目录**仅对当前进程**前置到 PATH（不写系统环境变量），用仓库 .venv + patched checkout 跑真实 CDM.evaluate，输出写入 tmp\audit-bench\：

    $env:PATH = "C:\Users\AMD\texlive\2026\bin\windows;C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick;" + $env:PATH
    $env:PYTHONUTF8 = "1"
    .venv\Scripts\python.exe tmp\audit-bench\native_cdm_smoke.py

结果（evidence\13-native-cdm-smoke.txt）：

    {"import_sec": 2.37, "eval_sec": 1.2,
     "result": {"recall": 1.0, "precision": 1.0, "F1_score": 1.0,
                "tp": 8, "gt_tokens": 8, "pred_tokens": 8}}
    EXITCODE=0

进一步探针（evidence\14-native-cdm-probe2.txt）：

| 探针 | 结果 | 说明 |
|---|---|---|
| 相同 ASCII 公式 F1 | **1.0**（eval 1.2s） | 端到端：pdflatex → PDF → magick+tlgs → 彩色 PNG → token 匹配 |
| 相同 **CJK** 公式 \frac{中文}{2}+x F1 | **1.0**（1.26s） | CJK.sty + gkai 字体链在本机可用 |
| 近似公式（c^2 vs c^3）F1 | **0.875**（7/8 token） | 证明是真实 token 匹配，不是退化常量 |
| 渲染图颜色数 / 墨迹比 | ASCII 96 色 / 16.3%；CJK 129 色 / 12.5% | **不是灰度/空白**，\mathcolor 彩色渲染正常（WSL Step 8 的 \mathcolor 黑化问题在本机未出现，无需额外 hunk） |

产物：tmp\audit-bench\native-cdm-smoke\{gt,pred,vis_match}\...、tmp\audit-bench\native-cdm-probe2\...。

> 说明：为避免写仓库 tmp\windows_cdm_verify（超出本次只写 tmp\audit-bench\ 的约束），**没有**用加 PATH 的环境直接执行 verify-windows.ps1 的 smoke 分支；而是逐项复现了它的其余 8 项检查并用完全相同的 CDM 代码路径做等价 smoke。预判：加 PATH 后 verify-windows.ps1 将 exit 0。

### 3.7 让 verify-windows.ps1 通过的最小剩余步骤（不安装任何软件）

1. **把两目录加入 PATH**（二选一）：
   - 会话级（评分子进程可继承）：
        $env:PATH = "C:\Users\AMD\texlive\2026\bin\windows;C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick;" + $env:PATH
   - 持久化（User PATH，便于下次直接跑；需用户/管理员决定）：
        [Environment]::SetEnvironmentVariable("Path", "C:\Users\AMD\texlive\2026\bin\windows;C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick;" + [Environment]::GetEnvironmentVariable("Path","User"), "User")
2. （可选加固）设 CDM_TEXLIVE_ROOT=C:\Users\AMD\texlive\2026（texlive_env.py 支持，避免依赖 PATH 探测；不设也能工作，已验证）。
3. 运行验证：powershell -ExecutionPolicy Bypass -File eval-infra\02-cdm-environment\verify-windows.ps1 → 预期 VERIFY OK、exit 0。
4. （推荐、非阻塞）把 windows-texlive.profile 提交，并补一个 Windows 原生 CDM 的 setup 脚本/文档（当前只有 verify，工具链是手工 provision 的；cdm-tools 在仓库外）。
5. 不需要：安装 Ghostscript（tlgs 已满足）、重新解压 ImageMagick（目录非空且可运行）、改 windows-cdm patch（已完整应用）。

### 3.8 当前 CDM 可用性结论

- **原生 Windows CDM：可用**。所有代码/字体/渲染/GS 条件实际就绪，缺的只是 PATH；等价 smoke F1=1.0（ASCII/CJK），近似公式 F1=0.875，颜色数 96/129 证明非灰度。
- **WSL CDM：不可用**（WSL 未安装）。
- 当前仓库门禁状态：verify-windows.ps1 仍 FAIL（exit 1）；在补 PATH 之前，任何 CDM 评分都会被 runtime_environment.json 记为 pdflatex/kpsewhich/gs/magick unavailable（见 5.5），CDM 必然失败。

---

## 4. windows-cdm patch 完整性与应用状态

### 4.1 位置与内容

- 仓库只有 3 个 patch：
  - patches\omnidocbench\windows-cdm.patch（6,691 B，本任务的 Windows 补丁）
  - eval-infra\01-omnidocbench\patches\0001-formula-cdm-normalization.patch（12,886 B）
  - eval-infra\01-omnidocbench\patches\0002-timeout-fallback-long-text-span.patch（2,481 B）
- windows-cdm.patch 覆盖 **2 个文件、7 个 hunk、+50/−17**：
  - src/metrics/cdm/modules/latex2bbox_color.py：6 个 hunk（@@ -105、-204、-567、-582、-639、-668）
  - src/metrics/cdm/modules/texlive_env.py：1 个 hunk（@@ -290）
- 内容：run_cmd 支持 list/shell 分流 + DEVNULL；magick 用 shutil.which + list 参数；Windows 非法临时文件名 _safe_temp_prefix；pdflatex 参数列表化（正斜杠路径）；os.makedirs；build_tex_env 注入 tlgs\bin 到 PATH 并设置 GS_LIB。

### 4.2 应用状态（只读核对）

    git -C ...\OmniDocBench status --short
     M src/core/preprocess/formula_cdm.py          # 0001
     M src/dataset/end2end_dataset.py              # 0002
     M src/metrics/cdm/modules/latex2bbox_color.py # windows-cdm
     M src/metrics/cdm/modules/texlive_env.py      # windows-cdm
    ?? tests/                                      # 0001/0002 带入的测试
    ?? run_vl18_smoke10.yaml                       # lead 评分试验渲染出的临时配置

    git diff --stat: 4 files changed, 263 insertions(+), 24 deletions(-)
    git apply --reverse --check patches/omnidocbench/windows-cdm.patch
      → EXITCODE=0   ← 工作树与补丁"新侧"完全一致，7 个 hunk 全部已应用
    git apply --stat windows-cdm.patch:
      latex2bbox_color.py | 48 +++++++++++++++++++--------
      texlive_env.py      | 19 +++++++++++-
      2 files changed, 50 insertions(+), 17 deletions(-)

- *.rej / *.orig：checkout 全树 **count = 0**。
- sentinel 全部命中（见 3.1 表）。
- 结论：**补丁完整，无缺失 hunk**。

### 4.3 对 eval-setup.log 两处 "patch does not apply" 的解释（任务重点）

outputs\vl18\eval-setup.log（UTF-16LE）相关片段（evidence\15-eval-setup-log-excerpts.txt）：

    Applying Formula CDM normalization patch ...      → applied.
    Applying timeout fallback long-text span patch ... → applied.
    error: patch failed: src/metrics/cdm/modules/texlive_env.py:290
    error: src/metrics/cdm/modules/texlive_env.py: patch does not apply
    error: patch failed: src/metrics/cdm/modules/latex2bbox_color.py:105
    error: src/metrics/cdm/modules/latex2bbox_color.py: patch does not apply
    Applying Windows native CDM patch ...
    Windows native CDM patch applied.

对照 eval-infra\01-omnidocbench\setup.ps1 第 205-218 行：

1. 先执行 git apply --reverse --check windows-cdm.patch（判断"是否已应用"）；
2. 补丁尚未应用时该反向检查**必然失败**，git 会打印**每个文件首个失败 hunk**的 patch does not apply（即 texlive_env.py:290 与 latex2bbox_color.py:105 —— 正好是补丁里两个文件的首个 hunk 旧侧行号）；
3. 随后执行正向 git apply --check 成功 → git apply → 打印 "Windows native CDM patch applied."。

因此这两行 **不是"应用失败/缺 hunk"的证据，而是幂等性反向检查的预期输出**；当前 --reverse --check exit 0 + 无 rej/orig 证明补丁已完整应用。

### 4.4 其他注意

- OmniDocBench checkout 是 setup.ps1 生成的依赖（被上级 .gitignore 忽略），其修改不做提交；每次重建 clone 后由 setup.ps1 重新应用 3 个补丁。
- run_vl18_smoke10.yaml 是 score.ps1 把模板渲染进 checkout 的副产物（2026-12-03 08:59:45，760 B），内容见 5.5。

---

## 5. 评分链路（eval-infra\03-scoring）现状

### 5.1 score.ps1 输入/输出契约

- 参数：-Config（默认 v16.yaml，必须存在于 eval-infra\01-omnidocbench\configs\）、-Python（默认仓库 .venv\Scripts\python.exe，强制 Python 3.10/3.11）、-PredictionDir（可选覆盖，相对路径从仓库根解析）。
- 读取 YAML 模板 → 把字面量 <REPO_ROOT> 替换为短路径 junction（POSIX 斜杠）→ **必须恰好有 1 行内联 prediction: { data_path: ... }**（否则抛错）→ 渲染成 <checkout>\run_<config>.yaml → 从 checkout 目录执行 pdf_validation.py --config ...。
- 输出（写进 eval-infra\01-omnidocbench\OmniDocBench\result\）：
  - <save_name>_metric_result.json（分数，verify.ps1 消费）
  - <save_name>_run_summary.json、<category>_result.json、*_per_page_edit.json、runtime_environment.json 等
  - save_name = <prediction-dir-basename>_<match_method>
- 强制 PYTHONUTF8=1。
- **不负责 PATH**：CDM 所需工具必须由调用者环境变量提供（本机当前缺失，见 3.7）。

### 5.2 verify.ps1 契约

- 查找最新 *_metric_result.json（默认 Windows checkout result + WSL UNC；WSL 不存在则只搜 Windows；-SaveName / -MetricResult 可指定；-WindowsOnly / -WslOnly 互斥）。
- 检查 4 个强制非 CDM 指标：text_block.Edit_dist.ALL_page_avg、display_formula.Edit_dist.ALL_page_avg、table.TEDS.all、reading_order.Edit_dist.ALL_page_avg；必须存在、数值、有限、≥0（=0 只 WARN）；CDM 存在时必须 >0，或 -RequireCdm 时必须存在且 >0。exit 0/1。

### 5.3 configs 现状（28 个）与示例

Get-ChildItem eval-infra\01-omnidocbench\configs\*.yaml = **28**；其中名字匹配 vl18|1.8 的 = **0**。

| 配置 | ground_truth | prediction | 指标/备注 |
|---|---|---|---|
| v16.yaml | data/OmniDocBench.json（1651） | predictions/paddleocrvl_rocm | text/display_formula(Edit)/table(TEDS+Edit,workers16)/RO；match_workers 24；默认全量 |
| v16-hip-smoke-10.yaml | data/OmniDocBench_hip_smoke_10.json（派生，当前不存在） | predictions/paddleocrvl_hip_smoke_10 | 10 页非 CDM smoke |
| v16-cdm-hip-smoke-10.yaml | 同上 | 同上 | 加 display_formula: { metric: [Edit_dist, CDM], cdm_workers: 4 } |
| v16-cdm-hip-full-1651.yaml | 全量 1651 | predictions/paddleocrvl_hip_full_1651 | 全量 CDM，cdm_workers: 8，match_workers: 1（WSL fork 原因） |

> 说明：smoke/hard/200 等子集 manifest 都是派生文件、data/ gitignored，需要时由 scripts/build_prediction_subset.py 或 score.ps1 生成。

### 5.4 VL-1.8 专用配置 / profile：不存在

- configs：0/28（无 vl18/1.8 命中）。
- scripts\profiles\：只有 4 个 —— cpu-smoke-10、hip-smoke-10、mineru-pipeline-hip-smoke、paddleocr-vl-hip-full-1651（reproduce.ps1 -ListProfiles 实测）；**0 个 VL-1.8 profile**。
- 现有全量 profile paddleocr-vl-hip-full-1651 属于 **VL-1.6**（model: PaddleOCR-VL-1.6-GGUF、adapter: paddleocr-vl-1.6、require_wsl_cdm: true），本机 WSL 不可用 → 不能直接复用。
- adapters\paddleocr-vl-1.8\ 存在（run_adapter.py、pipeline_probe.py、configs\PaddleOCR-VL-1.8.gpu_hybrid.yaml 等），但整个目录 **untracked**，且没有 1.6 那样的 setup/verify 脚本与 adapter manifest。

### 5.5 当前 smoke 评分试验结果与 03 verify FAIL 证据

lead 已在 2026-12-03 08:59 用 v16-hip-smoke-10 模板（GT=10 页子集、非 CDM）跑过一次评分；渲染配置 run_vl18_smoke10.yaml（checkout 内，760 B）：

    end2end_eval:
      metrics:
        text_block:      { metric: [Edit_dist] }
        display_formula: { metric: [Edit_dist] }          # 未启用 CDM
        table:           { metric: [TEDS, Edit_dist], teds_workers: 1 }
        reading_order:   { metric: [Edit_dist] }
      dataset:
        ground_truth: { data_path: <repo>/eval-infra/01-omnidocbench/data/OmniDocBench_vl18_smoke_10.json }
        prediction:   { data_path: <repo>/predictions/vl18_hybrid_smoke_10_bs1 }
        match_method: quick_match
        match_workers: 1

运行 eval-infra\03-scoring\verify.ps1 -RequireCdm（evidence\09-scoring-verify.txt）：

    Using: ...\result\vl18_hybrid_smoke_10_bs1_quick_match_metric_result.json
    OK:   text_block.Edit_dist         = 0.000554016620498615
    FAIL: display_formula.Edit_dist    must be numeric
    FAIL: table.TEDS                   value key 'all' missing
    WARN: reading_order.Edit_dist      = 0  (exactly 0 - check predictions dir isn't empty)
    FAIL: CDM metric required but display_formula.CDM is missing.
    VERIFY FAILED
    EXITCODE=1

metric_result 关键内容（tmp\audit-vl18\vl18_hybrid_smoke_10_bs1_quick_match_metric_result.json）：

- text_block.all.Edit_dist.ALL_page_avg = 0.0005540166（10 页）
- display_formula.all.Edit_dist.ALL_page_avg = "NaN"（0 个公式样本）
- table.all.TEDS = {}、table.metric_debug.TEDS.sample_count = 0（0 个表格样本）
- reading_order.all.Edit_dist.ALL_page_avg = 0.0
- match_debug.page_count = 10

同时 lead 的评分运行环境证据 *_runtime_environment.json 记录：pdflatex、kpsewhich、gs、magick 全部 unavailable (FileNotFoundError)，convert 误中 C:\Windows\system32\convert.exe（exit 4），system_packages 全部 unavailable (no supported package manager found)，Python 3.11.18。即：**评分当时 CDM 工具链对 Python 进程不可见**。

### 5.6 非 CDM（文本/TEDS）能否单独跑通

- text_block、reading_order：**已实际跑通并产出数值**（0.000554 / 0.0）。
- table TEDS：代码路径已加载执行（metric_debug 存在、sample_count=0），但**本 10 页无表格 GT**，尚未在真实表格页上验证数值；不能据此确认 TEDS 端到端。
- CDM：当前配置未启用 + 工具不在 PATH，未跑；但按 3.6 独立证明其可用。
- 结论：非 CDM 的"框架"能跑；要拿到四项官方指标，必须换含表格/公式页的页集（见第 7 节）。

### 5.7 为 predictions\vl18_hybrid_smoke_10_bs1 建 10 页 smoke 评分配置：需改字段（建议，不实际修改仓库）

建议新增（不覆盖现有）eval-infra\01-omnidocbench\configs\v16-cdm-vl18-smoke-10.yaml，以 v16-cdm-hip-smoke-10.yaml 为母版，改：

| 字段 | 目标值 | 说明 |
|---|---|---|
| end2end_eval.dataset.ground_truth.data_path | <REPO_ROOT>/eval-infra/01-omnidocbench/data/OmniDocBench_vl18_smoke_10.json | 10 页精确 GT（已存在；页集变化时用 scripts/build_prediction_subset.py --full-manifest ... --pred-dir ... --output ... 重建） |
| end2end_eval.dataset.prediction.data_path | <REPO_ROOT>/predictions/vl18_hybrid_smoke_10_bs1 | **必须恰好一行内联**（score.ps1 正则会数行） |
| end2end_eval.dataset.match_method | quick_match | 决定 save_name |
| end2end_eval.dataset.match_workers | 1 | 10 页小集，避免 multiprocessing 复杂度 |
| metrics.display_formula | { metric: [Edit_dist, CDM], cdm_workers: 1..4 } | 四项指标必须显式启用 CDM |
| metrics.table | { metric: [TEDS, Edit_dist], teds_workers: 1 } | TEDS 必须保留 |
| metrics.text_block / reading_order | { metric: [Edit_dist] } | 不变 |
| （运行时）PATH | 前置 TeX Live bin + ImageMagick 目录 | 否则 CDM 必然失败（5.5 已证） |

- 产物：<checkout>\result\vl18_hybrid_smoke_10_bs1_quick_match_metric_result.json；随后 verify.ps1 -WindowsOnly -RequireCdm -SaveName vl18_hybrid_smoke_10_bs1_quick_match 才是"四项官方指标"验收命令。
- **关键提醒：仅改配置不够**。当前 10 页全为 PPT2PDF/english/single_column/v1.5、页面类别只有 text_block/title/figure/header/abandon/reference，**没有任何 equation 或 table GT**；即使配置正确，TEDS/CDM 仍是 0 样本 → NaN/{} → verify 继续 FAIL。必须先换/扩充页集（第 7.1 节）。

---

## 6. 预测集仓库级校验（validate_predictions.py / verify_prediction_set.py）

现有预测集 predictions\vl18_hybrid_smoke_10_bs1：10 个 .md + _run_stats.json（2,112 B）。

- _run_stats.json：schema_version 2、engine paddleocr-vl-1.8-official、selected_pages 10、count 10、ok 10、fail 0、failed_pages []、fingerprint 522d0f75cd194d5d3193d89d57af74eab9be680f666556299e136c1b22ab0373，每页 status=ok / vl18_status=PASS / 50.5~104.1s。
- 同源证据目录 predictions\vl18_hybrid_smoke_10_bs1__evidence\：pages/*.json（10 页）、backend_proof.json（layout=PP-DocLayoutV4 cpu；VLM=PaddleOCR-VL-1.8-0.9B gpu:0 bfloat16 sdpa；torch_hip=7.2.53211-158bd99533；gfx1151；observed_mode=GPU_HYBRID）、image_manifest.json（10 页 sha256，tree_sha256=f6c670eb…）、_ledger.json。

### 6.1 scripts\validate_predictions.py

契约：--img-dir 与 --manifest 二选一（required，互斥），--pred-dir 必填，--min-coverage 默认 0.95。校验：文件 stem 与期望页集合一致（missing/unexpected）、大小写冲突、UTF-8 可读、非空（空 GT 页例外）、coverage ≥ min-coverage、若存在 _run_stats.json 则要求 count == 期望页数。exit 0/1。

实测（evidence\10-validate-predictions.txt）：

| 运行 | 命令 | 结果 |
|---|---|---|
| A | --img-dir eval-infra\01-omnidocbench\data\images --pred-dir predictions\vl18_hybrid_smoke_10_bs1 --min-coverage 0 | **exit 1**：missing predictions (1641) + _run_stats.json count=10 does not match expected count=1651（coverage 0.61% 本身不触发，因为 min=0） |
| B | --manifest eval-infra\01-omnidocbench\data\OmniDocBench_vl18_smoke_10.json --pred-dir ... --min-coverage 0 | **exit 0**：Expected 10 / Markdown 10 / coverage 10/10 100% / Error-log 0 |

结论：**用全量 images 目录校验 10 页集一定 FAIL（脚本设计如此）**；用精确 10 页 manifest 校验则 PASS。

### 6.2 scripts\verify_prediction_set.py（预测集 strict gate，单一口径）

参数：--manifest（必填）、--pred-dir（必填）、--expected-pages、--min-coverage（默认 0.95）、--max-failed-pages、--require-selected、--allowed-failed-page-stems（可重复/逗号分隔）、--prediction-tree-json、--summary-out。

判定（与源码逐条对应）：
1. manifest 页数必须等于 --expected-pages（精确全量门禁）；重复 stem 失败；
2. 每个期望 stem 必须有 .md、UTF-8、非空（GT 为空页例外，计 valid）；
3. coverage ≥ min-coverage；
4. failed（missing+invalid）≤ max-failed-pages；
5. 有 allowlist 时，allowlist 之外失败即失败（unknown_failures）；allowlist 内失败可在预算内；曾失败但恢复的记 recovered；
6. --require-selected：_run_stats.json selected_pages == expected；stats 的 failed_pages 必须覆盖 missing；per-page status 必须与实际文件一致；
7. unexpected（非 manifest）页总是报错；
8. 可写入 prediction-summary.json（含 prediction_tree_sha256、verdict）。

实测（evidence\11-verify-prediction-set.txt）：

| 运行 | 门禁 | 结果 |
|---|---|---|
| A | 10 页子集 manifest + --expected-pages 10 --min-coverage 0.95 --max-failed-pages 0 --require-selected | **exit 0**：expected=10 valid=10/10 failed=0 unknown=0 coverage=1.0000；summary 写入 tmp\audit-bench\prediction-summary-smoke10.json |
| B | 全量 manifest + --expected-pages 1651 --min-coverage 0.998 --max-failed-pages 2 --require-selected | **exit 1**：expected=1651 valid=10/1651 coverage=0.0061，1641 unknown failures（stderr 明细在证据文件，90 KB） |

### 6.3 判断：该 10 页 smoke 预测集能否通过仓库级 verify？

- **能以"10 页 smoke 子集"口径通过**：validate_predictions.py --manifest OmniDocBench_vl18_smoke_10.json exit 0；verify_prediction_set.py --expected-pages 10 ... --require-selected exit 0（预测文件、UTF-8、非空、stats 一致性全部 OK）。
- **不能以"1651 全量 formal"口径通过**：页数/覆盖/失败预算全部不满足（这是预期，不应视为缺陷）。
- 注意：10 页子集 manifest 是 data/ 下 gitignored 的派生文件（lead 本轮生成），不入库；若按"仓库级可复现"要求，应由脚本现场生成。

---

## 7. 缺口清单（按依赖顺序）

### 7.1 完成"10 页 smoke 四项官方指标"还缺什么

> 目标：text Edit_dist、reading_order Edit_dist、table TEDS、formula CDM 四项都在同一 10 页集上有非退化数值，并过 03-scoring verify（-RequireCdm）。

1. **（页集，阻塞项）** 重新选 10 页"固定+代表性"子集：当前 10 页 = 全量文件名**排序前 10 页**（已用脚本证实 preds == sorted(all image stems)[:10]），全部 PPT2PDF/english/single_column/v1.5，无 equation/table GT。全量中 available：**含公式页 313、含表格页 458**（subset：equation_hard 100 / layout_hard 99 / table_hard 97 / v1.5 1355）。建议至少覆盖：公式页 ≥2（equation_hard 优先）、表格页 ≥2（table_hard 优先）、layout_hard ≥1、其余跨语言/数据源（english 755 / zh 765 / mixed 116）；固定 seed 与页列表记入文档/证据。可用 scripts\sample_stratified.py（支持 --gt-manifest/--gt-out），或按 manifest 属性自选；注意 scripts\build_prediction_subset.py 只能"从已有预测反推 GT 子集"，**页选择必须发生在推理之前**。
2. **（推理）** 对新的 10 页跑 VL-1.8 adapter（run_adapter.py）产出 10 个 .md + _run_stats.json；按现有 smoke 速度 50.5~104.1 s/页，约 10~18 分钟。
3. **（CDM 环境）** 把 TeX Live bin + ImageMagick 目录加入 PATH（3.7），运行 verify-windows.ps1 使其 exit 0（当前 FAIL）。
4. **（评分配置）** 新建 VL-1.8 10 页 CDM 配置（5.7），GT=重建的 10 页子集 manifest，prediction=新预测目录，启用 CDM+TEDS。
5. **（评分执行）** score.ps1 -Config v16-cdm-vl18-smoke-10.yaml（在已配 PATH 的会话里）；预期 < 2 分钟（10 页 text/RO/TEDS + 少量公式 CDM，本机 CDM 每公式 ~1.2~1.4 s）。
6. **（验收）** eval-infra\03-scoring\verify.ps1 -WindowsOnly -RequireCdm -SaveName <save_name> exit 0；同时 validate_predictions.py --manifest <10页子集> 与 verify_prediction_set.py --expected-pages 10 --require-selected exit 0。
7. **（可选）** 将 10 页子集 manifest/预测/fingerprint 纳入 outputs\vl18\VL08 证据；当前 VL08 只有 smoke 日志与 10 页预测。

> 现状差距一句话：**2/4 项（text、RO）已有，TEDS/CDM 缺的不是评分配置本身，而是"页集选择 + CDM 环境 PATH + CDM 开关"三件事**。

### 7.2 完成"1651 页全量评测"还缺什么

> 目标：全量 1651 页预测 + 四项官方指标 + 全部门禁/证据链。

1. **（推理产能，最大不确定性）** VL-1.8 全量推理：按 smoke 实测 50.5~104.1 s/页（GPU_HYBRID、bs=1），1651 页约 **23~48 小时**（单进程串行）；需要专门的全量预测目录（如 predictions\vl18_hybrid_full_1651）、可恢复（--skip-existing）、_run_stats.json selected_pages=1651、失败页预算（formal 参考 ≤2 页 / 覆盖 ≥99.8%）。若只跑全量评测而不追求 formal 证据，可先粗测；若要正式结果，需优化吞吐或接受长跑。
2. **（CDM 可执行化）** PATH 配置 + verify-windows.ps1 PASS（当前唯一阻塞点，已证明只差 PATH）。
3. **（全量配置）** 新建 VL-1.8 全量 CDM 配置（母版 v16-cdm-hip-full-1651.yaml）：GT=data/OmniDocBench.json、prediction=全量预测目录、display_formula: [Edit_dist, CDM]（cdm_workers 建议 4~8，Windows spawn 进程需实测内存/稳定性）、table: [TEDS, Edit_dist]、match_workers 建议 4~8（Windows 不像 WSL 有 fork 限制，可高于 1；先小规模验证）。CDM 全量样本约 2352 条（按现有 VL-1.6 参考记录），本机单条 ~1.2~1.4 s → 单 worker 约 47~55 分钟，4~8 workers 约 7~15 分钟（估算，实测为准）。
4. **（评分执行）** score.ps1 -Config <全量非CDM>（README 约 25 min）→ score.ps1 -Config <全量CDM>（README 约 40 min）→ verify.ps1 -WindowsOnly -RequireCdm -SaveName ... exit 0。
5. **（预测集门禁）** verify_prediction_set.py --manifest data/OmniDocBench.json --expected-pages 1651 --min-coverage 0.998 --max-failed-pages 2 --require-selected（含 allowlist 机制；现有 full profile 的 allowlist 是 VL-1.6 的两页，VL-1.8 需重新评估）。
6. **（证据/门禁链）** scripts/hash_prediction_tree.py → scripts/metric_provenance.py（provenance sidecar，绑定 prediction_tree_sha256 / scorer_code_sha256）→ scripts/assert-metrics.ps1（阈值：text<0.10、RO<0.20、TEDS>0.85、CDM>0.85 原始 0-1 尺度；freshness、page_count、timeout/exception 预算）→ scripts/full-verify.ps1 -SkipWsl -WindowsCdm [-SkipVlm]。
7. **（formal/可复现）** 新增 VL-1.8 profile 到 scripts\profiles\（仿 paddleocr-vl-hip-full-1651.profile.json 的字段：expected_pages/prediction_dir/configs/save_name/min coverage/max failed/thresholds/allowlist/require_gpu_backend_proof；但 require_wsl_cdm 必须为 false 或新增 native-CDM 分支），并让 reproduce.ps1 支持；VL-1.8 adapter 目录当前 untracked，需提交；locks\vl18\MODEL_LOCK.json 的 sha256 仍为 null（PRE_RELEASE_LOCAL_ONLY），formal 需要补齐 lock；windows-texlive.profile 未提交、缺 Windows CDM setup 脚本。
8. **（WSL 路径）** 不可用（WSL 未安装）。现有 full profile 依赖 WSL CDM（require_wsl_cdm: true，v16-cdm-hip-full-1651.yaml），不能直接用；全量走原生 Windows CDM 时需要对应的 native 配置/profile（本审计 3.6 已证明可行）。

---

## 8. 证据文件索引

目录：tmp\audit-bench\evidence\（全部为 UTF-8 文本）：

| 文件 | 内容 |
|---|---|
| 00-git-and-host.txt | 仓库/分支/HEAD/git status/主机/时间 |
| 01-omnidocbench-verify.txt | 01 verify.ps1 完整输出 + EXITCODE=0 |
| 02-dataset-facts.txt | images 计数（1651/670 png/981 jpg）、manifest 大小与 mtime、data 目录、hard296 缺失、短路径 junction |
| 03-dataset-tree-lock.txt | verify_dataset_tree.py 输出 + DATASET TREE LOCK OK + upstream-lock dataset 节点 |
| 04-verify-windows.txt | verify-windows.ps1 完整输出 + EXITCODE=1 |
| 05-toolchain-probe.txt | Get-Command/PATH/关键路径存在性/cdm-tools+imagemagick 列表/版本/SELFAUTOPARENT/upgreek/texlive profile/安装日志关键行 |
| 06-wsl.txt | wsl -l -v exit 1、wsl --status exit 50、中文错误信息 |
| 07-patch-audit.txt | 3 个 patch 列表、windows-cdm.patch hunk 头、checkout git status/diff --stat、reverse-check exit 0、apply --stat、rej/orig=0、sentinel、eval-setup.log 补丁行 |
| 08-scoring-contract.txt | 28 个 config 的 GT/prediction 行、vl18 命中数 0、4 个 profile、reproduce.ps1 -ListProfiles |
| 09-scoring-verify.txt | 03-scoring verify.ps1 -RequireCdm 输出 + EXITCODE=1、metric_result 全文 |
| 10-validate-predictions.txt | A（--img-dir，exit 1）/ B（--manifest 10 页，exit 0） |
| 11-verify-prediction-set.txt | A（10 页门禁，exit 0）/ B（1651 formal 门禁，exit 1，含 1641 失败明细） |
| 12-predictions-facts.txt | 预测目录、_run_stats 关键字段、evidence 目录、评分运行时 runtime_environment.external_tools |
| 13-native-cdm-smoke.txt | 原生 CDM smoke：F1=1.0、eval 1.2s、EXITCODE=0 |
| 14-native-cdm-probe2.txt | 颜色数/墨迹比、CJK F1=1.0、近似公式 F1=0.875 |
| 15-eval-setup-log-excerpts.txt | eval-setup.log 的 lock / patch 行摘录 |

其他产物：
- 脚本：tmp\audit-bench\collect_evidence.ps1、collect_cdm_evidence.ps1、native_cdm_smoke.py、native_cdm_probe2.py、stratify_probe.py、check_first10.py
- 运行产物：tmp\audit-bench\native-cdm-smoke\（gt/pred/vis_match）、tmp\audit-bench\native-cdm-probe2\、tmp\audit-bench\prediction-summary-smoke10.json
- 只读引用的既有证据（非本次生成）：outputs\vl18\eval-setup.log、outputs\vl18\VL08\smoke10-bs1.log、tmp\audit-vl18\vl18_hybrid_smoke_10_bs1_quick_match_*、predictions\vl18_hybrid_smoke_10_bs1(_evidence)

---

## 9. 审计限制 / 未执行项

1. 未运行全量推理、未运行全量/长时评分（符合任务约束）；10 页 smoke 评分是 lead 已完成的试验，本审计只读其结果。
2. 未在"加了 PATH"的环境下直接执行 verify-windows.ps1 的 CDM smoke 分支（会写仓库 tmp\windows_cdm_verify，超出本次只写 tmp\audit-bench\ 的范围）；改用"逐项检查 + 等价 CDM smoke（输出写 tmp\audit-bench\）"证明其将 PASS。
3. 未安装/升级任何软件；未解压 7z、未改系统环境变量、未提交任何文件。
4. repo 根 git status 保持审计前状态：?? adapters/paddleocr-vl-1.8/、?? eval-infra/02-cdm-environment/windows-texlive.profile、?? locks/vl18/（均为审计前已存在）；checkout 内新增的 ?? run_vl18_smoke10.yaml 是 lead 评分试验的渲染产物（2026-12-03 08:59）。
5. 现有全量 profile paddleocr-vl-hip-full-1651 / v16-*-full-1651 面向 VL-1.6 + WSL CDM；本报告的"全量缺口"按其 formal 要求梳理，VL-1.8 正式 profile 需另行设计。
6. 时间估算（23~48 h 全量推理、CDM 47~55 min/worker）由 smoke 实测与文档参数外推，非实测。
